"""The framing kit's materials (open core spec §4.5, O4 plan "Ownership"): structural softwood by strength class and
the sheet goods, with their densities, typical as before. The solid woods by species are the wood kit's.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import dense


TIMBER, BOARD = "timber", "board"

MATERIALS = (
    # structural softwood by strength class, each its mean density (EN 338's C16 370 and C24 420kg/m3; typical, the
    # standard is sold: TDUK's and Polarlog's tables give them), and spruce-pine-fir dimensional lumber (typical, about
    # 420kg/m3 dry): the framing kit's members (`aicad.kits.framing`)
    dense("c16", TIMBER, 0.37),
    dense("c24", TIMBER, 0.42),
    dense("spf", TIMBER, 0.42),
    dense("plywood", BOARD, 0.60),
    # typical: OSB/3 (EN 300), about 600 to 650kg/m³ (makers' datasheets: West Fraser's SterlingOSB Zero, Kronospan's
    # OSB/3, remembered: the cloud environment could not open them; EN 300 sets no density): the shed's floor deck and
    # roof sheathing (`process = "board"`)
    dense("osb3", BOARD, 0.62),
    # typical: fibreboards, each from a maker's datasheet. MDF: Roseburg Arreis, 753 and 726 kg/m³ (its two mills'
    # averages for 3/4in panels, ANSI A208.2 Grade 130). HDF (thin, dry-process): Kronospan-MOFA Thin HDF v5.5
    # (2020), 820 to 870 kg/m³ by grade, 855 its standard PLUS (EN 323). Hardboard (wet-process, Masonite; EN 622-2
    # HB): at least 900 kg/m³ (EN 316's hardboard; Finnish Fibreboard LION Oil Tempered, ≥ 900), up to about 1040
    # tempered (Wikipedia, Hardboard)
    dense("mdf", BOARD, 0.75),
    dense("hdf", BOARD, 0.86),
    dense("hardboard", BOARD, 0.95),
)
