#!/usr/bin/env python3
"""
Offline model verifying InferTaprootTree (bitcoin-hashstone/bitcoin at b469e9c9,
src/script/signingprovider.cpp L492-625) on symmetric and duplicate-sibling trees,
plus cross-depth duplicate-sibling controls from BIP 360 vectors.
Stdlib-only Python 3, zero network calls.
"""

import hashlib
from typing import Dict, List, Optional, Set, Tuple, Union

NULL = b"\x00" * 32
DUMMY_INTERNAL_KEY = b"\x02" * 32

Leaf = Tuple[bytes, int]  # (script, leaf_version)
Tree = Union[Leaf, List["Tree"]]


def tagged_hash(tag: str, data: bytes) -> bytes:
    th = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(th + th + data).digest()


def compact_size(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    raise ValueError("unexpected script size in model")


def tapleaf_hash(leaf_ver: int, script: bytes) -> bytes:
    return tagged_hash("TapLeaf", bytes([leaf_ver]) + compact_size(len(script)) + script)


def tapbranch_hash(a: bytes, b: bytes) -> bytes:
    return tagged_hash("TapBranch", a + b if a < b else b + a)


class TreeNode:
    def __init__(self) -> None:
        self.hash: bytes = NULL
        self.sub: List[Optional["TreeNode"]] = [None, None]
        self.leaf: Optional[Leaf] = None
        self.explored: bool = False
        self.inner: bool = False
        self.done: bool = False


def build_taproot_spenddata(tree: Tree) -> Tuple[bytes, Dict[Leaf, Set[bytes]]]:
    """Exact model of TaprootBuilder::Add/Combine/GetSpendData (signingprovider.cpp L348-490)."""
    def walk(t: Tree) -> Tuple[bytes, List[Tuple[bytes, int, List[bytes]]]]:
        if isinstance(t, tuple):
            script, ver = t
            return tapleaf_hash(ver, script), [(script, ver, [])]
        lh, lleaves = walk(t[0])
        rh, rleaves = walk(t[1])
        h = tapbranch_hash(lh, rh)
        leaves = [(s, v, br + [rh]) for s, v, br in lleaves] + [
            (s, v, br + [lh]) for s, v, br in rleaves
        ]
        return h, leaves

    root, leaves = walk(tree)
    scripts: Dict[Leaf, Set[bytes]] = {}
    for script, ver, branch in leaves:
        cb = bytes([ver]) + DUMMY_INTERNAL_KEY + b"".join(branch)
        scripts.setdefault((script, ver), set()).add(cb)
    return root, scripts


def infer_taproot_tree(
    merkle_root: bytes,
    scripts: Dict[Leaf, Set[bytes]],
    *,
    bottom_up_fix: bool = False,
    trace: bool = False,
) -> Optional[List[Tuple[int, bytes, int]]]:
    """Exact model of InferTaprootTree (signingprovider.cpp L519-624)."""
    root = TreeNode()
    root.hash = merkle_root

    for key in sorted(scripts.keys()):
        script, leaf_ver = key
        for control in sorted(scripts[key], key=lambda c: (len(c), c)):
            if leaf_ver < 0 or leaf_ver >= 0x100 or (leaf_ver & 1):
                continue
            if len(control) < 33 or len(control) > 33 + 32 * 128 or (len(control) - 33) % 32 != 0:
                continue
            if (control[0] & 0xFE) != leaf_ver:
                continue
            leaf_hash = tapleaf_hash(leaf_ver, script)
            levels = (len(control) - 33) // 32
            k = leaf_hash
            for j in range(levels):
                sib = control[33 + 32 * j : 33 + 32 * (j + 1)]
                k = tapbranch_hash(k, sib)
            if k != merkle_root:
                continue

            node = root
            for depth in range(levels):
                if node.explored and not node.inner:
                    return None
                h = control[33 + (levels - 1 - depth) * 32 : 33 + (levels - depth) * 32]
                if node.sub[0] is not None:
                    desc = False
                    for i in range(2):
                        if node.sub[i].hash == h or (
                            node.sub[i].hash == NULL and node.sub[1 - i].hash != h
                        ):
                            node.sub[i].hash = h
                            node = node.sub[1 - i]
                            desc = True
                            break
                    if not desc:
                        return None
                else:
                    node.explored = True
                    node.inner = True
                    node.sub[0] = TreeNode()
                    node.sub[1] = TreeNode()
                    node.sub[1].hash = h
                    node = node.sub[0]
            if node.sub[0] is not None:
                return None
            node.explored = True
            node.inner = False
            node.leaf = key
            node.hash = leaf_hash

    ret: List[Tuple[int, bytes, int]] = []
    stack: List[TreeNode] = [root]
    while stack:
        node = stack[-1]
        depth_now = len(stack) - 1
        if not node.explored:
            if trace:
                print(f"  [trace] depth={depth_now}: hit !node.explored (L584) -> return nullopt")
            return None
        elif not node.inner:
            assert node.leaf is not None
            ret.append((depth_now, node.leaf[0], node.leaf[1]))
            node.done = True
            stack.pop()
        elif (
            node.sub[0].done
            and not node.sub[1].done
            and not node.sub[1].explored
            and node.sub[1].hash != NULL
            and (
                (
                    node.sub[0].hash == node.sub[1].hash
                    and (
                        node.hash == NULL
                        or tapbranch_hash(node.sub[1].hash, node.sub[1].hash) == node.hash
                    )
                )
                if bottom_up_fix
                else (tapbranch_hash(node.sub[1].hash, node.sub[1].hash) == node.hash)
            )
        ):
            node.sub[0].done = False
            node.sub[1].done = True
        elif node.sub[0].done and node.sub[1].done:
            if bottom_up_fix:
                computed = tapbranch_hash(node.sub[0].hash, node.sub[1].hash)
                if node.hash != NULL and node.hash != computed:
                    return None
                node.hash = computed
            node.sub[0].done = False
            node.sub[1].done = False
            node.done = True
            stack.pop()
        elif not node.sub[0].done:
            stack.append(node.sub[0])
        elif not node.sub[1].done:
            if trace and not node.sub[1].explored:
                lhs = tapbranch_hash(node.sub[1].hash, node.sub[1].hash).hex()
                rhs = node.hash.hex()
                print(
                    f"  [trace] depth={depth_now}: L592-593 duplicate check failed: "
                    f"TapBranch(sub[1], sub[1])={lhs[:16]}... != node.hash={rhs[:16]}...; "
                    f"pushing unexplored sub[1]"
                )
            stack.append(node.sub[1])

    if bottom_up_fix and root.hash != merkle_root:
        return None
    return ret


def rebuild_merkle_root(tuples: List[Tuple[int, bytes, int]]) -> bytes:
    """Exact model of TaprootBuilder::Add/Insert DFS root recomputation."""
    branch: List[Optional[bytes]] = []
    for depth, script, ver in tuples:
        h = tapleaf_hash(ver, script)
        d = depth
        while len(branch) > d and branch[d] is not None:
            h = tapbranch_hash(h, branch[d])
            branch.pop()
            d -= 1
        while len(branch) <= d:
            branch.append(None)
        branch[d] = h
    assert len(branch) == 1 and branch[0] is not None
    return branch[0]


def has_adjacent_identical_subtrees(tree: Tree) -> Tuple[bytes, bool, bool]:
    if isinstance(tree, tuple):
        return tapleaf_hash(tree[1], tree[0]), False, False
    lh, lsym, ladj = has_adjacent_identical_subtrees(tree[0])
    rh, rsym, radj = has_adjacent_identical_subtrees(tree[1])
    sym = lh == rh
    adj = ladj or radj or (sym and (lsym or rsym))
    return tapbranch_hash(lh, rh), sym, adj


def gen_trees(n: int, leaves: List[Leaf]):
    if n == 1:
        for leaf in leaves:
            yield leaf
        return
    for left_n in range(1, n):
        for lt in gen_trees(left_n, leaves):
            for rt in gen_trees(n - left_n, leaves):
                yield [lt, rt]


def main() -> None:
    A: Leaf = (b"\x51", 0xC0)  # OP_1
    B: Leaf = (b"\x52", 0xC0)  # OP_2
    C: Leaf = (b"\x53", 0xC0)  # OP_3

    print("=== 1. Minimal 4-leaf counterexample: [[A, A], [A, A]] ===")
    t_min: Tree = [[A, A], [A, A]]
    root_min, spd_min = build_taproot_spenddata(t_min)
    h_a = tapleaf_hash(0xC0, b"\x51")
    h_aa = tapbranch_hash(h_a, h_a)
    assert root_min == tapbranch_hash(h_aa, h_aa)
    cb_only = next(iter(spd_min[A]))
    print(f"H_A       = {h_a.hex()}")
    print(f"H_AA      = {h_aa.hex()}")
    print(f"root      = {root_min.hex()}")
    print(f"set size  = {len(spd_min[A])} (4 identical 97-byte control blocks collapsed to 1)")
    print(f"cb_len    = {len(cb_only)} bytes; siblings = [H_A, H_AA]")
    res_orig = infer_taproot_tree(root_min, spd_min, bottom_up_fix=False, trace=True)
    res_fix = infer_taproot_tree(root_min, spd_min, bottom_up_fix=True)
    assert res_orig is None
    assert res_fix is not None and len(res_fix) == 4 and rebuild_merkle_root(res_fix) == root_min
    print(f"orig result = {res_orig}; fixed result = {len(res_fix)} leaves, root match = True")

    print("\n=== 2. Targeted failure & control cases ===")
    # Exact scripts from BIP 360 p2mr_construction.json vector p2mr_duplicate_leaves (L258-300)
    l0_script = bytes.fromhex("2071981521ad9fc9036687364118fb6ccd2035b96a423c59c5430e98310a11abe2ac")
    l1_script = bytes.fromhex("20d5094d2dbe9b76e2c245a2b89b6006888952e2faa6a149ae318d69e520617748ac")
    L0: Leaf = (l0_script, 0xC0)
    L1: Leaf = (l1_script, 0xC0)
    p2mr_dup_tree: Tree = [L0, [L1, L0]]
    p2mr_dup_root, p2mr_dup_spd = build_taproot_spenddata(p2mr_dup_tree)
    assert p2mr_dup_root.hex() == "3ab4f80153012398a7df2df273b0bd3cdb839883320ff06d62e8cc1ecb351ba7"

    comb_128: Tree = A
    for _ in range(128):
        comb_128 = [comb_128, B]

    named_cases: List[Tuple[str, Tree, int]] = [
        ("[[A,A],[A,A]] (4-leaf nested symmetric)", [[A, A], [A, A]], 4),
        ("[C,[[A,A],[A,A]]] (5-leaf non-root nested)", [C, [[A, A], [A, A]]], 5),
        ("[[[A,B],[A,B]],[[A,B],[A,B]]] (8-leaf nested non-leaf)", [[[A, B], [A, B]], [[A, B], [A, B]]], 8),
        ("[A,A] (single-level symmetric control)", [A, A], 2),
        ("[C,[A,A]] (non-root single-level control)", [C, [A, A]], 3),
        ("[[A,B],[A,B]] (single-level non-leaf control)", [[A, B], [A, B]], 4),
        ("[[[A,A],B],[[A,A],B]] (non-adjacent nested control)", [[[A, A], B], [[A, A], B]], 6),
        ("[L0,[L1,L0]] (p2mr_duplicate_leaves cross-depth sibs)", p2mr_dup_tree, 3),
        ("depth-128 comb (128 identical sibling hashes)", comb_128, 129),
    ]
    for label, tree, expected_leaves in named_cases:
        root, spd = build_taproot_spenddata(tree)
        r0 = infer_taproot_tree(root, spd, bottom_up_fix=False)
        r1 = infer_taproot_tree(root, spd, bottom_up_fix=True)
        ok0 = r0 is not None and len(r0) == expected_leaves and rebuild_merkle_root(r0) == root
        ok1 = r1 is not None and len(r1) == expected_leaves and rebuild_merkle_root(r1) == root
        assert ok1, f"fixed version failed on {label}"
        status0 = f"OK ({len(r0)} leaves)" if ok0 else "NULLOPT"
        print(f"  {label:56s} | orig={status0:15s} | fixed=OK ({len(r1)} leaves)")

    print("\n=== 3. Exhaustive check over all complete binary trees n=1..6 on {A, B} ===")
    total = 0
    orig_fail = 0
    theorem_disagree = 0
    fix_fail = 0
    fix_mismatch = 0
    for n in range(1, 7):
        for tree in gen_trees(n, [A, B]):
            total += 1
            root, spd = build_taproot_spenddata(tree)
            r0 = infer_taproot_tree(root, spd, bottom_up_fix=False)
            r1 = infer_taproot_tree(root, spd, bottom_up_fix=True)
            _, _, adj_sym = has_adjacent_identical_subtrees(tree)
            if r0 is None:
                orig_fail += 1
            if (r0 is None) != adj_sym:
                theorem_disagree += 1
            if r1 is None:
                fix_fail += 1
            elif rebuild_merkle_root(r1) != root:
                fix_mismatch += 1
    print(f"  total={total}, orig_fail={orig_fail}, theorem_disagree={theorem_disagree}, "
          f"fix_fail={fix_fail}, fix_mismatch={fix_mismatch}")
    assert total == 3238 and orig_fail == 58 and theorem_disagree == 0 and fix_fail == 0 and fix_mismatch == 0


if __name__ == "__main__":
    main()
