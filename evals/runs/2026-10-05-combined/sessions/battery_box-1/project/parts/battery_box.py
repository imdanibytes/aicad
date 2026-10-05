"""A printed box for four AA cells in series (about 6V), with a snap-on lid and a hole for the two wires.

Intake (each line marked given by the user, or assumed):
- purpose: hold four AA cells for a little project, wired in series for about 6V: 4 x 1.5V (given);
- what it holds: four AA cells, IEC 60086 R6, 14.5mm across and 50.5mm long at most, about 23g each (assumed: the
  usual alkaline cell at its largest size; the catalog has no cell, so the size is a named constant, CELL_D and
  CELL_LEN, from that standard);
- series wiring: the cells lie side by side in a row, every other one turned round, so the pack's two terminals
  both come out at the -x end and one hole in that wall takes both wires (assumed: the way a bought 4xAA holder is
  laid out; the contacts and springs are bought in, see the bill of materials);
- lid: snaps on and off without tools, to change the cells (given); a hole for the two wires (given);
- nothing rattles, the box is tucked inside something else (given): each cell lies in its own round cradle, 0.15mm
  clear all round (measured), a spring contact at one end of each cell holds it along its axis, and the lid is
  0.35mm over the cells' tops, with a 0.25mm lip clearance all round;
- plain or fancy: plain (assumed);
- process and material: FDM, PETG (given: the task); PETG because the lid's snap tongues flex;
- wires: two insulated 22AWG wires, about 1.6mm across each (assumed), one round hole of 3.5mm;
- size of the box: not given, so it is only as big as the cells need (assumed); no screws and no inserts.

Bill of materials (bought in, not modelled): four AA cells; for the series chain, one coil-spring contact and one flat
contact plate per cell end as in a 4xAA holder (the spring ends press the cells along their axes; the two end
contacts carry the wire tabs); two 22AWG wires soldered to those tabs. Each end room is 4mm long, for 3.8mm of
contact (CONTACT_ROOM: a spring compressed to about 3mm and a 0.8mm plate; assumed, the datasheet of the contacts
bought settles it).

Options considered:
- a row of four cradles (chosen): one layer, every cell in its own round cradle, one flat lid over all four. By
  `aicad compare parts/battery_box.py --option "block options/battery_box_2x2.py"`: 63.3 x 70.6 x 19mm, 138.7g with
  the cells (46.6g of PETG), 37 checks passing;
- a 2 x 2 block in one flat rectangular pocket (`options/battery_box_2x2.py`, the same lid, snaps and cells): 63.3 x
  37.4 x 33.8mm, 122.5g with the cells (30.5g of PETG), 21 checks passing (it has no cradle checks to pass: two
  layers of cells touch each other and the walls, with no cradle to hold the lower cells, and the lid presses only
  the upper two). It takes half the footprint and 16g less plastic, but stands 33.8mm tall and holds each cell by
  the walls and its neighbours only. The row wins on holding each cell by its own shape (the point of "nothing
  rattles") and on a low profile (19mm); the 2 x 2 wins if footprint is what the project is short of: say so, and it
  is the other option;
- the lid held by friction alone (nothing holds it) or screwed on (inserts and a screwdriver: the user asked for no
  tools). Chosen: two snap tongues, below.

How it prints (designing-for-fdm):
- the case open side up, its flat floor on the bed (a box prints on its largest flat face); every cradle is cut down
  from the top, so the floor is solid and nothing overhangs; its bottom edges have a 0.4mm chamfer (elephant's foot);
- the lid outside face down, flat on the bed, 0.4mm chamfer round it; the lip and the two snap tongues rise from it,
  modelled in that orientation. A tongue is a strip of the lid's plate and lip, cut free by a U-shaped slit, so it
  springs sideways in the bed's plane, along the layers (a snap that sprang across the layers would crack). The nib
  and the groove have 40deg flanks, so they print without support; the wire hole is 3.5mm, a round top that prints;
- there is no load pulling a layer apart: the cells press down into a solid floor (compression).

The snap: each tongue is 14mm long, tapering from 2.0mm at its root to 1.6mm at its tip (the lip's own thickness),
its root rounded 1.0mm (half its thickness); the nib stands 0.6mm proud of the lip, the lip is 0.25mm from the wall,
so the tongue springs 0.35mm: a root strain of 1.5 t y / L^2 = 0.54%, a third under the 0.8% a brittle plastic (PLA)
allows, so PETG has room to spare. The nib sits in a groove 0.7mm deep, 16mm long (the lid goes on either way
round), in the inside of each long wall, 1.3mm below the rim. A thumb notch in the +x wall lets a fingernail lift the
lid's edge.

Departures from a skill's convention, and why:
- housing-electronics' lid is screwed to bosses or snapped; this one snaps, as the user asked, with a lip 0.25mm
  clear (its 0.2 to 0.3mm) and tongues cut in the lid itself, so they flex in the bed's plane (designing-for-fdm);
- the nib is a 0.6mm bump on a 1.6mm lip (2.2mm of solid there): a web a review of faces reads as 0.6mm, but it is
  not a free wall; the slit round the tongue leaves 1.45mm of lid plate outside it and the thumb notch leaves 1.2mm of
  wall (min_wall), none of them carrying a screw or clamp load;
- the cradle's load is stated (the cells' weight, "down"), and the load-across-layers lint, which reads a pull on the
  layers, is allowed on it: the cells press toward the bed through solid plastic (this is why mounting-and-bracing
  is listed; no bracket, hook or wall mounting is in this object).
"""
from aicad import (Assembly, Box, Chamfer, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, fit, gap, joint,
                   min_wall, mm, no_interference)

# --- the cells: IEC 60086 R6 (AA), the largest size the standard allows (assumed: no catalog item) ---
CELL_D = 14.5 * mm  # IEC 60086-2, size R6 (AA): 14.5mm across, at most
CELL_LEN = 50.5 * mm  # and 50.5mm long, at most, the nipple included
COUNT = 4  # given: four cells, in series
RIB = 1.2 * mm  # the web between two cradles: min_wall
MARGIN = 1.5 * mm  # the pocket is this much wider than the cradles, each side: room for the lid's lip
NOTCH_DEPTH = 1.2 * mm  # the thumb notch into the +x end wall
LID_T = 2 * mm  # the lid's plate
LIP_DEPTH = 3.8 * mm  # the lid's lip below its plate
LIP_WALL = 1.6 * mm  # the lip's thickness: four lines at 0.4mm
CONTACT_ROOM = 3.8 * mm  # a coil spring compressed to about 3mm and a plate of 0.8mm (assumed)

# --- the lid's snaps: the nib and its groove, drawn as (depth, height) profiles about the nib's mid-height ---
NIB_DEPTH = 0.6 * mm  # how far the nib stands proud of the lip
NIB_PROFILE = [(-0.2, -0.9), (0, -0.9), (0.6, -0.2), (0.6, 0.2), (0, 0.9), (-0.2, 0.9)]  # mm; 40deg flanks
GROOVE_DEPTH = 0.7 * mm  # into the wall: the nib's 0.6mm and 0.1mm to spare
GROOVE_PROFILE = [(-0.5, -1.0), (0, -1.0), (0.7, -0.2), (0.7, 0.2), (0, 1.0), (-0.5, 1.0)]  # mm; 40deg flanks
GROOVE_LEN = 16 * mm  # centred: the lid goes on either way round
NIB_HEIGHT_BELOW_RIM = 2.3 * mm  # the nib's mid-height, from the lid's seat down into the case
TONGUE_ROOT = 2.0 * mm
TONGUE_TIP = 1.6 * mm  # the lip's own thickness
SLIT = 1.2 * mm  # the slit outside the tongue; inside it is 1.4mm at the root
INNER_SLIT = 1.4 * mm


def profile(points, sign=1):
    """A closed polygon from (u, v) points in mm, u mirrored when sign is -1."""
    pts = [(sign * u * mm, v * mm) for u, v in points]
    path = Sketch.path(start=pts[0])
    for p in pts[1:]:
        path = path.line_to(p)
    return path.close()


def cradle_d():
    """The cradle: the cell plus the project's clearance allowance (0.3mm across: 0.15mm a side)."""
    return fit(CELL_D, "clearance")


class Case(Part):
    """The tub: four cradles in a row, the cells' axes along x, a wire hole in the -x end wall."""

    wall: Length = 2.4 * mm
    floor_t: Length = 2 * mm
    end_room: Length = 4 * mm  # between a cell's end and the end wall: the contact and its spring
    top_gap: Length = 0.2 * mm  # the rim above the cells' tops
    wire_d: Length = 1.6 * mm  # one insulated 22AWG wire
    cradled = True  # each cell in a round cradle below one pocket (False: a flat pocket, the 2 x 2 option)

    def dims(self):
        dc = cradle_d()
        width = COUNT * dc + (COUNT - 1) * RIB + 2 * MARGIN  # inside, across the row
        length = CELL_LEN + 2 * self.end_room  # inside, along the cells
        height = self.floor_t + dc + self.top_gap
        return dc, width, length, height

    def cells(self):
        """Each cell's axis, as (y, z): in a row, 0.15mm round each in its cradle."""
        dc = cradle_d()
        return [((i - (COUNT - 1) / 2) * (dc + RIB), self.floor_t + dc / 2) for i in range(COUNT)]

    def build(self):
        dc, width, length, height = self.dims()
        axis_z = self.floor_t + dc / 2
        self.body = Box(length + 2 * self.wall, width + 2 * self.wall, height)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.body.bottom)
        # one pocket from the top down to the cells' axis, then a round cradle for each cell below it
        self.pocket = Extrude(Sketch.rect(length, width).on(self.body.end), height - axis_z, cut=True)
        self.channel_frame = Datum.frame(at=(-length / 2, 0 * mm, axis_z), normal="-x")  # cuts toward +x
        self.channels = Extrude(Sketch.circle(dc / 2).on(self.channel_frame).at_each(
            [(y, 0 * mm) for y, _ in self.cells()]), length, cut=True)
        # the wire hole through the -x end wall: two wires side by side, 2 x wire_d, plus the allowance
        hole = fit(2 * self.wire_d, "clearance")
        self.wire_hole = Holes(hole, depth=self.wall + 1 * mm,
                               at=[(0 * mm, axis_z + 2 * mm - height / 2)]).through(self.body.left)
        # the snap grooves in the inside of the two long walls
        for i, s in enumerate((1, -1)):
            frame = self.add(f"groove_frame_{i}", Datum.frame(
                at=(GROOVE_LEN / 2, s * width / 2, height - NIB_HEIGHT_BELOW_RIM), normal="+x"))
            self.add(f"groove_{i}", Extrude(profile(GROOVE_PROFILE, s).on(frame), GROOVE_LEN, cut=True))
        # a thumb notch under the lid's edge at the +x end, to lift it with a fingernail
        self.notch = Extrude(Sketch.rect(12 * mm, 1.8 * mm).on(self.body.right, offset=(0 * mm, height / 2 - 0.9 * mm)),
                             NOTCH_DEPTH, cut=True)
        self.rim_plane = Datum.offset(self.origin, height)
        self.port("rim", self.rim_plane)  # a closure: the lid rests on it, no load=
        self.port("inside_front", self.pocket.side["-v"])  # the inner wall the lid's lip clears
        self.port("inside_left", self.pocket.side["-u"])  # the end walls' inner faces: the contacts' rooms
        self.port("inside_right", self.pocket.side["+u"])
        self.port("cradle", self.channels.side, load="down")  # the cells' weight, pressing into the cradles
        self.allow("load-across-layers", on=self.cradle, reason=(
            "the cells' 23g each press down into a cradle whose floor is solid PETG all the way to the bed: "
            "compression along the build direction, not a pull on the layers"))

    def checks(self):
        yield min_wall()
        yield check("the snap grooves leave the wall at min_wall or more (1.2mm, typical; 2.4mm wall, 0.7mm groove: "
                    "a margin of 0.5mm)", self.wall - GROOVE_DEPTH >= 1.2 * mm)
        yield check("a solid floor of 2mm or more under the cradles (typical)", self.floor_t >= 2 * mm)
        yield check("the thumb notch leaves the end wall at min_wall or more (1.2mm, typical)",
                    self.wall - NOTCH_DEPTH >= 1.2 * mm)
        hole = fit(2 * self.wire_d, "clearance")
        yield check("the wire hole takes both wires side by side (2 wires across, typical) and is 5mm or less "
                    "across (a round top that prints, typical)", 2 * self.wire_d <= hole <= 5 * mm)


class AACell(Part):
    """One AA cell as its envelope (a plain cylinder, axis along x): bought in, not printed."""

    process = "none"
    material = "aa_cell"

    def build(self):
        self.axis = Datum.frame(at=(-CELL_LEN / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.circle(CELL_D / 2).on(self.axis), CELL_LEN)
        self.port("end_a", self.body.start)  # one end face (n -x)
        self.port("end_b", self.body.end)  # the other end face (n +x)
        self.port("side", self.body.side, load="up")  # the cradle pushes up on it


class Lid(Part):
    """A plate with a ring lip inside the case wall and two snap tongues, printed plate down."""

    width: Length = 70.6 * mm  # across the row (y), outside: set by the assembly from the case
    length: Length = 63.3 * mm  # along the cells (x), outside
    wall: Length = 2.4 * mm  # the case's wall
    gap: Length = 0.25 * mm  # lip to wall, each side
    tongue_len: Length = 14 * mm  # the snap tongue's length, root to tip
    root_fillet: Length = 1.0 * mm  # half the tongue's root thickness

    def build(self):
        w, l = self.width - 2 * (self.wall + self.gap), self.length - 2 * (self.wall + self.gap)
        yb = w / 2  # the lip's outer face, +y side
        self.plate = Box(self.length, self.width, LID_T)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.bottom)
        self.lip = Box(l, w, LIP_DEPTH).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(l - 2 * LIP_WALL, w - 2 * LIP_WALL).on(self.lip.top),
                                  LIP_DEPTH, cut=True)
        self.top_plane = Datum.offset(self.origin, LID_T)
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        self.port("lip_front", self.lip.front)  # the lip's outer face against the case's front wall
        self.allow("port-obstructed", on=self.lip_front, reason=(
            "nothing is joined here: the port only lets a gap() measure the lip's outer face to the wall; the plate "
            "is the lip's base and the tongue's slit is a cut in it"))
        self.port("lip_left", self.lip.left)  # and its end faces, against the end walls (the turn swaps them)
        self.port("lip_right", self.lip.right)
        self.port("underside", self.lip_pocket.end)  # the plate's face over the cells
        # the snap tongues, one on each long side: a U-shaped slit round a strip of plate and lip
        xr, xt = -self.tongue_len / 2, self.tongue_len / 2
        for i, s in enumerate((1, -1)):
            ya_root, ya_tip = yb - TONGUE_ROOT, yb - TONGUE_TIP
            yd, yo = ya_root - INNER_SLIT, yb + SLIT
            pts = [(xr, yo), (xt + SLIT, yo), (xt + SLIT, yd), (xr, yd), (xr, ya_root), (xt, ya_tip), (xt, yb), (xr, yb)]
            path = Sketch.path(start=(pts[0][0], s * pts[0][1]))
            for k, (x, y) in enumerate(pts[1:], start=1):
                path = path.line_to((x, s * y))
                if k in (4, 7):  # the root corners of the tongue: filleted
                    path = path.fillet(self.root_fillet)
            slit = path.close()
            self.add(f"slit_{i}", Extrude(slit.on(self.lip.top), LIP_DEPTH + LID_T + 1 * mm, cut=True))
            frame = self.add(f"nib_frame_{i}", Datum.frame(
                at=(0.5 * mm, s * yb, LID_T + NIB_HEIGHT_BELOW_RIM), normal="+x"))
            self.add(f"nib_{i}", Extrude(profile(NIB_PROFILE, s).on(frame), 6 * mm))

    def checks(self):
        yield min_wall()
        bend = NIB_DEPTH - self.gap  # how far a tongue must spring in for its nib to pass the case's wall
        strain = 1.5 * (TONGUE_ROOT / self.tongue_len) * (bend / self.tongue_len)  # a cantilever's root strain, 1.5 t y / L^2
        yield check(f"a snap tongue's root strain stays under 0.8% (the limit for a brittle plastic: PLA; "
                    f"PETG takes more; a margin of a third): 1.5 t y / L^2 = {strain * 100:.2f}%",
                    strain < 0.008)
        yield check("a snap tongue is 5 times its root thickness long, or more (typical; 14mm for a 2mm root: a "
                    "margin of 40%)",
                    self.tongue_len >= 5 * TONGUE_ROOT)
        yield check("a snap tongue's root is rounded to half its thickness or more (typical)",
                    self.root_fillet >= TONGUE_ROOT / 2)


class BatteryBox(Assembly):
    case_cls = Case

    def build(self):
        self.case = self.case_cls()
        dc, width, length, height = self.case.dims()
        self.lid = Lid(width=width + 2 * self.case.wall, length=length + 2 * self.case.wall, wall=self.case.wall)
        joint(self.case.rim, self.lid.seat)
        for i, (y, z) in enumerate(self.case.cells()):
            self.add(f"cell_{i}", AACell().at(0 * mm, y, z))

    def checks(self):
        yield no_interference(self.lid, self.case)
        for i in range(COUNT):
            cell = getattr(self, f"cell_{i}")
            yield no_interference(self.case, cell)
            yield no_interference(self.lid, cell)
            yield gap(cell.side, self.case.cradle, at_least=0.1 * mm, at_most=0.25 * mm,
                      name=f"cell {i} lies 0.1 to 0.25mm clear of its cradle (typical): snug, nothing rattles")
            yield gap(cell.side, self.lid.underside, at_least=0.1 * mm, at_most=0.5 * mm,
                      name=f"the lid is 0.1 to 0.5mm over cell {i}: it cannot lift and rattle")
            yield gap(cell.end_a, self.case.inside_left, at_least=CONTACT_ROOM,
                      name=f"cell {i}'s -x end has 3.8mm or more for its contact and spring (assumed)")
            yield gap(cell.end_b, self.case.inside_right, at_least=CONTACT_ROOM,
                      name=f"cell {i}'s +x end has 3.8mm or more for its contact and spring (assumed)")
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case's long wall (typical): the lid drops in")
        # the joint turns the lid over about y: its x faces swap, so its left end lands at the case's right wall
        yield gap(self.lid.lip_left, self.case.inside_right, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case's end wall (typical)")
        yield gap(self.lid.lip_right, self.case.inside_left, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the other end wall (typical)")


__main_part__ = BatteryBox
