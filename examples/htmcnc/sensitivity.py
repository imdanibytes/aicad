"""HTMCNC's sensitivity and alternatives, beside its frozen first result (ASSUMPTIONS.md §8, §9 and "Found after the
first result:"), printed as Markdown tables. Its output is committed as SENSITIVITY.md with the commit it ran on:

    uv run python examples/htmcnc/sensitivity.py > examples/htmcnc/SENSITIVITY.md

It builds the frozen model once with tip_ok only, then each §9 variant once (the Z lever arm and the blocks' pitch);
the router mount's share is read from tip_ok's own terms, and the two alternatives (not the frozen model) on the
frozen loop's gantry beams. It takes about 12 minutes. tests/examples/test_htmcnc.py asserts on the frozen model only and
imports this module's helpers (`captured`, `band`, `at`, `corner_share`); it never runs the variants.

The load-point pushes are read by reciprocity (Maxwell-Betti): in a linear loop the tip's deflection along d under a
force F·d at P equals P's deflection along d under F·d at the tip. So each is read from the tip_ok case along its
own axis, on the loop tip_ok built, at the frame node nearest P on the part pushed, scaled to 70N."""
import contextlib
import dataclasses
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "*.md")

# ASSUMPTIONS §8: the author's readings, mm (the dial at the pin's end, along the push)
TIP = {"x": (50.0, 0.10), "y": (50.0, 0.10), "z": (70.0, 0.17)}
X_TIP_70 = 0.14
# the load-point series, every push 70N: (axis, what, the part pushed, P, its direction, the reading)
POINTS = [
    ("x", "gantry top corner", "up_l", (-370.0, 0.0, 340.0), (1, 0, 0), 0.06),
    ("x", "at the X plate", "xplate", (-65.0, -55.5, 235.0), (1, 0, 0), 0.06),
    ("y", "middle of the router", "spindle", (0.0, -173.0, 245.0), (0, 1, 0), 0.03),
    ("y", "lower rail of the gantry", "beam_lo", (-80.0, -35.0, 160.0), (0, 1, 0), 0.05),
    ("z", "top of the router", "spindle", (0.0, -140.5, 320.0), (0, 0, -1), 0.13),
    ("z", "the Z plate", "zplate", (0.0, -97.0, 315.0), (0, 0, -1), 0.09),
    ("z", "top of the gantry", "beam_top", (0.0, 0.0, 340.0), (0, 0, -1), 0.03),
]
PUSH = 70.0

# ASSUMPTIONS §9's first and third, each moved (the second, the router mount, is read from tip_ok's terms)
VARIANTS = [
    ("the Z lever arm: nose 30mm (40)", {"nose": "30mm"}),
    ("the Z lever arm: nose 50mm (40)", {"nose": "50mm"}),
    ("block pitch: X 55mm (65)", {"x_pitch": "55mm"}),
    ("block pitch: Z 63.6mm (83.6)", {"z_pitch": "63.6mm"}),
]
MOUNT = "the router mount"
# the alternatives, not the frozen model: the frozen loop's two gantry beams' second moments (mm⁴; their torsion band
# kept). HFS5-2040 flat is Iy 5.13e4 (across Y, about the vertical) and Iz 1.358e4 (vertical); an HGR15 rail (15 x 15,
# steel at 210/69 GPa) on the front face as a full composite section, an upper bound: Iy 2.304e5, Iz 2.641e4
ALTERNATIVES = [
    ("the gantry beams on edge (their section only: the rails, brackets and lever unmoved)",
     lambda b: dataclasses.replace(b, Iy=b.Iz, Iz=b.Iy)),
    ("the gantry beams with their rails' section, a full composite (an upper bound)",
     lambda b: dataclasses.replace(b, Iy=2.304e5, Iz=2.641e4)),
]


@contextlib.contextmanager
def captured():
    """Inside it, every tip_ok a build measures leaves `(node, decl, loop, readings)` in the yielded dict by its
    axis (the last word of its name): the loop tip_ok itself built and solved, so nothing is built twice."""
    from aicad.kits.structure.kernel import stiffness_measured as tip

    out, solve = {}, tip.solve_loop

    def recording(node, loop, decl, *args, **kwargs):
        readings = solve(node, loop, decl, *args, **kwargs)
        out[decl.name.split()[-1]] = (node, decl, loop, readings)
        return readings

    tip.solve_loop = recording
    try:
        yield out
    finally:
        tip.solve_loop = solve


def band(readings):
    """The tip's (stiff, centre, soft) motion along its load, mm."""
    from aicad.kits.structure.kernel.stiffness_measured import band_of

    return tuple(None if band_of(readings, 0, end) is None else band_of(readings, 0, end)[0]
                 for end in ("stiff", "centre", "soft"))


def at(node, loop, decl, unit, point, d, scale):
    """P's deflection along `d` under the tip case's load (reciprocity), at the frame node nearest P on `unit`, carried
    rigidly to P (u + θ × (P − node)), at each band end: `((stiff, centre, soft) mm scaled, the node's distance mm)`.
    Reciprocity holds for a linear loop: it assumes the jaws' contacts (and every other contact on the loop) keep
    their state, closed or open, under both loadings, the push at P and the tip's."""
    from aicad.kits.structure.kernel.stiffness_measured import solve_pose
    from aicad.kits.structure.kernel.stiffness_loops import solved

    p, d, along = np.asarray(point, float), np.asarray(d, float), np.asarray(decl.loads[0][1], float)
    assert abs(abs(float(d @ along)) - 1) < 1e-9, (d, along)   # a push along the case's own axis, either way
    nodes = [n for n, u in loop.owner.items() if u == unit]
    assert nodes, f"{unit} has no node on the loop"
    place = {n: np.asarray(loop.at[0].get(n, loop.frame.nodes[n]), float) for n in nodes}
    n = min(nodes, key=lambda n: float(np.linalg.norm(place[n] - p)))
    reads = []
    for end in ("stiff", "centre", "soft"):
        sol = solve_pose(node, loop, decl, 0, lambda key, end=end: end)
        if not solved(sol, 0):
            reads.append(None)
            continue
        un, uw = np.asarray(sol.u[0][n], float), np.asarray(sol.u[0][loop.work_nodes[0]], float)
        u = un[:3] + np.cross(un[3:6], p - place[n]) - uw[:3]   # the node's motion carried rigidly to P
        reads.append(float(u @ along) * scale)   # F·d at P read along d at the tip = P's along d under F·d there
    return tuple(reads), float(np.linalg.norm(place[n] - p))


def corner_share(case):
    """X's push at the gantry's top corner over the tip's, both at their centres (`case` the X tip case)."""
    axis, _, unit, point, d, _ = POINTS[0]
    node, decl, loop, readings = case
    reads, _ = at(node, loop, decl, unit, point, d, PUSH / TIP[axis][0])
    return reads[1] / (band(readings)[1] * PUSH / TIP[axis][0])


def _build(root, **kwargs):
    from aicad import build_file

    with captured() as cases:
        result = build_file("parts/htmcnc.py", root=root, only=["tip_ok"], **kwargs)
    return result, cases


def _sha() -> str:
    def git(*args):
        return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                              check=False).stdout.strip()

    dirty = git("status", "--porcelain", "--", ".", ":!SENSITIVITY.md", str(HERE.parent.parent / "src" / "aicad"))
    return git("rev-parse", "--short", "HEAD") + (" (with uncommitted changes in examples/htmcnc or src/aicad)"
                                                  if dirty else "")


def _um(v):
    return "–" if v is None else f"{v * 1000:.0f}"


def main():
    t0, sha = time.perf_counter(), _sha()  # before aicad is imported: the code this run reads
    root = Path(shutil.copytree(HERE, Path(tempfile.mkdtemp()) / "htmcnc", ignore=IGNORE))
    result, cases = _build(root)
    p = print
    p("# HTMCNC: sensitivity and alternatives\n")
    p(f"Generated by `examples/htmcnc/sensitivity.py` on commit {sha}. Every figure is tip_ok's, at the parked "
      "pose. Nothing here is asserted. tests/examples/test_htmcnc.py asserts on the frozen model only.\n")
    p("## The frozen model\n")
    p("| Axis | Load | Stiff µm | Centre µm | Soft µm | The author's | Centre / reading |")
    p("|---|---|---|---|---|---|---|")
    base = {}
    for axis in ("x", "y", "z"):
        s, c, so = band(cases[axis][3])
        base[axis] = c
        p(f"| {axis.upper()} | {TIP[axis][0]:g}N | {_um(s)} | {_um(c)} | {_um(so)} | {TIP[axis][1]}mm | "
          f"{c / TIP[axis][1]:.2f}x |")
    p("\n## The load-point pushes (70N, by reciprocity)\n")
    p("| Axis | Push | Stiff µm | Centre µm | Soft µm | Node away mm | The author's |")
    p("|---|---|---|---|---|---|---|")
    for axis, what, unit, point, d, reading in POINTS:
        node, decl, loop, _ = cases[axis]
        reads, far = at(node, loop, decl, unit, point, d, PUSH / TIP[axis][0])
        p(f"| {axis.upper()} | {what} | {' | '.join(_um(v) for v in reads)} | {far:.0f} | {reading}mm |")
    share0 = corner_share(cases["x"])
    p(f"\nX's gantry corner over its tip: {share0:.2f}, against the author's {0.06 / X_TIP_70:.2f} (0.06 of "
      f"{X_TIP_70}mm).\n")
    p("## ASSUMPTIONS §9's three\n")
    p("| Variant | X centre µm | Y centre µm | Z centre µm |")
    p("|---|---|---|---|")
    p(f"| the frozen model | {' | '.join(_um(base[a]) for a in 'xyz')} |")
    for label, overrides in VARIANTS:
        _, moved = _build(root, overrides=overrides)
        cells = []
        for a in "xyz":
            now = band(moved[a][3])[1]
            cells.append(f"{_um(now)} ({now / base[a] - 1:+.0%})")
        p(f"| {label} | {' | '.join(cells)} |")
    p(f"\n{MOUNT} (§9's second): its terms (the jaws, their screws, the router and the pin) as a share of each case's "
      "centre, from tip_ok's own terms. The router's own compliance is not modelled: `Spindle(stiffness=)` is read "
      "only at a cutter's tip, and this tip is a pin.\n")
    p("| Axis | The mount's share | Its terms |")
    p("|---|---|---|")
    for axis in "xyz":
        [c] = [c for c in result.checks if c.name == f"tip_ok {axis}"]
        rows = [i for i in (c.inputs or ()) if i.name.startswith("along it: ")]
        mount = [i for i in rows if any(w in i.name for w in ("jaw", "spindle", "pin"))]
        share = sum(float(i.value.split(", ")[1].split("%")[0]) for i in mount if "%" in i.value)
        p(f"| {axis.upper()} | {share:.0f}% | {'; '.join(i.name.removeprefix('along it: ') for i in mount)} |")
    p("\n## The alternatives: not the frozen model\n")
    p("Each is applied to the frozen loop's two gantry beams. Only their second moments change; their torsion band "
      "is kept. On the loop a rail is read as its guide only, so its section is not part of the beam.\n")
    p("| Alternative (not the frozen model) | X centre µm | Y centre µm | Z centre µm | X split |")
    p("|---|---|---|---|---|")
    from aicad.kits.structure.kernel.stiffness_measured import solve_loop

    for label, change in ALTERNATIVES:
        now, saved, share = {}, {}, None
        try:
            for axis in "xyz":
                node, decl, loop, _ = cases[axis]
                if id(loop.frame) not in saved:  # the three cases share one loop's geometry (`tip.build_loop`)
                    saved[id(loop.frame)] = (loop, list(loop.frame.beams))
                    for u in ("beam_lo", "beam_top"):
                        for b in loop.terms[u].beams:
                            loop.frame.beams[b] = change(loop.frame.beams[b])
                loop.reduced.clear()
                readings = solve_loop(node, loop, decl)
                now[axis] = band(readings)[1]
                if axis == "x":
                    share = corner_share((node, decl, loop, readings))
        finally:
            for loop, beams in saved.values():
                loop.frame.beams[:] = beams
            for axis in "xyz":
                cases[axis][2].reduced.clear()
        cells = [f"{_um(now[a])} ({now[a] / base[a] - 1:+.0%})" for a in "xyz"]
        p(f"| {label} | {' | '.join(cells)} | {share0:.2f} → {share:.2f} |")
    p(f"\nThe author's readings: X {TIP['x'][1]}mm, Y {TIP['y'][1]}mm, Z {TIP['z'][1]}mm, and the split 0.43. "
      f"This run took {time.perf_counter() - t0:.0f}s.")


if __name__ == "__main__":
    sys.exit(main())
