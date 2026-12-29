#!/usr/bin/env python3
"""Offline push-aware OP_RETURN and conditional-branch census for hashstone 0xc2 vectors.

Reads already-fetched pinned blobs from a directory passed as argv[1] (no network calls,
no upstream code executed), verifies git blob SHA-1 OIDs against the pinned commits, and
audits OP_RETURN (0x6a), SCRIPT_ERR_OP_RETURN, and conditional opcodes across:
  - src/test/data/pq_script_assets.json (PIN-EXT-ext-hashstone-crypto / -rest)
  - bip-tapscript-c2/test-vectors.json (PIN-EXT-ext-hashstone-bips)
  - contrib/hashstone-vectors/results/{p521-2026-12-21,2026-12-21}.json (PIN-EXT-ext-hashstone-interop)
  - test/functional/{feature_tapscript_c2,feature_p2mr,feature_p521_tapscript}.py (PIN-EXT-ext-hashstone-rest)
  - src/test/large_stack_item_tests.cpp (PIN-EXT-ext-hashstone-rest)
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys

EXPECTED_BLOBS = {
    "pq_script_assets.json": "bbd10b27dfb115ee1d99ebb7a78e48ca36281e44",
    "bip-test-vectors.json": "0a57e3e2c891f327d31691cf13b0a9de43875a3f",
    "pq_script_assets_tests.cpp": "be665dc9f96bfee5ac12eb9f8e6eb0bba1ff159c",
    "interpreter.cpp": "49112ff94aa1f95e4c4afdda35a0b3d1d7162330",
    "script.cpp": "a23b3433484458fd0d57a14415bee5b0669fd0fb",
    "script_error.cpp": "ccb6010a032cfc3b628d8ee3006440aa6297dcc0",
    "feature_tapscript_c2.py": "7663202485a39eaaca42a053ce382aa869c32def",
    "feature_p2mr.py": "c1fc6617bdc7cff5e344d3e167ca3b77ddd38dc0",
    "feature_p521_tapscript.py": "1c7121fdd89c2baf8be839a70de4957ffcd21a39",
    "large_stack_item_tests.cpp": "4f3797fbca5c7a3d8903924486b6bd93447bdbe3",
    "p521-2026-12-21.json": "e4b89ddf9531854477d0afc4c470d71879f971d9",
    "2026-12-21.json": "87f37357f9226ca8cf838674f28d405e0e8f36fd",
    "bip-tapscript-c2.md": "5d3b3e8692ffc73f5a11abcc75c45c9cb4a6cd59",
}

OP_RETURN = 0x6A
COND_OPS = {
    0x63: "OP_IF",
    0x64: "OP_NOTIF",
    0x65: "OP_VERIF",
    0x66: "OP_VERNOTIF",
    0x67: "OP_ELSE",
    0x68: "OP_ENDIF",
}
OP_RETURN_ERR = "OP_RETURN was encountered"


def git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def decode_script_ops(script: bytes) -> tuple[list[tuple[int, bytes | None]], bool]:
    """Walk Bitcoin Script opcodes skipping push payloads."""
    ops: list[tuple[int, bytes | None]] = []
    i = 0
    n = len(script)
    truncated = False
    while i < n:
        op = script[i]
        i += 1
        if 1 <= op <= 0x4B:
            if i + op > n:
                truncated = True
                ops.append((op, None))
                break
            ops.append((op, script[i : i + op]))
            i += op
        elif op == 0x4C:
            if i + 1 > n:
                truncated = True
                ops.append((op, None))
                break
            ln = script[i]
            i += 1
            if i + ln > n:
                truncated = True
                ops.append((op, None))
                break
            ops.append((op, script[i : i + ln]))
            i += ln
        elif op == 0x4D:
            if i + 2 > n:
                truncated = True
                ops.append((op, None))
                break
            ln = int.from_bytes(script[i : i + 2], "little")
            i += 2
            if i + ln > n:
                truncated = True
                ops.append((op, None))
                break
            ops.append((op, script[i : i + ln]))
            i += ln
        elif op == 0x4E:
            if i + 4 > n:
                truncated = True
                ops.append((op, None))
                break
            ln = int.from_bytes(script[i : i + 4], "little")
            i += 4
            if i + ln > n:
                truncated = True
                ops.append((op, None))
                break
            ops.append((op, script[i : i + ln]))
            i += ln
        else:
            ops.append((op, b""))
    return ops, truncated


def extract_prevout_spk(prevout_hex: str) -> bytes:
    raw = bytes.fromhex(prevout_hex)
    # 8-byte little-endian value followed by CompactSize scriptPubKey
    pos = 8
    first = raw[pos]
    pos += 1
    if first < 0xFD:
        ln = first
    elif first == 0xFD:
        ln = int.from_bytes(raw[pos : pos + 2], "little")
        pos += 2
    elif first == 0xFE:
        ln = int.from_bytes(raw[pos : pos + 4], "little")
        pos += 4
    else:
        ln = int.from_bytes(raw[pos : pos + 8], "little")
        pos += 8
    return raw[pos : pos + ln]


def audit_vectors(label: str, path: pathlib.Path) -> None:
    rows = json.loads(path.read_text(encoding="utf-8"))
    print(f"=== {label} ({len(rows)} rows) ===")
    counts = {"success": 0, "failure": 0}
    by_wit_leaf: dict[tuple[str, str], dict[str, int]] = {}
    op_return_as_opcode: list[tuple[int, str, str]] = []
    op_return_in_push_payload = 0
    op_return_in_scriptsig = 0
    op_return_error_rows = 0
    cond_rows: list[tuple[int, str, str, str, str, list[str], str | None]] = []
    distinct_c2_scripts: set[bytes] = set()

    for idx, row in enumerate(rows):
        outcome = "success" if "success" in row else "failure"
        counts[outcome] += 1
        err = row.get("error")
        if err == OP_RETURN_ERR:
            op_return_error_rows += 1

        spend = row[outcome]
        spk = extract_prevout_spk(row["prevouts"][row["index"]])
        if len(spk) == 34 and spk[0] == 0x51 and spk[1] == 0x20:
            wit_kind = "P2TR(v1)"
        elif len(spk) == 34 and spk[0] == 0x52 and spk[1] == 0x20:
            wit_kind = "P2MR(v2)"
        else:
            wit_kind = f"other({spk.hex()[:8]})"

        ss = bytes.fromhex(spend.get("scriptSig", ""))
        if ss:
            ss_ops, _ = decode_script_ops(ss)
            if any(op == OP_RETURN for op, _ in ss_ops):
                op_return_in_scriptsig += 1

        wit = list(spend.get("witness", []))
        if len(wit) >= 2 and wit[-1].startswith("50"):
            wit = wit[:-1]

        if len(wit) < 2 or len(bytes.fromhex(wit[-1])) == 0:
            leaf_label = "short/empty-cb"
            key = (wit_kind, leaf_label)
            by_wit_leaf.setdefault(key, {"success": 0, "failure": 0})[outcome] += 1
            continue

        cb = bytes.fromhex(wit[-1])
        script = bytes.fromhex(wit[-2])
        leaf_ver = cb[0] & 0xFE
        leaf_label = f"0x{leaf_ver:02x}"
        key = (wit_kind, leaf_label)
        by_wit_leaf.setdefault(key, {"success": 0, "failure": 0})[outcome] += 1

        if leaf_ver == 0xC2:
            distinct_c2_scripts.add(script)

        ops, _ = decode_script_ops(script)
        opcodes = [op for op, _ in ops]
        if OP_RETURN in opcodes:
            op_return_as_opcode.append((idx, leaf_label, row.get("comment", "")))
        if any(payload is not None and OP_RETURN in payload for op, payload in ops if 1 <= op <= 0x4E):
            op_return_in_push_payload += 1
        if any(op in COND_OPS for op in opcodes):
            cond_names = [COND_OPS[op] for op in opcodes if op in COND_OPS]
            cond_rows.append(
                (idx, outcome, wit_kind, leaf_label, row.get("comment", ""), cond_names, err)
            )

    print(f"Total: {len(rows)} (success={counts['success']}, failure={counts['failure']})")
    print("Breakdown by (witness_type, leaf_version):")
    c2_total = c2_succ = c2_fail = 0
    for (wk, lv), d in sorted(by_wit_leaf.items()):
        tot = d["success"] + d["failure"]
        print(f"  {wk:10s} {lv:14s}: total={tot:3d} (success={d['success']:3d}, failure={d['failure']:3d})")
        if lv == "0xc2":
            c2_total += tot
            c2_succ += d["success"]
            c2_fail += d["failure"]
    print(f"Leaf-0xc2 total: {c2_total} (success={c2_succ}, failure={c2_fail}), distinct leaf scripts={len(distinct_c2_scripts)}")
    print(f"Rows with OP_RETURN (0x6a) as opcode in leaf script: {len(op_return_as_opcode)}")
    print(f"Rows with byte 0x6a inside push data only: {op_return_in_push_payload}")
    print(f"Rows with OP_RETURN (0x6a) in scriptSig: {op_return_in_scriptsig}")
    print(f"Rows expecting '{OP_RETURN_ERR}': {op_return_error_rows}")
    print(f"Rows with conditional opcodes (OP_IF/NOTIF/ELSE/ENDIF/VERIF/VERNOTIF): {len(cond_rows)}")
    for r in cond_rows:
        print(f"  row {r[0]} ({r[1]}, {r[2]}, {r[3]}): {r[4]} | ops={r[5]} | error={r[6]}")
    print()


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <dir-with-pinned-blobs>", file=sys.stderr)
        return 2
    base = pathlib.Path(sys.argv[1])

    print("=== Git Blob SHA-1 Verification ===")
    for name, expected in EXPECTED_BLOBS.items():
        actual = git_blob_sha1((base / name).read_bytes())
        assert actual == expected, f"Blob mismatch for {name}: got {actual}, expected {expected}"
        print(f"  OK {name}: {actual}")
    print()

    audit_vectors("src/test/data/pq_script_assets.json", base / "pq_script_assets.json")
    audit_vectors("bip-tapscript-c2/test-vectors.json", base / "bip-test-vectors.json")

    print("=== Functional Tests & Interop Reports ===")
    for pyname in ("feature_tapscript_c2.py", "feature_p2mr.py", "feature_p521_tapscript.py"):
        text = (base / pyname).read_text(encoding="utf-8")
        hits = [i + 1 for i, ln in enumerate(text.splitlines()) if "OP_RETURN" in ln or "op_return" in ln.lower()]
        print(f"  {pyname}: OP_RETURN lines = {hits}")

    lsi_text = (base / "large_stack_item_tests.cpp").read_text(encoding="utf-8")
    lsi_hits = [(i + 1, ln.strip()) for i, ln in enumerate(lsi_text.splitlines()) if "OP_RETURN" in ln]
    print(f"  large_stack_item_tests.cpp: OP_RETURN lines = {lsi_hits}")

    for rep in ("p521-2026-12-21.json", "2026-12-21.json"):
        data = json.loads((base / rep).read_text(encoding="utf-8"))
        results = data["results"]
        hits = [r for r in results if "return" in json.dumps(r).lower()]
        print(f"  {rep}: cases={len(results)}, return mentions={len(hits)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
