# Transcription of BatchVerify from Secp521r1Schnorr.lean L441-457 (blob 6f7e5214) and of the two batch
# checks in TestVectors.lean L62-74 (blob e68c3c25) / test-vectors-to-rocq.py L97-110 (blob 5b91ad92),
# on top of the pinned reference.py primitives (blob f72163cf). Usage: python3 -I u1.py <dir with reference.py, test-vectors.csv>
import csv, hashlib, importlib.util, os, sys
src = sys.argv[1]
spec = importlib.util.spec_from_file_location("ref", os.path.join(src, "reference.py"))
ref = importlib.util.module_from_spec(spec); spec.loader.exec_module(ref)

def sig_from_bytes(b):            # Lean L367-373: fail if len x != 131
    return ref.sig_from_bytes(b) if len(b) == 131 else None
def point_from_bytes(b):
    return ref.point_from_bytes(b) if len(b) == 66 else None

GUARDS = {
    # Lean L442 / Rocq L572 as pinned
    "pinned: a.size + 1 = pk.size": lambda pk, m, sig, a: len(m) == len(pk) and len(sig) == len(pk) and len(a) + 1 == len(pk),
    # the question's mutation: require a.size >= 1 instead of a.size + 1 = pk.size
    "mutant M1: a.size >= 1":       lambda pk, m, sig, a: len(m) == len(pk) and len(sig) == len(pk) and len(a) >= 1,
    # mutant keeping the exact check but adding a.size >= 1
    "mutant M2: exact and a.size >= 1": lambda pk, m, sig, a: len(m) == len(pk) and len(sig) == len(pk) and len(a) + 1 == len(pk) and len(a) >= 1,
}

def batch_verify(guard, pk, m, sig, a):
    if not guard(pk, m, sig, a):
        return False
    a = [1] + list(a)
    s, T = 0, None
    for i in range(len(pk)):
        P = point_from_bytes(pk[i])
        if P is None: return False
        Rs = sig_from_bytes(sig[i])
        if Rs is None: return False
        R, si = Rs
        e = ref.int_from_bytes(ref.tagged_hash("secp521r1-schnorr/challenge", ref.point_to_bytes(R) + ref.point_to_bytes(P) + m[i]))
        s = s + a[i] * si
        T = ref.point_add(ref.point_add(T, ref.point_mul(R, a[i])), ref.point_mul(P, (a[i] * e) % ref.n))
    # reference.point_mul scans only 521 bits; Lean point_mul takes any Nat. Cofactor 1, so reduce mod n.
    return ref.point_mul(ref.G, s % ref.n) == T

def randomizers(count):             # TestVectors.lean L65-66, test-vectors-to-rocq.py L36-37
    return [ref.int_from_bytes(hashlib.sha256(ref.int_to_bytes(i, 4)).digest()) % 2**128 for i in range(count)]

rows = list(csv.reader(open(os.path.join(src, "test-vectors.csv"), newline="")))[1:]
valid, invalid = [], []
for r in rows:
    index, sk, pk, cxof, aux, msg, sig, result = r[:8]
    if pk == "": continue
    t = (index, bytes.fromhex(pk), bytes.fromhex(msg), bytes.fromhex(sig))
    (valid if result == "TRUE" else invalid).append(t)
print(f"signature rows with a public key: {len(valid)} valid, {len(invalid)} invalid")
for name, g in GUARDS.items():
    # existing check 1: all valid signatures in one batch, randomizers(len-1)
    c1 = batch_verify(g, [v[1] for v in valid], [v[2] for v in valid], [v[3] for v in valid], randomizers(len(valid) - 1))
    # existing check 2: every invalid with valid[0], randomizers 1; must be False
    v0 = valid[0]
    c2_bad = [i[0] for i in invalid if batch_verify(g, [v0[1], i[1]], [v0[2], i[2]], [v0[3], i[3]], randomizers(1))]
    existing_pass = c1 and not c2_bad
    # proposed u = 1 checks (a = []): must equal Verify
    u1_valid_fail = [v[0] for v in valid if not batch_verify(g, [v[1]], [v[2]], [v[3]], [])]
    u1_invalid_pass = [i[0] for i in invalid if batch_verify(g, [i[1]], [i[2]], [i[3]], [])]
    u1_matches_verify = all(batch_verify(g, [t[1]], [t[2]], [t[3]], []) == ref.schnorr_verify(t[2], t[1], t[3]) if len(t[1]) == 66 and len(t[3]) == 131 else True for t in valid + invalid)
    print(f"[{name}] existing driver checks pass: {existing_pass} (all-valid batch {c1}, invalid pairs accepted {c2_bad}); "
          f"u=1 valid rejected: {len(u1_valid_fail)}/{len(valid)}; u=1 invalid accepted: {len(u1_invalid_pass)}/{len(invalid)}; "
          f"u=1 equals reference schnorr_verify on every row: {u1_matches_verify}")
