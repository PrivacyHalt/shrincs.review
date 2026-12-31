#!/usr/bin/env python3
"""Offline static verification of Print Assumptions gating in
BitcoinWaystone/bips (PIN-EXT-ext-waystone-pr3-secp521r1) versus
SHRINCS/libshrincs (PIN-R4-libshrincs).

Reads local copies of commit-pinned files, verifies every git blob SHA-1 hash,
and checks Equivalence.v, Makefile, README.md, Equivalence.lean, all pinned
Rocq .v sources, and libshrincs proof/audit/{check.sh,allowed.txt,probe.v}.
Executes zero upstream code, Makefiles, Rocq, or Lean binaries (Protocol F2).
"""

import argparse
import hashlib
import os
import re
import sys

WAYSTONE_BLOBS = {
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.v": "4adb8fc4dca2803f81ebda470964118651f259f8",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Makefile": "998670fe59fa2304f01ad27175dd03560047731d",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/README.md": "084da78753352990f2f204be20ffa0efb47ab1bf",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.lean": "defa49219372a701b0352f7f885e711eb3b838c5",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Imported.v": "8d76333eee828f035f5fb200ec3598762c714380",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Bytes.v": "725fdcf7d6deda88f6606031f8cffb44cdc539a2",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/CurveEquiv.v": "9b6812fa971ff740a24bd3c693d5a81a4dc9fc66",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/EncodingEquiv.v": "86e1d44e621054e06dc5450190d3acf49800f217",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/IntLemmas.v": "32b03e183e1aaaa8f2e69ebfdd05bfdd942b8e62",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/KeccakEquiv.v": "3f62b6aaefea6a693005d2960a66d29392c58d68",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/ListLemmas.v": "0ed286182bb9a6cb1cdcbd277981485d8d1ddd1f",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Logic.v": "813d4fa9a041b248ea05625f0de737a0e522ac51",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/NatBits.v": "3b0cd28442a8d72cdc50323a279db982a3191bc2",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/NatLemmas.v": "7bff39574a0552ae67f1594d409c715b12929d1f",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Prelude.v": "67c6d80af415955858ae0157f580990b308b5c60",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/SchemeEquiv.v": "b1ff7b50aea5badfa4ade1599f2118e85c7f1608",
    "bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Sha256Equiv.v": "f9dedeb3ed8094d159e00d6e5b7ac2243f8c7279",
    "bip-schnorr-secp521r1/spec/rocq/Secp521r1Schnorr.v": "aaf2c527dfb18a65ebb5b352f79c331d08886204",
    "bip-schnorr-secp521r1/spec/rocq/Fast.v": "e5b57923c1f3759df8f6654cfcceb2c570750a9f",
}

LIBSHRINCS_BLOBS = {
    "proof/audit/check.sh": "89697c5605fc32b0b83742e4b003536222266159",
    "proof/audit/allowed.txt": "14e98da0442752c4ace48abab552dc7e3e527c24",
    "proof/audit/probe.v": "64bcb4a4301219d502bd73f378c1fcb86ddaa574",
}

SCAN_RE = re.compile(
    r"\b(Admitted|admit|give_up|Axiom|Axioms|Parameter|Parameters|"
    r"Conjecture|Hypothesis|Hypotheses|Abort|bypass_check)\b"
    r"|Unset\s+(Guard|Positivity|Universe)\s+Checking"
)


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def strip_rocq_comments_and_strings(src: str) -> str:
    """Remove nested (* ... *) comments and double-quoted strings, preserving newlines."""
    out = []
    i, n = 0, len(src)
    depth = 0
    in_str = False
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if in_str:
            if ch == '"' and nxt == '"':
                i += 2
                continue
            if ch == '"':
                in_str = False
            elif ch == "\n":
                out.append("\n")
            i += 1
        elif depth > 0:
            if ch == "(" and nxt == "*":
                depth += 1
                i += 2
            elif ch == "*" and nxt == ")":
                depth -= 1
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
        else:
            if ch == "(" and nxt == "*":
                depth = 1
                i += 2
            elif ch == '"':
                in_str = True
                i += 1
            else:
                out.append(ch)
                i += 1
    return "".join(out)


def verify_blobs(root: str, mapping: dict[str, str]) -> dict[str, str]:
    texts = {}
    for rel, expected in mapping.items():
        path = os.path.join(root, rel)
        with open(path, "rb") as f:
            data = f.read()
        actual = git_blob_sha1(data)
        assert actual == expected, f"Blob mismatch for {rel}: {actual} != {expected}"
        texts[rel] = data.decode("utf-8")
    return texts


def self_test_scanner() -> None:
    positive_samples = [
        "Theorem t : True. Admitted.",
        "Axiom bad : False.",
        "Parameter p : nat.",
        "#[bypass_check(guard)] Fixpoint f (n : nat) := f n.",
        "Unset Guard Checking.",
    ]
    for s in positive_samples:
        assert SCAN_RE.search(strip_rocq_comments_and_strings(s)), f"Scanner missed: {s}"
    comment_only = '(* Admitted. Axiom bad : False. (* nested admit. *) *) Definition ok := "Admitted.".'
    assert not SCAN_RE.search(strip_rocq_comments_and_strings(comment_only)), "Scanner false positive"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--waystone-dir", required=True)
    ap.add_argument("--libshrincs-dir", required=True)
    args = ap.parse_args()

    self_test_scanner()
    ws = verify_blobs(args.waystone_dir, WAYSTONE_BLOBS)
    ls = verify_blobs(args.libshrincs_dir, LIBSHRINCS_BLOBS)
    print(f"[PASS] Verified git blob SHA-1 for {len(ws)} Waystone files and {len(ls)} libshrincs files")

    # 1. Equivalence.v Theorems vs Print Assumptions
    eq_v = ws["bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.v"].splitlines()
    theorems = [(i, m.group(1)) for i, l in enumerate(eq_v, 1) if (m := re.match(r"^Theorem\s+(\w+)", l))]
    prints = [(i, m.group(1)) for i, l in enumerate(eq_v, 1) if (m := re.match(r"^Print Assumptions\s+(\w+)\.", l))]
    printed_names = {n for _, n in prints}
    omitted = [(ln, n) for ln, n in theorems if n not in printed_names]

    assert len(theorems) == 36, len(theorems)
    assert len(prints) == 31, len(prints)
    assert prints[0] == (61, "bytes_embedding_injective")
    assert prints[-1] == (221, "BatchVerify_eq")
    assert [n for _, n in omitted] == [
        "nat_embedding_injective",
        "nat_embedding_range",
        "nat_embedding_surjective",
        "point_embedding_injective",
        "bool_embedding_injective",
    ]
    print(
        f"[PASS] Equivalence.v: {len(theorems)} Theorems, {len(prints)} Print Assumptions "
        f"(L{prints[0][0]}-L{prints[-1][0]}), {len(omitted)} omitted: {[n for _, n in omitted]}"
    )

    # 2. README.md statements
    readme = ws["bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/README.md"].splitlines()
    assert "`Equivalence.v` prints what each theorem depends on" in readme[29]  # L30
    assert "The end of `Equivalence.lean` checks that the theorems depend on no other axiom." in readme[68]  # L69
    assert "`Print Assumptions`, which `Equivalence.v` calls for every theorem" in readme[74]  # L75
    print("[PASS] README.md L30, L69, L75 wording verified (L75 overstates 31/36 coverage as 'every theorem')")

    # 3. Makefile rules
    mk = ws["bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Makefile"].splitlines()
    assert mk[14].startswith("FLAGS = -w -default-output-directory")  # L15
    assert mk[17] == "check: lean rocq"  # L18
    assert mk[24] == "rocq: Equivalence.vo"  # L25
    assert mk[38] == "%.vo: %.v"  # L39
    assert mk[40] == "\t$(ROCQ) compile $(FLAGS) $<"  # L41
    assert mk[54] == "Equivalence.vo: KeccakEquiv.vo"  # L55
    mk_full = "\n".join(mk)
    for forbidden in ("rocqchk", "coqchk", "diff", "comm", "allowed", "Admitted", "Axiom", "Print Assumptions"):
        assert forbidden not in mk_full, f"Unexpected token {forbidden} in Makefile"
    # Verify Equivalence.vo has no custom recipe overriding %.vo: %.v
    assert not any(
        line.startswith("\t") for line in mk[55:57]
    ), "Equivalence.vo should not have a custom recipe"
    print(
        "[PASS] Makefile L15-16, L18, L25, L39-41, L55: rocq target compiles Equivalence.vo via bare "
        "$(ROCQ) compile $(FLAGS) $< with 0 stdout diff/allowlist, 0 Admitted/Axiom scans, 0 rocqchk calls"
    )

    # 4. Equivalence.lean automated #guard_msgs checks
    eq_lean = ws["bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Equivalence.lean"].splitlines()
    guards = [
        (i, m.group(1))
        for i, l in enumerate(eq_lean, 1)
        if (m := re.search(r"#guard_msgs\b.*in #print axioms\s+(\w+)", l))
    ]
    assert len(guards) == 12, len(guards)
    assert guards[0][0] == 767 and guards[-1][0] == 833
    print(f"[PASS] Equivalence.lean L767-L833: {len(guards)} automated #guard_msgs in #print axioms gates")

    # 5. libshrincs proof/audit comparator
    check_sh = ls["proof/audit/check.sh"].splitlines()
    probe_v = ls["proof/audit/probe.v"].splitlines()
    allowed_txt = ls["proof/audit/allowed.txt"].splitlines()
    assert "GAP_RE=" in check_sh[98] and "Admitted" in check_sh[98]  # L99
    assert "declarations.awk" in check_sh[107]  # L108
    assert 'grep -q "^Print Assumptions $theorem\\." "$PROBE"' in check_sh[122]  # L123
    assert "awk '/^[A-Za-z_][^[:space:]]* : / { print $1 }'" in check_sh[133]  # L134
    assert 'extra=$(comm -23 "$found" "$allowed_names")' in check_sh[142]  # L143
    probe_cmds = [l for l in probe_v if l.startswith("Print Assumptions ")]
    allowed_names = [
        re.sub(r"#.*$", "", l).strip()
        for l in allowed_txt
        if l.strip() and not l.strip().startswith("#") and not l.strip().startswith("[")
    ]
    assert len(probe_cmds) == 2
    assert len(allowed_names) == 10
    print(
        f"[PASS] libshrincs proof/audit: check.sh Gates 1-4 (L98-145), probe.v ({len(probe_cmds)} probes), "
        f"allowed.txt ({len(allowed_names)} classical baselines); note L134 filters only 'name : type' lines"
    )

    # 6. Scan all pinned Rocq .v files for current proof holes / axioms / bypasses
    v_files = [k for k in WAYSTONE_BLOBS if k.endswith(".v")]
    total_hits = []
    for rel in sorted(v_files):
        cleaned = strip_rocq_comments_and_strings(ws[rel])
        for lineno, line in enumerate(cleaned.splitlines(), 1):
            if SCAN_RE.search(line):
                total_hits.append((rel, lineno, line.strip()))
    assert len(total_hits) == 0, f"Found unexpected hits: {total_hits}"
    print(f"[PASS] Clean-tree check: 0 Admitted/Axiom/Parameter/bypass_check/Unset-Checking across all {len(v_files)} pinned .v files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
