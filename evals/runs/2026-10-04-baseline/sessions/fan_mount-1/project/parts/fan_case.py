"""A printed case, 120 x 80 x 50mm, for an 80 x 55mm control board, screwed down to a bench by four feet, with a 40mm
fan on its end wall to cool the board.

The change asked for (the fan): "Add a 40mm fan mount without moving the mounting holes. The screws are already in the
bench. The board stays where it is, too." Everything else is the project as it was: the feet and their holes
(136 x 66mm), the board's place, the standoffs, the lid, the vents and the USB-C opening are unchanged.

Intake (the fan's, then the case's as it was):
- fan, purpose: to cool the board, which gets hot in summer (given); a 40mm fan, bought already (given); the fan
  mounted on the case (given); the foot screws stay where they are (given); the board stays where it is (given);
- fan, what it carries: its own weight, about 20g, hung on its screws (assumed); a 40 x 40 x 10mm axial fan, its
  frame's holes on a 32mm square, a 38mm round bore (assumed: typical for a 40mm fan; a thicker 11 or 15mm one still
  fits: the fan-and-nuts-clear-of-the-board check says), run at 5V from the board or a supply the
  user has (assumed; the lead and its power are the user's);
- fan, plain or fancy: plain; no filter and no finger guard (assumed: the opening is at the back of a workbench,
  and a guard's bars across a 38mm opening are bridges; add a guard from the fan's box if it is within reach);
- fan, direction: an exhaust fan, blowing out through the end wall, drawing air in through the existing vents in
  the back wall above the board, so the air crosses the board (assumed; turn the fan over to blow in);
- fan, fixings: four M3 x 16 pan-head screws from outside through the wall and the fan, an M3 nut on the board
  side of each (assumed), the case's 2mm wall clamped between the screw heads and the fan: no thread in the printed
  wall, so the fan comes off again; the case's outside stays as the user gave it, the fan is inside (assumed).

The case as it was:
- purpose: hold a control board on the back of a workbench, screwed down so it cannot be knocked off, its USB-C
  power cable plugged in through the case (given);
- what it carries: the board, 80 x 55 x 1.6mm, M3 holes on a 72 x 47mm rectangle, its USB-C socket flush with one
  short edge (given); components up to 18mm tall (assumed);
- plain or fancy: plain (given);
- constraints: printed in PETG on a 0.4mm nozzle (given); the case 120 x 80 x 50mm closed (given); four mounting
  feet with screw holes for M4 screws into the bench (given: the feet; assumed: M4); the board on standoffs
  (given), held by M3 self-tapping screws, since it comes out rarely (assumed); a lid held by four M3 screws
  into heat-set inserts, so it comes off and goes back often (assumed).

Options considered for the fan (the two modelled and compared: `aicad compare --option "wall parts/fan_case.py"
--option "lid options/fan_on_lid.py"`, whose sheet is out/compare/compare.md):
- on the inside of the +x end wall, over a 38mm opening through the wall (chosen, parts/fan_case.py): 230.69g
  (the whole model, fan included), 4 parts, 28 checks passing, one lint, the opening's 8mm flat roof, allowed on
  its feature; the lid stays a plain lid, which comes off often (and carries no lead), the fan stays with the
  case, the air crosses the board from the back vents to the fan, the foot screws, the board and the outside
  are untouched;
- hung under the lid over the board, a 38mm hole in the lid plate (options/fan_on_lid.py): 230.10g, 4 parts, 11
  checks passing, but two warnings: load-across-layers (the fan hangs from its screws, pulling the lid
  plate's layers apart) and load-on-brace (the load pulls off its face: it hangs from the fixings); it also
  takes the fan's lead with the lid every time the lid comes off; the fan blows down onto the board's middle
  and the vents are its exit;
- on the outside of the wall (not modelled): adds 10mm past the case's 120mm at the end, between the feet, and
  over the end wall's outside; rejected, the case's outside is the user's;
- on the back wall, among the vents (not modelled): the same 45.5mm of cavity height for the round opening as the
  end wall, with the vents to give up; rejected, the end wall's end of the board is free of parts;
- a 32mm opening with a full 45deg point instead of the flat roof (not modelled): no allow(), but it passes
  about 71% of the fan's 38mm bore area (32 / 38 squared); rejected, the user wants the heat out; the allowed
  8mm flat is a bridge a printer spans (typical).

The case's other options, as they were:
- mounting: feet outside the case's footprint with vertical screw holes, or screws through the floor from
  inside: feet, so the case is screwed down with the lid on and the board in, and a screwdriver reaches each
  screw from above, clear of the walls;
- the board fixed by self-tapping screws into its standoffs or by heat-set inserts: self-tapping holes for a
  board taken out a few times (the housing-electronics rule); inserts for the lid, which comes off often;
- the socket's opening: a web or a counterbore: the socket is flush with the board's edge, 2.5mm behind the
  outside, so the plug's overmold counterbores the wall down to its mouth.

The fan convention (an exhaust fan on a printed case's wall):
- the fan is its own part (`Fan`, process "none", material "fan", a bought-in 40 x 40 x 10mm axial fan; the
  project's materials table gives its effective density), modelled as mounted (axis along x); its four holes on
  the standard 32mm square, the opening its 38mm bore;
- the fan sits against the inside of the +x end wall, 0.2mm over the floor (a param, `fan_lift`), centred on the
  case's width at 22.2mm above the bed; it is placed by the case's `fan_screws` pattern, `joint(case.fan_screws,
  fan.mount)`; its screws pass through the wall from outside (clearance holes from `clearance(M3)`: 3.7mm);
- the opening is the fan's bore, round below with 45deg sides rising to an 8mm flat (the cavity is 45.5mm high: a
  point on a 38mm round would be 26.9mm above its centre and would pass the rim); the flat is a bridge under
  10mm, allowed on the opening alone; 2.4mm of wall is left above it and the opening's lowest point is 1.2mm over
  the floor's top; 1.8mm of web is left between each screw hole and the opening;
- the fan's weight, about 20g, hangs on four M3 screws: `load="up"` on the fan's wall-side face (held against a
  wall, along its face) and `load="down"` on the case's inner end wall (the fan's weight on it, along it); the
  wall prints upright on the floor, the load runs down it as a column to the floor (no load-across-layers);
- fixings, bought in: 4 M3 x 16 pan-head screws and 4 M3 nuts for the fan; the nuts are inside, on the fan's
  board side, reached with the lid off.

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
screws (lid); 4 M4 screws into the bench; the 40 x 40 x 10mm fan (32mm hole pitch, 5V; its lead is the user's to
route to the board or a supply); 4 M3 x 16mm pan-head screws and 4 M3 nuts (fan).

    aicad build parts/fan_case.py"""
from math import sqrt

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
    """The bought-in 40mm axial fan, modelled as mounted on the case's end wall: axis along x, a face to the wall."""

    process = "none"
    material = "fan"
    size: Length = 40 * mm  # the frame's square (given: a 40mm fan)
    thick: Length = 10 * mm  # the frame's depth (assumed: the usual 10mm; an 11mm or 15mm one still fits)
    bore: Length = 38 * mm  # the frame's round opening (typical for a 40mm fan; check the fan's drawing)
    pitch: Length = 32 * mm  # the holes' square (typical for a 40mm fan; from no document: check the fan's drawing)
    hole_d: Length = 3.5 * mm  # the frame's own holes, for M3 (typical)
    bolt: Bolt = M3
    screw_len: Length = 16 * mm  # M3 x 16: the wall, the fan, a nut and a thread beyond it

    def build(self):
        self.frame = Box(self.thick, self.size, self.size)
        # on the wall-side face (n +x, u +y, v +z): the bore, and the four holes at the pattern's corners
        self.opening = Extrude(Sketch.circle(self.bore / 2).on(self.frame.right), self.thick, cut=True)
        self.holes = Holes(self.hole_d, at=four(self.pitch, self.pitch)).through(self.frame.right)
        self.port("mount", self.holes, face=self.frame.right, hardware=self.bolt)
        self.port("seat", self.frame.right, load="up")  # held against the wall: it hangs by its screws, along the face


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
    fan_size: Length = 40 * mm  # the fan's frame, from the Fan
    fan_bore: Length = 38 * mm
    fan_pitch: Length = 32 * mm
    fan_bolt: Bolt = M3
    fan_lift: Length = 0.2 * mm  # the fan's underside above the floor
    fan_flat: Length = 8 * mm  # the opening's flat roof: a bridge of 10mm or less (typical)
    wall_fan = True  # the fan on the +x end wall; an option without it puts the fan under the lid

    def boss_points(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return four(self.width - 2 * inset, self.depth - 2 * inset)

    def tap_hole(self):
        return self.screw.d - 0.25 * mm  # a self-tapping hole: the screw's size less 0.25mm (typical)

    def fan_z(self):
        """The fan's centre above the bed: the floor, the lift, half the frame."""
        return self.wall + self.fan_lift + self.fan_size / 2

    def fan_roof(self):
        """The opening's top above the fan's centre: the 45deg sides, tangent to the bore, cut off by the flat."""
        return self.fan_bore / 2 * sqrt(2) - self.fan_flat / 2

    def fan_opening(self):
        """The fan's bore, round below, 45deg sides above it up to a short flat: a round top this wide would sag."""
        r, a, top = self.fan_bore / 2, self.fan_bore / 2 / sqrt(2), self.fan_roof()
        return (Sketch.path(start=(-a, a)).arc_to((a, a), through=(0 * mm, -r)).line_to((self.fan_flat / 2, top))
                .line_to((-self.fan_flat / 2, top)).close())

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
        if self.wall_fan:
            # the fan on the inside of the +x end wall, clear of the board's end, the feet and the bosses: its bore
            # through the wall (n +x, u +y, v +z from outside), its four screws from outside through the wall
            inner = self.cavity.inner(self.body.right)  # n -x, u -y, v +z; offsets are from the outer face's centre
            fan_at = (0 * mm, self.fan_z() - self.height / 2)
            self.fan_hole = Extrude(self.fan_opening().on(self.body.right, offset=fan_at), self.wall + 1 * mm, cut=True)
            self.fan_holes = Holes(clearance(self.fan_bolt),
                                   at=[(u, v + self.fan_z() - self.height / 2)
                                       for u, v in four(self.fan_pitch, self.fan_pitch)]).through(inner)
            self.allow("potential-overhang", on=self.fan_hole,
                       reason="the opening's roof is a flat of fan_flat (8mm), a bridge under the 10mm a printer spans "
                              "(typical); a point would rise above the rim")
            self.port("fan_screws", self.fan_holes, hardware=self.fan_bolt)
            self.port("fan_wall", inner, load="down")  # the fan hangs by its screws: its weight, along the face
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
            yield check("the fan's opening roof leaves 2mm or more of wall under the rim",
                        self.height - (self.fan_z() + self.fan_roof()) >= 2 * mm)
            yield check("the fan's opening stays above the floor's top (its round bottom is not cut into the floor)",
                        self.fan_z() - self.fan_bore / 2 > self.wall)
            yield check("the fan's opening roof's flat is a bridge of 10mm or less (typical)",
                        self.fan_flat <= 10 * mm)
            yield check("a web of min_wall (1.2mm) or more is left between each fan screw hole and the opening",
                        (self.fan_pitch * sqrt(2) / 2 - self.fan_bore / 2 - clearance(self.fan_bolt) / 2) >= 1.2 * mm)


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
        self.fan = Fan()
        board_x = -self.width / 2 + self.wall + self.usb_gap + self.pcb.width / 2
        self.case = Case(width=self.width, depth=self.depth, height=self.height - self.lid_t, wall=self.wall,
                         standoff=self.standoff, boss_d=self.boss_d, hole_dx=self.pcb.hole_dx,
                         hole_dy=self.pcb.hole_dy, board_x=board_x, vent_x=board_x, fan_size=self.fan.size,
                         fan_bore=self.fan.bore, fan_pitch=self.fan.pitch, fan_bolt=self.fan.bolt)
        self.lid = Lid(width=self.width, depth=self.depth, thickness=self.lid_t, wall=self.wall, boss_d=self.boss_d)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # the rectangle fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        joint(self.case.fan_screws, self.fan.mount, turn=0 * deg)  # the square pattern fits at 0, 90, 180 or 270deg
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
        # the fan, on the +x end wall's inside
        yield no_interference(self.fan, self.case)
        yield no_interference(self.fan, self.pcb)
        yield no_interference(self.fan, self.lid)
        yield no_interference(self.fan, self.plug)
        yield check("the fan's underside is 0.1 to 0.5mm over the floor (typical): it drops in against the wall",
                    0.1 * mm <= self.case.fan_lift <= 0.5 * mm)  # measured: bbox(fan) starts 0.2mm over the floor
        board_end = -self.width / 2 + self.wall + self.usb_gap + self.pcb.width
        room = self.width / 2 - self.wall - board_end - self.fan.thick - self.fan.bolt.nut_h
        yield check("the fan and its nuts stand 5mm or more clear of the board's end (air and the lead; typical)",
                    room >= 5 * mm)
        yield check("the fan's M3 screws are long enough: the wall, the fan, a nut and 1mm of thread (typical)",
                    self.fan.screw_len >= self.wall + self.fan.thick + self.fan.bolt.nut_h + 1 * mm)
        boss_edge = self.depth / 2 - (self.wall + self.boss_d / 2 - 1.5 * mm) - self.boss_d / 2
        yield check("the fan clears the lid's corner bosses by 5mm or more (typical)",
                    boss_edge - self.fan.size / 2 >= 5 * mm)
        foot_x = self.width / 2 + self.case.foot_l / 2 - 2 * mm
        yield check("the bench screws stay where they were: 136 x 66mm apart (given: the screws are in the bench)",
                    abs(2 * foot_x - 136 * mm) < 0.01 * mm and abs(self.depth - self.case.foot_w - 66 * mm) < 0.01 * mm)
        yield check("the board stays where it was: its centre 17.5mm toward the socket end (given)",
                    abs(board_end - self.pcb.width / 2 - (-17.5 * mm)) < 0.01 * mm)


__main_part__ = FanCase
