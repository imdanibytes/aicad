"""A printed case for a 60 x 35mm circuit board, with a USB-C socket on a short edge and a screwed lid.

Intake:
- purpose: house a small circuit board; plug a USB-C cable in with the case closed (given);
- what it carries: the board, 60 x 35mm, 1.6mm thick, four M2.5 holes on a 52 x 27mm rectangle (given);
- components: up to 10mm tall on top of the board, nothing underneath (given);
- the USB-C socket: on one short edge, its front flush with the board's edge (given);
- vents: it gets warm, so some vents (given);
- lid: screwed down, taken off and put back many times, with a screwdriver (given);
- process and material: FDM, PETG, a 0.4mm nozzle (given);
- plain or fancy: plain (given);
- M2.5 screws and M2.5 heat-set inserts (4mm long, 3.5mm melt-in hole): not in the catalog, typical values (assumed);
- the board's holes are 2.7mm, ISO 273 normal for M2.5 (assumed); the lid takes inserts because it comes off
  many times; the board, put in rarely, takes self-tapping holes (assumed);
- walls 2mm, M2.5 bosses 7.5mm round (assumed, typical).

Options considered:
1. Lid screwed into heat-set inserts in four corner bosses, board on self-tapping standoffs (chosen): the screws
   are the thing used many times, so they get inserts; the board is fitted once.
2. Lid held by snap beams: no screws, but the user asked for a screwdriver and for many cycles.
3. Lid screwed straight into the board's standoffs, clamping the board: no extra bosses (smaller case), but
   the board is then loose whenever the lid is off, and the screw goes through its holes.
4. The USB opening by a thinned web (the socket overhanging the edge): the socket is flush with the board's edge
   (given), so the overmold must counterbore the outside down to the mouth instead.

The case is a tub printed open side up; the lid prints outside face down. The socket is at the case's -x end;
the board sits 0.5mm from that wall. The lid bosses sit beside the board's long edges, so the USB end can sit
0.5mm from the wall. The socket's mouth is 2.5mm behind the outside (0.5mm gap + 2mm wall): `Plug(counterbore=
USB_C.tip_length)` counterbores the outside down to the mouth. Vents: pointed 2mm slots on 4mm pitch in both
long walls above the board.

aicad does not model heat, so the vents' size is the typical rule only."""
from aicad import (USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
                   Sketch, check, deg, fit, gap, grid, insert_hole, joint, min_wall, mm, no_interference)
from aicad.kits.electronics import Plug

# M2.5 is not in the catalog: ISO 4762 socket-head dimensions, and a typical M2.5 heat-set insert.
M2_5 = Bolt("M2.5", d=2.5 * mm, head_d=4.5 * mm, head_h=2.5 * mm, nut_af=5 * mm, nut_h=2 * mm)
M2_5_HEATSET = Insert("M2.5_HEATSET", bolt=M2_5, hole_d=3.5 * mm, depth=4 * mm)


def corners(dx, dy, x=0 * mm, y=0 * mm):
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Board(Part):
    """The circuit board, bought in: its outline, its own holes, a USB-C socket flush with its -x edge, and the
    components' envelope."""

    process = "none"
    material = "fr4"
    width: Length = 60 * mm
    depth: Length = 35 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    hole_d: Length = 2.7 * mm  # the board's own holes: ISO 273 normal for M2.5, no printing allowance
    parts_h: Length = 10 * mm  # the tallest component
    bolt: Bolt = M2_5

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top: u +x, v +y. The socket at the middle of the -x edge, its front flush with the edge.
        self.socket = Box(7.4 * mm, 8.94 * mm, 3.26 * mm).on(
            self.board.top, offset=(-self.width / 2 + 3.7 * mm, 0 * mm))
        self.components = Box(self.width - 14 * mm, self.depth - 6 * mm, self.parts_h).on(
            self.board.top, offset=(3 * mm, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.mouth = Datum.frame(at=(-self.width / 2, 0 * mm, self.thickness + 1.63 * mm), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)


class Case(Part):
    """A tub, open side up: standoffs on the board's pattern with self-tapping holes, corner bosses up to the rim
    with heat-set inserts for the lid, pointed vents in both long walls."""

    width: Length = 65 * mm
    depth: Length = 52 * mm
    height: Length = 20.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 4 * mm
    standoff_d: Length = 7 * mm  # wall round a self-tap hole at least the hole's diameter
    boss_d: Length = 7.5 * mm  # 2mm of wall round the insert's 3.5mm hole
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm  # the board's centre
    insert: Insert = M2_5_HEATSET
    vent_z: Length = 12.6 * mm  # vent slots' centre above the bed: above the board's top (7.6mm)

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return corners(self.width - 2 * inset, self.depth - 2 * inset)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        d, length = insert_hole(self.insert)
        self.board_holes = Holes(M2_5.d - 0.25 * mm, self.standoff).through(self.standoffs.top)  # self-tapping, blind
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in both long walls from outside (front n -y, back n +y; u across, v up): pointed 2mm slots, 4mm pitch,
        # overshooting into the cavity
        at = grid(6, 1, 4 * mm, 0 * mm)
        off = (self.board_x, self.vent_z - self.height / 2)
        self.vents_front = Extrude(pointed(2 * mm, 5 * mm).on(self.body.front, offset=off).at_each(at),
                                   self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(pointed(2 * mm, 5 * mm).on(self.body.back, offset=off).at_each(at),
                                  self.wall + 1 * mm, cut=True)
        self.port("board", self.board_holes, hardware=M2_5)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to

    def checks(self):
        yield min_wall()
        yield check("the board's self-tap holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - self.standoff >= self.wall)
        yield check("the standoff's wall round the self-tap hole is at least the hole's diameter",
                    (self.standoff_d - (M2_5.d - 0.25 * mm)) / 2 >= M2_5.d - 0.25 * mm)
        yield check("a boss round an insert keeps about 2mm of wall",
                    (self.boss_d - insert_hole(self.insert)[0]) / 2 >= 1.9 * mm)
        yield check("the insert holes stay blind over a wall-thick floor",
                    (self.height - self.wall) + self.wall - (insert_hole(self.insert)[1] + 1 * mm)
                    >= self.wall)
        yield check("the vents sit above the board's top (7.6mm) and below the rim",
                    self.wall + self.standoff + 1.6 * mm < self.vent_z - 2.5 * mm
                    and self.vent_z + 2.5 * mm + 2 * mm < self.height)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 65 * mm
    depth: Length = 52 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 7.5 * mm
    bolt: Bolt = M2_5

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)  # the lip clears the bosses
        self.screws = Holes(fit(self.bolt.d, "clearance"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    far_gap: Length = 0.5 * mm  # its other end to the inner wall
    side_gap: Length = 6.5 * mm  # its long sides to the inner walls: room for the lid bosses
    standoff: Length = 4 * mm
    headroom: Length = 13 * mm  # above the board: the components (10mm), the lid's lip, and the plug's pointed roof

    def build(self):
        self.pcb = Board()
        width = self.pcb.width + self.usb_gap + self.far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * self.side_gap + 2 * self.wall
        height = self.wall + self.standoff + self.pcb.thickness + self.headroom
        self.case = Case(width=width, depth=depth, height=height, wall=self.wall, standoff=self.standoff,
                         hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=(self.usb_gap - self.far_gap) / 2)
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)
        self.usb_lid = Cut(self.lid, by=self.plug)  # the plug's roof just grazes the lid's lip

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.far_gap, self.side_gap) >= 0.5 * mm)
        yield check("the corner bosses clear the board's long edges", self.side_gap >= self.case.boss_d - 1.5 * mm)
        yield check("the socket is flush with the board's edge: the mouth is behind the outside by the gap and "
                    "the wall, so the plug counterbores the outside down to it (USB_C.max_recess is 1mm)",
                    self.usb_gap + self.wall > USB_C.max_recess)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.usb_gap + self.wall + 0.01 * mm,
                  at_least=self.usb_gap + self.wall - 0.01 * mm,
                  name="the socket's mouth is the gap plus the wall behind the outside (counterbored)")


__main_part__ = Enclosure
