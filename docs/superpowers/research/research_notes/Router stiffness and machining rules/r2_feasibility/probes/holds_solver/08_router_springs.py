"""Q1/Q3/Q4 on the router's own frame (the `loop` path of 03_holds_router.py, X load, rigid bound, every one-way tie
engaged): what joins each pair of parts in today's model (bond kinds and the dofs each tie holds), what the free
motions are (each attributed to the part that moves most in it), how the live spectrum is spread, and then the same
frame with R2's springs swapped in by hand (scratch, spring_frame.Spring):
  - each carriage on its rail: the carriage–rail ties (one-way contacts, ...) replaced by one 6x6 spring at the
    carriage's centre between the carriage's member node and the rail's (radial 63 N/µm, lateral 0.7x, along the
    rail 0; roll k·r², r = M0X/C0; pitch and yaw k·L²/12, L the block's 45.4mm: R2 §1's forms);
  - each ball-screw pair: the nut–screw ties replaced by a spring along the screw (the 1/K = 1/Kn + 1/Ks... series
    lumped: 15 N/µm, R2 §1's ≈15–17 N/µm), its across dofs kept as ties;
then the spectrum and free motions again, and a few solves with the springs scaled 1e-1..1e3 N/µm.

    cd <worktree> && R2_CACHE=<dir> uv run python -u <this file> [x|y|z]
"""
import os
import sys
import time
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
import spring_frame as sf  # noqa: E402

import importlib.util  # noqa: E402

_s = importlib.util.spec_from_file_location("h03", os.path.join(os.path.dirname(__file__), "03_holds_router.py"))
h03 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(h03)


def spectrum(frame, fixed, springs, label, members, owner):
    """The Jacobi-scaled reduced matrix's spectrum: free motions (under SINGULAR), each by the part moving most."""
    import aicad.structure.frame as fr

    t = time.perf_counter()
    n = len(frame.nodes)
    K, _ = sf.assemble(frame, springs)
    rows = [r for x in frame.ties for r, _ in fr._rows(frame, x, n)]
    for node, dofs in fixed.items():
        for d in dofs:
            r = np.zeros(6 * n)
            r[6 * node + d] = 1.0
            rows.append(r)
    Z = fr._null(np.array(rows), 6 * n)
    Kr = Z.T @ K @ Z
    d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
    w, V = np.linalg.eigh(Kr / d[:, None] / d[None, :])
    free = w <= fr.SINGULAR * w[-1]
    live = w[~free]
    who = Counter()
    for k in np.where(free)[0]:
        m = (Z @ (V[:, k] / d)).reshape(n, 6)
        amp = np.linalg.norm(m[:, :3], axis=1) + 1e-3 * np.linalg.norm(m[:, 3:], axis=1)
        who[owner.get(int(np.argmax(amp)), "?")] += 1
    low = []
    for k in np.where(~free)[0][:5]:
        m = (Z @ (V[:, k] / d)).reshape(n, 6)
        amp = np.linalg.norm(m[:, :3], axis=1)
        low.append(f"{w[k] / w[-1]:.1e} ({owner.get(int(np.argmax(amp)), '?')})")
    print(f"[{label}] reduced {Kr.shape[0]} dofs; free motions {int(free.sum())}: "
          f"{', '.join(f'{p} {c}' for p, c in who.most_common())}; live λmin/λmax {live[0] / live[-1]:.1e}; "
          f"lowest live: {'; '.join(low)}  ({time.perf_counter() - t:.1f}s)", flush=True)
    return Z, Kr, d, w


def main():
    axis = sys.argv[1] if len(sys.argv) > 1 else "x"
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
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, [])
        tied = model.tied("rigid")
        n = len(tied.nodes)
        owner = {}
        for name, m in model.members.items():
            for k in m.nodes.values():
                owner[k] = name
        for x in tied.ties:  # an arm's slave node is its master's part
            if x.arm and x.i in owner and x.j not in owner:
                owner[x.j] = owner[x.i]
        for x in tied.ties:
            if x.arm and x.j in owner and x.i not in owner:
                owner[x.i] = owner[x.j]
        # --- the bonds per pair
        print("\n-- what joins each pair (today's model) --")
        pairs = defaultdict(list)
        for x in tied.ties:
            if x.arm or not x.tag:
                continue
            what = x.tag[1]
            a_, b_ = owner.get(x.i, "ground"), owner.get(x.j, "ground")
            pairs[tuple(sorted((a_, b_)))].append(f"{x.tag[0]}{'(one-way)' if x.one_way else ''} held {tuple(x.held)}")
        for k in sorted(pairs):
            c = Counter(pairs[k])
            print(f"  {k[0]:18s} – {k[1]:18s} " + "; ".join(f"{v} x{n_}" for v, n_ in c.items()))
        print("\n-- carried loads --")
        for case in cases:
            for c in case.carried:
                print(f"  {case.name}: to {c.holder} at {np.round(c.point, 1)} F {np.round(c.force, 2)} M "
                      f"{np.round(c.moment, 1)} via {' > '.join(c.via)}")
        grounds = {gr: range(6) for _, _, gr in model.supports}
        fixed = dict(grounds)
        spectrum(tied, fixed, [], "today: rigid bound, contacts engaged", model.members, owner)
        # --- R2's springs by hand
        from aicad.parts import data as dd

        c_kn, c0_kn, m0x, m0y, rig, kg = dd._RATINGS["MGN12H"]  # HIWIN tables 3.76/3.77 (R1's catalog)
        k_rad = dict(rig)["Z0"] * 1e3  # N/mm
        r_roll = m0x / (c0_kn * 1e3) * 1e3  # mm: M0X/C0
        print(f"\nMGN12H: C0 {c0_kn}kN, M0X {m0x}N·m -> r {r_roll:.2f}mm; radial Z0 {k_rad / 1e3:g} N/µm")
        L_b = 45.4
        k_roll, k_pitch = k_rad * r_roll ** 2, k_rad * L_b ** 2 / 12

        def respring(scale=1.0, ks=15e3, rot_scale=None):
            rot_scale = scale if rot_scale is None else rot_scale
            ties, springs = [], []
            done = set()
            for x in tied.ties:
                if x.arm or not x.tag:
                    ties.append(x)
                    continue
                a_, b_ = owner.get(x.i, ""), owner.get(x.j, "")
                pair = {a_, b_}
                car = next((q for q in pair if "carriages" in q), None)
                rail = next((q for q in pair if "rails" in q), None)
                nut = next((q for q in pair if q.endswith(".nut")), None)
                scr = next((q for q in pair if q.endswith(".screw")), None)
                if car and rail:
                    if car not in done:
                        done.add(car)
                        m = model.members[car]
                        centre = np.mean([tied.nodes[k] for k in m.nodes.values()], axis=0)
                        along = np.asarray(model.members[rail].axis, float)
                        i, j = model.members[rail].nearest(tied, centre), model.members[car].nearest(tied, centre)
                        ni, nj = tied.nodes.__len__(), tied.nodes.__len__() + 1
                        tied.nodes.extend([tuple(centre), tuple(centre)])
                        ties.extend([Tie(i, ni, arm=True), Tie(j, nj, arm=True)])
                        # rows: along the rail, radial (the plate's normal: from the rail's member to the carriage),
                        # lateral
                        radial = np.subtract(tied.nodes[j], tied.nodes[i])
                        radial = radial - along * (radial @ along)
                        radial = radial / max(np.linalg.norm(radial), 1e-9)
                        lat = np.cross(along, radial)
                        rows = (tuple(along), tuple(radial), tuple(lat))
                        k = [0.0, scale * k_rad, scale * 0.7 * k_rad, rot_scale * k_roll, rot_scale * k_pitch,
                             rot_scale * k_pitch]
                        springs.append(sf.Spring(ni, nj, k, rows, tag=f"{car} on {rail}"))
                    continue
                if nut and scr and x.tag[0] != "contact":
                    rows = np.asarray(x.frame, float)
                    held = tuple(d for d in x.held if d != 0)
                    if held:
                        ties.append(Tie(x.i, x.j, x.frame, held, tag=x.tag))
                    springs.append(sf.Spring(x.i, x.j, [ks * scale, 0, 0, 0, 0, 0], x.frame, tag=f"{nut} drive"))
                    continue
                ties.append(x)
            return Frame(tied.nodes, tied.beams, ties), springs

        base_nodes = len(tied.nodes)
        f2, springs = respring()
        print(f"\nsprings swapped in: {len(springs)} ({', '.join(s.tag for s in springs)}); roll {k_roll:.3g}, pitch "
              f"{k_pitch:.3g} N·mm/rad")
        for x in f2.ties:  # arms added: owners
            if x.arm and x.i in owner and x.j not in owner:
                owner[x.j] = owner[x.i]
        Z, Kr, d, w = spectrum(f2, fixed, springs, "springs nominal (63 N/µm carriages, 15 N/µm drives)",
                               model.members, owner)
        for scale in (1e-1 / 63, 1e3 / 63):
            del tied.nodes[base_nodes:]
            f3, sp3 = respring(scale, ks=15e3 * scale * 63 / 63)
            spectrum(f3, fixed, sp3, f"springs x{scale:.2g} (carriage radial {63 * scale:.3g} N/µm)", model.members,
                     owner)
        # a solve with the springs, the load as holds carried it
        del tied.nodes[base_nodes:]
        f2, springs = respring()
        loads = {}
        for k, cs_ in model.load_nodes.items():
            loads[k] = np.r_[sum(c.force for c in cs_), sum(c.moment for c in cs_)]
        t = time.perf_counter()
        try:
            sol = sf.solve_s(f2, fixed, loads, springs, passes=3)
            print(f"solve with springs: {time.perf_counter() - t:.1f}s; converged {sol.converged}; released "
                  f"{len(sol.released)}; u at loads " + "; ".join(f"{np.round(sol.u[k][:3] * 1000, 3)}µm"
                                                                   for k in loads), flush=True)
        except fr.Unsolved as un:
            mode = un.mode
            amp = np.linalg.norm(mode[:, :3], axis=1)
            print(f"solve with springs: Unsolved after {time.perf_counter() - t:.1f}s; the part moving most: "
                  f"{owner.get(int(np.argmax(amp)), '?')}", flush=True)


if __name__ == "__main__":
    main()
