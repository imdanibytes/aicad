"""A printed case for a Raspberry Pi 4 Model B, for a shelf: the Pi stays in it, shut, and every cable it
needs plugs in from outside.

Intake (the user's words: "A case for my Raspberry Pi 4. I need to plug in the USB-C power, both micro-HDMI,
the four USB ports and the network cable with the case shut, and get the microSD card out without opening
it. It'll sit on a shelf running all day, so it has to stay cool. I'd like to open it with a screwdriver if
I need to."):
- purpose: house a Raspberry Pi 4 Model B on a shelf, running all day (given);
- what it carries: the board and its own weight, 16mm of components above it (the USB stack, the Ethernet
  jack, the GPIO header), the connectors' cables plugging in (given: the board; assumed: its dimensions);
- what must reach the outside, with the lid on: USB-C power, two micro-HDMI, four USB-A (two stacked
  pairs), Ethernet, and the microSD card (given). Not asked for, so closed (assumed): the 3.5mm audio
  jack, the GPIO header, the camera and display connectors, the LEDs;
- cooling: it stays cool by vents, passive, no fan (given: "stay cool"; assumed: passive, a fan was not
  asked for): intake slots low in the back wall under the board, exhaust slots in the lid over the SoC;
- opening: with a screwdriver (given): four M2.5 screws into M2.5 heat-set inserts, so it opens again and
  again (assumed: inserts, not self-tapping holes);
- plain or fancy: plain, square (assumed);
- process, material: FDM, PETG, a 0.4mm nozzle, a 220 x 220 x 250mm bed (given: fdm and PETG; assumed: the
  nozzle and the bed, see project.toml);
- the board: 85 x 56mm, 1.4mm thick, four 2.7mm holes on a 58 x 49mm rectangle, its connectors where
  pi_board.py says (assumed: from the official mechanical drawing as I remember it; the catalog has no
  Raspberry Pi, and only USB_C of its connectors. The micro-HDMI, USB-A, RJ45 and microSD plug envelopes
  are my own `Connector(...)` typical figures);
- sits flat on a shelf, no feet, no wall mount (assumed).

Bill of materials (named, not modelled): 4 x M2.5 heat-set inserts (M2_5_HEATSET), 4 x M2.5 x 32 pan-head
screws (3.5mm into an insert 4mm long; a 35mm screw is cut to 32), the Raspberry Pi 4 Model B, its cables.

The convention (housing-electronics, fitting-parts, designing-for-fdm), each piece sized from the board:
- the board is its own part (FR4, bought in), on four 5mm standoffs at its own 58 x 49mm holes, each with a
  heat-set insert and a 1mm fillet at its root; its weight rests on the standoff tops (`load="down"`, the
  hole pattern takes none);
- it is placed by its connector sides: the USB and Ethernet fronts stand 2mm out of the board's end, so the
  wall is thinned from inside round each stack to a 1.2mm web and the mouths sit 1.2mm from the outside
  (a gap() checks it); the USB-C and micro-HDMI sockets are flush with the board's long edge, 1.5mm from the wall,
  so their plugs' counterbores run from outside down to the mouth; the microSD socket is under the board
  at the other end, flush with its edge, and a finger-sized counterbore (13.6mm wide, 3.2mm deep) reaches the
  card: the socket is push-push, so a push with a fingertip or a pen releases the card and it is taken out
  by its edge (the card's travel, about 2mm out of the socket, is assumed and is not modelled);
- every opening is cut by its plug's envelope (`Plug`, `Cut(self.case, by=plug)`), with a 45deg point on its
  roof, so no opening has a flat roof that would print as a bridge;
- the lid has a lip 0.3mm inside the wall and four posts that come down on the board's own mounting
  holes (0.3mm clear of the board), so the four screws go through the lid, the posts and the board's
  holes into the standoffs' inserts: one set of screws holds the lid and the board. The lid's seat is
  a closure and needs no `load=`;
- passive vents, both ends of the air path: pointed slots 2mm wide on a 4mm pitch low in the back wall (the
  intake, under and beside the board), 2mm slots on a 4mm pitch in the lid over the SoC (the exhaust).

Printing: the case prints floor on the bed (the biggest flat face, no support; its walls are upright and
its openings have 45deg points), the lid plate down (lip and posts up), each with a 0.4mm chamfer round the
bed face's edges. No part carries a load across its layers: the board's weight is a few grams through the
standoffs, along the layers.

Options (the corner-boss lid is modelled in options/pi_case_bosses.py; `aicad compare parts/pi_case.py
--option "bosses options/pi_case_bosses.py" --root .` gives the numbers below):
- A. lid posts on the board's own holes (chosen);
- B. lid screws in corner bosses, the common design (modelled in options/pi_case_bosses.py): the bosses need
  a 6.5mm gap round the board's end to clear its corners, so only the two corners at the SD end can have
  one (the sockets fill the other three sides), and the microSD card sits 8.5mm behind the outside;
- C. snap-fit lid (not modelled): the user asked for a screwdriver;
- D. a two-shell split at the board's height (not modelled): every opening would straddle the seam.
Compare: A is 91.4 x 64.5 x 35.5mm, 94.3g, 32/32 checks, four screws at the board's own holes, the microSD
card's mouth 3.2mm behind the outside; B is 96.7 x 64.5 x 35.5mm, 96.4g, 31/31 checks, two screws (SD end only),
the card's mouth 8.5mm behind the outside (a finger cannot reach it: it needs the 15mm counterbore).
Chosen: A, smaller, lighter, four screws, and the card within a fingertip's reach.
"""
from aicad import (M2_5, M2_5_HEATSET, USB_C, Assembly, Box, Bolt, Chamfer, Cut, Fillet, Cylinder, Datum, Extrude, Holes,
                   Insert, Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint,
                   min_wall, mm, no_interference)
from aicad.kits.electronics import Plug
from parts.pi_board import (HOLE_DX, HOLE_DY, LENGTH, MICRO_HDMI, MICRO_SD, RIGHT_SOCKETS, RJ45, USB_A_STACK, WIDTH,
                            PiBoard)

SCREW_LENGTH = 32 * mm  # M2.5 x 32 pan head (a 35 cut to length)


def pointed(width, height):
    """A width x height rectangle about the origin with a full 45deg pointed top (half the width high),
    which prints without support in an upright wall (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w))
            .line_to((-w, h)).close())


class Case(Part):
    """An open box, floor on the bed, the board's standoffs on its floor. Its right wall is thinned from
    inside round each socket that stands out into it; the plugs' counterbores cut the openings later."""

    width: Length = 91.4 * mm
    depth: Length = 64.5 * mm
    height: Length = 33.5 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of a USB or Ethernet socket: three perimeters
    standoff: Length = 5 * mm  # the board's height above the floor
    boss_d: Length = 7 * mm  # standoff diameter: 1.75mm of wall round the 3.5mm insert hole
    board_top: Length = 8.4 * mm  # the board's top face above the bed
    pattern_x: Length = 0 * mm  # the board's hole pattern's centre, from the case's centre
    pattern_y: Length = 0 * mm
    insert: Insert = M2_5_HEATSET
    vent_n: int = 20
    vent_h: Length = 8 * mm
    vent_z: Length = 7 * mm  # the slots' middle above the bed
    bosses = False  # the option's corner bosses (options/pi_case_bosses.py)

    def holes_at(self):
        return [(self.pattern_x + i * HOLE_DX / 2, self.pattern_y + j * HOLE_DY / 2) for i in (-1, 1) for j in (-1, 1)]

    def bosses_at(self):
        """The option's two corner bosses at the SD end: 1.5mm into both walls (no crevice)."""
        x = -self.width / 2 + self.wall + self.boss_d / 2 - 1.5 * mm
        y = self.depth / 2 - self.wall - self.boss_d / 2 + 1.5 * mm
        return [(x, -y), (x, y)]

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.body.bottom)  # against the first layer's flare
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(self.holes_at())
        self.standoff_roots = Fillet(1 * mm, edges_between=(floor, self.standoffs.side))  # the load path's corner
        d, length = insert_hole(self.insert)
        self.inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper: displaced plastic
        if self.bosses:
            self.corner_bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
            self.boss_inserts = Holes(d, length + 1 * mm).through(self.corner_bosses.top)
        # the right wall thinned from inside round each socket that stands out into it, to a web, pointed like
        # the opening the plug cuts through what is left. Inside the right wall: n -x, u -y, v +z.
        for name, y, w, h, _ in RIGHT_SOCKETS:
            u = -(self.pattern_y + (y - 28) * mm)
            zc = self.board_top + h * mm / 2
            self.add(f"recess_{name}", Extrude(
                pointed(w * mm + 1 * mm, h * mm + 1 * mm).on(
                    self.cavity.inner(self.body.right), offset=(u, zc - (self.wall + self.height) / 2)),
                self.wall - self.web, cut=True))
        # intake vents in the back wall, under and beside the board: pointed slots 2mm wide on a 4mm pitch, cut from
        # outside (outside the back wall: n +y, u -x, v +z), overshooting 1mm into the cavity
        self.vents = Extrude(
            pointed(2 * mm, self.vent_h).on(self.body.back, offset=(0 * mm, self.vent_z - self.height / 2))
            .at_each(grid(self.vent_n, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.port("board", self.inserts, hardware=self.insert)
        self.port("seat", self.standoffs.top, load="down")  # the board's weight rests on the standoff tops
        # the rim's plane: a Datum at the case's own centre (the rim face's centroid moves with any boss that
        # reaches it), the lid seats on it
        self.rim_plane = Datum.offset(self.origin, self.height)
        self.port("rim", self.rim_plane)
        self.port("outside_front", self.body.front)
        self.port("outside_right", self.body.right)
        self.port("outside_left", self.body.left)
        # the inner walls the board and the lid's lip clear
        self.port("inside_front", self.cavity.inner(self.body.front))
        self.port("inside_back", self.cavity.inner(self.body.back))
        self.port("inside_left", self.cavity.inner(self.body.left))
        self.port("inside_right", self.cavity.inner(self.body.right))

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor (typical)",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("a boss round an M2.5 insert keeps about 2mm of wall: 7 to 7.5mm across (typical)",
                    self.boss_d >= 7 * mm)


class Lid(Part):
    """A plate with a lip that drops inside the case wall and four posts that come down on the board's mounting
    holes; printed plate down. Modelled plate down, lip and posts up (the joint turns it over)."""

    width: Length = 91.4 * mm
    depth: Length = 64.5 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    post_d: Length = 6 * mm
    post_len: Length = 24.8 * mm  # lid underside to 0.3mm above the board
    boss_d: Length = 7 * mm
    pattern_x: Length = 0 * mm  # the hole pattern's centre in the case's axes
    pattern_y: Length = 0 * mm
    bolt: Bolt = M2_5
    vent_n: int = 12
    vent_l: Length = 30 * mm
    bosses = False  # the option: screws at the two corners of the SD end, no posts

    def screws_at(self):
        """The holes' (u, v) on the plate's bottom face: u is the case's own +x once the lid is turned over."""
        if self.bosses:
            x = -self.width / 2 + self.wall + self.boss_d / 2 - 1.5 * mm
            y = self.depth / 2 - self.wall - self.boss_d / 2 + 1.5 * mm
            return [(x, -y), (x, y)]
        return [(self.pattern_x + i * HOLE_DX / 2, self.pattern_y + j * HOLE_DY / 2)
                for i in (-1, 1) for j in (-1, 1)]

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.bottom)  # against the first layer's flare
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        if not self.bosses:
            # on the plate's top u is +x, the lid's own axes: mirrored from the case's, which it is turned over into
            posts = [(-x, y) for x, y in self.screws_at()]
            self.posts = Cylinder(self.post_d / 2, self.post_len).on(self.plate.top).at_each(posts)
        if self.bosses:
            # the lip clears the corner bosses (on the lip's top u is +x, the lid's own: mirrored)
            self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(
                [(-x, y) for x, y in self.screws_at()]), self.lip_depth, cut=True)
        self.screws = Holes(clearance(self.bolt), at=self.screws_at()).through(self.plate.bottom)
        # exhaust vents over the SoC: 2mm slots on a 4mm pitch, straight through the plate (a vertical hole prints)
        self.vents = Extrude(Sketch.rect(2 * mm, self.vent_l).on(self.plate.bottom)
                             .at_each(grid(self.vent_n, 1, 4 * mm, 0 * mm)), self.thickness, cut=True)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the lip and posts split plate.top: seat on a datum
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        # the lip's outer face that lands against the case's front wall: the joint turns the lid over about y,
        # so its y faces keep their sides (its x faces swap)
        self.port("lip_front", self.lip.front)

    def checks(self):
        yield min_wall()
        yield check("a post's wall round the screw's clearance hole is min_wall or more",
                    self.bosses or (self.post_d - clearance(self.bolt)) / 2 >= 1.2 * mm)


class PiCase(Assembly):
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of a USB or Ethernet socket: the project's min_wall
    gap_left: Length = 1.2 * mm  # the board's SD end to the inner wall
    gap_front: Length = 1.5 * mm  # the USB-C, micro-HDMI edge to the inner wall
    gap_back: Length = 3 * mm  # the GPIO edge to the inner wall
    standoff: Length = 5 * mm
    height: Length = 33.5 * mm
    case_class = Case
    lid_class = Lid

    def build(self):
        self.pcb = PiBoard()
        self.gap_right = self.web + self.pcb.overhang - self.wall  # the sockets' mouths come to the web
        width = LENGTH + self.gap_left + self.gap_right + 2 * self.wall
        depth = WIDTH + self.gap_front + self.gap_back + 2 * self.wall
        board_top = self.wall + self.standoff + self.pcb.thickness
        x_l = -width / 2 + self.wall + self.gap_left  # the board's SD end, in the case's axes
        y_f = -depth / 2 + self.wall + self.gap_front  # its USB-C edge
        pattern_x, pattern_y = x_l + 32.5 * mm, y_f + 28 * mm  # the holes' pattern's centre
        self.case = self.case_class(width=width, depth=depth, height=self.height, wall=self.wall, web=self.web,
                                    standoff=self.standoff, board_top=board_top, pattern_x=pattern_x,
                                    pattern_y=pattern_y)
        self.lid = self.lid_class(width=width, depth=depth, wall=self.wall, post_len=self.height - board_top - 0.3 * mm,
                                  pattern_x=pattern_x, pattern_y=pattern_y)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # the Pi's holes are symmetric: the SD end at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round each plug's tip and moulding, each side
        # one plug envelope per connector, jointed on the board's port and cut from the case; every roof is a full
        # 45deg point, and every counterbore runs from outside down to the mouth
        self.plug_usbc = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                              counterbore=USB_C.tip_length)
        joint(self.pcb.usbc, self.plug_usbc.tip)
        self.cut_usbc = Cut(self.case, by=self.plug_usbc)
        self.plugs = [self.plug_usbc]
        for name, c in (("hdmi0", MICRO_HDMI), ("hdmi1", MICRO_HDMI), ("usb2", USB_A_STACK), ("usb3", USB_A_STACK),
                        ("eth", RJ45), ("sd", MICRO_SD)):
            plug = self.add(f"plug_{name}", Plug(connector=c, clearance=clear, point=c.tip_w / 2 + clear,
                                                counterbore=c.tip_length))
            joint(getattr(self.pcb, name), plug.tip)
            self.add(f"cut_{name}", Cut(self.case, by=plug))
            self.plugs.append(plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid, its lip and posts clear the components' envelopes
        for plug in self.plugs:
            yield no_interference(self.lid, plug)  # and every plug's envelope, its pointed roof included
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        # the board drops in with 0.5mm or more to every inner wall
        for edge, wall_ in (("edge_left", "inside_left"), ("edge_front", "inside_front"),
                            ("edge_back", "inside_back"), ("edge_right", "inside_right")):
            yield gap(getattr(self.pcb, edge), getattr(self.case, wall_), at_least=0.5 * mm,
                      name=f"the board's {edge[5:]} edge is 0.5mm or more from the inner wall (typical)")
        # the stacks' and the Ethernet jack's mouths: within about 1mm of the outside, or at a min_wall web
        for name in ("usb2", "usb3", "eth"):
            yield gap(getattr(self.pcb, f"{name}_face"), self.case.outside_right,
                      at_most=max(USB_C.max_recess, self.web) + 0.1 * mm,
                      name=f"the {name} socket's mouth within about 1mm of the outside (max_recess, typical) "
                           "or at a min_wall web (1.2mm; 1.3mm to the opening's rim at a corner)")
        # the flush sockets are deeper behind the wall: each plug's counterbore runs from outside down to its mouth
        for name, plug, outside in (("usbc", self.plug_usbc, self.case.outside_front),
                                    ("hdmi0", self.plug_hdmi0, self.case.outside_front),
                                    ("hdmi1", self.plug_hdmi1, self.case.outside_front),
                                    ("sd", self.plug_sd, self.case.outside_left)):
            yield gap(getattr(self.pcb, f"{name}_face"), outside, at_most=plug.counterbore,
                      name=f"the {name} counterbore reaches the socket's mouth")
        # every roof is a full point: its apex stays under the rim
        for name, c, h in (("usb2", USB_A_STACK, 15.6), ("usb3", USB_A_STACK, 15.6), ("eth", RJ45, 13.5)):
            apex = (self.wall + self.standoff + self.pcb.thickness + h * mm / 2
                    + (c.overmold_h + 2 * 0.3 * mm) / 2 + (c.overmold_w + 2 * 0.3 * mm) / 2)
            yield check(f"the {name} opening's 45deg point ends 1.5mm or more under the rim", apex <= self.height - 1.5 * mm)
        if not self.case.bosses:
            # the screw: lid, post, 0.3mm to the board, board, then into the insert
            reach = self.lid.thickness + self.lid.post_len + 0.3 * mm + self.pcb.thickness
            engaged = SCREW_LENGTH - reach
            yield check("an M2.5 x 32 screw engages the insert 3mm or more and stays above its hole's floor (typical)",
                        3 * mm <= engaged <= self.case.insert.depth + 1 * mm)
        # cooling: air in low under the board, out high through the lid; free areas typical for a ~7W board
        intake = self.case.vent_n * 2 * (self.case.vent_h / mm + 1)  # mm2: the slots and their 1mm points
        exhaust = self.lid.vent_n * 2 * (self.lid.vent_l / mm)
        yield check("passive cooling: intake slots at least 3cm2 and exhaust slots at least 6cm2 (typical, assumed)",
                    intake >= 300 and exhaust >= 600)


__main_part__ = PiCase
