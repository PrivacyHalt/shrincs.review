// Clean-room model of bip-wayscript.md (commit 411ae094, blob bbe36819)
// Key types (L118-137) and Signature opcodes Steps 1.1-1.5 (L155-199),
// comparing the spec against five faulty C/C++ implementations across all
// 256 possible first bytes (0x00..0xFF) for a non-empty signature check.
//
// Compile & run offline:
//   g++ -std=c++17 -O2 -Wall -Wextra check_highbit_key_types.cpp -o /tmp/check_highbit_key_types
//   /tmp/check_highbit_key_types

#include <cstdint>
#include <cstdio>
#include <vector>

enum class Outcome {
    DEFINED_STEP3,   // Enters Step 1.3 (validates key_data, hash_type, Verify; fails on dummy sig)
    UNKNOWN_SUCCESS, // Step 1.2 cost 0, Step 1.4 skips verify -> Step 1.5 succeeds
    SCRIPT_FAIL,     // Fails script execution immediately (e.g. negative/EOF/truncation check)
    OOB_NEG_INDEX    // Would index lookup table at negative offset (table[t] with t < 0)
};

static const char* name_of(Outcome o) {
    switch (o) {
        case Outcome::DEFINED_STEP3:   return "DEFINED(step3)";
        case Outcome::UNKNOWN_SUCCESS: return "UNKNOWN(pass)";
        case Outcome::SCRIPT_FAIL:     return "FAIL";
        case Outcome::OOB_NEG_INDEX:   return "OOB_NEG_INDEX";
    }
    return "?";
}

// Reference: bip-wayscript.md L122-137, L155-199 (unsigned uint8_t).
static Outcome spec_eval(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const uint8_t t = pubkey[0];
    const bool defined = (t != 0x00u) && ((t & static_cast<uint8_t>(~0x43u)) == 0u);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

// Bug 1 (signed int8_t range guard):
// Exact on uint8_t, because t==0 || (t&0x3C)!=0 || t>0x43 partitions 0x00..0xFF
// identically to spec_eval. On signed int8_t / signed char, 0x80..0xFF are -128..-1
// (< 0x43), so 8 high-bit bytes (0x80..0x83, 0xC0..0xC3) are misclassified as defined.
static Outcome bug1_signed_range_guard(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const int8_t t = static_cast<int8_t>(pubkey[0]);
    const bool unknown = (t == 0) || ((t & 0x3C) != 0) || (t > 0x43);
    return unknown ? Outcome::UNKNOWN_SUCCESS : Outcome::DEFINED_STEP3;
}

// Bug 2 (signed int8_t negative rejection):
// Rejects negative signed char / int8_t bytes (0x80..0xFF) instead of succeeding.
static Outcome bug2_signed_neg_reject(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const int8_t t = static_cast<int8_t>(pubkey[0]);
    if (t < 0) return Outcome::SCRIPT_FAIL;
    const bool defined = (t != 0) && ((t & ~0x43) == 0);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

// Bug 3 (signed char widened to int colliding with -1 sentinel):
// Classic C/C++ getchar()/EOF pattern: helper returns -1 on empty pubkey,
// else returns (signed char)pubkey[0] widened to int. Only 0xFF (-1) collides!
static Outcome bug3_signed_eof_sentinel(const std::vector<uint8_t>& pubkey) {
    const int t = pubkey.empty() ? -1 : static_cast<int>(static_cast<signed char>(pubkey[0]));
    if (t == -1) return Outcome::SCRIPT_FAIL;
    const bool defined = (t != 0) && ((t & ~0x43) == 0);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

// Bug 4 (signed char lookup table indexing):
// Models bool defined_table[256] indexed by signed char / int8_t t without executing UB.
static Outcome bug4_signed_table_oob(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const int8_t t = static_cast<int8_t>(pubkey[0]);
    if (t < 0) return Outcome::OOB_NEG_INDEX;
    const bool defined = (t != 0) && ((t & ~0x43) == 0);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

// Bug 5 (unsigned 7-bit mask):
// Even with uint8_t, stripping bit 7 (t & 0x7F) per footnote [^shrincs-bit] passes
// 0x00, 0x04, 0x05, 0x80 (maps to 0x00), and 0xFF (maps to 0x7F), yet misclassifies
// 0x81..0x83 and 0xC0..0xC3 (7 values) as defined key types!
static Outcome bug5_unsigned_7bit_mask(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const uint8_t low7 = static_cast<uint8_t>(pubkey[0] & 0x7Fu);
    const bool defined = (low7 != 0x00u) && ((low7 & static_cast<uint8_t>(~0x43u)) == 0u);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

// Bug 6 (unsigned premature 0x80 multi-byte extension check):
// Rejects a 1-byte pubkey when bit 7 (0x80) is set, expecting a second extension byte.
static Outcome bug6_unsigned_ext_truncated(const std::vector<uint8_t>& pubkey) {
    if (pubkey.empty()) return Outcome::SCRIPT_FAIL;
    const uint8_t t = pubkey[0];
    if ((t & 0x80u) != 0u) {
        if (pubkey.size() < 2) return Outcome::SCRIPT_FAIL;
        return Outcome::UNKNOWN_SUCCESS;
    }
    const bool defined = (t != 0x00u) && ((t & static_cast<uint8_t>(~0x43u)) == 0u);
    return defined ? Outcome::DEFINED_STEP3 : Outcome::UNKNOWN_SUCCESS;
}

struct Variant {
    const char* name;
    Outcome (*fn)(const std::vector<uint8_t>&);
};

int main() {
    // Sanity check: confirm the unsigned version of Bug 1 is 100% exact across 0x00..0xFF.
    int unsigned_range_mismatches = 0;
    int defined_count = 0, unknown_count = 0, highbit_unknown_count = 0;
    for (int b = 0; b < 256; ++b) {
        const uint8_t u = static_cast<uint8_t>(b);
        const Outcome s = spec_eval({u});
        if (s == Outcome::DEFINED_STEP3) ++defined_count;
        else {
            ++unknown_count;
            if (u >= 0x80u) ++highbit_unknown_count;
        }
        const bool u_unk = (u == 0u) || ((u & 0x3Cu) != 0u) || (u > 0x43u);
        if ((u_unk ? Outcome::UNKNOWN_SUCCESS : Outcome::DEFINED_STEP3) != s) {
            ++unsigned_range_mismatches;
        }
    }
    std::printf("Spec partition of 256 bytes: defined=%d, unknown=%d (bit-7 set 0x80..0xFF: %d)\n",
                defined_count, unknown_count, highbit_unknown_count);
    std::printf("Unsigned (t==0 || (t&0x3C)!=0 || t>0x43) mismatches vs spec: %d\n\n",
                unsigned_range_mismatches);

    const std::vector<uint8_t> defined_types = {0x01, 0x02, 0x03, 0x40, 0x41, 0x42, 0x43};
    const std::vector<uint8_t> l306_examples = {0x00, 0x04, 0x05};

    const Variant variants[] = {
        {"bug1_signed_range_guard",     bug1_signed_range_guard},
        {"bug2_signed_neg_reject",      bug2_signed_neg_reject},
        {"bug3_signed_eof_sentinel",    bug3_signed_eof_sentinel},
        {"bug4_signed_table_oob",       bug4_signed_table_oob},
        {"bug5_unsigned_7bit_mask",     bug5_unsigned_7bit_mask},
        {"bug6_unsigned_ext_truncated", bug6_unsigned_ext_truncated},
    };

    for (const auto& v : variants) {
        bool passes_defined = true;
        for (uint8_t t : defined_types) {
            if (v.fn({t}) != spec_eval({t})) passes_defined = false;
        }
        bool passes_l306 = true;
        for (uint8_t t : l306_examples) {
            if (v.fn({t}) != spec_eval({t})) passes_l306 = false;
        }
        bool passes_00_7f = true;
        int total_mismatches = 0;
        for (int b = 0; b < 256; ++b) {
            const uint8_t u = static_cast<uint8_t>(b);
            if (v.fn({u}) != spec_eval({u})) {
                ++total_mismatches;
                if (u < 0x80u) passes_00_7f = false;
            }
        }
        const Outcome o80 = v.fn({0x80});
        const Outcome o81 = v.fn({0x81});
        const Outcome off = v.fn({0xFF});
        const bool caught_80 = (o80 != spec_eval({0x80}));
        const bool caught_81 = (o81 != spec_eval({0x81}));
        const bool caught_ff = (off != spec_eval({0xFF}));

        std::printf("%-28s | def=%s L306=%s 00..7F=%s | mismatches=%3d | 0x80=%-14s(%s) 0x81=%-14s(%s) 0xFF=%-14s(%s)\n",
                    v.name,
                    passes_defined ? "PASS" : "FAIL",
                    passes_l306 ? "PASS" : "FAIL",
                    passes_00_7f ? "PASS" : "FAIL",
                    total_mismatches,
                    name_of(o80), caught_80 ? "CAUGHT" : "missed",
                    name_of(o81), caught_81 ? "CAUGHT" : "missed",
                    name_of(off), caught_ff ? "CAUGHT" : "missed");
    }

    // Also show 1-byte [0x80] vs 33-byte [0x81, 0x11*32] / [0xFF, 0x11*32] for bug6:
    std::vector<uint8_t> pk80_1b = {0x80};
    std::vector<uint8_t> pk81_33b(33, 0x11); pk81_33b[0] = 0x81;
    std::vector<uint8_t> pkff_33b(33, 0x11); pkff_33b[0] = 0xFF;
    std::printf("\nLength-sensitive check for bug6_unsigned_ext_truncated:\n");
    std::printf("  1B [0x80]: %s (spec: %s)\n", name_of(bug6_unsigned_ext_truncated(pk80_1b)), name_of(spec_eval(pk80_1b)));
    std::printf(" 33B [0x81||32B]: %s (spec: %s)\n", name_of(bug6_unsigned_ext_truncated(pk81_33b)), name_of(spec_eval(pk81_33b)));
    std::printf(" 33B [0xFF||32B]: %s (spec: %s)\n", name_of(bug6_unsigned_ext_truncated(pkff_33b)), name_of(spec_eval(pkff_33b)));
    return 0;
}
