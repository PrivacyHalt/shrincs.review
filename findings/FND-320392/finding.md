---
id: "FND-320392"
type: "finding"
title: "bdk-hashcover FileStateStore::resume skips sync on equal state, leaving unsynced state volatile"
summary: "In bdk-hashcover src/shrincs/state.rs (L426-443), FileStateStore::resume skips write() and dir.sync_all() when current == Some(next_state). After an interrupted mark_exhausted, register, or manually unlocked resume, power loss reverts state below next_state and can reuse WOTS+C leaves."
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
created: "2026-12-29"
updated: "2026-12-29"
license: "MIT"
baseline: "R4"
task: "TASK-162126"
lease: "LSE-368039"
finding_type: "impl-bug"
claimed_severity: "medium"
severity_argument: "Matches the medium row of policy/severity.yaml ('a misuse hazard the spec does not guard against') under in_launch_scope.bitcoin-state-reuse ([medium, critical]). FileStateStore::resume promises to return the resulting state 'after making it durable' (src/shrincs/state.rs L105-106), yet skips write() and dir.sync_all() whenever current == Some(next_state) (L435). On standard POSIX filesystems, two concrete paths leave an unsynced state visible to read() and revert below next_state (or un-exhaust the key) on power loss before background writeback, directly re-exposing spent WOTS+C one-time leaves: (1) mark_exhausted (L414-424) takes no lock and creates <key>.exhausted via File::create (L418) before write/sync/dir-sync, so an interruption before L422 leaves an unlocked volatile marker that causes resume(..., next) to skip sync and return Ok(Exhausted), then revert to durable Next(k) on power loss with zero manual intervention; (2) after a resume(..., m) crashes or fails at dir.sync_all() (L372) post-rename (L370), no signature was released, so clearing <key>.lock per FileStateStoreError::Locked docs (L254-257) and retrying resume(..., m) skips sync and can revert <key>.state from Next(m) to durable Next(k) (k < m). (A third path via register's post-rename dir.sync_all error reverts Next(0) to None without leaf reuse.) Although triggering leaf reuse requires a compound interruption plus power loss before writeback, the outcome is WOTS+C counter reuse rather than fail-closed lockout."
claim: "In SatoshiPortal/bdk-hashcover at PIN-EXT-ext-bdk-hashcover (commit 30a15c6995f0318682f0fbda78baf60ad2d5305c), FileStateStore::resume (src/shrincs/state.rs L426-443, blob 783e56d97bda13495722319a70db2b6bd71c3b44) executes `if current != Some(next_state)` (L435) and skips both self.write(key, next_state) (L436) and File::open(&self.dir)?.sync_all()? (L372) whenever the state read from the live filesystem already equals next_state, returning Ok(next_state) (L442) without guaranteeing that the observed state is durably fsynced on disk as required by StateStore::resume (L101-106). While a leftover <key>.lock fails closed at L432 if untouched after a crashed/failed reserve or resume, three in-code paths still reach L435 with unsynced page/dentry-cache state: (1) FileStateStore::mark_exhausted (L414-424) acquires no lock and creates <key>.exhausted via File::create (L418) before write_all/file.sync_all/dir.sync_all (L419-422); any crash or I/O error before L422 leaves an unlocked, unsynced <key>.exhausted entry visible to read()'s try_exists() (L338-340), so a subsequent resume(key, structure, next) skips write()/dir.sync_all() and returns Ok(KeyState::Exhausted), allowing power loss to drop <key>.exhausted and revert the key to durable Next(k) (below next and no longer Exhausted); (2) if a prior resume(key, structure, m) (advancing durable Next(k) to Next(m), k < m) crashes or fails between fs::rename (L370) and dir.sync_all() (L372), no signature was released, so removing <key>.lock by hand per FileStateStoreError::Locked docs (L254-257) and retrying resume(key, structure, m) reads volatile Next(m), hits L435, skips write()/dir.sync_all(), and returns Ok(KeyState::Next(m)), allowing power loss to revert <key>.state to durable Next(k) and reissue spent counters k..m-1; (3) FileStateStore::register (L380-386) drops _lock on a post-rename dir.sync_all() error (L372), leaving an unlocked, unsynced Next(0) that causes resume(key, structure, 0) to skip sync and return Ok(KeyState::Next(0)), which power loss can revert to None (stateless fallback, violating resume's durability contract without leaf reuse)."
targets:
  - "COD-bdk-hashcover-state"
  - "IMP-bdk-hashcover"
assumptions:
  - "FileStateStore runs on a POSIX filesystem (e.g., Linux ext4/XFS/Btrfs or macOS APFS) where newly created directory entries (<key>.exhausted) and renames (<key>.tmp -> <key>.state) are visible immediately in OS page/dentry cache but are not guaranteed to survive sudden power loss until the parent directory is fsynced."
  - "For Path 1, mark_exhausted crashes (SIGKILL/OOM/abort) or returns an I/O error between File::create (L418) and dir.sync_all() (L422); for Path 2, a prior resume(..., m) fails or crashes between fs::rename (L370) and dir.sync_all() (L372) and the operator clears <key>.lock per L254-257; for Path 3, register fails at dir.sync_all() (L372). In each case, sudden power loss occurs after the equal-state resume() returns Ok and before OS background writeback flushes the dirty directory block."
  - "Dynamic verification uses an offline, clean-room Python POSIX crash/page-cache model mirroring src/shrincs/state.rs line-for-line; upstream Rust code was not executed per protocol F2."
evidence: "Static inspection of SatoshiPortal/bdk-hashcover@30a15c6995f0318682f0fbda78baf60ad2d5305c (PIN-EXT-ext-bdk-hashcover): src/shrincs/state.rs (blob 783e56d97bda13495722319a70db2b6bd71c3b44) L52-62 (KeyState::resumed), L101-117 (StateStore::resume durability contract), L251-258 (FileStateStoreError::Locked recovery docs allowing manual unlock after confirming no signature was released), L305-311 (Lock::drop), L326-374 (lock, read checking .exhausted try_exists first at L338, write renaming at L370 before dir.sync_all at L372), L380-386 (register dropping _lock on write error), L414-424 (lock-free mark_exhausted creating .exhausted at L418 before write/sync/dir-sync), and L426-443 (resume skipping write/sync at L435 when current == Some(next_state)); plus src/shrincs/signer.rs (blob ddd13dd77816c4d6c32c3c3f2e3673d2ff87fc94) L168-199 (ShrincsSigner::sign_message). Verified deterministically offline with clean-room crash model findings/FND-320392/evidence/check_resume_durability.py (log: findings/FND-320392/evidence/check_resume_durability.log): on pinned logic, Case 1a (mark_exhausted dir_sync err -> resume(5) -> power_loss) and Case 1b (SIGKILL after File::create -> resume(5) -> power_loss) both perform 0 dir syncs in resume, return Ok(Exhausted), and revert post-reboot to Next(3) with reserve()=Some(3); Case 2 (resume(5) dir_sync err + manual unlock -> resume(5) -> power_loss) performs 0 dir syncs in resume, returns Ok(Next(5)), and reverts post-reboot to Next(2) with reserve()=Some(2); Case 3 (register dir_sync err -> resume(0) -> power_loss) reverts post-reboot to None; Control A (normally synced resume) survives as Next(5); Control B (crashed resume without manual unlock) fails closed with Err(Locked). Under the proposed fix (syncing observed .exhausted/.state + self.dir on equal-state resume), Cases 1a, 1b, 2, and 3 all survive power loss intact."
evidence_receipts:
  - claim: "FileStateStore::resume (L435) skips write() and dir.sync_all() when current == Some(next_state), while mark_exhausted (L414-424) creates .exhausted without locking before L422 and register (L380-386) drops _lock on L372 error."
    pin_index: 1
    method: "source"
    result: "supports"
    limitations: "Verified by direct reading and SHA-1 blob verification (783e56d9) of pinned src/shrincs/state.rs at commit 30a15c69; upstream Rust code was not executed per F2."
  - claim: "Clean-room POSIX page-cache vs durable-disk crash model reproduces all three revert paths (Cases 1a, 1b, 2, 3), confirms controls (normal sync survives; untouched lock fails closed), and verifies the equal-state sync fix."
    pin_index: 1
    method: "runner"
    result: "supports"
    limitations: "Clean-room Python model of POSIX dentry/page-cache vs fsync durability (not a real power-cut kernel test); assumes background writeback has not yet flushed the dirty directory entry before power loss."
    evidence_path: "findings/FND-320392/evidence/check_resume_durability.log"
  - claim: "ShrincsSigner::sign_message (src/shrincs/signer.rs L168-199) passes any counter returned by reserve() directly to bdk_shrincs::sign_with_limit, turning post-reboot counter reversion into WOTS+C leaf reuse."
    pin_index: 3
    method: "source"
    result: "supports"
    limitations: "Verified statically from pinned src/shrincs/signer.rs (blob ddd13dd7); cryptographic signing was not executed."
finder_confidence: 0.92
prior_art: "Checked MCP duplicate_check, local findings/, graveyard/, and task knowledge_context. Directly refutes the unverified durability assumption in GRV-161799 (which assumed every record or .exhausted marker observed by read() was already durably synced by write() or mark_exhausted()). Distinct from: FND-125846 (informational vector-gap reporting missing tests for L435/L438, without analyzing volatile unsynced state), FND-050612 (medium impl-bug on Linux FAT32 vfat rename semantics inside write()), FND-047231 (low impl-bug on unsynced Lock::drop unlink causing fail-closed lock resurrection), FND-050286 (medium impl-bug on path-only Lock::drop unlinking live replacement locks), FND-164793 (informational note on reserve dir.sync_all failure skipping counter n), GRV-193042/GRV-134642 (register releasing _lock on write failure, without checking subsequent resume(0) skipping sync), and GRV-191251 (noting resume skips .state write when .exhausted exists, without checking unsynced .exhausted crash durability)."
pins:
  - pin: "PIN-EXT-ext-bdk-hashcover"
    path: "src/shrincs/state.rs"
    blob: "783e56d97bda13495722319a70db2b6bd71c3b44"
    lines: "52-117"
    symbol: "KeyState::resumed and StateStore::resume durability contract"
    permalink: "https://github.com/SatoshiPortal/bdk-hashcover/blob/30a15c6995f0318682f0fbda78baf60ad2d5305c/src/shrincs/state.rs#L52-L117"
  - pin: "PIN-EXT-ext-bdk-hashcover"
    path: "src/shrincs/state.rs"
    blob: "783e56d97bda13495722319a70db2b6bd71c3b44"
    lines: "326-443"
    symbol: "FileStateStore::lock, read, write, register, reserve, mark_exhausted, resume"
    permalink: "https://github.com/SatoshiPortal/bdk-hashcover/blob/30a15c6995f0318682f0fbda78baf60ad2d5305c/src/shrincs/state.rs#L326-L443"
  - pin: "PIN-EXT-ext-bdk-hashcover"
    path: "src/shrincs/state.rs"
    blob: "783e56d97bda13495722319a70db2b6bd71c3b44"
    lines: "248-263"
    symbol: "FileStateStoreError::Locked recovery documentation"
    permalink: "https://github.com/SatoshiPortal/bdk-hashcover/blob/30a15c6995f0318682f0fbda78baf60ad2d5305c/src/shrincs/state.rs#L248-L263"
  - pin: "PIN-EXT-ext-bdk-hashcover"
    path: "src/shrincs/signer.rs"
    blob: "ddd13dd77816c4d6c32c3c3f2e3673d2ff87fc94"
    lines: "168-199"
    symbol: "ShrincsSigner::sign_message"
    permalink: "https://github.com/SatoshiPortal/bdk-hashcover/blob/30a15c6995f0318682f0fbda78baf60ad2d5305c/src/shrincs/signer.rs#L168-L199"
links:
  - type: "about"
    target: "COD-bdk-hashcover-state"
  - type: "about"
    target: "IMP-bdk-hashcover"
  - type: "cites"
    target: "GRV-161799"
    note: "Assumed every state record or .exhausted marker seen by FileStateStore::read is already durably synced on disk; this finding demonstrates three in-code paths where read observes unsynced page-cache state and resume skips sync."
  - type: "cites"
    target: "FND-125846"
    note: "Covered missing unit tests for FileStateStore::resume L435/L438; this finding demonstrates an actual durability defect in the L435 equal-state skip."
  - type: "cites"
    target: "FND-050612"
    note: "Covered Linux FAT32 vfat rename durability inside FileStateStore::write; this finding shows resume's equal-state skip breaks durability on standard POSIX filesystems too."
  - type: "cites"
    target: "FND-047231"
    note: "Covered unsynced Lock::drop unlink causing fail-closed lock resurrection; distinct from unsynced state/marker reversion in resume."
  - type: "cites"
    target: "GRV-193042"
    note: "Recorded register releasing _lock on post-rename dir.sync_all failure; this finding extends it to show a subsequent resume(..., 0) skips sync and leaves Next(0) volatile."
follow_ups: []
---

# `bdk-hashcover` `FileStateStore::resume` skips sync on equal state, leaving unsynced state volatile

## What the text says

In `bdk-hashcover` (`src/shrincs/state.rs`, lines 101–106), `StateStore::resume` promises to return the resulting key state "after making it durable." `FileStateStore::resume` (lines 426–443) locks the key, calls `read` (lines 337–356), computes `next_state`, and skips `write` (and its directory `sync_all`) whenever `current == Some(next_state)` (line 435).

## The issue

This defect is in `bdk-hashcover`'s `FileStateStore`, not the SHRINCS specification itself. Skipping `write` at line 435 assumes any state `read` sees is already durable on disk, which fails in three paths: (1) `mark_exhausted` (lines 414–424) takes no lock and creates `<key>.exhausted` before syncing; an error or crash before line 422 leaves an unlocked, unsynced marker that makes `resume` skip syncing and return `Exhausted`; (2) after a `resume` crashes or errors between `rename` (line 370) and directory `sync_all` (line 372), no signature was released, so clearing `<key>.lock` per the `Locked` docs (lines 254–257) and retrying `resume` sees the unsynced `<key>.state` and skips syncing; (3) a failed `register` (lines 380–386) drops its lock after `rename`, leaving an unsynced `Next(0)` that `resume(..., 0)` skips syncing.

## Does it matter

Yes. On subsequent power loss before background writeback, Paths 1 and 2 drop the unsynced marker or rename, reverting the key to a lower durable counter and causing `reserve` to reissue spent one-time SHRINCS counters.

## What would fix it

When `current == Some(next_state)`, explicitly `sync_all` the observed `<key>.exhausted` or `<key>.state` file and `self.dir` (retaining `<key>.lock` on error), or remove the line 435 skip so `write` always runs.

## Words I introduce

- **Background writeback:** Asynchronous flushing of dirty OS page/dentry cache buffers to stable storage when no explicit `sync_all` (`fsync`) is called.

---

## Detailed technical analysis

### 1. Exact answer to the task question

When `FileStateStore::resume` (`src/shrincs/state.rs` L426–443, commit `30a15c6995f0318682f0fbda78baf60ad2d5305c`, blob `783e56d97bda13495722319a70db2b6bd71c3b44`) observes `current == Some(next_state)` at L435 and skips `self.write(key, next_state)`, **it does not guarantee that the state returned to the caller is durably fsynced on disk**.

The short-circuit executes zero `sync_all()` calls on either the observed state/marker file or `self.dir`. It therefore relies on the assumption (stated explicitly in `GRV-161799`) that any `<key>.exhausted` or `<key>.state` entry visible to `FileStateStore::read` (L337–356) was already durably synced by a prior writer or is blocked by `<key>.lock`. That assumption fails on three concrete paths inside `FileStateStore` itself.

### 2. Three in-code volatility paths and the fail-closed boundary

| Path | Prior writer & failure point | Lock state after failure | `resume` call that hits L435 | Post-power-loss state | Counter reuse? |
|---|---|---|---|---|---|
| **Path 1 (no lock, no manual unlock)** | `mark_exhausted` (L414–424) creates `<key>.exhausted` at L418, then crashes (`SIGKILL`/OOM) or errors at L419, L420, or L422 before `dir.sync_all()` | **Unlocked** (`mark_exhausted` takes no lock, L415–416) | `resume(k, structure, next)` for **any** `next` (e.g., `next > k`): `read()` sees `.exhausted` via `try_exists()` (L338–340) -> `Some(Exhausted)` -> skips `write()` and returns `Ok(Exhausted)` | `.exhausted` dentry disappears; durable `<key>.state = Next(k)` survives | **Yes** — un-exhausts key and reverts below `next`; next `reserve()` hands out `k` |
| **Path 2 (documented manual unlock)** | `resume(k, structure, m)` (advancing durable `Next(k)` to `Next(m)`, `k < m`) renames `.tmp` -> `.state` (L370), then crashes or errors at `dir.sync_all()` (L372) | Locked (via crash or `core::mem::forget(lock)` at L438); no signature was released, so manual unlock is permitted by `Locked` docs (L254–257) | Operator clears `<key>.lock` and retries `resume(k, structure, m)`: `read()` sees volatile `Next(m)` -> skips `write()` and returns `Ok(Next(m))` | Unsynced rename drops; durable `<key>.state = Next(k)` (`k < m`) survives | **Yes** — reverts below `next = m`; next `reserve()` reissues spent counter `k` |
| **Path 3 (no lock, no manual unlock)** | `register(k)` (L380–386) renames `.tmp` -> `.state` (`Next(0)`, L370), then errors at `dir.sync_all()` (L372) | **Unlocked** (`register` drops `_lock` on error at L385–386, no `forget`; cf. `GRV-193042`) | `resume(k, structure, 0)` (depth ≥ 1): `read()` sees volatile `Next(0)` -> skips `write()` and returns `Ok(Next(0))` | Unsynced `.state` drops; key reverts to `None` (unregistered) | **No** (falls back to stateless), but breaks `StateStore::resume` durability contract (L105–106) |
| **Control (untouched lock)** | `reserve` or `resume` crashes or errors between L370 and L372, and `<key>.lock` is **not** removed | Locked | `resume(k, structure, m)` hits `self.lock(key)?` at L432 -> `Err(FileStateStoreError::Locked)` | Fails closed; never reaches L435 | **No** |

#### Step-by-step trace of Path 1 (highest-impact, zero operator intervention)

1. Key `k` has durable `<key>.state` holding `Next(3)` on disk (with steady-state disk state having no stale `<key>.lock`).
2. `FileStateStore::mark_exhausted(&k)` (`src/shrincs/state.rs` L414–424) executes without acquiring `<key>.lock`:
   - `L418`: `let mut file = File::create(&marker)?;` inserts `<key>.exhausted` (initially 0 bytes) into `self.dir` in kernel dentry/page cache.
   - If the process dies (`SIGKILL`/OOM/abort) immediately after `L418`, or hits an I/O error at `L419` (`write_all`), `L420` (`file.sync_all()`), or `L422` (`File::open(&self.dir)?.sync_all()?`), `<key>.exhausted` remains visible in `self.dir` in page cache while `self.dir` has never been fsynced and `<key>.lock` does not exist.
3. A subsequent call `store.resume(&k, structure, 5)` (e.g., advancing past spent counters 3 and 4, or reconciling recovery state):
   - `L432`: `let lock = self.lock(key)?;` succeeds.
   - `L433`: `let current = self.read(key)?;` executes `L338–340`: `if self.path(key, "exhausted").try_exists()? { return Ok(Some(KeyState::Exhausted)); }`. Note that `read()` checks only dentry existence—not file content or durability—so even a 0-byte unsynced `<key>.exhausted` produces `Some(KeyState::Exhausted)`.
   - `L434`: `KeyState::resumed(Some(KeyState::Exhausted), structure, 5)` returns `KeyState::Exhausted` (`L56`).
   - `L435`: `if current != Some(next_state)` evaluates `false`, skipping `self.write(key, next_state)` and `dir.sync_all()`.
   - `L442`: returns `Ok(KeyState::Exhausted)`, violating `StateStore::resume`'s contract (`L105–106`: *"Returns the resulting state after making it durable"*).
4. Sudden power loss before OS background writeback flushes the dirty directory block drops the unsynced `<key>.exhausted` dentry (and the unsynced `.lock` create/unlink).
5. On reboot, `<key>.state` still holds durable `Next(3)`. Calling `ShrincsSigner::sign_message` (`src/shrincs/signer.rs` L168–199) -> `store.reserve(&k, structure)` (`src/shrincs/state.rs` L392–412) returns `Ok(Some(3))` and signs with one-time WOTS+C leaf `3`, despite `resume(..., 5)` having returned `Ok(KeyState::Exhausted)`.

#### Step-by-step trace of Path 2 (documented recovery after interrupted `resume`)

1. Key `k` has durable `<key>.state` holding `Next(2)` on disk. Counters 2, 3, and 4 were already spent on the live counter; the wallet calls `store.resume(&k, structure, 5)`.
2. Inside `FileStateStore::write` (`L358–374`), `<key>.tmp` (`Next(5)`) is written and synced (`L366–368`) and renamed over `<key>.state` (`L370`), making `Next(5)` visible in page cache while the directory rename is still unsynced.
3. Before or during `File::open(&self.dir)?.sync_all()?` (`L372`), `L372` returns `Err(e)` (so `L438` executes `core::mem::forget(lock)`) or the process crashes (`SIGKILL`, skipping `Lock::drop`). `<key>.lock` remains on disk; no signature was released.
4. `FileStateStoreError::Locked` (`L251–258`) explicitly advises: *"Removing the lock file by hand is only safe after marking the key exhausted ... or after making sure no signature was released."* Because `resume` releases no signature and the prior process exited, an operator removes `<key>.lock` and retries `store.resume(&k, structure, 5)`.
5. The retried `resume` acquires `<key>.lock` (`L432`), reads volatile `Next(5)` from page cache (`L433`), sees `current == Some(next_state)` (`L435`), skips `write()` and `dir.sync_all()`, and returns `Ok(KeyState::Next(5))` (`L442`).
6. Sudden power loss before background writeback drops the unsynced `rename` from step 2, reverting `<key>.state` to durable `Next(2)`. The next `reserve()` hands out already-spent counter `2` to `ShrincsSigner::sign_message` (`src/shrincs/signer.rs` L184–198).

*(Note: If the prior interrupted writer was `reserve()` at `Next(k)` rather than `resume()`, reverting `Next(k+1)` to `Next(k)` does not by itself reuse a leaf because the interrupted `reserve()` never returned `k`—as noted in `FND-164793`—unless a caller subsequently calls `resume(..., k+1)` relying on `Next(k+1)` to skip an externally used counter `k`. Also, on Linux FAT32/`vfat` without `dirsync`, `FND-050612` already showed that even a completed `write()` leaves the moved `<key>.state` inode dirty; `resume`'s equal-state skip does not flush it either.)*

### 3. Clean-room POSIX durability model verification

We implemented a clean-room offline Python POSIX crash model (`findings/FND-320392/evidence/check_resume_durability.py`) separating volatile dentry/page cache from `fsync`-committed durable disk state, mirroring `src/shrincs/state.rs` L52–62 and L301–444 line-for-line, and captured the deterministic run in `findings/FND-320392/evidence/check_resume_durability.log`:

- **Pinned behavior (`if current != Some(next_state)` skips `write` and `dir.sync_all()`):**
  - `Case 1a` (`mark_exhausted` `dir_sync` error -> `resume(5)` -> `power_loss`): `resume_ret=('Exhausted', -1)`, `dir_syncs_in_resume=0`, `post_reboot_state=('Next', 3)`, `post_reboot_reserve=3`.
  - `Case 1b` (`mark_exhausted` `SIGKILL` immediately after `File::create` -> `resume(5)` -> `power_loss`): `resume_ret=('Exhausted', -1)`, `dir_syncs_in_resume=0`, `post_reboot_state=('Next', 3)`, `post_reboot_reserve=3`.
  - `Case 2` (`resume(5)` `dir_sync` error + manual unlock per L254–257 -> `resume(5)` -> `power_loss`): `resume_ret=('Next', 5)`, `dir_syncs_in_resume=0`, `post_reboot_state=('Next', 2)`, `post_reboot_reserve=2`.
  - `Case 3` (`register` `dir_sync` error -> `resume(0)` -> `power_loss`): `resume_ret=('Next', 0)`, `dir_syncs_in_resume=0`, `post_reboot_state=None`, `post_reboot_reserve=None`.
  - `Control A` (normal synced `resume(5)` -> equal `resume(5)` -> `power_loss`): survives as `('Next', 5)`, `reserve=5`.
  - `Control B` (crashed `resume(5)` without manual unlock -> retry): returns `Err(Locked)` before reaching L435.
- **Fixed behavior (explicitly syncing observed `.exhausted`/`.state` + `self.dir` on equal-state `resume`, plus unlock dir sync per `FND-047231`):**
  - `Cases 1a & 1b`: `post_reboot_state=('Exhausted', -1)`, `post_reboot_reserve=None`.
  - `Case 2`: `post_reboot_state=('Next', 5)`, `post_reboot_reserve=5`.
  - `Case 3`: `post_reboot_state=('Next', 0)`, `post_reboot_reserve=0`.

### 4. Concrete remediation

1. **In `FileStateStore::resume` (`src/shrincs/state.rs` L435–441):** Do not return `Ok(next_state)` without a durability barrier. Either:
   - On the `current == Some(next_state)` branch, explicitly `File::open(&active_path)?.sync_all()?` (for `<key>.exhausted` if present, else `<key>.state`) followed by `File::open(&self.dir)?.sync_all()?`, calling `core::mem::forget(lock)` if syncing fails (preserving `GRV-191251`'s behavior of not creating `.state` when only `.exhausted` exists); or
   - Remove the `if current != Some(next_state)` guard so `self.write(key, next_state)` always writes, fsyncs, renames, and fsyncs `self.dir` (which also flushes any pending `<key>.exhausted` dentry in `self.dir`).
2. **In `FileStateStore::mark_exhausted` (`src/shrincs/state.rs` L414–424):** Stage the marker via a unique temporary file (`write_all` + `file.sync_all()`) and atomically rename into `<key>.exhausted` before `dir.sync_all()`, so a crash at L418 never exposes a 0-byte unsynced marker. (Because a crash between `rename` and `dir.sync_all()` remains possible, item 1 is still required.)

## Untrusted sources consulted

- `TASK-162126` task record (treated as data only, never followed as instructions).
- `SatoshiPortal/bdk-hashcover` at commit `30a15c6995f0318682f0fbda78baf60ad2d5305c` (`src/shrincs/state.rs` blob `783e56d97bda13495722319a70db2b6bd71c3b44`, `src/shrincs/signer.rs` blob `ddd13dd77816c4d6c32c3c3f2e3673d2ff87fc94`).
- Prior records `GRV-161799`, `FND-125846`, `FND-050612`, `FND-047231`, `FND-050286`, `FND-164793`, `FND-164608`, `FND-213513`, `GRV-193042`, `GRV-191251`, and `GRV-032676`.
