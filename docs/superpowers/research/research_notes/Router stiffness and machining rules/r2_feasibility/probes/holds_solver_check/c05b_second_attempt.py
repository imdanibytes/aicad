"""Checker, claim 5 follow-up: holds' rigid reading on the `loop` path (X load) fails on its SECOND solve attempt,
after `_readings` grounded x.z.cap_b at its spare (x.z.spindle), with the message "x.rails[0] is free to turn about
z" (c05_readings_trace.py). This repeats that attempt's first `_equilibrium` by hand: the scaled spectrum, which
modes fall under SINGULAR, how much the loads drive each (|g| against the largest |g|, the 1e-6 test), and what each
free mode moves (members' translations, and rotations at member nodes). It also prints each member's beam lengths
(the slicing the short-beam finding is about), and whether the load nodes sit on the grounded spare's node.

    cd <worktree> && VECLIB_MAXIMUM_THREADS=4 uv run python -u <this file>
"""
import importlib.util
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(__file__)
PROBES = os.path.join(HERE, "..", "holds_solver")
sys.path.insert(0, PROBES)
import harness  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(PROBES, "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def main():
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
        (a, decl), = h03.decls(r, "loop", "x")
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
        # beam lengths per member
        print("beam lengths (mm) per member: count, min, median, max")
        for name, m in model.members.items():
            Ls = [float(np.linalg.norm(np.subtract(model.frame.nodes[mb.beam.j], model.frame.nodes[mb.beam.i])))
                  for mb in m.beams]
            print(f"  {name:18s} L {m.length:6.1f} chains {len(m.chains):2d} beams {len(Ls):3d} "
                  f"{min(Ls):6.2f} {float(np.median(Ls)):6.2f} {max(Ls):6.2f}")
        case = cases[0]
        loads = {}
        for k, cs in model.load_nodes.items():
            loads[k] = np.r_[sum(c.force for c in cs), sum(c.moment for c in cs)]
        for k, cs in model.load_nodes.items():
            print(f"load node {k} on {cs[0].holder} at {np.round(model.frame.nodes[k], 2)}")
        for h, on, gr in model.spares:
            if h.holder.startswith("x.z.cap") or h.holder == "x.z.plate":
                print(f"spare {h.what} on {h.holder} at {np.round(h.point, 2)}: path node {on}, ground {gr}; "
                      f"dofs rigid {h.dofs}")
        extra = tuple(sp for sp in model.spares if sp[0].holder == "x.z.cap_b")
        frame = model.tied("rigid", extra=extra)
        fixed = {gr: range(6) for _, _, gr in (*model.supports, *model.spares)}
        n = len(frame.nodes)
        t = time.perf_counter()
        K = np.zeros((6 * n, 6 * n))
        for b in frame.beams:
            L, R = fr._axes(frame.nodes[b.i], frame.nodes[b.j], b.y)
            kl = fr.beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
            T = np.kron(np.eye(4), R)
            idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
            K[np.ix_(idx, idx)] += T.T @ kl @ T
        F = np.zeros(6 * n)
        for k, f in loads.items():
            F[6 * k:6 * k + 6] += f
        base, one = [], []
        for x in frame.ties:
            for row, d in fr._rows(frame, x, n):
                (one if x.one_way else base).append(row)
        for nd, dofs in fixed.items():
            for d in dofs:
                row = np.zeros(6 * n)
                row[6 * nd + d] = 1.0
                base.append(row)
        Z0 = fr._null(np.array(base), 6 * n)
        rows = np.array(one)
        Z = Z0 @ fr._null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max()))
        Kr = Z.T @ K @ Z
        Fr = Z.T @ F
        dd = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
        w, V = np.linalg.eigh(Kr / dd[:, None] / dd[None, :])
        top = w[-1]
        live = w > fr.SINGULAR * top
        gg = V.T @ (Fr / dd)
        print(f"\nattempt 2 frame (x.z.cap_b grounded at its spindle spare): Z {Z.shape}, {time.perf_counter() - t:.1f}s")
        print(f"  free (w <= 1e-12 top): {int((~live).sum())}; lowest live λ/λmax {w[live][0] / top:.3g}; "
              f"next ones {np.round(w[live][:4] / top, 14)}")
        gmax = np.abs(gg).max()
        print(f"  |g| max {gmax:.3g}; the 1e-6 test needs |g[free]| <= {1e-6 * gmax:.3g}")
        owner = {}
        for name, m in model.members.items():
            for k in m.nodes.values():
                owner[k] = name
        for k in np.where(~live)[0]:
            mode = (Z @ (V[:, k] / dd)).reshape(n, 6)
            mode /= np.abs(mode).max()
            mem_t = max(float(np.linalg.norm(mode[q, :3])) for q in owner)
            rot = {}
            for q, o in owner.items():
                rot[o] = max(rot.get(o, 0.0), float(np.linalg.norm(mode[q, 3:])))
            big = sorted(rot.items(), key=lambda kv: -kv[1])[:3]
            print(f"  free mode {k}: w/top {w[k] / top:.2e}; |g|/|g|max {abs(gg[k]) / gmax:.2e}; largest member-node "
                  f"translation {mem_t:.2e}; largest rotations at member nodes {[(o, round(v, 4)) for o, v in big]}")
        # what the loads' projection on the free modes looks like (what Unsolved.mode is)
        Q, _ = np.linalg.qr(V[:, ~live] / dd[:, None])
        motion = (Z @ (Q @ (Q.T @ Fr))).reshape(n, 6)
        print(f"  Unsolved.mode before scaling: max |entry| {np.abs(motion).max():.3g} (Fr's size {np.abs(Fr).max():.3g})")
        # the solve with the free modes left out (what the reading would give if they were not called driven)
        x = (V[:, live] @ (gg[live] / w[live])) / dd
        Q2, _ = np.linalg.qr(V[:, ~live] / dd[:, None])
        x = x - Q2 @ (Q2.T @ x)
        u = (Z @ x).reshape(n, 6)
        print("  with the free modes left out (every contact engaged, no active set): load nodes' |u| (mm) "
              + ", ".join(f"{k}: {np.linalg.norm(u[k, :3]):.3g}" for k in loads))
        res_ = np.linalg.norm(Kr @ x - Fr) / np.linalg.norm(Fr)
        print(f"  relative residual of that solve {res_:.2e}")
        # which members are locked outright by the constraints (every node's six dofs out of Z's range): the
        # grounded spare's reach through rigid ties alone
        reach = np.linalg.norm(Z.reshape(n, 6, -1), axis=2)  # (n, 6): how far each dof can move in the allowed space
        locked = []
        for name, m in model.members.items():
            ks = list(m.nodes.values())
            top_ = float(reach[ks].max())
            if top_ < 1e-9:
                locked.append(name)
        print(f"  members whose every node is locked (no allowed motion, |Z rows| < 1e-9): {locked}")
        for k in loads:
            print(f"  load node {k}: allowed-motion size per dof {np.round(reach[k], 12)}")


if __name__ == "__main__":
    main()
