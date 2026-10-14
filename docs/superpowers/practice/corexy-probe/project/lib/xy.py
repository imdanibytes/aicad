"""The printed parts of the XY system, each in its own frame (the machine places them): the two back motor mounts,
the two front idler plates, the gantry's two end blocks and the toolhead. Heights and positions come from lib/dims.py.
PETG on a 0.4mm nozzle, ASA where heat is near: the motor mounts (a NEMA 17 runs warm) and the toolhead (the hot end's heatsink)."""
from aicad import M3, M3_FLAT, M3_HEATSET, M5, M5_FLAT, Box, Cylinder, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.cards import nema_motor
from aicad.hole import clamp_pitch_offset
from aicad.parts import JST_XH

from lib import dims as D
from lib.hw import SEAT3

MOTOR = nema_motor.face(17)
OFF = clamp_pitch_offset(hole.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line
SX = D.FX - D.XM  # the side beam's distance from a motor's axis (34.13mm)
BY = D.FYB - D.YB  # the back beam's, from the motor row (36mm)


class MotorMount(Part):
    """A back-corner motor mount (ASA, printed upside down so its plate is the first layer): a 5mm plate `rise` over
    the beams' tops on two legs (one over the side beam, one over the back beam), the NEMA 17 hung under it in the
    corner (the nema_motor card: the pilot through, four M3 clearance holes), four M5 down through the plate and the
    legs into T-nuts in the beams' top slots. Origin: the motor's axis at the beams' tops (z 0 = H); `side` -1 the left
    corner (motor A), +1 the right (motor B). The plate's height `rise` sets the pulley's belt plane."""

    process = "fdm"
    material = "asa"
    print_direction = (0, 0, -1)
    side = -1
    rise = 10  # mm

    def build(self):
        s, rise = self.side, self.rise * mm
        w = SX + 10 + 25  # the plate's x extent: from the side beam's outer edge to 25mm past the motor's axis
        cx = s * (SX + 10 - w / 2)
        self.plate = Box(w * mm, 67.5 * mm, 5 * mm).at(cx * mm, 12.25 * mm, rise)
        self.leg_side = Box(20 * mm, 67.5 * mm, rise).at(s * SX * mm, 12.25 * mm, 0 * mm)
        self.leg_back = Box(w * mm, 20 * mm, rise).at(cx * mm, BY * mm, 0 * mm)
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in MOTOR.pattern()]).through(self.plate.top)
        self.side_screws = Holes(hole.clearance(M5), at=[xyz(x=s * SX * mm, y=y * mm) for y in (-12, 22)]
                                 ).through(self.plate.top)
        self.back_screws = Holes(hole.clearance(M5), at=[xyz(x=s * 20 * mm, y=BY * mm), xyz(x=-s * 5 * mm, y=BY * mm)]
                                 ).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, rise), normal="-z")
        self.port("motor", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)

    def checks(self):
        yield min_wall()


class FrontCorner(Part):
    """A front-corner idler stand (6061, machined from plate): a 6mm plate on the corner of the top beams (over the post's
    top), four M5 down into T-nuts in the front and side beams, and two seats for the idlers' posts (lib/hw.py IdlerPost),
    each held by three countersunk M3 up from beneath (the plate reaches 31mm past the beams' inner edge, so the screws' heads
    are in the open): the outer seat on the corner column x = +-XM, the inner one 13.25mm inboard (belt 1's idler, low, is
    the outer one at the left corner and the inner at the right; belt 2's, high, the other). The belts pull on the posts
    from 20..36mm over the plate: a printed plate with 5mm steel pins in feet of two M3 each failed the frame check (the
    pins at x1.12 of their allowable, the feet's screws at x1.9; see the report). Origin: the outer idler's axis at the
    beams' tops (z 0 = H); `side` -1 the left corner."""

    process = "cnc"
    material = "aluminium_6061"
    side = -1

    def build(self):
        s = self.side
        inner = D.XM - D.XG
        x_out = SX + 10  # the plate's outer edge from the outer axis
        x_in = inner + 9 + 3  # and its inner edge past the inner axis
        w = x_out + x_in
        cx = s * (x_out - x_in) / 2
        fy = D.FYF - D.YF  # the front beam's y from the axles' (-44)
        self.plate = Box(w * mm, (12 - (fy - 10)) * mm, 6 * mm).at(cx * mm, ((12 + fy - 10) / 2) * mm, 0 * mm)
        xin = -s * inner  # the inner post's x
        xlo, xhi = (0, xin) if s < 0 else (xin, 0)  # belt 1's idler (low) is the outer one at the left, the inner one at the right
        for nm, x in (("lo", xlo), ("hi", xhi)):  # where each post's shoulder stands, for joint(), and its M5 up from beneath
            setattr(self, f"p_{nm}_frame", Datum.frame(at=(x * mm, 0 * mm, 6 * mm), normal="+z"))
            self.port(f"p_{nm}", getattr(self, f"p_{nm}_frame"))
            setattr(self, f"p_{nm}_screw", Holes(hole.clearance(M3_FLAT, seat="countersink"),
                                                 at=[xyz(x=(x + u) * mm, y=v * mm) for u, v in SEAT3]).through(self.plate.bottom))
        self.front_screws = Holes(hole.clearance(M5), at=[xyz(x=s * 30 * mm, y=fy * mm), xyz(x=-s * 10 * mm, y=fy * mm)]
                                  ).through(self.plate.top)
        self.side_screws = Holes(hole.clearance(M5), at=[xyz(x=s * SX * mm, y=y * mm) for y in (-38, -5)]
                                 ).through(self.plate.top)


class GantryEnd(Part):
    """One end of the gantry (6061, machined from 20mm plate; PETG failed the gantry's check: the block buckles as a strut under
    the belts' pull, the ear's tab bends along its layers at 19x its allowable at Gates' 44.5N, and the axles' feet's screws were
    over: see the report): an 8.5mm plate on a Y carriage's mounting
    face, four M3 (heads on the plate's top) into the carriage's taps, an 8mm end wall (z -11.5..8.5) the X beam's end
    butts against, an ear 4mm thick along the beam's back face with two M5 into T-nuts in the beam's back slot, and the
    press bores of the idler axles: the left end one axle (the stacked G_L and G_L2), the right end two, `GR` either
    side of the gantry reference. Origin: the Y carriage's centre at its mounting face; `side` -1 the left end."""

    process = "cnc"
    material = "aluminium_6061"
    side = -1

    def build(self):
        s = self.side
        d = -s  # inboard
        self.plate = Box(80 * mm, (52 if s < 0 else 58) * mm, 8.5 * mm).at(d * 24 * mm, 0 * mm, 0 * mm)
        self.wall = Box(8 * mm, (52 if s < 0 else 58) * mm, 20 * mm).at(d * 64 * mm, 0 * mm, -11.5 * mm)
        self.ear = Box(46 * mm, 4 * mm, 20 * mm).at(d * 77 * mm, 12 * mm, -11.5 * mm)
        self.carriage_screws = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=y * mm) for x in (-10, 10) for y in (-10, 10)]
                                     ).through(self.plate.top)
        zb = (D.XB_Z - D.Y_CARRIAGE_TOP) * mm
        self.beam_screws = Holes(hole.clearance(M5), at=[xyz(x=d * 76 * mm, z=zb), xyz(x=d * 92 * mm, z=zb)]
                                 ).through(self.ear.back)
        ys = [0] if s < 0 else [-D.GR, D.GR]
        for i, y in enumerate(ys):  # where each axle's foot stands on the plate's top, for joint(), and its two M3 up from below
            setattr(self, f"ax{i}_frame", Datum.frame(at=(d * 48 * mm, y * mm, 8.5 * mm), normal="+z"))
            self.port(f"ax{i}", getattr(self, f"ax{i}_frame"))
            setattr(self, f"ax{i}_screws", Holes(hole.clearance(M3_FLAT, seat="countersink"),
                                                 at=[xyz(x=d * 48 * mm, y=(y - 4) * mm), xyz(x=d * 48 * mm, y=(y + 4) * mm)]
                                                 ).through(self.plate.bottom))


class Toolhead(Part):
    """The toolhead's carriage (ASA, printed on its -x face: a prism along x): an 8mm plate against the X carriage's
    mounting face with the hot end bolted to its front into two M3 inserts, and over the X beam two arms carrying the
    belts' clamps: belt 1's two (x +-12, 7.5mm in front of the gantry reference) in a low arm, belt 2's (6.37mm behind
    it) in a taller tower behind that. Origin: the nozzle's x, the gantry reference y, z 0."""

    process = "fdm"
    material = "asa"
    print_direction = (1, 0, 0)

    def build(self):
        H = D.H
        self.plate = Box(48 * mm, 8 * mm, 38.5 * mm).at(0 * mm, -27 * mm, (H - 8) * mm)
        self.arm = Box(48 * mm, 29 * mm, (D.Z1 + 3.5 - H - 22.3) * mm).at(0 * mm, -16.5 * mm, (H + 22.3) * mm)
        self.tower = Box(48 * mm, 15 * mm, (D.Z2 + 3.5 - H - 22.3) * mm).at(0 * mm, 5.5 * mm, (H + 22.3) * mm)
        y1 = (-D.RB) * mm - OFF
        y2 = D.R * mm - OFF
        self.s1_left = Holes(hole.belt_clamp(), at=[xyz(x=-12 * mm, y=y1)]).through(self.arm.top)
        self.s1_right = Holes(hole.belt_clamp(), at=[xyz(x=12 * mm, y=y1)]).through(self.arm.top)
        self.s2_left = Holes(hole.belt_clamp(), at=[xyz(x=-12 * mm, y=y2)]).through(self.tower.top)
        self.s2_right = Holes(hole.belt_clamp(), at=[xyz(x=12 * mm, y=y2)]).through(self.tower.top)
        for name in ("1_left", "1_right", "2_left", "2_right"):
            self.port("c" + name, getattr(self, "s" + name))
        for h in (self.s1_left, self.s1_right, self.s2_left, self.s2_right):
            self.allow("potential-overhang", on=h, reason="the clamp's ridges' faces and the slot's far end on the x-stack "
                                                          "print: 0.75mm and 1.7mm bridges")
        for nm, x in (("a", -8), ("b", 8)):  # the cables' junctions on the tower's top, n +z
            setattr(self, f"join_{nm}_frame", Datum.frame(at=(x * mm, 5.5 * mm, (D.Z2 + 3.5) * mm), normal="+z"))
            self.port(f"join_{nm}", getattr(self, f"join_{nm}_frame"), hardware=JST_XH)
        zc = D.X_RAIL_Z
        self.carriage_screws = Holes(hole.clearance(M3, seat="counterbore"),
                                     at=[xyz(x=x * mm, z=(zc + dz) * mm) for x in (-10, 10) for dz in (-10, 10)]
                                     ).through(self.plate.front)
        self.allow("potential-overhang", on=self.carriage_screws,
                   reason="a counterbore on a horizontal axis in the x-stack print: a 6.2mm round bridge")
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x * mm, z=(D.NOZZLE_Z + 50) * mm) for x in (-12, 12)]
                             ).through(self.plate.front)

    def checks(self):
        yield min_wall()
