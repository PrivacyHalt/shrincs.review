#!/usr/bin/env python3
"""Clean-room offline model of Wayscript (bip-wayscript.md) starting signature
operation budget and serialized witness framing rules.

Verifies:
1. Answer to ASK-043182: bip-wayscript.md lines 160-163 explicitly count the
   leading CompactSize element tally, each element's CompactSize length prefix
   and raw bytes, for every witness element including script, control block,
   and optional annex (matching BIP 141 witness serialization, without BIP 342's
   +50 base offset).
2. Normative Test Vectors gap (bip-wayscript.md lines 301-313): none of the
   eight required test-vector bullets exercises the budget boundary (budget == 0
   vs -1), the omitted +50 offset, CompactSize tally/prefix widths, or script /
   control-block / annex budget inclusion.
3. Concrete borderline witness constructions isolating nine distinct budget
   implementation defects that all pass the eight listed test categories.
"""

from __future__ import annotations

import hashlib
import os
import sys
from typing import Callable, List, Sequence, Tuple


def compact_size(n: int) -> bytes:
    if n < 0:
        raise ValueError("CompactSize input must be non-negative")
    if n < 253:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def serialize_witness(elements: Sequence[bytes]) -> bytes:
    """BIP 141 / bip-wayscript.md L160-163 serialized witness encoding."""
    out = bytearray(compact_size(len(elements)))
    for elem in elements:
        out.extend(compact_size(len(elem)))
        out.extend(elem)
    return bytes(out)


def spec_initial_budget(elements: Sequence[bytes]) -> int:
    """bip-wayscript.md L160-163: exact serialized witness size (no +50)."""
    return len(serialize_witness(elements))


# --- Plausible buggy budget implementations ---

def bug_bip342_plus_50(elements: Sequence[bytes]) -> int:
    """Retains BIP 342's +50 base offset."""
    return 50 + len(serialize_witness(elements))


def bug_omit_leading_tally(elements: Sequence[bytes]) -> int:
    """Omits the leading CompactSize element tally."""
    return sum(len(compact_size(len(e))) + len(e) for e in elements)


def bug_omit_elem_prefixes(elements: Sequence[bytes]) -> int:
    """Omits each element's CompactSize length prefix."""
    return len(compact_size(len(elements))) + sum(len(e) for e in elements)


def bug_fixed_1b_elem_prefix(elements: Sequence[bytes]) -> int:
    """Assumes 1-byte length prefix per element instead of CompactSize."""
    return len(compact_size(len(elements))) + sum(1 + len(e) for e in elements)


def bug_fixed_1b_tally(elements: Sequence[bytes]) -> int:
    """Assumes 1-byte leading element tally instead of CompactSize."""
    return 1 + sum(len(compact_size(len(e))) + len(e) for e in elements)


def bug_initial_stack_only(elements: Sequence[bytes]) -> int:
    """Serializes only the post-P2MR initial stack (excludes script, control, annex)."""
    stack = list(elements)
    if len(stack) >= 2 and stack[-1][:1] == b"\x50":
        stack.pop()
    initial = stack[:-2]
    return len(serialize_witness(initial))


def bug_exclude_annex(elements: Sequence[bytes]) -> int:
    """Excludes the optional 0x50 annex after bip-waystone.md L67 pops it."""
    stack = list(elements)
    if len(stack) >= 2 and stack[-1][:1] == b"\x50":
        stack.pop()
    return len(serialize_witness(stack))


def bug_exclude_control_block(elements: Sequence[bytes]) -> int:
    """Excludes the control block c after bip-waystone.md L69 pops it."""
    stack = list(elements)
    has_annex = len(stack) >= 2 and stack[-1][:1] == b"\x50"
    idx_control = -2 if has_annex else -1
    kept = [e for i, e in enumerate(stack) if i != (len(stack) + idx_control)]
    return len(serialize_witness(kept))


def bug_exclude_script(elements: Sequence[bytes]) -> int:
    """Excludes the leaf script s after bip-waystone.md L70 pops it."""
    stack = list(elements)
    has_annex = len(stack) >= 2 and stack[-1][:1] == b"\x50"
    idx_script = -3 if has_annex else -2
    kept = [e for i, e in enumerate(stack) if i != (len(stack) + idx_script)]
    return len(serialize_witness(kept))


def make_reused_secp256k1_script(
    checks: int,
    nop_pad: int = 0,
    drop_extras: int = 0,
) -> bytes:
    """Build a valid Wayscript 0xc2 leaf script that:
    - drops `drop_extras` top initial-stack items (leaving a single 65B sig),
    - pushes a 33-byte key-type-0x01 pubkey,
    - performs `checks` verified checks of that 65B sig via OP_2DUP + OP_CHECKSIGVERIFY
      (permitted since 65 <= 520 bytes) followed by final OP_CHECKSIG,
    - adds `nop_pad` OP_NOP (0x61) bytes for exact byte-level budget alignment.
    """
    assert checks >= 1
    script = bytearray()
    # Drop extra items above the bottom signature element
    script.extend(b"\x6d" * (drop_extras // 2))  # OP_2DROP
    if drop_extras % 2:
        script.append(0x75)  # OP_DROP
    # Push 33-byte pubkey: 0x21 || (0x01 || 32-byte x-only key)
    script.append(0x21)
    script.append(0x01)
    script.extend(b"\x11" * 32)
    # Repeat (checks - 1) times: OP_2DUP (0x6e), OP_CHECKSIGVERIFY (0xad)
    for _ in range(checks - 1):
        script.extend(b"\x6e\xad")
    # Final OP_CHECKSIG (0xac) leaves single 0x01 on stack
    script.append(0xAC)
    # Exact padding with OP_NOP (0x61)
    script.extend(b"\x61" * nop_pad)
    return bytes(script)


def build_cases() -> List[Tuple[str, List[bytes], int, bool]]:
    sig65 = b"\x22" * 64 + b"\x01"  # 65-byte 0x01 sig with explicit SIGHASH_ALL (0x01)
    ctrl1 = b"\xc2"                 # depth-0 P2MR Wayscript control block

    cases: List[Tuple[str, List[bytes], int, bool]] = []

    # Case A1/A2: Exact 0 / -1 boundary with 3 elements (sig, script, control), k=3 (cost=150)
    # Base script (k=3): 34 + 4 + 1 = 39B.
    # Witness = [sig65 (1+65=66), script (1+(39+p)), ctrl1 (1+1=2)], tally (1).
    # Total = 1 + 66 + 40 + p + 2 = 109 + p.
    # p=41 -> L_s=80, total=150 (budget 0 -> PASS); p=40 -> L_s=79, total=149 (budget -1 -> FAIL).
    s_a1 = make_reused_secp256k1_script(checks=3, nop_pad=41)
    w_a1 = [sig65, s_a1, ctrl1]
    assert spec_initial_budget(w_a1) == 150
    cases.append(("A1_exact_zero_no_annex", w_a1, 150, True))

    s_a2 = make_reused_secp256k1_script(checks=3, nop_pad=40)
    w_a2 = [sig65, s_a2, ctrl1]
    assert spec_initial_budget(w_a2) == 149
    cases.append(("A2_minus_one_no_plus50", w_a2, 150, False))

    # Case B: Exact 0 boundary relying on 1-byte 0x50 annex (adds 1+1=2 bytes), k=3 (cost=150)
    # Witness = [sig65 (66), script (1+78=79), ctrl1 (2), annex 0x50 (2)], tally 4 (1).
    # Total = 1 + 66 + 79 + 2 + 2 = 150 -> PASS.
    s_b = make_reused_secp256k1_script(checks=3, nop_pad=39)
    w_b = [sig65, s_b, ctrl1, b"\x50"]
    assert spec_initial_budget(w_b) == 150
    cases.append(("B_exact_zero_with_annex", w_b, 150, True))

    # Case C: Exact 0 boundary at 3-byte element CompactSize prefix (script len = 253 -> 0xfd fd 00)
    # k=7 (cost=350): base script = 34 + 12 + 1 = 47B; nop_pad=206 -> L_s=253B (prefix 3B -> 256B).
    # annex = 0x50 || 23 zero bytes = 24B (prefix 1B -> 25B).
    # Total = 1 (tally 4) + 66 (sig) + 256 (script) + 2 (ctrl) + 25 (annex) = 350 -> PASS.
    s_c = make_reused_secp256k1_script(checks=7, nop_pad=206)
    assert len(s_c) == 253 and len(compact_size(len(s_c))) == 3
    w_c = [sig65, s_c, ctrl1, b"\x50" + b"\x00" * 23]
    assert spec_initial_budget(w_c) == 350
    cases.append(("C_exact_zero_3byte_elem_prefix", w_c, 350, True))

    # Case D: Exact 0 boundary at 3-byte leading CompactSize item tally (253 witness items)
    # Initial stack: [sig65] + 249 empty items (250 initial items <= 1,000 limit).
    # Plus script, control, annex -> 253 total witness items -> leading CompactSize(253) = 3B.
    # 249 empty items contribute 249 * 1 = 249B.
    # Script drops 249 items (124 OP_2DROP + 1 OP_DROP = 125B) + k=10 checks (34 + 18 + 1 = 53B)
    # = 178B base.
    # With k=10 (cost=500):
    # tally(253)=3, sig=66, 249 empty=249, script=1+(178+p), ctrl=2, annex(0x50)=2.
    # Total = 3 + 66 + 249 + 179 + p + 2 + 2 = 501 + p -> exceeds 500!
    # Use k=11 (cost=550): base script = 125 + 34 + 20 + 1 = 180B.
    # Total = 3 + 66 + 249 + 1 + 180 + p + 2 + 2 = 503 + p.
    # Set p=47 -> L_s=227B (<= 252, so 1-byte element prefix; isolates ONLY the 3-byte tally!).
    # Total = 503 + 47 = 550 -> budget = 0 (PASS!).
    s_d = make_reused_secp256k1_script(checks=11, nop_pad=47, drop_extras=249)
    assert len(s_d) == 227 and len(compact_size(len(s_d))) == 1
    w_d = [sig65] + [b""] * 249 + [s_d, ctrl1, b"\x50"]
    assert len(w_d) == 253 and len(compact_size(len(w_d))) == 3
    assert spec_initial_budget(w_d) == 550
    cases.append(("D_exact_zero_3byte_item_tally", w_d, 550, True))

    return cases


def main() -> int:
    cases = build_cases()
    expected = [exp for _, _, _, exp in cases]

    print("=== Wayscript Budget Framing Boundary Cases (bip-wayscript.md L159-168) ===")
    for name, witness, cost, exp in cases:
        size = spec_initial_budget(witness)
        tally_len = len(compact_size(len(witness)))
        print(
            f"  {name:32s}: elems={len(witness):3d} (tally={tally_len}B), "
            f"ser_size={size:3d}, cost={cost:3d}, rem={size - cost:+d} -> "
            f"{'PASS' if exp else 'FAIL'}"
        )

    models: List[Tuple[str, Callable[[Sequence[bytes]], int]]] = [
        ("SPEC (L160-163 exact)", spec_initial_budget),
        ("BUG1: BIP 342 +50 bonus", bug_bip342_plus_50),
        ("BUG2: omit leading tally", bug_omit_leading_tally),
        ("BUG3: omit elem prefixes", bug_omit_elem_prefixes),
        ("BUG4: fixed 1B elem prefix", bug_fixed_1b_elem_prefix),
        ("BUG5: fixed 1B item tally", bug_fixed_1b_tally),
        ("BUG6: initial stack only", bug_initial_stack_only),
        ("BUG7: exclude annex", bug_exclude_annex),
        ("BUG8: exclude control block", bug_exclude_control_block),
        ("BUG9: exclude script", bug_exclude_script),
    ]

    print("\n=== Spec vs Buggy Implementations Across Boundary Cases ===")
    all_bugs_caught = True
    for mname, fn in models:
        outcomes = [fn(w) - cost >= 0 for _, w, cost, _ in cases]
        deltas = [fn(w) - spec_initial_budget(w) for _, w, _, _ in cases]
        matches = outcomes == expected
        if mname.startswith("SPEC"):
            assert matches, f"Spec model failed expected vector outcomes: {outcomes}"
        else:
            if matches:
                all_bugs_caught = False
        status = "MATCHES SPEC" if matches else "CAUGHT (diverges)"
        print(f"  {mname:28s}: outcomes={outcomes} deltas={deltas} -> {status}")

    assert all_bugs_caught, "At least one buggy model was not caught!"
    print("\nAll 9 buggy budget implementations diverge on the 5 boundary cases.")

    # Optional check of pinned bip-wayscript.md if passed as argv[1]
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        raw = open(sys.argv[1], "rb").read()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        lines = raw.decode("utf-8").splitlines()
        tv_lines = lines[300:314]  # L301-L314
        keywords = ("budget", "compactsize", "compact_size", "cost", "serialized witness", "50")
        # Note: L312/L313 mention 0x50 (annex tag), not the +50 budget offset.
        budget_hits = [
            (301 + i, ln)
            for i, ln in enumerate(tv_lines)
            if any(k in ln.lower() for k in ("budget", "compactsize", "compact_size", "cost", "serialized witness"))
        ]
        print(f"\n=== Pinned bip-wayscript.md check ===")
        print(f"  git blob sha1: {blob}")
        assert blob == "bbe36819e707c2c717e83e26086d982b05427224"
        print(f"  Test Vectors L301-L314 bullet count: {sum(1 for ln in tv_lines if ln.startswith('- '))}")
        print(f"  Test Vectors L301-L314 budget/framing hits: {len(budget_hits)}")
        assert len(budget_hits) == 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
