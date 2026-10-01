"""A printed case for the board in pcb.py. The board sits on four standoffs,
fastened with M3 screws into heat-set inserts; a lid with a locating lip
closes the top. Each part is modelled in the pose it prints in."""
from aicad import (
    M3_HEATSET, Box, Cylinder, Holes, Insert, Length, Part, Shell, fits, insert_hole, mate, min_wall, mm,
    no_interference,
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
        for i, at in enumerate(corners(self.hole_dx, self.hole_dy), start=1):
            post = Cylinder(self.boss_d / 2, self.standoff).on(floor, offset=at)
            setattr(self, f"standoff{i}", post)
            setattr(self, f"insert{i}", Holes(*insert_hole(self.insert)).through(post.top))
        # mate() centres the board on a single face, so a post under its centre
        # carries the port; the standoffs are level with it.
        self.center_post = Cylinder(self.boss_d / 2, self.standoff).on(floor)
        self.port("board_seat", self.center_post.top)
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


class Enclosure(Part):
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
        mate(self.case.board_seat, self.pcb.bottom)
        mate(self.case.rim, self.lid.seat)

    def checks(self):
        yield fits(self.pcb, inside=self.case, margin=2 * mm)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)


__main_part__ = Enclosure
