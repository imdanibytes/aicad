"""The cnc kit's pseudo-materials (open core O5; spec §2 "Pseudo-materials"): effective densities of its spindles' and
T-slot extrusions' envelopes, so each solid body weighs its catalogue mass. Family `pseudo`
(`aicad.materials.pseudo`); the extrusions extend EN AW-6063 (`aicad.materials.core`): its stiffness and strength are
theirs.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials.pseudo import pseudo

MATERIALS = (
    # R1: effective densities of cnc.Spindle's bodies (its clamp band's cylinder, body_l long; a Kress its
    # collar and a 67.1 x 71.4mm body), so each weighs its catalogue mass (the nose, a parameter, left out)
    pseudo("spindle_dc52_500w", 4.253), pseudo("spindle_dc52_500w_48v", 4.253),
    pseudo("spindle_vfd65_1500w", 4.636), pseudo("spindle_vfd80_2200w", 5.044),
    pseudo("spindle_makita_rt0701c", 3.616), pseudo("spindle_dewalt_dwp611", 3.726), pseudo("spindle_kress_800", 1.240),
    # R1: effective densities of cnc.Extrusion's envelopes (its outline less its slots' channels), so each
    # weighs Misumi's kg/m: mass per metre / that area (`ExtrusionSpec.body_area`); EN AW-6063's 2.70 is the metal's,
    # and its stiffness and strength theirs (`extends`)
    pseudo("extrusion_hfs5_2020", 1.953, "aluminium_6063"), pseudo("extrusion_hfs5_2040", 1.507, "aluminium_6063"),
    pseudo("extrusion_hfs5_2080", 1.323, "aluminium_6063"), pseudo("extrusion_hfs5_4040", 0.976, "aluminium_6063"),
    pseudo("extrusion_hfs6_3030", 1.331, "aluminium_6063"), pseudo("extrusion_hfs6_3060", 1.093, "aluminium_6063"),
)
