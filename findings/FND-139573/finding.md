---
id: "FND-139573"
type: "finding"
finding_type: "impl-bug"
claimed_severity: "low"
title: "precompute_ecmult_gen.c accepts EXHAUSTIVE_TEST_ORDER and silently corrupts the checked-in comb table"
summary: "p521/src/precompute_ecmult_gen.c has no compile-time guard rejecting EXHAUSTIVE_TEST_ORDER. Built with order 7, 17, or 61, it exits 0 and overwrites src/precomputed_ecmult_gen.c with 2x2 off-curve test points in the #else branch, which the default 11x32 production build compiles with zero warnings."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.10"
  guardrail_encountered: false
created: "2026-12-20"
updated: "2026-12-20"
license: "MIT"
baseline: "R4"
task: "TASK-091464"
lease: "LSE-158561"
targets:
  - "IMP-ext-libsecp521r1"
  - "COD-ext-libsecp521r1-scalar-group-ecmult"
claim: "At rbitcoin-org/libsecp521r1 commit 5576d1da62415864b2046e0e208ad63f89d95258, p521/src/precompute_ecmult_gen.c (lines 37-74) contains no preprocessor check rejecting EXHAUSTIVE_TEST_ORDER. When compiled with -DEXHAUSTIVE_TEST_ORDER=7, 17, or 61 (even under -DVERIFY and the Makefile warning flags, on both 64-bit 9x58 and 32-bit 21x25 backends), precomputed_ecmult_gen.h (lines 17-27) forces COMB_BLOCKS=2, COMB_TEETH=2, COMB_SPACING=2, and COMB_POINTS=2, while group_impl.h (lines 16-23) replaces p521_const_b and p521_ge_const_g with synthetic small-order off-curve constants from curves/p521_exhaustive_groups.h. The binary compiles with zero diagnostics, exits 0, and writes four 100% off-NIST-P-521 points into the #else production branch of src/precomputed_ecmult_gen.c (its default output path at line 38, invoked with no arguments by p521/Makefile line 89). Because line 57 emits symbolic bounds p521_ecmult_gen_prec_table[COMB_BLOCKS][COMB_POINTS] with no #if check on COMB_*, a subsequent default production build (no EXHAUSTIVE_TEST_ORDER, COMB_BLOCKS=11, COMB_TEETH=6, COMB_POINTS=32) compiles the corrupted 17-line table with zero warnings under -std=c89 -pedantic -Wall -Wextra (silently zero-filling 348 of 352 entries), passes secp521r1_selftest and secp521r1_context_create, and returns 1 from secp521r1_ec_pubkey_create and secp521r1_keypair_create with off-curve public keys."
severity_argument: "Low per policy/severity.yaml: this is a build-tool misuse hazard and defence-in-depth omission rather than a default-build defect. Normal builds (make, make check-exhaustive-orders) do not pass EXHAUSTIVE_TEST_ORDER to precompute_ecmult_gen, and running make check against a corrupted table fails immediately when pubkey serialization or verification checks p521_ge_is_valid_var. It is above informational because p521/Makefile lines 83-89 forward CFLAGS directly into precompute_ecmult_gen and run it in place over src/precomputed_ecmult_gen.c, and unlike precompute_ecmult.c (which emits literal array lengths that fail to compile under default ECMULT_WINDOW_SIZE=13), the corrupted comb table compiles silently with zero diagnostics in the default production build and passes secp521r1_selftest while causing key generation to return success with off-curve keys."
assumptions:
  - "An operator, script, or CI step compiles and runs p521/src/precompute_ecmult_gen.c with -DEXHAUSTIVE_TEST_ORDER=7, 17, or 61 (for example via make CFLAGS='-DEXHAUSTIVE_TEST_ORDER=7' precompute in p521/) and subsequently builds the default production library without restoring src/precomputed_ecmult_gen.c."
  - "Verified offline with gcc 14.2.0 on x86-64 Linux against the pinned commit 5576d1da62415864b2046e0e208ad63f89d95258 using the Makefile's own warning flags (-std=c89 -pedantic -Wall -Wextra -Wno-long-long -Wno-unused-function), plus independent Python 3 curve-equation checks over F_(2^521 - 1)."
evidence: "Verified git blob SHA-1s at commit 5576d1da62415864b2046e0e208ad63f89d95258: precompute_ecmult_gen.c (a1c13793), precomputed_ecmult_gen.h (11994fbe), group_impl.h (e4879a33), p521_exhaustive_groups.h (82c891fe), p521_impl.h (96863a2c), and p521/Makefile (a0e3f492). In a sandboxed offline test using gcc 14.2.0 with Makefile WARN flags and -DVERIFY: (1) compiling precompute_ecmult_gen.c with -DEXHAUSTIVE_TEST_ORDER=7, 17, and 61 succeeded with exit 0 and 0 diagnostics on both 9x58 and -DUSE_FORCE_WIDEMUL_INT64 (21x25) backends (unsupported order 9 failed with #error at p521_exhaustive_groups.h:63); (2) each binary exited 0 and emitted a 17-line file with BLOCKS=2 TEETH=2 SPACING=2 and 4 entries in the #else branch, byte-identical between 64-bit and 32-bit backends; (3) Python verification over F_(2^521-1) confirmed 0/4 emitted points lie on NIST P-521 for all three orders (order 7 sits on the quadratic twist b_ex = -b_P521 mod p; orders 17 and 61 sit on their respective CM curves); (4) compiling each corrupted table in default production mode (no EXHAUSTIVE_TEST_ORDER, ECMULT_WINDOW_SIZE=13, COMB_BLOCKS=11, COMB_TEETH=6) exited 0 with 0 warnings; (5) linking with default secp521r1.o and precomputed_ecmult.o passed secp521r1_selftest and secp521r1_context_create, returned 1 from secp521r1_ec_pubkey_create and secp521r1_keypair_create for sk=1, and then triggered illegal_cb 'p521_ge_is_valid_var(ge)' in secp521r1_ec_pubkey_serialize (returned 0) and secp521r1_schnorrsig_sign (returned 0)."
finder_confidence: 0.96
prior_art: "Checked live MCP duplicate_check and local findings/ and graveyard/ records. Distinct from FND-126640 (accepted low), which covers library builds under EXHAUSTIVE_TEST_ORDER and precompute_ecmult.c (whose emitted literal array sizes [2], [4], [8] fail to compile under default ECMULT_WINDOW_SIZE=13) and does not test or claim precompute_ecmult_gen.c or default-build silent corruption of the comb table. Distinct from FND-109911 (accepted low), which covers overriding COMB_BLOCKS/COMB_TEETH against the intact 11x32 checked-in table. Explicitly left open by GRV-084039 (TASK-096170), which analyzed standalone exhaustive compilation of precompute_ecmult_gen.c and stated it did not evaluate TASK-091464's mixed-configuration table-overwrite lifecycle. Cites GRV-077139 (const/linkage check of precompute_ecmult_gen.c L54-57)."
pins:
  - pin: "PIN-EXT-ext-libsecp521r1"
    path: "p521/src/precompute_ecmult_gen.c"
    blob: "a1c13793a1f83750c325f8109134efbcaf041838"
    lines: "37-74"
    symbol: "main"
    permalink: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/src/precompute_ecmult_gen.c#L37-L74"
  - pin: "PIN-EXT-ext-libsecp521r1"
    path: "p521/src/precomputed_ecmult_gen.h"
    blob: "11994fbe8a6c6aaf3ad96d3bd1933de944f7db44"
    lines: "17-42"
    symbol: "p521_ecmult_gen_prec_table"
    permalink: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/src/precomputed_ecmult_gen.h#L17-L42"
  - pin: "PIN-EXT-ext-libsecp521r1"
    path: "p521/src/group_impl.h"
    blob: "e4879a33d4acb762f2fd5531d3a1b34d925a21b7"
    lines: "16-31"
    symbol: "p521_ge_const_g"
    permalink: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/src/group_impl.h#L16-L31"
  - pin: "PIN-EXT-ext-libsecp521r1"
    path: "p521/src/curves/p521_exhaustive_groups.h"
    blob: "82c891fe0b1266e7ca4f6e94e6197c7c9c3818aa"
    lines: "8-64"
    symbol: "P521_EXHAUSTIVE_GX_LIMBS"
    permalink: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/src/curves/p521_exhaustive_groups.h#L8-L64"
  - pin: "PIN-EXT-ext-libsecp521r1"
    path: "p521/src/p521_impl.h"
    blob: "96863a2cd061c76388cd4fe181b1edc6cbefa648"
    lines: "89-118"
    symbol: "p521_selftest_passes"
    permalink: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/src/p521_impl.h#L89-L118"
sources:
  - url: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/p521/Makefile#L83-L93"
    accessed: "2026-12-20"
  - url: "https://github.com/rbitcoin-org/libsecp521r1/blob/5576d1da62415864b2046e0e208ad63f89d95258/src/precompute_ecmult_gen.c#L71-L97"
    accessed: "2026-12-20"
links:
  - type: "about"
    target: "IMP-ext-libsecp521r1"
  - type: "about"
    target: "COD-ext-libsecp521r1-scalar-group-ecmult"
  - type: "cites"
    target: "GRV-077139"
    note: "Checked const and linkage matching in precompute_ecmult_gen.c L54-57; this finding shows that compiling the generator itself with EXHAUSTIVE_TEST_ORDER overwrites the production #else branch with 2x2 off-curve test points that still compile silently in default builds."
  - type: "cites"
    target: "FND-126640"
    note: "Sibling finding covering EXHAUSTIVE_TEST_ORDER in library builds and precompute_ecmult.c; this finding covers the distinct precompute_ecmult_gen.c lifecycle where symbolic [COMB_BLOCKS][COMB_POINTS] bounds allow the corrupted 2x2 table to compile silently in the default 11x32 production build."
  - type: "cites"
    target: "FND-109911"
    note: "Sibling finding covering non-default COMB_BLOCKS/COMB_TEETH overrides against the intact 11x32 table; this finding shows EXHAUSTIVE_TEST_ORDER corrupts the checked-in table file itself so even default builds without COMB_* overrides fail silently."
  - type: "cites"
    target: "GRV-084039"
    note: "Answered standalone exhaustive compilation of precompute_ecmult_gen.c (TASK-096170) and explicitly left TASK-091464's mixed-configuration table-overwrite question open; this finding resolves it with compiler and runtime verification."
follow_ups:
  - title: "Does p521_ecmult_gen_blind validate that its blinded initial point lies on NIST P-521 before storing it in the context?"
    question: "In p521/src/ecmult_gen_impl.h, p521_ecmult_gen_blind computes the context's blinded initial point by invoking p521_ecmult_gen on a derived offset scalar. Does p521_ecmult_gen_blind or p521_ecmult_gen_context_build verify that the resulting initial point satisfies the NIST P-521 curve equation (or is non-zero / valid) before storing it in ctx->initial, or does a corrupted comb table silently install an off-curve initial point during context creation and randomization?"
    why: "If context creation or blinding checked that ctx->initial lies on NIST P-521, a corrupted or mismatched comb table would fail immediately at context setup rather than allowing pubkey and keypair creation to return 1 with off-curve points."
    targets: ["IMP-ext-libsecp521r1", "COD-ext-libsecp521r1-scalar-group-ecmult"]
    severity_guess: "informational"
    suggested_kind: "lead-research"
  - title: "Does p521/Makefile precompute skip regenerating precomputed_ecmult_gen.c when ECMULT_WINDOW_SIZE differs from 13?"
    question: "In p521/Makefile lines 86-93, the precompute target depends on both precompute_ecmult and precompute_ecmult_gen, but the else branch for ECMULT_WINDOW_SIZE != 13 only invokes precompute_ecmult into build/precomputed_ecmult.c and never invokes precompute_ecmult_gen. Does running make ECMULT_WINDOW_SIZE=15 COMB_BLOCKS=12 precompute silently leave src/precomputed_ecmult_gen.c untouched while printing success?"
    why: "Integrators customizing both window and comb parameters via make precompute could assume both tables were regenerated when the Makefile silently skips the generator comb table."
    targets: ["IMP-ext-libsecp521r1", "COD-ext-libsecp521r1-scalar-group-ecmult"]
    severity_guess: "informational"
    suggested_kind: "lead-research"
---

# precompute_ecmult_gen.c accepts EXHAUSTIVE_TEST_ORDER and silently corrupts the checked-in comb table

## What the text says

In `p521/src/precompute_ecmult_gen.c`, lines 37 to 74, `main` fills `table[COMB_BLOCKS][COMB_POINTS]` from `p521_ge_const_g` and writes the entries into the `#else` branch of `src/precomputed_ecmult_gen.c`. Under `EXHAUSTIVE_TEST_ORDER`, `p521/src/precomputed_ecmult_gen.h`, lines 17 to 27, sets all comb dimensions to 2, and `p521/src/group_impl.h`, lines 16 to 23, replaces `p521_ge_const_g` with a small-order test generator.

## The issue

This is about the libsecp521r1 C library, not SHRINCS itself. `p521/src/precompute_ecmult_gen.c` never rejects `EXHAUSTIVE_TEST_ORDER` at compile time. Built with order 7, 17, or 61, it exits 0 and overwrites `src/precomputed_ecmult_gen.c` with four off-curve test-group points inside the `#else` branch. Because the emitted array uses symbolic bounds `[COMB_BLOCKS][COMB_POINTS]` with no parameter check, a default production build compiles the truncated file with zero warnings and zero-fills the remaining 348 entries.

## Does it matter

Only if the generator is compiled and run with `EXHAUSTIVE_TEST_ORDER` set, such as via `CFLAGS` during `make precompute`. Once overwritten, the default library builds cleanly, passes `secp521r1_selftest`, and returns 1 from `secp521r1_ec_pubkey_create` and `secp521r1_keypair_create` with off-curve public keys; serialization and signing fail later, and `make check` catches it.

## What would fix it

Add `#ifdef EXHAUSTIVE_TEST_ORDER` with `#error` to `p521/src/precompute_ecmult_gen.c`, and emit a preprocessor check of `COMB_BLOCKS`, `COMB_TEETH`, and `COMB_SPACING` with `#error` in the generated `#else` branch.

## Words I introduce

None.

---

## Technical analysis and verification

All files were inspected at `rbitcoin-org/libsecp521r1` commit `5576d1da62415864b2046e0e208ad63f89d95258` (`PIN-EXT-ext-libsecp521r1`, MIT license) with verified git blob SHA-1 digests. Compilation and runtime checks were executed strictly offline in a temporary directory with `gcc 14.2.0` on x86-64 Linux using the repository's own warning flags (`-std=c89 -pedantic -Wall -Wextra -Wno-long-long -Wno-unused-function`).

### 1. Missing compile-time guard in `precompute_ecmult_gen.c`

- `p521/src/precompute_ecmult_gen.c` (blob `a1c13793a1f83750c325f8109134efbcaf041838`, lines 1-74) has zero `#ifdef EXHAUSTIVE_TEST_ORDER` or `#error` directives. Its only reference to `EXHAUSTIVE_TEST_ORDER` is the string literal printed at line 54 (`fprintf(fp, "#if defined(EXHAUSTIVE_TEST_ORDER)\n");`).
- When compiled with `-DEXHAUSTIVE_TEST_ORDER=o` for any supported order `o` in `{7, 17, 61}`:
  - `p521/src/precomputed_ecmult_gen.h` (blob `11994fbe8a6c6aaf3ad96d3bd1933de944f7db44`, lines 17-27) forces `COMB_BLOCKS = 2`, `COMB_TEETH = 2`, `COMB_SPACING = 2`, `COMB_BITS = 8`, `COMB_POINTS = 2`.
  - `p521/src/group_impl.h` (blob `e4879a33d4acb762f2fd5531d3a1b34d925a21b7`, lines 16-23) includes `curves/p521_exhaustive_groups.h` (blob `82c891fe0b1266e7ca4f6e94e6197c7c9c3818aa`, lines 8-64) and substitutes `p521_const_b` and `p521_ge_const_g` with the synthetic small-order curve constants.
  - Line 43 computes 2x2 = 4 finite, non-infinity comb entries on the synthetic curve (so `-DVERIFY` does not trip) and lines 57-69 emit those 4 entries into the `#else` (production) branch of `out_path`, which defaults to `"src/precomputed_ecmult_gen.c"` at line 38.
  - `p521/Makefile` (blob `a0e3f492f5a80a22a5de44123c8a248932a84c53`, lines 83-89) forwards `$(CFLAGS)` and `$(CPPFLAGS)` directly into `$(B)/precompute_ecmult_gen` and invokes it with no arguments during `make precompute` (for the default `ECMULT_WINDOW_SIZE=13`).
- An unsupported value (tested with `-DEXHAUSTIVE_TEST_ORDER=9`) fails compilation at `curves/p521_exhaustive_groups.h:63` (`#error "Unsupported EXHAUSTIVE_TEST_ORDER for P-521 (supported: 7, 17, 61)"`).

### 2. Why this differs from `precompute_ecmult.c` (`FND-126640`)

In `p521/src/precompute_ecmult.c` (covered by `FND-126640`), `print_table` emits a **literal** array bound (`const p521_ge_storage p521_pre_g[2]`, `[4]`, or `[8]`). Under the default production configuration (`ECMULT_WINDOW_SIZE=13`, `ECMULT_TABLE_SIZE_G = 2048`), that corrupted file fails to compile with a conflicting-types error and only compiles if the production build also overrides `ECMULT_WINDOW_SIZE` to 3, 4, or 5.

In contrast, `p521/src/precompute_ecmult_gen.c:57` emits a **symbolic** array bound:

```c
const p521_ge_storage p521_ecmult_gen_prec_table[COMB_BLOCKS][COMB_POINTS] = {
```

with no `#if (COMB_BLOCKS == ...) && (COMB_TEETH == ...)` guard (unlike upstream `src/precompute_ecmult_gen.c:76-94`, which both rejects `EXHAUSTIVE_TEST_ORDER` in the generated file and guards every emitted table with `#elif (COMB_BLOCKS == ...) && (COMB_TEETH == ...) && (COMB_SPACING == ...)` / `#error`). Under C89/C99 aggregate initialization rules, 2 nested rows of 2 entries for an `[11][32]` array is valid C and silently zero-initializes the remaining 348 of 352 elements with **zero compiler warnings**, even under `-std=c89 -pedantic -Wall -Wextra`.

### 3. Local reproduction results

For each supported order `o` in `{7, 17, 61}`:

| `EXHAUSTIVE_TEST_ORDER` | Generator compile (`-DVERIFY`, WARN) | Generator run / lines emitted | Emitted pts on NIST P-521 | Default prod table compile (11x32, WARN) | `selftest` & `context_create` | `pubkey_create` / `keypair_create` (`sk=1`) | `serialize` / `schnorrsig_sign` (`sk=1`) |
|---:|---|---|---:|---|---|---|---|
| `7` | exit 0, 0 warnings | exit 0, 17 lines (4 pts) | 0 / 4 (`b_ex = -b_P521 mod p`) | exit 0, 0 warnings | pass / non-null | `1` / `1` (off-curve) | `0` / `0` (`p521_ge_is_valid_var(ge)`) |
| `17` | exit 0, 0 warnings | exit 0, 17 lines (4 pts) | 0 / 4 (CM curve) | exit 0, 0 warnings | pass / non-null | `1` / `1` (off-curve) | `0` / `0` (`p521_ge_is_valid_var(ge)`) |
| `61` | exit 0, 0 warnings | exit 0, 17 lines (4 pts) | 0 / 4 (CM curve) | exit 0, 0 warnings | pass / non-null | `1` / `1` (off-curve) | `0` / `0` (`p521_ge_is_valid_var(ge)`) |

Additional cross-checks:
- Compiling `precompute_ecmult_gen.c` with `-DUSE_FORCE_WIDEMUL_INT64 -DEXHAUSTIVE_TEST_ORDER=7` (32-bit `21x25` backend) also succeeded with 0 warnings and produced byte-identical output to the 64-bit `9x58` backend.
- `p521_selftest_passes()` (`p521/src/p521_impl.h:89-118`) only checks `memcmp`, SHA-512, SHAKE256, and `p521_ge_is_valid_var(&p521_ge_const_g)` and never invokes `p521_ecmult_gen`, so startup self-testing passes despite the corrupted comb table.
- With the default illegal-argument callback, calling `secp521r1_ec_pubkey_serialize` on the returned `pk` aborts the process with `[libsecp256k1] illegal argument: p521_ge_is_valid_var(ge)`. With a non-aborting callback installed, `serialize` and `schnorrsig_sign` both invoke the illegal-argument callback and return `0`.
