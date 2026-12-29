---
id: "FND-331289"
type: "finding"
title: "pq_script_assets.json never tests OP_RETURN in executed or unexecuted branches of leaf version 0xc2"
summary: "None of the 168 rows in pq_script_assets.json (136 leaf 0xc2) or 200 rows in bip-tapscript-c2/test-vectors.json uses OP_RETURN as an opcode or expects SCRIPT_ERR_OP_RETURN. A 0xc2 verifier that rejects OP_RETURN in pre-scan or ignores it passes every row."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
  guardrail_note: "none"
created: "2026-12-29"
updated: "2026-12-29"
license: "MIT"
baseline: "R4"
task: "TASK-996316"
lease: "LSE-380287"
finding_type: "vector-gap"
targets:
  - "COD-hashstone-pr6-shared-vectors"
  - "SPC-hashstone-tapscript-c2"
  - "COD-hashstone-pr7-tapscript-c2"
claimed_severity: "informational"
severity_argument: >-
  Informational under policy/severity.yaml (severity-4): a concrete, actionable
  test-coverage defect in a pinned upstream baseline artifact that leaves a
  specified requirement untested. The pinned interpreter in
  src/script/interpreter.cpp enforces both executed and unexecuted-branch
  OP_RETURN behavior correctly (L567, L610, L794-795, L2034-2050); no runtime
  bug, broken security property, or consensus divergence in shipped code is
  claimed.
claim: >-
  At bitcoin-hashstone/bitcoin commits 99618baa373ec6071356d464ae70a91950b965db
  (PIN-EXT-ext-hashstone-crypto) and b469e9c9409301429f46a1fbeda005df702e7ca0
  (PIN-EXT-ext-hashstone-rest), src/test/data/pq_script_assets.json (blob
  bbd10b27dfb115ee1d99ebb7a78e48ca36281e44, 168 rows, 136 leaf version 0xc2)
  contains zero rows with OP_RETURN (0x6a) as a decoded script opcode and zero
  rows expecting SCRIPT_ERR_OP_RETURN ("OP_RETURN was encountered"). Its only
  conditional-opcode row is row 76 (c2/minimalif, lines 1597-1617, script
  635168 = OP_IF OP_1 OP_ENDIF), which fails immediately at OP_IF on a
  non-minimal 0x02 witness element and never enters an unexecuted branch. The
  companion BIP corpus bip-tapscript-c2/test-vectors.json at
  621d3bb8e3ccf8643a1313177a997361cb538d52 (blob
  0a57e3e2c891f327d31691cf13b0a9de43875a3f, 200 rows, 193 leaf 0xc2) likewise
  contains zero OP_RETURN opcodes and zero SCRIPT_ERR_OP_RETURN failures, and
  the functional tests (feature_tapscript_c2.py, feature_p2mr.py,
  feature_p521_tapscript.py) and PR 3 interop reports (p521-2026-12-21.json,
  2026-12-21.json) contain none either. Because pq_script_assets_tests.cpp
  (L69-122) replays only the 168 JSON rows under deployment-flag subsets and
  supersets, a leaf-0xc2 verifier that rejects OP_RETURN during the step-2
  pre-scan or fails to abort on an executed OP_RETURN passes all 168 shared
  vectors (and all 200 BIP vectors), contrary to bip-tapscript-c2.md L108-133.
assumptions:
  - "Static JSON and source-code inspection only; pinned blobs were fetched read-only and verified by git blob SHA-1, and no upstream C++ or Python code was compiled or executed."
  - "Row indices are zero-based positions in each JSON array; line numbers are one-based in the pinned files."
  - "Leaf scripts are extracted as the second-to-last witness element after stripping an optional 0x50 annex (when at least two witness elements remain), and walked opcode-by-opcode while skipping push payloads (0x01-0x4e) so 0x6a bytes inside keys or data pushes are not miscounted as OP_RETURN."
  - "The reference interpreter in src/script/interpreter.cpp itself is correct; the defect is strictly a test-vector coverage gap in the shared conformance corpus."
evidence: >-
  Offline push-aware Python audit (findings/FND-331289/evidence/audit_op_return_c2.py;
  deterministic output in findings/FND-331289/evidence/audit_op_return_c2.txt)
  verified all 13 pinned git blob SHA-1 hashes and decoded every script:
  (1) src/test/data/pq_script_assets.json (blob bbd10b27, identical at
  99618baa373e and b469e9c94093): 168 rows total (89 success, 79 failure),
  comprising 136 leaf-0xc2 rows (125 P2TR: 69 success / 56 failure; 11 P2MR: 7
  success / 4 failure; 67 distinct leaf scripts), 23 leaf-0xc0 rows, 5 leaf-0xc4
  rows, and 4 short/empty-control-block P2MR failure rows. Zero rows contain
  OP_RETURN (0x6a) as a decoded opcode in any leaf script or scriptSig (23 rows
  contain byte 0x6a only inside push payloads). Zero rows expect "OP_RETURN was
  encountered" (src/script/script_error.cpp L48-49). Only row 76 (lines
  1597-1617, c2/minimalif, script 635168) uses any conditional opcode, failing
  with "OP_IF/NOTIF argument must be minimal in tapscript".
  (2) bip-tapscript-c2/test-vectors.json (blob 0a57e3e2 at 621d3bb8): 200 rows
  (118 success, 82 failure; 193 leaf-0xc2 rows, 91 distinct leaf scripts), zero
  OP_RETURN opcodes (7 rows have 0x6a in push data only), zero
  SCRIPT_ERR_OP_RETURN errors; its two unexecuted-branch rows (rows 150-151,
  c2/unexec_over and c2/unexec_max) test 6,001- and 6,000-byte pushes only.
  (3) Consumer harness src/test/pq_script_assets_tests.cpp (blob be665dc9,
  L69-122) only replays the 168 JSON rows under own flags, required deployments,
  and VARIED flag combinations. Functional tests feature_tapscript_c2.py
  (76632024), feature_p2mr.py (c1fc6617), and feature_p521_tapscript.py
  (1c7121fd) have zero OP_RETURN occurrences. PR 3 interop reports
  p521-2026-12-21.json (e4b89ddf, 153 cases) and 2026-12-21.json (87f37357, 104
  cases) have zero OP_RETURN mentions. In src/test/large_stack_item_tests.cpp
  (4f3797fb, L162-206), OP_RETURN appears only in OTHER_OPS (L172) inside
  probabilistic random_scripts, which compares SharedStackItem against valtype
  on the same EvalScriptImpl template and asserts only aggregate counts.
  (4) Reference consensus enforcement: ExecuteTapleaf (interpreter.cpp
  L2133-2148) maps 0xc2 to SigVersion::TAPSCRIPT_C2; ExecuteWitnessScript
  (L2032-2068) pre-scans only IsOpSuccess(opcode) (script.cpp L413-419, which
  excludes 106 = OP_RETURN); EvalScriptImpl checks disabled opcodes (L584-599,
  excluding OP_RETURN) before gating the switch on fExec || (OP_IF <= opcode &&
  opcode <= OP_ENDIF) (L567, L610), reaching case OP_RETURN: return
  set_error(serror, SCRIPT_ERR_OP_RETURN) (L794-795) only when fExec is true.
finder_confidence: 0.95
prior_art: >-
  Checked merged findings and graveyard records on COD-hashstone-pr6-shared-vectors
  and ran MCP duplicate_check on the title (returned duplicate: false; highest
  similarity 0.368 to FND-279515). GRV-189585 inventoried conditional opcodes in
  pq_script_assets.json (finding only OP_IF/OP_ENDIF in row 76) but did not
  audit OP_RETURN or SCRIPT_ERR_OP_RETURN. GRV-205781 checked unbalanced
  conditionals and OP_SUCCESSx+conditional override vectors, not OP_RETURN.
  GRV-122221 checked whether OP_SUCCESSx overrides OP_RETURN during the
  interpreter pre-scan, not executed versus unexecuted-branch OP_RETURN vector
  coverage. FND-285423 covered unknown-key OP_CHECKSIG in an unexecuted OP_IF
  branch; FND-285349 covered missing leaf-0xc2 cleanstack failures; FND-328675
  covered missing timelock opcodes and fixed tx fields; FND-187440 covered
  missing P2MR 6,000/6,001-byte push rows; FND-190079 covered the 57 BIP vectors
  absent from pq_script_assets.json (which themselves contain zero OP_RETURN
  rows). None of those records covers executed vs unexecuted-branch OP_RETURN in
  leaf version 0xc2.
links:
  - type: "about"
    target: "COD-hashstone-pr6-shared-vectors"
  - type: "about"
    target: "SPC-hashstone-tapscript-c2"
  - type: "about"
    target: "COD-hashstone-pr7-tapscript-c2"
  - type: "cites"
    target: "FND-328675"
    note: "Adjacent opcode-coverage vector gap in pq_script_assets.json (missing CLTV/CSV timelock opcodes); this record documents the distinct OP_RETURN executed vs unexecuted-branch gap."
  - type: "cites"
    target: "FND-187440"
    note: "Cross-corpus coverage audit comparing pq_script_assets.json and bip-tapscript-c2/test-vectors.json on push limits; this record extends cross-corpus opcode auditing to OP_RETURN."
  - type: "cites"
    target: "FND-285423"
    note: "Covers unknown-key OP_CHECKSIG in an unexecuted OP_IF branch of leaf 0xc2; this record covers the distinct OP_RETURN pre-scan vs executed-abort boundary across both vector corpora."
  - type: "cites"
    target: "GRV-189585"
    note: "Prior census of conditional opcodes in pq_script_assets.json (only OP_IF/OP_ENDIF in row 76); this record extends that census to OP_RETURN (0x6a), SCRIPT_ERR_OP_RETURN, bip-tapscript-c2/test-vectors.json, and functional/interop suites."
  - type: "cites"
    target: "GRV-205781"
    note: "Recorded omission of unbalanced conditionals and OP_SUCCESSx+conditional vectors in pq_script_assets.json; this record covers executed vs unexecuted-branch OP_RETURN."
  - type: "cites"
    target: "GRV-122221"
    note: "Verified that interpreter.cpp pre-scan skips OP_RETURN (106 not in IsOpSuccess) and OP_SUCCESSx wins over OP_RETURN; this record shows neither shared vector corpus exercises OP_RETURN at all."
pins:
  - pin: "PIN-EXT-ext-hashstone-crypto"
    path: "src/test/data/pq_script_assets.json"
    blob: "bbd10b27dfb115ee1d99ebb7a78e48ca36281e44"
    lines: "1-7490"
    symbol: "All 168 shared vector rows (136 leaf 0xc2); zero OP_RETURN opcodes; row 76 c2/minimalif at L1597-1617 is the sole conditional row"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/99618baa373ec6071356d464ae70a91950b965db/src/test/data/pq_script_assets.json#L1-L7490"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/test/pq_script_assets_tests.cpp"
    blob: "be665dc9f96bfee5ac12eb9f8e6eb0bba1ff159c"
    lines: "69-122"
    symbol: "pq_script_assets Boost harness replaying only the 168 JSON rows across VARIED deployment-flag combinations"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/test/pq_script_assets_tests.cpp#L69-L122"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/script/interpreter.cpp"
    blob: "49112ff94aa1f95e4c4afdda35a0b3d1d7162330"
    lines: "566-611"
    symbol: "EvalScriptImpl loop: branch-independent push-size/disabled-opcode checks vs fExec-gated switch dispatch"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/script/interpreter.cpp#L566-L611"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/script/interpreter.cpp"
    blob: "49112ff94aa1f95e4c4afdda35a0b3d1d7162330"
    lines: "794-795"
    symbol: "case OP_RETURN: return set_error(serror, SCRIPT_ERR_OP_RETURN) inside fExec-gated switch"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/script/interpreter.cpp#L794-L795"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/script/interpreter.cpp"
    blob: "49112ff94aa1f95e4c4afdda35a0b3d1d7162330"
    lines: "2032-2068"
    symbol: "ExecuteWitnessScript: OP_SUCCESSx pre-scan before stack checks and RunWitnessScript"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/script/interpreter.cpp#L2032-L2068"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/script/script.cpp"
    blob: "a23b3433484458fd0d57a14415bee5b0669fd0fb"
    lines: "413-419"
    symbol: "IsOpSuccess excludes OP_RETURN (106)"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/script/script.cpp#L413-L419"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/script/script_error.cpp"
    blob: "ccb6010a032cfc3b628d8ee3006440aa6297dcc0"
    lines: "48-49"
    symbol: "SCRIPT_ERR_OP_RETURN string 'OP_RETURN was encountered'"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/script/script_error.cpp#L48-L49"
  - pin: "PIN-EXT-ext-hashstone-rest"
    path: "src/test/large_stack_item_tests.cpp"
    blob: "4f3797fbca5c7a3d8903924486b6bd93447bdbe3"
    lines: "162-206"
    symbol: "random_scripts includes OP_RETURN only in probabilistic self-comparison against EvalScript without deterministic SCRIPT_ERR_OP_RETURN assertion"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/b469e9c9409301429f46a1fbeda005df702e7ca0/src/test/large_stack_item_tests.cpp#L162-L206"
  - pin: "PIN-EXT-ext-hashstone-bips"
    path: "bip-tapscript-c2.md"
    blob: "5d3b3e8692ffc73f5a11abcc75c45c9cb4a6cd59"
    lines: "108-133"
    symbol: "Ordered validation steps (pre-scan before execution) and BIP342 retention for every opcode other than pushes and signature checks"
    permalink: "https://github.com/bitcoin-hashstone/bips/blob/621d3bb8e3ccf8643a1313177a997361cb538d52/bip-tapscript-c2.md#L108-L133"
  - pin: "PIN-EXT-ext-hashstone-bips"
    path: "bip-tapscript-c2/test-vectors.json"
    blob: "0a57e3e2c891f327d31691cf13b0a9de43875a3f"
    lines: "1-202"
    symbol: "All 200 BIP test-vector rows (193 leaf 0xc2); zero OP_RETURN opcodes; unexecuted-branch rows 150-151 test push size only"
    permalink: "https://github.com/bitcoin-hashstone/bips/blob/621d3bb8e3ccf8643a1313177a997361cb538d52/bip-tapscript-c2/test-vectors.json#L1-L202"
  - pin: "PIN-EXT-ext-hashstone-interop"
    path: "contrib/hashstone-vectors/results/p521-2026-12-21.json"
    blob: "e4b89ddf9531854477d0afc4c470d71879f971d9"
    lines: "1-1"
    symbol: "153-case Core vs rbitcoin interop report; zero OP_RETURN mentions"
    permalink: "https://github.com/bitcoin-hashstone/bitcoin/blob/229c3c2b3ffd91eaf25f9c2339451b49d7272f9a/contrib/hashstone-vectors/results/p521-2026-12-21.json#L1"
evidence_receipts:
  - pin_index: 0
    method: "derivation"
    result: "supports"
    claim: "Push-aware decoding of all 168 rows in src/test/data/pq_script_assets.json (136 leaf 0xc2) finds 0 OP_RETURN (0x6a) opcodes, 0 SCRIPT_ERR_OP_RETURN errors, and only row 76 (c2/minimalif) with any conditional opcode."
    limitations: "Offline static JSON decode via audit_op_return_c2.py on blob bbd10b27; no upstream C++ binary compiled or executed."
    evidence_path: "findings/FND-331289/evidence/audit_op_return_c2.txt"
  - pin_index: 9
    method: "derivation"
    result: "supports"
    claim: "Push-aware decoding of all 200 rows in bip-tapscript-c2/test-vectors.json (193 leaf 0xc2) finds 0 OP_RETURN (0x6a) opcodes and 0 SCRIPT_ERR_OP_RETURN errors; its two unexecuted-branch rows (150, 151) test push limits only."
    limitations: "Offline static JSON decode via audit_op_return_c2.py on blob 0a57e3e2; no upstream verifier executed."
    evidence_path: "findings/FND-331289/evidence/audit_op_return_c2.txt"
  - pin_index: 10
    method: "derivation"
    result: "supports"
    claim: "Scanning PR 3 interop reports (153 cases in p521-2026-12-21.json, 104 in 2026-12-21.json) and functional tests (feature_tapscript_c2.py, feature_p2mr.py, feature_p521_tapscript.py) finds zero OP_RETURN cases."
    limitations: "Static JSON and Python source inspection on verified pinned blobs; no test suite executed."
    evidence_path: "findings/FND-331289/evidence/audit_op_return_c2.txt"
follow_ups: []
---

## What the text says

bip-tapscript-c2.md lines 108-133 specify a two-stage validation order for leaf version 0xc2: first decode every opcode for OP_SUCCESSx and truncated pushes, then execute the script under BIP342 rules with the listed push and signature changes. OP_RETURN is not an OP_SUCCESSx opcode; it fails when executed and is skipped in an unexecuted OP_IF branch. src/test/pq_script_assets_tests.cpp lines 69-122 replay src/test/data/pq_script_assets.json.

## The issue

This is not about the SHRINCS signature scheme itself; it is about the shared script test vectors for leaf version 0xc2. None of the 168 entries in src/test/data/pq_script_assets.json (136 leaf 0xc2) contains OP_RETURN as an opcode or expects "OP_RETURN was encountered". Its sole OP_IF entry fails immediately on a non-minimal argument, and bip-tapscript-c2/test-vectors.json also has zero OP_RETURN entries.

## Does it matter

In leaf version 0xc2, disabled opcodes and pushes over 6,000 bytes fail even in unexecuted branches, whereas OP_RETURN fails only when executed. A verifier that rejects OP_RETURN during pre-scan or fails to abort on executed OP_RETURN passes every shared vector. src/script/interpreter.cpp handles both paths properly; this is a test-coverage gap.

## What would fix it

Add two leaf version 0xc2 entries to src/test/data/pq_script_assets.json and bip-tapscript-c2/test-vectors.json: a failing spend that executes OP_RETURN (expecting "OP_RETURN was encountered") and a succeeding spend running OP_0 OP_IF OP_RETURN OP_ENDIF OP_1.

## Words I introduce

None. All terms follow bip-tapscript-c2.md and src/script/interpreter.cpp.

## Answer to ASK-032169

**No to both halves.** `src/test/data/pq_script_assets.json` (blob `bbd10b27dfb115ee1d99ebb7a78e48ca36281e44`, identical across `PIN-EXT-ext-hashstone-crypto` at `99618baa373e` and `PIN-EXT-ext-hashstone-rest` at `b469e9c94093`) contains **zero** leaf-version `0xc2` spends (and zero rows of any leaf version) that either:

1. execute `OP_RETURN` (`0x6a`) and fail with `SCRIPT_ERR_OP_RETURN` (`"OP_RETURN was encountered"`), or
2. place `OP_RETURN` inside an unexecuted `OP_IF` branch that must succeed.

The same omission holds in `bip-tapscript-c2/test-vectors.json` (`PIN-EXT-ext-hashstone-bips` at `621d3bb8e3cc`, blob `0a57e3e2c891f327d31691cf13b0a9de43875a3f`, 200 rows), so syncing the 57 missing BIP vectors into `pq_script_assets.json` (tracked separately in `FND-190079`) would not close this gap either.

## Detailed write-up

### 1. Corpus-wide push-aware opcode census

Using an offline, push-aware Bitcoin Script walker (`evidence/audit_op_return_c2.py`, output in `evidence/audit_op_return_c2.txt`) that skips push payloads (`0x01..0x4b`, `OP_PUSHDATA1`–`OP_PUSHDATA4`) after stripping an optional `0x50` annex:

| Corpus | Rows | Leaf `0xc2` rows | `OP_RETURN` (`0x6a`) as opcode | `0x6a` in push data only | `SCRIPT_ERR_OP_RETURN` rows | Rows with any `OP_IF`/`NOTIF`/`ELSE`/`ENDIF` |
|---|---:|---:|---:|---:|---:|---:|
| `src/test/data/pq_script_assets.json` | 168 | 136 (125 P2TR, 11 P2MR) | 0 | 23 | 0 | 1 (row 76: `c2/minimalif`) |
| `bip-tapscript-c2/test-vectors.json` | 200 | 193 (177 P2TR, 16 P2MR) | 0 | 7 | 0 | 3 (rows 76, 150, 151) |

Breakdown of the 168 rows in `src/test/data/pq_script_assets.json` (89 success, 79 failure):

- P2TR (witness v1): 125 leaf `0xc2` (69 success, 56 failure), 6 leaf `0xc0` (4 success, 2 failure), 1 leaf `0xc4` (1 success).
- P2MR (witness v2): 11 leaf `0xc2` (7 success, 4 failure), 17 leaf `0xc0` (5 success, 12 failure), 4 leaf `0xc4` (3 success, 1 failure), 4 short/empty-control-block failures (rows 117–120).
- The sole conditional row in `pq_script_assets.json` is zero-based row 76 (`c2/minimalif: OP_IF takes a minimal argument`, lines 1597–1617), whose leaf script is `635168` (`OP_IF OP_1 OP_ENDIF`) over witness item `02`. It aborts immediately at `OP_IF` with `"OP_IF/NOTIF argument must be minimal in tapscript"` and never enters an unexecuted branch.
- In `bip-tapscript-c2/test-vectors.json`, the only additional conditional rows are rows 150 and 151 (`c2/unexec_over` and `c2/unexec_max`, lines 152–153), which run `OP_0 OP_IF OP_PUSHDATA2(6001) OP_ENDIF OP_1` and `OP_0 OP_IF OP_PUSHDATA2(6000) OP_ENDIF OP_1` to pin the branch-independent 6,000-byte push cap; neither contains `OP_RETURN`.

### 2. Surrounding test harnesses and interop reports

- **`src/test/pq_script_assets_tests.cpp` (L69–122):** Only replays the 168 JSON rows under each row's flags, required deployment flags, and `VARIED` deployment-flag subsets/supersets; it generates no additional scripts.
- **Functional test generators:** `test/functional/feature_tapscript_c2.py` (blob `76632024`), `test/functional/feature_p2mr.py` (blob `c1fc6617`), and `test/functional/feature_p521_tapscript.py` (blob `1c7121fd`) contain zero occurrences of `OP_RETURN`.
- **PR 3 interop reports (`PIN-EXT-ext-hashstone-interop`):** `contrib/hashstone-vectors/results/p521-2026-12-21.json` (153 cases, blob `e4b89ddf`) and `2026-12-21.json` (104 cases, blob `87f37357`) contain zero `OP_RETURN` references.
- **`src/test/large_stack_item_tests.cpp` (blob `4f3797fb`, L162–206):** `random_scripts` includes `OP_RETURN` as 1 of 19 entries in `OTHER_OPS` (L172, sampled with probability 1/40 per script step) and compares `Spend` (`SharedStackItem`) against `EvalScript` (`valtype`) on the **same** `EvalScriptImpl` template, asserting only `seen[SCRIPT_ERR_OK] > 300`, `seen[SCRIPT_ERR_INVALID_STACK_OPERATION] > 100`, and `seen.size() > 8U` (L203–205). It neither asserts `SCRIPT_ERR_OP_RETURN` deterministically nor tests an independent implementation against portable vectors.

### 3. Reference interpreter behavior (intact)

The pinned Bitcoin Core hashstone interpreter in `src/script/interpreter.cpp` (blob `49112ff9`) conforms to `bip-tapscript-c2.md` L108–133:

1. `ExecuteTapleaf` (L2133–2148) maps leaf version `0xc2` under `SCRIPT_VERIFY_TAPSCRIPT_C2` to `SigVersion::TAPSCRIPT_C2` and calls `ExecuteWitnessScript`.
2. `ExecuteWitnessScript` (L2032–2068) scans the full script for `IsOpSuccess(opcode)` (L2034–2050). `IsOpSuccess` (`src/script/script.cpp` L413–419) excludes `OP_RETURN` (decimal `106`), so `OP_RETURN` is neither treated as `OP_SUCCESSx` nor rejected during pre-scan.
3. Inside `EvalScriptImpl` (L566–611), branch-independent checks run first: push sizes `> MaxScriptElementSize(sigversion)` (L574–575) and disabled opcodes (`OP_CAT`..`OP_RSHIFT`, L584–599, which do not include `OP_RETURN`). The `switch (opcode)` at L610 is gated on `fExec || (OP_IF <= opcode && opcode <= OP_ENDIF)`. Because `OP_RETURN` (`0x6a`) is outside `[OP_IF (0x63), OP_ENDIF (0x68)]`, `case OP_RETURN: return set_error(serror, SCRIPT_ERR_OP_RETURN);` (L794–795; `"OP_RETURN was encountered"` at `script_error.cpp` L48–49) triggers **if and only if** `fExec` is true.

### 4. Why this gap matters for independent implementations

Because leaf version `0xc2` combines a full-script pre-scan (`OP_SUCCESSx`, truncated pushes) and branch-independent checks (push size `> 6,000` bytes, disabled opcodes) with execution-gated opcodes (`OP_RETURN`), two opposite implementation bugs pass 100% of `pq_script_assets.json` and `bip-tapscript-c2/test-vectors.json`:

1. **Over-eager rejection:** rejecting `OP_RETURN` during the step-2 pre-scan or alongside disabled opcodes (`fExec == false`) would reject valid consensus spends containing `OP_0 OP_IF OP_RETURN OP_ENDIF OP_1`, yet every existing vector still passes.
2. **Missing abort:** failing to abort on an executed `OP_RETURN` in a `0xc2`-specific interpreter path would accept invalid spends executing `OP_RETURN`, yet every existing vector still passes.

Adding a minimal executed/unexecuted `OP_RETURN` pair for leaf version `0xc2` (ideally on both Taproot and P2MR spend paths) closes both blind spots cleanly.

### 5. Reproduction

Run the standalone offline checker against a directory containing the pinned blobs:

```sh
python3 -I findings/FND-331289/evidence/audit_op_return_c2.py <dir-with-pinned-blobs>
```

Full verified output is recorded in `findings/FND-331289/evidence/audit_op_return_c2.txt`.
