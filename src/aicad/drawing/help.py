"""`aicad help drawing` (M9 spec §6): what `aicad drawing` draws, what it reads and what it leaves out, the text the
CLI prints and the MCP resource `aicad://reference/drawing` serves. The sizes, scales and refusals are the code's own
(`aicad.drawing.sheet`, `decl`). Pure: never imports OCP or `aicad.kernel`."""
from aicad.drawing.decl import DETAIL_FORM, SECTION_FORM
from aicad.drawing.sheet import ENLARGE_UNDER, ORDER, SCALES, SHEETS, scale_text


def drawing_text() -> str:
    """The page."""
    sheets = ", ".join(f"{n} ({SHEETS[n][0]:g} x {SHEETS[n][1]:g})" for n in ORDER)
    scales = ", ".join(scale_text(s) for s in SCALES)
    return "\n".join([
        ("aicad drawing: ISO drawings of the made parts, to read a part back as a machinist would "
         "(aicad drawing FILE [options]; MCP drawing)"),
        "",
        "Files: <out>/drawings/<id>-<part>.svg, .pdf and .png (<root>/out unless --out), named by BOM id as the fab",
        "  pack names part files (P18-left); their paths are printed, each drawing's notes under them. Without",
        "  --part, one drawing per made part (a BOM P row, drawn from its first instance). aicad export --format fab",
        "  writes the same drawings into fab/drawings/. The same build writes the same bytes (no dates: the revision",
        "  is the git sha); the PNG's bytes also depend on the Pillow and FreeType versions, so they are stable per",
        "  environment, not across them. The model's checks do not run (--checks runs them).",
        "",
        "What a drawing reads",
        "  The part's own body in its shop frame (the frame its fab-pack file is in: thickness on Z, the long side on",
        "  X, the first setup up), projected by OpenCascade's exact hidden-line removal: visible edges wide, hidden",
        "  ones dashed, tangent edges left out. A part of over 600 faces is drawn polygonal, and its views say so.",
        "  Centre lines and cosmetic threads come from the hole features (Holes and their specs), never the B-rep:",
        "  a centre cross on a hole seen end on, an axis line on one seen side on, a pitch circle on a bolt circle; a",
        "  tapped hole's 3/4 circle at the major diameter end on, two thin lines side on.",
        "  The title block (ISO 7200): the BOM row's designation and the part's class (left (upright)), the number",
        "  <root>-<id>, the part and its instances, material, process, mass (3 figures), the general tolerance (a cnc",
        "  part's [cnc] tolerance), scale, size, sheet, mm, the projection symbol, the revision (the project's git",
        "  sha, +dirty for changes under the project root) and the aicad version.",
        "",
        "Views (--views front,top,right,left,back,bottom,iso; default front, top, right and iso)",
        "  Named in the shop frame: front looks along +Y, top down -Z, right along -X; iso from +X -Y +Z, with no",
        "  hidden lines. First angle (ISO 5456-2): top below front, right to its left. A plate (Z under a fifth of X",
        "  and of Y) leaves right out unless a hole is drilled along X. back with no side view between it and front",
        "  is drawn in the free space, labelled Back.",
        "",
        f"Sheet and scale: {sheets} mm, landscape (A4 may turn portrait). The scale is ISO 5455's ({scales}):",
        (f"  a part under {ENLARGE_UNDER:g}mm is drawn at 5:1 or 2:1 on A4 where it fits; else 1:1 on the smaller of A4"
         " and A3 that holds it, else 1:2 there, else 1:5 on the smallest sheet, else A2 at what fits."),
        "  --sheet and --scale force them; a scale that does not fit is refused, naming the sheet that would hold it.",
        "",
        f"Sections: --section {SECTION_FORM}",
        "  The body is cut on that shop-frame plane, the side toward the viewer taken away, the rest drawn with no",
        "  hidden lines; the cut faces are hatched at 45 degrees, 3mm apart (a second section at 135), holes left",
        "  clear. The parent view gets the cut line with the letter and viewing arrows; the section is labelled A-A",
        "  and sits in projection beside its parent where that place is free. A hole the plane runs along draws its",
        "  axis and thread; one it cuts across, its centre cross and thread circle.",
        f"Details: --detail {DETAIL_FORM}",
        "  The parent view gets a thin circle and the letter; the detail, labelled B (5:1), is that circle's lines",
        "  at its own scale.",
        "",
        "Refused (bad-drawing-args): a part that is not made (bought, an assembly, a tool: the made parts listed); a",
        "  view that is none of the seven; a section plane that misses the body (naming its extent) or that its view",
        "  sees face on; a section or detail on a view not drawn; a label used twice; a detail whose circle holds",
        "  nothing, whose centre is outside its view, or whose scale is not larger than the sheet's; a scale not in",
        "  ISO 5455's list; sections or details without --part on a model of several made parts.",
        "",
        "Not drawn yet: dimensions and hole callouts (M9b; the hole tables in the fab pack hold the sizes until",
        "  then), tolerances and fits on the views, the assembly sheet with balloons, DXF (M9c). A drawing reads no",
        "  check: it shows the part as modelled, not whether it passes.",
    ])
