"""A printed enclosure for a 70 x 50mm data-logger board, powered by USB-C: walls 2.4mm.

Change request (given): "make the walls 2.4mm and keep the board fit; the board, its standoffs and the room inside
mustn't change, and the USB-C cable still has to plug in with the lid on" (the first print was flimsy). The walls
went from 2mm to 2.4mm (six lines of 0.4mm); the case's outside grows by 0.8mm each way and the floor, rim and
lid plate follow; the cavity (73.5 x 66 x 22mm), the board's place in it, its standoffs and its bosses are as
before, and the build measures each of them (checks below).

Intake:
- purpose: keep a data-logger board safe on a desk, with its USB-C cable plugged in through the case (given);
- what it carries: the board in logger_board.py, 70 x 50 x 1.6mm, components up to 10mm tall (given: the board;
  assumed: the height);
- plain or fancy: plain (assumed);
- constraints: printed in PETG on a 0.4mm nozzle (given); walls 2.4mm, the floor too (given); a lid with a locating
  lip (given), held by four M2.5 screws into heat-set inserts (assumed: the lid comes off to reach the board); the
  board held by its four M2.5 holes on a 63 x 43mm rectangle (given), on standoffs with M2.5 heat-set inserts
  (assumed); the lid plate 2.5mm, its lip, vents, bosses and the screws as the project had them (given: kept);
- strength (given: "flimsy"): the walls carry it, as the fdm skill says (perimeters before infill): 2.4mm is six
  perimeters of 0.4mm. Print it with 4 to 6 perimeters; aicad does not model perimeters or infill.

Options considered:
- the lid held by its lip alone, by snaps, or by screws into inserts: a lip alone holds by friction only, and PETG
  snaps wear with each opening, so four M2.5 screws into inserts in corner bosses (unchanged);
- the stiffer walls by ribs (the fdm skill's rule) or by a thicker wall: the user decided the wall, 2.4mm (given),
  so ribs are not added. The cost (`aicad compare parts/board_enclosure.py --option "wall2 parts/board_enclosure.py
  -o wall=2mm"`): the outside grows from 77.5 x 70 x 26.5mm to 78.3 x 70.8 x 26.9mm, the assembly's mass from
  97.6g to 104.3g (the 2mm run fails the 2.4mm checks, as it should);
- the socket's mouth with the wall now 2.4mm: the socket stands 1.3mm out past the board's edge and the board
  stays 0.5mm from the wall (given: the board fit), so the mouth is 0.8mm into the wall, 1.6mm from the outside,
  past the 1.2mm a web allows (`min_wall`): the old way (thin the wall from inside to a 1.2mm web, the mouth
  against it) leaves the plug's tip entering only 5.05mm of its 6.65mm and fails its check
  (`options/web_wall.py`, `aicad compare parts/board_enclosure.py --option "web options/web_wall.py"`: 16 of 17
  checks and an `opening-too-small` warning, against 17 of 17 and none, at 104.5g against 104.3g); moving the
  board 0.4mm towards the wall would break the 0.5mm clearance and the board's place (given: unchanged). So the
  outside is counterbored with the plug's overmold down to the mouth (`Plug(..., counterbore=USB_C.tip_length)`):
  the overmold seats on the case 1.6mm in, flush with the socket's mouth, and the cable plugs in with the lid on.
  The pocket round the socket from inside is as before (0.8mm deep, the socket's reach past the board's edge).

The housing convention, each part sized from the board:
- the board is its own part in fr4 on four 6mm standoffs on its hole pattern, with M2.5 heat-set inserts 1mm
  deeper than the insert, blind over a floor a wall thick; its weight is stated on its underside, `load="up"`;
- the cavity is sized from the board: 0.5mm at the socket edge (its connector's reach), 3mm at the other short
  edge, and 8mm along each long edge, where the lid's corner bosses stand (a socket at a short edge leaves no room
  for bosses past that end); it does not depend on the wall, so the wall changes only the outside;
- the socket's mouth is 1.6mm from the outside (`aicad measure parts/board_enclosure.py
  "distance(board_enclosure.pcb.usb, board_enclosure.case.body.left)"`); the plug's counterbore reaches it, and a
  `check()` states the counterbore's depth against the tip's length; a `Plug` on the board's `usb` port cuts the
  opening with a 45deg roof;
- the lid: a 2.5mm plate with a ring lip 0.3mm clear of the walls (a `gap()` measures it), notched round four 7mm
  bosses (about 2mm of wall round an M2.5 insert, typical 7 to 7.5mm), held by four M2.5 pan-head screws through
  clearance holes (their heads proud); its seat is a closure, no `load=`;
- vents: nine 2mm slots on 2mm webs (typical) through the lid over the board;
- walls 2.4mm, uniform, the floor too (`Shell`).
- printing: the case open side up, floor on the bed; the lid outside face down, its lip up, so the slots run
  straight through it; a 0.4mm chamfer on each bed face's edges against the first layer's flare. The opening in the
  upright wall has a pointed top, as has the recess round the socket.

Bill of materials: 8 M2.5 heat-set inserts (4mm long); 4 M2.5 x 5mm screws (board), 4 M2.5 x 8mm pan-head screws
(lid).

    aicad build parts/board_enclosure.py"""
from aicad import (M2_5, M2_5_HEATSET, USB_C, Assembly, Bolt, Box, Chamfer, Cut, Cylinder, Datum, Extrude, Holes,
                   Insert, Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint,
                   min_wall, mm, no_interference)
from aicad.kits.electronics import Plug
from parts.logger_board import LoggerBoard, rectangle


WALL = 2.4 * mm  # the wall the user asked for (it was 2mm)
ROOM = (73.5 * mm, 66 * mm, 22 * mm)  # the cavity as the 2mm-wall design had it: length, width, floor to rim
TOL = 0.01 * mm  # a measured size matches the one asked for within this


def pointed(width, height):
    """A width x height outline about the origin, its top a 45deg point: it prints in an upright wall."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def boss_points(inner_l, inner_w, boss_d):
    """The lid's four screws, a boss in each inner corner running 1.5mm into both walls."""
    inset = boss_d / 2 - 1.5 * mm
    return rectangle(inner_l - 2 * inset, inner_w - 2 * inset)


class Case(Part):
    """The tub, printed floor down: the cavity is the size that matters, the walls are round it."""

    inner_l: Length = 73.5 * mm  # the cavity along x
    inner_w: Length = 66 * mm  # and along y
    height: Length = 24 * mm  # the bed to the rim
    wall: Length = WALL
    pocket: Length = 0.8 * mm  # the wall pocketed from inside for the socket standing out past the board's edge
    chamfer: Length = 0.4 * mm
    standoff: Length = 6 * mm
    standoff_d: Length = 7 * mm
    boss_d: Length = 7 * mm
    hole_dx: Length = 63 * mm
    hole_dy: Length = 43 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    socket_at: Length = 11.23 * mm  # the socket's middle above the bed
    insert: Insert = M2_5_HEATSET

    def build(self):
        self.body = Box(self.inner_l + 2 * self.wall, self.inner_w + 2 * self.wall, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            rectangle(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            boss_points(self.inner_l, self.inner_w, self.boss_d))
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # the -x wall pocketed from inside round the socket, to its mouth (the plug's counterbore comes from outside
        # down to it); inside it n is +x, u +y, v +z
        inner_left = self.cavity.inner(self.body.left)
        at = (0 * mm, self.socket_at - (self.wall + self.height) / 2)
        self.recess = Extrude(pointed(12 * mm, 6 * mm).on(inner_left, offset=at), self.pocket, cut=True)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.body.bottom)
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("inside_left", inner_left)  # the wall the board's socket edge keeps 0.5mm from
        self.port("inside_front", self.cavity.inner(self.body.front))  # the wall the lid's lip clears
        self.port("inside_right", self.cavity.inner(self.body.right))  # the cavity's far wall: its length is measured
        self.port("inside_back", self.cavity.inner(self.body.back))  # and its width, to the front wall
        self.port("outside_front", self.body.front)  # the outer faces the wall, the floor and the rim are measured from
        self.port("bed", self.body.bottom)  # (the floor's inner face has standoffs on it: a port there is obstructed)

    def checks(self):
        yield min_wall()
        yield check("the board's insert holes stay blind over a wall-thick floor",
                    self.standoff - (self.insert.depth + 1 * mm) >= 0 * mm)
        yield check("about 2mm of wall round each insert (1.7mm or more, typical)",
                    min(self.standoff_d, self.boss_d) - self.insert.hole_d >= 2 * 1.7 * mm)


class Lid(Part):
    """The plate covers the walls; the lip drops into the cavity. Printed plate down, lip up."""

    inner_l: Length = 73.5 * mm
    inner_w: Length = 66 * mm
    wall: Length = WALL
    thickness: Length = 2.5 * mm
    chamfer: Length = 0.4 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 7 * mm
    vent_l: Length = 30 * mm
    bolt: Bolt = M2_5

    def build(self):
        lip_l, lip_w = self.inner_l - 2 * self.gap, self.inner_w - 2 * self.gap
        at = boss_points(self.inner_l, self.inner_w, self.boss_d)
        self.plate = Box(self.inner_l + 2 * self.wall, self.inner_w + 2 * self.wall, self.thickness)
        self.lip = Box(lip_l, lip_w, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(lip_l - 2 * self.lip_wall, lip_w - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        # nine 2mm slots on a 4mm pitch through the plate, across the middle, inside the lip
        self.vents = Extrude(Sketch.rect(2 * mm, self.vent_l).on(self.plate.bottom).at_each(grid(9, 1, 4 * mm, 0 * mm)),
                             self.thickness, cut=True)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.plate.bottom)
        self.seat_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.seat_plane)  # a closure: it needs no load=
        self.port("lip_front", self.lip.front)  # turned over about y by the joint: it stays at the front


class BoardEnclosure(Assembly):
    """The cavity comes from the board, the walls go round the cavity."""

    wall: Length = WALL
    usb_gap: Length = 0.5 * mm  # the board's socket edge to the inner wall
    end_gap: Length = 3 * mm  # its other short edge to the inner wall
    side_gap: Length = 8 * mm  # each long edge to the inner wall: the bosses stand there
    standoff: Length = 6 * mm
    headroom: Length = 14.4 * mm  # the board's top to the rim
    boss_d: Length = 7 * mm
    bolt: Bolt = M2_5
    insert: Insert = M2_5_HEATSET

    def build(self):
        self.pcb = LoggerBoard(bolt=self.bolt)
        inner_l = self.pcb.width + self.usb_gap + self.end_gap
        inner_w = self.pcb.depth + 2 * self.side_gap
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(inner_l=inner_l, inner_w=inner_w, height=board_top + self.headroom, wall=self.wall,
                         pocket=self.pcb.overhang - self.usb_gap,  # the socket's reach into the wall
                         standoff=self.standoff, boss_d=self.boss_d, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.usb_gap + self.pcb.width / 2 - inner_l / 2,  # by its socket edge
                         socket_at=board_top + 3.26 * mm / 2, insert=self.insert)
        self.lid = Lid(inner_l=inner_l, inner_w=inner_w, wall=self.wall, boss_d=self.boss_d, bolt=self.bolt)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 63 x 43mm fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)  # a full 45deg point
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.lid, self.plug)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the wall (typical): the lid drops in")
        yield gap(self.pcb.socket_edge, self.case.inside_left, at_least=0.5 * mm,
                  name="the board's socket edge 0.5mm or more from the inner wall (typical)")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.end_gap, self.side_gap) >= 0.5 * mm)
        yield check("the bosses clear the board's long edges by 0.5mm or more",
                    self.side_gap - (self.boss_d - 1.5 * mm) >= 0.5 * mm)
        # the wall is 2.4mm, and everything inside it is as the 2mm-wall design had it
        yield gap(self.case.inside_front, self.case.outside_front, at_least=WALL - TOL, at_most=WALL + TOL,
                  name="the walls 2.4mm (given)")
        yield gap(self.case.inside_left, self.case.inside_right, at_least=ROOM[0] - TOL, at_most=ROOM[0] + TOL,
                  name="the room inside 73.5mm long, as before (given)")
        yield gap(self.case.inside_front, self.case.inside_back, at_least=ROOM[1] - TOL, at_most=ROOM[1] + TOL,
                  name="the room inside 66mm wide, as before (given)")
        yield gap(self.case.bed, self.case.rim, at_least=WALL + ROOM[2] - TOL, at_most=WALL + ROOM[2] + TOL,
                  name="the room inside 22mm deep: the bed to the rim is the floor, 2.4mm, and 22mm (as before)")
        yield gap(self.case.bed, self.pcb.underside, at_least=WALL + self.standoff - TOL,
                  at_most=WALL + self.standoff + TOL,
                  name="the board 6mm above the floor, on its standoffs: the bed to its underside is 2.4 + 6mm")
        # the socket's mouth is 1.6mm behind the outside (wall less the pocket): too deep for a web (1.2mm), so the
        # plug counterbores the outside down to it with its overmold, and the cable plugs in
        mouth = self.wall - self.case.pocket
        yield check("the plug's counterbore (the tip's length, USB_C.tip_length) reaches the socket's mouth, the wall "
                    "less the pocket behind the outside (1.6mm; measure distance(pcb.usb, case.body.left))",
                    min(self.plug.counterbore, USB_C.tip_length) >= mouth)


__main_part__ = BoardEnclosure
