"""Property-based fuzz of the revolved envelope (`aicad.kits.mech.kernel.spin_measured`, engine spec §4's E3 fuzz):
the envelope holds the rotor at every angle.

A wheel of a random blade count, a hub with or without a lug and a skewed blade, is turned about a random axis (off its
centre, tilted from its z); its envelope about that axis is made once, then at random angles the rotor turned there is
sampled (its mesh's nodes and random points inside its solids) and every point lies in the envelope. And a still point's
gap to the envelope (`Profile.gap`) is never more than its true distance to the rotor at any angle sampled.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_E3` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_e3_spin.py --hypothesis-profile=fuzz
"""
import functools
import math
import os

import numpy as np
from hypothesis import Phase, given, settings
from hypothesis import strategies as st
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN
from OCP.TopLoc import TopLoc_Location

from aicad import Box, Pose, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import solids_of
from aicad.kits.mech.kernel.spin_measured import SpinAxis, envelope, mesh
from tests.mech.test_e3_spin import Wheel

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_E3", "200"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@functools.cache
def rotor(blades: int, lug: bool):
    """The wheel's placed shape (a lug on its hub's side and a skewed blade when `lug`)."""

    class W(Wheel):
        pad = lug

        def build(self):
            super().build()
            if lug:
                self.skew = Box(12 * mm, 2 * mm, 5 * mm).at(18 * mm, 6 * mm, 3 * mm, turn=20 * deg)

    W.blades = blades
    return evaluate(W()).shape


@functools.cache
def profile(blades: int, lug: bool, origin: tuple, n: tuple):
    axis = SpinAxis.of(origin, n)
    return axis, envelope(rotor(blades, lug), axis)


def _inside_points(shape, k: int, rng) -> np.ndarray:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = np.array(box.CornerMin().Coord()), np.array(box.CornerMax().Coord())
    solids = solids_of(shape)
    out = []
    for p in rng.uniform(lo, hi, size=(k * 6, 3)):
        q = gp_Pnt(*p)
        if any(BRepClass3d_SolidClassifier(s, q, 1e-7).State() == TopAbs_IN for s in solids):
            out.append(p)
        if len(out) >= k:
            break
    return np.array(out).reshape(-1, 3)


axes = st.tuples(st.tuples(st.floats(-5, 5), st.floats(-5, 5), st.floats(-3, 3)),
                 st.floats(0, 30), st.floats(0, 360))


def _axis(drawn) -> tuple:
    (x, y, z), tilt, toward = drawn
    t, a = math.radians(tilt), math.radians(toward)
    n = (math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))
    return tuple(round(c, 3) for c in (x, y, z)), tuple(round(c, 6) for c in n)


@examples(ci=6)
@given(st.integers(2, 8), st.booleans(), axes, st.lists(st.floats(0, 360), min_size=1, max_size=3),
       st.integers(0, 2**31 - 1))
def test_the_envelope_holds_the_rotor_at_every_angle(blades, lug, drawn, angles, seed):
    origin, n = _axis(drawn)
    axis, prof = profile(blades, lug, origin, n)
    shape, rng = rotor(blades, lug), np.random.default_rng(seed)
    for angle in angles:
        moved = shape.Moved(TopLoc_Location(axis.turn(angle)))
        nodes, _ = mesh(moved)
        points = np.concatenate([nodes, _inside_points(moved, 40, rng)])
        loc = axis.local(points)
        d = prof.gap(np.hypot(loc[:, 0], loc[:, 1]), loc[:, 2])
        assert (d <= 1e-9).all(), (angle, float(d.max()), points[int(np.argmax(d))])


@examples(ci=4)
@given(st.integers(2, 8), axes, st.tuples(st.floats(-45, 45), st.floats(-45, 45), st.floats(-15, 25)),
       st.lists(st.floats(0, 360), min_size=1, max_size=3))
def test_a_points_envelope_gap_is_never_more_than_its_distance_at_any_angle(blades, drawn, point, angles):
    origin, n = _axis(drawn)
    axis, prof = profile(blades, False, origin, n)
    loc = axis.local(np.array([point], float))
    g = float(prof.gap(np.hypot(loc[:, 0], loc[:, 1]), loc[:, 2])[0])
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    for angle in angles:
        moved = rotor(blades, False).Moved(TopLoc_Location(axis.turn(angle)))
        dist = BRepExtrema_DistShapeShape(vertex, moved)
        d = dist.Value()
        inside = any(BRepClass3d_SolidClassifier(s, gp_Pnt(*point), 1e-7).State() == TopAbs_IN
                     for s in solids_of(moved))
        assert g <= (0.0 if inside else d) + 1e-9, (angle, g, d, inside)
