"""Q2: the size of the frame holds builds for a router path, and the cost of each step of ONE solve on it, printed as
it goes (03_holds_router.py runs the whole check; this stops after the first solve attempt).

    cd <worktree> && R2_CACHE=<dir> uv run python -u <this file> <spec|loop|closed> [x|y|z] [rigid|pinned]
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("h03", os.path.join(os.path.dirname(__file__), "03_holds_router.py"))
h03 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h03)


def main():
    which = sys.argv[1]
    axis = sys.argv[2] if len(sys.argv) > 2 else "x"
    bound = sys.argv[3] if len(sys.argv) > 3 else "rigid"
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr

    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
    print(f"build {secs:.1f}s", flush=True)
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
        (a, decl), = h03.decls(r, which, axis)
        t = time.perf_counter()
        path = st._units_on(node, decl.path)
        g = graph(node)
        info, why = st._path_info(node, path, g, profile)
        assert not why, why
        links = st._path_links(g, path)
        cases = st._cases(node, decl, [], g, path, _MASS.get(), profile, [])
        held = st._supports(node, decl, g, path) if any(not c.balance for c in cases) else []
        from aicad.kernel.loads import _structural, held_at, is_joint

        spare = [h for p in path for nb in g.neighbours(p) if nb not in path and _structural(g, nb)
                 and not is_joint(g, nb, path) for h in held_at(g, p, nb, f"{nb} (off the path)")
                 if all(h.point.tolist() != x.point.tolist() for x in held)]
        print(f"setup {time.perf_counter() - t:.1f}s", flush=True)
        t = time.perf_counter()
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, spare)
        print(f"model {time.perf_counter() - t:.1f}s", flush=True)
        f = model.frame
        tied = model.tied(bound)
        n = len(f.nodes)
        one = sum(1 for x in tied.ties if x.one_way)
        arms = sum(1 for x in tied.ties if x.arm)
        print(f"frame: {n} nodes ({6 * n} dofs), {len(f.beams)} beams, {len(tied.ties)} ties ({arms} arms, {one} "
              f"one-way); {len(model.members)} members, {len(model.joints)} joints, {len(model.bonds)} bonds, "
              f"{len(model.supports)} supports, {len(model.spares)} spares", flush=True)
        for name, m in model.members.items():
            print(f"  {name:20s} slices {m.slices:3d} beams {len(m.beams):3d} nodes {len(m.nodes):3d}", flush=True)
        case = cases[0]
        loads = {}
        for k, cs in model.load_nodes.items():
            mine = [c for c in cs if c in case.carried]
            if mine:
                loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
        grounds = {gr: range(6) for _, _, gr in model.supports}
        fixed = ({model.anchor: range(6), **grounds} if case.balance else grounds)
        tied = model.tied(bound, supports=not case.balance)
        # the solve's first steps, timed one by one
        t = time.perf_counter()
        K = np.zeros((6 * n, 6 * n))
        for b in tied.beams:
            L, R = fr._axes(tied.nodes[b.i], tied.nodes[b.j], b.y)
            kl = fr.beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
            T = np.kron(np.eye(4), R)
            idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
            K[np.ix_(idx, idx)] += T.T @ kl @ T
        print(f"assemble K ({6 * n}²): {time.perf_counter() - t:.2f}s", flush=True)
        base = []
        oneway = []
        for x in tied.ties:
            for row, d in fr._rows(tied, x, n):
                (oneway if x.one_way else base).append(row)
        for node_, dofs in fixed.items():
            for d in dofs:
                row = np.zeros(6 * n)
                row[6 * node_ + d] = 1.0
                base.append(row)
        Cb = np.array(base)
        t = time.perf_counter()
        Z0 = fr._null(Cb, 6 * n)
        print(f"null space: Cb {Cb.shape}, SVD full_matrices -> Z0 {Z0.shape}: {time.perf_counter() - t:.2f}s",
              flush=True)
        t = time.perf_counter()
        rows = np.array(oneway)
        Z = Z0 @ fr._null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max())) if len(oneway) else Z0
        print(f"one-way rows ({len(oneway)}) on Z0: Z {Z.shape}: {time.perf_counter() - t:.2f}s", flush=True)
        F = np.zeros(6 * n)
        for k, v in loads.items():
            F[6 * k:6 * k + 6] += v
        t = time.perf_counter()
        Kr = Z.T @ K @ Z
        print(f"Kr = ZᵀKZ {Kr.shape}: {time.perf_counter() - t:.2f}s", flush=True)
        t = time.perf_counter()
        d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
        w, V = np.linalg.eigh(Kr / d[:, None] / d[None, :])
        print(f"eigh {Kr.shape}: {time.perf_counter() - t:.2f}s; free motions (w < 1e-12 top): "
              f"{int((w <= 1e-12 * w[-1]).sum())}; λmin/λmax of the live ones "
              f"{w[w > 1e-12 * w[-1]][0] / w[-1]:.1e}", flush=True)
        import scipy.linalg as sl

        t = time.perf_counter()
        try:
            sl.cho_factor(Kr / d[:, None] / d[None, :])
            print(f"cholesky {Kr.shape}: {time.perf_counter() - t:.2f}s", flush=True)
        except np.linalg.LinAlgError:
            print(f"cholesky {Kr.shape}: not positive definite (a free motion) after {time.perf_counter() - t:.2f}s",
                  flush=True)
        t = time.perf_counter()
        try:
            fr.solve(tied, fixed, loads)
            print(f"source solve, no spares: {time.perf_counter() - t:.1f}s", flush=True)
        except fr.Unsolved as un:
            part = st._free_part(model, un.mode)
            print(f"source solve, no spares: Unsolved after {time.perf_counter() - t:.1f}s: the free part {part}: "
                  f"{st._free_motion(model, tied, un.mode, bound)}", flush=True)


if __name__ == "__main__":
    main()
