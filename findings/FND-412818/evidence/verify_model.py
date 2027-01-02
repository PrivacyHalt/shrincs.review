#!/usr/bin/env python3
"""
Clean-room verification of the MC68000 p521_scalar_mul(&s, &e, &sk) cycle model,
Stage-1 MULU.W rank-1 impossibility, exact Shannon entropy, and reduction-stage
variance decomposition for rbitcoin-org/libsecp521r1 @ 5576d1da.

Uses Python standard library only; runs strictly offline.
"""
import math
import os
import random
from collections import Counter

# Exact secp521r1 order n and NC = 2^521 - n from p521/src/curves/secp521r1.h L62-64
N_ORD = int(
    "01ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "fffa51868783bf2f966b7fcc0148f709a5d03bb5c9b8899c47aebb6fb71e91386409",
    16,
)
NC_INT = (1 << 521) - N_ORD
MASK521 = (1 << 521) - 1
NC_LIMBS = [(NC_INT >> (64 * i)) & ((1 << 64) - 1) for i in range(5)]
assert NC_LIMBS == [
    0x449048E16EC79BF7,
    0xC44A36477663B851,
    0x8033FEB708F65A2F,
    0xAE79787C40D06994,
    0x0000000000000005,
]

POP16 = [bin(x).count("1") for x in range(65536)]


def wa_limb(x: int) -> int:
    """First-operand MULU.W source slot weights per p521_mul64: [3, 4, 0, 4] (sum 11)."""
    return (
        3 * POP16[x & 0xFFFF]
        + 4 * POP16[(x >> 16) & 0xFFFF]
        + 4 * POP16[(x >> 48) & 0xFFFF]
    )


def wb_limb(x: int) -> int:
    """Second-operand MULU.W source slot weights per p521_mul64: [6, 4, 3, 4] (sum 17)."""
    return (
        6 * POP16[x & 0xFFFF]
        + 4 * POP16[(x >> 16) & 0xFFFF]
        + 3 * POP16[(x >> 32) & 0xFFFF]
        + 4 * POP16[(x >> 48) & 0xFFFF]
    )


def wa_words(x: int, n_limbs: int) -> int:
    return sum(wa_limb((x >> (64 * i)) & 0xFFFFFFFFFFFFFFFF) for i in range(n_limbs))


def wb_words(x: int, n_limbs: int) -> int:
    return sum(wb_limb((x >> (64 * i)) & 0xFFFFFFFFFFFFFFFF) for i in range(n_limbs))


WB_NC = sum(wb_limb(c) for c in NC_LIMBS)


def umul_carry(u: int, v: int) -> int:
    """GCC longlong.h m68k umul_ppmm carry branch (jcc 1f; addi.l #65536)."""
    u0, u1 = u & 0xFFFF, u >> 16
    v0, v1 = v & 0xFFFF, v >> 16
    return 1 if (u0 * v1 + u1 * v0 + ((u0 * v0) >> 16)) >= (1 << 32) else 0


def mul64_carries(a: int, b: int) -> int:
    a0, a1 = a & 0xFFFFFFFF, a >> 32
    b0, b1 = b & 0xFFFFFFFF, b >> 32
    return (
        umul_carry(a0, b0)
        + umul_carry(b1, a0)
        + umul_carry(a1, b0)
        + umul_carry(a1, b1)
    )


def model_scalar_mul_mc68000(a: int, b: int):
    """Exact closed-form MC68000 cycle model for p521_scalar_mul(&r, &a, &b)."""
    al = [(a >> (64 * i)) & 0xFFFFFFFFFFFFFFFF for i in range(9)]
    bl = [(b >> (64 * i)) & 0xFFFFFFFFFFFFFFFF for i in range(9)]
    prod = a * b
    l0 = prod & MASK521
    h0_int = prod >> 521
    h0 = [(h0_int >> (64 * i)) & 0xFFFFFFFFFFFFFFFF for i in range(9)]
    m1 = l0 + h0_int * NC_INT
    h1_int = m1 >> 521
    h1 = [(h1_int >> (64 * i)) & 0xFFFFFFFFFFFFFFFF for i in range(5)]

    mul_var = 2 * (
        9 * wa_words(a, 9)
        + 9 * wb_words(b, 9)
        + 5 * wa_words(h0_int, 9)
        + 5 * wa_words(h1_int, 5)
        + 14 * WB_NC
    )
    c1 = sum(mul64_carries(ai, bj) for ai in al for bj in bl)
    c2 = sum(mul64_carries(hi, cj) for hi in h0 for cj in NC_LIMBS)
    c3 = sum(mul64_carries(hi, cj) for hi in h1 for cj in NC_LIMBS)
    carries = c1 + c2 + c3
    rest = 931098 + 14 * carries
    return mul_var + rest, mul_var, rest, c1, c2 + c3, h0_int, h1_int


def main():
    print("=== 1. Exact verification against FND-306109 Musashi MC68000 logs ===")
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    ev_dir = os.path.join(repo_root, "findings", "FND-306109", "evidence")
    t_path = os.path.join(ev_dir, "t.txt")
    o_path = os.path.join(ev_dir, "o.txt")
    of_path = os.path.join(ev_dir, "of.txt")
    if os.path.exists(t_path) and os.path.exists(o_path) and os.path.exists(of_path):
        ins = [l.split() for l in open(t_path)]
        outs = [l.split() for l in open(o_path)]
        outfs = [l.split() for l in open(of_path)]
        assert len(ins) == len(outs) == len(outfs) == 70
        max_e_cyc = max_e_mv = max_e_rest = max_e_of = 0
        for row_i, row_o, row_of in zip(ins, outs, outfs):
            a = int(row_i[1], 16)
            b = int(row_i[2], 16)
            cyc, mv, rest, *_ = model_scalar_mul_mc68000(a, b)
            o_cyc = int([x for x in row_o if x.startswith("cycles=")][0].split("=")[1])
            o_mv = int([x for x in row_o if x.startswith("mul_var=")][0].split("=")[1])
            o_rest = int([x for x in row_o if x.startswith("rest=")][0].split("=")[1])
            of_cyc = int([x for x in row_of if x.startswith("cycles=")][0].split("=")[1])
            max_e_cyc = max(max_e_cyc, abs(cyc - o_cyc))
            max_e_mv = max(max_e_mv, abs(mv - o_mv))
            max_e_rest = max(max_e_rest, abs(rest - o_rest))
            max_e_of = max(max_e_of, abs(rest - of_cyc))
        print(
            f"70/70 Musashi runs checked: max_err(cycles)={max_e_cyc}, "
            f"max_err(mul_var)={max_e_mv}, max_err(rest)={max_e_rest}, "
            f"max_err(fixed_mul_control)={max_e_of}"
        )
        assert max_e_cyc == max_e_mv == max_e_rest == max_e_of == 0
    else:
        print("FND-306109 evidence files not found relative to script; skipping cross-check.")

    print("\n=== 2. Stage-1 MULU.W linear-regression rank and exact Shannon entropy ===")
    # Per-halfword cycle weights on sk's 33 16-bit pieces in Stage 1 (p521_mul_acc L296):
    # Each of the 9 e-limbs multiplies every sk limb with wb weights [6, 4, 3, 4], times 2 cycles/bit:
    # 9 * 2 * [6, 4, 3, 4] = [108, 72, 54, 72] cycles per set bit of each 16-bit piece of sk[0..7],
    # and 108 cycles per set bit of the 9-bit top limb sk[8] (upper 3 halfwords identically 0).
    # Because these weights are independent of e, the M x 33 design matrix has rank 1 for every M >= 1.
    w_per_halfword = [108, 72, 54, 72] * 8 + [108]
    print(f"33 halfword cycle weights (constant in e): [108, 72, 54, 72]x8 + [108] -> design matrix rank = 1")
    # Exact DP distribution of W_b(sk) over uniform 521-bit scalars (TVD from [1, n-1] < 2^-262):
    # 137 bits of weight 6 (8*16 + 9), 256 bits of weight 4 (8*32), 128 bits of weight 3 (8*16).
    dp = {0: 1.0}
    for count, weight in [(137, 6), (256, 4), (128, 3)]:
        comb = [math.comb(count, k) * (0.5 ** count) for k in range(count + 1)]
        ndp = {}
        for s, p in dp.items():
            if p < 1e-300:
                continue
            for k, pk in enumerate(comb):
                if pk < 1e-300:
                    continue
                ns = s + k * weight
                ndp[ns] = ndp.get(ns, 0.0) + p * pk
        dp = ndp
    h_wb = -sum(p * math.log2(p) for p in dp.values() if p > 0)
    mean_wb = sum(s * p for s, p in dp.items())
    std_wb = math.sqrt(sum((s - mean_wb) ** 2 * p for s, p in dp.items()))

    def h_bin(n_bits: int) -> float:
        return -sum(
            (math.comb(n_bits, k) * (0.5 ** n_bits))
            * math.log2(math.comb(n_bits, k) * (0.5 ** n_bits))
            for k in range(n_bits + 1)
        )

    h_33_hw = 32 * h_bin(16) + h_bin(9)
    print(
        f"W_b(sk): max=2230 (11.12 bits support), mean={mean_wb:.2f}, std={std_wb:.4f}, "
        f"exact H(W_b(sk))={h_wb:.4f} bits (Stage-1 cycle std={18*std_wb:.2f} cycles)"
    )
    print(
        f"Target 33 halfword popcounts total entropy: 32*H(Bin(16,0.5)) + H(Bin(9,0.5)) = {h_33_hw:.4f} bits"
    )

    print("\n=== 3. Per-signature reduction & carry variance decomposition ===")
    rng = random.Random(20261228)
    sk_sample = rng.randrange(1, N_ORD)
    red_mulu, s1_car, red_car, tot_var = [], [], [], []
    for _ in range(4000):
        e = rng.randrange(1, N_ORD)
        cyc, mv, rest, c1, c23, h0_i, h1_i = model_scalar_mul_mc68000(e, sk_sample)
        rm = 10 * (wa_words(h0_i, 9) + wa_words(h1_i, 5))
        red_mulu.append(rm)
        s1_car.append(14 * c1)
        red_car.append(14 * c23)
        tot_var.append(rm + 14 * (c1 + c23))

    def mean_std(vals):
        m = sum(vals) / len(vals)
        s = math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))
        return m, s

    m_rm, s_rm = mean_std(red_mulu)
    m_c1, s_c1 = mean_std(s1_car)
    m_c23, s_c23 = mean_std(red_car)
    m_tot, s_tot = mean_std(tot_var)
    print(f"Reduction MULU (10*(Wa(h0)+Wa(h1))): mean={m_rm:.1f}, std={s_rm:.1f} cycles")
    print(f"Stage-1 carries (14*c1):             mean={m_c1:.1f}, std={s_c1:.1f} cycles")
    print(f"Stages 2-3 carries (14*c23):         mean={m_c23:.1f}, std={s_c23:.1f} cycles")
    print(f"Total variable residual (fixed sk):  mean={m_tot:.1f}, std={s_tot:.1f} cycles")

    # Conditional entropy H(Wa(h0)+Wa(h1) | e) over 10,000 random keys for fixed e
    e_fix = rng.randrange(1, N_ORD)
    cnt = Counter()
    for _ in range(10000):
        sk = rng.randrange(1, N_ORD)
        prod = e_fix * sk
        h0_i = prod >> 521
        h1_i = ((prod & MASK521) + h0_i * NC_INT) >> 521
        cnt[wa_words(h0_i, 9) + wa_words(h1_i, 5)] += 1
    tot = sum(cnt.values())
    h_cond = -sum((v / tot) * math.log2(v / tot) for v in cnt.values())
    print(f"Conditional entropy H(Wa(h0)+Wa(h1) | e) over 10,000 keys: {h_cond:.3f} bits/sig ({len(cnt)} distinct values)")


if __name__ == "__main__":
    main()
