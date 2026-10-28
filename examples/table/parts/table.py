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

`wood.movement(self.top, ...)` moves the top through its year against everything that holds it, across its width
and in its thickness (0.54mm, from its underside on the aprons), the aprons and breadboards moving too (each about its
tenons' middle, its pegs), and fails if any slot, groove or button is short; `wood.checks(self)` checks each mortise
and tenon's grain, glue line and its tenon's movement across its 75mm glued width (0.84mm, under 1mm). Every board
is quartersawn or riftsawn: none cups. The
quartersawn top is the choice those checks drove: flatsawn, it moves twice as far and the buttons' tongues leave
their grooves at the driest (see the findings doc).

    uv run aicad build parts/table.py --root examples/table"""
from aicad import (WOOD_8_PAN, Assembly, Box, Cut, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, check,
                   deg, hole, mm, xyz)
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
    peg_x: Length = 13 * mm  # the pegs' centres in from the shoulder
    peg_y: Length = 330 * mm  # the outer pegs, either side of the middle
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
    end_overhang: Length = 150 * mm  # the top's end past the legs' outside faces
    side_overhang: Length = 50 * mm
    reveal: Length = 6 * mm  # the aprons set back from the legs' faces
    breadboard: Length = 75 * mm

    def build(self):
        h = self.height - TOP_T  # the top's underside
        lx, ly = self.length / 2 - self.end_overhang, self.width / 2 - self.side_overhang  # the legs' outside faces
        cx, cy = lx - self.leg / 2, ly - self.leg / 2
        for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            setattr(self, f"leg_{i}", Leg(size=self.leg, height=h).at(sx * cx, sy * cy, 0 * mm))
        # the aprons: their inside faces in, tenons into the legs; long ones along x, end ones along y
        ay, ax = ly - self.reveal - APRON_T / 2, lx - self.reveal - APRON_T / 2
        z = h - APRON_W
        self.apron_s = Apron(length=2 * (lx - self.leg)).at(0 * mm, -ay, z)  # its +y (inside) toward +y
        self.apron_n = Apron(length=2 * (lx - self.leg)).at(0 * mm, ay, z, turn=180 * deg)
        self.apron_e = Apron(length=2 * (ly - self.leg)).at(ax, 0 * mm, z, turn=90 * deg)  # its +y toward -x
        self.apron_w = Apron(length=2 * (ly - self.leg)).at(-ax, 0 * mm, z, turn=-90 * deg)
        why = "an apron into its leg: the strongest rail-to-post joint, long grain glued on the tenon's cheeks"
        for i, aprons in enumerate((("s", "w"), ("s", "e"), ("n", "e"), ("n", "w"))):
            for a in aprons:
                setattr(self, f"mt_{i}{a}", wood.mortise_tenon(getattr(self, f"leg_{i}"), getattr(self, f"apron_{a}"),
                                                               routed=True, reason=why))
        # buttons: on the side aprons each stands off its apron by the top's swell there; on the end aprons the top
        # slides along the groove, 3mm off; each screwed up into the top (#8 pan head, its length by rule C)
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
        # the top and its breadboard ends: each stands off the top's shoulder by how far its own width swells between
        # its pegs and that face (it moves across its grain, along the top's, about its pegs)
        gap = wood.seasonal(WOOD, Top.peg_x, sawn=Breadboard.sawn).swell + MARGIN
        field = self.length - 2 * self.breadboard - 2 * gap
        self.top = Top(length=field, width=self.width, button_y=by, button_x=bx).at(0 * mm, 0 * mm, h)
        tongue_w = self.width - 2 * TONGUE_SHOULDER
        room = wood.seasonal(WOOD, tongue_w / 2, sawn=Top.sawn).swell + 1 * mm
        bx = field / 2 + gap + self.breadboard / 2
        self.end_e = Breadboard(width=self.breadboard, length=self.width, groove=tongue_w + 2 * room).at(bx, 0 * mm, h)
        self.end_w = Breadboard(width=self.breadboard, length=self.width, groove=tongue_w + 2 * room).at(
            -bx, 0 * mm, h, turn=180 * deg)
        px = field / 2 + self.top.peg_x
        for e, sx in (("e", 1), ("w", -1)):
            for j, y in enumerate((-self.top.peg_y, 0 * mm, self.top.peg_y)):
                setattr(self, f"peg_{e}{j}", Peg().at(sx * px, y, h))
            setattr(self, f"pegged_{e}", Cut(getattr(self, f"end_{e}"),
                                             by=[getattr(self, f"peg_{e}{j}") for j in range(3)]))
        for side, places in poses.items():
            setattr(self, f"buttons_{side}", wood.Button(screw=SCREW).at_each(places))

    def checks(self):
        yield from wood.checks(self)
        aprons = [self.apron_n, self.apron_s, self.apron_e, self.apron_w]
        outer_pegs = [self.peg_e0, self.peg_e2, self.peg_w0, self.peg_w2]
        yield wood.movement(self.top, held_by=[*aprons, self.end_e, self.end_w, *outer_pegs],
                            moves_with=[self.buttons_n, self.buttons_s, self.buttons_e, self.buttons_w])
        knee = self.height - TOP_T - APRON_W
        yield check("knee room: the aprons' underside 610mm or more above the floor (dining height, typical)",
                    knee >= 610 * mm, measured=knee, expected=">= 610mm")
        yield check("the top overhangs the aprons 25 to 300mm on every side (typical)",
                    25 * mm <= self.side_overhang + self.reveal <= 300 * mm
                    and 25 * mm <= self.end_overhang + self.reveal <= 300 * mm)


__main_part__ = Table
