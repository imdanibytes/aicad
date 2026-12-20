"""M2d final review, lints: `load-across-layers`' bridged gap bounded (B1),
`load-on-brace` on datum and frame ports (B2), `port-obstructed` silent on a
mate jointed between walls and never claiming a clear mate cuts (B3),
`allow(on=<direct child>)` covering `load-unstated` (B4), the enclosing
feature left out of `port-obstructed`'s names (B-M2) and `min_wall(t, on=X)`
failing when nothing was measured (B-M3).

Oracles are the closed-form layouts written in each docstring here."""
import pytest

from aicad import (Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Shell, Sketch, build, deg, joint, min_wall,
                   mm)

from tests.kernel.test_lints import bracket, mounted
from tests.kernel.test_post_loop_lints import Board, Case
from tests.kernel.test_load_lints import Cap, Tray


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


def _block(part, name, cx, cy, z, w, length, h):
    """A w x length x h block (x, y, z), centred on (cx, cy) in plan, from z up: an Extrude on a frame."""
    plane = Datum.frame(at=(cx * mm, cy * mm, z * mm))
    setattr(part, f"{name}_plane", plane)
    setattr(part, name, Extrude(Sketch.rect(w * mm, length * mm).on(plane), h * mm))


class FarFin(Part):
    """Round 2 of the review: the Γ (post 10 x 10 x 60, arm y 0..40 at z 45..55) on a 2mm base plate y -5..100,
    a 1mm fin 58mm tall standing at y 90, 50mm past the arm's tip; `sideways` puts the plate across x -60..60 and
    two fins at x = +-55 instead. A ray from under the arm meets a fin, but the fin stands beyond where the arm
    ends: it holds nothing."""

    process = "fdm"
    sideways = False

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        _block(self, "arm", 0, 20, 45, 10, 40, 10)
        if self.sideways:
            _block(self, "plate", 0, 20, 0, 120, 40, 2)
            _block(self, "fin_l", -55, 20, 2, 1, 40, 58)
            _block(self, "fin_r", 55, 20, 2, 1, 40, 58)
        else:
            _block(self, "plate", 0, 47.5, 0, 10, 105, 2)
            _block(self, "fin", 0, 90, 2, 10, 1, 58)
        self.port("lip", self.arm.end, load="down")


@pytest.mark.parametrize("sideways", [False, True], ids=["a fin past the tip", "fins either side"])
def test_material_beyond_the_arms_end_does_not_bridge_the_gap(sideways):
    found = of(build(type("F", (FarFin,), {"sideways": sideways})()), "load-across-layers")
    assert [d.path for d in found] == ["f.lip"]


class LongLipC(Part):
    """A C with an 80mm arm (y 0..80, z 45..55), a 5mm foot under it and a 2mm lip at its mouth (y 78..80)
    rising to z 40, 5mm short of the arm: a ray under the arm meets the lip, but the arm ends where the lip
    stands, so the lip holds nothing (with the old mid-height rays it was silent)."""

    process = "fdm"

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        _block(self, "arm", 0, 40, 45, 10, 80, 10)
        _block(self, "foot", 0, 40, 0, 10, 80, 5)
        _block(self, "mouth", 0, 79, 5, 10, 2, 35)
        self.port("lip", self.arm.end, load="down")


def test_a_long_c_with_a_lip_at_its_mouth_is_a_cantilever():
    assert [d.path for d in of(build(LongLipC()), "load-across-layers")] == ["long_lip_c.lip"]


class PadC(Part):
    """Round 3: a C-clamp, a post (10 x 10 x 60mm), a 5mm foot and a 10mm arm (z 45..55) both `length` long, and a
    2mm jaw pad hanging under the arm's tip (z 35..45), touching nothing: the arm is a cantilever. Under the arm
    a ray just under its ceiling meets the pad, but the same ray just over the foot does not: what hangs from
    the ceiling holds nothing."""

    process = "fdm"
    length = 80.0

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        _block(self, "foot", 0, self.length / 2, 0, 10, self.length, 5)
        _block(self, "arm", 0, self.length / 2, 45, 10, self.length, 10)
        _block(self, "jaw", 0, self.length - 1, 35, 10, 2, 10)
        self.port("lip", self.arm.end, load="down")


def test_a_jaw_pad_hanging_under_a_long_arms_tip_does_not_hold_it():
    assert [d.path for d in of(build(PadC()), "load-across-layers")] == ["pad_c.lip"]


class SlopedC(Part):
    """Round 3: a hook, a post, a 5mm foot and an arm (z 35..55) `length` long, its underside sloping down from
    z 45 at y 5 to z 35 at the tip (thicker at its tip): the sloped underside hangs from the arm, holding
    nothing."""

    process = "fdm"
    length = 40.0

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        _block(self, "foot", 0, self.length / 2, 0, 10, self.length, 5)
        _block(self, "arm", 0, self.length / 2, 35, 10, self.length, 20)
        self.under_plane = Datum.frame(at=(5 * mm, 0 * mm, 0 * mm), normal="+x")
        top = self.length + 1
        self.under = Extrude(Sketch.polygon(points=[(5 * mm, 34 * mm), (top * mm, 34 * mm), (top * mm, 35 * mm),
                                                    (5 * mm, 45 * mm)]).on(self.under_plane), 10 * mm, cut=True)
        self.port("lip", self.arm.end, load="down")


@pytest.mark.parametrize("length", [40.0, 80.0])
def test_an_arms_underside_sloping_down_to_its_tip_is_a_cantilever(length):
    found = of(build(type("S", (SlopedC,), {"length": length})()), "load-across-layers")
    assert [d.path for d in found] == ["s.lip"]


class SlottedWall(Part):
    """A 60 x 3 x 30mm wall (x -30..30), its top loaded down, a 10mm-wide opening cut through it 10mm deep from a
    frame at z 15, centred at x `at`: at 5 a closed slot, at 24 a slot 1mm from the wall's end (a 1mm post holds
    the layer over it), at 25 a notch open at the end (x 20..30: the layer over it is a cantilever)."""

    process = "fdm"
    at = 5.0

    def build(self):
        self.wall = Box(60 * mm, 3 * mm, 30 * mm)
        self.cut_plane = Datum.frame(at=(self.at * mm, 0 * mm, 15 * mm))
        self.opening = Extrude(Sketch.rect(10 * mm, 3 * mm).on(self.cut_plane), 10 * mm, cut=True)
        self.port("top", self.wall.top, load="down")


@pytest.mark.parametrize("at", [5.0, 24.0], ids=["a closed slot", "a slot 1mm from the end"])
def test_a_slot_in_a_wall_is_bridged(at):
    assert of(build(type("W", (SlottedWall,), {"at": at})()), "load-across-layers") == []


class RoundHoledWall(Part):
    """The 60 x 3 x 30mm wall with a round 10mm hole through it, its centre 10mm up: its ceiling is an arch,
    sloped everywhere but its crown; the layers over it are held all the same (round-2 enclosure-2's arched
    USB opening and pointed vents)."""

    process = "fdm"

    def build(self):
        self.wall = Box(60 * mm, 3 * mm, 30 * mm)
        self.hole = Holes(10 * mm, at=[(0 * mm, -5 * mm)]).through(self.wall.front)
        self.port("top", self.wall.top, load="down")


def test_an_arched_opening_is_bridged():
    assert of(build(RoundHoledWall()), "load-across-layers") == []


def test_a_notch_open_at_the_walls_end_is_not():
    assert [d.path for d in of(build(type("W", (SlottedWall,), {"at": 25.0})()), "load-across-layers")] == ["w.top"]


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


class Plank(Part):
    """A `w` x `length` x 18mm board, its underside a port."""

    process = "sls"
    w = 40.0
    length = 50.0

    def build(self):
        self.board = Box(self.w * mm, self.length * mm, 18 * mm)
        self.port("under", self.board.bottom)


class FarBrace(Part):
    """The bracket's 40 x 100mm arm (x -20..20, y -50..50) and its upright (y 45..50), with a 5mm brace under the
    far half only: from the far edge (y -50, 20mm tall) down to the arm at y -5."""

    process = "sls"

    def build(self):
        self.shelf = Extrude(Sketch.rect(40 * mm, 100 * mm), 5 * mm)
        self.upright = Extrude(Sketch.rect(40 * mm, 5 * mm).on(self.shelf.end, offset=(0 * mm, 47.5 * mm)), 75 * mm)
        self.brace_plane = Datum.frame(at=(-2.5 * mm, 0 * mm, 0 * mm), normal="+x")
        self.brace = Extrude(Sketch.polygon(points=[(-50 * mm, 25 * mm), (-50 * mm, 5 * mm), (-5 * mm, 5 * mm)])
                             .on(self.brace_plane), 5 * mm)
        self.port("seat", self.shelf.end)


def test_a_mate_holding_most_of_the_face_is_read_only_under_it_so_a_brace_beside_it_is_silent():
    """Round 2, a documented limit (spec carry-over, M8a): a 40 x 50mm shelf jointed on the arm's near half
    (y -5..45) covers more than half the bare face, so only what stands under it counts; the brace under the far
    half, which a shelf over the whole arm would cut, is not read. Alone, the arm fires."""

    class Held(Assembly):
        def build(self):
            self.arm = FarBrace()
            self.shelf = Plank()
            joint(self.arm.seat, self.shelf.under, offset=(0 * mm, 20 * mm, 0 * mm))

    assert of(build(Held()), "port-obstructed") == []
    assert len(of(build(FarBrace()), "port-obstructed")) == 1


def test_a_held_faces_share_is_of_what_it_names():
    """Round 2: a 40 x 50mm shelf on the bracket arm's far half (y -50..0) cuts the gusset only; the message names
    the gusset alone, and its share is the gusset's: 5 x 76mm of the 40 x 100mm arm, 9.5%."""

    class Far(Assembly):
        def build(self):
            self.bracket = bracket()
            self.shelf = Plank()
            joint(self.bracket.seat, self.shelf.under, offset=(0 * mm, -25 * mm, 0 * mm))

    (d,) = of(build(Far()), "port-obstructed")
    assert "but gusset stands on 9.5% of it: far.shelf, joined here, cuts through it" in d.message, d.message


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
    """A 40 x 40 x 5mm plate with an r=4mm boss 6mm tall on top and a 3mm hole through both: the hole has no wall
    of its own (every wall round it runs from its bore to the plate's or the boss's faces)."""

    process = "fdm"

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 5 * mm)
        self.boss = Cylinder(4 * mm, 6 * mm).on(self.plate.top)
        self.hole = Holes(3 * mm, at=[(0 * mm, 0 * mm)]).through(self.boss.top)

    def checks(self):
        yield min_wall(2 * mm, on=self.hole)


def test_min_wall_on_a_feature_with_no_wall_of_its_own_fails():
    (check,) = build(Bossed()).checks
    assert check.status == "fail"
    assert check.measured is None
    assert check.message.startswith("nothing was measured on bossed.hole"), check.message


class Pin(Part):
    """A plain r=4mm boss on a plate: no two flat faces of its own face away from each other, but its round side
    does, across its diameter."""

    process = "fdm"

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 5 * mm)
        self.boss = Cylinder(4 * mm, 6 * mm).on(self.plate.top)

    def checks(self):
        yield min_wall(2 * mm, on=self.boss)


def test_min_wall_on_a_round_boss_reads_its_diameter():
    (check,) = build(Pin()).checks
    assert check.status == "pass" and check.measured == pytest.approx(8 * mm), check.message
