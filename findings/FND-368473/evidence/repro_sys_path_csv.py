#!/usr/bin/env python3
"""Offline reproduction of CSV path resolution in bip-schnorr-secp521r1/reference.py.

Usage:
  python3 repro_sys_path_csv.py [--ref-dir /path/to/bip-schnorr-secp521r1]

If --ref-dir is provided (containing reference.py, test-vectors.csv, and
point-test-vectors.csv), runs all checks against the actual pinned files.
Otherwise runs an offline self-contained model reproducing the exact
`open(os.path.join(sys.path[0], filename), newline='')` pattern from
reference.py lines 321, 384, and 411-414.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

MODEL_REFERENCE_PY = """\
import csv
import os
import sys

def test_vectors(name, filename, pubkey_gen, sign, verify) -> bool:
    all_passed = True
    with open(os.path.join(sys.path[0], filename), newline='') as csvfile:
        reader = csv.reader(csvfile)
        reader.__next__()
        for row in reader:
            if pubkey_gen(b'') != b'ok':
                all_passed = False
    if all_passed:
        print('All %s test vectors passed.' % name)
    else:
        print('Some %s test vectors failed.' % name)
    return all_passed

def test_point_vectors(filename) -> bool:
    all_passed = True
    with open(os.path.join(sys.path[0], filename), newline='') as csvfile:
        reader = csv.reader(csvfile)
        reader.__next__()
        for row in reader:
            if row[0] != '0':
                all_passed = False
    if all_passed:
        print('All point test vectors passed.')
    else:
        print('Some point test vectors failed.')
    return all_passed

if __name__ == '__main__':
    all_passed = test_vectors('Schnorr', 'test-vectors.csv', lambda x: b'ok', lambda *a: b'', lambda *a: True)
    points_passed = test_point_vectors('point-test-vectors.csv')
    sys.exit(0 if all_passed and points_passed else 1)
"""

MODEL_TEST_CSV = (
    "index,secret key,public key,cXOF,aux_rand,message,signature,verification result,comment\n"
    "0,,,,,,,,dummy row\n"
)
MODEL_POINT_CSV = (
    "index,encoded point,X,Y,comment\n"
    "0,08,00,01,dummy row\n"
)

HEADER_ONLY_TEST_CSV = (
    "index,secret key,public key,cXOF,aux_rand,message,signature,verification result,comment\n"
)
HEADER_ONLY_POINT_CSV = "index,encoded point,X,Y,comment\n"


def git_blob_sha1(path: str) -> str:
    data = open(path, "rb").read()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def run_case(label: str, cmd: list[str], cwd: str, env: dict[str, str] | None = None) -> None:
    res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    out = [ln for ln in res.stdout.strip().splitlines() if ln.strip()]
    err = [ln for ln in res.stderr.strip().splitlines() if ln.strip()]
    print(f"=== {label} ===")
    print(f"returncode: {res.returncode}")
    if out:
        print(f"stdout_tail: {out[-2:]}")
    if err:
        print(f"stderr_tail: {err[-3:]}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref-dir", help="Directory containing pinned reference.py and CSV files")
    args = parser.parse_args()

    print(f"python_version: {sys.version.splitlines()[0]}")
    base = tempfile.mkdtemp(prefix="waystone_pr3_repro_")
    try:
        ref_dir = os.path.join(base, "bip-schnorr-secp521r1")
        os.makedirs(ref_dir)
        if args.ref_dir:
            print("mode: pinned-files")
            for fname in ("reference.py", "test-vectors.csv", "point-test-vectors.csv"):
                src = os.path.join(args.ref_dir, fname)
                dst = os.path.join(ref_dir, fname)
                shutil.copy2(src, dst)
                print(f"git_blob_sha1[{fname}]: {git_blob_sha1(dst)}")
        else:
            print("mode: clean-room-model")
            open(os.path.join(ref_dir, "reference.py"), "w", encoding="utf-8").write(MODEL_REFERENCE_PY)
            open(os.path.join(ref_dir, "test-vectors.csv"), "w", encoding="utf-8").write(MODEL_TEST_CSV)
            open(os.path.join(ref_dir, "point-test-vectors.csv"), "w", encoding="utf-8").write(MODEL_POINT_CSV)

        ref_py = os.path.join(ref_dir, "reference.py")
        decoy_dir = os.path.join(base, "decoy_dir")
        caller_no_csv = os.path.join(base, "caller_no_csv")
        os.makedirs(decoy_dir)
        os.makedirs(caller_no_csv)

        open(os.path.join(decoy_dir, "test-vectors.csv"), "w", encoding="utf-8").write(HEADER_ONLY_TEST_CSV)
        open(os.path.join(decoy_dir, "point-test-vectors.csv"), "w", encoding="utf-8").write(HEADER_ONLY_POINT_CSV)

        # 1. Direct script execution (baseline)
        run_case("1. direct: python3 bip-schnorr-secp521r1/reference.py", [sys.executable, ref_py], cwd=base)

        # 2. Safe-path flag (-P)
        run_case("2. safe-path flag (-P): python3 -P reference.py (cwd=ref_dir)", [sys.executable, "-P", ref_py], cwd=ref_dir)

        # 3. PYTHONSAFEPATH=1 environment variable
        env_sp = dict(os.environ, PYTHONSAFEPATH="1")
        run_case("3. PYTHONSAFEPATH=1: python3 reference.py (cwd=ref_dir)", [sys.executable, ref_py], cwd=ref_dir, env=env_sp)

        # 4. Isolated mode (-I)
        run_case("4. isolated mode (-I): python3 -I reference.py (cwd=ref_dir)", [sys.executable, "-I", ref_py], cwd=ref_dir)

        # 5. Module mode (-m) from directory without CSVs
        env_pp = dict(os.environ, PYTHONPATH=ref_dir)
        run_case("5. module -m (no CSV in cwd): python3 -m reference", [sys.executable, "-m", "reference"], cwd=base, env=env_pp)

        # 6. Module mode (-m) from directory with header-only decoy CSVs
        run_case("6. module -m (header-only CSV in cwd): python3 -m reference", [sys.executable, "-m", "reference"], cwd=decoy_dir, env=env_pp)

        # 7. Import from another script whose directory lacks CSVs (even with cwd=ref_dir)
        caller_script_1 = os.path.join(caller_no_csv, "run_port.py")
        open(caller_script_1, "w", encoding="utf-8").write(
            f"import sys\nsys.path.append({ref_dir!r})\nimport reference\n"
            "ok = reference.test_vectors('Port', 'test-vectors.csv', lambda sk: b'\\x00'*66, lambda m,sk,a,x: b'\\x00'*131, lambda m,pk,s: True)\n"
            "print('RESULT:', ok)\n"
        )
        run_case("7. import from caller_no_csv/run_port.py (cwd=ref_dir)", [sys.executable, caller_script_1], cwd=ref_dir)

        # 8. Import from another script whose directory holds a header-only CSV (broken port returns True!)
        caller_script_2 = os.path.join(decoy_dir, "run_broken_port.py")
        open(caller_script_2, "w", encoding="utf-8").write(
            f"import sys\nsys.path.append({ref_dir!r})\nimport reference\n"
            "ok1 = reference.test_vectors('BrokenPort', 'test-vectors.csv', lambda sk: b'\\x00'*66, lambda m,sk,a,x: b'\\x00'*131, lambda m,pk,s: True)\n"
            "ok2 = reference.test_point_vectors('point-test-vectors.csv')\n"
            "print('RESULTS:', ok1, ok2)\n"
        )
        run_case("8. import from decoy_dir/run_broken_port.py (cwd=ref_dir, broken port)", [sys.executable, caller_script_2], cwd=ref_dir)

        # 9. Running from a zip archive (zipapp)
        zip_path = os.path.join(base, "bundle.zip")
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(ref_py, "__main__.py")
            zf.write(os.path.join(ref_dir, "test-vectors.csv"), "test-vectors.csv")
            zf.write(os.path.join(ref_dir, "point-test-vectors.csv"), "point-test-vectors.csv")
        run_case("9. zip archive: python3 bundle.zip", [sys.executable, zip_path], cwd=base)

        # 10. Inline command (-c) from directory without CSVs
        run_case(
            "10. inline -c (no CSV in cwd)",
            [sys.executable, "-c", f"import sys; sys.path.append({ref_dir!r}); import reference; reference.test_point_vectors('point-test-vectors.csv')"],
            cwd=base,
        )

        # 11. Absolute filename passed explicitly (works while sys.path non-empty)
        abs_point_csv = os.path.join(ref_dir, "point-test-vectors.csv")
        run_case(
            "11. absolute filename passed explicitly",
            [sys.executable, "-c", f"import sys; sys.path.append({ref_dir!r}); import reference; print('PASSED:', reference.test_point_vectors({abs_point_csv!r}))"],
            cwd=base,
        )

        # 12. Empty sys.path even with absolute filename
        run_case(
            "12. empty sys.path with absolute filename",
            [sys.executable, "-c", f"import sys; sys.path.append({ref_dir!r}); import reference; sys.path.clear(); reference.test_point_vectors({abs_point_csv!r})"],
            cwd=ref_dir,
        )
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
