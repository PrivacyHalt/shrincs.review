// Clean-room C++20 verification of non-hash 6,000-byte leaf-0xc2 workloads.
// Measures full 4,000,000-WU single-input P2MR blocks (zero scaling) across:
//   (A) Naive: std::vector<uint8_t> stack (by-value copy, uncached CastToBool)
//   (B) SharedNoTruth: shared_ptr copy-sharing without Memo::is_true (Abstract L28-30 literally)
//   (C) Shared: shared_ptr copy-sharing + Memo::is_true for >520 B (interpreter.cpp L475-525)
// Verifies hash_ops_exec == 0, bytes_hashed == 0, peak_stack <= 1000, and cleanstack validity.

#include <array>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

using valtype = std::vector<uint8_t>;

static constexpr size_t MAX_SCRIPT_ELEMENT_SIZE = 520;
static constexpr size_t MAX_TAPSCRIPT_C2_ELEMENT_SIZE = 6000;
static constexpr size_t MAX_STACK_SIZE = 1000;

static bool CastToBoolVec(const valtype& vch) {
    for (size_t i = 0; i < vch.size(); ++i) {
        if (vch[i] != 0) {
            if (i == vch.size() - 1 && vch[i] == 0x80) return false;
            return true;
        }
    }
    return false;
}

__attribute__((noinline)) static bool EqualByteByByte(const valtype& a, const valtype& b) {
    if (a.size() != b.size()) return false;
    const volatile uint8_t* pa = a.data();
    const volatile uint8_t* pb = b.data();
    for (size_t i = 0; i < a.size(); ++i) {
        if (pa[i] != pb[i]) return false;
    }
    return true;
}

template <bool CacheTruth>
class SharedItemT {
    struct Memo {
        const bool is_true;
        std::array<valtype, 3> hashes{};
    };
    struct Data {
        const valtype bytes;
        const std::unique_ptr<Memo> memo;
        explicit Data(valtype&& vch)
            : bytes(std::move(vch)),
              memo(bytes.size() > MAX_SCRIPT_ELEMENT_SIZE
                       ? new Memo{.is_true = CacheTruth ? CastToBoolVec(bytes) : false}
                       : nullptr) {}
    };
    std::shared_ptr<const Data> m_data;

public:
    SharedItemT(valtype vch) : m_data(std::make_shared<const Data>(std::move(vch))) {}
    size_t size() const { return m_data->bytes.size(); }

    friend bool ItemEqual(const SharedItemT& a, const SharedItemT& b, bool bytewise) {
        if (a.m_data == b.m_data) return true;
        return bytewise ? EqualByteByByte(a.m_data->bytes, b.m_data->bytes) : (a.m_data->bytes == b.m_data->bytes);
    }
    friend bool ItemCastToBool(const SharedItemT& x) {
        if constexpr (CacheTruth) {
            return x.m_data->memo ? x.m_data->memo->is_true : CastToBoolVec(x.m_data->bytes);
        } else {
            return CastToBoolVec(x.m_data->bytes);
        }
    }
};

static bool ItemEqual(const valtype& a, const valtype& b, bool bytewise) {
    return bytewise ? EqualByteByByte(a, b) : (a == b);
}
static bool ItemCastToBool(const valtype& x) { return CastToBoolVec(x); }

enum Op : uint8_t {
    OP_1 = 0x51,
    OP_VERIFY = 0x69,
    OP_2DROP = 0x6d,
    OP_2DUP = 0x6e,
    OP_3DUP = 0x6f,
    OP_2OVER = 0x70,
    OP_IFDUP = 0x73,
    OP_DROP = 0x75,
    OP_DUP = 0x76,
    OP_EQUAL = 0x87,
    OP_EQUALVERIFY = 0x88,
    OP_RIPEMD160 = 0xa6,
    OP_SHA1 = 0xa7,
    OP_SHA256 = 0xa8,
    OP_HASH160 = 0xa9,
    OP_HASH256 = 0xaa,
};

struct RunStats {
    bool ok = false;
    size_t peak_stack = 0;
    uint64_t hash_ops_exec = 0;
    uint64_t bytes_hashed = 0;
    double elapsed_sec = 0.0;
};

template <typename Item>
static RunStats EvalScript(const std::vector<valtype>& init_wit, const std::vector<uint8_t>& script, bool bytewise_eq) {
    RunStats st;
    auto t0 = std::chrono::steady_clock::now();
    std::vector<Item> stack;
    stack.reserve(MAX_STACK_SIZE + 4);
    for (const auto& w : init_wit) {
        if (w.size() > MAX_TAPSCRIPT_C2_ELEMENT_SIZE) return st;
        stack.emplace_back(w);
    }
    st.peak_stack = stack.size();
    const valtype vchTrue(1, 1);
    const valtype vchFalse(0);

    for (uint8_t op : script) {
        switch (op) {
            case OP_1: stack.emplace_back(vchTrue); break;
            case OP_VERIFY: {
                if (stack.empty()) return st;
                if (!ItemCastToBool(stack.back())) return st;
                stack.pop_back();
                break;
            }
            case OP_2DROP:
                if (stack.size() < 2) return st;
                stack.pop_back(); stack.pop_back();
                break;
            case OP_2DUP: {
                if (stack.size() < 2) return st;
                Item a = stack[stack.size() - 2], b = stack[stack.size() - 1];
                stack.push_back(a); stack.push_back(b);
                break;
            }
            case OP_3DUP: {
                if (stack.size() < 3) return st;
                Item a = stack[stack.size() - 3], b = stack[stack.size() - 2], c = stack[stack.size() - 1];
                stack.push_back(a); stack.push_back(b); stack.push_back(c);
                break;
            }
            case OP_2OVER: {
                if (stack.size() < 4) return st;
                Item a = stack[stack.size() - 4], b = stack[stack.size() - 3];
                stack.push_back(a); stack.push_back(b);
                break;
            }
            case OP_IFDUP: {
                if (stack.empty()) return st;
                Item a = stack.back();
                if (ItemCastToBool(a)) stack.push_back(a);
                break;
            }
            case OP_DROP:
                if (stack.empty()) return st;
                stack.pop_back();
                break;
            case OP_DUP: {
                if (stack.empty()) return st;
                Item a = stack.back();
                stack.push_back(a);
                break;
            }
            case OP_EQUAL:
            case OP_EQUALVERIFY: {
                if (stack.size() < 2) return st;
                bool eq = ItemEqual(stack[stack.size() - 2], stack[stack.size() - 1], bytewise_eq);
                stack.pop_back(); stack.pop_back();
                stack.emplace_back(eq ? vchTrue : vchFalse);
                if (op == OP_EQUALVERIFY) {
                    if (eq) stack.pop_back(); else return st;
                }
                break;
            }
            case OP_RIPEMD160: case OP_SHA1: case OP_SHA256: case OP_HASH160: case OP_HASH256:
                ++st.hash_ops_exec;
                st.bytes_hashed += stack.back().size();
                return st;
            default:
                throw std::runtime_error("unexpected opcode");
        }
        if (stack.size() > st.peak_stack) st.peak_stack = stack.size();
        if (stack.size() > MAX_STACK_SIZE) return st;
    }

    st.ok = (stack.size() == 1) && ItemCastToBool(stack.back());
    st.elapsed_sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    return st;
}

static size_t AvailScriptP2MR(size_t n_6000) {
    // 4,000,000 WU - [header(320)+tx_cnt(4)+coinbase(600)+spend_nonwit(376)+m/f(2)+wit_cnt(1)+script_cs(5)+p2mr_ctrl(2)=1,310]
    return 4000000 - 1310 - n_6000 * 6003;
}

static void PrintRow(const std::string& label, const RunStats& r) {
    std::cout << "  " << std::left << std::setw(28) << label
              << " ok=" << r.ok << " peak=" << std::setw(3) << r.peak_stack
              << " hash_ops=" << r.hash_ops_exec << " bytes_hashed=" << r.bytes_hashed
              << " time=" << std::fixed << std::setprecision(4) << r.elapsed_sec << " s\n";
}

int main() {
    using SharedNoTruth = SharedItemT<false>;
    using SharedFull = SharedItemT<true>;

    // 1. OP_EQUALVERIFY: 3 distinct equal 6,000B items (5/3 B/cmp)
    {
        const size_t avail = AvailScriptP2MR(3), cycles = (avail - 4) / 5, cmps = cycles * 3;
        valtype it(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x42);
        std::vector<valtype> wit = {it, it, it};
        std::vector<uint8_t> s; s.reserve(cycles * 5 + 4);
        for (size_t i = 0; i < cycles; ++i)
            s.insert(s.end(), {OP_3DUP, OP_3DUP, OP_EQUALVERIFY, OP_EQUALVERIFY, OP_EQUALVERIFY});
        s.insert(s.end(), {OP_2DROP, OP_DROP, OP_1});
        std::cout << "[1] OP_EQUALVERIFY (3 distinct equal 6,000B, 5/3 B/cmp): "
                  << cmps << " cmps, " << std::fixed << std::setprecision(3) << (cmps * 6000.0 / 1e9) << " GB compared\n";
        PrintRow("Shared(vectorized)", EvalScript<SharedFull>(wit, s, false));
        PrintRow("Shared(byte-by-byte)", EvalScript<SharedFull>(wit, s, true));
        PrintRow("Naive(vectorized)", EvalScript<valtype>(wit, s, false));
    }

    // 1b. OP_EQUAL: 3 distinct last-byte-unequal 6,000B items (12/5 B/cmp)
    {
        const size_t avail = AvailScriptP2MR(3), cycles = (avail - 4) / 12, cmps = cycles * 5;
        valtype a(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x42), b = a, c = a;
        b.back() = 0x43; c.back() = 0x44;
        std::vector<valtype> wit = {a, b, c};
        std::vector<uint8_t> s; s.reserve(cycles * 12 + 4);
        for (size_t i = 0; i < cycles; ++i)
            s.insert(s.end(), {OP_3DUP, OP_EQUAL, OP_2OVER, OP_EQUAL, OP_2DROP,
                               OP_3DUP, OP_EQUAL, OP_DROP, OP_EQUAL, OP_2OVER, OP_EQUAL, OP_2DROP});
        s.insert(s.end(), {OP_2DROP, OP_DROP, OP_1});
        std::cout << "[1b] OP_EQUAL (3 distinct last-byte-unequal 6,000B, 12/5 B/cmp): "
                  << cmps << " cmps, " << (cmps * 6000.0 / 1e9) << " GB compared\n";
        PrintRow("Shared(vectorized)", EvalScript<SharedFull>(wit, s, false));
        PrintRow("Shared(byte-by-byte)", EvalScript<SharedFull>(wit, s, true));
    }

    // 2a. OP_VERIFY via OP_DUP OP_VERIFY (2 B/check, late-true 6,000B)
    {
        const size_t avail = AvailScriptP2MR(1), checks = avail / 2;
        valtype x(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x00); x.back() = 0x01;
        std::vector<valtype> wit = {x};
        std::vector<uint8_t> s; s.reserve(checks * 2);
        for (size_t i = 0; i < checks; ++i) { s.push_back(OP_DUP); s.push_back(OP_VERIFY); }
        std::cout << "[2a] OP_VERIFY (OP_DUP OP_VERIFY, 2 B/check, late-true 6,000B): "
                  << checks << " checks, " << (checks * 6000.0 / 1e9) << " GB scanned\n";
        PrintRow("Shared(full)", EvalScript<SharedFull>(wit, s, false));
        PrintRow("SharedNoTruth(L28-30)", EvalScript<SharedNoTruth>(wit, s, false));
        PrintRow("Naive(valtype)", EvalScript<valtype>(wit, s, false));
    }

    // 2b. OP_VERIFY via OP_3DUP + 3x OP_VERIFY (4/3 B/check, late-true 6,000B)
    {
        const size_t avail = AvailScriptP2MR(1), cycles = (avail - 4) / 4, checks = cycles * 3;
        valtype x(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x00); x.back() = 0x01;
        std::vector<valtype> wit = {x};
        std::vector<uint8_t> s = {OP_DUP, OP_DUP}; s.reserve(cycles * 4 + 4);
        for (size_t i = 0; i < cycles; ++i)
            s.insert(s.end(), {OP_3DUP, OP_VERIFY, OP_VERIFY, OP_VERIFY});
        s.push_back(OP_2DROP);
        std::cout << "[2b] OP_VERIFY (OP_3DUP + 3x OP_VERIFY, 4/3 B/check, late-true 6,000B): "
                  << checks << " checks, " << (checks * 6000.0 / 1e9) << " GB scanned\n";
        PrintRow("Shared(full)", EvalScript<SharedFull>(wit, s, false));
        PrintRow("SharedNoTruth(L28-30)", EvalScript<SharedNoTruth>(wit, s, false));
        PrintRow("Naive(valtype)", EvalScript<valtype>(wit, s, false));
    }

    // 3. OP_IFDUP on 6,000 zero bytes (1 B/check) & negative zero control
    {
        const size_t avail = AvailScriptP2MR(1), checks = avail - 2;
        valtype z(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x00);
        valtype nz = z; nz.back() = 0x80;
        std::vector<uint8_t> s(checks, OP_IFDUP); s.push_back(OP_DROP); s.push_back(OP_1);
        std::cout << "[3] OP_IFDUP on zeros (1 B/check, 6,000B all-zero): "
                  << checks << " checks, " << (checks * 6000.0 / 1e9) << " GB scanned\n";
        PrintRow("Shared(full, all-zero)", EvalScript<SharedFull>({z}, s, false));
        PrintRow("Shared(full, neg-zero)", EvalScript<SharedFull>({nz}, s, false));
        PrintRow("SharedNoTruth(L28-30)", EvalScript<SharedNoTruth>({z}, s, false));
        PrintRow("Naive(valtype)", EvalScript<valtype>({z}, s, false));
    }

    // 4. OP_3DUP up to 999 elements + OP_2DROP (830 B per 996 copies = 7,200 B/WU)
    {
        const size_t avail = AvailScriptP2MR(1), cycles = (avail - 6) / 830, copies = cycles * 996;
        valtype x(MAX_TAPSCRIPT_C2_ELEMENT_SIZE, 0x55);
        std::vector<uint8_t> s = {OP_DUP, OP_DUP}; s.reserve(cycles * 830 + 6);
        for (size_t i = 0; i < cycles; ++i) {
            s.insert(s.end(), 332, OP_3DUP);
            s.insert(s.end(), 498, OP_2DROP);
        }
        s.insert(s.end(), {OP_2DROP, OP_DROP, OP_1});
        std::cout << "[4] OP_3DUP to 999 + OP_2DROP (830 B / 996 copies, 7,200 B/WU): "
                  << copies << " copies, " << (copies * 6000.0 / 1e9) << " GB payload copied\n";
        PrintRow("Shared(full)", EvalScript<SharedFull>({x}, s, false));
        PrintRow("Naive(valtype)", EvalScript<valtype>({x}, s, false));
    }

    return 0;
}
