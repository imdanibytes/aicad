"""The sand-casting rules the casting lints read (`aicad.kits.cast.kernel.cast_lints`), each on its source: the defaults of
`[cast]` in `project.toml` (`aicad.profile`). Every number is typical: a foundry's own rules replace them, and the
project's `[cast]` section is where they go.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad import materials
from aicad.cards._core import Source
from aicad.core.grow_types import GrowRules
from aicad.process import material_value, mechanical_of, project_materials, pull_direction_of, strengths_of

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

AICAD_LOOK = Source("aicad's casting style", "every outside edge the mould forms rounded to half the least wall, no flat wall "
                    "clear for more than 20 times its thickness, no step in section over 2:1", "typical",
                    note="a design choice, but for the section change, which is Engineers Edge's: a project's own style "
                         "goes in [cast] corner and slab")
SECTION = 2.0  # a wall this many times the one it steps to wants a wedge (`ENGINEERS_EDGE`)

IRONS = ("grey_iron",)  # the cast irons the Bowmanville guide's figures are for (a material extending one counts)


def wall_citation(material: str | None, project: tuple = ()) -> str:
    """What the thin-wall lint cites for a cast part of `material` (along its `extends` chain): the Bowmanville
    Foundry's grey iron figures for an iron, else a neutral line (no source here gives one for an aluminium or a
    steel; the foundry's own figure for the alloy replaces it)."""
    if any(name in IRONS for name in materials.chain(material, project)):
        return f"{BOWMANVILLE.title}: grey iron 3 to 6mm"
    return "a typical sand-cast least wall; the foundry's figure for the alloy and the section replaces it"


def fillet_citation(material: str | None, project: tuple = ()) -> str:
    """What the inside-corner lint cites for a cast part of `material`: aicad's line, and the Bowmanville guide's
    fillets in proportion to the wall for an iron."""
    if any(name in IRONS for name in materials.chain(material, project)):
        return f"{AICAD_FILLET.title}; {BOWMANVILLE.title}: fillets proportional to the wall"
    return f"{AICAD_FILLET.title}: fillets in proportion to the wall"


# the [cast] defaults (`aicad.profile.Profile.cast_*`) and the source each is read from
DEFAULTS = {"min_wall": BOWMANVILLE, "draft": ENGINEERS_EDGE, "fillet": AICAD_FILLET, "allowance": BOWMANVILLE,
            "corner": AICAD_LOOK, "slab": AICAD_LOOK,
            "shrinkage": AICAD_SHRINKAGE}


# --- a grown casting's rules (grown bodies spec §5a: `Process.grow`) -------------------------------------------------

EN_1561 = Source("EN 1561:2011, grey cast iron, informative annex (mechanical and physical properties)",
                 "compressive strength: EN-GJL-150 600MPa, -200 720, -250 840, -300 960, -350 1080 (about 3.4 x the "
                 "tensile strength)", "standard",
                 note="from memory, unread: the annex's typical figures; grey iron is brittle and its graphite flakes "
                      "open in tension, so it is several times stronger in compression")
AICAD_CORE = Source("aicad's cost of a cored opening in a grown casting", "a closed opening the pattern cannot draw "
                    "(its axis across the pull) needs a sand core: counted as 2500mm2 of section (a 50mm square) added "
                    "to the layout's objective", "typical",
                    note="a design choice: a core costs its core box, its making and its setting, none of which a "
                         "section's area measures; an opening along the pull is drawn by the pattern itself (a green "
                         "sand core), so it is free")
# a cast metal's compressive strength over its tensile, by material (its `extends` chain read too): the compression
# allowable is the tension one (its proof stress) times it, where the material gives no `compressive_strength` of its own
COMPRESSION = {"grey_iron": (840.0 / 250.0, EN_1561)}
CORE_COST = 2500.0  # mm2, `AICAD_CORE`


def compression_ratio(material: str | None, project: tuple = ()) -> float:
    """A cast metal's compressive strength over its tensile (`COMPRESSION`, along its `extends` chain), else 1."""
    for name in materials.chain(material, project):
        if name in COMPRESSION:
            return COMPRESSION[name][0]
    return 1.0


def grow_rules(part, profile, plane):
    """The cast process's `Process.grow`: a grown casting's `GrowRules` from `[cast]` and the part's material. Members
    and openings no thinner than `min_wall`; inside corners at `fillet`, outside at half of it; drafted by `draft` where
    the plane's normal lies along the pull (`pull_direction_of`: the sides are drawn from the sand), else square (the
    caller drafts the faces the mould forms); a closed opening free along the pull, a core across it (`CORE_COST`).
    Tension at the material's yield (grey iron's 0.1% proof stress), compression its own `compressive_strength` where
    given, else that times `COMPRESSION`'s ratio (grey iron 3.36, EN 1561; any other material 1). Its section flanged (a web with rims, grown
    bodies spec §5d) where the plane's normal lies along the pull (the pockets in its faces drawn from the sand), else
    flat."""
    s = profile.settings("cast")
    wall, fillet = float(s.min_wall.value), float(s.fillet.value)
    along = plane.along_normal(pull_direction_of(part, profile).value)
    tension, compression, modulus = strengths_of(part, profile)
    if material_value(part, profile, "compressive_strength") is None:
        compression = tension * compression_ratio(mechanical_of(part, profile)[0], project_materials(profile))
    return GrowRules(min_member=wall, min_gap=wall, inside_r=fillet, outside_r=fillet / 2,
                     taper_deg=float(s.draft.value) if along else 0.0, hollows="free" if along else "cost",
                     hollow_cost=0.0 if along else CORE_COST, tension=tension, compression=compression,
                     modulus=modulus, section="flanged" if along else "flat")


def grow_text() -> str:
    """`aicad help grow_cast` (MCP aicad://reference/grow_cast): what the cast process does to a grown body."""
    ratio = COMPRESSION["grey_iron"][0]
    return "\n".join([
        "A grown casting (process = \"cast\"): the rules Grow lays out and draws with (aicad help grow)",
        "",
        "  least member and gap   [cast] min_wall (4mm by default): no member thinner, no opening narrower",
        "  corners                inside at [cast] fillet (3mm), outside at half of it",
        "  taper                  [cast] draft (1deg) on the grown sides where the plane's normal lies along the",
        "                         pull (pull_direction: the sides drawn from the sand), else square, drafted after",
        "  hollows                a closed opening along the pull is free (the pattern draws it); across it, a sand",
        f"                         core, counted as {CORE_COST:g}mm2 of section in the layout's objective",
        "  allowables             tension at the material's yield (grey iron's 0.1% proof stress); compression its",
        "                         own compressive_strength where the material gives one, else for grey iron the",
        f"                         tension figure times {ratio:.2f} (EN 1561: the layout favours arches in",
        "                         compression), and for any other cast metal (an aluminium, a steel) the tension",
        "                         figure itself",
        "  section                flanged where the pull runs through the section (pockets in both faces drawn",
        "                         from the sand, their floors filleted at [cast] fillet), else flat",
        "  edge_kt                1.3",
        "",
        "Draw the machined faces as keeps (machined(self.body.keep[i])): they stay square, undrafted, and the cast",
        "lints read the rest as cast, as on any casting: the grown sides come out drafted and filleted.",
        "Worked: examples/engine/model/block/main_cap.py (grey iron) and model/mounts/bracket.py (EN AC-42100 T6,",
        "the built-in aluminium_a356); tests/fixtures/grown_parts's bell crank and spider (A356, Grow.hole and Grow.pin).",
    ])
