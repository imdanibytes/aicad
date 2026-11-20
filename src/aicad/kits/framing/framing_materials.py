"""The framing kit's materials (open core spec §4.5, O4 plan "Ownership"): structural softwood by strength class and
the sheet goods, with their densities, typical as before, the engineered sheets' movement (none: the wood kit's
`shrinkage_radial` and `shrinkage_tangential`), and the kit's own properties the nails and beams read: the
characteristic density `rho_k` and shear strength `fv_k`. The solid woods by species are the wood kit's.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.framing.framing_rules import EC5_SHEAR
from aicad.kits.wood.wood_rules import ENGINEERED, shrink
from aicad.materials import DENSITY_UNIT, Material, Property, Value

RHO = "kg/m³"
PROPERTIES = (
    Property("rho_k", RHO, "its characteristic density ρk (EN 338's strength classes, a sheet's): a nail's embedment, "
             "withdrawal and head pull-through (EN 1995-1-1 8.3)", "framing"),
    Property("fv_k", "MPa", "its characteristic shear strength f_v,k (EN 338): a beam's shear (EN 1995-1-1 6.1.7)",
             "framing"),
)


TIMBER, BOARD = "timber", "board"


def _density(density: float, rho_k: float | None = None, fv_k: float | None = None) -> dict:
    """A material's density (g/cm³) and, where given, its characteristic density (kg/m³) and shear strength (MPa)."""
    out = {"density": Value(density, DENSITY_UNIT)}
    if rho_k is not None:
        out["rho_k"] = Value(rho_k, RHO)
    if fv_k is not None:
        out["fv_k"] = Value(fv_k, "MPa", EC5_SHEAR)
    return out


def _sheet(name: str, density: float, row: str, rho_k: float | None = None) -> Material:
    """An engineered sheet: its density (g/cm³), no movement in its plane (`ENGINEERED`), named `row`, and its
    characteristic density (kg/m³) where the nails read one."""
    return Material(name, BOARD, values={**_density(density, rho_k), **shrink(row, 0.0, 0.0, ENGINEERED)})

MATERIALS = (
    # structural softwood by strength class, each its mean density (EN 338's C16 370 and C24 420kg/m3; typical, the
    # standard is sold: TDUK's and Polarlog's tables give them), and spruce-pine-fir dimensional lumber (typical, about
    # 420kg/m3 dry): the framing kit's members (`aicad.kits.framing`). Their characteristic densities (the timber
    # card's C16, Polarlog's; C24 350) and shear strengths (EN 338, `EC5_SHEAR`): a member of no strength class (spf)
    # reads 350kg/m3 (`framing_rules.RHO_K_DEFAULT`) and C16's shear strength
    Material("c16", TIMBER, values=_density(0.37, 310.0, 3.2)),
    Material("c24", TIMBER, values=_density(0.42, 350.0, 4.0)),
    Material("spf", TIMBER, values=_density(0.42)),
    # an exterior softwood plywood's characteristic density, its embedment strength and a nail head's pull-through
    # (typical, from memory: EN 12369-2 gives none; a maker's declaration governs)
    _sheet("plywood", 0.60, "plywood", 410.0),
    # typical: OSB/3 (EN 300), about 600 to 650kg/m³ (makers' datasheets: West Fraser's SterlingOSB Zero, Kronospan's
    # OSB/3, remembered: the cloud environment could not open them; EN 300 sets no density): the shed's floor deck and
    # roof sheathing (`process = "board"`)
    # and its characteristic density 550kg/m3, for a nail head's pull-through (typical, from memory)
    Material("osb3", BOARD, values=_density(0.62, 550.0)),
    # typical: fibreboards, each from a maker's datasheet. MDF: Roseburg Arreis, 753 and 726 kg/m³ (its two mills'
    # averages for 3/4in panels, ANSI A208.2 Grade 130). HDF (thin, dry-process): Kronospan-MOFA Thin HDF v5.5
    # (2020), 820 to 870 kg/m³ by grade, 855 its standard PLUS (EN 323). Hardboard (wet-process, Masonite; EN 622-2
    # HB): at least 900 kg/m³ (EN 316's hardboard; Finnish Fibreboard LION Oil Tempered, ≥ 900), up to about 1040
    # tempered (Wikipedia, Hardboard)
    _sheet("mdf", 0.75, "MDF"),
    _sheet("hdf", 0.86, "HDF"),
    _sheet("hardboard", 0.95, "hardboard"),
)
