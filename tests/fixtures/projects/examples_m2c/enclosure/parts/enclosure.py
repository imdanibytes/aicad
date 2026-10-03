"""An example project: a printed case for the board in pcb.py. The board sits
on four standoffs, fastened with M3 screws into heat-set inserts; a lid with
a locating lip closes the top. Each part is modelled in the pose it prints
in, and the assembly joints them together: the board by its hole pattern,
the lid by its seat on the rim.

It shows an `Assembly` of three parts, a `Shell` with a pattern of standoffs
on its floor, ports with hardware, `joint()` with a `turn`, and the `fits`
and `no_interference` checks. It follows the fdm-enclosures guide
(`aicad guide fdm-enclosures`), which builds a fuller case: vents, a USB-C
opening and a ring lip. It departs from the guide in its bosses: 7mm, with
1.5mm of wall round the insert, against the guide's 8–9mm with 2mm, and
insert holes only as deep as the insert, without the guide's extra 1mm.

    uv run aicad build parts/enclosure.py --root examples/enclosure"""
from aicad import (
    M3_HEATSET, Assembly, Box, Cylinder, Holes, Insert, Length, Part, Shell, deg, fits, insert_hole, joint,
    min_wall, mm, no_interference,
)
from parts.pcb import Pcb, corners


class Case(Part):
    """An open box, floor on the bed, with the standoffs on its floor."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    standoff: Length = 6 * mm  # the board's height above the floor
    boss_d: Length = 7 * mm  # standoff diameter: 1.5mm of wall around the insert
    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
        self.inserts = Holes(*insert_hole(self.insert)).through(self.standoffs.top)  # one in each standoff
        self.port("board", self.inserts, hardware=self.insert)  # frame at the pattern centre, n +z
        self.port("rim", self.cavity.rim)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening; printed plate down."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm  # the case wall the lip sits inside
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_height: Length = 3 * mm

    def build(self):
        inset = 2 * (self.wall + self.gap)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(self.width - inset, self.depth - inset, self.lip_height).on(self.plate.top)
        self.port("seat", self.plate.top)  # the face that rests on the case rim


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    gap: Length = 3 * mm  # board edge to inner wall
    standoff: Length = 6 * mm
    headroom: Length = 15 * mm  # above the board, for its components

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + 2 * (self.gap + self.wall)
        depth = self.pcb.depth + 2 * (self.gap + self.wall)
        self.case = Case(
            width=width, depth=depth, height=self.wall + self.standoff + self.pcb.thickness + self.headroom,
            wall=self.wall, standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 43 x 23mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        yield fits(self.pcb, inside=self.case, margin=2 * mm)  # the standoff tops it rests on are left out
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)


__main_part__ = Enclosure
