"""A printed case for a 60 x 35mm circuit board with a USB-C socket on a short edge.

Intake:
- purpose: house a small circuit board, plug USB in with the case closed (given);
- what it carries: the board, 1.6mm thick, M2.5 holes on a 52 x 27mm rectangle,
  components up to 10mm tall on top, nothing underneath (given);
- the USB-C socket: on a short edge, its front flush with the board's edge (given);
- vents: it gets a little warm, so some vents (given);
- the lid: screwed down, taken off and put back many times, with a screwdriver (given);
- process and material: FDM, PETG, 0.4mm nozzle (given);
- looks: plain (given);
- wall 2mm, board 0.5mm from the socket-side wall, M2.5 heat-set inserts for
  both board and lid (assumed: many openings -> inserts; typical insert 3.5mm
  hole, 4mm long, as the catalog has none for M2.5);
- the USB cable: a typical overmold (12.4 x 6.5mm) (assumed).

Options considered:
1. Lid on a lip, held by snaps: no tool, but the user asked for a screw; rejected.
2. Self-tapping screws into the bosses: cheaper, but strips after a few openings;
   rejected for "many times".
3. Lid with a lip, M2.5 screws into heat-set inserts in corner bosses; the board
   on 5mm standoffs with inserts. CHOSEN: durable for many cycles, the
   convention in the housing-electronics skill.
For the socket: it is flush with the board's edge, so its mouth is 2.5mm from the
outside (0.5mm gap + 2mm wall). Options: thin the wall to a web (needs the socket to
stand out, it does not), or counterbore the outside down to the mouth with the plug's
overmold. CHOSEN: Plug(counterbore=USB_C.tip_length).

The bosses for the lid sit in the four corners; the board clears them because the
long sides have a 7mm gap each. Vents: pointed 2mm slots on a 4mm pitch in both
long walls above the board. Printed case open side up, lid plate down.

    uv run aicad build parts/enclosure.py --root docs/superpowers/practice/m2d/round-1/enclosure-1"""
from aicad import (
    M3_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
    Sketch, check, deg, fit, gap, grid, insert_hole, joint, min_wall, mm, no_interference,
)
from aicad.kits.electronics import Plug
from parts.pcb import M25, Pcb, corners

M25_HEATSET = Insert("M2.5 heat-set", bolt=M25, hole_d=3.5 * mm, depth=4 * mm)  # typical


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top (prints without support)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Case(Part):
    """An open box, floor on the bed; standoffs for the board, bosses for the lid, vents in the long walls."""

    width: Length = 67.5 * mm
    depth: Length = 53 * mm
    height: Length = 20.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 5 * mm
    boss_d: Length = 7.5 * mm  # about 2mm of wall round an M2.5 insert (3.5mm hole)
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm
    vent_z: Length = 14 * mm  # vent slots' middle above the bed
    insert: Insert = M25_HEATSET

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
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in both long walls (front: n -y, back: n +y), from outside, overshooting into the cavity
        slot = pointed(2 * mm, 8 * mm)
        at = (0 * mm, self.vent_z - self.height / 2)
        pattern = grid(9, 1, 4 * mm, 0 * mm)
        self.vents_front = Extrude(slot.on(self.body.front, offset=at).at_each(pattern), self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(slot.on(self.body.back, offset=at).at_each(pattern), self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("the bosses keep about 2mm of wall round the insert (typical)",
                    (self.boss_d - self.insert.hole_d) / 2 >= 2 * mm)


class Lid(Part):
    """A plate with a lip ring inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 67.5 * mm
    depth: Length = 53 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 7.5 * mm
    bolt: Bolt = M25

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        self.screws = Holes(fit(self.bolt.d, "clearance"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    end_gap: Length = 3 * mm  # its other short end to the inner wall
    side_gap: Length = 7 * mm  # each long side to the inner wall: room for the corner bosses
    standoff: Length = 5 * mm
    headroom: Length = 15 * mm  # above the board: 10mm components; the counterbore's 45deg roof apex (10mm over the socket's middle) must clear the lid lip

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            vent_z=board_top + 6 * mm,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening, counterbored down to the socket's mouth

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.end_gap, self.side_gap) >= 0.5 * mm)
        yield check("the board clears the corner bosses (side gap more than the boss reaches into the cavity)",
                    self.side_gap >= self.case.boss_d - 1.5 * mm - 0.5 * mm - 0.0 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.wall + self.usb_gap + 0.01 * mm,
                  name="the socket's mouth is 2.5mm behind the outside, reached by the counterbore")


__main_part__ = Enclosure
