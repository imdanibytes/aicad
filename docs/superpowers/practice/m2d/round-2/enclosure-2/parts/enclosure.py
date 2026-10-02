"""A printed case for a 60 x 35mm circuit board, with a USB-C socket reached
with the lid on, and a lid held by four screws that a screwdriver takes out
and puts back many times.

Intake (given = from the user, assumed = the designer's):
- purpose: house a small circuit board so a USB-C cable plugs in with the
  case closed (given);
- the board: 60 x 35mm, 1.6mm thick, four M2.5 mounting holes on a 52 x 27mm
  rectangle (given); components up to 10mm tall on top, nothing underneath
  (given);
- the socket: USB-C on one short edge, its front flush with the board's edge
  (given); so its mouth is 2.5mm inside the case's outer face (a 0.5mm gap
  and a 2mm wall: assumed, the conventional 0.5mm board-to-wall gap);
- it gets a little warm, so it needs vents (given): slots in both long walls;
- the lid: screwed down, taken off and put back many times (given): so screws
  into heat-set inserts in corner bosses, not self-tap holes (assumed);
- process and material: FDM, PETG, 0.4mm nozzle (given); walls 2mm, the
  printer's minimum 1.2mm (assumed, typical);
- plain: no decoration (given); no mounting feet, the case sits on a desk
  (assumed).

Bill of materials (bought in, not modelled, named):
- 1 x the circuit board (the Pcb part, fr4);
- 4 x M2.5 heat-set inserts (the catalog's M2_5_HEATSET, 4mm long) in the
  standoffs, and 4 x in the lid bosses;
- 4 x M2.5 x 6mm pan-head screws holding the board to the standoffs;
- 4 x M2.5 x 8mm pan-head screws through the lid into the bosses (the lid is
  2mm and the insert 4mm: 8mm reaches the insert's full length).

Options considered:
1. a lip-only lid that drops in and holds by friction: the fewest parts, but
   it falls off, and the user wants it screwed;
2. snaps along the layers: tool-free, but the user wants to open it with a
   screwdriver, and a PETG snap is for occasional opening;
3. screws into self-tapping holes in corner bosses: no inserts to buy, but the
   thread is cut again each time and strips after a few cycles;
4. screws through the lid into heat-set inserts in corner bosses, a lip
   locating the lid: durable for many cycles, the housing-electronics
   convention.
Chosen: 4, because the user opens it many times. The board is held the same
way, on four standoffs on its own hole pattern, so a screwdriver is the only
tool.

The USB-C socket is flush with the board's edge, so its mouth is 2.5mm inside
the outside face: a plug's overmold would stop on the wall. The opening is
cut by a `Plug` with `counterbore=USB_C.tip_length`, which counterbores the
outside down to the mouth with the overmold's outline, so the overmold seats
on the socket. A `gap()` checks the mouth, and `aicad measure` measures it:
`aicad measure parts/enclosure.py "distance(enclosure.pcb.usb,
enclosure.case.body.left)"`.

Pieces (one Part each): the board (fr4, process none), the case (fdm, PETG,
printed open side up) and the lid (fdm, PETG, printed outside face down). The
assembly places the board by its hole pattern onto the standoffs, the lid by
its seat onto the case's rim, and the plug on the socket's port.

Departures from a skill's convention, and why: see the report."""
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
    """An open box, floor on the bed, with the board's standoffs and the lid's corner bosses on its floor."""

    width: Length = 67.5 * mm
    depth: Length = 53 * mm
    height: Length = 20 * mm
    wall: Length = 2 * mm
    standoff: Length = 5 * mm  # the board's height above the floor
    boss_d: Length = 7.5 * mm  # round an M2.5 insert: 2mm of wall round its 3.5mm hole
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    board_y: Length = 0 * mm  # and along y
    socket_at: Length = 10 * mm  # the socket's middle above the bed
    vent_at: Length = 13 * mm  # the vent slots' middle above the bed
    insert: Insert = M2_5_HEATSET

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return corners(self.width - 2 * inset, self.depth - 2 * inset)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            [(x, y + self.board_y) for x, y in corners(self.hole_dx, self.hole_dy, self.board_x)])
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper, blind
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents: pointed 2mm slots on a 4mm pitch in both long walls, above the board, cut from outside and
        # overshooting 1mm into the cavity. In the -y wall: n -y, u +x, v +z; in the +y wall: n +y, u -x, v +z.
        slot = pointed(2 * mm, 6 * mm)
        at = (0 * mm, self.vent_at - self.height / 2)
        self.vents_front = Extrude(slot.on(self.body.front, offset=at).at_each(grid(9, 1, 4 * mm, 0 * mm)),
                                   self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(slot.on(self.body.back, offset=at).at_each(grid(9, 1, 4 * mm, 0 * mm)),
                                  self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)  # the board's fixings: its hole pattern
        self.port("board_seat", self.standoffs.top, load="down")  # the board bears down on the standoffs
        self.port("rim", self.cavity.rim, load="down")  # the lid rests on the rim and the bosses
        self.allow("load-across-layers", on=self.rim,
                   reason="the lid's few grams press down on a ring rim in compression, and the screws clamp it "
                          "square to the layers; nothing here peels the layers apart")
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor (typical)",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("a boss keeps 2mm or more of wall round its insert hole (M2.5: a 7 to 7.5mm boss, typical)",
                    (self.boss_d - self.insert.hole_d) / 2 >= 2 * mm - 0.3 * mm)
        yield check("the standoffs are 3 to 5mm tall (typical, nothing under the board)",
                    3 * mm <= self.standoff <= 5 * mm)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 67.5 * mm
    depth: Length = 53 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm  # the case wall the lip sits inside
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_height: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 7.5 * mm
    bolt: Bolt = M2_5

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_height).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_height, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)  # the lip clears the bosses
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane, load="down")  # the rim carries the lid
        self.allow("load-across-layers", on=self.seat,
                   reason="a 2mm plate printed flat: the rim's push is square onto the plate's whole face, in "
                          "compression, through its full thickness; nothing peels the layers apart")


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    far_gap: Length = 3 * mm  # its other short end to the inner wall
    side_gap: Length = 7 * mm  # its long sides to the inner walls: room for the corner bosses
    standoff: Length = 5 * mm
    headroom: Length = 15 * mm  # above the board: the components (10mm), and the lid's lip kept above the plug's roof

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            socket_at=board_top + USB_C.socket_h / 2, vent_at=board_top + 4.5 * mm,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 52 x 27mm fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, counterbored to the mouth

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.far_gap, self.side_gap) >= 0.5 * mm)
        yield check("the corner bosses clear the board's sides (boss edge to board edge 0.5mm or more)",
                    self.side_gap + self.wall - (self.wall + self.case.boss_d - 1.5 * mm) >= 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.usb_gap + self.wall + 0.01 * mm,
                  name="the socket's mouth is 2.5mm in (0.5mm gap and the 2mm wall): the counterbore takes the "
                       "overmold down to it")


__main_part__ = Enclosure
