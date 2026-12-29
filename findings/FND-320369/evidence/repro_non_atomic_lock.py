#!/usr/bin/env python3
"""Clean-room offline model of bdk-hashcover FileStateStore::lock / reserve
(SatoshiPortal/bdk-hashcover@30a15c6995f0318682f0fbda78baf60ad2d5305c,
src/shrincs/state.rs L305-412, L454-492).

Compares:
  1. Local POSIX control using real O_WRONLY | O_CREAT | O_EXCL (mutual exclusion holds).
  2. Non-atomic O_EXCL model (NFSv2 LOOKUP+CREATE / non-atomic FUSE daemon /
     check-then-create SMB gateway), where two concurrent reserve() calls both
     acquire <key>.lock, read Next(0), write valid shrincs-state 1 Next(1)
     records, and return the identical counter 0.
  3. Secondary Lock::drop unlink amplification: holder A's unlink on drop
     admits a third caller C even under atomic O_CREAT | O_EXCL while B is
     still in flight before write().
"""

import hashlib
import os
import tempfile
import threading


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def format_record(key_bytes: bytes, state: str) -> str:
    key_hex = sha256_hex(key_bytes)
    body = f"shrincs-state 1\nkey {key_hex}\n{state}\n"
    check_hex = sha256_hex(body.encode("utf-8"))
    return f"{body}check {check_hex}\n"


def parse_record(key_bytes: bytes, content: str):
    lines = content.split("\n")
    if len(lines) != 5 or lines[4] != "":
        return None
    state_line = lines[2]
    if state_line == "state exhausted":
        state = ("exhausted", None)
    elif state_line.startswith("state next "):
        n_str = state_line[len("state next "):]
        if n_str != "0" and (not n_str or n_str[0] not in "123456789" or not n_str.isdigit()):
            return None
        state = ("next", int(n_str))
    else:
        return None
    if content != format_record(key_bytes, state_line):
        return None
    return state


def fsync_dir(dir_path: str) -> None:
    fd = os.open(dir_path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_state(dir_path: str, key_hex: str, key_bytes: bytes, state_line: str) -> None:
    tmp_path = os.path.join(dir_path, f"{key_hex}.tmp")
    state_path = os.path.join(dir_path, f"{key_hex}.state")
    content = format_record(key_bytes, state_line).encode("utf-8")
    with open(tmp_path, "wb") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, state_path)
    fsync_dir(dir_path)


def read_state(dir_path: str, key_hex: str, key_bytes: bytes):
    if os.path.exists(os.path.join(dir_path, f"{key_hex}.exhausted")):
        return ("exhausted", None)
    state_path = os.path.join(dir_path, f"{key_hex}.state")
    if not os.path.exists(state_path):
        return None
    with open(state_path, "rb") as f:
        content = f.read().decode("utf-8")
    return parse_record(key_bytes, content)


def run_local_posix_control(rounds: int = 200) -> tuple[int, int, int]:
    key_bytes = bytes([0x11] * 48)
    key_hex = key_bytes.hex()
    with tempfile.TemporaryDirectory() as d:
        write_state(d, key_hex, key_bytes, "state next 0")
        issued = []
        locked_errors = 0
        lock_path = os.path.join(d, f"{key_hex}.lock")

        for _ in range(rounds):
            barrier = threading.Barrier(2)
            round_results = [None, None]

            def worker(idx: int) -> None:
                barrier.wait()
                try:
                    fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                except FileExistsError:
                    round_results[idx] = ("locked", None)
                    return
                os.close(fd)
                try:
                    st = read_state(d, key_hex, key_bytes)
                    assert st is not None and st[0] == "next"
                    ctr = st[1]
                    write_state(d, key_hex, key_bytes, f"state next {ctr + 1}")
                    round_results[idx] = ("ok", ctr)
                finally:
                    try:
                        os.unlink(lock_path)
                    except FileNotFoundError:
                        pass

            t0 = threading.Thread(target=worker, args=(0,))
            t1 = threading.Thread(target=worker, args=(1,))
            t0.start()
            t1.start()
            t0.join()
            t1.join()
            for status, val in round_results:
                if status == "ok":
                    issued.append(val)
                elif status == "locked":
                    locked_errors += 1

        duplicates = len(issued) - len(set(issued))
        final_state = read_state(d, key_hex, key_bytes)
        assert final_state == ("next", len(issued))
        return len(issued), locked_errors, duplicates


def run_non_atomic_o_excl_race() -> tuple[list[int], tuple]:
    key_bytes = bytes([0x22] * 48)
    key_hex = key_bytes.hex()
    with tempfile.TemporaryDirectory() as d:
        write_state(d, key_hex, key_bytes, "state next 0")
        lock_path = os.path.join(d, f"{key_hex}.lock")
        lookup_barrier = threading.Barrier(2)
        read_barrier = threading.Barrier(2)
        a_finished = threading.Event()
        results = [None, None]

        def worker(idx: int) -> None:
            # Emulated LOOKUP + CREATE (NFSv2 / FUSE ENOSYS / non-atomic daemon)
            if os.path.exists(lock_path):
                results[idx] = ("locked", None)
                return
            lookup_barrier.wait()
            fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT, 0o666)
            os.close(fd)
            try:
                st = read_state(d, key_hex, key_bytes)
                assert st is not None and st[0] == "next"
                ctr = st[1]
                read_barrier.wait()
                # Serialize write() across A then B so neither hits a .tmp rename error
                if idx == 1:
                    a_finished.wait()
                write_state(d, key_hex, key_bytes, f"state next {ctr + 1}")
                results[idx] = ("ok", ctr)
            finally:
                try:
                    os.unlink(lock_path)
                except FileNotFoundError:
                    pass
                if idx == 0:
                    a_finished.set()

        t0 = threading.Thread(target=worker, args=(0,))
        t1 = threading.Thread(target=worker, args=(1,))
        t0.start()
        t1.start()
        t0.join()
        t1.join()

        final_state = read_state(d, key_hex, key_bytes)
        counters = [v for s, v in results if s == "ok"]
        return counters, final_state


def run_drop_amplification_race() -> tuple[list[int], tuple]:
    """Holder A runs non-writing resume(0) (L426-443, current == Some(Next(0)))
    concurrently with Holder B's reserve() over a non-atomic O_EXCL mount.
    A's Lock::drop unlinks <key>.lock while B is still before write(), admitting
    Holder C's reserve() even under atomic O_CREAT | O_EXCL; B and C both read
    Next(0) and return counter 0."""
    key_bytes = bytes([0x33] * 48)
    key_hex = key_bytes.hex()
    with tempfile.TemporaryDirectory() as d:
        write_state(d, key_hex, key_bytes, "state next 0")
        lock_path = os.path.join(d, f"{key_hex}.lock")
        lookup_barrier = threading.Barrier(2)
        b_read_done = threading.Event()
        a_dropped = threading.Event()
        c_finished = threading.Event()
        results = [None, None]

        def holder_a_resume() -> None:
            assert not os.path.exists(lock_path)
            lookup_barrier.wait()
            os.close(os.open(lock_path, os.O_WRONLY | os.O_CREAT, 0o666))
            try:
                st = read_state(d, key_hex, key_bytes)
                assert st == ("next", 0)
                b_read_done.wait()
                # resume(next=0): current == Some(Next(0)), skips write() (L435)
            finally:
                os.unlink(lock_path)
                a_dropped.set()

        def holder_b_reserve() -> None:
            assert not os.path.exists(lock_path)
            lookup_barrier.wait()
            os.close(os.open(lock_path, os.O_WRONLY | os.O_CREAT, 0o666))
            try:
                st = read_state(d, key_hex, key_bytes)
                assert st == ("next", 0)
                b_read_done.set()
                c_finished.wait()
                write_state(d, key_hex, key_bytes, f"state next {st[1] + 1}")
                results[0] = ("ok", st[1])
            finally:
                try:
                    os.unlink(lock_path)
                except FileNotFoundError:
                    pass

        def holder_c_reserve() -> None:
            # C uses real atomic O_CREAT | O_EXCL AFTER A's Lock::drop unlinked <key>.lock
            a_dropped.wait()
            fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
            os.close(fd)
            try:
                st = read_state(d, key_hex, key_bytes)
                assert st == ("next", 0)
                write_state(d, key_hex, key_bytes, f"state next {st[1] + 1}")
                results[1] = ("ok", st[1])
            finally:
                try:
                    os.unlink(lock_path)
                except FileNotFoundError:
                    pass
                c_finished.set()

        threads = [
            threading.Thread(target=holder_a_resume),
            threading.Thread(target=holder_b_reserve),
            threading.Thread(target=holder_c_reserve),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        final_state = read_state(d, key_hex, key_bytes)
        counters = [v for s, v in results if s == "ok"]
        return counters, final_state


if __name__ == "__main__":
    issued_n, locked_n, dup_n = run_local_posix_control(200)
    print(f"CASE 1 (local POSIX O_CREAT|O_EXCL control, 200 rounds): issued={issued_n}, locked={locked_n}, duplicates={dup_n}")
    assert dup_n == 0

    race_counters, race_final = run_non_atomic_o_excl_race()
    print(f"CASE 2 (non-atomic LOOKUP+CREATE model): returned_counters={race_counters}, final_state={race_final}")
    assert race_counters == [0, 0] and race_final == ("next", 1)

    amp_counters, amp_final = run_drop_amplification_race()
    print(f"CASE 3 (non-atomic resume/reserve + Lock::drop admitting atomic reserve C): returned_counters={amp_counters}, final_state={amp_final}")
    assert amp_counters == [0, 0] and amp_final == ("next", 1)
