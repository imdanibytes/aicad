"""`aicad help render` (X1 spec §4): what `aicad render` draws and how to ask for it, the text the CLI prints and the
MCP resource `aicad://reference/render` serves: the views, highlight and labels, sections, the print pose, and the
exploded view (what it reads, what it moves, what it leaves in place). Pure Python: never imports OCP or
`aicad.kernel`."""

_LINES = (
    "aicad render: PNG pictures of the build, to check what you built looks right "
    "(aicad render FILE [options]; MCP render)",
    "",
    "Files: <root>/out/<part>-<view>.png (--out DIR elsewhere); their absolute paths are printed. The model's checks",
    "  do not run (--checks runs them; --highlight diagnostics does unless --no-checks). The same build draws the",
    "  same bytes.",
    "",
    "Views (--views iso,front,top, the default)",
    "  iso (from +x+y+z), front (looking along +y), back, left, right, top (looking down), bottom (looking up);",
    "  along+x ... along-z (looking along that axis); from+x-y+z (an iso from that corner, any signs). Z is up on",
    "  screen except looking along z, where +y is. Each view is fitted to what it shows. --size WxH (800x600).",
    "",
    "Where faces are",
    "  --highlight PATH (repeatable): faces, features or parts drawn red, full or relative to the root; a datum or",
    "  frame port as a u/v/n triad. --highlight diagnostics alone marks the build's findings and failed checks.",
    "  --labels numbers every face with room for a marker and prints the legend (N  <tag>).",
    "  --part P draws P's subtree only.",
    "",
    "Sections: --section PLANE[:OFFSET] (xy, yz, xz; mm along the normal) cuts every body; each view removes the",
    "  half on its side so the cut face (hatched) faces the camera; --flip removes the other half. Written as",
    "  <part>-<view>-section-<plane>[-<offset>mm][-flip].png. A plane that misses every body is refused.",
    "",
    "Print pose: --part P --print draws P's own body alone as export --each writes it (its print_direction up, on",
    "  z = 0), as <part>-print-<view>.png; a machined (cnc) part has none.",
    "",
    "Exploded view: --explode [FACTOR] (X1), written as <part>-explode-<view>.png",
    "  It reads the verified build orders (build_order: declared, or the default one on an assembly that declares",
    "  none). A plain render's build runs none, so it runs the deferred build_order checks alone after the build,",
    "  through the check cache (as aicad build --only build_order does: an unchanged model replays them); --checks",
    "  runs every check and them; --no-checks runs none.",
    "  Each part comes off along the straight way its build step was verified to come off, the first fitted staying",
    "  put; a part rides with what it stands on (its supports going the same way); the distance shown is its travel",
    "  cut to its own size plus a gap and to 0.3 of the assembly's size. A sub-assembly moves whole at its parent's",
    "  level, then its own plan pulls its parts apart within it, turned with it. FACTOR (default 1) scales every",
    "  distance; 0 moves nothing (the plain picture).",
    "  --explode-depth N pulls apart N levels (default: all); deeper sub-assemblies move whole.",
    "  --steps numbers each moved part by its build step (3 at the top, 2.3 for step 3 of step 2's sub-assembly) at",
    "  its visible pixel deepest inside its outline, and prints the legend: N  <part>  off along +z, 16mm (the way in",
    "  the world's axes, the true travel; parts named from the rendered root), or N  <part>  with <sub-assembly> for",
    "  one moved only with it; a step with no room for a marker is listed (not visible in this view).",
    "  Cables and belts are hidden; --show-flexible draws them riding with their assembly, not pulled off.",
    "  Not moved, and said so after the paths (not exploded: <path> (<why>)): every child of an assembly with no",
    "  build order or whose order failed (its message follows: build order failed: ...), a step with no way off, a",
    "  cable or belt; with --no-checks, each reads (build orders not run: checks off). At FACTOR 0 none is listed.",
    "  Only straight moves of rigid parts: nothing is swung or bent. Each level is pulled apart by its own plan, so a",
    "  part can land in one moved at another level: two parts drawn through each other that were not as built are",
    "  said after the paths (overlaps in the exploded view: <a> / <b>), not moved apart.",
    "  Refused (bad-render-args), before any build order runs: with --section or --print; with --highlight unless",
    "  FACTOR is 0; --steps with --labels; a negative or infinite FACTOR, --explode-depth below 1; --explode-depth,",
    "  --steps or --show-flexible without --explode.",
    "  --explode takes the next word as its FACTOR (--explode parts/x.py is refused: not a number): put the target",
    "  first (aicad render parts/x.py --explode) or give FACTOR (--explode 1 parts/x.py).",
    "  export --format fab writes the iso exploded view with its steps as fab/explode-iso.png.",
)


def render_text() -> str:
    """The page."""
    return "\n".join(_LINES)
