---
id: "FND-363651"
type: "finding"
title: "Secp521r1Schnorr.v total definitions silently accept out-of-domain inputs despite lines 27-28"
summary: "Secp521r1Schnorr.v lines 9-11 give bip-schnorr-secp521r1.md precedence and lines 27-28 state that inputs violating the BIP's input requirements fail, yet xSHA256, scalar_to_bytes, sig_to_bytes, point_to_bytes, cxof_shake128, and BatchVerify return total outputs on out-of-domain inputs."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
  subagents: []
created: "2026-12-31"
updated: "2026-12-31"
license: "MIT"
baseline: "R4"
task: "TASK-168502"
lease: "LSE-415339"
finding_type: "discrepancy"
claimed_severity: "low"
severity_argument: >-
  Fits the low row of policy/severity.yaml: a concrete specification-to-formalism
  deviation with no plausible path to breaking single-signer unforgeability or
  secrecy under default Sign, PubKey, and Verify, which keep internal helper
  calls within valid domains on valid 0..255 byte lists. However,
  Secp521r1Schnorr.v lines 6-7 invite mechanized implementation and property
  proofs against its definitions, lines 9-11 state that bip-schnorr-secp521r1.md
  takes precedence on differences, and lines 27-28 explicitly claim that inputs
  violating the BIP's input requirements make the algorithms fail. Six exported
  algorithms (xSHA256, scalar_to_bytes, sig_to_bytes, point_to_bytes,
  cxof_shake128, and BatchVerify) violate that contract even on valid 0..255
  byte lists and non-negative integers, while Equivalence.v and Fast.v state
  unconditional all-input equalities with no exported domain-validity
  predicates. An implementation matching the prose BIP and reference.py by
  rejecting out-of-domain inputs cannot satisfy an unconditional refinement
  theorem against Secp521r1Schnorr.v, whereas unconditional refinement transfers
  silent wraparound and aliasing that contradict the prose BIP.
claim: >-
  In BitcoinWaystone/bips at commit 4e6529a7e412a38498730c7822c78ea8332fe367
  (PIN-EXT-ext-waystone-pr3-secp521r1), bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v
  lines 9-11 state that bip-schnorr-secp521r1.md takes precedence wherever the
  two differ, and lines 27-28 state that inputs violating the BIP's input
  requirements make the algorithms fail. Contrary to lines 27-28, even when
  restricted to valid 0..255 byte lists and non-negative Z integers (the valid
  domain stated at lines 20-22, and the exact image of Lean's ByteArray and Nat
  under Equivalence.v lines 37-53), xSHA256 (L423-426), scalar_to_bytes
  (L443-444), sig_to_bytes (L446-449), point_to_bytes (L435-441), cxof_shake128
  (L544-545), and BatchVerify (L570-577) do not fail on BIP input-requirement
  violations: xSHA256 returns [] for l=0 and silently wraps len(x) and block
  index i modulo 2^32 (violating BIP L88-90 and reference.py L154-155);
  scalar_to_bytes emits signature header 0x18 for s=2^521 and aliases s=2^526+1
  identically to s=1 (violating BIP L141 and reference.py L94); sig_to_bytes
  similarly aliases s=2^526+1 to s=1; point_to_bytes maps unreduced off-curve
  affine (2^521) 0 to 0x0a||0^65 which point_from_bytes decodes to the valid
  curve point (0, y_odd) despite L29-32 only addressing infinity; cxof_shake128
  clamps 167 - len(tag) to 0 and wraps len(tag) mod 256, producing an exact
  SHAKE128 input collision between (tag1, []) with len(tag1)=257 and (tag2, x2)
  with len(tag2)=1, len(x2)=90 (violating BIP L265 and reference.py L231-232);
  and BatchVerify omits the BIP L304 randomizer bound 0 <= a_i < 2^128,
  returning true on invalid second signatures for non-negative a_2=n (and
  negative a_2=-1 with s_2=0). In addition, SecKeyGen (L487-489) checks
  (d =? 0) || (d >=? n) rather than (d <=? 0) || (d >=? n), returning Some with
  invalid header 0x0c on d=-1, and cSHAKE128 (L278-287) diverges from
  SP 800-185 Section 3 on empty N and S as noted in its comment. Because
  Secp521r1Schnorr.v exports no input-validity predicates and both
  Equivalence.v (L27-28, L91-130, L217-220) and Fast.v (L8-9, L547-585) prove
  unconditional all-input equalities, mechanized implementation or property
  proofs that target these Rocq definitions without explicit domain hypotheses
  diverge from the prose BIP that lines 9-11 declare authoritative.
targets:
  - "SPC-waystone-pr3-rocq-spec-equiv"
assumptions:
  - "Read-only inspection of BitcoinWaystone/bips at pinned commit 4e6529a7e412a38498730c7822c78ea8332fe367 (verified git blob SHA-1s matching PIN-EXT-ext-waystone-pr3-secp521r1)."
  - "All counterexamples for xSHA256, scalar_to_bytes, sig_to_bytes, point_to_bytes, cxof_shake128, and BatchVerify with a_2=n lie inside valid 0..255 byte lists and non-negative Z (the exact valid domain of Secp521r1Schnorr.v L20-22 and Lean's ByteArray/Nat in Secp521r1Schnorr.lean and Equivalence.v); the negative-Z cases (SecKeyGen (-1) and BatchVerify with a_2=-1) are noted separately as Z-domain traps outside L20-22."
  - "Offline verification script mirrors the exact Rocq Z/list Z formulas in Python 3 with no network access and without executing any upstream Rocq, Lean, or Python code."
evidence: >-
  Source audit of Secp521r1Schnorr.v (blob aaf2c527dfb18a65ebb5b352f79c331d08886204),
  bip-schnorr-secp521r1.md (blob b80141c52cb872323be3912cfe3435a066ace341),
  Equivalence.v (blob 4adb8fc4dca2803f81ebda470964118651f259f8),
  Fast.v (blob e5b57923c1f3759df8f6654cfcceb2c570750a9f), and
  reference.py (blob f72163cf3874a793a030723451eb064e5e990e71) at commit
  4e6529a7e412a38498730c7822c78ea8332fe367. Reproducible offline Python 3
  verification of all six counterexample families is recorded in
  findings/FND-363651/evidence/verify_rocq_totalization.py and its captured run
  log findings/FND-363651/evidence/verify_rocq_totalization.txt (6/6 assertions
  pass).
evidence_receipts:
  - claim: "Secp521r1Schnorr.v L9-11 gives bip-schnorr-secp521r1.md precedence and L27-28 states BIP input violations fail, yet xSHA256, scalar_to_bytes, sig_to_bytes, point_to_bytes, cxof_shake128, and BatchVerify omit those checks."
    pin_index: 0
    method: "source"
    result: "supports"
    limitations: "Read-only source inspection of Secp521r1Schnorr.v at pinned commit 4e6529a7e412."
  - claim: "Offline Rocq-mirror script confirms xSHA256 wraps len/counter mod 2^32 (l=0->[]), scalar_to_bytes(2^526+1)=scalar_to_bytes(1), point_to_bytes(2^521,0) decodes, cxof_shake128 collides at len(tag)=257 vs 1, BatchVerify accepts invalid sig2 for a2=n/-1, and SecKeyGen(-1)=Some."
    pin_index: 0
    method: "runner"
    result: "supports"
    limitations: "Verified via an independent offline Python 3 mirror of the Rocq definitions (no upstream Rocq/Lean execution); exact correspondence to Secp521r1Schnorr.v verified line by line."
    evidence_path: "findings/FND-363651/evidence/verify_rocq_totalization.txt"
  - claim: "Equivalence.v L27-28, L91-130, L217-220 and Fast.v L8-9, L547-585 prove unconditional all-input equalities without input-validity hypotheses; Fast.v guards Jacobian paths with reduced P and falls back to point_add/point_mul on unreduced points."
    pin_index: 2
    method: "source"
    result: "supports"
    limitations: "Read-only source inspection of Equivalence.v and Fast.v at pinned commit 4e6529a7e412."
  - claim: "reference.py rejects len(msg) >= 2^32 in xsha256 (L154-155), asserts 0 <= s < n in scalar_to_bytes (L94), asserts customization != b'' in cshake128 (L203), and rejects len(tag_bytes) > 167 in cxof_shake128 (L231-232)."
    pin_index: 4
    method: "source"
    result: "supports"
    limitations: "Read-only source inspection of reference.py at pinned commit 4e6529a7e412."
finder_confidence: 0.93
prior_art: "Checked repository findings/ and graveyard/ with rg, queried MCP context_pack for SPC-waystone-pr3-rocq-spec-equiv, and ran duplicate_check on the finding title (duplicate: false). No prior accepted, in-review, or graveyard records exist on SPC-waystone-pr3-rocq-spec-equiv (0 breaks, 0 holds in knowledge_context). Related open campaign tasks on sibling targets include TASK-166658 (prose precedence clause between formal spec and reference.py on SPC-waystone-pr3-python-ref) and TASK-168516 (utf8 ASCII semantics at L109-110); neither covers the totalization contract at Secp521r1Schnorr.v L27-28 or the six out-of-domain algorithm discrepancies verified here."
pins:
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v"
    blob: "aaf2c527dfb18a65ebb5b352f79c331d08886204"
    lines: "1-577"
    symbol: "Secp521r1Schnorr.v precedence rule, totalization contract, and algorithm definitions"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v#L1-L577"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1.md"
    blob: "b80141c52cb872323be3912cfe3435a066ace341"
    lines: "62-342"
    symbol: "Normative algorithm input requirements and Formal Specifications section"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1.md#L62-L342"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.v"
    blob: "4adb8fc4dca2803f81ebda470964118651f259f8"
    lines: "25-221"
    symbol: "Unconditional all-input equivalence theorems"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.v#L25-L221"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/spec/rocq/Fast.v"
    blob: "e5b57923c1f3759df8f6654cfcceb2c570750a9f"
    lines: "545-585"
    symbol: "fast_point_add and fast_point_mul reduced-point fallback"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/spec/rocq/Fast.v#L545-L585"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/reference.py"
    blob: "f72163cf3874a793a030723451eb064e5e990e71"
    lines: "90-236"
    symbol: "Reference input-requirement checks in scalar_to_bytes, xsha256, cshake128, cxof_shake128"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/reference.py#L90-L236"
links:
  - type: "about"
    target: "SPC-waystone-pr3-rocq-spec-equiv"
  - type: "cites"
    target: "SPC-waystone-pr3-encodings-xsha256"
    note: "Normative input requirements for xSHA256 and point/scalar/signature encodings."
  - type: "cites"
    target: "SPC-waystone-pr3-sign-verify-batch"
    note: "Normative input requirements for Sign, alternative cXOFs, Verify, and BatchVerify."
  - type: "cites"
    target: "SPC-waystone-pr3-lean4-spec"
    note: "Lean 4 formal specification carries the same L19-20 claim and total helper definitions proved equal by Equivalence.v."
---

# Secp521r1Schnorr.v total definitions silently accept out-of-domain inputs despite lines 27-28

## What the text says

Secp521r1Schnorr.v, lines 6-11, states that its Rocq definitions are meant for proving implementations correct and proving scheme properties, while bip-schnorr-secp521r1.md takes precedence where they differ. Lines 27-28 state that inputs violating the BIP's input requirements make the algorithms fail.

## The issue

This finding is about the secp521r1 Schnorr Rocq specification in Secp521r1Schnorr.v, not SHRINCS. Even on valid byte lists and non-negative integers, xSHA256, scalar_to_bytes, sig_to_bytes, point_to_bytes, cxof_shake128, and BatchVerify do not fail when BIP input requirements are violated. Instead, xSHA256 silently wraps lengths and counters modulo 2^32 and returns empty bytes for output length 0; scalar_to_bytes and sig_to_bytes alias scalars modulo 2^526; point_to_bytes maps an out-of-range point to a valid encoding; cxof_shake128 collides for tags over 167 bytes; and BatchVerify accepts invalid signatures for randomizer n.

## Does it matter

Default Sign, PubKey, and Verify keep internal calls in range, so single-signer operations are unaffected. However, an implementation matching the BIP and reference.py by rejecting invalid inputs to xSHA256, scalar_to_bytes, or cxof_shake128 cannot satisfy an unconditional equality proof against Secp521r1Schnorr.v, while unconditional proofs against Rocq inherit silent wraparound that contradicts the BIP.

## What would fix it

Limit lines 27-28 to functions that return option or bool, export explicit input-validity predicates for total helpers and randomizers, or change xSHA256, cxof_shake128, and encoders to return option.

## Words I introduce

- alias: two distinct inputs mapping to the exact same output byte array.
- out-of-range: an integer or point coordinate outside the input range required by bip-schnorr-secp521r1.md.
- unconditional equality proof: a mechanized proof that two functions return equal outputs on every well-typed input without hypotheses restricting inputs to the BIP's stated domain.

## Detailed Analysis

### 1. Precedence clause and totalization contract

`bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v` states two overarching design contracts in its header comment (note that the prose precedence clause sits at lines 9-11; line 8 is blank):

1. **Proof target and prose precedence (lines 6-11):**
   - Lines 6-7: *"They are meant for proofs: implementations can be proven correct against them, and properties of the scheme can be proven about them."* (Mirrored in `bip-schnorr-secp521r1.md`, lines 336-337.)
   - Lines 9-11: *"The text of the BIP remains the actual specification of the scheme. This file is a translation of it, and where the two differ, the text takes precedence."*
2. **Totalization rules (lines 18-32):**
   - Lines 20-22 restrict intended inputs to lists of integers in `0..255` and non-negative integers `Z`.
   - Lines 27-28 state without qualification: *"Inputs that violate the BIP's input requirements, such as byte arrays of the wrong length, make the algorithms fail."*
   - Lines 29-32 document one explicit non-failing totalization: `point_to_bytes infinity` returns `0x09 || (int_to_bytes n 66).[1:66]`, *"which no decoding function accepts because n is not an X coordinate on the curve."*

### 2. Audit of totalized out-of-domain behaviors on valid `0..255` byte lists and non-negative `Z`

Even restricting strictly to the valid domain stated at lines 20-22 (`Forall (fun b => 0 <= b < 256)` and `0 <= z`, which is also the exact image of Lean's `ByteArray` and `Nat` proved in `Equivalence.v`, lines 37-53), six exported functions violate the contract at lines 27-28:

| Algorithm | BIP requirement (`bip-schnorr-secp521r1.md`) | `Secp521r1Schnorr.v` behavior | Reference (`reference.py`) | Verified out-of-domain consequence |
|---|---|---|---|---|
| `xSHA256` | L88-90: `len(x) < 2^32`, `l in 1..2^37` (L454: reusable by other standards) | L423-426: returns `list Z` (no `option`, no checks) | L154-155: raises `ValueError` for `len(msg) >= 2^32` | `l = 0` yields `[]`; `len(x) = 2^32` wraps `int_to_bytes (len x) 4` to `[0;0;0;0]` (breaking the prefix-free framing required by footnote `[^xsha256-security]`, L460-469); `l > 2^37` wraps block index `i = 2^32` to `0`, repeating block `v_0`. |
| `scalar_to_bytes` | L141: `s in 0..n-1` | L443-444: returns `list Z` (no `option`, no check) | L94: `assert 0 <= s < n` | `s = 2^521` emits header `16 + 4*2 = 24` (`0x18`, a signature header byte). `s = 2^526 + 1` wraps header `16 + 4*64 = 272 ≡ 16 (mod 256)` and produces bytes identical to `scalar_to_bytes 1`, which `scalar_from_bytes_nonzero_checked` decodes to `Some 1`. |
| `sig_to_bytes` | L147-148: `not is_infinite(R)`, `s in 0..n-1` | L446-449: returns `list Z` (no `option`, no check) | L97-100: inherits `scalar_to_bytes` and `point_to_bytes` assertions | Accepts `R = infinity` and `s >= n`; `sig_to_bytes G (2^526 + 1) = sig_to_bytes G 1`. |
| `point_to_bytes` | L70-72, L135: curve point with `x, y in 0..p-1`, `not is_infinite(P)` | L327-329, L435-441: unrefined `affine (x y : Z)`, returns `list Z` | L34-40, L90-91: asserts non-infinite `Point` | L29-32 only documents `infinity` as producing an un-decodable sentinel. For `affine (2^521) 0` (`x >= p`), `8 + 2*(0 .& 1) + (2^521 >> 520) = 10` (`0x0A`) and low 65 bytes are all `0`, which `point_from_bytes` accepts as the valid curve point `(0, y_odd)` where `y_odd^2 ≡ b (mod p)`. |
| `cxof_shake128` | L265: `len(tag) <= 167` (footnote `[^shake]` L591: injective tag framing) | L544-545: returns `list Z` (no check) | L231-232: raises `ValueError` for `len(tag_bytes) > 167` | `167 - len tag` clamps to `0` in `range` (`Z.to_nat`), and `len tag >= 256` wraps `int_to_bytes (len tag) 1` mod 256. Thus `tag1 = [0x41] ++ repeat 0 166 ++ repeat 0x58 90` (`len = 257`), `x1 = []` produces the exact same 258-byte SHAKE128 input (and identical digest `71f7b9c3d0d6ba9a...`) as `tag2 = [0x41]` (`len = 1`), `x2 = repeat 0x58 90`. |
| `BatchVerify` | L304: randomizers `a_2..u` in `0..2^128-1` | L570-577: checks list lengths only; no check on `a_i` | Not implemented in `reference.py` | For non-negative out-of-range `a_2 = n`, `n ⋅ R_2 = infinity`, `(n * e_2) ⋅ P_2 = infinity`, and `(n * s_2) ⋅ G = infinity`, so `BatchVerify` returns `true` for a batch whose second signature is invalid (`Verify pk2 m2 sig2 = false`). |

Two additional domain gaps exist outside the primary `0..255` / non-negative `Z` scope or in helper primitives:

- **Negative `Z` traps:** `SecKeyGen` (L487-489) checks `(d =? 0) || (d >=? n)` rather than `(d <=? 0) || (d >=? n)`, so `SecKeyGen (-1)` returns `Some ([0x0c] ++ repeat 0xff 65)` instead of `None`. In `BatchVerify`, a negative randomizer `a_2 = -1` collapses `point_mul (-1) R_2` and `point_mul (-e_2) P_2` to `infinity` (L406-410) while subtracting `s_2` from `s`, causing `BatchVerify` to return `true` for an invalid signature with `s_2 = 0`.
- **Documented `cSHAKE128` omission:** `cSHAKE128` (L278-287) omits the NIST SP 800-185 Section 3 fallback to `SHAKE128` when `N = []` and `S = []` (explicitly noted in L279-280, whereas `reference.py` L203 asserts `customization != b''`).
- **SHA-256 bit-length wrap:** `SHA256` (L169-176) wraps `8 * len x` modulo `2^64` in `int_to_bytes (8 * len x) 8` for messages `>= 2^61` bytes (outside FIPS 180-4's `< 2^64`-bit domain).
- **Converse over-restriction in `Sign_with` (L516-517):** `Sign_with` unconditionally checks `len m >=? 2^32 - 132` even for `cxof_cshake128` and `cxof_shake128`, whereas BIP footnote `[^message-size]` (L515) states that the `2^32 - 132` bound applies only to the default signing algorithm (`xSHA256`).

### 3. What DOES hold on valid domains (scope boundary)

On valid `0..255` byte lists and non-negative integers within the BIP's stated domains:
- `point_from_bytes`, `scalar_from_bytes_checked`, `scalar_from_bytes_nonzero_checked`, and `sig_from_bytes` enforce every length, header-byte, range, and curve check in the BIP.
- `PubKey`, `Verify` (for `len m < 2^61 - 196`), `SecKeyGen` (for `d >= 0`), and default `Sign` (`Sign_with xSHA256`) reject all invalid input lengths/keys and never invoke `xSHA256`, `point_to_bytes`, `scalar_to_bytes`, or `sig_to_bytes` outside their BIP domains.

### 4. Interaction with mechanized refinement and equivalence proofs

Because `Secp521r1Schnorr.v` exports no domain-validity predicates (`is_bytes`, `on_curve`, `valid_xSHA256_args`, `valid_randomizers`), both existing mechanized proofs in the repository quantify unconditionally over all inputs:

- `Equivalence.v` (lines 27-28, 91-130, 217-220) proves `xSHA256_eq`, `cSHAKE128_eq`, `cxof_shake128_eq`, `point_to_bytes_eq`, `scalar_to_bytes_eq`, `sig_to_bytes_eq`, and `BatchVerify_eq` *"for all Lean inputs, without any hypothesis on ranges or lengths."* This propagates the same out-of-domain total behaviors identically into `Secp521r1Schnorr.lean` (which makes the same claim at lines 19-20).
- `Fast.v` (lines 8-9, 547-585) proves `fast_point_add_eq` and `fast_point_mul_eq` unconditionally for all `Point` and `Z`, forcing `fast_point_add` and `fast_point_mul` to guard their Jacobian code with `if reduced P` and fall back to slow `point_add`/`point_mul` solely to match `Secp521r1Schnorr.v`'s behavior on unreduced `Point` values that the BIP leaves undefined.

This creates a two-sided trap under the prose precedence rule at lines 9-11:
1. **Conforming implementations blocked from unconditional refinement:** An implementation that conforms to the prose BIP and `reference.py` by failing on `xSHA256` (`len(x) >= 2^32`, `l = 0`, or `l > 2^37`), `scalar_to_bytes` (`s >= n`), `sig_to_bytes`, or `cxof_shake128` (`len(tag) > 167`) cannot be proved unconditionally equal to `Secp521r1Schnorr.v`; its proof must restrict equality to explicit domain preconditions that `Secp521r1Schnorr.v` does not define.
2. **Unconditional proofs diverge from the prose BIP:** Any implementation proved unconditionally equal to `Secp521r1Schnorr.v` on these helpers inherits silent wraparound/aliasing that violates the prose BIP, and any scheme-level soundness theorem about `BatchVerify` or `SecKeyGen` stated in Rocq without manual range hypotheses is falsified by `a_2 = n`, `a_2 = -1`, or `d = -1`.

### 5. Reproducible verification

Run `python3 findings/FND-363651/evidence/verify_rocq_totalization.py` (offline, standard library only; output captured in `findings/FND-363651/evidence/verify_rocq_totalization.txt`). All six counterexample assertions pass deterministically.
