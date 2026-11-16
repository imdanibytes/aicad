"""The router's free thermal growth (the growth kit, `aicad.kits.growth`): the thermal variant's temperatures (its
heats stated, its parts in still 30°C room air) and the machine's free expansion from its base plate, against the
20°C it is drawn at.

    aicad analyse variants/growth_router.py --facet shift,strain

Each part's strain and each port's shift: the cutter's tip among them, which sinks into the work or lifts from it as
the machine warms up (its band is wide: the network's temperature bands are). Free expansion only: no thermal stress,
no bowing where two paths through the frame meet. Its own checks are the thermal variant's and the growth alone (the
router's are `parts/router.py`'s); it lives outside parts/, as the thermal router does."""
from aicad.kits import growth
from variants.thermal_router import ThermalRouter


class GrowthRouter(ThermalRouter):
    def checks(self):
        yield from super().checks()
        yield growth.free(anchor=self.base)


__main_part__ = GrowthRouter
