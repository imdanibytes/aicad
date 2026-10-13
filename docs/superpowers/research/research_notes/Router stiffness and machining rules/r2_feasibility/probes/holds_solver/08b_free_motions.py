"""Q1/Q2 on the router's `loop` frame (03_holds_router.py's tip-side path, no spares): today's free motions with every
one-way tie engaged (each described: the parts that move in it, how; and how much of each load direction drives
it), then holds' own `_readings` for one direction and bound, every `_equilibrium` call (one per active-set step)
printed with its time as it happens.

    cd <worktree> && R2_CACHE=<dir> uv run python -u <this file> <x|y|z> <rigid|pinned> [--no-solve] [--path closed]
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

import importlib.util  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(os.path.dirname(__file__), "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def main():
    axis, bound = sys.argv[1], sys.argv[2]
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr

    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
    from aicad.checks import _CHECKING, _MASS
    from aicad.kernel.connections import _GRAPHS, graph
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
        which = sys.argv[sys.argv.index("--path") + 1] if "--path" in sys.argv else "loop"
        decls = {a: d for a, d in h03.decls(r, which, "xyz")}
        decl = decls[axis]
        path = st._units_on(node, decl.path)
        g = graph(node)
        info, _ = st._path_info(node, path, g, profile)
        links = st._path_links(g, path)
        cases = st._cases(node, decl, [], g, path, _MASS.get(), profile, [])
        balanced = all(c.balance for c in cases)
        held = [] if balanced else st._supports(node, decl, g, path)
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, [])
        tied = model.tied(bound, supports=not balanced)
        n = len(tied.nodes)
        owner = {}
        for name, m in model.members.items():
            for k in m.nodes.values():
                owner[k] = name
        for _ in range(3):
            for x in tied.ties:
                if x.arm and x.i in owner and x.j not in owner:
                    owner[x.j] = owner[x.i]
        fixed = {model.anchor: range(6)} if balanced else {gr: range(6) for _, _, gr in model.supports}
        print(f"path {which}: {len(path)} parts; balanced {balanced}; fixed {sorted(fixed)}")
        K = np.zeros((6 * n, 6 * n))
        for b in tied.beams:
            L, R = fr._axes(tied.nodes[b.i], tied.nodes[b.j], b.y)
            kl = fr.beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
            T = np.kron(np.eye(4), R)
            idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
            K[np.ix_(idx, idx)] += T.T @ kl @ T
        rows = [rw for x in tied.ties for rw, _ in fr._rows(tied, x, n)]
        for node_, dofs in fixed.items():
            for d in dofs:
                rw = np.zeros(6 * n)
                rw[6 * node_ + d] = 1.0
                rows.append(rw)
        Z = fr._null(np.array(rows), 6 * n)
        Kr = Z.T @ K @ Z
        d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
        w, V = np.linalg.eigh(Kr / d[:, None] / d[None, :])
        free = np.where(w <= fr.SINGULAR * w[-1])[0]
        print(f"[{bound}, every one-way tie engaged] {len(free)} free motions of {Kr.shape[0]}; top {w[-1]:.3g}")
        for k in free:
            mode = (Z @ (V[:, k] / d)).reshape(n, 6)
            mode /= np.abs(mode).max()
            parts = {}
            for nd in range(n):
                o = owner.get(nd)
                if o is None:
                    continue
                amp = float(np.linalg.norm(mode[nd, :3]))
                if amp > parts.get(o, (0, None))[0]:
                    parts[o] = (amp, nd)
            moving = sorted(((a, o, nd) for o, (a, nd) in parts.items() if a > 0.05), reverse=True)
            desc = []
            for a, o, nd in moving[:8]:
                tr = mode[nd, :3]
                rot = np.mean([mode[q, 3:] for q in model.members[o].nodes.values()], axis=0) if o in model.members \
                    else mode[nd, 3:]
                desc.append(f"{o} {a:.2f} (u {np.round(tr / max(np.linalg.norm(tr), 1e-12), 2)}, θ "
                            f"{np.round(rot, 4)})")
            print(f"  free motion {k}: w {w[k]:.1e}; moving: {'; '.join(desc)}")
            for ax in "xyz":
                loads = {}
                dl = decls[ax]
                cs = st._cases(node, dl, [], g, path, _MASS.get(), profile, [])
                for c in cs[0].carried:
                    kk = model.members[c.holder].nearest(tied, c.point)
                F = np.zeros(6 * n)
                for kk, cs_ in model.load_nodes.items():
                    for c in cs_:
                        f = np.zeros(6)
                        f["xyz".index(ax)] = np.linalg.norm(c.force)
                        F[6 * kk:6 * kk + 6] += f
                print(f"      the {ax} load's work on it (Fᵀmode, N·unit): {float(F @ mode.reshape(-1)):.3g}")
        if "--no-solve" in sys.argv:
            return
        # holds' own reading, each _equilibrium timed as it runs
        orig = fr._equilibrium
        count = [0, time.perf_counter()]

        def eq(K_, F_, Z_):
            t = time.perf_counter()
            out = orig(K_, F_, Z_)
            count[0] += 1
            print(f"    _equilibrium #{count[0]}: Z {Z_.shape}, {time.perf_counter() - t:.2f}s (at "
                  f"{time.perf_counter() - count[1]:.0f}s){' FREE' if out[1] is not None else ''}", flush=True)
            return out

        fr._equilibrium = eq
        t = time.perf_counter()
        rd = st._readings(model, cases[0], bound, p, profile, decl)
        print(f"reading {axis}/{bound}: {time.perf_counter() - t:.1f}s; {count[0]} _equilibrium calls; free "
              f"{rd.free!r}; held_by {rd.held_by}; deflection {rd.deflection:.4g}; "
              f"{'' if rd.sol is None else 'converged ' + str(rd.sol.converged) + ' released ' + str(len(rd.sol.released))}")


if __name__ == "__main__":
    main()
