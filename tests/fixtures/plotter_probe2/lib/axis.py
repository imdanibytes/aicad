"""The belt-driven axes of the pen plotter (parts/plotter.py places one of each): a NEMA 17 and a 20T pulley, a 20T
idler on a locked tensioner, an open GT2 6mm belt clamped in a carriage that runs on two 8mm rods and four LM8UU.
`PenAxis` (X) carries the pen on an SG90 lift; `BedAxis` (Y) carries the paper bed on a deck. aicad's checks name only an
assembly's direct children, so an axis is built INTO the plotter's assembly (BeltAxis.build(root), its parts named
<axis>_<part>), not placed as a child assembly. Layout of one axis in its own frame: x along it, z up, the paper's
level at z 0 for the pen axis, the rods at y +-20, z 25, the belt's plane at z 57. Built from aicad's own
examples/plotter_axis (read because building-mechanisms points to it), re-sized: travel, a drop to the base, a
tall tower of a plate on two posts, a Ø19 pen sleeve for pens 8 to 12mm, feet screwed from above.

Intake (given by the brief): a 2-axis pen plotter, an A4 sheet (drawing area at least 200 x 280mm), PETG on a
0.4mm nozzle (220 x 220 x 250 bed), two NEMA 17 steppers on GT2 belts with 20T pulleys, 8mm rods and LM8UU, an SG90
pen lift of 3 to 5mm for a Ø8 to 12mm pen, tensionable belts, every screw reachable. Assumed: 200mm/s and
2000mm/s² (typical of hobby plotters), a 17g pen, NEMA 17-40 motors, ASA beside the motors (they run at about
50C), M3 heat-set inserts, a plywood base.

Options: see parts/plotter.py (kinematics); belt vs lead screw (belt: the axes are horizontal and long); open
belt clamped in the carriage vs a closed loop (open: Gates' reciprocating carriage drive)."""
import math
from dataclasses import dataclass

from aicad import (M2, M3, M3_FLAT, M3_HEATSET, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose,
                   Sketch, deg, hole, joint, min_wall, mm, no_interference, reach, s, screw_fits, xyz)
from aicad.cards import nema_motor
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits import mech
from aicad.kits.mech import LM8UU, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn
from aicad.parts import set_screw

MOTOR = nema_motor.face(17)
PLANE = 57 * mm  # the belt's plane: the pulley 3mm up its shaft, its hub's grub screws clear of the motor bridge
R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y, where the carriage's clamps hold it
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line
ROD_Y, ROD_Z = 20 * mm, 25 * mm  # the rods' axes: y +-20, z 25
FOOT_T = 8 * mm  # the towers' feet and toes
SLIDER_Z = PLANE - 4.25 * mm - 10 * mm  # the slider's underside: the idler on its 10mm top, its belt port on PLANE
TOWER_TOP = PLANE + 3.5 * mm  # the carriage tower's top (the clamp slots open here)


@dataclass(frozen=True)
class Geo:
    """One axis's layout: half its travel, and how far below its z 0 the base's top lies (drop)."""

    half: float  # mm: the carriage origin travels -half to +half
    drop: float = 0.0  # mm

    @property
    def end_x(self) -> Length:  # the end blocks' inner faces: travel + the carriage's half + 10mm
        return (self.half + 40) * mm

    @property
    def motor_x(self) -> Length:
        return -(self.half + 95) * mm

    @property
    def idler_x(self) -> Length:
        return (self.half + 90) * mm

    @property
    def rod_len(self) -> Length:
        return (2 * (self.half + 40) + 44) * mm

    @property
    def tall(self) -> bool:
        return self.drop > 0

    @property
    def bridge_screws(self):  # a low bridge's four screws, through its plate and legs, in its own frame
        return [(x * mm, y * mm) for x in (-29, 29) for y in (-15, 15)]

    @property
    def mount_screws(self):  # the idler mount's four screws, in its own frame
        y = 35 if self.tall else 20
        return [(3 * mm + x, s * y * mm) for x in (-20 * mm, 20 * mm) for s in (-1, 1)]

    @property
    def dz(self) -> Length:
        return self.drop * mm


class Axis:
    """A mixin: the part classes read the axis's layout from `geo`."""

    geo = Geo(60)


class EndBlock(Axis, Part):
    """A 20 x 70mm post holding the rods' ends in slide bores (floating), on a 58 x 70 x 8mm foot, running toward the carriage (clear of the motor bridge and the idler mount), with four M3
    counterbored down through it into the base's T-nuts; printed on its foot."""

    process = "fdm"
    fixed = False
    inward = 1  # which way its foot runs: toward the carriage (+x for the left block, -x for the right one)

    def build(self):
        dz = self.geo.dz
        i = self.inward
        self.block = Box(20 * mm, 70 * mm, 40 * mm + dz).at(0 * mm, 0 * mm, -dz)
        self.foot = Box(58 * mm, 70 * mm, FOOT_T).at(i * 19 * mm, 0 * mm, -dz)
        front = "press" if self.fixed else "slide"
        self.front_bore = Holes(hole.bore(8 * mm, fit=front), at=[xyz(y=-ROD_Y, z=ROD_Z)]).through(self.block.left)
        self.back_bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=ROD_Y, z=ROD_Z)]).through(self.block.left)
        self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=i * x, y=y) for x in (25 * mm, 39 * mm)
                                                                             for y in (-29 * mm, 29 * mm)]
                                 ).through(self.foot_top)

    def checks(self):
        yield min_wall()


class RightEnd(EndBlock):
    """The right block: its foot runs toward the carriage, so the other way."""

    inward = -1


class FixedEnd(EndBlock):
    """The front rod pressed (fixed), the back rod sliding (floating), so the pair never binds."""

    fixed = True


class MotorBridge(Axis, Part):
    """The motor's bridge (ASA beside the motor, printed on its side so its legs bend in their layers): a 5mm plate at
    z 42 to 47 on two 12mm legs at x +-29, made to the nema_motor card (the pilot through, a slide bore; four M3 in
    plain clearance holes from the top into the motor's threads, their heads on the plate); a toe 8mm thick under each
    leg, a counterbored M3 each side of it down into the base's T-nuts; its inner leg bears on the rods' ends. Its
    origin on the motor's axis."""

    process = "fdm"
    material = "asa"
    print_direction = (0, 1, 0)

    def build(self):
        dz = self.geo.dz
        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.legs = Box(12 * mm, 50 * mm, 42 * mm + dz).at_each([Pose(x, 0 * mm, -dz) for x in (-29 * mm, 29 * mm)])
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.port("sole_a", self.legs[0].bottom)  # where its four screws hold it to the base
        self.port("sole_b", self.legs[1].bottom)
        # a low tower: its four screws run down through the plate and the legs (M3x50), clear of the pulley
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"),
                                 at=[xyz(x=x, y=y) for x, y in self.geo.bridge_screws]).through(self.plate.top)
        self.allow("potential-overhang", on=self.foot_screws,
                   reason="a counterbore's floor on the side print: a 6.2mm round bridge, under 10mm")

    def checks(self):
        yield min_wall()


class BridgePlate(Axis, Part):
    """The motor's plate for a tall tower (ASA beside the motor, printed flat): 70 x 50 x 5mm at z 42 to 47, made to
    the nema_motor card (the pilot through, a slide bore; four M3 in plain clearance holes from the top into the
    motor's threads), and four counterbored M3 into the inserts in the two posts' tops. Its origin on the motor's
    axis."""

    process = "fdm"
    material = "asa"

    def build(self):
        self.plate = Box(70 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in MOTOR.pattern()]).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.post_screws_a = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=-29 * mm, y=y) for y in (-15 * mm, 15 * mm)]
                                   ).through(self.plate.top)
        self.post_screws_b = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=29 * mm, y=y) for y in (-15 * mm, 15 * mm)]
                                   ).through(self.plate.top)

    def checks(self):
        yield min_wall()


class BridgePost(Axis, Part):
    """One of the motor plate's two posts for a tall tower (ASA, printed upright on its toe): 12 x 50mm, up to the
    plate's underside at z 42, two M3 inserts in its top for the plate, a toe 8mm thick under it with two
    counterbored M3 down into the base's T-nuts. The inner post's toe is longer so its screws clear the end block."""

    process = "fdm"
    material = "asa"
    toe = 90  # mm, along y
    screw_y = 35  # mm

    def build(self):
        dz = self.geo.dz
        self.post = Box(12 * mm, 50 * mm, 42 * mm + dz).at(0 * mm, 0 * mm, -dz)
        self.toes = Box(12 * mm, self.toe * mm, FOOT_T).at(0 * mm, 0 * mm, -dz)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y) for y in (-15 * mm, 15 * mm)]
                             ).through(self.post.top)
        self.toe_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"),
                                 at=[xyz(x=0 * mm, y=y) for y in (-self.screw_y * mm, self.screw_y * mm)]
                                 ).through(self.toe_top)
        self.port("sole", self.toes.bottom)

    def checks(self):
        yield min_wall()


class PostA(BridgePost):
    """The outer post (away from the rods)."""


class PostB(BridgePost):
    """The inner post, the rods' ends bear on its face."""

    toe = 112
    screw_y = 48


class IdlerMount(Axis, Part):
    """The idler's mount: a pedestal up to the slider (50mm wide, so the rods' ends bear on it), two rails the slider
    runs between (0.2mm a side) and a 6mm lug 7mm past the slider's end, the M3 pull screw through it; an 8mm foot
    90mm wide under it, four counterbored M3 down into the base's T-nuts; its origin under the idler's axis."""

    process = "fdm"

    def build(self):
        dz = self.geo.dz
        self.pedestal = Box(58 * mm, 50 * mm, SLIDER_Z + dz).at(3 * mm, 0 * mm, -dz)
        self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each([Pose(0 * mm, y, SLIDER_Z) for y in (-12.5 * mm,
                                                                                                12.5 * mm)])
        self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, SLIDER_Z)
        self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.lug.right)
        if self.geo.tall:  # a tall tower: an 8mm foot 90mm wide, the screws counterbored down through it
            self.foot = Box(58 * mm, 90 * mm, FOOT_T).at(3 * mm, 0 * mm, -dz)
            self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, -dz + FOOT_T), normal="+z")
        else:  # a low block: its four screws run down through the pedestal itself (M3x45), clear of the slider
            self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, SLIDER_Z), normal="+z")
        self.port("sole", self.pedestal.bottom)  # where its four screws hold it to the base
        self.foot_screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=y) for x, y in self.geo.mount_screws]
                                 ).through(self.foot_top)

    def checks(self):
        yield min_wall()


class IdlerSlider(Axis, Part):
    """The idler's slider, 36 x 20 x 10mm under the idler: an M3 nut captive in it (dropped in from the top), 3mm in
    from its +x end, the pull screw's bore running on to 14mm (an M3x20 pull screw's tip stays short of the idler's axle insert); an M3
    heat-set insert in its top for the idler's axle."""

    process = "fdm"

    def build(self):
        self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, SLIDER_Z)
        self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 14 * mm,
                         at=[xyz(y=0 * mm, z=SLIDER_Z + 5 * mm)]).through(self.body.right)
        # the idler's axle: an M3 down through its 3mm bore into a heat-set insert in the slider's top
        self.axle = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    def checks(self):
        yield min_wall()


class Carriage(Axis, Part):
    """The carriage (60 x 60 x 24mm, z 13 to 37, printed on its -x end), its origin on the axis at x = travel: four
    LM8UU in shouldered press pockets, two from each end on each rod; a clamp tower on its top (z 37 to the belt's
    plane + 3.5) with two printed tooth clamps."""

    process = "fdm"
    print_direction = (1, 0, 0)
    tower_len = 60
    tower_w = 15

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        rods = [xyz(y=-ROD_Y, z=ROD_Z), xyz(y=ROD_Y, z=ROD_Z)]
        self.left_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                  at=rods).through(self.body.left)
        self.right_pockets = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 31 * mm,
                                   at=rods).through(self.body.right)
        self.tower = Box(self.tower_len * mm, self.tower_w * mm, TOWER_TOP - 37 * mm).at(0 * mm, R, 37 * mm)
        self.slot_a = Holes(mech.belt_clamp(), at=[xyz(x=-12 * mm, y=R - OFF)]).through(self.tower.top)
        self.slot_b = Holes(mech.belt_clamp(), at=[xyz(x=12 * mm, y=R - OFF)]).through(self.tower.top)
        self.allow("potential-overhang", on=self.left_pockets,
                   reason="the lip in each pocket that opens on the bed: a 1.7mm ring")
        for slot in (self.slot_a, self.slot_b):
            self.allow("potential-overhang", on=slot,
                       reason="the slot's far end and its ridges' faces: 1.7mm and 0.75mm bridges")
        self.port("clamp_a", self.slot_a)
        self.port("clamp_b", self.slot_b)
        self.extra()

    def extra(self):
        pass

    def checks(self):
        yield min_wall()


# ---------------------------------------------------------------------------------------------------------------
# The pen axis: the carriage carries a pen sleeve and an SG90 pen lift.

SERVO = (-25 * mm, 32 * mm, 46 * mm)  # the SG90's shaft axis, on the carriage at travel 0: x along it
PEN = (16 * mm, 40 * mm)  # the pen's axis on the carriage at travel 0
SLEEVE_R = 9.5 * mm  # the sleeve's tube: Ø19, a Ø12.4 bore for pens 8 to 12mm
PEN_BORE = 12.2 * mm


class PenCarriage(Carriage):
    """The pen axis's carriage: on its +y side an ear with the pen sleeve's slide bore and, on top, the SG90's pocket
    (the servo laid along +x, its tabs on the pocket's face, two M2 into pilots)."""

    def extra(self):
        px, py = PEN
        _, sy, sz = SERVO
        self.ear = Box(60 * mm, 30 * mm, 24 * mm).at(0 * mm, 45 * mm, 13 * mm)
        self.sleeve_bore = Holes(hole.bore(2 * SLEEVE_R, fit="slide"), at=[xyz(x=px, y=py)]).through(self.ear.top)
        mid = sy + 5.45 * mm  # the servo's body centre along y: its shaft 5.9mm from one end of 22.7mm
        self.servo_block = Box(22 * mm, 36 * mm, 19 * mm).at(-19 * mm, 38 * mm, 37 * mm)
        mouth = Sketch.rect(23.3 * mm, 12.8 * mm).on(self.servo_block.right, offset=xyz(y=mid, z=sz))
        self.servo_pocket = Extrude(mouth, 17.5 * mm, cut=True)  # the body, 0.3mm clear all round
        tabs = [xyz(y=mid - 13.55 * mm, z=sz), xyz(y=mid + 13.55 * mm, z=sz)]  # the tab holes, 27.1mm apart
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 6 * mm, at=tabs).through(self.servo_block.right)
        self.allow("thin-wall", on=self.servo_pilots, with_=self.servo_pocket, reason=_PILOTS)

    def checks(self):
        yield from super().checks()
        yield min_wall(1 * mm, on=[self.servo_pilots, self.servo_pocket])  # _PILOTS


# the tab's M2 pilots sit 1.1mm from the servo pocket's ends, as the plotter example's do (examples/plotter/lib/axis.py)
_PILOTS = "the servo tab's pilots 1.1mm from the pocket: the M2 forming screw's 1mm pilot wall (EJOT)"


class PenSleeve(Axis, Part):
    """The pen's sleeve (printed on its top): a Ø19 tube in the carriage's slide bore, a Ø12.2 bore for the pen held
    by two M3 grub screws on one side (the pen pressed to the far wall: Ø8 to 12 pens); a collar out over the horn's
    arm, 0.9mm above it when the arm lies level."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        px, py = PEN
        sx, sy, sz = SERVO
        top = sz + 7 * mm
        self.tube = Cylinder(SLEEVE_R, top - 15 * mm).at(px, py, 15 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(sx + 32 * mm, sy + 8 * mm, sz + 3 * mm)
        self.bore = Holes(hole.bore(PEN_BORE, fit="slide")).through(self.tube.top)
        bx = px + SLEEVE_R
        self.boss = Box(6 * mm, 7 * mm, top - 38 * mm).at(bx, py, 38 * mm)
        self.grub_a_frame = Datum.frame(at=(bx + 3 * mm, py, 42 * mm), normal="+x")
        self.grub_b_frame = Datum.frame(at=(bx + 3 * mm, py, 49 * mm), normal="+x")
        self.grub_a_hole = Holes(hole.pilot(M3, kind="forming"), 7 * mm).through(self.grub_a_frame)
        self.grub_b_hole = Holes(hole.pilot(M3, kind="forming"), 7 * mm).through(self.grub_b_frame)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(M3))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


class Pen(Part):
    """A Ø12 x 130mm pen (assumed: plotters take 8 to 12mm pens; the largest, its tip 0.5mm over the paper)."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(6 * mm, 130 * mm).at(PEN[0], PEN[1], 0.5 * mm)


# ---------------------------------------------------------------------------------------------------------------
# The bed axis: the carriage carries a deck, and on it the paper bed.

DECK_Z = TOWER_TOP  # the deck's underside, on the tower's top
DECK_T = 8 * mm
BED_T = 4 * mm  # the paper bed: 4mm hardboard, bought, cut to size
BED_Z = DECK_Z + DECK_T  # the bed's underside; the paper's level is BED_Z + BED_T
PAPER_Z = BED_Z + BED_T
TOWER_X = 25 * mm  # the deck screws into the tower: x +-25 (the tower is 60mm long, its slots end at +-20)
DECK_L, DECK_W = 80 * mm, 200 * mm
BED_L, BED_W = 300 * mm, 220 * mm


class BedCarriage(Carriage):
    """The bed axis's carriage: two M3 inserts in the tower's top for the deck (x +-26, 6mm past the slots' ends)."""

    tower_w = 16  # 8mm round an M3 insert's 4.2mm hole, its teardrop point included

    def extra(self):
        self.deck_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]
                                  ).through(self.tower.top)


class Deck(Part):
    """The bed's deck (printed flat): 80 x 200 x 8mm on the carriage's tower, two M3 counterbored down into the
    tower's inserts (covering the belt's clamps once the belt is in), four M3 inserts at its corners for the bed."""

    process = "fdm"

    def build(self):
        self.plate = Box(DECK_L, DECK_W, DECK_T).at(0 * mm, 0 * mm, DECK_Z)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]
                            ).through(self.plate.top)
        self.corner_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=y) for x in (-30 * mm, 30 * mm)
                                                                 for y in (-90 * mm, 90 * mm)]).through(self.plate.top)

    def checks(self):
        yield min_wall()


class Bed(Part):
    """The paper bed: 300 x 220 x 4mm hardboard (bought, cut to size) on the deck, four M3 flat heads at the deck's
    corner inserts, two 12mm access holes over the deck's screws; the paper (A4, 297 x 210) lies on it."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(BED_L, BED_W, BED_T).at(0 * mm, 0 * mm, BED_Z)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[xyz(x=x, y=y) for x in (-30 * mm, 30 * mm)
                                                                           for y in (-90 * mm, 90 * mm)]
                            ).through(self.board.top)
        self.access = Holes(12 * mm, at=[xyz(x=x, y=R) for x in (-TOWER_X, TOWER_X)]).through(self.board.top)
        self.paper_plane = Datum.frame(at=(0 * mm, 0 * mm, PAPER_Z), normal="+z")



# ---------------------------------------------------------------------------------------------------------------
# The two axes' layouts. aicad's checks name only an assembly's direct children, so both axes are built into ONE
# flat assembly (the plotter), each part named <axis>_<part>; Place maps an axis's own frame (x along it) into the
# world.

X_GEO = Geo(105, drop=PAPER_Z.value)  # the pen axis: +-105mm (210mm of paper width), standing on the base
Y_GEO = Geo(145)  # the bed axis: +-145mm (290mm of paper length)


class XEnd(RightEnd):
    geo = X_GEO


class XFixedEnd(FixedEnd):
    geo = X_GEO


class XBridge(BridgePlate):
    geo = X_GEO


class XPostA(PostA):
    geo = X_GEO


class XPostB(PostB):
    geo = X_GEO


class XMount(IdlerMount):
    geo = X_GEO


class YEnd(RightEnd):
    geo = Y_GEO


class YFixedEnd(FixedEnd):
    geo = Y_GEO


class YBridge(MotorBridge):
    geo = Y_GEO


class YMount(IdlerMount):
    geo = Y_GEO


class Place:
    """An axis's frame in the world: origin (ox, oy, oz), turned a quarter (90deg about z) or not."""

    def __init__(self, ox, oy, oz, quarter=False):
        self.ox, self.oy, self.oz, self.quarter = ox, oy, oz, quarter

    def xy(self, x, y):
        return (self.ox - y, self.oy + x) if self.quarter else (self.ox + x, self.oy + y)

    def axis(self):
        return "+y" if self.quarter else "+x"

    def at(self, part, x, y, z, axis=None, **kw):
        wx, wy = self.xy(x, y)
        if axis == "+x":
            axis = self.axis()
        elif axis is None and self.quarter:
            kw["turn"] = 90 * deg
        if axis is not None:
            kw["axis"] = axis
        return part.at(wx, wy, z + self.oz, **kw)

    def pose(self, x, y, z):
        wx, wy = self.xy(x, y)
        return Pose(wx, wy, z + self.oz, 90 * deg) if self.quarter else Pose(wx, wy, z + self.oz)

    def point(self, x, y):
        return self.xy(x, y)


class BeltAxis:
    """One belt axis built into `root`: the rods in two end blocks, the motor on its bridge outboard of one, the idler on
    its tensioner outboard of the other, the belt clamped in the carriage. Subclasses say which parts and what the
    carriage carries. Its parts are root.<name>_<part>; here too, as self.<part>."""

    geo = Geo(60)
    End, FixedEnd, Bridge, Mount, Carr = EndBlock, FixedEnd, MotorBridge, IdlerMount, Carriage
    PostA, PostB = None, None  # a tall tower's motor plate stands on two posts

    def __init__(self, root, name, place, travel):
        self.root, self.name, self.p, self.travel = root, name, place, travel
        self.build()

    def put(self, key, node):
        setattr(self.root, f"{self.name}_{key}", node)
        setattr(self, key, node)
        return node

    def build(self):
        g, p = self.geo, self.p
        e = g.end_x
        zero = 0 * mm
        self.put("left_end", p.at(self.FixedEnd(), -e - 10 * mm, zero, zero))
        self.put("right_end", p.at(self.End(), e + 10 * mm, zero, zero))
        rods = Rod(8 * mm, length=g.rod_len).at(0 * mm, 0 * mm, 0 * mm, axis=p.axis()).at_each(
            [p.pose(-e - 20 * mm, y, ROD_Z) for y in (-ROD_Y, ROD_Y)])
        self.put("rods", rods)
        self.put("bridge", p.at(self.Bridge(), g.motor_x, zero, zero))
        if g.tall:
            self.put("post_a", p.at(self.PostA(), g.motor_x - 29 * mm, zero, zero))
            self.put("post_b", p.at(self.PostB(), g.motor_x + 29 * mm, zero, zero))
        self.put("motor", Nema(17, 40 * mm))
        joint(self.bridge.motor, self.motor.face)
        self.put("pulley", Pulley(20))
        joint(self.motor.shaft, self.pulley.bore, offset=(0 * mm, 0 * mm, 3 * mm), turn=180 * deg)
        self.put("mount", p.at(self.Mount(), g.idler_x, zero, zero))
        self.put("slider", p.at(IdlerSlider(), g.idler_x, zero, zero))
        self.put("idler", p.at(Idler(20), g.idler_x, zero, SLIDER_Z + 10 * mm))
        self.tension = mech.Slide(self.slider, along=p.axis(), range=(-6 * mm, 6 * mm), at=0 * mm,
                                  carried=[self.idler])
        t = self.travel
        self.put("carriage", p.at(self.Carr(), t, zero, zero))
        bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis=p.axis()).at_each(
            [p.pose(t + x, y, ROD_Z) for x in (-30 * mm, 6 * mm) for y in (-ROD_Y, ROD_Y)])
        self.put("bearings", bearings)
        self.put("belt", mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                   ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tension))
        self.extras()

    def extras(self):
        pass

    def carried(self):
        return [self.bearings]

    def slide(self):
        g = self.geo
        return mech.Slide(self.carriage, along=self.p.axis(), range=(-g.half * mm, g.half * mm), at=self.travel,
                          carried=self.carried(), rides=[self.rods])

    def mech_checks(self, root, accel=2000 * mm / s**2, speed=200 * mm / s):
        """The axis's own checks, run from the root assembly (so the sweeps meet the whole machine)."""
        x = self.slide()
        yield from mech.belt_ok(self.belt, slide=x)
        yield mech.turns_ok(root, x)  # the axis alone over its whole stroke, the belt re-solved at every step
        yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, x)]), accel=accel, speed=speed)
        yield mech.sag_ok(self.rods[0], x)
        yield mech.sag_ok(self.rods[1], x)
        yield screw_fits(M3, 8 * mm, through=self.bridge.screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 20 * mm, through=self.mount.pull, into=self.slider.nut)
        yield reach(self.bridge.screws)
        yield reach(self.mount.pull)
        yield reach([self.pulley.grub_a, self.pulley.grub_b])
        yield no_interference(self.motor, self.bridge)
        yield no_interference(self.slider, self.mount)


class PenAxis(BeltAxis):
    """The pen axis (X): the carriage carries the SG90 pen lift, the sleeve and the pen."""

    geo = X_GEO
    End, FixedEnd, Bridge, Mount, Carr = XEnd, XFixedEnd, XBridge, XMount, PenCarriage
    PostA, PostB = XPostA, XPostB

    def __init__(self, root, name, place, travel, lift):
        self.lift = lift
        super().__init__(root, name, place, travel)

    def extras(self):
        t, p = self.travel, self.p
        sx, sy, sz = SERVO
        self.put("servo", p.at(Servo("SG90"), t + sx, sy, sz, axis="+x"))
        self.put("horn", ServoHorn("SG90", "single"))
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.put("sleeve", p.at(PenSleeve(), t, 0 * mm, self.raised()))
        self.put("pen", p.at(Pen(), t, 0 * mm, self.raised()))

    def raised(self) -> Length:
        """How far the horn's arm, at `lift`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
        collar's underside, 3mm over the axis."""
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm

    def carried(self):
        return [self.bearings, self.servo, self.horn, self.sleeve, self.pen]

    def lift_slides(self):
        swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                           rides=[self.servo])
        pen = mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.pen], stop=-self.raised())
        return swing, pen

    def mech_checks(self, root, **kw):
        yield from super().mech_checks(root, **kw)
        swing, pen = self.lift_slides()
        yield mech.turns_ok(root, [swing, pen])
        yield mech.lifts_ok(self.servo, pen)
        yield screw_fits(M2, 8 * mm, through=self.servo.tab_holes, into=self.carriage.servo_pilots)
        x = self.slide()
        yield reach(self.servo.tab_holes, at=x.to(0 * mm))
        yield reach([self.sleeve.grub_a, self.sleeve.grub_b], at=x.to(0 * mm))
        yield no_interference(self.servo, self.carriage)
        yield no_interference(self.sleeve, self.carriage)


class BedAxis(BeltAxis):
    """The bed axis (Y): the carriage carries the deck and the paper bed."""

    geo = Y_GEO
    End, FixedEnd, Bridge, Mount, Carr = YEnd, YFixedEnd, YBridge, YMount, BedCarriage

    def extras(self):
        t, p = self.travel, self.p
        zero = 0 * mm
        self.put("deck", p.at(Deck(), t, zero, zero))
        self.put("bed", p.at(Bed(), t, zero, zero))

    def carried(self):
        return [self.bearings, self.deck, self.bed]

    def mech_checks(self, root, **kw):
        yield from super().mech_checks(root, **kw)
        yield screw_fits(M3, 10 * mm, through=self.deck.screws, into=self.carriage.deck_inserts)
        away = self.slide().to(120 * mm)  # the bed run out from under the pen axis, whose gantry covers y -70 to 20
        yield reach(self.deck.screws, at=away)
        yield reach(self.bed.screws, at=away)
        yield no_interference(self.deck, self.carriage)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.bed.screws, into=self.deck.corner_inserts)
