#!/usr/bin/env python3
"""Offline census of CScriptNum-reading opcodes in pq_script_assets.json and test-vectors.json.

Reads JSON vector files strictly as data (no upstream code executed). For every script-path
entry (stripping any trailing 0x50 annex), decodes all opcodes and simulates stack item
lengths for every executed CScriptNum-reading opcode (4-byte arithmetic, boolean, comparison,
stack-index, and OP_CHECKSIGADD; 5-byte OP_CHECKLOCKTIMEVERIFY and OP_CHECKSEQUENCEVERIFY).

Usage:
    python3 -I numeric_census.py /path/to/pq_script_assets.json [/path/to/test-vectors.json]
"""
import collections
import json
import subprocess
import sys
from pathlib import Path

OP_NAMES = {
    0x00: "OP_0", 0x4f: "OP_1NEGATE",
    0x51: "OP_1", 0x52: "OP_2", 0x53: "OP_3", 0x54: "OP_4", 0x55: "OP_5", 0x56: "OP_6",
    0x57: "OP_7", 0x58: "OP_8", 0x59: "OP_9", 0x5a: "OP_10", 0x5b: "OP_11", 0x5c: "OP_12",
    0x5d: "OP_13", 0x5e: "OP_14", 0x5f: "OP_15", 0x60: "OP_16",
    0x61: "OP_NOP", 0x63: "OP_IF", 0x64: "OP_NOTIF", 0x67: "OP_ELSE", 0x68: "OP_ENDIF",
    0x69: "OP_VERIFY", 0x6a: "OP_RETURN",
    0x6b: "OP_TOALTSTACK", 0x6c: "OP_FROMALTSTACK", 0x6d: "OP_2DROP", 0x6e: "OP_2DUP",
    0x6f: "OP_3DUP", 0x70: "OP_2OVER", 0x71: "OP_2ROT", 0x72: "OP_2SWAP", 0x73: "OP_IFDUP",
    0x74: "OP_DEPTH", 0x75: "OP_DROP", 0x76: "OP_DUP", 0x77: "OP_NIP", 0x78: "OP_OVER",
    0x79: "OP_PICK", 0x7a: "OP_ROLL", 0x7b: "OP_ROT", 0x7c: "OP_SWAP", 0x7d: "OP_TUCK",
    0x82: "OP_SIZE", 0x87: "OP_EQUAL", 0x88: "OP_EQUALVERIFY",
    0x8b: "OP_1ADD", 0x8c: "OP_1SUB", 0x8f: "OP_NEGATE", 0x90: "OP_ABS", 0x91: "OP_NOT",
    0x92: "OP_0NOTEQUAL", 0x93: "OP_ADD", 0x94: "OP_SUB", 0x9a: "OP_BOOLAND", 0x9b: "OP_BOOLOR",
    0x9c: "OP_NUMEQUAL", 0x9d: "OP_NUMEQUALVERIFY", 0x9e: "OP_NUMNOTEQUAL",
    0x9f: "OP_LESSTHAN", 0xa0: "OP_GREATERTHAN", 0xa1: "OP_LESSTHANOREQUAL",
    0xa2: "OP_GREATERTHANOREQUAL", 0xa3: "OP_MIN", 0xa4: "OP_MAX", 0xa5: "OP_WITHIN",
    0xa6: "OP_RIPEMD160", 0xa7: "OP_SHA1", 0xa8: "OP_SHA256", 0xa9: "OP_HASH160", 0xaa: "OP_HASH256",
    0xab: "OP_CODESEPARATOR", 0xac: "OP_CHECKSIG", 0xad: "OP_CHECKSIGVERIFY",
    0xae: "OP_CHECKMULTISIG", 0xaf: "OP_CHECKMULTISIGVERIFY",
    0xb1: "OP_CHECKLOCKTIMEVERIFY", 0xb2: "OP_CHECKSEQUENCEVERIFY",
    0xba: "OP_CHECKSIGADD",
}

CSCRIPTNUM_4B_OPS = {
    0x79, 0x7a,  # OP_PICK, OP_ROLL
    0x8b, 0x8c, 0x8f, 0x90, 0x91, 0x92,  # unary numeric
    0x93, 0x94, 0x9a, 0x9b, 0x9c, 0x9d, 0x9e, 0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xa4,  # binary numeric
    0xa5,  # OP_WITHIN
    0xba,  # OP_CHECKSIGADD
}
CSCRIPTNUM_5B_OPS = {0xb1, 0xb2}  # OP_CLTV, OP_CSV
ALL_CSCRIPTNUM_OPS = CSCRIPTNUM_4B_OPS | CSCRIPTNUM_5B_OPS

OP_SUCCESS_SET = (
    {80, 98, 126, 127, 128, 129, 131, 132, 133, 134, 137, 138, 141, 142, 149, 150, 151, 152, 153}
    | set(range(187, 255))
)


def parse_script(s: bytes):
    i, n = 0, len(s)
    toks = []
    while i < n:
        op = s[i]
        i += 1
        if op == 0:
            toks.append((op, b""))
        elif 1 <= op <= 0x4b:
            if i + op > n:
                return toks, "truncated_push"
            toks.append((op, s[i:i + op]))
            i += op
        elif op == 0x4c:
            if i + 1 > n:
                return toks, "truncated_push"
            ln = s[i]
            i += 1
            if i + ln > n:
                return toks, "truncated_push"
            toks.append((op, s[i:i + ln]))
            i += ln
        elif op == 0x4d:
            if i + 2 > n:
                return toks, "truncated_push"
            ln = int.from_bytes(s[i:i + 2], "little")
            i += 2
            if i + ln > n:
                return toks, "truncated_push"
            toks.append((op, s[i:i + ln]))
            i += ln
        elif op == 0x4e:
            if i + 4 > n:
                return toks, "truncated_push"
            ln = int.from_bytes(s[i:i + 4], "little")
            i += 4
            if i + ln > n:
                return toks, "truncated_push"
            toks.append((op, s[i:i + ln]))
            i += ln
        else:
            toks.append((op, None))
    return toks, None


def decode_cscriptnum(b: bytes, max_size: int = 4) -> int:
    if len(b) > max_size:
        raise ValueError("SCRIPTNUM_OVERFLOW")
    if not b:
        return 0
    res = 0
    for idx, byte in enumerate(b):
        res |= byte << (8 * idx)
    if b[-1] & 0x80:
        res &= ~(0x80 << (8 * (len(b) - 1)))
        res = -res
    return res


def encode_cscriptnum(v: int) -> bytes:
    if v == 0:
        return b""
    neg = v < 0
    av = -v if neg else v
    out = bytearray()
    while av:
        out.append(av & 0xff)
        av >>= 8
    if out[-1] & 0x80:
        out.append(0x80 if neg else 0x00)
    elif neg:
        out[-1] |= 0x80
    return bytes(out)


def cast_to_bool(b: bytes) -> bool:
    for i, x in enumerate(b):
        if x != 0:
            if i == len(b) - 1 and x == 0x80:
                return False
            return True
    return False


def simulate_numeric_operands(init_stack, script: bytes, leaf_version: int, expected_err, comment: str):
    """Simulate stack element sizes/values to log exact CScriptNum operand lengths."""
    toks, parse_err = parse_script(script)
    if any(op in OP_SUCCESS_SET for op, _ in toks):
        return [], "OP_SUCCESS"
    if parse_err:
        return [], parse_err
    max_elem = 6000 if leaf_version == 0xc2 else 520
    if len(init_stack) > 1000 or any(len(x) > max_elem for x in init_stack):
        return [], "INIT_STACK_LIMIT"

    # Count total signature opcodes so multi-check failure rows (e.g. row 45 "invalid second signature")
    # abort at the failing check rather than an earlier valid check.
    sig_ops_total = sum(1 for op, _ in toks if op in (0xac, 0xad, 0xba))
    sig_ops_seen = 0

    st = list(init_stack)
    alt = []
    cond = []
    records = []
    for op, data in toks:
        if op <= 0x4e:
            if len(data) > max_elem:
                return records, "PUSH_SIZE"
            if all(cond):
                st.append(data)
            continue
        if op in (0x63, 0x64):
            if not all(cond):
                cond.append(False)
                continue
            if not st:
                return records, "UNDERFLOW"
            v = st.pop()
            if len(v) > 1 or (len(v) == 1 and v[0] != 1):
                return records, "MINIMALIF"
            cond.append(len(v) == 1 if op == 0x63 else len(v) == 0)
            continue
        if op == 0x67:
            cond[-1] = (not cond[-1]) if all(cond[:-1]) else False
            continue
        if op == 0x68:
            cond.pop()
            continue
        if not all(cond):
            continue
        if op == 0x4f:
            st.append(b"\x81")
        elif 0x51 <= op <= 0x60:
            st.append(bytes([op - 0x50]))
        elif op in (0x61, 0xab):
            pass
        elif op == 0x69:
            if not st or not cast_to_bool(st.pop()):
                return records, "VERIFY"
        elif op == 0x6b:
            alt.append(st.pop())
        elif op == 0x6c:
            st.append(alt.pop())
        elif op == 0x6d:
            del st[-2:]
        elif op == 0x6e:
            st.extend(st[-2:])
        elif op == 0x6f:
            st.extend(st[-3:])
        elif op == 0x70:
            st.extend(st[-4:-2])
        elif op == 0x71:
            a, b = st[-6], st[-5]
            del st[-6:-4]
            st.extend([a, b])
        elif op == 0x72:
            st[-4], st[-2] = st[-2], st[-4]
            st[-3], st[-1] = st[-1], st[-3]
        elif op == 0x73:
            if cast_to_bool(st[-1]):
                st.append(st[-1])
        elif op == 0x75:
            st.pop()
        elif op == 0x76:
            st.append(st[-1])
        elif op == 0x77:
            del st[-2]
        elif op == 0x78:
            st.append(st[-2])
        elif op in (0x79, 0x7a):
            if len(st) < 2:
                return records, "UNDERFLOW"
            idx_bytes = st[-1]
            try:
                k = decode_cscriptnum(idx_bytes, 4)
            except ValueError:
                records.append((OP_NAMES[op], [len(idx_bytes)], "SCRIPTNUM_ERROR"))
                return records, "SCRIPTNUM_ERROR"
            records.append((OP_NAMES[op], [len(idx_bytes)], f"ok(n={k})"))
            st.pop()
            if k < 0 or k >= len(st):
                return records, "INVALID_INDEX"
            val = st[-1 - k]
            if op == 0x7a:
                del st[-1 - k]
            st.append(val)
        elif op == 0x7b:
            st[-3], st[-2], st[-1] = st[-2], st[-1], st[-3]
        elif op == 0x7c:
            st[-2], st[-1] = st[-1], st[-2]
        elif op == 0x7d:
            st.insert(-2, st[-1])
        elif op == 0x82:
            st.append(encode_cscriptnum(len(st[-1])))
        elif op in (0x87, 0x88):
            a, b = st.pop(), st.pop()
            eq = a == b
            if op == 0x88:
                if not eq:
                    return records, "EQUALVERIFY"
            else:
                st.append(b"\x01" if eq else b"")
        elif op in (0x8b, 0x8c, 0x8f, 0x90, 0x91, 0x92):
            if len(st) < 1:
                return records, "UNDERFLOW"
            x = st[-1]
            try:
                v = decode_cscriptnum(x, 4)
            except ValueError:
                records.append((OP_NAMES[op], [len(x)], "SCRIPTNUM_ERROR"))
                return records, "SCRIPTNUM_ERROR"
            records.append((OP_NAMES[op], [len(x)], f"ok(v={v})"))
            st.pop()
            if op == 0x91:
                res = 1 if v == 0 else 0
            elif op == 0x92:
                res = 1 if v != 0 else 0
            elif op == 0x8b:
                res = v + 1
            elif op == 0x8c:
                res = v - 1
            elif op == 0x8f:
                res = -v
            else:
                res = abs(v)
            st.append(encode_cscriptnum(res))
        elif op in (0x93, 0x94, 0x9a, 0x9b, 0x9c, 0x9d, 0x9e, 0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xa4):
            if len(st) < 2:
                return records, "UNDERFLOW"
            x1, x2 = st[-2], st[-1]
            try:
                v1 = decode_cscriptnum(x1, 4)
                v2 = decode_cscriptnum(x2, 4)
            except ValueError:
                records.append((OP_NAMES[op], [len(x1), len(x2)], "SCRIPTNUM_ERROR"))
                return records, "SCRIPTNUM_ERROR"
            records.append((OP_NAMES[op], [len(x1), len(x2)], f"ok({v1},{v2})"))
            st.pop()
            st.pop()
            res = (1 if v1 == v2 else 0) if op == 0x9c else 1
            st.append(encode_cscriptnum(res))
        elif op in (0xa6, 0xa7, 0xa8, 0xa9, 0xaa):
            st[-1] = b"\x00" * (20 if op in (0xa6, 0xa7, 0xa9) else 32)
        elif op in (0xac, 0xad):
            sig_ops_seen += 1
            if len(st) < 2:
                return records, "UNDERFLOW"
            pk = st.pop()
            sig = st.pop()
            if len(pk) == 0:
                return records, "EMPTY_PUBKEY"
            if len(sig) == 0:
                if op == 0xad:
                    return records, "CHECKSIGVERIFY_FAIL"
                st.append(b"")
            else:
                fail_here = bool(
                    expected_err
                    and ("Invalid" in expected_err or "weight" in expected_err)
                    and ("second signature" not in comment or sig_ops_seen == sig_ops_total)
                )
                if fail_here:
                    return records, "SIG_FAIL"
                if op == 0xac:
                    st.append(b"\x01")
        elif op == 0xba:
            sig_ops_seen += 1
            if len(st) < 3:
                return records, "UNDERFLOW"
            pk = st[-1]
            nbytes = st[-2]
            sig = st[-3]
            try:
                nv = decode_cscriptnum(nbytes, 4)
            except ValueError:
                records.append((OP_NAMES[op], [len(nbytes)], "SCRIPTNUM_ERROR"))
                return records, "SCRIPTNUM_ERROR"
            records.append((OP_NAMES[op], [len(nbytes)], f"ok(n={nv},siglen={len(sig)})"))
            if len(pk) == 0:
                return records, "EMPTY_PUBKEY"
            if len(sig) > 0 and expected_err and ("Invalid" in expected_err or "weight" in expected_err):
                return records, "SIG_FAIL"
            del st[-3:]
            st.append(encode_cscriptnum(nv + (1 if len(sig) > 0 else 0)))
        elif op in (0xae, 0xaf):
            return records, "TAPSCRIPT_MULTISIG"
        else:
            return records, f"OTHER_OP_0x{op:02x}"
    return records, "END"


def run_census(path: Path):
    blob = subprocess.check_output(["git", "hash-object", str(path)], text=True).strip()
    data = json.loads(path.read_text())
    print(f"=== {path.name} (blob {blob}, {len(data)} entries) ===")
    leaf_counts = collections.Counter()
    present_c2 = collections.Counter()
    present_all = collections.Counter()
    exec_sizes_c2 = collections.defaultdict(list)
    scriptnum_err_rows = []
    for idx, row in enumerate(data):
        err = row.get("error")
        comment = row.get("comment", "")
        if err and ("number" in err.lower() or "scriptnum" in err.lower()):
            scriptnum_err_rows.append((idx, err, comment))
        spend = row.get("success") or row.get("failure")
        wit = [bytes.fromhex(x) for x in spend.get("witness", [])]
        if len(wit) >= 2 and len(wit[-1]) >= 1 and wit[-1][0] == 0x50:
            wit = wit[:-1]
        if len(wit) < 2 or not wit[-1]:
            leaf_counts["no-script-path"] += 1
            continue
        lv = wit[-1][0] & 0xfe
        leaf_counts[f"0x{lv:02x}"] += 1
        toks, _ = parse_script(wit[-2])
        for op, _ in toks:
            if op in ALL_CSCRIPTNUM_OPS:
                present_all[OP_NAMES[op]] += 1
                if lv == 0xc2:
                    present_c2[OP_NAMES[op]] += 1
        if lv == 0xc2:
            recs, _ = simulate_numeric_operands(wit[:-2], wit[-2], lv, err, comment)
            for op_name, lens, status in recs:
                exec_sizes_c2[op_name].append((idx, lens, status, comment))
    print("Leaf breakdown:", dict(sorted(leaf_counts.items())))
    print("CScriptNum opcodes in script bytecode (all leaves):", dict(sorted(present_all.items())))
    print("CScriptNum opcodes in script bytecode (0xc2 leaves):", dict(sorted(present_c2.items())))
    absent_c2 = [OP_NAMES[op] for op in sorted(ALL_CSCRIPTNUM_OPS) if OP_NAMES[op] not in present_c2]
    print(f"CScriptNum opcodes ABSENT from all 0xc2 leaves ({len(absent_c2)}/{len(ALL_CSCRIPTNUM_OPS)}):")
    print(" ", ", ".join(absent_c2))
    print(f"Rows expecting script-number error ({len(scriptnum_err_rows)}):", scriptnum_err_rows)
    print("\nExecuted CScriptNum opcode operand byte-length summary in 0xc2 leaves:")
    for op_name in sorted(exec_sizes_c2):
        entries = exec_sizes_c2[op_name]
        all_lens = sorted({l for _, ls, _, _ in entries for l in ls})
        max_len = max(all_lens)
        over4 = [(idx, ls, st) for idx, ls, st, _ in entries if max(ls) > 4]
        rows = sorted({idx for idx, _, _, _ in entries})
        print(f"  {op_name:16s}: {len(entries):2d} executions across {len(rows):2d} rows {rows} | operand_byte_lengths={all_lens} | max={max_len}B | >4B={over4}")
    print()


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        run_census(Path(arg))
