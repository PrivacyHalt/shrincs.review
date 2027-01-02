# Offline model: P2MR roots built per bip-waystone.md L89/L115-125 (taproot_tree_helper, no tweak).
# Wallet: N outputs, each a 3-leaf 2-of-3 tree (AB, AC, BC) over reused 0x02-typed secp521r1-format keys (dummy bytes),
# leaf version 0xc2. Observer sees one spend (reveals leaf AB -> keys A,B) and a second spend elsewhere revealing C.
# Observer enumerates candidate trees and matches roots of unspent outputs.
import hashlib, hmac, itertools, sys
def th(tag,m):
    t=hashlib.sha256(tag.encode()).digest(); return hashlib.sha256(t+t+m).digest()
def cs(n): return bytes([n]) if n<253 else b'\xfd'+n.to_bytes(2,'little')
def ser_script(s): return cs(len(s))+s
def helper(tree):  # verbatim logic of taproot_tree_helper L115-125
    if isinstance(tree,tuple):
        v,s=tree; h=th("TapLeaf",bytes([v])+ser_script(s)); return ([((v,s),b'')],h)
    l,lh=helper(tree[0]); r,rh=helper(tree[1])
    ret=[(leaf,c+rh) for leaf,c in l]+[(leaf,c+lh) for leaf,c in r]
    if rh<lh: lh,rh=rh,lh
    return (ret, th("TapBranch",lh+rh))
def push(b): return (bytes([len(b)]) if len(b)<76 else b'\x4c'+bytes([len(b)]))+b
CHECKSIG=b'\xac'; CHECKSIGVERIFY=b'\xad'; DROP=b'\x75'
def key(name): return b'\x02'+bytes([0x02])+hashlib.sha512(name).digest()+b'\x00\x01'  # 67B typed key, dummy
def leaf2(k1,k2,salt=None):
    s=(push(salt)+DROP if salt else b'')+push(k1)+CHECKSIGVERIFY+push(k2)+CHECKSIG
    return (0xc2,s)
def tree(keys,salt=None):
    A,B,C=keys; return [leaf2(A,B,salt),[leaf2(A,C,salt),leaf2(B,C,salt)]]
def root(t): return helper(t)[1]
N=int(sys.argv[1]) if len(sys.argv)>1 else 1000
A,B,C=key(b'A'),key(b'B'),key(b'C')
secret=b'wallet-secret-dummy'
for mode in ("unsalted","index-salt","secret-salt"):
    outs=[]
    for j in range(N):
        salt=None if mode=="unsalted" else (j.to_bytes(16,'big') if mode=="index-salt" else hmac.new(secret,j.to_bytes(4,'big'),hashlib.sha256).digest()[:16])
        outs.append(root(tree((A,B,C),salt)))
    # observer: knows A,B,C from two spends; enumerates all orderings of 3 keys into the template and salts 0..N-1 (public guess)
    cand={}
    perms=list(itertools.permutations([A,B,C]))
    for p in perms:
        cand[root(tree(p))]=('nosalt',p)
        for j in range(N): cand[root(tree(p,j.to_bytes(16,'big')))]=('idx',j)
    hits=sum(1 for r in outs[1:] if r in cand)
    print(f"{mode:12s} distinct_roots={len(set(outs))} observer_candidates={len(cand)} unspent_matched={hits}/{N-1}")
# wrong-key control: observer lacks C
cand2=set(root(tree(p)) for p in itertools.permutations([A,B,key(b'X')]))
print("missing-key control matched:", sum(1 for j in range(1,N) if root(tree((A,B,C))) in cand2))
# spend reveals: for unsalted, control block of leaf AB reveals sibling hash = TapBranch(AC,BC); recompute check
l,r=helper(tree((A,B,C))); (lv,s),cb=l[0]
print("AB spend control-path len",len(cb),"equals TapBranch(AC,BC):", cb==root([leaf2(A,C),leaf2(B,C)]))
# Per-output keys instead of reused keys.
# (a) keys derivable from data the observer holds (e.g. a shared extended public key): modelled as key(name||j)
# (b) keys tweaked by a wallet secret (000011 App C style P+tG, t from secret v): modelled as key(name||HMAC(v,j))
for mode in ("public-derived-keys","secret-tweaked-keys"):
    outs=[]
    for j in range(N):
        if mode=="public-derived-keys": ks=tuple(key(n+j.to_bytes(4,'big')) for n in (b'A',b'B',b'C'))
        else: ks=tuple(key(n+hmac.new(secret,j.to_bytes(4,'big'),hashlib.sha256).digest()) for n in (b'A',b'B',b'C'))
        outs.append(root(tree(ks)))
    cand=set()
    for j in range(N):
        ks=tuple(key(n+j.to_bytes(4,'big')) for n in (b'A',b'B',b'C'))
        for p in itertools.permutations(ks): cand.add(root(tree(p)))
    hits=sum(1 for r in outs if r in cand)
    print(f"{mode:20s} distinct_roots={len(set(outs))} observer_candidates={len(cand)} matched={hits}/{N}")
# BIP 341 contrast (bip-0341.mediawiki L157): script-only P2TR with internal key H (bare NUMS) vs H + rG (fresh secret r).
p=2**256-2**32-977; n=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G=(0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)
def add(P,Q):
    if P is None: return Q
    if Q is None: return P
    if P[0]==Q[0] and (P[1]+Q[1])%p==0: return None
    l=((3*P[0]*P[0])*pow(2*P[1],-1,p) if P==Q else (Q[1]-P[1])*pow(Q[0]-P[0],-1,p))%p
    x=(l*l-P[0]-Q[0])%p; return (x,(l*(P[0]-x)-P[1])%p)
def mul(k,P):
    R=None
    while k:
        if k&1: R=add(R,P)
        P=add(P,P); k>>=1
    return R
def lift_x(x):
    y=pow((x**3+7)%p,(p+1)//4,p); return (x,y if y%2==0 else p-y)
H=lift_x(0x50929b74c1a04954b78b4b6035e97a5e078a5a0f28ec96d547bfee9ace803ac0)
def xonly(P): return P[0].to_bytes(32,'big')
def p2tr(internal,mroot):
    P=internal if internal[1]%2==0 else (internal[0],p-internal[1])
    t=int.from_bytes(th("TapTweak",xonly(P)+mroot),'big'); return xonly(add(P,mul(t,G)))
T=tree((A,B,C)); r_=root(T)
M=20
bare=[p2tr(H,r_) for _ in range(M)]
blinded=[p2tr(add(H,mul(int.from_bytes(hmac.new(secret,b'r'+j.to_bytes(4,'big'),hashlib.sha256).digest(),'big')%n,G)),r_) for j in range(M)]
guess=p2tr(H,r_)
print(f"P2TR bare-H matched={sum(q==guess for q in bare)}/{M}  P2TR H+rG matched={sum(q==guess for q in blinded)}/{M} distinct={len(set(blinded))}")
print(f"P2MR same tree: witness program == root: {r_.hex()[:16]}..., recomputable from leaves alone")
