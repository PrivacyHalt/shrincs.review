#!/usr/bin/env python3
"""Offline clean-room verification of Wayscript 0x43 hybrid key-derivation regimes.

Demonstrates why Wayscript (bip-wayscript.md, PIN-EXT-ext-waystone-pr1-wayscript)
requires independent component secret keys for its hybrid unforgeability claim
(lines 286-287, 460-468), and compares five single-BIP-39-seed derivation regimes
end-to-end across 0x01 (secp256k1 BIP 340), 0x02 (secp521r1 Schnorr per
bip-schnorr-secp521r1.md), and 0x40 (clean-room 48B sk_seed/sk_prf/pk_seed
hash-based OTS model for SHRINCS) under sequential hash_TapCombine chaining.

Standard library only; no network calls; no upstream code copied.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import struct
from typing import Optional, Tuple

# ---------------------------------------------------------------------------
# Curve parameters: secp256k1 (BIP 340) and secp521r1 (bip-schnorr-secp521r1)
# ---------------------------------------------------------------------------

K1_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
K1_G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)

P521_P = (1 << 521) - 1
P521_A = P521_P - 3
P521_B = 0x051953EB9618E1C9A1F929A21A0B68540EEA2DA725B99B315F3B8B489918EF109E156193951EC7E937B1652C0BD3BB1BF073573DF883D2C34F1EF451FD46B503F00
P521_N = 0x01FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFA51868783BF2F966B7FCC0148F709A5D03BB5C9B8899C47AEBB6FB71E91386409
P521_G = (
    0x00C6858E06B70404E9CD9E3ECB662395B4429C648139053FB521F828AF606B4D3DBAA14B5E77EFE75928FE1DC127A2FFA8DE3348B3C1856A429BF97E7E31C2E5BD66,
    0x011839296A789A3BC0045C8A5FB42C7D1BD998F54449579B446817AFBD17273E662C97EE72995EF42640C550B9013FAD0761353C7086A272C24088BE94769FD16650,
)


def ec_add(p: int, a: int, P: Optional[Tuple[int, int]], Q: Optional[Tuple[int, int]]) -> Optional[Tuple[int, int]]:
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2:
        if (y1 + y2) % p == 0:
            return None
        lam = ((3 * x1 * x1 + a) * pow(2 * y1, -1, p)) % p
    else:
        lam = ((y2 - y1) * pow(x2 - x1, -1, p)) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def ec_mul(p: int, a: int, k: int, P: Optional[Tuple[int, int]]) -> Optional[Tuple[int, int]]:
    R = None
    Q = P
    while k > 0:
        if k & 1:
            R = ec_add(p, a, R, Q)
        Q = ec_add(p, a, Q, Q)
        k >>= 1
    return R


def tagged_hash(tag: bytes, msg: bytes) -> bytes:
    th = hashlib.sha256(tag).digest()
    return hashlib.sha256(th + th + msg).digest()


def hkdf_sha256(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    t = b""
    counter = 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        out += t
        counter += 1
    return out[:length]


# ---------------------------------------------------------------------------
# BIP 32 (secp256k1) master and CKDpriv
# ---------------------------------------------------------------------------

def ser_p_k1(P: Tuple[int, int]) -> bytes:
    return bytes([2 + (P[1] & 1)]) + P[0].to_bytes(32, "big")


def bip32_master(seed: bytes) -> Tuple[int, bytes]:
    I = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    k = int.from_bytes(I[:32], "big")
    assert 1 <= k < K1_N
    return k, I[32:]


def bip32_ckd_priv(k_par: int, c_par: bytes, index: int) -> Tuple[int, bytes]:
    if index >= 0x80000000:
        data = b"\x00" + k_par.to_bytes(32, "big") + struct.pack(">I", index)
    else:
        P_par = ec_mul(K1_P, 0, k_par, K1_G)
        assert P_par is not None
        data = ser_p_k1(P_par) + struct.pack(">I", index)
    I = hmac.new(c_par, data, hashlib.sha512).digest()
    il = int.from_bytes(I[:32], "big")
    k_child = (il + k_par) % K1_N
    assert 1 <= il < K1_N and k_child != 0
    return k_child, I[32:]


def bip32_derive_path(seed: bytes, path: list[int]) -> Tuple[int, bytes]:
    k, c = bip32_master(seed)
    for idx in path:
        k, c = bip32_ckd_priv(k, c, idx)
    return k, c


# ---------------------------------------------------------------------------
# 0x01: BIP 340 secp256k1 Schnorr (32B pubkey, 64B sig)
# ---------------------------------------------------------------------------

def bip340_pubkey(d: int) -> bytes:
    assert 1 <= d < K1_N
    P = ec_mul(K1_P, 0, d, K1_G)
    assert P is not None
    return P[0].to_bytes(32, "big")


def bip340_sign(d: int, msg32: bytes, aux: bytes = b"\x00" * 32) -> bytes:
    P = ec_mul(K1_P, 0, d, K1_G)
    assert P is not None
    d_eff = d if (P[1] & 1) == 0 else K1_N - d
    px = P[0].to_bytes(32, "big")
    t = (d_eff ^ int.from_bytes(tagged_hash(b"BIP0340/aux", aux), "big")).to_bytes(32, "big")
    k0 = int.from_bytes(tagged_hash(b"BIP0340/nonce", t + px + msg32), "big") % K1_N
    assert k0 != 0
    R = ec_mul(K1_P, 0, k0, K1_G)
    assert R is not None
    k = k0 if (R[1] & 1) == 0 else K1_N - k0
    rx = R[0].to_bytes(32, "big")
    e = int.from_bytes(tagged_hash(b"BIP0340/challenge", rx + px + msg32), "big") % K1_N
    s = (k + e * d_eff) % K1_N
    return rx + s.to_bytes(32, "big")


def bip340_verify(pk32: bytes, msg32: bytes, sig64: bytes) -> bool:
    if len(pk32) != 32 or len(sig64) != 64:
        return False
    px = int.from_bytes(pk32, "big")
    if px >= K1_P:
        return False
    c = (pow(px, 3, K1_P) + 7) % K1_P
    py = pow(c, (K1_P + 1) // 4, K1_P)
    if (py * py) % K1_P != c:
        return False
    if py & 1:
        py = K1_P - py
    P = (px, py)
    rx = int.from_bytes(sig64[:32], "big")
    s = int.from_bytes(sig64[32:], "big")
    if rx >= K1_P or s >= K1_N:
        return False
    e = int.from_bytes(tagged_hash(b"BIP0340/challenge", sig64[:32] + pk32 + msg32), "big") % K1_N
    R = ec_add(K1_P, 0, ec_mul(K1_P, 0, s, K1_G), ec_mul(K1_P, 0, (K1_N - e) % K1_N, P))
    return R is not None and (R[1] & 1) == 0 and R[0] == rx


# ---------------------------------------------------------------------------
# 0x02: bip-schnorr-secp521r1.md Schnorr (66B pubkey, 131B sig, xSHA256)
# ---------------------------------------------------------------------------

def xsha256(name: bytes, x: bytes, length: int) -> bytes:
    prefix = len(x).to_bytes(4, "big") + x
    out = b""
    i = 0
    while len(out) < length:
        out += tagged_hash(name, prefix + i.to_bytes(4, "big"))
        i += 1
    return out[:length]


def p521_point_to_bytes(P: Tuple[int, int]) -> bytes:
    x, y = P
    b = x.to_bytes(66, "big")
    h = 8 + 2 * (y & 1) + b[0]
    return bytes([h]) + b[1:]


def p521_point_from_bytes(enc: bytes) -> Optional[Tuple[int, int]]:
    if len(enc) != 66:
        return None
    h = enc[0]
    if h < 8 or h > 11:
        return None
    x = int.from_bytes(bytes([h & 1]) + enc[1:], "big")
    if x >= P521_P:
        return None
    c = (pow(x, 3, P521_P) - 3 * x + P521_B) % P521_P
    y = pow(c, (P521_P + 1) // 4, P521_P)
    if (y * y) % P521_P != c:
        return None
    if (y & 1) != ((h >> 1) & 1):
        y = P521_P - y
    return (x, y)


def p521_pubkey(d: int) -> bytes:
    assert 1 <= d < P521_N
    P = ec_mul(P521_P, P521_A, d, P521_G)
    assert P is not None
    return p521_point_to_bytes(P)


def p521_sign(d: int, msg: bytes, aux: bytes = b"\x00" * 32) -> bytes:
    assert 1 <= d < P521_N
    P = ec_mul(P521_P, P521_A, d, P521_G)
    assert P is not None
    pk = p521_point_to_bytes(P)
    mask = xsha256(b"secp521r1-schnorr/aux", aux + pk, 66)
    d_bytes = d.to_bytes(66, "big")
    t = bytes(a ^ b for a, b in zip(d_bytes, mask))
    k = int.from_bytes(xsha256(b"secp521r1-schnorr/nonce", t + pk + msg, 66), "big") % (1 << 521)
    assert 1 <= k < P521_N
    R = ec_mul(P521_P, P521_A, k, P521_G)
    assert R is not None
    r_enc = p521_point_to_bytes(R)
    e = int.from_bytes(tagged_hash(b"secp521r1-schnorr/challenge", r_enc + pk + msg), "big")
    s = (k + e * d) % P521_N
    s_bytes = s.to_bytes(66, "big")
    h = 24 | (r_enc[0] & 3) | ((s_bytes[0] & 1) << 2)
    return bytes([h]) + r_enc[1:] + s_bytes[1:]


def p521_verify(pk66: bytes, msg: bytes, sig131: bytes) -> bool:
    if len(pk66) != 66 or len(sig131) != 131:
        return False
    P = p521_point_from_bytes(pk66)
    if P is None:
        return False
    h = sig131[0]
    if h < 24 or h > 31:
        return False
    r_enc = bytes([8 | (h & 3)]) + sig131[1:66]
    R = p521_point_from_bytes(r_enc)
    if R is None:
        return False
    s = int.from_bytes(bytes([(h >> 2) & 1]) + sig131[66:131], "big")
    if s >= P521_N:
        return False
    e = int.from_bytes(tagged_hash(b"secp521r1-schnorr/challenge", r_enc + pk66 + msg), "big")
    lhs = ec_mul(P521_P, P521_A, s, P521_G)
    rhs = ec_add(P521_P, P521_A, R, ec_mul(P521_P, P521_A, e, P))
    return lhs == rhs


# ---------------------------------------------------------------------------
# 0x40: Clean-room 48B (sk_seed[16], sk_prf[16], pk_seed[16]) SHRINCS model
# ---------------------------------------------------------------------------
# Models the exact BIP 363 48-byte seed split (bip-0363.md L492-498) and
# 48-byte public key layout pk = pk_seed (16B) || sl_root (16B) || sf_root (16B)
# using a deterministic 32-nibble Winternitz-style hash chain keyed by
# (sk_seed, pk_seed) with per-message randomizer from sk_prf and ctx=b"bitcoin0".

def _h16(pk_seed: bytes, domain: bytes, data: bytes) -> bytes:
    return hashlib.sha256(pk_seed + domain + data).digest()[:16]


def shrincs_model_keygen(seed48: bytes) -> bytes:
    assert len(seed48) == 48
    sk_seed, sk_prf, pk_seed = seed48[0:16], seed48[16:32], seed48[32:48]
    # 32 chains of length 15 for nibble values 0..15
    tips = []
    for i in range(32):
        v = _h16(pk_seed, b"sk", sk_seed + bytes([i]))
        for step in range(15):
            v = _h16(pk_seed, b"ch", bytes([i, step]) + v)
        tips.append(v)
    sl_root = _h16(pk_seed, b"sl_root", b"".join(tips))
    sf_root = _h16(pk_seed, b"sf_root", _h16(pk_seed, b"sf_leaf", sk_seed + sk_prf))
    return pk_seed + sl_root + sf_root  # 48 bytes


def shrincs_model_sign(seed48: bytes, msg32: bytes, ctx: bytes = b"bitcoin0") -> bytes:
    assert len(seed48) == 48 and len(msg32) == 32
    sk_seed, sk_prf, pk_seed = seed48[0:16], seed48[16:32], seed48[32:48]
    rand = _h16(pk_seed, b"prf", sk_prf + ctx + msg32)
    digest = _h16(pk_seed, b"msg", rand + ctx + msg32)
    nibbles = []
    for b in digest:
        nibbles.append(b >> 4)
        nibbles.append(b & 0xF)
    nodes = []
    for i, nib in enumerate(nibbles):
        v = _h16(pk_seed, b"sk", sk_seed + bytes([i]))
        for step in range(nib):
            v = _h16(pk_seed, b"ch", bytes([i, step]) + v)
        nodes.append(v)
    return rand + b"".join(nodes)  # 16 + 32*16 = 528 bytes


def shrincs_model_verify(pk48: bytes, msg32: bytes, sig: bytes, ctx: bytes = b"bitcoin0") -> bool:
    if len(pk48) != 48 or len(sig) != 528:
        return False
    pk_seed, sl_root = pk48[0:16], pk48[16:32]
    rand = sig[0:16]
    digest = _h16(pk_seed, b"msg", rand + ctx + msg32)
    nibbles = []
    for b in digest:
        nibbles.append(b >> 4)
        nibbles.append(b & 0xF)
    tips = []
    for i, nib in enumerate(nibbles):
        v = sig[16 + 16 * i : 16 + 16 * (i + 1)]
        for step in range(nib, 15):
            v = _h16(pk_seed, b"ch", bytes([i, step]) + v)
        tips.append(v)
    return _h16(pk_seed, b"sl_root", b"".join(tips)) == sl_root


# ---------------------------------------------------------------------------
# Wayscript 0x43 sequential TapCombine combiner (bip-wayscript.md L184-192)
# ---------------------------------------------------------------------------

def build_0x43_pubkey(d_k1: int, d_p521: int, shrincs_seed48: bytes) -> bytes:
    pk = b"\x43" + bip340_pubkey(d_k1) + p521_pubkey(d_p521) + shrincs_model_keygen(shrincs_seed48)
    assert len(pk) == 1 + 32 + 66 + 48 == 147
    return pk


def sign_0x43(d_k1: int, d_p521: int, shrincs_seed48: bytes, m1: bytes) -> bytes:
    assert len(m1) == 32
    sig1 = bip340_sign(d_k1, m1)
    m2 = tagged_hash(b"TapCombine", m1 + sig1)
    sig2 = p521_sign(d_p521, m2)
    m3 = tagged_hash(b"TapCombine", m2 + sig2)
    sig3 = shrincs_model_sign(shrincs_seed48, m3, ctx=b"bitcoin0")
    return sig1 + sig2 + sig3


def verify_0x43(pk147: bytes, m1: bytes, sig_body: bytes) -> bool:
    if len(pk147) != 147 or pk147[0] != 0x43 or len(sig_body) < 64 + 131:
        return False
    pk1, pk2, pk3 = pk147[1:33], pk147[33:99], pk147[99:147]
    sig1, sig2, sig3 = sig_body[:64], sig_body[64:195], sig_body[195:]
    m2 = tagged_hash(b"TapCombine", m1 + sig1)
    m3 = tagged_hash(b"TapCombine", m2 + sig2)
    return (
        bip340_verify(pk1, m1, sig1)
        and p521_verify(pk2, m2, sig2)
        and shrincs_model_verify(pk3, m3, sig3, ctx=b"bitcoin0")
    )


def main() -> None:
    # 0. Sanity-check BIP 32 against official Test Vector 1 (m, m/0', m/0'/1)
    tv1_seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    k_m, c_m = bip32_master(tv1_seed)
    assert k_m.to_bytes(32, "big").hex() == "e8f32e723decf4051aefac8e2c93c9c5b214313817cdb01a1494b917c8436b35"
    assert c_m.hex() == "873dff81c02f525623fd1fe5167eac3a55a049de3d314bb42ee227ffed37d508"
    k_0h, c_0h = bip32_ckd_priv(k_m, c_m, 0x80000000)
    assert k_0h.to_bytes(32, "big").hex() == "edb2e14f9ee77d26dd93b4ecede8d16ed408ce149b6cd80b0715a2d911a0afea"
    k_0h1, _ = bip32_ckd_priv(k_0h, c_0h, 1)
    assert k_0h1.to_bytes(32, "big").hex() == "3c6cb8d0f6a264c91ea8b5030fadaa8e538b020f0a387421a12de9319dc93368"
    print("[OK] BIP 32 TV1 (m, m/0', m/0'/1) matched byte-for-byte.")

    # 1. Exact classical Pollard-rho / Pollard-kangaroo security margins
    full_p521_bits = math.log2(math.sqrt(math.pi * P521_N / 4.0))
    trunc_k1_as_p521_bits = math.log2(math.sqrt(math.pi * K1_N / 4.0))
    trunc_p521_to_k1_bits = math.log2(math.sqrt(math.pi * (1 << (521 - 256)) / 4.0))
    loss_zero_ext = full_p521_bits - trunc_k1_as_p521_bits
    loss_trunc = full_p521_bits - trunc_p521_to_k1_bits
    print(f"[MATH] Full secp521r1 Pollard-rho/kangaroo : 2^{full_p521_bits:.4f}")
    print(f"[MATH] 32B d_k1 zero-extended as d_p521    : 2^{trunc_k1_as_p521_bits:.4f} (loss: {loss_zero_ext:.2f} bits)")
    print(f"[MATH] 521b d_p521 truncated to 256b d_k1  : 2^{trunc_p521_to_k1_bits:.4f} (loss: {loss_trunc:.2f} bits)")
    assert abs(full_p521_bits - 260.3257) < 1e-3
    assert abs(loss_zero_ext - 132.50) < 0.01
    assert abs(loss_trunc - 128.00) < 0.01

    # Single 64-byte BIP 39 seed backing the wallet
    bip39_seed = hashlib.sha512(b"waystone-0x43-single-bip39-seed-example").digest()
    m_legit = hashlib.sha256(b"legitimate-wayscript-tx-sighash").digest()
    m_forge = hashlib.sha256(b"forged-wayscript-tx-sighash").digest()
    H = 0x80000000

    # -----------------------------------------------------------------------
    # Regime 1: Shared raw 32B BIP 32 child scalar across 0x01, 0x02, 0x40
    # -----------------------------------------------------------------------
    k_shared, _ = bip32_derive_path(bip39_seed, [86 | H, 0 | H, 0 | H, 0, 0])
    k_bytes = k_shared.to_bytes(32, "big")
    pk_seed_r1 = hashlib.sha256(b"public-seed-r1").digest()[:16]
    shrincs_seed_r1 = k_bytes[:16] + k_bytes[16:32] + pk_seed_r1
    pk_r1 = build_0x43_pubkey(k_shared, k_shared, shrincs_seed_r1)
    assert verify_0x43(pk_r1, m_legit, sign_0x43(k_shared, k_shared, shrincs_seed_r1, m_legit))

    # Adversary breaks ONLY secp256k1 (recovers d_k1 = k_shared from pk_r1[1:33])
    # and reads public pk_seed directly from pk_r1[99:115]:
    att_d_k1 = k_shared
    att_d_p521 = att_d_k1
    att_pk_seed = pk_r1[99:115]
    att_shrincs_seed = att_d_k1.to_bytes(32, "big") + att_pk_seed
    forged_r1 = sign_0x43(att_d_k1, att_d_p521, att_shrincs_seed, m_forge)
    assert verify_0x43(pk_r1, m_forge, forged_r1)
    print("[REGIME 1] Shared raw 32B scalar: single secp256k1 break forged full 0x43 signature.")

    # -----------------------------------------------------------------------
    # Regime 2: Live d_k1 chained into domain-separated HKDF for 0x02 & 0x40
    # -----------------------------------------------------------------------
    d_p521_r2 = int.from_bytes(hkdf_sha256(b"ws/p521", k_bytes, b"sk", 66), "big") % (1 << 521)
    shrincs_seed_r2 = hkdf_sha256(b"ws/shrincs", k_bytes, b"sk", 48)
    pk_r2 = build_0x43_pubkey(k_shared, d_p521_r2, shrincs_seed_r2)
    assert verify_0x43(pk_r2, m_legit, sign_0x43(k_shared, d_p521_r2, shrincs_seed_r2, m_legit))

    # Adversary breaks ONLY secp256k1 -> recovers k_bytes -> 2 HKDF calls -> full 0x43 forgery
    att_d_p521_r2 = int.from_bytes(hkdf_sha256(b"ws/p521", att_d_k1.to_bytes(32, "big"), b"sk", 66), "big") % (1 << 521)
    att_shrincs_r2 = hkdf_sha256(b"ws/shrincs", att_d_k1.to_bytes(32, "big"), b"sk", 48)
    assert att_shrincs_r2[32:48] == pk_r2[99:115]  # 128/128 public pk_seed bits confirm linkage
    assert verify_0x43(pk_r2, m_forge, sign_0x43(att_d_k1, att_d_p521_r2, att_shrincs_r2, m_forge))
    print("[REGIME 2] Chained d_k1 -> HKDF(label, d_k1): single secp256k1 break forged full 0x43 signature.")

    # -----------------------------------------------------------------------
    # Regime 3: Separate hardened BIP 32 paths under an exported account xpub
    # -----------------------------------------------------------------------
    # Account m/86'/0'/0' xpub = (K_acct, c_acct) is exported (e.g. watch-only wallet)
    k_acct, c_acct = bip32_derive_path(bip39_seed, [86 | H, 0 | H, 0 | H])
    k_b1, _ = bip32_ckd_priv(k_acct, c_acct, 1 | H)
    k_b2, _ = bip32_ckd_priv(k_acct, c_acct, 2 | H)
    k_b3, _ = bip32_ckd_priv(k_acct, c_acct, 3 | H)
    d_p521_r3 = int.from_bytes(hkdf_sha256(b"ws/p521", k_b2.to_bytes(32, "big"), b"sk", 66), "big") % (1 << 521)
    shrincs_seed_r3 = hkdf_sha256(b"ws/shrincs", k_b3.to_bytes(32, "big"), b"sk", 48)
    pk_r3 = build_0x43_pubkey(k_b1, d_p521_r3, shrincs_seed_r3)
    assert verify_0x43(pk_r3, m_legit, sign_0x43(k_b1, d_p521_r3, shrincs_seed_r3, m_legit))

    # CRQC breaks K_acct -> recovers k_acct; with public c_acct derives all hardened children
    att_k_b1, _ = bip32_ckd_priv(k_acct, c_acct, 1 | H)
    att_k_b2, _ = bip32_ckd_priv(k_acct, c_acct, 2 | H)
    att_k_b3, _ = bip32_ckd_priv(k_acct, c_acct, 3 | H)
    att_d_p521_r3 = int.from_bytes(hkdf_sha256(b"ws/p521", att_k_b2.to_bytes(32, "big"), b"sk", 66), "big") % (1 << 521)
    att_shrincs_r3 = hkdf_sha256(b"ws/shrincs", att_k_b3.to_bytes(32, "big"), b"sk", 48)
    assert verify_0x43(pk_r3, m_forge, sign_0x43(att_k_b1, att_d_p521_r3, att_shrincs_r3, m_forge))
    print("[REGIME 3] Separate hardened BIP 32 paths under exported xpub: CRQC forged full 0x43 signature.")

    # -----------------------------------------------------------------------
    # Regime 4: Shared 32B child k -> 3 separate HKDF labels (k never used raw)
    # -----------------------------------------------------------------------
    d_k1_r4 = int.from_bytes(hkdf_sha256(b"ws/0x01", k_bytes, b"sk", 32), "big") % K1_N
    d_p521_r4 = int.from_bytes(hkdf_sha256(b"ws/0x02", k_bytes, b"sk", 66), "big") % (1 << 521)
    shrincs_seed_r4 = hkdf_sha256(b"ws/0x40", k_bytes, b"sk", 48)
    pk_r4 = build_0x43_pubkey(d_k1_r4, d_p521_r4, shrincs_seed_r4)
    assert verify_0x43(pk_r4, m_legit, sign_0x43(d_k1_r4, d_p521_r4, shrincs_seed_r4, m_legit))
    assert d_k1_r4 != k_shared and d_p521_r4.bit_length() >= 510
    print("[REGIME 4] Shared 32B child -> 3 distinct HKDFs: isolates component breaks, but leaking k breaks all 3 and seed space <= 2^256.")

    # -----------------------------------------------------------------------
    # Regime 5: Root-level domain-separated KDF directly from 64B BIP 39 seed
    # -----------------------------------------------------------------------
    d_k1_r5, _ = bip32_derive_path(bip39_seed, [86 | H, 0 | H, 0 | H, 0, 0])
    d_p521_r5 = int.from_bytes(hkdf_sha256(b"waystone/0x02/secp521r1", bip39_seed, b"key/0", 66), "big") % (1 << 521)
    shrincs_seed_r5 = hkdf_sha256(b"waystone/0x40/shrincs", bip39_seed, b"key/0", 48)
    assert 1 <= d_p521_r5 < P521_N
    pk_r5 = build_0x43_pubkey(d_k1_r5, d_p521_r5, shrincs_seed_r5)
    assert verify_0x43(pk_r5, m_legit, sign_0x43(d_k1_r5, d_p521_r5, shrincs_seed_r5, m_legit))
    # Even exposing ALL BIP 32 secrets (k_m, c_m, d_k1_r5) and d_p521_r5 yields distinct independent outputs:
    assert shrincs_seed_r5[:16] != d_k1_r5.to_bytes(32, "big")[:16]
    assert shrincs_seed_r5[:16] != d_p521_r5.to_bytes(66, "big")[:16]
    print(f"[REGIME 5] Root-level 64B-seed HKDF separation: valid 0x43 (147B pk, d_p521={d_p521_r5.bit_length()}b); BIP 32 xpub/ECC breaks do not reach 0x40.")
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
