#!/usr/bin/env python3
"""
Standalone, offline analytical verification of SHA-256 compression and invocation
counts for SHRINCS (32-byte caller message, empty context) comparing:
  1. impl/meta/{stateless_params,stateful_params,__init__}.py CONST values in bip-XXXX.md
  2. Normative bip-XXXX/impl/shrincs.py WITH pre-cached pk_seed and HMAC sk_prf midstates
  3. Normative bip-XXXX/impl/shrincs.py WITHOUT midstate caching (literal execution)

Uses Python standard library only; does not import or execute any upstream code.
"""
from fractions import Fraction
from math import comb


def sha256_blocks(byte_len: int) -> int:
    """Exact FIPS 180-4 SHA-256 compression count for a message of `byte_len` bytes."""
    return (byte_len + 9 + 63) // 64


def num_messages_sum(w: int, l1: int, target: int) -> int:
    """Coefficient of x^target in (1 + x + ... + x^(w-1))^l1."""
    max_sum = l1 * (w - 1)
    if target < 0 or target > max_sum:
        return 0
    if 2 * target > max_sum:
        target = max_sum - target
    return sum(
        ((-1) ** k) * comb(l1, k) * comb(target + l1 - w * k - 1, l1 - 1)
        for k in range(target // w + 1)
    )


def main() -> None:
    # Exact WOTS+C expected grinding attempts (w=16, l1=32, constant_sum=240)
    n_total = 2**128
    e_grind = Fraction(n_total, num_messages_sum(16, 32, 240))

    # Exact WOTS-TW expected checksum digit sum over uniform 128-bit inputs
    chk_weighted = sum(
        (((480 - s) >> 8) + (((480 - s) >> 4) & 0xF) + ((480 - s) & 0xF))
        * num_messages_sum(16, 32, s)
        for s in range(481)
    )
    e_tw_sign_steps = Fraction(240) + Fraction(chk_weighted, n_total)
    e_tw_verify_steps = Fraction(35 * 15) - e_tw_sign_steps

    # Per-primitive (cached_compressions, uncached_compressions, sha256_invocations)
    # 32-byte message + empty ctx -> bound/contextualized length = 2 + 16 + 32 = 50 B
    adrs = 22
    prim = {
        "F": (sha256_blocks(adrs + 16), sha256_blocks(64 + adrs + 16), 1),
        "H": (sha256_blocks(adrs + 32), sha256_blocks(64 + adrs + 32), 1),
        "PRF": (sha256_blocks(adrs + 16), sha256_blocks(64 + adrs + 16), 1),
        "H_grind": (sha256_blocks(10 + 32 + 8 + 2), sha256_blocks(64 + 10 + 32 + 8 + 2), 1),
        "T_k": (sha256_blocks(adrs + 160), sha256_blocks(64 + adrs + 160), 1),
        "T_sf": (sha256_blocks(adrs + 512), sha256_blocks(64 + adrs + 512), 1),
        "T_sl": (sha256_blocks(adrs + 560), sha256_blocks(64 + adrs + 560), 1),
        "H_msg_sl": (sha256_blocks(98) + sha256_blocks(68), sha256_blocks(98) + sha256_blocks(68), 2),
        "H_msg_sf": (sha256_blocks(107) + sha256_blocks(73), sha256_blocks(107) + sha256_blocks(73), 2),
        "PRF_msg_sl": (sha256_blocks(66) + sha256_blocks(32), sha256_blocks(130) + sha256_blocks(96), 2),
        "PRF_msg_sf": (sha256_blocks(75) + sha256_blocks(32), sha256_blocks(139) + sha256_blocks(96), 2),
    }

    def tally(calls: dict[str, Fraction | int], idx: int) -> Fraction:
        return sum(Fraction(n) * prim[k][idx] for k, n in calls.items())

    # Check H_msg_sl outer zeros(4) omission: 64 B vs 68 B both require 2 blocks
    assert sha256_blocks(64) == 2 and sha256_blocks(68) == 2

    # Stateless signing: meta model (4 full layers + top xmss_sign) vs normative shrincs.py (5 full layers)
    def sl_sign(include_top_verify: bool) -> dict[str, Fraction | int]:
        fors = {"PRF": 10 * 8192, "F": 10 * 8192, "H": 10 * 8191, "T_k": 1}
        if include_top_verify:
            ht = {"PRF": 5 * 512 * 35, "F": 5 * 512 * 35 * 15, "T_sl": 5 * 512, "H": 5 * 511}
        else:
            ht = {
                "PRF": 5 * 512 * 35,
                "F": 4 * 512 * 35 * 15 + 511 * 35 * 15 + e_tw_sign_steps,
                "T_sl": 4 * 512 + 511,
                "H": 4 * 511 + (511 - 9),
            }
        return {
            "H_msg_sl": 1,
            "PRF_msg_sl": 1,
            "PRF": fors["PRF"] + ht["PRF"],
            "F": fors["F"] + ht["F"],
            "T_k": 1,
            "T_sl": ht["T_sl"],
            "H": fors["H"] + ht["H"],
        }

    meta_sl = sl_sign(include_top_verify=False)
    norm_sl = sl_sign(include_top_verify=True)

    meta_sl_cached = tally(meta_sl, 0)
    norm_sl_cached = tally(norm_sl, 0)
    norm_sl_uncached = tally(norm_sl, 1)
    assert round(meta_sl_cached) == 1_707_229
    assert norm_sl_cached == 1_707_515
    assert norm_sl_uncached == 3_391_983
    assert norm_sl_cached - meta_sl_cached == e_tw_verify_steps + 10 + 9

    # UXMSS-255 stateful signing: compressions vs sha256() invocations
    ux255_sign = {
        "H_msg_sf": 1,
        "PRF_msg_sf": 1,
        "H_grind": e_grind,
        "PRF": 32 + 255 * 32,
        "F": 240 + 255 * 32 * 15,
        "T_sf": 255,
        "H": Fraction(255 * 254, 2 * 256),
    }
    assert round(tally(ux255_sign, 0)) == 133_326
    assert round(tally(ux255_sign, 1)) == 264_607
    assert round(tally(ux255_sign, 2)) == 131_283

    print(f"Stateless sign (meta cached):      {float(meta_sl_cached):.6f} -> {round(meta_sl_cached)}")
    print(f"Stateless sign (shrincs.py cached): {int(norm_sl_cached)} (delta = +{int(norm_sl_cached) - round(meta_sl_cached)}, exact +{float(norm_sl_cached - meta_sl_cached):.6f})")
    print(f"Stateless sign (shrincs.py uncached): {int(norm_sl_uncached)} (delta = +{int(norm_sl_uncached) - round(meta_sl_cached)})")
    print(f"UXMSS-255 sign (cached compressions): {float(tally(ux255_sign, 0)):.2f} -> {round(tally(ux255_sign, 0))}")
    print(f"UXMSS-255 sign (sha256 invocations):  {float(tally(ux255_sign, 2)):.2f} -> {round(tally(ux255_sign, 2))} (delta = {round(tally(ux255_sign, 2)) - round(tally(ux255_sign, 0))})")
    print(f"UXMSS-255 sign (uncached compressions): {float(tally(ux255_sign, 1)):.2f} -> {round(tally(ux255_sign, 1))}")
    print("ALL ASSERTIONS PASSED")


if __name__ == "__main__":
    main()
