# Re-runs the Lean/Rocq BatchVerify self-tests (TestVectors.lean L62-74,
# test-vectors-to-rocq.py L97-110) in Python on top of the pinned reference.py
# primitives, for the spec BatchVerify and two mutants.
import sys, csv, importlib.util, hashlib
src = sys.argv[1]
sys.path.insert(0, src)
spec = importlib.util.spec_from_file_location("ref", src + "/reference.py")
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)

def randomizers(count):
    return [r.int_from_bytes(hashlib.sha256(r.int_to_bytes(i, 4)).digest()) % 2**128 for i in range(count)]

def batch(pk, m, sig, a, mode):
    if not (len(m) == len(pk) == len(sig) == len(a) + 1): return False
    a = [1] + a
    if mode == "zero_a1": a[0] = 0          # mutant 1: a_1 = 0 (index 0 parsed, contributes nothing)
    s, T = 0, None
    for i in range(len(pk)):
        if mode == "skip0" and i == 0: continue  # mutant 2: index 0 never read
        P = r.point_from_bytes(pk[i])
        if P is None: return False
        RS = r.sig_from_bytes(sig[i])
        if RS is None: return False
        R, si = RS
        e = r.int_from_bytes(r.tagged_hash("secp521r1-schnorr/challenge", r.point_to_bytes(R) + r.point_to_bytes(P) + m[i]))
        s += a[i] * si
        T = r.point_add(T, r.point_add(r.point_mul(R, a[i]), r.point_mul(P, (a[i] * e) % r.n)))
    return r.point_mul(r.G, s % r.n) == T  # reference point_mul reads only 521 bits, so reduce mod n (points have order n)

valid, invalid = [], []
with open(src + "/test-vectors.csv", newline="") as f:
    for row in list(csv.reader(f))[1:]:
        idx, sk, pk, cx, aux, msg, sig, res = row[:8]
        if pk == "": continue
        t = (idx, bytes.fromhex(pk), bytes.fromhex(msg), bytes.fromhex(sig))
        (valid if res == "TRUE" else invalid).append(t)
print("valid", len(valid), "first", valid[0][0], "invalid", len(invalid), [t[0] for t in invalid])
v0 = valid[0]
for mode in ["spec", "zero_a1", "skip0"]:
    fails = 0
    ok_all = batch([t[1] for t in valid], [t[2] for t in valid], [t[3] for t in valid], randomizers(len(valid) - 1), mode)
    if not ok_all: fails += 1
    for t in invalid:   # shipped test: [valid_0, invalid_k]
        if batch([v0[1], t[1]], [v0[2], t[2]], [v0[3], t[3]], randomizers(1), mode): fails += 1
    swapped = [t[0] for t in invalid  # extra check not in the suite: [invalid_k, valid_0]
               if batch([t[1], v0[1]], [t[2], v0[2]], [t[3], v0[3]], randomizers(1), mode)]
    print(f"{mode}: all-valid={ok_all} shipped-suite-failures={fails} swapped-order-accepts={swapped}")
