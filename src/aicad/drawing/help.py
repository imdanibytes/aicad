"""`aicad help drawing` (M9 spec §6): what `aicad drawing` draws, what it reads and what it leaves out, the text the
CLI prints and the MCP resource `aicad://reference/drawing` serves. The sizes, scales and refusals are the code's own
(`aicad.drawing.sheet`, `decl`), and the ISO 2768-1 general tolerances are the catalog's table
(`aicad.core.iso286_tables`). Pure: never imports OCP or `aicad.kernel`."""
from aicad.core import iso286_tables as tab
from aicad.drawing.decl import DETAIL_FORM, SECTION_FORM
from aicad.drawing.sheet import ENLARGE_UNDER, LARGE, ORDER, SCALES, SHEETS, scale_text
from aicad.core.iso286 import num


def _range(lo, hi) -> str:
    return f"over {num(lo)}" if hi is None else f"{num(lo)}-{num(hi)}"


def _angle(deg: float) -> str:
    minutes = round(deg * 60)
    return f"{minutes // 60}°" + (f"{minutes % 60:02d}'" if minutes % 60 else "")


def general_tolerances() -> list[str]:
    """ISO 2768-1's linear (Table 1) and angular (Table 3) permissible deviations, a row per class."""
    head = "  class  " + " ".join(f"{_range(lo, hi):>9}" for lo, hi in tab.LINEAR_RANGES)
    rows = [f"  {c:<6} " + " ".join(f"{'-' if t is None else '±' + num(t):>9}" for t in tab.LINEAR[c])
            for c in "fmcv"]
    ahead = "  class  " + " ".join(f"{_range(lo, hi):>9}" for lo, hi in tab.ANGULAR_RANGES)
    arows = [f"  {c:<6} " + " ".join(f"{'±' + _angle(t):>9}" for t in tab.ANGULAR[c]) for c in "fmcv"]
    return ["  Linear sizes (mm, ISO 2768-1 Table 1; - where the standard gives none):", head, *rows,
            "  Angles, by the shorter leg (mm, Table 3):", ahead, *arows]


def drawing_text() -> str:
    """The page."""
    sheets = ", ".join(f"{n} ({SHEETS[n][0]:g} x {SHEETS[n][1]:g})" for n in (*ORDER, *LARGE))
    scales = ", ".join(scale_text(s) for s in SCALES)
    return "\n".join([
        ("aicad drawing: ISO drawings of the made parts, to read a part back as a machinist would "
         "(aicad drawing FILE [options]; MCP drawing)"),
        "",
        "Files: <out>/drawings/<id>-<part>.svg, .pdf and .png (<root>/out unless --out; .dxf with --format dxf),",
        "  named by BOM id as the fab pack names part files (P18-left); their paths are printed, each drawing's",
        "  notes under them. Without --part, one drawing per made part (a BOM P row, drawn from its first",
        "  instance). aicad export --format fab writes the same drawings into fab/drawings/, with their DXFs.",
        "  The same build writes the same bytes (no dates: the revision is the git sha); the PNG's bytes also",
        "  depend on the Pillow and FreeType versions, so they are stable per environment, not across them. The",
        "  model's checks do not run (--checks runs them).",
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
        "  or turned part's [cnc] tolerance), scale, size, sheet, mm, the projection symbol, the revision (the project's git",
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
         " and A3 that holds it, else 1:2 there, else 1:5 on the smallest sheet, else A2 at what fits, else A1"
         " then A0 (taken only so, or named by --sheet)."),
        "  Where a mark (a dimension, a callout, a hole id) cannot be placed at that step, a larger sheet and then a",
        "  larger scale (up to 5:1, for a part of any size) are tried before a smaller one: a smaller scale dropping",
        "  marks is never taken over a larger one that drops some too.",
        "  --sheet and --scale force them; a scale that does not fit is refused, naming the sheet that would hold it.",
        "",
        f"Sections: --section {SECTION_FORM}",
        "  PLANE and AT are the part's own axes and coordinates (as its model reads: x=30 is the part's x = 30mm),",
        "  turned into its shop frame; a refusal names both (part x = 30mm (shop y = 70mm)). VIEW is a shop-frame",
        "  view. Section(plane=, at=) in drawing() reads the same way.",
        "  The body is cut on that plane, the side toward the viewer taken away, the rest drawn with no",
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
        "A part's drawing() (from aicad import Dim, Section, Detail, Note, Auto) yields what its drawings add; it runs",
        "  only when a drawing is made, never in a plain build:",
        "    def drawing(self):",
        "        yield Dim.distance(self.body.left, \"cb[0]\")   # a hole of a Holes by its path string",
        "        yield Dim.diameter(self.bore, fit=\"H7\")",
        "        yield Dim.angle(self.body.top, self.chamfer_face)",
        "        yield Section(\"A\", plane=\"x\", at=40 * mm, view=\"front\")",
        "        yield Note(\"Break sharp edges 0.2\")",
        "  A Dim is the measure expression it names (distance(a, b), a.diameter, angle(a, b)) run on the build; refs",
        "  are refs, features, datums or path strings (from the part first, then from the root). A Datum.axial is a",
        "  plane (the plane through its axis), so it measures as a plane, never as the axis. Square across parallel",
        "  planes; a hole's axis to a plane; axis to axis (along=\"x\"|\"y\"|\"z\": the part's own axis, turned into",
        "  the shop frame; refusals name both, along part x (shop y)); else the nearest points. It goes in the first",
        "  drawn view that shows it true; view= picks one, and one that shows it foreshortened or end on is refused,",
        "  naming the views that show it true. A line or angle no standard view shows true is refused. tol= (0.05",
        "  or (upper, lower)) and fit= add to its text. Refused: unknown-path (a ref not of this part), measure's",
        "  not-measurable and ambiguous-measure, bad-drawing-args; each at the Dim's own line.",
        "  Sections and details from drawing() are drawn with --section/--detail ones; notes left of the title block.",
        "  aicad drawing refuses a part whose drawing() fails or whose declaration is refused; the fab pack draws",
        "  it without what failed (its declared dimensions, then its sections and details; the automatic ones",
        "  kept), says so on the sheet and in README.md, and lists it in GAPS.md.",
        "",
        "Automatic dimensions (before the declared ones; yield Auto(False) in drawing() for none):",
        "  the blank's overall X and Y on top, Z on front; each hole's position as ordinates from the shop origin",
        "  (the least corner, the CNC work zero, marked 0) along the bottom and left edges of the view that sees it",
        "  end on (top for +-Z, front/back for -+Y, right/left for +-X), one per distinct value, equal to the hole",
        "  table's mouths; its id from the hole table (A1) beside it; one callout per Holes feature and face, led to",
        "  its lowest-numbered hole: 4x Ø5.5 THRU, counterbore and depth symbols for a seat (Ø5.5 THRU, cbore Ø10",
        "  depth 5.2), M4x0.7 depth 10, tap drill Ø3.3 depth 14, slot 5.5 x 11.5, Ø8 H7 (+0.015/0) (a fit outside",
        "  the ISO 286 tables reads its name and is a note); a pocket's depth and outline (more than 12 in a view go",
        "  in a table, each by its id); a sweep's path, its points in a table, and its section (Ø38 along path 1); a",
        "  draft's angle and the plane it narrows from; a split's plane; a fillet's R3 and a chamfer's C1, counted;",
        "  each solid's walls and steps (a rib, a boss, a tab) as ordinates of its faces",
        "  (top for X and Y, front for Z; a face on the blank's own is the overall size's), a cylinder's diameter",
        "  (Ø16) and its axis (on a turned part, the overall size reads Ø30); an external thread's designation and",
        "  class (Tr16x4-7e, M10-6g) on a leader and its length. A sheet part also gets its flat pattern (Flat",
        "  pattern, 1mm): the blank, its bend lines and notes (UP 90° R1 K0.325), its size and the bend lines'",
        "  ordinates. A welded tube's coped ends are given by the cope templates (welds/), which a note names.",
        "  What no drawn view shows is listed as not placed in the notes.",
        "",
        "undimensioned-feature (info): each manufacturing feature (a Holes instance, a clip mount in the hole table,",
        "  a cutting Extrude or Sweep, a fillet or chamfer, a draft, a split) its drawing does not",
        "  locate, does not size, or neither, counting only what it placed (on a view or in a hole table): printed under the drawing (info: undimensioned-",
        "  feature: <feature path>: not located), in the reply's diagnostics, and in the fab pack's GAPS.md. A Dim",
        "  naming the feature covers it (a distance or angle locates it, a diameter sizes it). Never a build lint.",
        "undimensioned-body (info): a body joined from several solids (a floor and ribs, a slab and a boss) whose",
        "  walls and steps are not all dimensioned: a solid neither a Dim names nor its placed automatic ordinates",
        "  locate and size along each axis. Reported once per such part, naming those solids.",
        "  Where a crowded view's hole ids run into each other or its holes' marks meet (crowded: ... in the notes),",
        "  the sheet and scale search takes a larger sheet or scale, as for a mark not placed.",
        "",
        "Tolerances (ISO 2768-1, ISO 286): the title block states the general tolerance, a cnc part's [cnc]",
        "  tolerance (default ISO 2768-m), which every untoleranced dimension carries. Its values:",
        *general_tolerances(),
        "  Dim.distance(a, b, tol=0.05*mm) reads 40 ±0.05; tol=(0.1*mm, 0*mm) reads 40 +0.1/0 (ISO 129-1 limits).",
        "  Dim.diameter(ref, fit=\"H7\") reads Ø8 H7 (+0.015/0), the limits made by ISO 286-1's rules from its",
        "  tables (every class: IT01 to IT18, letters a to zc and A to ZC, to 3150mm), on the modelled size to",
        "  0.001mm (a bore modelled at 6.35 reads Ø6.35 H7), or on the intended size: Dim.diameter(ref,",
        "  fit=\"H7\", nominal=8*mm). fit=Tolerance.hole(0.008*mm, 0*mm) reads Ø54 +0.008/0; a fit graded by",
        "  Part.fit(on, \"h4\", grades=3) adds 3 GRADES.",
        "  A Holes bore with a fit (hole.bore(fit=\"snug\" or \"slide\"): H7) reads the same in its callout, on",
        "  the spec's size. A class the standard gives no value for is drawn as the plain name and noted (fit not",
        "  in the table: t6 at Ø20: ISO 286-1 gives t over 24 up to 3150mm only).",
        "  drawing-tolerance (warning): a toleranced dimension whose measured value lies outside its own limits (a",
        "  bore modelled at 8.05 drawn fit=\"H7\", nominal=8*mm, which reads Ø8 H7): <expr> measures 8.05,",
        "  outside 8 to 8.015.",
        "  It is drawn as declared, never moved to fit; printed under the drawing and a line in GAPS.md.",
        "",
        "Formats: svg, pdf and png by default; dxf (--format dxf) holds the views at 1:1 in model mm as ASCII R12",
        "  (layers VISIBLE, HIDDEN, CENTER, THREAD, HATCH, DIMS, TEXT), the plan view's origin at the shop origin,",
        "  so a CAM import lines up with the part's STEP. The fab pack writes all four.",
        "",
        "The assembly drawing: aicad drawing FILE --assembly [PATH] (MCP drawing assembly=true or a path), and the",
        "  fab pack's drawings/assembly.pdf: the assembly as built in iso (polygonal hidden-line removal, labelled",
        "  approximate; cables and belts left out), a balloon (ISO 6433) on each BOM row with a part in view,",
        "  numbered with its BOM id (P07, B12), and the BOM table (ISO 7573) above the title block, continued on",
        "  further sheets (BOM continued). The PDF has a page a sheet; the SVG and PNG of sheet n are assembly-n.",
        "  A sub-assembly's files and number carry its path (assembly_left.head.pdf, rig-ASM-left.head). A row",
        "  with no part in view is noted (not visible: P12), as are fasteners the model has none of (None in the",
        "  model: M3). The fab pack's drawings/drawings.md indexes every drawing: its sheet, scale, files, notes and undimensioned-feature, undimensioned-body and",
        "  drawing-tolerance counts.",
        "",
        "The wiring diagram (W5): aicad drawing FILE --wiring (MCP drawing wiring=true), and the fab pack's",
        "  drawings/wiring.svg and .pdf: each part with a landed port a box of its ports and pins, each pin labelled",
        "  with where its cores land (-> drv_x.control PUL+ (x_step 1 BK)), open pins said why, spares not drawn;",
        "  columns by circuit stage (mains, supplies, then by cables from a supply, loads and sensors last); each",
        "  cable a line between its ports, labelled with its name and cores, in the channels between columns, never",
        "  through a box. A3 sheets, as many as it takes: the PDF has a page a sheet, sheet n's SVG and PNG are",
        "  wiring-n. No scale and no DXF.",
        "",
        "The profile's [drawing] section (project.toml): projection = \"first\" (default) or \"third\" (top above",
        "  front, right to its right, and the title block's symbol); sheet = \"A3\" (each part drawing's sheet unless",
        "  --sheet names one); formats = [\"svg\", \"pdf\", \"dxf\"] (what aicad drawing and the pack write unless",
        "  --format names them). A bad value is bad-profile.",
        "",
        "A drawing reads no check: it shows the part as modelled, not whether it passes.",
    ])
