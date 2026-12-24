"""The machining rules R2's CNC lints read (R2 spec §6), each number on its source, and the arithmetic that grades a
reading: two thresholds per rule where a source gives two (below "recommended" warns, below "feasible" errors), one
where it gives one. `[cnc] shop` ("send-out", the default) or a part's own `shop = "self"` (the spoilboard, cut on the
machine as its first job): "self" makes the recommended line the error line, because a hobby router is one to two
orders less stiff than a VMC (the research); an info stays an info.

Wood and MDF read the plastics column (labelled assumed: the research gives metal and plastic only).

Pure Python: never imports OCP or `aicad.kernel`. The kernel reads the geometry (`aicad.kits.machining.kernel.cnc_lints`)."""
from aicad import materials
from aicad.cards import Source, sourced
from aicad.core.units import mm
from aicad.core.grow_types import GrowRules
from aicad.process import CutterReach, material_of, reach_of, strengths_of
from aicad.structure.data import Factor

HUBS = Source("Hubs (Protolabs Network), CNC machining design guide",
              "recommended and feasible values: hole depth 4 x nominal diameter (typical 10 x, feasible 40 x); hole "
              "diameter 2.5mm (0.05mm feasible by micro-machining); threads M6 or larger (M1 feasible); walls 0.8mm "
              "in metal (0.5 feasible), 1.5mm in plastic (1.0 feasible); cavity depth 4 x its width; internal "
              "vertical corner radius at least a third of the cavity's depth", "public",
              url="https://hubs.com/knowledge-base/how-design-parts-cnc-machining")
HUBS_COST = Source("Hubs, reducing CNC machining costs: 13 design tips",
                   "unthreaded length at the bottom of a blind hole at least half its diameter; a corner radius "
                   "slightly larger than the cutter's (a 12mm cavity: an 8mm tool, a 5mm radius); stock at least 3mm "
                   "larger than the part in every dimension", "public",
                   url="https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/")
SELF_SHOP = Source("aicad's R2 research (Router stiffness and machining rules)",
                   "a hobby router is one to two orders of magnitude less stiff than a VMC (0.03 to 2.5 N/µm "
                   "measured), so when it machines its own parts the recommended column is its limit", "typical",
                   note="a design choice on the research's advice: [cnc] shop = \"self\" (or a part's shop = \"self\") "
                        "makes the recommended line the error line")
AICAD_HOLE_DEPTH = Source("aicad's grading of Hubs' hole depths", "4 to 10 x D an info, past 10 x a warning, past 40 x "
                          "an error", "typical",
                          note="a design choice (R2, the controller's decision on T10): a jobber drill goes 10 x D "
                               "routinely and 4 x is the end mill's figure, so 4 to 10 x (Hubs' typical) is an info, "
                               "where the research's lint sketch warns past 4 x; the self shop errs past 4 x")
PLASTIC_FOR_WOOD = Source("aicad's reading of Hubs for wood and MDF", "the plastics column", "typical",
                          note="assumed: the research gives metal and plastic only")

HOLE_DEPTH = Factor(4.0, HUBS)  # x the hole's diameter: recommended
HOLE_DEPTH_TYPICAL = Factor(10.0, HUBS)  # x: typical
HOLE_DEPTH_MAX = Factor(40.0, HUBS)  # x: feasible
SMALL_HOLE = sourced(2.5 * mm, HUBS)  # recommended; no feasible line published (0.05mm by micro-machining)
TAP_RELIEF = Factor(0.5, HUBS_COST)  # x the thread's diameter, unthreaded below a blind tapped hole's thread
THREAD_MIN = sourced(6 * mm, HUBS)  # M6 recommended: an info below it (M1 feasible)

SHOPS = ("send-out", "self")
METALS = ("aluminium", "steel", "stainless", "brass")
WOODEN = ("wood", "timber", "board")  # the registry's families read by the plastic column
WOODS = ("pine", "oak", "plywood", "mdf", "hdf", "hardboard")


def shop_problem(value) -> str | None:
    """What is wrong with `value` as a shop ("send-out" or "self"), or None: the one wording `[cnc] shop` and a part's
    `shop` are refused in (`bad-profile`, by `aicad.profile` and `aicad.process.shop_of`)."""
    if isinstance(value, str) and value in SHOPS:
        return None
    shown = repr(value) if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"
    return (f"shop is \"send-out\" (a job shop: Hubs' feasible column is the CNC lints' error line) or \"self\" (the "
            f"machine cuts its own parts: the recommended column is), got {shown}")


def tapping(d: float) -> tuple[float, float]:
    """The cnc process's `Process.tapping`: `(relief, floor)` mm for a blind tapped hole of thread diameter `d`: Hubs'
    0.5·D drilled past its thread (`tap_relief_needed`), and the least wall left under its drill, Hubs' recommended
    wall (the larger, plastic's 1.5mm: cnc-thin-wall)."""
    return tap_relief_needed(d), max(w[0].value for w in WALLS.values())


def material_family(material: str) -> str | None:
    """The cnc process's `Process.families`: a metal's family by prefix ("stainless" before "steel": `METALS`),
    "wood" for a wood the router cuts (`WOODS`, hardwood, softwood), else None."""
    for metal in sorted(METALS, key=len, reverse=True):
        if material.startswith(metal):
            return metal
    if material in WOODS or material in ("wood", "hardwood", "softwood"):
        return "wood"
    return None


def material_column(material: str | None, project: tuple = ()) -> tuple[str, bool]:
    """`(column, assumed)` by the material's registered family (`aicad.materials.family`, `project`'s own materials laid
    over; one no family is known of, by its name: `material_family`): "metal" for a metal, else "plastic" (a wood, a
    timber and a board too, `assumed` True)."""
    family = materials.family(material, project)
    if family is None and material_family(material or "") in METALS:
        family = "metal"
    return ("metal", False) if family == "metal" else ("plastic", family in WOODEN)


def largest_milled(material: str | None, project: tuple = ()) -> tuple:
    """The boxes (mm) a milled part of `material` fits one of, where `[cnc] travel` is unset (`HUBS_MILLING`)."""
    soft = any(name.startswith(SOFT_METALS) for name in materials.chain(material, project))
    return LARGEST_SOFT if soft or material_column(material, project)[0] == "plastic" else LARGEST_HARD


def fits_in(size, box) -> bool:
    """Whether a part's `size` lies in `box` (mm) along its sides, whichever way round."""
    return all(s <= b + 0.01 for s, b in zip(sorted(size), sorted(box), strict=True))


def graded(fails_recommended: bool, fails_feasible: bool, shop: str) -> str | None:
    """The level of a reading: "error" past the feasible line (or, for a shop of "self", past the recommended one),
    "warning" past the recommended line, None within it."""
    if fails_feasible or (fails_recommended and shop == "self"):
        return "error"
    return "warning" if fails_recommended else None


def hole_depth_level(ratio: float, shop: str) -> str | None:
    """A drilled hole's depth over its nominal diameter (Hubs): within 4 x nothing; 4 to 10 x an info (its "typical");
    past 10 x a warning; past 40 x an error. A shop of "self" errs past 4 x. The info tier is aicad's grading, not a
    published line (`AICAD_HOLE_DEPTH`: Hubs publishes the three columns; the research's lint sketch warns past 4 x,
    but a jobber drill goes 10 x D routinely and 4 x is the end mill's figure)."""
    if ratio > HOLE_DEPTH_MAX.value + 1e-9 or (shop == "self" and ratio > HOLE_DEPTH.value + 1e-9):
        return "error"
    if ratio > HOLE_DEPTH_TYPICAL.value + 1e-9:
        return "warning"
    if ratio > HOLE_DEPTH.value + 1e-9:
        return "info"
    return None


def tap_relief_needed(d: float) -> float:
    """mm: the unthreaded length a blind tapped hole of thread diameter `d` needs below its thread (Hubs: 0.5·D)."""
    return TAP_RELIEF.value * d


# --- R2 Task 11: the B-rep lints' numbers -----------------------------------------------------------------------------

HUBS_CORNERS = Source("Hubs, sharp corners in CNC machining", "an internal corner's radius is at least the cutter's; "
                      "a dog-bone's relief circle sits R/√2 from the corner along its bisector, a T-bone's along one "
                      "wall", "public", url="https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining")
DFMXPRESS = Source("SolidWorks DFMXpress, milling rules", "inaccessible features; deep pockets and slots", "maker",
                   url="http://blogs.solidworks.com/products/solidworks/solidworks-tech-tip-using-dfmxpress")
REGLI = Source("Regli, Gupta and Nau, Extracting alternative machining features (1994)", "approach directions: a "
               "feature is accessible from a direction when the tool's path along it leaves the part", "public",
               url="https://www.cs.umd.edu/~nau/papers/regli1994feature.pdf")
GLEICH_C250 = Source("Gleich G.AL C250 cast aluminium plate", "EN AW-5083, both faces precision milled, ±0.10mm, in "
                     "5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 35, 40, 50, 60, 70 and 80mm", "maker",
                     url="https://gleich.de/en/products/g-al-c250/",
                     note="35 to 80mm from the research's search summary of Gleich's pages")
HIWIN_MG = Source("HIWIN MG miniature guideways (MGN/MGW catalogue, 2023)", "mounting surface flatness 0.050mm per "
                  "200mm for MG12 ZF/Z0, at least halved for Z1 or two rails on one face (the research's fact-check)",
                  "maker", url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
AICAD_SETUPS = Source("aicad's design choice on setups", "more than two setups (the part turned more than once) is "
                      "worth a look", "typical", note="assumed: no source gives a number; two (a face and its back) "
                                                      "is a plate's usual count")
AICAD_ACUTE = Source("aicad's design choice on knife edges", "a material edge under 45deg", "typical",
                     note="assumed: the feasibility study's line (R2, item 28); a feather edge burrs and bends under a "
                          "cutter, no source gives an angle")

CORNER_DEPTH = Factor(1 / 3, HUBS)  # a corner's radius at least this x its cavity's depth
CORNER_TOOL = Factor(1.25, HUBS_COST)  # and this x the cutter's radius: one worked example (5mm on an 8mm tool)
POCKET_DEPTH = Factor(4.0, HUBS)  # a cavity no deeper than this x its width (recommended; no feasible line)
HUBS_MILLING = Source("Hubs, CNC milling service, maximum part size", "soft metals and plastics 2000 x 1500 x 200mm or "
                      "1500 x 800 x 500mm, hard metals 1200 x 800 x 500mm", "public",
                      url="https://www.hubs.com/cnc-machining/cnc-milling/")
SOFT_METALS = ("aluminium", "brass", "copper")  # by name; every other metal is read as a hard one
LARGEST_SOFT = ((2000.0, 1500.0, 200.0), (1500.0, 800.0, 500.0))  # mm, `HUBS_MILLING`
LARGEST_HARD = ((1200.0, 800.0, 500.0),)
WALLS = {  # column -> (recommended, feasible), mm (Hubs)
    "metal": (sourced(0.8 * mm, HUBS), sourced(0.5 * mm, HUBS)),
    "plastic": (sourced(1.5 * mm, HUBS), sourced(1.0 * mm, HUBS)),
}
SETUPS = Factor(2.0, AICAD_SETUPS)  # an info past this many setups
PLATE_GRID = tuple(sourced(t * mm, GLEICH_C250)
                   for t in (5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 35, 40, 50, 60, 70, 80))
STOCK_ALLOWANCE = sourced(3 * mm, HUBS_COST)  # a blank at least this much larger than the part, every dimension
RAIL_FLAT = sourced(0.05 * mm, HIWIN_MG)  # per RAIL_SPAN, Z0/ZF; half for Z1 or two rails on one face
RAIL_SPAN = sourced(200 * mm, HIWIN_MG)
ACUTE = 45.0  # deg, `AICAD_ACUTE`
AICAD_HOLDER = Source("aicad's reading of a stepped cavity", "a step at least as wide as the smallest collet nut aicad "
                      "knows (the DC52's ERM11 chuck, about Ø16mm) lets the holder in; a narrower one the tool reaches "
                      "through, so it counts in the depth of the cavity below it", "typical",
                      note="assumed: Hubs' 4 x is a cavity's depth over its width and names no holder; the Ø16 is "
                           "the DC52 listing's chuck part (parts.tool_data.DC52_BODY), a larger holder enters less")
HOLDER = sourced(16 * mm, AICAD_HOLDER)  # a step this wide or wider: the holder enters it
# the machining processes' reach (`aicad.process.Process.reach`): what the core's reading of reach and setups grades a
# pocket and a step by (`aicad.kernel.cnc_brep`)
REACH = CutterReach(POCKET_DEPTH.value, HOLDER.value)

ZONDA_ENTRY = Source("Zonda Precision, drilling on non-planar workpieces", "a drill entering a face up to 10deg off "
                     "square goes in at a third of its feed; past 10deg it skates and bends, so a flat is milled first",
                     "public", url="https://zonda-precision.com/how-to-drill-holes-on-non-planar-workpieces")
ENTRY_TILT = 10.0  # deg, `ZONDA_ENTRY`
STUB_DRILLS = Source("stub drills, DIN 1897", "the shortest standard drill: its overall length by diameter, mm",
                     "maker", url="https://www.farnell.com/datasheets/33632.pdf")
STUB_LENGTH = ((1, 26), (1.5, 32), (2, 38), (2.5, 43), (3, 46), (3.3, 49), (4.2, 55), (4.6, 58), (5.3, 62), (6, 66),
               (6.7, 70), (7.5, 74), (8.5, 79), (9.5, 84), (10.2, 89), (11.5, 95), (13, 102), (14, 107), (15, 111),
               (16, 115), (17, 119), (18, 123), (18.5, 127), (20, 131), (21, 136), (22, 141), (25, 151))
XOMETRY_WALLS = Source("Xometry, CNC machining thin walls", "a wall no taller than 10 x its thickness", "public",
                       url="https://www.xometry.com/resources/machining/cnc-machining-thin-walls/")
RAPIDDIRECT_WALLS = Source("RapidDirect, CNC machining thin walls", "15 x its thickness, the upper limit for a wall "
                           "nothing holds", "public",
                           url="https://www.rapiddirect.com/blog/cnc-thin-wall-machining-guide/")
WALL_REACH = (Factor(10.0, XOMETRY_WALLS), Factor(15.0, RAPIDDIRECT_WALLS))  # (recommended, feasible) x its thickness


def drill_length(d: float) -> float | None:
    """mm: the overall length of the shortest standard drill at least `d` across (`STUB_DRILLS`); None past the list."""
    return next((float(length) for size, length in STUB_LENGTH if size >= d - 1e-9), None)


def corner_need(depth: float, cutter: float | None) -> float:
    """mm: the least inside-corner radius for a cavity `depth` deep: depth/3 (Hubs), and 1.25 x the cutter's radius
    when `[cnc] cutter=` names its diameter (Hubs' worked example)."""
    need = CORNER_DEPTH.value * depth
    if cutter is not None:
        need = max(need, CORNER_TOOL.value * cutter / 2)
    return need


def stock_for(thickness: float) -> tuple[str, float]:
    """`(how, mm)`: the plate a part `thickness` thick is cut from: the cast plate itself when its thickness is on the
    grid (Gleich's C250, 5 to 80mm); else faced from the next grid size past it plus `STOCK_ALLOWANCE`; past the grid,
    a block. (Rolled 6082 plate, 20 to 80mm, is cheaper but rolled-skin: cast plate is the flat datum the research
    recommends, so the lint names it.)"""
    for t in PLATE_GRID:
        if abs(t.value - thickness) <= 0.01:
            return "cast plate", t.value
    need = thickness + STOCK_ALLOWANCE.value
    for t in PLATE_GRID:
        if t.value >= need - 1e-9:
            return "faced from cast plate", t.value
    return "a block past Gleich's cast plate (80mm), faced to", need


# --- a grown milled part's rules (grown bodies spec §5a: `Process.grow`) ---------------------------------------------

AICAD_GROW_CUTTER = Source("aicad's cutter for a grown milled part when [cnc] cutter is unset", "a 6mm cutter",
                           "typical", note="assumed: [cnc] cutter's own example; a job shop's common roughing size "
                                           "for pockets in plate. [cnc] cutter = \"...\" names the shop's own")
GROW_CUTTER = sourced(6 * mm, AICAD_GROW_CUTTER)


def grow_rules(part, profile, plane):
    """The cnc process's `Process.grow`: a grown milled plate's `GrowRules`, its openings milled through. Members no
    thinner than Hubs' recommended wall (`WALLS`: metal 0.8mm, plastic and wood 1.5mm); openings no narrower than the
    cutter (`[cnc] cutter`, else `GROW_CUTTER`) nor than the body's thickness over the reach's ratio (`reach_of`: Hubs'
    cavity at most 4 x as deep as it is wide); inside corners at `corner_need` (1.25 x the cutter's radius, and a
    third of the thickness where known), outside corners sharp; no taper; closed openings free. Allowables from the
    material (`aicad.process.strengths_of`)."""
    cnc = profile.settings("cnc")
    cutter = float(cnc.cutter.value) if cnc.cutter is not None else GROW_CUTTER.value
    depth = plane.thickness or 0.0
    column, _ = material_column(material_of(part, profile).value, tuple(profile.materials.values()))
    gap = max(cutter, depth / reach_of(part, profile).ratio)
    tension, compression, modulus = strengths_of(part, profile)
    return GrowRules(min_member=WALLS[column][0].value, min_gap=gap, inside_r=corner_need(depth, cutter),
                     outside_r=0.0, taper_deg=0.0, hollows="free", tension=tension, compression=compression,
                     modulus=modulus)


def grow_text() -> str:
    """`aicad help grow_cnc` (MCP aicad://reference/grow_cnc): what the cnc process does to a grown body."""
    return "\n".join([
        "A grown milled part (process = \"cnc\"): a plate with its openings milled through (aicad help grow)",
        "",
        f"  least member           Hubs' recommended wall: metal {WALLS['metal'][0].value:g}mm, plastic and wood "
        f"{WALLS['plastic'][0].value:g}mm",
        f"  least gap              the cutter ([cnc] cutter, else {GROW_CUTTER.value:g}mm), and the thickness over "
        f"{POCKET_DEPTH.value:g} (a cavity",
        f"                         at most {POCKET_DEPTH.value:g} x as deep as it is wide)",
        f"  corners                inside at {CORNER_TOOL.value:g} x the cutter's radius, and at least "
        f"{CORNER_DEPTH.value:.2g} of the thickness;",
        "                         outside sharp",
        "  taper                  none: the walls stand square to the plate",
        "  hollows                free (milled through)",
        "  allowables             the material's (aicad.process.strengths_of)",
        "  section                flat",
        "",
        "form=\"boxy\" suits it: members at 0, 45 and 90deg, inside corners only rounded. Keep a pad's top in the",
        "brief's own space: a grown outline that runs past a pad leaves an inside corner the cutter cannot reach",
        "(cnc-inside-corner).",
    ])
