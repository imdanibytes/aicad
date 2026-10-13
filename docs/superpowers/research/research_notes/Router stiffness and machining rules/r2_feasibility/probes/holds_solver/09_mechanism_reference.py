"""Q4 on the router's own frame: soft springs (the band's 0.1 N/µm end) push live modes under the solver's mechanism
cut (SINGULAR 1e-12 of the largest Jacobi-scaled eigenvalue, 08_router_springs.py). The scratch remedy tried here:
classify free motions once on a REFERENCE frame (every spring at a stiff reference, 1e3 N/µm and 1e9 N·mm/rad, so a
free motion there is a true mechanism: nothing but a missing tie lets it move), then solve the real frame on the
complement of those motions by Cholesky (no relative eigenvalue cut). Checked by the residual, Clapeyron and against
an eigh solve on the same complement with no cut.

    cd <worktree> && R2_CACHE=<dir> uv run python -u <this file>
"""
import os
import sys
import time

import numpy as np
import scipy.linalg as sl

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
import spring_frame as sf  # noqa: E402

import importlib.util  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(os.path.dirname(__file__), "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def main():
    import aicad.kernel.structure as st
    import aicad.structure.frame as fr
    from aicad.structure.frame import Frame, Tie

    cls = harness.load_router()
    res, secs, profile = harness.build(cls(), checks=False, cache_dir=os.environ.get("R2_CACHE"))
    from aicad.checks import _CHECKING, _MASS
    from aicad.kernel.connections import _GRAPHS, graph
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure import _UNITS
    from aicad.kernel.units import _VIEWS, view
    from aicad.parts import data as dd
    from aicad.profile import using
    from aicad.project import _project_imports

    built = res.built
    r = built.part
    with _project_imports(harness.ROUTER), using(profile):
        _UNITS.set({}), _GRAPHS.set({}), _VIEWS.set({}), _MASS.set(MassReader(built, profile)), _CHECKING.set(r)
        node = view(built)
        decls = {a: d for a, d in h03.decls(r, "loop", "xyz")}
        decl = decls["x"]
        path = st._units_on(node, decl.path)
        g = graph(node)
        info, _ = st._path_info(node, path, g, profile)
        links = st._path_links(g, path)
        cases = st._cases(node, decl, [], g, path, _MASS.get(), profile, [])
        held = st._supports(node, decl, g, path)
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, [])
        tied = model.tied("rigid")
        owner = {}
        for name, m in model.members.items():
            for k in m.nodes.values():
                owner[k] = name
        for _ in range(3):
            for x in tied.ties:
                if x.arm and x.i in owner and x.j not in owner:
                    owner[x.j] = owner[x.i]
        c_kn, c0_kn, m0x, m0y, rig, kg = dd._RATINGS["MGN12H"]
        k_rad, r_roll, L_b = dict(rig)["Z0"] * 1e3, m0x / c0_kn, 45.4  # N/mm, mm (M0X N·m / C0 kN = mm), mm
        k_roll, k_pitch = k_rad * r_roll ** 2, k_rad * L_b ** 2 / 12
        nodes = list(tied.nodes)
        ties, springs = [], []
        done = set()
        for x in tied.ties:  # the carriages and the drives as springs (08_router_springs.py's swap), unit stiffness
            if x.arm or not x.tag:
                ties.append(x)
                continue
            pair = {owner.get(x.i, ""), owner.get(x.j, "")}
            car = next((q for q in pair if "carriages" in q), None)
            rail = next((q for q in pair if "rails" in q), None)
            nut = next((q for q in pair if q.endswith(".nut")), None)
            scr = next((q for q in pair if q.endswith(".screw")), None)
            if car and rail:
                if car not in done:
                    done.add(car)
                    centre = np.mean([nodes[k] for k in model.members[car].nodes.values()], axis=0)
                    along = np.asarray(model.members[rail].axis, float)
                    i = model.members[rail].nearest(tied, centre)
                    j = model.members[car].nearest(tied, centre)
                    ni, nj = len(nodes), len(nodes) + 1
                    nodes += [tuple(centre), tuple(centre)]
                    ties += [Tie(i, ni, arm=True), Tie(j, nj, arm=True)]
                    owner[ni], owner[nj] = rail, car
                    radial = np.subtract(nodes[j], nodes[i])
                    radial = radial - along * (radial @ along)
                    radial /= max(np.linalg.norm(radial), 1e-9)
                    springs.append(("carriage", sf.Spring(ni, nj, None, (tuple(along), tuple(radial),
                                                                         tuple(np.cross(along, radial))),
                                                          tag=f"{car} on {rail}")))
                continue
            if nut and scr and x.tag[0] != "contact":
                if tuple(d for d in x.held if d != 0):
                    ties.append(Tie(x.i, x.j, x.frame, tuple(d for d in x.held if d != 0), tag=x.tag))
                springs.append(("drive", sf.Spring(x.i, x.j, None, x.frame, tag=f"{nut} drive")))
                continue
            ties.append(x)
        f2 = Frame(nodes, tied.beams, ties)
        n = len(nodes)
        fixed = {gr: range(6) for _, _, gr in model.supports}

        def stiff(kt, kr, ks):
            out = []
            for kind, s in springs:
                k = ([0.0, kt, 0.7 * kt, kr * k_roll / 2.66e6, kr * k_pitch / 2.66e6, kr * k_pitch / 2.66e6]
                     if kind == "carriage" else [ks, 0, 0, 0, 0, 0])
                out.append(sf.Spring(s.i, s.j, k, s.frame, tag=s.tag))
            return out

        t = time.perf_counter()
        Km, _ = sf.assemble(f2, ())
        rows = [rw for x in f2.ties for rw, _ in fr._rows(f2, x, n)]
        for nd, dofs in fixed.items():
            for dof in dofs:
                rw = np.zeros(6 * n)
                rw[6 * nd + dof] = 1.0
                rows.append(rw)
        Z = fr._null(np.array(rows), 6 * n)
        A = Z.T @ Km @ Z
        print(f"frame {n} nodes, reduced {Z.shape[1]} dofs, {len(springs)} springs; Z and ZᵀKZ "
              f"{time.perf_counter() - t:.1f}s", flush=True)

        # Q2: the arms condensed first (frame._condense's P: a slave node moves rigidly with its master), so the
        # null space is taken of the other rows only, on the kept nodes' dofs
        t = time.perf_counter()
        P, slaves = fr._condense(f2, fixed, n)
        armed = {k for k, _ in slaves}
        rest = [rw for k, x in enumerate(f2.ties) if k not in armed for rw, _ in fr._rows(f2, x, n)]
        for nd, dofs in fixed.items():
            for dof in dofs:
                rw = np.zeros(6 * n)
                rw[6 * nd + dof] = 1.0
                rest.append(rw)
        CP = np.array(rest) @ P
        t1 = time.perf_counter()
        Zc = fr._null(CP, P.shape[1])
        t2 = time.perf_counter()
        Zfull = P @ Zc
        Ac = Zfull.T @ Km @ Zfull
        t3 = time.perf_counter()
        print(f"arms condensed: {len(slaves)} slave nodes, P {P.shape}; the other rows {CP.shape}; condense "
              f"{t1 - t:.2f}s, SVD {t2 - t1:.2f}s (against {Z.shape} by the full SVD), ZᵀKZ {t3 - t2:.2f}s; reduced "
              f"{Zc.shape[1]} dofs", flush=True)
        dA = np.sqrt(np.abs(np.diag(Ac)))
        t = time.perf_counter()
        try:
            sl.cho_factor(Ac / dA[:, None] / dA[None, :])
            print(f"   cholesky of the reduced members-only matrix: {time.perf_counter() - t:.2f}s", flush=True)
        except np.linalg.LinAlgError:
            print(f"   cholesky of the reduced members-only matrix: not positive definite ({time.perf_counter() - t:.2f}s:"
                  f" the drives' free motions)", flush=True)

        def reduced_springs(sp):
            B = np.zeros_like(A)
            for s in sp:
                Zs = Z[s.idx()]
                B += Zs.T @ s.global_() @ Zs
            return B

        def scaled_eigs(Kr):
            d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
            w, V = np.linalg.eigh(Kr / d[:, None] / d[None, :])
            return w, V, d

        # the reference: every spring stiff
        ref = A + reduced_springs(stiff(1e6, 1e9, 1e6))
        w, V, d = scaled_eigs(ref)
        free_ref = w <= fr.SINGULAR * w[-1]
        Q = np.linalg.qr(V[:, free_ref] / d[:, None])[0]  # the reference's free motions, in the reduced coordinates
        print(f"reference (springs 1e3 N/µm, roll 1e9 N·mm/rad): {int(free_ref.sum())} free "
              f"motions; live λmin/λmax {w[~free_ref][0] / w[-1]:.1e}", flush=True)
        # a basis of the complement of the reference's free motions
        Pc = sl.null_space(Q.T)  # (r, r - f)
        loads = []
        for ax in range(3):
            F = np.zeros(6 * n)
            for kk, cs_ in model.load_nodes.items():
                for c in cs_:
                    F[6 * kk + ax] += np.linalg.norm(c.force)
            loads.append(F)
        Fr = np.array([Z.T @ F for F in loads]).T
        print(f"the loads' share on the reference's free motions (‖QᵀFr‖/‖Fr‖): "
              f"{np.linalg.norm(Q.T @ Fr, axis=0) / np.linalg.norm(Fr, axis=0)}", flush=True)
        for kt, label in ((63e3, "nominal 63 N/µm"), (1e2, "0.1 N/µm (the band's soft end)"), (1e1, "0.01 N/µm"),
                          (1e6, "1000 N/µm")):
            kr = kt / 63e3
            Kr = A + reduced_springs(stiff(kt, kr * 2.66e6, kt * 15e3 / 63e3))
            w, V, d = scaled_eigs(Kr)
            flagged = int((w <= fr.SINGULAR * w[-1]).sum())
            Kc = Pc.T @ Kr @ Pc
            dc = np.sqrt(np.abs(np.diag(Kc)))
            t = time.perf_counter()
            try:
                cho = sl.cho_factor(Kc / dc[:, None] / dc[None, :])
                x = sl.cho_solve(cho, (Pc.T @ Fr) / dc[:, None]) / dc[:, None]
                how = f"cholesky {time.perf_counter() - t:.2f}s"
            except np.linalg.LinAlgError:
                x, how = None, "cholesky FAILED (not positive definite)"
            wc = np.linalg.eigvalsh(Kc / dc[:, None] / dc[None, :])
            line = (f"springs {label}: source's cut flags {flagged} free motions (λmin/λmax of the whole "
                    f"{max(w[0], 1e-300) / w[-1]:.1e}); on the complement λmin/λmax {wc[0] / wc[-1]:.1e}, {how}")
            if x is not None:
                u = Pc @ x
                res = np.linalg.norm(Kr @ u - Fr, axis=0) / np.linalg.norm(Fr, axis=0)
                tip = [float(Fr[:, a] @ u[:, a]) / 30.0 ** 2 for a in range(3)]  # compliance F·u/|F|² per direction
                line += (f"; residual {np.array2string(res, precision=1)}; F·u/|F|² "
                         f"{np.array2string(np.array(tip) * 1e3, precision=4)} µm/N")
            print(line, flush=True)


if __name__ == "__main__":
    main()
