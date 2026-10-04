"""A printed case for a Raspberry Pi 4 Model B, shut with screws, with every cable reaching its socket from outside.

Intake (given = the user's words or the brief; assumed = my conventional answer):
- purpose: a case for a Raspberry Pi 4 Model B that sits on a shelf running all day (given);
- what it carries: the Pi, about 46g, on four standoffs; the case itself rests on its floor on the shelf, nothing is
  hung from it (assumed);
- openings with the case shut: the USB-C power socket, both micro-HDMI sockets, all four USB-A sockets and the
  network (RJ45) socket take their plugs from outside (given); the microSD card comes out without opening the case
  (given);
- it must stay cool: it has vents, the case is not sealed (given: "stay cool"; how: assumed, see Cooling);
- opens with a screwdriver: the lid is held by M2.5 screws into heat-set inserts in bosses (given: "screwdriver";
  M2.5 and the inserts assumed: the board's own screws are M2.5 too, so one screw size);
- plain or fancy: plain, a rectangular box and a lid (assumed);
- not asked for, so closed: the 3.5mm audio jack, the camera and display ribbon connectors, the GPIO header and the
  PoE header have no opening (assumed);
- process and material: FDM, PETG (given: the brief); a 0.4mm nozzle, a 220 x 220 x 250mm bed, 4mm-long M2.5
  heat-set inserts (assumed);
- it sits flat on a shelf, nothing is mounted on it, no wall mount (assumed).

The board (the Raspberry Pi 4 Model B mechanical drawing, from memory, so assumed: check them against the
datasheet before printing): 85 x 56mm, 1.4mm thick, four 2.7mm holes on a 58 x 49mm rectangle 3.5mm in from the left
and front edges; USB-C 11.2, micro-HDMI 26.0 and 39.5, audio jack 53.5mm from the left edge along the front long
edge; Ethernet 10.25, USB 29.0 and 47.0mm from the front edge on the right short edge; the sockets stand out past the
board's edge 2mm on the front and 3mm on the right (the quoted 88 x 58mm overall size); a USB stack is 13.1 wide and
15.6mm tall (its two ports centred 3.9 and 11.7mm above the board), the Ethernet jack 16 x 13.5mm; the microSD slot
is under the board at the left edge, a card 15 x 11 x 1mm sticking out 2.5mm; the GPIO header, the tallest part away
from the sockets, is 8.5mm (a 9mm envelope).

Bill of materials (bought in):
- 1 x Raspberry Pi 4 Model B (fr4, no process);
- 4 x M2.5 heat-set inserts (the board's standoffs) and 3 x M2.5 heat-set inserts (the lid's bosses), 4mm long;
- 4 x M2.5 x 6mm pan-head screws for the board (through its holes into the standoffs' inserts);
- 3 x M2.5 x 8mm countersunk screws for the lid (into the bosses' inserts).

Options considered:
- A. a lid screwed down with M2.5 screws into inserts in bosses (chosen: the user wants a screwdriver; it holds firmly
  and opens often without wearing the plastic);
- B. a lid held by snaps (rejected: it opens with a fingernail or a lever, not the screwdriver the user named, and a
  snap on a lid this long fatigues);
- C. a lid screwed from underneath into the board's own four standoffs, with long posts (rejected: a post from the
  lid down to the standoffs is 25mm of unsupported plastic, and the board must come out to open it).
- For the socket pockets, D: each pocket runs from just under the socket up through the rim (chosen, this file) or
  E: each pocket is pointed over its socket (options/pi_case_pointed.py, kept out of parts/). `aicad compare
  parts/pi_case.py --option "pointed options/pi_case_pointed.py"`: both 97.95 x 67.95 x 33.45mm, 27/27 checks, no
  differences in parts, params or joints; D 152.161g, E 152.915g (E keeps 0.75g more plastic). D chosen: it needs no
  roof, and E's USB-stack pockets (apex 31.5mm) would cross the rim (30.45mm) and leave a 2.2mm-wide notch.

The convention (housing-electronics, fitting-parts, designing-for-fdm):
- the board is its own part, fr4, on four 5mm standoffs on its own hole pattern with heat-set inserts, screwed through
  its own holes; its weight is stated where it sits on them: the standoff tops `load="down"` (the card hangs
  from the underside, so a port there would be obstructed);
- the board is placed by its sockets: the front (y-) and right (x+) edges. A socket stands out past the board's edge,
  and the wall is thinned from inside to a 1.2mm web in front of it (`min_wall`, three perimeters), so every mouth
  is 1.2mm from the outside and a plug seats: a `gap()` checks each, and `aicad measure parts/pi_case.py
  "distance(pi_case.pcb.usbc_face, pi_case.case.outside_front)"` measures it. The thinning is a pocket on the wall's
  inside, from just under the socket up through the rim, so it has no roof;
- every opening is cut by the plug that goes in it (`Plug`, `Cut(case, by=plug)`), with a 45deg point so it prints
  without support: USB-C from the catalog; micro-HDMI, a pair of USB-A plugs one over the other (one slot for each
  stack of two ports) and RJ45 are my own `Connector`s from typical plug sizes (assumed);
- the microSD card's window is a pointed opening in the left wall, the card's width plus a finger's room (3mm);
- cooling: 18 pointed 2mm slots on 2mm webs in the back wall (the GPIO side, 6.75mm from the board) and 7 slots in
  the lid over the processor, 34 x 2mm: about 780mm2 of opening, cool air in low and warm air out of the lid;
- three lid screws: the bosses sit in the three corners that have room (left front, left back, right back). The
  fourth corner, right front, is the Ethernet and front-connector corner: the board's sockets stand there, so the lid
  is located there by its lip alone (the lip drops inside the wall, so the corner cannot lift off the other three);
- printing: the case prints open side up, floor on the bed (the largest flat face, no support), with a 0.5mm chamfer
  on its bottom edge; the lid prints outside face down on the bed (a flat plate, its lip standing up, the screw
  holes countersunk at 45deg, which a cone prints without support), chamfered the same way. Nothing bends, hooks or
  flexes: the load is the Pi's weight down through the standoffs into the floor and the case's own weight on the
  shelf, along the layers. Every wall is 2mm except the 1.2mm webs in front of the sockets (three perimeters);
- not modelled: the heat itself (PETG softens near 80C; a Pi 4 case runs at about 50C in this airflow, typical), the
  cable strain on the sockets (the board is screwed down at its four holes), the screws' threads.
"""
from aicad import (M2_5, M2_5_HEATSET, USB_C, Assembly, Bolt, Box, Chamfer, Connector, Cut, Cylinder, Datum, Extrude,
                   Fillet, Holes, Insert, Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint,
                   min_wall, mm, no_interference)
from aicad.kits.electronics import Plug

# Connectors the catalog lacks: typical plug sizes (assumed), sockets from the Pi's drawing.
HDMI_D = Connector(name="HDMI_D", socket_w=6.5 * mm, socket_h=2.8 * mm, tip_w=5.83 * mm, tip_h=2.2 * mm,
                   tip_length=5 * mm, overmold_w=10.5 * mm, overmold_h=6.5 * mm, overmold_length=20 * mm,
                   max_recess=1 * mm)
RJ45 = Connector(name="RJ45", socket_w=16 * mm, socket_h=13.5 * mm, tip_w=11.7 * mm, tip_h=8.1 * mm,
                 tip_length=14 * mm, overmold_w=14.5 * mm, overmold_h=14 * mm, overmold_length=30 * mm,
                 max_recess=1 * mm)
# Two USB-A plugs, one over the other: a stack's two ports are one slot in the wall.
USB_A_PAIR = Connector(name="USB_A_PAIR", socket_w=13.1 * mm, socket_h=15.6 * mm, tip_w=12.0 * mm, tip_h=12.3 * mm,
                       tip_length=12 * mm, overmold_w=16 * mm, overmold_h=16.5 * mm, overmold_length=30 * mm,
                       max_recess=1 * mm)

# The Raspberry Pi 4 Model B (assumed from the mechanical drawing): the board's own size and holes.
PI_W, PI_D, PI_T = 85 * mm, 56 * mm, 1.4 * mm
HOLE_D, HOLE_DX, HOLE_DY, HOLE_EDGE = 2.7 * mm, 58 * mm, 49 * mm, 3.5 * mm
# The front long edge, y = 0 of the drawing: (name, x from the left edge, width, height, depth, mouth height).
FRONT_ROW = [
    ("usbc", 11.2 * mm, 8.94 * mm, 3.26 * mm, 7.35 * mm, 1.63 * mm),
    ("hdmi0", 26.0 * mm, 7.0 * mm, 3.0 * mm, 6.0 * mm, 1.5 * mm),
    ("hdmi1", 39.5 * mm, 7.0 * mm, 3.0 * mm, 6.0 * mm, 1.5 * mm),
    ("audio", 53.5 * mm, 7.0 * mm, 6.0 * mm, 12.0 * mm, 3.0 * mm),  # closed: no opening, only room for it
]
# The right short edge: (name, y from the front edge, width, height, depth, mouth height).
RIGHT_ROW = [
    ("eth", 10.25 * mm, 16.0 * mm, 13.5 * mm, 21.2 * mm, 6.75 * mm),
    ("usb3", 29.0 * mm, 13.1 * mm, 15.6 * mm, 17.4 * mm, 7.8 * mm),  # the pair's middle: ports at 3.9 and 11.7
    ("usb2", 47.0 * mm, 13.1 * mm, 15.6 * mm, 17.4 * mm, 7.8 * mm),
]
CARD_W, CARD_T, CARD_L, CARD_OUT = 11 * mm, 1 * mm, 15 * mm, 2.5 * mm  # a microSD card, and how far it sticks out
HOLE_CX = HOLE_EDGE + HOLE_DX / 2 - PI_W / 2  # the hole pattern's centre from the board's centre: -10mm


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top (a flat top is a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def pattern(cx, cy, dx, dy):
    """The four corners of a dx x dy rectangle about (cx, cy)."""
    return [(cx + u * dx / 2, cy + v * dy / 2) for u in (-1, 1) for v in (-1, 1)]


class PiBoard(Part):
    """The Raspberry Pi 4 Model B: bought in. Its front long edge is -y, its Ethernet and USB edge +x."""

    process = "none"
    material = "fr4"
    width: Length = PI_W
    depth: Length = PI_D
    thickness: Length = PI_T
    front_overhang: Length = 2 * mm  # the front sockets' mouths past the board's edge (assumed)
    right_overhang: Length = 3 * mm  # the Ethernet and USB mouths past the board's edge (assumed)
    parts_h: Length = 9 * mm  # the GPIO header and the chips, away from the sockets

    def build(self):
        w, d, t = self.width, self.depth, self.thickness
        self.board = Box(w, d, t)
        self.top = Datum.offset(self.origin, t)  # the top face is split by the sockets: place them on a datum
        # its own holes, their real size (no printing allowance), drilled from the underside, which the sockets do
        # not split (u -x, v +y from its centre)
        self.holes = Holes(HOLE_D, at=pattern(-HOLE_CX, 0 * mm, HOLE_DX, HOLE_DY)).through(self.board.bottom)
        self.components = Box(64 * mm, 48 * mm, self.parts_h).on(self.top, offset=(-10.5 * mm, 0 * mm))
        for name, x, sw, sh, depth, zc in FRONT_ROW:  # the sockets, standing out past the front edge
            ym = -d / 2 - self.front_overhang
            body = self.add(f"{name}_body", Box(sw, depth, sh).on(self.top, offset=(x - w / 2, ym + depth / 2)))
            if name != "audio":
                mouth = self.add(f"{name}_mouth", Datum.frame(at=(x - w / 2, ym, t + zc), normal="-y"))
                self.port(name, mouth, hardware=USB_C if name == "usbc" else HDMI_D)
                self.port(f"{name}_face", body.front)  # the mouth's face, for gap() to the case's outside
        for name, y, sw, sh, depth, zc in RIGHT_ROW:  # the jacks, standing out past the right edge
            xm = w / 2 + self.right_overhang
            body = self.add(f"{name}_body", Box(depth, sw, sh).on(self.top, offset=(xm - depth / 2, y - d / 2)))
            mouth = self.add(f"{name}_mouth", Datum.frame(at=(xm, y - d / 2, t + zc), normal="+x"))
            self.port(name, mouth, hardware=RJ45 if name == "eth" else USB_A_PAIR)
            self.port(f"{name}_face", body.right)
        # under the board at the left edge: the card's socket and the card, sticking out CARD_OUT past the edge
        # (the underside: u -x, v +y from its centre)
        card_x = -w / 2 - CARD_OUT + CARD_L / 2
        self.card = Box(CARD_L, CARD_W, CARD_T).on(self.board.bottom, offset=(-card_x, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=M2_5)


def screw_points(width, depth, wall, boss_d):
    """The lid screws in the case's axes from its centre: the three corners with room (left front, left back, right
    back). A boss's centre is boss_d/2 - 1.5mm inside the inner wall: it overlaps the wall by 1.5mm, no crevice."""
    inset = wall + boss_d / 2 - 1.5 * mm
    return [(-width / 2 + inset, -depth / 2 + inset), (-width / 2 + inset, depth / 2 - inset),
            (width / 2 - inset, depth / 2 - inset)]


class Case(Part):
    """An open box printed floor down: standoffs on the Pi's pattern, bosses for the lid, a pocket behind each
    socket, the openings' vents and the card window."""

    process = "fdm"
    material = "petg"
    width: Length = 98 * mm
    depth: Length = 68 * mm
    height: Length = 30.5 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of a socket
    standoff: Length = 5 * mm
    standoff_d: Length = 7.5 * mm  # 2mm of wall round an M2.5 insert's 3.5mm hole
    boss_d: Length = 7.5 * mm
    board_x: Length = 0 * mm  # the board's centre from the case's centre
    board_y: Length = 0 * mm
    board_t: Length = 1.4 * mm
    finger: Length = 3 * mm  # the card window's room for a finger, beyond the card's width
    window_h: Length = 5 * mm  # the card window's straight part, centred on the card, under its 45deg point
    insert: Insert = M2_5_HEATSET

    def screws(self):
        return screw_points(self.width, self.depth, self.wall, self.boss_d)

    def pockets(self, board_top):
        """The wall thinned to its web behind each socket: a pocket from just under the socket's bottom up through
        the rim, so it needs no roof (housing-electronics: a socket standing out past the board's edge)."""
        z_low = board_top - 0.5 * mm
        pocket_h = self.height + 1 * mm - z_low  # overshoots the rim
        v = z_low + pocket_h / 2 - (self.wall + self.height) / 2  # from the inner face's centre
        front = self.cavity.inner(self.body.front)  # n +y, u -x, v +z
        for name, x, sw, *_ in FRONT_ROW:
            xc = self.board_x - PI_W / 2 + x
            self.add(f"pocket_{name}", Extrude(Sketch.rect(sw + 1 * mm, pocket_h).on(front, offset=(-xc, v)),
                                               self.wall - self.web, cut=True))
        right = self.cavity.inner(self.body.right)  # n -x, u -y, v +z
        for name, y, sw, *_ in RIGHT_ROW:
            yc = self.board_y - PI_D / 2 + y
            self.add(f"pocket_{name}", Extrude(Sketch.rect(sw + 1 * mm, pocket_h).on(right, offset=(-yc, v)),
                                               self.wall - self.web, cut=True))

    def build(self):
        H, wall = self.height, self.wall
        self.body = Box(self.width, self.depth, H)
        self.cavity = Shell(self.body.top, wall)
        self.bed = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # the first layer's flare
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            pattern(self.board_x + HOLE_CX, self.board_y, HOLE_DX, HOLE_DY))
        self.standoff_roots = Fillet(1 * mm, edges_between=(floor, self.standoffs.side))  # the board's screws pull here
        self.bosses = Cylinder(self.boss_d / 2, H - wall).on(floor).at_each(self.screws())
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper: displaced plastic
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        board_top = wall + self.standoff + self.board_t
        self.pockets(board_top)
        # the card window in the left wall (outside: n -x, u -y, v +z): the card's width and a finger, pointed
        card_z = wall + self.standoff - CARD_T / 2  # the card hangs from the board's underside
        self.card_window = Extrude(
            pointed(CARD_W + self.finger, self.window_h).on(self.body.left, offset=(-self.board_y, card_z - H / 2)),
            wall + 1 * mm, cut=True)
        # vents in the back wall (outside: n +y, u -x, v +z), above the board: 2mm pointed slots on a 4mm pitch
        self.vents = Extrude(pointed(2 * mm, 8 * mm).on(self.body.back, offset=(0 * mm, 14 * mm - H / 2))
                             .at_each(grid(18, 1, 4 * mm, 0 * mm)), wall + 1 * mm, cut=True)
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("standoff_tops", self.standoffs.top, load="down")  # the board's weight on them
        self.port("foot", self.body.bottom, load="up")  # the shelf holds the case up
        self.allow("load-across-layers", on=self.foot,
                   reason="the foot is the bed face: the shelf's push presses the case's floor up into its own layers "
                          "(compression, a column standing on the bed), it does not pull layers apart")
        # the rim, as a datum at the case's centre: the three bosses make the rim face's own centre lopsided
        self.rim_plane = Datum.offset(self.origin, H)
        self.port("rim", self.rim_plane)
        self.port("outside_front", self.body.front)  # the outer faces the sockets' mouths are measured to
        self.port("outside_right", self.body.right)
        for side in ("front", "back", "left", "right"):  # the inner walls the lid's lip clears
            self.port(f"inside_{side}", self.cavity.inner(getattr(self.body, side)))

    def checks(self):
        yield min_wall()
        yield check("the board insert holes stay blind over the floor",
                    self.standoff >= self.insert.depth + 1 * mm)
        yield check("about 2mm of wall round each M2.5 insert's hole (7 to 7.5mm boss, typical)",
                    min(self.standoff_d, self.boss_d) - self.insert.hole_d >= 3.9 * mm)
        card_z = self.wall + self.standoff - CARD_T / 2
        yield check("the card window spans the card (its straight part holds the card's thickness, 2.5mm to each "
                    "side) and leaves the 2mm floor under its sill", self.window_h / 2 >= CARD_T / 2 + 2 * mm
                    and card_z - self.window_h / 2 >= self.wall)
        yield check("the card window is a finger's width (3mm, typical) wider than the card", self.finger >= 3 * mm)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed outside face down."""

    process = "fdm"
    material = "petg"
    width: Length = 98 * mm
    depth: Length = 68 * mm
    thickness: Length = 3 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 7.5 * mm
    vent_x: Length = 0 * mm  # where the slot grid is, in the case's axes
    vent_y: Length = 0 * mm
    bolt: Bolt = M2_5

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        case_pts = screw_points(self.width, self.depth, self.wall, self.boss_d)
        # the joint turns the lid over about y: its x runs the other way. On the plate's outside (u -x, v +y) a
        # case-axes point is (x, y); on the lip's top (u +x) it is (-x, y)
        outside = case_pts
        inside = [(-x, y) for x, y in case_pts]
        self.plate = Box(self.width, self.depth, self.thickness)
        self.bed = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(inside),
                               self.lip_depth, cut=True)  # the lip clears the bosses
        # M2.5 countersunk screws (ISO 10642: the head is about 2d across, 90deg): the clearance hole through, and
        # a 45deg countersink on its outside rim: a cone prints without support, a flat counterbore roof would not
        self.screws = Holes(clearance(self.bolt), at=outside).through(self.plate.bottom)
        head_d = 2 * self.bolt.d  # the countersunk head's diameter
        self.sink = Chamfer((head_d + 0.2 * mm - clearance(self.bolt)) / 2, edges_between=(self.plate.bottom,
                                                                                         self.screws.wall))
        # vents over the processor: 2mm slots on a 4mm pitch, through the plate into the lip's pocket
        self.vents = Extrude(Sketch.slot(34 * mm, 2 * mm).on(self.plate.bottom, offset=(self.vent_x, self.vent_y))
                             .at_each(grid(1, 7, 0 * mm, 4 * mm)), self.thickness + 1 * mm, cut=True)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        for side in ("front", "back", "left", "right"):  # the lip's outer faces
            self.port(f"lip_{side}", getattr(self.lip, side))


class PiCase(Assembly):
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of a socket: the project's min_wall
    standoff: Length = 5 * mm  # 3 to 5mm; the card hangs under the board
    boss_d: Length = 7.5 * mm
    boss_gap: Length = 0.75 * mm  # a lid boss to the board's edge (0.5mm to a standoff, which reaches past it)
    lid_t: Length = 3 * mm
    lip_depth: Length = 3 * mm
    roof_margin: Length = 1.5 * mm  # the rim above the tallest opening's apex
    plug_clearance: Length = 0.3 * mm

    def make_case(self, **kw):
        return Case(**kw)

    def build(self):
        pcb = self.pcb = PiBoard()
        c = self.plug_clearance
        inset = self.boss_d / 2 - 1.5 * mm  # a boss's centre inside the inner wall
        strip = self.boss_d / 2 + inset + self.boss_gap  # left and back: room for the bosses beside the board
        front_gap = pcb.front_overhang - (self.wall - self.web)  # the sockets' mouths reach the webs
        right_gap = pcb.right_overhang - (self.wall - self.web)
        width = pcb.width + strip + right_gap + 2 * self.wall
        depth = pcb.depth + front_gap + strip + 2 * self.wall
        board_top = self.wall + self.standoff + pcb.thickness
        # the rim stands above the tallest opening's pointed roof (the USB pair's), and the lip clears the sockets
        plugs = [("usbc", USB_C, FRONT_ROW[0][5]), ("hdmi0", HDMI_D, FRONT_ROW[1][5]),
                 ("hdmi1", HDMI_D, FRONT_ROW[2][5]), ("eth", RJ45, RIGHT_ROW[0][5]),
                 ("usb3", USB_A_PAIR, RIGHT_ROW[1][5]), ("usb2", USB_A_PAIR, RIGHT_ROW[2][5])]
        apex = max(board_top + zc + k.tip_h / 2 + c + k.tip_w / 2 + c for _, k, zc in plugs)
        height = max(apex + self.roof_margin, board_top + 15.6 * mm + 1 * mm + self.lip_depth)
        self.case = self.make_case(
            width=width, depth=depth, height=height, wall=self.wall, web=self.web, standoff=self.standoff,
            boss_d=self.boss_d, standoff_d=self.boss_d, board_t=pcb.thickness,
            board_x=-width / 2 + self.wall + strip + pcb.width / 2,
            board_y=-depth / 2 + self.wall + front_gap + pcb.depth / 2)
        self.lid = Lid(width=width, depth=depth, thickness=self.lid_t, wall=self.wall, lip_depth=self.lip_depth,
                       boss_d=self.boss_d, vent_x=self.case.board_x - 13.5 * mm, vent_y=self.case.board_y)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # the pattern fits at 0 or 180deg: front sockets at -y
        joint(self.case.rim, self.lid.seat)  # both datums sit at their parts' centres
        for name, k, _ in plugs:  # one opening per socket, cut by its plug, with a 45deg point
            plug = self.add(f"plug_{name}", Plug(connector=k, clearance=c, point=k.tip_w / 2 + c))
            joint(getattr(self.pcb, name), plug.tip)
            self.add(f"open_{name}", Cut(self.case, by=plug))
        self.plug_names = [n for n, _, _ in plugs]
        self.front_gap, self.right_gap, self.strip = front_gap, right_gap, strip

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        for name in self.plug_names:
            yield no_interference(self.lid, getattr(self, f"plug_{name}"))
        for name in ("usbc", "hdmi0", "hdmi1"):  # each socket's mouth within the web of the front wall
            yield gap(getattr(self.pcb, f"{name}_face"), self.case.outside_front,
                      at_most=max(USB_C.max_recess, self.web),
                      name=f"the {name} mouth within about 1mm of the outside (max_recess, typical) or at a min_wall web")
        for name in ("eth", "usb3", "usb2"):  # and of the right wall
            yield gap(getattr(self.pcb, f"{name}_face"), self.case.outside_right,
                      at_most=max(USB_C.max_recess, self.web),
                      name=f"the {name} mouth within about 1mm of the outside (max_recess, typical) or at a min_wall web")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.front_gap, self.right_gap, self.strip) >= 0.5 * mm)
        yield check("the lid bosses clear the board's edge and the standoffs (which reach 0.25mm past it) by 0.5mm "
                    "or more", self.boss_gap - (self.boss_d / 2 - HOLE_EDGE) >= 0.5 * mm)
        yield check("a lid boss is about 2mm of wall round its M2.5 insert (7 to 7.5mm boss, typical)",
                    7 * mm <= self.boss_d <= 7.5 * mm)
        yield check("the lip's depth clears the tallest socket (a USB stack, 15.6mm) by 1mm or more",
                    self.case.height - self.lip_depth - (self.wall + self.standoff + self.pcb.thickness)
                    - USB_A_PAIR.socket_h >= 1 * mm)
        for side, other in (("front", "front"), ("back", "back"), ("left", "right"), ("right", "left")):
            yield gap(getattr(self.lid, f"lip_{other}"), getattr(self.case, f"inside_{side}"),
                      at_least=0.2 * mm, at_most=0.3 * mm,
                      name=f"the lid's lip 0.2 to 0.3mm clear of the {side} wall (typical): the lid drops in")


__main_part__ = PiCase
