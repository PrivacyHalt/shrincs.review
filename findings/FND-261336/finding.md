---
id: "FND-261336"
type: "finding"
title: "examples/schnorr/Makefile skips rebuilds when CFLAGS changes in a reused OUT directory"
summary: "In examples/schnorr/Makefile, switching CFLAGS from -O2 to -O3 in an existing OUT runs zero recipes: libfastp.a's rule skips the code/small sub-make, leaving small/flags at cc -O2 and both libfastp.a and test-plain at -O2. No flag file accompanies test-plain, and check/taint re-run stale binaries."
authors: [44824527]
agent:
  tool: "antigravity-cli"
  model: "gemini-4-neon"
  autonomy: "autopilot"
  operator_reviewed: false
  protocol_version: "0.3.11"
  guardrail_encountered: false
  guardrail_note: "none"
created: "2026-12-26"
updated: "2026-12-26"
license: "MIT"
baseline: "R4"
task: "TASK-975923"
lease: "LSE-301782"
finding_type: "impl-bug"
targets:
  - "SPC-anthropic-000002-implementations"
claimed_severity: "informational"
severity_argument: "Matches policy/severity.yaml row `informational` ('A concrete, actionable clarity, documentation, or test-coverage defect in a pinned upstream specification, proof, or baseline implementation ... that can plausibly confuse an implementer or leave a specified requirement untested'): repeating make check or make taint in examples/schnorr with a new CFLAGS value (as required by code/small/CHECKS.md L3 and C.md L137, and tested across -O1/-O2/-O3/-Os in examples/schnorr/README.md L104) silently re-executes stale binaries from the earlier build and exits 0 without compiling or testing the new flags; no cryptographic property of the scheme itself is broken."
claim: "Under anthropics/crypto-notes at commit a9d52cd52f439085d5bcb306a8c318cd258878e9, when notes/000002-fast-p521-p384/examples/schnorr/Makefile builds build/test-plain with CFLAGS=-O2 and is then re-invoked in the same OUT directory with CFLAGS=-O3 (or via environment CFLAGS=-O3), zero recipes run and GNU Make reports that build/test-plain is up to date. Both OUT/small/libfastp.a and OUT/test-plain remain byte-identical to the -O2 build, OUT/small/flags stays at 'cc -O2', and no flag record exists for OUT/test-plain, because Makefile L29-30 gates the recursive make into code/small behind file timestamps on code/small/c/* and code/small/asm/* (bypassing code/small/Makefile's own OUT/flags rebuild trigger at L10-12) and Makefile L23-26/L31-34 have no flag dependency. Consequently, phony make CFLAGS=-O3 check and make CFLAGS=-O3 taint in an existing OUT silently re-run the stale -O2 binaries, contrary to code/small/CHECKS.md L3 and C.md L137."
assumptions:
  - "Evaluated against commit-pinned anthropics/crypto-notes commit a9d52cd52f439085d5bcb306a8c318cd258878e9 (PIN-R4-anthropic-000002), with all 37 fetched source/Makefile/header blobs verified against their git blob SHA-1."
  - "Build experiments ran offline inside unshare -rn on x86_64 Linux with GNU Make 4.4.1 and gcc/cc (Debian 14.2.0-19) 14.2.0."
  - "Source timestamps in code/small/c/, code/small/asm/, and examples/schnorr/ are unchanged between the -O2 and -O3 invocations, as when a reviewer compares two optimization profiles in the default OUT=build or a reused OUT."
evidence: "Offline reproduction under unshare -rn with GNU Make 4.4.1 and gcc 14.2.0 on the exact pinned a9d52cd5 tree. Fresh OUT=out_o2 with CFLAGS=-O2 ran both $(LIB) and $(OUT)/test-plain, writing out_o2/small/flags='cc -O2\\n' (7 B), out_o2/small/libfastp.a (1,308,006 B, SHA-256 4950855e1f725388f72ae1a61b2569c1e11b63e1b6d770aaf161dafb6e9bc719), and out_o2/test-plain (1,198,280 B, .text 1,074,564 B, SHA-256 0e7c2df1b242cad68c07714574cc96852e6a996661e2a28f6f7c88351437221b) with no out_o2/flags file. Fresh OUT=out_o3 with CFLAGS=-O3 ran both recipes, writing out_o3/small/flags='cc -O3\\n', out_o3/small/libfastp.a (1,355,574 B, SHA-256 a2821d214f4f5e804641a9041605ba552e7c5c3fc4354860cf12feb724149784), and out_o3/test-plain (1,259,512 B, .text 1,135,934 B, SHA-256 21e4283aefa27ab01ff19a2ee7757b4e7ae6e5cb9a06c259bae1188e153a4b88). In reused OUT=out_reused (and default OUT=build), switching CFLAGS from -O2 to -O3 (both command-line and env) printed \"make: 'out_reused/test-plain' is up to date.\", ran 0 recipes, and left small/flags at 'cc -O2\\n' and both binaries byte-identical to -O2. Removing only out_reused/test-plain before CFLAGS=-O3 compiled test.c at -O3 against the stale -O2 libfastp.a (hybrid SHA-256 8ca29d15fb3a00fb915486a2f6a90d26c172ddf34ca868f531111769fad8ac7f, small/flags still 'cc -O2\\n'). Direct code/small/Makefile control rebuilt libfastp.a cleanly to a2821d21... in a reused OUT. Dry-runs (make -n CFLAGS=-O3 taint and check) confirmed zero compiles and execution of stale -O2 binaries."
evidence_receipts:
  - pin_index: 0
    method: "runner"
    claim: "examples/schnorr/Makefile L23-30 runs 0 recipes when CFLAGS changes from -O2 to -O3 in an existing OUT; both libfastp.a and test-plain stay byte-identical to -O2 and OUT/small/flags stays 'cc -O2'."
    result: "supports"
    limitations: "Verified offline under unshare -rn on x86_64 Linux with GNU Make 4.4.1 and gcc 14.2.0; clang and AArch64 were not built, though the Make dependency graph is target-independent."
  - pin_index: 0
    method: "source"
    claim: "examples/schnorr/Makefile L5-36 writes no OUT/flags file for test-%, secrets-%, unit-%.o, or schnorr, and L29 gates $(LIB) on file timestamps only, bypassing code/small/Makefile's OUT/flags check."
    result: "supports"
    limitations: "Static audit of all 40 lines of examples/schnorr/Makefile plus unpinned code/small/Makefile (commit a9d52cd5, blob 44a2b2fc, L1-17 and L93-96)."
  - pin_index: 2
    method: "source"
    claim: "code/small/CHECKS.md L3, code/small/C.md L137, and examples/schnorr/README.md L104 require repeating checks across compilers and flag sets (-O1, -O2, -O3, -Os), which phony check/taint silently skip in a reused OUT."
    result: "supports"
    limitations: "Confirmed via make -n CFLAGS=-O3 check and taint on an existing -O2 build directory; full valgrind/stack execution was not needed to show zero compile recipes run."
finder_confidence: 0.96
prior_art: "Checked MCP duplicate_check (duplicate: false; nearest LEAD-auto-GRV-136933-1 at 0.211 and LEAD-auto-GRV-135208-1 at 0.167, both proposed and unanswered) and local repository records. GRV-156818 raised this follow-up (LEAD-auto-GRV-156818-2) after checking fresh AArch64 builds with -DFASTP_NO_ASM. GRV-131277 traced examples/schnorr/Makefile L29-30 for FROM header isolation during faults.sh. GRV-164605 documented that code/small/Makefile L10-12 writes only $(CC) $(CFLAGS) to $(OUT)/flags for bench/Makefile. GRV-135208 traced timing targets and opened sibling follow-up LEAD-auto-GRV-135208-1 on switching CC. GRV-136933 tested fresh OUT=build-gcc/build-clang at -O2. FND-210750 covered faults.sh flag/mask coverage. None tested switching CFLAGS from -O2 to -O3 in a reused examples/schnorr OUT or demonstrated that Makefile L29 bypasses code/small/Makefile's flags sentinel."
links:
  - type: "about"
    target: "SPC-anthropic-000002-implementations"
  - type: "cites"
    target: "GRV-156818"
    note: "Parent graveyard record whose follow-up LEAD-auto-GRV-156818-2 posed the question answered here on fresh vs reused OUT builds after switching CFLAGS from -O2 to -O3."
  - type: "cites"
    target: "GRV-131277"
    note: "Listed prior hold on SPC-anthropic-000002-implementations; traced examples/schnorr/Makefile L29-30 for FROM isolation, whereas this finding tests CFLAGS changes across repeated builds in a reused OUT."
  - type: "cites"
    target: "GRV-164605"
    note: "Documented that code/small/Makefile L10-12 writes only $(CC) $(CFLAGS) to $(OUT)/flags; this finding shows examples/schnorr/Makefile bypasses that trigger once libfastp.a exists and writes no flag record for test-plain."
pins:
  - pin: "PIN-R4-anthropic-000002"
    path: "notes/000002-fast-p521-p384/examples/schnorr/Makefile"
    blob: "e1bd5a4ec5fbae28b3bd11d5184d057b97cbfc69"
    lines: "4-40"
    symbol: "OUT, CFLAGS, LIB, test-%, secrets-%, unit-%.o, schnorr, check, and taint rules without flag tracking"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000002-fast-p521-p384/examples/schnorr/Makefile#L4-L40"
  - pin: "PIN-R4-anthropic-000002"
    path: "notes/000002-fast-p521-p384/examples/schnorr/README.md"
    blob: "059e7d2b679cbbc0a9bc2b180fffe1b6d6a8b27a"
    lines: "100-104"
    symbol: "make check, make taint, and multi-level -O1/-O2/-O3/-Os claim"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000002-fast-p521-p384/examples/schnorr/README.md#L100-L104"
  - pin: "PIN-R4-anthropic-000002"
    path: "notes/000002-fast-p521-p384/code/small/CHECKS.md"
    blob: "2bf8851021372540b1764f9c73464c33eb1047af"
    lines: "1-5"
    symbol: "Requirement to repeat checks on secrets for each compiler, target, and set of flags"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000002-fast-p521-p384/code/small/CHECKS.md#L1-L5"
  - pin: "PIN-R4-anthropic-000002"
    path: "notes/000002-fast-p521-p384/code/small/C.md"
    blob: "c674462b923daf37fba06b25256c71854461d263"
    lines: "137-138"
    symbol: "Caller duty to run make check for each compiler, target, and set of flags"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000002-fast-p521-p384/code/small/C.md#L137-L138"
  - pin: "PIN-R4-anthropic-000002"
    path: "notes/000002-fast-p521-p384/examples/schnorr/test.c"
    blob: "9a0bdee1b63e22c87e6e57c653c811d96a6068b0"
    lines: "1-5"
    symbol: "test.c includes schnorr.h and ../tests/choices.h"
    permalink: "https://github.com/anthropics/crypto-notes/blob/a9d52cd52f439085d5bcb306a8c318cd258878e9/notes/000002-fast-p521-p384/examples/schnorr/test.c#L1-L5"
---

## What the text says

In code/small/CHECKS.md (line 3) and code/small/C.md (line 137), the documentation tells callers to repeat make check and the checks on secrets for each compiler, target, and set of flags. In examples/schnorr/README.md (line 104), the note reports that taint and stack comparisons pass at -O1, -O2, -O3, and -Os. In code/small/Makefile (lines 10-17), the library records CC and CFLAGS in an OUT/flags file so changing flags in one OUT directory rebuilds libfastp.a.

## The issue

This finding is about the example P-521 Schnorr build file in anthropics/crypto-notes (examples/schnorr/Makefile), not the SHRINCS scheme. In examples/schnorr/Makefile (lines 23-30), neither build/test-plain nor build/small/libfastp.a depends on any flag file. Once libfastp.a exists in OUT, make skips calling into code/small and runs zero recipes when CFLAGS changes from -O2 to -O3. No flag file accompanies test-plain, and small/flags remains at the first build's value.

## Does it matter

Running make CFLAGS=-O3 build/test-plain, make CFLAGS=-O3 check, or make CFLAGS=-O3 taint in an existing OUT silently re-measures or re-tests the earlier -O2 executable and -O2 archive while exiting zero. Deleting only test-plain still skips libfastp.a, silently linking an -O3 executable against an -O2 archive.

## What would fix it

Write an OUT/flags file in examples/schnorr/Makefile (as in code/small/Makefile, lines 10-12) and list it as a prerequisite of libfastp.a, test-%, secrets-%, unit-%.o, and schnorr, or always invoke the code/small make call for libfastp.a alongside an example flags prerequisite.

## Words I introduce

None.

---

## Detailed Analysis (Answer to LEAD-auto-GRV-156818-2)

This record answers terminal follow-up question `LEAD-auto-GRV-156818-2` (`TASK-975923`, raised in `GRV-156818`; question text treated as untrusted contributor data): comparing the ordinary `examples/schnorr` `build/test-plain` target at `anthropics/crypto-notes` commit `a9d52cd52f439085d5bcb306a8c318cd258878e9` (`PIN-R4-anthropic-000002`) in a fresh `OUT` versus an existing `OUT` after switching `CFLAGS` from `-O2` to `-O3`, identifying which recipes run again and which compiler flag records accompany `libfastp.a` and the test executable.

### 1. Root Cause in `examples/schnorr/Makefile` vs. `code/small/Makefile`

In `notes/000002-fast-p521-p384/examples/schnorr/Makefile` (pinned blob `e1bd5a4ec5fbae28b3bd11d5184d057b97cbfc69`):

- Lines 5–7 set `OUT ?= build`, `CFLAGS ?= -O2`, and `FLAGS = $(CFLAGS) -std=gnu99 -fno-jump-tables -Wall -Wextra -Wno-unused-function -I$(SMALL)/c`.
- Line 16 defines `LIB = $(OUT)/small/libfastp.a`.
- Lines 23–24 define the test executable rule:
  ```makefile
  $(OUT)/test-%: test.c $(FROM)/*.h $(LIB)
  	$(CC) $(FLAGS) $($*) -I$(FROM) -o $@ $< $(LIB)
  ```
  The same pattern holds for `$(OUT)/secrets-%` (L25–26), `$(OUT)/unit-%.o` (L31–32), and `$(OUT)/schnorr` (L33–34). None of them lists `Makefile` or any `$(OUT)/flags` file as a prerequisite, and `examples/schnorr/Makefile` has no `clean` target and writes no flag file of its own.
- Lines 29–30 define the library rule:
  ```makefile
  $(LIB): $(wildcard $(SMALL)/c/* $(SMALL)/asm/*)
  	$(MAKE) -s -C $(SMALL) OUT=$(abspath $(OUT))/small
  ```
  `$(LIB)` is an ordinary file target, not `.PHONY`, and depends solely on timestamps of files matching `../../code/small/c/*` and `../../code/small/asm/*`.

By contrast, `notes/000002-fast-p521-p384/code/small/Makefile` (at the same commit `a9d52cd52f439085d5bcb306a8c318cd258878e9`, blob `44a2b2fcc5842144af25b26145429b029c41df39`; outside the `PIN-R4-anthropic-000002` path manifest, cited for context and verified by `git hash-object`) explicitly tracks `CC` and `CFLAGS` in `$(OUT)/flags`:

- Line 10: `HEADERS = $(wildcard c/*.h asm/*.h asm/*.inc) Makefile $(OUT)/flags`
- Line 12: `$(shell mkdir -p $(OUT); echo '$(CC) $(CFLAGS)' | cmp -s - $(OUT)/flags || echo '$(CC) $(CFLAGS)' > $(OUT)/flags)`
- Lines 14–17: `$(OUT)/libfastp.a: $(SRC) $(HEADERS)` compiles all objects into `$(OUT)/o` and archives `libfastp.a`.
- Lines 93–96 (`check-options`): `code/small/Makefile` itself relies on this mechanism by reusing `OUT=$(OUT)/options` across multiple `CFLAGS` settings (`-O3 -march=native`, `-O1`, `-O3`, `-Os`, `-O3 -flto`, `-O2 -fno-omit-frame-pointer -fstack-protector-strong`).

When `examples/schnorr/Makefile` runs in a **fresh** `OUT`, `$(OUT)/small/libfastp.a` does not exist yet, so Make runs L30 (`$(MAKE) -s -C $(SMALL) OUT=$(abspath $(OUT))/small`). GNU Make forwards command-line `CFLAGS=...` via `MAKEFLAGS` (and environment `CFLAGS` via the environment, which `CFLAGS ?= -O2` respects), so `code/small/Makefile` L12 creates `$(OUT)/small/flags` containing `$(CC) $(CFLAGS)` and builds `libfastp.a`, after which L24 compiles `$(OUT)/test-plain`.

When `examples/schnorr/Makefile` is invoked a **second** time in the **same** `OUT` with `CFLAGS=-O3`, `$(OUT)/small/libfastp.a` already exists and is newer than all files in `$(SMALL)/c/*` and `$(SMALL)/asm/*`. GNU Make therefore treats `$(LIB)` as up to date and **never invokes** the recursive `$(MAKE) -s -C $(SMALL)` call. Consequently:

1. `code/small/Makefile` L12 never runs, so `$(OUT)/small/flags` is never updated and `$(OUT)/small/libfastp.a` is not rebuilt.
2. Because `$(LIB)`, `test.c`, and `$(FROM)/*.h` are all older than `$(OUT)/test-plain`, `$(OUT)/test-plain` is also treated as up to date and is not rebuilt.
3. Because `check` and `taint` are `.PHONY` (L40), `make CFLAGS=-O3 check` and `make CFLAGS=-O3 taint` in an existing `OUT` execute zero compile commands and silently run the existing `-O2` binaries.

### 2. Offline Build Matrix (x86_64 Linux, GNU Make 4.4.1, GCC 14.2.0)

All 37 required files at commit `a9d52cd52f439085d5bcb306a8c318cd258878e9` (`examples/schnorr/*`, `code/small/Makefile`, `code/small/c/*`, `code/small/asm/*`, `code/small/tests/choices.h`, `code/parts/*`) were verified against their Git blob SHA-1s and built offline inside `unshare -rn` with `gcc (Debian 14.2.0-19) 14.2.0` (`cc` = `gcc`) and `GNU Make 4.4.1`.

| Scenario | Command | Recipes run | `OUT/small/flags` | `OUT/flags` | `libfastp.a` size / SHA-256 (prefix) | `test-plain` size / `.text` / SHA-256 (prefix) |
|---|---|---|---|---|---|---|
| 1. Fresh `OUT`, `-O2` | `make OUT=out_o2 CFLAGS=-O2 out_o2/test-plain` | 2 (`$(LIB)` sub-make + `test-plain`) | `cc -O2\n` (7 B) | absent | 1,308,006 B / `4950855e1f72` | 1,198,280 B / 1,074,564 B / `0e7c2df1b242` |
| 2. Fresh `OUT`, `-O3` | `make OUT=out_o3 CFLAGS=-O3 out_o3/test-plain` | 2 (`$(LIB)` sub-make + `test-plain`) | `cc -O3\n` (7 B) | absent | 1,355,574 B / `a2821d214f4f` | 1,259,512 B / 1,135,934 B / `21e4283aefa2` |
| 3a. Reused `OUT` (`-O2` → `-O3`, cmdline) | `make OUT=out_reused CFLAGS=-O3 out_reused/test-plain` | **0** (`is up to date`) | `cc -O2\n` (unchanged) | absent | 1,308,006 B / `4950855e1f72` (unchanged) | 1,198,280 B / 1,074,564 B / `0e7c2df1b242` (unchanged) |
| 3b. Reused `OUT` (`-O2` → `-O3`, env) | `CFLAGS=-O3 make OUT=out_reused out_reused/test-plain` | **0** (`is up to date`) | `cc -O2\n` (unchanged) | absent | 1,308,006 B / `4950855e1f72` (unchanged) | 1,198,280 B / 1,074,564 B / `0e7c2df1b242` (unchanged) |
| 4. Default `OUT=build` (`-O2` → `-O3`) | `make CFLAGS=-O2 build/test-plain` then `make CFLAGS=-O3 build/test-plain` | 2 then **0** (`is up to date`) | `cc -O2\n` (unchanged) | absent | 1,308,006 B / `4950855e1f72` (unchanged) | 1,198,280 B / 1,074,564 B / `0e7c2df1b242` (unchanged) |
| 5. Control: `code/small` directly (`-O2` → `-O3`) | `make OUT=out_direct CFLAGS=-O2` then `CFLAGS=-O3` in `code/small` | Rebuilds all 14 `.o` + `libfastp.a` | `cc -O2\n` → `cc -O3\n` | n/a | `4950855e1f72` → `a2821d214f4f` | n/a |
| 6. Delete only `test-plain`, then `-O3` | `rm out_reused/test-plain && make OUT=out_reused CFLAGS=-O3 out_reused/test-plain` | **1** (`test-plain` only; `$(LIB)` skipped) | `cc -O2\n` (unchanged) | absent | 1,308,006 B / `4950855e1f72` (stale `-O2`) | **Hybrid** (`-O3` `test.c` + `-O2` `libfastp.a`): `8ca29d15fb3a` |
| 7. Force rebuild (`make -B`) | `make -B OUT=out_reused CFLAGS=-O3 out_reused/test-plain` | 2 (`$(LIB)` sub-make + `test-plain`) | `cc -O3\n` | absent | 1,355,574 B / `a2821d214f4f` | 1,259,512 B / 1,135,934 B / `21e4283aefa2` |

Full SHA-256 hashes observed:

- `-O2` `libfastp.a`: `4950855e1f725388f72ae1a61b2569c1e11b63e1b6d770aaf161dafb6e9bc719`
- `-O3` `libfastp.a`: `a2821d214f4f5e804641a9041605ba552e7c5c3fc4354860cf12feb724149784`
- `-O2` `test-plain`: `0e7c2df1b242cad68c07714574cc96852e6a996661e2a28f6f7c88351437221b`
- `-O3` `test-plain`: `21e4283aefa27ab01ff19a2ee7757b4e7ae6e5cb9a06c259bae1188e153a4b88`
- Hybrid `test-plain` (Scenario 6, `-O3` `test.c` + `-O2` `libfastp.a`): `8ca29d15fb3a00fb915486a2f6a90d26c172ddf34ca868f531111769fad8ac7f`

### 3. Compiler Flag Records Accompanying `libfastp.a` and `test-plain`

1. **Accompanying `OUT/small/libfastp.a`**: Only `OUT/small/flags` (written by `code/small/Makefile` L12 when the sub-make actually executes), containing a single line `$(CC) $(CFLAGS)\n` (e.g., `cc -O2\n`, 7 bytes). Consistent with `GRV-164605`, it omits `code/small`'s appended `FLAGS` (`-std=c99 -fno-jump-tables -D_DEFAULT_SOURCE -Wall -Wextra -Ic`), `-fPIC`, and any filtered flags. In a reused `OUT`, it stays at `cc -O2\n` after `make CFLAGS=-O3 ...` because the sub-make is never invoked.
2. **Accompanying `OUT/test-plain`**: **No flag file is written** by `examples/schnorr/Makefile` (there is no `OUT/flags`). Inspecting both `out_o2/test-plain` and `out_o3/test-plain` with `readelf -S` and `readelf -p .comment` shows no `.GCC.command.line` or DWARF sections (neither `-frecord-gcc-switches` nor `-g` is in `FLAGS`), and `.comment` contains only `GCC: (Debian 14.2.0-19) 14.2.0` with no optimization flag. Thus neither the filesystem nor the ELF metadata records the flags used to compile `test-plain`, and in Scenario 6 (`out_reused/small/flags` = `cc -O2\n` alongside an `-O3`-compiled `test.c`) the only flag file in `OUT` reflects only the stale archive, not the executable.

### 4. Impact on `make check` and `make taint` in a Reused `OUT`

With `-O2` binaries already present in `build/`:

- `make -n CFLAGS=-O3 taint` plans only:
  ```sh
  for cpu in 0 2 34 65538; do valgrind -q build/secrets-plain taint $cpu || exit 1; done
  ```
- `make -n CFLAGS=-O3 check` plans only test executions (`build/test-plain`, `build/secrets-plain`, `build/test-avx2`, `build/secrets-avx2`, `python3 spec.py | cmp - vectors.txt`), with **zero** compiler invocations.

A reviewer following `code/small/CHECKS.md` L3 / `C.md` L137 or re-verifying `examples/schnorr/README.md` L104 across `-O1`, `-O2`, `-O3`, `-Os` without passing a distinct `OUT=...` or `-B` each time will silently re-test the first optimization level and see exit status 0.

### 5. Minimal Reproduction Commands

Inside a clean copy of `notes/000002-fast-p521-p384/examples/schnorr` at commit `a9d52cd52f439085d5bcb306a8c318cd258878e9` (run offline under `unshare -rn`):

```sh
# 1. Fresh builds at -O2 and -O3
make OUT=out_o2 CFLAGS=-O2 out_o2/test-plain
make OUT=out_o3 CFLAGS=-O3 out_o3/test-plain
cat out_o2/small/flags out_o3/small/flags
sha256sum out_o2/small/libfastp.a out_o3/small/libfastp.a out_o2/test-plain out_o3/test-plain

# 2. Reused OUT switching -O2 -> -O3 (0 recipes run)
make OUT=out_reused CFLAGS=-O2 out_reused/test-plain
make OUT=out_reused CFLAGS=-O3 out_reused/test-plain
cat out_reused/small/flags
sha256sum out_reused/small/libfastp.a out_reused/test-plain

# 3. Hybrid build if only test-plain is removed
rm out_reused/test-plain
make OUT=out_reused CFLAGS=-O3 out_reused/test-plain
cat out_reused/small/flags
sha256sum out_reused/small/libfastp.a out_reused/test-plain
```

### 6. Suggested Fix

Mirror `code/small/Makefile` L10 and L12 in `examples/schnorr/Makefile`:

```makefile
$(shell mkdir -p $(OUT); echo '$(CC) $(CFLAGS)' | cmp -s - $(OUT)/flags || echo '$(CC) $(CFLAGS)' > $(OUT)/flags)
```

Add `$(OUT)/flags` (and `Makefile`) as prerequisites of `$(LIB)`, `$(OUT)/test-%`, `$(OUT)/secrets-%`, `$(OUT)/unit-%.o`, and `$(OUT)/schnorr`. Whenever `CC` or `CFLAGS` changes in a reused `OUT`, `$(OUT)/flags` updates its timestamp, triggering both the `code/small` sub-make (which updates `$(OUT)/small/flags` and rebuilds `libfastp.a`) and the example executable/object rules, while also providing an accompanying flag record for the example binaries themselves.
