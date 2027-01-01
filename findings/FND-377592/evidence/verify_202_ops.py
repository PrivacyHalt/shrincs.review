#!/usr/bin/env python3
"""Standalone stdlib verification for FND-377592.

Verifies Waystone P2MR output/witness construction (bip-waystone.md L65-82,
L108-164) and Wayscript 0xc2 script execution (bip-wayscript.md L114, L146-224,
inheriting BIP 342 L56-67, L128-132) on compact 202-non-push-opcode leaves.
Zero network calls, zero third-party dependencies.
"""

import hashlib

OP_FALSE = 0x00
OP_1 = 0x51
OP_16 = 0x60
OP_NOP = 0x61

# BIP 342 L57 OP_SUCCESSx opcodes
OP_SUCCESSX = (
    {80, 98}
    | set(range(126, 130))
    | set(range(131, 135))
    | {137, 138, 141, 142}
    | set(range(149, 154))
    | set(range(187, 255))
)


def compact_size(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def ser_script(s: bytes) -> bytes:
    return compact_size(len(s)) + s


def tagged_hash(tag: str, msg: bytes) -> bytes:
    tag_hash = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()


def taproot_tree_helper(script_tree):
    if isinstance(script_tree, tuple):
        leaf_version, script = script_tree
        h = tagged_hash("TapLeaf", bytes([leaf_version]) + ser_script(script))
        return ([((leaf_version, script), bytes())], h)
    left, left_h = taproot_tree_helper(script_tree[0])
    right, right_h = taproot_tree_helper(script_tree[1])
    ret = [(l, c + right_h) for l, c in left] + [(l, c + left_h) for l, c in right]
    if right_h < left_h:
        left_h, right_h = right_h, left_h
    return (ret, tagged_hash("TapBranch", left_h + right_h))


def p2mr_output_script(script_tree) -> bytes:
    info, h = taproot_tree_helper(script_tree)
    if any(len(path) > 32 * 128 for _, path in info):
        raise ValueError("Merkle path exceeds 128 levels")
    return bytes([0x52, 0x20]) + h


def p2mr_sign_script(script_tree, script_num: int, inputs: list[bytes]) -> list[bytes]:
    info, _ = taproot_tree_helper(script_tree)
    (leaf_version, script), path = info[script_num]
    control_block = bytes([leaf_version]) + path
    return inputs + [script, control_block]


def serialize_witness(stack: list[bytes]) -> bytes:
    return compact_size(len(stack)) + b"".join(compact_size(len(el)) + el for el in stack)


def cast_to_bool(el: bytes) -> bool:
    for i, b in enumerate(el):
        if b != 0:
            return not (i == len(el) - 1 and b == 0x80)
    return False


def eval_waystone_p2mr(
    spk: bytes,
    witness: list[bytes],
    enforce_legacy_op_limit: bool = False,
    enforce_legacy_script_size: bool = False,
):
    """Minimal P2MR + Wayscript 0xc2 model (NOP/push opcode subset)."""
    if len(spk) != 34 or spk[0] != 0x52 or spk[1] != 0x20:
        return False, "NOT_P2MR", {}
    r = spk[2:]
    w = list(witness)
    annex = None
    if len(w) >= 2 and len(w[-1]) > 0 and w[-1][0] == 0x50:
        annex = w.pop()
    if len(w) < 2:
        return False, "WITNESS_TOO_SHORT", {}
    c = w.pop()
    if len(c) < 1 or (len(c) - 1) % 32 != 0:
        return False, "BAD_CONTROL_LEN", {}
    m = (len(c) - 1) // 32
    if m > 128:
        return False, "MERKLE_DEPTH_EXCEEDED", {}
    s = w.pop()
    v = c[0]
    k = tagged_hash("TapLeaf", bytes([v]) + ser_script(s))
    leaf_hash = k
    for j in range(m):
        ej = c[1 + 32 * j : 33 + 32 * j]
        k = tagged_hash("TapBranch", k + ej if k < ej else ej + k)
    if k != r:
        return False, "MERKLE_ROOT_MISMATCH", {}
    if v != 0xC2:
        return True, "UNDEFINED_LEAF_VERSION_SUCCESS", {"m": m, "v": v}

    if enforce_legacy_script_size and len(s) > 10000:
        return False, "SCRIPT_ERR_SCRIPT_SIZE", {}

    ops = []
    pos = 0
    while pos < len(s):
        op = s[pos]
        pos += 1
        if op in OP_SUCCESSX:
            return True, "OP_SUCCESSX", {"op": op}
        if 1 <= op <= 75:
            if pos + op > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            ops.append((op, s[pos : pos + op]))
            pos += op
        elif op == 0x4C:
            if pos + 1 > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            n = s[pos]
            pos += 1
            if pos + n > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            ops.append((op, s[pos : pos + n]))
            pos += n
        elif op == 0x4D:
            if pos + 2 > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            n = int.from_bytes(s[pos : pos + 2], "little")
            pos += 2
            if pos + n > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            ops.append((op, s[pos : pos + n]))
            pos += n
        elif op == 0x4E:
            if pos + 4 > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            n = int.from_bytes(s[pos : pos + 4], "little")
            pos += 4
            if pos + n > len(s):
                return False, "BAD_PUSH_TRUNCATED", {}
            ops.append((op, s[pos : pos + n]))
            pos += n
        else:
            ops.append((op, None))

    if len(w) > 1000:
        return False, "STACK_SIZE_EXCEEDED", {}
    for el in w:
        if len(el) > 6000:
            return False, "INITIAL_STACK_ELEMENT_TOO_LARGE", {}

    stack = list(w)
    non_push_ops = 0
    for op, data in ops:
        if op > OP_16:
            non_push_ops += 1
            if enforce_legacy_op_limit and non_push_ops > 201:
                return False, "SCRIPT_ERR_OP_COUNT", {"non_push_ops": non_push_ops}
        if data is not None:
            if len(data) > 520:
                return False, "SCRIPT_PUSH_TOO_LARGE", {}
            stack.append(data)
        elif op == OP_FALSE:
            stack.append(b"")
        elif 0x51 <= op <= 0x60:
            stack.append(bytes([op - 0x50]))
        elif op == OP_NOP:
            pass
        else:
            return False, f"UNMODELLED_OP_{hex(op)}", {}
        if len(stack) > 1000:
            return False, "STACK_SIZE_EXCEEDED", {}

    if len(stack) != 1 or not cast_to_bool(stack[0]):
        return False, "EVAL_FALSE_OR_NONCLEANSTACK", {"non_push_ops": non_push_ops}

    return True, "OK", {
        "m": m,
        "len_s": len(s),
        "compact_size_s": compact_size(len(s)).hex(),
        "leaf_hash": leaf_hash.hex(),
        "root": k.hex(),
        "non_push_ops": non_push_ops,
        "total_ops": len(ops),
        "witness_wu": len(serialize_witness(witness)),
        "has_annex": annex is not None,
    }


def main():
    assert OP_NOP == 0x61 == 97 and OP_NOP > OP_16 and OP_NOP not in OP_SUCCESSX
    assert OP_1 == 0x51 == 81 and OP_1 <= OP_16 and OP_1 not in OP_SUCCESSX

    # Vector A: 202 OP_NOP + OP_1 (203B, empty initial stack)
    s_a = bytes([OP_NOP]) * 202 + bytes([OP_1])
    spk_a0 = p2mr_output_script((0xC2, s_a))
    wit_a0 = p2mr_sign_script((0xC2, s_a), 0, [])
    ok, reason, meta = eval_waystone_p2mr(spk_a0, wit_a0)
    ok_mut, reason_mut, meta_mut = eval_waystone_p2mr(spk_a0, wit_a0, enforce_legacy_op_limit=True)
    ok_sz, reason_sz, _ = eval_waystone_p2mr(spk_a0, wit_a0, enforce_legacy_script_size=True)
    assert ok and reason == "OK" and meta["non_push_ops"] == 202 and meta["witness_wu"] == 207
    assert not ok_mut and reason_mut == "SCRIPT_ERR_OP_COUNT" and meta_mut["non_push_ops"] == 202
    assert ok_sz and reason_sz == "OK"
    print(f"Vector A (m=0): len={meta['len_s']} cs={meta['compact_size_s']} non_push={meta['non_push_ops']} wu={meta['witness_wu']}")
    print(f"  k0/root : {meta['root']}")
    print(f"  spk     : {spk_a0.hex()}")
    print(f"  outcomes: spec={reason} legacy201_mutant={reason_mut} legacy10k_only={reason_sz}")

    # Vector A at depth m=1 paired with (0xc2, OP_TRUE)
    tree_a1 = [(0xC2, s_a), (0xC2, bytes([OP_1]))]
    spk_a1 = p2mr_output_script(tree_a1)
    wit_a1 = p2mr_sign_script(tree_a1, 0, [])
    ok1, reason1, meta1 = eval_waystone_p2mr(spk_a1, wit_a1)
    ok1_mut, reason1_mut, _ = eval_waystone_p2mr(spk_a1, wit_a1, enforce_legacy_op_limit=True)
    assert ok1 and meta1["m"] == 1 and meta1["witness_wu"] == 239
    assert not ok1_mut and reason1_mut == "SCRIPT_ERR_OP_COUNT"
    print(f"Vector A (m=1): len_c=33 wu={meta1['witness_wu']} sibling={wit_a1[1][1:].hex()}")
    print(f"  root    : {meta1['root']}")
    print(f"  spk     : {spk_a1.hex()}")
    print(f"  outcomes: spec={reason1} legacy201_mutant={reason1_mut}")

    # Vector B: 202 OP_NOP (202B, initial stack [0x01])
    s_b = bytes([OP_NOP]) * 202
    spk_b0 = p2mr_output_script((0xC2, s_b))
    wit_b0 = p2mr_sign_script((0xC2, s_b), 0, [b"\x01"])
    ok_b, reason_b, meta_b = eval_waystone_p2mr(spk_b0, wit_b0)
    ok_bm, reason_bm, _ = eval_waystone_p2mr(spk_b0, wit_b0, enforce_legacy_op_limit=True)
    assert ok_b and meta_b["non_push_ops"] == 202 and meta_b["witness_wu"] == 208
    assert not ok_bm and reason_bm == "SCRIPT_ERR_OP_COUNT"
    print(f"Vector B (m=0, stack=[01]): len={meta_b['len_s']} cs={meta_b['compact_size_s']} non_push={meta_b['non_push_ops']} wu={meta_b['witness_wu']}")
    print(f"  k0/root : {meta_b['root']}")
    print(f"  outcomes: spec={reason_b} legacy201_mutant={reason_bm}")

    # Boundary 201 OP_NOP + OP_1 (passes both spec and mutant)
    s_201 = bytes([OP_NOP]) * 201 + bytes([OP_1])
    spk_201 = p2mr_output_script((0xC2, s_201))
    wit_201 = p2mr_sign_script((0xC2, s_201), 0, [])
    ok201, r201, m201 = eval_waystone_p2mr(spk_201, wit_201)
    ok201m, r201m, _ = eval_waystone_p2mr(spk_201, wit_201, enforce_legacy_op_limit=True)
    assert ok201 and ok201m and m201["non_push_ops"] == 201
    print(f"Boundary 201 (m=0): len={m201['len_s']} non_push={m201['non_push_ops']} spec={r201} legacy201_mutant={r201m}")

    # Negative control: 202 OP_NOP + OP_FALSE
    s_neg = bytes([OP_NOP]) * 202 + bytes([OP_FALSE])
    spk_neg = p2mr_output_script((0xC2, s_neg))
    wit_neg = p2mr_sign_script((0xC2, s_neg), 0, [])
    ok_n, r_n, m_n = eval_waystone_p2mr(spk_neg, wit_neg)
    assert not ok_n and r_n == "EVAL_FALSE_OR_NONCLEANSTACK" and m_n["non_push_ops"] == 202
    print(f"Negative control (202 OP_NOP + OP_FALSE): spec={r_n} executed_non_push={m_n['non_push_ops']}")

    # Contrast: undefined leaf version 0xc0 skips execution even under mutant
    spk_c0 = p2mr_output_script((0xC0, s_a))
    wit_c0 = p2mr_sign_script((0xC0, s_a), 0, [])
    ok_c0, r_c0, _ = eval_waystone_p2mr(spk_c0, wit_c0, enforce_legacy_op_limit=True)
    assert ok_c0 and r_c0 == "UNDEFINED_LEAF_VERSION_SUCCESS"
    print(f"Contrast undefined 0xc0: legacy201_mutant={r_c0}")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
