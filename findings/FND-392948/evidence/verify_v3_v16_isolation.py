#!/usr/bin/env python3
"""Independent stdlib verification for witness v3..v16 P2MR isolation coverage.

Reads pinned files from BitcoinWaystone/bips (e656aaba7c98) and
shrincsnet/bitcoin-dev (d8b784533619) as data only. No upstream code is
imported, compiled, or executed, and no network access is performed.

Usage:
    python3 -I verify_v3_v16_isolation.py <waystone_dir> <bitcoin_dev_dir>
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

EXPECTED_BLOBS = {
    "waystone": {
        "bip-waystone.md": "5a058c6f8b4cdf093ff60449e61e902018ba35cd",
        "bip-0141.mediawiki": "442d9dd8bfc9816414ebc129dacd7e462f5d8c8a",
    },
    "bitcoin-dev": {
        "doc/p2mr-pqc.md": "3b020bd70810c933a4b8315e2915e1bd0ffa10ea",
        "src/script/interpreter.cpp": "2f3989308d270872db9e1c869b9084d232eb8925",
        "src/policy/policy.h": "a852f6290f7189660cb31a3e8ad2690700d4e897",
        "src/consensus/params.h": "2ef4a7cfca90de08e21ca1e8d2de9c5583b8f07a",
        "src/kernel/chainparams.cpp": "485b51301810b5da4cb362e265fe582821df3d91",
        "src/validation.cpp": "eba2764918c84faf84d79da5546a1df8e25420a5",
        "src/test/p2mr_tests.cpp": "ca0e2ed550a0428f227bc8214aacd1a8085b41d5",
        "src/test/transaction_tests.cpp": "95c09c65e77876e811fead8877e0f140eeaaa24d",
        "src/test/data/p2mr_script_vectors.json": "4e357b50574dc2e5c053ace195c1c0aa7d616b5c",
        "src/test/data/p2mr_hybrid_secp256k1_vectors.json": "8edc966210718e40727c6b632dbd650adea97970",
        "test/functional/feature_p2mr.py": "3e9387acd9aec9119c7053ecd25b466d0b985882",
    },
}


def git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def take(self, n: int) -> bytes:
        out = self.data[self.pos : self.pos + n]
        if len(out) != n:
            raise ValueError(f"truncated read: wanted {n}, got {len(out)}")
        self.pos += n
        return out

    def compact_size(self) -> int:
        b = self.take(1)[0]
        if b < 253:
            return b
        size_map = {253: 2, 254: 4, 255: 8}
        return int.from_bytes(self.take(size_map[b]), "little")


def parse_prevout_spk(hex_str: str) -> bytes:
    r = Reader(bytes.fromhex(hex_str))
    _amount = r.take(8)
    spk = r.take(r.compact_size())
    assert r.pos == len(r.data), "trailing bytes in CTxOut"
    return spk


def parse_tx_witnesses(hex_str: str) -> list[list[bytes]]:
    r = Reader(bytes.fromhex(hex_str))
    _version = r.take(4)
    segwit = r.data[r.pos] == 0 and r.data[r.pos + 1] == 1
    if segwit:
        r.take(2)
    nin = r.compact_size()
    for _ in range(nin):
        r.take(36)
        r.take(r.compact_size())
        r.take(4)
    nout = r.compact_size()
    for _ in range(nout):
        r.take(8)
        r.take(r.compact_size())
    wits = []
    if segwit:
        for _ in range(nin):
            nitems = r.compact_size()
            wits.append([r.take(r.compact_size()) for _ in range(nitems)])
    _locktime = r.take(4)
    assert r.pos == len(r.data), "trailing bytes in tx"
    return wits


def decode_witness_program(spk: bytes) -> tuple[int, bytes] | None:
    """BIP 141 / CScript::IsWitnessProgram (src/script/script.cpp L250-264)."""
    if len(spk) < 4 or len(spk) > 42:
        return None
    op = spk[0]
    if op == 0x00:
        ver = 0
    elif 0x51 <= op <= 0x60:
        ver = op - 0x50
    else:
        return None
    if spk[1] + 2 != len(spk):
        return None
    return ver, spk[2:]


def tagged_hash(tag: str, msg: bytes) -> bytes:
    th = hashlib.sha256(tag.encode("ascii")).digest()
    return hashlib.sha256(th + th + msg).digest()


def compact_size(n: int) -> bytes:
    if n < 253:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def compute_p2mr_root(control: bytes, script: bytes) -> bytes:
    leaf_ver = control[0] & 0xFE
    k = tagged_hash("TapLeaf", bytes([leaf_ver]) + compact_size(len(script)) + script)
    for off in range(1, len(control), 32):
        sib = control[off : off + 32]
        k = tagged_hash("TapBranch", k + sib if k < sib else sib + k)
    return k


def model_verify_witness_program(
    witversion: int,
    program: bytes,
    stack: list[bytes],
    *,
    is_p2sh: bool,
    p2mr_flag: bool,
    ecc_disabled: bool,
    discourage_upgradable: bool,
    buggy_ge2: bool,
) -> str:
    """Models VerifyWitnessProgram dispatch (interpreter.cpp L2175-2305) for v>=2."""
    assert witversion >= 2
    ver_match = (witversion >= 2) if buggy_ge2 else (witversion == 2)
    if ver_match and len(program) == 32 and not is_p2sh and p2mr_flag:
        st = list(stack)
        if len(st) == 0:
            return "SCRIPT_ERR_WITNESS_PROGRAM_WITNESS_EMPTY"
        if len(st) < 2:
            return "SCRIPT_ERR_WITNESS_PROGRAM_MISMATCH"
        if st[-1] and st[-1][0] == 0x50:
            if len(st) == 2:
                return "SCRIPT_ERR_WITNESS_PROGRAM_MISMATCH"
            st.pop()
        control = st.pop()
        script = st.pop()
        if len(control) < 1 or len(control) > 1 + 32 * 128 or (len(control) - 1) % 32 != 0:
            return "SCRIPT_ERR_TAPROOT_WRONG_CONTROL_SIZE"
        if not (control[0] & 1):
            return "SCRIPT_ERR_P2MR_CONTROL_BIT"
        if compute_p2mr_root(control, script) != program:
            return "SCRIPT_ERR_WITNESS_PROGRAM_MISMATCH"
        if len(control) == 1:
            return "P2MR_DEPTH_ZERO"
        leaf_ver = control[0] & 0xFE
        if leaf_ver == 0xC4:
            if ecc_disabled:
                return "SCRIPT_ERR_P2MR_ECC_DISABLED"
            if script == b"\x51" and len(st) == 0:
                return "SCRIPT_ERR_OK"
            return "P2MR_EXEC_ECC"
        if leaf_ver == 0xC2:
            return "P2MR_EXEC_PQC"
        return "P2MR_UNKNOWN_LEAF"
    if discourage_upgradable:
        return "SCRIPT_ERR_DISCOURAGE_UPGRADABLE_WITNESS_PROGRAM"
    return "SCRIPT_ERR_OK"


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: verify_v3_v16_isolation.py <waystone_dir> <bitcoin_dev_dir>")
    ws_dir = Path(sys.argv[1])
    bd_dir = Path(sys.argv[2])

    print("== 1. Blob SHA-1 verification ==")
    for group, root in [("waystone", ws_dir), ("bitcoin-dev", bd_dir)]:
        for rel, want in EXPECTED_BLOBS[group].items():
            got = git_blob_sha1(root / rel)
            assert got == want, f"blob mismatch for {rel}: got {got}, want {want}"
            print(f"OK {group}/{rel}: {got}")

    print("\n== 2. Waystone & BIP 141 specification checks ==")
    ws_lines = (ws_dir / "bip-waystone.md").read_text().splitlines()
    assert "with version number 2, and a 32-byte witness program" in ws_lines[64]
    assert "return bytes([0x52, 0x20]) + h" in ws_lines[145]
    assert ws_lines[175] == "## Test Vectors and Reference Code"
    assert ws_lines[177] == "Test vectors and reference code are to follow."
    bip141_lines = (ws_dir / "bip-0141.mediawiki").read_text().splitlines()
    assert "0x51 (<code>OP_1</code>) and 0x60 (<code>OP_16</code>)" in bip141_lines[85]
    assert "If the version byte is 1 to 16" in bip141_lines[108]
    print("bip-waystone.md L65 targets strictly version number 2 (32-byte program)")
    print("bip-waystone.md L146 p2mr_output_script emits strictly 0x52 0x20 || h")
    print("bip-waystone.md L176-178 has no test vectors yet ('to follow')")
    print("bip-0141.mediawiki L86, L109 reserves OP_1..OP_16 (0x51..0x60) for future extensions")

    print("\n== 3. Census of all checked-in bitcoin-dev P2MR vector prevouts ==")
    sv_path = bd_dir / "src/test/data/p2mr_script_vectors.json"
    hv_path = bd_dir / "src/test/data/p2mr_hybrid_secp256k1_vectors.json"
    script_vecs = json.loads(sv_path.read_text())
    hybrid_vecs = json.loads(hv_path.read_text())["vectors"]

    sv_counts: Counter[tuple[int, int]] = Counter()
    sv_progs: set[bytes] = set()
    ecc_true_witness: list[bytes] | None = None
    ecc_true_prog: bytes | None = None

    for row in script_vecs:
        spk = parse_prevout_spk(row["prevout"])
        dec = decode_witness_program(spk)
        assert dec is not None
        ver, prog = dec
        sv_counts[(ver, len(prog))] += 1
        sv_progs.add(prog)
        if row["comment"] == "no signature in the ECC leaf version":
            ecc_true_witness = parse_tx_witnesses(row["tx"])[0]
            ecc_true_prog = prog

    hv_counts: Counter[tuple[int, int]] = Counter()
    for row in hybrid_vecs:
        assert len(row["prevouts"]) == 1
        spk = parse_prevout_spk(row["prevouts"][0])
        dec = decode_witness_program(spk)
        assert dec is not None
        ver, prog = dec
        hv_counts[(ver, len(prog))] += 1

    print(f"p2mr_script_vectors.json: {len(script_vecs)} rows, (ver, len) counts = {dict(sv_counts)}")
    print(f"p2mr_hybrid_secp256k1_vectors.json: {len(hybrid_vecs)} rows, (ver, len) counts = {dict(hv_counts)}")
    assert sv_counts == {(2, 32): 152}
    assert hv_counts == {(2, 32): 8}
    assert len(sv_progs) == 1
    assert ecc_true_witness is not None and ecc_true_prog is not None
    print(f"Total checked-in P2MR rows = {len(script_vecs) + len(hybrid_vecs)}; witness v3..v16 prevouts = 0")

    print("\n== 4. Mutation equivalence on all 160 checked-in rows (witversion == 2 vs >= 2) ==")
    flag_sets = [
        (False, False, False),
        (False, False, True),
        (True, False, False),
        (True, False, True),
        (True, True, False),
        (False, True, False),
    ]
    checked = 0
    mismatches = 0
    for row in script_vecs:
        ver, prog = decode_witness_program(parse_prevout_spk(row["prevout"]))
        st = parse_tx_witnesses(row["tx"])[0]
        for p2mr_f, ecc_d, disc in flag_sets:
            a = model_verify_witness_program(ver, prog, st, is_p2sh=False, p2mr_flag=p2mr_f, ecc_disabled=ecc_d, discourage_upgradable=disc, buggy_ge2=False)
            b = model_verify_witness_program(ver, prog, st, is_p2sh=False, p2mr_flag=p2mr_f, ecc_disabled=ecc_d, discourage_upgradable=disc, buggy_ge2=True)
            checked += 1
            mismatches += int(a != b)
    for row in hybrid_vecs:
        ver, prog = decode_witness_program(parse_prevout_spk(row["prevouts"][0]))
        st = parse_tx_witnesses(row["tx"])[0]
        for p2mr_f, ecc_d, disc in flag_sets:
            a = model_verify_witness_program(ver, prog, st, is_p2sh=False, p2mr_flag=p2mr_f, ecc_disabled=ecc_d, discourage_upgradable=disc, buggy_ge2=False)
            b = model_verify_witness_program(ver, prog, st, is_p2sh=False, p2mr_flag=p2mr_f, ecc_disabled=ecc_d, discourage_upgradable=disc, buggy_ge2=True)
            checked += 1
            mismatches += int(a != b)
    assert mismatches == 0
    print(f"Compared {checked} (row, flag_set) evaluations across 160 rows: {mismatches} divergences")

    print("\n== 5. Distinguishing witness v3..v16 (0x5320||r .. 0x6020||r) isolation vectors ==")
    print(f"Using 32-byte non-zero root r = {ecc_true_prog.hex()} (ecc_true depth-5 0xc4 OP_TRUE leaf)")
    div_empty_cons = 0
    div_empty_std = 0
    div_one_cons = 0
    div_p2mr_std = 0
    div_p2mr_trip = 0
    for v in range(3, 17):
        spk = bytes([0x50 + v, 0x20]) + ecc_true_prog
        dec = decode_witness_program(spk)
        assert dec == (v, ecc_true_prog)

        # Case A: empty witness []
        a_ec = model_verify_witness_program(v, ecc_true_prog, [], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=False, buggy_ge2=False)
        b_ec = model_verify_witness_program(v, ecc_true_prog, [], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=False, buggy_ge2=True)
        assert a_ec == "SCRIPT_ERR_OK" and b_ec == "SCRIPT_ERR_WITNESS_PROGRAM_WITNESS_EMPTY"
        div_empty_cons += 1

        a_es = model_verify_witness_program(v, ecc_true_prog, [], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=True, buggy_ge2=False)
        b_es = model_verify_witness_program(v, ecc_true_prog, [], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=True, buggy_ge2=True)
        assert a_es == "SCRIPT_ERR_DISCOURAGE_UPGRADABLE_WITNESS_PROGRAM" and b_es == "SCRIPT_ERR_WITNESS_PROGRAM_WITNESS_EMPTY"
        div_empty_std += 1

        # Case B: 1-item witness [b"\x01"]
        a_1c = model_verify_witness_program(v, ecc_true_prog, [b"\x01"], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=False, buggy_ge2=False)
        b_1c = model_verify_witness_program(v, ecc_true_prog, [b"\x01"], is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=False, buggy_ge2=True)
        assert a_1c == "SCRIPT_ERR_OK" and b_1c == "SCRIPT_ERR_WITNESS_PROGRAM_MISMATCH"
        div_one_cons += 1

        # Case C: valid ecc_true P2MR witness [OP_TRUE, control]
        a_ps = model_verify_witness_program(v, ecc_true_prog, ecc_true_witness, is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=True, buggy_ge2=False)
        b_ps = model_verify_witness_program(v, ecc_true_prog, ecc_true_witness, is_p2sh=False, p2mr_flag=True, ecc_disabled=False, discourage_upgradable=True, buggy_ge2=True)
        assert a_ps == "SCRIPT_ERR_DISCOURAGE_UPGRADABLE_WITNESS_PROGRAM" and b_ps == "SCRIPT_ERR_OK"
        div_p2mr_std += 1

        a_pt = model_verify_witness_program(v, ecc_true_prog, ecc_true_witness, is_p2sh=False, p2mr_flag=True, ecc_disabled=True, discourage_upgradable=False, buggy_ge2=False)
        b_pt = model_verify_witness_program(v, ecc_true_prog, ecc_true_witness, is_p2sh=False, p2mr_flag=True, ecc_disabled=True, discourage_upgradable=False, buggy_ge2=True)
        assert a_pt == "SCRIPT_ERR_OK" and b_pt == "SCRIPT_ERR_P2MR_ECC_DISABLED"
        div_p2mr_trip += 1

    print(f"All 14 versions v3..v16 (0x53..0x60) diverge under witversion >= 2:")
    print(f"  empty witness, CONSENSUS|P2MR:      OK vs WITNESS_EMPTY ({div_empty_cons}/14)")
    print(f"  empty witness, STANDARD|P2MR:       DISCOURAGE vs WITNESS_EMPTY ({div_empty_std}/14)")
    print(f"  1-item witness, CONSENSUS|P2MR:     OK vs WITNESS_MISMATCH ({div_one_cons}/14)")
    print(f"  ecc_true witness, STANDARD|P2MR:    DISCOURAGE vs OK ({div_p2mr_std}/14)")
    print(f"  ecc_true witness, CONSENSUS|P2MR|ECC_DISABLED: OK vs ECC_DISABLED ({div_p2mr_trip}/14)")

    print("\n== 6. Static test-suite & activation-default checks in bitcoin-dev ==")
    interp = (bd_dir / "src/script/interpreter.cpp").read_text().splitlines()
    assert "witversion == 2 && program.size() == WITNESS_V2_P2MR_SIZE && !is_p2sh && (flags & SCRIPT_VERIFY_P2MR)" in interp[2241]
    params_h = (bd_dir / "src/consensus/params.h").read_text()
    assert "int P2MRHeight{std::numeric_limits<int>::max()};" in params_h
    policy_h = (bd_dir / "src/policy/policy.h").read_text()
    std_block = re.search(r"STANDARD_SCRIPT_VERIFY_FLAGS\{([^}]+)\}", policy_h, re.S)
    assert std_block and "SCRIPT_VERIFY_P2MR" not in std_block.group(1)
    fp2mr = (bd_dir / "test/functional/feature_p2mr.py").read_text()
    assert not re.search(r"\bOP_(?:[3-9]|1[0-6])\b", fp2mr)
    fund_calls = [ln.strip() for ln in fp2mr.splitlines() if "self.fund(" in ln]
    assert len(fund_calls) == 6
    tx_tests = (bd_dir / "src/test/transaction_tests.cpp").read_text()
    assert "SCRIPT_VERIFY_P2MR" not in tx_tests
    tx_loop = "\n".join(tx_tests.splitlines()[1374:1395])
    assert "for (int i{2}; i <= 16; ++i)" in tx_loop
    assert "VerifyScript" not in tx_loop and "VerifyWitnessProgram" not in tx_loop
    print("interpreter.cpp L2242: exact witversion == 2 predicate confirmed")
    print("params.h L116: P2MRHeight defaults to INT_MAX on all chains (including regtest)")
    print("policy.h L118-131: SCRIPT_VERIFY_P2MR absent from STANDARD_SCRIPT_VERIFY_FLAGS")
    print(f"feature_p2mr.py: 0 references to OP_3..OP_16; all {len(fund_calls)} self.fund() calls use native v2 32B scripts")
    print("transaction_tests.cpp L1375-1395: v2..v16 loop calls Solver and SpendsNonAnchorWitnessProg only (no VerifyScript)")

    for rel in ["test/functional/feature_taproot.py", "test/functional/p2p_segwit.py"]:
        p = bd_dir / rel
        if p.exists():
            assert "p2mr" not in p.read_text().lower()
            print(f"{rel}: 0 references to p2mr (runs with P2MR inactive)")

    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
