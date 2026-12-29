#!/usr/bin/env python3
"""Clean-room POSIX durability model of SatoshiPortal/bdk-hashcover FileStateStore::resume.

Models src/shrincs/state.rs at PIN-EXT-ext-bdk-hashcover
(commit 30a15c6995f0318682f0fbda78baf60ad2d5305c, blob 783e56d97bda13495722319a70db2b6bd71c3b44)
with explicit separation between volatile page/dentry cache and fsynced durable disk state.
"""

from typing import Dict, Optional, Tuple


class LockedError(Exception):
    pass


class SimulatedIoError(Exception):
    pass


class SimulatedProcessCrash(Exception):
    """Represents SIGKILL/OOM/abort: skips Drop (does not unlink .lock)."""


class CrashFS:
    """Minimal POSIX filesystem separating volatile page/dentry cache from durable disk."""

    def __init__(self) -> None:
        self._next_ino = 1
        self.v_dir: Dict[str, int] = {}
        self.v_inodes: Dict[int, bytes] = {}
        self.d_dir: Dict[str, int] = {}
        self.d_inodes: Dict[int, bytes] = {}
        self.dir_sync_count = 0

    def create_new(self, name: str) -> int:
        if name in self.v_dir:
            raise FileExistsError(name)
        ino = self._next_ino
        self._next_ino += 1
        self.v_dir[name] = ino
        self.v_inodes[ino] = b""
        return ino

    def create_trunc(self, name: str) -> int:
        if name in self.v_dir:
            ino = self.v_dir[name]
            self.v_inodes[ino] = b""
            return ino
        ino = self._next_ino
        self._next_ino += 1
        self.v_dir[name] = ino
        self.v_inodes[ino] = b""
        return ino

    def write_all(self, ino: int, data: bytes) -> None:
        self.v_inodes[ino] = data

    def file_sync_all(self, ino: int) -> None:
        self.d_inodes[ino] = self.v_inodes[ino]

    def rename(self, src: str, dst: str) -> None:
        ino = self.v_dir.pop(src)
        self.v_dir[dst] = ino

    def remove_file(self, name: str) -> None:
        self.v_dir.pop(name, None)

    def try_exists(self, name: str) -> bool:
        return name in self.v_dir

    def read_file(self, name: str) -> Optional[bytes]:
        ino = self.v_dir.get(name)
        if ino is None:
            return None
        return self.v_inodes[ino]

    def dir_sync_all(self) -> None:
        self.dir_sync_count += 1
        self.d_dir = dict(self.v_dir)

    def sync_path(self, name: str) -> None:
        ino = self.v_dir.get(name)
        if ino is not None:
            self.file_sync_all(ino)

    def steady_state_flush(self) -> None:
        """Model OS background writeback after initial setup (prior lock unlinks already flushed)."""
        for ino in self.v_dir.values():
            self.d_inodes[ino] = self.v_inodes[ino]
        self.d_dir = dict(self.v_dir)

    def power_loss(self) -> None:
        """Drop all unsynced directory entries and unsynced file data."""
        self.v_dir = dict(self.d_dir)
        self.v_inodes = {
            ino: self.d_inodes.get(ino, b"")
            for ino in self.v_dir.values()
        }


def resumed_state(current: Optional[Tuple[str, int]], max_leaves: int, nxt: int) -> Tuple[str, int]:
    """Mirrors KeyState::resumed (src/shrincs/state.rs L52-62)."""
    if current is None:
        cand = ("Next", nxt)
    elif current[0] == "Next":
        cand = ("Next", max(current[1], nxt))
    else:
        cand = ("Exhausted", -1)
    if cand[0] == "Next" and cand[1] < max_leaves:
        return cand
    return ("Exhausted", -1)


class FileStateStoreModel:
    """Mirrors FileStateStore (src/shrincs/state.rs L301-444)."""

    def __init__(self, fs: CrashFS, sync_on_equal_resume: bool = False) -> None:
        self.fs = fs
        self.sync_on_equal_resume = sync_on_equal_resume

    def _lock(self, key: str) -> str:
        lp = f"{key}.lock"
        try:
            self.fs.create_new(lp)
            return lp
        except FileExistsError:
            raise LockedError(lp)

    def _unlock(self, lp: str) -> None:
        # Lock::drop (L307-311): remove_file without dir.sync_all
        self.fs.remove_file(lp)

    def read(self, key: str) -> Optional[Tuple[str, int]]:
        # L337-356: checks .exhausted existence first, then parses .state
        if self.fs.try_exists(f"{key}.exhausted"):
            return ("Exhausted", -1)
        raw = self.fs.read_file(f"{key}.state")
        if raw is None:
            return None
        text = raw.decode("utf-8").strip()
        if text == "state exhausted":
            return ("Exhausted", -1)
        assert text.startswith("state next ")
        return ("Next", int(text.split()[-1]))

    def write(
        self,
        key: str,
        state: Tuple[str, int],
        fail_at_dir_sync: Optional[str] = None,
    ) -> None:
        # L358-374: create tmp, write, file.sync_all, rename, dir.sync_all
        tmp = f"{key}.tmp"
        dst = f"{key}.state"
        body = b"state exhausted\n" if state[0] == "Exhausted" else f"state next {state[1]}\n".encode()
        ino = self.fs.create_trunc(tmp)
        self.fs.write_all(ino, body)
        self.fs.file_sync_all(ino)
        self.fs.rename(tmp, dst)
        if fail_at_dir_sync == "io":
            raise SimulatedIoError("dir.sync_all failed")
        if fail_at_dir_sync == "crash":
            raise SimulatedProcessCrash("SIGKILL before dir.sync_all")
        self.fs.dir_sync_all()

    def register(self, key: str, fail_at_dir_sync: Optional[str] = None) -> None:
        # L380-386: _lock drops on write error (no core::mem::forget)
        lp = self._lock(key)
        try:
            if self.read(key) is not None:
                raise RuntimeError("AlreadyRegistered")
            self.write(key, ("Next", 0), fail_at_dir_sync=fail_at_dir_sync)
        except SimulatedProcessCrash:
            raise
        except Exception:
            self._unlock(lp)
            raise
        self._unlock(lp)

    def reserve(self, key: str, max_leaves: int) -> Optional[int]:
        # L392-412
        lp = self._lock(key)
        forgot = False
        try:
            st = self.read(key)
            if st is None or st[0] == "Exhausted":
                return None
            c = st[1]
            if c >= max_leaves:
                nxt = ("Exhausted", -1)
                ret = None
            else:
                nxt = ("Next", c + 1) if (c + 1) < max_leaves else ("Exhausted", -1)
                ret = c
            try:
                self.write(key, nxt)
            except SimulatedIoError:
                forgot = True
                raise
            return ret
        finally:
            if not forgot:
                self._unlock(lp)

    def mark_exhausted(self, key: str, fail_point: Optional[str] = None) -> None:
        # L414-424: deliberately acquires no lock
        marker = f"{key}.exhausted"
        ino = self.fs.create_trunc(marker)
        if fail_point == "after_create_crash":
            raise SimulatedProcessCrash("SIGKILL after File::create(.exhausted)")
        self.fs.write_all(ino, b"exhausted\n")
        if fail_point == "before_file_sync_io":
            raise SimulatedIoError("file.sync_all failed")
        self.fs.file_sync_all(ino)
        if fail_point == "dir_sync_io":
            raise SimulatedIoError("dir.sync_all failed")
        if fail_point == "dir_sync_crash":
            raise SimulatedProcessCrash("SIGKILL before dir.sync_all")
        self.fs.dir_sync_all()

    def resume(
        self,
        key: str,
        max_leaves: int,
        nxt: int,
        fail_at_dir_sync: Optional[str] = None,
    ) -> Tuple[str, int]:
        # L426-443
        lp = self._lock(key)
        forgot = False
        try:
            current = self.read(key)
            next_state = resumed_state(current, max_leaves, nxt)
            if current != next_state:
                try:
                    self.write(key, next_state, fail_at_dir_sync=fail_at_dir_sync)
                except (SimulatedIoError, SimulatedProcessCrash):
                    forgot = True
                    raise
            elif self.sync_on_equal_resume:
                # Proposed fix: sync observed marker/state file and parent directory before returning
                if self.fs.try_exists(f"{key}.exhausted"):
                    self.fs.sync_path(f"{key}.exhausted")
                else:
                    self.fs.sync_path(f"{key}.state")
                self.fs.dir_sync_all()
            return next_state
        finally:
            if not forgot:
                self._unlock(lp)
                if self.sync_on_equal_resume:
                    # Also sync unlock (per FND-047231) so clean return cannot resurrect .lock
                    self.fs.dir_sync_all()


def run_suite(sync_on_equal_resume: bool) -> None:
    mode = (
        "FIXED (sync observed file + dir on equal resume)"
        if sync_on_equal_resume
        else "PINNED (skip write/sync when current == Some(next_state))"
    )
    print(f"=== {mode} ===")
    max_leaves = 16

    # Case 1a: Path 1 — mark_exhausted fails at dir.sync_all (no lock, no manual intervention)
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    store.resume("k1a", max_leaves, 3)
    fs.steady_state_flush()
    try:
        store.mark_exhausted("k1a", fail_point="dir_sync_io")
    except SimulatedIoError:
        pass
    syncs_before = fs.dir_sync_count
    res = store.resume("k1a", max_leaves, 5)
    syncs_after = fs.dir_sync_count
    fs.power_loss()
    post_state = store.read("k1a")
    post_reserve = store.reserve("k1a", max_leaves)
    print(
        f"Case 1a (mark_exhausted dir_sync err -> resume(5) -> power_loss): "
        f"resume_ret={res}, dir_syncs_in_resume={syncs_after - syncs_before}, "
        f"post_reboot_state={post_state}, post_reboot_reserve={post_reserve}"
    )

    # Case 1b: Path 1 — mark_exhausted SIGKILL immediately after File::create(.exhausted) (0-byte unsynced marker)
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    store.resume("k1b", max_leaves, 3)
    fs.steady_state_flush()
    try:
        store.mark_exhausted("k1b", fail_point="after_create_crash")
    except SimulatedProcessCrash:
        pass
    syncs_before = fs.dir_sync_count
    res = store.resume("k1b", max_leaves, 5)
    syncs_after = fs.dir_sync_count
    fs.power_loss()
    post_state = store.read("k1b")
    post_reserve = store.reserve("k1b", max_leaves)
    print(
        f"Case 1b (mark_exhausted SIGKILL after File::create -> resume(5) -> power_loss): "
        f"resume_ret={res}, dir_syncs_in_resume={syncs_after - syncs_before}, "
        f"post_reboot_state={post_state}, post_reboot_reserve={post_reserve}"
    )

    # Case 2: Path 2 — resume(5) errors/crashes after rename before dir.sync_all,
    # operator clears .lock per Locked docs (L254-257, no signature released), retries resume(5)
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    store.resume("k2", max_leaves, 2)
    fs.steady_state_flush()
    try:
        store.resume("k2", max_leaves, 5, fail_at_dir_sync="io")
    except SimulatedIoError:
        pass
    assert fs.try_exists("k2.lock")
    fs.remove_file("k2.lock")
    syncs_before = fs.dir_sync_count
    res = store.resume("k2", max_leaves, 5)
    syncs_after = fs.dir_sync_count
    fs.power_loss()
    post_state = store.read("k2")
    post_reserve = store.reserve("k2", max_leaves)
    print(
        f"Case 2 (resume(5) dir_sync err + manual unlock -> resume(5) -> power_loss): "
        f"resume_ret={res}, dir_syncs_in_resume={syncs_after - syncs_before}, "
        f"post_reboot_state={post_state}, post_reboot_reserve={post_reserve}"
    )

    # Case 3: Path 3 — register fails at dir.sync_all (drops _lock), then resume(0) skips write/sync
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    try:
        store.register("k3", fail_at_dir_sync="io")
    except SimulatedIoError:
        pass
    assert not fs.try_exists("k3.lock")
    syncs_before = fs.dir_sync_count
    res = store.resume("k3", max_leaves, 0)
    syncs_after = fs.dir_sync_count
    fs.power_loss()
    post_state = store.read("k3")
    post_reserve = store.reserve("k3", max_leaves)
    print(
        f"Case 3 (register dir_sync err -> resume(0) -> power_loss): "
        f"resume_ret={res}, dir_syncs_in_resume={syncs_after - syncs_before}, "
        f"post_reboot_state={post_state}, post_reboot_reserve={post_reserve}"
    )

    # Control A: Normal synced resume(5), then equal-state resume(5), then power_loss
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    store.resume("kA", max_leaves, 5)
    fs.steady_state_flush()
    res = store.resume("kA", max_leaves, 5)
    fs.power_loss()
    post_state = store.read("kA")
    post_reserve = store.reserve("kA", max_leaves)
    print(
        f"Control A (normal synced resume(5) -> equal resume(5) -> power_loss): "
        f"resume_ret={res}, post_reboot_state={post_state}, post_reboot_reserve={post_reserve}"
    )

    # Control B: Crashed resume(5) WITHOUT manual lock removal -> fails closed with Locked
    fs = CrashFS()
    store = FileStateStoreModel(fs, sync_on_equal_resume)
    store.resume("kB", max_leaves, 2)
    fs.steady_state_flush()
    try:
        store.resume("kB", max_leaves, 5, fail_at_dir_sync="crash")
    except SimulatedProcessCrash:
        pass
    try:
        store.resume("kB", max_leaves, 5)
        locked_outcome = "UNEXPECTED_OK"
    except LockedError:
        locked_outcome = "Err(Locked)"
    print(f"Control B (crashed resume(5) without manual unlock -> retry): {locked_outcome}")
    print()


if __name__ == "__main__":
    run_suite(sync_on_equal_resume=False)
    run_suite(sync_on_equal_resume=True)
