"""A handheld case for a small battery gadget, printed in PETG: a top shell, a battery door, and the bought-in
parts it holds (a 2xAA holder, the board with its OLED, USB-C socket and slide switch, two tactile buttons).

Intake. Given: PETG on a 0.4mm nozzle; a 58 x 32 x 15mm 2xAA holder; a 45 x 30 x 1.6mm board with a 27 x 27mm OLED
module (12 x 22mm window) and two 6x6 buttons with 5mm caps; USB-C on a short edge, a slide switch on a long edge;
the screen through the top, the buttons through the top, the connectors through the side walls; the board above the
holder; a battery door on the bottom; as small as it sensibly can be. Assumed: the board's holes, the OLED's place,
the buttons' and switch's places and shapes (parts/pcb.py), the screws (M2, self-forming in the PETG), walls.

Options. (1) A tub with standoffs rising from the floor under the board: with the holder (32mm) as wide as the case,
there is no room beside it for a post, and a ledge from a wall would have to reach under a 30mm board across a
33mm cavity, and be a 13mm cantilever at the far end. (2) A mid deck: a bridge across the 33mm cavity, over the
10mm a bridge can span. (3) Chosen: the posts hang from the roof of the top shell (they print standing up from the
roof, on the bed), the board is screwed up to them from underneath, so the board hangs 2.3mm above the holder
(room for the screw heads and the holder's leads), its screen and buttons sit square to their holes in the roof,
and the holder drops in from below onto the door.

Pieces. The top shell (roof, side walls, end walls, the posts), the door (a plate on four screws), and the
bought-in holder, board and buttons. The shell is one piece: its end walls are 4mm thick where the door's M2 screws
go in (a self-forming pilot is 0.8 x 2 = 1.6mm, and wants 1.2mm of material all round), the long walls 1.6mm (four
perimeters), the roof 1.2mm (three layers of the project's min_wall). Fixings: four M2x6 (board to posts, 4.4mm into
the pilots, the 1.6mm board in between) and four M2x8 countersunk (door to end walls, 5.6mm into the pilots).

Heights (the Stack in Gadget): door 2.4, holder 15 + 0.5 air, 2.3 under the board for the M2 heads (2mm + 0.3), the
board with its OLED 5.6, 0.4 of air over the OLED, the roof 1.2: 27.4mm in all, in a 67 x 36.2mm footprint. The
holder sets both: 58 x 32 + 0.5mm each side + the walls.

Departures. (1) The board hangs from the roof; it does not stand on the floor: see Options. (2) The buttons' 5mm
caps end 0.6mm below the top surface, inside their 3.9mm holes: the OLED module (4mm) sets the roof's underside
0.4mm above it, and the roof is 1.2mm, so the surface is 5.6mm over the board and a 5mm cap cannot reach it; a
5.6mm-tall cap, or a thinner roof, would. (3) The USB-C receptacle is a sunk-board one (underside level with the
board's), so its plug's overmold clears the roof by 0.8mm. (4) Not modelled: the holder's leads to the board, the
vents (a 1.5W gadget needs none), the OLED's ribbon.

Printing. The shell prints roof down on the bed (its print_direction is the project's -z): the posts, the walls and
the window all grow up from the roof with nothing to support; the openings in the walls are pointed toward the open
end (which is the top of the print). The door prints outer face down (+z), the countersinks opening onto the bed.
Both have a 0.4mm chamfer on the bed face's edge. aicad export parts/gadget.py --format stl --each writes both.

    uv run aicad build parts/gadget.py --root ."""
from aicad import (
    M2, USB_C, Assembly, Bolt, Chamfer, Cut, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Stack, check, deg,
    fits, gap, hole, joint, min_wall, mm, no_interference, screw_fits, xyz,
)
from aicad.kits.electronics import Plug
from parts.pcb import (
    SIDES,
    BUTTON_AT, CAP_D, DEPTH, HOLE_DX, HOLE_DY, LEVER_H, OLED_H, OLED_X, SWITCH_H, SWITCH_L, SWITCH_X, THICKNESS,
    WIDTH, WINDOW_X, WINDOW_Y, Pcb, Tact, holes_at,
)

# a countersunk M2 (ISO 10642/7046: 3.8mm head, 1.2mm tall): not in the catalog, declared here
M2_FLAT = Bolt(name="M2_FLAT", d=2 * mm, head_d=3.8 * mm, head_h=1.2 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
               head="flat", head_angle=90 * deg, pitch=0.4 * mm,
               clearances={"close": 2.2 * mm, "normal": 2.4 * mm, "loose": 2.6 * mm})

HOLDER = (58 * mm, 32 * mm, 15 * mm)  # given: "about 58 x 32 x 15mm"
HOLDER_GAP = 0.5 * mm  # the holder to every inner wall (typical, the skill's board-to-wall)


def rounded(width, depth, r):
    """A width x depth rectangle about the origin with its corners rounded to r; sides keyed +u -u +v -v."""
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v), key="-v").fillet(r).line_to((u, v), key="+u").fillet(r)
            .line_to((-u, v), key="+v").fillet(r).close(fillet=r, key="-u"))


def door_screws(length, end_wall, dy):
    """The four door screws, in the end walls' middles: (x, y) in the shell's and the door's axes."""
    x = length / 2 - end_wall / 2
    return [xyz(x=sx * x, y=sy * dy) for sx in (-1, 1) for sy in (-1, 1)]


class Holder(Part):
    """The 2xAA battery holder, bought in (a Keystone 2462 or similar): a block."""
    process = "none"
    material = "holder_abs"

    def build(self):
        self.body = Extrude(Sketch.rect(HOLDER[0], HOLDER[1]), HOLDER[2])
        for d, name in SIDES.items():
            self.port(f"side_{name}", self.body.face(d))
        self.port("top", self.body.end)


class TopShell(Part):
    """The roof with its window and button holes, the walls with the switch slot, the four posts the board hangs
    from, and the end walls that take the door's screws. Open at the bottom; printed roof down."""

    length: Length = 67 * mm
    width: Length = 36.2 * mm
    height: Length = 24.8 * mm
    corner: Length = 3 * mm
    side_wall: Length = 1.6 * mm
    end_wall: Length = 4 * mm
    roof: Length = 1.2 * mm
    board_x: Length = -6.5 * mm  # the board's centre along x
    board_z: Length = 17.8 * mm  # the board's underside above the rim
    post_r: Length = 2 * mm
    door_dy: Length = 9 * mm
    slot_top: Length = 23.4 * mm  # the switch slot's flat top, level with the lever's top
    bolt: Bolt = M2

    def build(self):
        board_top = self.board_z + THICKNESS
        post_len = self.height - self.roof - board_top
        self.body = Extrude(rounded(self.length, self.width, self.corner), self.height)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.body.end)  # the first layer's flare
        cav_l = self.length - 2 * self.end_wall
        cav_w = self.width - 2 * self.side_wall
        self.cavity = Extrude(Sketch.rect(cav_l, cav_w).on(self.body.start), self.height - self.roof, cut=True)
        # the four posts the board hangs from, on its hole pattern, with self-forming pilots
        posts_at = [xyz(x=self.board_x + u, y=v) for u, v in holes_at()]
        posts = [self.add(f"post_{i}", Cylinder(self.post_r, post_len).on(self.cavity.end, offset=at))
                 for i, at in enumerate(posts_at)]
        self.pilots = Holes(hole.pilot(self.bolt, "forming"), depth=post_len).through([p.end for p in posts])
        # the door's screws, into the end walls from the rim
        self.door_pilots = Holes(hole.pilot(self.bolt, "forming"), depth=6 * mm,
                                 at=door_screws(self.length, self.end_wall, self.door_dy)).through(self.body.start)
        # the screen and the buttons through the roof
        self.window = Extrude(Sketch.rect(WINDOW_X, WINDOW_Y).on(self.body.end, offset=xyz(x=self.board_x + OLED_X, y=0 * mm)),
                              self.roof + 0.5 * mm, cut=True)
        self.button_holes = Holes(hole.bore(CAP_D, fit="slide"),
                                  at=[xyz(x=self.board_x + u, y=v) for u, v in BUTTON_AT]).through(self.body.end)
        # the slide switch's slot in the +y wall: pointed toward the open end (down), its flat top level with the lever
        w = SWITCH_L / 2
        slot = Sketch.polygon(points=[(-w, 0 * mm), (-w, -1 * mm), (0 * mm, -w - 1 * mm), (w, -1 * mm), (w, 0 * mm)])
        self.switch_slot = Extrude(
            slot.on(self.body.side["+v"], offset=xyz(x=self.board_x + SWITCH_X, z=self.slot_top)),
            self.side_wall + 1 * mm, cut=True)
        self.port("rim", self.body.start)
        self.port("board", self.pilots, hardware=self.bolt)
        self.port("outside", self.body.side["-u"])  # the end wall the USB socket looks through
        for d, name in SIDES.items():  # the inner walls (a face's n points into the cavity: "+x" is the west wall's)
            self.port(f"wall_{name}", self.cavity.face(d))
        self.port("roof_inner", self.cavity.end)
        self.port("outside_north", self.body.side["+v"])


class Door(Part):
    """The battery door: a plate under the shell, on four countersunk M2 screws into its end walls. Modelled as
    assembled (z up from its outer face); printed outer face down, so each countersink opens onto the bed."""

    print_direction = (0, 0, 1)
    length: Length = 67 * mm
    width: Length = 36.2 * mm
    thickness: Length = 2.4 * mm  # 1.2mm of plate under each M2 countersink (the project's min_wall)
    corner: Length = 3 * mm
    end_wall: Length = 4 * mm
    door_dy: Length = 9 * mm
    screw: Bolt = M2_FLAT

    def build(self):
        self.plate = Extrude(rounded(self.length, self.width, self.corner), self.thickness)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.start)
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"),
                            at=door_screws(self.length, self.end_wall, self.door_dy)).through(self.plate.start)
        self.port("seat", self.plate.end)


class Gadget(Assembly):
    """Everything sized from the holder and the board; one Stack holds the heights."""

    holder_air: Length = 0.5 * mm  # above the holder
    screw_air: Length = 0.3 * mm  # round a screw head under the board
    oled_air: Length = 0.4 * mm  # the roof above the OLED module
    side_gap: Length = HOLDER_GAP

    def build(self):
        door_t = 2.4 * mm
        end_wall, side_wall = 4 * mm, 1.6 * mm
        length = HOLDER[0] + 2 * self.side_gap + 2 * end_wall
        width = HOLDER[1] + 2 * self.side_gap + 2 * side_wall
        self.levels = Stack(door=door_t, holder=HOLDER[2] + self.holder_air, heads=M2.head_h + self.screw_air,
                            pcb=THICKNESS + OLED_H, oled_air=self.oled_air, roof=1.2 * mm)
        floor = self.levels.top("door")
        board_x = -length / 2 + end_wall + self.side_gap + WIDTH / 2  # the board's USB end 0.5mm from the end wall
        self.door = Door(length=length, width=width, thickness=door_t, end_wall=end_wall)
        self.holder = Holder().at(0 * mm, 0 * mm, floor)
        self.shell = TopShell(
            length=length, width=width, height=self.levels.height - door_t, end_wall=end_wall, side_wall=side_wall,
            board_x=board_x, board_z=self.levels.bottom("pcb") - floor,
            slot_top=self.levels.top("pcb") - floor,
        )
        joint(self.door.seat, self.shell.rim)
        self.pcb = Pcb()
        joint(self.shell.board, self.pcb.mount, turn=0 * deg)
        self.tact_0 = Tact()
        self.tact_1 = Tact()
        joint(self.pcb.button_0, self.tact_0.seat)
        joint(self.pcb.button_1, self.tact_1.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear, counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip, turn=180 * deg)  # its pointed roof toward the open end, which prints up
        self.usb = Cut(self.shell, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.shell)
        yield no_interference(self.holder, self.shell)
        yield no_interference(self.holder, self.pcb)
        yield no_interference(self.door, self.shell)
        yield no_interference(self.holder, self.plug)
        yield no_interference(self.tact_0, self.shell)
        yield no_interference(self.tact_1, self.shell)
        yield self.levels.check("pcb", self.pcb)
        for name, opposite in (("east", "west"), ("west", "east"), ("north", "south"), ("south", "north")):
            yield gap(getattr(self.holder, f"side_{name}"), getattr(self.shell, f"wall_{name}"),
                      at_least=self.side_gap - 0.01 * mm, name=f"holder to the {name} wall")
            yield gap(getattr(self.pcb, f"edge_{name}"), getattr(self.shell, f"wall_{name}"),
                      at_least=0.5 * mm - 0.01 * mm, name=f"board to the {name} wall")
        yield gap(self.pcb.oled_top, self.shell.roof_inner, at_least=self.oled_air - 0.01 * mm, name="OLED to the roof")
        yield gap(self.pcb.underside, self.holder.top, at_least=M2.head_h + 0.3 * mm - 0.01 * mm,
                  name="room for the screw heads under the board")
        yield gap(self.pcb.lever_end, self.shell.outside_north, at_most=3.5 * mm, name="the lever's reach through the slot")
        yield gap(self.pcb.socket_face, self.shell.outside, at_least=self.shell.end_wall + self.side_gap - 0.01 * mm,
                  at_most=self.shell.end_wall + self.side_gap + 0.01 * mm,
                  name="the socket's mouth is the end wall and the 0.5mm gap behind the outside (the counterbore reaches it)")
        yield check("the plug's counterbore reaches to within the socket's max_recess of its mouth",
                    self.plug.counterbore >= self.shell.end_wall + self.side_gap - USB_C.max_recess)
        yield screw_fits(M2_FLAT, 8 * mm, through=self.door.screws, into=self.shell.door_pilots)
        yield screw_fits(M2, 6 * mm, through=self.pcb.mounting, into=self.shell.pilots)


__main_part__ = Gadget
