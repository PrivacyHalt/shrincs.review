# Re-runs the shipped Lean/Rocq BatchVerify self-tests (TestVectors.lean L62-74,
# test-vectors-to-rocq.py L97-110) in Python on the pinned reference.py
# primitives, for the BatchVerify of Secp521r1Schnorr.lean L441-456 and for
# mutants that ignore or flatten the randomizers. Then adds a canceling pair
# (s_1 + 1, s_2 - 1) built from two valid CSV signatures and checks it.
# usage: python3 -I cancel.py <dir with reference.py and test-vectors.csv>
import sys, csv, importlib.util, hashlib
src = sys.argv[1]
sys.path.insert(0, src)
spec = importlib.util.spec_from_file_location("ref", src + "/reference.py")
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)

def randomizers(count):  # TestVectors.lean L65-66 / test-vectors-to-rocq.py L36-37
    return [r.int_from_bytes(hashlib.sha256(r.int_to_bytes(i, 4)).digest()) % 2**128 for i in range(count)]

def batch(pk, m, sig, a, mode="spec"):
    if not (len(m) == len(pk) == len(sig) == len(a) + 1): return False
    if mode == "ones": a = [1] * len(a)            # randomizers ignored
    if mode == "equal": a = [a[0]] * len(a) if a else a  # all a_2..a_u equal to one value
    a = [1] + a
    if mode == "equal_all": a = [a[1] if len(a) > 1 else 1] * len(a)  # a_1 too
    s, T = 0, None
    for i in range(len(pk)):
        P = r.point_from_bytes(pk[i])
        if P is None: return False
        RS = r.sig_from_bytes(sig[i])
        if RS is None: return False
        R, si = RS
        e = r.int_from_bytes(r.tagged_hash("secp521r1-schnorr/challenge", r.point_to_bytes(R) + r.point_to_bytes(P) + m[i]))
        s += a[i] * si
        T = r.point_add(T, r.point_add(r.point_mul(R, a[i] % r.n), r.point_mul(P, (a[i] * e) % r.n)))
    # reference point_mul scans 521 bits only, so reduce mod n (points have order n)
    return r.point_mul(r.G, s % r.n) == T

valid, invalid = [], []
with open(src + "/test-vectors.csv", newline="") as f:
    rows = list(csv.reader(f))
print("csv header:", rows[0])
for row in rows[1:]:
    idx, sk, pk, cx, aux, msg, sig, res = row[:8]
    if pk == "": continue
    t = (idx, bytes.fromhex(pk), bytes.fromhex(msg), bytes.fromhex(sig))
    (valid if res == "TRUE" else invalid).append(t)
print("valid", len(valid), "invalid", len(invalid))
v0 = valid[0]

def cancel_pair(v1, v2):
    R1, s1 = r.sig_from_bytes(v1[3]); R2, s2 = r.sig_from_bytes(v2[3])
    assert s1 + 1 < r.n and s2 >= 1
    return ((v1[0], v1[1], v1[2], r.sig_to_bytes(R1, s1 + 1)),
            (v2[0], v2[1], v2[2], r.sig_to_bytes(R2, s2 - 1)))

c1, c2 = cancel_pair(valid[0], valid[1])
print("canceling pair from valid #%s and #%s" % (valid[0][0], valid[1][0]))
print("  Verify(c1) =", r.schnorr_verify(c1[2], c1[1], c1[3]), " Verify(c2) =", r.schnorr_verify(c2[2], c2[1], c2[3]))
print("  sig1' =", c1[3].hex().upper())
print("  sig2' =", c2[3].hex().upper())
# also a canceling pair inside a larger batch: [valid..., c1, c2] with weights
big_pk = [t[1] for t in valid[2:6]] + [c1[1], c2[1]]
big_m = [t[2] for t in valid[2:6]] + [c1[2], c2[2]]
big_sig = [t[3] for t in valid[2:6]] + [c1[3], c2[3]]

for mode in ["spec", "ones", "equal", "equal_all"]:
    fails = 0
    if not batch([t[1] for t in valid], [t[2] for t in valid], [t[3] for t in valid], randomizers(len(valid) - 1), mode): fails += 1
    for t in invalid:
        if batch([v0[1], t[1]], [v0[2], t[2]], [v0[3], t[3]], randomizers(1), mode): fails += 1
    pair = batch([c1[1], c2[1]], [c1[2], c2[2]], [c1[3], c2[3]], randomizers(1), mode)
    six = batch(big_pk, big_m, big_sig, randomizers(5), mode)
    print(f"{mode:9s}: shipped-self-test-failures={fails}  canceling-pair-accepted={pair}  6-batch-with-pair-accepted={six}")
