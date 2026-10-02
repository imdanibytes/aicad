"""A printed case for a 60 x 35mm circuit board, with a USB-C socket that is
reached with the case closed, vents, and a lid that is screwed down and comes
off with a screwdriver. Parts: Case, Lid (both printed) and the bought-in Pcb.

Intake (given = from the user's words or answers; assumed = the conventional
answer, since the user did not say):
- purpose: house a small circuit board; plug a USB cable in with the case
  closed; take the lid off with a screwdriver when needed (given);
- what it carries: the board, 60 x 35mm, 1.6mm thick, four M2.5 holes on a
  52 x 27mm rectangle (given); components up to 10mm tall on top, nothing
  underneath (given); the board's footprint of tall components is assumed;
- the USB-C socket: on a short edge, its front flush with the board's edge,
  its middle on the edge's middle (given: edge and flush; assumed: centred);
- heat: it gets a little warm, so vents (given);
- the lid: screwed down, off and on many times (given), so M2.5 heat-set
  inserts rather than self-tapping holes (assumed from "many times");
- process and material: FDM, PETG, 0.4mm nozzle (given); the printer's bed,
  minimum wall 1.2mm and clearance allowance 0.3mm are the project's
  defaults (assumed);
- looks: plain (given): a plain rectangular box, no fillets or logos
  (assumed); the sizes of the case follow from the board (assumed);
- no mounting to a wall or desk, no cable strain relief, no buttons or LEDs
  (assumed: none were mentioned).

Bill of materials (bought in, not modelled): 8 brass heat-set inserts for
M2.5 (4 in the standoffs, 4 in the lid bosses), 4 M2.5 x 6mm screws holding
the board, 4 M2.5 x 8mm screws holding the lid.

Options considered:
1. Lid held by a lip alone, or by PETG snaps: no screwdriver needed, but a
   lip holds by friction only, and the user asked for a screwed lid.
2. Lid screwed into self-tapping holes in the bosses: cheapest, but it
   strips after a few cycles; the user wants many.
3. Lid screwed into heat-set inserts in corner bosses, with a locating lip
   (chosen: the durable convention, and the board goes on inserts too).
4. The socket thinned to a web behind the wall: for a socket that stands out
   past the board's edge. Here it is flush with the edge, so its mouth sits
   2.5mm in (a 0.5mm gap and the 2mm wall), too deep for a plug to seat.
   Chosen instead: a counterbore in the outside, the overmold's outline,
   down to the mouth (`Plug(counterbore=USB_C.tip_length)`), so the overmold
   seats on the socket.

Where this departs from the housing-electronics convention, and why: the
corner bosses need the board 6.5mm from the long walls, so the case is wider
across than the board alone needs (52mm for a 35mm board); that gives the
bosses (7.5mm for M2.5) room beside the board's corners at the USB end,
where the board is only 0.5mm from the wall.

    uv run aicad build parts/enclosure.py --root docs/superpowers/practice/m2d/round-3/enclosure-1"""
from math import hypot

from aicad import (
    M2_5, M2_5_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
    Sketch, check, clearance, deg, gap, grid, insert_hole, joint, min_wall, mm, no_interference,
)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top,
    which prints without support in an upright wall (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Case(Part):
    """An open box printed floor down: standoffs on the board's pattern, bosses in the corners for the lid."""

    width: Length = 67.5 * mm
    depth: Length = 52 * mm
    height: Length = 23.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 5 * mm  # the board's height above the floor
    boss_d: Length = 7.5 * mm  # about 2mm of wall round an M2.5 insert's 3.5mm hole
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    vent_at: Length = 16 * mm  # the vent slots' middle above the bed
    slot_w: Length = 2 * mm
    vent_pitch: Length = 4 * mm  # slot centre to slot centre: 2mm webs
    insert: Insert = M2_5_HEATSET

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return corners(self.width - 2 * inset, self.depth - 2 * inset)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper: displaced plastic
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in both long walls, cut from outside: 2mm slots on a 4mm pitch (2mm webs), pointed tops,
        # overshooting 1mm into the cavity. Front wall: n -y, u +x, v +z. Back wall: n +y, u -x, v +z (symmetric).
        slot = pointed(self.slot_w, 8 * mm)
        at = (0 * mm, self.vent_at - self.height / 2)
        self.vents_front = Extrude(slot.on(self.body.front, offset=at).at_each(grid(9, 1, self.vent_pitch, 0 * mm)),
                                   self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(slot.on(self.body.back, offset=at).at_each(grid(9, 1, self.vent_pitch, 0 * mm)),
                                  self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)  # frame at the pattern centre, n +z
        # the standoffs' tops carry the board: it presses down into them
        self.port("board_seat", self.standoffs.top, load="down")
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner walls the lid's lip clears
        self.port("inside_right", self.cavity.inner(self.body.right))

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("about 2mm of wall round each M2.5 insert (boss 7 to 7.5mm, typical)",
                    (self.boss_d - self.insert.hole_d) / 2 >= 1.9 * mm)
        yield check("vent slots about 2mm on webs of 2mm or more (typical)",
                    self.slot_w >= 1.9 * mm and self.vent_pitch - self.slot_w >= 1.9 * mm)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 67.5 * mm
    depth: Length = 52 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm  # the case wall the lip sits inside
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
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        # the lip's outer faces that land against the case's walls (the joint turns the lid over about y: its y
        # faces keep their sides, its x faces swap)
        self.port("lip_front", self.lip.front)
        self.port("lip_left", self.lip.left)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    far_gap: Length = 3 * mm  # the other short end to the inner wall
    side_gap: Length = 6.5 * mm  # each long edge to the inner wall: room for the lid's corner bosses
    standoff: Length = 5 * mm
    headroom: Length = 15 * mm  # above the board: the components, and the lid's lip over the plug's roof

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=-width / 2 + self.wall + self.usb_gap + self.pcb.width / 2,  # placed by its socket end (-x)
            vent_at=board_top + 8 * mm,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 52 x 27mm fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # the socket is flush with the board's edge, so its mouth is 2.5mm in: the plug counterbores the outside
        # down to the mouth with the overmold's outline, and its roof is a full 45deg point
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield no_interference(self.lid, self.plug)  # and the plug's envelope, its pointed roof included
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the front wall (typical): the lid drops in")
        yield gap(self.lid.lip_left, self.case.inside_right, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the end wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.far_gap, self.side_gap) >= 0.5 * mm)
        r = self.case.boss_d / 2
        inset = self.wall + self.case.boss_d / 2 - 1.5 * mm
        boss = (-self.case.width / 2 + inset, -self.case.depth / 2 + inset)  # a lid boss's centre
        corner = (-self.pcb.width / 2 + self.case.board_x, -self.pcb.depth / 2)  # the board's nearest corner
        yield check("the lid bosses clear the board's corners by 0.5mm or more",
                    hypot((corner[0] - boss[0]) / mm, (corner[1] - boss[1]) / mm) * mm - r >= 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.usb_gap + self.wall + 0.01 * mm,
                  name="the socket's mouth is 2.5mm in (0.5mm gap and the wall): the counterbore reaches it")


__main_part__ = Enclosure
