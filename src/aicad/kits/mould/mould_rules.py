"""The moulding rules the moulding lints read (`aicad.kits.mould.kernel.mould_lints`), each on its source: the defaults of
`[mould]` in `project.toml` (`aicad.profile`), for a part moulded in rubber or another elastomer (compression, transfer
or injection moulded, a tire cured in its press). Every number is typical: a moulder's own rules replace them, and
the project's `[mould]` section is where they go.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad import materials as registry
from aicad.cards._core import Source
from aicad.core.grow_types import GrowRules
from aicad.kits.formed.mould import mould_of
from aicad.kits.mould.mould_materials import ELASTOMER
from aicad.process import strengths_of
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
                       note="a design choice (aicad.kits.mould.kernel.fab_mould): the pieces show where the mould parts and what "
                            "each forms; gates, runners, ejector pins, cooling and vents are the toolmaker's")

PIN_BLIND = Factor(3.0, ENVALIOR_HOLES)  # a blind cored hole no deeper than this x its diameter
PIN_SMALL = Factor(2.0, ENVALIOR_HOLES)  # ... under 5mm across
RIB_TALL = Factor(3.0, FABCON_RULES)  # a rib no taller than this x the wall it stands on
RIB_THIN = Factor(0.4, FABCON_RULES)  # nor thinner than this x it
SINK = Factor(0.6, FABCON_RULES)  # `[mould] sink`'s default: a rib or boss wall over this x the wall sinks

# a material read as an elastomer: of family "elastomer" in `aicad.materials`, itself or a material it extends (the
# core's rubber, this kit's NBR and tire compounds; roadmap 4.0: NBR had been left out of a hand-kept list). The lints
# cite rubber's sources for them, and the plastic injection moulding's (PROTOLABS_IM, FABCON_IM) for every other
# material (the drill housing, 2026-10-27: its ABS halves' findings had cited liquid silicone and said rubber tears)
def elastomer(material: str | None) -> bool:
    """Whether `material` is an elastomer: its family, or a material's along its `extends` chain, is "elastomer"."""
    for each in registry.chain(material):
        found = registry.material(each)
        if found is not None and found.family == ELASTOMER:
            return True
    return False


def cited(material: str | None) -> dict:
    """The sources the moulding lints cite for `material` (a name, or None for the project's anonymous one: read as
    rubber, the defaults' own), each finding's: `draft`, `wall`, `fillet` (the titles) and `tears` (what a sharp
    inside corner does)."""
    if material is None or elastomer(material):
        return {"draft": PROTOLABS_LSR.title, "wall": AICAD_WALL.title,
                "fillet": f"{AICAD_FILLET.title}; {PROTOLABS_LSR.title}: fillets about the wall's thickness",
                "tears": "rubber tears from it"}
    return {"draft": PROTOLABS_IM.title, "wall": PROTOLABS_IM.title,
            "fillet": f"{FABCON_IM.title}: at least half the nominal wall",
            "tears": "stress gathers there and the melt flows badly round it"}


# the [mould] defaults (`aicad.profile.Profile.mould_*`) and the source each is read from
DEFAULTS = {"min_wall": AICAD_WALL, "draft": PROTOLABS_LSR, "fillet": AICAD_FILLET, "shrinkage": SIMTEC_LSR,
            "sink": FABCON_RULES, "shutoff": PROTOLABS_SHUTOFF}


# --- a grown moulding's rules (grown bodies spec §5a: `Process.grow`) ------------------------------------------------

AICAD_SLIDE = Source("aicad's cost of a closed opening across a grown moulding's pull", "an opening whose axis lies "
                     "across the mould's opening needs a side action (a slide or a lifter): counted as 2500mm2 of "
                     "section added to the layout's objective", "typical",
                     note="a design choice, as the cast kit's core: a slide costs its tooling, not a section's area; an "
                          "opening along the pull is a shut-off of the two plates, free")
SLIDE_COST = 2500.0  # mm2, `AICAD_SLIDE`


def grow_rules(part, profile, plane):
    """The mould process's `Process.grow`: a grown moulding's `GrowRules` from `[mould]` and the part's material, shaped
    as a casting's: members and openings no thinner than `min_wall` (a uniform wall: a rib over `[mould] sink` x it is
    the `mould-sink` lint's, read on the drawn body), inside corners at `fillet`, outside at half of it; drafted by
    `draft` where the plane's normal lies along a two-plate mould's pull (`aicad.kits.formed.mould.mould_of`), else
    square; a closed opening along the pull a shut-off (free), across it a side action (`SLIDE_COST`). A segmented mould
    opens radially: no taper, openings cost. Allowables from the material (`aicad.process.strengths_of`). Its section
    flanged (a web with rims, grown bodies spec §5d) where the pull lies along the plane's normal (the pockets in its
    faces drawn by the plates), else flat."""

    s = profile.settings("mould")
    wall, fillet = float(s.min_wall.value), float(s.fillet.value)
    mould = mould_of(part, profile).value
    along = mould.kind == "two_plate" and plane.along_normal(mould.pull)
    tension, compression, modulus = strengths_of(part, profile)
    return GrowRules(min_member=wall, min_gap=wall, inside_r=fillet, outside_r=fillet / 2,
                     taper_deg=float(s.draft.value) if along else 0.0, hollows="free" if along else "cost",
                     hollow_cost=0.0 if along else SLIDE_COST, tension=tension, compression=compression,
                     modulus=modulus, section="flanged" if along else "flat")


def grow_text() -> str:
    """`aicad help grow_mould` (MCP aicad://reference/grow_mould): what the mould process does to a grown body."""
    return "\n".join([
        "A grown moulding (process = \"mould\"): the rules Grow lays out and draws with (aicad help grow)",
        "",
        "  least member and gap   [mould] min_wall (1mm by default): a uniform wall; a rib over [mould] sink (0.6)",
        "                         x the wall is the mould-sink lint's, read on the drawn body",
        "  corners                inside at [mould] fillet (0.5mm), outside at half of it",
        "  taper                  [mould] draft (0.5deg) where the plane's normal lies along a two-plate mould's",
        "                         pull, else square; a segmented mould opens radially: no taper",
        "  hollows                a closed opening along the pull is a shut-off of the two plates, free; across",
        f"                         it a side action (a slide or a lifter), counted as {SLIDE_COST:g}mm2 of section",
        "  allowables             the material's (aicad.process.strengths_of)",
        "  section                flanged where the pull runs through the section (the pockets drawn by the",
        "                         plates), else flat",
        "  edge_kt                1.3",
    ])
