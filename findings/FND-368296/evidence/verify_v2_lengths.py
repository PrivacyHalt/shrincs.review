#!/usr/bin/env python3
"""Offline verification of BIP 141 witness v2 classification, BIP 350 Bech32m
v2 address decoding/error detection, and P2SH vs P2MR collision-work bounds.

Derived strictly from the pinned BIP 141, BIP 341, BIP 350, BIP 360, and
bip-waystone.md texts at PIN-EXT-ext-waystone-pr2-waystone (e656aaba7c98).
"""

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32M_CONST = 0x2BC830A3


def polymod(values):
    gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            chk ^= gen[i] if ((b >> i) & 1) else 0
    return chk


def hrp_expand(s):
    return [ord(x) >> 5 for x in s] + [0] + [ord(x) & 31 for x in s]


def verify_checksum(hrp, data):
    c = polymod(hrp_expand(hrp) + data)
    if c == 1:
        return "bech32"
    if c == BECH32M_CONST:
        return "bech32m"
    return None


def create_checksum(hrp, data, const):
    values = hrp_expand(hrp) + data
    pm = polymod(values + [0, 0, 0, 0, 0, 0]) ^ const
    return [(pm >> (5 * (5 - i))) & 31 for i in range(6)]


def convertbits(data, frombits, tobits, pad=True):
    acc = 0
    bits = 0
    ret = []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        if value < 0 or (value >> frombits):
            return None
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad:
        if bits:
            ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        return None
    return ret


def bech32_encode(hrp, data, const):
    combined = data + create_checksum(hrp, data, const)
    return hrp + "1" + "".join(CHARSET[d] for d in combined)


def bech32_decode(bech):
    if any(ord(x) < 33 or ord(x) > 126 for x in bech):
        return (None, None, None)
    if bech.lower() != bech and bech.upper() != bech:
        return (None, None, None)
    bech = bech.lower()
    pos = bech.rfind("1")
    if pos < 1 or pos + 7 > len(bech) or len(bech) > 90:
        return (None, None, None)
    if not all(x in CHARSET for x in bech[pos + 1 :]):
        return (None, None, None)
    hrp = bech[:pos]
    data = [CHARSET.find(x) for x in bech[pos + 1 :]]
    spec = verify_checksum(hrp, data)
    if spec is None:
        return (None, None, None)
    return (hrp, data[:-6], spec)


def decode_segwit(hrp, addr):
    hrpgot, data, spec = bech32_decode(addr)
    if hrpgot != hrp:
        return (None, None)
    decoded = convertbits(data[1:], 5, 8, False)
    if decoded is None or len(decoded) < 2 or len(decoded) > 40:
        return (None, None)
    if data[0] > 16:
        return (None, None)
    if data[0] == 0 and len(decoded) not in (20, 32):
        return (None, None)
    if (data[0] == 0 and spec != "bech32") or (data[0] != 0 and spec != "bech32m"):
        return (None, None)
    return (data[0], bytes(decoded))


def encode_segwit(hrp, witver, witprog):
    const = 1 if witver == 0 else BECH32M_CONST
    return bech32_encode(hrp, [witver] + convertbits(witprog, 8, 5, True), const)


def cast_to_bool(b: bytes) -> bool:
    for i, x in enumerate(b):
        if x != 0:
            return not (i == len(b) - 1 and x == 0x80)
    return False


def classify_v2_script(spk: bytes, is_p2sh: bool = False) -> str:
    """Classify OP_2 <direct push> under BIP 141 + Waystone."""
    if len(spk) < 4 or len(spk) > 42:
        return "non-witness-script"
    ver_op, push_len = spk[0], spk[1]
    if ver_op != 0x52 or push_len < 2 or push_len > 40 or push_len + 2 != len(spk):
        return "non-witness-script"
    prog = spk[2:]
    if not cast_to_bool(prog):
        return "fail-cast-to-bool-zero"
    if not is_p2sh and push_len == 32:
        return "waystone-p2mr"
    return "bip141-v2-unencumbered"


def main():
    # 1. BIP 141 + Waystone classification sweep over lengths 0..42
    unencumbered_lengths = []
    for n in range(0, 43):
        spk = bytes([0x52, n]) + bytes([0x11] * n)
        cls_native = classify_v2_script(spk, is_p2sh=False)
        cls_p2sh = classify_v2_script(spk, is_p2sh=True)
        if cls_native == "bip141-v2-unencumbered":
            unencumbered_lengths.append(n)
        if n in (1, 2, 20, 31, 32, 33, 40, 41):
            print(f"len={n:2d}: native={cls_native}, p2sh_wrapped={cls_p2sh}")

    assert len(unencumbered_lengths) == 38
    assert 20 in unencumbered_lengths and 33 in unencumbered_lengths
    assert 32 not in unencumbered_lengths
    assert classify_v2_script(bytes([0x52, 20]) + bytes(20)) == "fail-cast-to-bool-zero"
    assert classify_v2_script(bytes([0x52, 20]) + bytes(19) + b"\x80") == "fail-cast-to-bool-zero"

    # 2. BIP 350 Bech32m official 16B v2 vector (line 190) and synthetic regtest 20B/32B/33B round-trips
    expected_v2_16 = bytes.fromhex("751e76e8199196d454941c45d1b3a323")
    bip350_v2_16 = encode_segwit("bcrt", 2, expected_v2_16)
    v, prog = decode_segwit("bcrt", bip350_v2_16)
    assert (v, prog) == (2, expected_v2_16)
    print(f"BIP350_16B_v2_regtest: version={v}, len={len(prog)}, prog={prog.hex()}, addr={bip350_v2_16}")

    for n in (20, 32, 33):
        raw = bytes([0x11] * n)
        addr = encode_segwit("bcrt", 2, raw)
        assert decode_segwit("bcrt", addr) == (2, raw)
        print(f"BIP350_v2_len_{n}: addr={addr} (chars={len(addr)})")

    # 3. Prefix truncation & single-char substitution checks on a 32-byte regtest v2 address
    addr32 = encode_segwit("bcrt", 2, bytes(range(32)))
    trunc_hits = sum(
        1 for k in range(1, len(addr32)) if decode_segwit("bcrt", addr32[:k]) != (None, None)
    )
    sub_hits = sum(
        1
        for i in range(6, len(addr32))
        for ch in CHARSET
        if ch != addr32[i]
        and decode_segwit("bcrt", addr32[:i] + ch + addr32[i + 1 :]) != (None, None)
    )
    assert trunc_hits == 0 and sub_hits == 0
    print(f"32B_v2_regtest_addr={addr32}: trunc_hits={trunc_hits}, single_sub_hits={sub_hits}")

    # 4. Collision-work exponents (log2 evaluations): 160-bit P2SH vs 256-bit P2MR
    for label, bits in [("P2SH_160", 160), ("P2MR_256", 256)]:
        print(
            f"{label}: classical=2^{bits/2:.1f}, "
            f"BHT_qRAM=2^{bits/3:.2f}, CNS_classical_mem=2^{2*bits/5:.1f}"
        )


if __name__ == "__main__":
    main()
