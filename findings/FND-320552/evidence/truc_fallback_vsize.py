#!/usr/bin/env python3
"""Clean-room BIP 141 / BIP 431 vsize model for bdk-hashcover TRUC v3 ECC-to-SHRINCS fallback.

Reimplements only the serialized P2MR witness and SHRINCS length formulas from
SatoshiPortal/bdk-hashcover (30a15c6995f0318682f0fbda78baf60ad2d5305c) and BIP 141 / BIP 431.
Uses Python standard library only; executes no upstream code.
"""

TRUC_MAX_VSIZE = 10_000
TRUC_CHILD_MAX_VSIZE = 1_000

ECC_SIG_DEFAULT = 64
ECC_SIG_EXPLICIT = 65
SHRINCS_STATELESS = 5777

# Standard depth-1 two-leaf descriptor: mr({pk_mr(<ecc>), pk_mr(shrincs(<shrincs>))})
ECC_LEAF_SCRIPT_LEN = 34       # OP_PUSHBYTES_32 <32B pk> OP_CHECKSIG
SHRINCS_LEAF_SCRIPT_LEN = 50   # OP_PUSHBYTES_48 <48B pk> OP_CHECKSHRINCS
P2MR_OUTPUT_SPK_LEN = 34       # OP_2 OP_PUSHBYTES_32 <32B root>


def varint_len(n: int) -> int:
    if n < 0xFD:
        return 1
    if n <= 0xFFFF:
        return 3
    if n <= 0xFFFFFFFF:
        return 5
    return 9


def shrincs_stateful_len(leaf_depth: int) -> int:
    """Exact byte length from crates/shrincs/src/lib.rs L266-285."""
    assert 1 <= leaf_depth <= 255
    bits = min(leaf_depth, 64)
    idx_bytes = (bits + 7) // 8
    return 1 + 16 + idx_bytes + 514 + 16 * leaf_depth


def unbalanced_sig_len(tree_depth: int, counter: int) -> int:
    """Exact byte length for Structure::unbalanced(tree_depth) at counter."""
    if counter < tree_depth:
        return shrincs_stateful_len(counter + 1)
    if counter == tree_depth:
        return shrincs_stateful_len(tree_depth)
    return SHRINCS_STATELESS


def input_witness_len(sig_len: int, is_shrincs: bool, p2mr_depth: int = 1) -> int:
    script_len = SHRINCS_LEAF_SCRIPT_LEN if is_shrincs else ECC_LEAF_SCRIPT_LEN
    ctrl_len = 1 + 32 * p2mr_depth
    return (
        varint_len(3)
        + varint_len(sig_len) + sig_len
        + varint_len(script_len) + script_len
        + varint_len(ctrl_len) + ctrl_len
    )


def tx_metrics(
    sig_lens: list[int],
    is_shrincs: list[bool],
    p2mr_depth: int = 1,
    n_out: int = 1,
    out_spk_len: int = P2MR_OUTPUT_SPK_LEN,
) -> tuple[int, int, int, int]:
    """Return (base_bytes, witness_bytes, weight_wu, vsize_vb) per BIP 141."""
    n_in = len(sig_lens)
    out_size = 8 + varint_len(out_spk_len) + out_spk_len
    base = 4 + varint_len(n_in) + n_in * 41 + varint_len(n_out) + n_out * out_size + 4
    wit = 2 + sum(
        input_witness_len(s, sh, p2mr_depth) for s, sh in zip(sig_lens, is_shrincs)
    )
    weight = 4 * base + wit
    vsize = (weight + 3) // 4
    return base, wit, weight, vsize


def main() -> None:
    assert shrincs_stateful_len(1) == 548
    assert shrincs_stateful_len(255) == 4619

    ecc_wit = input_witness_len(ECC_SIG_DEFAULT, False)
    sf_min_wit = input_witness_len(548, True)
    sf_max_wit = input_witness_len(4619, True)
    sl_wit = input_witness_len(SHRINCS_STATELESS, True)
    print(f"Per-input depth-1 witness (SIGHASH_DEFAULT): ECC={ecc_wit} B, "
          f"SHRINCS d=1={sf_min_wit} B (+{sf_min_wit - ecc_wit} WU), "
          f"d=255={sf_max_wit} B (+{sf_max_wit - ecc_wit} WU), "
          f"stateless={sl_wit} B (+{sl_wit - ecc_wit} WU)")

    # Maximum ECC-spent inputs fitting BIP 431 caps (1 P2MR output)
    max_ecc_child = max(
        n for n in range(1, 200) if tx_metrics([64] * n, [False] * n)[3] <= TRUC_CHILD_MAX_VSIZE
    )
    max_ecc_top = max(
        n for n in range(1, 200) if tx_metrics([64] * n, [False] * n)[3] <= TRUC_MAX_VSIZE
    )
    print(f"Max ECC-spent P2MR inputs (1 P2MR out): "
          f"child={max_ecc_child} ({tx_metrics([64]*max_ecc_child, [False]*max_ecc_child)[3]} vB), "
          f"top-level={max_ecc_top} ({tx_metrics([64]*max_ecc_top, [False]*max_ecc_top)[3]} vB)")

    print("\n--- 1,000 vB TRUC child limit crossings (1 P2MR output, depth 1, SIGHASH_DEFAULT) ---")
    child_cases = [
        ("1-in stateless (5777 B)", [5777], 1, 0),
        ("1-in stateful d=188 (3547 B)", [shrincs_stateful_len(188)], 1, 1),
        ("1-in stateful d=255 (4619 B)", [4619], 1, 1),
        ("1-in stateful d=177, 2 outputs", [shrincs_stateful_len(177)], 2, 1),
        ("2-in mid-PSBT: 1 stateful d=1 + 1 stateless", [548, 5777], 1, 1),
        ("5-in stateful d=1 constant/balanced (548 B)", [548] * 5, 1, 5),
        ("5-in shared unbalanced ctrs 0..4", [unbalanced_sig_len(255, i) for i in range(5)], 1, 5),
    ]
    for label, sigs, n_out, counters in child_cases:
        ecc_v = tx_metrics([64] * len(sigs), [False] * len(sigs), 1, n_out)[3]
        _, _, sh_wu, sh_v = tx_metrics(sigs, [True] * len(sigs), 1, n_out)
        assert ecc_v <= TRUC_CHILD_MAX_VSIZE and sh_v > TRUC_CHILD_MAX_VSIZE
        print(f"  {label:46s}: ECC {ecc_v:4d} vB -> SHRINCS {sh_v:5d} vB ({sh_wu:6d} WU) | counters={counters}")

    print("\n--- 10,000 vB TRUC top-level limit crossings (1 P2MR output, depth 1, SIGHASH_DEFAULT) ---")
    top_cases = [
        ("7-in stateless (5777 B)", [5777] * 7, 1, 0),
        ("8-in mid-PSBT: 1 stateful d=1 + 7 stateless", [548] + [5777] * 7, 1, 1),
        ("9-in stateful d=255 (4619 B)", [4619] * 9, 1, 9),
        ("37-in shared unbalanced ctrs 0..36", [unbalanced_sig_len(255, i) for i in range(37)], 1, 37),
        ("50-in stateful d=1 constant/balanced (548 B)", [548] * 50, 1, 50),
    ]
    for label, sigs, n_out, counters in top_cases:
        ecc_v = tx_metrics([64] * len(sigs), [False] * len(sigs), 1, n_out)[3]
        _, _, sh_wu, sh_v = tx_metrics(sigs, [True] * len(sigs), 1, n_out)
        assert ecc_v <= TRUC_MAX_VSIZE and sh_v > TRUC_MAX_VSIZE
        print(f"  {label:46s}: ECC {ecc_v:4d} vB -> SHRINCS {sh_v:5d} vB ({sh_wu:6d} WU) | counters={counters}")

    # Lower-bound single-input checks: 0-byte OP_RETURN (1-byte scriptPubKey 0x6a) and explicit sighash
    _, _, opret_wu, opret_v = tx_metrics([5777], [True], 1, 1, out_spk_len=1)
    _, _, exp1_wu, exp1_v = tx_metrics([5778], [True], 1, 1)
    _, _, exp7_wu, exp7_v = tx_metrics([5778] * 7, [True] * 7, 1, 1)
    print(f"\nBoundary cross-checks: 1-in stateless + 0B OP_RETURN = {opret_v} vB ({opret_wu} WU); "
          f"explicit sighash (+1 B): 1-in={exp1_v} vB, 7-in={exp7_v} vB")
    assert opret_v == 1528 and exp1_v == 1562 and exp7_v == 10608


if __name__ == "__main__":
    main()
