"""An example project, furniture in solid wood: a dining table for six, 1800 x 900mm and 750mm high, in
quartersawn white oak (the Arts and Crafts table's wood), made in a woodshop and joined the traditional way.

- **Legs**: four 68mm square legs, riftsawn (straight grain on all four faces), from 12/4 stock (it dresses to
  69.85mm: a 70mm leg would need 16/4, which the `wood-stock` lint names).
- **Aprons**: a 22 x 100mm apron on each side, set back 6mm from the legs' faces, each end a tenon 8mm thick (about a
  third of the apron), 75mm wide and 40mm long (5 times its thickness), glued into a mortise in the leg
  (`wood.mortise_tenon`): the mortise routed, its ends round and 2mm deeper than the tenon for the glue, the tenon's
  edges rounded to match (`routed=True`). Each tenon sits in the middle of its apron, so the two tenons meeting in a
  leg pass each other (`wood.checks` reads that they do). A groove along each apron's inside face takes the buttons.
- **Top**: five quartersawn boards edge-glued into a 25mm panel (`boards = 5`), its grain along the table's length;
  it moves 9mm across its 900mm width between a dry winter and a humid summer (the `[wood]` year: 30% to 65%
  RH at 21°C, made at 8% moisture content). It is never glued or screwed tight to the base.
- **Breadboard ends**: a 75mm board across each end of the top, its grain across the top's, keeps the top flat. The
  top's end is a tongue, 8 x 25mm, in a groove in the breadboard, unglued; three oak pegs through the breadboard pin
  the tongue: the middle one in a round hole (the top's fixed point at that end), the outer two in slots in the tongue
  as long as the top moves there (`wood.seasonal`), so the top slides under them. The groove runs past each end of the
  tongue by the top's swell there. The breadboard moves too, across its own grain (along the top's) about its pegs:
  it stands off the top's shoulder by its swell between the pegs and that face, and a margin (0.6mm).
- **Buttons**: oak buttons screwed to the top's underside, their tongues in the aprons' grooves, hold the top down
  and let it move: on the side aprons the top moves toward and away from the apron, so each button stands off the
  apron and its tongue's tip off the groove's bottom by the top's swell there, and its tongue keeps its bite at the
  driest; on the end aprons the top slides along the groove.

`wood.movement_ok(self.top, ...)` moves the top through its year against everything that holds it, across its width
and in its thickness (0.54mm, from its underside on the aprons), the aprons and breadboards moving too (each about its
tenons' middle, its pegs), and fails if any slot, groove or button is short; `wood.checks(self)` checks each mortise
and tenon's grain, glue line and its tenon's movement across its 75mm glued width (0.84mm, under 1mm). Every board
is quartersawn or riftsawn: none cups. The
quartersawn top is the choice those checks drove: flatsawn, it moves twice as far and the buttons' tongues leave
their grooves at the driest (see the findings doc).

    uv run aicad build parts/table.py --root examples/table"""
from aicad import (WOOD_8_PAN, Assembly, Box, Cut, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, SignedLength,
                   Sketch, attach, check, deg, hole, mm, xyz)
from aicad.cards._core import Source
from aicad.kits import wood

WOOD = "white_oak"
TOP_T = 25 * mm
APRON_T, APRON_W = 22 * mm, 100 * mm
TENON_T, TENON_W, TENON_L = 8 * mm, 75 * mm, 40 * mm
TENON_LIFT = 10 * mm  # the tenon's lower shoulder: 10mm, its upper 15mm
GROOVE_W, GROOVE_D, GROOVE_DROP = 8 * mm, 10 * mm, 12 * mm  # the button groove: width, depth, below the apron's top
TONGUE_T, TONGUE_L, TONGUE_SHOULDER = 8 * mm, 25 * mm, 25 * mm  # the top's breadboard tongue
PEG_D = 10 * mm
MARGIN = 0.5 * mm  # past each computed movement
SCREW = WOOD_8_PAN  # the buttons' screws: #8 pan head, up through each button into a pilot in the top
PILOT_DEPTH = 16 * mm  # the top's pilots: past the screw's reach into the 25mm top, 9mm short of its face
BUTTON_XS = (-560 * mm, -280 * mm, 0 * mm, 280 * mm, 560 * mm)  # the side aprons' buttons, along x
END_YS = (-180 * mm, 180 * mm)  # the end aprons' buttons, along y


class Leg(Part):
    """A leg, its grain up (z), floor to the top's underside."""

    grain, sawn = "z", "rift"
    size: Length = 68 * mm
    height: Length = 725 * mm

    def build(self):
        self.stock = Box(self.size, self.size, self.height)


class Apron(Part):
    """An apron between two legs, its length along x, its outside face -y, its inside +y, its top edge at z =
    `width`; a tenon on each end and the buttons' groove along its inside face."""

    grain, sawn = "x", "quarter"
    length: Length = 1364 * mm  # between the legs' faces (shoulder to shoulder)

    def build(self):
        self.board = Box(self.length, APRON_T, APRON_W)
        for i, side in enumerate((-1, 1)):
            x = side * (self.length / 2 + TENON_L / 2)
            setattr(self, f"tenon_{i}", Box(TENON_L, TENON_T, TENON_W).at(x, 0 * mm, TENON_LIFT))
        self.inside = Datum.frame(at=(0 * mm, APRON_T / 2, APRON_W - GROOVE_DROP - GROOVE_W / 2), normal="+y")
        self.groove = Extrude(Sketch.rect(self.length, GROOVE_W).on(self.inside), GROOVE_D, cut=True)


class Top(Part):
    """The top's field, five boards edge-glued, its grain along x; a tongue on each end for the breadboard, with a
    round peg hole in its middle and a slot at each side, as long as the top moves there."""

    grain, sawn, boards = "x", "quarter", 5
    length: Length = 1650 * mm  # shoulder to shoulder, between the breadboards
    width: Length = 900 * mm
    peg_x: SignedLength = 13 * mm  # the pegs' centres in from the shoulder
    peg_y: SignedLength = 330 * mm  # the outer pegs, either side of the middle
    button_y: Length = 0 * mm  # the side buttons' screws off the centre line (0: no pilots)
    button_x: Length = 0 * mm  # the end buttons' screws off the middle

    def build(self):
        self.field = Box(self.length, self.width, TOP_T)
        tongue_w = self.width - 2 * TONGUE_SHOULDER
        moves = wood.seasonal(WOOD, self.peg_y, sawn=self.sawn)
        slot = PEG_D + moves.total + 2 * MARGIN
        towards_middle = (moves.swell - moves.shrink) / 2  # the slot reaches further in: the top swells past the peg
        for i, side in enumerate((-1, 1)):
            x = side * (self.length / 2 + TONGUE_L / 2)
            setattr(self, f"tongue_{i}", Box(TONGUE_L, tongue_w, TONGUE_T).at(x, 0 * mm, (TOP_T - TONGUE_T) / 2))
            setattr(self, f"face_{i}", Datum.frame(at=(side * (self.length / 2 + self.peg_x), 0 * mm,
                                                       (TOP_T + TONGUE_T) / 2)))
            face = getattr(self, f"face_{i}")
            setattr(self, f"pin_{i}", Extrude(Sketch.circle(PEG_D / 2).on(face), TONGUE_T, cut=True))
            for j, y in enumerate((-self.peg_y, self.peg_y)):
                inward = towards_middle if y < 0 * mm else -towards_middle
                setattr(self, f"slot_{i}{j}", Extrude(Sketch.slot(slot, PEG_D, along="v").on(
                    face, offset=(0 * mm, y + inward)), TONGUE_T, cut=True))
        self.port("shoulder_e", self.field.right)  # where the breadboard ends go
        self.port("pegs_w", self.face_0)  # the pegs' line through each tongue, on its top face
        self.port("pegs_e", self.face_1)
        self.port("shoulder_w", self.field.left)
        if self.button_y > 0 * mm:  # the buttons' screws' pilots, blind up into the underside, past the screw's reach
            at = [*(xyz(x=x, y=s * self.button_y) for s in (-1, 1) for x in BUTTON_XS),
                  *(xyz(x=s * self.button_x, y=y) for s in (-1, 1) for y in END_YS)]
            self.pilots = Holes(hole.pilot(SCREW, "hardwood"), PILOT_DEPTH, at=at).through(self.field.bottom)


class Breadboard(Part):
    """A breadboard end, its grain along y (across the top's), its inner face -x: the groove for the top's tongue
    runs along it, past the tongue's ends by `room` each side."""

    grain, sawn = "y", "quarter"
    width: Length = 75 * mm
    length: Length = 900 * mm
    groove: Length = 858 * mm  # the groove's length, centred

    def build(self):
        self.board = Box(self.width, self.length, TOP_T)
        self.inner = Datum.frame(at=(-self.width / 2, 0 * mm, TOP_T / 2), normal="-x")
        self.slot = Extrude(Sketch.rect(self.groove, TONGUE_T).on(self.inner), TONGUE_L + 1 * mm, cut=True)


class Peg(Part):
    """An oak peg, a 10mm dowel through a breadboard and the tongue, its grain along it. Bought dowel, cut to length."""

    process = "none"
    grain = "z"
    designation = "oak dowel 10mm, 25mm long"
    bought_source = Source("a hardwood dowel", "10mm oak dowel rod, sold by the metre", "typical",
                           note="any 10mm oak dowel; cut to 25mm and chamfer the ends")

    def build(self):
        self.dowel = Cylinder(PEG_D / 2, TOP_T)


class Table(Assembly):
    length: Length = 1800 * mm
    width: Length = 900 * mm
    height: Length = 750 * mm
    leg: Length = 68 * mm
    end_overhang: SignedLength = 150 * mm  # the top's end past the legs' outside faces
    side_overhang: SignedLength = 50 * mm
    reveal: SignedLength = 6 * mm  # the aprons set back from the legs' faces
    breadboard: Length = 75 * mm

    def build(self):
        h = self.height - TOP_T  # the top's underside: the legs and aprons stop under it
        lx, ly = self.length / 2 - self.end_overhang, self.width / 2 - self.side_overhang  # the legs' outside faces
        ax, ay = lx - self.reveal - APRON_T / 2, ly - self.reveal - APRON_T / 2  # the aprons' middles, in from them
        # where the buttons go, first: the top's pilots are drilled over them. On the side aprons each stands off its
        # apron by the top's swell there; on the end aprons the top slides along the groove, 3mm off; each screwed up
        # into the top (#8 pan head, its length by rule C)
        inner_y = ay - APRON_T / 2
        swell = wood.seasonal(WOOD, inner_y, sawn=Top.sawn).swell  # at the apron's face: more than at the button
        reach = wood.Button.tongue - GROOVE_D  # how far the tongue's tip is nearer the groove's bottom than the body
        stand_off = swell + MARGIN + max(reach, 0 * mm)  # the body off the apron, the tip off the groove's bottom
        y0 = inner_y - stand_off - wood.Button.length
        x0 = ax - APRON_T / 2 - 3 * mm - wood.Button.length
        poses = {"n": [Pose(x, y0, h, turn=90 * deg) for x in BUTTON_XS],
                 "s": [Pose(x, -y0, h, turn=-90 * deg) for x in BUTTON_XS],
                 "e": [Pose(x0, y, h) for y in END_YS], "w": [Pose(-x0, y, h, turn=180 * deg) for y in END_YS]}
        by, bx = wood.Button.screw_at(poses["n"][0])[1], wood.Button.screw_at(poses["e"][0])[0]
        # 1. the top at table height; its field stops short of the breadboard ends by their own swell between their
        #    pegs and that face (each moves across its grain, along the top's, about its pegs)
        gap = wood.seasonal(WOOD, Top.peg_x, sawn=Breadboard.sawn).swell + MARGIN
        field = self.length - 2 * self.breadboard - 2 * gap
        self.top = Top(length=field, width=self.width, button_y=by, button_x=bx).at(0 * mm, 0 * mm, h)
        under = self.top.facing("-z")
        # 2. a leg under each corner, in from the top's ends and sides by the overhangs
        corners = [(sx * (lx - self.leg / 2), sy * (ly - self.leg / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.legs = [Leg(size=self.leg, height=h) for _ in corners]
        for leg, (x, y) in zip(self.legs, corners):
            attach(leg.facing("+z"), to=under, at=xyz(x=x, y=y))
        # 3. an apron along each side and end, against the underside, set back `reveal` from the legs' faces, its
        #    inside face (+y) in: turned about the underside's normal (counterclockwise seen from below)
        self.apron_s = Apron(length=2 * (lx - self.leg))
        attach(self.apron_s.facing("+z"), to=under, at=xyz(x=0 * mm, y=-ay))
        self.apron_n = Apron(length=2 * (lx - self.leg))
        attach(self.apron_n.facing("+z"), to=under, at=xyz(x=0 * mm, y=ay), turn=180 * deg)
        self.apron_e = Apron(length=2 * (ly - self.leg))
        attach(self.apron_e.facing("+z"), to=under, at=xyz(x=ax, y=0 * mm), turn=-90 * deg)
        self.apron_w = Apron(length=2 * (ly - self.leg))
        attach(self.apron_w.facing("+z"), to=under, at=xyz(x=-ax, y=0 * mm), turn=90 * deg)
        # 4. each apron's tenons glued into its two legs
        why = "an apron into its leg: the strongest rail-to-post joint, long grain glued on the tenon's cheeks"
        pairs = [(self.legs[0], self.apron_s), (self.legs[0], self.apron_w), (self.legs[1], self.apron_s),
                 (self.legs[1], self.apron_e), (self.legs[2], self.apron_n), (self.legs[2], self.apron_e),
                 (self.legs[3], self.apron_n), (self.legs[3], self.apron_w)]
        self.tenons = [wood.mortise_tenon(leg, apron, routed=True, reason=why) for leg, apron in pairs]
        # 5. a breadboard on each end of the top, standing off its shoulder by `gap`, the tongue in its groove; the
        #    groove runs past the tongue's ends by the top's swell there
        tongue_w = self.width - 2 * TONGUE_SHOULDER
        room = wood.seasonal(WOOD, tongue_w / 2, sawn=Top.sawn).swell + 1 * mm
        self.end_e = Breadboard(width=self.breadboard, length=self.width, groove=tongue_w + 2 * room)
        attach(self.end_e.facing("-x"), to=self.top.shoulder_e, gap=gap)
        self.end_w = Breadboard(width=self.breadboard, length=self.width, groove=tongue_w + 2 * room)
        attach(self.end_w.facing("-x"), to=self.top.shoulder_w, gap=gap)
        # 6. three pegs driven through each breadboard and the tongue's holes, `peg_x` from the shoulder, flush with
        #    the breadboard's top (above the tongue's by its shoulder), and the breadboard drilled for them. Each
        #    is placed on the tongue, not the breadboard: attached to the breadboard, a peg would go on with it, and
        #    the breadboard could never slide onto the tongue past its own pegs
        px = self.top.length / 2 + self.top.peg_x
        self.pegs_e = [Peg() for _ in range(3)]
        self.pegs_w = [Peg() for _ in range(3)]
        for side, pegs in ((1, self.pegs_e), (-1, self.pegs_w)):
            for peg, y in zip(pegs, (-self.top.peg_y, 0 * mm, self.top.peg_y)):
                attach(peg.facing("+z"), to=self.top.pegs_e if side > 0 else self.top.pegs_w,
                       at=xyz(x=side * px, y=y), gap=(TOP_T - TONGUE_T) / 2, flush=True)
        self.pegged_e = Cut(self.end_e, by=self.pegs_e)
        self.pegged_w = Cut(self.end_w, by=self.pegs_w)
        # 7. the buttons, screwed up into the top's pilots, their tongues in the aprons' grooves
        self.buttons_n = wood.Button(screw=SCREW).at_each(poses["n"])
        self.buttons_s = wood.Button(screw=SCREW).at_each(poses["s"])
        self.buttons_e = wood.Button(screw=SCREW).at_each(poses["e"])
        self.buttons_w = wood.Button(screw=SCREW).at_each(poses["w"])

    def checks(self):
        yield from wood.checks(self)
        aprons = [self.apron_n, self.apron_s, self.apron_e, self.apron_w]
        outer_pegs = [self.pegs_e[0], self.pegs_e[2], self.pegs_w[0], self.pegs_w[2]]
        yield wood.movement_ok(self.top, held_by=[*aprons, self.end_e, self.end_w, *outer_pegs],
                            moves_with=[self.buttons_n, self.buttons_s, self.buttons_e, self.buttons_w])
        knee = self.height - TOP_T - APRON_W
        yield check("knee room: the aprons' underside 610mm or more above the floor (dining height, typical)",
                    knee >= 610 * mm, measured=knee, expected=">= 610mm")
        yield check("the top overhangs the aprons 25 to 300mm on every side (typical)",
                    25 * mm <= self.side_overhang + self.reveal <= 300 * mm
                    and 25 * mm <= self.end_overhang + self.reveal <= 300 * mm)


__main_part__ = Table
