---
id: "FND-373435"
type: "finding"
finding_type: "vector-gap"
title: "Wayscript Test Vectors omits negative SHRINCS context cases for empty and bitcoin/tapscript"
summary: "bip-wayscript.md L191 and L475-480 require SHRINCS ctx 'bitcoin0' and reject other contexts including empty, yet Test Vectors (L301-313) requires no negative ctx='' or Hashstone 'bitcoin/tapscript' cases. Hardcoded wrong-context, fallback, or single-path verifiers escape."
targets:
  - "SPC-waystone-pr1-sighash"
  - "SPC-waystone-pr1-script-exec-budget"
baseline: "R4"
task: "TASK-167436"
lease: "LSE-426607"
claim: "Under bip-wayscript.md lines 191 and 475-480, SHRINCS verification requires the 8-byte ASCII context 'bitcoin0' (62 69 74 63 6f 69 6e 30) and rejects valid BIP 363 signatures made under any other context over the same message m_n, yet Test Vectors (lines 301-313) omits any required negative vector rejecting valid BIP 363 signatures over m_n created with empty ctx '' (used by shrincsnet/bitcoin-dev) or 17-byte ctx 'bitcoin/tapscript' (used by Hashstone leaf 0xc2), leaving hardcoded wrong-context, fallback/dual-accept, and single-path (stateful vs stateless) context-binding defects undetected."
evidence: "Clean-room Python verification (python3 -I, stdlib hashlib only; 40/40 PASS) verified all 6 pinned git blob SHA-1s, exact line anchors in bip-wayscript.md (blob bbe36819, 663L), bip-tapscript-c2.md (5d3b3e86), bip-0363.md (66d8e87f), bip-0363/impl/shrincs.py (f689306a), bitcoin-dev src/script/interpreter.cpp (2f398930), and Hashstone src/script/interpreter.cpp (49112ff9), confirmed 0/8 Test Vectors bullets (L301-313) mention SHRINCS, bitcoin0, or context, proved distinct BIP 363 H_msg_sl and H_msg_sf digests across ctx in {b'bitcoin0', b'', b'bitcoin/tapscript'} on 0x40 m_1 and 0x43 m_3, and demonstrated 6 defective verifier mutants separated only by negative wrong-context vectors on both stateful and stateless paths."
claimed_severity: "informational"
severity_argument: "Matches policy/severity.yaml (severity-4) row `informational`: a concrete, actionable test-coverage defect in a pinned upstream specification draft (bip-wayscript.md Test Vectors, L301-313) that leaves a specified consensus rejection rule (L191, L475-480) untested. Consistent with accepted Wayscript Test Vectors vector-gap precedents (FND-357790, FND-357811, FND-358091, FND-365036, FND-371108, FND-371812, FND-372032); the normative rule at L191/L475-480 is unambiguous and no reference implementation exists at this pin (Reference Implementation is TK, L297-299)."
finder_confidence: 0.96
assumptions:
  - "Evaluated at PIN-EXT-ext-waystone-pr1-wayscript (BitcoinWaystone/bips commit 411ae09456b249a0410ce0a06d2600cd4137f228, bip-wayscript.md blob bbe36819e707c2c717e83e26086d982b05427224, 663 lines)."
  - "The Test Vectors section is marked TK with eight normative bullets ('Test vectors must include:'); this finding addresses an omission in that required checklist."
  - "Clean-room pure-Python verification (python3 -I, stdlib hashlib only); all pinned upstream files were inspected statically as data and never executed (Protocol F2)."
prior_art: "Checked existing Wayscript Test Vectors findings and SHRINCS context records. FND-372032 (accepted, informational) covers missing valid spends for key types 0x02-0x43 and three-stage TapCombine mutant separation on 0x43; even if valid 0x40-0x43 spends with ctx='bitcoin0' are added, positive spends alone cannot catch dual-accept/migration-fallback verifiers or single-path (stateful vs stateless) context-binding omissions, which require explicit negative vectors over m_n with ctx='' and Hashstone ctx='bitcoin/tapscript'. Distinct from FND-357790 (invalid hash_type), FND-357811 (empty unknown-key sigs), FND-358091 (0x01/0x81 self-annex), FND-365036 (wrong-length key_data), FND-371108 (sigops budget cliff), and FND-371812 (661B offset split). Builds on GRV-222923 and GRV-226990 (which confirmed the normative bitcoin0 context rule and BIP 363 framing hold) and contrasts GRV-129064 (which documented Hashstone's negative empty-ctx vector idx 16 and noted unpinned dual-accept risk)."
pins:
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    lines: "184-193"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L184-L193"
    symbol: "Step 1.3: sequential TapCombine m_1..m_n and shrincs_verify with 8-byte ASCII ctx bitcoin0"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    lines: "301-313"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L301-L313"
    symbol: "Test Vectors section (TK and 8 required bullets)"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    lines: "475-480"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L475-L480"
    symbol: "Footnote [^shrincs-ctx]: rejection of signatures under any other context including empty"
  - pin: "PIN-EXT-ext-hashstone-bips"
    path: "bip-tapscript-c2.md"
    lines: "221-222"
    blob: "5d3b3e8692ffc73f5a11abcc75c45c9cb4a6cd59"
    permalink: "https://github.com/bitcoin-hashstone/bips/blob/621d3bb8e3ccf8643a1313177a997361cb538d52/bip-tapscript-c2.md#L221-L222"
    symbol: "Hashstone leaf 0xc2 SHRINCS ctx: 17 ASCII bytes bitcoin/tapscript"
  - pin: "PIN-EXT-ext-bip363"
    path: "bip-0363.md"
    lines: "3338-3376"
    blob: "66d8e87fa73bf276adfb66582ab71f21ea414c38"
    permalink: "https://github.com/SHRINCS/bips/blob/19e39029f73ff8a1b096ec67798d8d9675955406/bip-0363.md#L3338-L3376"
    symbol: "BIP 363 shrincs_verify stateless (slh_dsa_verify) and stateful (bound_message) ctx framing"
  - pin: "PIN-EXT-ext-bip363"
    path: "bip-0363/impl/shrincs.py"
    lines: "1671-1966"
    blob: "f689306aeefdbe5c51a369e7f2bfc8ea143f0a76"
    permalink: "https://github.com/SHRINCS/bips/blob/19e39029f73ff8a1b096ec67798d8d9675955406/bip-0363/impl/shrincs.py#L1671-L1966"
    symbol: "slh_dsa_verify contextualized_msg (L1671) and shrincs_verify stateless/stateful paths (L1934-1966)"
  - pin: "PIN-R4-net-node"
    path: "src/script/interpreter.cpp"
    lines: "1872-1876"
    blob: "2f3989308d270872db9e1c869b9084d232eb8925"
    permalink: "https://github.com/shrincsnet/bitcoin-dev/blob/d8b78453361927175ce9c3c4465bd9294659f26a/src/script/interpreter.cpp#L1872-L1876"
    symbol: "GenericTransactionSignatureChecker::VerifyShrincsSignature passing empty ctx {}"
  - pin: "PIN-EXT-ext-hashstone-rest-r2"
    path: "src/script/interpreter.cpp"
    lines: "1824-1828"
    blob: "49112ff94aa1f95e4c4afdda35a0b3d1d7162330"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/50004e9dcfe7e6350e0bea4981dc7e67b986c1a2/src/script/interpreter.cpp#L1824-L1828"
    symbol: "GenericTransactionSignatureChecker::VerifyShrincsSignature passing 17-byte bitcoin/tapscript"
links:
  - type: "about"
    target: "SPC-waystone-pr1-sighash"
  - type: "about"
    target: "SPC-waystone-pr1-script-exec-budget"
  - type: "cites"
    target: "FND-372032"
    note: "FND-372032 covers missing positive valid spends for 0x02-0x43 and 3-stage TapCombine; this finding covers missing explicit negative SHRINCS context-rejection vectors (ctx='' and Hashstone 'bitcoin/tapscript') on both stateful and stateless paths, which positive spends alone cannot catch for fallback or single-path verifiers."
  - type: "cites"
    target: "FND-357790"
    note: "Accepted sibling vector-gap finding on bip-wayscript.md Test Vectors L301-313 (invalid hash_type)."
  - type: "cites"
    target: "GRV-222923"
    note: "Confirmed that Wayscript's fixed bitcoin0 context cryptographically separates off-chain SHRINCS signatures on both BIP 363 paths; this finding reports that Test Vectors L301-313 fails to require negative vectors enforcing that separation."
  - type: "cites"
    target: "GRV-226990"
    note: "Confirmed L191 specifies exact 8 ASCII bytes bitcoin0 (62 69 74 63 6f 69 6e 30) with no NUL terminator."
  - type: "cites"
    target: "GRV-129064"
    note: "Documented that Hashstone's bip-tapscript-c2/test-vectors.json includes a negative empty-ctx vector (idx 16) and noted that positive vectors alone leave dual-accept verifiers unpinned."
evidence_receipts:
  - claim: "bip-wayscript.md L191 mandates shrincs_verify with 8 ASCII bytes bitcoin0 (626974636f696e30) and L475-480 rejects other contexts including empty, while Test Vectors L301-313 (8 bullets) has 0 mentions of SHRINCS, shrincs_verify, bitcoin0, bitcoin/tapscript, ctx, or context."
    pin_index: 1
    method: "runner"
    result: "supports"
    limitations: "Static git-blob and token-census check on pinned bip-wayscript.md (blob bbe36819); Reference Implementation and vectors JSON are still TK."
  - claim: "Existing Bitcoin leaf-0xc2 SHRINCS implementations hardcode both omitted negative contexts: shrincsnet/bitcoin-dev src/script/interpreter.cpp L1875 passes empty ctx {}, and Hashstone bip-tapscript-c2.md L221-222 / interpreter.cpp L1826 passes 17 ASCII bytes bitcoin/tapscript."
    pin_index: 6
    method: "source"
    result: "supports"
    limitations: "Static inspection of pinned blobs 2f398930, 5d3b3e86, and 49112ff9; neither node binary was executed."
  - claim: "Clean-room BIP 363 H_msg_sl and H_msg_sf hashing confirms distinct digests across ctx in {b'bitcoin0', b'', b'bitcoin/tapscript'} on 0x40 m_1 and 0x43 m_3; 6 mutant verifiers show fallback and single-path bugs pass positive bitcoin0 spends and are caught only by negative vectors on both paths."
    pin_index: 4
    method: "runner"
    result: "supports"
    limitations: "Clean-room Python hashlib.sha256 framing and verifier-matrix model (40/40 PASS); upstream shrincs.py was read as data only (Protocol F2)."
follow_ups: []
authors:
  - 44824527
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
  guardrail_note: "none"
license: "MIT"
created: "2026-12-31"
updated: "2026-12-31"
---

## What the text says

In `bip-wayscript.md` (lines 184-192), each SHRINCS component is checked with `shrincs_verify(m_i, sig_i, ctx, pk_i)` using `ctx` equal to the 8 ASCII bytes `bitcoin0` (`62 69 74 63 6f 69 6e 30`). Footnote `[^shrincs-ctx]` (lines 475-480) states that a SHRINCS signature made with the same key under any other context, including the empty context, is invalid in a Wayscript check even over the same message.

## The issue

This finding concerns the Wayscript draft specification rather than the SHRINCS algorithm itself. The `Test Vectors` section (`bip-wayscript.md`, lines 301-313) lists eight required cases and includes a migration failure case for key type `0x01` (line 307), but never mentions SHRINCS, `bitcoin0`, or wrong-context rejection.

## Does it matter

Existing Bitcoin SHRINCS drafts pass an empty context (`bitcoin-dev`) or the 17-byte ASCII context `bitcoin/tapscript` (Hashstone leaf `0xc2`). Without required negative vectors over the same Wayscript message signed under empty context and `bitcoin/tapscript`, an implementation that hardcodes either context passes the entire checklist, and a verifier that falls back to either context or checks context on only one BIP 363 path passes even if positive `bitcoin0` spends are added.

## What would fix it

Add a required bullet to `Test Vectors` mandating negative cases in which valid BIP 363 signatures over the exact Wayscript digest, generated with empty context and with `bitcoin/tapscript` on both stateful and stateless paths, fail verification.

## Words I introduce

- *Hashstone*: the competing tapscript leaf version `0xc2` proposal (`bip-tapscript-c2.md`), which specifies the 17-byte ASCII SHRINCS context `bitcoin/tapscript`.
- *bitcoin-dev*: the SHRINCSNET node integration (`src/script/interpreter.cpp`), which passes an empty SHRINCS context.

---

## Detailed Technical Evidence

### 1. Normative Requirement vs. `Test Vectors` Checklist (`PIN-EXT-ext-waystone-pr1-wayscript`)

At `BitcoinWaystone/bips` commit `411ae09456b249a0410ce0a06d2600cd4137f228` (`bip-wayscript.md`, git blob `bbe36819e707c2c717e83e26086d982b05427224`, 663 lines):

- **Normative SHRINCS context (`L184-192`):** For any defined key type setting bit `0x40` (`0x40`, `0x41`, `0x42`, `0x43`), Step 1.3 computes `m_1 = m` (epoch `0x01` `TapSighash`) and `m_{i+1} = hash_TapCombine(m_i || sig_i)`, then calls BIP 363 `shrincs_verify(m_i, sig_i, ctx, pk_i)` with `ctx` equal to the 8 ASCII bytes `bitcoin0` (`62 69 74 63 6f 69 6e 30`, no NUL terminator).
- **Normative cross-context rejection (`L475-480`, `[^shrincs-ctx]`):** Explicitly states that a SHRINCS signature created with the same key under another context, including the empty context, is not valid in a Wayscript check even over the exact same message `m_n`.
- **Asymmetry in `Test Vectors` (`L301-313`):** The section begins `TK. Test vectors must include:` followed by 8 bullets (`L306-313`). Line 307 explicitly mandates negative cross-protocol migration cases for secp256k1 (`0x01` with no hash type byte or BIP 342 `key_version 0x00`), yet a case-insensitive whole-section census across `L301-313` confirms **0 occurrences** of `SHRINCS`, `shrincs_verify`, `bitcoin0`, `62 69 74 63 6f 69 6e 30`, `bitcoin/tapscript`, `ctx`, or `context`.

### 2. Real Competing Contexts Across Pinned Bitcoin Leaf-`0xc2` Designs

Both candidate negative contexts are literally implemented in pinned Bitcoin SHRINCS forks, making accidental carryover or migration-shim reuse realistic:

| Proposal / Implementation | Pinned Source | Context String | Length | BIP 363 Framing `0x00 \|\| len(ctx) \|\| ctx` (hex) |
|---|---|---|---|---|
| Wayscript (`0xc2`, `0x40`..`0x43`) | `PIN-EXT-ext-waystone-pr1-wayscript` `bip-wayscript.md` L191, L475-480 | `bitcoin0` | 8 B | `0008626974636f696e30` (10 B) |
| SHRINCSNET `bitcoin-dev` (`0xc2`) | `PIN-R4-net-node` `src/script/interpreter.cpp` L1872-1876 (`shrincs::Verify(msg, sig, {}, pubkey)`) | `""` (empty) | 0 B | `0000` (2 B) |
| Hashstone (`0xc2`) | `PIN-EXT-ext-hashstone-bips` `bip-tapscript-c2.md` L221-222; `PIN-EXT-ext-hashstone-rest-r2` `src/script/interpreter.cpp` L1824-1828 | `bitcoin/tapscript` | 17 B | `0011626974636f696e2f746170736372697074` (19 B) |

Notably, Hashstone's own `bip-tapscript-c2/test-vectors.json` includes a dedicated negative empty-context vector (`idx 16`, documented in `GRV-129064`), whereas Wayscript's required checklist omits both `""` and `"bitcoin/tapscript"`.

### 3. Why Explicit Negative Vectors on Both BIP 363 Paths Are Required (Distinct from `FND-372032`)

BIP 363 (`PIN-EXT-ext-bip363`, `bip-0363.md` L3338-3376; `bip-0363/impl/shrincs.py` L518-565, L1671, L1934-1966) frames `0x00 || len(ctx) || ctx` on **two separate verification code paths**:

1. **Stateless path (`indicator == 255`):** `shrincs_verify` (`shrincs.py:1936`) passes `ctx` into `slh_dsa_verify(sf_root + message, signature[1:], ctx, pk_seed, sl_root)`, which constructs `contextualized_msg = 0x00 || len(ctx) || ctx || sf_root || m_n` (`L1671`) and hashes it via `H_msg_sl` (`L518-536`).
2. **Stateful path (`0 <= indicator < 255`):** `shrincs_verify` (`shrincs.py:1962`, `bip-0363.md:3367`) constructs `bound_message = 0x00 || len(ctx) || ctx || sl_root || m_n` inline and hashes it via `H_msg_sf` (`L538-565`).

A clean-room verifier separation matrix shows why negative vectors over the exact Wayscript message `m_n` (`m_1` for `0x40`, `m_3 = hash_TapCombine(m_2 || sig_2)` for `0x43`) are strictly stronger than positive `bitcoin0` spends alone (the focus of `FND-372032`):

| Defective Verifier Mutant | Passes current `L301-313`? | Passes positive `bitcoin0` spends (`FND-372032`)? | Passes stateful-only negatives? | Caught by negative `''` + `'bitcoin/tapscript'` on stateful & stateless paths? |
|---|---|---|---|---|
| **M1:** Hardcodes `ctx = b""` (`bitcoin-dev` port) | **Yes** | No | No | **Yes** |
| **M2:** Hardcodes `ctx = b"bitcoin/tapscript"` (Hashstone port) | **Yes** | No | No | **Yes** |
| **M3:** Dual-accept fallback `{b"bitcoin0", b""}` | **Yes** | **Yes** | No | **Yes** |
| **M4:** Dual-accept fallback `{b"bitcoin0", b"bitcoin/tapscript"}` | **Yes** | **Yes** | No | **Yes** |
| **M5:** Binds `bitcoin0` stateless, accepts `b""` stateful | **Yes** | **Yes** | No | **Yes** |
| **M6:** Binds `bitcoin0` stateful, accepts `b"bitcoin/tapscript"` stateless | **Yes** | **Yes** | **Yes** | **Yes** |

### 4. Reproducible Clean-Room Verification (`python3 -I`, 40/40 PASS)

Ran an offline, stdlib-only (`hashlib`) Python 3 script (`verify_shrincs_ctx_vectors.py`, zero upstream code executed per Protocol F2). Key verified digests for synthetic `R = 0x11*16`, `pk_seed = 0x22*16`, `sl_root = 0x33*16`, `sf_root = 0x44*16`, `m_1 = hash_TapSighash(0x01 || 0xaa*64)`, `leaf_height = 254`, `leaf_index = 0`:

- `ctx = b"bitcoin0"` (`0008626974636f696e30`): `H_msg_sl = a14df67743a9bf89..`, `H_msg_sf = e29d88580edd145f..`
- `ctx = b""` (`0000`): `H_msg_sl = 231ca6ed6d432d38..`, `H_msg_sf = 6fb2ca4a8397ac77..`
- `ctx = b"bitcoin/tapscript"` (`0011626974636f696e2f746170736372697074`): `H_msg_sl = 09a809dac46aba55..`, `H_msg_sf = 4f43df5290b4abb5..`

All 3 contexts yield pairwise distinct 32-byte digests on both `H_msg_sl` and `H_msg_sf` for both `0x40` (`m_1`) and `0x43` (`m_3`), and all 40/40 blob, anchor, census, digest, and mutant-separation assertions passed.
