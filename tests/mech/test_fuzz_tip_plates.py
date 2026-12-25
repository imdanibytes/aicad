"""R3 Task 4 (spec §1): Hypothesis properties of the plate superelement on a loop (`aicad.kits.structure.kernel.plate_measured`). Random
rectangular plates (some with round through-holes, some with a pocket) held at random patches (screw groups of three
or four, two-screw groups, screws driven in from an edge in the plate's plane, a carriage's screws, a rail's screws
near a carriage, footprints, one over a bore so its ring grows), some nodes riding on another's patch (the same
screws seen twice), placed in a small frame (a fixed node beyond the first patch on a rigid arm, three loads in
random directions on the last node, a rider's when there is one), solved by `Linear` at each band end: it solves, the
strain energy of the superelement and the arm sums to the work (the shares sum), and in every load's direction the
stiff end's compliance is never over the centre's nor the centre's over the soft end's. `--hypothesis-profile=fuzz`
for the long run."""
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.plate_measured import PlateAttachment, plate_member
from aicad.strength.frame import BeamFrame, Tie
from aicad.strength.frame_linear import Linear
from aicad.kits.structure.plates import PlateError


def _screw(p, axis=(0.0, 0.0, -1.0), d=5.0):
    return SimpleNamespace(point=tuple(float(v) for v in p), axis=axis, screw=SimpleNamespace(d=SimpleNamespace(value=d)))


def _plate(w, h, t, holes, pocket):
    from build123d import Box, Cylinder, Pos

    solid = Box(w, h, t)
    for x, y, r in holes:
        solid -= Pos(x, y, 0) * Cylinder(r, 2 * t)
    if pocket:
        solid -= Pos(0, 0, t / 2) * Box(w / 4, h / 4, t)  # half its thickness, from the top
    return SimpleNamespace(shape=solid.wrapped, part=SimpleNamespace(name="plate"), unit="plate")


KINDS = ["group", "pair", "point", "edge", "carriage", "rail", "bore"]


@st.composite
def loops(draw):
    w = draw(st.floats(80, 240))
    h = draw(st.floats(60, 0.9 * w))
    t = draw(st.floats(4, 14))
    holes = []
    for _ in range(draw(st.integers(0, 2))):
        holes.append((draw(st.floats(-w / 4, w / 4)), draw(st.floats(-h / 4, h / 4)), draw(st.floats(3, h / 10))))
    pocket = draw(st.booleans())
    n = draw(st.integers(2, 4))
    sources = []
    for k in range(n):
        x, y = draw(st.floats(-w / 2 + 15, w / 2 - 15)), draw(st.floats(-h / 2 + 15, h / 2 - 15))
        kind = draw(st.sampled_from(KINDS))
        p = np.array((x, y, -t / 2 - draw(st.floats(0, 20))))  # the node under the plate, on its patch's axis
        if kind == "point":
            sources.append((p, PlateAttachment("point", (), f"point {k}")))
        elif kind == "bore" and holes:  # a footprint whose foot falls in a hole: its ring grows
            hx, hy, _ = holes[0]
            sources.append((np.array((hx, hy, p[2])), PlateAttachment("point", (), f"bore {k}")))
        elif kind == "edge":  # two screws from the +x edge, their axes in the plate's plane
            q = np.array((w / 2, y, 0.0))
            screws = tuple(_screw(q + (0.0, dy, 0.0), axis=(-1.0, 0.0, 0.0)) for dy in (-8.0, 8.0))
            sources.append((q + (15.0, 0.0, 0.0), PlateAttachment("joint", screws, f"edge {k}")))
        elif kind == "rail":  # a rail's screws along x every 20mm, the carriage's place on it
            screws = tuple(_screw((sx, y, -t / 2)) for sx in np.arange(-w / 2 + 10, w / 2 - 9, 20.0))
            sources.append((p, PlateAttachment("rail", screws, f"rail {k}")))
        else:
            r = draw(st.floats(6, 12))
            count = 2 if kind == "pair" else draw(st.integers(3, 4))
            turn = draw(st.floats(0, np.pi))
            screws = tuple(_screw((x + r * np.cos(turn + 2 * np.pi * i / count),
                                   y + r * np.sin(turn + 2 * np.pi * i / count), -t / 2)) for i in range(count))
            sources.append((p, PlateAttachment("screws" if kind == "carriage" else "joint", screws, f"{kind} {k}")))
    if draw(st.booleans()):  # a rider: the last source's screws seen again from another node
        q, src = sources[-1]
        if src.screws:
            sources.append((q + (0.0, 0.0, -draw(st.floats(5, 30))), src))
    loads = [draw(st.tuples(*[st.floats(-1, 1)] * 6)) for _ in range(3)]
    return (w, h, t, holes, pocket), sources, loads


def _solve(pm, end, loads):
    frame = BeamFrame()
    pm.nodes.clear()
    pm.place(frame)
    nodes = list(pm.super.nodes)
    p0 = np.asarray(frame.nodes[nodes[0]]) + (0.0, 0.0, -30.0)
    ground = frame.node(p0)
    frame.ties.append(Tie(ground, nodes[0], arm=True, tag="arm"))
    lin = Linear(frame, {ground: range(6)})
    at = max(pm.nodes.values())  # the last placed: a rider's node when there is one
    if at == nodes[0]:
        at = nodes[-1]
    cases = [np.array(f[:3]) * 10.0 + 0.0 for f in loads]
    forces = [np.r_[f, np.array(lo[3:]) * 100.0] for f, lo in zip(cases, loads)]
    sol = lin.solve([{at: F} for F in forces], supers=[pm.k(end)])
    out = []
    for c, F in enumerate(forces):
        u = sol.u[c][at]
        out.append((float(F @ u), float(sol.super_energy[c].sum() + sol.beam_energy[c].sum()), float(sol.work[c])))
    return out


@given(loops())
def test_fuzz_a_plate_loop_solves_its_shares_sum_and_stiff_is_never_softer(case):
    geom, sources, loads = case
    if all(np.linalg.norm(f) < 1e-3 for f in loads):
        return
    try:
        pm = plate_member(_plate(*geom), sources, 69000.0, 0.33)
    except PlateError:  # a patch off the plate (a hole under it), two places one patch (the loop's or condense's
        # refusal, `tip._plate` catching both): R2's band stands
        return
    got = {end: _solve(pm, end, loads) for end in ("stiff", "centre", "soft")}
    for end, rows in got.items():
        for c, energy, work in rows:
            assert c >= 0 and np.isfinite(c), (end, c)
            assert energy == pytest.approx(work, rel=1e-6, abs=1e-12 * max(abs(work), 1.0)), (end, energy, work)
    for k in range(len(loads)):
        stiff, centre, soft = (got[e][k][0] for e in ("stiff", "centre", "soft"))
        tol = 1e-7 * max(soft, 1e-300)
        assert stiff <= centre + tol and centre <= soft + tol, (k, stiff, centre, soft)
    assert pm.spread >= 0 and (pm.rigid or pm.spread < 1e-12)
