---
id: "FND-377090"
type: "finding"
title: "Waystone and Wayscript omit relay policy for 0xc2 item caps, leaf versions, key types, and annexes"
summary: "bip-waystone.md and bip-wayscript.md give no upgraded-node relay policy for four surfaces where Taproot defaults diverge: 0xc2 initial-item caps (up to 5,973 B), unmasked leaf versions (v != 0xc2, including 0xc0 and 0xc3), 249 unknown key types plus OP_SUCCESSx, and 0x50 annexes."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  subagents: []
  guardrail_encountered: false
  guardrail_note: "none"
created: "2026-12-31"
updated: "2026-12-31"
license: "MIT"
baseline: "R4"
task: "TASK-170606"
lease: "LSE-430629"
finding_type: "docs"
claimed_severity: "informational"
severity_argument: >-
  Informational under policy/severity.yaml (severity-4): a concrete, actionable
  documentation defect in pinned upstream specifications that can plausibly
  confuse node implementers about required mempool standardness invariants. Both
  bip-waystone.md and bip-wayscript.md are Layer: Consensus (soft fork) drafts
  following BIP 341 and BIP 342, which also omit a dedicated Policy /
  Standardness section, and no consensus bug or broken cryptographic property is
  claimed. However, this clears the non_actionable_trivial bar because Waystone
  and Wayscript introduce four concrete divergences from Taproot/Tapscript
  defaults (single-leaf 0xc2 item sizes up to 5,973 B vs Tapscript's 80 B and
  hashstone's 5,778 B cap, unmasked whole-byte leaf versions where 0xc3 & 0xfe
  == 0xc2, 249 first-byte unknown key types vs BIP 342 length-based unknowns,
  and omission of BIP 341 line 63's annex non-use warning). The specific
  SIGHASH_ANYONECANPAY annex malleability threat is already recorded at low in
  FND-364479, so informational is the right level for the broader policy
  documentation gap.
claim: >-
  In BitcoinWaystone/bips at commit e656aaba7c9838165a531de302e754f3c4307cac
  (bip-waystone.md, 276 lines) and commit
  411ae09456b249a0410ce0a06d2600cd4137f228 (bip-wayscript.md, 663 lines),
  neither draft includes a Policy / Standardness section or any upgraded-node
  mempool standardness guidance (bip-waystone.md L172 addresses only unupgraded
  nodes treating witness v2 as unknown; bip-wayscript.md contains zero relay or
  standardness mentions). Although BIP 341 and BIP 342 also omit a dedicated
  policy section, Waystone and Wayscript change four consensus surfaces such
  that naive reuse of Bitcoin Core's Taproot/Tapscript policy fails or diverges:
  (1) leaf version 0xc2 combines classical and SHRINCS signatures up to 5,973 B
  under a 6,000 B consensus initial-stack cap (bip-wayscript.md L122-126,
  L201-206, L501-504), exceeding Tapscript's 80 B cap (policy.h L58),
  bitcoin-dev's 197 B ECC cap (policy.h L137), and a SHRINCS-only 5,778 B cap
  (keys 0x41=5,842 B, 0x42=5,909 B, 0x43=5,973 B); (2) P2MR uses an unmasked
  whole-byte leaf version v = c[0] where 0xc0 and odd bytes such as 0xc3 (which
  satisfies 0xc3 & 0xfe == 0xc2) are undefined anyone-can-spend (bip-waystone.md
  L71, L79, L82, L257-259), breaking Taproot's c[0] & 0xfe mask (policy.cpp
  L335, L358; interpreter.cpp L2265, L2278, L2293); (3) 249 of 256 key-type
  prefix bytes t (97.27%) plus inherited OP_SUCCESSx succeed at consensus
  without verification (bip-wayscript.md L128-142, L146, L193-194) and require
  discouragement under SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_PUBKEYTYPE and
  SCRIPT_VERIFY_DISCOURAGE_OP_SUCCESS (policy.h L130-131; interpreter.cpp
  L449-451, L2081-2087); and (4) bip-waystone.md L67, L80, L259 omits even BIP
  341 L63's annex non-use warning alongside the IsWitnessStandard P2MR annex ban
  (policy.cpp L324-330).
targets:
  - "SPC-waystone-pr2-compat-deployment"
  - "CON-bitcoin-waystone"
assumptions:
  - "Static reading of the pinned BIP drafts and pinned shrincsnet/bitcoin-dev policy/interpreter files, plus clean-room Python 3 standard-library arithmetic and keyword census; no Bitcoin node was built or executed."
  - "Both bip-waystone.md and bip-wayscript.md are Layer: Consensus (soft fork) drafts; recommended policy guidance is non-normative (local node policy) as in BIP 141 L150-158 and BIP 341 L63, not a consensus requirement."
  - "Stateless SHRINCS signature size is 5,777 bytes (stateful minimum 548 bytes) per BIP 363 and bip-wayscript.md L394, L503 (5,973 = 64 + 131 + 5,777 + 1)."
evidence: >-
  Re-verified git blob SHA-1 hashes of all ten cited files against their pin
  manifests. Clean-room verifier
  findings/FND-377090/evidence/verify_policy_invariants.py (Python 3 stdlib,
  offline) confirms: (1) whole-file keyword census over standardness,
  non-standard, nonstandard, mempool, relay, policy, and discourage hits only
  L172 (unupgraded nodes) in bip-waystone.md and L565 ('spending policy') in
  bip-wayscript.md, matching BIP 341/342's lack of a policy section while
  confirming BIP 341 L63's 'PERMANENT FUND LOSS' annex warning is absent from
  bip-waystone.md; (2) exact signature+hash_type lengths for all 7 defined key
  types (0x01: 65 B, 0x02: 132 B, 0x03: 196 B, 0x40: 549..5,778 B, 0x41:
  613..5,842 B, 0x42: 680..5,909 B, 0x43: 744..5,973 B), showing 6/7 exceed 80
  B, 4/7 exceed 197 B, and 3/7 (0x41, 0x42, 0x43) exceed 5,778 B while fitting
  <= 6,000 B; (3) 249/256 (97.265625%) first-byte key types are unknown; and (4)
  254 non-0x50 leaf-version bytes are undefined with (0xc3 & 0xfe) == 0xc2.
evidence_receipts:
  - claim: "Keyword census of bip-waystone.md (276 lines) and bip-wayscript.md (663 lines) confirms zero upgraded-node relay/standardness rules (hits only L172 and L565) and confirms BIP 341 L63's annex warning is absent from bip-waystone.md."
    pin_index: 0
    method: "runner"
    result: "supports"
    limitations: "Clean-room regex word-boundary census over the full pinned blobs; does not inspect external mailing-list or PR commentary outside the pinned commits."
    evidence_path: "findings/FND-377090/evidence/verify_policy_invariants.py"
  - claim: "Exact key-type arithmetic verifies 7 defined vs 249/256 (97.27%) unknown key types, 6/7 defined signatures exceeding 80 B, 3/7 hybrids (0x41=5,842 B, 0x42=5,909 B, 0x43=5,973 B) exceeding 5,778 B, and (0xc3 & 0xfe) == 0xc2."
    pin_index: 1
    method: "runner"
    result: "supports"
    limitations: "Deterministic Python 3 stdlib arithmetic over bip-wayscript.md L122-126, L203, L394, L503 and bip-waystone.md L71, L257-259; no bitcoind mempool executed."
    evidence_path: "findings/FND-377090/evidence/verify_policy_invariants.py"
  - claim: "BIP 341 (L63) and BIP 342 (L73, L132) likewise omit a Policy / Standardness section, but BIP 341 L63 warns users not to include annexes and BIP 141 L150-158 documents initial relay policies."
    pin_index: 2
    method: "source"
    result: "supports"
    limitations: "Static reading and blob-verified census of bip-0341.mediawiki, bip-0342.mediawiki, bip-0360.mediawiki, and bip-0141.mediawiki at commit e656aaba."
  - claim: "In shrincsnet/bitcoin-dev (d8b78453), P2MR relay invariants split across IsWitnessStandard (policy.cpp L321-341: annex ban, 197 B 0xc4 cap, no 0xc2 cap) and STANDARD_SCRIPT_VERIFY_FLAGS (policy.h L118-137; interpreter.cpp L449-451, L2081-2087, L2264-2296)."
    pin_index: 5
    method: "source"
    result: "supports"
    limitations: "Static source reading of the pinned as-deployed node; bitcoin-dev implements BIP 360 v0.12.0 + split 0xc2/0xc4 leaves rather than Waystone, serving as a concrete Bitcoin Core policy reference."
finder_confidence: 0.92
prior_art: >-
  Checked MCP context_pack, search, duplicate_check (duplicate: false; nearest
  0.333 is open TASK-178927), and merged findings/graveyard records. Extends
  FND-364479 (accepted, low: missing P2MR annex relay ban specifically for
  SIGHASH_ANYONECANPAY unsigned co-inputs) by covering the full four-surface
  upgraded-node policy gap across bip-waystone.md and bip-wayscript.md (0xc2
  item caps, unmasked whole-byte leaf versions, 249 unknown key types plus
  OP_SUCCESSx, and the omitted BIP 341 L63 annex warning). Complements
  FND-373167 (bip-waystone.md L172 pre-0.19.0 unupgraded payment relay bound),
  FND-357680 (bitcoin-hashstone's 5,778 B 0xc2 policy cap rejecting 5,779..6,000
  B items including Wayscript hybrids), FND-029325 (bitcoin-dev local P2MR
  standardness vs CHECKSIGMUX), GRV-220430 (Waystone does not set depth-zero
  standardness), GRV-218185 (all six Wayscript hash_type bytes relay), and
  GRV-058894 / GRV-210302 (mapping bitcoin-dev's six relay-only P2MR
  exclusions).
pins:
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "65-82"
    symbol: "P2MR consensus validation: annex removal (L67), whole-byte leaf version v=c[0] (L71), undefined leaf versions succeed (L79, L82)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L65-L82"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "118-224"
    symbol: "Wayscript key types (L118-142), unknown key types cost 0 and succeed (L193-194), 6,000-byte initial stack cap and large-element rules (L201-224)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L118-L224"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0341.mediawiki"
    blob: "0764e6cb762b6c17d3b3430af5532e0c63365993"
    lines: "63-70"
    symbol: "BIP 341 annex non-use warning ('PERMANENT FUND LOSS') and 7-bit masked leaf version v=c[0]&0xfe"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0341.mediawiki#L63-L70"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "166-175"
    symbol: "Compatibility section: L172 is the only standardness sentence and covers unupgraded nodes only"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L166-L175"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "501-510"
    symbol: "Rationale [^size-cap-value]: largest defined signature is 5,973 bytes (key type 0x43 stateless SHRINCS)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L501-L510"
  - pin: "PIN-R4-net-node"
    path: "src/policy/policy.cpp"
    blob: "5b73ce16ea5c0997fbb3f04a478d46bb83a5b9b1"
    lines: "321-365"
    symbol: "IsWitnessStandard: P2MR annex ban, 197 B 0xc4 cap (no 0xc2 cap), Taproot 80 B 0xc0 cap and TAPROOT_LEAF_MASK"
    permalink: "https://github.com/shrincsnet/bitcoin-dev/blob/d8b78453361927175ce9c3c4465bd9294659f26a/src/policy/policy.cpp#L321-L365"
  - pin: "PIN-R4-net-node"
    path: "src/policy/policy.h"
    blob: "a852f6290f7189660cb31a3e8ad2690700d4e897"
    lines: "56-138"
    symbol: "MAX_STANDARD_TAPSCRIPT_STACK_ITEM_SIZE (80), MAX_STANDARD_P2MR_ECC_STACK_ITEM_SIZE (197), STANDARD_SCRIPT_VERIFY_FLAGS (DISCOURAGE_* flags)"
    permalink: "https://github.com/shrincsnet/bitcoin-dev/blob/d8b78453361927175ce9c3c4465bd9294659f26a/src/policy/policy.h#L56-L138"
  - pin: "PIN-R4-net-node"
    path: "src/script/interpreter.cpp"
    blob: "2f3989308d270872db9e1c869b9084d232eb8925"
    lines: "2242-2296"
    symbol: "VerifyWitnessProgram P2MR arm: TAPROOT_LEAF_MASK masking and SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_TAPROOT_VERSION"
    permalink: "https://github.com/shrincsnet/bitcoin-dev/blob/d8b78453361927175ce9c3c4465bd9294659f26a/src/script/interpreter.cpp#L2242-L2296"
links:
  - type: "about"
    target: "SPC-waystone-pr2-compat-deployment"
  - type: "about"
    target: "CON-bitcoin-waystone"
  - type: "cites"
    target: "FND-364479"
    note: "Covers the missing P2MR annex relay ban specifically for SIGHASH_ANYONECANPAY unsigned co-inputs; this finding documents the full four-surface upgraded-node relay policy omission across bip-waystone.md and bip-wayscript.md."
  - type: "cites"
    target: "FND-373167"
    note: "Covers the pre-0.19.0 release bound for bip-waystone.md L172's unupgraded-node payment relay sentence; this finding covers the missing upgraded-node policy guidance."
  - type: "cites"
    target: "GRV-220430"
    note: "Established that bip-waystone.md L172 covers only unupgraded nodes and sets no depth-zero standardness rule; this finding inventories the four upgraded-node policy invariants that remain unspecified."
  - type: "cites"
    target: "GRV-218185"
    note: "Confirmed that no pinned text restricts upgraded-node Wayscript hash_type relay; this finding addresses the four upgrade/size policy surfaces left implicit."
  - type: "cites"
    target: "FND-357680"
    note: "Demonstrates real-world relay-cap divergence where bitcoin-hashstone's 5,778-byte 0xc2 cap rejects 5,779..6,000-byte Wayscript items including hybrid signatures."
  - type: "cites"
    target: "FND-029325"
    note: "Established that bitcoin-dev's P2MR standardness rules are local policy absent from the CHECKSIGMUX draft; this finding evaluates the Waystone/Wayscript drafts."
  - type: "cites"
    target: "GRV-058894"
    note: "Mapped bitcoin-dev's six relay-only P2MR exclusions across STANDARD_SCRIPT_VERIFY_FLAGS and IsWitnessStandard, providing the reference Bitcoin Core policy split."
follow_ups: []
---

## What the text says

`bip-waystone.md` (lines 65-82, 172, 257-259) strips a `0x50` annex, reads a whole-byte leaf version from the control block, and succeeds without execution when the leaf version is not `0xc2`; its only standardness note (line 172) covers unupgraded nodes. `bip-wayscript.md` (lines 118-142, 193-194, 201-206, 501-504) defines seven bitmask key types, lets all 249 other first bytes succeed with cost zero, and raises the initial stack cap to 6,000 bytes for signatures up to 5,973 bytes.

## The issue

This finding concerns the Waystone and Wayscript drafts, not SHRINCS itself. Neither document states upgraded-node relay policy for four surfaces where existing Taproot defaults break or diverge: `0xc2` initial witness item caps, unmasked undefined leaf versions (including `0xc0` and `0xc3`), unknown key types and `OP_SUCCESSx`, and `0x50` annexes (where `bip-waystone.md` also omits BIP 341's non-use warning).

## Does it matter

Without explicit relay guidance, node implementations can diverge: an 80-byte or 5,778-byte item cap rejects valid Wayscript signatures up to 5,973 bytes, Taproot's `0xfe` mask conflates undefined `0xc3` with `0xc2`, and relaying annexes or unknown upgrade hooks invites malleability and soft-fork hazards.

## What would fix it

Add a concise non-normative relay-policy note to `bip-waystone.md` and `bip-wayscript.md`: allow `0xc2` initial stack items up to at least 5,973 (or 6,000) bytes, discourage unmasked leaf versions other than `0xc2`, discourage unknown key types and `OP_SUCCESSx`, and reject `0x50` annexes.

## Words I introduce

None.

## Detailed analysis

### 1. Whole-file policy census and BIP precedent

Both `bip-waystone.md` (blob `5a058c6f8b4cdf093ff60449e61e902018ba35cd`, 276 lines) and `bip-wayscript.md` (blob `bbe36819e707c2c717e83e26086d982b05427224`, 663 lines) declare `Layer: Consensus (soft fork)`. A whole-file keyword census (`findings/FND-377090/evidence/verify_policy_invariants.py`) across `standardness`, `non-standard`, `nonstandard`, `mempool`, `relay`, `policy`, and `discourage` confirms:

| Document | Lines | Matching lines | Upgraded-node relay guidance? |
|---|---:|---|---|
| `bip-waystone.md` (`e656aaba`) | 276 | L172 (unupgraded witness-v2 nodes only) | None |
| `bip-wayscript.md` (`411ae094`) | 663 | L565 ("spending policy" only) | None |
| `bip-0341.mediawiki` (`e656aaba`) | 364 | L31, L160 (non-mempool) | No policy section, **but L63 warns users not to include annexes ("PERMANENT FUND LOSS")** |
| `bip-0342.mediawiki` (`e656aaba`) | 148 | L73 (`MINIMALIF` history), L76, L78 (spending policy) | None |
| `bip-0360.mediawiki` (`e656aaba`) | 437 | L169/L403 (optional depth-zero discouragement), L253 (unupgraded nodes) | Optional depth-zero note only |
| `bip-0141.mediawiki` (`e656aaba`) | 333 | L150, L154-158 ("New script semantics": 3 initial Core 0.13.1 relay policies) | Yes (non-normative relay-policy note) |

Although consensus BIPs do not make mempool policy normative (`src/policy/policy.cpp` L6: local node policy), BIP 141 L154-158 and BIP 341 L63 illustrate documenting critical initial relay/non-use invariants when defaults do not safely carry over. Waystone and Wayscript alter four specific surfaces where Bitcoin Core's Taproot/Tapscript policy cannot be reused unchanged.

### 2. Required Bitcoin Core policy invariants for Waystone + Wayscript

| Surface | Consensus rule in Waystone / Wayscript | Existing Bitcoin Core / `bitcoin-dev` (`d8b78453`) policy | Required Waystone / Wayscript relay invariant and divergence hazard |
|---|---|---|---|
| **1. `0xc2` initial witness items (up to 6,000 B)** | `bip-wayscript.md` L201-206 raises initial-stack cap to 6,000 B (push limit stays 520 B; L501-504 max defined sig is 5,973 B for `0x43`). | Tapscript `0xc0` caps initial items at `MAX_STANDARD_TAPSCRIPT_STACK_ITEM_SIZE = 80` B (`policy.h` L58, `policy.cpp` L361). `bitcoin-dev` splits ECC `0xc4` (`197` B, `policy.h` L137, `policy.cpp` L335-339) from PQC `0xc2` (no policy cap). `bitcoin-hashstone` capped `0xc2` at `5,778` B (`FND-357680`). | Because Wayscript puts ECC (`0x01..0x03`, 65..196 B) and SHRINCS (`0x40..0x43`, up to 5,973 B) in one leaf `0xc2`, `IsWitnessStandard` cannot separate them by leaf byte. Any `0xc2` per-item relay cap must be **at least 5,973 B (or 6,000 B matching consensus)**; 80 B rejects 6/7 defined key types, 197 B rejects all 4 SHRINCS types, and 5,778 B rejects hybrids `0x41` (5,842 B), `0x42` (5,909 B), and `0x43` (5,973 B). |
| **2. Undefined leaf versions (`v != 0xc2`)** | `bip-waystone.md` L71, L79, L82, L257-259: whole-byte `v = c[0]` (no parity bit); only `0xc2` is defined. `0xc0` and all odd bytes (`0xc3`, etc.) succeed without execution (254 non-`0x50` bytes undefined). | Taproot masks `c[0] & 0xfe` (`policy.cpp` L358, `interpreter.cpp` L2225/2230); `bitcoin-dev` P2MR also masks `control[0] & TAPROOT_LEAF_MASK` and requires bit 0 set (`interpreter.cpp` L2264-2296), discouraging unknown versions via `SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_TAPROOT_VERSION` (`policy.h` L129). | Policy checks (`IsWitnessStandard` and `SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_TAPROOT_VERSION`) must compare the **unmasked** byte `c[0] == 0xc2` and discourage every `c[0] != 0xc2` (including `0xc0` and `0xc3`). Reusing `& 0xfe` conflates undefined `0xc3` with `0xc2` (`0xc3 & 0xfe == 0xc2`). |
| **3. Unknown key types `t` & `OP_SUCCESSx`** | `bip-wayscript.md` L128-142, L146, L193-194, L306: only 7 bitmask values `{0x01, 0x02, 0x03, 0x40, 0x41, 0x42, 0x43}` are defined; all **249/256 (97.27%)** other bytes succeed with cost 0 for any non-empty sig. Inherits BIP 342 `OP_SUCCESSx` (L146). | `STANDARD_SCRIPT_VERIFY_FLAGS` (`policy.h` L130-131) enables `SCRIPT_VERIFY_DISCOURAGE_OP_SUCCESS` (`interpreter.cpp` L2081-2087) and `SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_PUBKEYTYPE` (`interpreter.cpp` L449-451, L489-491 — noting Core rejects unknown pubkey types even when `sig` is empty). | Nodes must enforce `SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_PUBKEYTYPE` on all 249 unknown first bytes `t` (plus `SCRIPT_VERIFY_DISCOURAGE_OP_SUCCESS` and `SCRIPT_VERIFY_DISCOURAGE_UPGRADABLE_NOPS`), clarifying whether empty-signature checks against unknown `t` remain non-standard as in Bitcoin Core's `EvalChecksigTapscript`. |
| **4. P2MR annexes (`0x50`)** | `bip-waystone.md` L67, L80, L259 removes a trailing `0x50` element (`>= 2` elements, then fails L68 if `< 2` remain). Omits BIP 341 L63's user warning. `bip-wayscript.md` L104, L248-271 commits via `sha_annexes` only when non-`SIGHASH_ANYONECANPAY` Wayscript sigs exist. | `IsWitnessStandard` (`policy.cpp` L324-330) rejects P2MR witnesses with `stack.size() >= 3 && !stack.back().empty() && stack.back()[0] == ANNEX_TAG` (`0x50`). | Restore BIP 341 L63's non-use warning in `bip-waystone.md` and note that relay nodes reject P2MR annexes as non-standard until annex semantics are defined (preventing future soft-fork conflicts and closing third-party annex stuffing in `SIGHASH_ANYONECANPAY` (`FND-364479`) and mixed-P2TR (`FND-362045`) transactions). |

### 3. Exact signature size table (from `verify_policy_invariants.py`)

| Key type `t` | Components | Pubkey (B) | Sig + `hash_type` (B) | Fails 80 B? | Fails 197 B? | Fails 5,778 B? | Fits 6,000 B? |
|---|---|---:|---:|:---:|:---:|:---:|:---:|
| `0x01` | secp256k1 | 33 | 65 | No | No | No | Yes |
| `0x02` | secp521r1 | 67 | 132 | **Yes** | No | No | Yes |
| `0x03` | secp256k1 + secp521r1 | 99 | 196 | **Yes** | No | No | Yes |
| `0x40` | SHRINCS | 49 | 549..5,778 | **Yes** | **Yes** | No | Yes |
| `0x41` | secp256k1 + SHRINCS | 81 | 613..5,842 | **Yes** | **Yes** | **Yes** | Yes |
| `0x42` | secp521r1 + SHRINCS | 115 | 680..5,909 | **Yes** | **Yes** | **Yes** | Yes |
| `0x43` | secp256k1 + secp521r1 + SHRINCS | 147 | 744..5,973 | **Yes** | **Yes** | **Yes** | Yes |

### 4. Reproduction

Run `python3 -I findings/FND-377090/evidence/verify_policy_invariants.py` (offline, Python 3 stdlib only; pass a directory containing the pinned blobs as an optional first argument to also re-hash the blobs and run the keyword census). Expected output ends with `ALL CHECKS PASSED`.

### 5. Relation to prior records

- `FND-364479` (accepted, low) established that omitting a P2MR annex relay ban leaves unsigned P2MR co-inputs malleable under `SIGHASH_ANYONECANPAY`. This record extends that single-surface gap to the complete four-surface upgraded-node relay policy omission in `bip-waystone.md` and `bip-wayscript.md` (`0xc2` item caps, unmasked leaf versions, unknown key types / `OP_SUCCESSx`, and BIP 341 L63's missing annex non-use warning).
- `FND-373167` (accepted, informational) established the Bitcoin Core 0.19.0 release bound for `bip-waystone.md` L172's unupgraded-node payment relay sentence; this record covers upgraded-node policy.
- `FND-357680` demonstrated that an actual `0xc2` implementation (`bitcoin-hashstone`) capped `0xc2` initial witness items at 5,778 B, rejecting valid Wayscript hybrid signatures (`0x41`, `0x42`, `0x43`).
- `GRV-220430`, `GRV-218185`, `GRV-058894`, `GRV-210302`, and `FND-029325` established that `bip-waystone.md` sets no upgraded-node standardness rules and mapped how `shrincsnet/bitcoin-dev` implements P2MR standardness locally across `policy.cpp`, `policy.h`, and `interpreter.cpp`.

### 6. Live-network testing

`none`: static reading of commit-pinned public specification texts and `shrincsnet/bitcoin-dev` policy/interpreter sources, plus offline Python 3 stdlib arithmetic. No live network, keys, or coins were used.
