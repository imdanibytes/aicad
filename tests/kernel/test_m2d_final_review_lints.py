"""M2d final review, lints: `load-across-layers`' bridged gap bounded (B1),
`load-on-brace` on datum and frame ports (B2), `port-obstructed` silent on a
mate jointed between walls and never claiming a clear mate cuts (B3),
`allow(on=<direct child>)` covering `load-unstated` (B4), the enclosing
feature left out of `port-obstructed`'s names (B-M2) and `min_wall(t, on=X)`
failing when nothing was measured (B-M3).

Oracles are the closed-form layouts written in each docstring here."""
import pytest

from aicad import (Assembly, Box, Cylinder, Datum, Extrude, Part, Shell, Sketch, build, deg, joint, min_wall, mm)

from tests.kernel.test_m2d_lints import mounted
from tests.kernel.test_m2d_post_loop_lints import Board, Case
from tests.kernel.test_m2d_round2_lints import Cap, Tray


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


# --- B1: load-across-layers, a gap is bridged only when material closes it both ways -----------------------


class Gamma(Part):
    """A 10 x 10 x 60mm post (z 0..60), an arm on it y 0..40 at z 45..55, its end (y = 40) loaded down:
    a cantilever printed standing. `foot` adds a 10 x 40mm foot on the bed under the arm, `foot` mm tall (a C,
    a clamp); the gap between arm and foot is open at the C's mouth."""

    process = "fdm"
    foot = 0.0

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        self.arm_plane = Datum.frame(at=(0 * mm, 20 * mm, 45 * mm))
        self.arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.arm_plane), 10 * mm)
        if self.foot:
            self.foot_plane = Datum.frame(at=(0 * mm, 20 * mm, 0 * mm))
            self.foot_arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.foot_plane), self.foot * mm)
        self.port("lip", self.arm.end, load="down")


@pytest.mark.parametrize("foot, what", [(0.0, "a cantilever over air"), (5.0, "a C: a foot on the bed under the arm"),
                                        (1.0, "a 1mm skin on the bed under the arm")])
def test_a_gap_open_to_one_side_is_a_cantilever(foot, what):
    found = of(build(type("G", (Gamma,), {"foot": foot})()), "load-across-layers")
    assert [d.path for d in found] == ["g.lip"], what


class VentTub(Part):
    """A 70 x 40 x 20mm tub, 2mm walls, fifteen 2 x 8mm vent slots through its front and back walls 3mm under
    the rim, the rim loaded down: under a slot the gap is closed both ways along the wall."""

    process = "fdm"

    def build(self):
        self.body = Box(70 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        at = [((-28 + 4 * i) * mm, 3 * mm) for i in range(15)]
        self.vents = Extrude(Sketch.rect(2 * mm, 8 * mm).on(self.body.front).at_each(at), 2 * mm, cut=True)
        self.vents_back = Extrude(Sketch.rect(2 * mm, 8 * mm).on(self.body.back).at_each(at), 2 * mm, cut=True)
        self.port("rim", self.cavity.rim, load="down")


@pytest.mark.parametrize("part", [VentTub, Tray, Cap], ids=["vented tub", "tray rim", "cap datum seat"])
def test_a_bridged_slot_a_tray_rim_and_a_datum_seat_stay_silent(part):
    assert of(build(part()), "load-across-layers") == []


# --- B2: load-on-brace reads datum and frame ports ---------------------------------------------------------


class Arm(Part):
    """A 40 x 100 x 5mm arm (z 0..5); its underside given as a frame (normal -z, as round 3's shelf_bracket-2
    seats were) at `z`: 0 lies on the underside, -1 lies on no face (read by the frame's n)."""

    process = "sls"
    load = "down"
    z = 0.0

    def build(self):
        self.base = Box(40 * mm, 100 * mm, 5 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, self.z * mm), normal="-z")
        self.port("shelf", self.under, load=self.load)


@pytest.mark.parametrize("z", [0.0, -1.0], ids=["on the underside", "on no face"])
def test_a_frame_port_loaded_off_its_face_fires(z):
    (d,) = of(build(type("Arm", (Arm,), {"z": z})()), "load-on-brace")
    assert d.path == "arm.shelf"
    assert "pulls the mating part off its face (normal -z)" in d.message
    assert d.measured.value == pytest.approx(180)


@pytest.mark.parametrize("z", [0.0, -1.0], ids=["on the underside", "on no face"])
def test_a_frame_port_loaded_into_its_face_is_silent(z):
    assert of(build(type("Arm", (Arm,), {"z": z, "load": "up"})()), "load-on-brace") == []


# --- B3: port-obstructed with a mate jointed between walls --------------------------------------------------


class Cradle(Part):
    """A 60 x 30 x 3mm plate with two 3mm walls 15mm tall along its long edges (y +-12..+-15): a battery
    cradle, its seat (the plate's top) loaded down."""

    process = "fdm"

    def build(self):
        self.plate = Box(60 * mm, 30 * mm, 3 * mm)
        self.left = Extrude(Sketch.rect(60 * mm, 3 * mm).on(self.plate.top, offset=(0 * mm, -13.5 * mm)), 15 * mm)
        self.right = Extrude(Sketch.rect(60 * mm, 3 * mm).on(self.plate.top, offset=(0 * mm, 13.5 * mm)), 15 * mm)
        self.port("seat", self.plate.top, load="down")


class Battery(Part):
    """50 x 22 x 18mm: between the walls (y -11..11), 1mm clear of each; it covers 1100 of the seat's 1440mm²."""

    process = "none"

    def build(self):
        self.cell = Box(50 * mm, 22 * mm, 18 * mm)
        self.port("bottom", self.cell.bottom)


class Holder(Assembly):
    def build(self):
        self.cradle = Cradle()
        self.battery = Battery()
        joint(self.cradle.seat, self.battery.bottom)


def test_a_battery_jointed_between_its_cradles_walls_is_silent():
    assert of(build(Holder()), "port-obstructed") == []


def test_the_cradle_alone_fires_and_says_only_what_a_part_would_do():
    # nothing joined: two walls, one edge band peeled, the other counts; the message is a hypothetical
    (d,) = of(build(Cradle()), "port-obstructed")
    assert "a part joined here would cut through them" in d.message


def test_a_clear_washer_is_never_said_to_cut():
    # the washer (x 9..15, y -33..-27) clears the gusset: it covers about 1% of the face, so the whole face
    # still counts and the gusset fires, but the message must not say the washer cuts through it
    (d,) = of(build(mounted("washer")), "port-obstructed")
    assert "would cut through" in d.message and "joined here, cuts" not in d.message
    assert "mounted.washer, joined here, clears them, but a part seated on the rest of the face would cut through " \
           "them" in d.message, d.message


# --- B-M2: the feature round the whole face is not named ----------------------------------------------------


class BossCase(Part):
    """A 70 x 40 x 20mm tub (2mm Shell), four r=3.5mm bosses in its inner corners fused to the walls, its floor
    a port: the bosses stand on it, the Box the Shell hollowed does not."""

    process = "fdm"

    def build(self):
        self.body = Box(70 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        floor = self.cavity.inner(self.body.bottom)
        self.bosses = Cylinder(3.5 * mm, 8 * mm).on(floor).at_each(
            [(u, v) for u in (-29.5 * mm, 29.5 * mm) for v in (-14.5 * mm, 14.5 * mm)])
        self.port("floor", floor)


def test_the_shells_own_box_is_not_named_as_standing_on_its_floor():
    (d,) = of(build(BossCase()), "port-obstructed")
    assert "but bosses[0], bosses[1], bosses[2] and bosses[3] stand on" in d.message, d.message
    assert "body" not in d.message.split(", but ")[1].split(" stand on ")[0]


# --- B4: allow(on=<direct child>) covers load-unstated ----------------------------------------------------


@pytest.mark.parametrize("child", ["case", "pcb"])
def test_an_allow_on_either_direct_child_covers_load_unstated(child):
    class Enclosure(Assembly):
        def build(self):
            self.case = Case()
            self.pcb = Board()
            joint(self.case.board, self.pcb.mount, turn=0 * deg)
            self.allow("load-unstated", on=getattr(self, child), reason="the board weighs nothing")

    result = build(Enclosure())
    (d,) = of(result, "load-unstated")
    assert d.suppressed_reason == "the board weighs nothing"
    assert of(result, "unused-allow") == []


# --- B-M3: min_wall(t, on=X) with nothing measured fails ---------------------------------------------------


class Bossed(Part):
    """A 40 x 40 x 5mm plate with an r=4mm boss 6mm tall on top: the boss has no two opposite flat faces of
    its own (its top's opposite is the plate's bottom)."""

    process = "fdm"

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 5 * mm)
        self.boss = Cylinder(4 * mm, 6 * mm).on(self.plate.top)

    def checks(self):
        yield min_wall(2 * mm, on=self.boss)


def test_min_wall_on_a_feature_with_no_wall_of_its_own_fails():
    (check,) = build(Bossed()).checks
    assert check.status == "fail"
    assert check.measured is None
    assert check.message.startswith("nothing was measured on bossed.boss"), check.message
