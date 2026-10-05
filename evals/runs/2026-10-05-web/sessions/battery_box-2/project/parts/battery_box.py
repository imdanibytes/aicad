"""A snap-lid box for four AA cells wired in series (4 x 1.5V = 6V), printed in PETG.

Intake (given = from the user's words, assumed = my answer to what they did not say):
- purpose: hold four AA cells wired in series for a 6V supply, inside a little project (given);
- what it holds: four alkaline AA cells (1.5V each, so 6V; NiMH would give 4.8V), side by side in one
  row, about 93g of cells (assumed: alkaline, the common cell; the box is the same for NiMH);
- the lid: snaps on and off by hand, no tools, so the cells can be changed (given);
- wires: a hole for the two wires to come out (given); 24 AWG hook-up wire, 1.45mm over its
  insulation (assumed: the usual lead of a bought battery holder);
- nothing rattles: the box is tucked inside something else (given);
- plain or fancy: plain, the shape of a bought 4 x AA flat holder (assumed);
- process and material: FDM, PETG on a 0.4mm printer (given by the project: PETG is tough enough for a
  snap that flexes); no screws or inserts, the snaps are the fixing (assumed);
- sizes: none given. AA cell 14.5mm x 50.5mm at its largest (assumed: ANSI C18.1M, see CELL_D, CELL_L).

Options considered:
1. a lid with two cantilever snaps outside the long walls, hooking into V grooves in them, and a lip
   rail inside each long wall (chosen);
2. a lid held by a friction lip alone, no snaps (`options/friction_lid.py`, kept out of parts/);
3. a sliding lid in a rebate: it rattles as the slide wears and the box needs a longer open end; not modelled.
`aicad compare parts/battery_box.py --option "friction options/friction_lid.py"`: 1 is 66.2 x 70.8 x 19mm,
154.1g, 56/56 checks; 2 is 66.2 x 66.8 x 19mm, 152.5g (1.6g less, 4mm narrower), and fails the lip-gap rule
(a friction lip is 0.1mm off the wall, not the 0.2 to 0.3mm of the skill). Chosen: 1, because the user asked
for a snap, the snap holds the lid against the rim with no gap (so it cannot rattle or lift), and the
friction lid has nothing to hold it but the lip.

Loads: the box is free-standing and the lid rests on its rim: no load= is stated on either. The 93g of cells
lie in the four cradles; aicad cannot state a load on a curved cradle face without a load-across-layers
misfire (the load presses toward the bed on a solid column), so none is stated and the cradles are checked by
gap() instead.

How nothing rattles (each is a check() or gap() in the assembly):
- end to end: each cell has a coil spring on its minus end, as a bought holder does it, so the stack is held
  between two end walls; the cavity is as long as the longest cell plus a spring squeezed to its working
  length, and a shorter cell (49.5mm) is taken up by the spring's extra travel;
- sideways and up: each cell lies in its own half-round cradle sized from the cell (`fit(CELL_D,
  "clearance")`, 0.15mm of play a side), and a pad on the lid's underside touches each cell's top;
- the lid: its plate rests on the rim, each snap's retaining face touches its groove's upper face (no lift),
  the hook fits the groove within 0.2mm along x, and the lip rails stand 0.2mm off the inner walls;
- the contact strips drop into pockets in the end walls and the lid holds them down.

The series wiring: cells alternate, so a link strip joins a minus end to the next cell's plus end. At the +x
end two strips link cells 0-1 and 2-3; at the -x end one strip links 1-2 and two terminal strips carry the two
free ends (cell 0's plus, cell 3's minus), both at the -x end. A lead is soldered to each terminal's back and
laid from above into a slot behind it, then along a groove in the -x end wall, to leave through ONE round
hole in that wall (3.2mm, two leads side by side).

Pieces: Case (PETG), Lid (PETG), 4 x AaCell, 4 x Spring and 5 x Strip (bought in, process none). The lid
snaps onto the case and rests on its rim; cells, springs and strips are held by the case's cradles and
pockets and by the end walls.

Bill of materials (bought in, named, not checked):
- 4 x AA alkaline cells, LR6;
- 4 x nickel-plated coil springs, 7.5mm across, about 10mm free (assumed; a datasheet was not found);
- 5 x nickel-plated steel contact strips, 0.4mm thick, 14mm tall: 3 links (two cells wide) and
  2 terminals, each with a solder tab (assumed);
- 2 x 24 AWG hook-up wire, red and black, about 150mm (6in) long.

Print (designing-for-fdm): the case with its floor on the bed (the large flat face, nothing below it), open
side up; the lid plate down on the bed, its rails, pads and snap beams standing up. Each snap beam bends
sideways, in the layers' plane, so it flexes along the layers. Both bed faces carry a 0.5mm chamfer.

Departures from a skill's convention, and why:
- housing-electronics (listed only for a board): this box holds cells, so there is no board, standoffs,
  connector or Plug; the wire hole is a plain round hole sized from two leads. The lid is held by snaps
  (the skill allows them), not screws into inserts, as the user wanted a lid without tools.
- fitting-parts' lid lip: the lip is two rails along the long walls, not a ring, as a ring's ends would
  land on the cells' tops.
- the case's cavity is cut as one pocket with four cradles below it (a hollow over a solid base), not a
  Shell, as designing-for-fdm says."""
import math

from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, gap, joint, min_wall, mm,
    no_interference,
)

# --- sizes from sources (each is the largest the standard allows, so any AA cell fits) ---------------
CELL_D = 14.5 * mm  # AA diameter, 13.7 to 14.5mm: ANSI C18.1M, https://en.wikipedia.org/wiki/AA_battery
CELL_L = 50.5 * mm  # AA length with the + button, 49.5 to 50.5mm: same page
CELL_L_MIN = 49.5 * mm  # the shortest cell the spring must still hold
SPRING_FREE = 10.0 * mm  # assumed, a typical battery-holder coil; no datasheet found (see the report)
SPRING_WORK = 6.5 * mm  # squeezed between the longest cell and the strip (assumed, as above)
SPRING_D = 7.5 * mm  # assumed
WIRE_D = 1.45 * mm  # 24 AWG UL1007 stranded, 0.056in: https://www.remingtonindustries.com/hook-up-wire/
STRIP_T = 0.4 * mm  # contact strip thickness (assumed: sheet nickel-plated steel)
STRAP_W = 8.0 * mm  # contact width: the spring's 7.5mm plus a little
ROWS = 4
FLOOR = 2.0 * mm  # under the cradles' bottoms: a bit over min_wall, over the 1.2mm minimum
HEAD = 0.5 * mm  # the lid's underside above the tallest cell
STRIP_FLOOR = 3.0 * mm  # the strip pockets' floor, and the wire groove's
TOP = FLOOR + CELL_D + HEAD  # the rim: the cell lies in the cradle's bottom, so its top is FLOOR + CELL_D up
STRIP_H = TOP - STRIP_FLOOR  # a strip stands from its pocket's floor to the rim: the lid holds it down
PITCH = 15.5 * mm  # cell axis to cell axis: the cell's 14.5mm plus 1mm of ridge between cradles
SIDE_WALL = 2.4 * mm
END_WALL = 4.6 * mm  # a strip pocket (0.5mm), 1.2mm of web, the wire groove (1.6mm), 1.3mm of wall behind it
CAVITY_L = CELL_L + SPRING_WORK  # the longest cell and a squeezed spring
OUTER_L = CAVITY_L + 2 * END_WALL
OUTER_W = ROWS * PITCH + 2 * SIDE_WALL
STRAIN_PETG = 0.03  # allowable strain for PETG, 3 to 5%: https://filamentfeed.com/article/snap-fit-design-3d-printing-guide-june-2026


# which strips stand at which end (end = +1 for +x), and which two rows each one joins (a == b: a terminal)
STRIPS = [
    (1, {"link01": (0, 1), "link23": (2, 3)}),
    (-1, {"term0": (0, 0), "link12": (1, 2), "term3": (3, 3)}),
]

# the snap: a hook 1.2mm deep from the beam's inner face with 40deg sides (the retaining side is steeper
# than 45deg from the bed, so it prints without support), in lid axes (z up from the plate's top)
HOOK_Z0 = 12.0 * mm  # where the hook's retaining face meets the beam's inner face, up from the plate's underside
HOOK_DEPTH = 1.2 * mm  # the hook's depth from the beam's inner face
HOOK_RET = 1.4 * mm  # the retaining face's rise over that depth: 40.6deg from vertical, under 45
HOOK_LEAD = 1.8 * mm  # the lead-in's rise over that depth
GAP = 0.4 * mm  # beam's inner face to the box's wall
PLATE = 2.0 * mm
ROOT_R = 1.0 * mm  # the beam's root fillet (designing-for-fdm: 1mm or more on a load path, half the thickness or more)



def row_y(i, pitch):
    """Where row i's cell axis lies across the box (row 0 at -y)."""
    return (i - (ROWS - 1) / 2) * pitch


class Case(Part):
    """The open box: four half-round cradles side by side, pockets for the contact strips in both end
    walls, a groove behind the strips at the -x end and one round hole out of it for the wires, and a
    shallow V groove in each long wall for the lid's snaps. Floor on the bed."""

    pitch: Length = PITCH
    floor: Length = FLOOR
    cradle_depth: Length = 5.0 * mm  # how far a cell sits below the ridges between the cradles
    head: Length = HEAD
    side_wall: Length = SIDE_WALL
    end_wall: Length = END_WALL  # see END_WALL
    strip_floor: Length = STRIP_FLOOR
    groove_depth: Length = HOOK_DEPTH - GAP  # the snap grooves into the long walls: the hook's depth less the gap
    snaps = True  # the V grooves for the lid's snaps (the friction option has none)
    hook_w: Length = 20.0 * mm
    hook_slack: Length = 0.2 * mm  # the groove is this wider than the hook, along x

    def build(self):
        r_cradle = fit(CELL_D, "clearance") / 2
        self.length = CAVITY_L
        self.width = ROWS * self.pitch
        self.outer_l = self.length + 2 * self.end_wall
        self.outer_w = self.width + 2 * self.side_wall
        ridge = self.floor + self.cradle_depth  # the ridges between cradles; the cavity opens above them
        self.cell_z = self.floor + CELL_D / 2  # the cell axis, a cell lying in the cradle's bottom
        self.top = self.cell_z + CELL_D / 2 + self.head  # the rim
        centre_z = self.floor + r_cradle  # the cradle's centre line

        self.body = Extrude(Sketch.rect(self.outer_l, self.outer_w), self.top)
        self.rim_plane = Datum.offset(self.origin, self.top)
        self.cavity = Extrude(Sketch.rect(self.length, self.width).on(self.rim_plane), self.top - ridge, cut=True)

        # four cradles, cut along x from the +x end of the cavity: u runs along +y, v along +z on this plane
        self.end_plane = Datum.frame(at=(self.length / 2, 0 * mm, 0 * mm), normal="+x")
        for i in range(ROWS):
            self.add(f"cradle_{i}", Extrude(
                Sketch.circle(r_cradle).on(self.end_plane, offset=(row_y(i, self.pitch), centre_z)),
                self.length, cut=True))

        # strip pockets, open to the top (a strip drops in), 0.1mm of play behind it and 0.2mm round it
        pocket_x = STRIP_T + 0.1 * mm
        for end, rows in STRIPS:
            xs = end * (self.length / 2 + pocket_x / 2 - 0.1 * mm)  # 0.1mm into the cavity so it opens to it
            for name, (a, b) in rows.items():
                y0, y1 = row_y(a, self.pitch) - STRAP_W / 2 - 0.2 * mm, row_y(b, self.pitch) + STRAP_W / 2 + 0.2 * mm
                self.add(f"pocket_{name}", Extrude(
                    Sketch.rect(pocket_x + 0.1 * mm, y1 - y0).on(self.rim_plane, offset=(xs, (y0 + y1) / 2)),
                    self.top - self.strip_floor, cut=True))

        # the wire groove behind the -x pockets, along y, 1.2mm of web behind the pockets; its roof slopes so
        # it prints without support (the drop is more than the run: under 45deg from vertical)
        run = 1.6 * mm  # the groove's depth into the wall: a lead's 1.45mm and a little
        drop = 1.7 * mm
        gh = fit(2 * WIRE_D, "clearance")  # the groove is as high as the hole at its back
        gz = self.strip_floor
        x_front = self.length / 2 + pocket_x + 1.2 * mm
        reach = (ROWS - 1) / 2 * self.pitch + 1.5 * mm  # from the middle out to the tab slots' far edges
        self.groove_plane = Datum.frame(at=(0 * mm, reach, 0 * mm), normal="+y")  # u = -x, v = +z
        self.wire_groove = Extrude(
            Sketch.path(start=(x_front, gz)).line_to((x_front + run, gz)).line_to((x_front + run, gz + gh))
            .line_to((x_front, gz + gh - drop)).close().on(self.groove_plane),
            2 * reach, cut=True)
        self.groove_back = x_front + run  # how far the groove goes into the -x wall, from the origin
        # a tab slot at each terminal, open to the top, 3mm wide: the lead drops in from above into the groove
        for name, row in (("term0", 0), ("term3", ROWS - 1)):
            self.add(f"tab_slot_{name}", Extrude(
                Sketch.rect(self.groove_back - self.length / 2 + 0.1 * mm, 3.0 * mm).on(
                    self.rim_plane, offset=(-(self.length / 2 + self.groove_back) / 2 + 0.05 * mm, row_y(row, self.pitch))),
                self.top - gz, cut=True))

        # the wire hole: one round hole through the wall that is left, as wide as two leads side by side
        hole_d = fit(2 * WIRE_D, "clearance")
        self.hole_plane = Datum.frame(at=(-self.outer_l / 2, 0 * mm, gz + gh / 2), normal="-x")  # cuts inward, +x
        self.wire_hole = Extrude(Sketch.circle(hole_d / 2).on(self.hole_plane),
                                 self.end_wall - (self.groove_back - self.length / 2) + 0.4 * mm, cut=True)
        self.hole_d = hole_d
        self.hole_z = gz + gh / 2

        # the snap grooves: a V in each long wall, matching the lid's hooks (see Lid)
        self.hook_plane = Datum.frame(at=(self.hook_w / 2 + self.hook_slack / 2, 0 * mm, 0 * mm), normal="+x")
        if self.snaps:
            for sign in (1, -1):
                name = "p" if sign > 0 else "n"
                self.add(f"snap_groove_{name}", Extrude(
                    groove_profile(sign, self.outer_w / 2, self.top).on(self.hook_plane),
                    self.hook_w + self.hook_slack, cut=True))
                self.port(f"groove_{name}", getattr(self, f"snap_groove_{name}").side["upper"])  # the face the hook holds on

        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # the bed face, against the first layer's flare
        self.port("rim", self.body.end)  # the face the lid rests on
        self.port("inside_p", self.cavity.side["+v"])  # the long walls' inner faces, for the lip's gap()
        self.port("inside_n", self.cavity.side["-v"])
        if self.snaps:
            for k, name in (("+v", "p"), ("-v", "n")):  # the long walls' top outer edges clear the beams' root fillets
                self.add(f"rim_chamfer_{name}", Chamfer(0.8 * mm, edges_between=(self.body.end, self.body.side[k])))
        for i in range(ROWS):  # the cradle each cell lies in (no load= stated: see the docstring, Loads)
            self.port(f"seat_{i}", getattr(self, f"cradle_{i}").side)

    def checks(self):
        yield min_wall()
        r = fit(CELL_D, "clearance") / 2
        flat = self.pitch - 2 * math.sqrt((r / mm) ** 2 - ((r - self.cradle_depth) / mm) ** 2) * mm
        yield check("the ridge between two cradles is at least min_wall (1.2mm, typical) across its top",
                    flat >= 1.2 * mm)
        yield check("the cavity is as long as the longest AA cell (50.5mm, ANSI C18.1M) and a squeezed spring",
                    self.length >= CELL_L + SPRING_WORK)
        yield check("a cradle is wider than the widest AA cell (14.5mm) by the printer's clearance",
                    2 * r >= CELL_D + 0.3 * mm)
        yield check("the end wall keeps min_wall (1.2mm) behind the wire groove",
                    self.end_wall - (self.groove_back - self.length / 2) >= 1.2 * mm)
        yield check("the wire hole takes two 24 AWG leads side by side (2 x 1.45mm)", self.hole_d >= 2 * WIRE_D)
        yield check("the snap groove leaves min_wall (1.2mm) of the long wall",
                    self.side_wall - self.groove_depth >= 1.2 * mm)
        yield check("a cell has 0.2mm or less of play across its cradle, each side (rattle, typical)",
                    (2 * r - CELL_D) / 2 <= 0.2 * mm)


def groove_profile(sign, half_w, rim):
    """The snap groove in the long wall at y = sign * half_w, in the plane u=y, v=z, matching the lid's
    hook when the lid rests on the rim: the groove's top face is the hook's retaining face."""
    apex_y = half_w + GAP - HOOK_DEPTH  # the hook's tip, 0.8mm into the wall
    z_ret = rim + PLATE - HOOK_Z0  # the retaining face at the beam's inner face, in the case's z
    z_apex = z_ret - HOOK_RET
    slope = HOOK_RET / HOOK_DEPTH
    out = half_w + 0.5 * mm  # past the wall's outer face, for a clean cut
    floor_z = z_apex - 1.2 * mm  # the groove's lower face: below the hook's lead-in, sloping down and out
    pts = [(out, z_apex + (out - apex_y) * slope), (apex_y, z_apex), (apex_y, floor_z),
           (out, floor_z - (out - apex_y) * 0.75)]
    path = Sketch.path(start=(sign * pts[0][0], pts[0][1]))
    for (y, z), key in zip(pts[1:], ("upper", "back", "lower")):  # the groove's roof is the hook's retaining face
        path = path.line_to((sign * y, z), key=key)
    return path.close(key="outer")


class Lid(Part):
    """A plate with two lip rails and four pads under it, and two cantilever snaps at the plate's long
    edges. Modelled and printed plate down: the rails, pads and snaps stand up from the plate's top."""

    thickness: Length = PLATE
    lip_gap: Length = 0.2 * mm  # lip rail to the inner wall, each side (0.2 to 0.3mm, typical)
    rail_t: Length = 1.2 * mm
    rail_h: Length = 3.0 * mm
    beam_t: Length = 1.6 * mm  # root thickness; the tip is 1.2mm
    hook_w: Length = 20.0 * mm
    pad_h: Length = HEAD  # the cell's top to the rim
    snaps = True  # the two cantilever snaps (the friction option has none)

    def build(self):
        self.outer_l, outer_w = OUTER_L, OUTER_W
        pitch, wall = PITCH, SIDE_WALL
        half_w = outer_w / 2
        self.width = outer_w + (2 * (GAP + self.beam_t) if self.snaps else 0 * mm)  # beams outside the walls
        self.plate = Extrude(Sketch.rect(self.outer_l, self.width), self.thickness)

        # lip rails along the long walls, inside the cavity, 3mm tall
        inner_y = half_w - wall
        rail_y = inner_y - self.lip_gap - self.rail_t / 2
        for sign in (1, -1):
            self.add(f"rail_{'p' if sign > 0 else 'n'}", Box(CAVITY_L - 2 * 2.0 * mm, self.rail_t, self.rail_h).on(
                self.plate.end, offset=(0 * mm, sign * rail_y)))
        # pads that touch each cell's top
        for i in range(ROWS):
            self.add(f"pad_{i}", Box(self.hook_w, 3.0 * mm, self.pad_h).on(
                self.plate.end, offset=(0 * mm, row_y(i, pitch))))

        for i in range(ROWS):
            self.port(f"contact_{i}", getattr(self, f"pad_{i}").end)  # the pad's face that touches the cell
        self.beam_len = HOOK_Z0 + HOOK_RET - self.thickness  # from the root to the hook's tip: the strain's length
        self.tip_t = self.beam_t - 0.4 * mm
        if self.snaps:
            self.snap_beams(half_w)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)
        self.port("seat", self.plate.end)  # the face that rests on the case's rim
        self.port("lip_p", self.rail_p.side["+v"])  # the rails' outer faces
        self.port("lip_n", self.rail_n.side["-v"])

    def snap_beams(self, half_w):
        """The snap beams: profile in the y-z plane (u=y, v=z), 20mm wide along x, from the plate's top up."""
        self.beam_plane = Datum.frame(at=(-self.hook_w / 2, 0 * mm, 0 * mm), normal="+x")
        t0 = self.thickness
        y_in = half_w + GAP  # the beam's inner face
        y_out = y_in + self.beam_t
        z_ret = HOOK_Z0
        z_apex = z_ret + HOOK_RET
        z_tip = z_apex + HOOK_LEAD
        for sign in (1, -1):
            s = sign
            prof = (Sketch.path(start=(s * (y_in - 1.8 * mm), 1.0 * mm))
                    .line_to((s * y_out, 1.0 * mm))
                    .line_to((s * (y_out - 0.4 * mm), z_tip))  # tapers to 1.2mm at the tip
                    .line_to((s * y_in, z_tip))
                    .line_to((s * (y_in - HOOK_DEPTH), z_apex))
                    .line_to((s * y_in, z_ret), key="retaining")
                    .line_to((s * y_in, t0)).fillet(ROOT_R)  # root fillet: 1mm or more (typical), over half the beam's thickness
                    .line_to((s * (y_in - 1.8 * mm), t0))
                    .close())
            name = "p" if s > 0 else "n"
            self.add(f"beam_{name}", Extrude(prof.on(self.beam_plane), self.hook_w))
            self.port(f"hook_{name}", getattr(self, f"beam_{name}").side["retaining"])  # the hook's face that holds the lid

    def checks(self):
        yield min_wall()
        if not self.snaps:
            return
        y = HOOK_DEPTH - GAP  # how far the beam bends out to pass the wall's top edge: 0.8mm
        strain = 1.5 * (self.beam_t / mm) * (y / mm) / (self.beam_len / mm) ** 2  # cantilever formula, root t (conservative)
        yield check(f"snap beam strain 1.5*t*Y/L^2 = {strain:.3f} is under PETG's allowable 3% "
                    "(filamentfeed.com snap-fit guide)", strain <= STRAIN_PETG)
        yield check("the beam is at least 5 times its root thickness long (snap guide, typical)",
                    self.beam_len >= 5 * self.beam_t)
        yield check("the beam's tip is at least min_wall (1.2mm) thick", self.tip_t >= 1.2 * mm)
        yield check("the root fillet is 1mm or more (typical) and half the beam's thickness or more",
                    ROOT_R >= 1.0 * mm and ROOT_R >= self.beam_t / 2)


class AaCell(Part):
    """An AA cell lying along +x from its origin (the - end, flat). Bought in."""

    process = "none"
    material = "alkaline_cell"

    def build(self):
        self.axis = Datum.frame(normal="+x")
        self.can = Extrude(Sketch.circle(CELL_D / 2).on(self.axis), CELL_L)
        self.port("minus_end", self.can.start)  # n -x: the end at the origin
        self.port("far_end", self.can.end)
        self.port("side", self.can.side)


class Spring(Part):
    """A battery coil spring squeezed to its working length, modelled as its envelope. Bought in."""

    process = "none"
    material = "nickel_steel"

    def build(self):
        self.axis = Datum.frame(normal="+x")
        self.coil = Extrude(Sketch.circle(SPRING_D / 2).on(self.axis), SPRING_WORK)
        self.port("near_end", self.coil.start)
        self.port("far_end", self.coil.end)


class Strip(Part):
    """A contact strip: a flat plate, width across y (one cell's contact wide, or two cells' with the
    link between). Bought in."""

    process = "none"
    material = "nickel_steel"
    width: Length = STRAP_W
    meets = "left"  # a strip at the +x end faces the cavity with its -x face (left); at the -x end, its right

    def build(self):
        self.plate = Box(STRIP_T, self.width, STRIP_H)
        self.port("cavity_face", getattr(self.plate, self.meets))  # the face the spring or cell presses on


class MinusEndStrip(Strip):
    """A strip in the -x end wall: its +x face meets the cells and springs."""

    meets = "right"


MINUS_STRIP = {0: "term0", 1: "link12", 2: "link12", 3: "term3"}  # the strip each row's -x end touches
PLUS_STRIP = {0: "link01", 1: "link01", 2: "link23", 3: "link23"}  # and its +x end


class BatteryBox(Assembly):
    case_cls = Case
    lid_cls = Lid

    def build(self):
        self.case = self.case_cls()
        self.lid = self.lid_cls()
        joint(self.case.rim, self.lid.seat)  # the lid turns over onto the rim
        c = self.case
        pitch = PITCH
        z = FLOOR + CELL_D / 2  # the cell axis, a cell lying in the cradle's bottom
        half = CAVITY_L / 2
        # row i: plus end at -x for even rows, +x for odd; the spring is on the minus end
        for i in range(ROWS):
            y = row_y(i, pitch)
            if i % 2 == 0:  # plus at -x: cell from -x end, spring at the +x end
                self.add(f"cell_{i}", AaCell().at(-half, y, z))
                self.add(f"spring_{i}", Spring().at(half - SPRING_WORK, y, z))
            else:  # plus at +x: spring at the -x end, cell after it
                self.add(f"spring_{i}", Spring().at(-half, y, z))
                self.add(f"cell_{i}", AaCell().at(-half + SPRING_WORK, y, z))
        for end, rows in STRIPS:
            for name, (a, b) in rows.items():
                ya, yb = row_y(a, pitch), row_y(b, pitch)
                w = (yb - ya) + STRAP_W
                x = end * (half + STRIP_T / 2)
                self.add(f"strip_{name}", (MinusEndStrip if end < 0 else Strip)(width=w).at(x, (ya + yb) / 2, STRIP_FLOOR))

    def checks(self):
        yield no_interference(self.lid, self.case)
        for name in ("link01", "link23", "term0", "link12", "term3"):
            yield no_interference(self.case, getattr(self, f"strip_{name}"))
        for i in range(ROWS):
            cell, spring = getattr(self, f"cell_{i}"), getattr(self, f"spring_{i}")
            yield no_interference(self.case, cell)
            yield no_interference(self.lid, cell)
            yield no_interference(self.lid, spring)
            lo, hi = getattr(self, f"strip_{MINUS_STRIP[i]}"), getattr(self, f"strip_{PLUS_STRIP[i]}")
            touch = dict(at_most=0.05 * mm)
            if i % 2 == 0:  # strip, cell, spring, strip
                yield gap(lo.cavity_face, cell.minus_end, name=f"row {i}: the cell touches the -x strip", **touch)
                yield gap(cell.far_end, spring.near_end, name=f"row {i}: the spring touches the cell", **touch)
                yield gap(spring.far_end, hi.cavity_face, name=f"row {i}: the spring touches the +x strip", **touch)
            else:  # strip, spring, cell, strip
                yield gap(lo.cavity_face, spring.near_end, name=f"row {i}: the spring touches the -x strip", **touch)
                yield gap(spring.far_end, cell.minus_end, name=f"row {i}: the spring touches the cell", **touch)
                yield gap(cell.far_end, hi.cavity_face, name=f"row {i}: the cell touches the +x strip", **touch)
            yield gap(getattr(self.lid, f"contact_{i}"), cell.side, at_most=0.05 * mm,
                      name=f"row {i}: the lid's pad touches the cell's top")
            yield gap(getattr(self.case, f"seat_{i}"), cell.side, at_most=0.05 * mm,
                      name=f"row {i}: the cell lies in its cradle")
        yield gap(self.lid.lip_p, self.case.inside_p, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="lip rail to the inner wall, 0.2 to 0.3mm (typical)")
        yield gap(self.lid.lip_n, self.case.inside_n, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="lip rail to the inner wall, 0.2 to 0.3mm (typical)")
        if self.lid.snaps:
            for name in ("p", "n"):
                yield gap(getattr(self.lid, f"hook_{name}"), getattr(self.case, f"groove_{name}"), at_most=0.05 * mm,
                          name=f"the {name} snap's retaining face touches its groove's upper face (no lift)")
        yield check("a spring stays squeezed with the shortest cell (49.5mm): its free length covers the extra travel",
                    SPRING_WORK + (CELL_L - CELL_L_MIN) <= SPRING_FREE)


__main_part__ = BatteryBox
