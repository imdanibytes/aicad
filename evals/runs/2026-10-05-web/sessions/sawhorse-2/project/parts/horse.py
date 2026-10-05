"""One sawhorse of the pair (parts/sawhorse.py holds the intake, the options and the bill of materials).

A 2x4 top beam on edge, four 2x4 legs splayed outward both across and along the beam (a compound
splay), two lower rails (one across each pair of legs) and a lengthwise stretcher over the rails.
Every board is its own part, in pine; the joints are written out with meeting() and Cut() because the
wood kit's joints need a square corner and a splayed leg meets the beam at an angle.

    uv run aicad build parts/horse.py
"""
import math

from aicad import (
    Assembly, Bolt, Box, Cut, Datum, Holes, Length, Part, Angle, Tool, check, clearance, deg, meeting, mm,
    no_interference,
)

# A nominal 2x4 is 38 x 89mm once dried and planed: https://en.wikipedia.org/wiki/Dimensional_lumber
T, W = 38 * mm, 89 * mm

# A wood screw has no catalog entry: the shank is 5mm, the clearance hole through the outer board 5.5mm, a
# pilot in the board it bites into is drilled by the maker (the bill of materials in parts/sawhorse.py).
# https://plankbuild.com/blog/how-to-build-sawhorses/ joins the legs with 2-1/2in (64mm) screws; 80mm here, so it
# also goes through the beam's 18mm core (38mm less a 10mm notch each side) and into the leg on its far side
SCREW = Bolt(name="wood_screw_5x80", d=5 * mm, head_d=10 * mm, head_h=4 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 6 * mm})

# Strength of the timber, EN 338 class C16 (the usual sawn pine): f_m,k = 16 N/mm2 (bending),
# https://www.engineeringtoolbox.com/structural-softwood-strength-classes-d_1804.html
F_MK = 16.0
# Eurocode 5 design strength = f_m,k * k_mod / gamma_M; k_mod 0.65 (service class 3, outdoors, medium-term load)
# and gamma_M 1.3 for solid timber: https://calcs.com/docs/calculators/eu/beams/EUtimberCustomComplexBeam
F_MD = F_MK * 0.65 / 1.3  # 8.0 N/mm2
LOAD = 1500.0  # N: a 100kg user leaning, times 1.5, all of it on one horse (assumed)
PUSH = 0.2  # a sideways push of 20% of the load at the beam's top (assumed)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class Beam(Part):
    """The top beam, a 2x4 on edge: a stiff section under the board, a narrow top the board rests on."""

    process = "none"  # carpentry, not a print
    material = "pine"
    length: Length = 900 * mm  # a 36in beam is the usual length: https://plankbuild.com/blog/how-to-build-sawhorses/

    def build(self):
        self.stock = Box(self.length, T, W)  # x along the beam, y its thickness, z its depth
        self.port("top", self.stock.top, load="down")  # the board rests here and presses down into it
        self.port("side", self.stock.back)  # the beam's +y side, for the gap between the two horses


class Leg(Part):
    """A leg: a 2x4 modelled straight (its length along z), its wide face along v. The assembly tilts it
    and cuts its foot and top flat with a Tool. Screws go in from the outer face (the side away from the
    beam), measured from the leg's top along its axis."""

    process = "none"  # carpentry, not a print
    material = "pine"
    outer = "-u"  # the side that faces away from the beam
    length: Length = 1000 * mm
    beam_s1: Length = 85 * mm  # the two screws into the beam, near its top
    beam_s2: Length = 125 * mm
    rail_s: Length = 560 * mm  # the two screws into the rail's end
    across: Length = 20 * mm  # screws sit this far either side of the leg's centreline
    screw: Bolt = SCREW

    def build(self):
        self.stock = Box(T, W, self.length)
        face = self.stock.side[self.outer]
        mid = self.length / 2  # a face's offsets run from its centre
        a = self.across
        self.to_beam = Holes(clearance(self.screw), at=[(-a, self.beam_s1 - mid), (a, self.beam_s2 - mid)]).through(face)
        self.to_rail = Holes(clearance(self.screw), at=[(-a, self.rail_s - mid), (a, self.rail_s - mid)]).through(face)


class RightLeg(Leg):  # the leg on the +y side of the beam: its outer face is the other one
    outer = "+u"


class Rail(Part):
    """A lower rail across a pair of legs, flat, its ends housed in the legs."""

    process = "none"  # carpentry, not a print
    material = "pine"
    length: Length = 290 * mm

    def build(self):
        self.stock = Box(self.length, W, T)  # x across the horse, y along the beam, z thin


class Stretcher(Part):
    """The lengthwise stretcher over the two rails, tying the two ends of the horse together."""

    process = "none"  # carpentry, not a print
    material = "pine"
    length: Length = 1100 * mm

    def build(self):
        self.stock = Box(self.length, W, T)


class Trim(Tool):
    """A block that squares a leg's foot or top off: a plane the maker saws to."""

    def build(self):
        self.block = Box(3000 * mm, 3000 * mm, 200 * mm)


class Horse(Assembly):
    height: Length = 700 * mm  # floor to the top of the beam (given: about 700mm)
    beam_length: Length = 900 * mm
    splay_x: Angle = 15 * deg  # each leg leans out along the beam (typical 15deg: plankbuild, Fine Homebuilding)
    splay_y: Angle = 15 * deg  # and across it
    notch: Length = 10 * mm  # how far a leg's top bites into the beam's face (a third of 38mm at most)
    rail_height: Length = 230 * mm  # floor to the middle of the rails

    def build(self):
        H, L = self.height / mm, self.beam_length / mm
        t, w = T / mm, W / mm
        tx, ty = math.tan(self.splay_x / deg * math.pi / 180), math.tan(self.splay_y / deg * math.pi / 180)
        zr = self.rail_height / mm

        self.beam = Beam(length=self.beam_length).at(0 * mm, 0 * mm, (H - w) * mm)
        self.floor_trim = Trim().at(0 * mm, 0 * mm, -200 * mm)
        self.top_trim = Trim().at(0 * mm, 0 * mm, H * mm)

        # A leg's axis through (sx * xl, sy * yl) at the beam's top, leaning out by tx along x and ty along y
        # as it goes down. Its inner face sits `notch` into the beam's face there.
        xl = L / 2 - 20 - w / 2  # the leg's outer top corner 20mm in from the beam's end
        self._legs = []
        leg_data = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                d = (sx * tx, sy * ty, -1.0)
                norm = math.sqrt(sum(c * c for c in d))
                n = tuple(c / norm for c in d)  # down the leg's axis
                v = (math.cos(math.atan(tx)), 0.0, -sx * math.sin(math.atan(tx)))  # the leg's wide face, along x
                u = _cross(v, n)  # across its thickness: close to y
                uy = abs(u[1])
                yl = t / 2 - self.notch / mm + (t / 2) / uy
                leg_data.append((sx, sy, n, uy, yl))
        self._uy = leg_data[0][3]
        self._yl = leg_data[0][4]

        lift = 60.0  # the datum sits this far above the beam's top along the axis
        length = (H + lift) / (-leg_data[0][2][2]) + 60  # reaches below the floor
        i = 0
        for sx, sy, n, uy, yl in leg_data:
            k = lift / (-n[2])
            p = (sx * xl - n[0] * k, sy * yl - n[1] * k, H - n[2] * k)
            frame = Datum.frame(at=(p[0] * mm, p[1] * mm, p[2] * mm), normal=n, turn=90 * deg)
            setattr(self, f"frame_{i}", frame)
            s1, s2 = (lift + 25) / (-n[2]), (lift + 65) / (-n[2])  # axis distances of screws into the beam
            rail_s = (H + lift - zr) / (-n[2])
            cls = Leg if sy < 0 else RightLeg
            leg = cls(length=length * mm, beam_s1=s1 * mm, beam_s2=s2 * mm, rail_s=rail_s * mm)
            setattr(self, f"leg_{i}", leg.on(frame))
            i += 1
        legs = [getattr(self, f"leg_{j}") for j in range(4)]
        for j, leg in enumerate(legs):
            setattr(self, f"floor_cut_{j}", Cut(leg, by=self.floor_trim))
            setattr(self, f"top_cut_{j}", Cut(leg, by=self.top_trim))

        # rails: each spans the inner faces of a leg pair at its height, 2.4mm past the lower edge's face so the
        # slope of the leg face leaves a housing 2.4mm deep at the rail's lower edge and a third of the leg at its top
        def y_in(z):  # a leg's inner face, at height z
            return self._yl + (H - z) * ty - (t / 2) / self._uy

        rail_len = 2 * (y_in(zr - t / 2) + 2.4)
        xr = lambda sx: sx * (xl + (H - zr) * tx)
        for j, sx in enumerate((-1, 1)):
            setattr(self, f"rail_{j}", Rail(length=rail_len * mm).at(xr(sx) * mm, 0 * mm, (zr - t / 2) * mm, turn=90 * deg))
        self.stretcher = Stretcher(length=2 * (xl + (H - zr) * tx + w / 2) * mm).at(
            0 * mm, 0 * mm, (zr + t / 2 - 12.7) * mm)  # housed 12.7mm (a third of the rail) into each rail's top

        # joints, written out: the beam is notched where a leg meets it, a leg is housed where a rail meets it,
        # a rail is housed where the stretcher crosses it. The notch and each housing are the overlap itself.
        for j, leg in enumerate(legs):
            m = meeting(self.beam, leg)
            setattr(self, f"notch_m{j}", m)
            setattr(self, f"notch_{j}", Cut(self.beam, by=m))
            rail = self.rail_0 if j < 2 else self.rail_1
            m = meeting(leg, rail)
            setattr(self, f"housing_m{j}", m)
            setattr(self, f"housing_{j}", Cut(leg, by=m))
        for j, rail in enumerate((self.rail_0, self.rail_1)):
            m = meeting(rail, self.stretcher)
            setattr(self, f"lap_m{j}", m)
            setattr(self, f"lap_{j}", Cut(rail, by=m))

        self.port("beam_side", self.beam.side)  # +y side of the beam: the pair measures the gap between these

        # loads: the floor holds each foot up
        for j in range(4):
            self.port(f"foot_{j}", getattr(self, f"floor_cut_{j}").faces, load="up")

    def checks(self):
        legs = [getattr(self, f"leg_{j}") for j in range(4)]
        for leg in legs:
            yield no_interference(leg, self.beam)
        for j, leg in enumerate(legs):
            yield no_interference(leg, self.rail_0 if j < 2 else self.rail_1)
        for rail in (self.rail_0, self.rail_1):
            yield no_interference(rail, self.stretcher)

        H, t, w = self.height / mm, T / mm, W / mm
        tx = math.tan(self.splay_x / deg * math.pi / 180)
        ty = math.tan(self.splay_y / deg * math.pi / 180)
        # the beam's bending: a point load at midspan between the legs (worst case), the beam on edge
        span = self.beam_length / mm - 2 * (20 + w / 2)
        stress = LOAD * span / 4 / (t * w * w / 6)
        yield check(f"beam on edge: bending stress {stress:.1f} N/mm2 under {LOAD:.0f}N at midspan is within the "
                    f"design strength {F_MD:.1f} N/mm2 (C16: f_m,k {F_MK:.0f} x 0.65 / 1.3, Eurocode 5)", stress <= F_MD)
        # tipping across the beam: the load acts over the beam's line, a push of 20% of it at the top
        xl = self.beam_length / mm / 2 - 20 - w / 2
        foot = self._yl + H * ty + (t / 2) / self._uy
        yield check(f"stable across the beam: restoring moment {LOAD * foot / 1000:.0f}Nm of the load over the feet "
                    f"(half-width {foot:.0f}mm) against a sideways push of {PUSH * 100:.0f}% of it at the top, "
                    f"{PUSH * LOAD * H / 1000:.0f}Nm, with a safety factor of 1.5", LOAD * foot >= 1.5 * PUSH * LOAD * H)
        foot_x = xl + H * tx + w / 2
        yield check(f"stable along the beam: restoring moment {LOAD * foot_x / 1000:.0f}Nm (half-length {foot_x:.0f}mm) "
                    "against the same push, with a safety factor of 1.5", LOAD * foot_x >= 1.5 * PUSH * LOAD * H)
        yield check(f"each leg's top bites {self.notch / mm:.0f}mm into the beam: at most a third of its thickness "
                    "(typical, so the beam keeps a third of its section there)", self.notch <= T / 3)
        yield check("legs splay 10 to 20deg across and along the beam (typical: 15deg)",
                    10 <= self.splay_x / deg <= 20 and 10 <= self.splay_y / deg <= 20)
        yield check("the rails tie each pair of legs in the lower half of the horse's height",
                    self.rail_height + T / 2 <= self.height / 2)


__main_part__ = Horse
