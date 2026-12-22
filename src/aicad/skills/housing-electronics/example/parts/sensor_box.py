"""A printed box for a 50 x 25mm sensor board with a USB-C socket on one long
side.

Intake:
- purpose: house a temperature sensor board on a shelf, powered by USB-C (given);
- what it carries: the board, 8mm of components on top (given);
- plain or fancy: plain (given);
- constraints: PETG, a 0.4mm printer, M3 heat-set inserts; a cable must plug
  in with the lid on; the lid comes off for servicing (given); the board
  has M3 holes on a 44 x 19mm rectangle (given).

The housing convention, each part sized from the board:
- the board is its own part in fr4, on four standoffs on its hole pattern,
  with heat-set inserts, jointed by the pattern; its weight is stated where
  it sits on them: its underside `load="up"` (the pattern takes no load);
- it is placed by its socket side, 0.5mm from that inner wall; its socket
  stands out past the board's edge, and the wall is thinned from inside to
  a 1.2mm web in front of it (`min_wall`, three perimeters), so the mouth is
  1.2mm from the outside and a plug seats: a `gap()` checks it, and
  `aicad measure parts/sensor_box.py "distance(sensor_box.pcb.usb,
  sensor_box.case.body.back)"` measures it. (A socket flush with the
  board's edge would sit 2.5mm in: that takes
  `Plug(..., counterbore=USB_C.tip_length)` instead);
- a `Plug` on the board's `usb` port cuts the opening: the plug's tip and
  clearance, with a 45deg roof that prints without support;
- pointed vent slots, 2mm wide on 2mm webs, in the other long wall;
- a lid with a locating lip 0.3mm clear of the walls (a `gap()` measures it),
  screwed down into inserts in 8mm corner bosses; its seat is a closure and
  needs no `load=`;
- a components envelope on the board, so `no_interference` shows the lid
  clears them."""
from aicad import (M3, M3_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length,
                   Part, Shell, SignedLength, Sketch, Stack, check, deg, gap, grid, hole, joint, min_wall, mm,
                   no_interference, screw_fits, xyz)
from aicad.kits.electronics import Plug


def corners(dx, dy, y=0 * mm):
    return [(u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class SensorBoard(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    width: Length = 50 * mm
    depth: Length = 25 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 44 * mm
    hole_dy: Length = 19 * mm
    parts_h: Length = 8 * mm  # the tallest component
    overhang: SignedLength = 1.3 * mm  # the socket's mouth past the board's +y edge

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        # its own holes, drilled (process "none"): ISO 273's close M3, bare, 3.2mm
        self.holes = Holes(hole.clearance(M3, "close"), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top: u +x, v +y. The socket at the middle of the +y edge; the components' envelope behind it.
        self.socket = Box(USB_C.socket_w, 7.4 * mm, USB_C.socket_h).on(
            self.board.top, offset=(0 * mm, self.depth / 2 + self.overhang - 3.7 * mm))
        self.components = Box(self.width - 6 * mm, self.depth - 12 * mm, self.parts_h).on(
            self.board.top, offset=(0 * mm, -3 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")  # its weight: the standoffs push up on it
        self.mouth = Datum.frame(at=(0 * mm, self.depth / 2 + self.overhang, self.socket_z()), normal="+y")
        self.port("usb", self.mouth, hardware=USB_C)  # the socket's mouth, n out of it
        self.port("socket_face", self.socket.back)  # the mouth's face, for gap() to the case's outside

    def socket_z(self):
        """The socket's centre above the board's underside: it stands on the board's top, USB_C.socket_h tall."""
        return self.thickness + USB_C.socket_h / 2


class Case(Part):
    """An open box printed floor down: standoffs on the board's pattern, bosses in the corners for the lid."""

    width: Length = 70 * mm
    depth: Length = 31.5 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket
    standoff: Length = 7 * mm
    boss_d: Length = 8 * mm  # about 2mm of wall round an M3 insert (typical: 8 to 9mm)
    hole_dx: Length = 44 * mm
    hole_dy: Length = 19 * mm
    board_y: Length = 0 * mm  # the board's centre along y
    socket_at: SignedLength = 12 * mm  # the socket's middle above the bed
    insert: Insert = M3_HEATSET

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return corners(self.width - 2 * inset, self.depth - 2 * inset)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_y))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        # blind, 1mm deeper than the insert for the displaced plastic, printed 0.2mm over, each wall checked
        self.board_inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        inner = self.cavity.inner(self.body.back)
        at = xyz(x=0 * mm, z=self.socket_at)  # on the inner back face, in the case's axes
        self.recess = Extrude(pointed(12 * mm, 6 * mm).on(inner, offset=at), self.wall - self.web, cut=True)
        # vents in the -y wall from outside, 15mm up: 2mm slots on a 4mm pitch, overshooting into the cavity
        self.vents = Extrude(pointed(2 * mm, 8 * mm).on(self.body.front, offset=xyz(x=0 * mm, z=15 * mm))
                             .at_each(grid(9, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.back)  # the outer face the socket's mouth is measured to
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner wall the lid's lip clears

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 70 * mm
    depth: Length = 31.5 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: SignedLength = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 8 * mm
    bolt: Bolt = M3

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
        self.screws = Holes(hole.clearance(self.bolt), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        # the lip's outer face that lands against the case's front wall: the joint turns the lid over about y,
        # so its y faces keep their sides (its x faces swap)
        self.port("lip_front", self.lip.front)


class SensorBox(Assembly):
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: the project's min_wall
    usb_gap: SignedLength = 0.5 * mm  # the board's socket side to the inner wall
    back_gap: SignedLength = 2 * mm  # its other long side to the inner wall
    end_gap: SignedLength = 8 * mm  # its short ends to the inner walls: room for the corner bosses
    standoff: Length = 7 * mm
    lid_room: Length = 4.4 * mm  # over the components: the lid's 3mm lip and 1.4mm clear

    def build(self):
        self.pcb = SensorBoard(overhang=self.usb_gap + self.wall - self.web)  # the socket reaches the web
        width = self.pcb.width + 2 * (self.end_gap + self.wall)
        depth = self.pcb.depth + self.usb_gap + self.back_gap + 2 * self.wall
        # a level per thing in the case, bottom to top: the board's level holds its components too, as it spans them
        self.levels = Stack(floor=self.wall, standoff=self.standoff, pcb=self.pcb.thickness + self.pcb.parts_h,
                            lid_room=self.lid_room)
        self.case = Case(width=width, depth=depth, height=self.levels.height, wall=self.wall, web=self.web,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_y=depth / 2 - self.wall - self.usb_gap - self.pcb.depth / 2,  # by its socket side
                         socket_at=self.levels.bottom("pcb") + self.pcb.socket_z())  # the socket's centre
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # a rectangle fits at 0 or 180deg: the socket at +y
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear)  # a full 45deg point
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield self.levels.check("pcb", self.pcb)  # the board sits on its standoffs, its parts under the lid's room
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield no_interference(self.lid, self.plug)  # and the plug's envelope, its pointed roof included
        # M3x8 cap screws through the 2mm lid, heads proud: coaxial with the bosses' inserts, 6mm engaged
        yield screw_fits(M3, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.back_gap, self.end_gap) >= 0.5 * mm)
        yield check("the corner bosses clear the board's ends", self.end_gap >= self.case.boss_d / 2 + 1 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=max(USB_C.max_recess, self.web),
                  name="the socket's mouth within about 1mm of the outside (USB_C.max_recess, typical) or at a "
                       "min_wall web")


__main_part__ = SensorBox
