"""The controller: a 60 x 55mm board (the brief's) on four standoffs under a printed cover.

Intake. Given: a 60 x 55mm controller board under a printed cover; PETG, FDM, a 0.4mm nozzle; the machine on a desk; every
screw reachable. Assumed (typical, labelled): the board's four M3 holes 3.5mm in from its corners, 1.6mm FR4 (hole.clearance
close), its tallest part 14mm (a stepper-driver shield's headers and terminals: Arduino-and-CNC-shield class), cables for
USB, power and two motors leaving through a notch in the cover's +x wall.

Options. (1) A box (case + lid) with the board in it, as housing-electronics does, or (2) a cover only, the base the
floor: chosen, because the machine's base is already a printed plate and a second floor would be a second set of
screws; the cover is an open-bottom shell on four M3x25 into heat-set inserts in the base. (3) Snap-on cover: not
chosen, a cover that comes off to reach the board's screws should be screwed, not snapped.

The board stands on four 8mm standoffs 5mm tall, an M3 heat-set insert in each (the base's, parts/plotter.py's `Base`),
M3x8 through its holes; the cover's four corner bosses carry M3x25 down through its roof, counterbored, into inserts in
the base. The cover is printed roof down (print_direction -z), so its vents and counterbores start on the bed."""
from aicad import M3, Box, Cylinder, Extrude, Holes, Part, Shell, Sketch, check, grid, hole, min_wall, mm, xyz

BOARD_L, BOARD_W = 60 * mm, 55 * mm
HOLE_IN = 3.5 * mm  # the board's holes in from its edges (typical)
PARTS_H = 14 * mm  # the board's tallest part (assumed, typical)
BOARD_T = 1.6 * mm  # FR4 (typical)

STANDOFF_H, STANDOFF_D = 4 * mm, 8 * mm  # 8mm round an M3 insert's 4.2mm hole (housing-electronics: 8 to 9mm)
WALL = 2.4 * mm  # six lines at 0.4mm, 2mm or more where a screw goes through
COVER_L, COVER_W = 84 * mm, 80 * mm  # outside: x, y
COVER_H = STANDOFF_H + BOARD_T + PARTS_H + 1.4 * mm + WALL  # the board's parts 1.4mm under the roof
BOSS_D = 8 * mm
BOSS_X, BOSS_Y = 36 * mm, 34 * mm  # the cover screws, outside the board's corners (30, 27.5)
HOLE_X, HOLE_Y = BOARD_L / 2 - HOLE_IN, BOARD_W / 2 - HOLE_IN  # the board's holes about its centre: 26.5, 24


class ControllerBoard(Part):
    """The controller board, bought in (the brief's 60 x 55mm): its own M3 holes drilled from the top, a components envelope
    PARTS_H tall on it; origin at the middle of its underside. Sizes other than 60 x 55 are assumed (typical)."""

    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(BOARD_L, BOARD_W, BOARD_T)
        self.holes = Holes(hole.clearance(M3, "close"), at=[xyz(x=x, y=y) for x, y in board_points()]
                           ).through(self.board.top)
        self.parts = Box(BOARD_L - 4 * mm, BOARD_W - 4 * mm, PARTS_H).on(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")  # its weight: the standoffs push up on it


def board_points() -> list:
    return [(sx * HOLE_X, sy * HOLE_Y) for sx in (-1, 1) for sy in (-1, 1)]


def cover_points() -> list:
    return [(sx * BOSS_X, sy * BOSS_Y) for sx in (-1, 1) for sy in (-1, 1)]


def pointed(width, height):
    """A width x height arch, a 45deg point on its top, its base 1mm below the origin (so a cut opens the edge)."""
    w = width / 2
    return (Sketch.path(start=(-w, -1 * mm)).line_to((w, -1 * mm)).line_to((w, height)).line_to((0 * mm, height + w))
            .line_to((-w, height)).close())


class Cover(Part):
    """The controller's cover: an open-bottom shell 84 x 80 x 24.4mm over the board, four corner bosses with M3
    clearance holes counterbored from the roof, 3mm vent slots in the roof, a pointed cable notch low in the +x wall.
    Origin at the middle of its open bottom; printed roof down (the vents and counterbores start on the bed)."""

    process = "fdm"
    print_direction = (0, 0, -1)

    def build(self):
        self.body = Box(COVER_L, COVER_W, COVER_H)
        self.cavity = Shell(self.body.bottom, WALL)
        roof = self.cavity.inner(self.body.top)
        self.bosses = Cylinder(BOSS_D / 2, COVER_H - WALL).on(roof).at_each(
            [xyz(x=x, y=y) for x, y in cover_points()])
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=y) for x, y in cover_points()]
                            ).through(self.body.top)
        self.allow("potential-overhang", on=self.screws,
                   reason="each counterbore's floor on the roof-down print: a 6.2mm round bridge, under 10mm")
        self.vents = Extrude(Sketch.slot(34 * mm, 3 * mm).on(self.body.top).at_each(grid(1, 5, 0 * mm, 7 * mm)),
                             WALL + 1 * mm, cut=True)
        self.notch = Extrude(pointed(26 * mm, 8 * mm).on(self.body.right, offset=xyz(y=0 * mm, z=0 * mm)),
                             WALL + 1 * mm, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the board keeps 0.5mm or more from the cover's inner walls (typical)",
                    min((COVER_L - 2 * WALL - BOARD_L) / 2, (COVER_W - 2 * WALL - BOARD_W) / 2) >= 0.5 * mm)
        yield check("the roof's inside clears the board's tallest part by 1mm or more (typical)",
                    COVER_H - WALL - STANDOFF_H - BOARD_T - PARTS_H >= 1 * mm)
        yield check("the cover's bosses stand outside the board's outline, 2mm or more clear (typical)",
                    BOSS_X - BOSS_D / 2 - BOARD_L / 2 >= 2 * mm)
