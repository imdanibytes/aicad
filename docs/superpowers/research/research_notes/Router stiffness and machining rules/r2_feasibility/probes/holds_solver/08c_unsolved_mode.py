"""Q1: the free motion `solve` reports (Unsolved.mode) on the loop path's frame as holds builds it (with its spares'
attach points), X load, rigid bound: which members move in it and how, so the message holds prints ("x.rails[1] is
free to turn about y", out_03b_loop_x.txt) can be checked against the motion itself.

    cd <worktree> && R2_CACHE=<dir> uv run python -u <this file> [x|y|z] [rigid|pinned] [--hold-spares]

With --hold-spares the spares' ground nodes (made by build_model, tied to nothing until a reading needs them) are
held in `fixed`: they have no stiffness, so their dofs have a zero diagonal, which `_equilibrium` floors at 1e-300
before dividing by its square root.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

import importlib.util  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(os.path.dirname(__file__), "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def main():
    axis = sys.argv[1] if len(sys.argv) > 1 else "x"
    bound = sys.argv[2] if len(sys.argv) > 2 else "rigid"
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr

    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
    from aicad.checks import _CHECKING, _MASS
    from aicad.kernel.connections import _GRAPHS, graph
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure import _UNITS
    from aicad.kernel.units import _VIEWS, view
    from aicad.kernel.loads import _structural, held_at, is_joint
    from aicad.profile import using
    from aicad.project import _project_imports

    built = res.built
    r = built.part
    with _project_imports(harness.ROUTER), using(profile):
        _UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)), _CHECKING.set(r)
        node = view(built)
        (a, decl), = h03.decls(r, "loop", axis)
        path = st._units_on(node, decl.path)
        g = graph(node)
        info, _ = st._path_info(node, path, g, profile)
        links = st._path_links(g, path)
        cases = st._cases(node, decl, [], g, path, _MASS.get(), profile, [])
        held = st._supports(node, decl, g, path)
        spare = [h for p in path for nb in g.neighbours(p) if nb not in path and _structural(g, nb)
                 and not is_joint(g, nb, path) for h in held_at(g, p, nb, f"{nb} (off the path)")
                 if all(h.point.tolist() != x.point.tolist() for x in held)]
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, spare)
        tied = model.tied(bound)
        loads = {}
        for k, cs in model.load_nodes.items():
            loads[k] = np.r_[sum(c.force for c in cs), sum(c.moment for c in cs)]
        fixed = {gr: range(6) for _, _, gr in model.supports}
        if "--hold-spares" in sys.argv:  # the spares' ground nodes, tied to nothing: held, which changes no physics
            fixed.update({gr: range(6) for _, _, gr in model.spares})
            print(f"holding the {len(model.spares)} spares' unconnected ground nodes")
        try:
            fr.solve(tied, fixed, loads)
            print("solved: no free motion")
            return
        except fr.Unsolved as un:
            mode = un.mode
        print(f"Unsolved ({bound}, {axis} load); holds says: {st._free_motion(model, tied, mode, bound)}")
        print(f"_free_part: {st._free_part(model, mode)}")
        rows = []
        for name, m in model.members.items():
            ks = list(m.nodes.values())
            tr = np.array([mode[k][:3] for k in ks])
            amp = np.linalg.norm(tr, axis=1)
            rot = np.mean([mode[k][3:] for k in ks], axis=0)
            mean_t = tr.mean(axis=0)
            rows.append((amp.max(), name, mean_t, rot, amp.min()))
        for amp, name, mt, rot, lo in sorted(rows, reverse=True)[:14]:
            print(f"  {name:20s} max |u| {amp:.3g} min {lo:.3g}  mean u {np.round(mt, 3)}  mean θ {np.round(rot, 5)}")
        print(f"largest rotation component {np.abs(mode[:, 3:]).max():.3g}, translation {np.abs(mode[:, :3]).max():.3g}")


if __name__ == "__main__":
    main()
