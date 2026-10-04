"""A printed box for a 65 x 45mm controller board, powered through a USB-C socket on one short edge.

Intake:
- purpose: house a small controller board on a shelf or a bench, with its power cable plugged in through the
  case (given);
- what it carries: the board in board.py, 65 x 45 x 1.6mm, components up to 12mm tall on top (given: the board;
  assumed: the height);
- plain or fancy: plain (assumed);
- constraints: printed in PETG on a 0.4mm nozzle (given); the board held on four M3 standoffs with heat-set
  inserts, and a lid held by four M3 screws into heat-set inserts in bosses, so both come off and go back many
  times (given); the USB-C cable plugs in with the lid on (given); the board's M3 holes on a 58 x 38mm
  rectangle (given); the board's USB-C socket flush with its short edge (given).

Options considered:
- the board on heat-set inserts or on self-tapping holes: inserts, since the board and the lid come off again and
  again (the housing-electronics rule; the user asked for inserts);
- the lid held by screws into inserts in corner bosses, or by snaps: screws, the durable box the user asked for;
- the socket's opening: a wall thinned to a web in front of the socket, or a counterbore: the socket is flush
  with the board's edge, 2.5mm behind the outside, so the plug's overmold counterbores the outside down to the
  mouth (`Plug(..., counterbore=USB_C.tip_length)`) and no thin web is left.

The housing convention, each part sized from the board:
- the board is its own part in fr4 on four standoffs on its hole pattern, with M3 heat-set inserts 1mm deeper
  than the insert, blind over a floor at least a wall thick; its weight is stated on its underside, `load="up"`;
- it is placed by its socket edge, 0.5mm from that inner wall; its other short edge is 2mm from the wall, and its
  long edges 10.5mm, which is the room the lid's corner bosses take beside the board (they cannot go past the
  socket end);
- a `Plug` on the board's `usb` port cuts the opening, counterbored down to the socket's mouth, with a 45deg
  roof that prints without support; the lid and its lip stay clear of the roof's apex (`no_interference`);
- pointed vent slots, 2mm wide on 2mm webs (typical), in the front wall above the board;
- a lid with a locating lip 0.3mm clear of the walls (a `gap()` measures it), notched round four 9mm corner
  bosses (about 2mm of wall round an M3 insert, typical 8 to 9mm), held by four M3 screws through clearance
  holes into the bosses' inserts; one list of screw positions makes both. The lid's seat is a closure: no
  `load=`. The screw heads stand proud of the 2.5mm lid (an M3 pan head, 2.4mm tall, cannot be recessed in it);
- walls 2mm, uniform; the floor too (`Shell`).
- printing: the base open side up, its floor on the bed; the lid outside face down, its lip up; each has a
  0.4mm chamfer on its bed face's edges against the first layer's flare. Every opening in an upright wall has a
  pointed top; the standoffs, bosses and holes are vertical.

Bill of materials: 8 M3 heat-set inserts (5.7mm long); 4 M3 x 6mm screws (board), 4 M3 x 8mm pan-head screws
(lid).

    aicad build parts/controller_box.py"""
from aicad import (M3, M3_HEATSET, USB_C, Assembly, Bolt, Box, Chamfer, Cut, Cylinder, Datum, Extrude, Holes,
                   Insert, Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint,
                   min_wall, mm, no_interference)
from aicad.kits.electronics import Plug
from parts.board import ControllerBoard, corners


def pointed(width, height):
    """A width x height slot about the origin with a 45deg pointed top: it prints in an upright wall."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def screw_points(width, depth, inset):
    """The lid's four screws, one in each corner, `inset` from both outer faces: the bosses and the lid's holes."""
    return corners(width - 2 * inset, depth - 2 * inset)


class Base(Part):
    """The open box, printed floor down: standoffs on the board's pattern, a boss in each corner for the lid."""

    width: Length = 71.5 * mm
    depth: Length = 70 * mm
    height: Length = 30 * mm
    wall: Length = 2 * mm
    chamfer: Length = 0.4 * mm  # the bed face's edges
    standoff: Length = 10 * mm  # the board's underside above the floor
    standoff_d: Length = 8 * mm  # about 2mm of wall round the insert
    boss_d: Length = 9 * mm  # about 2mm of wall round an M3 insert (8 to 9mm, typical)
    boss_inset: Length = 5 * mm  # a boss's centre from both outer faces: it runs 1.5mm into both walls
    hole_dx: Length = 58 * mm
    hole_dy: Length = 38 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    vent_at: Length = 22 * mm  # the vent slots' middle above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            screw_points(self.width, self.depth, self.boss_inset))
        d, length = insert_hole(self.insert)
        self.board_holes = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper: displaced plastic
        self.lid_holes = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in the front wall from outside (n -y, u +x, v +z), above the board, overshooting into the cavity
        self.vents = Extrude(pointed(2 * mm, 6 * mm).on(self.body.front, offset=(0 * mm, self.vent_at - self.height / 2))
                             .at_each(grid(9, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.body.bottom)
        self.port("board", self.board_holes, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner wall the lid's lip clears

    def checks(self):
        yield min_wall()
        floor_left = self.wall + self.standoff - (self.insert.depth + 1 * mm)
        yield check("the board's insert holes stay blind over a wall-thick floor", floor_left >= self.wall)
        yield check("about 2mm of wall round each insert (1.8mm or more, typical)",
                    min(self.standoff_d, self.boss_d) - self.insert.hole_d >= 2 * 1.8 * mm)


class Lid(Part):
    """A plate with a ring lip inside the walls, notched round the bosses; printed plate down, lip up."""

    width: Length = 71.5 * mm
    depth: Length = 70 * mm
    thickness: Length = 2.5 * mm
    wall: Length = 2 * mm
    chamfer: Length = 0.4 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 9 * mm
    boss_inset: Length = 5 * mm
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        at = screw_points(self.width, self.depth, self.boss_inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)  # the lip clears the bosses
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.plate.bottom)
        self.seat_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.seat_plane)  # a closure: it needs no load=
        # the lip's face that lands against the base's front wall: the joint turns the lid over about y, so its y
        # faces keep their sides
        self.port("lip_front", self.lip.front)


class ControllerBox(Assembly):
    """Everything is sized from the board and the fastener: change either and the box follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket edge to the inner wall
    end_gap: Length = 2 * mm  # its other short edge to the inner wall
    side_room: Length = 10.5 * mm  # each long edge to the inner wall: the corner bosses stand there
    standoff: Length = 10 * mm  # room for wiring under the board
    headroom: Length = 16.4 * mm  # the board's top to the rim: the components, the lid's lip over them
    boss_d: Length = 9 * mm
    standoff_d: Length = 8 * mm
    bolt: Bolt = M3  # every screw in the box
    insert: Insert = M3_HEATSET

    def boss_inset(self):
        return self.wall + self.boss_d / 2 - 1.5 * mm  # the bosses 1.5mm into both walls: no crevice

    def build(self):
        self.pcb = ControllerBoard(bolt=self.bolt)
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_room + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        inset = self.boss_inset()
        self.base = Base(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, standoff_d=self.standoff_d, boss_d=self.boss_d,
                         boss_inset=inset, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # by its socket edge
                         insert=self.insert)
        self.lid = Lid(width=width, depth=depth, wall=self.wall, boss_d=self.boss_d, boss_inset=inset,
                       bolt=self.bolt)
        joint(self.base.board, self.pcb.mount, turn=0 * deg)  # the rectangle fits at 0 or 180deg: the socket at -x
        joint(self.base.rim, self.lid.seat)
        clear = 0.3 * mm
        # the socket is flush with the board's edge, 2.5mm behind the outside: the overmold counterbores the wall
        # down to the mouth, with a full 45deg roof
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.base, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.base)
        yield no_interference(self.lid, self.base)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield no_interference(self.lid, self.plug)  # and the counterbore's pointed roof
        yield gap(self.lid.lip_front, self.base.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.end_gap, self.side_room) >= 0.5 * mm)
        boss_edge = self.base.depth / 2 - self.boss_inset() - self.boss_d / 2  # a boss's inner edge from the centre line
        yield check("the corner bosses clear the board's long edges by 0.5mm or more",
                    boss_edge - self.pcb.depth / 2 >= 0.5 * mm)
        yield check("the counterbore reaches the socket's mouth: as deep as the mouth is behind the outside",
                    self.plug.counterbore >= self.usb_gap + self.wall)


__main_part__ = ControllerBox
