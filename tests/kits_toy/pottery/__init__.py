"""The pottery toy kit (open core spec §4.9): clay formed and fired in a kiln, a kit that lives in the tests, never in
`src`, and plugs in with no core edit. O1 gave it its `Kit` and one catalog part (`parts.KilnShelfPost`); O2 its
process, `slipcast` (`slipcast.py`), with a feature (`FootRing`), a lint (`slip-wall`), a drawing note, BOM rows and a
fab-pack file (`kernel.py`); O3 its settings section, `[slipcast]` (`settings.py`); O4 its materials section
(`materials.py`): a property, `firing_shrinkage`, a model, `fired`, and a material, `stoneware`, its lint reads; O5 its
traits section (`traits.py`): `kiln-shelf`, which its part declares, read by the core's stiffness loop by the capability
it declares.

Not registered on import: a test registers it for a block (`aicad.kit.registered(KIT)`)."""
from aicad.kit import Kit
from tests.kits_toy.pottery import materials
from tests.kits_toy.pottery.features import FootRing
from tests.kits_toy.pottery.settings import SETTINGS
from tests.kits_toy.pottery.slipcast import PROCESSES
from tests.kits_toy.pottery.traits import TRAITS

__all__ = ["FootRing"]

KIT = Kit(name="pottery", module=__name__, requires=(), parts="tests.kits_toy.pottery.parts",
          summary="clay slip cast in plaster and fired in a kiln: the slipcast process, a foot ring, kiln furniture",
          processes=PROCESSES, settings=SETTINGS, properties=materials.PROPERTIES, models=materials.MODELS,
          materials=materials.MATERIALS, traits=TRAITS)
