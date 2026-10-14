"""One ball-screw axis of the router (parts/router.py), built once in its own frame and placed three times: the table
(Y), the gantry's X and the Z on X's plate.

Stage frame: the travel along +x; z = 0 the plane the two MGN12 rails stand on (the ribs' top face); +z out of the bed
toward the moving plate; the motor at the +x end. The bed is one machined 6061 piece, a floor and two ribs, the trench
between the ribs the screw's; the moving plate rides on four MGN12H carriages (two a rail) and has a boss under it,
the SFU1204's DIN 69051 nut in the boss's -x face (its six M4 driven along the screw from the BF10's side); the screw
lies in the trench on a BK10 (fixed, at the motor) and a BF10 (supported), each bolted to the trench's floor with M6
from above; a Misumi 25mm slit coupler (2N·m) joins its 8mm journal to a NEMA 23's 6.35mm shaft, the motor on a plate
bolted to the bed's end.

Layout along the travel (mm, the plate's position on the stroke's scale): the BK10's centre at stroke/2 + 35, so the
boss and the nut's body stop 2.5mm short of its collar at the stroke's end (Y's further out: its carriages). Read off
the placed parts (`aicad measure parts/router.py "x.bk.axis" "x.screw.motor_tip" "x.motor.face" "x.coupler.set_a"
"x.bf.axis"`): the screw's motor tip 36.5 past the BK10's centre (its collar 17.5 back, its journals 39 + 15 on), the
motor's face 59.7 past it (the coupler's two seats 1mm apart, the 23HS22's boss and shaft 22.2), the coupler's
motor-side clamp screw 11.45 short of the motor's face, the BF10's centre on the screw's floating tip, the screw's
length back from its motor tip. `aicad build lib/stage.py` builds one axis alone.
"""
from aicad import *
from aicad import hole
from aicad.cards import nema_motor
from aicad.kits import mech
from aicad.parts import MGN12, BallNut, BallScrew, Carriage, Coupler, EndSupport, Nema, Rail, screw_data

from lib.switches import SW_HOLES, SWITCH_Z, LimitDog, LimitSwitch

BK, BF, NUT = screw_data.BK10, screw_data.BF10, screw_data.NUT_1204

# --- the stage's cross-section (stage frame, mm) ---
RIB_W = 28 * mm             # a rib: an MGN12 (12mm) and its counterbored screws' heads, 8mm each side
TRENCH_DEPTH = 39 * mm      # the BK10's and BF10's height (THK's H): on the trench's floor, tops on the rails' plane
FLOOR = 14 * mm             # the floor under the trench: the supports' M6 taps 12 deep in it
MOUNT_RECESS = 2.5 * mm     # the floor's M5 counterbored 7.5 deep (an M5 head's 5mm and this): 6.5mm of floor under
                            # the head, so a stock M5x12 engages 5.5mm whether the bed sits on a plate's tap or on a
                            # 6mm T-nut in a 20-series slot (5.8mm of thread); at 5.2 deep no stock M5 fits a T-nut
DEPTH = TRENCH_DEPTH + FLOOR
AXIS_Z = BK.centre_h - TRENCH_DEPTH   # the screw's axis, 17mm under the rails' plane (THK's h1, 22mm, over the floor)
CARRIAGE_TOP = 13 * mm      # MGN12H: its top over the rail's base (aicad catalog mgn12h)
PLATE_T = 12 * mm           # the moving plate
TOP = CARRIAGE_TOP + PLATE_T
BOSS_X = 30 * mm            # the nut boss along the travel: the nut's 30mm body behind its flange runs through it
BOSS_Y = 44 * mm            # across: the nut's Ø40 flange and its M4 on a Ø32 circle
BOSS_H = 50 * mm            # from the plate's underside down to z = -37, 2mm over the trench's floor
NUT_BORE = 24 * mm          # the nut's body (DIN 69051 D, aicad catalog sfu1204)
COUPLER_TURN = -90 * deg    # the coupler's clamp screws face +z, out of the open trench
BK_SETBACK = 35 * mm        # the BK10's centre past the stroke's end
SCREW_TIP = 36.5 * mm       # the screw's motor tip past the BK10's centre (measured, see the docstring)
MOTOR_FACE = 59.7 * mm      # the motor's flange face past the BK10's centre (measured)
SET_SCREW = 11.45 * mm      # the coupler's motor-side clamp screw short of the motor's face (measured): inside the
                            # motor plate's first millimetre, so the plate has a Ø8 channel down to it from its top
MOTOR = nema_motor.face(23)  # the NEMA 23's face: its 38.1mm pilot, its four holes on a 47.14mm square


class Bed(Part):
    """The stage's bed: a floor (14) and two ribs (28 wide), 6061, milled from a plate in two setups (rail plane up,
    then the end face); the trench between the ribs the screw's. Holes: the rails' M3 taps in the rib tops, the BK10's
    four and the BF10's two M6 taps in the trench's floor, the motor plate's M5 taps in its end face, and with
    `mount_x` its floor's M5 down into what carries it, counterbored 7.5mm (`MOUNT_RECESS`): an M5x12 into a plate's
    tap or a T-nut in an extrusion's slot."""

    process = "cnc"
    material = "aluminium_6061"
    x0: Length = -250 * mm
    x1: Length = 254 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 46 * mm
    bk_x: Length = 185 * mm
    bf_x: Length = -188.5 * mm
    bolt_ya: Length = 46 * mm
    bolt_yb: Length = 46 * mm
    bolt_za: Length = -10 * mm
    bolt_zb: Length = -30 * mm
    with_left: Length = 0 * mm      # > 0: tapped holes in the -x end too (a beam between two uprights)
    mount_x: Length = 0 * mm        # > 0: M5 floor holes at x = ±mount_x (the bed bolts down to what carries it)
    mount_x2: Length = 0 * mm
    mount_y: Length = 24 * mm
    sw_x: Length = 0 * mm           # the limit switch's centre along the travel, on the rib's outer side
    sw_side: Length = 0 * mm        # +1mm or -1mm: the rib it is on (a signed Length: 0, none)

    def build(self):
        length = self.x1 - self.x0
        cx = (self.x0 + self.x1) / 2
        width = 2 * (self.rail_y + RIB_W / 2)
        self.floor = Box(length, width, FLOOR).at(cx, 0 * mm, -DEPTH)
        self.ribs = Box(length, RIB_W, TRENCH_DEPTH).at_each(
            [Pose(cx, self.rail_y, -TRENCH_DEPTH), Pose(cx, -self.rail_y, -TRENCH_DEPTH)])
        self.rail_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        xs = [h - self.rail_len / 2 for h in MGN12.holes(self.rail_len)]
        self.taps_a = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=self.rail_y) for x in xs]).through(self.rail_plane)
        self.taps_b = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=-self.rail_y) for x in xs]).through(self.rail_plane)
        # the supports' M6 taps: the BK10's four (46 across, 13 along), the BF10's two (46 across): THK's P and C1
        self.floor_plane = Datum.frame(at=(0 * mm, 0 * mm, -TRENCH_DEPTH), normal="+z")
        across, along = BK.pitch / 2, BK.pitch_along / 2
        self.bk_taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=self.bk_x + sx * along, y=sy * across)
                                                            for sx in (-1, 1) for sy in (-1, 1)]
                             ).through(self.floor_plane)
        self.bf_taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=self.bf_x, y=sy * BF.pitch / 2)
                                                            for sy in (-1, 1)]).through(self.floor_plane)
        self.end_plane = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="+x")
        pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
              [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
        self.end_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.end_plane)
        if self.with_left > 0 * mm:
            self.left_plane = Datum.frame(at=(self.x0, 0 * mm, 0 * mm), normal="-x")
            self.left_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.left_plane)
        if self.sw_side != 0 * mm:   # cable probe: the limit switch's two M2.5 taps in the rib's outer side
            s = 1 if self.sw_side > 0 * mm else -1
            self.side_plane = Datum.frame(at=(0 * mm, s * (self.rail_y + RIB_W / 2), 0 * mm),
                                          normal="+y" if s > 0 else "-y")
            self.sw_taps = Holes(hole.tapped(M2_5), 6 * mm,
                                 at=[xyz(x=self.sw_x + dx, z=SWITCH_Z) for dx in (-SW_HOLES / 2, SW_HOLES / 2)]
                                 ).through(self.side_plane)
        xs_m = [x for x in (self.mount_x, self.mount_x2) if x > 0 * mm]
        if xs_m:
            self.mount_taps = Holes(hole.clearance(M5, seat="counterbore", recess=MOUNT_RECESS),
                                    at=[xyz(x=sx * x, y=sy * self.mount_y) for x in xs_m for sx in (-1, 1)
                                        for sy in (-1, 1)]).through(self.floor_plane)


class Plate(Part):
    """The moving plate: 12mm on four MGN12H carriages (M3 from above, counterbored), a boss under it for the ball nut.
    6061, milled from 62mm plate in two setups (top, then underside): the boss's Ø24 bore for the nut's body (a slide
    fit) and the nut's six M4 taps round it in the boss's -x face, so the flange's screws are driven along the screw
    from the BF10's side."""

    process = "cnc"
    material = "aluminium_6061"
    length: Length = 175 * mm
    width: Length = 145 * mm
    cs: Length = 100 * mm
    rail_y: Length = 46 * mm
    access: Length = 0 * mm
    dog_x: Length = 0 * mm      # cable probe: the limit dog's centre along the plate (0 with dog_y 0: none)
    dog_y: Length = 0 * mm      # and its two M3 taps' y (signed: the side the dog is on)
    ACCESS_XS = (12.5 * mm,)   # local x of the access holes over the rail screws, ± each

    def build(self):
        self.slab = Box(self.length, self.width, PLATE_T).at(0 * mm, 0 * mm, CARRIAGE_TOP)
        self.boss = Box(BOSS_X, BOSS_Y, BOSS_H).at(0 * mm, 0 * mm, CARRIAGE_TOP - BOSS_H)
        for i, (sy, sx) in enumerate([(sy, sx) for sy in (-1, 1) for sx in (-1, 1)]):
            pts = [xyz(x=sx * self.cs / 2 + dx, y=sy * self.rail_y + dy) for dx in (-10 * mm, 10 * mm)
                   for dy in (-10 * mm, 10 * mm)]
            setattr(self, f"cscrews{i}", Holes(hole.clearance(M3, seat="counterbore"), at=pts).through(self.slab.top))
        self.flange_face = Datum.frame(at=(-BOSS_X / 2, 0 * mm, AXIS_Z), normal="-x")
        # the nut's six holes as its joint lays them: its flats' axis (u) across the travel, +y
        self.flange_taps = Holes(hole.tapped(M4), 12 * mm, at=[xyz(y=u, z=AXIS_Z + v) for u, v in NUT.pattern()]
                                 ).through(self.flange_face)
        self.nut_bore = Holes(hole.bore(NUT_BORE, fit="slide"), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.flange_face)
        self.port("flange_seat", self.flange_face)
        if self.dog_y != 0 * mm:   # the dog's two M3 taps, 6mm deep in the slab's underside
            self.under = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
            self.dog_taps = Holes(hole.tapped(M3), 6 * mm,
                                  at=[xyz(x=self.dog_x + dx, y=self.dog_y) for dx in (-5.5 * mm, 5.5 * mm)]
                                  ).through(self.under)
        if self.access > 0 * mm:   # holes over the rail screws the plate covers at every position
            self.access_holes = Holes(self.access, at=[xyz(x=sx * ax, y=sy * self.rail_y) for ax in self.ACCESS_XS
                                                       for sx in (-1, 1) for sy in (-1, 1)]).through(self.slab.top)


class MotorPlate(Part):
    """The motor's plate on the bed's end, following the NEMA 23 card: its pilot's hole round the shaft and the coupler,
    the motor's four M4 tapped through (its screws from behind its flange), four M5 clearance holes (counterbored from
    the motor's side) into the bed's end."""

    process = "cnc"
    material = "aluminium_6061"
    x1: Length = 254 * mm
    t: Length = 10 * mm
    y_lo: Length = -60 * mm
    y_hi: Length = 60 * mm
    z_lo: Length = -50 * mm
    z_hi: Length = 16 * mm
    bolt_ya: Length = 46 * mm
    bolt_yb: Length = 46 * mm
    bolt_za: Length = -10 * mm
    bolt_zb: Length = -30 * mm
    tap_y: Length = 0 * mm      # != 0: two pairs of M5 taps on the outer face for foot brackets (an upright)
    tap_za: Length = 0 * mm
    tap_zb: Length = 0 * mm
    slot_x: Length = 0 * mm      # != 0: a Ø8 channel from the top edge down to the bore at this x (the coupler's
                                 # motor-side clamp screw: its key comes down it)

    def build(self):
        self.body = Box(self.t, self.y_hi - self.y_lo, self.z_hi - self.z_lo).at(
            self.x1 + self.t / 2, (self.y_lo + self.y_hi) / 2, self.z_lo)
        self.motor_face = Datum.frame(at=(self.x1 + self.t, 0 * mm, AXIS_Z), normal="+x")
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.motor_face)
        self.motor_taps = Holes(hole.tapped(M4), self.t, at=[xyz(y=u, z=AXIS_Z + v) for u, v in MOTOR.pattern()]
                                ).through(self.motor_face)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_taps)
        pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
              [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"), at=pts).through(self.motor_face)
        if self.tap_y != 0 * mm:
            self.bracket_taps_a = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm),
                                                                       xyz(y=self.tap_y, z=self.tap_za + 12 * mm)]
                                        ).through(self.motor_face)
            self.bracket_taps_b = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm),
                                                                       xyz(y=self.tap_y, z=self.tap_zb + 12 * mm)]
                                        ).through(self.motor_face)
        if self.slot_x != 0 * mm:
            self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, self.z_hi), normal="+z")
            self.set_screw_channel = Holes(8 * mm, self.z_hi - AXIS_Z, at=[xyz(x=self.slot_x, y=0 * mm)]
                                           ).through(self.top_plane)


class Stage(Assembly):
    """One ball-screw axis in its own frame (the travel along +x, the rails' plane at z = 0): a 6061 bed, two MGN12
    rails on it, four MGN12H carriages under the moving plate, an SFU1204 on a BK10 (motor end) and a BF10, its
    DIN 69051 nut under the plate, a Misumi 25mm slit coupler (2N·m) to a NEMA 23 on its plate. Placed three times
    (Y, X, Z); it exports its travel and the parts the router checks. `cut` is the cutting force each axis is driven
    against (parts/router.py states it), `counter` a counterbalance's lift along the slide (Z's gas strut)."""

    stroke: Length = 300 * mm
    pos: Length = 0 * mm        # where the plate is built along the stroke
    cs: Length = 100 * mm       # the carriages' spacing along a rail
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 145 * mm
    mp_t = 12 * mm              # the motor plate's thickness: the coupler's clamp screw 0.55mm inside it
    left_ext = 0 * mm           # the bed's extra length past the rails on the -x side (a beam against an upright)
    bk_at = BK_SETBACK          # the BK10's centre past the stroke's end
    model = "23HS22-2804S"      # StepperOnline's 56mm NEMA 23, 1.2N·m: under the 2N·m coupler; stalled, under the BK10
    accel = 1000 * mm / s ** 2
    speed = 100 * mm / s
    cut = 30 * N                # the cutting force designed to (parts/router.py has cutting_force's working)
    counter = None              # a counterbalance's lift along the slide
    limit_side = 0              # cable probe: the rib (+1 / -1 across) the limit switch is on, 0 for none
    limit_x = 0 * mm            # its centre along the travel (stage x)
    limit_lead = -1             # the end its cable leaves from: -1 or +1 along the travel
    limit_straight = 0          # 1: its cable leaves that end along the travel (0: outward from the rib)
    dog_x = 0 * mm              # the dog's place on the plate (from its centre)

    def sw_reach(self):
        """The dog's leg's inner |y|: the rib's outer face, the switch's 6.4mm and 1.6mm clear."""
        return self.rail_y + RIB_W / 2 + 6.4 * mm + 1.6 * mm

    def sw_kw(self):
        return dict(sw_x=self.limit_x, sw_side=self.limit_side * mm)

    dog_inward = 0              # 1: the dog's foot runs inward from its leg (a narrow overhang: Z's), else outward

    def dog_tap_y(self):
        return self.sw_reach() - 4 * mm if self.dog_inward else self.sw_reach() + 6 * mm

    def dog_kw(self):
        if not self.limit_side:
            return {}
        return dict(dog_x=self.dog_x, dog_y=self.limit_side * self.dog_tap_y())

    def layout(self):
        x_bk = self.stroke / 2 + self.bk_at
        x_mf = x_bk + MOTOR_FACE
        return dict(x_bk=x_bk, x_bf=x_bk + SCREW_TIP - self.screw_len, x_mf=x_mf, x1=x_mf - self.mp_t,
                    x_set=x_mf - SET_SCREW)

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], **self.sw_kw())

    def make_plate(self):
        return Plate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, **self.dog_kw())

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, slot_x=lay["x_set"])

    def extras(self, lay):
        """Children that ride on the plate or sit on the stage (subclasses)."""

    def extra_carried(self):
        return []

    def extra_ports(self):
        pass

    def extra_checks(self):
        return []

    def chains(self):
        return ()

    motor_turn = 0 * deg  # W1: the motor turned about its shaft, its lead's exit with it

    def build(self):
        lay = self.layout()
        self.bed = self.make_bed(lay)
        self.mplate = self.make_motor_plate(lay)
        self.rails = Rail("MGN12", self.rail_len).at_each(
            [Pose(-self.rail_len / 2, y, 0 * mm) for y in (self.rail_y, -self.rail_y)])
        self.carriages = Carriage("MGN12H").at_each(
            [Pose(self.pos + sx * self.cs / 2, sy * self.rail_y, 0 * mm) for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = self.make_plate().at(self.pos, 0 * mm, 0 * mm)
        self.bk = EndSupport("BK10").at(lay["x_bk"], 0 * mm, -TRENCH_DEPTH, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204")
        joint(self.plate.flange_seat, self.nut.flange)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b, turn=COUPLER_TURN)
        self.motor = Nema(23, model=self.model)
        joint(self.coupler.seat_a, self.motor.shaft_tip, turn=self.motor_turn)
        self.extras(lay)
        dogs = []
        if self.limit_side:   # cable probe: the limit switch on the rib's outer side, the dog under the plate
            s = self.limit_side
            self.limit = LimitSwitch(side=s * mm, exit=self.limit_lead * mm, straight=self.limit_straight * mm).at(self.limit_x, s * (self.rail_y + RIB_W / 2),
                                                                      SWITCH_Z)
            self.dog = LimitDog(side=s * mm, reach=self.sw_reach(), inward=self.dog_inward * mm).at(self.pos + self.dog_x, 0 * mm, 0 * mm)
            dogs = [self.dog]
        self.slide = mech.Slide(self.plate, along="+x", range=(-self.stroke / 2, self.stroke / 2), at=self.pos,
                                carried=[self.carriages, self.nut, *self.extra_carried(), *dogs],
                                rides=[self.rails, self.screw], chains=self.chains())
        self.pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        self.port("travel", self.slide)
        for name in ("bed", "plate", "motor", "mplate", "rails", "carriages", "screw", "nut", "bk", "bf", "coupler"):
            self.port(name, getattr(self, name))
        if self.limit_side:
            self.port("limit", self.limit)
            self.port("dog", self.dog)
        self.extra_ports()

    def checks(self):
        yield mech.drives(self.motor, self.slide, via=self.pair, accel=self.accel, speed=self.speed, supply=48,
                          force=self.cut, counter=self.counter)
        yield mech.turns(self, self.slide)
        for rail, taps in ((self.rails[0], self.bed.taps_a), (self.rails[1], self.bed.taps_b)):
            yield screw_fits(M3, 10 * mm, through=rail.holes, into=taps)     # HIWIN's Ø3.5, by engagement
        for i in range(4):
            yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i].taps)
        yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)  # the nut's six
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)        # Ø6.6 under Ø10.8 x 5
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M4, 12 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)  # Ø5.0: M4
        yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        ends = any_of([self.slide.to(p) for p in (-self.stroke / 2, 0 * mm, self.stroke / 2)])
        yield reach(self.rails[0].holes, at=ends)
        yield reach(self.rails[1].holes, at=ends)
        yield reach(self.nut.holes, tool=ball_key(), at=ends)
        yield reach(self.bk.holes, at=ends)
        yield reach(self.bf.holes, at=ends)
        yield reach(self.motor.screw_holes)
        yield reach(self.mplate.bed_screws)
        yield reach([self.coupler.set_a, self.coupler.set_b], at=ends)
        if self.limit_side:   # cable probe: the switch's M2.5 into the rib, the dog's M3 into the plate
            yield screw_fits(M2_5, 10 * mm, through=self.limit.screws, into=self.bed.sw_taps)
            yield screw_fits(M3, 6 * mm, through=self.dog.screws, into=self.plate.dog_taps)
            yield reach(self.limit.screws, at=ends)
            yield reach(self.dog.screws, tool=ball_key(), at=ends)   # Z's foot is inward, over the bed: a ball key
        yield from self.extra_checks()


__main_part__ = Stage
