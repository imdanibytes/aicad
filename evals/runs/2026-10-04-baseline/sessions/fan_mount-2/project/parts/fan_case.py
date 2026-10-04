"""A printed case, 120 x 80 x 50mm, for an 80 x 55mm control board, screwed down to a bench by four feet, with a
40mm fan on its end wall.

The change asked for (given): "Add a 40mm fan mount without moving the mounting holes. The screws are already in the
bench. The board stays where it is, too." So the four feet and their M4 holes (136 x 66mm, centre to centre), the board
and its standoffs, and the case's 120 x 80 x 50mm outside are exactly as the project had them; the only changes are the
fan's grille and screw holes in the +x end wall, the fan part, and a project.toml entry for its material.

Intake:
- purpose: hold a control board on the back of a workbench, screwed down so it cannot be knocked off, its USB-C
  power cable plugged in through the case (given);
- what it carries: the board, 80 x 55 x 1.6mm, M3 holes on a 72 x 47mm rectangle, its USB-C socket flush with one
  short edge (given); components up to 18mm tall (assumed);
- plain or fancy: plain (given);
- constraints: printed in PETG on a 0.4mm nozzle (given); the case 120 x 80 x 50mm closed (given); four mounting
  feet with screw holes for M4 screws into the bench (given: the feet; assumed: M4); the board on standoffs
  (given), held by M3 self-tapping screws, since it comes out rarely (assumed); a lid held by four M3 screws
  into heat-set inserts, so it comes off and goes back often (assumed);
- the fan: a 40mm fan, 40 x 40mm, holes on a 32mm square (the standard spacing), 10mm thick (assumed: the common slim
  one; a 20mm one also fits), 5V, wired to the board by its own lead (assumed), exhausting: it blows the board's warm
  air out through the end wall while the back-wall vents let cool air in (assumed; a fan the other way round is the
  same part turned over); its screws M3 (assumed), threading into the fan's frame, in from outside the wall; the
  case's feet lie flat against the bench's back, so nothing goes under the floor or below the feet, and the +x end is
  assumed to face open air.

Options considered:
- the fan: on the +x end wall, inside it, blowing out through a grille; in the lid, over the board, blowing down on
  it (options/fan_case_lid.py); or under the floor (rejected: the floor is against the bench). `aicad compare
  parts/fan_case.py --option "lid options/fan_case_lid.py"` gives both 156 x 80 x 50mm, 232.1g (the wall) and 230.4g
  (the lid), no lints, 28 and 19 checks passing, and shows the difference: the lid's fan is 7.9mm over the board's
  components, 25.5mm clear on the wall; the lid carries the fan, so each time it comes off (the lid is screwed into
  inserts: it comes off often) the fan and its lead come with it; the wall's grille, a disc of pointed slots, guards
  the fan and prints without support. Chosen: the wall, so the lid stays a plain lid and the fan stays wired in the
  tub; the +x end has 35.5mm between the board's edge and the wall, so the fan's 10mm leaves 25.5mm of air;
- mounting: feet outside the case's footprint with vertical screw holes, or screws through the floor from
  inside: feet, so the case is screwed down with the lid on and the board in, and a screwdriver reaches each
  screw from above, clear of the walls;
- the board fixed by self-tapping screws into its standoffs or by heat-set inserts: self-tapping holes for a
  board taken out a few times (the housing-electronics rule); inserts for the lid, which comes off often;
- the socket's opening: a web or a counterbore: the socket is flush with the board's edge, 2.5mm behind the
  outside, so the plug's overmold counterbores the wall down to its mouth.

The fan convention:
- the fan is its own part in "fan_body" (project.toml: about 1.25g/cm3, so its 20g), process "none", with its four
  3mm holes on the 32mm square; it stands on the inside of the +x end wall, held by four M3 screws in from outside,
  through 3.7mm clearance holes (`clearance(M3)`) in the wall, threading into its frame; the clamp's load is stated
  on its back, `load="up"` in its own axes (the wall's push on it);
- the wall's opening is a grille of seven pointed slots, 3mm on 2mm webs, each a chord of a 34mm disc a little inside
  the fan's bore, so the fan's air passes and a finger does not: the slots are upright with pointed tops, so they
  print without support (a round 34mm hole would be a round top, over 5mm); the grille leaves about half its disc
  open (a check); each screw hole keeps a web of 1.2mm or more from the slots;
- the fan's centre is 23.5mm above the bed: 1.5mm of air under it, and 1mm between its top and the lid's lip;
- printing: the +x wall stands upright, the slots and the screw holes (3.7mm, under the 5mm round-top limit) run
  across it, as the vents do; the fan adds nothing under the floor, so the bed face is as it was.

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
screws (lid); 4 M4 screws into the bench; one 40 x 40 x 10mm fan, 5V, with 4 M3 x 10mm self-tapping pan-head screws
(2mm of wall, 8mm into the fan's frame).

    aicad build parts/fan_case.py"""
import math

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


class Fan(Part):
    """The bought-in 40mm fan: its frame as a box with its own four holes; the airflow runs along its thickness."""

    process = "none"
    material = "fan_body"
    size: Length = 40 * mm
    thickness: Length = 10 * mm  # the common slim 40 x 40 x 10mm fan (assumed; a 20mm one also fits)
    pitch: Length = 32 * mm  # the standard hole spacing of a 40mm fan
    hole_d: Length = 3.0 * mm  # the frame's holes, which an M3 screw threads itself into (assumed)
    bolt: Bolt = M3

    def build(self):
        self.frame = Box(self.size, self.size, self.thickness)
        self.holes = Holes(self.hole_d, at=four(self.pitch, self.pitch)).through(self.frame.top)
        self.port("mount", self.holes, face=self.frame.bottom, hardware=self.bolt)  # the screws come in from the wall
        self.port("back", self.frame.bottom, load="up")  # the wall's clamp pushes on it (in the fan's own axes)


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
    fan_size: Length = 40 * mm
    fan_pitch: Length = 32 * mm  # the standard hole spacing of a 40mm fan
    fan_z: Length = 23.5 * mm  # the fan's centre above the bed: 1.5mm over the floor, 1mm under the lid's lip
    fan_bolt: Bolt = M3  # the fan's screws, in from outside the wall
    guard_r: Length = 17 * mm  # the grille's disc: a little inside the fan's 38mm bore
    slot_w: Length = 3 * mm
    slot_web: Length = 2 * mm
    wall_fan = True  # the fan on the +x end wall (the option in options/ puts it in the lid instead)

    def boss_points(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return four(self.width - 2 * inset, self.depth - 2 * inset)

    def foot_pattern(self):
        """The feet's centres, dx by dy: the feet's screws, which are in the bench (the user's holes: never moved)."""
        return self.width + self.foot_l - 4 * mm, self.depth - self.foot_w  # 2mm of each foot is under the wall

    def tap_hole(self):
        return self.screw.d - 0.25 * mm  # a self-tapping hole: the screw's size less 0.25mm (typical)

    def grille(self):
        """The grille's slots: (u, total length) across the disc, each a chord of it, a pointed top included."""
        r, w = self.guard_r / mm, self.slot_w / mm
        pitch = w + self.slot_web / mm
        out = []
        for k in range(-int((r - w / 2) // pitch), int((r - w / 2) // pitch) + 1):
            u = k * pitch
            out.append((u * mm, 2 * math.sqrt(r * r - (abs(u) + w / 2) ** 2) * mm))
        return out

    def grille_open(self):
        """The share of the grille's disc the slots open (plain numbers: aicad has no area quantities): each slot
        is a w x (L - w/2) rectangle and a w x w/2 triangle on top."""
        w, r = self.slot_w / mm, self.guard_r / mm
        area = sum(w * (length / mm - w / 2) + w * w / 4 for _, length in self.grille())
        return area / (math.pi * r * r)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.feet = Box(self.foot_l, self.foot_w, self.foot_h).at_each(four(*self.foot_pattern()))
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
        if self.wall_fan:
            # the fan stands inside the +x end wall, blowing out through a grille of pointed slots cut from outside
            # (body.right: n +x, u +y, v +z, centred at z = height/2); the slot's drawn origin is 1/4 slot width low
            # so the slot, point included, is centred on the fan
            v = self.fan_z - self.height / 2
            for k, (u, length) in enumerate(self.grille()):
                slot = pointed(self.slot_w, length - self.slot_w / 2).on(self.body.right, offset=(0 * mm, v - self.slot_w / 4))
                self.add(f"grille_{k}", Extrude(slot.at_each([(u, 0 * mm)]), self.wall + 1 * mm, cut=True))
            # four clearance holes on the fan's 32mm square, from outside: its screws thread into the fan's frame
            half = self.fan_pitch / 2
            self.fan_holes = Holes(clearance(self.fan_bolt), self.wall,
                                   at=[(sx * half, v + sy * half) for sx in (-1, 1) for sy in (-1, 1)]).through(
                self.body.right)
            self.port("fan", self.fan_holes, face=self.cavity.inner(self.body.right), hardware=self.fan_bolt)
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
        if self.wall_fan:
            yield from self.fan_checks()

    def fan_checks(self):
        r, half = self.guard_r, self.fan_pitch / 2
        hole_r = clearance(self.fan_bolt) / 2
        # the web from each screw hole to the nearest slot (a slot is a strip u +- w/2 wide, length/2 either side)
        webs = []
        for u, length in self.grille():
            across = max(abs(abs(u) - half) - self.slot_w / 2, 0 * mm)
            along = max(half - length / 2, 0 * mm)
            webs.append(math.hypot(across / mm, along / mm) * mm - hole_r)
        yield check("each fan screw hole keeps a web of min_wall (1.2mm) or more from the grille's slots",
                    min(webs) >= 1.2 * mm)
        yield check("the grille leaves 40% or more of its disc open (assumed: a guard that does not choke the fan)",
                    self.grille_open() >= 0.4)
        yield check("the grille's disc stays inside the fan's 40mm square, with a web of 1mm or more to its edge",
                    r + 1 * mm <= self.fan_size / 2)
        yield check("the fan's lower screw heads clear the feet's tabs: their edge is 2mm or more from the foot",
                    self.depth / 2 - self.foot_w - (half + self.fan_bolt.head_d / 2) >= 2 * mm)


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
    fan_size: Length = 40 * mm
    fan_t: Length = 10 * mm  # the fan's thickness

    def build(self):
        self.pcb = ControlBoard()
        board_x = -self.width / 2 + self.wall + self.usb_gap + self.pcb.width / 2
        self.case = self.make_case(width=self.width, depth=self.depth, height=self.height - self.lid_t,
                                   wall=self.wall, standoff=self.standoff, boss_d=self.boss_d,
                                   hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy, board_x=board_x,
                                   vent_x=board_x)
        self.lid = self.make_lid(width=self.width, depth=self.depth, thickness=self.lid_t, wall=self.wall,
                                 boss_d=self.boss_d)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # the rectangle fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)  # the mouth is 2.5mm in: counterbore down to it
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)
        self.fan = Fan(size=self.fan_size, thickness=self.fan_t)
        self.place_fan()

    def make_case(self, **params):
        return Case(**params)

    def make_lid(self, **params):
        return Lid(**params)

    def place_fan(self):
        """The fan screwed to the inside of the +x end wall, by its hole pattern."""
        joint(self.case.fan, self.fan.mount, turn=0 * deg)  # a square pattern fits at every quarter turn

    def fan_checks(self):
        case = self.case
        rim = self.height - self.lid_t  # the case's rim above the bed
        top = case.fan_z + self.fan.size / 2
        board_edge = case.board_x + self.pcb.width / 2
        yield check("the fan clears the floor by 1mm or more (typical)",
                    case.fan_z - self.fan.size / 2 - self.wall >= 1 * mm)
        yield check("the fan clears the lid's lip by 0.5mm or more (typical)",
                    rim - self.lid.lip_depth - top >= 0.5 * mm)
        yield check("the fan clears the board's edge by 5mm or more (typical: room for its air and its lead)",
                    self.width / 2 - self.wall - self.fan.thickness - board_edge >= 5 * mm)
        yield check("the fan clears the corner bosses by 5mm or more (typical: room for its lead)",
                    self.depth / 2 - self.wall - (self.boss_d - 1.5 * mm) - self.fan.size / 2 >= 5 * mm)
        yield check("the fan's holes are the case's grille's: a 32mm square on the fan's centre, the same pitch",
                    case.fan_pitch == self.fan.pitch and case.fan_size == self.fan.size)
        dx, dy = case.foot_pattern()
        yield check("the feet's screws stay where the project had them: 136 x 66mm, centre to centre (given)",
                    dx == 136 * mm and dy == 66 * mm)
        yield check("the board stays where the project had it: its centre at x = -17.5mm, its holes on 72 x 47mm (given)",
                    board_edge == 22.5 * mm and self.pcb.hole_dx == 72 * mm and self.pcb.hole_dy == 47 * mm
                    and case.board_x == -17.5 * mm)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.lid, self.plug)
        yield no_interference(self.fan, self.case)
        yield no_interference(self.fan, self.pcb)
        yield no_interference(self.fan, self.lid)
        yield from self.fan_checks()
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
