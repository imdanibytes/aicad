"""The bed and its three Z units. A ZUnit is built once in its own frame (local +x out of the post's face, local y along
it, z the world's) and placed three times (parts/corexy.py): an MGN12 rail on the post's face with its carriage, a NEMA
17 hung under a printed bracket bolted to the post, a coupler, a Tr8x2 lead screw up beside the rail. The BedCarrier
(6061, machined) carries the heated bed on three tongues, each ending in a flange screwed to a carriage and a bore for
a T8 nut's body, its flange under the tongue. Heights come from lib/dims.py."""
from aicad import M3, M5, Box, Datum, Holes, Part, deg, hole, joint, min_wall, mm, xyz
from aicad.cards import nema_motor
from aicad.parts import FERRULE_15, Carriage, Coupler, LeadScrew, Nema, Rail
from aicad.parts import T8

from lib import dims as D

MOTOR = nema_motor.face(17)
SCREW_LEN = 305.0


class ZMotorBracket(Part):
    """A Z motor's bracket (ASA, printed upside down on its plate's top): a 6mm plate 62..68mm up with the NEMA 17 hung under it (the
    nema_motor card: the pilot through, four M3), a 6mm flange on the post's face with two M5 into T-nuts in its slot.
    Local frame: x out of the post's face, y along it; `ys` +-1 the side the motor is on."""

    process = "fdm"
    material = "asa"
    print_direction = (0, 0, -1)
    ys = 1

    def build(self):
        ys = self.ys
        zf, sx, sy = D.Z_MOTOR_FACE, D.ZSX, D.ZSY
        self.flange = Box(6 * mm, 20 * mm, 28 * mm).at(3 * mm, 0 * mm, (zf - 22) * mm)
        self.bridge = Box(41 * mm, 21 * mm, 6 * mm).at(20.5 * mm, ys * 0.5 * mm, zf * mm)
        self.plate = Box(49 * mm, 47 * mm, 6 * mm).at(16.5 * mm, ys * 34.5 * mm, zf * mm)
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=sx * mm, y=ys * sy * mm)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=sx * mm + x, y=ys * sy * mm + y) for x, y in MOTOR.pattern()]
                            ).through(self.plate.top)
        self.post_screws = Holes(hole.clearance(M5), at=[xyz(y=0 * mm, z=(zf - 16) * mm), xyz(y=0 * mm, z=(zf - 6) * mm)]
                                 ).through(self.flange.right)
        self.seat_frame = Datum.frame(at=(sx * mm, ys * sy * mm, zf * mm), normal="-z")
        self.port("motor", self.seat_frame)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)

    def checks(self):
        yield min_wall()


class BracketL(ZMotorBracket):
    ys = 1


class BracketR(ZMotorBracket):
    ys = -1


# per unit: the post face's centre and the unit's turn about z (its local +x out of the face), its bracket class, the rail's
# and carriage's orientation (aicad.parts' Rail runs along its own x, standing on its z; see the calibration in the report)
UNITS = {
    "l": dict(turn=0, bracket=BracketL, rail=dict(axis="+x", turn=90, flip=False)),
    "r": dict(turn=180, bracket=BracketR, rail=dict(axis="-x", turn=90, flip=True)),
    "b": dict(turn=-90, bracket=BracketL, rail=dict(axis="-y", turn=90, flip=False)),
}


def add_unit(asm, nm, travel):
    """One Z unit into the machine `asm`, named zrail_<nm>, zcar_<nm>, zbrk_<nm>, zmot_<nm>, zcpl_<nm>, zscr_<nm>: the rail on the
    post's face, the carriage `travel` mm down from its highest, a motor bracket on the post, the NEMA 17 under it, a coupler
    and the lead screw on its shaft."""
    u = UNITS[nm]
    (fx, fy), _ = D.Z_UNITS[nm]
    r = u["rail"]
    z0 = D.Z_RAIL0 + (D.Z_RAIL_LEN if r["flip"] else 0)
    setattr(asm, f"zrail_{nm}", Rail("MGN12", D.Z_RAIL_LEN * mm).at(fx * mm, fy * mm, z0 * mm, axis=r["axis"], turn=r["turn"] * deg))
    setattr(asm, f"zcar_{nm}", Carriage("MGN12H").at(fx * mm, fy * mm, (D.Z_CH - travel) * mm, axis=r["axis"], turn=r["turn"] * deg))
    brk = u["bracket"]().at(fx * mm, fy * mm, 0 * mm, turn=u["turn"] * deg)
    setattr(asm, f"zbrk_{nm}", brk)
    mot = Nema(17, 40 * mm)
    setattr(asm, f"zmot_{nm}", mot)
    joint(brk.motor, mot.face)
    cpl = Coupler(5 * mm, 8 * mm)
    setattr(asm, f"zcpl_{nm}", cpl)
    joint(mot.shaft_tip, cpl.seat_a)
    scr = LeadScrew("Tr8x2", SCREW_LEN * mm)
    setattr(asm, f"zscr_{nm}", scr)
    joint(cpl.seat_b, scr.bottom)


class BedCarrier(Part):
    """The bed's carrier (6061, machined: a 6mm plate under the bed with three tongues and, at each tongue's end, a
    vertical 5mm flange the Z carriage is screwed to, four M3x8 into its taps; each tongue a Ø10.5 bore for a T8 nut's body and
    four M3 taps on its 16mm circle for the nut's flange, which lies under the tongue). Built with the bed at its highest;
    the machine lowers it with `z`. Ports nut_l/nut_r/nut_b: the tongues' undersides at the nuts."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        top, bot = D.CARR_TOP, D.CARR_BOT
        self.plate = Box(235 * mm, 235 * mm, D.CARR_T * mm).at(0 * mm, 0 * mm, bot * mm)
        w = D.FLANGE_H
        # left and right tongues: from the plate's edge out to the carriage's face at x = +-185
        self.tongue_l = Box(74 * mm, 76 * mm, D.CARR_T * mm).at(-148 * mm, -130 * mm, bot * mm)
        self.tongue_r = Box(74 * mm, 76 * mm, D.CARR_T * mm).at(148 * mm, -130 * mm, bot * mm)
        self.tongue_b = Box(85 * mm, 118.5 * mm, D.CARR_T * mm).at(2.5 * mm, 170.75 * mm, bot * mm)
        self.flange_l = Box(5 * mm, 36 * mm, w * mm).at(-182.5 * mm, -150 * mm, (top - w) * mm)
        self.flange_r = Box(5 * mm, 36 * mm, w * mm).at(182.5 * mm, -150 * mm, (top - w) * mm)
        self.flange_b = Box(36 * mm, 5 * mm, w * mm).at(0 * mm, 217.5 * mm, (top - w) * mm)
        zc = D.Z_CH
        # the carriage's four M3 taps (20 x 20): through the flanges' faces toward the carriages
        self.screws_l = Holes(hole.clearance(M3), at=[xyz(y=(-150 + a) * mm, z=(zc + b) * mm) for a in (-10, 10) for b in (-10, 10)]
                              ).through(self.flange_l.right)
        self.screws_r = Holes(hole.clearance(M3), at=[xyz(y=(-150 + a) * mm, z=(zc + b) * mm) for a in (-10, 10) for b in (-10, 10)]
                              ).through(self.flange_r.left)
        self.screws_b = Holes(hole.clearance(M3), at=[xyz(x=a * mm, z=(zc + b) * mm) for a in (-10, 10) for b in (-10, 10)]
                              ).through(self.flange_b.front)
        for nm, tongue in (("l", self.tongue_l), ("r", self.tongue_r), ("b", self.tongue_b)):
            nx, ny = D.z_nut(nm)
            setattr(self, f"bore_{nm}", Holes(hole.bore(10.5 * mm, fit="slide"), at=[xyz(x=nx * mm, y=ny * mm)]).through(tongue.top))
            setattr(self, f"taps_{nm}", Holes(hole.tapped(M3), 5 * mm, at=[xyz(x=nx * mm + u, y=ny * mm + v) for u, v in T8.pattern()]
                                             ).through(tongue.bottom))
            setattr(self, f"under_{nm}", Datum.frame(at=(nx * mm, ny * mm, bot * mm), normal="-z"))
            self.port(f"nut_{nm}", getattr(self, f"under_{nm}"))
        self.join_frame = Datum.frame(at=(D.BED_CABLE_X * mm, D.BED_CABLE_Y * mm, bot * mm), normal="-z")
        self.port("join", self.join_frame, hardware=FERRULE_15)
