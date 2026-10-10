"""Placement along an axis (G2b Task 4, spec §5, §9.2): `.at(x, y, z, axis="+y")` lays the part's own +z along the
named axis, its +x the first of +x, +y, +z not parallel to it, `turn` right-handed about the axis from there."""
import pytest

from aicad import Assembly, Cylinder, Part, deg, mm
from aicad.core.graph import ModelError
from aicad.core.placement import axis_frame
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds
from aicad.parts import Nema, Rod, Servo


@pytest.mark.parametrize("axis, frame", [
    ("+z", ((1, 0, 0), (0, 1, 0), (0, 0, 1))),
    ("+y", ((1, 0, 0), (0, 0, -1), (0, 1, 0))),
    ("-y", ((1, 0, 0), (0, 0, 1), (0, -1, 0))),
    ("+x", ((0, 1, 0), (0, 0, 1), (1, 0, 0))),
    ("-x", ((0, 1, 0), (0, 0, -1), (-1, 0, 0))),
    ("-z", ((1, 0, 0), (0, -1, 0), (0, 0, -1))),
])
def test_the_stated_reference(axis, frame):
    got = axis_frame(axis)
    assert [tuple(round(c, 12) + 0.0 for c in v) for v in got] == [tuple(float(c) for c in v) for v in frame]


def test_a_direction_is_normalised():
    u, v, n = axis_frame((1, 1, 0))
    assert n == pytest.approx((2 ** -0.5, 2 ** -0.5, 0)) and u == pytest.approx((2 ** -0.5, -(2 ** -0.5), 0))


class Laid(Assembly):
    """A rod, a NEMA 17 and an SG90 laid along +y (the spec's example in `aicad help frames`)."""

    def build(self):
        self.rod = Rod(8 * mm, length=100 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="+y")
        self.motor = Nema(17).at(60 * mm, 0 * mm, 30 * mm, axis="+y")
        self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=90 * deg)


@pytest.fixture(scope="module")
def laid():
    return evaluate(Laid())


def test_a_rod_laid_along_y_lies_along_y(laid):
    """Spec §9.2: Rod(...).at(..., axis="+y") lies along y."""
    x0, y0, z0, x1, y1, z1 = (round(c, 6) for c in bounds(laid.children["rod"].body.shape))
    assert (x0, x1, y0, y1, z0, z1) == (-4.0, 4.0, 0.0, 100.0, 16.0, 24.0)


def test_the_motors_shaft_points_along_y(laid):
    tip = port_frame(laid, laid.part.motor.shaft_tip)
    assert tuple(round(c, 9) + 0.0 for c in tip.n) == (0.0, 1.0, 0.0)
    assert round(bounds(laid.children["motor"].body.shape)[1], 3) == -40.0  # its body behind the face, along -y


def test_turn_is_about_the_axis_from_the_reference(laid):
    shaft = port_frame(laid, laid.part.servo.shaft)
    assert tuple(round(c, 9) + 0.0 for c in shaft.n) == (0.0, 1.0, 0.0)  # the servo's +z along +y
    base = port_frame(laid, laid.part.servo.base)
    # turned 90deg about +y from x: the part's +x goes to -z, its +y (−z before the turn) to −x
    assert tuple(round(c, 9) + 0.0 for c in base.n) == (0.0, -1.0, 0.0)


def test_a_feature_takes_axis_too():
    class Peg(Part):
        def build(self):
            self.peg = Cylinder(5 * mm, 20 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x")

    x0, y0, z0, x1, y1, z1 = (round(c, 6) for c in bounds(evaluate(Peg()).body.shape))
    assert (x0, x1, y0, y1) == (0.0, 20.0, -5.0, 5.0)


def test_axis_plus_z_is_no_axis():
    a, b = Rod(8 * mm, length=50 * mm), Rod(8 * mm, length=50 * mm)

    class Two(Assembly):
        def build(self):
            self.a = a.at(0 * mm, 0 * mm, 0 * mm)
            self.b = b.at(20 * mm, 0 * mm, 0 * mm, axis="+z")

    built = evaluate(Two())
    ba, bb = bounds(built.children["a"].body.shape), bounds(built.children["b"].body.shape)
    assert [round(x - y, 9) for x, y in zip(bb, ba)] == [20.0, 0.0, 0.0, 20.0, 0.0, 0.0]


def test_a_bad_axis_names_the_six():
    with pytest.raises(ModelError) as exc:
        Rod(8 * mm, length=50 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="up")
    assert exc.value.code == "bad-feature-args"
    assert "axis is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got 'up'" in exc.value.message


def test_the_help_shows_this_files_assembly():
    """`aicad help frames`'s three example lines are `Laid`'s, which the tests above build."""
    import inspect

    from aicad.reference import AXIS_EXAMPLE, frames_text

    built = "".join(inspect.getsource(Laid.build).split())
    for line in AXIS_EXAMPLE:
        assert line in frames_text().split("\n")
        assert "".join(line.split("#")[0].split()) in built, line


def test_the_tree_records_the_axis(laid):
    """The §4.3 record keeps the axis as given (a name, or a list), and the text says it; no axis, no key."""
    from aicad.replies import _placement_text
    from aicad.tree import placement_record

    servo = laid.placed_by["servo"]
    assert servo["axis"] == "+y" and _placement_text(servo) == "placed at (-60, 0, 30)mm axis +y turn 90deg"
    record = placement_record(Rod(8 * mm, length=50 * mm).at(0 * mm, 0 * mm, 0 * mm, axis=(0, 1, 1))._placement)
    assert record["axis"] == [0, 1, 1] and "axis (0, 1, 1)" in _placement_text(record)
    assert "axis" not in placement_record(Rod(8 * mm, length=50 * mm).at(0 * mm, 0 * mm, 0 * mm)._placement)
