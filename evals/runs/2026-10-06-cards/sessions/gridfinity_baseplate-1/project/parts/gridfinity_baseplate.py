"""Gridfinity baseplates for a desk drawer 380 x 290 x 60mm inside: eight printed pieces
(four baseplates and four padding strips, none over the 220mm bed) on one adhesive grip liner.

Intake:
- purpose: fill a desk drawer with Gridfinity, so bins stand in it in a grid (given);
- what it holds: Gridfinity bins in its sockets, a few hundred grams each (assumed);
- plain or fancy: plain, the standard baseplate, a flat floor, no magnets (assumed);
- constraints: the drawer inside is 380 x 290mm and 60mm deep (given); each piece must fit a
  220mm bed (given); the baseplates must not slide around in the drawer (given); fill the
  drawer as fully as possible (given); FDM in PLA (given), 0.4mm nozzle, 1.2mm minimum wall,
  0.3mm fit allowance, 250mm of bed height (assumed); bins stack, up to a 7u bin with its
  lip (assumed).

The standard (working-to-a-standard): Gridfinity baseplate, units x 42mm with no gap, sockets
5mm deep (Stu142, Gridfinity Documentation, drawing Baseplate Profile), followed through the
spec card (`aicad card gridfinity`, `gridfinity.baseplate(units_x, units_y)`): every socket
value comes from the card with its source, and the build checks the card's rules on each
baseplate (`follows()`). The padding strips and the liner are not Gridfinity: they take up the
drawer's slack.

How it fills the drawer: 380 / 42 = 9.05 units and 290 / 42 = 6.9 units, so the grid is 9 x 6
units (378 x 252mm), centred; the slack is 1mm each side in x, and in y 19mm each side. In y it
is taken up by a padding strip along the front and one along the back, each leaving 0.3mm
(assumed, the project's clearance) to the drawer wall; the 1mm in x is left (a unit
more would not fit: 10 x 42 = 420).
A baseplate with its padding cast in is the usual way to take up the slack, but the card's
`grid` rule holds a baseplate to exactly its units of 42mm, so the padding is its own part: a
strip printed flat, butted to the baseplate's edge and held to it by the liner.

Why four baseplates: the bed takes 5 units (210mm), not 6 (252mm), so the 9 columns split 5 + 4
and the 6 rows 3 + 3, and a seam falls between two units, never inside a bin's foot.
Options considered:
1. four baseplates, 2 columns (5 + 4 units) x 2 rows (3 + 3 units), and four strips (chosen);
2. six baseplates, 3 columns of 3 units x 2 rows of 3 units, and six strips
   (`options/thirds.py`). `aicad compare` of the two (both build, every check passes): 10 parts
   against 14 (the drawer and the liner included), so 8 printed pieces against 12, and 46 checks
   against 65; the mass is the same, 20375.9g against 20375.8g, nearly all of it the steel drawer.
   Its prints are smaller (126mm pieces) but nothing needs them smaller: the 210mm piece is
   under the 220mm bed, so it adds four pieces and four seams for nothing. Chosen: the first.
3. one baseplate with its padding cast in, as a generator makes it: it fails the card's `grid`
   rule (checked: measured 144.7mm against 126mm), so no.
Not sliding, three things together (assumed, the user gave none):
a. the padding fills the drawer front to back to 0.3mm each side, so the rows cannot shift in
   y or turn; the 1mm each side in x is where they can shift;
b. one sheet of self-adhesive silicone grip liner under all eight pieces, 1mm thick: it grips
   the drawer's floor (the pieces are stuck to it) and holds the pieces to each other, so the
   seams stay closed and the whole mat is one;
c. no screws and no magnets: the user did not ask, and the drawer is not ours to drill.

Orientation (designing-for-fdm): each piece prints on its underside, the face that lies on the
liner, flat on the bed, sockets up; the sockets' steps are 45deg and narrow downward, so there
is no overhang, and the bed face's edge has a 0.5mm chamfer (elephant's foot).

Bill of materials (bought in, not printed):
- 1 x adhesive-backed silicone grip-liner sheet, 1mm thick, 378 x 289.4mm (cut from a roll);
- 1 x cyanoacrylate or PLA-safe glue, a few drops, to tack each strip to its baseplate edge.
"""
from aicad import (Assembly, Box, Chamfer, Datum, Extrude, Length, Loft, Part, Sketch, check, gap, joint, min_wall,
                   mm, no_interference)
from aicad.cards import gridfinity

GRID = 42 * mm  # Gridfinity: the pitch of the grid (card gridfinity, grid)
DRAWER_X = 380 * mm  # given: the drawer inside, left to right
DRAWER_Y = 290 * mm  # given: front to back
DRAWER_Z = 60 * mm  # given: its depth
BED = 220 * mm  # given: the printer's bed, each way
SIDE_GAP = 0.3 * mm  # assumed: from a piece to a drawer wall in y (the project's clearance allowance)
FLOOR = 2 * mm  # assumed: the baseplate's floor under its sockets (the card: at least 5mm below the top)
LINER = 1 * mm  # assumed: the grip liner's thickness
BIN_UNITS = 7  # assumed: the tallest bin, in height units, that must stack with its lip

BIN = gridfinity.bin(1, 1, BIN_UNITS)  # card gridfinity: the bin's height_unit, lip_h and total


class Baseplate(Part):
    """One standard baseplate piece: units_x x units_y sockets, centred on its origin."""
    units_x = 5  # plain attributes, varied by a subclass (a parameter is a Length)
    units_y = 3

    def build(self):
        spec = gridfinity.baseplate(self.units_x, self.units_y)
        self.spec = spec
        self.thick = FLOOR + spec.socket_depth  # the floor, then the sockets' 5mm
        self.body = Box(self.units_x * GRID, self.units_y * GRID, self.thick)
        profile = spec.socket_profile(FLOOR)  # one socket's cut: sections bottom up, from the card
        self.levels = Datum.offsets(self.origin, [h for h, _ in profile])
        self.sockets = []
        for k, (ux, uy) in enumerate(spec.unit_centres()):
            sock = Loft([sk.on(self.levels[i], offset=(ux, uy)) for i, (_, sk) in enumerate(profile)],
                        ruled=True, cut=True)
            self.add(f"socket_{k}", sock)
            self.sockets.append(sock)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # against the first layer's flare
        self.follows(spec, footprint=self.body.start)
        # the plate's underside lies on the liner and the liner's reaction pushes up into it; the
        # layers run flat, so that load is a column in compression (the lint reads +z as a pull)
        self.port("seat", self.body.start, load="up")
        self.allow("load-across-layers", on=self.seat,
                   reason="the floor's reaction to the bins' weight: a compression column through the "
                          "layers onto the bed face, not a pull on them")
        for k, sock in enumerate(self.sockets):
            self.port(f"bin_{k}", sock.start, load="down")  # a bin's foot stands on the socket's floor
        self.port("edge_left", self.body.left)
        self.port("edge_right", self.body.right)
        self.port("edge_front", self.body.front)
        self.port("edge_back", self.body.back)

    def checks(self):
        yield min_wall()
        yield check("the piece fits the 220mm bed (given), each way",
                    self.units_x * GRID <= BED and self.units_y * GRID <= BED)
        # the ridge between two sockets is 2 x the profile's 2.15mm at its upright (the card's socket_top),
        # and the edge ridge half that: thicker than min_wall, so the thin knife edge at the very top
        # (the 45deg lead-in meeting at a point, as the standard draws it) is a chamfer, not a wall
        yield check("the ridge between two sockets (2 x the card's socket_top) is at least 1.2mm",
                    2 * self.spec.socket_top >= 1.2 * mm)


class Plate5x3(Baseplate):
    units_x = 5
    units_y = 3


class Plate4x3(Baseplate):
    units_x = 4
    units_y = 3


class Plate3x3(Baseplate):
    units_x = 3
    units_y = 3


class Padding(Part):
    """A flat strip, as thick as a baseplate, that takes up the drawer's slack beside one."""
    length: Length = 210 * mm  # along x, the baseplate's width
    width: Length = 19 * mm  # along y, set to the slack by the assembly

    def build(self):
        self.thick = FLOOR + gridfinity.baseplate(1, 1).socket_depth  # level with the baseplate's top
        self.body = Box(self.length, self.width, self.thick)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)
        self.port("seat", self.body.start, load="up")
        self.allow("load-across-layers", on=self.seat,
                   reason="the floor's reaction to the strip's own weight: a compression column, not a pull")
        self.port("edge_front", self.body.front)
        self.port("edge_back", self.body.back)

    def checks(self):
        yield min_wall()
        yield check("the strip fits the 220mm bed (given), each way", self.length <= BED and self.width <= BED)


class GripLiner(Part):
    """The adhesive-backed silicone sheet under all the pieces: bought in, not printed."""
    process = "none"
    material = "silicone"
    width: Length = 378 * mm
    depth: Length = 289.4 * mm

    def build(self):
        self.sheet = Box(self.width, self.depth, LINER)
        self.port("top", self.sheet.top, load="down")  # the pieces stand on it
        self.port("bottom", self.sheet.bottom, load="up")  # it stands on the drawer's floor


class Drawer(Part):
    """The desk drawer, context only (not made): its inside is 380 x 290 x 60mm; steel is assumed."""
    process = "none"
    material = "steel"
    wall: Length = 12 * mm

    def build(self):
        self.body = Box(DRAWER_X + 2 * self.wall, DRAWER_Y + 2 * self.wall, DRAWER_Z + self.wall)
        self.inside = Extrude(Sketch.rect(DRAWER_X, DRAWER_Y).on(self.body.end), DRAWER_Z, cut=True)
        self.port("floor", self.inside.end, load="down")  # the pieces stand on it, through the liner
        self.port("wall_left", self.inside.side["-u"])
        self.port("wall_right", self.inside.side["+u"])
        self.port("wall_front", self.inside.side["-v"])
        self.port("wall_back", self.inside.side["+v"])


PLATES = {5: Plate5x3, 4: Plate4x3, 3: Plate3x3}  # a column's units -> its baseplate piece (3 rows high)


class DrawerBaseplates(Assembly):
    COLUMNS = (5, 4)  # the units in each column: 9 across, 378 of the 380mm
    ROWS = 2  # rows of 3 units: 6 deep, 252 of the 290mm

    def build(self):
        grid_x = sum(self.COLUMNS) * GRID
        grid_y = self.ROWS * 3 * GRID
        pad = (DRAWER_Y - 2 * SIDE_GAP - grid_y) / 2  # one strip each side of the grid
        self.drawer = Drawer()
        self.liner = GripLiner(width=grid_x, depth=grid_y + 2 * pad)
        joint(self.drawer.floor, self.liner.bottom)
        x = -grid_x / 2
        for c, nx in enumerate(self.COLUMNS):
            cx = x + nx * GRID / 2
            for r in range(self.ROWS):
                cy = -grid_y / 2 + (r * 3 + 1.5) * GRID
                plate = self.add(f"plate_{c}_{r}", PLATES[nx]())
                joint(self.liner.top, plate.seat, offset=(cx, cy, 0 * mm))
            for name, cy in (("front", -grid_y / 2 - pad / 2), ("back", grid_y / 2 + pad / 2)):
                strip = self.add(f"strip_{name}_{c}", Padding(length=nx * GRID, width=pad))
                joint(self.liner.top, strip.seat, offset=(cx, cy, 0 * mm))
            x += nx * GRID

    def checks(self):
        last = len(self.COLUMNS) - 1
        # the walls: 1mm each side in x (2mm of slack, split), 0.3mm in y (the strips) on every piece
        for r in range(self.ROWS):
            yield gap(getattr(self, f"plate_0_{r}").edge_left, self.drawer.wall_left, at_least=0.9 * mm,
                      at_most=1.1 * mm, name=f"plate_0_{r} leaves 1mm to the left wall (the 2mm of slack in x, split)")
            yield gap(getattr(self, f"plate_{last}_{r}").edge_right, self.drawer.wall_right, at_least=0.9 * mm,
                      at_most=1.1 * mm, name=f"plate_{last}_{r} leaves 1mm to the right wall")
        for c in range(len(self.COLUMNS)):
            yield gap(getattr(self, f"strip_front_{c}").edge_front, self.drawer.wall_front, at_least=0.25 * mm,
                      at_most=0.35 * mm, name=f"strip_front_{c} stops 0.3mm (assumed) from the front wall: no sliding in y")
            yield gap(getattr(self, f"strip_back_{c}").edge_back, self.drawer.wall_back, at_least=0.25 * mm,
                      at_most=0.35 * mm, name=f"strip_back_{c} stops 0.3mm (assumed) from the back wall")
        # the seams: every neighbour touches the next, so the grid is unbroken
        for c in range(len(self.COLUMNS)):
            for r in range(self.ROWS):
                here = getattr(self, f"plate_{c}_{r}")
                if c < last:
                    yield gap(here.edge_right, getattr(self, f"plate_{c + 1}_{r}").edge_left, at_most=0.05 * mm,
                              name=f"plate_{c}_{r} meets plate_{c + 1}_{r}: no gap in the grid's x pitch")
                if r < self.ROWS - 1:
                    yield gap(here.edge_back, getattr(self, f"plate_{c}_{r + 1}").edge_front, at_most=0.05 * mm,
                              name=f"plate_{c}_{r} meets plate_{c}_{r + 1}: no gap in the grid's y pitch")
            yield gap(getattr(self, f"strip_front_{c}").edge_back, getattr(self, f"plate_{c}_0").edge_front,
                      at_most=0.05 * mm, name=f"the front strip {c} butts its baseplate")
            yield gap(getattr(self, f"plate_{c}_{self.ROWS - 1}").edge_back,
                      getattr(self, f"strip_back_{c}").edge_front, at_most=0.05 * mm,
                      name=f"the back strip {c} butts its baseplate")
        yield no_interference(self.drawer, self.liner)
        for plate in (self.plate_0_0, self.plate_0_1, getattr(self, f"plate_{last}_0"),
                      getattr(self, f"plate_{last}_1")):
            yield no_interference(self.drawer, plate)
        top = LINER + FLOOR + BIN.total  # a bin's feet stand on the socket floor; its lip is its top
        yield check("a 7u bin with its stacking lip stands under the drawer's 60mm depth (given)",
                    top <= DRAWER_Z)


__main_part__ = DrawerBaseplates
