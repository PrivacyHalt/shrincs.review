#!/usr/bin/env python3
"""Offline verification of totalized out-of-domain behaviors in
bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v
(BitcoinWaystone/bips commit 4e6529a7e412a38498730c7822c78ea8332fe367).

Mirrors the exact Rocq Z/list Z definitions from Secp521r1Schnorr.v without
executing any upstream code or making any network calls.
"""

import hashlib

p = 2**521 - 1
n = 0x01FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFA51868783BF2F966B7FCC0148F709A5D03BB5C9B8899C47AEBB6FB71E91386409
b = 0x0051953EB9618E1C9A1F929A21A0B68540EEA2DA725B99B315F3B8B489918EF109E156193951EC7E937B1652C0BD3BB1BF073573DF883D2C34F1EF451FD46B503F00
G = (
    0x00C6858E06B70404E9CD9E3ECB662395B4429C648139053FB521F828AF606B4D3DBAA14B5E77EFE75928FE1DC127A2FFA8DE3348B3C1856A429BF97E7E31C2E5BD66,
    0x011839296A789A3BC0045C8A5FB42C7D1BD998F54449579B446817AFBD17273E662C97EE72995EF42640C550B9013FAD0761353C7086A272C24088BE94769FD16650,
)


def range_z(k: int) -> list[int]:
    # Secp521r1Schnorr.v L85-86: map Z.of_nat (seq 0 (Z.to_nat n))
    return list(range(max(0, k)))


def slice_z(i: int, j: int, xs: list[int]) -> list[int]:
    # Secp521r1Schnorr.v L81-82: firstn (Z.to_nat (j - i)) (skipn (Z.to_nat i) x)
    start = max(0, i)
    count = max(0, j - i)
    return xs[start : start + count]


def int_to_bytes(x: int, l: int) -> list[int]:
    # Secp521r1Schnorr.v L96-97: map (fun i => Z.shiftr x (8 * (l - 1 - i)) mod 256) (range l)
    return [(x >> (8 * (l - 1 - i))) % 256 for i in range_z(l)]


def int_from_bytes(xs: list[int]) -> int:
    # Secp521r1Schnorr.v L101-102
    acc = 0
    for byte in xs:
        acc = 256 * acc + byte
    return acc


def point_to_bytes(P) -> list[int]:
    # Secp521r1Schnorr.v L435-441
    if P is None:
        return int_to_bytes(9, 1) + slice_z(1, 66, int_to_bytes(n, 66))
    x, y = P
    return int_to_bytes(8 + 2 * (y & 1) + (x >> 520), 1) + slice_z(1, 66, int_to_bytes(x, 66))


def scalar_to_bytes(s: int) -> list[int]:
    # Secp521r1Schnorr.v L443-444
    return int_to_bytes(16 + 4 * (s >> 520), 1) + slice_z(1, 66, int_to_bytes(s, 66))


def sig_to_bytes(R, s: int) -> list[int]:
    # Secp521r1Schnorr.v L446-449
    rp = point_to_bytes(R)
    sp = scalar_to_bytes(s)
    return (
        int_to_bytes(int_from_bytes(slice_z(0, 1, rp)) + int_from_bytes(slice_z(0, 1, sp)), 1)
        + slice_z(1, 66, rp)
        + slice_z(1, 66, sp)
    )


def point_from_bytes(xs: list[int]):
    # Secp521r1Schnorr.v L451-460
    if len(xs) != 66:
        return None
    h = int_from_bytes(slice_z(0, 1, xs))
    if h < 8 or h > 11:
        return None
    u = int_from_bytes(int_to_bytes(h & 1, 1) + slice_z(1, 66, xs))
    if u >= p:
        return None
    c = (pow(u, 3, p) - 3 * u + b) % p
    y = pow(c, (p + 1) // 4, p)
    if c != pow(y, 2, p):
        return None
    return (u, y if (y & 1) == ((h >> 1) & 1) else p - y)


def scalar_from_bytes_checked(xs: list[int]):
    # Secp521r1Schnorr.v L462-468
    if len(xs) != 66:
        return None
    h = int_from_bytes(slice_z(0, 1, xs))
    if h != 16 and h != 20:
        return None
    s = int_from_bytes(int_to_bytes((h >> 2) & 1, 1) + slice_z(1, 66, xs))
    if s >= n:
        return None
    return s


def scalar_from_bytes_nonzero_checked(xs: list[int]):
    # Secp521r1Schnorr.v L470-473
    s = scalar_from_bytes_checked(xs)
    if s is None or s == 0:
        return None
    return s


def sig_from_bytes(xs: list[int]):
    # Secp521r1Schnorr.v L475-481
    if len(xs) != 131:
        return None
    h = int_from_bytes(slice_z(0, 1, xs))
    if h < 24 or h > 31:
        return None
    R = point_from_bytes(int_to_bytes(h & 11, 1) + slice_z(1, 66, xs))
    if R is None:
        return None
    s = scalar_from_bytes_checked(int_to_bytes(h & 20, 1) + slice_z(66, 131, xs))
    if s is None:
        return None
    return (R, s)


def SecKeyGen(d: int):
    # Secp521r1Schnorr.v L487-489
    if d == 0 or d >= n:
        return None
    return scalar_to_bytes(d)


def point_add(P, Q):
    # Secp521r1Schnorr.v L376-392
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 != y2 or y1 == 0):
        return None
    if x1 == x2:
        lam = (3 * x1 * x1 - 3) * pow((2 * y1) % p, p - 2, p)
    else:
        lam = (y2 - y1) * pow((x2 - x1) % p, p - 2, p)
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def point_mul(k: int, P):
    # Secp521r1Schnorr.v L406-410: Zpos -> point_mul_pos, _ (0 or Zneg) -> infinity
    if k <= 0:
        return None
    res = None
    cur = P
    while k > 0:
        if k & 1:
            res = point_add(res, cur)
        cur = point_add(cur, cur)
        k >>= 1
    return res


def tagged_hash(tag_bytes: list[int], msg_bytes: list[int]) -> list[int]:
    th = hashlib.sha256(bytes(tag_bytes)).digest()
    return list(hashlib.sha256(th + th + bytes(msg_bytes)).digest())


def Verify(pk: list[int], m: list[int], sig: list[int]) -> bool:
    P = point_from_bytes(pk)
    if P is None:
        return False
    Rs = sig_from_bytes(sig)
    if Rs is None:
        return False
    R, s = Rs
    tag = list(b"secp521r1-schnorr/challenge")
    e = int_from_bytes(tagged_hash(tag, point_to_bytes(R) + point_to_bytes(P) + m))
    return point_mul(s, G) == point_add(R, point_mul(e, P))


def BatchVerify(pks: list[list[int]], ms: list[list[int]], sigs: list[list[int]], a: list[int]) -> bool:
    # Secp521r1Schnorr.v L570-577
    if len(ms) != len(pks) or len(sigs) != len(pks) or len(a) + 1 != len(pks):
        return False
    s_acc = 0
    T_acc = None
    tag = list(b"secp521r1-schnorr/challenge")
    for a_i, pk_i, m_i, sig_i in zip([1] + a, pks, ms, sigs):
        P_i = point_from_bytes(pk_i)
        if P_i is None:
            return False
        Rs = sig_from_bytes(sig_i)
        if Rs is None:
            return False
        R_i, s_i = Rs
        e_i = int_from_bytes(tagged_hash(tag, point_to_bytes(R_i) + point_to_bytes(P_i) + m_i))
        s_acc = s_acc + a_i * s_i
        T_acc = point_add(point_add(T_acc, point_mul(a_i, R_i)), point_mul(a_i * e_i, P_i))
    return point_mul(s_acc, G) == T_acc


def cxof_shake128_input(tag: list[int], x: list[int]) -> list[int]:
    # Secp521r1Schnorr.v L544-545
    return int_to_bytes(len(tag), 1) + tag + int_to_bytes(0, 167 - len(tag)) + x


def main() -> None:
    # 1. xSHA256 input-requirement violations (BIP L88-90 vs Secp521r1Schnorr.v L423-426)
    assert len(range_z((0 + 31) // 32)) == 0  # l = 0 returns [] instead of failing
    assert int_to_bytes(2**32, 4) == int_to_bytes(0, 4) == [0, 0, 0, 0]  # len(x)=2^32 and counter i=2^32 wrap
    print("[PASS] 1. xSHA256: l=0 yields []; len(x)=2^32 and block index i=2^32 wrap int_to_bytes(_, 4) to [0,0,0,0].")

    # 2. scalar_to_bytes & sig_to_bytes aliasing (BIP L141, L148 vs Secp521r1Schnorr.v L443-449)
    s_2_521 = scalar_to_bytes(2**521)
    assert s_2_521[0] == 0x18  # collides with signature header byte range 0x18..0x1F
    assert scalar_to_bytes(2**526 + 1) == scalar_to_bytes(1)
    assert scalar_from_bytes_nonzero_checked(scalar_to_bytes(2**526 + 1)) == 1
    assert sig_to_bytes(G, 2**526 + 1) == sig_to_bytes(G, 1)
    print("[PASS] 2. scalar_to_bytes / sig_to_bytes: s=2^521 yields header 0x18; s=2^526+1 aliases s=1 identically.")

    # 3. point_to_bytes off-curve aliasing (BIP L70-72, L135 vs Secp521r1Schnorr.v L327-329, L435-441)
    enc_bad = point_to_bytes((2**521, 0))
    dec_bad = point_from_bytes(enc_bad)
    assert enc_bad[0] == 0x0A and all(v == 0 for v in enc_bad[1:])
    assert dec_bad is not None
    ux, uy = dec_bad
    assert ux == 0 and (uy & 1) == 1 and (uy * uy - (ux**3 - 3 * ux + b)) % p == 0
    print(f"[PASS] 3. point_to_bytes(affine(2^521, 0)): emits 0x0a||0^65, decoded by point_from_bytes to valid curve point (0, y_odd).")

    # 4. cxof_shake128 cross-domain collision (BIP L265 vs Secp521r1Schnorr.v L544-545)
    tag1 = [0x41] + [0x00] * 166 + [0x58] * 90  # len = 257 > 167
    x1: list[int] = []
    tag2 = [0x41]  # len = 1 <= 167
    x2 = [0x58] * 90
    in1 = cxof_shake128_input(tag1, x1)
    in2 = cxof_shake128_input(tag2, x2)
    assert in1 == in2 and len(in1) == 258
    d1 = hashlib.shake_128(bytes(in1)).hexdigest(66)
    d2 = hashlib.shake_128(bytes(in2)).hexdigest(66)
    assert d1 == d2
    print(f"[PASS] 4. cxof_shake128: len(tag1)=257, x1=[] collides identically with len(tag2)=1, len(x2)=90 (SHAKE128 prefix {d1[:16]}...).")

    # 5. SecKeyGen on negative Z (Secp521r1Schnorr.v L487-489)
    sk_neg = SecKeyGen(-1)
    assert sk_neg is not None and sk_neg[0] == 0x0C and all(v == 0xFF for v in sk_neg[1:])
    assert scalar_from_bytes_checked(sk_neg) is None
    print("[PASS] 5. SecKeyGen(-1): returns Some([0x0c, 0xff*65]) instead of None; rejected by scalar_from_bytes_checked.")

    # 6. BatchVerify on out-of-range randomizers (BIP L304 vs Secp521r1Schnorr.v L570-577)
    pk1 = point_to_bytes(G)
    m1: list[int] = []
    e1 = int_from_bytes(tagged_hash(list(b"secp521r1-schnorr/challenge"), point_to_bytes(G) + pk1 + m1))
    sig1 = sig_to_bytes(G, (1 + e1) % n)
    assert Verify(pk1, m1, sig1) is True

    pk2 = point_to_bytes(G)
    m2 = list(b"invalid")
    sig2 = sig_to_bytes(G, 0)
    assert Verify(pk2, m2, sig2) is False

    assert BatchVerify([pk1, pk2], [m1, m2], [sig1, sig2], [n]) is True
    assert BatchVerify([pk1, pk2], [m1, m2], [sig1, sig2], [-1]) is True
    print("[PASS] 6. BatchVerify: invalid sig2 passes with non-negative out-of-range a2=n and negative a2=-1.")


if __name__ == "__main__":
    main()
