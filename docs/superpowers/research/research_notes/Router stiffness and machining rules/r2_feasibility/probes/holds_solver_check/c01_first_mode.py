"""Checker, claim 1: the free motion behind holds' first solve attempt on a router path (as `_readings` sets it up:
supports and every spare's ground node held, no spare tied yet), each member's mean translation and rotation in it,
and the bonds between the uprights and the base. Also which of the router's children are screwed to `left` or
`x.mplate` and to `base` (are the foot brackets the only screws between the uprights and the base?).

    cd <worktree> && uv run python <this file> [spec|specb|loop] [x|y|z] [rigid|pinned]
"""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(__file__)
PROBES = os.path.join(HERE, "..", "holds_solver")
sys.path.insert(0, PROBES)
import harness  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(PROBES, "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "spec"
    axis = sys.argv[2] if len(sys.argv) > 2 else "x"
    bound = sys.argv[3] if len(sys.argv) > 3 else "rigid"
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr

    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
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
    with _project_imports(harness.ROUTER), using(profile):
        _UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)), _CHECKING.set(r)
        node = view(built)
        g = graph(node)
        for up in ("left", "x.mplate"):
            screwed = [nb for nb in g.neighbours(up) if g.link(up, nb).screws]
            print(f"{up} is screwed to: {screwed}")
            for nb in screwed:
                if nb != "base" and "base" in g.neighbours(nb) and g.link(nb, "base").screws:
                    print(f"   {nb} is also screwed to base")
            if "base" in g.neighbours(up):
                lk = g.link(up, "base")
                print(f"   {up}–base: screws {len(lk.screws)}, contacts {len(lk.contacts)}, touch {lk.touch is not None},"
                      f" slides {len(lk.slides)}, joint() {lk.jointed is not None}")
        (a, decl), = h03.decls(r, which, axis)
        path = st._units_on(node, decl.path)
        info, _ = st._path_info(node, path, g, profile)
        links = st._path_links(g, path)
        cases = st._cases(node, decl, [], g, path, _MASS.get(), profile, [])
        held = st._supports(node, decl, g, path)
        spare = [h for p in path for nb in g.neighbours(p) if nb not in path and _structural(g, nb)
                 and not is_joint(g, nb, path) for h in held_at(g, p, nb, f"{nb} (off the path)")
                 if all(h.point.tolist() != x.point.tolist() for x in held)]
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, spare)
        loads = {k: np.r_[sum(c.force for c in cs), sum(c.moment for c in cs)] for k, cs in model.load_nodes.items()}
        grounds = {gr: range(6) for _, _, gr in (*model.supports, *model.spares)}
        try:
            sol = fr.solve(model.tied(bound), grounds, loads)
            print(f"[{which} {axis} {bound}] first attempt solved: load nodes |u| "
                  f"{[float(np.linalg.norm(sol.u[k][:3])) for k in loads]}")
            return
        except fr.Unsolved as un:
            mode = un.mode
        print(f"[{which} {axis} {bound}] first attempt Unsolved: _free_part {st._free_part(model, mode)}; "
              f"message: {st._free_motion(model, model.tied(bound), mode, bound)}")
        for name, m in model.members.items():
            ks = list(m.nodes.values())
            print(f"   {name:16s} mean u {np.round(np.mean([mode[k][:3] for k in ks], axis=0), 4)} "
                  f"mean θ {np.round(np.mean([mode[k][3:] for k in ks], axis=0), 6)}")


if __name__ == "__main__":
    main()
