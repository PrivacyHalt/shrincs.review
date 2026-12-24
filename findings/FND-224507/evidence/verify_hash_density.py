#!/usr/bin/env python3
"""Offline verifier for maximal Tapscript hash density per weight unit.

1. Simulates the 25-byte periodic loop:
     OP_3DUP + 3 * (OP_HASH OP_2OVER OP_HASH OP_OVER OP_HASH OP_2DROP OP_HASH OP_2DROP)
   confirming exact stack restoration, 12 large-item hashes per 25 bytes (0.48 hashes/WU),
   and peak stack depth 10.
2. Compares against OP_DUP+OP_HASH+OP_DROP (1/3), Poinsot's 7-byte loop in
   06-validation.md / stack_time.cpp (3/7), and the invalid literal
   OP_3DUP + 3xOP_HASH + OP_2DROP + OP_DROP (only 1 large hash + 2 digest hashes).
3. Runs an exhaustive SPFA maximum-mean-cycle search over all 1-byte Tapscript stack
   opcodes up to suffix length 12 (4,096 states, 39,424 edges) to confirm 12/25 is optimal.
"""

from collections import deque
from math import ceil

BLOCK_WU = 4_000_000


def simulate(loop, init_stack):
    stack = list(init_stack)
    large_hashes = 0
    peak = len(stack)
    for op in loop:
        if op == "HASH":
            if stack[-1] == "L":
                large_hashes += 1
            stack[-1] = "S"
        elif op == "DUP":
            stack.append(stack[-1])
        elif op == "3DUP":
            stack.extend(stack[-3:])
        elif op == "OVER":
            stack.append(stack[-2])
        elif op == "2OVER":
            stack.extend(stack[-4:-2])
        elif op == "DROP":
            stack.pop()
        elif op == "2DROP":
            stack.pop()
            stack.pop()
        else:
            raise ValueError(op)
        peak = max(peak, len(stack))
    assert stack == list(init_stack), f"Stack mismatch: {stack} != {init_stack}"
    return large_hashes, len(loop), peak


def verify_sequences():
    loops = [
        ("OP_DUP + OP_HASH + OP_DROP", ["DUP", "HASH", "DROP"], ["L"]),
        (
            "OP_3DUP + 3x(OP_HASH) + OP_2DROP + OP_DROP (literal)",
            ["3DUP", "HASH", "HASH", "HASH", "2DROP", "DROP"],
            ["L", "L", "L"],
        ),
        (
            "OP_3DUP + 3x(OP_HASH + OP_DROP) [06-validation.md]",
            ["3DUP", "HASH", "DROP", "HASH", "DROP", "HASH", "DROP"],
            ["L", "L", "L"],
        ),
        (
            "25-byte OP_3DUP + 3x(H 2OVER H OVER H 2DROP H 2DROP)",
            ["3DUP"] + ["HASH", "2OVER", "HASH", "OVER", "HASH", "2DROP", "HASH", "2DROP"] * 3,
            ["L", "L", "L", "L"],
        ),
    ]
    print(f"{'Sequence':55s} {'h/WU':>8s} {'h/4M':>10s} {'comp94/WU':>10s} {'comp95/WU':>10s} {'peak':>5s}")
    for name, loop, init in loops:
        h, n, peak = simulate(loop, init)
        h_per_wu = h / n
        h_4m = h * BLOCK_WU // n
        print(f"{name:55s} {h_per_wu:8.5f} {h_4m:10d} {h_per_wu * 94:10.3f} {h_per_wu * 95:10.3f} {peak:5d}")

    for sz in (520, 5974, 6000):
        c = ceil((sz + 9) / 64)
        print(f"Item size {sz:4d} B -> {c} single-pass compressions (SHA-256/RIPEMD-160), {c + 1} double-hash (HASH256/HASH160)")


def check_optimality(max_suf=12):
    def strip_L(s):
        i = 0
        while i < len(s) and s[i] == "L":
            i += 1
        return s[i:]

    def get_top(s, k):
        if len(s) >= k:
            return s[-k:], s[:-k]
        return "L" * (k - len(s)) + s, ""

    states = [""]
    seen = {""}
    q = deque([""])
    edges = []
    while q:
        s = q.popleft()

        def add_op(k, fn, h=0):
            top, rest = get_top(s, k)
            new_top = fn(top)
            new_s = strip_L(rest + new_top)
            if len(new_s) <= max_suf:
                dL = new_top.count("L") - top.count("L")
                edges.append((s, new_s, h, dL))
                if new_s not in seen:
                    seen.add(new_s)
                    states.append(new_s)
                    q.append(new_s)

        if get_top(s, 1)[0] == "L":
            add_op(1, lambda t: "S", h=1)
        add_op(1, lambda t: "")
        add_op(2, lambda t: "")
        add_op(2, lambda t: t[1])
        add_op(1, lambda t: t + t)
        add_op(2, lambda t: t + t)
        add_op(3, lambda t: t + t)
        add_op(2, lambda t: t + t[0])
        add_op(4, lambda t: t + t[:2])
        add_op(2, lambda t: t[1] + t)
        add_op(2, lambda t: t[1] + t[0])
        add_op(4, lambda t: t[2:] + t[:2])
        add_op(3, lambda t: t[1:] + t[0])
        add_op(6, lambda t: t[2:] + t[:2])

    idx = {s: i for i, s in enumerate(states)}
    adj = [[] for _ in states]
    for u, v, h, dL in edges:
        adj[idx[u]].append((idx[v], h, dL))

    ratio = 12 / 25 + 1e-9
    n = len(states)
    dist = [0.0] * n
    in_q = [True] * n
    cnt = [0] * n
    q = deque(range(n))
    while q:
        u = q.popleft()
        in_q[u] = False
        du = dist[u]
        for v, h, dL in adj[u]:
            w = h - ratio * (1.0 - dL / 3.0)
            if du + w > dist[v] + 1e-11:
                dist[v] = du + w
                cnt[v] += 1
                assert cnt[v] < n, "Found cycle beating 12/25!"
                if not in_q[v]:
                    q.append(v)
                    in_q[v] = True
    print(f"SPFA optimality check passed (max_suf={max_suf}, {n} states, {len(edges)} edges): no cycle exceeds 12/25 = 0.48 hashes/WU.")


if __name__ == "__main__":
    verify_sequences()
    check_optimality(12)
