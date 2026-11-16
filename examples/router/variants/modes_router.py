"""The vibration kit's example (analysis layer spec §4 P8, `aicad help vibration`): the router as built, its first
mode as a facet, `first_mode[structure]`, read from the wood cut's `tip_ok` loop, and held over 30Hz.

    aicad analyse variants/modes_router.py

f1 is the lowest of that `tip_ok`'s "first mode" lines (each load direction at its worst pose), the same model and
the same numbers (`tests/analysis/test_vibration_router_golden.py` holds them identical), with its band from
Dunkerley's and Rayleigh's bounds. The loop's members read their modulus by facet name: an analysis that writes
`modulus` in these checks() would be read here.

Its own checks are the tip's (with the `screw_fits` torques it reads) and the vibration ones; the router's are
`parts/router.py`'s. It lives outside parts/, as the weak and thermal routers do."""
from aicad import *
from aicad.kits import vibration
from parts.router import Router


class ModesRouter(Router):
    def checks(self):
        declared = list(super().checks())
        tip = next(d for d in declared if getattr(d, "label", None) == "tip_ok wood")
        yield tip
        yield from tip.depends_on(declared)
        yield vibration.modes(of=tip)
        yield vibration.mode_ok(at_least=30 * Hz)
