"""One ball-screw stage (an axis), built once in its own frame and placed three times: X, Y and Z of the router.

Stage frame: the travel along +x; z = 0 is the plane the two MGN12 rails stand on (the ribs' top face); +z out of
the bed toward the moving plate; the motor at the +x end. The bed is one machined 6061 piece (a floor and two ribs)
with a trench between the ribs for the screw; the moving plate rides on four MGN12H carriages (two a rail) and has
a boss under it that holds the ball screw's flanged nut; the screw lies in the trench on a BK10 (fixed, motor end) and
a BF10 (floating); a helical coupler joins it to a NEMA 23 on a 10mm plate at the bed's end.
"""

from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import Carriage, Coupler, FlangeNut, LeadScrew, PillowBlock, Rail

from lib.bought import BF10, BK10, SFU1204, SFU1204_NUT, nema23

# --- the stage's cross-section (stage frame, mm); each assumed or derived, see the router docstring ---
RIB_W = 28 * mm           # a rib: wide enough for an MGN12 (12mm) and its cbore screws' heads
TRENCH_DEPTH = 39 * mm    # the trench floor is 39mm below the rails' plane (a NEMA 23 under a table needs it)
FLOOR = 14 * mm           # floor thickness under the trench
DEPTH = TRENCH_DEPTH + FLOOR
AXIS_H = 22 * mm          # BK10 / BF10 axis height (assumed)
AXIS_Z = -TRENCH_DEPTH + AXIS_H      # the screw's axis, 14mm under the rails' plane
CARRIAGE_TOP = 13 * mm    # MGN12H: height from the rail's base (catalog)
PLATE_T = 12 * mm         # the moving plate
BOSS_X = 22 * mm          # the nut boss: thickness along the travel
BOSS_Y = 44 * mm
BOSS_H = 50 * mm          # from the plate's underside down to z = -37
FLANGE_R = 31 * mm / 2    # the nut's hole circle (assumed)
COUPLER_TURN = -90 * deg   # the coupler's set screws face the open side (+z)
K_MF = 23.2 * mm          # motor flange face beyond the screw's end (measured on the first build, see the report)
SUPPORT_SETBACK = 38.5 * mm   # the BF / BK centre beyond the nut's end positions: 26mm gap + half a support
MOTOR_BOLT = 47.14 * mm / 2   # NEMA 23: 47.14 square (catalog)


class Bed(Part):
    """The stage's bed: floor (14) and two ribs (28 x 36), 6061, milled from a plate in two setups (rail plane up, then
    the end face), the trench between the ribs the screw's. Holes: the rails' M3 taps in the rib tops, the supports'
    M5 taps in the trench floor, the motor plate's M5 taps in its end face."""

    process = "cnc"
    material = "aluminium_6061"
    x0: Length = -250 * mm
    x1: Length = 254 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 46 * mm
    bk_x: Length = 188.5 * mm
    bf_x: Length = -188.5 * mm
    bolt_ya: Length = 46 * mm
    bolt_yb: Length = 46 * mm
    bolt_za: Length = -10 * mm
    bolt_zb: Length = -30 * mm
    with_left: Length = 0 * mm      # > 0: tapped holes in the -x end too (a beam between two uprights)
    mount_x: Length = 0 * mm        # > 0: M5 floor holes at x = ±mount_x (the bed bolts down to what carries it)
    mount_x2: Length = 0 * mm
    mount_y: Length = 24 * mm

    def build(self):
        length = self.x1 - self.x0
        cx = (self.x0 + self.x1) / 2
        width = 2 * (self.rail_y + RIB_W / 2)
        self.floor = Box(length, width, FLOOR).at(cx, 0 * mm, -DEPTH)
        self.ribs = Box(length, RIB_W, TRENCH_DEPTH).at_each(
            [Pose(cx, self.rail_y, -TRENCH_DEPTH), Pose(cx, -self.rail_y, -TRENCH_DEPTH)])
        self.rail_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        xs = [h - self.rail_len / 2 for h in MGN12_HOLES(self.rail_len)]
        self.taps_a = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=self.rail_y) for x in xs]).through(self.rail_plane)
        self.taps_b = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=-self.rail_y) for x in xs]).through(self.rail_plane)
        self.floor_plane = Datum.frame(at=(0 * mm, 0 * mm, -TRENCH_DEPTH), normal="+z")
        pitch = 23 * mm
        self.bf_taps = Holes(hole.tapped(M5), 10 * mm,
                             at=[xyz(x=self.bf_x, y=pitch), xyz(x=self.bf_x, y=-pitch)]).through(self.floor_plane)
        self.bk_taps = Holes(hole.tapped(M5), 10 * mm,
                             at=[xyz(x=self.bk_x, y=pitch), xyz(x=self.bk_x, y=-pitch)]).through(self.floor_plane)
        self.end_plane = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="+x")
        pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
              [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
        self.end_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.end_plane)
        if self.with_left > 0 * mm:
            self.left_plane = Datum.frame(at=(self.x0, 0 * mm, 0 * mm), normal="-x")
            self.left_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.left_plane)
            self.port("left", self.left_plane)
        xs_m = [x for x in (self.mount_x, self.mount_x2) if x > 0 * mm]
        if xs_m:
            self.mount_taps = Holes(hole.clearance(M5, seat="counterbore"),
                                    at=[xyz(x=sx * x, y=sy * self.mount_y) for x in xs_m for sx in (-1, 1) for sy in (-1, 1)]
                                    ).through(self.floor_plane)
        self.port("rail_plane", self.rail_plane)
        self.port("end", self.end_plane)


def MGN12_HOLES(length):
    from aicad.parts import MGN12
    return MGN12.holes(length)


class Plate(Part):
    """The moving plate: 12mm on four MGN12H carriages (M3 from above), a boss under it for the nut. 6061, milled
    from 60mm plate in two setups (top, then underside); the boss's bore for the nut body (slide fit) and four M4 taps
    for the nut's flange screws in its -x face, so the flange's screws are driven along the screw from the BF side."""

    process = "cnc"
    material = "aluminium_6061"
    length: Length = 175 * mm
    width: Length = 145 * mm
    cs: Length = 100 * mm
    rail_y: Length = 46 * mm
    access: Length = 0 * mm
    ACCESS_XS = (12.5 * mm,)   # local x of the access holes over the rail screws, ± each

    def build(self):
        self.slab = Box(self.length, self.width, PLATE_T).at(0 * mm, 0 * mm, CARRIAGE_TOP)
        self.boss = Box(BOSS_X, BOSS_Y, BOSS_H).at(0 * mm, 0 * mm, CARRIAGE_TOP - BOSS_H)
        for i, (sy, sx) in enumerate([(sy, sx) for sy in (-1, 1) for sx in (-1, 1)]):
            pts = [xyz(x=sx * self.cs / 2 + dx, y=sy * self.rail_y + dy) for dx in (-10 * mm, 10 * mm)
                   for dy in (-10 * mm, 10 * mm)]
            setattr(self, f"cscrews{i}", Holes(hole.clearance(M3, seat="counterbore"), at=pts).through(self.slab.top))
        self.flange_face = Datum.frame(at=(-BOSS_X / 2, 0 * mm, AXIS_Z), normal="-x")
        a = FLANGE_R / sqrt(2)
        taps = [xyz(y=sy * a, z=AXIS_Z + sz * a) for sy in (-1, 1) for sz in (-1, 1)]
        self.flange_taps = Holes(hole.tapped(M3), 9 * mm, at=taps).through(self.flange_face)
        self.nut_bore = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.flange_face)
        self.port("flange_seat", self.flange_face)
        if self.access > 0 * mm:   # holes over the rail screws the plate covers at every position (x = ±12.5)
            self.access_holes = Holes(self.access, at=[xyz(x=sx * ax, y=sy * self.rail_y) for ax in self.ACCESS_XS for sx in (-1, 1) for sy in (-1, 1)]).through(self.slab.top)


class MotorPlate(Part):
    """The motor's plate on the bed's end: 10mm, its pilot bore (38.1 + slide) round the shaft and coupler, four M5 taps
    for the motor (tapped through), four M5 clearance holes (counterbored from the motor's side) into the bed's end."""

    process = "cnc"
    material = "aluminium_6061"
    x1: Length = 254 * mm
    t: Length = 10 * mm
    y_lo: Length = -50 * mm
    y_hi: Length = 50 * mm
    z_lo: Length = -50 * mm
    z_hi: Length = 16 * mm
    bolt_ya: Length = 46 * mm
    bolt_yb: Length = 46 * mm
    bolt_za: Length = -10 * mm
    bolt_zb: Length = -30 * mm
    tap_y: Length = 0 * mm      # != 0: two pairs of M5 taps on the outer face for foot brackets (an upright)
    tap_za: Length = 0 * mm
    tap_zb: Length = 0 * mm
    slot_x: Length = 0 * mm      # != 0: a Ø8 channel from the top edge down to the bore at this x (the coupler's set screw)

    def build(self):
        self.body = Box(self.t, self.y_hi - self.y_lo, self.z_hi - self.z_lo).at(
            self.x1 + self.t / 2, (self.y_lo + self.y_hi) / 2, self.z_lo)
        self.motor_face = Datum.frame(at=(self.x1 + self.t, 0 * mm, AXIS_Z), normal="+x")
        self.pilot = Holes(hole.bore(38.1 * mm, fit="slide"), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.motor_face)
        m = MOTOR_BOLT
        self.motor_taps = Holes(hole.tapped(M5), 10 * mm,
                                at=[xyz(y=sy * m, z=AXIS_Z + sz * m) for sy in (-1, 1) for sz in (-1, 1)]
                                ).through(self.motor_face)
        pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
              [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
        self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"), at=pts).through(self.motor_face)
        if self.tap_y != 0 * mm:
            self.bracket_taps_a = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm), xyz(y=self.tap_y, z=self.tap_za + 12 * mm)]).through(self.motor_face)
            self.bracket_taps_b = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm), xyz(y=self.tap_y, z=self.tap_zb + 12 * mm)]).through(self.motor_face)
        if self.slot_x != 0 * mm:
            self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, self.z_hi), normal="+z")
            self.set_screw_channel = Holes(8 * mm, self.z_hi - AXIS_Z, at=[xyz(x=self.slot_x, y=0 * mm)]).through(self.top_plane)
        self.port("seat", self.motor_face)


class Stage(Assembly):
    """A screw-driven stage, see the module's docstring. Subclasses choose the plate, the bed's width and the
    motor plate; `travel` is the nut's stroke either side of the middle."""

    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 440 * mm
    plate_len: Length = 175 * mm
    plate_width: Length = 145 * mm
    pos: Length = 0 * mm       # where the plate is built along the stroke
    mp_t = 10 * mm             # the motor plate's thickness
    left_ext = 0 * mm          # the bed's extra length past the rails on the -x side (a beam against an upright)
    accel = 500 * mm / s**2
    speed = 80 * mm / s

    def layout(self):
        T = self.stroke
        x_bk = T / 2 + SUPPORT_SETBACK
        x_sb = -(T / 2 + 59 * mm)
        x_st = x_sb + self.screw_len
        x_mf = x_st + K_MF
        return dict(x_bk=x_bk, x_bf=-x_bk, x_sb=x_sb, x_st=x_st, x_mf=x_mf, x1=x_mf - self.mp_t)

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"])

    def make_plate(self):
        return Plate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def extras(self, lay):
        """Children that ride on the plate or sit on the stage (subclasses)."""

    def extra_carried(self):
        return []

    def extra_ports(self):
        pass

    def extra_checks(self):
        return []

    def drive_friction(self):
        return None

    def service_reach(self):
        return True

    def carriage_screw_checks(self):
        """The carriage screws are under whatever the plate carries: not reachable assembled (subclasses may say so)."""
        return []

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t)

    def checks(self):
        train = mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, self.slide)])
        yield mech.turns(self, train)
        yield mech.drives(self.motor, train, accel=self.accel, speed=self.speed, friction=self.drive_friction())
        yield from self.extra_checks()
        yield screw_fits(M3, 8 * mm, through=self.rails[0].holes, into=self.bed.taps_a)
        yield screw_fits(M3, 8 * mm, through=self.rails[1].holes, into=self.bed.taps_b)
        for i in range(4):
            yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i].taps)
        yield screw_fits(M3, 16 * mm, through=self.nut.holes, into=self.plate.flange_taps)
        yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        T = self.stroke
        ends = any_of([self.slide.to(p) for p in (-T / 2, -T / 4, 0 * mm, T / 4, T / 2)])
        if self.service_reach():
            yield reach(self.rails[0].screws, at=ends)
            yield reach(self.rails[1].screws, at=ends)
        yield reach(self.mplate.bed_screws)
        yield reach([self.coupler.set_a, self.coupler.set_b], at=ends)
        yield reach(self.nut.holes, tool=ball_key(), at=ends)
        yield from self.carriage_screw_checks()

    def build(self):
        T, lay = self.stroke, self.layout()
        self.bed = self.make_bed(lay)
        self.mplate = self.make_motor_plate(lay)
        self.rails = Rail("MGN12", self.rail_len).at_each([Pose(-self.rail_len / 2, y, 0 * mm) for y in (self.rail_y, -self.rail_y)])
        self.carriages = Carriage("MGN12H").at_each(
            [Pose(self.pos + sx * self.cs / 2, sy * self.rail_y, 0 * mm) for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = self.make_plate().at(self.pos, 0 * mm, 0 * mm)
        self.nut = FlangeNut(spec=SFU1204_NUT)
        joint(self.plate.flange_seat, self.nut.flange)
        self.screw = LeadScrew(spec=SFU1204, length=self.screw_len).at(lay["x_sb"], 0 * mm, AXIS_Z, axis="+x")
        self.bf = PillowBlock(spec=BF10).at(lay["x_bf"], 0 * mm, -TRENCH_DEPTH, turn=90 * deg)
        self.bk = PillowBlock(spec=BK10).at(lay["x_bk"], 0 * mm, -TRENCH_DEPTH, turn=90 * deg)
        self.coupler = Coupler(6.35 * mm, 8 * mm)
        joint(self.screw.top, self.coupler.seat_b, turn=COUPLER_TURN)
        self.motor = nema23()
        joint(self.coupler.seat_a, self.motor.shaft_tip)
        self.extras(lay)
        self.slide = mech.Slide(self.plate, along="+x", range=(-T / 2, T / 2), at=self.pos,
                                carried=[self.carriages, self.nut] + self.extra_carried(), rides=[self.rails, self.screw])
        self.port("travel", self.slide)
        self.port("bed", self.bed)
        self.port("plate", self.plate)
        self.port("motor", self.motor)
        self.port("mplate", self.mplate)
        self.port("rails", self.rails)
        self.port("carriages", self.carriages)
        self.port("screw", self.screw)
        self.port("nut", self.nut)
        self.port("bk", self.bk)
        self.port("bf", self.bf)
        self.port("coupler", self.coupler)
        self.extra_ports()


__main_part__ = Stage
