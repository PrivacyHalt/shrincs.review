---
id: "FND-364919"
type: "finding"
title: "bip-wayscript.md omits component secret-key independence from its hybrid security condition"
summary: "bip-wayscript.md (lines 286-290, 460-468) states that a hybrid signature can be forged only if every component scheme can be forged provided hash_TapCombine is collision resistant, and lists one signer rule, but never states that component secret keys must be derived independently."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
created: "2026-12-31"
updated: "2026-12-31"
license: "MIT"
baseline: "R4"
task: "TASK-169482"
lease: "LSE-416615"
finding_type: "docs"
claim: >-
  bip-wayscript.md (lines 284-290 and 460-468) states that a hybrid signature
  (such as 0x43 combining secp256k1, secp521r1, and SHRINCS) can be forged only
  if every component scheme can be forged, listing collision resistance of
  hash_TapCombine as the sole stated precondition alongside one signer rule
  (never reusing a SHRINCS state counter). Nowhere in bip-wayscript.md (or its
  companion Waystone BIPs) is the equally necessary signer precondition stated:
  that component secret keys must be cryptographically independent, rather than
  sharing raw secret bytes, chaining from a live component scalar, or descending
  below an exported BIP 32 extended public key.
targets:
  - "SPC-waystone-pr1-key-types"
  - "SPC-waystone-pr1-hybrid-combiner"
  - "CON-bitcoin-waystone"
claimed_severity: "informational"
severity_argument: >-
  Informational row of policy/severity.yaml: a concrete, actionable
  documentation defect in a pinned upstream specification draft
  (PIN-EXT-ext-waystone-pr1-wayscript, explicitly in review scope) that can
  plausibly confuse a wallet implementer. Consensus verification rules are
  unaffected, and a careful wallet that already separates seeds at the root is
  safe; however, this is not trivial because bip-wayscript.md already includes
  a Security section stating hybrid preconditions and signer rules, and a
  single-seed wallet that reuses a raw 32-byte scalar across components or
  derives hybrid branches below an exported BIP 32 xpub loses hybrid
  unforgeability completely (and loses 132.50 bits of classical secp521r1
  margin). Conservative informational severity is claimed rather than medium
  (misuse hazard) or low, leaving any upward assessment to reviewers.
assumptions:
  - "A single-seed wallet (for example backed by one BIP 39 seed phrase) implements Wayscript hybrid keys such as 0x43 from bip-wayscript.md and its companion Waystone BIPs."
  - "An adversary can recover a weaker component secret key (for example secp256k1 via a future quantum computer or classical leak) and inspect on-chain 0x43 public keys (including the 16-byte SHRINCS pk_seed) or any exported BIP 32 account xpub."
evidence: >-
  Static sweep of all four commit-pinned BIP drafts with git blob SHA-1
  verification: bip-wayscript.md (663 lines, blob bbe36819), bip-waystone.md
  (276 lines, blob 5a058c6f), bip-schnorr-secp521r1.md (615 lines, blob
  b80141c5), and bip-0363.md (3513 lines, blob 66d8e87f). In bip-wayscript.md,
  case-insensitive sweeps return 0 occurrences of secret key, seed, key
  derivation, independence, hkdf, bip39, xprv, and xpub; bip32/hardened appear
  only at L34 (unhardened derivation motivation) and L650 (reference link),
  while Security (L284-290) lists only hash_TapCombine collision resistance and
  SHRINCS state-counter non-reuse. Confirmed with an offline standard-library
  Python script (findings/FND-364919/evidence/verify_0x43_key_independence.py)
  that reproduces BIP 32 TV1 byte-for-byte, computes exact Pollard-kangaroo
  margins (full secp521r1 2^260.3257 vs 2^127.8257 for zero-extended 32B d_k1,
  132.50-bit loss; 2^132.3257 for 521-bit d_p521 truncated to 256-bit d_k1,
  128.00-bit loss), and demonstrates end-to-end 0x43 TapCombine forgeries under
  three unsafe derivation regimes (shared raw 32B scalar, live d_k1 chained into
  HKDF, and separate hardened BIP 32 paths beneath an exported account xpub)
  versus isolation under root-level 64-byte-seed HKDF domain separation.
evidence_receipts:
  - claim: "bip-wayscript.md (663 lines, blob bbe36819) states hybrid unforgeability at L286-287 and L460-468 and one signer rule at L289-290, with 0 occurrences of secret key, seed, key derivation, independence, hkdf, bip39, xprv, or xpub."
    pin_index: 0
    method: "source"
    result: "supports"
    limitations: "Static read and term sweep across bip-wayscript.md plus companion pinned drafts bip-waystone.md, bip-schnorr-secp521r1.md, and bip-0363.md; does not cover unpinned external wallet drafts."
  - claim: "Under Wayscript 0x43 TapCombine, shared raw 32B scalars, live d_k1 chained into HKDF, and hardened BIP 32 paths below an exported xpub all allow full 0x43 forgery from a single secp256k1 break, and zero-extending d_k1 to d_p521 loses 132.50 classical bits."
    pin_index: 1
    method: "runner"
    result: "supports"
    limitations: "Offline Python script uses exact BIP 32, BIP 340, bip-schnorr-secp521r1 (xSHA256, 66B/131B), and hash_TapCombine, paired with a clean-room 48B (sk_seed, sk_prf, pk_seed) Winternitz model for the 0x40 SHRINCS component; quantum ECC recovery is simulated by revealing d_k1 or ancestor k_acct."
    evidence_path: "findings/FND-364919/evidence/verify_0x43_key_independence.py"
finder_confidence: 0.9
prior_art: >-
  Checked MCP context_pack, search, and duplicate_check across SPC-waystone-pr1-key-types,
  CON-bitcoin-waystone, and prior hybrid-key records. Prior records on the earlier
  shrincsnet/bitcoin-dev prototype doc/p2mr-pqc.md and bdk-dev established related
  principles: FND-002239 showed that BIP 32 hardened paths below an exported ancestor
  xpub lose quantum independence; FND-149003 was accepted unanimously as an
  informational docs finding when doc/p2mr-pqc.md omitted a key-reuse warning; and
  GRV-100010 and GRV-103355 analyzed placement and 0x03 derivation modes for
  doc/p2mr-pqc.md and bdk-dev. No prior finding or null result covers the new
  BitcoinWaystone/bips bip-wayscript.md draft or its 0x43 triple-hybrid Security
  section. duplicate_check on this finding's title returned duplicate=false
  (max similarity 0.241).
pins:
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "284-291"
    symbol: "Security"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L284-L291"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "116-143"
    symbol: "Key types"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L116-L143"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "460-474"
    symbol: "Rationale: sequential combining and single-signer hybrid keys"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L460-L474"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1.md"
    blob: "b80141c52cb872323be3912cfe3435a066ace341"
    lines: "191-200"
    symbol: "Secret Key Generation"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1.md#L191-L200"
  - pin: "PIN-EXT-ext-bip363"
    path: "bip-0363.md"
    blob: "66d8e87fa73bf276adfb66582ab71f21ea414c38"
    lines: "490-499"
    symbol: "Key Generation Inputs"
    permalink: "https://github.com/SHRINCS/bips/blob/19e39029f73ff8a1b096ec67798d8d9675955406/bip-0363.md#L490-L499"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "210-247"
    symbol: "Rationale: BIP 32 adaptation and xpub exposure"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L210-L247"
links:
  - type: "about"
    target: "SPC-waystone-pr1-key-types"
  - type: "about"
    target: "SPC-waystone-pr1-hybrid-combiner"
  - type: "about"
    target: "CON-bitcoin-waystone"
  - type: "cites"
    target: "FND-002239"
    note: "Shows hardened BIP 32 derivation below an exported ancestor xpub fails against a quantum secp256k1 break."
  - type: "cites"
    target: "FND-149003"
    note: "Unanimous informational docs finding precedent for omitting a key-reuse warning from a scheme specification."
  - type: "cites"
    target: "GRV-100010"
    note: "Evaluated placement of hybrid key-independence guidance on the earlier prototype doc/p2mr-pqc.md."
  - type: "cites"
    target: "GRV-103355"
    note: "Evaluated 0x03 hybrid derivation modes on the earlier prototype doc/p2mr-pqc.md and bdk-dev."
follow_ups: []
---

## What the text says

In `bip-wayscript.md`, lines 284-290 (Security) and lines 460-468 (Rationale), a hybrid signature can be forged only if every component scheme can be forged, provided `hash_TapCombine` is collision resistant. Lines 289-290 add one signer rule: never reuse a SHRINCS state counter. Key types (lines 118-135) define `0x43` as combining secp256k1, secp521r1, and SHRINCS.

## The issue

This is about the Wayscript specification, not the SHRINCS scheme itself. Nowhere in `bip-wayscript.md` (or its companion specifications) does the text state that hybrid unforgeability also requires independent component secret keys. The cited combining proof assumes independently generated component keys, yet the Security section states only `hash_TapCombine` collision resistance and state-counter non-reuse.

## Does it matter

Yes. If a single-seed wallet reuses a 32-byte secret across secp256k1 and SHRINCS, chains a live secp256k1 secret key into a hash for SHRINCS, or derives hybrid branches beneath an exported BIP 32 extended public key, breaking secp256k1 alone reveals the remaining secrets and forges `0x43`. Reusing a 32-byte secp256k1 scalar as a secp521r1 scalar also drops secp521r1 classical discrete-logarithm security by 132.5 bits.

## What would fix it

Add one signer requirement in `bip-wayscript.md` Security (lines 286-290): component secret keys of a hybrid key must be generated independently or derived from a root secret through distinct, domain-separated one-way functions before any elliptic-curve derivation, with non-overlapping full-width outputs, never sharing raw secret bytes or descending from an exported extended public key.

## Words I introduce

- **single-seed wallet**: a wallet whose keys are all derived deterministically from one master seed (such as a BIP 39 seed phrase); `bip-wayscript.md` mentions BIP 32 derivation at line 34 but does not use this term.
- **extended public key**: a BIP 32 `xpub` containing a public curve point and chain code; `bip-waystone.md` mentions `xpub` at line 238, while `bip-wayscript.md` does not.
- **classical discrete-logarithm security**: the work required by non-quantum algorithms such as Pollard-rho or Pollard-kangaroo to recover an elliptic-curve secret scalar from its public key.

## Detailed write-up

### 1. Specification audit and absence sweep

Read-only inspection of the four commit-pinned BIP drafts (every git blob SHA-1 verified locally against the pinned manifests):

| Pinned file | Commit | Git blob SHA-1 | Lines | Hybrid component secret-key independence stated? |
|---|---|---|---|---|
| `bip-wayscript.md` (`PIN-EXT-ext-waystone-pr1-wayscript`) | `411ae09456b2` | `bbe36819e707c2c717e83e26086d982b05427224` | 663 | **No.** `## Security` (L284–290) states only `hash_TapCombine` collision resistance and SHRINCS state-counter non-reuse. |
| `bip-waystone.md` (`PIN-EXT-ext-waystone-pr2-waystone`) | `e656aaba7c98` | `5a058c6f8b4cdf093ff60449e61e902018ba35cd` | 276 | **No.** Mentions BIP 32 adaptation to `secp521r1` (L213) and `xpub` sharing exposing public keys (L238, in the context of standalone `secp256k1` key hiding), but states no hybrid derivation rule. |
| `bip-schnorr-secp521r1.md` (`PIN-EXT-ext-waystone-pr3-secp521r1`) | `4e6529a7e412` | `b80141c52cb872323be3912cfe3435a066ace341` | 615 | **No.** Specifies `SecKeyGen()` over uniform 521-bit scalars (L191–200) and `xSHA256`/HKDF rationale (L95–96, L454–487), with zero mention of hybrid keys. |
| `bip-0363.md` (`PIN-EXT-ext-bip363`) | `19e39029f73f` | `66d8e87fa73bf276adfb66582ab71f21ea414c38` | 3513 | **No.** Requires a 48-byte random seed `(sk_seed, sk_prf, pk_seed)` (L492–498) and declines to define hybrids; 0 hits for BIP 32, BIP 39, or HKDF. |

Exhaustive case-insensitive term sweep of `bip-wayscript.md` (663 lines):
- `0` occurrences each of: `secret key`, `seed`, `key derivation`, `independence`, `hkdf`, `bip39`, `bip 39`, `xprv`, `xpub`, `mnemonic`.
- `bip32` / `hardened` / `private key`: only L34 (unhardened derivation motivation) and L650 (BIP 32 link).
- `independent`: only L472 (multi-party signers cannot sign hybrid parts independently) and L546 (large-element invariants hold independent of element storage).
- `domain separation`: only L68 and L103 (committing to the whole public key in `TapSighash` so signatures cannot be moved across keys).

Notice that `bip-wayscript.md` explicitly includes non-consensus signer and wallet guidance wherever hybrid or key-encoding hazards arise:
1. Key-type prefix omission warning (`L139–142`).
2. Single-signer rule for hybrid keys (`L81`, `L470–473`).
3. Hybrid SHRINCS state-counter non-reuse requirement (`L289–290`, `L482–487`).
4. Hybrid unforgeability claim with an explicit `provided ...` clause (`L286–287`, `L460–468`), citing `[BHMS17]` (Bindel et al., PQCrypto 2017) and `[Bird-of-Prey]`.

Because `[BHMS17]`'s strong nesting combiner theorem assumes independent component key generation `(pk_i, sk_i) <- KeyGen_i()`, omitting component secret-key independence from `L286–287` leaves the stated Security condition formally incomplete.

### 2. Why a single BIP 39 seed backing `0x43` requires strict root-level domain separation

For a `0x43` triple-hybrid public key (`147` bytes = `0x43 || pk_k1 (32B) || pk_p521 (66B) || pk_shrincs (48B)`, `bip-wayscript.md` L122–135, L568), each component requires distinct secret-key geometry:
- `0x01` (`secp256k1`, BIP 340): 32-byte scalar `d_k1` in `[1, n_k1 - 1]` (`n_k1 < 2^256`).
- `0x02` (`secp521r1`, `bip-schnorr-secp521r1.md` L191–200): 521-bit uniformly random scalar `d_p521` in `[1, n_p521 - 1]` (encoded in 66 bytes with header byte `0x10` or `0x14`).
- `0x40` (`SHRINCS`, `bip-0363.md` L492–498): 48-byte random seed split into `sk_seed` (16B, secret), `sk_prf` (16B, secret), and `pk_seed` (16B, published verbatim as the first 16 bytes of `pk_shrincs`, i.e., `pk_0x43[99:115]`).

Comparing all five single-BIP-39-seed derivation regimes (each verified end-to-end in `findings/FND-364919/evidence/verify_0x43_key_independence.py`):

| Regime | Construction from one 64B BIP 39 seed `S` | `secp256k1` break (`d_k1` recovered) | `secp521r1` classical ECDLP margin | Exported BIP 32 `xpub` + CRQC | `0x43` hybrid security holds? |
|---|---|---|---|---|---|
| **1. Shared raw 32B scalar** | `d_k1 = k`, `d_p521 = int(k)` (zero-extended), `shrincs_seed = k[0:16] \|\| k[16:32] \|\| pk_seed` | Recovers `d_p521` and `(sk_seed, sk_prf)` immediately; combines with on-chain `pk_seed = pk_0x43[99:115]` to **forge full `0x43`** | Drops from `2^260.33` to `2^127.83` (**-132.50 bits** via Pollard-kangaroo on `[1, n_k1)`) | Breaks all 3 | **FAILS completely** (also leaks `d_k1` verbatim on-chain if overlapped with `pk_seed`) |
| **2. Live `d_k1` chained into HKDF** | `d_k1 = k`, `d_p521 = HKDF("ws/p521", k)`, `shrincs_seed = HKDF("ws/shrincs", k)` | Recovering `d_k1 = k` computes `d_p521` and full 48B `shrincs_seed` in 2 HKDF calls (128/128 `pk_seed` bits match) -> **forges full `0x43`** | Full `2^260.33` ECDLP (seed brute force `2^256`) | Breaks all 3 | **FAILS completely** (distinct HKDF labels do NOT protect against reusing `k` as `d_k1`) |
| **3. Hardened BIP 32 paths under exported `xpub`** | `m/86'/0'/0'/1'`, `/2'`, `/3'` under exported account `xpub(m/86'/0'/0')` | Isolated if only leaf `d_k1` breaks | `2^260.33` if expanded to 521b (`2^256` seed space) | CRQC breaks `K_acct` -> recovers `k_acct`, combines with public `c_acct`, derives all 3 hardened paths -> **forges full `0x43`** (`FND-002239`) | **FAILS under CRQC** whenever any ancestor `xpub` above the fork is exported |
| **4. Shared 32B child `k` -> 3 distinct HKDFs (`k` never used raw)** | `d_k1 = HKDF("ws/0x01", k)`, `d_p521 = HKDF("ws/0x02", k, 66)`, `shrincs_seed = HKDF("ws/0x40", k, 48)` | Isolated (`2^256` cl. / `2^128` Q preimage barrier) | `2^260.33` curve ECDLP, but 32B input caps seed brute force at `2^256` | Breaks all 3 if `k` descends from an exported `xpub` (or if `k` itself leaks) | **Partial** (single point of failure on `k` or ancestor `xpub`; 4.33-bit seed cap vs `secp521r1`) |
| **5. Root-level domain-separated KDF from 64B BIP 39 seed `S`** | Distinct KDF/HKDF/`xSHA256` salts directly on `S` before any ECC BIP 32 key: BIP 32 `"Bitcoin seed"` for `0x01`, 66B uniform `secp521r1` root for `0x02`, 48B SHRINCS root for `0x40` | Isolated (`S` never enters `secp256k1` directly; `2^256`+ / `2^128` Q barrier) | Full `2^260.33` (`512`-bit master seed `S` -> uniform 521-bit scalar) | Exporting any `secp256k1` or `secp521r1` `xpub` gives zero path to `0x40` | **HOLDS** against classical and quantum ECC breaks |

Two quantitative margins highlighted by the script:
- **Zero-extending a 32-byte `secp256k1` scalar `d_k1` as `d_p521`:** generic classical Pollard-rho/kangaroo on full `secp521r1` takes `sqrt(pi * n_p521 / 4) = 2^260.3257` group operations; restricting `d_p521` to `[1, n_k1 - 1]` reduces Pollard-kangaroo to `sqrt(pi * n_k1 / 4) = 2^127.8257` — a **132.50-bit** classical loss that defeats `bip-wayscript.md` L40 and `[^curve-choice]` L337–338.
- **Truncating a 521-bit `d_p521` to 256 bits for `d_k1`:** if `d_k1` is recovered (e.g., via a `secp256k1` break or nonce leak), 256 bits of `d_p521` become known, leaving `521 - 256 = 265` unknown bits and reducing `secp521r1` Pollard-kangaroo to `sqrt(pi * 2^265 / 4) = 2^132.3257` — a **128.00-bit** loss.

### 3. Verifier observability and consensus boundary

Wayscript consensus verification (`bip-wayscript.md` L169–192) inspects only the public key byte lengths (`147` bytes for `0x43`) and component signature validity under `hash_TapCombine`; it cannot detect whether a wallet violated secret-key independence (unless raw secret bytes were erroneously copied into the public `pk_seed` slice). Therefore, the appropriate fix is a **non-consensus signer assumption / requirement** in `bip-wayscript.md` `## Security` (L284–290), directly parallel to the existing non-consensus SHRINCS state-counter rule at L289–290 and consistent with the placement analysis in `GRV-100010` and `FND-149003`.

### 4. Reproducible verification

Run offline with Python 3 standard library only:

```sh
python3 -I findings/FND-364919/evidence/verify_0x43_key_independence.py
```

Observed output:
- `[OK] BIP 32 TV1 (m, m/0', m/0'/1) matched byte-for-byte.`
- `[MATH] Full secp521r1 Pollard-rho/kangaroo : 2^260.3257`
- `[MATH] 32B d_k1 zero-extended as d_p521    : 2^127.8257 (loss: 132.50 bits)`
- `[MATH] 521b d_p521 truncated to 256b d_k1  : 2^132.3257 (loss: 128.00 bits)`
- `[REGIME 1] Shared raw 32B scalar: single secp256k1 break forged full 0x43 signature.`
- `[REGIME 2] Chained d_k1 -> HKDF(label, d_k1): single secp256k1 break forged full 0x43 signature.`
- `[REGIME 3] Separate hardened BIP 32 paths under exported xpub: CRQC forged full 0x43 signature.`
- `[REGIME 4] Shared 32B child -> 3 distinct HKDFs: isolates component breaks, but leaking k breaks all 3 and seed space <= 2^256.`
- `[REGIME 5] Root-level 64B-seed HKDF separation: valid 0x43 (147B pk, d_p521=520b); BIP 32 xpub/ECC breaks do not reach 0x40.`

### 5. Attribution

- `BitcoinWaystone/bips` (`bip-wayscript.md`) at commit `411ae09456b249a0410ce0a06d2600cd4137f228` (`PIN-EXT-ext-waystone-pr1-wayscript`), licensed under CC0-1.0 (read-only link-and-pin; no upstream code copied).
- `BitcoinWaystone/bips` (`bip-waystone.md`) at commit `e656aaba7c9838165a531de302e754f3c4307cac` (`PIN-EXT-ext-waystone-pr2-waystone`), licensed under CC0-1.0 OR MIT.
- `BitcoinWaystone/bips` (`bip-schnorr-secp521r1.md`) at commit `4e6529a7e412a38498730c7822c78ea8332fe367` (`PIN-EXT-ext-waystone-pr3-secp521r1`), licensed under CC0-1.0 OR MIT.
- `SHRINCS/bips` (`bip-0363.md`) at commit `19e39029f73ff8a1b096ec67798d8d9675955406` (`PIN-EXT-ext-bip363`), licensed under CC0-1.0 OR MIT.
