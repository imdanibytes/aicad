"""The fuel injector: a bought port injector of the Bosch EV14 class (top feed, 14mm O-ring bores both ends, a twin
spray for a four valve head), drawn as its envelope about its own z: the nozzle's tip at z 0, the lower spigot in the
manifold's boss with its O-ring, the body and its connector, the upper spigot in the rail's cup with its O-ring.

The figures are the class's, from memory of Bosch's EV14 drawings (the "standard" length, about 49mm between the
O-rings' ends, the 14mm bores; the makers' pages could not be fetched from this box: the issues list): a maker's
drawing governs. Both O-rings are static piston glands (`fluid.Gland`), their grooves in the injector."""
from aicad import Box, Datum, Part, Revolve, Sketch, mm
from aicad.core.sources import Source
from aicad.kits import fluid
from model.intake.dims import CUP_BORE, CUP_MOUTH, INJECTOR_BORE, INJECTOR_L
from model.seals import seated_section

SOURCE = Source("Bosch EV14 port fuel injector, the class's drawing", "top feed, O-ring bores 14mm both ends, about "
                "49mm from the nozzle to the top, the body about 17mm across", "typical",
                note="from memory of Bosch Motorsport's EV14 data and the aftermarket's drawings; not fetched")
LOWER_GLAND = fluid.Gland(fluid.oring(9.5 * mm, 2.62 * mm), "piston", INJECTOR_BORE * mm, service="static")
UPPER_GLAND = fluid.Gland(fluid.oring(9.5 * mm, 2.62 * mm), "piston", CUP_BORE * mm, service="static")
LOWER_RING = 5.0        # the lower O-ring's groove, its bottom up from the tip
UPPER_RING = 43.0       # the upper's
SPIGOT_TOP = 16.0       # the lower spigot, from the tip; the body from here
BODY_TOP = CUP_MOUTH - 1.0  # the body, to 1mm short of the rail cup's mouth; the upper spigot on up to the top
BODY_D = 17.0
CONNECTOR = (12.0, 11.0, 12.0)  # the connector's housing off the body's side: out, across, along


class Injector(Part):
    process = "none"
    material = "steel"
    bought_source = SOURCE

    def build(self):
        axis = Datum.axial("+z")
        self.axis = axis
        r1, r2 = LOWER_GLAND.part_d.value / 2, UPPER_GLAND.part_d.value / 2
        path = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((r1 * mm, 0 * mm)).line_to((r1 * mm, SPIGOT_TOP * mm))
                .line_to((BODY_D / 2 * mm, SPIGOT_TOP * mm)).line_to((BODY_D / 2 * mm, BODY_TOP * mm))
                .line_to((r2 * mm, BODY_TOP * mm)).line_to((r2 * mm, INJECTOR_L * mm))
                .line_to((0 * mm, INJECTOR_L * mm)).close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.body = Revolve(path.on(self.xz))
        self.lower_groove = Revolve(seated_section(LOWER_GLAND, LOWER_RING).on(axis), cut=True)
        self.upper_groove = Revolve(seated_section(UPPER_GLAND, UPPER_RING).on(axis), cut=True)
        out, across, along = CONNECTOR
        self.connector = Box(out * mm, across * mm, along * mm).at((BODY_D / 2 + out / 2 - 1) * mm, 0 * mm,
                                                                   (SPIGOT_TOP + 3) * mm)
        self.tip_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("tip", self.tip_at)

    @property
    def designation(self) -> str:
        return "fuel injector, EV14 class, top feed, twin spray, 14mm O-ring bores"
