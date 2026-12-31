---
id: "FND-368473"
type: "finding"
title: "test_vectors and test_point_vectors in reference.py resolve CSV paths via sys.path[0]"
summary: "In bip-schnorr-secp521r1/reference.py, test_vectors (line 321) and test_point_vectors (line 384) open CSV files via os.path.join(sys.path[0], filename), failing under -P, -I, -m, zip, or import and silently reading another directory's CSV (returning True on header-only files)."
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
task: "TASK-1008106"
lease: "LSE-420329"
finding_type: "impl-bug"
claimed_severity: "informational"
severity_argument: >-
  Matches the informational row of policy/severity.yaml: a concrete, actionable
  test-coverage and test-runner defect in a pinned upstream reference
  implementation (explicitly in scope via PIN-EXT-ext-waystone-pr3-secp521r1)
  that can plausibly confuse an implementer or leave specified requirements
  untested. The secp521r1 Schnorr cryptographic functions in reference.py are
  unaffected. However, test_vectors (lines 319-380) and test_point_vectors
  (lines 382-409) fail even on direct invocation under Python's standard -P,
  PYTHONSAFEPATH=1, and -I flags, fail with NotADirectoryError from a zip
  archive, and when invoked via python3 -m, python3 -c, or imported by a port's
  test script in another directory, either crash with FileNotFoundError or
  silently open a different CSV from sys.path[0] — returning True with exit
  status 0 for a broken implementation if that CSV has only a header row.
claim: >-
  In BitcoinWaystone/bips at commit 4e6529a7e412a38498730c7822c78ea8332fe367
  (PIN-EXT-ext-waystone-pr3-secp521r1), bip-schnorr-secp521r1/reference.py
  opens its CSV files via open(os.path.join(sys.path[0], filename), newline='')
  in test_vectors (line 321) and test_point_vectors (line 384), and invokes
  both with bare relative filenames ('test-vectors.csv' and
  'point-test-vectors.csv') in __main__ (lines 412-413). Contrary to the
  documented behavior that running reference.py checks its sibling CSV vector
  files (reference.py lines 8-9; bip-schnorr-secp521r1.md lines 320-323, 332)
  and the reusable callback signature of test_vectors, sys.path[0] is not
  reference.py's directory under -P / PYTHONSAFEPATH=1 / -I (raises
  FileNotFoundError against the stdlib zip path even when cwd is
  bip-schnorr-secp521r1), under zipapp execution (raises NotADirectoryError),
  under python3 -m or python3 -c (resolves against cwd), or when imported by a
  script in another directory (resolves against the caller script's directory,
  ignoring both reference.py's directory and cwd). Because both helpers
  initialize all_passed = True, skip one header row via reader.__next__(), and
  do not verify that any data rows were processed, silently reading a
  header-only CSV from sys.path[0] prints "All ... test vectors passed." and
  returns True even for a broken implementation. Passing an absolute filename
  overrides sys.path[0] only while sys.path is non-empty (an empty sys.path
  raises IndexError).
targets:
  - "SPC-waystone-pr3-python-ref"
assumptions:
  - "Checked offline on CPython 3.13.5 against unmodified blobs from PIN-EXT-ext-waystone-pr3-secp521r1 (commit 4e6529a7e412a38498730c7822c78ea8332fe367)."
  - "Callers invoke reference.py directly with -P, PYTHONSAFEPATH=1, or -I, via python3 -m, from a zip archive, or by importing test_vectors / test_point_vectors with relative filenames ('test-vectors.csv', 'point-test-vectors.csv') as used at lines 412-413."
  - "Absolute filenames bypass the directory prefix of os.path.join(sys.path[0], filename) when sys.path is non-empty, but still evaluate sys.path[0] and fail with IndexError if sys.path is empty."
evidence: >-
  Source inspection of bip-schnorr-secp521r1/reference.py (git blob SHA-1
  f72163cf3874a793a030723451eb064e5e990e71, lines 8-9, 319-325, 376-388,
  405-414) and bip-schnorr-secp521r1.md (blob
  b80141c52cb872323be3912cfe3435a066ace341, lines 320-332), paired with a
  12-case offline reproduction script
  (findings/FND-368473/evidence/repro_sys_path_csv.py) run against both the
  verified pinned blobs (test-vectors.csv
  19e3b5c375ef343b4fcf527fca55dc70e9d5fa51; point-test-vectors.csv
  853f2742c462aac7bb69d3df2c5c1b12f9f0d480) and a clean-room model, with full
  observed outputs recorded in findings/FND-368473/evidence/repro_output.txt.
evidence_receipts:
  - claim: "test_vectors (line 321) and test_point_vectors (line 384) open os.path.join(sys.path[0], filename), skip one header row, and return all_passed=True with no minimum row-count check; __main__ (lines 412-413) passes bare relative CSV names."
    pin_index: 0
    method: "source"
    result: "supports"
    limitations: "Static inspection of bip-schnorr-secp521r1/reference.py at commit 4e6529a7e412a38498730c7822c78ea8332fe367 (blob f72163cf3874a793a030723451eb064e5e990e71)."
  - claim: "Direct execution fails with FileNotFoundError under -P, PYTHONSAFEPATH=1, and -I (even with cwd=bip-schnorr-secp521r1); zip execution raises NotADirectoryError; -m, -c, and cross-directory import fail or silently read a decoy CSV and return True on a header-only file for a broken port."
    pin_index: 0
    method: "runner"
    result: "supports"
    limitations: "Offline execution on CPython 3.13.5 across 12 cases (pinned files and clean-room model); no network used."
    evidence_path: "findings/FND-368473/evidence/repro_output.txt"
  - claim: "test_point_vectors (line 384) exhibits the same sys.path[0] resolution defect, returning True on a header-only CSV in decoy_dir and raising IndexError when sys.path is empty even for an absolute filename."
    pin_index: 1
    method: "runner"
    result: "supports"
    limitations: "Offline execution on CPython 3.13.5; recorded in cases 6, 8, 10, 11, and 12 of repro_output.txt."
    evidence_path: "findings/FND-368473/evidence/repro_output.txt"
  - claim: "bip-schnorr-secp521r1.md (lines 320-323, 332) states that running reference.py checks test-vectors.csv and point-test-vectors.csv."
    pin_index: 3
    method: "source"
    result: "supports"
    limitations: "Static inspection of bip-schnorr-secp521r1.md at commit 4e6529a7e412a38498730c7822c78ea8332fe367."
finder_confidence: 0.95
prior_art: >-
  Checked MCP context_pack, topic_synthesis (TOP-auto-core-protocol-spc-waystone-pr3-python-ref),
  lineage_tree, MCP search ("sys.path[0] reference.py", "point-test-vectors.csv",
  "bip-schnorr-secp521r1/reference.py"), duplicate_check on the draft title, and
  local grep over findings/ and graveyard/. SPC-waystone-pr3-python-ref has zero
  prior findings and zero prior graveyard records on main. TASK-166582 is an open
  campaign question asking about sys.path[0] and missing UTF-8 encoding on the
  same lines with no submitted record yet. Accepted informational findings
  FND-056842, FND-005212, and FND-005764 address Python test-vector runner path
  and import defects on unrelated SHRINCS repositories.
follow_ups: []
links:
  - type: "about"
    target: "SPC-waystone-pr3-python-ref"
pins:
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/reference.py"
    blob: "f72163cf3874a793a030723451eb064e5e990e71"
    lines: "319-325"
    symbol: "test_vectors"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/reference.py#L319-L325"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/reference.py"
    blob: "f72163cf3874a793a030723451eb064e5e990e71"
    lines: "382-388"
    symbol: "test_point_vectors"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/reference.py#L382-L388"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1/reference.py"
    blob: "f72163cf3874a793a030723451eb064e5e990e71"
    lines: "411-414"
    symbol: "__main__ vector runner entry point"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1/reference.py#L411-L414"
  - pin: "PIN-EXT-ext-waystone-pr3-secp521r1"
    path: "bip-schnorr-secp521r1.md"
    blob: "b80141c52cb872323be3912cfe3435a066ace341"
    lines: "320-332"
    symbol: "Test Vectors and Reference Code"
    permalink: "https://github.com/BitcoinWaystone/bips/blob/4e6529a7e412a38498730c7822c78ea8332fe367/bip-schnorr-secp521r1.md#L320-L332"
---

## What the text says

In `bip-schnorr-secp521r1/reference.py` (lines 8–9) and `bip-schnorr-secp521r1.md` (lines 320–323, 332), running `reference.py` checks `test-vectors.csv` and `point-test-vectors.csv`. The helpers `test_vectors` (line 321) and `test_point_vectors` (line 384) open the CSV at `os.path.join(sys.path[0], filename)`, skip one header row, and return `True` if no row fails.

## The issue

This finding is about the secp521r1 Schnorr Python reference implementation, not SHRINCS itself. `sys.path[0]` holds the script's directory only under default direct execution. Under `python3 -P`, `PYTHONSAFEPATH=1`, or `python3 -I`, `sys.path[0]` points to the standard library, so direct execution raises `FileNotFoundError`. Under `python3 -m`, `python3 -c`, or import from another script, `sys.path[0]` points to the working directory or the caller script's directory, either failing or silently reading a different CSV there. From a zip archive, `open` raises `NotADirectoryError`.

## Does it matter

The cryptographic routines in `reference.py` are unaffected. However, `test_vectors` accepts custom `pubkey_gen`, `sign`, and `verify` functions so other implementations can reuse the harness, and neither helper requires at least one data row. If `sys.path[0]` holds a stale or header-only CSV, a broken port silently passes.

## What would fix it

Resolve relative CSV names against `os.path.dirname(os.path.abspath(__file__))` (or read packaged data via `importlib.resources` for zip archives), accept explicit paths without indexing `sys.path`, and require at least one data row.

## Words I introduce

None.

---

# Detailed Analysis (ASK-041839)

## 1. Affected Source Locations

At `PIN-EXT-ext-waystone-pr3-secp521r1` (`BitcoinWaystone/bips`, commit `4e6529a7e412a38498730c7822c78ea8332fe367`):

- `bip-schnorr-secp521r1/reference.py` (blob `f72163cf3874a793a030723451eb064e5e990e71`):
  - Lines 8–9: module docstring states that running the file checks `test-vectors.csv` and `point-test-vectors.csv`.
  - Lines 319–324 (`test_vectors(name, filename, pubkey_gen, sign, verify) -> bool`): initializes `all_passed = True`, opens `os.path.join(sys.path[0], filename)` with `newline=''`, advances one header row (`reader.__next__()`), iterates `for row in reader:`, and returns `all_passed` (lines 376–380) without verifying that at least one row was read.
  - Lines 382–387 (`test_point_vectors(filename) -> bool`): identical pattern (`os.path.join(sys.path[0], filename)`, `reader.__next__()`, `all_passed = True`, no row-count check, lines 405–409).
  - Lines 411–414 (`if __name__ == '__main__':`): calls `test_vectors('Schnorr', 'test-vectors.csv', ...)` and `test_point_vectors('point-test-vectors.csv')` with bare relative filenames and exits `0` when both return `True`.
- `bip-schnorr-secp521r1.md` (blob `b80141c52cb872323be3912cfe3435a066ace341`, lines 320–323, 332): documents `reference.py` as checking `test-vectors.csv` and `point-test-vectors.csv`.

## 2. Observed Behavior Across Invocation Modes

All 12 cases below were verified offline on CPython 3.13.5 using `findings/FND-368473/evidence/repro_sys_path_csv.py` against both the unmodified pinned blobs (`reference.py`, `test-vectors.csv`, `point-test-vectors.csv`) and a clean-room model (`findings/FND-368473/evidence/repro_output.txt`):

| # | Invocation mode | Value of `sys.path[0]` | Observed result |
|---|---|---|---|
| 1 | `python3 bip-schnorr-secp521r1/reference.py` (default) | `<ref_dir>` | Exit `0`; all 103 Schnorr vectors and 13 point vectors pass. |
| 2 | `python3 -P reference.py` (even with `cwd=<ref_dir>`) | `/usr/lib/python313.zip` | Exit `1`: `FileNotFoundError: '/usr/lib/python313.zip/test-vectors.csv'`. |
| 3 | `PYTHONSAFEPATH=1 python3 reference.py` (`cwd=<ref_dir>`) | `/usr/lib/python313.zip` | Exit `1`: `FileNotFoundError: '/usr/lib/python313.zip/test-vectors.csv'`. |
| 4 | `python3 -I reference.py` (`cwd=<ref_dir>`) | `/usr/lib/python313.zip` | Exit `1`: `FileNotFoundError: '/usr/lib/python313.zip/test-vectors.csv'`. |
| 5 | `PYTHONPATH=<ref_dir> python3 -m reference` (`cwd` without CSV) | `<cwd>` | Exit `1`: `FileNotFoundError: '<cwd>/test-vectors.csv'`. |
| 6 | `PYTHONPATH=<ref_dir> python3 -m reference` (`cwd` with header-only CSV) | `<cwd>` | Exit `0`: prints `"All Schnorr test vectors passed."` and `"All point test vectors passed."` with 0 vectors checked. |
| 7 | Script in `<caller_no_csv>` imports `reference` (`cwd=<ref_dir>`) | `<caller_no_csv>` | Exit `1`: `FileNotFoundError: '<caller_no_csv>/test-vectors.csv'`. |
| 8 | Script in `<decoy_dir>` imports `reference` (`cwd=<ref_dir>`) and passes broken stub callbacks | `<decoy_dir>` | Exit `0`: both `test_vectors` and `test_point_vectors` return `True` against header-only decoy CSVs even though `pubkey_gen` returns 66 zero bytes, `sign` returns 131 zero bytes, and `verify` unconditionally returns `True`. |
| 9 | `python3 bundle.zip` (zip archive containing `__main__.py` and both CSVs) | `<base>/bundle.zip` | Exit `1`: `NotADirectoryError: '<base>/bundle.zip/test-vectors.csv'`. |
| 10 | `python3 -c "... import reference; reference.test_point_vectors('point-test-vectors.csv')"` (`cwd` without CSV) | `''` | Exit `1`: `FileNotFoundError: 'point-test-vectors.csv'`. |
| 11 | `python3 -c "... reference.test_point_vectors('<abs_path>')"` | `''` | Exit `0`: `os.path.join('', abs_path)` discards `sys.path[0]` and reads the absolute path. |
| 12 | Same as #11 after `sys.path.clear()` | *(empty list)* | Exit `1`: `IndexError: list index out of range` before `os.path.join` runs. |

## 3. Why `os.path.dirname(__file__)` Alone vs Zip Execution Matters

- Replacing `sys.path[0]` with `os.path.dirname(os.path.abspath(__file__))` (or `pathlib.Path(__file__).resolve().parent / filename`) resolves relative filenames against `reference.py`'s own directory under cases 1–8 and 10–12, and never indexes `sys.path`.
- For zip archives (case 9), `open()` still cannot open a member inside a `.zip` file (`NotADirectoryError` / `FileNotFoundError`), so zip-safe loading additionally requires `importlib.resources.files(__package__)` or `pkgutil.get_data(...)` when the module is loaded from an archive.
- Adding a row counter (failing if 0 data rows are read) prevents either helper from reporting `"All ... test vectors passed."` on an empty or header-only CSV.

## 4. Scope Boundary and Limitations

- This defect is limited to the vector-runner helpers at lines 319–414 of `bip-schnorr-secp521r1/reference.py`. The curve arithmetic, codecs, cXOFs, `schnorr_sign`, and `schnorr_verify` (lines 16–302) do not touch `sys.path` or filesystem paths.
- When `reference.py` is run directly without `-P`, `PYTHONSAFEPATH`, or `-I` (case 1), `sys.path[0]` equals the script directory and all 103 Schnorr vectors and 13 point vectors execute and pass.
- No live network or external write was performed; all checks ran locally and offline.
