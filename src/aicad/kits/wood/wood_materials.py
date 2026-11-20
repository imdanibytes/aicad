"""The wood kit's materials (open core spec §4.5, O4 plan "Ownership"): the solid woods, by species, with their
densities, typical as before. Their seasonal movement is `aicad.kits.wood.wood_rules.SPECIES`; strength-class timber
and the sheet goods are the framing kit's (`aicad.kits.framing.framing_materials`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import dense

WOOD = "wood"


MATERIALS = (
    dense("pine", WOOD, 0.55),
    dense("oak", WOOD, 0.75),
    # solid woods (the table example), each typical: the specific gravity at 12% moisture content (the Wood Handbook's
    # table 5-3, remembered: the cloud environment could not open it) times 1.12
    dense("white_oak", WOOD, 0.76),
    dense("red_oak", WOOD, 0.70),
    dense("walnut", WOOD, 0.61),
    dense("cherry", WOOD, 0.56),
    dense("maple", WOOD, 0.70),
    dense("ash", WOOD, 0.67),
    dense("beech", WOOD, 0.72),
    dense("birch", WOOD, 0.69),
    dense("poplar", WOOD, 0.47),
    dense("douglas_fir", WOOD, 0.54),
    dense("white_pine", WOOD, 0.39),
)
