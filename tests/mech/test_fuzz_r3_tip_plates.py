"""R3 Task 4 (spec §1): Hypothesis properties of the plate superelement on a loop (`aicad.kernel.plates`). Random
rectangular plates (some with round through-holes, some with a pocket) held at random patches (screw groups of three
or four, two-screw groups, footprints), placed in a small frame (a fixed node beyond the first patch on a rigid arm,
the load on the last patch's node), solved by `Linear` at each band end: it solves, the strain energy of the
superelement and the arm sums to the work (the shares sum), and the stiff end's compliance is never over the soft
end's, the centre's between them. `--hypothesis-profile=fuzz` for the long run."""
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.plates import Source, plate_member
from aicad.structure.frame import Frame, Linear
from aicad.structure.plates import PlateError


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
        kind = draw(st.sampled_from(["group", "pair", "point"]))
        p = np.array((x, y, -t / 2 - draw(st.floats(0, 20))))  # the node under the plate, on its patch's axis
        if kind == "point":
            sources.append((p, Source("point", (), f"point {k}")))
            continue
        r = draw(st.floats(6, 12))
        count = 2 if kind == "pair" else draw(st.integers(3, 4))
        turn = draw(st.floats(0, np.pi))
        screws = tuple(_screw((x + r * np.cos(turn + 2 * np.pi * i / count), y + r * np.sin(turn + 2 * np.pi * i / count),
                               -t / 2)) for i in range(count))
        sources.append((p, Source("joint", screws, f"group {k}")))
    return (w, h, t, holes, pocket), sources


def _solve(pm, end):
    frame = Frame()
    pm.nodes.clear()
    pm.place(frame)
    nodes = list(pm.super.nodes)
    p0 = np.asarray(frame.nodes[nodes[0]]) + (0.0, 0.0, -30.0)
    ground = frame.node(p0)
    from aicad.structure.frame import Tie

    frame.ties.append(Tie(ground, nodes[0], arm=True, tag="arm"))
    lin = Linear(frame, {ground: range(6)})
    F = np.array((3.0, -2.0, 10.0, 0.0, 0.0, 0.0))
    sol = lin.solve([{nodes[-1]: F}], supers=[pm.k(end)])
    u = sol.u[0][nodes[-1]]
    return float(F @ u), float(sol.super_energy[0].sum() + sol.beam_energy[0].sum()), float(sol.work[0])


@given(loops())
def test_fuzz_a_plate_loop_solves_its_shares_sum_and_stiff_is_never_softer(case):
    geom, sources = case
    try:
        pm = plate_member(_plate(*geom), sources, 69000.0, 0.33)
    except PlateError:  # a patch off the plate (a hole under it), two places one patch (the loop's or condense's
        # refusal, `tip._plate` catching both): R2's band stands
        return
    got = {end: _solve(pm, end) for end in ("stiff", "centre", "soft")}
    for end, (c, energy, work) in got.items():
        assert c > 0 and np.isfinite(c), (end, c)
        assert energy == pytest.approx(work, rel=1e-6), (end, energy, work)
    stiff, centre, soft = (got[e][0] for e in ("stiff", "centre", "soft"))
    assert stiff <= soft * (1 + 1e-7) and stiff <= centre * (1 + 1e-7) <= soft * (1 + 1e-7) ** 2, (stiff, centre, soft)
    assert pm.spread >= 0 and (pm.rigid or pm.spread < 1e-12)
