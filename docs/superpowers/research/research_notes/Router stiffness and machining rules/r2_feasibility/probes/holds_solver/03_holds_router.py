"""Q1/Q2: today's holds() on examples/router under the 30N design cut at x.cutter.tip, along X, Y and Z, measured
step by step (a replica of kernel.structure.measure_holds with timing around each phase and the model kept for
inspection; the encapsulation check `_child` is skipped so nested parts can be named).

    cd <worktree> && R2_CACHE=<dir> uv run python <this file> <path> <axes> [--pickle out.pkl]

<path>: spec    holds(x.bed, left, x.mplate, base): the spec's scratch run (2026-10-12)
        specb   the same and the four foot brackets (the screws between the uprights and the base)
        loop    the tip's side of the loop: Z's plate, caps, carriages, rails, bed, nut, screw, BK, BF; X's the same
                and its motor plate (the right upright); left, the foot brackets, base (held by the feet)
        closed  loop + Y's bed, motor plate, rails, carriages, table, nut, screw, BK, BF, with the work's reaction
                (-F on the table's top datum): a self-balanced tip-work pair
<axes>: any of xyz (default xyz)
"""
import os
import pickle
import sys
import time
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

T = defaultdict(float)
C = defaultdict(int)


def timed(mod, name, label):
    fn = getattr(mod, name)

    def inner(*a, **k):
        t0 = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            T[label] += time.perf_counter() - t0
            C[label] += 1

    setattr(mod, name, inner)
    return fn


def path_of(r, which):
    z, x, y = r.x.z, r.x, r.y
    spec = [x.bed, r.left, x.mplate, r.base]
    tip_side = [z.plate, z.cap_a, z.cap_b, z.carriages, z.rails, z.bed, z.nut, z.screw, z.bk, z.bf,
                x.plate, x.carriages, x.rails, x.bed, x.nut, x.screw, x.bk, x.bf, x.mplate,
                r.left, r.brackets_l, r.brackets_r, r.base]
    work_side = [y.bed, y.mplate, y.rails, y.carriages, y.plate, y.nut, y.screw, y.bk, y.bf]
    specb = spec + [r.brackets_l, r.brackets_r]  # the spec's path and the foot brackets that screw it down
    return {"spec": spec, "specb": specb, "loop": tip_side, "closed": tip_side + work_side}[which]


def decls(r, which, axes):
    from aicad import N, Load, holds

    out = []
    for a in axes:
        f = [0 * N, 0 * N, 0 * N]
        f["xyz".index(a)] = 30 * N
        loads = [Load(r.x.cutter.tip, tuple(f))]
        if which == "closed":
            loads.append(Load(r.y.plate.plane, tuple(-q for q in f)))
        out.append((a, holds(*path_of(r, which), loads=loads, name=f"holds {which} {a}")))
    return out


def strip(frame):
    """The frame with plain tags (strings), so it pickles without the kernel's objects."""
    from dataclasses import replace

    from aicad.structure.frame import Frame

    def tag(t):
        if not t:
            return None
        return (str(t[0]), getattr(t[1], "name", str(t[1]))[:80]) if isinstance(t, tuple) and len(t) > 1 else str(t)

    return Frame(list(frame.nodes), [replace(b, tag=tag(b.tag)) for b in frame.beams],
                 [replace(t, tag=tag(t.tag)) for t in frame.ties])


def problem(model, rd):
    """`(case, bound, frame, fixed, loads, members)` as `_readings` set them up (the first try: no spares added)."""
    loads = {}
    for k, cs in model.load_nodes.items():
        mine = [c for c in cs if c in rd.case.carried]
        if mine:
            loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
    grounds = {ground: tuple(range(6)) for _, _, ground in (*model.supports, *model.spares)}
    if rd.case.balance:
        fixed = {model.anchor: tuple(range(6)), **grounds}
        frame = model.tied(rd.bound, supports=False)
    else:
        fixed = grounds
        frame = model.tied(rd.bound, extra=tuple(sp for sp in model.spares if sp[0].what in rd.held_by))
    members = {n: sorted(set(m.nodes.values())) for n, m in model.members.items()}
    beams_of = {}
    index = {id(b): i for i, b in enumerate(frame.beams)}
    for n, m in model.members.items():
        beams_of[n] = [index[id(mb.beam)] for mb in m.beams]
    return dict(case=rd.case.name, bound=rd.bound, balance=rd.case.balance, frame=strip(frame), fixed=fixed,
                loads=loads, members=members, beams_of=beams_of, free=rd.free, deflection=rd.deflection)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "spec"
    axes = sys.argv[2] if len(sys.argv) > 2 else "xyz"
    dump = sys.argv[sys.argv.index("--pickle") + 1] if "--pickle" in sys.argv else None
    import aicad.kernel.frame_model as fm
    import aicad.kernel.members as mem
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr

    timed(st, "solve", "solve")
    timed(fr, "_equilibrium", "solve._equilibrium")
    timed(fr, "_null", "solve._null")
    timed(fr, "_condense", "solve._condense")
    timed(fm, "build_member", "model.build_member")
    timed(mem, "slice_regions", "model.slice_regions")
    timed(fm, "_edge", "model._edge")
    timed(fm, "_ply", "model._ply")
    timed(st, "verdict", "verdict")

    t0 = time.perf_counter()
    cls = harness.load_router()
    part = cls()
    res, secs, profile = harness.build(part, checks=False, cache_dir=os.environ.get("R2_CACHE"))
    print(f"[build checks=False] {secs:.1f}s  (load {time.perf_counter() - t0 - secs:.1f}s)")
    from aicad.checks import _CHECKING, _MASS
    from aicad.kernel.connections import _GRAPHS, graph
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure import _UNITS
    from aicad.kernel.units import _VIEWS, view
    from aicad.profile import using
    from aicad.project import _project_imports

    built = res.built
    r = built.part
    out = {}
    with _project_imports(harness.ROUTER), using(profile):
        tokens = (_UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)),
                  _CHECKING.set(r))
        reader = _MASS.get()
        node = view(built)
        for axis, decl in decls(r, which, axes):
            T.clear()
            C.clear()
            print(f"\n=== {decl.name} ===")
            ph = {}

            def lap(label, t):
                ph[label] = time.perf_counter() - t
                return time.perf_counter()

            t = time.perf_counter()
            path = st._units_on(node, decl.path)
            g = graph(node)
            t = lap("graph", t)
            info, why = st._path_info(node, path, g, profile)
            if why:
                print("REFUSED:", why)
                continue
            links = st._path_links(g, path)
            lonely = st._disconnected(path, links)
            t = lap("links", t)
            if lonely:
                print("REFUSED: disconnected", lonely)
                continue
            lost = []
            cases = st._cases(node, decl, [], g, path, reader, profile, lost)
            t = lap("cases", t)
            if not cases:
                print("REFUSED: no case", lost)
                continue
            held = st._supports(node, decl, g, path) if decl.supports or any(not c.balance for c in cases) else []
            from aicad.kernel.loads import _structural, held_at, is_joint

            spare = [] if decl.supports else [h for p in path for nb in g.neighbours(p) if nb not in path
                                              and _structural(g, nb) and not is_joint(g, nb, path)
                                              for h in held_at(g, p, nb, f"{nb} (off the path)")
                                              if all(h.point.tolist() != x.point.tolist() for x in held)]
            t = lap("supports", t)
            model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                      profile, spare)
            t = lap("model", t)
            readings = []
            for case in cases:
                for bound in fm.BOUNDS:
                    t1 = time.perf_counter()
                    readings.append(st._readings(model, case, bound, p, profile, decl))
                    ph[f"reading {bound}"] = ph.get(f"reading {bound}", 0) + time.perf_counter() - t1
            t = time.perf_counter()
            result = st.verdict(node, decl, model, p, readings, profile)
            t = lap("verdict", t)
            # --- what it built
            fr_ = model.frame
            print(f"path ({len(path)}): {', '.join(path)}")
            print(f"frame: {len(fr_.nodes)} nodes ({6 * len(fr_.nodes)} dofs), {len(fr_.beams)} beams, "
                  f"{model.base_ties} base ties (arms/meets), {len(model.joints)} joints, {len(model.bonds)} bonds")
            for name, m in model.members.items():
                print(f"  member {name:18s} along {np.round(m.axis, 3)} L {m.length:7.1f}mm E {m.e:7.0f} "
                      f"slices {m.slices:3d} chains {len(m.chains):2d} beams {len(m.beams):3d} nodes {len(m.nodes):3d}")
            for j in model.joints:
                print(f"  joint {j.name:48s} {j.pattern:6s} lap={j.lap} rigid {j.held('rigid')} pinned {j.held('pinned')}")
            kinds = defaultdict(list)
            for kind, a, b, tie, what, only in model.bonds:
                kinds[kind].append(f"{a}–{b}{'' if only is None else '(' + only + ')'}")
            for k, v in kinds.items():
                print(f"  bonds {k}: {len(v)}: {', '.join(dict.fromkeys(v))}")
            for h, on, ground in model.supports:
                print(f"  support {h.what} on {h.holder} at {np.round(h.point, 1)} dofs {h.dofs} pinned {h.pinned_dofs}")
            print(f"  spares: {len(model.spares)}: {', '.join(dict.fromkeys(f'{h.what} on {h.holder}' for h, _, _ in model.spares))}")
            for case in cases:
                print(f"  case {case.name!r} balance={case.balance} left={[(f.what, w) for f, w in case.left]}")
                for c in case.carried:
                    print(f"    carried to {c.holder} at {np.round(c.point, 1)} F {np.round(c.force, 2)} "
                          f"M {np.round(c.moment, 1)} via {' > '.join(c.via)}  (from {c.of.what} at "
                          f"{np.round(c.of.point, 1)})")
            for rd in readings:
                if rd.sol is None:
                    print(f"  [{rd.case.name} / {rd.bound}] FREE: {rd.free}\n      found: {rd.found[:600]}")
                    continue
                u = {k: rd.sol.u[k] for k in model.load_nodes}
                print(f"  [{rd.case.name} / {rd.bound}] deflection {rd.deflection:.6g}mm rotation {rd.rotation:.3g} "
                      f"held_by={rd.held_by} converged={rd.sol.converged} released={len(rd.sol.released)}")
                for k, uk in u.items():
                    print(f"      load node {k} at {np.round(fr_.nodes[k], 1)}: u {np.array2string(uk[:3], precision=4)} "
                          f"theta {np.array2string(uk[3:], precision=3)}")
                print(f"      max |u| over frame {np.abs(rd.sol.u[:, :3]).max():.4g}mm")
            print(f"RESULT {result.status}: {result.message[:1500]}")
            print(f"phases (s): " + ", ".join(f"{k} {v:.2f}" for k, v in ph.items()))
            print(f"inner (s): " + ", ".join(f"{k} {T[k]:.2f} x{C[k]}" for k in sorted(T, key=lambda k: -T[k])))
            out[axis] = dict(path=path, model=model, readings=readings, result=result, phases=dict(ph),
                             inner={k: (T[k], C[k]) for k in T})
        _CHECKING.reset(tokens[4])
    if dump:
        keep = {}
        for a, v in out.items():
            keep[a] = [problem(v["model"], rd) for rd in v["readings"]]
        with open(dump, "wb") as fh:
            pickle.dump(keep, fh)
        print("pickled", dump)


if __name__ == "__main__":
    main()
