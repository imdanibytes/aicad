"""Sawhorses, a pair, from 2x4 pine.

Intake:
- purpose: a pair of sawhorses to carry a sheet of plywood in the driveway
  while it is cut (given);
- what it carries: the sheet, and the user's weight leaning on a board laid
  across the pair, taken as 100kg on one horse at the middle of its top,
  times 1.5 for leaning (assumed);
- height: about 700mm to the top (given);
- timber: ordinary 2x4, pine (given), at its actual size of 38 x 89mm
  (assumed; a 1.5 x 3.5 inch 2x4 is 38.1 x 88.9mm);
- stability: no wobble, no folding (given): so fixed legs, no hinges, and
  the legs splay both ways (assumed);
- plain or fancy: plain, a workshop horse, no finish (assumed);
- length of the top: 1000mm (assumed); the two horses 800mm apart, centre to
  centre, in the model (assumed; the user sets it when laying the board);
- tools and fixings: a mitre saw, a saw and chisel for the notches, a
  drill; 5 x 50mm deck screws and glue (assumed).

Options considered:
- A: the top on edge (38 wide, 89 deep), the legs notched round it (a
  saddle: each leg has a shoulder under the top and an ear up its side), a
  spreader across each pair of legs (chosen);
- B: the top laid flat (89 wide, 38 deep) on the legs' square-cut tops, the
  same legs and spreaders (`options/sawhorse_flat.py`, kept out of `parts/`
  because it fails two checks, and `aicad test` builds every file there).
  `aicad compare parts/sawhorse.py --option "flat options/sawhorse_flat.py"`:
  both 14 parts and 700mm high; A is 1019.95 x 1294.96mm and 15.7kg, B is
  1023.83 x 1310.1mm and 16.2kg; A passes 31 of 31 checks, B 27 of 31: the
  flat top bends at 12.0MPa under the design load against the 7MPa allowed
  (A: 5.1MPa, its section modulus 50.2 against 21.4 cm3) and sags 2.9mm
  against the 2.3mm limit (A: 0.5mm). B's top is wider (89mm) for the
  plywood to rest on, and it is simpler to cut, but it is not strong
  enough on 2x4 at this span, and its legs would hold only by screws into
  end grain. A's top is 38mm wide: a sheet rests on its edge, as on most
  workshop horses;
- C (not modelled): two A-frames hinged to fold. Rejected: the user asked
  for no folding;
- D (not modelled): a diagonal brace along the length in place of the
  rake. Rejected: the legs splay along the length too, as an A-frame does
  across, so each end braces the other with no extra piece.

Structure (the load decides the shape):
- the board puts the load on the top's upper edge, straight down; the top
  carries it as a beam between the two pairs of legs (700mm apart);
- the top rests on a shoulder cut in each leg (a notch, written out with
  `meeting` and `Cut`: the kit has no saddle) and the legs press on its
  sides: the two legs of a pair push in at the top equally, so no screw
  carries the thrust. Two 5 x 50mm screws through each leg's ear into the
  top, glued, hold it from lifting;
- each leg splays 18deg across the top and 10deg along it (both assumed,
  typical), so the feet stand wider than the top both ways and the horse
  stands without a brace along its length;
- a spreader across each pair of legs, on edge, its ends scribed to the
  legs' inner faces and screwed through them, stops the pair spreading
  under load or on a slippery drive: it is in tension.

Pieces of one horse (the cutting list; a leg is 694mm along its axis, from
`aicad measure`, so cut it from about 720mm of 2x4 with both ends level):
1 top 1000mm, 4 legs about 720mm, 2 spreaders about 300mm (coped to the
legs, so cut them long and fit them); 7 boards, 4.5m of 2x4, so two 2.4m
lengths a horse and four for the pair. Bought in, for the pair: 16 x 5 x
50mm deck screws (the ears into the tops), 16 x 5 x 75mm deck screws
(through the legs into the spreaders' ends), exterior wood glue on every
joint. The grain runs along every piece. Wood movement is not modelled; the
joints are glued and screwed, which a pine horse in the weather will test:
exterior glue and a coat of paint at the ends are advised (not modelled).

The model's legs are oblique prisms: a 38 x 89 section cut square to the
leg's axis would have a compound-angle end; here both ends are cut level
(horizontal), so the section is slightly skewed (about 2.6deg out of
square). The real leg is cut from square stock with level ends, the same
shape to within that skew.

Nothing in aicad checks strength: the beam and tip-over rules are `check()`s
of the model's own numbers. Pine is taken as E = 9 GPa and 7MPa allowable in
bending (assumed; typical design values for SPF no.2)."""
from math import cos, radians, tan

from aicad import (Angle, Assembly, Bolt, Box, Cut, Datum, Extrude, Length, Loft, Part, Pose, Sketch, Tool,
                   check, deg, meeting, mm, no_interference)

T = 38 * mm  # a 2x4's thickness (actual)
W = 89 * mm  # a 2x4's width (actual)
SCREW = Bolt(name="SCREW_5x50", d=5 * mm, head_d=9.5 * mm, head_h=3.5 * mm, nut_af=0 * mm, nut_h=0 * mm,
             clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 6 * mm})  # a 5 x 50mm deck screw
EAR_L = 50 * mm  # the screws through a leg's ear into the top
END_L = 75 * mm  # the screws through a leg into a spreader's end (the leg is 40mm thick)
G = 9.81  # m/s2
E_PINE = 9000  # MPa, a pine 2x4's modulus (assumed, typical)
F_BEND = 7  # MPa, its allowable bending stress (assumed, typical design value)
F_BEAR = 2.5  # MPa, its allowable compression across the grain (assumed, typical)
PERSON = 100  # kg on one horse, at the middle of its top (assumed)
LEANING = 1.5  # the factor for leaning rather than standing (assumed)
GIVEN_HEIGHT = 700 * mm  # the user's height, the number a stable footprint is held to
PILOT = SCREW.d * 0.7  # a softwood pilot is about 70% of the thread's diameter (typical), 3.5mm


def tan_of(angle) -> float:
    return tan(radians(angle / deg))


def cos_of(angle) -> float:
    return cos(radians(angle / deg))


class Top(Part):
    """The horse's top: a 2x4 on edge, along x, its bottom at z = 0."""

    material = "pine"
    length: Length = 1000 * mm

    def build(self):
        self.board = Box(self.length, T, W)  # the grain runs along x
        self.port("upper", self.board.top, load="down")  # the plywood board rests on the top's edge
        self.port("under", self.board.bottom, load="up")  # the legs' shoulders hold it up


class Leg(Part):
    """A leg: a 2x4 splayed both ways, both ends level. Its origin is the centre of its foot; its top section
    is shifted by (-sx * run, -sy * rise), so a leg with sx = sy = 1 stands out to +x and +y."""

    material = "pine"
    SX = 1
    SY = 1
    height: Length = 651 * mm
    wide: Length = 90 * mm  # the foot's and the top's size along x: 89 / cos(rake)
    thick: Length = 40 * mm  # along y: 38 / cos(splay)
    run: Length = 0 * mm  # the top's shift along x, foot to top
    rise: Length = 0 * mm  # along y

    def build(self):
        self.levels = Datum.offsets(self.origin, [0 * mm, self.height])
        top_shift = (-self.SX * self.run, -self.SY * self.rise)
        self.stock = Loft([
            Sketch.rect(self.wide, self.thick).on(self.levels[0]),
            Sketch.rect(self.wide, self.thick).on(self.levels[1], offset=top_shift),
        ])
        self.port("foot", self.stock.start, load="up")  # the driveway holds it up


class LegPP(Leg):
    SX = 1
    SY = 1


class LegPM(Leg):
    SX = 1
    SY = -1


class LegMP(Leg):
    SX = -1
    SY = 1


class LegMM(Leg):
    SX = -1
    SY = -1


class Spreader(Part):
    """A spreader: a 2x4 on edge, along y, standing on z = 0."""

    material = "pine"
    length: Length = 300 * mm

    def build(self):
        self.board = Box(T, self.length, W)


class Drill(Tool):
    """A drilled hole's body: a cylinder from its origin along +y."""

    d: Length = 5 * mm
    depth: Length = 50 * mm

    def build(self):
        self.axis = Datum.frame(normal="+y")
        self.bore = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.depth)


class Horse(Assembly):
    height: Length = 700 * mm  # floor to the top's upper edge
    length: Length = 1000 * mm  # the top
    legs_at: Length = 350 * mm  # the legs' tops, from the middle of the top along x
    splay: Angle = 18 * deg  # across
    rake: Angle = 10 * deg  # along
    ear: Length = 40 * mm  # how far the legs stand up beside the top
    seat: Length = 10 * mm  # how far each leg's shoulder reaches under the top
    spreader_at: Length = 200 * mm  # the spreader's lower edge above the floor
    ON_EDGE = True
    TOP = Top

    def geo(self) -> dict:
        """Every number the legs, the spreaders and the screws follow, from the params."""
        ta, tb = tan_of(self.splay), tan_of(self.rake)
        depth = W if self.ON_EDGE else T  # the top's depth (z)
        z_b = self.height - depth  # the top's underside
        H = z_b + self.ear  # the legs' length (the legs stand `ear` above the underside)
        w, d = T / cos_of(self.splay), W / cos_of(self.rake)  # a leg's section along y and x
        y_in_top = (T / 2 - self.seat - self.ear * ta) if self.ON_EDGE else 0 * mm
        y_top = y_in_top + w / 2  # the centre of a leg's top, from the middle line
        return dict(ta=ta, tb=tb, z_b=z_b, H=H, w=w, d=d, y_top=y_top, run=H * tb, rise=H * ta,
                    y_foot=y_top + H * ta, x_foot=self.legs_at + H * tb)

    def yc(self, z):  # a leg's centre line across (y, positive), at height z
        g = self.geo()
        return g["y_top"] + (g["H"] - z) * g["ta"]

    def xc(self, z):  # along (x, positive)
        g = self.geo()
        return self.legs_at + (g["H"] - z) * g["tb"]

    def screw_poses(self, sx, sy, z, dxs):
        """Poses for a screw through a leg's outer face at height z, driven in toward the middle."""
        y_out = self.yc(z) + self.geo()["w"] / 2
        turn = 180 * deg if sy > 0 else 0 * deg  # a Drill runs along +y
        return [Pose(sx * (self.xc(z) + dx), sy * y_out, z, turn) for dx in dxs]

    def build(self):
        g = self.geo()
        z_b, H = g["z_b"], g["H"]
        self.top = self.TOP(length=self.length).at(0 * mm, 0 * mm, z_b)
        leg_args = dict(height=H, wide=g["d"], thick=g["w"], run=g["run"], rise=g["rise"])
        self.leg_pp = LegPP(**leg_args).at(g["x_foot"], g["y_foot"], 0 * mm)
        self.leg_pm = LegPM(**leg_args).at(g["x_foot"], -g["y_foot"], 0 * mm)
        self.leg_mp = LegMP(**leg_args).at(-g["x_foot"], g["y_foot"], 0 * mm)
        self.leg_mm = LegMM(**leg_args).at(-g["x_foot"], -g["y_foot"], 0 * mm)
        self.legs = [self.leg_pp, self.leg_pm, self.leg_mp, self.leg_mm]

        # the spreaders: on edge, centred on the legs' line at their middle, long enough to reach the
        # legs' inner faces at their lowest corner (4mm in), and scribed to them by the cut
        z_s0, z_s1 = self.spreader_at, self.spreader_at + W
        z_mid = (z_s0 + z_s1) / 2
        reach = self.yc(z_s0) - g["w"] / 2 + 4 * mm  # the inner face's y at the lower edge, plus 4mm
        self.spreader_p = Spreader(length=2 * reach).at(self.xc(z_mid), 0 * mm, z_s0)
        self.spreader_m = Spreader(length=2 * reach).at(-self.xc(z_mid), 0 * mm, z_s0)

        # the top is housed in each leg: the shoulder is cut in the leg where the two overlap
        for name, leg in zip(("pp", "pm", "mp", "mm"), self.legs):
            if self.ON_EDGE:
                setattr(self, f"saddle_{name}", meeting(leg, self.top))
                setattr(self, f"notch_{name}", Cut(leg, by=getattr(self, f"saddle_{name}")))
        for name, sp in (("p", self.spreader_p), ("m", self.spreader_m)):
            for ln, leg in zip(("p", "m"), (self.leg_pp, self.leg_pm) if name == "p" else (self.leg_mp, self.leg_mm)):
                setattr(self, f"scribe_{name}{ln}", Cut(sp, by=leg))

        # screws: two through each leg's ear into the top (the +y legs high, the -y legs low, so the
        # two meet in the top at different heights), and two through each leg into the spreader's end
        dxs = (-22 * mm, 22 * mm)
        ear_z = {1: z_b + 12 * mm, -1: z_b + 28 * mm}
        sp_z = (z_s0 + 20 * mm, z_s0 + W - 20 * mm)
        top_poses = []
        for (sx, sy), leg in zip(((1, 1), (1, -1), (-1, 1), (-1, -1)), self.legs):
            ear = self.screw_poses(sx, sy, ear_z[sy], dxs) if self.ON_EDGE else []
            end = [p for z in sp_z for p in self.screw_poses(sx, sy, z, (0 * mm,))]
            top_poses += ear
            name = f"{'p' if sx > 0 else 'm'}{'p' if sy > 0 else 'm'}"
            shank = SCREW.clearances["normal"]  # the clearance hole in the leg, as deep as the leg
            if ear:
                setattr(self, f"clear_ear_{name}", Drill(d=shank, depth=EAR_L).at_each(ear))
                setattr(self, f"ear_holes_{name}", Cut(leg, by=getattr(self, f"clear_ear_{name}")))
            setattr(self, f"clear_end_{name}", Drill(d=shank, depth=END_L).at_each(end))
            setattr(self, f"leg_holes_{name}", Cut(leg, by=getattr(self, f"clear_end_{name}")))
            setattr(self, f"pilot_end_{name}", Drill(d=PILOT, depth=END_L - 5 * mm).at_each(end))
            sp = self.spreader_p if sx > 0 else self.spreader_m
            setattr(self, f"sp_holes_{name}", Cut(sp, by=getattr(self, f"pilot_end_{name}")))
        if top_poses:
            self.pilot_top = Drill(d=PILOT, depth=EAR_L - 5 * mm).at_each(top_poses)
            self.top_holes = Cut(self.top, by=self.pilot_top)

    def load_n(self) -> float:
        """The design load on one horse, newtons."""
        return PERSON * G * LEANING

    def checks(self):
        g = self.geo()
        span = 2 * self.legs_at / mm  # the top's span between the legs' tops, mm
        p = self.load_n()
        depth, width = (W, T) if self.ON_EDGE else (T, W)  # the top's section: depth along z, width across
        z_mod = (width / mm) * (depth / mm) ** 2 / 6  # section modulus, mm3
        i_sec = (width / mm) * (depth / mm) ** 3 / 12  # second moment, mm4
        stress = p * span / 4 / z_mod  # MPa: a point load at the middle of the span
        sag = p * span ** 3 / (48 * E_PINE * i_sec)  # mm
        yield check(f"the top bends under {PERSON}kg x {LEANING} at its middle within {F_BEND}MPa (assumed, typical "
                    "pine design value)", stress <= F_BEND)
        yield check(f"the top sags under it by under 1/300 of its span (typical)", sag <= span / 300)
        seat = (self.seat if self.ON_EDGE else g["w"]) / mm * g["d"] / mm  # one leg's bearing under the top, mm2
        yield check(f"the legs' shoulders bear on the top across the grain within {F_BEAR}MPa (assumed, typical)",
                    p / 4 / seat <= F_BEAR)
        outer_x = g["x_foot"] + g["d"] / 2  # where the feet end along x
        yield check("a load at the top's end stays over the feet: the top reaches no further than the feet "
                    "(the horse does not rock when someone stands at its end)", self.length / 2 <= outer_x)
        across = 2 * (g["y_foot"] + g["w"] / 2)  # the feet's overall width across
        yield check("the feet stand 0.7 x the 700mm the user asked for wide across or more (about 490mm), so a "
                    "board's overhang does not tip it (typical)", across >= 0.7 * GIVEN_HEIGHT)
        for leg in self.legs:
            yield no_interference(leg, self.top)
        yield no_interference(self.leg_pp, self.leg_pm)
        yield no_interference(self.leg_mp, self.leg_mm)
        yield no_interference(self.spreader_p, self.leg_pp)
        yield no_interference(self.spreader_p, self.leg_pm)
        yield no_interference(self.spreader_m, self.leg_mp)
        yield no_interference(self.spreader_m, self.leg_mm)


class SawhorsePair(Assembly):
    """Two horses, their tops parallel, 800mm apart centre to centre."""

    apart: Length = 800 * mm
    HORSE = Horse

    def build(self):
        self.near = self.HORSE().at(0 * mm, -self.apart / 2, 0 * mm)
        self.far = self.HORSE().at(0 * mm, self.apart / 2, 0 * mm)

    def checks(self):
        yield no_interference(self.near, self.far)


__main_part__ = SawhorsePair
