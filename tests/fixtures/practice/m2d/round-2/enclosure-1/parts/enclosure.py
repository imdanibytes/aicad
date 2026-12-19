"""A printed case for a 60 x 35mm circuit board: PETG, FDM, a USB-C cable plugs in with
the lid on, and the lid comes off with a screwdriver, as often as needed.

Intake:
- purpose: house a small circuit board; plug a USB-C cable in with the case closed (given);
- what it carries: the board, 60 x 35 x 1.6mm, with four M2.5 holes on a 52 x 27mm
  rectangle (given); components up to 10mm tall on top, nothing underneath (given);
- the USB-C socket: in the middle of one short edge, its front flush with the board's
  edge (given the edge and the flush front; the middle of the edge assumed);
- warm: it needs vents (given); slots in both long walls, above the board (assumed);
- the lid: screwed down, off and on many times (given): M2.5 screws into M2.5 brass
  heat-set inserts in four corner bosses, not self-tapping holes (assumed: many cycles);
- the board: on four standoffs, M2.5 screws into heat-set inserts (assumed: the board
  has to come out again too);
- process and material: FDM in PETG, a 0.4mm nozzle (given); a typical 220 x 220 x 250mm
  bed and min_wall 1.2mm, three perimeters (assumed, in project.toml);
- looks: plain (given): square box, no decoration;
- bill of materials, bought in (named, not checked): the board, 8 M2.5 brass heat-set
  inserts (4 in the standoffs, 4 in the lid bosses), 4 M2.5 x 6 screws for the board
  and 4 M2.5 x 6 screws for the lid.

Options considered:
1. Lip-only lid held by friction, or snaps: no tool, but the user wants a screwdriver and
   said "many times"; a lip alone holds by friction only. Rejected.
2. Lid screws self-tapping into the PETG bosses: cheap, but the thread wears out after a
   few cycles. Rejected: "many times".
3. Lid screws into heat-set inserts in four corner bosses, with a locating lip (chosen):
   it lasts, the lip aligns the lid, the screws hold it square.
4. USB opening: a thin web of 1.2mm in front of the socket (needs a socket that stands
   out past the board's edge), or a counterbore of the outside down to the socket's
   mouth (chosen: the socket's front is flush with the board's edge, so its mouth is
   2.5mm in, behind the 0.5mm gap and the 2mm wall; a `Plug` with counterbore cuts the
   outside with the overmold's outline, so a plug seats against the socket).
5. Two lid screws at the far end only, a smaller case: rejected, the lid would lift at
   the cable end; four screws in the corners, beside the board, make the case 52mm deep.

The board sits on 5mm standoffs on its hole pattern, placed by its socket end: 0.5mm from
that inner wall; the other sides take the room the corner bosses need. Printed open side
up, floor on the bed; the lid plate down."""
from aicad import (
    M2_5, M2_5_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
    Sketch, check, clearance, deg, gap, grid, insert_hole, joint, min_wall, mm, no_interference,
)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top, which prints
    without support in an upright wall (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Case(Part):
    """An open box, floor on the bed: standoffs on the board's pattern, bosses in the corners
    for the lid, vents in the long walls."""

    width: Length = 67.5 * mm  # along x
    depth: Length = 52 * mm  # along y
    height: Length = 23.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 5 * mm  # the board's height above the floor
    boss_d: Length = 7.5 * mm  # round an M2.5 insert: about 2mm of wall round the 3.5mm hole
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    vent_z: Length = 14 * mm  # the vents' middle above the bed
    vent_n: int = 9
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
        # vents in both long walls, from outside (front: n -y, u +x, v +z; back: n +y, u -x, v +z):
        # 2mm pointed slots on a 4mm pitch, overshooting 1mm into the cavity
        slot = pointed(2 * mm, 6 * mm)
        at = (0 * mm, self.vent_z - self.height / 2 - 0 * mm)
        pattern = grid(self.vent_n, 1, 4 * mm, 0 * mm)
        self.vents_front = Extrude(slot.on(self.body.front, offset=at).at_each(pattern), self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(slot.on(self.body.back, offset=at).at_each(pattern), self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to
        # the board's weight bears down on the standoffs' tops (the pattern port above takes no load=)
        self.port("seat", self.standoffs.top, load="down")
        # the inner faces the board's edges are measured to
        self.port("inner_usb", self.cavity.inner(self.body.left))
        self.port("inner_far", self.cavity.inner(self.body.right))
        self.port("inner_front", self.cavity.inner(self.body.front))
        self.port("inner_back", self.cavity.inner(self.body.back))

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("a boss keeps 2mm or more of wall round its insert (typical)",
                    (self.boss_d - self.insert.hole_d) / 2 >= 1.9 * mm)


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
        self.port("seat", self.top_plane)
        # the lip's outer face that lands at +x once the lid is flipped onto the case (joint turns it over about y),
        # for gap() to the case's inner wall
        self.port("lip_far", self.lip.left)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    far_gap: Length = 3 * mm  # its other short end to the inner wall
    side_gap: Length = 6.5 * mm  # each long edge to the inner wall: room for the corner bosses
    standoff: Length = 5 * mm
    headroom: Length = 15 * mm  # above the board: its components (10mm), the lid's lip, the plug's roof

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            vent_z=board_top + 5 * mm,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 52 x 27mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # the socket is flush with the board's edge, so its mouth is 2.5mm in: the plug counterbores the outside
        # down to the mouth with the overmold's outline; a full 45deg roof prints without support
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,  # the most the narrower box (the tip) takes:
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        for edge, wall in (("usb_edge", "inner_usb"), ("far_edge", "inner_far"), ("front_edge", "inner_front"),
                           ("back_edge", "inner_back")):
            yield gap(getattr(self.pcb, edge), getattr(self.case, wall), at_least=0.5 * mm,
                      name=f"the board's {edge} is 0.5mm or more from the inner wall (typical)")
        yield check("the corner bosses clear the board's long edges", self.side_gap >= self.case.boss_d - 1.5 * mm)
        yield gap(self.lid.lip_far, self.case.inner_far, at_least=0.2 * mm, at_most=0.3 * mm + 0.001 * mm,
                  name="the lid's lip is 0.2 to 0.3mm clear of the case wall (typical)")
        board_top = self.wall + self.standoff + self.pcb.thickness
        mouth = board_top + self.pcb.socket_h / 2
        roof = mouth + USB_C.overmold_h / 2 + 0.3 * mm + USB_C.overmold_w / 2 + 0.3 * mm  # the counterbore's apex
        yield check("the lid's lip bottom is above the plug's pointed roof (apex 10mm above the socket's middle)",
                    self.case.height - self.lid.lip_depth > roof)
        yield check("the vents start above the board's top face, clear of the board",
                    self.case.vent_z - 3 * mm > board_top)
        yield check("the lid's lip bottom is above the components' envelope",
                    self.case.height - self.lid.lip_depth > board_top + self.pcb.parts_h)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=self.wall + self.usb_gap + 0.01 * mm,
                  name="the socket's mouth is the wall and the 0.5mm gap behind the outside, reached by the "
                       "plug's counterbore")


__main_part__ = Enclosure
