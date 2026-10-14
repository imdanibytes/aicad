"""The machining rules R2's CNC lints read (R2 spec §6), each number on its source, and the arithmetic that grades a
reading: two thresholds per rule where a source gives two (below "recommended" warns, below "feasible" errors), one
where it gives one. `[cnc] shop` ("send-out", the default) or a part's own `shop = "self"` (the spoilboard, cut on the
machine as its first job): "self" makes the recommended line the error line, because a hobby router is one to two
orders less stiff than a VMC (the research); an info stays an info.

Wood and MDF read the plastics column (labelled assumed: the research gives metal and plastic only).

Pure Python: never imports OCP or `aicad.kernel`. The kernel reads the geometry (`aicad.kernel.cnc_lints`)."""
from aicad.cards._core import Source, sourced
from aicad.core.units import mm
from aicad.errors import AicadError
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
WOODS = ("pine", "oak", "plywood", "mdf", "hdf", "hardboard")


class CncError(AicadError):
    """A `[cnc]` setting or a part's `shop` that is not one aicad knows (`bad-profile`)."""

    code = "bad-profile"


def shop_text(value) -> str:
    return repr(value) if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"


def check_shop(value, where: str, source: str | None = None, path: str | None = None) -> str:
    """`value` as a shop ("send-out" or "self"), else `bad-profile` naming `where`."""
    if not isinstance(value, str) or value not in SHOPS:
        raise CncError(f"{where} is \"send-out\" (a job shop: Hubs' feasible column is the error line) or \"self\" "
                       f"(the machine cuts it: the recommended column is), got {shop_text(value)}", source=source,
                       path=path)
    return value


def material_column(material: str | None) -> tuple[str, bool]:
    """`(column, assumed)`: "metal" for a metal, else "plastic" (wood and MDF too, `assumed` True)."""
    name = material or ""
    if name.startswith(METALS):
        return "metal", False
    return "plastic", name in WOODS


def graded(fails_recommended: bool, fails_feasible: bool, shop: str) -> str | None:
    """The level of a reading: "error" past the feasible line (or, for a shop of "self", past the recommended one),
    "warning" past the recommended line, None within it."""
    if fails_feasible or (fails_recommended and shop == "self"):
        return "error"
    return "warning" if fails_recommended else None


def hole_depth_level(ratio: float, shop: str) -> str | None:
    """A drilled hole's depth over its diameter (Hubs): within 4 x nothing; 4 to 10 x an info (its "typical"); past
    10 x a warning; past 40 x an error. A shop of "self" errs past 4 x (Decision: the spec's "warns > 4 x (info past
    10 x)" read as a gradient, the recommended 4 x the self shop's limit)."""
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
