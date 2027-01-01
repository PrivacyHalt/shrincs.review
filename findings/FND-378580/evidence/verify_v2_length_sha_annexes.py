#!/usr/bin/env python3
"""Clean-room verification of non-32-byte SegWit v2 inputs in Wayscript sha_annexes.

Models:
  - BIP 141 native witness program parsing (bip-0141.mediawiki L84-91, L109)
  - BIP-Waystone P2MR output definition (bip-waystone.md L65)
  - BIP-Wayscript annex and epoch 0x01 TapSighash / sha_annexes rules
    (bip-wayscript.md L173, L227-282, L304-313, L615-621)

Compares the specification's exact P2MR classifier against three plausible faulty
classifiers that omit or relax the 32-byte witness-program length check:
  1. version_only: witversion == 2 (omits program length check)
  2. le_32:        witversion == 2 and len(program) <= 32
  3. ge_32:        witversion == 2 and len(program) >= 32
"""

import hashlib
import struct


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def tagged_hash(tag: str, msg: bytes) -> bytes:
    th = sha256(tag.encode("ascii"))
    return sha256(th + th + msg)


def compact_size(n: int) -> bytes:
    if n < 0:
        raise ValueError("negative length")
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def parse_native_witness_program(spk: bytes):
    """BIP 141 L84-91: returns (version, program) or None."""
    if not (4 <= len(spk) <= 42):
        return None
    v_op = spk[0]
    if v_op == 0x00:
        version = 0
    elif 0x51 <= v_op <= 0x60:
        version = v_op - 0x50
    else:
        return None
    push_len = spk[1]
    if not (2 <= push_len <= 40):
        return None
    if push_len + 2 != len(spk):
        return None
    return version, spk[2:]


def make_native_witness_spk(version: int, program: bytes) -> bytes:
    assert 0 <= version <= 16
    assert 2 <= len(program) <= 40
    v_op = 0x00 if version == 0 else (0x50 + version)
    return bytes([v_op, len(program)]) + program


def is_p2mr_spec(spk: bytes) -> bool:
    """bip-waystone.md L65: native segwit v2 with a 32-byte witness program."""
    parsed = parse_native_witness_program(spk)
    return parsed is not None and parsed[0] == 2 and len(parsed[1]) == 32


def is_p2mr_version_only(spk: bytes) -> bool:
    """Faulty mutant 1: checks witversion == 2, omits len(program) == 32."""
    parsed = parse_native_witness_program(spk)
    return parsed is not None and parsed[0] == 2


def is_p2mr_le_32(spk: bytes) -> bool:
    """Faulty mutant 2: checks witversion == 2 and len(program) <= 32."""
    parsed = parse_native_witness_program(spk)
    return parsed is not None and parsed[0] == 2 and len(parsed[1]) <= 32


def is_p2mr_ge_32(spk: bytes) -> bool:
    """Faulty mutant 3: checks witversion == 2 and len(program) >= 32."""
    parsed = parse_native_witness_program(spk)
    return parsed is not None and parsed[0] == 2 and len(parsed[1]) >= 32


def extract_annex(spk: bytes, witness: list[bytes], classifier) -> bytes | None:
    """bip-wayscript.md L239-241."""
    if not classifier(spk):
        return None
    if len(witness) >= 2 and len(witness[-1]) >= 1 and witness[-1][0] == 0x50:
        return witness[-1]
    return None


def compute_sha_annexes(inputs: list[tuple[bytes, list[bytes]]], classifier) -> tuple[bytes, bytes]:
    """bip-wayscript.md L253-258."""
    preimage = bytearray()
    for spk, wit in inputs:
        annex = extract_annex(spk, wit, classifier)
        if annex is None:
            preimage.append(0x00)
        else:
            preimage += compact_size(len(annex)) + annex
    raw = bytes(preimage)
    return raw, sha256(raw)


def compute_wayscript_sighash(
    hash_type: int,
    inputs: list[tuple[bytes, list[bytes], bytes, int, int]],
    outputs: list[tuple[int, bytes]],
    in_idx: int,
    leaf_script: bytes,
    merkle_path: bytes,
    pubkey: bytes,
    classifier,
    n_version: int = 2,
    n_locktime: int = 0,
    codesep_pos: int = 0xFFFFFFFF,
) -> tuple[bytes, bytes | None]:
    """bip-wayscript.md L227-282 epoch 0x01 TapSighash."""
    assert hash_type in (0x01, 0x02, 0x03, 0x81, 0x82, 0x83)
    acp = (hash_type & 0x80) == 0x80
    out_type = hash_type & 0x03

    msg = bytearray()
    msg.append(hash_type)
    msg += struct.pack("<II", n_version, n_locktime)

    sha_annexes_val = None
    if not acp:
        msg += sha256(b"".join(outpoint for _, _, outpoint, _, _ in inputs))
        msg += sha256(b"".join(struct.pack("<q", amt) for _, _, _, amt, _ in inputs))
        msg += sha256(b"".join(compact_size(len(spk)) + spk for spk, _, _, _, _ in inputs))
        msg += sha256(b"".join(struct.pack("<I", seq) for _, _, _, _, seq in inputs))
        _, sha_annexes_val = compute_sha_annexes([(spk, wit) for spk, wit, _, _, _ in inputs], classifier)
        msg += sha_annexes_val

    if out_type not in (0x02, 0x03):
        msg += sha256(
            b"".join(struct.pack("<q", v) + compact_size(len(s)) + s for v, s in outputs)
        )

    spk_i, wit_i, outpoint_i, amt_i, seq_i = inputs[in_idx]
    own_annex = extract_annex(spk_i, wit_i, classifier)
    annex_present = 1 if own_annex is not None else 0
    msg.append(2 + annex_present)

    if acp:
        msg += outpoint_i
        msg += struct.pack("<q", amt_i)
        msg += compact_size(len(spk_i)) + spk_i
        msg += struct.pack("<I", seq_i)
        if annex_present:
            msg += sha256(compact_size(len(own_annex)) + own_annex)
    else:
        msg += struct.pack("<I", in_idx)

    if out_type == 0x03:
        v, s = outputs[in_idx]
        msg += sha256(struct.pack("<q", v) + compact_size(len(s)) + s)

    tapleaf_hash = tagged_hash("TapLeaf", bytes([0xC2]) + compact_size(len(leaf_script)) + leaf_script)
    leaf_path_hash = tagged_hash("TapLeafPath", tapleaf_hash + merkle_path)
    msg += leaf_path_hash
    msg += pubkey
    msg += struct.pack("<I", codesep_pos)

    return tagged_hash("TapSighash", bytes([0x01]) + bytes(msg)), sha_annexes_val


def main() -> None:
    # 1. Verify exact byte-shape equivalence across all BIP 141 native witness programs (17 * 39 = 663)
    p2mr_matches = []
    v2_non32_count = 0
    for ver in range(17):
        for prog_len in range(2, 41):
            spk = make_native_witness_spk(ver, bytes([0x11]) * prog_len)
            byte_pred = len(spk) == 34 and spk[0] == 0x52 and spk[1] == 0x20
            assert is_p2mr_spec(spk) == byte_pred
            if byte_pred:
                p2mr_matches.append((ver, prog_len))
            if ver == 2 and prog_len != 32:
                v2_non32_count += 1
                assert not is_p2mr_spec(spk)
                assert is_p2mr_version_only(spk)
    assert p2mr_matches == [(2, 32)]
    assert v2_non32_count == 38
    print(f"[PASS] BIP 141 native witness sweep (663 shapes): unique P2MR=(2,32); non-32B v2 count={v2_non32_count}")

    # Fixed 0xc2 P2MR co-input (input 1)
    leaf_script = b"\x51"  # OP_1
    merkle_path = b""
    tapleaf_hash = tagged_hash("TapLeaf", bytes([0xC2]) + compact_size(len(leaf_script)) + leaf_script)
    p2mr_spk = make_native_witness_spk(2, tapleaf_hash)
    p2mr_wit = [leaf_script, bytes([0xC2])]
    pubkey = bytes([0x01]) + bytes([0x22]) * 32
    outpoint0 = bytes([0xAA]) * 32 + struct.pack("<I", 0)
    outpoint1 = bytes([0xBB]) * 32 + struct.pack("<I", 1)
    tx_outputs = [(10_000, p2mr_spk), (20_000, p2mr_spk)]

    classifiers = {
        "spec": is_p2mr_spec,
        "version_only": is_p2mr_version_only,
        "le_32": is_p2mr_le_32,
        "ge_32": is_p2mr_ge_32,
    }

    # 2. Check a suite satisfying bip-wayscript.md L313 using non-v2 outputs
    l313_non_v2_controls = {
        "P2TR (v1, 32B)": make_native_witness_spk(1, bytes([0x33]) * 32),
        "P2A (v1, 2B)": bytes([0x51, 0x02, 0x4E, 0x73]),
        "P2WSH (v0, 32B)": make_native_witness_spk(0, bytes([0x44]) * 32),
        "P2WPKH (v0, 20B)": make_native_witness_spk(0, bytes([0x55]) * 20),
        "P2SH (23B)": bytes([0xA9, 0x14]) + bytes([0x66]) * 20 + bytes([0x87]),
        "SegWit v3 (32B)": make_native_witness_spk(3, bytes([0x77]) * 32),
        "P2MR positive control (v2, 32B)": p2mr_spk,
    }

    wit_50aa = [bytes([0x01]), bytes([0x50, 0xAA])]
    for label, spk0 in l313_non_v2_controls.items():
        ref_pre, ref_dig = compute_sha_annexes([(spk0, wit_50aa), (p2mr_spk, p2mr_wit)], is_p2mr_spec)
        for cname, cfn in classifiers.items():
            pre, dig = compute_sha_annexes([(spk0, wit_50aa), (p2mr_spk, p2mr_wit)], cfn)
            assert pre == ref_pre and dig == ref_dig, f"Unexpected divergence on {label} for {cname}"
    print("[PASS] All 3 faulty classifiers agree 100% with spec on P2TR, P2A, P2WSH, P2WPKH, P2SH, v3, and 32B P2MR")

    # 3. Probe 31-byte and 33-byte SegWit v2 outputs across witness shapes and all 6 hash types
    v2_probes = {
        "SegWit v2 31-byte (0x52 0x1f <31B>)": make_native_witness_spk(2, bytes([0x31]) * 31),
        "SegWit v2 33-byte (0x52 0x21 <33B>)": make_native_witness_spk(2, bytes([0x33]) * 33),
    }
    witness_shapes = {
        "empty []": [],
        "1-item [0x50aa]": [bytes([0x50, 0xAA])],
        "2-item [0x01, 0x50]": [bytes([0x01]), bytes([0x50])],
        "2-item [0x01, 0x50aa]": [bytes([0x01]), bytes([0x50, 0xAA])],
        "3-item [0x01, 0x02, 0x50deadbeef]": [bytes([0x01]), bytes([0x02]), bytes([0x50, 0xDE, 0xAD, 0xBE, 0xEF])],
    }

    expected_zero_pre = b"\x00\x00"
    expected_zero_dig = sha256(expected_zero_pre)
    print(f"\nSpec sha_annexes for 0000: {expected_zero_dig.hex()}")

    for plabel, spk0 in v2_probes.items():
        print(f"\n== {plabel} (len={len(spk0)}, prefix={spk0[:2].hex()}) ==")
        for wlabel, wit0 in witness_shapes.items():
            pre_s, dig_s = compute_sha_annexes([(spk0, wit0), (p2mr_spk, p2mr_wit)], is_p2mr_spec)
            assert pre_s == expected_zero_pre and dig_s == expected_zero_dig
            diffs = []
            for cname in ("version_only", "le_32", "ge_32"):
                pre_m, dig_m = compute_sha_annexes([(spk0, wit0), (p2mr_spk, p2mr_wit)], classifiers[cname])
                if pre_m != pre_s:
                    diffs.append(f"{cname}:pre={pre_m.hex()},dig={dig_m.hex()[:16]}...")
            diff_str = "; ".join(diffs) if diffs else "none (matches spec)"
            print(f"  witness={wlabel:<34} spec=0000 -> divergences: {diff_str}")

        # Verify full epoch 0x01 TapSighash across all 6 allowed hash_type bytes for 2-item [0x01, 0x50aa]
        tx_inputs = [
            (spk0, wit_50aa, outpoint0, 50_000, 0xFFFFFFFF),
            (p2mr_spk, p2mr_wit, outpoint1, 60_000, 0xFFFFFFFF),
        ]
        for ht in (0x01, 0x02, 0x03, 0x81, 0x82, 0x83):
            sh_s, ann_s = compute_wayscript_sighash(
                ht, tx_inputs, tx_outputs, 1, leaf_script, merkle_path, pubkey, is_p2mr_spec
            )
            sh_v, ann_v = compute_wayscript_sighash(
                ht, tx_inputs, tx_outputs, 1, leaf_script, merkle_path, pubkey, is_p2mr_version_only
            )
            if ht & 0x80:
                assert sh_s == sh_v and ann_s is None and ann_v is None
            else:
                assert sh_s != sh_v and ann_s != ann_v
                assert ann_s.hex() == "96a296d224f285c67bee93c30f8a309157f0daa35dc5b87e410b78630a09cfc7"
                assert ann_v.hex() == "3e7765896609696b604aa9e71f72e85f6e1d0cee68c78da83a5b62b3c8ed0363"
        print("  [PASS] Full TapSighash (epoch 0x01): diverges on 0x01/0x02/0x03, agrees on 0x81/0x82/0x83")

    # 4. Confirm matrix: 31B kills {version_only, le_32}; 33B kills {version_only, ge_32}; pair kills all 3
    spk31 = v2_probes["SegWit v2 31-byte (0x52 0x1f <31B>)"]
    spk33 = v2_probes["SegWit v2 33-byte (0x52 0x21 <33B>)"]
    killed_by_31 = {
        c for c in ("version_only", "le_32", "ge_32")
        if compute_sha_annexes([(spk31, wit_50aa), (p2mr_spk, p2mr_wit)], classifiers[c])[0] != expected_zero_pre
    }
    killed_by_33 = {
        c for c in ("version_only", "le_32", "ge_32")
        if compute_sha_annexes([(spk33, wit_50aa), (p2mr_spk, p2mr_wit)], classifiers[c])[0] != expected_zero_pre
    }
    assert killed_by_31 == {"version_only", "le_32"}
    assert killed_by_33 == {"version_only", "ge_32"}
    assert (killed_by_31 | killed_by_33) == {"version_only", "le_32", "ge_32"}
    print(f"\n[PASS] Mutant kill sets: 31B={sorted(killed_by_31)}, 33B={sorted(killed_by_33)}, union=all 3")


if __name__ == "__main__":
    main()
