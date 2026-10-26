"""The sand-casting and injection-moulding rules the mould lints read (`aicad.kernel.cast_lints`), each on its source: the defaults of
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

# the [cast] defaults (`aicad.profile.Profile.cast_*`) and the source each is read from
DEFAULTS = {"min_wall": BOWMANVILLE, "draft": ENGINEERS_EDGE, "fillet": AICAD_FILLET, "allowance": BOWMANVILLE}

# Injection moulding (the mouse, 2026-10-26): the defaults of `[moulded]`.
PROTOLABS_IM = Source("Protolabs, Plastic Injection Molding Design Guidelines",
                      "recommended wall thickness for ABS 1.143mm to 3.556mm; draft 0.5deg on vertical faces, 2deg in "
                      "most situations, 3deg for a shut-off", "public",
                      url="https://www.protolabs.com/services/injection-molding/plastic-injection-molding/design-guidelines/")
FABCON_IM = Source("Fabcon, DFM Principles for Injection Molded Plastic Enclosures",
                   "every internal corner needs a radius of at least 0.5 times nominal wall; 1 to 2 degrees of draft "
                   "on smooth surfaces, 3 to 5 on textured", "public", url="https://fabcon.com/articles/?p=309")

# the [moulded] defaults (`aicad.profile.Profile.moulded_*`) and the source each is read from
MOULDED_DEFAULTS = {"min_wall": PROTOLABS_IM, "draft": FABCON_IM, "fillet": FABCON_IM}
