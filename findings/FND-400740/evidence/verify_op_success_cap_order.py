#!/usr/bin/env python3
"""Verify Wayscript 0xc2 precedence between BIP 342 OP_SUCCESSx decoding (step 2)
and the 6,000-byte initial stack element limit (step 3), and demonstrate that a
verifier enforcing the 6,000-byte cap before OP_SUCCESSx decoding passes every
required vector category (and prior single-rule vectors) while diverging on a
6,001-byte initial stack element paired with a decoded OP_SUCCESSx in a 0x43 leaf.
"""

import argparse
import hashlib
import os
import sys

# BIP 342 L57 OP_SUCCESSx opcode numbers.
OP_SUCCESS = (
    {80, 98}
    | set(range(126, 130))
    | set(range(131, 135))
    | set(range(137, 139))
    | set(range(141, 143))
    | set(range(149, 154))
    | set(range(187, 255))
)

INITIAL_STACK_ELEMENT_CAP = 6000
MAX_INITIAL_STACK_ITEMS = 1000
MAX_SCRIPT_PUSH = 520
OP_PUSHDATA1 = 0x4C
OP_PUSHDATA2 = 0x4D
OP_PUSHDATA4 = 0x4E
OP_CHECKSIGADD = 0xBA
OP_SUCCESS80 = 0x50
OP_SUCCESS187 = 0xBB
OP_DROP = 0x75
OP_1 = 0x51


def git_blob_sha1(path: str) -> str:
    data = open(path, "rb").read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def decode_bip342_step2(script: bytes):
    """Model BIP 342 step 2 (L56-62): decode opcodes one by one.
    Returns (status, detail).
    """
    pc = 0
    n = len(script)
    ops = []
    while pc < n:
        op = script[pc]
        pos = pc
        pc += 1
        if op in OP_SUCCESS:
            return ("SUCCESS_2_1", f"OP_SUCCESS{op} (0x{op:02x}) at offset {pos}")
        if 1 <= op <= 0x4B:
            ln = op
            if pc + ln > n:
                return ("FAIL_2_2", f"truncated direct push 0x{op:02x} at {pos}")
            data = script[pc : pc + ln]
            pc += ln
            ops.append((pos, op, data))
        elif op == OP_PUSHDATA1:
            if pc + 1 > n:
                return ("FAIL_2_2", f"missing PUSHDATA1 len at {pos}")
            ln = script[pc]
            pc += 1
            if pc + ln > n:
                return ("FAIL_2_2", f"truncated PUSHDATA1({ln}) at {pos}")
            data = script[pc : pc + ln]
            pc += ln
            ops.append((pos, op, data))
        elif op == OP_PUSHDATA2:
            if pc + 2 > n:
                return ("FAIL_2_2", f"missing PUSHDATA2 len at {pos}")
            ln = int.from_bytes(script[pc : pc + 2], "little")
            pc += 2
            if pc + ln > n:
                return ("FAIL_2_2", f"truncated PUSHDATA2({ln}) at {pos}")
            data = script[pc : pc + ln]
            pc += ln
            ops.append((pos, op, data))
        elif op == OP_PUSHDATA4:
            if pc + 4 > n:
                return ("FAIL_2_2", f"missing PUSHDATA4 len at {pos}")
            ln = int.from_bytes(script[pc : pc + 4], "little")
            pc += 4
            if pc + ln > n:
                return ("FAIL_2_2", f"truncated PUSHDATA4({ln}) at {pos}")
            data = script[pc : pc + ln]
            pc += ln
            ops.append((pos, op, data))
        else:
            ops.append((pos, op, None))
    return ("DECODED", ops)


def check_step3_initial_stack(initial_stack: list[bytes]):
    """Model BIP 342 step 3 (L63, L131-132) with Wayscript 6,000B cap (L203-204)."""
    if len(initial_stack) > MAX_INITIAL_STACK_ITEMS:
        return ("FAIL_3_COUNT", f"{len(initial_stack)} > {MAX_INITIAL_STACK_ITEMS}")
    for i, elem in enumerate(initial_stack):
        if len(elem) > INITIAL_STACK_ELEMENT_CAP:
            return ("FAIL_3_ELEM_SIZE", f"stack[{i}] len {len(elem)} > {INITIAL_STACK_ELEMENT_CAP}")
    return ("OK_3", None)


def validate_wayscript_c2(script: bytes, initial_stack: list[bytes], *, cap_before_scan: bool = False):
    """Validate a 0xc2 leaf up through step 3 (and minimal step 4 push-size / OP_DROP OP_1).
    When cap_before_scan=False: follows Wayscript L146 + BIP 342 L56-63 (step 2 before step 3).
    When cap_before_scan=True: mutant that enforces the 6,000B initial-stack cap before step 2.
    """
    if cap_before_scan:
        st3, d3 = check_step3_initial_stack(initial_stack)
        if st3 != "OK_3":
            return (False, f"MUTANT_{st3}:{d3}")

    st2, d2 = decode_bip342_step2(script)
    if st2 == "SUCCESS_2_1":
        return (True, f"ACCEPT_STEP_2_1:{d2}")
    if st2 == "FAIL_2_2":
        return (False, f"REJECT_STEP_2_2:{d2}")

    if not cap_before_scan:
        st3, d3 = check_step3_initial_stack(initial_stack)
        if st3 != "OK_3":
            return (False, f"REJECT_STEP_3:{st3}:{d3}")

    # Minimal step 4 check for control scripts (push <= 520B; OP_DROP + OP_1).
    for pos, op, data in d2:
        if data is not None and len(data) > MAX_SCRIPT_PUSH:
            return (False, f"REJECT_STEP_4_PUSH:{len(data)} > {MAX_SCRIPT_PUSH}")
    return (True, "REACHED_STEP_4")


def check_pins(pins_dir: str):
    expected = {
        "bip-wayscript.md": "bbe36819e707c2c717e83e26086d982b05427224",
        "bip-0342.mediawiki": "d073b701ce785ab497d5d409640a16727af3a25b",
        "bip-waystone.md": "5a058c6f8b4cdf093ff60449e61e902018ba35cd",
    }
    for name, want in expected.items():
        path = os.path.join(pins_dir, name)
        got = git_blob_sha1(path)
        assert got == want, f"{name} blob mismatch: {got} != {want}"
        print(f"BLOB OK: {name} = {got}")

    wl = open(os.path.join(pins_dir, "bip-wayscript.md")).read().splitlines()
    bl = open(os.path.join(pins_dir, "bip-0342.mediawiki")).read().splitlines()
    sl = open(os.path.join(pins_dir, "bip-waystone.md")).read().splitlines()

    assert "leaf version is `0xc2`" in wl[113]
    assert "apply [BIP342] starting at opcode decoding" in wl[145]
    assert "larger than 6,000 bytes fails the script" in wl[202]
    assert "in place of the 520-byte limit of BIP342" in wl[203]
    assert "5,973 bytes for key type `0x43`" in wl[502]
    assert "OP_SUCCESSx" in wl[506] and "raise the limit" in wl[507]
    assert wl[298].strip() == "TK"
    assert "Test vectors must include:" in wl[303]
    assert "OP_SUCCESSx" in bl[56] and "none of the rules below apply" in bl[56]
    assert "precedes size check of initial stack" in bl[58]
    assert "this check can be bypassed using <code>OP_SUCCESSx</code>" in bl[62]
    assert "520 bytes per stack element" in bl[131]
    assert "Execute the script, according to the script rules defined for the *leaf version*" in sl[79]
    assert "Test vectors and reference code are to follow." in sl[177]

    bullets = [line for line in wl[305:313] if line.startswith("- ")]
    assert len(bullets) == 8, f"expected 8 required vector bullets, got {len(bullets)}"
    joined = "\n".join(bullets).lower()
    for term in ("op_success", "6,000", "6000", "6,001", "6001", "initial stack", "large element"):
        assert term not in joined, f"unexpected term {term!r} in required vector list"
    print(f"ANCHORS OK: 8 required vector bullets (L306-313), 0 mention OP_SUCCESSx or 6,000/6,001B cap")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pins-dir", default=None, help="Optional directory containing pinned BIP files")
    args = ap.parse_args()

    if args.pins_dir:
        check_pins(args.pins_dir)

    # 147-byte 0x43 hybrid key: 1B type (0x43) + 32B secp256k1 + 66B secp521r1 + 48B SHRINCS
    pk_0x43_clean = bytes([0x43]) + b"\x01" * (32 + 66 + 48)
    assert len(pk_0x43_clean) == 147
    # Same 147-byte 0x43 key with byte 0x50 (OP_SUCCESS80 value) inside payload at offset 10
    pk_0x43_with_50 = bytes([0x43]) + b"\x01" * 9 + bytes([OP_SUCCESS80]) + b"\x01" * (147 - 11)
    assert len(pk_0x43_with_50) == 147 and pk_0x43_with_50[10] == OP_SUCCESS80

    push_0x43_clean = bytes([OP_PUSHDATA1, len(pk_0x43_clean)]) + pk_0x43_clean
    push_0x43_with_50 = bytes([OP_PUSHDATA1, len(pk_0x43_with_50)]) + pk_0x43_with_50

    elem_6000 = b"\x01" * 6000
    elem_6001 = b"\x01" * 6001

    cases = [
        # --- Distinguishing cases: spec ACCEPTS, cap-before-scan mutant REJECTS ---
        (
            "0x43 CHECKSIGADD + decoded OP_SUCCESS80 with 6,001B initial element",
            push_0x43_clean + bytes([OP_CHECKSIGADD, OP_SUCCESS80]),
            [elem_6001, b""],
            True,
            False,
        ),
        (
            "Minimal OP_SUCCESS80 leaf with 6,001B initial element",
            bytes([OP_SUCCESS80]),
            [elem_6001],
            True,
            False,
        ),
        (
            "OP_SUCCESS80 before truncated PUSHDATA1 with 6,001B initial element",
            bytes([OP_SUCCESS80, OP_PUSHDATA1, 0x93]) + b"\x00" * 10,
            [elem_6001],
            True,
            False,
        ),
        # --- Controls where both spec and mutant agree ---
        (
            "Control: 0x50 inside 147B 0x43 key push payload (no decoded OP_SUCCESSx) + 6,001B",
            push_0x43_with_50 + bytes([OP_CHECKSIGADD]),
            [elem_6001, b""],
            False,
            False,
        ),
        (
            "Control: truncated PUSHDATA1 before OP_SUCCESS80 + 6,001B",
            bytes([OP_PUSHDATA1, 0x93]) + b"\x00" * 10 + bytes([OP_SUCCESS80]),
            [elem_6001],
            False,
            False,
        ),
        (
            "Prior FND-357848 valid case: 6,000B element on OP_DROP OP_1 (no OP_SUCCESSx)",
            bytes([OP_DROP, OP_1]),
            [elem_6000],
            True,
            True,
        ),
        (
            "Prior FND-357848 invalid case: 6,001B element on OP_DROP OP_1 (no OP_SUCCESSx)",
            bytes([OP_DROP, OP_1]),
            [elem_6001],
            False,
            False,
        ),
        (
            "Prior FND-376414 invalid case: truncated push with 0xbb in payload + empty stack",
            bytes([OP_PUSHDATA1, 0xFF, 0x00, 0x11, OP_SUCCESS187, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88]),
            [],
            False,
            False,
        ),
        (
            "Prior FND-376414 control case: decoded OP_SUCCESS187 + empty stack",
            bytes([OP_SUCCESS187]),
            [],
            True,
            True,
        ),
    ]

    divergences = 0
    for name, script, stack, want_spec, want_mutant in cases:
        s_ok, s_msg = validate_wayscript_c2(script, stack, cap_before_scan=False)
        m_ok, m_msg = validate_wayscript_c2(script, stack, cap_before_scan=True)
        assert s_ok == want_spec, f"spec mismatch on {name}: got {s_ok} ({s_msg})"
        assert m_ok == want_mutant, f"mutant mismatch on {name}: got {m_ok} ({m_msg})"
        tag = "DIVERGE" if s_ok != m_ok else "AGREE  "
        if s_ok != m_ok:
            divergences += 1
        print(f"[{tag}] {name}")
        print(f"          spec={s_ok} ({s_msg}) | mutant={m_ok} ({m_msg})")

    assert divergences == 3
    print(f"ALL CHECKS PASSED ({len(cases)} cases, {divergences} consensus divergences isolated)")


if __name__ == "__main__":
    main()
