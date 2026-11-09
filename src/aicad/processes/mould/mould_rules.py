"""The moulding rules the moulding lints read (`aicad.processes.mould.kernel.mould_lints`), each on its source: the defaults of
`[mould]` in `project.toml` (`aicad.profile`), for a part moulded in rubber or another elastomer (compression, transfer
or injection moulded, a tire cured in its press). Every number is typical: a moulder's own rules replace them, and
the project's `[mould]` section is where they go.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source
from aicad.structure.data import Factor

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

FABCON_RULES = Source("Fabcon, DFM Principles for Injection Molded Plastic Enclosures",
                      "Rule 3: ribs at 50-65% of the adjacent wall, height near 3 x the wall; ribs thicker than 0.6 x "
                      "the wall sink the opposite cosmetic face, taller than 3 x are hard to fill and eject, thinner "
                      "than 0.4 x may not fill at the tip. Rule 4: boss walls near 50-60% of the nominal wall; bosses "
                      "with walls above 60% tend to sink. Rule 7: ABS shrinks about 0.4-0.7%", "public",
                      url="https://fabcon.com/articles/product-development-design/dfm-principles-injection-molded-"
                          "enclosures/")
ENVALIOR_HOLES = Source("Envalior, Holes (plastics design guide)",
                        "the depth of a blind hole should not exceed three times its diameter; under 5mm, two; a "
                        "through hole's core may be twice a blind one's (held at both ends); core pins should include "
                        "draft", "maker", url="https://www.envalior.com/en-us/holes")
SIMTEC_LSR = Source("Simtec, Expansion or Shrinkage of Liquid Silicone Rubber",
                    "after demolding, the parts shrink about 2.5-3% while cooling to room temperature; post curing "
                    "adds 0.5-0.7%", "maker", url="https://www.simtec-silicone.com/?p=687")
PROTOLABS_SHUTOFF = Source("Protolabs, Plastic Injection Molding Design Guidelines", "draft: minimum for shut off 3deg",
                           "maker", url="https://www.protolabs.com/services/injection-molding/plastic-injection-"
                                        "molding/design-guidelines/")
AICAD_TOOLING = Source("aicad's mould pieces", "each piece the block round the part less the part and its shadow "
                       "along the piece's way out", "typical",
                       note="a design choice (aicad.processes.mould.kernel.fab_mould): the pieces show where the mould parts and what "
                            "each forms; gates, runners, ejector pins, cooling and vents are the toolmaker's")

PIN_BLIND = Factor(3.0, ENVALIOR_HOLES)  # a blind cored hole no deeper than this x its diameter
PIN_SMALL = Factor(2.0, ENVALIOR_HOLES)  # ... under 5mm across
RIB_TALL = Factor(3.0, FABCON_RULES)  # a rib no taller than this x the wall it stands on
RIB_THIN = Factor(0.4, FABCON_RULES)  # nor thinner than this x it
SINK = Factor(0.6, FABCON_RULES)  # `[mould] sink`'s default: a rib or boss wall over this x the wall sinks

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
DEFAULTS = {"min_wall": AICAD_WALL, "draft": PROTOLABS_LSR, "fillet": AICAD_FILLET, "shrinkage": SIMTEC_LSR,
            "sink": FABCON_RULES, "shutoff": PROTOLABS_SHUTOFF}
