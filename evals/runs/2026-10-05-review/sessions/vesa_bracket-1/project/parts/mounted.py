"""The VESA bracket hung from an 18mm plywood shelf with the 24-inch monitor on
it: the context the bracket is made for, built to check that the loads
bear where they should and that nothing collides. The shelf and the monitor
are not made by the shop (`process = "none"`); the monitor is a block with the
mass of a 4kg panel (a 540 x 320 x 50mm block, see project.toml).

The bracket is placed where it hangs: its shelf plate against the shelf's
underside (the shelf's front edge 162mm in front of the hanging plate, its
rear 88mm behind it, a 250mm shelf), and the monitor on the hanging plate's
VESA pattern, its top 20mm under the shelf (assumed, as in the bracket)."""
from aicad import Assembly, Box, Holes, Length, M4, Part, check, deg, gap, joint, mm, no_interference
from parts.vesa_bracket import VesaBracket


class Shelf(Part):
    process = "none"  # bought in: a plywood board
    material = "plywood"

    width: Length = 600 * mm
    depth: Length = 250 * mm
    thick: Length = 18 * mm  # given

    def build(self):
        self.board = Box(self.width, self.depth, self.thick)
        self.port("underside", self.board.bottom, load="up")  # the bracket's plate pushes up on it where it bears


class Monitor(Part):
    process = "none"  # bought in
    material = "monitor"  # a stand-in for 4kg, project.toml

    width: Length = 540 * mm
    height: Length = 320 * mm
    thick: Length = 50 * mm
    pattern: Length = 100 * mm
    pattern_below_top: Length = 150 * mm  # the VESA centre below the top edge (assumed)

    def build(self):
        self.body = Box(self.width, self.thick, self.height)
        # the VESA inserts in its back (n +y, u -x, v +z at the centre), M4, blind 10mm
        centre = self.height / 2 - self.pattern_below_top
        s = self.pattern / 2
        self.inserts = Holes(M4.d - 0.7 * mm, 10 * mm, at=[(-s, centre - s), (s, centre - s), (-s, centre + s),
                                                         (s, centre + s)]).through(self.body.back)
        self.port("back", self.body.back, load="up")  # the bracket holds it up, along the face
        self.port("vesa", self.inserts, hardware=M4)
        self.port("top", self.body.top)


class Mounted(Assembly):
    def build(self):
        self.bracket = VesaBracket()
        self.shelf = Shelf()
        self.monitor = Monitor()
        # the shelf's underside against the bracket's shelf plate: the shelf's middle 71mm in front of the plate's middle
        joint(self.bracket.shelf, self.shelf.underside, offset=(0 * mm, -71 * mm, 0 * mm))
        # the monitor's back on the hanging plate, its VESA pattern on the bracket's
        joint(self.bracket.vesa_pattern, self.monitor.vesa, turn=0 * deg)
        # the bracket's loads restated in the assembly's axes (here the same: z up), to check how it is mounted
        self.port("plate_top", self.bracket.shelf, load="down")
        self.port("plate_front", self.bracket.monitor, load="down")

    def checks(self):
        yield gap(self.bracket.shelf, self.shelf.underside, at_most=0.01 * mm)
        yield gap(self.bracket.monitor, self.monitor.back, at_most=0.01 * mm)
        yield gap(self.monitor.top, self.shelf.underside, at_least=15 * mm, at_most=25 * mm)
        yield no_interference(self.bracket, self.monitor)
        yield no_interference(self.bracket, self.shelf)
        yield no_interference(self.monitor, self.shelf)


__main_part__ = Mounted
