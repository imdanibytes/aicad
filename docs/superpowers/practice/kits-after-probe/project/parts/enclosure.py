"""An outdoor wall-mounted enclosure for a wireless sensor board, printed in PETG: a base (a tub, floor on the
bed) and a lid (plate on the bed, lip up; turned over onto the base).

- The board (parts/board.py, 80 x 60 x 1.6mm) sits on four 6mm standoffs with M3 heat-set inserts, 8mm from
  each inner wall: the corner bosses for the lid screws take the corners.
- The lid's lip locates 0.3mm inside the base's wall all round, notched round the corner bosses, and four
  countersunk M3 screws hold it into heat-set inserts in the bosses.
- A 2.45GHz patch antenna on its own 54 x 54 x 1.6mm FR-4 board hangs under the lid, patch side up, on four
  3mm pillars with M2.5 inserts: it radiates out through the 3.2mm PETG lid (boresight: the lid's normal).
- The 12V lead enters through an M12 cable gland in the -y wall (the downward side when the base's floor is
  screwed to a wall, so the gland points down and sheds rain).
- The floor takes two #8 pan-head wood screws to the wall, under the board (fitted before the board).

The base's floor goes against the wall: in the model +z is out of the wall, -y is down.
"""
from aicad import (
    M3, M3_FLAT, M3_HEATSET, M2_5, M2_5_HEATSET, WOOD_8_PAN, Assembly, W, thermal, Box, Cut, Cylinder, Datum, Extrude, Holes, Length,
    PanelPart, Part, Shell, Sketch, Stack, Tool, check, deg, gap, hole, joint, min_wall, mm, no_interference,
    screw_fits, xyz,
)
from aicad.kits import growth, rf
from parts.board import SensorBoard, corners

GLAND_M12 = PanelPart(
    name="GLAND_M12", thread="M12x1.5", hole_d=12.2 * mm, panel_min=1.5 * mm, panel_max=6 * mm,
    source="assumed: a typical M12x1.5 IP68 cable gland for a 3 to 6.5mm cable (Lapp SKINTOP ST-M 12x1.5 class), "
           "its 12.2mm clearance hole and locknut range not read from a drawing",
    what="an M12x1.5 cable gland for the 12V lead")


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top: prints in an upright wall."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def boss_inset(wall, boss_d):
    """A corner boss's centre from the outside: 1.5mm into both walls, so no crevice is left."""
    return wall + boss_d / 2 - 1.5 * mm


class AntennaHoles(Tool):
    """One of the antenna board's M2.5 clearance holes (the kit's board has none): placed 46mm square, clear
    of the 37 x 29mm patch, by Patch."""

    length: Length = 1.6 * mm
    bought = False

    def build(self):
        self.body = Cylinder(1.45 * mm, self.length + 2 * mm).at(0 * mm, 0 * mm, -self.length - 1 * mm)  # through


class Patch(rf.PatchArray):
    """One 2.45GHz microstrip patch on 1.6mm FR-4 (εr 4.4), the board 54mm square (27mm past the patch's
    centre each way), patch up, ground plane under it."""

    freq = 2.45 * rf.GHz
    band = (2.400 * rf.GHz, 2.4835 * rf.GHz)  # the 2.4GHz ISM band
    elements = (1, 1)
    substrate = "fr4"
    margin = 27 * mm
    thickness: Length = 1.6 * mm

    def build(self):
        super().build()
        # the kit's board has no mounting holes: cut four M2.5 clearance holes through it
        p = 46 * mm
        self.holes = AntennaHoles(length=self.thickness).at_each(
            [xyz(x=x, y=y) for x, y in corners(p, p)])
        self.hole_cut = Cut(self.board, by=self.holes)


class Base(Part):
    """The tub: floor on the bed, standoffs for the board, a boss in each corner up to the rim for the lid."""

    width: Length = 101 * mm
    depth: Length = 81 * mm
    height: Length = 40 * mm
    wall: Length = 2.5 * mm
    standoff: Length = 6 * mm
    boss_d: Length = 8 * mm
    hole_dx: Length = 72 * mm
    hole_dy: Length = 52 * mm
    gland_z: Length = 22.5 * mm  # the gland's centre above the bed (the Enclosure sets it)
    gland_x: Length = 30 * mm
    board_y: Length = 0 * mm  # the board's centre along y
    window_x: Length = -20 * mm  # the heatsink's pad window in the +y wall
    window_z: Length = 20.9 * mm
    window_w: Length = 11 * mm
    window_h: Length = 15 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            [xyz(x=x, y=y + self.board_y) for x, y in corners(self.hole_dx, self.hole_dy)])
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.standoffs.top)
        inset = boss_inset(self.wall, self.boss_d)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            corners(self.width - 2 * inset, self.depth - 2 * inset))
        self.lid_inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)
        # the wall screws, pan heads on the floor inside, under the board (a countersunk #8's 2.54mm head is deeper than the 2.5mm floor)
        self.wall_screws = Holes(hole.clearance(WOOD_8_PAN),
                                 at=[xyz(x=-25 * mm, y=0 * mm), xyz(x=25 * mm, y=0 * mm)]).through(floor)
        # the cable gland through the -y wall (down, as mounted)
        self.gland = Holes(hole.panel(GLAND_M12), at=[xyz(x=self.gland_x, z=self.gland_z)]).through(self.body.front)
        # the window in the +y wall for the outside heatsink's pad, cut from the outside through the wall
        self.window = Extrude(pointed(self.window_w, self.window_h).on(
            self.body.back, offset=xyz(x=self.window_x, z=self.window_z)), self.wall, cut=True)
        self.port("board", self.inserts, hardware=M3_HEATSET)
        self.port("outside_back", self.body.back)
        self.port("rim", self.cavity.rim)
        self.port("inside_front", self.cavity.inner(self.body.front))
        self.port("inside_left", self.cavity.inner(self.body.left))

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops 0.3mm inside the base's wall, notched round the corner bosses, four
    countersunk M3 screws; four pillars with M2.5 inserts carry the antenna. Modelled and printed plate down."""

    width: Length = 101 * mm
    depth: Length = 81 * mm
    thickness: Length = 3.2 * mm
    wall: Length = 2.5 * mm
    gap: Length = 0.3 * mm
    lip_height: Length = 4 * mm
    lip_t: Length = 2 * mm
    boss_d: Length = 8 * mm
    pillar_h: Length = 3 * mm
    pillar_d: Length = 7 * mm
    ant_pitch: Length = 46 * mm

    def build(self):
        inset = 2 * (self.wall + self.gap)
        at = corners(self.width - 2 * boss_inset(self.wall, self.boss_d),
                     self.depth - 2 * boss_inset(self.wall, self.boss_d))
        self.plate = Box(self.width, self.depth, self.thickness)
        lw, ld = self.width - inset, self.depth - inset
        self.lip = Box(lw, ld, self.lip_height).on(self.plate.top)
        self.lip_hollow = Extrude(Sketch.rect(lw - 2 * self.lip_t, ld - 2 * self.lip_t).on(self.lip.top),
                                  self.lip_height, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the plate's top: the notches split its face
        self.pillars = Cylinder(self.pillar_d / 2, self.pillar_h).on(self.top_plane).at_each(
            corners(self.ant_pitch, self.ant_pitch))
        self.ant_inserts = Holes(hole.insert(M2_5_HEATSET)).through(self.pillars.top)
        self.port("seat", self.top_plane)
        self.port("lip_front", self.lip.front)
        self.port("lip_right", self.lip.right)  # turned over onto the base, it faces -x: the base's left wall

    def checks(self):
        yield min_wall()


class OutsideSink(Part):
    """An extruded aluminium heatsink on the outside of the +y wall (black anodised): a 40 x 30 x 3mm base
    plate on the wall, five 1.5mm fins 15mm deep, and a 10 x 14mm pad through the wall's window to the
    regulator's tab (bolted to it through the tab's hole, with a thermal pad; sealed round the window with a
    gasket). Modelled pad up: its +z is out of the wall."""

    process = "none"
    material = "aluminium_6061"
    emissivity = 0.9  # black anodised
    width: Length = 40 * mm
    height: Length = 30 * mm
    base_t: Length = 3 * mm
    fin_t: Length = 1.5 * mm
    fin_l: Length = 15 * mm
    fins: int = 5
    pad_w: Length = 10 * mm
    pad_h: Length = 14 * mm
    pad_l: Length = 4 * mm  # the wall and the 1.5mm from the tab to the wall's inside

    def build(self):
        self.plate = Box(self.width, self.height, self.base_t)
        self.pad = Box(self.pad_w, self.pad_h, self.pad_l).on(self.plate.top)
        pitch = (self.width - self.fin_t) / (self.fins - 1)
        self.fin = Box(self.fin_t, self.height, self.fin_l).on(self.plate.bottom).at_each(
            [(-self.width / 2 + self.fin_t / 2 + i * pitch, 0 * mm) for i in range(self.fins)])
        self.port("pad_face", self.pad.top)
        self.port("back", self.plate.top)


class Enclosure(Assembly):
    wall: Length = 2.5 * mm
    side_gap: Length = 8 * mm  # board edge to the inner wall: the corner bosses' room
    sink_gap: Length = 1.5 * mm  # the board's +y edge (the regulator's tab) to the inner +y wall
    standoff: Length = 6 * mm
    headroom: Length = 3 * mm  # over the heatsink, under the antenna
    ant_gap: Length = 3 * mm  # the antenna's patch side under the lid (the pillars)
    lip_gap: Length = 0.3 * mm
    outdoor: float = 40.0  # a 40C day
    solar: float = 3.3  # W absorbed by the lid in full sun

    def build(self):
        self.board = SensorBoard()
        pcb = self.board.pcb
        self.antenna = Patch()
        parts_h = 18.6 * mm  # the regulator's tab top over the board's top (parts/board.py: 3 + 9.2 + 6.4mm)
        self.levels = Stack(floor=self.wall, standoff=self.standoff, pcb=pcb.thickness + parts_h,
                            headroom=self.headroom, antenna=self.antenna.thickness, ant_gap=self.ant_gap)
        width = pcb.width + 2 * (self.side_gap + self.wall)
        depth = pcb.depth + 2 * (self.side_gap + self.wall)
        self.base = Base(width=width, depth=depth, height=self.levels.height, wall=self.wall,
                         standoff=self.standoff, hole_dx=pcb.hole_dx, hole_dy=pcb.hole_dy,
                         gland_z=self.levels.top("standoff") + 14 * mm,
                         board_y=depth / 2 - self.wall - self.sink_gap - pcb.depth / 2,
                         window_x=self.board.reg_x,
                         # the pad lands on the middle of the regulator body's back (its port)
                         window_z=self.levels.top("pcb") - self.board.regulator.tab_h - self.board.regulator.body_h / 2)
        self.lid = Lid(width=width, depth=depth, wall=self.wall, gap=self.lip_gap, pillar_h=self.ant_gap)
        joint(self.base.board, self.board.mount, turn=0 * deg)
        joint(self.base.rim, self.lid.seat)
        self.sink = OutsideSink(pad_l=self.wall + self.sink_gap)
        joint(self.board.regulator_back, self.sink.pad_face)
        # the antenna, patch up, its board's top on the pillars' ends
        self.antenna.at(0 * mm, 0 * mm, self.levels.top("antenna"))

    def checks(self):
        yield no_interference(self.board, self.base)
        yield no_interference(self.lid, self.base)
        yield no_interference(self.lid, self.board)
        yield no_interference(self.antenna, self.board)
        yield no_interference(self.antenna, self.lid)
        yield self.levels.check("pcb", self.board)  # the board and its parts, to the heatsink's top
        yield gap(self.lid.lip_front, self.base.inside_front, at_least=0.2 * mm, at_most=0.35 * mm,
                  name="lid lip to the base's front wall")
        yield gap(self.lid.lip_right, self.base.inside_left, at_least=0.2 * mm, at_most=0.35 * mm,
                  name="lid lip to the base's left wall")
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.base.lid_inserts)
        yield screw_fits(M3, 8 * mm, through=self.board.pcb.mounting, into=self.base.inserts)
        yield check("the board is 0.5mm or more from every inner wall",
                    min(self.side_gap, self.sink_gap) >= 0.5 * mm)
        yield no_interference(self.sink, self.base)  # the pad passes the window
        yield no_interference(self.sink, self.board)
        yield thermal.source(self.board.regulator, 2.8 * W)  # (12V - 5V) x 0.4A, the LM7805's loss
        # sun on the lid (it faces out from the wall): 1000 W/m2 x its 101 x 81mm x 0.4 absorbed (a light grey PETG,
        # assumed); the sides and the sink are left in the shade
        yield thermal.source(self.lid, self.solar * W)
        yield thermal.network(ambient=self.outdoor, enclosure=thermal.enclosure(
            (self.board, self.antenna), walls=(self.base, self.lid), flow=0.0))  # sealed: the walls carry it out
        yield thermal.temps_ok(self.board.regulator, below=110)  # TO-220 case: Tj 125C less 0.4A x 7V x 5K/W
        yield thermal.temps_ok(self.base, below=65)  # PETG's HDT is about 70C
        yield thermal.temps_ok(self.lid, below=65)
        # the box warm: every part grows from the base's middle; the lid's lip must still clear the base's wall
        yield growth.free(anchor=self.base)
        yield growth.gap_hot_ok(self.lid.lip_front, self.base.inside_front, min=0.1 * mm)
        yield growth.gap_hot_ok(self.lid.lip_right, self.base.inside_left, min=0.1 * mm)
        yield rf.pattern(self.antenna)
        yield rf.beam_ok(self.antenna, coverage=60 * deg, gain=5)
        yield rf.patch(self.antenna, strain=True)  # at its board's temperature from the network, and its strain
        yield rf.detune_ok(self.antenna, within=40 * rf.MHz)


__main_part__ = Enclosure
