"""The pottery kit's traits section (`Kit.traits`): `kiln-shelf`, kiln furniture that holds a shelf, a rigid block to
the core's stiffness loop by the capability it declares (`rigid-block`), never by its name."""
from aicad.traits import Trait

TRAITS = (
    Trait("kiln-shelf", "kiln furniture holding a kiln shelf: fired refractory, a rigid block to the stiffness loop",
          "", frozenset({"rigid-block"})),
)
