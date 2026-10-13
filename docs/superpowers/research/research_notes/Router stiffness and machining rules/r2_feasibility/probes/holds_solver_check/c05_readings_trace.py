"""Checker for holds_solver.md claim 5 (the noisy mechanism message). `kernel.structure._readings` already holds every
spare's ground node: `grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}` and
`fixed = grounds`. So the "unheld spare ground nodes" of 08c's default run are not what holds itself solves. This
traces holds' own rigid reading on the `loop` path (03_holds_router.py's tip side), one solve attempt at a time:
the free part, the message `_free_motion` makes, the mode's spread over the members, and the spares `_readings`
adds before the next attempt. It then repeats the first attempt (same frame, same fixed) to see whether the reported
mode is repeatable, and runs the first attempt with the spares' ground nodes left unheld (08c's default) for contrast.

    cd <worktree> && VECLIB_MAXIMUM_THREADS=4 uv run python -u <this file> [x|y|z] [rigid|pinned] [--repeat N]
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


def summary(model, mode, top=6):
    rows = []
    for name, m in model.members.items():
        ks = list(m.nodes.values())
        amp = np.linalg.norm(np.array([mode[k][:3] for k in ks]), axis=1)
        rows.append((float(amp.max()), name, np.round(np.mean([mode[k][:3] for k in ks], axis=0), 3),
                     np.round(np.mean([mode[k][3:] for k in ks], axis=0), 5)))
    rows.sort(key=lambda r: -r[0])
    out = [f"    {n:18s} max|u| {a:.3g} mean u {u} mean θ {t}" for a, n, u, t in rows[:top]]
    amps = np.array([r[0] for r in rows])
    out.append(f"    members with max|u| > 0.9: {int((amps > 0.9).sum())}; spread of max|u| {amps.min():.3g}..{amps.max():.3g};"
               f" largest rotation component {np.abs(mode[:, 3:]).max():.3g}, translation {np.abs(mode[:, :3]).max():.3g}")
    return "\n".join(out)


def main():
    axis = sys.argv[1] if len(sys.argv) > 1 else "x"
    bound = sys.argv[2] if len(sys.argv) > 2 else "rigid"
    repeat = int(sys.argv[sys.argv.index("--repeat") + 1]) if "--repeat" in sys.argv else 1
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
        t = time.perf_counter()
        model, p = st._path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held,
                                  profile, spare)
        print(f"model {time.perf_counter() - t:.1f}s: {len(model.frame.nodes)} nodes, {len(model.spares)} spares")
        case = cases[0]
        loads = {}
        for k, cs in model.load_nodes.items():
            mine = [c for c in cs if c in case.carried]
            if mine:
                loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
        # exactly _readings' set-up (case.balance is False here: the loop stands on its feet)
        grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}
        print(f"case balance {case.balance}; fixed = supports + spares' grounds: {len(grounds)} nodes "
              f"({len(model.supports)} supports, {len(model.spares)} spares)")
        frame = model.tied(bound)
        extra = []
        attempt = 0
        while True:
            attempt += 1
            t = time.perf_counter()
            try:
                sol = fr.solve(frame, grounds, loads)
                print(f"attempt {attempt}: solved in {time.perf_counter() - t:.1f}s; released {len(sol.released)}; "
                      f"converged {sol.converged}; held_by {[sp[0].what for sp in extra]}")
                print(f"  load nodes' |u|: {[float(np.linalg.norm(sol.u[k][:3])) for k in loads]}")
                break
            except fr.Unsolved as un:
                part = st._free_part(model, un.mode)
                print(f"attempt {attempt}: Unsolved after {time.perf_counter() - t:.1f}s; _free_part {part}; "
                      f"message: {st._free_motion(model, frame, un.mode, bound)}")
                print(summary(model, un.mode))
                more = [sp for sp in model.spares if sp[0].holder == part and sp not in extra]
                print(f"  spares on {part}: {[f'{sp[0].what} on {sp[0].holder}' for sp in more]}")
                if not more:
                    print("  -> holds reports this message (no spare to add)")
                    break
                extra += more
                frame = model.tied(bound, extra=tuple(extra))
        # the first attempt again (repeatability), same frame and fixed as attempt 1
        frame1 = model.tied(bound)
        for k in range(repeat):
            t = time.perf_counter()
            try:
                fr.solve(frame1, grounds, loads)
                print(f"repeat {k + 1} of attempt 1: solved")
            except fr.Unsolved as un:
                print(f"repeat {k + 1} of attempt 1 ({time.perf_counter() - t:.1f}s): _free_part "
                      f"{st._free_part(model, un.mode)}; message: {st._free_motion(model, frame1, un.mode, bound)}")
        # 08c's default: the spares' ground nodes not held (not what _readings does)
        only = {gr: range(6) for _, _, gr in model.supports}
        t = time.perf_counter()
        try:
            fr.solve(frame1, only, loads)
            print("spares' grounds unheld: solved")
        except fr.Unsolved as un:
            print(f"spares' grounds unheld ({time.perf_counter() - t:.1f}s): _free_part {st._free_part(model, un.mode)};"
                  f" message: {st._free_motion(model, frame1, un.mode, bound)}")
            print(summary(model, un.mode))


if __name__ == "__main__":
    main()
