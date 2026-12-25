"""Loads and supports (E1 Task 5, spec §2): the declarations refuse at the line naming the fix (bad-load); a belt's
tension, the weight and the agent's Loads become forces where they act; a load off the path reaches it through what
joins the parts; the feet under the path hold it; a belt's own pulls balance."""
import numpy as np
import pytest

from aicad import Assembly, Box, Datum, N, Part, build, deg, mm
from aicad.core.units import UnitError
from aicad.errors import AicadError
from aicad.kernel.connections import Graph
from aicad.kits.mech.belt import span_tension
from aicad.kits.mech.kernel import belts
from aicad.kernel.loads import (balanced, carry, default_supports, stands, user_force, weight_forces)
from aicad.kernel.mass import MassReader
from aicad.kits import mech
from aicad.kits.mech.belt import BeltError
from aicad.parts import Foot
from aicad.profile import Profile
from aicad.kits.structure import Load, Support, holds_ok
from aicad.strength.loading import LoadError
from tests.mech.test_belt_motion import Axis

PETG = Profile(process="fdm", material="petg")


class Plate(Part):
    """A 100 x 60 x 5 PETG plate on the origin, a frame port on its top at x 40."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 5 * mm)
        self.top_frame = Datum.frame(at=(40 * mm, 0 * mm, 5 * mm), normal="+z")
        self.port("top", self.top_frame)


class Block(Part):
    """A 20 x 20 x 10 PETG block, a frame port on its top."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("top", self.top_frame)


class Stack(Assembly):
    """The block standing on the plate at x 30 (a contact), the plate on four feet."""

    def build(self):
        self.plate = Plate()
        self.block = Block().at(30 * mm, 0 * mm, 5 * mm)
        self.feet = Foot("SJ5003").at_each([(x * mm, y * mm, 0 * mm) for x in (-40, 40) for y in (-20, 20)])


@pytest.fixture(scope="module")
def stack():
    result = build(Stack(), PETG)
    assert result.ok
    return result.built


def test_declarations_refuse_at_the_line(stack):
    plate = stack.part.plate
    for make in (lambda: Load(plate, 2 * N), lambda: Load(plate.top, "2N"), lambda: Load(plate.top, 2 * N, kind="ever"),
                 lambda: Support(plate, "glued"), lambda: Support(5), lambda: Support(plate.top, "feet"),
                 lambda: holds_ok(), lambda: holds_ok(plate, plate), lambda: holds_ok(plate, loads=5),
                 lambda: holds_ok(plate, loads=[]), lambda: holds_ok(plate, deflection=0 * mm)):
        with pytest.raises(LoadError) as err:
            make()
        assert err.value.code == "bad-load"
    with pytest.raises(UnitError):
        Load(plate.top, 2 * mm)


def test_a_belt_takes_a_tension():
    a = Axis()
    a.record()
    assert a.belt.tension is None
    with pytest.raises(BeltError) as err:
        mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.carriage.clamp_a, a.carriage.clamp_b),
                  tension=0 * N)
    assert err.value.code == "bad-belt" and "over 0" in err.value.message
    set_to = mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.carriage.clamp_a, a.carriage.clamp_b),
                       tension=30 * N)
    assert set_to.tension.value == pytest.approx(30.0)


def test_a_belts_pulls_balance_and_sit_on_its_wraps_and_clamps():
    built = build(Axis()).built
    forces = belts.pull(built, built.part.belt, None).forces
    on = {f.part for f in forces}
    assert on == {"pulley", "idler", "carriage"} and balanced(forces)
    [pulley] = [f for f in forces if f.part == "pulley"]
    assert np.linalg.norm(pulley.force) == pytest.approx(2 * 44.5, rel=1e-3)  # both spans parallel: 2T


def test_the_weight_and_a_load(stack):
    reader = MassReader(stack, PETG)
    [w] = weight_forces(stack, reader, ["block"])
    core = 17.6 * 17.6 * 8.4  # inside three 0.4mm walls and 0.8mm skins, 40% filled
    grams = (20 * 20 * 10 - 0.6 * core) / 1000 * 1.27
    assert w.force[2] == pytest.approx(-grams / 1000 * 9.80665) and w.point[2] == pytest.approx(10.0)
    f = user_force(stack, Load(stack.part.block.top, 3 * N), "loads")
    assert f.part == "block" and f.force == pytest.approx((0.0, 0.0, -3.0))  # into its face: -n
    assert tuple(f.point) == pytest.approx((30.0, 0.0, 15.0))


def test_a_load_off_the_path_reaches_it_through_what_joins_them(stack):
    g = Graph(stack)
    f = user_force(stack, Load(stack.part.block.top, 3 * N), "loads")
    [c] = carry(g, f, {"plate"})
    assert c.holder == "plate" and c.via == ("block",) and tuple(c.point) == pytest.approx((30.0, 0.0, 15.0))
    assert carry(g, f, {"block"})[0].via == ()


def test_the_feet_under_the_path_hold_it(stack):
    g = Graph(stack)
    held = default_supports(g, {"plate"})
    assert len(held) == 4 and all(h.foot and h.holder == "plate" for h in held)
    # with only the block on the path, the plate stands on feet: it is ground, and a load on it goes to the floor
    assert stands(g, "plate", {"block"})
    on_plate = user_force(stack, Load(stack.part.plate.top, 3 * N), "loads")
    assert carry(g, on_plate, {"block"}) == []


# --- E1 Fix B (the Task 5 review): the generated loads' directions and kinds, the drive's peak, moment=, a port's
# load= on a turned child, a closed belt, a bad Load


@pytest.fixture(scope="module")
def axis():
    return build(Axis()).built


def test_a_belts_pulls_point_along_its_spans(axis):
    # the pulley at x 0, the idler at x 300, the carriage's clamps between: each pull toward the next wrap or clamp
    forces = belts.pull(axis, axis.part.belt, None).forces
    assert all(f.kind == "sustained" for f in forces)
    [pulley] = [f for f in forces if f.part == "pulley"]
    [idler] = [f for f in forces if f.part == "idler"]
    assert pulley.force == pytest.approx((89.0, 0.0, 0.0), abs=0.1)  # toward the idler
    assert idler.force == pytest.approx((-89.0, 0.0, 0.0), abs=0.1)  # toward the pulley
    a, b = sorted((f for f in forces if f.part == "carriage"), key=lambda f: f.point[0])
    assert a.force == pytest.approx((-44.5, 0.0, 0.0), abs=0.1)  # clamp_a's span runs back to the pulley
    assert b.force == pytest.approx((44.5, 0.0, 0.0), abs=0.1)  # clamp_b's on to the idler


def test_a_closed_loops_pulls_balance_toward_each_other():
    from tests.mech.test_belt import Loop

    built = build(Loop()).built
    forces = belts.pull(built, built.part.belt, None).forces
    both = 2 * span_tension(built.part.belt)
    by = {f.part: f.force for f in forces}
    assert set(by) == {"a", "b"} and balanced(forces)
    assert by["a"] == pytest.approx((both, 0.0, 0.0), abs=0.1) and by["b"] == pytest.approx((-both, 0.0, 0.0), abs=0.1)


def test_a_drives_peak_is_m_a_plus_friction_along_its_slide_short():
    from aicad.kits.mech.kernel.drive_load import push
    from tests.mech.test_sizing import Axis as Driven

    built = build(Driven()).built
    decl = next(x for x in built.part.checks() if type(x).__name__ == "Drives")
    [f] = push(built, decl, MassReader(built, Profile())).forces
    m = 1.201 + 0.0067  # kg: the gantry and what rides it, and the band's 6.7g (the sizing tests' figures)
    assert f.part == "gantry" and f.kind == "short"
    assert f.force == pytest.approx((m * 2.0 + 1.2, 0.0, 0.0), abs=0.01)  # 3.615N along +x


class Turned(Assembly):
    """The block turned 90° about z, its top port pushed along its own +x (port load=)."""

    def build(self):
        self.block = type("Pushed", (Block,), {"build": _pushed})().at(0 * mm, 0 * mm, 0 * mm, 90 * deg)


def _pushed(self):
    Block.build(self)
    self.port("side", self.top_frame, load="+x")


def test_a_ports_load_direction_is_its_parts_turned_with_it_and_a_moment_is_in_n_mm():
    built = build(Turned(), PETG).built
    f = user_force(built, Load(built.part.block.side, 2 * N, moment=(0 * N * mm, 0 * N * mm, 0 * N * mm)), "loads")
    assert f.force == pytest.approx((0.0, 2.0, 0.0), abs=1e-9)  # its +x, turned 90° about z: world +y
    from aicad import m

    g = user_force(built, Load(built.part.block.top, 1 * N, moment=(0 * N * m, 1 * N * m, 0 * N * m)), "loads")
    assert g.moment == pytest.approx((0.0, 1000.0, 0.0))  # N·m to N·mm


class Nested(Assembly):
    """Turned inside a turned sub-assembly: its +x is the world's -x."""

    def build(self):
        self.inner = type("Inner", (Turned,), {})().at(0 * mm, 0 * mm, 0 * mm, 90 * deg)


def test_a_nested_ports_load_turns_with_every_placement_above_it():
    built = build(Nested(), PETG).built
    f = user_force(built, Load(built.part.inner.block.side, 2 * N), "loads")
    assert f.part == "inner" and f.force == pytest.approx((-2.0, 0.0, 0.0), abs=1e-9)


def test_a_load_of_nothing_or_not_a_number_is_refused(stack):
    for force, code in ((0 * N, "bad-load"), (float("nan") * N, "invalid-size"), ((0 * N, 0 * N, 0 * N), "bad-load")):
        with pytest.raises(AicadError) as err:
            Load(stack.part.block.top, force)
        assert err.value.code == code and "test_loads.py:" in err.value.source


# --- E1 Fix C1: the Task 5 review's minors carried by Fix B (m4, m6, m7, m8, m10) ---------------------------------


def test_a_drives_peak_counts_the_mass_its_check_does():
    # m7: the band's mass, which drives counts when it drives the slide by its belt, is in the peak force too
    from aicad.kits.mech.kernel.drive_load import push
    from tests.mech.test_sizing import Axis as Driven

    class Via(Driven):
        def checks(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
            yield mech.drives_ok(self.motor, slide, via=self.belt, accel=self.accel, speed=self.speed,
                              friction=self.friction)

    result = build(Via())
    [c] = [x for x in result.checks if x.name.startswith("drives")]
    m = next(i.value for i in c.inputs if i.name == "m").value / 1000  # kg, the band's 6.7g in it
    decl = next(x for x in result.built.part.checks() if type(x).__name__ == "Drives")
    [f] = push(result.built, decl, MassReader(result.built, Profile())).forces
    assert f.force[0] == pytest.approx(m * 2.0 + 1.2, rel=1e-6)


def test_only_aicads_own_drives_and_splits_are_taken_as_such(stack):
    # m4, m10: a class named Drives is not a drives check, and a part with a `pieces` attribute is not a split
    class Drives:
        pass

    with pytest.raises(LoadError) as err:
        holds_ok(stack.part.plate, loads=Drives())
    assert err.value.code == "bad-load"

    class Pieced(Part):
        pieces = ("not", "parts")

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    p = Pieced()
    assert holds_ok(p).path == (p,)


class Loaded(Stack):
    """The block on the path, pressed down; the plate under it stands on feet, off the path, and is pressed too."""

    def checks(self):
        yield holds_ok(self.block, loads=[Load(self.block.top, 5 * N, kind="short"),
                                       Load(self.plate.top, 7 * N, kind="short")])


def test_a_load_left_off_the_path_is_said():
    # m8: a load on a part that stands on feet off the path goes to the floor: the check says it left it out
    [c] = [c for c in build(Loaded(), PETG).checks if c.name.startswith("holds")]
    assert "left off the path: 7N (the Load on loaded.plate.top, it stands on feet off the path)" in c.message


class Bridged(Assembly):
    """A plate lying across two blocks 80mm apart (contacts): it hangs on both."""

    def build(self):
        self.left = Block().at(-40 * mm, 0 * mm, 0 * mm)
        self.right = Block().at(40 * mm, 0 * mm, 0 * mm)
        self.plate = Plate().at(0 * mm, 0 * mm, 10 * mm)


def test_a_load_shared_by_several_holders_shares_its_moment():
    # m8: a load on a part off the path that hangs on two path parts: each takes half its force and half its moment
    # (the moment was dropped)
    from aicad.strength.loading import PointLoad

    g = Graph(build(Bridged(), PETG).built)
    f = PointLoad("plate", np.array([0.0, 0.0, 15.0]), np.array([0.0, 0.0, -4.0]), np.array([10.0, 0.0, 0.0]), "short",
              "loads", "")
    got = carry(g, f, {"left", "right"})
    assert {c.holder for c in got} == {"left", "right"}
    assert sum(c.force for c in got) == pytest.approx(f.force) and sum(c.moment for c in got) == pytest.approx(f.moment)


def test_a_belts_tension_refusal_names_its_own_width():
    # m6: the message names the belt's own width beside its general tension, not a 6mm GT2's
    a = Axis()
    a.record()
    with pytest.raises(BeltError) as err:
        mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.carriage.clamp_a, a.carriage.clamp_b), width=9 * mm,
                  tension=0 * N)
    assert "a 9mm GT2" in err.value.message and "6mm" not in err.value.message


# --- batch 7 (audit I1, I2): a counterbalance relieves the screw, not the frame; a Load's (x, y, z) in its axes ------


def _up_peak(counter):
    from aicad.kits.mech.kernel.drive_load import push
    from tests.mech.test_drives import Up

    result = build(type("U", (Up,), {"counter": counter})())
    node = result.built.children["axis"]
    decl = next(x for x in node.part.checks() if type(x).__name__ == "Drives")
    [f] = push(node, decl, MassReader(node, Profile())).forces
    return float(np.linalg.norm(f.force)), f.what


def test_a_counterbalance_leaves_the_frames_drive_peak_whole():
    """Audit I1: the stood-up axis' peak is m·a + friction + its 10.1N weight, 13.5N, whatever counter= is: the
    counterbalance reacts on the frame through its own anchor (it moved 13.5N to 3.51N with counter=10N)."""
    plain, _ = _up_peak(None)
    for counter in (10.1 * N, 10 * N, 50 * N):
        peak, what = _up_peak(counter)
        assert peak == pytest.approx(plain) and peak == pytest.approx(13.5, abs=0.05), (peak, plain)
        assert "its counter= relieves the screw, not the frame" in what, what


class Sideways(Stack):
    """The plate on its feet, its top pushed along the assembly's +x and down, and turned about its y, as (x, y, z)."""

    def checks(self):
        yield holds_ok(self.plate, loads=[Load(self.plate.top, (20 * N, 0 * N, -5 * N),
                                            moment=(0 * N * mm, 1000 * N * mm, 0 * N * mm), kind="short")])


class TurnedSideways(Assembly):
    def build(self):
        self.side = Sideways().at(0 * mm, 0 * mm, 0 * mm, 90 * deg)


def test_a_holds_load_as_x_y_z_is_in_its_declaring_assemblys_axes():
    """Batch 7 (audit I2, the review): holds' own (x, y, z) Load and moment are in the axes of the assembly declaring
    it, placed with it: turned 90° about z, the same check reads the same (they were read in the world's: 0mm)."""
    def read(part):
        [c] = [c for c in build(part, PETG).checks if c.name.startswith("holds")]
        return c

    flat, turned = read(Sideways()), read(TurnedSideways())
    assert flat.status == turned.status == "pass", (flat.message, turned.message)
    assert flat.measured.value > 0.01 and turned.measured.value == pytest.approx(flat.measured.value, rel=1e-6)
    assert flat.message == turned.message, (flat.message, turned.message)
