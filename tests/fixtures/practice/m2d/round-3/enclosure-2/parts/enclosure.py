"""A printed case for a 60 x 35mm circuit board, with a USB-C socket reachable
with the lid on and a lid that screws down and comes off with a screwdriver.

Intake:
- purpose: house a small circuit board; plug a USB-C cable in with the case
  closed; take the lid off with a screwdriver, many times (given);
- the board: 60 x 35mm, 1.6mm thick, four M2.5 holes on a 52 x 27mm rectangle (given);
- components: up to 10mm tall on top of the board, nothing underneath (given);
- the USB-C socket: on one short edge, its front flush with the board's edge
  (given); centred across that edge (assumed);
- heat: it gets a little warm, so vents (given); slots in both long walls (assumed);
- the lid: screwed down, off and on many times (given): screws into heat-set
  inserts, not into bare plastic (assumed: the conventional answer for many cycles);
- process and material: FDM, PETG, 0.4mm nozzle (given); min wall 1.2mm,
  walls 2mm (assumed); board and lid screws M2.5 (given by the holes);
- looks: plain (given); sits on a desk, no mounting ears (assumed);
- bill of materials, bought in: the board (fr4), 4 M2.5 heat-set inserts for the
  board's standoffs, 4 for the lid's bosses, 4 M2.5 screws for the board, 4 for the lid.

Options considered:
1. Snap-fit lid on the long walls: no screws, but the user asked for a
   screwdriver and many cycles; PETG snaps fatigue. Rejected.
2. Lid held by self-tapping screws straight into the bosses: cheaper, but wears
   out over many cycles. Rejected.
3. (chosen) Lid with a locating lip, screwed into M2.5 heat-set inserts in four
   corner bosses; the board on four standoffs on its own hole pattern, also
   with inserts. The bosses stand beside the board (the case is wider than the
   board by 6.5mm either side), because the board's corners reach the walls at
   the USB end, where it sits 0.5mm from the wall.
For the socket (flush with the board's edge, so its mouth is usb_gap + wall =
2.5mm inside the outer face): (a) thin the wall to a 1.2mm web: the mouth would
still be 2.5mm in, behind the web, so the plug could not seat: rejected;
(b, chosen) counterbore the outside with the overmold's outline down to the
mouth (`Plug(..., counterbore=USB_C.tip_length)`), with a 45deg roof; the lid's
lip sits above the roof's apex.

Printing: the case open side up, floor on the bed; the lid plate down (its lip
modelled up, then turned over by the joint); counterbore and vents pointed so
nothing bridges; the board is a bought-in part with no printing lints."""
from aicad import (M2_5, M2_5_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert,
                   Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint, min_wall, mm,
                   no_interference)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top,
    which prints without support in an upright wall."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Case(Part):
    """An open box, floor on the bed: standoffs on the board's pattern and bosses in the corners for the lid."""

    width: Length = 66 * mm  # along x, the board's long side
    depth: Length = 52 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    standoff: Length = 5 * mm  # the board's height above the floor
    boss_d: Length = 7.5 * mm  # about 2mm of wall round the 3.5mm M2.5 insert hole
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    socket_at: Length = 10 * mm  # the socket's middle above the bed
    vent_at: Length = 13 * mm  # the vent slots' centre above the bed: above the board's top face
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
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # blind: 1mm deeper than the insert
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents: pointed 2mm slots on a 4mm pitch (2mm webs) through both long walls, above the board's edge, from
        # outside (front: n -y, u +x, v +z; back: n +y, u -x, v +z), overshooting 1mm into the cavity; each face's
        # v is measured from the face's middle, so mid is the slots' centre height less half the case's height.
        mid = self.vent_at - self.height / 2
        slots = pointed(2 * mm, 8 * mm)
        pitch = grid(9, 1, 4 * mm, 0 * mm)
        self.vents_front = Extrude(slots.on(self.body.front, offset=(0 * mm, mid))
                                   .at_each(pitch), self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(slots.on(self.body.back, offset=(0 * mm, mid)).at_each(pitch),
                                  self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)  # frame at the pattern centre, n +z
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)  # the outer face at the USB end, the socket's mouth is measured to it
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner wall the lid's lip clears

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind: no deeper than the standoff, the floor is untouched",
                    self.standoff - (self.insert.depth + 1 * mm) >= 0 * mm)
        yield check("the bosses are about 2mm of wall round the insert hole (typical, M2.5: 7 to 7.5mm)",
                    (self.boss_d - self.insert.hole_d) / 2 >= 1.9 * mm)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 66 * mm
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
        # the lip's outer face against the case's front wall (the joint turns the lid over about y: y faces keep sides)
        self.port("lip_front", self.lip.front)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    far_gap: Length = 1 * mm  # its other short end to the inner wall
    side_gap: Length = 6.5 * mm  # each long edge to the inner wall: room for the corner bosses (7.5mm - 1.5mm + 0.5mm)
    standoff: Length = 5 * mm
    headroom: Length = 16 * mm  # above the board's top: 10mm of components, then the lid's lip and the roof's apex

    def build(self):
        self.pcb = Pcb()  # the socket flush with the board's edge
        width = self.usb_gap + self.pcb.width + self.far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, standoff=self.standoff,
            hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            socket_at=board_top + self.pcb.socket_h / 2,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 52 x 27mm fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # a full 45deg point on the roof; the counterbore takes the overmold down to the socket's mouth
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, counterbored to the mouth

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield no_interference(self.lid, self.plug)  # and the plug's envelope, its pointed roof included
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.far_gap, self.side_gap) >= 0.5 * mm)
        yield check("the corner bosses clear the board's long edges (boss 1.5mm into the wall, 0.5mm to the board)",
                    self.side_gap >= self.case.boss_d - 1.5 * mm + 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_least=0 * mm, at_most=self.usb_gap + self.wall + 0.1 * mm,
                  name="the socket's mouth is usb_gap + wall behind the outer face: the counterbore reaches it")
        yield check("the counterbore is at least as deep as the socket's mouth is behind the outer face",
                    self.plug.counterbore >= self.usb_gap + self.wall)
        yield check("the board's components clear the lid's lip: headroom is at least the components' height",
                    self.headroom >= self.pcb.parts_h + self.lid.lip_depth)


__main_part__ = Enclosure
