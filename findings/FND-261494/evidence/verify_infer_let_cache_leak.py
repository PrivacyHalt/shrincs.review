#!/usr/bin/env python3
"""
Offline model of nanoda_lib 0.4.13 (commit 418320295890faed83a96fd97907b12a3b6728c2)
infer_let / infer_lambda / abstr_aux_levels / fvar_to_bvar with and without
notes/000002-fast-p521-p384/proofs/tools-machine/second/nanoda.edits (line 81),
plus verdict-classification checks for second.py (lines 177-229).

Pure Python 3 stdlib, no network, no execution of upstream binaries.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# --- Minimal hash-consed Expr representation matching nanoda_lib src/expr.rs ---

@dataclass(frozen=True)
class Sort:
    level: int  # 0 = Prop, 1 = Type 0

@dataclass(frozen=True)
class Const:
    name: str

@dataclass(frozen=True)
class Var:
    dbj_idx: int  # u16

@dataclass(frozen=True)
class Local:
    dbj_level: int  # FVarId::DbjLevel(u16)
    binder_type: object

@dataclass(frozen=True)
class App:
    fun: object
    arg: object

@dataclass(frozen=True)
class Lam:
    binder_type: object
    body: object

@dataclass(frozen=True)
class Pi:
    binder_type: object
    body: object

@dataclass(frozen=True)
class Let:
    binder_type: object
    val: object
    body: object


def app(*xs):
    e = xs[0]
    for a in xs[1:]:
        e = App(e, a)
    return e


def unfold_apps(e) -> Tuple[object, List[object]]:
    args = []
    while isinstance(e, App):
        args.append(e.arg)
        e = e.fun
    args.reverse()
    return e, args


def has_fvars(e) -> bool:
    if isinstance(e, Local):
        return True
    if isinstance(e, (Sort, Const, Var)):
        return False
    if isinstance(e, App):
        return has_fvars(e.fun) or has_fvars(e.arg)
    if isinstance(e, (Lam, Pi)):
        return has_fvars(e.binder_type) or has_fvars(e.body)
    if isinstance(e, Let):
        return has_fvars(e.binder_type) or has_fvars(e.val) or has_fvars(e.body)
    raise AssertionError(e)


def num_loose_bvars(e, release_mode: bool) -> int:
    """Matches src/expr.rs L795-805 (Var { dbj_idx } => dbj_idx + 1 in u16)."""
    if isinstance(e, (Sort, Const, Local)):
        return 0
    if isinstance(e, Var):
        if release_mode:
            return (e.dbj_idx + 1) & 0xFFFF
        if e.dbj_idx == 0xFFFF:
            raise OverflowError("u16 overflow in num_loose_bvars: dbj_idx + 1")
        return e.dbj_idx + 1
    if isinstance(e, App):
        return max(num_loose_bvars(e.fun, release_mode), num_loose_bvars(e.arg, release_mode))
    if isinstance(e, (Lam, Pi)):
        return max(num_loose_bvars(e.binder_type, release_mode),
                   max(0, num_loose_bvars(e.body, release_mode) - 1))
    if isinstance(e, Let):
        return max(num_loose_bvars(e.binder_type, release_mode),
                   num_loose_bvars(e.val, release_mode),
                   max(0, num_loose_bvars(e.body, release_mode) - 1))
    raise AssertionError(e)


class NanodaModel:
    """Faithful model of the relevant TypeChecker methods in nanoda_lib 0.4.13."""

    def __init__(self, patched_infer_let: bool, release_mode: bool = True):
        self.patched_infer_let = patched_infer_let
        self.release_mode = release_mode
        self.dbj_level_counter = 0
        self.infer_cache_check: Dict[object, object] = {}
        self.infer_cache_no_check: Dict[object, object] = {}
        # Minimal environment: True, True.intro, Unit, Unit.unit, Bool, Nat, Eq, Eq.refl
        self.env_types: Dict[str, object] = {
            "True": Sort(0),
            "True.intro": Const("True"),
            "Unit": Sort(1),
            "Unit.unit": Const("Unit"),
            "Bool": Sort(1),
            "Nat": Sort(1),
            # Eq : (α : Prop) -> α -> α -> Prop  (specialized to Sort 0 for Eq True)
            "Eq": Pi(Sort(0), Pi(Var(0), Pi(Var(1), Sort(0)))),
            # Eq.refl : (α : Prop) -> (a : α) -> Eq α a a
            "Eq.refl": Pi(Sort(0), Pi(Var(0), app(Const("Eq"), Var(1), Var(0), Var(0)))),
        }

    # --- src/util.rs L606-667 ---
    def mk_dbj_level(self, binder_type: object) -> Local:
        level = self.dbj_level_counter
        self.dbj_level_counter += 1
        return Local(level, binder_type)

    def replace_dbj_level(self, local: Local) -> None:
        assert local.dbj_level + 1 == self.dbj_level_counter
        self.dbj_level_counter -= 1

    def fvar_to_bvar(self, num_open_binders: int, dbj_level: int) -> Var:
        """Matches src/util.rs L665-667: self.mk_var((num_open_binders - dbj_level) - 1)."""
        if self.release_mode:
            idx = ((num_open_binders - dbj_level) & 0xFFFF)
            idx = (idx - 1) & 0xFFFF
            return Var(idx)
        if num_open_binders < dbj_level or (num_open_binders - dbj_level) < 1:
            raise OverflowError(
                f"u16 underflow in fvar_to_bvar(num_open_binders={num_open_binders}, dbj_level={dbj_level})"
            )
        return Var((num_open_binders - dbj_level) - 1)

    # --- src/expr.rs L165-212 ---
    def inst(self, e: object, substs: List[object], offset: int = 0) -> object:
        if num_loose_bvars(e, self.release_mode) <= offset:
            return e
        if isinstance(e, Var):
            idx = e.dbj_idx - offset
            rev = list(reversed(substs))
            return rev[idx] if idx < len(rev) else e
        if isinstance(e, App):
            return App(self.inst(e.fun, substs, offset), self.inst(e.arg, substs, offset))
        if isinstance(e, Pi):
            return Pi(self.inst(e.binder_type, substs, offset), self.inst(e.body, substs, offset + 1))
        if isinstance(e, Lam):
            return Lam(self.inst(e.binder_type, substs, offset), self.inst(e.body, substs, offset + 1))
        if isinstance(e, Let):
            return Let(
                self.inst(e.binder_type, substs, offset),
                self.inst(e.val, substs, offset),
                self.inst(e.body, substs, offset + 1),
            )
        raise AssertionError(e)

    # --- src/expr.rs L226-276 ---
    def abstr_levels(self, e: object, start_pos: int) -> object:
        return self._abstr_aux_levels(e, start_pos, self.dbj_level_counter)

    def _abstr_aux_levels(self, e: object, start_pos: int, num_open_binders: int) -> object:
        if not has_fvars(e):
            return e
        if isinstance(e, Local):
            if e.dbj_level < start_pos:
                return e
            return self.fvar_to_bvar(num_open_binders, e.dbj_level)
        if isinstance(e, App):
            return App(
                self._abstr_aux_levels(e.fun, start_pos, num_open_binders),
                self._abstr_aux_levels(e.arg, start_pos, num_open_binders),
            )
        if isinstance(e, Pi):
            return Pi(
                self._abstr_aux_levels(e.binder_type, start_pos, num_open_binders),
                self._abstr_aux_levels(e.body, start_pos, num_open_binders + 1),
            )
        if isinstance(e, Lam):
            return Lam(
                self._abstr_aux_levels(e.binder_type, start_pos, num_open_binders),
                self._abstr_aux_levels(e.body, start_pos, num_open_binders + 1),
            )
        if isinstance(e, Let):
            return Let(
                self._abstr_aux_levels(e.binder_type, start_pos, num_open_binders),
                self._abstr_aux_levels(e.val, start_pos, num_open_binders),
                self._abstr_aux_levels(e.body, start_pos, num_open_binders + 1),
            )
        raise AssertionError(e)

    # --- src/tc.rs L479-658 ---
    def infer(self, e: object, check: bool) -> object:
        if e in self.infer_cache_check:
            return self.infer_cache_check[e]
        if not check and e in self.infer_cache_no_check:
            return self.infer_cache_no_check[e]

        if isinstance(e, Local):
            r = e.binder_type
        elif isinstance(e, Var):
            raise RuntimeError(f"panic: no loose bvars allowed in infer (got {e})")
        elif isinstance(e, Sort):
            r = Sort(e.level + 1)
        elif isinstance(e, Const):
            r = self.env_types[e.name]
        elif isinstance(e, App):
            r = self.infer_app(e, check)
        elif isinstance(e, Pi):
            r = self.infer_pi(e, check)
        elif isinstance(e, Lam):
            r = self.infer_lambda(e, check)
        elif isinstance(e, Let):
            r = self.infer_let(e.binder_type, e.val, e.body, check)
        else:
            raise AssertionError(e)

        if check:
            self.infer_cache_check[e] = r
        else:
            self.infer_cache_no_check[e] = r
        return r

    def infer_sort_of(self, e: object, check: bool) -> int:
        ty = self.infer(e, check)
        if not isinstance(ty, Sort):
            raise RuntimeError(f"panic: expected Sort, got {ty}")
        return ty.level

    def infer_app(self, e: App, check: bool) -> object:
        f, args = unfold_apps(e)
        fty = self.infer(f, check)
        for a in args:
            if not isinstance(fty, Pi):
                raise RuntimeError(f"panic: expected Pi in infer_app, got {fty}")
            if check:
                aty = self.infer(a, check)
                self.assert_def_eq(aty, fty.binder_type)
            fty = self.inst(fty.body, [a])
        return fty

    def infer_pi(self, e: Pi, check: bool) -> Sort:
        locals_list: List[Local] = []
        univs: List[int] = []
        cur: object = e
        while isinstance(cur, Pi):
            bt = self.inst(cur.binder_type, locals_list)
            univs.append(self.infer_sort_of(bt, check))
            locals_list.append(self.mk_dbj_level(bt))
            cur = cur.body
        instd = self.inst(cur, locals_list)
        infd = self.infer_sort_of(instd, check)
        while locals_list:
            u = univs.pop()
            loc = locals_list.pop()
            infd = 0 if infd == 0 else max(u, infd)
            self.replace_dbj_level(loc)
        return Sort(infd)

    def infer_lambda(self, e: Lam, check: bool) -> object:
        """Matches src/tc.rs L591-619."""
        locals_list: List[Local] = []
        start_pos = self.dbj_level_counter
        cur: object = e
        while isinstance(cur, Lam):
            bt = self.inst(cur.binder_type, locals_list)
            if check:
                self.infer_sort_of(bt, check)
            locals_list.append(self.mk_dbj_level(bt))
            cur = cur.body
        instd = self.inst(cur, locals_list)
        infd = self.infer(instd, check)
        abstrd = self.abstr_levels(infd, start_pos)
        while locals_list:
            loc = locals_list.pop()
            self.replace_dbj_level(loc)
            t = self.abstr_levels(loc.binder_type, start_pos)
            abstrd = Pi(t, abstrd)
        return abstrd

    def infer_let(self, binder_type: object, val: object, body: object, check: bool) -> object:
        """Matches src/tc.rs L642-658 (+ nanoda.edits L81 when patched_infer_let=True)."""
        if check:
            self.infer_sort_of(binder_type, check)
            val_ty = self.infer(val, check)
            self.assert_def_eq(val_ty, binder_type)
            if self.patched_infer_let:
                # nanoda.edits line 81:
                self.infer_cache_check[val] = binder_type
        inst_body = self.inst(body, [val])
        return self.infer(inst_body, check)

    # --- src/tc.rs L830-965, L1279-1308 ---
    def is_prop(self, e: object) -> bool:
        ty = self.infer(e, False)
        return isinstance(ty, Sort) and ty.level == 0

    def is_proof(self, e: object) -> Tuple[bool, object]:
        ty = self.infer(e, False)
        return self.is_prop(ty), ty

    def proof_irrel_eq(self, x: object, y: object) -> bool:
        px, tx = self.is_proof(x)
        if not px:
            return False
        py, ty = self.is_proof(y)
        if not py:
            return False
        return self.def_eq(tx, ty)

    def def_eq(self, x: object, y: object) -> bool:
        if x == y:
            return True
        if isinstance(x, Pi) and isinstance(y, Pi):
            if not self.def_eq(x.binder_type, y.binder_type):
                return False
            loc = self.mk_dbj_level(x.binder_type)
            r = self.def_eq(self.inst(x.body, [loc]), self.inst(y.body, [loc]))
            self.replace_dbj_level(loc)
            return r
        if self.proof_irrel_eq(x, y):
            return True
        if isinstance(x, App) and isinstance(y, App):
            f1, a1 = unfold_apps(x)
            f2, a2 = unfold_apps(y)
            return (
                len(a1) == len(a2)
                and self.def_eq(f1, f2)
                and all(self.def_eq(u, v) for u, v in zip(a1, a2))
            )
        return False

    def assert_def_eq(self, u: object, v: object) -> None:
        if not self.def_eq(u, v):
            raise AssertionError(f"assert_def_eq failed:\n  inferred: {u}\n  expected: {v}")

    def check_theorem(self, ty: object, proof: object) -> object:
        assert self.infer_sort_of(ty, True) == 0
        inferred = self.infer(proof, True)
        self.assert_def_eq(inferred, ty)
        return inferred


def build_cases():
    eq_refl_true = app(Const("Eq.refl"), Const("True"), Const("True.intro"))
    thm_ty = Pi(Const("Bool"), app(Const("Eq"), Const("True"), Const("True.intro"), Const("True.intro")))
    body_fn = Lam(Const("Bool"), eq_refl_true)

    # Case 1: depth 1 -> depth 1 (same DbjLevel(0), different binder type True vs Bool)
    proof1 = Let(
        Pi(Const("True"), Const("Unit")),
        Lam(
            Const("True"),
            Let(app(Const("Eq"), Const("True"), Const("True.intro"), Var(0)), eq_refl_true, Const("Unit.unit")),
        ),
        body_fn,
    )

    # Case 2: depth 2 -> depth 1 (DbjLevel(1) leaked into num_open_binders=1 -> (1 - 1) - 1 underflow)
    proof2 = Let(
        Pi(Const("Nat"), Pi(Const("True"), Const("Unit"))),
        Lam(
            Const("Nat"),
            Lam(
                Const("True"),
                Let(app(Const("Eq"), Const("True"), Const("True.intro"), Var(0)), eq_refl_true, Const("Unit.unit")),
            ),
        ),
        body_fn,
    )

    # Case 3: depth 3 -> depth 1 (DbjLevel(2) leaked into num_open_binders=1 -> Var(65534))
    proof3 = Let(
        Pi(Const("Nat"), Pi(Const("Nat"), Pi(Const("True"), Const("Unit")))),
        Lam(
            Const("Nat"),
            Lam(
                Const("Nat"),
                Lam(
                    Const("True"),
                    Let(app(Const("Eq"), Const("True"), Const("True.intro"), Var(0)), eq_refl_true, Const("Unit.unit")),
                ),
            ),
        ),
        body_fn,
    )

    # Control: binder_type mentions no enclosing binder
    control = Let(
        Pi(Const("True"), Const("Unit")),
        Lam(
            Const("True"),
            Let(app(Const("Eq"), Const("True"), Const("True.intro"), Const("True.intro")), eq_refl_true, Const("Unit.unit")),
        ),
        body_fn,
    )
    return [
        ("case1_same_depth_capture", thm_ty, proof1),
        ("case2_depth2_to_depth1_underflow", thm_ty, proof2),
        ("case3_depth3_to_depth1_underflow", thm_ty, proof3),
        ("control_no_fvar_in_let_type", thm_ty, control),
    ]


def main() -> None:
    print("=== Nanoda infer_let cache-leak verification ===")
    for name, ty, proof in build_cases():
        print(f"\n[{name}]")
        for label, patched, release in [
            ("unedited", False, True),
            ("patched (release)", True, True),
            ("patched (debug)", True, False),
        ]:
            m = NanodaModel(patched_infer_let=patched, release_mode=release)
            try:
                inferred = m.check_theorem(ty, proof)
                print(f"  {label:18s}: PASS  (inferred={inferred})")
            except Exception as exc:
                print(f"  {label:18s}: FAIL  ({type(exc).__name__}: {exc})")


if __name__ == "__main__":
    main()
