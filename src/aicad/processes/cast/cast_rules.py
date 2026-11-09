"""The sand-casting rules the casting lints read (`aicad.processes.cast.kernel.cast_lints`), each on its source: the defaults of
`[cast]` in `project.toml` (`aicad.profile`). Every number is typical: a foundry's own rules replace them, and the
project's `[cast]` section is where they go.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

ENGINEERS_EDGE = Source("Engineers Edge, Design for Sand Casting",
                        "standard draft for sand casting is 2 degrees with a minimum of about 1 degree for external "
                        "and internal features; a section change over 2:1 wants a wedge no steeper than 1:4",
                        "public", url="https://www.engineersedge.com/sand_cast.htm")
BOWMANVILLE = Source("Bowmanville Foundry, Iron Casting Design Guide",
                     "gray iron typically requires a minimum wall thickness of 3mm to 6mm for small to medium "
                     "castings; a draft of 1.5 to 3 degrees is standard; fillet radii proportional to the wall "
                     "thickness; a machining allowance usually between 2mm and 4mm", "public",
                     url="https://bowmanvillefoundry.com/?p=554")
AICAD_FILLET = Source("aicad's inside-corner line for castings", "3mm, the least wall's three quarters", "typical",
                      note="a design choice: the sources ask for fillets proportional to the wall and give no figure")
AICAD_UNDERCUT = Source("aicad's two-part mould reading", "a face that faces up is drawn up with the cope, one that "
                        "faces down is drawn down with the drag, and an upright face either way; a face whose rays "
                        "along its way out meet the part needs a core or a loose piece", "typical",
                        note="a design choice: no parting surface is modelled, so any parting that separates the "
                             "up- and down-facing faces is assumed")
AICAD_SHRINKAGE = Source("the pattern maker's contraction rule for grey iron", "1/8in a foot (1.04%), about 1%",
                         "typical", note="the traditional pattern maker's rule for cast iron; a foundry's own figure "
                                         "for the alloy and the section replaces it ([cast] shrinkage)")

# the [cast] defaults (`aicad.profile.Profile.cast_*`) and the source each is read from
DEFAULTS = {"min_wall": BOWMANVILLE, "draft": ENGINEERS_EDGE, "fillet": AICAD_FILLET, "allowance": BOWMANVILLE,
            "shrinkage": AICAD_SHRINKAGE}
