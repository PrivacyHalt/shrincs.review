#!/usr/bin/env python3
"""Clean-room verification of Wayscript 0xc2 empty-pubkey (Step 1.1) behavior
on P2MR spends and the Test Vectors checklist in bip-wayscript.md (L301-313).

Stdlib only; no network calls; executes no upstream code (Protocol F2).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from typing import Dict, List, Optional, Tuple


# --- Minimal BIP 340 / 341 / Waystone P2MR primitives ---

def compact_size(n: int) -> bytes:
    if n < 0:
        raise ValueError("negative length")
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def ser_script(script: bytes) -> bytes:
    return compact_size(len(script)) + script


def tagged_hash(tag: str, msg: bytes) -> bytes:
    tag_hash = hashlib.sha256(tag.encode("ascii")).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()


def taproot_tree_helper(script_tree):
    if isinstance(script_tree, tuple):
        leaf_version, script = script_tree
        h = tagged_hash("TapLeaf", bytes([leaf_version]) + ser_script(script))
        return ([((leaf_version, script), b"")], h)
    left, left_h = taproot_tree_helper(script_tree[0])
    right, right_h = taproot_tree_helper(script_tree[1])
    ret = [(leaf, c + right_h) for leaf, c in left] + [
        (leaf, c + left_h) for leaf, c in right
    ]
    if right_h < left_h:
        left_h, right_h = right_h, left_h
    return (ret, tagged_hash("TapBranch", left_h + right_h))


def p2mr_output_script(script_tree) -> bytes:
    info, h = taproot_tree_helper(script_tree)
    if any(len(path) > 32 * 128 for _, path in info):
        raise ValueError("Merkle path exceeds 128 levels")
    return bytes([0x52, 0x20]) + h


def p2mr_sign_script(script_tree, script_num: int, inputs: List[bytes]) -> List[bytes]:
    info, _ = taproot_tree_helper(script_tree)
    (leaf_version, script), path = info[script_num]
    control_block = bytes([leaf_version]) + path
    return list(inputs) + [script, control_block]


def serialize_witness(witness: List[bytes]) -> bytes:
    return compact_size(len(witness)) + b"".join(compact_size(len(x)) + x for x in witness)


# --- Minimal BIP 342 + Wayscript (0xc2) script execution model ---

OP_0 = 0x00
OP_1 = 0x51
OP_DROP = 0x75
OP_NOT = 0x91
OP_CHECKSIG = 0xAC
OP_CHECKSIGVERIFY = 0xAD
OP_CHECKSIGADD = 0xBA
OP_SUCCESS80 = 0x50

OP_SUCCESS_SET = (
    {80, 98}
    | set(range(126, 130))
    | set(range(131, 135))
    | {137, 138, 141, 142}
    | set(range(149, 154))
    | set(range(187, 255))
)

DEFINED_TYPES = {0x01, 0x02, 0x03, 0x40, 0x41, 0x42, 0x43}


def cast_to_bool(v: bytes) -> bool:
    for i, b in enumerate(v):
        if b != 0:
            if i == len(v) - 1 and b == 0x80:
                return False
            return True
    return False


def decode_cscriptnum(v: bytes, max_len: int = 4) -> Optional[int]:
    if len(v) > max_len:
        return None
    if len(v) == 0:
        return 0
    neg = bool(v[-1] & 0x80)
    raw = bytearray(v)
    raw[-1] &= 0x7F
    val = int.from_bytes(raw, "little")
    return -val if neg else val


def encode_cscriptnum(n: int) -> bytes:
    if n == 0:
        return b""
    neg = n < 0
    abs_n = -n if neg else n
    out = bytearray()
    while abs_n:
        out.append(abs_n & 0xFF)
        abs_n >>= 8
    if out[-1] & 0x80:
        out.append(0x80 if neg else 0x00)
    elif neg:
        out[-1] |= 0x80
    return bytes(out)


def parse_script_ops(script: bytes) -> Tuple[bool, bool, List[Tuple[int, Optional[bytes]]]]:
    """Decode script per BIP 342 L56-62.
    Returns (has_op_success, decode_ok, ops).
    """
    ops: List[Tuple[int, Optional[bytes]]] = []
    i = 0
    n = len(script)
    while i < n:
        op = script[i]
        i += 1
        if op in OP_SUCCESS_SET:
            return (True, True, ops)
        if 1 <= op <= 75:
            if i + op > n:
                return (False, False, ops)
            ops.append((op, script[i : i + op]))
            i += op
        elif op == 0x4C:  # OP_PUSHDATA1
            if i + 1 > n:
                return (False, False, ops)
            sz = script[i]
            i += 1
            if i + sz > n:
                return (False, False, ops)
            ops.append((op, script[i : i + sz]))
            i += sz
        else:
            ops.append((op, None))
    return (False, True, ops)


def validate_p2mr_wayscript(
    script_pubkey: bytes,
    witness: List[bytes],
    mode: str = "spec",
) -> Tuple[bool, str, int]:
    """Validate a P2MR spend under bip-waystone.md L65-82 + bip-wayscript.md L146-207.

    Modes:
      - "spec":       exact bip-wayscript.md Step 1.1 before Steps 1.2-1.5
      - "bug_swap":   checks sig.empty() (Step 1.5) BEFORE pubkey.empty() (Step 1.1)
      - "bug_t00":    omits Step 1.1 and defaults empty pubkey to t=0x00 (unknown type)
    Returns (valid, reason, budget_remaining).
    """
    assert len(script_pubkey) == 34 and script_pubkey[:2] == b"\x52\x20"
    r = script_pubkey[2:]
    budget = len(serialize_witness(witness))

    stack = list(witness)
    # bip-waystone.md L67: annex removal
    if len(stack) >= 2 and len(stack[-1]) > 0 and stack[-1][0] == 0x50:
        stack.pop()
    # bip-waystone.md L68
    if len(stack) < 2:
        return (False, "witness_too_short", budget)

    c = stack.pop()
    s = stack.pop()

    # bip-waystone.md L69
    if len(c) < 1 or (len(c) - 1) % 32 != 0:
        return (False, "bad_control_block_len", budget)
    m = (len(c) - 1) // 32
    if m > 128:
        return (False, "depth_gt_128", budget)

    v = c[0]
    k = tagged_hash("TapLeaf", bytes([v]) + ser_script(s))
    for j in range(m):
        ej = c[1 + 32 * j : 33 + 32 * j]
        if k < ej:
            k = tagged_hash("TapBranch", k + ej)
        else:
            k = tagged_hash("TapBranch", ej + k)
    if k != r:
        return (False, "merkle_root_mismatch", budget)
    if v != 0xC2:
        return (True, "undefined_leaf_version_succeed", budget)

    # BIP 342 L56-62: OP_SUCCESSx scan and opcode decoding
    has_op_success, decode_ok, ops = parse_script_ops(s)
    if has_op_success:
        return (True, "op_success_bypass", budget)
    if not decode_ok:
        return (False, "script_decode_fail", budget)

    # BIP 342 L63 + bip-wayscript.md L203: initial stack limits
    if len(stack) > 1000:
        return (False, "initial_stack_count_gt_1000", budget)
    for elem in stack:
        if len(elem) > 6000:
            return (False, "initial_stack_elem_gt_6000", budget)

    for op, data in ops:
        if data is not None:
            if len(data) > 520:
                return (False, "push_gt_520", budget)
            stack.append(data)
        elif op == OP_0:
            stack.append(b"")
        elif op == OP_1:
            stack.append(b"\x01")
        elif op == OP_DROP:
            if not stack:
                return (False, "stack_underflow", budget)
            stack.pop()
        elif op == OP_NOT:
            if not stack:
                return (False, "stack_underflow", budget)
            top = stack.pop()
            if len(top) > 520:
                return (False, "large_elem_read", budget)
            num = decode_cscriptnum(top, 4)
            if num is None:
                return (False, "scriptnum_overflow", budget)
            stack.append(b"\x01" if num == 0 else b"")
        elif op in (OP_CHECKSIG, OP_CHECKSIGVERIFY, OP_CHECKSIGADD):
            need = 3 if op == OP_CHECKSIGADD else 2
            if len(stack) < need:
                return (False, "checksig_stack_underflow", budget)
            pubkey = stack.pop()
            count_val = None
            if op == OP_CHECKSIGADD:
                count_bytes = stack.pop()
                if len(count_bytes) > 4:
                    return (False, "checksigadd_count_gt_4", budget)
                count_val = decode_cscriptnum(count_bytes, 4)
                if count_val is None:
                    return (False, "checksigadd_bad_count", budget)
            sig = stack.pop()

            # Step 1.1..1.5 under selected model
            if mode == "spec":
                # Step 1.1 (bip-wayscript.md L155): unconditional empty-pubkey failure
                if len(pubkey) == 0:
                    return (False, "step_1_1_empty_pubkey_fail", budget)
                t = pubkey[0]
                if len(sig) > 0:
                    if t in DEFINED_TYPES:
                        return (False, "defined_type_verify_not_used_in_this_test", budget)
                    # Unknown key type: cost 0 (L164), treated as successful (L193-194)
                    success = True
                else:
                    success = False
            elif mode == "bug_swap":
                # Buggy Model A: short-circuits empty sig BEFORE checking empty pubkey
                if len(sig) == 0:
                    success = False
                else:
                    if len(pubkey) == 0:
                        return (False, "step_1_1_empty_pubkey_fail", budget)
                    t = pubkey[0]
                    if t in DEFINED_TYPES:
                        return (False, "defined_type_verify_not_used_in_this_test", budget)
                    success = True
            elif mode == "bug_t00":
                # Buggy Model B: omits Step 1.1 and defaults empty pubkey to t = 0x00
                t = 0x00 if len(pubkey) == 0 else pubkey[0]
                if len(sig) > 0:
                    if t in DEFINED_TYPES:
                        return (False, "defined_type_verify_not_used_in_this_test", budget)
                    success = True
                else:
                    success = False
            else:
                raise ValueError(mode)

            # Step 1.5 (bip-wayscript.md L195-199)
            if op == OP_CHECKSIGVERIFY:
                if not success:
                    return (False, "step_1_5_checksigverify_fail", budget)
            elif op == OP_CHECKSIG:
                stack.append(b"\x01" if success else b"")
            elif op == OP_CHECKSIGADD:
                assert count_val is not None
                stack.append(encode_cscriptnum(count_val + (1 if success else 0)))
        else:
            raise ValueError(f"unsupported opcode 0x{op:02x}")

        if len(stack) > 1000:
            return (False, "stack_limit_gt_1000", budget)

    # BIP 342 L66: cleanstack + CastToBool
    if len(stack) != 1 or not cast_to_bool(stack[0]):
        return (False, "final_eval_false", budget)
    return (True, "valid", budget)


def git_blob_sha1(path: str) -> str:
    data = open(path, "rb").read()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def check_pinned_files(wayscript_path: Optional[str], waystone_path: Optional[str], bip342_path: Optional[str]) -> None:
    if wayscript_path:
        blob = git_blob_sha1(wayscript_path)
        assert blob == "bbe36819e707c2c717e83e26086d982b05427224", f"unexpected wayscript blob {blob}"
        lines = open(wayscript_path, "r", encoding="utf-8").read().splitlines()
        assert lines[154].strip() == "1. If *pubkey* is empty, fail.", f"L155 mismatch: {lines[154]}"
        assert lines[194].strip().startswith("5. Finish the opcode as in [BIP342]:"), f"L195 mismatch: {lines[194]}"
        tv_block = lines[300:314]
        bullets = [ln for ln in tv_block if ln.startswith("- ")]
        assert len(bullets) == 8, f"expected 8 Test Vectors bullets, got {len(bullets)}"
        empty_pubkey_mentions = [
            b for b in bullets
            if ("empty" in b.lower() and ("key" in b.lower() or "pubkey" in b.lower()))
            or "op_0" in b.lower()
            or "zero-length" in b.lower()
        ]
        assert len(empty_pubkey_mentions) == 0, f"unexpected empty-pubkey bullet: {empty_pubkey_mentions}"
        print(f"[PASS] bip-wayscript.md blob={blob}, L155 verified, 8/8 Test Vectors bullets have 0 empty-pubkey entries")
    if waystone_path:
        blob = git_blob_sha1(waystone_path)
        assert blob == "5a058c6f8b4cdf093ff60449e61e902018ba35cd", f"unexpected waystone blob {blob}"
        lines = open(waystone_path, "r", encoding="utf-8").read().splitlines()
        assert "0xc2" in lines[81], f"L82 mismatch: {lines[81]}"
        print(f"[PASS] bip-waystone.md blob={blob}, L82 verified")
    if bip342_path:
        blob = git_blob_sha1(bip342_path)
        assert blob == "d073b701ce785ab497d5d409640a16727af3a25b", f"unexpected bip342 blob {blob}"
        lines = open(bip342_path, "r", encoding="utf-8").read().splitlines()
        assert "public key size is zero" in lines[90], f"L91 mismatch: {lines[90]}"
        print(f"[PASS] bip-0342.mediawiki blob={blob}, L91 verified")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wayscript", help="Path to pinned bip-wayscript.md")
    ap.add_argument("--waystone", help="Path to pinned bip-waystone.md")
    ap.add_argument("--bip342", help="Path to pinned bip-0342.mediawiki")
    args = ap.parse_args()

    check_pinned_files(args.wayscript, args.waystone, args.bip342)

    cases = [
        # (name, leaf_script, inputs, expected_spec_valid, expected_spec_reason)
        ("bare OP_0 OP_CHECKSIG, sig=b''", b"\x00\xac", [b""], False, "step_1_1_empty_pubkey_fail"),
        ("bare OP_0 OP_CHECKSIG, sig=0x01", b"\x00\xac", [b"\x01"], False, "step_1_1_empty_pubkey_fail"),
        ("OP_0 OP_CHECKSIG OP_NOT, sig=b''", b"\x00\xac\x91", [b""], False, "step_1_1_empty_pubkey_fail"),
        ("OP_0 OP_CHECKSIG OP_NOT, sig=0x01", b"\x00\xac\x91", [b"\x01"], False, "step_1_1_empty_pubkey_fail"),
        ("OP_0 OP_CHECKSIG OP_DROP OP_1, sig=b''", b"\x00\xac\x75\x51", [b""], False, "step_1_1_empty_pubkey_fail"),
        ("OP_1 OP_0 OP_CHECKSIGADD, sig=b''", b"\x51\x00\xba", [b""], False, "step_1_1_empty_pubkey_fail"),
        ("OP_1 OP_0 OP_CHECKSIGADD, sig=0x01", b"\x51\x00\xba", [b"\x01"], False, "step_1_1_empty_pubkey_fail"),
        ("OP_0 OP_CHECKSIGVERIFY OP_1, sig=b''", b"\x00\xad\x51", [b""], False, "step_1_1_empty_pubkey_fail"),
        ("OP_0 OP_CHECKSIGVERIFY OP_1, sig=0x01", b"\x00\xad\x51", [b"\x01"], False, "step_1_1_empty_pubkey_fail"),
        # Contrast: 1-byte unknown key 0x00 (L306)
        ("contrast <0x00> OP_CHECKSIG, sig=b''", b"\x01\x00\xac", [b""], False, "final_eval_false"),
        ("contrast <0x00> OP_CHECKSIG, sig=0x01", b"\x01\x00\xac", [b"\x01"], True, "valid"),
        ("contrast <0x00> OP_CHECKSIG OP_NOT, sig=b''", b"\x01\x00\xac\x91", [b""], True, "valid"),
        ("contrast OP_1 <0x00> OP_CHECKSIGADD, sig=b''", b"\x51\x01\x00\xba", [b""], True, "valid"),
        # Precedence edge cases before Step 1.1
        ("precedence: empty witness -> underflow before 1.1", b"\x00\xac", [], False, "checksig_stack_underflow"),
        ("precedence: 5B count -> 4B check before 1.1", b"\x00\xba", [b"", b"\x01\x00\x00\x00\x00"], False, "checksigadd_count_gt_4"),
        ("precedence: OP_SUCCESS80 bypasses 1.1", b"\x00\xac\x50", [b""], True, "op_success_bypass"),
        ("precedence: 6000B sig reaches 1.1 (0 cost)", b"\x00\xac\x91", [b"\x01" * 6000], False, "step_1_1_empty_pubkey_fail"),
        ("precedence: 6001B sig fails L203 before 1.1", b"\x00\xac\x91", [b"\x01" * 6001], False, "initial_stack_elem_gt_6000"),
    ]

    print("\nDepth-0 (m=0) P2MR 0xc2 execution matrix:")
    print(f"{'Case':<48} | {'Spec':<28} | {'BugSwap':<18} | {'BugT00':<18}")
    print("-" * 120)

    for name, leaf_script, inputs, exp_valid, exp_reason in cases:
        tree = (0xC2, leaf_script)
        spk = p2mr_output_script(tree)
        wit = p2mr_sign_script(tree, 0, inputs)
        wlen = len(serialize_witness(wit))

        v_spec, r_spec, b_spec = validate_p2mr_wayscript(spk, wit, "spec")
        v_swap, r_swap, _ = validate_p2mr_wayscript(spk, wit, "bug_swap")
        v_t00, r_t00, _ = validate_p2mr_wayscript(spk, wit, "bug_t00")

        assert v_spec == exp_valid and r_spec == exp_reason, (
            f"{name}: expected ({exp_valid}, {exp_reason}), got ({v_spec}, {r_spec})"
        )
        assert b_spec == wlen, f"{name}: expected untouched budget {wlen}, got {b_spec}"

        print(
            f"{name:<48} | {('PASS' if v_spec else 'FAIL') + ':' + r_spec:<28} | "
            f"{('PASS' if v_swap else 'FAIL') + ':' + r_swap[:12]:<18} | "
            f"{('PASS' if v_t00 else 'FAIL') + ':' + r_t00[:12]:<18}"
        )

    # Confirm concrete scriptPubKey + witness hex for the primary bare and OP_NOT vectors (m=0)
    for label, sc in [("bare_00ac", b"\x00\xac"), ("not_00ac91", b"\x00\xac\x91"), ("add_5100ba", b"\x51\x00\xba")]:
        tree = (0xC2, sc)
        spk = p2mr_output_script(tree)
        wit = p2mr_sign_script(tree, 0, [b""])
        print(
            f"VECTOR {label}: spk={spk.hex()} witness={[x.hex() for x in wit]} ser_witness_len={len(serialize_witness(wit))}"
        )

    # Key assertions proving the verdict-separation gap:
    # 1. BugSwap STILL fails bare OP_0 OP_CHECKSIG with sig=b'' (not caught by verdict!)
    spk_bare = p2mr_output_script((0xC2, b"\x00\xac"))
    wit_bare = p2mr_sign_script((0xC2, b"\x00\xac"), 0, [b""])
    assert validate_p2mr_wayscript(spk_bare, wit_bare, "bug_swap")[0] is False
    # 2. BugSwap ACCEPTS OP_0 OP_CHECKSIG OP_NOT and OP_1 OP_0 OP_CHECKSIGADD with sig=b''
    spk_not = p2mr_output_script((0xC2, b"\x00\xac\x91"))
    wit_not = p2mr_sign_script((0xC2, b"\x00\xac\x91"), 0, [b""])
    assert validate_p2mr_wayscript(spk_not, wit_not, "bug_swap")[0] is True
    spk_add = p2mr_output_script((0xC2, b"\x51\x00\xba"))
    wit_add = p2mr_sign_script((0xC2, b"\x51\x00\xba"), 0, [b""])
    assert validate_p2mr_wayscript(spk_add, wit_add, "bug_swap")[0] is True
    # 3. BugT00 ACCEPTS bare OP_0 OP_CHECKSIG with sig=0x01 while passing 1-byte 0x00 (L306)
    wit_bare_nonempty = p2mr_sign_script((0xC2, b"\x00\xac"), 0, [b"\x01"])
    assert validate_p2mr_wayscript(spk_bare, wit_bare_nonempty, "bug_t00")[0] is True
    spk_00 = p2mr_output_script((0xC2, b"\x01\x00\xac"))
    wit_00_nonempty = p2mr_sign_script((0xC2, b"\x01\x00\xac"), 0, [b"\x01"])
    assert validate_p2mr_wayscript(spk_00, wit_00_nonempty, "bug_t00")[0] is True

    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
