"""Scratch (R2 feasibility, loop_budget, Q4): what today's beam model reads of the router's loop members. Builds
examples/router without its checks (the CLI's build cache), then runs today's holds() model-building on two short
paths under the 30N cut at x.cutter.tip and prints, per member, its slices, chains and beams with each beam's section
(kind, A, I's, J), its length and depth, and the verdict's validity warnings; per screw group, its pattern (spread,
line, single) and what each bound holds. Read-only: no src/tests/examples edits (the build cache is the CLI's).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>" [gantry|zside|all]

Mechanism adapted from the sibling probe holds_solver/03_holds_router.py (its replica of measure_holds' phases)."""
import sys
import time
from pathlib import Path

import numpy as np

WT = Path("/Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas")
ROUTER = WT / "examples" / "router"


def build():
    import aicad
    from aicad.cache import BuildCache
    from aicad.profile import find_profile
    from aicad.project import _project_imports, load_part_class

    cls = load_part_class("parts/router.py", root=ROUTER)
    with _project_imports(ROUTER):
        profile = find_profile(ROUTER)
        t0 = time.perf_counter()
        res = aicad.build(cls(), profile, checks=False, cache=BuildCache(ROUTER / ".aicad" / "cache"))
        print(f"[build, no checks] {time.perf_counter() - t0:.1f}s")
        return res, profile


def paths(r):
    z, x = r.x.z, r.x
    return {
        "gantry": [x.bed, r.left, x.mplate, r.brackets_l, r.brackets_r, r.base],
        "zside": [z.plate, z.cap_a, z.cap_b, z.carriages, z.rails, z.bed, x.plate],
    }


def describe(model, readings, result):
    print(f"  frame: {len(model.frame.nodes)} nodes, {len(model.frame.beams)} beams, {len(model.joints)} joints, "
          f"{len(model.bonds)} bonds")
    depth = {}
    for r in readings:
        for name, dd in getattr(r, "depth", {}).items():
            depth[name] = max(depth.get(name, 0.0), dd)
    for name, m in model.members.items():
        L = m.length
        d = depth.get(name, 0.0)
        ratio = L / d if d else float("inf")
        print(f"  member {name}: along {np.round(m.axis, 3).tolist()}, L {L:.1f}mm, governing depth {d:.1f}mm, "
              f"L/d {ratio:.2f}; {m.slices} slices, {len(m.chains)} chains, {len(m.beams)} beams")
        kinds = {}
        for mb in m.beams:
            for g in mb.groups:
                sec = g.section
                kinds.setdefault(sec.kind, []).append(sec)
        for kind, secs in kinds.items():
            js = [s.j for s in secs]
            i1 = [s.i1 for s in secs]
            i2 = [s.i2 for s in secs]
            a = [s.area for s in secs]
            print(f"      sections '{kind}' x{len(secs)}: A {min(a):.0f}–{max(a):.0f} mm², I1 {min(i1):.3g}–"
                  f"{max(i1):.3g}, I2 {min(i2):.3g}–{max(i2):.3g}, J {min(js):.3g}–{max(js):.3g} mm⁴")
    for j in model.joints:
        print(f"  joint {j.name}: pattern {j.pattern}, lap {j.lap}; rigid holds {j.held('rigid')}, pinned holds "
              f"{j.held('pinned')}")
    kinds = {}
    for kind, a, b, tie, what, bound in model.bonds:
        kinds.setdefault(kind, []).append(f"{a}–{b}" + (f" ({bound})" if bound else ""))
    for kind, pairs in kinds.items():
        print(f"  bonds {kind}: {', '.join(sorted(set(pairs)))}")
    rec = getattr(result, "record", None) or result
    text = getattr(rec, "message", None) or getattr(rec, "text", None) or str(rec)
    keep = ("not a beam", "approximate", "needs FEA", "folds", "fixity", "moves its loads", "a step", "parts,")
    parts = [t.strip() for t in text.replace(" (", "; (").split("; ")]
    shown = [t for t in parts if any(k in t for k in keep)]
    print(f"  RESULT ({len(parts)} clauses; the validity ones): " + " | ".join(shown))


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    res, profile = build()
    import aicad.kernel.frame_model as fm
    import aicad.kernel.structure as st
    from aicad import N, Load, holds
    from aicad.checks import _CHECKING, _MASS
    from aicad.kernel.connections import _GRAPHS, graph
    from aicad.kernel.loads import _structural, held_at, is_joint
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure import _UNITS
    from aicad.kernel.units import _VIEWS, view
    from aicad.profile import using
    from aicad.project import _project_imports

    built = res.built
    r = built.part
    with _project_imports(ROUTER), using(profile):
        tokens = (_UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)),
                  _CHECKING.set(r))
        reader = _MASS.get()
        node = view(built)
        for name, path_parts in paths(r).items():
            if which not in ("all", name):
                continue
            for axis in "xy":
                f = [0 * N, 0 * N, 0 * N]
                f["xyz".index(axis)] = 30 * N
                decl = holds(*path_parts, loads=[Load(r.x.cutter.tip, tuple(f))], name=f"holds {name} {axis}")
                print(f"\n=== {decl.name} ===")
                t0 = time.perf_counter()
                path = st._units_on(node, decl.path)
                g = graph(node)
                info, why = st._path_info(node, path, g, profile)
                if why:
                    print("  REFUSED:", why)
                    continue
                links = st._path_links(g, path)
                lonely = st._disconnected(path, links)
                if lonely:
                    print("  REFUSED: disconnected", lonely)
                    continue
                lost = []
                cases = st._cases(node, decl, [], g, path, reader, profile, lost)
                if not cases:
                    print("  REFUSED: no case", lost)
                    continue
                held = st._supports(node, decl, g, path) if decl.supports or any(not c.balance for c in cases) else []
                spare = [h for p in path for nb in g.neighbours(p) if nb not in path and _structural(g, nb)
                         and not is_joint(g, nb, path) for h in held_at(g, p, nb, f"{nb} (off the path)")
                         if all(h.point.tolist() != x.point.tolist() for x in held)]
                model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried],
                                          held, profile, spare)
                readings = [st._readings(model, case, bound, p, profile, decl) for case in cases
                            for bound in fm.BOUNDS]
                result = st.verdict(node, decl, model, p, readings, profile)
                print(f"  path: {', '.join(path)}  ({time.perf_counter() - t0:.1f}s)")
                for rd in readings:
                    print(f"  reading {rd.case.name} / {rd.bound}: deflection {rd.deflection:.3g}mm, rotation "
                          f"{rd.rotation:.3g}, free {getattr(rd, 'free', None)}")
                describe(model, readings, result)
                if axis == "x":
                    continue
        for t, tok in zip((_UNITS, _GRAPHS, _VIEWS, _MASS, _CHECKING), tokens):
            t.reset(tok)


if __name__ == "__main__":
    main()
