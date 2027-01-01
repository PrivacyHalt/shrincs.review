---
id: "FND-377592"
type: "finding"
title: "Wayscript required test vectors omit a 0xc2 leaf exceeding the legacy 201 non-push opcode limit"
summary: "Waystone 0xc2 leaves inherit BIP342's removal of the 201 non-push opcode cap, so 202 OP_NOP opcodes plus OP_TRUE succeed at consensus. Yet bip-wayscript.md's eight required test vectors (L301-313) omit any >201-opcode leaf, letting verifiers that keep the cap on 0xc2 pass every listed case."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
  guardrail_note: "none"
created: "2027-01-01"
updated: "2027-01-01"
license: "MIT"
baseline: "R4"
task: "TASK-165945"
lease: "LSE-431142"
finding_type: "vector-gap"
claimed_severity: "informational"
severity_argument: >-
  policy/severity.yaml (severity-4), informational row: a concrete, actionable
  test-coverage defect in a pinned upstream specification that leaves a
  specified consensus requirement untested. The normative inheritance of
  BIP 342's removed 201 non-push opcode cap is unambiguous in bip-waystone.md
  and bip-wayscript.md, and both Test Vectors sections are still TK/to follow,
  so no current implementation fault is shown; however, bip-wayscript.md
  L304-313 enumerates eight mandatory vector categories that omit any >201-op
  case. Matches the informational calibration of accepted sibling findings on
  the same checklist (FND-358182, FND-373434).
claim: >-
  At PIN-EXT-ext-waystone-pr2-waystone (BitcoinWaystone/bips commit
  e656aaba7c9838165a531de302e754f3c4307cac, bip-waystone.md L65-82, L108-178)
  and PIN-EXT-ext-waystone-pr1-wayscript (BitcoinWaystone/bips commit
  411ae09456b249a0410ce0a06d2600cd4137f228, bip-wayscript.md L114, L146-224,
  L301-313), a 0xc2 Wayscript P2MR leaf containing more than 201 non-push
  opcodes (for example, 202 OP_NOP bytes plus OP_TRUE, 203 bytes) succeeds at
  consensus via BIP 342 L129, and bip-waystone.md's Python helpers
  (p2mr_output_script and p2mr_sign_script) build valid outputs and witnesses
  for it. However, none of the eight mandatory test-vector categories in
  bip-wayscript.md L304-313 (and bip-waystone.md L176-178 has no checklist)
  requires a 0xc2 leaf exceeding 201 non-push opcodes; every listed category
  can be satisfied with short scripts well below 201 opcodes. Consequently, a
  verifier introducing a new SegWit v2 / 0xc2 script version that exempts only
  Tapscript (0xc0) from the legacy 201-opcode limit passes all BIP 342 vectors
  and all eight required Wayscript categories while rejecting valid >201-opcode
  0xc2 P2MR spends.
targets:
  - "SPC-waystone-pr2-p2mr-consensus"
  - "SPC-waystone-pr2-python-helpers"
  - "SPC-waystone-pr1-script-exec-budget"
  - "SPC-waystone-pr1-sighash"
assumptions:
  - "Evaluated by read-only inspection of the pinned specifications and a clean-room Python 3 stdlib model (findings/FND-377592/evidence/verify_202_ops.py); no upstream code or consensus node was compiled or executed."
  - "bip-wayscript.md L304-313 ('Test vectors must include:') is evaluated as the normative minimum suite requirement for conforming Wayscript test-vector suites."
  - "Consensus rules only; standardness/relay policy is not evaluated."
evidence: >-
  Verified exact git blob SHA-1s of bip-waystone.md (5a058c6f), bip-wayscript.md
  (bbe36819), bip-0342.mediawiki (d073b701), bip-0341.mediawiki (0764e6cb), and
  bip-0141.mediawiki (442d9dd8). Line-by-line inspection confirms bip-waystone.md
  L65-82 dispatches v=0xc2 to Wayscript, bip-wayscript.md L146 inherits BIP 342
  L129 (removing the 201 non-push opcode cap), and bip-wayscript.md L304-313
  lists 8 required categories with zero occurrences of 201, 202, OP_NOP,
  non-push, or opcode-count limits. Standalone stdlib verification
  (python3 -I -B findings/FND-377592/evidence/verify_202_ops.py) builds and
  evaluates compact 202-OP_NOP leaves via p2mr_output_script and
  p2mr_sign_script at m=0 (s = 0x61*202 || 0x51, 203B, cs=cb, wu=207,
  k_0 = 6d3f62d19eecea5d22be21a5564453fd308007c2780babca06e40e99ccd5bf08) and
  m=1 (sibling (0xc2, OP_TRUE), wu=239,
  root = 6c1f17f30d8936710ec04e0989ee57f9bc45369b4576f0b8f09611d9527dbd2d),
  confirming clean separation of a legacy-201-op mutant (SCRIPT_ERR_OP_COUNT)
  from both a compliant verifier (OK) and a 10,000B-only cap mutant (OK).
finder_confidence: 0.96
prior_art: >-
  Checked CON-prior-art-test-vectors-todo (this finding names a specific
  untested consensus requirement omitted from bip-wayscript.md's mandatory
  L304-313 checklist rather than merely restating that vectors are TK).
  GRV-220735 verified undefined P2MR leaf versions skip script execution at
  bip-waystone.md L79; GRV-230448 verified the minimal (0xc2, OP_TRUE) m=0 KAT
  (used here as the m=1 sibling leaf); GRV-229042 verified a 15,000-OP_NOP +
  OP_TRUE Waystone 0xc2 leaf succeeds at consensus; GRV-216316 verified 20,000
  altstack moves under Wayscript; FND-363108 documented m=0 divergence in
  PIN-R4-net-node. FND-054469 reported that PIN-R4-net-node's
  p2mr_script_vectors.json (a separate pre-Waystone node artifact) never exceeds
  201 non-push opcodes or 10,000 bytes (max 4 non-push ops), demonstrating
  empirically that P2MR vector suites omit this case when unchecked. Accepted
  sibling findings FND-358182 (OP_CODESEPARATOR) and FND-373434 (m=0/128/129
  Merkle depths) cover distinct omissions in bip-wayscript.md L301-313. MCP
  duplicate_check on the title returned duplicate: false (nearest similarity
  0.368, TASK-182783).
follow_ups: []
pins:
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "65-82"
    symbol: "P2MR SegWit v2 consensus validation rules and 0xc2 Wayscript dispatch"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L65-L82"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-waystone.md"
    blob: "5a058c6f8b4cdf093ff60449e61e902018ba35cd"
    lines: "108-178"
    symbol: "Python3 helpers (tagged_hash, taproot_tree_helper, p2mr_output_script, p2mr_sign_script) and Test Vectors placeholder"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-waystone.md#L108-L178"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "114-224"
    symbol: "Wayscript 0xc2 scope, BIP 342 opcode-decoding inheritance (L146), signature opcodes, and large-element limits"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L114-L224"
  - pin: "PIN-EXT-ext-waystone-pr1-wayscript"
    path: "bip-wayscript.md"
    blob: "bbe36819e707c2c717e83e26086d982b05427224"
    lines: "301-313"
    symbol: "Test Vectors section: TK with eight required categories ('Test vectors must include:')"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/411ae09456b249a0410ce0a06d2600cd4137f228/bip-wayscript.md#L301-L313"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0342.mediawiki"
    blob: "d073b701ce785ab497d5d409640a16727af3a25b"
    lines: "56-67"
    symbol: "BIP 342 opcode decoding, OP_SUCCESSx set (L57), initial stack check (L63), and CastToBool check (L66)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0342.mediawiki#L56-L67"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0342.mediawiki"
    blob: "d073b701ce785ab497d5d409640a16727af3a25b"
    lines: "125-132"
    symbol: "BIP 342 resource limits: removal of 10,000-byte script size limit (L128) and 201 non-push opcode limit (L129)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0342.mediawiki#L125-L132"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0341.mediawiki"
    blob: "0764e6cb762b6c17d3b3430af5532e0c63365993"
    lines: "203-211"
    symbol: "ser_script CompactSize prefix definition and taproot_tree_helper"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0341.mediawiki#L203-L211"
  - pin: "PIN-EXT-ext-waystone-pr2-waystone"
    path: "bip-0141.mediawiki"
    blob: "442d9dd8bfc9816414ebc129dacd7e462f5d8c8a"
    lines: "103-123"
    symbol: "BIP 141 P2WSH v0 10,000B cap (L103), v1-v16 no size restriction (L109), and 4,000,000 WU block weight cap (L123)"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/e656aaba7c9838165a531de302e754f3c4307cac/bip-0141.mediawiki#L103-L123"
evidence_receipts:
  - claim: "bip-waystone.md L65-82 dispatches 0xc2 to Wayscript, bip-wayscript.md L146 inherits BIP 342 L129 (removing the 201 non-push opcode cap), and bip-wayscript.md L304-313 lists eight required test-vector categories with zero >201-opcode cases."
    pin_index: 3
    method: "source"
    result: "supports"
    limitations: "Read-only inspection of verified blob copies of bip-waystone.md, bip-wayscript.md, and bip-0342.mediawiki; Test Vectors are still marked TK."
  - claim: "Standalone Python stdlib model verifies s = 202 x OP_NOP || OP_1 (203B, cs=cb, wu=207 at m=0, wu=239 at m=1) passes Waystone+Wayscript via p2mr_output_script/p2mr_sign_script while failing a legacy-201-op mutant with SCRIPT_ERR_OP_COUNT."
    pin_index: 0
    method: "runner"
    result: "supports"
    limitations: "Clean-room Python model of the NOP/push subset of bip-waystone.md L65-82, L108-164 and BIP 342 L56-67, L128-132; no compiled node or relay policy executed."
    evidence_path: "findings/FND-377592/evidence/verify_202_ops.py"
  - claim: "Boundary and contrast checks confirm 201 OP_NOP || OP_1 passes both spec and legacy-201 mutant, 202 OP_NOP || OP_1 passes a 10,000B-only cap mutant (isolating the 201-op rule), and 202 OP_NOP || OP_FALSE fails CastToBool after 202 non-push ops."
    pin_index: 5
    method: "runner"
    result: "supports"
    limitations: "Specification-level model check only; does not execute full signature-checking opcodes or compiled C++ interpreters."
    evidence_path: "findings/FND-377592/evidence/verify_202_ops.py"
links:
  - type: "about"
    target: "SPC-waystone-pr2-p2mr-consensus"
  - type: "about"
    target: "SPC-waystone-pr2-python-helpers"
  - type: "about"
    target: "SPC-waystone-pr1-script-exec-budget"
  - type: "about"
    target: "SPC-waystone-pr1-sighash"
  - type: "cites"
    target: "GRV-220735"
    note: "Verified undefined P2MR leaf versions skip script execution at bip-waystone.md L79; this finding checks defined leaf version 0xc2 reaching L80 with 202 non-push opcodes and the Test Vectors checklist."
  - type: "cites"
    target: "GRV-230448"
    note: "Verified the minimal (0xc2, OP_TRUE) m=0 KAT (7f2e1235...); reused here as the companion leaf in the m=1 202-OP_NOP test vector."
  - type: "cites"
    target: "GRV-229042"
    note: "Verified a 15,000-OP_NOP + OP_TRUE Waystone 0xc2 leaf succeeds at consensus; this finding extends that result by isolating the 201-opcode cap from the 10,000-byte script cap and identifying the missing mandatory test vector in bip-wayscript.md L301-313."
  - type: "cites"
    target: "GRV-216316"
    note: "Verified 20,000 alternate-stack moves in a Wayscript 0xc2 leaf; did not inspect bip-wayscript.md Test Vectors L301-313."
  - type: "cites"
    target: "FND-363108"
    note: "Documents m=0 single-leaf divergence in PIN-R4-net-node vs Waystone; motivates providing both m=0 and m=1 202-OP_NOP vectors."
  - type: "cites"
    target: "FND-054469"
    note: "Documented the analogous >201-opcode and >10,000-byte vector omission in PIN-R4-net-node's p2mr_script_vectors.json (max 4 non-push ops); this finding targets the separate Waystone/Wayscript draft checklist."
  - type: "cites"
    target: "FND-358182"
    note: "Accepted sibling vector-gap finding on bip-wayscript.md Test Vectors L301-313 (OP_CODESEPARATOR)."
  - type: "cites"
    target: "FND-373434"
    note: "Accepted sibling vector-gap finding on bip-wayscript.md Test Vectors L301-313 (m=0 and max-depth Merkle spends)."
  - type: "cites"
    target: "CON-prior-art-test-vectors-todo"
    note: "Names a specific untested consensus rule omitted from bip-wayscript.md's required L304-313 checklist rather than restating that vectors are TK."
---

## What the text says

In bip-waystone.md, lines 65 to 82 define native SegWit version 2 P2MR spending rules and dispatch leaf version 0xc2 to Wayscript. In bip-wayscript.md, lines 146 to 148 apply BIP342 starting at opcode decoding, modifying only signature opcodes and large stack elements. BIP342 (bip-0342.mediawiki, line 129) removes the legacy limit of 201 non-push opcodes per script. Therefore, a 0xc2 P2MR leaf containing 202 OP_NOP opcodes and OP_TRUE succeeds at consensus. In bip-wayscript.md, lines 301 to 313 list eight required test-vector categories, while bip-waystone.md line 178 defers all vectors.

## The issue

This finding is about the Waystone and Wayscript draft specifications rather than the SHRINCS signature scheme itself. None of the eight required test-vector categories in bip-wayscript.md lines 304 to 313 requires a 0xc2 leaf script with more than 201 non-push opcodes. Every listed category can be satisfied using short scripts containing only a handful of opcodes.

## Does it matter

Wayscript introduces a new script execution version under SegWit version 2. A verifier that forgets to exempt this new version from the legacy 201 non-push opcode limit—for example by checking only whether the version is Tapscript 0xc0—passes all BIP342 vectors and every required Wayscript vector category while rejecting valid multi-branch scripts and splitting consensus.

## What would fix it

Add a required positive test vector to bip-wayscript.md lines 304 to 313 for a 0xc2 P2MR leaf containing at least 202 OP_NOP opcodes followed by OP_TRUE (203 bytes), isolating removal of the 201-opcode limit from the 10,000-byte script-size limit.

## Words I introduce

None.

## Detailed Analysis

### 1. Consensus Validity of `> 201` Non-Push Opcodes in a `0xc2` P2MR Leaf

Direct answer to the underlying question: **Yes.** Under the pinned Waystone (`PIN-EXT-ext-waystone-pr2-waystone`, `bip-waystone.md` L65–82) and Wayscript (`PIN-EXT-ext-waystone-pr1-wayscript`, `bip-wayscript.md` L114, L146–224) specifications, a `0xc2` Wayscript P2MR leaf containing `202` `OP_NOP` (`0x61`) opcodes followed by `OP_TRUE`/`OP_1` (`0x51`) — or `202` `OP_NOP` opcodes with initial witness stack `[0x01]` — **succeeds at consensus**:

1. **P2MR witness & Merkle proof (`bip-waystone.md` L65–82):**
   - Native SegWit v2 32-byte witness program `scriptPubKey = 0x52 0x20 || r` (`L65–66`; under `bip-0141.mediawiki` L109, witness versions `1..16` carry no BIP 141 `witnessScript` size cap).
   - For single-leaf depth `m = 0`, control block `c = [0xc2]` has first byte `0xc2 != 0x50` (not treated as an annex at `L67`), length `1 = 1 + 32 * 0` (`m = 0` in `[0, 128]`, `L69`), leaf version `v = c[0] = 0xc2` (`L71`), and `k_0 = hash_TapLeaf(0xc2 || compact_size(len(s)) || s)` (`L72`).
   - Because `v = 0xc2` is defined by Wayscript (`L82`), validation does not exit early at `L79` and proceeds to script execution at `L80` with the remaining witness items (excluding `s`, `c`, and any annex `a`) as the initial stack.
2. **Wayscript & inherited BIP 342 rules (`bip-wayscript.md` L146–224, `bip-0342.mediawiki` L56–67, L125–132):**
   - `bip-wayscript.md` L146 applies BIP 342 starting at opcode decoding with only two modifications: signature opcodes (`L150–199`) and large elements (`L201–224`). Neither modification reinstates `MAX_OPS_PER_SCRIPT = 201`.
   - `bip-0342.mediawiki` L129 explicitly removes the 201 non-push opcode cap: *"The maximum non-push opcodes limit of 201 per script does not apply."*
   - `OP_NOP` (`0x61 = 97`) is strictly greater than `OP_16` (`0x60 = 96`), so every `OP_NOP` counts as a non-push opcode under legacy/P2WSH rules; neither `OP_NOP` (`97`) nor `OP_1` (`0x51 = 81`) is in BIP 342's `OP_SUCCESSx` set (`80, 98, 126–129, 131–134, 137–138, 141–142, 149–153, 187–254`, `L57`).
   - All `202` `OP_NOP`s execute as no-ops with zero stack reads/copies and zero sigops; `OP_1` pushes `[0x01]`, leaving a single true element that satisfies BIP 342's cleanstack and `CastToBool()` check (`L66`).
3. **Python reference helpers (`bip-waystone.md` L108–164, `bip-0341.mediawiki` L203–211):**
   - `tagged_hash`, `taproot_tree_helper`, `p2mr_output_script`, and `p2mr_sign_script` handle the 203-byte `0xc2` leaf cleanly without hitting any helper error (1-byte `CompactSize` `0xcb`, `m = 0 <= 128`, `0xc2 != 0x50`).

### 2. Audit of `bip-wayscript.md` Required Test Vectors (`L301–313`)

`bip-waystone.md` L176–178 defers all vectors (`"Test vectors and reference code are to follow."`). `bip-wayscript.md` L301–313 marks vectors `TK.` but normatively enumerates eight categories (`"Test vectors must include:"`):

| Line | Required test-vector category (`bip-wayscript.md` L306–313) | Minimum non-push opcodes needed | Exercises `> 201` non-push opcodes? |
|---:|---|---:|---|
| L306 | Undefined key types (`0x00`, `0x04`, `0x05`) succeeding | `1` (`OP_CHECKSIG`) | No |
| L307 | Key type `0x01` without hash type byte or BIP 342 message failing | `1` (`OP_CHECKSIG`) | No |
| L308 | Two hybrid keys sharing first component key | `2` (`OP_CHECKSIGVERIFY`, `OP_CHECKSIG`) | No |
| L309 | Hybrid key/signature component ordering mismatch | `1` (`OP_CHECKSIG`) | No |
| L310 | Same leaf at two depths of tree (Merkle path mismatch) | `1` (`OP_CHECKSIG`) | No |
| L311 | Annex added/removed/changed on another P2MR input | `1` (`OP_CHECKSIG`) | No |
| L312 | Single-byte `0x50` annex vs no annex message difference | `1` (`OP_CHECKSIG`) | No |
| L313 | P2TR / P2A / other inputs with `0x50`-prefixed last witness item | `1` (`OP_CHECKSIG`) | No |

None of the eight required categories mentions opcode count, `201`, `202`, `OP_NOP`, or legacy resource-limit removal.

### 3. Why BIP 342 Vectors Do Not Cover This & Realistic Verifier Fault

When an implementation adds SegWit v2 P2MR with a new script execution version (e.g., `SigVersion::WAYSCRIPT` / `SigVersion::P2MR_0XC2`), the legacy opcode-count guard in script evaluation must exempt the new version alongside `SigVersion::TAPSCRIPT`. A verifier that guards the counter with a negative check against Tapscript alone (`if (sigversion != SigVersion::TAPSCRIPT)`) rather than an explicit legacy allowlist (`if (sigversion == SigVersion::BASE || sigversion == SigVersion::WITNESS_V0)`) passes:
- 100% of legacy, P2WSH, and BIP 342 Tapscript (`0xc0`) test vectors; and
- 100% of all eight required Wayscript test-vector categories (`L306–313`);

yet rejects valid `0xc2` P2MR spends containing `>= 202` non-push opcodes with `SCRIPT_ERR_OP_COUNT`. This omission is empirically realistic: in the separate pre-Waystone SHRINCSNET node vector suite (`PIN-R4-net-node`, `src/test/data/p2mr_script_vectors.json`), `FND-054469` found that none of the 152 rows exceeded 4 non-push opcodes.

### 4. Concrete Positive KAT Vectors Isolating the 201-Opcode Cap

Using `s_a = 0x61 * 202 || 0x51` (`203` bytes, `202` non-push `OP_NOP`s + `1` push opcode `OP_1`) keeps `len(s_a) = 203 <= 252` (1-byte `CompactSize` `0xcb`) and well below the legacy `10,000`-byte `MAX_SCRIPT_SIZE` limit, isolating the `201`-opcode cap cleanly from both `MAX_SCRIPT_SIZE` and multi-byte `CompactSize` encoding. Both `m = 0` (single-leaf) and `m = 1` (multi-leaf, paired with `(0xc2, OP_TRUE)` from `GRV-230448`) variants are provided:

| Vector | Script `s` / Initial stack | Depth `m` | Witness WU | `scriptPubKey` (`52 20 \|\| root`) | Compliant spec | Legacy-201 mutant | Legacy-10k-only mutant |
|---|---|---:|---:|---|---|---|---|
| **A0** | `0x61*202 \|\| 0x51` (`203` B, `cs=cb`) / `[]` | `0` (`c=[0xc2]`) | `207` | `52206d3f62d19eecea5d22be21a5564453fd308007c2780babca06e40e99ccd5bf08` | **OK** | `SCRIPT_ERR_OP_COUNT` | **OK** |
| **A1** | `0x61*202 \|\| 0x51` / `[]` (sibling `(0xc2, 0x51)` `7f2e1235...`) | `1` (`len(c)=33`) | `239` | `52206c1f17f30d8936710ec04e0989ee57f9bc45369b4576f0b8f09611d9527dbd2d` | **OK** | `SCRIPT_ERR_OP_COUNT` | **OK** |
| **B0** | `0x61*202` (`202` B, `cs=ca`) / `[0x01]` | `0` (`c=[0xc2]`) | `208` | `5220291b7bda516f4df49c8330000f2f2033b61193611338e10d1aa985bce6a9af46` | **OK** | `SCRIPT_ERR_OP_COUNT` | **OK** |
| **Boundary 201** | `0x61*201 \|\| 0x51` (`202` B) / `[]` | `0` | `206` | (passes both) | **OK** | **OK** | **OK** |
| **Neg control** | `0x61*202 \|\| 0x00` (`203` B) / `[]` | `0` | `207` | (executes `202` ops, fails `CastToBool`) | Fail (`EVAL_FALSE`) | `SCRIPT_ERR_OP_COUNT` | Fail (`EVAL_FALSE`) |

### 5. Standalone Reproduction

Executed offline via `python3 -I -B findings/FND-377592/evidence/verify_202_ops.py` (Python 3 stdlib only, zero network calls). Verbatim output:

```text
Vector A (m=0): len=203 cs=cb non_push=202 wu=207
  k0/root : 6d3f62d19eecea5d22be21a5564453fd308007c2780babca06e40e99ccd5bf08
  spk     : 52206d3f62d19eecea5d22be21a5564453fd308007c2780babca06e40e99ccd5bf08
  outcomes: spec=OK legacy201_mutant=SCRIPT_ERR_OP_COUNT legacy10k_only=OK
Vector A (m=1): len_c=33 wu=239 sibling=7f2e1235044710205aaec280e6d3075ca84a1b2f239bdcb3fe1db04234142f90
  root    : 6c1f17f30d8936710ec04e0989ee57f9bc45369b4576f0b8f09611d9527dbd2d
  spk     : 52206c1f17f30d8936710ec04e0989ee57f9bc45369b4576f0b8f09611d9527dbd2d
  outcomes: spec=OK legacy201_mutant=SCRIPT_ERR_OP_COUNT
Vector B (m=0, stack=[01]): len=202 cs=ca non_push=202 wu=208
  k0/root : 291b7bda516f4df49c8330000f2f2033b61193611338e10d1aa985bce6a9af46
  outcomes: spec=OK legacy201_mutant=SCRIPT_ERR_OP_COUNT
Boundary 201 (m=0): len=202 non_push=201 spec=OK legacy201_mutant=OK
Negative control (202 OP_NOP + OP_FALSE): spec=EVAL_FALSE_OR_NONCLEANSTACK executed_non_push=202
Contrast undefined 0xc0: legacy201_mutant=UNDEFINED_LEAF_VERSION_SUCCESS
ALL CHECKS PASSED
```
