"""The sensor board, bought in and populated: an 80 x 60 x 1.6mm FR-4 board with an M3 hole 4mm in from each
corner (72 x 52mm centres), a TO-220 linear regulator (LM7805-class: 12V in, 5V out at 0.4A, so
(12 - 5) x 0.4 = 2.8W) standing upright at one long edge, its tab flush with the edge for a heatsink outside the case, a 2-pole
terminal block for the 12V lead beside it, and an envelope for the rest of its parts (sensor, radio, 3mm tall).

Origin: the board's centre, its underside on z = 0, so the components stand on z = thickness.

Sizes are typical, not a maker's: TO-220 (JEDEC TO-220AB: body 10.2 x 4.6mm, 9.2mm tall, the tab 6.4mm above
it, standing 3mm proud of the board on its leads); the clip-on heatsink first tried is kept below, unused."""
from aicad import (
    M3, Assembly, Box, Datum, Holes, Length, Part, hole, mm,
)


def corners(dx, dy):
    """Four points on a dx by dy rectangle about the origin."""
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"
    material = "fr4"
    width: Length = 80 * mm
    depth: Length = 60 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 72 * mm
    hole_dy: Length = 52 * mm
    parts_h: Length = 3 * mm  # the sensor and radio's envelope over the board

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(hole.clearance(M3, "close"), at=corners(self.hole_dx, self.hole_dy)).through(
            self.board.top)
        # the low parts: an envelope over the board's middle, clear of the holes and the regulator's corner
        self.parts = Box(40 * mm, 30 * mm, self.parts_h).on(self.board.top, offset=(10 * mm, -5 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")
        self.port("top", self.board.top)


class Regulator(Part):
    """A TO-220 regulator, upright: the epoxy body over its leads, the copper tab behind it (+y), the hole in the
    tab above the body. Modelled as one copper part (its tab and leadframe carry the heat)."""

    process = "none"
    material = "copper"
    body_w: Length = 10.2 * mm
    body_d: Length = 4.6 * mm
    body_h: Length = 9.2 * mm
    tab_h: Length = 6.4 * mm
    tab_t: Length = 1.3 * mm
    standoff: Length = 3 * mm  # on its leads, above the board

    def build(self):
        self.leads = Box(self.body_w - 2 * mm, 1 * mm, self.standoff)  # its three leads, as one strip
        self.body = Box(self.body_w, self.body_d, self.body_h).on(self.leads.top)
        self.tab = Box(self.body_w, self.tab_t, self.tab_h).on(
            self.body.top, offset=(0 * mm, (self.body_d - self.tab_t) / 2))
        self.port("foot", self.leads.bottom)
        self.port("back", self.body.back)  # the tab's face, where the heatsink clips on


class ClipHeatsink(Part):
    """A stamped clip-on TO-220 heatsink: a 19 x 19mm aluminium back plate on the tab, two 13mm fins folded
    back from its sides (a U, open away from the regulator). Tried first: in the sealed box the network put the
    regulator at 118 to 241C, so the design now takes an outside heatsink (parts/enclosure.py) and this is
    unused."""

    process = "none"
    material = "aluminium_6061"
    emissivity = 0.9  # black anodised, as clip-on heatsinks are sold
    width: Length = 19 * mm
    height: Length = 19 * mm
    depth: Length = 13 * mm
    t: Length = 1 * mm

    def build(self):
        self.plate = Box(self.width, self.t, self.height)
        # on the back face u is -x, v is +z and n is +y: the box's x, y, z land there
        self.fins = Box(self.t, self.height, self.depth - self.t).on(self.plate.back).at_each(
            [(-(self.width - self.t) / 2, 0 * mm), ((self.width - self.t) / 2, 0 * mm)])
        self.port("face", self.plate.front)


class SensorBoard(Assembly):
    """The populated board: the regulator upright at the +y long edge, its tab's back flush with the board's
    edge, so a heatsink outside the case can reach it through the wall (the enclosure's)."""

    reg_x: Length = -20 * mm

    def build(self):
        self.pcb = Pcb()
        t = self.pcb.thickness
        r = Regulator()
        self.regulator = r.at(self.reg_x, self.pcb.depth / 2 - r.body_d / 2, t)
        self.port("mount", self.pcb.mount)
        self.port("underside", self.pcb.underside)
        self.port("pcb", self.pcb)
        self.port("regulator_back", self.regulator.back)

__main_part__ = SensorBoard

