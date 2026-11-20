"""The mould kit's materials (open core spec §4.5, O4 plan "Ownership"): the elastomer compounds, with their densities,
typical as before.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import dense

ELASTOMER = "elastomer"


MATERIALS = (
    # the hose valve's seals (typical): an NBR 70 Shore A O-ring compound 1.2 to 1.3
    dense("nbr", ELASTOMER, 1.25),
    # the tire example's elastomers, each typical: carbon-black filled compounds run 1.10 to 1.20g/cm³ (a tread's
    # SBR/BR about 1.15, a sidewall's NR/BR about 1.12, a bead apex's hard filler about 1.20, a halobutyl inner liner
    # about 1.12; assumed: the makers' compound sheets are not open, so these are typical, not read)
    dense("tread_compound", ELASTOMER, 1.15),
    dense("sidewall_compound", ELASTOMER, 1.12),
    dense("apex_compound", ELASTOMER, 1.20),
    dense("liner_compound", ELASTOMER, 1.12),
    # the rubber a ply's cords are calendered into (typical, as the compounds above)
    dense("skim_compound", ELASTOMER, 1.15),
)
