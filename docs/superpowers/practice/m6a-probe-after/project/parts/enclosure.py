"""A printed PETG enclosure for a 50 x 70 x 1.6mm board.

Intake (given unless marked assumed):
- purpose: house the board; a 6mm D-shaft pot 15mm from the board's centre pokes up through the lid for a push-on
  knob (designed here); a panel-mount DC barrel jack (M8 thread and nut) in a side wall;
- board: M2.5 screws through 2.7mm holes, 3.5mm in from each corner, onto four standoffs;
- lid: four M3 screws into brass heat-set inserts in the base, heads flush (countersunk M3_FLAT);
- process: FDM, 0.4mm nozzle, PETG. Assumed: the pot is on the board's long axis; its body 10 x 10 x 7mm and its
  shaft 20mm above the body; the jack's body, barrel and nut (see pcb.py); the M2.5 inserts are Ruthex-type.

Options considered: (1) a wall-mounted jack hole round PANEL_M8 (chosen: the catalog's panel part, with a D flat) or a
bare 8mm hole (no anti-rotation); (2) M2.5 heat-set inserts in the standoffs (chosen: the board comes off often) or
self-tapping pilots (rejected: PETG threads wear).

Each part is modelled as it prints: case floor down, lid plate down (countersinks open onto the bed), knob with
its bore up on a flat face. `aicad export parts/enclosure.py --format stl --each` writes the print files."""
from aicad import (
    D_SHAFT_6, Cut, M2_5, M2_5_HEATSET, M3_FLAT, M3_HEATSET, PANEL_M8, Assembly, Bolt, Box, Chamfer, Cylinder, Datum,
    Extrude, Holes, Insert, Length, Part, Shell, Sketch, Tool, check, deg, gap, hole, joint, min_wall, mm,
    no_interference, polar, screw_fits,
)
from parts.pcb import Pcb, corners


def boss_inset(wall, boss_d):
    """A corner boss's centre in from the outside: 1.5mm into both walls, no crevice."""
    return wall + boss_d / 2 - 1.5 * mm


class Case(Part):
    """An open box, floor on the bed: four standoffs with M2.5 inserts on the board's pattern, a boss in each
    corner with an M3 insert for the lid, an M8 panel hole in the -y wall for the jack."""

    width: Length = 66 * mm
    depth: Length = 86 * mm
    height: Length = 30 * mm
    wall: Length = 2 * mm
    standoff: Length = 6 * mm
    standoff_d: Length = 7 * mm
    boss_d: Length = 8 * mm
    hole_dx: Length = 43 * mm
    hole_dy: Length = 63 * mm
    jack_z: Length = 15 * mm  # the barrel's axis above the bed
    board_insert: Insert = M2_5_HEATSET
    lid_insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy))
        self.board_inserts = Holes(hole.insert(self.board_insert)).through(self.standoffs.top)
        inset = boss_inset(self.wall, self.boss_d)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            corners(self.width - 2 * inset, self.depth - 2 * inset))
        self.lid_inserts = Holes(hole.insert(self.lid_insert)).through(self.bosses.top)
        # the jack's hole through the -y wall (front: n -y, u +x, v +z from the wall's centre)
        self.jack = Holes(hole.panel(PANEL_M8), depth=self.wall, at=[(0 * mm, self.jack_z - self.height / 2)]).through(self.body.front)
        # hole.panel cuts the D flat up: a 7.3mm flat roof (a bridge, under 10mm) and the lint's 47.6deg arc
        # next to it (a round top 8.4mm across); a teardrop would take the anti-rotation flat away
        self.allow("potential-overhang", on=self.jack,
                   reason="the jack's D hole: flat roof is a 7.3mm bridge, the arc beside it 47.6deg")
        self.port("board", self.board_inserts, hardware=self.board_insert)
        self.port("rim", self.cavity.rim)
        self.port("inside_front", self.cavity.inner(self.body.front))  # the inner wall the lid's lip clears

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening, cut back round the case's bosses, held by four countersunk
    M3 screws; printed plate down so each countersink opens onto the bed."""

    width: Length = 66 * mm
    depth: Length = 86 * mm
    thickness: Length = 3.2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm
    lip_height: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    boss_d: Length = 8 * mm
    screw: Bolt = M3_FLAT

    def build(self):
        inset = 2 * (self.wall + self.gap)
        boss_at = boss_inset(self.wall, self.boss_d)
        at = corners(self.width - 2 * boss_at, self.depth - 2 * boss_at)
        w, d = self.width - inset, self.depth - inset
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_height).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_height, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)
        self.port("lip_front", self.lip.front)


class Knob(Part):
    """A push-on knob for the pot's D-shaft. Modelled with its D-bore opening up (the bore is blind, so the
    grip face is whole and the bore's end is a floor); the grip face is the flat face on the bed, with a pointer
    groove cut into it (its roof a 1.2mm bridge over the bed) and 16 ribs round the barrel."""

    radius: Length = 10 * mm
    height: Length = 14 * mm
    bore_depth: Length = 10 * mm
    RIBS = 16

    def build(self):
        self.body = Cylinder(self.radius, self.height)
        self.bore = Holes(hole.bore(D_SHAFT_6, fit="press"), self.bore_depth).through(self.body.top)
        self.ribs = Extrude(Sketch.rect(1.6 * mm, 1.2 * mm).at_each(polar(self.RIBS, self.radius)), self.height)
        self.pointer = Extrude(Sketch.rect(1.2 * mm, 7 * mm).on(self.body.bottom, offset=(0 * mm, 5.5 * mm)),
                               0.6 * mm, cut=True)
        self.allow("potential-overhang", on=self.pointer, reason="the pointer groove's roof is a 1.2mm bridge")
        self.bed_edge = Chamfer(0.5 * mm, edges_between=(self.body.bottom, self.body.side))
        self.port("mouth", self.body.top)

    def checks(self):
        yield min_wall()


class ShaftRoom(Tool):
    """The room the shaft needs through the lid: a cylinder round the D_SHAFT_6, on its axis."""

    clear: Length = 0.5 * mm
    length: Length = 20 * mm

    def build(self):
        self.body = Cylinder(D_SHAFT_6.d / 2 + self.clear, self.length)
        self.port("base", self.body.bottom)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    standoff: Length = 6 * mm
    side_gap: Length = 6 * mm  # the board's long edges to the inner walls: room for the corner bosses
    end_gap: Length = 6 * mm
    headroom: Length = 14 * mm  # above the board: the pot, the jack, the lid's lip
    engage: Length = 8 * mm  # how far the shaft goes into the knob's 10mm bore

    def build(self):
        pcb_w, pcb_d = 50 * mm, 70 * mm
        width = pcb_w + 2 * (self.side_gap + self.wall)
        depth = pcb_d + 2 * (self.end_gap + self.wall)
        self.pcb = Pcb(width=pcb_w, depth=pcb_d, jack_overhang=self.end_gap - 0.5 * mm,
                       nut_at=self.wall + 0.5 * mm)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         jack_z=board_top + self.pcb.jack_axis)
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        self.knob = Knob()
        joint(self.pcb.shaft_tip, self.knob.mouth, offset=(0 * mm, 0 * mm, -self.engage))
        self.shaft_room = ShaftRoom(length=self.pcb.shaft_l)
        joint(self.pcb.shaft_tip, self.shaft_room.base, offset=(0 * mm, 0 * mm, -self.pcb.shaft_l))
        self.shaft_hole = Cut(self.lid, by=self.shaft_room)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.knob, self.pcb)
        yield no_interference(self.knob, self.lid)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.side_gap, self.end_gap) >= 0.5 * mm)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield screw_fits(M2_5, 6 * mm, through=self.pcb.mounting, into=self.case.board_inserts)


__main_part__ = Enclosure
