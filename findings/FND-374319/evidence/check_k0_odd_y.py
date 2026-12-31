#!/usr/bin/env python3
"""Clean-room census and projective-verifier check for test-vectors.csv row #83 (k = 0, x(R) = 0).

Usage: python3 -I check_k0_odd_y.py <dir-containing-csv-files>
Reads test-vectors.csv and point-test-vectors.csv strictly as data; does not import or run upstream code.
"""
import csv
import hashlib
import os
import sys

p = 2**521 - 1
n = 0x1FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFA51868783BF2F966B7FCC0148F709A5D03BB5C9B8899C47AEBB6FB71E91386409
b = 0x51953EB9618E1C9A1F929A21A0B68540EEA2DA725B99B315F3B8B489918EF109E156193951EC7E937B1652C0BD3BB1BF073573DF883D2C34F1EF451FD46B503F00
G = (
    0xC6858E06B70404E9CD9E3ECB662395B4429C648139053FB521F828AF606B4D3DBAA14B5E77EFE75928FE1DC127A2FFA8DE3348B3C1856A429BF97E7E31C2E5BD66,
    0x11839296A789A3BC0045C8A5FB42C7D1BD998F54449579B446817AFBD17273E662C97EE72995EF42640C550B9013FAD0761353C7086A272C24088BE94769FD16650,
)


def git_blob_sha1(path: str) -> str:
    data = open(path, "rb").read()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def tagged_hash(tag: str, msg: bytes) -> bytes:
    th = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(th + th + msg).digest()


def aff_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2:
        if y1 != y2 or y1 == 0:
            return None
        lam = ((3 * x1 * x1 - 3) * pow(2 * y1, -1, p)) % p
    else:
        lam = ((y2 - y1) * pow(x2 - x1, -1, p)) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def aff_neg(P):
    return None if P is None else (P[0], (-P[1]) % p)


def aff_mul(P, k: int):
    k %= n
    R = None
    A = P
    while k:
        if k & 1:
            R = aff_add(R, A)
        A = aff_add(A, A)
        k >>= 1
    return R


# Complete homogeneous projective addition for short Weierstrass curves with a = -3
# (Renes-Costello-Batina 2015, Alg. 4); point at infinity has Z = 0, canonically (0 : 1 : 0).
def proj_add(P, Q):
    X1, Y1, Z1 = P
    X2, Y2, Z2 = Q
    t0 = (X1 * X2) % p
    t1 = (Y1 * Y2) % p
    t2 = (Z1 * Z2) % p
    t3 = ((X1 + Y1) * (X2 + Y2) - (t0 + t1)) % p
    t4 = ((Y1 + Z1) * (Y2 + Z2) - (t1 + t2)) % p
    Y3 = ((X1 + Z1) * (X2 + Z2) - (t0 + t2)) % p
    Z3 = (b * t2) % p
    X3 = (3 * (Y3 - Z3)) % p
    Z3 = (t1 - X3) % p
    X3 = (t1 + X3) % p
    t2 = (3 * t2) % p
    Y3 = (3 * (b * Y3 - t2 - t0)) % p
    t0 = (3 * t0 - t2) % p
    t1 = (t4 * Y3) % p
    t2 = (t0 * Y3) % p
    Y3 = (X3 * Z3 + t2) % p
    X3 = (t3 * X3 - t1) % p
    Z3 = (t4 * Z3 + t3 * t0) % p
    return (X3, Y3, Z3)


def proj_neg(P):
    return (P[0], (-P[1]) % p, P[2])


def proj_mul(P, k: int):
    k %= n
    R = (0, 1, 0)
    A = P
    while k:
        if k & 1:
            R = proj_add(R, A)
        A = proj_add(A, A)
        k >>= 1
    return R


def point_to_bytes(P) -> bytes:
    return bytes([8 + 2 * (P[1] & 1) + (P[0] >> 520)]) + (P[0] % (1 << 520)).to_bytes(65, "big")


def point_from_bytes(bb: bytes):
    if len(bb) != 66:
        return None
    h = bb[0]
    if h < 8 or h > 11:
        return None
    u = ((h & 1) << 520) + int.from_bytes(bb[1:66], "big")
    if u >= p:
        return None
    c = (pow(u, 3, p) - 3 * u + b) % p
    y = pow(c, (p + 1) // 4, p)
    if (y * y) % p != c:
        return None
    if (y & 1) != ((h >> 1) & 1):
        y = p - y
    return (u, y)


def scalar_from_bytes_checked(bb: bytes):
    if len(bb) != 66:
        return None
    h = bb[0]
    if h != 16 and h != 20:
        return None
    s = (((h - 16) // 4) << 520) + int.from_bytes(bb[1:66], "big")
    if s >= n:
        return None
    return s


def sig_from_bytes(bb: bytes):
    if len(bb) != 131:
        return None
    h = bb[0]
    if h < 24 or h > 31:
        return None
    R = point_from_bytes(bytes([h & 11]) + bb[1:66])
    s = scalar_from_bytes_checked(bytes([h & 20]) + bb[66:131])
    if R is None or s is None:
        return None
    return (R, s)


def spec_verify(msg: bytes, pk: bytes, sig: bytes) -> bool:
    P = point_from_bytes(pk)
    if P is None:
        return False
    Rs = sig_from_bytes(sig)
    if Rs is None:
        return False
    R, s = Rs
    e = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", point_to_bytes(R) + point_to_bytes(P) + msg), "big")
    return aff_mul(G, s) == aff_add(R, aff_mul(P, e))


def mutant_negated_fermat_verify(msg: bytes, pk: bytes, sig: bytes) -> bool:
    """Projective verifier computing Q = (n - s)*G + e*P = -R (keeping 256-bit e positive),
    normalizing via Fermat inversion Z^(p-2) mod p (0 -> 0), checking x(Q) == u and
    ((y(Q) & 1) ^ 1) == y_parity, and omitting the Z != 0 check.
    When Q is infinite (Z == 0), (x, y) = (0, 0), so flipped parity is 1 (odd).
    """
    P = point_from_bytes(pk)
    if P is None or len(sig) != 131:
        return False
    h = sig[0]
    if h < 24 or h > 31:
        return False
    u = ((h & 1) << 520) + int.from_bytes(sig[1:66], "big")
    if u >= p:
        return False
    y_parity = (h >> 1) & 1
    s = scalar_from_bytes_checked(bytes([h & 20]) + sig[66:131])
    if s is None:
        return False
    R_bytes = bytes([h & 11]) + sig[1:66]
    e = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", R_bytes + pk + msg), "big")
    Q = proj_add(proj_mul((G[0], G[1], 1), (n - s) % n), proj_mul((P[0], P[1], 1), e))
    zinv = pow(Q[2], p - 2, p)
    qx = (Q[0] * zinv) % p
    qy = (Q[1] * zinv) % p
    return qx == u and ((qy & 1) ^ 1) == y_parity


def mutant_canonical_inf_fallthrough_verify(msg: bytes, pk: bytes, sig: bytes) -> bool:
    """Projective verifier computing R' = s*G - e*P where canonical infinity (0 : 1 : 0)
    falls through an inversion guard (if Z not in (0, 1): invert) without rejecting Z == 0.
    Produces (x, y) = (0, 1), i.e., x = 0 with odd parity 1.
    """
    P = point_from_bytes(pk)
    if P is None or len(sig) != 131:
        return False
    h = sig[0]
    if h < 24 or h > 31:
        return False
    u = ((h & 1) << 520) + int.from_bytes(sig[1:66], "big")
    if u >= p:
        return False
    y_parity = (h >> 1) & 1
    s = scalar_from_bytes_checked(bytes([h & 20]) + sig[66:131])
    if s is None:
        return False
    R_bytes = bytes([h & 11]) + sig[1:66]
    e = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", R_bytes + pk + msg), "big")
    Rp = proj_add(proj_mul((G[0], G[1], 1), s), proj_neg(proj_mul((P[0], P[1], 1), e)))
    if Rp[2] == 0:
        rx, ry = 0, 1
    elif Rp[2] == 1:
        rx, ry = Rp[0], Rp[1]
    else:
        zinv = pow(Rp[2], -1, p)
        rx, ry = (Rp[0] * zinv) % p, (Rp[1] * zinv) % p
    return rx == u and (ry & 1) == y_parity


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -I check_k0_odd_y.py <dir-containing-csv-files>")
    d = sys.argv[1]
    tv_path = os.path.join(d, "test-vectors.csv")
    pv_path = os.path.join(d, "point-test-vectors.csv")

    print(f"test-vectors.csv blob sha1:       {git_blob_sha1(tv_path)}")
    print(f"point-test-vectors.csv blob sha1: {git_blob_sha1(pv_path)}")

    with open(tv_path, newline="") as f:
        rows = list(csv.reader(f))[1:]

    sentinel = bytes([9]) + n.to_bytes(66, "big")[1:]
    verif_rows = 0
    spec_ok = m1_ok = m2_ok = 0
    k0_rows = []
    x0_rows = []
    sentinel_rows = []

    for lineno, r in enumerate(rows, start=2):
        idx, sk_hex, pk_hex, cxof, aux_hex, msg_hex, sig_hex, res_str, comment = r
        if pk_hex == "":
            continue
        verif_rows += 1
        pk = bytes.fromhex(pk_hex)
        msg = bytes.fromhex(msg_hex)
        sig = bytes.fromhex(sig_hex)
        expect = (res_str == "TRUE")

        r_bytes = bytes([sig[0] & 11]) + sig[1:66]
        r_x = ((sig[0] & 1) << 520) + int.from_bytes(sig[1:66], "big")
        r_par = (sig[0] >> 1) & 1

        if r_x == 0:
            x0_rows.append((lineno, idx, hex(sig[0]), hex(r_bytes[0]), r_par, res_str))
        if r_bytes == sentinel or pk == sentinel:
            sentinel_rows.append((lineno, idx))

        P = point_from_bytes(pk)
        Rs = sig_from_bytes(sig)
        if P is not None and Rs is not None:
            R, s = Rs
            e = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", point_to_bytes(R) + pk + msg), "big")
            if aff_add(aff_mul(G, s), aff_neg(aff_mul(P, e))) is None:
                k0_rows.append((lineno, idx, hex(sig[0]), hex(r_bytes[0]), r_x, r_par, res_str))

        s_res = spec_verify(msg, pk, sig)
        m1_res = mutant_negated_fermat_verify(msg, pk, sig)
        m2_res = mutant_canonical_inf_fallthrough_verify(msg, pk, sig)
        assert s_res == expect, f"Spec mismatch on row #{idx}"
        spec_ok += (s_res == expect)
        m1_ok += (m1_res == expect)
        m2_ok += (m2_res == expect)

    print(f"test-vectors.csv total rows: {len(rows)} (verification rows: {verif_rows}, invalid-seckey rows: {len(rows) - verif_rows})")
    print(f"spec_verify matches:                              {spec_ok}/{verif_rows}")
    print(f"mutant_negated_fermat_verify matches:             {m1_ok}/{verif_rows}")
    print(f"mutant_canonical_inf_fallthrough_verify matches:  {m2_ok}/{verif_rows}")
    print(f"rows with k = 0 (s*G - e*P = infinity):           {k0_rows}")
    print(f"rows with x(R) = 0:                               {x0_rows}")
    print(f"rows with 0x09||n[1:66] as pk or R:               {sentinel_rows}")

    with open(pv_path, newline="") as f:
        prows = list(csv.reader(f))[1:]
    pv_x0 = []
    pv_ok = 0
    for lineno, r in enumerate(prows, start=2):
        idx, enc_hex, x_hex, y_hex, comment = r
        eb = bytes.fromhex(enc_hex)
        P = point_from_bytes(eb)
        if x_hex == "":
            ok = P is None
        else:
            ok = P is not None and P[0] == int(x_hex, 16) and P[1] == int(y_hex, 16) and point_to_bytes(P) == eb
        pv_ok += ok
        if enc_hex.startswith(("08" + "00" * 65, "0A" + "00" * 65)):
            pv_x0.append((lineno, idx, f"0x{enc_hex[:2]}", comment))
    print(f"point-test-vectors.csv matches:                   {pv_ok}/{len(prows)}")
    print(f"point-test-vectors.csv X = 0 rows:                {pv_x0}")

    # Reproduce row #83 from test-vectors.py SHAKE256 derivation and construct the odd-Y companion.
    comment83 = "k is 0 and x(R) is encoded as 0: sG - eP is infinite, but R is the point with X coordinate 0 and not the point at infinity"
    d83 = int.from_bytes(hashlib.shake_256(("secp521r1-schnorr/test-vectors/" + comment83 + "/secret key").encode()).digest(66), "big") % (1 << 521)
    msg83 = hashlib.shake_256(("secp521r1-schnorr/test-vectors/" + comment83 + "/message").encode()).digest(32)
    P83 = aff_mul(G, d83)
    pk83 = point_to_bytes(P83)
    R_even = bytes([0x08]) + bytes(65)
    e_even = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", R_even + pk83 + msg83), "big")
    s_even = (e_even * d83) % n
    sig_even = bytes([R_even[0] + 16 + 4 * (s_even >> 520)]) + R_even[1:] + (s_even % (1 << 520)).to_bytes(65, "big")
    assert pk83.hex().upper() == rows[83][2]
    assert msg83.hex().upper() == rows[83][5]
    assert sig_even.hex().upper() == rows[83][6]
    print(f"Row #83 exact reproduction:                       PASS (sig[0]=0x{sig_even[0]:02X}, R_hdr=0x08)")

    R_odd = bytes([0x0A]) + bytes(65)
    P_R_odd = point_from_bytes(R_odd)
    assert P_R_odd is not None and P_R_odd[0] == 0 and (P_R_odd[1] & 1) == 1
    e_odd = int.from_bytes(tagged_hash("secp521r1-schnorr/challenge", R_odd + pk83 + msg83), "big")
    s_odd = (e_odd * d83) % n
    sig_odd = bytes([R_odd[0] + 16 + 4 * (s_odd >> 520)]) + R_odd[1:] + (s_odd % (1 << 520)).to_bytes(65, "big")
    assert aff_add(aff_mul(G, s_odd), aff_neg(aff_mul(P83, e_odd))) is None
    print(f"Odd-Y companion (R = 0x0A||0^65, k = 0):")
    print(f"  sig[0] = 0x{sig_odd[0]:02X} (bit 1 = {(sig_odd[0] >> 1) & 1}, bit 2 = {(sig_odd[0] >> 2) & 1})")
    print(f"  s*G - e*P is infinity:                          True")
    print(f"  spec_verify:                                    {spec_verify(msg83, pk83, sig_odd)}")
    print(f"  mutant_negated_fermat_verify:                   {mutant_negated_fermat_verify(msg83, pk83, sig_odd)}")
    print(f"  mutant_canonical_inf_fallthrough_verify:        {mutant_canonical_inf_fallthrough_verify(msg83, pk83, sig_odd)}")
    print(f"  companion sig hex: {sig_odd.hex().upper()}")


if __name__ == "__main__":
    main()
