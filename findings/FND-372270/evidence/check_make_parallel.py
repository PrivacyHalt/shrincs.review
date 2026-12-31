#!/usr/bin/env python3
"""Offline GNU Make DAG check for bip-schnorr-secp521r1/proofs/rocq-lean4-equiv/Makefile.

Constructs a minimal temporary fixture reproducing the exact target/prerequisite DAG
of Makefile lines 18-62 (blob 998670fe59fa2304f01ad27175dd03560047731d) and
spec/rocq/Makefile lines 9-10 (blob a000d30f268734976a7b18df0531d54786ef2bde) using
harmless timestamp-logging dummy commands (no Lean/Rocq or contributor code executed).

Verifies:
1. Under `make -j4` (default target `check: lean rocq`), `../../spec/rocq/Secp521r1Schnorr.vo`
   runs exactly once before `Prelude.vo` (no parallel race on `Secp521r1Schnorr.vo`).
2. Under `make -j4`, `lean` (`$(LAKE) build`) and `spec.out` (`$(LAKE) build Restricted` +
   `$(LAKE) env lean4export Restricted`) start simultaneously and overlap in execution time.
3. Under sequential `make -j1`, `lean` finishes before `spec.out` starts.
"""

from __future__ import annotations

import pathlib
import subprocess
import tempfile


def run_schedule(jobs: int) -> list[tuple[str, str, float]]:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "spec" / "rocq").mkdir(parents=True)
        (root / "proofs" / "rocq-lean4-equiv").mkdir(parents=True)
        (root / "spec" / "rocq" / "Secp521r1Schnorr.v").write_text("")
        (root / "spec" / "rocq" / "Makefile").write_text(
            "Secp521r1Schnorr.vo: Secp521r1Schnorr.v\n"
            '\t@echo "START spec_vo $$(date +%s.%N)" >> ../../events.log\n'
            "\t@sleep 0.2\n"
            "\t@touch $@\n"
            '\t@echo "END spec_vo $$(date +%s.%N)" >> ../../events.log\n'
        )

        pdir = root / "proofs" / "rocq-lean4-equiv"
        for name in [
            "Restricted.lean",
            "lakefile.toml",
            "lake-manifest.json",
            "lean-toolchain",
            "Imported.v",
            "Prelude.v",
            "Logic.v",
            "NatLemmas.v",
            "NatBits.v",
            "IntLemmas.v",
            "ListLemmas.v",
            "Bytes.v",
            "Sha256Equiv.v",
            "CurveEquiv.v",
            "EncodingEquiv.v",
            "SchemeEquiv.v",
            "KeccakEquiv.v",
            "Equivalence.v",
        ]:
            (pdir / name).write_text("")

        (pdir / "Makefile").write_text(
            "check: lean rocq\n"
            "lean:\n"
            '\t@echo "START lean $$(date +%s.%N)" >> ../../events.log\n'
            "\t@sleep 0.3\n"
            '\t@echo "END lean $$(date +%s.%N)" >> ../../events.log\n'
            "rocq: Equivalence.vo\n"
            "spec.out: Restricted.lean lakefile.toml lake-manifest.json lean-toolchain\n"
            '\t@echo "START spec.out $$(date +%s.%N)" >> ../../events.log\n'
            "\t@sleep 0.3\n"
            "\t@touch $@\n"
            '\t@echo "END spec.out $$(date +%s.%N)" >> ../../events.log\n'
            "../../spec/rocq/Secp521r1Schnorr.vo: ../../spec/rocq/Secp521r1Schnorr.v\n"
            "\t$(MAKE) -C ../../spec/rocq Secp521r1Schnorr.vo\n"
            "%.vo: %.v\n"
            '\t@echo "BUILD $@ $$(date +%s.%N)" >> ../../events.log\n'
            "\t@touch $@\n"
            "Imported.vo: spec.out\n"
            "Prelude.vo: Imported.vo ../../spec/rocq/Secp521r1Schnorr.vo\n"
            "Logic.vo: Prelude.vo\n"
            "NatLemmas.vo: Logic.vo\n"
            "NatBits.vo: NatLemmas.vo\n"
            "IntLemmas.vo ListLemmas.vo: NatBits.vo\n"
            "Bytes.vo: IntLemmas.vo ListLemmas.vo\n"
            "Sha256Equiv.vo: Bytes.vo\n"
            "CurveEquiv.vo: Sha256Equiv.vo\n"
            "EncodingEquiv.vo: CurveEquiv.vo\n"
            "SchemeEquiv.vo: EncodingEquiv.vo\n"
            "KeccakEquiv.vo: SchemeEquiv.vo\n"
            "Equivalence.vo: KeccakEquiv.vo\n"
            ".DELETE_ON_ERROR:\n"
            ".PHONY: check lean rocq\n"
        )

        res = subprocess.run(
            ["make", f"-j{jobs}"],
            cwd=pdir,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res.returncode == 0
        events: list[tuple[str, str, float]] = []
        for line in (root / "events.log").read_text().splitlines():
            kind, target, ts = line.split()
            events.append((kind, target, float(ts)))
        return events


def main() -> None:
    ver = subprocess.check_output(["make", "--version"], text=True).splitlines()[0]
    print(f"Make version: {ver}")

    for jobs in (1, 4):
        events = run_schedule(jobs)
        times = {(k, t): ts for k, t, ts in events}
        spec_vo_runs = sum(1 for k, t, _ in events if k == "START" and t == "spec_vo")
        lean_s, lean_e = times[("START", "lean")], times[("END", "lean")]
        out_s, out_e = times[("START", "spec.out")], times[("END", "spec.out")]
        overlap = max(0.0, min(lean_e, out_e) - max(lean_s, out_s))
        prelude_t = times[("BUILD", "Prelude.vo")]
        spec_vo_e = times[("END", "spec_vo")]
        print(
            f"make -j{jobs}: spec_vo_runs={spec_vo_runs}, "
            f"spec_vo_before_prelude={spec_vo_e <= prelude_t}, "
            f"lean_vs_spec_out_overlap_s={overlap:.4f}"
        )
        assert spec_vo_runs == 1
        assert spec_vo_e <= prelude_t
        if jobs == 1:
            assert overlap == 0.0
        else:
            assert overlap > 0.1, "Expected concurrent execution of lean and spec.out under -j4"

    print("PASS: Verified non-race on Secp521r1Schnorr.vo and concurrent lean/spec.out race under make -j4.")


if __name__ == "__main__":
    main()
