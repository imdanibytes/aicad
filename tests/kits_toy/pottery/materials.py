"""The pottery kit's materials section (open core spec §4.5), as a kit in `src/aicad/kits` declares one: a property
it owns, `firing_shrinkage` (a clay body's linear shrinkage in the kiln, read by its `slip-wall` lint), the model its
lint's figure is (`fired`), and a material it adds, `stoneware` (a clay body), with its density and its firing
shrinkage. A project gives its own in `[materials.<name>]` (`firing_shrinkage = 0.15`, `extends = "stoneware"`)."""
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Model, Property, Value

CLAY = Source("Digitalfire reference library", "stoneware bodies: fired density about 2.3 to 2.5g/cm³, firing "
              "shrinkage about 10 to 13% linear", "typical", note="a toy kit's round figures")

PROPERTIES = (Property("firing_shrinkage", "1", "a clay body's linear shrinkage in the kiln, a fraction (a wall is "
                       "cast that much wider than it fires)", "pottery", example="0.12", sourced=True),)
MODELS = (Model("fired", ("firing_shrinkage",)),)
MATERIALS = (Material("stoneware", "ceramic", values={"density": Value(2.4, DENSITY_UNIT, CLAY),
                                                      "firing_shrinkage": Value(0.12, "1", CLAY)}),)
