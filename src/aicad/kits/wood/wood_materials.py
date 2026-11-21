"""The wood kit's materials (open core spec §4.5, O4 plan "Ownership"): the solid woods, by species, with their
densities, typical as before, and their seasonal movement (the kit's properties `shrinkage_radial` and
`shrinkage_tangential`: the Wood Handbook's table 13-5, `aicad.kits.wood.wood_rules.species` reads them); strength-class
timber and the sheet goods are the framing kit's (`aicad.kits.framing.framing_materials`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.wood.wood_rules import SHRINK, shrink
from aicad.materials import DENSITY_UNIT, Material, Property, Value

WOOD = "wood"

PROPERTIES = (
    Property("shrinkage_radial", SHRINK, "a wood's radial dimensional change coefficient: its change across the "
             "growth rings per 1% of moisture content, 6% to 14% (wood.movement)", "wood",
             sourced=True),
    Property("shrinkage_tangential", SHRINK, "a wood's tangential dimensional change coefficient: its change along "
             "the growth rings per 1% of moisture content, 6% to 14% (wood.movement)", "wood",
             sourced=True),
)


def _wood(name: str, density: float, row: str, radial: float, tangential: float) -> Material:
    """A solid wood: its density (g/cm³) and its movement, read from the Wood Handbook's table 13-5's `row`."""
    return Material(name, WOOD, values={"density": Value(density, DENSITY_UNIT), **shrink(row, radial, tangential)})


MATERIALS = (
    _wood("pine", 0.55, "longleaf (southern yellow) pine", 0.00176, 0.00263),  # 1999's row (2021's unread)
    _wood("oak", 0.75, "white oak", 0.00194, 0.00376),  # the built-in "oak" is white oak
    # solid woods (the table example), each typical: the specific gravity at 12% moisture content (the Wood Handbook's
    # table 5-3, remembered: the cloud environment could not open it) times 1.12
    _wood("white_oak", 0.76, "white oak", 0.00194, 0.00376),
    _wood("red_oak", 0.70, "northern red oak", 0.00137, 0.00304),
    _wood("walnut", 0.61, "black walnut", 0.00190, 0.00274),
    _wood("cherry", 0.56, "black cherry", 0.00126, 0.00248),
    _wood("maple", 0.70, "sugar (hard) maple", 0.00165, 0.00353),
    _wood("ash", 0.67, "white ash", 0.00169, 0.00274),
    _wood("beech", 0.72, "American beech", 0.00190, 0.00431),
    _wood("birch", 0.69, "yellow birch", 0.00256, 0.00338),
    _wood("poplar", 0.47, "yellow-poplar", 0.00158, 0.00289),
    _wood("douglas_fir", 0.54, "Douglas-fir (coast)", 0.00165, 0.00267),
    _wood("white_pine", 0.39, "eastern white pine", 0.00071, 0.00212),
)
