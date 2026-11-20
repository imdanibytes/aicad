"""The composite kit's materials (open core spec §4.5, O4 plan "Ownership"): fibre-reinforced plies and the fibres
themselves, with their densities, typical as before.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import dense


COMPOSITE, FIBRE = "composite", "fibre"

MATERIALS = (
    # the COPV's wound plies (typical): T700S carbon in epoxy at 60% fibre by volume (1.80 x 0.6 + 1.20 x 0.4), E-glass
    # in epoxy at 55% (2.54 x 0.55 + 1.20 x 0.45)
    dense("carbon_epoxy", COMPOSITE, 1.56),
    dense("glass_epoxy", COMPOSITE, 1.94),
    # cords (typical): PET (polyester) 1.38, nylon 6.6 1.14 (handbook densities of the fibres): a tire's plies
    dense("polyester", FIBRE, 1.38),
    dense("pa66", FIBRE, 1.14),
)
