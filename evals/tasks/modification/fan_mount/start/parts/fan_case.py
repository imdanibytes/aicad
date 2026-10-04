"""A printed case, 120 x 80 x 50mm, for an 80 x 55mm control board, screwed down to a bench by four feet.

Intake:
- purpose: hold a control board on the back of a workbench, screwed down so it cannot be knocked off, its USB-C
  power cable plugged in through the case (given);
- what it carries: the board, 80 x 55 x 1.6mm, M3 holes on a 72 x 47mm rectangle, its USB-C socket flush with one
  short edge (given); components up to 18mm tall (assumed);
- plain or fancy: plain (given);
- constraints: printed in PETG on a 0.4mm nozzle (given); the case 120 x 80 x 50mm closed (given); four mounting
  feet with screw holes for M4 screws into the bench (given: the feet; assumed: M4); the board on standoffs
  (given), held by M3 self-tapping screws, since it comes out rarely (assumed); a lid held by four M3 screws
  into heat-set inserts, so it comes off and goes back often (assumed).

Options considered:
- mounting: feet outside the case's footprint with vertical screw holes, or screws through the floor from
  inside: feet, so the case is screwed down with the lid on and the board in, and a screwdriver reaches each
  screw from above, clear of the walls;
- the board fixed by self-tapping screws into its standoffs or by heat-set inserts: self-tapping holes for a
  board taken out a few times (the housing-electronics rule); inserts for the lid, which comes off often;
- the socket's opening: a web or a counterbore: the socket is flush with the board's edge, 2.5mm behind the
  outside, so the plug's overmold counterbores the wall down to its mouth.

The housing convention:
- the board is its own part in fr4, on four 8mm standoffs on its hole pattern, with blind M3 self-tapping holes
  (the screw's size less 0.25mm, typical) in standoffs whose wall is at least the hole's diameter; its weight is
  stated on its underside, `load="up"`;
- it is placed by its socket edge, 0.5mm from the -x end wall; its long edges are 10.5mm from the long walls,
  room for the lid's corner bosses beside it;
- a `Plug` on the board's `usb` port cuts the opening, counterbored down to the mouth, with a 45deg roof;
- pointed vent slots, 2mm on 2mm webs (typical), in the back wall above the board;
- the lid: a 2.5mm plate with a ring lip 0.3mm clear of the walls (a `gap()` measures it), notched round four
  9mm corner bosses (about 2mm of wall round an M3 insert, typical 8 to 9mm), held by four M3 screws, their heads
  proud; its seat is a closure, no `load=`;
- the feet: four 20 x 14 x 5mm tabs at the bottom corners, standing 18mm past the short ends, each with a
  clearance hole for an M4 screw 8mm from the end wall; the screws' heads clamp the feet down onto the
  bench, `load="down"` on the feet's tops (a column of solid foot under each, so it is no load across the
  layers); a 1mm fillet where each foot meets the wall;
- walls 2mm, uniform, the floor too (`Shell`).
- printing: the base floor down on the bed, the feet flat on it; the lid outside face down, lip up; a 0.4mm
  chamfer on each bed face's edges. Openings in upright walls have pointed tops; standoffs, bosses and holes are
  vertical.

Bill of materials: 4 M3 heat-set inserts (5.7mm long); 4 M3 x 8mm self-tapping screws (board); 4 M3 x 8mm pan-head
screws (lid); 4 M4 screws into the bench.

    aicad build parts/fan_case.py"""
from aicad import (M3, M3_HEATSET, M4, USB_C, Assembly, Bolt, Box, Chamfer, Cut, Cylinder, Datum, Extrude, Fillet,
                   Holes, Insert, Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint,
                   min_wall, mm, no_interference)
from aicad.kits.electronics import Plug


def four(dx, dy, x=0 * mm):
    """The corners of a dx by dy rectangle centred on (x, 0): (-,-), (-,+), (+,-), (+,+)."""
    return [(x + sx * dx / 2, sy * dy / 2) for sx in (-1, 1) for sy in (-1, 1)]


def pointed(width, height):
    """A slot about the origin with a 45deg pointed top, to print in an upright wall."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class ControlBoard(Part):
    """The bought-in board: its own holes at their real size, the socket and a components envelope as boxes."""

    process = "none"
    material = "fr4"
    width: Length = 80 * mm  # along x, the socket's edge at -x
    depth: Length = 55 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 72 * mm
    hole_dy: Length = 47 * mm
    hole_d: Length = 3.2 * mm  # the maker's holes, for M3
    parts_h: Length = 18 * mm
    bolt: Bolt = M3

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(self.hole_d, at=four(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top, u +x, v +y: the socket at the middle of the -x edge, its front flush with it
        self.socket = Box(7.35 * mm, 8.94 * mm, 3.26 * mm).on(self.board.top, offset=(3.675 * mm - self.width / 2,
                                                                                     0 * mm))
        self.components = Box(self.width - 24 * mm, self.depth - 12 * mm, self.parts_h).on(
            self.board.top, offset=(6 * mm, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("underside", self.board.bottom, load="up")  # the standoffs push up on it
        self.mouth = Datum.frame(at=(-self.width / 2, 0 * mm, self.thickness + 1.63 * mm), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)


class Case(Part):
    """The tub with its feet, printed floor down."""

    width: Length = 120 * mm  # along x
    depth: Length = 80 * mm
    height: Length = 47.5 * mm  # the bed to the rim; the lid's plate makes it 50mm
    wall: Length = 2 * mm
    chamfer: Length = 0.4 * mm
    standoff: Length = 8 * mm
    standoff_d: Length = 8.5 * mm  # a self-tapping boss: wall at least the hole's diameter
    boss_d: Length = 9 * mm  # about 2mm of wall round an M3 insert (8 to 9mm, typical)
    hole_dx: Length = 72 * mm
    hole_dy: Length = 47 * mm
    board_x: Length = -17.5 * mm  # the board's centre along x
    foot_l: Length = 20 * mm  # along x, 2mm of it under the wall
    foot_w: Length = 14 * mm
    foot_h: Length = 5 * mm
    vent_x: Length = -17.5 * mm  # the vents' middle along x: over the board
    screw: Bolt = M3  # the board's self-tapping screws
    insert: Insert = M3_HEATSET  # the lid's
    mount: Bolt = M4  # the screws into the bench

    def boss_points(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return four(self.width - 2 * inset, self.depth - 2 * inset)

    def tap_hole(self):
        return self.screw.d - 0.25 * mm  # a self-tapping hole: the screw's size less 0.25mm (typical)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        x = self.width / 2 + self.foot_l / 2 - 2 * mm
        self.feet = Box(self.foot_l, self.foot_w, self.foot_h).at_each(four(2 * x, self.depth - self.foot_w))
        self.mount_holes = Holes(clearance(self.mount)).through(self.feet.top)  # one through each foot's middle
        self.foot_root_l = Fillet(1 * mm, edges_between=(self.feet.top, self.body.left))
        self.foot_root_r = Fillet(1 * mm, edges_between=(self.feet.top, self.body.right))
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            four(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.boss_points())
        self.board_holes = Holes(self.tap_hole(), self.standoff - 2 * mm).through(self.standoffs.top)
        d, length = insert_hole(self.insert)
        self.lid_holes = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in the back wall from outside (n +y, u -x, v +z), over the board
        self.vents = Extrude(pointed(2 * mm, 8 * mm).on(self.body.back, offset=(-self.vent_x, 30 * mm - self.height / 2))
                             .at_each(grid(11, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.body.bottom)
        self.port("board", self.board_holes, hardware=self.screw)
        self.port("rim", self.cavity.rim)
        self.port("inside_front", self.cavity.inner(self.body.front))  # the wall the lid's lip clears
        self.port("mounting", self.mount_holes, hardware=self.mount)  # screwed down to the bench
        self.port("clamp", self.feet.top, load="down")  # the screws' heads clamp the feet down onto the bench

    def checks(self):
        yield min_wall()
        yield check("the self-tapping bosses' wall is at least the hole's diameter (typical)",
                    (self.standoff_d - self.tap_hole()) / 2 >= self.tap_hole())
        yield check("the self-tapping holes stay blind over the floor", self.standoff - 2 * mm > 0 * mm)
        yield check("the lid's insert holes stay blind over a wall-thick floor",
                    self.height - self.wall - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("about 2mm of wall round each insert (1.8mm or more, typical)",
                    self.boss_d - self.insert.hole_d >= 2 * 1.8 * mm)
        yield check("a screwdriver reaches each foot's screw: the head clears the wall by 2mm or more",
                    self.foot_l / 2 - 2 * mm - self.mount.head_d / 2 >= 2 * mm)


class Lid(Part):
    """A plate over the walls with a ring lip inside them; printed plate down, lip up."""

    width: Length = 120 * mm
    depth: Length = 80 * mm
    thickness: Length = 2.5 * mm
    wall: Length = 2 * mm
    chamfer: Length = 0.4 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    boss_d: Length = 9 * mm
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # as the case's bosses
        at = four(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.bed_edge = Chamfer(self.chamfer, edges_of=self.plate.bottom)
        self.seat_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.seat_plane)  # a closure: no load=
        self.port("lip_front", self.lip.front)


class FanCase(Assembly):
    """The case's outside is the user's 120 x 80 x 50mm; the board is placed in it by its socket edge."""

    width: Length = 120 * mm
    depth: Length = 80 * mm
    height: Length = 50 * mm  # closed, the lid's plate included
    wall: Length = 2 * mm
    lid_t: Length = 2.5 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket edge to the inner wall
    standoff: Length = 8 * mm
    boss_d: Length = 9 * mm

    def build(self):
        self.pcb = ControlBoard()
        board_x = -self.width / 2 + self.wall + self.usb_gap + self.pcb.width / 2
        self.case = Case(width=self.width, depth=self.depth, height=self.height - self.lid_t, wall=self.wall,
                         standoff=self.standoff, boss_d=self.boss_d, hole_dx=self.pcb.hole_dx,
                         hole_dy=self.pcb.hole_dy, board_x=board_x, vent_x=board_x)
        self.lid = Lid(width=self.width, depth=self.depth, thickness=self.lid_t, wall=self.wall, boss_d=self.boss_d)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # the rectangle fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)  # the mouth is 2.5mm in: counterbore down to it
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.lid, self.plug)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the wall (typical): the lid drops in")
        side = (self.depth - 2 * self.wall - self.pcb.depth) / 2
        far = self.width - 2 * self.wall - self.usb_gap - self.pcb.width
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, side, far) >= 0.5 * mm)
        yield check("the corner bosses clear the board's long edges by 0.5mm or more",
                    side - (self.boss_d - 1.5 * mm) >= 0.5 * mm)
        yield check("the counterbore reaches the socket's mouth: as deep as the mouth is behind the outside",
                    self.plug.counterbore >= self.usb_gap + self.wall)


__main_part__ = FanCase
