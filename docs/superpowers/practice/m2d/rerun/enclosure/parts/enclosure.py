"""A printed PETG enclosure for an 84 x 45 x 1.6mm board: four M3 heat-set
inserts take the board on standoffs, four more take the screwed lid, and a USB-C
cable plugs into the socket with the lid on.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: house the board on a shelf or desk, powered by USB-C (assumed:
  "an electronics enclosure"; the USB-C socket is given);
- what it holds: an 84 x 45 x 1.6mm board with four M3 mounting holes on a
  76 x 37mm rectangle and 14mm of components above it (given); about 14g
  (assumed) and its own weight, nothing hung from it;
- the socket: USB-C, in the middle of one short edge, its front flush with the
  board's edge, and a cable must plug into it with the lid on (given);
- plain or fancy: plain, a case and a screwed lid, vents (given: "vents",
  "a screwed lid");
- constraints: fdm, PETG (given), a 0.4mm nozzle, a 220 x 220 x 250mm bed
  (assumed, typical); M3 screws (given by the holes) into brass heat-set inserts
  (assumed: the lid and the board come off for servicing, so inserts
  rather than self-tap);
- the board's holes are 3.2mm and sit 4mm in from each edge (assumed from the
  76 x 37 pattern on an 84 x 45 board); the socket is the catalog's USB-C
  receptacle, 7.4mm deep (typical);
- walls 2mm, a 7mm standoff, 15mm of headroom above the board (14mm of
  components and 1mm; assumed).

Options considered:
1. a USB-C socket flush with the board's edge is 2.5mm inside the outside (the
   board 0.5mm from the wall, a 2mm wall): counterbore the outside with the
   plug's overmold down to the mouth (`Plug(counterbore=USB_C.tip_length)`),
   so the overmold seats on the socket and no thin web is left;
2. thin the wall from inside to a 1.2mm web in front of the socket (for a
   socket that stands out past the edge: this one is flush, so the web would
   still leave the mouth 1.2mm behind a 2mm wall, 1.2mm deeper than the
   housing-electronics rule of about 1mm)... excluded;
3. a bigger rectangular hole sized to the socket: the cable's moulding
   stops on the wall and the plug cannot seat (the commonest miss).
Chosen: 1, because the socket is flush and its mouth is 2.5mm in.

Lid, two structures (both modelled and compared, `aicad compare`):
  A. four lid screws, one in each corner, into heat-set inserts in 8mm bosses
     that rise to the rim; the board is 0.5mm from the USB end wall, so the
     bosses at that end sit beside the board's long edges, the case 63mm wide
     (45 + 2 x (0.5 + 6.5) + 2 x 2, a boss intruding 6.5mm);
  B. two bosses at the far end only and the lip at the USB end: a narrower
     case (a subclass, parts/enclosure_two_screws.py), but the lid is held at one end only.
  `aicad compare --option "four_screws parts/enclosure.py" --option "two_screws
  parts/enclosure_two_screws.py"`: A is 91.5 x 63 x 27.6mm, 124.7g; B is 95.5 x
  55 x 27.6mm, 119.7g; both 13/13 checks, no lints. B is 4g lighter and about 9%
  smaller in footprint (5252 against 5765mm2), but holds the lid at one end.
  Chosen: A (four is the default): the lid cannot lift at the USB end, where a
  cable is pulled and pushed, and four screws square the lid on its rim; 5g and
  a 12mm narrower case are not worth a lid that is only held at one end.

Pieces (one Part each, in `process`, `material`):
- the board (`SensorBoard`: fr4, process none, bought in), jointed to the
  case by its hole pattern, on four standoffs, its underside load="up";
- the case (fdm, PETG): a tub, printed open side up, floor on the bed, with
  standoffs on the board's pattern, corner bosses to the rim, the opening for
  the plug (cut by it) and pointed vent slots in both long walls;
- the lid (fdm, PETG): a plate printed outside face down, with a lip ring 0.3mm
  inside the wall, notched round the bosses, screwed down by four M3 screws.
The case is modelled in the pose it prints in, as is the lid.

Bill of materials (bought in, not modelled):
- 8 x M3 brass heat-set inserts (4 in the standoffs, 4 in the bosses), M3_HEATSET;
- 4 x M3 x 6mm screws through the board's holes into the standoff inserts
  (the board is 1.6mm: about 4.4mm of thread engaged);
- 4 x M3 x 8mm pan-head screws through the lid into the boss inserts, the
  heads left proud of the 2mm lid (a recessed head needs 4mm there);
- the USB-C cable's plug is the Plug's envelope, not bought here.

Printing: the case prints open side up on its floor, the lid plate down with
its lip up; no part prints on its side (nothing bends or hooks: no layer
direction matters); every wall is 2mm; the bottom edges of both have a 0.5mm
bed chamfer; the vents and the opening are pointed (45deg) so they print
without support; the cord opening's roof is the plug's point.

Departures from a skill's convention, and why: housing-electronics wants the
socket's mouth within about 1mm of the outside: here the mouth is 2.5mm in
and the counterbore, not a thinner wall, brings the plug's overmold to it.
The task's case, at 63mm, is wider than the board needs because the USB end
has no room for corner bosses past the board (0.5mm), so they stand beside the
board's long edges.

    uv run aicad build parts/enclosure.py --root docs/superpowers/practice/m2d/rerun/enclosure"""
from aicad import (M3, M3_HEATSET, USB_C, Assembly, Bolt, Box, Chamfer, Cut, Cylinder, Datum, Extrude, Holes, Insert,
                   Length, Part, Shell, Sketch, check, clearance, deg, gap, grid, insert_hole, joint, min_wall, mm,
                   no_interference)
from aicad.kits.electronics import Plug


def corners(dx, dy, x=0 * mm, y=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle centred on (x, y)."""
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top, which prints without support."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def lid_screws(width, depth, wall, boss_d, count, turned=False):
    """The lid's screw positions (x, y) on the case's footprint, one list for the bosses and the lid's holes.
    Four in the corners, or two at the +x end (the far end from the socket) only. `turned`: in the lid's own
    pose, which the joint turns over about y, so that end is its -x."""
    inset = wall + boss_d / 2 - 1.5 * mm  # the boss reaches 1.5mm into both walls: no crevice
    points = corners(width - 2 * inset, depth - 2 * inset)
    return [p for p in points if count == 4 or (p[0] < 0 * mm if turned else p[0] > 0 * mm)]


class SensorBoard(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    width: Length = 84 * mm  # along x (given)
    depth: Length = 45 * mm  # along y (given)
    thickness: Length = 1.6 * mm  # given
    hole_dx: Length = 76 * mm  # given: four M3 holes on a 76 x 37mm rectangle
    hole_dy: Length = 37 * mm
    hole_d: Length = 3.2 * mm  # the board's own holes (assumed: its M3 clearance, no printing allowance)
    parts_h: Length = 14 * mm  # the tallest component (given)
    socket_w: Length = 8.94 * mm  # the USB-C receptacle's shell, across the board's edge (the catalog's USB_C)
    socket_h: Length = 3.26 * mm
    socket_l: Length = 7.4 * mm  # into the board (typical)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top: u +x, v +y. The socket in the middle of the -x short edge, its front flush with the edge (no overhang).
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2, 0 * mm))
        # the components' envelope: between the socket and the far end, inside the hole rows
        self.components = Box(self.width - self.socket_l - 6 * mm, self.hole_dy - 4 * mm, self.parts_h).on(
            self.board.top, offset=(self.socket_l / 2, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")  # its weight: the standoffs push up on it
        # where a plug goes in: the middle of the socket's mouth, n out of the socket (-x), flush with the edge
        self.mouth = Datum.frame(at=(-self.width / 2, 0 * mm, self.thickness + self.socket_h / 2), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("usb_edge", self.board.left)  # the short edge the socket is in, for a gap() to the inner wall
        self.port("socket_face", self.socket.left)  # the mouth's face, for a gap() to the case's outside


class Case(Part):
    """An open box, floor on the bed, with standoffs on the board's pattern and bosses in the corners for the lid."""

    width: Length = 91.5 * mm  # along x
    depth: Length = 63 * mm  # along y
    height: Length = 25.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 7 * mm  # the board's height above the floor: an M3 insert is 5.7mm long, 1mm deeper to melt in
    boss_d: Length = 8 * mm  # about 2mm of wall round an M3 insert (typical: 8 to 9mm)
    hole_dx: Length = 76 * mm
    hole_dy: Length = 37 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    SCREWS = 4  # the lid's screws: 4, or 2 at the far end (a subclass, as compared in the docstring)
    vent_at: Length = 17 * mm  # the vent slots' centre above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            lid_screws(self.width, self.depth, self.wall, self.boss_d, self.SCREWS))
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)  # 1mm deeper: displaced plastic
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # vents in both long walls, above the board, 2mm slots on 4mm pitch (2mm webs), pointed tops, overshooting
        # into the cavity: -y wall (n -y, u +x, v +z), +y wall (n +y, u -x, v +z); the grid is centred
        at = (0 * mm, self.vent_at - self.height / 2)
        self.vents_front = Extrude(pointed(2 * mm, 8 * mm).on(self.body.front, offset=at)
                                   .at_each(grid(9, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(pointed(2 * mm, 8 * mm).on(self.body.back, offset=at)
                                  .at_each(grid(9, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # against the first layer's flare
        self.port("board", self.board_inserts, hardware=self.insert)
        # the rim's plane, a datum on the case's own axis: a rim face with bosses at one end has its centre off
        # the axis (the lid, jointed by that centre, would land shifted)
        self.rim_plane = Datum.offset(self.origin, self.height)
        self.port("rim", self.rim_plane)
        self.port("outside", self.body.left)  # the outer face the socket's mouth is measured to
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner wall the lid's lip clears
        self.port("inside_left", self.cavity.inner(self.body.left))  # the inner wall the board keeps 0.5mm from

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor (typical)",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("a boss round an M3 insert is 8 to 9mm (about 2mm of wall, typical)",
                    8 * mm <= self.boss_d <= 9 * mm)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses; printed plate down."""

    width: Length = 91.5 * mm
    depth: Length = 63 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm  # four lines at 0.4mm
    boss_d: Length = 8 * mm
    SCREWS = 4
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        at = lid_screws(self.width, self.depth, self.wall, self.boss_d, self.SCREWS, turned=True)  # lid x: +x, +y
        # a hole through the plate's bottom measures u along -x (n -z): the case's +x end is u > 0 there
        holes_at = lid_screws(self.width, self.depth, self.wall, self.boss_d, self.SCREWS)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)  # the lip clears the bosses
        self.screw_holes = Holes(clearance(self.bolt), at=holes_at).through(self.plate.bottom)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)  # the face on the bed
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the notches split plate.top: seat on a datum
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        # the lip's outer face that lands against the case's front wall: the joint turns the lid over about y,
        # so its y faces keep their sides (its x faces swap)
        self.port("lip_front", self.lip.front)

    def checks(self):
        yield min_wall()


class Enclosure(Assembly):
    """Everything is sized from the board: change SensorBoard and the case follows."""

    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    standoff: Length = 7 * mm
    headroom: Length = 15 * mm  # above the board: the 14mm of components and 1mm
    boss_d: Length = 8 * mm
    LID_SCREWS = 4
    CASE = Case
    LID = Lid

    def build(self):
        self.pcb = SensorBoard()
        # four screws: the USB end has no room for corner bosses past the board, so they stand beside its long
        # edges: the board's side gap is its 0.5mm keep-out and the boss's intrusion past the wall (6.5mm);
        # two screws: only the far end has room, the case narrow and the far gap holds the boss
        intrusion = (self.wall + self.boss_d / 2 - 1.5 * mm) + self.boss_d / 2 - self.wall
        side_gap = (0.5 * mm + intrusion) if self.LID_SCREWS == 4 else 3 * mm
        far_gap = 3 * mm if self.LID_SCREWS == 4 else 0.5 * mm + intrusion
        width = self.pcb.width + self.usb_gap + far_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = self.CASE(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, boss_d=self.boss_d,
                         hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2)  # placed by its socket end
        self.lid = self.LID(width=width, depth=depth, wall=self.wall, boss_d=self.boss_d)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 76 x 37 fits at 0 or 180deg: the socket at -x
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        # a full 45deg point on the tip, and the overmold counterbored over the tip down to the socket's mouth
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, through the wall

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)  # the lid and its lip clear the components' envelope
        yield no_interference(self.lid, self.plug)  # and the plug's envelope, its pointed roof included
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield gap(self.pcb.usb_edge, self.case.inside_left, at_least=0.5 * mm, at_most=0.6 * mm,
                  name="the board's USB end is 0.5mm from the inner wall (typical): it drops in, the socket reaches out")
        yield gap(self.pcb.socket_face, self.case.outside, at_least=self.usb_gap, at_most=USB_C.tip_length,
                  name="the socket's mouth is inside the outside by no more than the plug's insertion depth "
                       "(USB_C.tip_length, 6.65mm): the counterbore brings the overmold to it")
        yield check("the socket's mouth is 2.5mm in (a 0.5mm gap and a 2mm wall) and the plug's counterbore "
                    "reaches it: the counterbore is the tip's length",
                    self.plug.counterbore >= USB_C.tip_length and self.usb_gap + self.wall <= USB_C.tip_length)
        yield check("every lid boss clears the board by 0.5mm or more in plan (typical)",
                    self.boss_clear() >= 0.5 * mm)


    def boss_clear(self) -> Length:
        """The least plan-view gap from a lid boss's circle to the board's outline."""
        bx = self.case.board_x
        half_w, half_d = self.pcb.width / 2, self.pcb.depth / 2
        least = 1e9 * mm
        for (x, y) in lid_screws(self.case.width, self.case.depth, self.wall, self.boss_d, self.LID_SCREWS):
            dx = max(abs(x - bx) - half_w, 0 * mm) / mm  # plain numbers: aicad has no area quantities
            dy = max(abs(y) - half_d, 0 * mm) / mm
            least = min(least, (dx * dx + dy * dy) ** 0.5 * mm - self.boss_d / 2)
        return least


__main_part__ = Enclosure
