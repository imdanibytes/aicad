"""The `aicad.parts` catalogue's pseudo-materials (open core spec §2 "Pseudo-materials", O4 plan "Ownership"): effective
densities of bought-in envelopes, so a part's solid body weighs what the part does. Not materials: family `pseudo`,
owned by the core with the catalogue until open core O5 splits it (and bought parts carry their own mass). The
catalogue's extrusions extend EN AW-6063 (`aicad.materials.core`): its stiffness and strength are theirs.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Value, dense

PSEUDO = "pseudo"
PROPERTIES, MODELS, VALUES = (), (), ()


def _p(name: str, density: float, extends: str | None = None):
    return dense(name, PSEUDO, density, extends)


def _fitted(name: str, density: float, how: str) -> Material:
    """A pseudo-material whose density says how it was fitted (`how`: `aicad help materials` prints it)."""
    return Material(name, PSEUDO, values={"density": Value(density, DENSITY_UNIT, Source(EFFECTIVE, how, "typical"))})


EFFECTIVE = "an effective density, not a material's"


MATERIALS = (
    # a stepper's 280g over aicad.parts.Nema(17)'s 40mm body (73.9cm³; Leison/Hanpose 17HS4401: its 34 and 48mm
    # motors read 240 and 334g against 220 and 350g)
    _fitted("stepper_motor", 3.79, "fitted so aicad.parts.Nema(17, 40mm) weighs a NEMA 17-40's 280g; a NEMA 23-55's "
            "~575g from it is an estimate"),
    # typical: an LM8UU's about 14g and a 608's about 12g over their solid rings (3.03 and 2.31cm³: 14.9 and 11.3g)
    _fitted("rolling_bearing", 4.9, "fitted so an LM8UU's and a 608's solid rings weigh about their typical 14g and "
            "12g: 14.9g and 11.3g"),
    # typical: a GT2 belt's 11.0 g/m (ISC's Gates 2MGT-06 weights) over its 6 x 1.38mm section (G2b)
    _fitted("gt2_belt", 1.33, "a GT2 belt's 11.0 g/m over its 6 x 1.38mm bounding section"),
    # typical: effective densities, so Servo("SG90")'s body weighs TowerPro's 9g and Servo("MG90S")'s its 13.4g
    # (its metal gears; G2b: the Servo part reads the one named for its spec)
    _p("servo", 1.15),
    _p("servo_mg90s", 1.60),
    # typical: an effective density of a populated controller board (G2b: aicad.parts.Board), fitted so a Board
    # reads the Uno's 25g (Arduino's listed weight) over its solid outline x components envelope (70.7cm3, its
    # wells narrowed by its edge holes: `parts.boards.well_d`); the PCB (fr4, 1.85) is a tenth of that volume, the
    # components envelope is mostly air
    _p("pcb_assembly", 0.354),
    # R1: effective densities of aicad.parts.Spindle's bodies (its clamp band's cylinder, body_l long; a Kress its
    # collar and a 67.1 x 71.4mm body), so each weighs its catalogue mass (the nose, a parameter, left out)
    _p("spindle_dc52_500w", 4.253), _p("spindle_dc52_500w_48v", 4.253), _p("spindle_vfd65_1500w", 4.636),
    _p("spindle_vfd80_2200w", 5.044), _p("spindle_makita_rt0701c", 3.616), _p("spindle_dewalt_dwp611", 3.726),
    _p("spindle_kress_800", 1.240),
    # R1: effective densities of aicad.parts.Extrusion's envelopes (its outline less its slots' channels), so each
    # weighs Misumi's kg/m: mass per metre / that area (`ExtrusionSpec.body_area`); EN AW-6063's 2.70 is the metal's,
    # and its stiffness and strength theirs (`extends`)
    _p("extrusion_hfs5_2020", 1.953, "aluminium_6063"), _p("extrusion_hfs5_2040", 1.507, "aluminium_6063"),
    _p("extrusion_hfs5_2080", 1.323, "aluminium_6063"), _p("extrusion_hfs5_4040", 0.976, "aluminium_6063"),
    _p("extrusion_hfs6_3030", 1.331, "aluminium_6063"), _p("extrusion_hfs6_3060", 1.093, "aluminium_6063"),
)
