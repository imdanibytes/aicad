"""A printed box for four AA cells wired in series (about 6V), with a snap-on lid.

Intake (given = the user's words; assumed = the conventional answer, mine):
- purpose: hold four AA cells wired in series, about 6V, for a little project (given);
- where it goes: tucked inside something else, so nothing may rattle (given);
- what it carries: four AA cells, 14.5mm across and 50.5mm long at most, about 23g each (assumed: alkaline or
  NiMH, ANSI C18 maximum sizes); nothing else bears on the box (assumed);
- the lid: snaps on and off by hand to change the cells, no tools (given);
- the wires: one hole for the two wires, the box's own two terminals (given); two 22AWG wires, 1.6mm each (assumed);
- process and material: FDM and PETG (given in the brief); a 0.4mm nozzle, 1.2mm min wall (assumed);
- plain or fancy: plain, a rectangular tub with rounded corners (assumed);
- layout: the four cells side by side across the box, their axes along its length, the way a bought 4xAA holder
  lies; alternate cells reversed, so each pair is linked at an end wall (assumed);
- no fixings: it is tucked in, not screwed (assumed); the cells are not clamped, they sit held.

Bill of materials (bought in, named; the Cell part below stands for the cells):
- 4 x AA cells;
- 5 x battery contacts, nickel-plated steel, 0.5mm strip with a 0.7mm dimple, 1.2mm over all, seated flush in the
  end walls (the "seats"): 2 single contacts for the terminals, 3 link strips each spanning two cells; the negative
  end of every cell on a coil spring, 3mm solid and 8mm free;
- 2 x 22AWG hookup wire, red (+) and black (-), soldered to the two terminal contacts.

Options considered (the snap is the structural choice; compare: `aicad compare parts/battery_box.py
--option "hooks options/battery_box_hooks.py"`):
1. a lid with two snap tongues cut out of its own plate (chosen): each tongue lies in the plate, so it bends in the
   bed's plane, along the layers; a post and a 45deg bump on its tip click into a groove in the long wall. compare:
   39/39 checks, 133.3g, 62.4 x 70 x 20.2mm, no lints; the tongue's root strain is 0.41%, half PLA's 0.8%
   allowance, so PETG has margin; it releases by hand because the bump's retaining flank is 45deg;
2. the usual vertical snap hooks, posts hanging from the lid's edge (options/battery_box_hooks.py): printed lid
   down the post stands upright and bends across the layers, where a print splits, and at 4mm it must bend 0.4mm:
   root strain 10.3% (compare: 33/34 checks, the strain check fails; same size, 133.8g). Rejected;
3. cells stacked 2x2 (two rows of two): not modelled (a different layout, not a different joint); the upper row
   needs its own floor and walls, which print as an overhang or with support, and the series wiring crosses
   between rows. Rejected for the single row, which prints without support;
4. a screwed lid: rejected, the user asked for no tools; a sliding dovetail lid: rejected, it rubs and the snap is
   simpler.

Wiring, series: cell 0's negative is a terminal at the left end wall; a link strip at the right wall joins cell 0's
positive to cell 1's negative; one at the left joins cell 1's positive to cell 2's negative; one at the right joins
cell 2's positive to cell 3's negative; cell 3's positive is the other terminal, at the left end wall, so both wires
leave by the one hole there. wiring() walks this, and a check keeps it a single chain of four.

Nothing rattles:
- along a cell: its positive button rests on its contact, flush in the wall, and its negative end on a spring that
  takes up the 5.5mm left (compressed between 3mm solid and 8mm free): a gap() check on each cell's two ends;
- across: each cell sits 0.25mm from the wall or divider beside it each side (gap() checks, 0.2 to 0.3mm): held,
  not tight, so a cell goes in by hand and a cell 0.2mm over size still fits;
- up and down: a crush pad on the lid (two to a cell) touches each cell's top, and the lid's bumps sit on the upper
  flank of their grooves, so the lid is held down on the rim; the cells cannot lift;
- the lid in the plane: the posts stand 0.2mm from the long walls' inner faces and the grooves are 0.2mm longer than
  the posts, so the lid cannot slide.

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the case prints open side up, its floor on the bed; the lid prints plate down, its outside face on the
  bed, posts and pads standing up. print_direction stays +z, the project default, for both. Nothing carries a load but
  the cells' weight (about 23g each) on a flat floor, along the layers' normal: a compression.
- layers: the one flexing part is the snap tongue. It is cut out of the plate, so it lies in the bed's plane and bends
  along the layers; each tapers from 3.0mm at its root to 1.6mm at its tip, with a 1.5mm root fillet (half the root
  width); PETG, not PLA; strain 0.41% (a check()); 21mm long against 3mm root, over the 5x rule.
- bed-face: both parts have one large flat face on the bed, with a 0.5mm chamfer round it against elephant's foot.
- overhangs: none past 45deg: the bump's flanks, the seats' roofs and the groove's roof are all 45deg, drawn as such.
- round-tops: the one hole in an upright wall is the 3.5mm wire hole, under max_round_top (5mm).
- bridges: no flat roof anywhere, so no allow().
- walls: every wall at least min_wall (1.2mm: the dividers, the posts); the walls are 3.2mm so a 1.2mm seat or a 0.5mm
  groove leaves 2mm or more behind it; the floor is 2.5mm; the lid plate 2mm.
- hollow: the case is one pocket cut down from the top, stopping 2.5mm above the bed; the lid is a plate: no Shell.
- corners: the cavity's vertical corners and the tongue's root are rounded 1.5mm. The dividers' roots on the floor are
  left square: no load runs through them (they only keep the cells in their bays).
- flex, bed-chamfer: as above.

Departures from a skill's convention:
- designing-for-fdm, walls: 3.2mm walls, not about uniform with the 2mm lid and 2.5mm floor, to leave 2mm behind the
  seats; the dividers, posts and pads are 1.2mm: all at least min_wall, none under a load.
- designing-for-fdm, corners: the dividers' and the pads' roots are square (not on a load path).
- designing-an-object, loads: the cells rest on the floor along a line (a cylinder); the case's cell_seat port states
  it (load="down"); the cells carry no port of their own, since a load on a round face is not read by any lint and
  states nothing the case's port does not.
- a lid resting on its box states no load (a closure).
"""
import math

from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall, mm,
    no_interference,
)

CELL_D = 14.5 * mm  # AA, ANSI C18 maximum
CELL_L = 50.5 * mm  # AA with its button, maximum
BUTTON_D = 5.5 * mm  # the positive button
BUTTON_H = 1.0 * mm
PLATE_T = 1.2 * mm  # a battery contact: 0.5mm nickel-plated steel with a 0.7mm dimple, flush with the wall's face
SEAT_W = 8.0 * mm  # one contact's width, along y
GROOVE_DEPTH = 0.5 * mm  # the snap groove in a long wall: its depth, the height of its floor, its middle below the rim
GROOVE_FLAT = 1.4 * mm
GROOVE_Z = 3.0 * mm
N_CELLS = 4
CELL_V = 1.5  # volts, nominal (alkaline 1.5, NiMH 1.2)
# The series wiring: which neighbouring cells a link strip joins at each end wall (cells counted along the width).
# "left" is the end wall at -x, "right" the one at +x. The two cells left unlinked at one end are the terminals.
LINKS = {"left": [(1, 2)], "right": [(0, 1), (2, 3)]}
PLAY = 0.25 * mm  # a cell's room each side in its bay
DIVIDER = 1.2 * mm  # between bays: three perimeters


WALL = 3.2 * mm  # every wall: a 1.2mm seat or a 0.5mm groove with 2mm or more of wall behind it
SPRING_ZONE = 5.5 * mm  # the cavity beyond a cell's length: its spring, 4.5mm compressed, and 1mm slack
CAVITY_W = N_CELLS * (CELL_D + 2 * PLAY) + (N_CELLS - 1) * DIVIDER
CAVITY_L = CELL_L + SPRING_ZONE
HEIGHT = 18.2 * mm  # the rim above the bed: the cells' tops (floor 2.5mm + 14.5mm) and a 1.2mm crush pad


def pitch():
    return CELL_D + 2 * PLAY + DIVIDER


def cell_y(i):
    return (i - (N_CELLS - 1) / 2) * pitch()


def positive_ends():
    """Walk the series chain from the cell whose negative end is a terminal at the left wall, and return the end each
    cell's positive terminal faces (-1 left, +1 right). Every link joins one cell's positive to the next one's
    negative, so the chain is the cells in order 0, 1, 2, 3."""
    links = {-1: LINKS["left"], +1: LINKS["right"]}
    pos = {0: +1}  # cell 0's negative faces the left wall (a terminal), so its positive faces the right
    for i in range(1, N_CELLS):
        end = pos[i - 1]  # the previous cell's positive is linked, at that end, to this cell's negative
        assert (i - 1, i) in links[end], f"cells {i - 1} and {i} are not linked at end {end}"
        pos[i] = -end  # so this cell's negative is at that end, and its positive at the other
    return pos


def terminals():
    """The cells left unlinked at an end: (end, cell) for each, where a wire is soldered."""
    out = []
    for end, key in ((-1, "left"), (+1, "right")):
        linked = {c for pair in LINKS[key] for c in pair}
        out += [(end, i) for i in range(N_CELLS) if i not in linked]
    return out


def seat_spans(seat_w):
    """The contact seats, in order: (end, middle y, width, the cells it serves). One for each terminal, then one for
    each link strip, spanning its two cells."""
    spans = [(end, cell_y(i), seat_w, (i,)) for end, i in terminals()]
    for end, key in ((-1, "left"), (+1, "right")):
        spans += [(end, (cell_y(a) + cell_y(b)) / 2, cell_y(b) - cell_y(a) + seat_w, (a, b)) for a, b in LINKS[key]]
    return spans


def ccw(points):
    """The points counterclockwise (Sketch.polygon wants them so): reversed if they run clockwise."""
    area = sum((a[0] / mm) * (b[1] / mm) - (b[0] / mm) * (a[1] / mm) for a, b in zip(points, points[1:] + points[:1]))
    return points if area > 0 else points[::-1]


def rounded(width, depth, r, keys=False):
    """A width x depth rectangle about the origin, corners rounded to r; keys=True names its sides."""
    u, v = width / 2, depth / 2
    k = (lambda n: n) if keys else (lambda n: None)
    return (Sketch.path(start=(-u, -v)).line_to((u, -v), key=k("front")).fillet(r).line_to((u, v), key=k("right"))
            .fillet(r).line_to((-u, v), key=k("back")).fillet(r).close(key=k("left"), fillet=r))


class Case(Part):
    """The tub: floor on the bed, four cell bays split by dividers, contact seats and the wire hole in the end
    walls, snap grooves in the long walls. Cells lie along x, side by side along y."""

    wall: Length = WALL
    floor: Length = 2.5 * mm
    height: Length = HEIGHT
    divider_h: Length = 10.0 * mm  # above the floor: past the cell's axis (7.25mm), so a cell cannot climb out
    divider_l: Length = 40.0 * mm  # the end zones stay clear for the springs and the wires
    spring_zone: Length = SPRING_ZONE
    corner: Length = 3.0 * mm  # outside corner radius
    inner_corner: Length = 1.5 * mm  # the cavity's vertical corners (typical: 1mm or more)
    seat_depth: Length = PLATE_T  # a contact seat: a recess in the end wall for a contact, 2mm of wall behind
    seat_h: Length = 6.0 * mm
    seat_w: Length = SEAT_W  # one contact's width, along y
    wire_d: Length = 3.2 * mm  # two 22AWG wires side by side
    groove_x: Length = 3.4 * mm  # the groove's length along x: the post's 3mm and 0.2mm each end
    groove_depth: Length = GROOVE_DEPTH
    groove_flat: Length = GROOVE_FLAT  # its floor's height; the flanks are 45deg
    groove_z: Length = GROOVE_Z  # the groove's middle below the rim

    def build(self):
        cavity_w, cavity_l = CAVITY_W, CELL_L + self.spring_zone
        depth = self.height - self.floor
        axis_z = self.floor + CELL_D / 2
        self.body = Extrude(rounded(cavity_l + 2 * self.wall, cavity_w + 2 * self.wall, self.corner), self.height)
        self.pocket = Extrude(rounded(cavity_l, cavity_w, self.inner_corner, keys=True).on(self.body.end), depth,
                              cut=True)
        floor_face = self.pocket.end  # the cavity's floor: n +z, u +x, v +y
        for j in range(N_CELLS - 1):  # the dividers, one between each pair of bays
            y = (cell_y(j) + cell_y(j + 1)) / 2
            self.add(f"divider_{j}",
                     Box(self.divider_l, DIVIDER, self.divider_h).on(floor_face, offset=(0 * mm, y)))
        # contact seats: one for each terminal, one for each link strip, spanning its two cells
        half = cavity_l / 2
        zlo, zhi = axis_z - self.seat_h / 2, axis_z + self.seat_h / 2
        d = self.seat_depth
        for k, (end, yc, width, _) in enumerate(seat_spans(self.seat_w)):
            # a profile in the plane square to y (u = -x, v = +z), a cut, so it runs back along -y: a recess into the end
            # wall at x = end*half, deeper means u moves by -end*d; its roof rises 45deg as it goes in, so it prints
            u0, into = -end * half, -end
            pts = [(u0, zlo), (u0 + into * d, zlo), (u0 + into * d, zhi + d), (u0, zhi)]
            plane = self.add(f"seat_plane_{k}", Datum.frame(at=(0 * mm, yc + width / 2, 0 * mm), normal="+y"))
            self.add(f"seat_{k}", Extrude(Sketch.polygon(points=ccw(pts)).on(plane), width, cut=True))
        # the wire hole: through the left end wall between cells 0 and 1, at the cells' axis height; on a datum at the
        # wall's inner face (the seats cut into the face and move its centre, so offsets from the face would drift)
        self.wire_plane = Datum.frame(at=(-half, (cell_y(0) + cell_y(1)) / 2, axis_z), normal="+x")
        self.wire_hole = Extrude(Sketch.circle(fit(self.wire_d, "clearance") / 2).on(self.wire_plane),
                                 self.wall + 1 * mm, cut=True)
        # snap grooves in the long walls: 45deg flanks, so no overhang
        yw = cavity_w / 2
        zc = self.height - self.groove_z
        g, f = self.groove_depth, self.groove_flat
        plane = self.groove_plane = Datum.frame(at=(self.groove_x / 2, 0 * mm, 0 * mm), normal="+x")  # a cut runs back along -x
        for s, name in ((+1, "groove_back"), (-1, "groove_front")):
            pts = [(s * yw, zc - f / 2 - g), (s * (yw + g), zc - f / 2), (s * (yw + g), zc + f / 2),
                   (s * yw, zc + f / 2 + g)]
            self.add(name, Extrude(Sketch.polygon(points=ccw(pts)).on(plane), self.groove_x, cut=True))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # the face on the bed: against elephant's foot
        self.rim_plane = Datum.offset(self.origin, self.height)
        self.port("rim", self.rim_plane)
        self.port("cell_seat", floor_face, load="down")  # the cells rest on it
        for k in range(len(seat_spans(self.seat_w))):  # each seat's floor: the face a contact plate lies on
            self.port(f"seat_{k}_floor", getattr(self, f"seat_{k}").side[1])
        self.port("front_wall", self.pocket.side["front"])  # the long walls' inner faces, which the outer cells sit beside
        self.port("back_wall", self.pocket.side["back"])
        for j in range(N_CELLS - 1):  # each divider's two faces, one to each of its cells
            self.port(f"div_{j}_front", getattr(self, f"divider_{j}").front)
            self.port(f"div_{j}_back", getattr(self, f"divider_{j}").back)

    def checks(self):
        yield min_wall()
        hole = fit(self.wire_d, "clearance")
        yield check("the wire hole passes two 22AWG wires side by side (3.2mm) and stays under max_round_top (5mm)",
                    self.wire_d <= hole <= 5 * mm)
        yield check("a seat is as deep as its 1.2mm contact (flush) and leaves 2mm or more of wall (typical: 2mm under a load)",
                    self.seat_depth == PLATE_T and self.seat_depth <= self.wall - 2 * mm)
        yield check("the groove leaves 2mm or more of wall behind it (typical: 2mm under a load)",
                    self.wall - self.groove_depth >= 2 * mm)


class Lid(Part):
    """A plate that closes the tub, printed plate down. Two snap tongues are cut out of the plate itself, each with a
    post and a bump on it that clicks into a groove of the case's long wall."""

    length: Length = CAVITY_L + 2 * WALL
    width: Length = CAVITY_W + 2 * WALL
    cavity_w: Length = CAVITY_W
    thickness: Length = 2.0 * mm
    corner: Length = 3.0 * mm
    tongue_root: Length = 3.0 * mm  # its width at the root, tapering to the tip
    tongue_tip: Length = 1.6 * mm
    tongue_x0: Length = -19.5 * mm  # the root, along x; the post is at x = 0
    post_x: Length = 3.0 * mm
    post_t: Length = 1.2 * mm  # three perimeters
    post_h: Length = 4.0 * mm  # above the plate
    post_gap: Length = 0.2 * mm  # post face to the cavity wall
    bump_h: Length = 0.6 * mm
    bump_base: Length = 2.0 * mm  # 45deg flanks round a 0.8mm flat tip
    bump_z: Length = 2.65 * mm  # the bump's middle below the rim in use; set so its upper flank rests on the groove's
    root_fillet: Length = 1.5 * mm  # half the root width
    slot_in: Length = 2.0 * mm  # the slot beside the tongue, toward the middle
    slot_out: Length = 1.8 * mm  # and beyond it
    slot_tip: Length = 2.0 * mm  # past the tip
    pad_h: Length = 1.2 * mm  # the crush pad: down to the cells' tops
    pad_w: Length = 3.0 * mm

    def build(self):
        t = self.thickness
        yw = self.cavity_w / 2
        self.plate = Extrude(rounded(self.length, self.width, self.corner), t)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)  # before the slots: only the outline's edges
        y_o = yw - self.post_gap  # the tongue's outer edge, flush with the post's face
        x_r, x_t = self.tongue_x0, self.post_x / 2
        for s, name in ((+1, "tongue_back"), (-1, "tongue_front")):
            y_ir, y_it = y_o - self.tongue_root, y_o - self.tongue_tip
            pts = [(x_r, y_ir), (x_t, y_it), (x_t, y_o), (x_r, y_o), (x_r, y_o + self.slot_out),
                   (x_t + self.slot_tip, y_o + self.slot_out), (x_t + self.slot_tip, y_ir - self.slot_in),
                   (x_r, y_ir - self.slot_in)]
            sk = (Sketch.path(start=(pts[0][0], s * pts[0][1])).line_to((pts[1][0], s * pts[1][1]))
                  .line_to((pts[2][0], s * pts[2][1])).line_to((pts[3][0], s * pts[3][1])).fillet(self.root_fillet)
                  .line_to((pts[4][0], s * pts[4][1])).line_to((pts[5][0], s * pts[5][1]))
                  .line_to((pts[6][0], s * pts[6][1])).line_to((pts[7][0], s * pts[7][1]))
                  .close(fillet=self.root_fillet))
            self.add(f"slot_{name}", Extrude(sk.on(self.plate.end), t, cut=True))
        # the posts: a profile in the plane square to x (u = +y, v = +z), extruded 3mm along +x; the bump on the
        # outer face, 45deg flanks; the tongue's tip below it holds it
        plane = self.post_plane = Datum.frame(at=(-self.post_x / 2, 0 * mm, 0 * mm), normal="+x")
        zb = t + self.bump_z
        h, bb = self.bump_h, self.bump_base
        for s, name in ((+1, "post_back"), (-1, "post_front")):
            y1 = y_o
            y0 = y_o - self.post_t
            pts = [(s * y0, t - 0.2 * mm), (s * y1, t - 0.2 * mm), (s * y1, zb - bb / 2),
                   (s * (y1 + h), zb - bb / 2 + h), (s * (y1 + h), zb + bb / 2 - h), (s * y1, zb + bb / 2),
                   (s * y1, t + self.post_h), (s * y0, t + self.post_h)]
            self.add(name, Extrude(Sketch.polygon(points=ccw(pts)).on(plane), self.post_x))
        # crush pads on the cells' tops, two to a cell
        self.pads = Box(8 * mm, self.pad_w, self.pad_h).on(self.plate.end).at_each(
            [(x, cell_y(i)) for i in range(N_CELLS) for x in (-12 * mm, 12 * mm)])
        self.port("seat", self.plate.end)  # the face that rests on the rim (turned over onto it by the joint)
        self.port("pad_tip", self.pads[0].top)  # the first crush pad's face, on the cell below it

    def checks(self):
        yield min_wall()
        # a cantilever's tip deflection: the bump's height beyond the wall's face, root strain 1.5 t y / L^2 (t the
        # root width, a taper only lowers it); PLA 0.5 to 0.8%, PETG tougher
        y = self.bump_h - self.post_gap
        length = self.post_x / 2 - self.tongue_x0
        strain = 1.5 * (self.tongue_root / length) * (y / length)
        yield check(f"snap tongue root strain {strain * 100:.2f}% under 0.8% (PLA's allowance, typical; PETG takes more)",
                    strain < 0.008)
        yield check("tongue root fillet half the root width or more (typical)", self.root_fillet >= self.tongue_root / 2)
        yield check("tongue is 5 times as long as its root is wide or more (typical)",
                    length >= 5 * self.tongue_root)
        yield check("tongue tapers from root to tip", self.tongue_tip < self.tongue_root)
        # the bump's upper flank (the one toward the plate) against the groove's upper flank, both 45deg: the gap
        # between them along z is set by where the bump sits below the rim against where the groove does
        zb_above_zc = GROOVE_Z - self.bump_z
        flank_gap = GROOVE_FLAT / 2 + GROOVE_DEPTH - zb_above_zc - self.bump_base / 2 + self.post_gap
        yield check(f"the bump's upper flank rests on the groove's, {flank_gap / mm:.2f}mm between (0 to 0.1mm), so the "
                    f"lid is held down on the rim", 0 * mm <= flank_gap <= 0.1 * mm)
        yield check("the bump clears the groove's floor and the post clears the wall (a snap in, then free)",
                    self.bump_h - self.post_gap < GROOVE_DEPTH and self.post_gap > 0 * mm)


class Cell(Part):
    """An AA cell as a stand-in: bought in, so process none; lies along x, its positive end at +x."""

    process = "none"
    material = "aa_cell"

    def build(self):
        self.axis = Datum.frame(at=(-CELL_L / 2, 0 * mm, 0 * mm), normal="+x")  # the negative end's plane
        self.body = Extrude(Sketch.circle(CELL_D / 2).on(self.axis), CELL_L - BUTTON_H)
        self.button = Extrude(Sketch.circle(BUTTON_D / 2).on(self.body.end), BUTTON_H)
        self.port("pos", self.button.end)
        self.port("neg", self.body.start)
        self.port("side", self.body.side)  # the round face: its load is stated on the case's cell_seat, where it rests


class BatteryBox(Assembly):
    """Four cells, the case and the lid."""

    lid_part = Lid  # the lid kind: options/battery_box_hooks.py swaps in a vertical-hook lid, to compare

    def build(self):
        self.case = Case()
        self.lid = self.lid_part()
        pos = positive_ends()
        half = (CELL_L + self.case.spring_zone) / 2
        axis_z = self.case.floor + CELL_D / 2
        for i in range(N_CELLS):
            # the positive end against its plate at the wall; turned 180deg about z when it must face -x
            x = pos[i] * (half - CELL_L / 2)
            self.add(f"cell_{i}", Cell().at(x, cell_y(i), axis_z, turn=(0 if pos[i] > 0 else 180) * deg))
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        pos = positive_ends()
        yield no_interference(self.lid, self.case)
        for i in range(N_CELLS):
            cell = getattr(self, f"cell_{i}")
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
            # nothing rattles along the cell: its positive end (the button) on its plate in the wall, its negative end
            # on a spring between 3mm (solid) and 8mm (free) long, so the spring is working, compressed
            def seat(end):
                return next(k for k, (e, _, _, cells) in enumerate(seat_spans(SEAT_W)) if i in cells and e == end)
            yield gap(cell.pos, getattr(self.case, f"seat_{seat(pos[i])}_floor"), at_least=PLATE_T - 0.1 * mm,
                      at_most=PLATE_T + 0.1 * mm,
                      name=f"cell {i}: the positive button rests on its 1.2mm contact, flush with the wall: no end play")
            yield gap(cell.neg, getattr(self.case, f"seat_{seat(-pos[i])}_floor"), at_least=3 * mm, at_most=8 * mm,
                      name=f"cell {i}: the negative end is 3 to 8mm from its seat's floor: a spring (3mm solid, 8mm "
                           f"free) holds it, compressed")
        # nothing rattles across the cells: each is 0.25mm from the wall or the divider beside it each side
        yield gap(self.cell_0.side, self.case.front_wall, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="cell 0: 0.2 to 0.3mm from the long wall (held, not tight)")
        yield gap(self.cell_3.side, self.case.back_wall, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="cell 3: 0.2 to 0.3mm from the long wall (held, not tight)")
        for j in range(N_CELLS - 1):
            yield gap(getattr(self, f"cell_{j}").side, getattr(self.case, f"div_{j}_front"), at_least=0.2 * mm,
                      at_most=0.3 * mm, name=f"cell {j}: 0.2 to 0.3mm from the divider beside it")
            yield gap(getattr(self, f"cell_{j + 1}").side, getattr(self.case, f"div_{j}_back"), at_least=0.2 * mm,
                      at_most=0.3 * mm, name=f"cell {j + 1}: 0.2 to 0.3mm from the divider beside it")
        yield gap(self.cell_0.side, self.lid.pad_tip, at_most=0.1 * mm,
                  name="the lid's crush pad rests on the cell below it, no play up and down")
        yield check(f"{N_CELLS} cells in series, {N_CELLS * CELL_V:.0f}V nominal (given: about 6V)",
                    N_CELLS * CELL_V == 6.0 and set(positive_ends()) == set(range(N_CELLS)))
        yield check("both terminals are at the left end wall, where the wire hole is",
                    sorted(e for e, _ in terminals()) == [-1, -1])


__main_part__ = BatteryBox
