"""R3 Task 9 step 4: HTMCNC, the all-aluminium howtomechatronics router reconstructed in `examples/htmcnc` (every
unknown fixed before the model in its ASSUMPTIONS.md), against the author's dial readings (ASSUMPTIONS §8). The
first result is frozen: nothing below was moved to fit a reading.

- It builds clean: every check but tip_ok passes, and no warning or error is left unallowed.
- X's band (50N at the parked pose) brackets the author's 0.10mm: 93 to 236µm, centre 162µm.
- Z's band (70N) centres within 2x of the author's 0.17mm: 227 to 392µm, centre 329µm (1.93x).
- **Y misses, and the miss is pinned as the recorded result** (not loosened, not xfailed): 143 to 245µm, centre
  208µm against 0.10mm at 50N, 2.08x at the centre (1.43x at the stiff end). The top term is the lower gantry beam
  (56%): the tip is 55mm under it and 225mm under the top one, so the X plate levers 66N onto the lower beam.
- **The load-point split misses too, also pinned**: X's push at the gantry's top corner reads 0.94 of the tip's
  deflection (0.213 of 0.226mm at 70N) against the author's 0.06 of 0.14 (0.43), 2.2x. The model's X give is the
  gantry swaying (the Y beams a third of it), the author's mostly below the gantry, in the Z stack and the router.

The diagnosis (R3 Task 9's after-result review, ASSUMPTIONS "Found after the first result:"): no bug found. The X
plate's four blocks tie both beams (its motion under Z's push a rigid lever on them); the beams lie flat as §3
says; the corners read the bracket row once each; a hand check of Z (two flat 2040s on bracketed ends, 35N each
and the overhang's couple) gives 0.28 to 0.35mm against the model's 0.33. What the model leaves out and what the
alternatives point at: the steel HGR15 rails screwed along each gantry beam add nothing to the beam on the loop
(a rail is read as its guide only); credited as a full composite section (an upper bound) Y's centre is 99µm and
Z's 173µm. Turning the beams on edge (their section only) makes Y and Z worse (421µm, 462µm): the horizontal
couple that resists the overhang loses more than the vertical sag gains. The 2040's torsion band's soft end
(0.1·I on its weaker I, 1358mm⁴) is 4.2x under the It item publishes for its look-alike 40x20; torsion is 30% of
Y's centre and 39% of Z's. The X split is untouched by all of these (0.84 to 0.98).

The load-point pushes are read by reciprocity (Maxwell-Betti), not by loading each point. In a linear loop, the tip's
deflection along d under a force F·d at a point P equals P's deflection along d under F·d at the tip. So each push is
read from the tip_ok case along its own axis, on the loop tip_ok builds, at the frame node nearest P on the part
pushed, scaled to 70N. It is read with every term at its band's centre, and at the stiff and soft ends. The node's
distance from P is printed with it: a beam's nodes lie on its axis, a plate's at its screws. A push down at P reads
as the Z case's (up at the tip) deflection up at P: the loop is linear, so both signs turn together.

The sensitivity to ASSUMPTIONS §9's three, and the alternatives (each labelled "not the frozen model"), are printed,
never asserted. No first-mode figure is pinned here. Slow, about 15 min: one full build, then four more with tip_ok only."""
import dataclasses
import shutil
import time
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file

pytestmark = pytest.mark.slow

HTMCNC = Path(__file__).parent.parent / "examples" / "htmcnc"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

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


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    return Path(shutil.copytree(HTMCNC, tmp_path_factory.mktemp("h") / "htmcnc", ignore=IGNORE))


@pytest.fixture(scope="module")
def built(project):
    t = time.perf_counter()
    result = build_file("parts/htmcnc.py", root=project)
    print(f"\nHTMCNC build, every check: {time.perf_counter() - t:.1f}s")
    return result


def _tip(result, axis):
    [c] = [c for c in result.checks if c.name == f"tip_ok {axis}"]
    return c


def _loops(result):
    """Each tip case's loop, its readings and its declaration, built as tip_ok builds them (`measure_tip_ok`)."""
    from aicad.kernel.measure import _declared, aicad_errors_only
    from aicad.kernel.tip import build_loop, solve_loop
    from aicad.kernel.units import view

    node = view(result.built)
    (declared, _), _ = _declared(result.built, aicad_errors_only)
    out = {}
    for decl in declared:
        if type(decl).__name__ == "TipOk":
            loop = build_loop(node, decl, result.profile, declared)
            out[decl.name.split()[-1]] = (node, decl, loop, solve_loop(node, loop, decl))
    return out


@pytest.fixture(scope="module")
def loops(built):
    return _loops(built)


def _band(readings):
    from aicad.kernel.tip import band_of

    return tuple(None if band_of(readings, 0, end) is None else band_of(readings, 0, end)[0]
                 for end in ("stiff", "centre", "soft"))


def _at(node, loop, decl, unit, point, d, scale):
    """P's deflection along `d` under the tip case's load (reciprocity), at the frame node nearest P on `unit`, at
    each band end: `((stiff, centre, soft) mm scaled, the node's distance mm)`."""
    from aicad.kernel.tip import solve_pose, solved

    p, d, along = np.asarray(point, float), np.asarray(d, float), np.asarray(_dir(decl), float)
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
        u = np.asarray(sol.u[0][n][:3]) - np.asarray(sol.u[0][loop.work_nodes[0]][:3])
        reads.append(float(u @ along) * scale)   # F·d at P read along d at the tip = P's along d under F·d there
    return tuple(reads), float(np.linalg.norm(place[n] - p))


def _dir(decl):
    return decl.loads[0][1]


def test_it_builds_clean(built):
    """Every check but tip_ok passes; every warning left is allowed, with its reason (the 10mm sheet's short
    engagements)."""
    assert built.built is not None
    bad = [c for c in built.checks if not c.name.startswith("tip_ok") and not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in built.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None
            and not d.message.startswith("tip_ok")]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def _axis(built, loops, axis):
    force, reading = TIP[axis]
    stiff, centre, soft = _band(loops[axis][3])
    print(f"\n{axis}: {stiff} to {soft}mm (centre {centre}) at {force:g}N against {reading}mm")
    print(_tip(built, axis).message)
    return stiff, centre, soft, reading


def test_x_brackets_its_reading(built, loops):
    stiff, centre, soft, reading = _axis(built, loops, "x")
    assert stiff <= reading <= soft, (stiff, centre, soft)


def test_z_centres_within_2x_of_its_reading(built, loops):
    stiff, centre, soft, reading = _axis(built, loops, "z")
    assert 0.5 <= centre / reading <= 2.0, (stiff, centre, soft)


# the frozen model's recorded misses (the module's docstring): pinned so that a change that moves them shows
Y_RECORDED = (0.1428, 0.2082, 0.2452)  # mm at 50N: centre 2.08x the author's 0.10mm
SPLIT_RECORDED = 0.94  # X's gantry corner over its tip at 70N: the author's 0.06/0.14 = 0.43, 2.2x


def test_y_misses_by_its_recorded_figures(built, loops):
    """Y's band misses the author's 0.10mm, its centre 2.08x (the module's docstring: the lower gantry beam levered
    from the tip 55mm under it, the rails' own section left out): pinned as the recorded result."""
    stiff, centre, soft, reading = _axis(built, loops, "y")
    assert centre / reading > 2.0  # the miss itself: were it to close, this is no longer the recorded result
    assert (stiff, centre, soft) == pytest.approx(Y_RECORDED, rel=0.02), (stiff, centre, soft)


def test_the_load_point_split_misses_by_its_recorded_figures(loops):
    """X's push at the gantry's top corner reads 0.94 of the tip's at 70N against the author's 0.06 of 0.14 (0.43),
    2.2x: pinned as the recorded result. Every push is printed beside its reading."""
    for axis, what, unit, point, d, reading in POINTS:
        node, decl, loop, _ = loops[axis]
        reads, far = _at(node, loop, decl, unit, point, d, PUSH / TIP[axis][0])
        print(f"{axis} {what}: {reads} mm (stiff, centre, soft) at {PUSH:g}N, {far:.1f}mm from the node, against "
              f"{reading}mm")
    share = _corner_share(loops)
    print(f"x: the corner's share {share:.2f} against {0.06 / X_TIP_70:.2f}")
    assert share / (0.06 / X_TIP_70) > 2.0  # the miss itself
    assert share == pytest.approx(SPLIT_RECORDED, abs=0.02), share


def _corner_share(loops):
    axis, _, unit, point, d, _ = POINTS[0]
    node, decl, loop, _ = loops[axis]
    reads, _ = _at(node, loop, decl, unit, point, d, PUSH / TIP[axis][0])
    return reads[1] / (_band(loops[axis][3])[1] * PUSH / TIP[axis][0])


@pytest.mark.parametrize("label, overrides", [
    ("the Z lever arm: nose 30mm (40)", {"nose": "30mm"}),
    ("the Z lever arm: nose 50mm (40)", {"nose": "50mm"}),
    ("block pitch: X 55mm (65)", {"x_pitch": "55mm"}),
    ("block pitch: Z 63.6mm (83.6)", {"z_pitch": "63.6mm"}),
])
def test_the_sensitivity_is_printed(project, loops, label, overrides):
    """ASSUMPTIONS §9's first and third, each moved and the three bands printed beside the model's; never asserted.
    The second (the router's mount and its own compliance) is printed by `test_the_mount_share_is_printed`."""
    moved = _loops(build_file("parts/htmcnc.py", root=project, overrides=overrides, only=["tip_ok"]))
    for axis in ("x", "y", "z"):
        base, now = _band(loops[axis][3])[1], _band(moved[axis][3])[1]
        print(f"{label}: {axis} centre {base} -> {now}mm"
              + (f" ({now / base - 1:+.0%})" if base and now else ""))


def test_the_mount_share_is_printed(built):
    """ASSUMPTIONS §9's second: the router's mount (its jaws, their screws, the router and the pin) as a share of
    each tip case at its centre, from tip_ok's own terms. The router's own compliance is not modelled:
    `Spindle(stiffness=)` is read only at a cutter's tip, and this tip is a pin."""
    for axis in ("x", "y", "z"):
        c = _tip(built, axis)
        rows = [i for i in (c.inputs or ()) if i.name.startswith("along it: ")]
        mount = [i for i in rows if any(w in i.name for w in ("jaw", "spindle", "pin"))]
        share = sum(float(i.value.split(", ")[1].split("%")[0]) for i in mount if "%" in i.value)
        print(f"{axis}: the mount's terms {share:.0f}% of the centre: " + "; ".join(i.name for i in mount))


# the alternatives, on the frozen loop's gantry beams (frame members' second moments, mm⁴; their torsion band kept):
# HFS5-2040 flat is Iy 5.13e4 (across Y, about the vertical) and Iz 1.358e4 (vertical); an HGR15 rail (15 x 15,
# steel at 210/69 GPa) on the front face as a full composite section, an upper bound: Iy 2.304e5, Iz 2.641e4
ALTERNATIVES = [
    ("the gantry beams on edge (their section only: the rails, brackets and lever unmoved)",
     lambda b: dataclasses.replace(b, Iy=b.Iz, Iz=b.Iy)),
    ("the gantry beams with their rails' section, a full composite (an upper bound)",
     lambda b: dataclasses.replace(b, Iy=2.304e5, Iz=2.641e4)),
]


@pytest.mark.parametrize("label, change", ALTERNATIVES, ids=["on-edge", "rails"])
def test_the_alternatives_are_printed(loops, label, change):
    """Not the frozen model: each alternative the after-result review names, on the frozen loop's two gantry beams
    (the rails are read as guides only, so their section is not on the loop; the beams' placing is unchanged), the
    three bands' centres and the X split printed beside the frozen model's; never asserted."""
    from aicad.kernel.tip import solve_loop

    base = {axis: _band(loops[axis][3])[1] for axis in ("x", "y", "z")}
    share0 = _corner_share(loops)
    now, saved = {}, {}
    try:
        for axis in ("x", "y", "z"):
            node, decl, loop, _ = loops[axis]
            saved[axis] = list(loop.frame.beams)
            for u in ("beam_lo", "beam_top"):
                for b in loop.terms[u].beams:
                    loop.frame.beams[b] = change(loop.frame.beams[b])
            loop.reduced.clear()
            sol = solve_loop(node, loop, decl)
            now[axis] = _band(sol)[1]
            if axis == "x":
                share = _corner_share({"x": (node, decl, loop, sol)})
    finally:
        for axis, beams in saved.items():
            loops[axis][2].frame.beams[:] = beams
            loops[axis][2].reduced.clear()
    for axis in ("x", "y", "z"):
        print(f"not the frozen model: {label}: {axis} centre {base[axis]:.4f} -> {now[axis]:.4f}mm "
              f"({now[axis] / base[axis] - 1:+.0%}; the author's {TIP[axis][1]}mm)")
    print(f"not the frozen model: {label}: the X split {share0:.2f} -> {share:.2f} (the author's 0.43)")
