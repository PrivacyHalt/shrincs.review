---
id: "FND-145377"
type: "finding"
title: "bip-XXXX.md stateless signing count (1,707,229) and line 382 unit label diverge from shrincs.py"
summary: "bip-XXXX.md lists stateless signing as 1,707,229 compressions on average with message variance, but normative shrincs.py calls xmss_pubkey_from_sig on all 5 layers (constant 1,707,515 cached; 3,391,983 uncached). Line 382 also labels 133,326 compressions as hash invocations."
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
task: "TASK-031005"
lease: "LSE-165666"
finding_type: "discrepancy"
claimed_severity: "informational"
severity_argument: "Matches the informational row of policy/severity.yaml: a concrete, actionable specification-vs-implementation discrepancy in performance metrics and unit labels that can confuse implementers benchmarking against the normative reference code, with no security or consensus-validity impact."
claim: "Under the Performance section's stated assumptions (32-byte message, empty context), bip-XXXX.md (lines 155, 160, 382, 385) diverges from normative bip-XXXX/impl/shrincs.py in two concrete ways: (1) bip-XXXX.md reports stateless signing as an average of 1,707,229 SHA-256 compressions that varies slightly by message, taken from impl/meta/stateless_params.py lines 208-209 which omit xmss_pubkey_from_sig on the top layer (j = 4), whereas normative hypertree_sign (shrincs.py line 1159) calls xmss_pubkey_from_sig on all 5 layers, executing a strictly constant 1,707,515 compressions with midstate caching (+286 compressions; +286.122905 exact) and 3,391,983 without midstate caching (+1,684,754); and (2) bip-XXXX.md line 382 labels 133,326 (UXMSS depth-255 stateful signing) as 'hash invocations' (already fixed to 'SHA-256 compressions' in upstream SHRINCS.md line 382 at aba7b30), whereas actual sha256() invocations average 131,283 (-2,043). All other CONST compression figures match shrincs.py exactly once pk_seed and HMAC sk_prf midstate caching is assumed (not stated in Performance), and omitting +4 for zeros(4) in stateless_params.py line 203 causes 0 compression difference because 64 B and 68 B both take 2 SHA-256 blocks."
targets:
  - "SPC-performance"
  - "COD-bip-impl-r1-hypertree"
  - "COD-bip-impl-r1-tweaked-hashes"
assumptions:
  - "32-byte caller-supplied message and empty context (ctx = b''), matching bip-XXXX.md line 105."
  - "Exact FIPS 180-4 SHA-256 block count ceil((L + 9) / 64) evaluated both with and without pre-cached 64-byte pk_seed||zeros(48) and HMAC sk_prf ipad/opad midstates."
  - "Static inspection of commit-pinned blobs only; standalone offline Python arithmetic in evidence/verify_compression_counts.py (no upstream code executed)."
evidence: "Static inspection of bip-XXXX.md (PIN-R4-bip, blob 1269d9fa), bip-XXXX/impl/shrincs.py (PIN-R4-bip, blob 414ed01c), SHRINCS.md (PIN-R4-bip-src, blob 63d6e69c), and impl/meta/{__init__,common,stateful_params,stateless_params}.py (PIN-R4-bip-impl), cross-checked by standalone offline Python arithmetic in findings/FND-145377/evidence/verify_compression_counts.py."
finder_confidence: 0.99
prior_art: "Checked GRV-042937 (analyzed 1,707,229 variance in impl/meta/stateless_params.py assuming the omitted top-layer verify), GRV-089969 (verified post-midstate verification counts 255-509 and 467-2792), and GRV-041857 (computed cached vs uncached verification counts). This finding extends them by auditing every CONST START metric across keygen, signing, and verification against normative shrincs.py, establishing the +286 cached / +1,684,754 uncached stateless signing discrepancy, the zero-variance consequence of line 1159, the -2,043 invocation vs compression mismatch at bip-XXXX.md line 382, and the 0-block effect of the missing +4 in H_msg_sl."
pins:
  - pin: "PIN-R4-bip"
    path: "bip-XXXX.md"
    blob: "1269d9fabe800d835f1cec0a09066c6c3a4cb763"
    lines: "101-178"
    symbol: "Performance tables (verification, keygen, signing)"
    permalink: "https://github.com/SHRINCS/bips/blob/7bfbd444c4dd8b3899413509b4c0fec5a5c3a1de/bip-XXXX.md#L101-L178"
  - pin: "PIN-R4-bip"
    path: "bip-XXXX.md"
    blob: "1269d9fabe800d835f1cec0a09066c6c3a4cb763"
    lines: "380-386"
    symbol: "What about hardware wallets (133326 hash invocations, 1707229)"
    permalink: "https://github.com/SHRINCS/bips/blob/7bfbd444c4dd8b3899413509b4c0fec5a5c3a1de/bip-XXXX.md#L380-L386"
  - pin: "PIN-R4-bip"
    path: "bip-XXXX/impl/shrincs.py"
    blob: "414ed01cf03ab909cc4c3e1e248b890a33d9b04b"
    lines: "1156-1164"
    symbol: "hypertree_sign (unconditional xmss_pubkey_from_sig on all d=5 layers)"
    permalink: "https://github.com/SHRINCS/bips/blob/7bfbd444c4dd8b3899413509b4c0fec5a5c3a1de/bip-XXXX/impl/shrincs.py#L1156-L1164"
  - pin: "PIN-R4-bip-src"
    path: "SHRINCS.md"
    blob: "63d6e69c432cb5bc8dff6589069e332be7ff48c8"
    lines: "380-386"
    symbol: "SHRINCS.md L382 fix ('SHA-256 compressions')"
    permalink: "https://github.com/SHRINCS/shrincs-bip/blob/aba7b302fbd97059a52f06c3feb2acde9d3f56e0/SHRINCS.md#L380-L386"
  - pin: "PIN-R4-bip-impl"
    path: "impl/meta/stateless_params.py"
    blob: "6e3d4d0cd8d97ebdbac76b4baa942e643c795673"
    lines: "201-218"
    symbol: "StatelessParameterSet._metrics (sign_avg, H_msg_sl outer)"
    permalink: "https://github.com/SHRINCS/shrincs-bip/blob/aba7b302fbd97059a52f06c3feb2acde9d3f56e0/impl/meta/stateless_params.py#L201-L218"
  - pin: "PIN-R4-bip-impl"
    path: "impl/meta/stateful_params.py"
    blob: "e068dca0460b7ecc8f4a23d71c2a31e3a3c92747"
    lines: "102-169"
    symbol: "StatefulParameterSet (verify, uxmss/bxmss sign & keygen)"
    permalink: "https://github.com/SHRINCS/shrincs-bip/blob/aba7b302fbd97059a52f06c3feb2acde9d3f56e0/impl/meta/stateful_params.py#L102-L169"
evidence_receipts:
  - claim: "hypertree_sign calls xmss_pubkey_from_sig on all 5 layers, yielding a constant 1,707,515 cached (+286) and 3,391,983 uncached (+1,684,754) compressions."
    pin_index: 2
    method: "derivation"
    result: "supports"
    limitations: "Analytical FIPS 180-4 block accounting for 32-byte message and empty ctx; upstream shrincs.py was not executed."
    evidence_path: "findings/FND-145377/evidence/verify_compression_counts.py"
  - claim: "bip-XXXX.md L382 labels UXMSS_255_SIGN_COMPRESSIONS_AVG (133,326) as 'hash invocations', whereas average sha256() invocations are 131,283 (-2,043)."
    pin_index: 1
    method: "derivation"
    result: "supports"
    limitations: "Already corrected to 'SHA-256 compressions' in upstream SHRINCS.md L382 (aba7b30), but not yet re-rendered into bip-XXXX.md (7bfbd44)."
    evidence_path: "findings/FND-145377/evidence/verify_compression_counts.py"
  - claim: "Omitting +4 for zeros(4) in stateless_params.py L203 produces 0 compression difference because 64 B and 68 B both require 2 SHA-256 blocks."
    pin_index: 4
    method: "derivation"
    result: "supports"
    limitations: "Holds for current 16-byte R and pk_seed; would only diverge if outer pre-suffix length crossed 55 mod 64."
    evidence_path: "findings/FND-145377/evidence/verify_compression_counts.py"
links:
  - type: "about"
    target: "SPC-performance"
  - type: "about"
    target: "COD-bip-impl-r1-hypertree"
  - type: "about"
    target: "COD-bip-impl-r1-tweaked-hashes"
  - type: "cites"
    target: "GRV-042937"
    note: "Analyzed stateless signing variance in impl/meta/stateless_params.py; this finding shows normative shrincs.py eliminates that variance via top-layer xmss_pubkey_from_sig."
  - type: "cites"
    target: "GRV-089969"
    note: "Verified post-midstate verification counts (255-509, 467-2792); this finding extends the audit to all keygen and signing CONST metrics."
  - type: "cites"
    target: "GRV-041857"
    note: "Quantified cached vs uncached verification counts; this finding adds the exact cached and uncached counts for all keygen and signing metrics."
follow_ups: []
---

## What the text says

In `bip-XXXX.md`, lines 155, 160, and 385 state that stateless signing varies slightly from message to message and requires an average of 1,707,229 SHA-256 compressions. Line 382 states that stateful UXMSS signing at depth 255 requires about 133,326 hash invocations. Line 3369 names `bip-XXXX/impl/shrincs.py` as the normative source for the algorithms.

## The issue

The stateless signing count in `bip-XXXX.md` is generated by `impl/meta/stateless_params.py`, lines 208–209, which skip `xmss_pubkey_from_sig` on the top hypertree layer. Normative `hypertree_sign` in `bip-XXXX/impl/shrincs.py`, line 1159, calls `xmss_pubkey_from_sig` on all five layers and discards the top-layer result. Even with cached `pk_seed` and HMAC `sk_prf` midstates, `shrincs.py` executes a constant 1,707,515 SHA-256 compressions (+286 above 1,707,229) with zero message-dependent variance. Without midstate caching, `shrincs.py` executes 3,391,983 compressions. Separately, `bip-XXXX.md`, line 382 calls 133,326 "hash invocations" rather than SHA-256 compressions; actual SHA-256 invocations average 131,283 (2,043 fewer).

## Does it matter

Security and signature validity are unaffected. However, implementers who instrument the normative reference code to validate their own SHA-256 compression counters will observe constant stateless signing work, a +286 cached (or ~1.99x uncached) offset, and a unit mismatch at line 382.

## What would fix it

Guard `xmss_pubkey_from_sig` in `hypertree_sign` with `if j < SPHX_LAYER_COUNT - 1:` (matching FIPS-205 Algorithm 12), re-render `bip-XXXX.md` line 382 from `SHRINCS.md` ("SHA-256 compressions"), add `+ 4` for `zeros(4)` in `stateless_params.py` line 203, and state in Performance that tables assume cached `pk_seed` and HMAC `sk_prf` midstates.

## Words I introduce

None.

---

## Detailed Analysis

### 1. Per-primitive SHA-256 compression and invocation table

For a 32-byte caller-supplied message and empty context (`ctx = b""`, per `bip-XXXX.md` line 105), both `slh_dsa_sign`/`slh_dsa_verify` (via `shrincs_sign` L1857 / `shrincs_verify` L1935) and stateful `shrincs_sign`/`shrincs_verify` (L1864 / L1961) construct a 50-byte message input (`0x00 || 0x00 || root (16 B) || msg (32 B)`).

Every tweaked hash (`F`, `H`, `PRF`, `H_grind`, `T_k`, `T_sf`, `T_sl`) prepends a 64-byte block `pk_seed (16 B) || zeros(48)`. Every `hmac_sha256` call (`PRF_msg_sl`, `PRF_msg_sf`) prepends a 64-byte `ipad ^ key` block to its inner hash and a 64-byte `opad ^ key` block to its outer hash. Using exact FIPS 180-4 block counts `ceil((L + 9) / 64)`:

| Primitive | Post-midstate bytes | Cached compressions | Uncached compressions | Uncached delta | `sha256()` invocations |
|---|---:|---:|---:|---:|---:|
| `F` (`shrincs.py` L462) | 22 + 16 = 38 | 1 | 2 | +1 | 1 |
| `H` (`shrincs.py` L478) | 22 + 32 = 54 | 1 | 2 | +1 | 1 |
| `PRF` (`shrincs.py` L513) | 22 + 16 = 38 | 1 | 2 | +1 | 1 |
| `H_grind` (`shrincs.py` L495) | 10 + 32 + 8 + 2 = 52 | 1 | 2 | +1 | 1 |
| `T_k` (`shrincs.py` L446) | 22 + 160 = 182 | 3 | 4 | +1 | 1 |
| `T_sf` (`shrincs.py` L430) | 22 + 512 = 534 | 9 | 10 | +1 | 1 |
| `T_sl` (`shrincs.py` L414) | 22 + 560 = 582 | 10 | 11 | +1 | 1 |
| `H_msg_sl` (`shrincs.py` L533) | inner 98, outer 68 | 2 + 2 = 4 | 4 | +0 | 2 |
| `H_msg_sf` (`shrincs.py` L561) | inner 107, outer 73 | 2 + 2 = 4 | 4 | +0 | 2 |
| `PRF_msg_sl` (`shrincs.py` L581) | inner 66, outer 32 | 2 + 1 = 3 | 3 + 2 = 5 | +2 | 2 |
| `PRF_msg_sf` (`shrincs.py` L606) | inner 75, outer 32 | 2 + 1 = 3 | 3 + 2 = 5 | +2 | 2 |

#### Effect of omitting `+ 4` (`zeros(4)`) in `impl/meta/stateless_params.py` line 203

`H_msg_sl` outer (`shrincs.py` L533) hashes `R (16) || pk_seed (16) || inner (32) || zeros(4)` = 68 bytes. `impl/meta/stateless_params.py` L203 writes `sha256_compressions(16 + 16 + 32)` = `sha256_compressions(64)`. Because FIPS 180-4 padding appends at least 9 bytes (`0x80` + 64-bit length), `ceil((64 + 9) / 64) = 2` and `ceil((68 + 9) / 64) = 2`. Thus the missing `+ 4` introduces **0 compressions** of error at the current parameters (though it is a latent formula bug if input lengths ever changed).

---

### 2. Stateless signing: top-layer `xmss_pubkey_from_sig` discrepancy

In `impl/meta/stateless_params.py` L201–210:
- `sign_avg` sums `H_msg_sl (4) + PRF_msg_sl (3) + 10 * (3 * 2^13 - 1) + T_k (3) + 4 * (xmss_sign_avg + xmss_verify_avg) + xmss_sign_avg` = `1,707,228.877095...`, rounded to **`1,707,229`** (`STATELESS_SIGN_COMPRESSIONS_AVG`, embedded at `bip-XXXX.md` L160 and L385).
- Because the top layer (`j = 4`) skips `xmss_verify_avg`, the meta model varies slightly with the top-layer WOTS-TW chain sum `T in [15, 480]` (mean `257.877095`), giving a range of `1,706,986` to `1,707,451` (confirming `GRV-042937`).

In normative `bip-XXXX/impl/shrincs.py` L1157–1162 (`hypertree_sign`):
- The loop runs `for j in range(SPHX_LAYER_COUNT):` (`j = 0, 1, 2, 3, 4`) and unconditionally executes `message = xmss_pubkey_from_sig(leaf_index, layer_sig, message, pk_seed, j, tree_index)` on all 5 layers, discarding `message` after `j = 4`.
- On every layer, `xmss_sign` walks chain `i` for `idx[i]` steps and `xmss_pubkey_from_sig` walks the remaining `15 - idx[i]` steps, so each layer executes a **constant** `512 * 35` `PRF` calls, `512 * 35 * 15` `F` calls, `512` `T_sl` calls, and `511` `H` calls — completely independent of the message.
- Total for normative `shrincs.py` stateless signing:
  - **With midstate caching:** exactly **`1,707,515`** compressions (constant; **`+286`** above `1,707,229`, exact `+286.122905`, which is `xmss_verify_avg = 267.122905 + 10 + 9`).
  - **Without midstate caching (literal `shrincs.py` execution):** exactly **`3,391,983`** compressions (constant; **`+1,684,754`** above `1,707,229`, or `1.9868x`).
  - **`sha256()` invocations:** exactly **`1,684,470`** (constant).
- Note on `SHRINCS_SL_SIGN_COMPRESSIONS_REDUCTION_PERCENT` (`bip-XXXX.md` L186): `round(100 * (1 - 1707515 / 2218200))` = `round(23.0225%)` = **`23%`**, so the rounded percentage vs SLH-DSA-SHA2-128s does not change.

---

### 3. Complete audit of every `CONST START` compression metric in `bip-XXXX.md`

Every `CONST START` compression constant in `bip-XXXX.md` (lines 114–115, 138–145, 160–168, 295–296, 382–385) is compared below against normative `bip-XXXX/impl/shrincs.py` both **with** and **without** `pk_seed` / HMAC `sk_prf` midstate caching, alongside exact `sha256()` invocation counts:

#### Verification (`bip-XXXX.md` L114–115, L295–296)

| Constant / Case | `bip-XXXX.md` (`impl/meta`) | `shrincs.py` (cached) | Cached delta | `shrincs.py` (uncached) | Uncached delta | `sha256()` invocations |
|---|---:|---:|---:|---:|---:|---:|
| `STATEFUL_VERIFY_COMPRESSIONS_MIN` (depth 1) | 255 | 255 | 0 | 498 | +243 (1.95x) | 245 |
| `STATEFUL_VERIFY_COMPRESSIONS_MAX` (depth 255) | 509 | 509 | 0 | 1,006 | +497 (1.98x) | 499 |
| `STATELESS_VERIFY_COMPRESSIONS_MIN` | 467 | 467 | 0 | 883 | +416 (1.89x) | 418 |
| `STATELESS_VERIFY_COMPRESSIONS_MAX` | 2,792 | 2,792 | 0 | 5,533 | +2,741 (1.98x) | 2,743 |

#### Key Generation (`bip-XXXX.md` L138–145, L383)

| Constant / Case | `bip-XXXX.md` (`impl/meta`) | `shrincs.py` (cached) | Cached delta | `shrincs.py` (uncached) | Uncached delta | `sha256()` invocations |
|---|---:|---:|---:|---:|---:|---:|
| `STATELESS_KEYGEN_COMPRESSIONS` (internal) | 292,351 | 292,351 | 0 | 580,094 | +287,743 (1.98x) | 287,743 |
| `UXMSS_255_KEYGEN_COMPRESSIONS_STATEFUL_ONLY` (L383) | 133,631 | 133,631 | 0 | 265,214 | +131,583 (1.98x) | 131,583 |
| `UXMSS_31_KEYGEN_COMPRESSIONS` | 309,054 | 309,054 | 0 | 613,244 | +304,190 (1.98x) | 304,190 |
| `UXMSS_255_KEYGEN_COMPRESSIONS` | 425,982 | 425,982 | 0 | 845,308 | +419,326 (1.98x) | 419,326 |
| `BXMSS_5_KEYGEN_COMPRESSIONS` | 309,054 | 309,054 | 0 | 613,244 | +304,190 (1.98x) | 304,190 |
| `BXMSS_8_KEYGEN_COMPRESSIONS` | 425,982 | 425,982 | 0 | 845,308 | +419,326 (1.98x) | 419,326 |
| `BXMSS_10_KEYGEN_COMPRESSIONS` | 826,878 | 826,878 | 0 | 1,640,956 | +814,078 (1.98x) | 814,078 |
| `BXMSS_12_KEYGEN_COMPRESSIONS` | 2,430,462 | 2,430,462 | 0 | 4,823,548 | +2,393,086 (1.98x) | 2,393,086 |
| `BXMSS_16_KEYGEN_COMPRESSIONS` | 34,502,142 | 34,502,142 | 0 | 68,475,388 | +33,973,246 (1.98x) | 33,973,246 |
| `BXMSS_20_KEYGEN_COMPRESSIONS` | 547,649,022 | 547,649,022 | 0 | 1,086,904,828 | +539,255,806 (1.98x) | 539,255,806 |

#### Signing (`bip-XXXX.md` L160–168, L382, L385)

| Constant / Case | `bip-XXXX.md` (`impl/meta`) | `shrincs.py` (cached) | Cached delta | `shrincs.py` (uncached) | Uncached delta | `sha256()` invocations |
|---|---:|---:|---:|---:|---:|---:|
| `STATELESS_SIGN_COMPRESSIONS_AVG` | 1,707,229 | **1,707,515** (const) | **+286** | **3,391,983** (const) | **+1,684,754** (1.99x) | 1,684,470 (const) |
| `UXMSS_31_SIGN_COMPRESSIONS_AVG` | 16,510 | 16,510.21 (16,510) | 0 | 32,767.41 (32,767) | +16,257 (1.98x) | 16,259.21 (16,259) |
| `UXMSS_255_SIGN_COMPRESSIONS_AVG` | 133,326\* | 133,326.18 (133,326) | 0 | 264,607.36 (264,607) | +131,281 (1.98x) | **131,283.18 (131,283)** |
| `BXMSS_5_SIGN_COMPRESSIONS_AVG` | 16,522 | 16,521.68 (16,522) | 0 | 32,790.35 (32,790) | +16,268 (1.98x) | 16,270.68 (16,271) |
| `BXMSS_8_SIGN_COMPRESSIONS_AVG` | 133,447 | 133,446.68 (133,447) | 0 | 264,848.35 (264,848) | +131,401 (1.98x) | 131,403.68 (131,404) |
| `BXMSS_10_SIGN_COMPRESSIONS_AVG` | 534,341 | 534,340.68 (534,341) | 0 | 1,060,492.35 (1,060,492) | +526,151 (1.98x) | 526,153.68 (526,154) |
| `BXMSS_12_SIGN_COMPRESSIONS_AVG` | 2,137,923 | 2,137,922.68 (2,137,923) | 0 | 4,243,080.35 (4,243,080) | +2,105,157 (1.98x) | 2,105,159.68 (2,105,160) |
| `BXMSS_16_SIGN_COMPRESSIONS_AVG` | 34,209,599 | 34,209,598.68 (34,209,599) | 0 | 67,894,912.35 (67,894,912) | +33,685,313 (1.98x) | 33,685,315.68 (33,685,316) |
| `BXMSS_20_SIGN_COMPRESSIONS_AVG` | 547,356,475 | 547,356,474.68 (547,356,475) | 0 | 1,086,324,344.35 (1,086,324,344) | +538,967,869 (1.98x) | 538,967,871.68 (538,967,872) |

\*At `bip-XXXX.md` L382 (`PIN-R4-bip`, commit `7bfbd444`), `133326` is labeled `"hash invocations"`, which is 2,043 higher than the actual average of `131,283` `sha256()` invocations (`255 * 8 = 2,040` from `T_sf` taking 9 post-midstate compressions per invocation, `+2` from `H_msg_sf`, `+1` from cached `PRF_msg_sf`). Upstream `SHRINCS.md` L382 (`PIN-R4-bip-src`, commit `aba7b302`) already fixes the label to `"SHA-256 compressions"`.

### 4. Reproducibility

Run the standalone offline verification script (Python 3 standard library only, no upstream imports):

```sh
python3 -I findings/FND-145377/evidence/verify_compression_counts.py
```
