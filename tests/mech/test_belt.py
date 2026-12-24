"""mech.Belt (G2b Task 5, spec §2, §7, §9.2): declared by its wraps and ends, solved at the pitch line once its
assembly is placed, its band a child; an open belt's length to cut, a closed loop's path; bad-belt at the line."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kits.mech.kernel.belts import band_shape, solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of
from aicad.kits import mech
from aicad.kits.mech import BeltError
from aicad.kits.mech import BallBearing, Idler, Pulley

R = 20 * 2 / math.pi / 2  # the 20T pulley's pitch radius
PLANE = 10 * mm  # Pulley(20)'s belt mid-plane: hub 5.5 + flange 1 + half its 7mm face


class Carriage(Part):
    """A block over the top run, its two clamp frames on the run at the pitch line (x 135 and 165), each u toward
    its next wrap (clamp_a's toward the motor at −x, clamp_b's toward the idler at +x)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Axis(Assembly):
    """A 20T motor pulley at the origin, a 20T toothed idler 300mm along x on the pulley's belt plane, an open belt
    clamped at the carriage."""

    idler_z = 5.75 * mm  # Idler(20)'s belt mid-plane at 1 + 3.25 over its base: 10mm

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z)
        self.carriage = Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), width=6 * mm)


class Loop(Assembly):
    """Two 20T pulleys 100mm apart and a closed loop round them."""

    def build(self):
        self.a = Pulley(20)
        self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
        self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True)


@pytest.fixture(scope="module")
def axis():
    return evaluate(Axis())


def test_an_open_belt_solves_its_length(axis):
    """Spec §9.2: an open belt solves its length: 135 + 300 + 135 + two half turns of 40mm, then two 12mm clamps."""
    solved = solve_belt(axis, axis.part.belt)
    assert solved.length == pytest.approx(610.0, abs=1e-6)
    assert solved.purchase == 634.0 and [round(solved.arc_deg(i), 6) for i in (0, 1)] == [180.0, 180.0]
    assert [solved.teeth(i) for i in (0, 1)] == [10, 10] and solved.side(1) == "teeth"


def test_the_band_is_a_child_on_the_pitch_line(axis):
    band = axis.children["belt"].body.shape
    assert is_valid(band) and len(solids_of(band)) == 1
    x0, y0, z0, x1, y1, z1 = (round(c, 3) for c in bounds(band))
    assert (z0, z1) == (7.0, 13.0)  # 6mm wide about the plane at z 10
    assert x0 == pytest.approx(-(R + 1.38 - 1.004), abs=1e-3)  # the back's outside on the motor pulley
    assert axis.part.belt.process == "none" and axis.part.belt.material == "gt2_belt"
    result = build(Axis())
    assert result.ok, [d.message for d in result.diagnostics]


def test_a_closed_loop_is_its_path():
    built = evaluate(Loop())
    solved = solve_belt(built, built.part.belt)
    assert solved.length == pytest.approx(240.0, abs=1e-6) and solved.purchase == pytest.approx(240.0)


def test_a_bearing_stack_is_a_smooth_idler_on_the_back():
    class Pressed(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            down = -R * mm - 4.876 * mm  # its rim pressed 2mm up into the bottom run's back
            self.stack = BallBearing("F695").at_each([(150 * mm, down, 6 * mm), (150 * mm, down, 10 * mm)])
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.stack, "cw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    built = evaluate(Pressed())
    solved = solve_belt(built, built.part.belt)
    assert solved.side(1) == "back" and solved.circles[1].r == pytest.approx(13 / 2 + 1.38 - 1.004)


@pytest.mark.parametrize("make, words", [
    (lambda s: mech.Belt([(s.pulley, "ccw")], closed=True), "two pulleys or idlers at least"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")], closed=True, ends=(s.carriage.clamp_a,
                                                                                    s.carriage.clamp_b)),
     "a closed loop has no clamps"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")]), "give ends=(clamp_a, clamp_b)"),
    (lambda s: mech.Belt([(s.pulley, "up"), (s.idler, "ccw")], closed=True), "(part, \"ccw\" or \"cw\")"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.idler, "ccw")], ends=(s.carriage.block.top, s.carriage.clamp_b)),
     "a belt's end 0 is a clamp's frame"),
    (lambda s: mech.Belt([(s.pulley, "ccw"), (s.carriage, "ccw")], closed=True), "a belt wraps a Pulley, an Idler"),
])
def test_a_belt_that_cannot_be_declared_is_bad_belt(make, words):
    class Bad(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z)
            self.carriage = Carriage()
            self.belt = make(self)

    result = build(Bad())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and words in errors[0].message, [d.message for d in errors]
    assert errors[0].source and "test_belt" in errors[0].source


@pytest.mark.parametrize("attrs, words", [
    ({"idler_z": 0 * mm}, "is off the belt's plane (5.75mm from"),
])
def test_a_belt_that_cannot_be_solved_is_bad_belt(attrs, words):
    result = build(type("Off", (Axis,), attrs)())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and words in errors[0].message, [d.message for d in errors]


def test_crossing_spans_and_a_toothed_wrap_on_the_back_are_bad_belt():
    class Eight(Loop):
        def build(self):
            self.a = Pulley(20)
            self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "cw")], closed=True)

    errors = [d for d in build(Eight()).diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-belt" and "toothed but runs on the belt's back" in errors[0].message


@pytest.mark.parametrize("press", [1.0, 1e-4, 1e-6, 1e-7, 0.0])
def test_a_back_idler_that_barely_touches_the_run_still_sweeps_the_band(press):
    """OCCT-047: a wrap's arc a few 1e-8 rad long (a back idler pressed 1e-6mm into the run) has its three points
    within OpenCascade's 1e-7mm, and `GC_MakeArcOfCircle` raised Standard_Failure; the band leaves out a piece under
    1e-4mm and joins its neighbours."""
    from types import SimpleNamespace

    from aicad.kits.mech.kernel.belts import Plane, Solved
    from aicad.kits.mech.belt_path import Circle2, solve

    back = 13 / 2 + 1.38 - 1.004
    path = solve([Circle2((0.0, 0.0), R, 1), Circle2((150.0, -R - back + press), back, -1),
                  Circle2((300.0, 0.0), R, 1)], None)
    plane = Plane((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    belt = SimpleNamespace(path="probe.belt", source=None)
    band = band_shape(Solved(belt, plane, path, (), (), 1, 1.38, 1.004, 6.0))
    assert is_valid(band) and len(solids_of(band)) == 1


# --- fix round 1 -----------------------------------------------------------------------------------------------------

def _errors(assembly):
    return [d for d in build(assembly).diagnostics if d.level == "error"]


def test_swapped_ends_are_bad_belt_not_a_longer_belt():
    """Fix round 1: ends=(clamp_b, clamp_a) solved to 670mm, its band doubling back through the carriage."""
    class Ends(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, Axis.idler_z)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_b, self.carriage.clamp_a))

    errors = _errors(Ends())
    assert errors and errors[0].code == "bad-belt" and "run back over each other" in errors[0].message
    assert "swap the ends" in errors[0].message and "test_belt" in errors[0].source


def test_a_span_through_a_wrap_is_bad_belt():
    class Through(Assembly):
        def build(self):
            self.a = Pulley(20)
            self.idler = Idler(None).at(150 * mm, 0 * mm, 5.75 * mm)
            self.b = Pulley(20).at(300 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.idler, "ccw"), (self.b, "ccw")], closed=True)

    errors = _errors(Through())
    assert errors and errors[0].code == "bad-belt" and "inside its pitch circle" in errors[0].message
    assert "wrap 1 is through.idler" in errors[0].message


def test_crossing_spans_through_a_build_are_bad_belt():
    """A figure-eight round a pulley and a smooth idler on the belt's back: the spans cross."""
    class Eight(Assembly):
        def build(self):
            self.a = Pulley(20)
            self.idler = Idler(None).at(100 * mm, 0 * mm, 5.75 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.idler, "cw")], closed=True)

    errors = _errors(Eight())
    assert errors and errors[0].code == "bad-belt" and "cross" in errors[0].message


def test_a_clamp_off_the_plane_is_bad_belt():
    class Raised(Part):
        process = "fdm"

        def build(self):
            self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
            self.a = Datum.frame(at=(135 * mm, R * mm, PLANE + 1 * mm), normal="+z", turn=180 * deg)
            self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
            self.port("clamp_a", self.a)
            self.port("clamp_b", self.b)

    class Off(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z)
            self.carriage = Raised()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    errors = _errors(Off())
    assert errors and errors[0].code == "bad-belt" and "clamp off.carriage.clamp_a is 1mm off the belt's plane" \
        in errors[0].message, [d.message for d in errors]


def test_a_wrap_tilted_past_a_quarter_degree_is_bad_belt():
    a = math.radians(1.0)

    class Tilted(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, self.idler_z, axis=(0.0, math.sin(a), math.cos(a)))
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    errors = _errors(Tilted())
    assert errors and errors[0].code == "bad-belt" and "its axis 1deg off" in errors[0].message, \
        [d.message for d in errors]


def test_a_belt_in_a_part_is_bad_belt():
    class Holder(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(10 * mm, 10 * mm, 2 * mm)
            self.a = Pulley(20)
            self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True)

    errors = _errors(Holder())
    assert errors and errors[0].code == "bad-belt" and "belongs in an Assembly's build()" in errors[0].message


def test_the_tooth_side_is_the_driving_pulleys():
    """A toothed idler first in the list, wrapped on the back: the idler is named, not the pulley (fix round 1)."""
    class Back(Assembly):
        def build(self):
            self.idler = Idler(20).at(50 * mm, R * mm + 7.0 * mm, 5.75 * mm)
            self.a = Pulley(20)
            self.b = Pulley(20).at(100 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.idler, "cw"), (self.a, "ccw"), (self.b, "ccw")], closed=True)

    errors = _errors(Back())
    assert errors and errors[0].code == "bad-belt" and errors[0].message.startswith(
        "back.idler (20T idler) is toothed but runs on the belt's back"), [d.message for d in errors]


def test_a_bearing_stack_off_one_axis_is_bad_belt():
    class Staggered(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            down = -R * mm - 4.876 * mm
            self.b1 = BallBearing("F695").at(150 * mm, down, 6 * mm)
            self.b2 = BallBearing("F695").at(151 * mm, down, 10 * mm)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (mech.IdlerStack([self.b1, self.b2]), "cw"),
                                   (self.idler, "ccw")], ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    errors = _errors(Staggered())
    assert errors and errors[0].code == "bad-belt" and "not on one axis" in errors[0].message, \
        [d.message for d in errors]


def test_the_plane_normal_does_not_flip_at_45_degrees():
    from aicad.kits.mech.kernel.belts import _normal

    a, b = _normal((0.70710679, -0.70710677, 0.0)), _normal((0.70710677, -0.70710679, 0.0))
    assert a[0] > 0 and b[0] > 0


def test_a_band_that_cannot_be_swept_names_a_fix():
    from types import SimpleNamespace

    from aicad.kits.mech.kernel.belts import Plane, Solved
    from aicad.kits.mech.belt_path import Path2

    plane = Plane((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    with pytest.raises(BeltError, match="move its wraps and clamps apart"):
        band_shape(Solved(SimpleNamespace(path="x.belt", source=None), plane, Path2((), (), True), (), (), 1, 1.38,
                          1.004, 6.0))


@pytest.mark.parametrize("axis_name", ["+x", "-x", "+y", "-y", "-z"])
@pytest.mark.parametrize("turn", [0.0, 3.0])
def test_a_belt_placed_turned_over_solves_as_flat(axis, axis_name, turn):
    """R1 batch 10 B1: the senses are read in the declaring assembly's axes, so the Axis placed with its plane's
    normal along -z, -x or -y (upside down, on a -x face) solves its flat 610mm and 180deg wraps, at its own node and
    from the outer one; it was a mirrored path (611.2mm, 185deg) and a crossed one at turn 3deg."""
    class Outer(Assembly):
        def build(self):
            self.axis = Axis().at(5 * mm, -7 * mm, 11 * mm, axis=axis_name, turn=turn * deg)

    outer = evaluate(Outer())
    flat = solve_belt(axis, axis.part.belt)
    for node in (outer, outer.children["axis"]):
        solved = solve_belt(node, outer.part.axis.belt)
        assert solved.length == pytest.approx(flat.length, abs=1e-6)
        assert [solved.arc_deg(i) for i in (0, 1)] == pytest.approx([flat.arc_deg(i) for i in (0, 1)], abs=1e-6)
        assert solved.tooth_side == flat.tooth_side
