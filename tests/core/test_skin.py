"""Freeform skins (organic shapes, 2026-10-28): `Skin` through rings of points or closed 3D splines, its formula
constructors (`Skin.radial`, `Skin.surface`), the implicit blend (`Skin.blob`) and the Fourier and polar outlines
(`Sketch.fourier`, `Sketch.polar`). Volumes are read against exact solids (a ball, a cylinder, an ellipsoid, a
solid of revolution by Pappus) to the error of a B-spline skin through sampled rings."""
import math

import pytest

from aicad import Extrude, Part, Shell, Sketch, Skin, Spine, mm
from aicad.core.blob import field
from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, bounds, is_valid, solids_of, volume_props
from aicad.refs.tags import Tag
from tests.kernel.invariants import assert_all_faces_tagged


def P(x, y, z):
    return (x * mm, y * mm, z * mm)


def circle(r, z, n=32, dx=0.0):
    return [P(dx + r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def _built(make):
    class Body(Part):
        def build(self):
            self.body = make()

    b = evaluate(Body())
    shape = b.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(b.body)
    return b


def volume(shape) -> float:
    """The volume to OCCT's exact accuracy (its default is coarse on a B-spline skin: 8% low on a fluted column)."""
    return volume_props(shape, exact=True).Mass()


def _roles(b) -> set:
    return {t.role for tags in b.body.table.faces.values() for t in tags}


# --- rings -----------------------------------------------------------------------------------------------------

def test_two_flat_rings_skin_a_capped_cylinder():
    b = _built(lambda: Skin([circle(10, 0), circle(10, 30)]))
    assert volume(b.body.shape) == pytest.approx(math.pi * 100 * 30, rel=2e-3)
    assert _roles(b) == {"start", "end", "side"}


def test_rings_off_axis_lean_and_change_size():
    rings = [circle(10 + 3 * math.sin(k / 2), 8 * k, dx=2 * k) for k in range(6)]
    b = _built(lambda: Skin(rings))
    box = bounds(b.body.shape)
    assert box[2] == pytest.approx(0, abs=1e-6) and box[5] == pytest.approx(40, abs=1e-6)


def test_a_tip_at_each_end_closes_the_skin_with_no_caps():
    rings = [P(0, 0, -10)] + [circle(10 * math.sin(math.pi * s), -10 * math.cos(math.pi * s))
                               for s in (0.15, 0.3, 0.5, 0.7, 0.85)] + [P(0, 0, 10)]
    b = _built(lambda: Skin(rings))
    assert _roles(b) == {"side"}
    assert volume(b.body.shape) == pytest.approx(4 / 3 * math.pi * 1000, rel=0.05)  # a coarse ball


def test_a_closed_spine_is_a_ring():
    ring = Spine.spline(circle(12, 20, n=12), closed=True)
    b = _built(lambda: Skin([circle(12, 0, n=12), ring]))
    assert volume(b.body.shape) == pytest.approx(math.pi * 144 * 20, rel=2e-3)


@pytest.mark.parametrize("rings, words", [
    ([circle(5, 0)], "at least 2"),
    ([circle(5, 0), P(0, 0, 5), circle(5, 10)], "only the first and last"),
    ([circle(5, 0, n=12), circle(5, 10, n=16)], "same number of points"),
    ([[P(0, 0, 0), P(1, 0, 0)], circle(5, 10)], "at least 3"),
    ([[P(5, 0, 0), P(0, 5, 3), P(-5, 0, 0), P(0, -5, 3)], circle(5, 10, n=4)], "does not lie in a plane"),
    ([circle(5, 0), circle(5, 0)], "same ring"),
    ([P(0, 0, 0), P(0, 0, 5)], "not a tip"),
])
def test_bad_rings_are_refused(rings, words):
    with pytest.raises(ModelError, match=words):
        Skin(rings)


def test_a_skin_has_no_placement():
    with pytest.raises(ModelError, match="owner's axes"):
        Skin([circle(5, 0), circle(5, 10)]).at(0 * mm, 0 * mm, 0 * mm)


# --- formulas --------------------------------------------------------------------------------------------------

def test_radial_of_a_constant_is_a_cylinder():
    b = _built(lambda: Skin.radial(lambda t, s: 15 * mm, 40 * mm, at=P(5, 0, 2)))
    assert volume(b.body.shape) == pytest.approx(math.pi * 225 * 40, rel=2e-3)
    box = bounds(b.body.shape)
    assert box[0] == pytest.approx(-10, abs=0.05) and box[2] == pytest.approx(2, abs=1e-6)


def test_a_radial_vase_matches_pappus():
    """r(s) = 20 + 8 sin(pi s) over 60mm: V = pi * integral of r^2 dz."""
    b = _built(lambda: Skin.radial(lambda t, s: (20 + 8 * math.sin(math.pi * s)) * mm, 60 * mm))
    n = 4000
    exact = sum(math.pi * (20 + 8 * math.sin(math.pi * (i + 0.5) / n)) ** 2 * 60 / n for i in range(n))
    assert volume(b.body.shape) == pytest.approx(exact, rel=2e-3)


def test_a_fourier_fluted_column_keeps_its_mean_area():
    """r = 20 + 2 cos(8t): area = pi (20^2 + 2^2 / 2) whatever the height."""
    b = _built(lambda: Skin.radial(lambda t, s: (20 + 2 * math.cos(8 * t)) * mm, 30 * mm, around=96))
    assert volume(b.body.shape) == pytest.approx(math.pi * (400 + 2) * 30, rel=3e-3)


def test_surface_of_an_ellipsoid_closes_at_its_poles():
    def point(u, v):
        a, b_, c = 30, 20, 12
        return P(a * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                 b_ * math.sin(math.pi * v) * math.sin(2 * math.pi * u), -c * math.cos(math.pi * v))

    b = _built(lambda: Skin.surface(point, along=32))
    assert _roles(b) == {"side"}
    assert volume(b.body.shape) == pytest.approx(4 / 3 * math.pi * 30 * 20 * 12, rel=1e-2)


def test_a_radius_of_zero_inside_is_refused():
    with pytest.raises(ModelError, match="above 0 except"):
        Skin.radial(lambda t, s: (10 * math.cos(2 * math.pi * s)) * mm, 20 * mm)


def test_a_formula_without_units_is_refused():
    with pytest.raises(ModelError, match="must be a length"):
        Skin.radial(lambda t, s: 10.0, 20 * mm)


def test_a_failing_formula_names_where():
    with pytest.raises(ModelError, match="failed at"):
        Skin.radial(lambda t, s: (1 / (s - s)) * mm, 20 * mm)


# --- blob ------------------------------------------------------------------------------------------------------

def test_a_blob_of_one_ball_is_the_ball():
    b = _built(lambda: Skin.blob([Skin.ball(P(0, 0, 0), 20 * mm)], smooth=0 * mm))
    assert volume(b.body.shape) == pytest.approx(4 / 3 * math.pi * 8000, rel=1e-2)
    box = bounds(b.body.shape)
    assert box[2] == pytest.approx(-20, abs=0.05) and box[5] == pytest.approx(20, abs=0.05)


def test_two_balls_blended_merge_with_a_neck():
    parts = [Skin.ball(P(-12, 0, 0), 10 * mm), Skin.ball(P(12, 0, 0), 10 * mm)]
    b = _built(lambda: Skin.blob(parts, smooth=12 * mm, axis="x"))
    two = 2 * 4 / 3 * math.pi * 1000
    assert volume(b.body.shape) > two  # the neck adds material where the balls almost meet
    assert len(solids_of(b.body.shape)) == 1


def test_a_capsule_blob_matches_its_volume():
    b = _built(lambda: Skin.blob([Skin.capsule(P(0, 0, -20), P(0, 0, 20), 8 * mm)], smooth=0 * mm))
    exact = math.pi * 64 * 40 + 4 / 3 * math.pi * 512
    assert volume(b.body.shape) == pytest.approx(exact, rel=1.5e-2)


def test_blob_field_blends_below_both():
    parts = (Skin.ball(P(-5, 0, 0), 5 * mm), Skin.ball(P(5, 0, 0), 5 * mm))
    import numpy as np

    at = np.array([[0.0, 0.0, 0.0]])
    assert field(parts, 0.0, at)[0] == pytest.approx(0.0)
    assert field(parts, 4.0, at)[0] == pytest.approx(-1.0)  # smin(0, 0, 4) = -k/4


def test_balls_far_apart_are_refused_as_two_pieces():
    with pytest.raises(ModelError, match="falls apart|more than one piece"):
        Skin.blob([Skin.ball(P(0, 0, 0), 5 * mm), Skin.ball(P(0, 0, 40), 5 * mm)], smooth=1 * mm)
    with pytest.raises(ModelError, match="more than one piece"):
        Skin.blob([Skin.ball(P(-20, 0, 0), 5 * mm), Skin.ball(P(20, 0, 0), 5 * mm)], smooth=1 * mm, axis="z")


def test_a_skin_fillets_and_shells_like_any_body():
    def make():
        class Pot(Part):
            def build(self):
                self.body = Skin.radial(lambda t, s: (25 + 6 * math.sin(math.pi * s)) * mm, 50 * mm)
                self.rim = Shell(self.body.end, 2 * mm)
        return Pot()

    b = evaluate(make())
    assert is_valid(b.body.shape) and len(solids_of(b.body.shape)) == 1
    assert volume(b.body.shape) < math.pi * 31 ** 2 * 50 * 0.3


def test_a_skin_cut_leaves_a_pocket():
    class Block(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(60 * mm, 60 * mm), 30 * mm)
            self.dish = Skin.blob([Skin.ellipsoid(P(0, 0, 30), (20 * mm, 15 * mm, 10 * mm))], smooth=0 * mm,
                                  cut=True)

    b = evaluate(Block())
    assert volume(b.body.shape) == pytest.approx(60 * 60 * 30 - 2 / 3 * math.pi * 20 * 15 * 10, rel=3e-3)


# --- outlines --------------------------------------------------------------------------------------------------

def test_a_fourier_outline_has_the_series_area():
    """r = 30 + 4 cos(3t) + 1.5 sin(5t): area = pi (30^2 + (4^2 + 1.5^2) / 2)."""
    class Knob(Part):
        def build(self):
            self.body = Extrude(Sketch.fourier(30 * mm, cos={3: 4 * mm}, sin={5: 1.5 * mm}), 10 * mm)

    b = evaluate(Knob())
    [cap] = b.body.table.faces_with(Tag(b.part.body, "start"))  # OCCT's volume of the prism is 0.2% off: read the cap
    assert area(cap.face) == pytest.approx(math.pi * (900 + (16 + 2.25) / 2), rel=1e-4)


def test_a_polar_outline_must_stay_above_zero():
    with pytest.raises(InvalidSketchError, match="above 0 all round"):
        Sketch.polar(lambda t: (5 * math.cos(t)) * mm)


def test_a_fourier_harmonic_is_a_whole_number():
    with pytest.raises(ModelError, match="whole number"):
        Sketch.fourier(10 * mm, cos={1.5: 1 * mm})


def test_a_hollow_skin_names_its_faces():
    b = _built(lambda: Skin.radial(lambda t, s: (20 + 3 * math.sin(math.pi * s)) * mm, 40 * mm, wall=2 * mm,
                                   open="end"))
    assert _roles(b) == {"start", "side", "inner", "rim"}


def test_hollow_leaves_a_wall_open_at_the_end():
    """A cylinder r 20, 40 tall, hollowed 2mm open at the top: the inside r 18 from z 2 up."""
    class Cup(Part):
        def build(self):
            self.body = Skin.radial(lambda t, s: 20 * mm, 40 * mm, wall=2 * mm, open="end")

    b = evaluate(Cup())
    assert is_valid(b.body.shape) and len(solids_of(b.body.shape)) == 1
    assert volume(b.body.shape) == pytest.approx(math.pi * (400 * 40 - 324 * 38), rel=5e-3)


def test_hollow_of_a_closed_blob_is_a_closed_shell():
    class Pebble(Part):
        def build(self):
            self.body = Skin.blob([Skin.ellipsoid(P(0, 0, 0), (30 * mm, 20 * mm, 12 * mm))], smooth=0 * mm,
                                  wall=2 * mm)

    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    b = evaluate(Pebble())
    assert is_valid(b.body.shape) and len(solids_of(b.body.shape)) == 1
    [outer] = b.body.table.faces_with(Tag(b.part.body, "side"))
    inner = b.body.table.faces_with(Tag(b.part.body, "inner"))
    assert inner
    for key in inner:  # the wall is 2mm wherever it is thinnest
        assert BRepExtrema_DistShapeShape(outer.face, key.face).Value() == pytest.approx(2.0, abs=0.08)


def test_hollow_refuses_to_open_a_tip_and_a_wall_too_thick():
    with pytest.raises(ModelError, match="is a tip"):
        Skin.surface(lambda u, v: P(10 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                    10 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                    -10 * math.cos(math.pi * v)), wall=1 * mm, open="end")
    with pytest.raises(ModelError, match="folds|no room"):
        Skin.radial(lambda t, s: 5 * mm, 40 * mm, wall=6 * mm)
    with pytest.raises(ModelError, match="goes with wall"):
        Skin.radial(lambda t, s: 5 * mm, 40 * mm, open="end")


def test_rings_share_their_parameters_so_the_side_stays_as_fine_as_a_ring():
    """OCCT-350: rings interpolated each at its own chord lengths skinned a side of every ring's knots (1331 poles
    round from 33 rings of 48); at the shared parameters (`skins.params`) it has about one ring's."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAdaptor import GeomAdaptor_Surface

    def r(t, s):
        return (40 + 15 * math.sin(math.pi * s) + 2 * math.cos(8 * t + 1.5 * s)) * mm

    b = _built(lambda: Skin.radial(r, 180 * mm, around=48, along=32))
    [side] = b.body.table.faces_with(Tag(b.part.body, "side"))
    assert GeomAdaptor_Surface(BRep_Tool.Surface_s(side.face)).NbUPoles() <= 51


def test_a_flaring_open_rim_keeps_its_inner_wall_below_the_rim():
    """A cup flaring out to its open top: the inset of the rings under the rim moves up (the outward normal points
    down there), past the rim's plane, so those inner rings are left out: the inner face stays under the rim."""
    from OCP.BRep import BRep_Tool

    def r(t, s):
        return (20 + 12 * s ** 4) * mm

    b = _built(lambda: Skin.radial(r, 40 * mm, around=32, along=12, wall=2 * mm, open="end"))
    for key in b.body.table.faces_with(Tag(b.part.body, "inner")):
        surface = BRep_Tool.Surface_s(key.face)
        u0, u1, v0, v1 = surface.Bounds()
        if abs(v1) > 1e6:  # the inner floor, a plane
            continue
        top = max(surface.Value(u0 + (u1 - u0) * i / 16, v0 + (v1 - v0) * j / 200).Z()
                  for i in range(17) for j in range(201))
        assert top <= 40 + 1e-6


def _square(z, size=10):
    return [(0 * mm, 0 * mm, z * mm), (size * mm, 0 * mm, z * mm), (size * mm, size * mm, z * mm),
            (0 * mm, size * mm, z * mm)]


def test_rings_packed_inside_an_end_wall_change_nothing():
    """#84: a straight skin's hollow is the same however its rings are spaced."""
    def hollow(*levels):
        return volume_props(_built(lambda: Skin([_square(z) for z in levels], wall=1.5 * mm)).body.shape).Mass()

    assert hollow(0, 1, 2, 10) == pytest.approx(hollow(0, 5, 10), rel=1e-9)


def test_a_wall_that_leaves_no_room_inside_is_refused():
    with pytest.raises(ModelError) as err:
        Skin([_square(z) for z in (0, 1, 2)], wall=1.5 * mm)
    assert err.value.code == "bad-feature-args"


def test_an_end_ring_in_a_line_has_no_plane_to_inset():
    from aicad.core.inset import inset

    line = tuple((5.0 * i, 0.0, 0.0) for i in range(4))
    square = ((0.0, 0.0, 10.0), (10.0, 0.0, 10.0), (10.0, 10.0, 10.0), (0.0, 10.0, 10.0))
    with pytest.raises(ValueError):
        inset([line, square], 1.0, None)


def test_a_network_of_nothing_but_tips_is_refused():
    def at(x, y, z):
        return (x * mm, y * mm, z * mm)

    guides = [[at(0, 0, 0), at(x, y, 10), at(0, 0, 20)] for x, y in ((10, 0), (-5, 8.66), (-5, -8.66))]
    with pytest.raises(ModelError) as err:  # #85
        Skin.network([at(0, 0, 0), at(0, 0, 20)], guides)
    assert err.value.code == "bad-feature-args"
