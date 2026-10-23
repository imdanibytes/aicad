"""R3 feasibility (solver): one cold build of the router's two tip_ok checks (a copy of examples/router in the
scratchpad, `only=` the two checks), instrumented, nothing in src/ changed:

- item A (3): every slice `region()` reads while `tip.build_loop` builds a loop, recorded per part with its polygon
  (occ_poly), today's kind and J; written to router_sections.pkl;
- item B: at every pose of each check, the moving parts' masses lumped as `tip_report._first_mode` lumps them, their
  3x3 compliances from unit loads on the same `Linear` factorisation (the band centres, the cutter at its own
  stiffness as the first mode's shape takes it): Dunkerley's bound, the lumped model's exact first mode, and
  Rayleigh's per direction (the kernel's own `_first_mode`); written to router_modes.json;
- item C: every `Linear` the loops make (its frame, fixed), each placement (springs, at) and each solve's zero
  pattern and loads, for c_router.py; written to router_linear.pkl.

Run (one heavy process): uv run python tools/quiet.py "<this dir>/router_probe.py" <scratch dir>"""
import json
import math
import os
import pickle
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO = HERE.parents[6]

import aicad.kernel.sections as ks  # noqa: E402
import aicad.kernel.tip as tip  # noqa: E402
import aicad.kernel.tip_report as tr  # noqa: E402
import aicad.structure.frame as fr  # noqa: E402
from aicad import build_file  # noqa: E402

SECTIONS, CURRENT = [], {"part": None, "in_loop": 0}
LINEARS, PLACES, SOLVES = {}, {}, {}
MODES = []
TIMES = {"dunkerley": 0.0, "dunkerley_solves": 0, "rayleigh": 0.0}

# --- item A: the slices a loop reads ----------------------------------------------------------------------------
_region = ks.region


def region(face, normal, walls_t=0.0, phi=1.0, name="", source=None):
    sec = _region(face, normal, walls_t, phi, name, source)
    if CURRENT["in_loop"]:
        from occ_poly import polygon

        try:
            poly = polygon(face, normal)
            wkb = poly.wkb
        except Exception as err:  # noqa: BLE001
            wkb = repr(err)
        SECTIONS.append(dict(part=name, kind=sec.kind, j=sec.j, area=sec.area, normal=tuple(map(float, normal)),
                             walls_t=walls_t, phi=phi, wkb=wkb))
    return sec


ks.region = region

_shape = tip._shape


def shape(node, decl, profile):
    CURRENT["in_loop"] += 1
    try:
        return _shape(node, decl, profile)
    finally:
        CURRENT["in_loop"] -= 1


tip._shape = shape

# --- item C: the Linears, their placements, their solves -------------------------------------------------------
_init, _place, _solve = fr.Linear.__init__, fr.Linear.place, fr.Linear.solve


def init(self, frame, fixed):
    t = time.perf_counter()
    _init(self, frame, fixed)
    LINEARS[id(self)] = dict(frame=pickle.dumps(frame), fixed={k: list(v) for k, v in fixed.items()},
                             r=self.Z.shape[1], n=self.n, init_s=time.perf_counter() - t)


def place(self, springs, at=None):
    _place(self, springs, at)
    key = (id(self), self._placed)
    if key not in PLACES:
        PLACES[key] = pickle.dumps((list(springs), None if at is None else dict(at)))


def solve(self, loads, ks_=None, A=None, kept=None, keep=False, **kw):
    if "ks" in kw:
        ks_ = kw.pop("ks")
    kvec = self._kvec(ks_)
    pattern = (kvec > 0).tobytes()
    key = (id(self), self._placed, pattern)
    entry = SOLVES.setdefault(key, {"loads": {}, "count": 0})
    entry["count"] += 1
    for load in loads:
        lk = tuple((int(n), tuple(np.round(np.asarray(f, float), 9))) for n, f in sorted(load.items()))
        entry["loads"][lk] = load
    return _solve(self, loads, ks_, A, kept, keep)


fr.Linear.__init__, fr.Linear.place, fr.Linear.solve = init, place, solve

# --- item B: Dunkerley beside Rayleigh ---------------------------------------------------------------------------
_first = tr._first_mode
DONE = set()


def _masses(node, decl, loop, k, profile):
    """`_first_mode`'s lumping, copied: (kg, node index, arm from the node (mm)) per moving part at pose k."""
    from aicad.kernel.mass import mass_and_centre

    names = list(node.children)
    carried, vectors = tip._moves(node, names, decl)
    moving = [name for name in names if carried[name]]
    pose = loop.poses[k][1]
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    out = []
    for name in moving:
        grams, centre = mass_and_centre([node.children[name]], profile)
        if centre is None or grams <= 0:
            continue
        where = np.asarray(centre, float) + tip._shift(name, pose, carried, vectors)
        own = [n for n, unit in loop.owner.items() if unit == name] or range(len(nodes))
        n = min(own, key=lambda i: float(np.linalg.norm(nodes[i] - where)))
        out.append((name, grams / 1000, n, where - nodes[n]))
    return out


def _unit_solve(node, loop, decl, k, loads):
    """`solve_pose(..., own=True)` (the first mode's shape when the check has a peak) with other loads: centre ends,
    the cutter at its own stiffness; no lift-off (a unit load's sign is arbitrary)."""
    own = bool(getattr(decl, "peak", ()))
    ends = tuple((t.key, "centre") for t in loop.terms.values() if t.band is not None)
    if ends not in loop.reduced:
        beams = list(loop.frame.beams)
        for key, end in ends:
            for b in loop.terms[key].beams:
                beams[b] = tip._scaled(beams[b], loop.terms[key].band, end)
        loop.reduced[ends] = loop.linear.members(beams)
    A, kept = loop.reduced[ends]
    springs = loop.springs[k]
    loop.linear.place([fr.Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    ksv = [tip._k(s, "centre", own) for s in springs]
    return loop.linear.solve(loads, ksv, A, kept, keep=True)


def first_mode(node, decl, loop, sol, c, f, profile, k):
    t = time.perf_counter()
    hz = _first(node, decl, loop, sol, c, f, profile, k)
    TIMES["rayleigh"] += time.perf_counter() - t
    name = getattr(decl, "name", None) or "tip_ok"
    MODES.append(dict(check=name, kind="report", c=c, pose=loop.poses[k][0], k=k, rayleigh=hz))
    if (name, id(loop)) in DONE:
        return hz
    DONE.add((name, id(loop)))
    dirs = [np.asarray(tr._dir(node, decl, cc), float) for cc in range(len(decl.loads))]
    for kk in range(len(loop.poses)):
        t = time.perf_counter()
        masses = _masses(node, decl, loop, kk, profile)
        loads = []
        for _, _, n, r in masses:
            for e in np.eye(3):
                loads.append({n: np.r_[e, np.cross(r, e)]})
        got = _unit_solve(node, loop, decl, kk, loads)
        TIMES["dunkerley_solves"] += 1
        m = len(masses)
        F = np.zeros((3 * m, 3 * m))
        ok = True
        for col in range(3 * m):
            if got.modes[col] is not None:
                ok = False
                continue
            u = got.u[col]
            for i, (_, _, n, r) in enumerate(masses):
                F[3 * i:3 * i + 3, col] = u[n][:3] + np.cross(u[n][3:], r)
        F = (F + F.T) / 2
        mvec = np.repeat([x[1] for x in masses], 3)
        trace = float(np.sum(mvec * np.diag(F)))
        s = np.sqrt(mvec)
        lam = float(np.linalg.eigvalsh(s[:, None] * F * s[None, :])[-1])
        dunk = math.sqrt(1000 / trace) / (2 * math.pi) if ok and trace > 0 else None
        exact = math.sqrt(1000 / lam) / (2 * math.pi) if ok and lam > 0 else None
        TIMES["dunkerley"] += time.perf_counter() - t
        # Rayleigh per direction at this pose, as the report takes it (the kernel's own function)
        ray = []
        try:
            shape_sol = tip.solve_pose(node, loop, decl, kk, own=True) if getattr(decl, "peak", ()) else \
                tip.solve_pose(node, loop, decl, kk)
            for cc in range(len(decl.loads)):
                ray.append(_first(node, decl, loop, shape_sol, cc, decl.loads[cc][2], profile, kk)
                           if tip.solved(shape_sol, cc) else None)
        except Exception as err:  # noqa: BLE001
            ray = [repr(err)]
        # the share of Dunkerley's sum per part (which masses dominate)
        per = {}
        for i, (nm, kg, _, _) in enumerate(masses):
            per[nm] = per.get(nm, 0.0) + kg * float(np.trace(F[3 * i:3 * i + 3, 3 * i:3 * i + 3]))
        top = sorted(per.items(), key=lambda x: -x[1])[:5]
        # directional Dunkerley-like sums (information only: not a bound on the 3D mode)
        axes = [float(np.sum(mvec[a::3] * np.diag(F)[a::3])) for a in range(3)]
        MODES.append(dict(check=name, kind="pose", k=kk, pose=loop.poses[kk][0], masses=m,
                          kg=float(sum(x[1] for x in masses)), dunkerley=dunk, exact=exact, rayleigh=ray,
                          top=[(nm, v / trace) for nm, v in top],
                          axes_hz=[math.sqrt(1000 / a) / (2 * math.pi) if a > 0 else None for a in axes],
                          dirs=[list(map(float, d)) for d in dirs], seconds=time.perf_counter() - t))
    return hz


tr._first_mode = first_mode


def main():
    scratch = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/r3_solver_router")
    root = scratch / "router"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(REPO / "examples" / "router", root, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    t = time.perf_counter()
    result = build_file("parts/router.py", root=root, only=["tip_ok wood", "tip_ok aluminium"])
    wall = time.perf_counter() - t
    checks = [c for c in result.checks if c.name.startswith("tip_ok")]
    for c in checks:
        print(f"== {c.name}: {c.status} {c.warns}")
        print("\n".join(line for line in c.message.splitlines() if "first mode" in line or line.startswith("tip_ok")))
    print(f"build wall {wall:.1f}s; Dunkerley {TIMES['dunkerley']:.2f}s over {TIMES['dunkerley_solves']} poses; "
          f"the kernel's Rayleigh {TIMES['rayleigh']:.2f}s")
    with open(HERE / "router_sections.pkl", "wb") as fh:
        pickle.dump(SECTIONS, fh)
    with open(HERE / "router_modes.json", "w") as fh:
        json.dump(dict(modes=MODES, times=TIMES, wall=wall), fh, indent=1, default=str)
    with open(HERE / "router_linear.pkl", "wb") as fh:
        pickle.dump(dict(linears=LINEARS, places={f"{a}:{b.hex()}": v for (a, b), v in PLACES.items()},
                         solves={f"{a}:{b.hex()}:{p.hex()}": dict(count=v["count"], loads=list(v["loads"].values()))
                                 for (a, b, p), v in SOLVES.items()}), fh)
    print(f"sections recorded {len(SECTIONS)}; linears {len(LINEARS)}; placements {len(PLACES)}; "
          f"solve keys {len(SOLVES)} ({sum(v['count'] for v in SOLVES.values())} solves)")


if __name__ == "__main__":
    main()
