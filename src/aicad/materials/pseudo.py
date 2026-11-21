"""Pseudo-materials (open core spec §2 "Pseudo-materials"): effective densities of bought-in envelopes, so a part's
solid body weighs what the part does. Not materials: family `pseudo`, each owned with the parts that read it (open
core O5): the core's here, `pcb_assembly` (the electrics' boxed modules and boards, core until milestone B); the mech
kit's motors, bearings, belts and servos and the cnc kit's spindles and extrusions in their kits' materials
(`Kit(materials=...)`), made with `pseudo` and `fitted`.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Value, dense

PSEUDO = "pseudo"
PROPERTIES, MODELS, VALUES = (), (), ()


def pseudo(name: str, density: float, extends: str | None = None) -> Material:
    """A pseudo-material: `density` g/cm³, effective (family `pseudo`), extending `extends`' other values."""
    return dense(name, PSEUDO, density, extends)


def fitted(name: str, density: float, how: str) -> Material:
    """A pseudo-material whose density says how it was fitted (`how`: `aicad help materials` prints it)."""
    return Material(name, PSEUDO, values={"density": Value(density, DENSITY_UNIT, Source(EFFECTIVE, how, "typical"))})


EFFECTIVE = "an effective density, not a material's"


MATERIALS = (
    # typical: an effective density of a populated controller board (G2b: the cnc kit's Board; the electrics' boxed
    # modules), fitted so a Board reads the Uno's 25g (Arduino's listed weight) over its solid outline x components
    # envelope (70.7cm3, its wells narrowed by its edge holes: `cnc.boards.well_d`); the PCB (fr4, 1.85) is a tenth
    # of that volume, the components envelope is mostly air
    pseudo("pcb_assembly", 0.354),
)
