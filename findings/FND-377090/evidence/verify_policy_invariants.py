#!/usr/bin/env python3
"""Clean-room deterministic verifier for Waystone/Wayscript policy invariants.

Offline, Python 3 standard library only. Verifies:
1. All 7 defined Wayscript key types (0x01, 0x02, 0x03, 0x40, 0x41, 0x42, 0x43)
   vs 249 unknown key-type bytes (249/256 = 97.265625%).
2. Exact maximum signature sizes (including the mandatory 1-byte hash_type)
   against Tapscript's 80-byte relay cap, bitcoin-dev's 197-byte ECC cap,
   a SHRINCS-only 5,778-byte cap, and Wayscript's 6,000-byte initial-stack cap.
3. Whole-byte leaf version masking hazard: (0xc3 & 0xfe) == 0xc2.
4. Optional blob SHA-1 and keyword census checks when a directory of pinned
   blobs is passed as argv[1].
"""

import hashlib
import pathlib
import re
import sys

DEFINED_MASK = 0x01 | 0x02 | 0x40
SECP256K1_KEY, SECP256K1_SIG = 32, 64
SECP521R1_KEY, SECP521R1_SIG = 66, 131
SHRINCS_KEY, SHRINCS_MIN_SIG, SHRINCS_MAX_SIG = 48, 548, 5777

TAPSCRIPT_RELAY_CAP = 80
BITCOIN_DEV_ECC_CAP = 197
SHRINCS_ONLY_CAP = 5778
WAYSCRIPT_CONSENSUS_CAP = 6000

EXPECTED_BLOBS = {
    "bip-waystone.md": "5a058c6f8b4cdf093ff60449e61e902018ba35cd",
    "bip-wayscript.md": "bbe36819e707c2c717e83e26086d982b05427224",
    "bip-0341.mediawiki": "0764e6cb762b6c17d3b3430af5532e0c63365993",
    "bip-0342.mediawiki": "d073b701ce785ab497d5d409640a16727af3a25b",
    "bip-0360.mediawiki": "99bb61dd7a9f3e5b8e8b19343c9143e628ff2b40",
    "bip-0141.mediawiki": "442d9dd8bfc9816414ebc129dacd7e462f5d8c8a",
}

POLICY_TERMS = (
    "standardness",
    "non-standard",
    "nonstandard",
    "mempool",
    "relay",
    "policy",
    "discourage",
)


def git_blob_sha1(path: pathlib.Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def check_arithmetic() -> None:
    defined = [t for t in range(256) if t != 0 and (t & ~DEFINED_MASK) == 0]
    unknown = [t for t in range(256) if t not in defined]
    assert defined == [0x01, 0x02, 0x03, 0x40, 0x41, 0x42, 0x43]
    assert len(defined) == 7 and len(unknown) == 249
    print(f"key_types: defined={len(defined)} unknown={len(unknown)}/256 ({len(unknown)/256:.6%})")

    expected_max_sigs = {
        0x01: 65,
        0x02: 132,
        0x03: 196,
        0x40: 5778,
        0x41: 5842,
        0x42: 5909,
        0x43: 5973,
    }
    exceed_80 = []
    exceed_197 = []
    exceed_5778 = []
    for t in defined:
        pk_len = (
            1
            + (SECP256K1_KEY if t & 0x01 else 0)
            + (SECP521R1_KEY if t & 0x02 else 0)
            + (SHRINCS_KEY if t & 0x40 else 0)
        )
        fixed_sig = (SECP256K1_SIG if t & 0x01 else 0) + (SECP521R1_SIG if t & 0x02 else 0)
        if t & 0x40:
            min_sig = fixed_sig + SHRINCS_MIN_SIG + 1
            max_sig = fixed_sig + SHRINCS_MAX_SIG + 1
        else:
            min_sig = max_sig = fixed_sig + 1
        assert max_sig == expected_max_sigs[t]
        assert max_sig <= WAYSCRIPT_CONSENSUS_CAP
        if max_sig > TAPSCRIPT_RELAY_CAP:
            exceed_80.append(t)
        if max_sig > BITCOIN_DEV_ECC_CAP:
            exceed_197.append(t)
        if max_sig > SHRINCS_ONLY_CAP:
            exceed_5778.append(t)
        print(
            f"  t=0x{t:02x} pubkey={pk_len:3d}B sig_with_ht={min_sig}..{max_sig}B "
            f">80={max_sig > TAPSCRIPT_RELAY_CAP} >197={max_sig > BITCOIN_DEV_ECC_CAP} "
            f">5778={max_sig > SHRINCS_ONLY_CAP}"
        )

    assert len(exceed_80) == 6
    assert len(exceed_197) == 4
    assert exceed_5778 == [0x41, 0x42, 0x43]

    # Whole-byte leaf version vs Taproot 0xfe masking check
    assert (0xC3 & 0xFE) == 0xC2
    assert (0xC0 & 0xFE) == 0xC0
    undefined_non_annex = [v for v in range(256) if v not in (0xC2, 0x50)]
    assert len(undefined_non_annex) == 254
    print(
        f"leaf_versions: defined=1 (0xc2), undefined_non_0x50={len(undefined_non_annex)}, "
        f"0xc3&0xfe==0xc2={(0xC3 & 0xFE) == 0xC2}"
    )


def check_blobs(blob_dir: pathlib.Path) -> None:
    for fname, want in EXPECTED_BLOBS.items():
        fpath = blob_dir / fname
        if not fpath.exists():
            continue
        got = git_blob_sha1(fpath)
        assert got == want, f"{fname}: expected {want}, got {got}"
        lines = fpath.read_text(encoding="utf-8").splitlines()
        hits = [
            i
            for i, line in enumerate(lines, 1)
            if any(re.search(r"\b" + re.escape(t) + r"\b", line.lower()) for t in POLICY_TERMS)
        ]
        print(f"blob_ok: {fname} ({got[:8]}, {len(lines)} lines) policy_term_lines={hits}")
        if fname == "bip-waystone.md":
            assert hits == [172], f"unexpected hits in bip-waystone.md: {hits}"
            assert "PERMANENT FUND LOSS" not in fpath.read_text(encoding="utf-8")
        elif fname == "bip-wayscript.md":
            assert hits == [565], f"unexpected hits in bip-wayscript.md: {hits}"
        elif fname == "bip-0341.mediawiki":
            assert "PERMANENT FUND LOSS" in lines[62]


def main() -> None:
    check_arithmetic()
    if len(sys.argv) > 1:
        check_blobs(pathlib.Path(sys.argv[1]))
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
