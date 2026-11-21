"""The weld kit's part traits (open core spec §4.6; `Kit(traits=...)`): its tube, with the capabilities the core's
checks (and the mech kit's, which does not require this one) read it by (`aicad.traits.CAPABILITIES`). Pure Python."""
from aicad.traits import Trait

TRAITS = (
    Trait("tube", "a welded tube cut from stock: its bore is its stock's, never a pocket (drawings); its copes and "
          "templates (the weld fab pack)", "bore, centreline, wall_stations (with butt)",
          frozenset({"stock-bore", "tube-member"})),
)
