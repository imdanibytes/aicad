"""The spin-on oil filter and its nipple. The nipple: a hollow steel stud, 3/4-16 UNF both ends, screwed 18mm into the
housing's boss, its bore the filtered oil's way back. The filter: Ø76 x 100 (a Mann W 712 size), its can's base plate
threaded on the nipple, its gasket on the boss's face round the groove, its inlet holes over the groove; drawn as
its can (the element inside not drawn: the can is hollow, the oil's way through it from the inlet holes to the
centre). Both built along their own z from the boss's face (z 0) out (the engine's -x), placed `axis="-x"`."""
from aicad import Cylinder, Extrude, Holes, Part, Sketch, hole, mm, thread
from model.frames import auto, pattern
from model.lubrication.dims import (
    FILTER_D,
    FILTER_L,
    FILTER_THREAD,
    GROOVE,
    NIPPLE_BORE,
    NIPPLE_IN,
    NIPPLE_L,
)

UNF34 = thread.unified(FILTER_THREAD)
BASE_T = 4.0            # the can's base plate (its threaded hub)
GASKET = (31.0, 36.0, 3.0)  # the gasket's inner and outer radius, thickness


class FilterNipple(Part):
    process = "turn"
    material = "steel"
    traits = frozenset({"threaded"})  # `aicad.traits`: in the housing's tap and the filter's hub, found thread relations
    modelled = False  # drawn at its major diameter

    def thread_spec(self):
        """Its thread, 3/4-16 UNF both ends."""
        return UNF34

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z: its whole length, NIPPLE_IN into the housing to its end."""
        return -NIPPLE_IN, NIPPLE_L - NIPPLE_IN

    def build(self):
        self.stud = Cylinder(UNF34.d / 2, NIPPLE_L * mm).at(0 * mm, 0 * mm, -NIPPLE_IN * mm)
        self.bore = Holes(NIPPLE_BORE * mm).through(self.stud.start)

    @property
    def designation(self) -> str:
        return f"oil filter nipple {FILTER_THREAD} x {NIPPLE_L:g}, hollow"


class OilFilter(Part):
    process = "none"
    material = "steel"

    def build(self):
        g0, g1, gt = GASKET
        self.gasket = Extrude(Sketch.circle(g1 * mm).at(0 * mm, 0 * mm, 0 * mm), gt * mm)
        self.gasket_hole = Holes(2 * g0 * mm, depth=gt * mm).through(auto(self, 0, 0, 0, '-z'))
        self.can = Cylinder(FILTER_D / 2 * mm, (FILTER_L - gt) * mm).at(0 * mm, 0 * mm, gt * mm)
        self.inside = Holes((FILTER_D - 2) * mm, depth=(FILTER_L - gt - 1 - BASE_T) * mm).through(
            auto(self, 0, 0, gt + BASE_T, '-z'))
        self.hub = Holes(hole.tapped(UNF34), depth=BASE_T * mm).through(auto(self, 0, 0, gt, "-z"))  # through the base
        r = (GROOVE[0] + GROOVE[1]) / 2
        inlets_at_f, inlets_at_o = pattern(self, "inlets_at", (0, 0, gt), '-z',
            [((r * mm * c) / mm, (r * mm * s) / mm, gt) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1))])
        self.inlets = Holes(6 * mm, depth=BASE_T * mm, at=inlets_at_o).through(inlets_at_f)
        self.port("seat", auto(self, 0, 0, 0, '-z'))

    @property
    def designation(self) -> str:
        return f"spin-on oil filter, {FILTER_THREAD}, Ø{FILTER_D:g} x {FILTER_L:g}"
