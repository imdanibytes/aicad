"""A PETG case for a 70 x 40 x 1.6mm board (four M3 holes on 62 x 32mm, 12mm of
components above it): board on four heat-set standoffs, a 10 x 5mm USB opening in
the left end, six vents in the front, a lid with a ring lip screwed into corner bosses."""
from aicad import (M3, M3_HEATSET, Assembly, Bolt, Box, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
                   Sketch, check, clearance, deg, fits, gap, grid, insert_hole, joint, min_wall, mm, no_interference)


def corners(dx, dy, x=0 * mm):
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height opening about the origin with a 45deg pointed top (prints without support)."""
    w, h = width / 2, height / 2
    return Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h)).close()


class Pcb(Part):
    process = "none"
    material = "fr4"
    width: Length = 70 * mm
    depth: Length = 40 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 62 * mm
    hole_dy: Length = 32 * mm
    components: Length = 12 * mm  # tallest part above the board
    bolt: Bolt = M3
    overhang: Length = 1.5 * mm  # USB socket front past the board edge

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.socket = Box(8 * mm, 9 * mm, 4 * mm).on(
            self.board.top, offset=(4 * mm - self.width / 2 - self.overhang, 0 * mm))
        self.stack = Box(30 * mm, 20 * mm, self.components).on(self.board.top, offset=(10 * mm, 0 * mm))  # tall parts
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("plug", self.socket.left)


class Case(Part):
    width: Length = 76.5 * mm
    depth: Length = 60 * mm
    height: Length = 26 * mm
    wall: Length = 2 * mm
    standoff: Length = 7 * mm
    boss_d: Length = 8 * mm
    hole_dx: Length = 62 * mm
    hole_dy: Length = 32 * mm
    board_x: Length = 0 * mm
    socket_at: Length = 12 * mm
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(at)
        d, length = insert_hole(self.insert)
        self.inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        self.vents = Extrude(pointed(3 * mm, 6 * mm).on(self.body.front, offset=(0 * mm, 3 * mm))
                             .at_each(grid(6, 1, 6 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        socket = (0 * mm, self.socket_at - self.height / 2)
        self.usb = Extrude(pointed(10 * mm, 5 * mm).on(self.body.left, offset=socket), self.wall + 1 * mm, cut=True)
        self.port("board", self.inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("outside", self.body.left)

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)


class Lid(Part):
    width: Length = 76.5 * mm
    depth: Length = 60 * mm
    thickness: Length = 2 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    boss_d: Length = 8 * mm
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        inside = Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall)
        self.lip_pocket = Extrude(inside.on(self.lip.top), self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    usb_gap: Length = 0.5 * mm
    end_gap: Length = 2 * mm
    side_gap: Length = 8 * mm
    standoff: Length = 7 * mm
    headroom: Length = 13 * mm  # above the board: 12mm of components plus 1mm

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,
                         socket_at=board_top + 2 * mm)
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        yield gap(self.pcb.plug, self.case.outside, at_most=1.5 * mm)
        yield fits(self.pcb, inside=self.case, margin=0.3 * mm)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield check("12mm of components clear the lid", self.headroom >= self.pcb.components + 0.5 * mm)


__main_part__ = Enclosure
