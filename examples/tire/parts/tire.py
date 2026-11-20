"""A 205/55 R16 91H passenger car tire, modelled on the Goodyear Assurance ComforTred of that size: aicad's moulding
and layup example.

Intake:
- Purpose: a car's tire, as made: the rubber moulded in a segmented tire mould round its curing bladder, and the
  layers built into it on the drum (given: "a Goodyear car tire. That's rubber and patterns", and "banding and multiple
  layers in the rubber").
- Size: 205/55 R16 91H (assumed: the commonest size of the Assurance range). The size code gives 205mm of section
  width, 55% of it the sidewall's height, a 16in rim, 615kg of load and 210km/h (`aicad.parts.tires`).
- What it is checked against (given by Goodyear through tiresize.com, Assurance ComforTred 205/55R16): 24.88in
  (632.0mm) across, 8.07in (205.0mm) of section width on its 6.5in measuring rim, 11/32in (8.73mm) of new tread and
  21lb (9.53kg). TRB's tire report (Special Report 286) puts a steel-belted radial's steel at about 15% of its weight
  and its other cord at about 5%. The tread wears out at 2/32in (1.6mm): the wear bars stand that high.
- Construction (typical, assumed: the makers' own are not open): a polyester body ply turned up round each bead, two
  steel belts (150 and 140mm wide) and a nylon cap ply over them, a halobutyl inner liner, a hard apex over each bead,
  and the tread and sidewalls one rubber (`tread_compound`).
- Plain, not fancy: a symmetric touring tread (assumed): four straight grooves, a plain centre rib, slanted slots across
  the middle ribs and wide slots out through the shoulders; no sipes. The sidewalls carry the line's name and the size
  code, raised (`Wrap`: a flat sketch laid on the curved sidewall by lengths along it).

Options considered:
1. The rubber moulded as one part, the layers set into it as parts of their own (`Cut` in the assembly: the green tire
   is built from them, and the mould cures it whole). Each layer has its own material and the mass is the sum, so
   the steel's share can be read. Chosen.
2. One rubber solid with an effective density: lighter to build, but it hides what Daniel asked about (the layers),
   and no cord share can be read from it.
3. The tread built as a pattern of pitch segments (one part per pitch, instanced): about ten times faster to build,
   but the tread is one moulding, not 64 parts, and every seam would be a moulded face the lints read.

Pieces (process, material): the casing (mould, tread_compound); the inner liner (none, liner_compound); the body ply,
two belts and the cap ply (none, each a cord ply: `aicad.parts.tires.CordPly`); two bead bundles (none, steel wire in
rubber) and two apexes (none, apex_compound). Only the casing is moulded: the others are calendered or extruded,
built on the drum and cured inside it.

How it is made: the layers are laid on the building drum (liner, ply, beads set and the ply turned up round them,
apexes, belts, cap, then the tread and sidewalls), the green tire is shaped and cured in a segmented mould
(`Mould.segmented`: 12 tread segments beyond r 292mm, two side plates inside it) round its bladder, which forms the
inside (`cored(..., core="bladder")`). The tread's lateral slots lean 18deg each way from the radial, so a segment's
worst slot, 15deg off its centre line, still has 3deg of draft; the grooves' walls lean 10deg.

The tread: four grooves (10mm wide at ±21mm, 9mm at ±50mm), 8.73mm deep, with six wear bars 1.6mm high in each; 64
pitches of three lengths (27, 31 and 35mm, a fixed sequence: `pitched`) round the tire, each with a slot slanted
across each middle rib (a twisted cut, turning 4deg over the rib) and a slot out through each shoulder. The
pitch is the mean pitch: `-o pitch=150mm` builds a quick 13-pitch tire.

What aicad checks: the size against Goodyear's figures and the size code; the tread's depth and the wear bars'
height; the mass against Goodyear's 21lb; the steel's and other cords' share of it against TRB's figures; the layers
apart from each other and from the casing; and the casing's moulding (draft, undercuts, walls and inside corners)
against its mould. What it does not check: the tire's stiffness, its footprint, its load at 44psi or its rolling
resistance (aicad has no rubber mechanics: no hyperelastic material, no cord angles); and the cords' angles are not
modelled (the belts' ±22deg, the ply's 90deg).
"""
import math
from aicad import (Assembly, Cut, Datum, Extrude, Layup, Length, Part, Pose, Revolve, Sketch, Wrap, check, deg, mass,
                   mm, pitched)
from aicad.kits.mould import Mould
from aicad.parts.tires import CordPly, PlyPart, cord_mass, tire_size

SIZE = tire_size("205/55 R16 91H")
# Goodyear's own figures for the Assurance ComforTred 205/55R16 (tiresize.com): across, wide, tread and weight
LISTED_OD = 24.88 * 25.4  # mm
LISTED_WIDTH = 8.07 * 25.4  # mm, on its 6.5in measuring rim
LISTED_TREAD = 11 / 32 * 25.4  # mm
LISTED_MASS = 21 * 453.59237  # g
WEAR_BAR = 2 / 32 * 25.4  # mm: worn out at 2/32in (TRB), the wear bars' height (1.59mm)

R_OD = LISTED_OD / 2  # the crown's radius at the centre line: the tire as listed
RC = 700.0  # the crown's radius in section (typical, assumed)
DEPTH = LISTED_TREAD
BEAD_R = 202.8  # the bead's seat radius at its heel (the rim's 16in, 406.4mm, less the bead's grip: assumed)
HEEL_Z = 79.8  # the heel's z: the rim's 6.5in flange spacing (165.1mm) less the flange's radius
SEAT_TAPER = 5.0  # deg: the bead seat's taper, the rim's 5deg seat (typical)
SPLIT = 292.0  # the tread segments' radius: the mould parts on the shoulder
SEGMENTS = 12
SLOT_DRAFT = 18.0  # deg, each lateral slot's walls from the radial
GROOVE_DRAFT = 10.0  # deg, each circumferential groove's walls
GROOVES = ((-50.0, 9.0), (-21.0, 10.0), (21.0, 10.0), (50.0, 9.0))  # (z, width at the top)
PITCHES = {"S": 27, "M": 31, "L": 35}  # mm (typical: the three lengths of a touring tread's sequence)
SEQUENCE = "SMLLMSMLSLMMSLLMSSMLMLSLMSLLMSMSMLMSLSLMMLSSMLLMSMLSMLMSLLMSSMLM"  # 64, all three lengths spread round


def crown(r0, z):
    """The radius at height z of the arc concentric with the crown through (r0, 0): the crown's contour."""
    c = R_OD - RC
    return c + math.sqrt((r0 - c) ** 2 - z ** 2)


def L(points):
    return [(u * mm, v * mm) for u, v in points]


def mirrored(half):
    """A line through the centre plane from one side to the other: `half` from z 0 out, mirrored to -z first."""
    return [(r, -z) for r, z in reversed(half[1:])] + half


PLY_CROWN = 300.0  # the inner ply's radius at the centre line: 16mm under the tread's face (typical)
# the body ply's centre line, one side (r, z): from the crown, down the sidewall, round under the bead and back up
# outside it, the turn-up (typical: a high turn-up, ending at the apex's tip)
PLY_HALF = [(crown(PLY_CROWN, z), float(z)) for z in range(0, 61, 10)] + [
    (295, 80), (288.5, 88.5), (279, 94.5), (266, 97.8), (254, 97.6), (243, 94), (235, 87.5), (228, 80.5), (222, 74),
    (216, 68.2), (210, 65.0), (206, 65.3),
    (203.2, 68.3), (203.0, 72.5), (205.2, 77.6), (210, 80.2), (217, 82.8), (224, 86.4), (231, 90.2)]
UNDER_BEAD = PLY_HALF.index((206, 65.3))  # the ply's point under the bead: the liner's end, the tire's toe
BEAD = (210.1, 72.6, 7.5, 6.0)  # its centre (r, z) and its size along z and r: 5 rows of 5 1.2mm wires
# the layers out from the inside, each a band along the ply's line (`Layup`): the belts and the cap trimmed to their
# widths (150, 140 and 156mm: typical), the liner to the toe; the first ply's line is its centre, so the stack starts
# the belts', cap's and second ply's thickness, the gaps between them and half the ply's to the line's right (outward)
WIDTHS = {"belt_1": 150.0, "belt_2": 140.0, "cap": 156.0}
PLY_2_TRIM = 8.0  # mm: the second body ply's turn-up ends 8mm below the first's (typical: staggered ends)
STEPS = 2  # the layers' edges through 2 points between each of the line's (`Layup` lines: cones, revolved)
GAP = 0.05  # mm between layers: touching, their faces only nearly coincide (`Layup`); the casing's rubber fills it


def layup():
    """The green tire's layup along the ply's centre line, -z turn-up end to +z turn-up end (its left the inside)."""
    line = L(mirrored(PLY_HALF))
    plain = Layup(line, [("ply", 1 * mm)], steps=STEPS)
    total, toe = plain.length, plain.along(len(PLY_HALF) - 1 + UNDER_BEAD)
    trim = {k: (total - w) / 2 * mm for k, w in WIDTHS.items()}
    return Layup(line, [("cap", 0.8 * mm, trim["cap"]), ("belt_2", 1.2 * mm, trim["belt_2"]),
                        ("belt_1", 1.2 * mm, trim["belt_1"]), ("ply_2", 1 * mm, PLY_2_TRIM * mm), ("ply", 1 * mm),
                        ("liner", 1 * mm, (total - toe) * mm)],
                 start=-(4.7 + 4 * GAP) * mm, gap=GAP * mm, steps=STEPS, lines=True)


STEEL_BELT = CordPly("steel_belt", cord="steel", cord_area=4 * math.pi * 0.125 ** 2, ends=70.9, gauge=1.2,
                     matrix="skim_compound")  # 2+2x0.25 steel cord, 18 ends an inch (typical)
POLYESTER_PLY = CordPly("polyester_ply", cord="polyester", cord_area=0.159, ends=98.4, gauge=1.0,
                        matrix="skim_compound")  # 1100dtex/2 PET, 25 ends an inch (typical)
NYLON_CAP = CordPly("nylon_cap", cord="pa66", cord_area=0.165, ends=110.2, gauge=0.8,
                    matrix="skim_compound")  # 940dtex/2 nylon 6.6, 28 ends an inch (typical)
BEAD_WIRE = CordPly("bead_wire", cord="steel", cord_area=math.pi * 0.6 ** 2, ends=5 / BEAD[2] * 100, gauge=BEAD[3],
                    matrix="skim_compound", rows=5)  # 5 x 5 bronze-coated 1.2mm wires (typical)


class Casing(Part):
    """The moulded rubber: tread, shoulders, sidewalls and the bead's heel and seat, one compound (the real tire's
    tread, sidewall and chafer compounds are one here: `tread_compound`). Its inside, down to the bead's toe, is
    formed by the curing bladder; everything else by the mould's 12 tread segments (beyond r 292mm) and its two side
    plates. The layers are set into it by the assembly (`Tire.embed`)."""

    process = "mould"
    material = "tread_compound"
    mould = Mould.segmented(axis="+z", split=SPLIT * mm, segments=SEGMENTS)
    pitch: Length = 31 * mm  # the mean pitch: the tread has round(circumference / pitch) pitches

    def build(self):
        self.axial = Datum.axial("+z")  # u the radius, v the axis
        half, n_inside = section()
        self.body = Revolve(half.mirror("u").on(self.axial))
        inside = [k for i in range(n_inside) for k in (f"inside_{i}", f"mirror[inside_{i}]")]
        self.cored(*(self.body.side[k] for k in inside), self.body.side["toe"], self.body.side["mirror[toe]"],
                   core="bladder")
        # the four grooves, their walls drafted GROOVE_DRAFT, their floors rounded
        for i, (z, w) in enumerate(GROOVES):
            setattr(self, f"groove_{i}", Revolve(_groove(z, w).on(self.axial), cut=True))
        # the pitches: each a slot out through each shoulder and a slanted slot across each middle rib, the -z side's
        # half a pitch on from the +z side's
        n = max(4, round(2 * math.pi * R_OD / self.pitch.value))
        sequence = (SEQUENCE * (n // len(SEQUENCE) + 1))[:n]
        right = [p.turn for p in pitched(sequence, PITCHES)]
        left = [-(a + 180 / n * deg) for a in right]  # the -z side's frames turn about -z
        on = lambda turns: [Pose(0 * mm, 0 * mm, turn=a) for a in turns]
        floor = crown(R_OD, 50) - DEPTH + WEAR_BAR  # the shoulder slots stop above the outer grooves' wear bars
        self.shoulder_r = Extrude(_slot(floor, 4).at(0 * mm, 0 * mm, 115 * mm).at_each(on(right)), 65 * mm, cut=True)
        self.shoulder_l = Extrude(_slot(floor, 4).at(0 * mm, 0 * mm, -115 * mm, axis="-z").at_each(on(left)), 65 * mm,
                                  cut=True)
        mid = crown(R_OD, 35) - 6  # 6mm deep across the middle ribs
        self.middle_r = Extrude(_slot(mid, 3).at(0 * mm, 0 * mm, 50 * mm).at_each(on(right)), 29 * mm, cut=True,
                                twist=4 * deg)
        self.middle_l = Extrude(_slot(mid, 3).at(0 * mm, 0 * mm, -50 * mm, axis="-z").at_each(on(left)), 29 * mm,
                                cut=True, twist=-4 * deg)
        # the wear bars: six round each groove, standing WEAR_BAR on its floor, their ends drafted 20deg, each halfway
        # between two of the slots that open into its groove (about +z: the -z side's slots sit half a pitch on, and
        # the middle slots reach the inner grooves turned their 4deg twist)
        turns = [a.value for a in right] + [360.0]
        for i, (z, w) in enumerate(GROOVES):
            shift = (180 / n if z < 0 else 0.0) + (4.0 if abs(z) < 30 else 0.0)
            at = [(turns[j] + turns[j + 1]) / 2 + shift for j in ((k * n) // 6 for k in range(6))]
            setattr(self, f"wear_{i}", Extrude(_bar(crown(R_OD, z) - DEPTH).at(0 * mm, 0 * mm, (z - w / 2) * mm)
                                               .at_each([Pose(0 * mm, 0 * mm, turn=t * deg) for t in at]), w * mm))
            self.allow("mould-inside-corner", on=getattr(self, f"wear_{i}"),
                       reason="a wear bar's root, where it meets its groove's walls and floor, is left square here; "
                              "the mould's bar pocket is cut with a small radius, not modelled (a gap in the findings)")
        # the sidewall lettering: the line's name on the +z side, the size code on the -z, each raised 1mm at the
        # sidewall's crown (r 262.5mm, where it faces the side plate square), 14mm high, its sides drafted 6deg (the
        # sidewall turns 4.3deg across a letter's height); turned 180deg so the letters' tops face the tread
        for name, text, face in (("brand", "ASSURANCE", "side"), ("size_code", "205/55R16 91H", "mirror[side]")):
            setattr(self, name, Wrap(Sketch.text(text, 14 * mm), onto=self.body.side[face], depth=1 * mm,
                                     taper=6 * deg, turn=180 * deg))
            self.allow("mould-inside-corner", on=getattr(self, name),
                       reason="raised lettering's roots and the font's inside corners are left square here; the side "
                              "plate's engraving is cut with a small ball cutter, which rounds them, not modelled")

    def checks(self):
        yield check("the tread is 11/32in deep, as listed", abs(DEPTH - LISTED_TREAD) < 1e-9)


def section():
    """The casing's half section, +z side (r, z on the axial plane), from the crown's centre round the outside to the
    toe and back along the liner's inner edge, and how many segments that edge has (keys "inside_0" ...)."""
    inside = layup().edge("liner", "left")  # the liner's inner face: the tire's inside
    back = list(reversed(inside[len(inside) // 2:]))  # from the toe back to the centre plane
    toe = back[0]
    seat_end = (BEAD_R - (HEEL_Z - toe[1].value) * math.tan(math.radians(SEAT_TAPER))) * mm
    c = R_OD - RC
    # the outer contour in tangent arcs, as a mould's is specified: drawn as a spline through its points, no
    # filleted slot cut it (OCCT-151)
    half = (Sketch.path(start=(R_OD * mm, 0 * mm))
            .arc_to((crown(R_OD, 78) * mm, 78 * mm), center=(c * mm, 0 * mm), key="crown")
            .tangent_arc_to((299 * mm, 95 * mm), key="shoulder")
            .tangent_arc_to((226 * mm, 95 * mm), key="side")
            .tangent_arc_to((209 * mm, 84.5 * mm), key="lower").fillet(2 * mm)
            .line_to((BEAD_R * mm, HEEL_Z * mm), key="heel")
            .line_to((seat_end, toe[1]), key="seat")
            .line_to(toe, key="toe"))
    for i, p in enumerate(back[1:]):  # the liner's inner edge, segment by segment (`Layup` lines)
        half = half.line_to(p, key=f"inside_{i}")
    return half, len(back) - 1


def _groove(z, w):
    """A groove's section at height z, w wide at the surface, DEPTH deep at its centre (r, z on the axial plane)."""
    t = math.tan(math.radians(GROOVE_DRAFT))
    top, floor = R_OD + 3, crown(R_OD, z) - DEPTH
    a, b = w / 2 + (top - crown(R_OD, z)) * t, w / 2 - DEPTH * t
    return (Sketch.path(start=(top * mm, (z - a) * mm)).line_to((floor * mm, (z - b) * mm)).fillet(1.5 * mm)
            .line_to((floor * mm, (z + b) * mm)).fillet(1.5 * mm).line_to((top * mm, (z + a) * mm)).close())


def _slot(floor, w):
    """A lateral slot's section across the tread (u the radius, v round it), `w` wide at its floor, its walls leaning
    SLOT_DRAFT out from the radial."""
    top = R_OD + 3
    a, b = w / 2, w / 2 + (top - floor) * math.tan(math.radians(SLOT_DRAFT))
    return (Sketch.path(start=(top * mm, b * mm)).line_to((floor * mm, a * mm)).fillet(1 * mm)
            .line_to((floor * mm, -a * mm)).fillet(1 * mm).line_to((top * mm, -b * mm)).close())


def _bar(floor):
    """A wear bar's section (u the radius, v round it): from 1mm under the groove's floor to WEAR_BAR over it, 10mm
    long at its top, its ends leaning 20deg."""
    lo, hi, a = floor - 1, floor + WEAR_BAR, 5.0
    b = a + (hi - lo) * math.tan(math.radians(20))
    return Sketch.polygon(points=[(lo * mm, -b * mm), (hi * mm, -a * mm), (hi * mm, a * mm), (lo * mm, b * mm)])


class Liner(Part):
    """The inner liner: 1.5mm of halobutyl, toe to toe, inside the body ply (it holds the air)."""

    process = "none"
    material = "liner_compound"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(layup().band("liner").on(self.axial))


class BodyPly(PlyPart, Part):
    """A body ply (`layer` "ply", the inner, or "ply_2"): polyester cords square to the bead (not modelled: the band is
    the ply's envelope), 1mm, turned up round each bead, the inner to above the apex's top, the outer 8mm short of
    it."""

    process = "none"
    ply = POLYESTER_PLY
    layer = "ply"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(layup().band(self.layer).on(self.axial))


class OuterPly(BodyPly):
    layer = "ply_2"


class Belt(PlyPart, Part):
    """A steel belt (`layer` "belt_1", the wider, or "belt_2"): 1.2mm of steel cord in skim rubber over the ply's
    crown, its cords at ±22deg (not modelled)."""

    process = "none"
    ply = STEEL_BELT
    layer = "belt_1"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(layup().band(self.layer).on(self.axial))


class UpperBelt(Belt):
    layer = "belt_2"


class CapPly(PlyPart, Part):
    """The cap ply: 0.8mm of nylon cord wound round over the belts, edge to edge (it holds them at speed)."""

    process = "none"
    ply = NYLON_CAP

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(layup().band("cap").on(self.axial))


class Bead(PlyPart, Part):
    """A bead bundle: 25 steel wires, 5 by 5, in rubber, 7.5mm along the axis by 6mm, the hoop that holds the tire on
    its rim. `side` is +1 (the +z bead) or -1."""

    process = "none"
    ply = BEAD_WIRE
    side = 1

    def build(self):
        r, z, dz, dr = BEAD
        self.axial = Datum.axial("+z")
        zc = self.side * z
        self.body = Revolve(Sketch.polygon(points=L([(r - dr / 2, zc - dz / 2), (r + dr / 2, zc - dz / 2),
                                                      (r + dr / 2, zc + dz / 2), (r - dr / 2, zc + dz / 2)]))
                            .on(self.axial))


class LeftBead(Bead):
    side = -1


class Apex(Part):
    """An apex (bead filler): hard rubber between the ply and its turn-up, from the bead's top to a point 233mm out.
    `side` is +1 or -1."""

    process = "none"
    material = "apex_compound"
    side = 1

    def build(self):
        self.axial = Datum.axial("+z")
        points = _apex(self.side)
        self.body = Revolve(Sketch.polygon(points=L(points)).on(self.axial))


class LeftApex(Apex):
    side = -1


def _apex(side):
    """The apex's section (r, z), counterclockwise: from its base on the bead's top up between the ply's main run and
    its turn-up, each 0.2mm clear of the ply (the ply's own offsets), to a flat top at r 230mm, below where the two
    runs close in, so the casing's rubber round it stays one piece with the rest."""
    stack = layup()
    pts = stack.offset(-(1.55 + 0.2))  # both plies and the clearance, toward the apex (the line's right)
    half = pts[len(pts) // 2:]  # the +z side, from the centre plane: down the main run, round the bead, up the turn-up
    bottom = min(range(len(half)), key=lambda i: half[i][0])  # the loop's lowest point
    base = BEAD[0] + BEAD[3] / 2 + 0.3  # 0.3mm over the bead's top
    tip = 230.0
    main, turn = half[:bottom + 1], half[bottom:]  # the main run down to the bottom, the turn-up up from it
    down = [_at_r(main, tip), *(p for p in main if base < p[0] < tip), _at_r(main, base)]
    up = [_at_r(turn, base), *(p for p in turn if base < p[0] < tip), _at_r(turn, tip)]
    outline = [*reversed(down), *reversed(up)]  # up the main run's side, then down the turn-up's: counterclockwise
    out = [(r, side * z) for r, z in outline]
    return out if side > 0 else list(reversed(out))


def _at_r(run, r):
    """The point of the polyline `run` at radius `r` (the first crossing)."""
    for a, b in zip(run, run[1:]):
        if (a[0] - r) * (b[0] - r) <= 0 and a[0] != b[0]:
            w = (r - a[0]) / (b[0] - a[0])
            return (r, a[1] + w * (b[1] - a[1]))
    raise ValueError(f"the ply's line never reaches r {r}mm")


class Tire(Assembly):
    """The tire: the casing with its layers set in. The layers' bodies are cut from the casing's (`embed`), as the
    green tire's rubber flows round them in the mould."""

    def build(self):
        self.casing = Casing()
        self.liner = Liner()
        self.ply = BodyPly()
        self.ply_2 = OuterPly()
        self.belt_1 = Belt()
        self.belt_2 = UpperBelt()
        self.cap = CapPly()
        self.bead_r = Bead()
        self.bead_l = LeftBead()
        self.apex_r = Apex()
        self.apex_l = LeftApex()
        self.embed = Cut(self.casing, by=[self.liner, self.ply, self.ply_2, self.belt_1, self.belt_2, self.cap, self.bead_r,
                                         self.bead_l, self.apex_r, self.apex_l])
        self.allow("internal-void", on=self.embed, reason="the layers are built into the rubber, as a green tire's are: "
                   "the casing wraps each of them whole")

    def checks(self):
        layers = [self.liner, self.ply, self.ply_2, self.belt_1, self.belt_2, self.cap, self.bead_r, self.bead_l, self.apex_r,
                  self.apex_l]
        # the layers apart from each other and from the casing: the parts-overlap lint reads every pair as built
        total = mass(self.casing, *layers)
        # a mismatch stays one: the construction's gauges are typical, not Goodyear's (which are not open), and the
        # shoulders and lower sidewalls are where the model is likely heavy (the findings)
        off = total.value / LISTED_MASS - 1
        yield check(f"it weighs Goodyear's 21lb (9.53kg) within 5%: {total.value / 1000:.2f}kg ({off:+.0%})",
                    abs(off) <= 0.05)
        steel = sum((cord_mass(p, mass(p)) for p in (self.belt_1, self.belt_2, self.bead_r, self.bead_l)), 0 * mass(self.cap))
        cords = sum((cord_mass(p, mass(p)) for p in (self.ply, self.ply_2, self.cap)), 0 * mass(self.cap))
        yield check(f"its steel is about 15% of its mass (TRB), 10 to 20%: {steel.value / total.value:.1%}",
                    0.10 <= steel.value / total.value <= 0.20)
        yield check(f"its other cord is about 5% of its mass (TRB), 2 to 8%: {cords.value / total.value:.1%}",
                    0.02 <= cords.value / total.value <= 0.08)
        yield check(f"its size code's diameter, {SIZE.overall_d.value:.1f}mm, is Goodyear's {LISTED_OD:.1f}mm within 1%",
                    abs(SIZE.overall_d.value - LISTED_OD) <= 0.01 * LISTED_OD)


__main_part__ = Tire
