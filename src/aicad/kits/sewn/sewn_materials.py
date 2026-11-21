"""The sewn kit's materials (open core spec §4.5, O4 plan "Ownership"): its fabrics, with their densities, typical as
before.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import dense

MATERIALS = (
    # typical: a 12oz/yd² polyester (or cotton) duck canvas, about 407 g/m² and about 1mm thick, so about 0.40g/cm³
    # over its thickness (assumed: no maker's sheet read; 10 to 12oz duck runs 340 to 410 g/m², 0.8 to 1.1mm): a
    # sewn panel's (`aicad.kits.sewn`) weight per area is this times its thickness
    dense("polyester_canvas", "textile", 0.40),
)
