"""The composite kit (the COPV, 2026-10-28): filament-wound pressure vessels: domes, a liner and its plies as
sections to revolve, and their strength.

    from aicad.kits import composite

    DOME = composite.Dome.isotensoid(72.5 * mm, 16 * mm)     # the netting dome for a 16mm polar opening
    VESSEL = composite.Vessel(DOME, 386 * mm,
                              liner=composite.Liner(composite.AL6061_T6, 2.7 * mm),
                              helical=composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm),
                              hoop=composite.Plies(composite.T700_EPOXY, 7, 0.4 * mm),
                              cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.5 * mm))
    self.body = Revolve(VESSEL.liner_section().on(self.axial))              # the liner, solid ...
    self.cavity = Revolve(VESSEL.cavity_section().on(self.axial), cut=True)  # ... and hollowed
    self.plies = Revolve(VESSEL.helical_section().on(self.axial))           # hoop_section(), cover_section()
    yield from VESSEL.checks(working=300 * composite.bar, test=450 * composite.bar, autofrettage=520 * composite.bar)

`Dome` (isotensoid, ellipse, hemisphere, through), `Vessel` (the liner's outside and inside, each ply family's
section, `capacity()`, `angle()`, `helical_t(r)`), `Liner`, `Plies`, the plies `T700_EPOXY` and `EGLASS_EPOXY`
(`Lamina`), the liner metal `AL6061_T6` (`LinerMetal`), and the analysis: `netting(vessel, p)`, `VesselShell(vessel)`
(the whole wall, ends included, sharing the pressure with a yielding liner: `path`, `burst`, and `stretch`, a
`Stretch`) and `bridging(vessel)`; and `wound(plies, onto=)`, in an Assembly's build(): the plies are wound on that part for good (a build order takes them
off together).
`aicad help composite` is the page."""
from aicad.core.units import Quantity
from aicad.kit import Kit, register
from aicad.kits.composite.analysis import State, Stretch, VesselShell, bridging, netting
from aicad.kits.composite.dome import Dome
from aicad.kits.composite.joints import wound
from aicad.kits.composite.materials import (AL6061_T6, EGLASS_EPOXY, T700_EPOXY, TI6AL4V, CompositeError, Lamina,
                                            LinerMetal)
from aicad.kits.composite.vessel import Liner, Plies, Vessel

from aicad.core.units import bar  # noqa: E402, F401 (1 bar = 0.1MPa: `composite.bar` is `aicad.bar`)

__all__ = [
           "AL6061_T6",
           "EGLASS_EPOXY",
           "T700_EPOXY",
           "TI6AL4V",
           "CompositeError",
           "Dome",
           "Lamina",
           "Liner",
           "LinerMetal",
           "Plies",
           "State",
           "Stretch",
           "Vessel",
           "VesselShell",
           "bar",
           "bridging",
           "netting",
           "wound",
]

from aicad.kits.composite.composite_process import PROCESSES  # noqa: E402 (its processes, declared beside it)
from aicad.kits.composite import composite_materials  # noqa: E402 (its materials, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/composite.kit`
KIT = register(Kit(
    name="composite", module=__name__, joins=("aicad.kits.composite.joints:joins",),
    summary="filament-wound pressure vessels: domes, a liner and its plies, burst, autofrettage and liner fatigue",
    processes=PROCESSES, materials=composite_materials.MATERIALS,
    stops=("bad-winding",)))  # a dome, ply, liner or wound vessel refused at its line
