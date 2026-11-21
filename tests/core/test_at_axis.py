"""Placement along an axis (G2b Task 4, spec §5, §9.2): `.at(x, y, z, axis="+y")` lays the part's own +z along the
named axis, its +x the first of +x, +y, +z not parallel to it, `turn` right-handed about the axis from there."""
import pytest

from aicad import Assembly, Box, Cylinder, Extrude, Part, Pose, Sketch, deg, mm
from aicad.core.graph import ModelError
from aicad.core.placement import axis_frame
from aicad.errors import AicadError
from aicad.kernel.evaluate import cut_direction_of, evaluate, port_frame
from aicad.kernel.feature_apply import cut_direction
from aicad.kernel.faces import bounds
from aicad.kits.mech import Nema, Rod, Servo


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


def _r(v):
    return tuple(round(c, 9) + 0.0 for c in v)


def test_turn_is_about_the_axis_from_the_reference(laid):
    shaft = port_frame(laid, laid.part.servo.shaft)
    assert _r(shaft.n) == (0.0, 1.0, 0.0)  # the servo's +z along +y
    base = port_frame(laid, laid.part.servo.base)
    # turned 90deg about +y from x: the part's +x goes to -z, its +y (−z before the turn) to −x
    assert _r(base.n) == (0.0, -1.0, 0.0)
    assert _r(base.u) == (0.0, 0.0, 1.0) and _r(base.v) == (-1.0, 0.0, 0.0)  # the bottom's u is the part's -x


# (fix round 1: the normals above hold for any turn.) The SG90 runs x -10.7 to 21.6 in its own axes, so where its
# +x goes shows the turn: about +y, from +x (turn 0), to -z (+90deg, right-handed) or +z (-90deg). A turn about the
# owner's z instead would move it in x and y, never z.
@pytest.mark.parametrize("turn, u, z", [
    (0, (-1.0, 0.0, 0.0), (23.9, 36.1)),
    (90, (0.0, 0.0, 1.0), (8.4, 40.7)),
    (-90, (0.0, 0.0, -1.0), (19.3, 51.6)),
])
def test_the_turn_turns_the_part_about_the_axis(turn, u, z):
    class One(Assembly):
        def build(self):
            self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=turn * deg)

    built = evaluate(One())
    assert _r(port_frame(built, built.part.servo.base).u) == u
    x0, y0, z0, x1, y1, z1 = (round(c, 3) for c in bounds(built.children["servo"].body.shape))
    assert (y0, y1, (z0, z1)) == (0.0, 30.3, z)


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

    assert "(for a direction, made square to it)" in frames_text() and "near ±x that choice jumps" in frames_text()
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



@pytest.mark.parametrize("axis", [(float("nan"), 0, 0), (float("inf"), 0, 0), (1e-200, 0, 0), (0, 0, 0)])
def test_a_direction_with_no_direction_is_refused(axis):
    """Fix round 1: a NaN, infinite or (nearly) zero direction is `bad-feature-args` naming the fix, not a stray
    built-in error."""
    with pytest.raises(ModelError) as exc:
        axis_frame(axis)
    assert exc.value.code == "bad-feature-args"
    assert "finite" in exc.value.message and 'axis="+y"' in exc.value.message


def test_a_large_direction_is_still_a_direction():
    assert axis_frame((1e200, 0, 0)) == axis_frame("+x")


def _box_bounds(place):
    class Held(Part):
        def build(self):
            self.box = place(Box(10 * mm, 4 * mm, 2 * mm))

    return tuple(round(c, 6) + 0.0 for c in bounds(evaluate(Held()).body.shape))


def test_a_pose_and_an_axis():
    """`.at(pose, axis=)`: the Pose's u, v, n as the offset and lift, then laid along the axis and turned."""
    got = _box_bounds(lambda box: box.at(Pose(5 * mm, 1 * mm, 2 * mm, turn=90 * deg), axis="+x"))
    assert got == (5.0, -1.0, -3.0, 7.0, 3.0, 7.0)


def test_at_each_keeps_the_axis():
    """`.at(..., axis=).at_each(poses)`: each instance laid along the axis, each pose's turn about it."""
    got = _box_bounds(lambda box: box.at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
        [(0 * mm, 0 * mm), Pose(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)]))
    assert got == (0.0, -5.0, -5.0, 2.0, 5.0, 5.0)
    one = _box_bounds(lambda box: box.at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each([(0 * mm, 30 * mm)]))
    assert one == (0.0, 25.0, -2.0, 2.0, 35.0, 2.0)


def _cut(sketch):
    class Block(Part):
        def build(self):
            self.block = Box(40 * mm, 40 * mm, 40 * mm)
            self.hole = Extrude(sketch, 10 * mm, cut=True)

    built = evaluate(Block())
    return cut_direction_of(built, built.part.hole)


def test_the_cut_direction_follows_the_axis():
    text = _cut(Sketch.circle(5 * mm).at(0 * mm, 0 * mm, 10 * mm, axis="+x"))
    assert text == "along -x, against its plane's n (+x)"


def test_the_cut_direction_says_the_plane_it_is_on():
    """Fix round 1 (an older slip): a sketch .at(x, y, z) lies at z, not z=0."""
    assert _cut(Sketch.circle(5 * mm).at(0 * mm, 0 * mm, 40 * mm)) == (
        "along -z, against its plane's n (+z); the sketch has no .on(), so its plane is the part's origin plane "
        "raised to z=40mm (n +z)")
    for placement in (None, Sketch.circle(5 * mm).at(3 * mm, 0 * mm).placement):  # at z=0 it says so, as before
        assert cut_direction(None, (0.0, 0.0, 1.0), placement).endswith(
            "so its plane is the part's origin (z=0, n +z)")


def test_a_helical_profile_refuses_an_axis():
    from aicad import HelicalSweep

    with pytest.raises(ModelError) as exc:
        HelicalSweep(Sketch.rect(1 * mm, 1 * mm).at(5 * mm, 0 * mm, axis="+x"), 2 * mm, 10 * mm)
    assert exc.value.code == "bad-feature-args" and "axis=" in exc.value.message


def test_a_bore_refuses_an_axis():
    from aicad.kits import mech

    with pytest.raises(AicadError) as exc:
        mech.SpurGear(mech.GearSpec(30, 1 * mm), 3 * mm, bore=Sketch.circle(2 * mm).at(0 * mm, 0 * mm, axis="+x"))
    assert exc.value.code == "bad-gear" and "axis=" in exc.value.message
