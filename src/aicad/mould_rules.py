"""The moulding rules the moulding lints read (`aicad.kernel.mould_lints`), each on its source: the defaults of
`[mould]` in `project.toml` (`aicad.profile`), for a part moulded in rubber or another elastomer (compression, transfer
or injection moulded, a tire cured in its press). Every number is typical: a moulder's own rules replace them, and
the project's `[mould]` section is where they go.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

PROTOLABS_LSR = Source("Protolabs, Liquid Silicone Rubber Molding design guidelines",
                       "draft 0.5deg on vertical faces, 2deg in most situations; walls as thin as 0.254mm are possible; "
                       "inside fillets about the wall's thickness; many simple undercuts are stripped by hand", "maker",
                       url="https://www.protolabs.com/services/injection-molding/liquid-silicone-rubber-molding/"
                           "design-guidelines/")
AICAD_WALL = Source("aicad's least wall for moulded rubber", "1mm", "typical",
                    note="a design choice: Protolabs' 0.254mm is liquid silicone beside thicker sections; a "
                         "compression-moulded rubber wall under about 1mm tears at demoulding")
AICAD_FILLET = Source("aicad's inside-corner line for moulded rubber", "0.5mm", "typical",
                      note="a design choice: Protolabs asks for fillets about the wall's thickness; a sharp inside "
                           "corner in rubber is where a tear starts (a tread's groove cracking at its floor)")
AICAD_PIECES = Source("aicad's reading of a mould's pieces", "a two-plate mould draws a face up or down its pull; a "
                      "segmented mould (a tire's) draws a face beyond its split radius out along the centre line of "
                      "the segment it lies in, and one inside it up or down the axis with the side plates; faces "
                      "Part.cored() names are the core's (a bladder, a collapsible or lost core): no draft or way out "
                      "is read for them", "typical",
                      note="a design choice: no parting surface is modelled, so a face is the piece's its place and "
                           "facing say; the elastomer's own give (a small undercut stripped by hand) is not read")

# A plastic injection moulding's figures (the mouse, 2026-10-26: its project.toml's `[mould]` reads them): not the
# defaults, which are rubber's
PROTOLABS_IM = Source("Protolabs, Plastic Injection Molding Design Guidelines",
                      "recommended wall thickness for ABS 1.143mm to 3.556mm; draft 0.5deg on vertical faces, 2deg in "
                      "most situations, 3deg for a shut-off", "maker",
                      url="https://www.protolabs.com/services/injection-molding/plastic-injection-molding/design-guidelines/")
FABCON_IM = Source("Fabcon, DFM Principles for Injection Molded Plastic Enclosures",
                   "every internal corner needs a radius of at least 0.5 times nominal wall; 1 to 2 degrees of draft "
                   "on smooth surfaces, 3 to 5 on textured", "public", url="https://fabcon.com/articles/?p=309")

# the materials read as elastomers (aicad.process.MATERIALS): the lints cite rubber's sources for them, and the plastic
# injection moulding's (PROTOLABS_IM, FABCON_IM) for every other material (the drill housing, 2026-10-27: its ABS
# halves' findings had cited liquid silicone and said rubber tears)
ELASTOMERS = frozenset({"rubber", "tread_compound", "sidewall_compound", "apex_compound", "liner_compound",
                        "skim_compound"})


def cited(material: str | None) -> dict:
    """The sources the moulding lints cite for `material` (a name, or None for the project's anonymous one: read as
    rubber, the defaults' own), each finding's: `draft`, `wall`, `fillet` (the titles) and `tears` (what a sharp
    inside corner does)."""
    if material is None or material in ELASTOMERS:
        return {"draft": PROTOLABS_LSR.title, "wall": AICAD_WALL.title,
                "fillet": f"{AICAD_FILLET.title}; {PROTOLABS_LSR.title}: fillets about the wall's thickness",
                "tears": "rubber tears from it"}
    return {"draft": PROTOLABS_IM.title, "wall": PROTOLABS_IM.title,
            "fillet": f"{FABCON_IM.title}: at least half the nominal wall",
            "tears": "stress gathers there and the melt flows badly round it"}


# the [mould] defaults (`aicad.profile.Profile.mould_*`) and the source each is read from
DEFAULTS = {"min_wall": AICAD_WALL, "draft": PROTOLABS_LSR, "fillet": AICAD_FILLET}
