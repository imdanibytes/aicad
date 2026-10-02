"""A printed PETG case for a 70 x 40 x 1.6mm board with four M3 holes on a 62 x 32mm
rectangle and 12mm of components above it. The board sits on four standoffs with
heat-set inserts; a 10 x 5mm opening in the left end admits a USB connector; pointed
vents in both long walls; the lid, a plate with a locating lip, is screwed down with
four M3 screws through clearance holes into inserts in corner bosses that rise to the rim."""
from aicad import (M3, M3_HEATSET, Assembly, Bolt, Box, Cylinder, Datum, Extrude, Holes, Insert, Length, Part, Shell,
                   Sketch, check, clearance, deg, fits, grid, insert_hole, joint, min_wall, mm, no_interference)


def corners(dx, dy):
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height opening about the origin with a 45deg pointed top (prints without support)."""
    w, h = width / 2, height / 2
    return Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h)).close()


class Pcb(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    width: Length = 70 * mm
    depth: Length = 40 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 62 * mm
    hole_dy: Length = 32 * mm
    bolt: Bolt = M3

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)


class Case(Part):
    """An open box printed floor down: standoffs for the board, bosses in the corners up to the rim."""

    width: Length = 89 * mm
    depth: Length = 59 * mm
    height: Length = 23.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 7 * mm
    boss_d: Length = 7 * mm
    hole_dx: Length = 62 * mm
    hole_dy: Length = 32 * mm
    usb_w: Length = 10 * mm
    usb_h: Length = 5 * mm
    usb_at: Length = 12 * mm  # the opening's centre above the bed
    vent_at: Length = 14 * mm  # the vents' centre above the bed
    insert: Insert = M3_HEATSET

    def boss_xy(self):
        return corners(self.width - 2 * self.wall - self.boss_d, self.depth - 2 * self.wall - self.boss_d)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.boss_xy())
        d, length = insert_hole(self.insert)
        self.board_inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.top)
        # cuts overshoot the wall into the cavity
        self.vents = Extrude(pointed(3 * mm, 6 * mm).on(self.body.front, offset=(0 * mm, self.vent_at - self.height / 2))
                             .at_each(grid(8, 1, 6 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.vents_back = Extrude(pointed(3 * mm, 6 * mm).on(self.body.back, offset=(0 * mm, self.vent_at - self.height / 2))
                                  .at_each(grid(8, 1, 6 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.usb = Extrude(Sketch.rect(self.usb_w, self.usb_h).on(self.body.left, offset=(0 * mm, self.usb_at - self.height / 2)),
                           self.wall + 1 * mm, cut=True)
        # a flat 10mm roof is a bridge, within the guide's ~10mm; the lint ignores bridges
        self.allow("potential-overhang", reason="the USB opening's flat 10mm roof is a short bridge")
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)
        yield check("the USB opening leaves 2mm of wall above and below it",
                    self.usb_at - self.usb_h / 2 >= 2 * mm and self.height - (self.usb_at + self.usb_h / 2) >= 2 * mm)


class Lid(Part):
    """A plate with a ring lip that drops inside the case wall, notched round the corner bosses; plate down."""

    width: Length = 89 * mm
    depth: Length = 59 * mm
    thickness: Length = 2.4 * mm
    wall: Length = 2 * mm
    boss_d: Length = 7 * mm
    gap: Length = 0.3 * mm
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    bolt: Bolt = M3

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        self.plate = Box(self.width, self.depth, self.thickness)
        at = corners(self.width - 2 * self.wall - self.boss_d, self.depth - 2 * self.wall - self.boss_d)
        cx, cy = at[-1][0] - (self.boss_d + 1 * mm) / 2, at[-1][1] - (self.boss_d + 1 * mm) / 2  # the notch's inner corner
        hw, hd = w / 2, d / 2
        outline = (Sketch.path(start=(-cx, -hd)).line_to((cx, -hd)).line_to((cx, -cy)).line_to((hw, -cy)).line_to((hw, cy))
                   .line_to((cx, cy)).line_to((cx, hd)).line_to((-cx, hd)).line_to((-cx, cy)).line_to((-hw, cy))
                   .line_to((-hw, -cy)).line_to((-cx, -cy)).close())
        self.lip = Extrude(outline.on(self.plate.top), self.lip_depth)  # the lip, notched round the four corner bosses
        inside = Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall)
        self.lip_pocket = Extrude(inside.on(self.lip.end), self.lip_depth, cut=True)
        self.screws = Holes(clearance(self.bolt), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)  # the plate's top: its faces are split by the cuts
        self.port("seat", self.top_plane)

    def checks(self):
        yield min_wall()


class Enclosure(Assembly):
    wall: Length = 2 * mm
    gap: Length = 7.5 * mm  # board edge to inner wall (the corner bosses need it)
    standoff: Length = 7 * mm  # the insert holes (5.7mm + 1mm) stay blind over a wall-thick floor
    headroom: Length = 13 * mm  # above the board: 12mm of components and 1mm to spare

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + 2 * (self.gap + self.wall)
        depth = self.pcb.depth + 2 * (self.gap + self.wall)
        self.case = Case(width=width, depth=depth, height=self.wall + self.standoff + self.pcb.thickness + self.headroom,
                         wall=self.wall, standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         usb_at=self.wall + self.standoff + self.pcb.thickness + 2.5 * mm)
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        yield fits(self.pcb, inside=self.case, margin=2 * mm)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield check("12mm of components fit above the board", self.headroom >= 12 * mm)
        yield check("the corner bosses clear the board's corners",
                    2 ** 0.5 * (self.gap - self.case.boss_d / 2) >= self.case.boss_d / 2 + 2 * mm)


__main_part__ = Enclosure


# M2d criterion 2 annotation (Decision for the user 2), from here to the end of the file; nothing above
# it changes. The board declares its USB-C socket's mouth at the board's left end (past it by the
# socket's `overhang`, where the board has one), 2.5mm above the board, at the opening's height, n out
# of the socket; the assembly places a Plug in it. Nothing else changes.
from aicad import USB_C  # noqa: E402
from aicad.kits.electronics import Plug  # noqa: E402

_Pcb, _Enclosure = Pcb, Enclosure


class Pcb(_Pcb):
    def build(self):
        super().build()
        mouth = (-self.width / 2 - getattr(self, "overhang", 0 * mm), 0 * mm, self.thickness + 2.5 * mm)
        self.usb_mouth = Datum.frame(at=mouth, normal="-x")
        self.port("usb", self.usb_mouth, hardware=USB_C)


class Enclosure(_Enclosure):
    def build(self):
        super().build()
        self.plug = Plug(connector=USB_C)
        joint(self.pcb.usb, self.plug.tip)


__main_part__ = Enclosure
