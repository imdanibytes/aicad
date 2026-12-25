"""`aicad help layout` (L1 spec §9): stating a layout once and reading it everywhere, the text the CLI prints and the
MCP resource `aicad://reference/layout` serves. Every snippet in it is built by `tests/layout/test_discovery.py`.
Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad layout: state a relation once and read it everywhere (from aicad import Stack, xyz, sqrt, hypot, mm2, mm3)",
    "",
    "Named levels: a Stack is a value of sums, done once; nothing is solved",
    "  LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)  bottom to top along +z "
    "(Stack(start=0*mm, axis=\"z\", **layers); axis \"x\" or \"y\" lays out a row across a footprint)",
    "  LEVELS.bottom(\"board\"), LEVELS.top(\"board\"), LEVELS[\"board\"]  lengths in the frame of the part that "
    "holds them: 7mm, 8.6mm, (7mm, 8.6mm); LEVELS.height 16.6mm (the sum); LEVELS.between(\"standoff\", \"board\") "
    "from standoff's bottom to board's top",
    "  LEVELS.with_(headroom=10*mm) is a new stack; print(LEVELS.explain()) prints each layer's thickness, bottom "
    "and top",
    "  yield LEVELS.check(\"board\", self.board)  levels.check in checks(): the direct child (or each instance of a "
    "pattern), as placed, spans exactly that level along the axis (tol=0.01*mm), in the checking part's frame; a "
    "failure names both ends and the fix: \"board spans z 7.5..9.1mm, its level is 7..8.6mm: 0.5mm above its "
    "bottom and 0.5mm proud of its top; move board by -0.5mm along z\", or, when its thickness differs, "
    "levels.with_(board=1.8*mm) or the part",
    "  a level is everything the child spans: a board with parts on it spans board and parts, so give it one level "
    "(pcb=board_t + parts_h) or check a child that fills its level (a bare board, a spacer, a holder)",
    "  LEVELS.check(\"oled\", self.buttons, within=True)  passes a child that lies inside its level rather than "
    "spanning it (buttons beside a taller OLED); its failure names both ends too",
    "  checks() reads the stack where build() made it: a module constant (LEVELS) or self.levels = Stack(...) in "
    "build(), then yield self.levels.check(\"pcb\", self.pcb)",
    "  an unknown layer, a negative thickness or a bad axis is bad-stack",
    "",
    "Points in the part's own axes: xyz, wherever a face offset (u, v) is taken",
    "  Sketch.circle(1.5 * mm).on(self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top(\"board\") + USB_C.socket_h / 2))  "
    "a USB socket's centre over the board; a feature's or sketch's .on(), each pose of .at_each([xyz(...), ...]) "
    "(after .on(face), with no offset), and a child part's .on() and .at_each() (in the assembly's axes)",
    "  Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=15 * mm), xyz(x=20 * mm, y=-15 * mm)])  holes at points of "
    "the part, on one face (a pattern of faces takes (u, v))",
    "  the point is projected onto the face along its normal: leave out only the coordinate along the normal (z on a "
    "top face); an in-plane one left out, or a point more than 0.01mm off the plane, is bad-point",
    "  aicad inspect FILE PATH shows the (u, v) each xyz resolved to; Sketch.polygon refuses clockwise points and "
    "prints them reversed, ready to paste",
    "",
    "Measures and checks take what you name",
    "  aicad measure parts/kit.py \"kit.tray.pocket.area\"  a feature or a pattern instance measures as its faces in "
    "measure, distance(), bbox(), area() and .center; the reply says what it reduced to (as its 5 faces); .count "
    "of a feature stays refused",
    "  a face split by later cuts measures as its pieces in gap(), distance() and measure; joint() and .on() need "
    "one face (a datum seat)",
    "  .diameter and .radius of a D-bore read its arc (diameter of its arc; 1 flat face not counted); .axis is the "
    "point and direction its cylinders turn about; .center is the centroid of the faces as cut (a hole shifts it), "
    ".bbox_center the middle of their box (and of a part's: aicad measure FILE kit.tray.bbox_center)",
    "  yield gap(self.board.top, self.lid.lip_end, at_least=5 * mm)  room for the board's parts under the lid's "
    "lip: lip_end is a datum port (Datum.offset(self.plate.bottom, 2 * mm)), and a datum or frame port is its "
    "infinite plane: the distance from the other end's nearest point, along its normal; two parallel planes, their "
    "separation",
    "  a failing gap names the nearest points and the face each lies on; a failing no_interference the overlap's "
    "box, centre and bounding faces (in the checking part's frame; render --highlight diagnostics shows them); a "
    "failed fillet or chamfer its failing edges and the size that works on all of them",
    "  areas and volumes: (3*mm) * (4*mm) == 12*mm2, (2*mm) ** 3 == 8*mm3, sqrt(9*mm2) == 3*mm, hypot(30*mm, 40*mm) "
    "== 50*mm",
    "",
    "Each part prints its own way up",
    "  print_direction = (0, 0, -1)  a class attribute, as process is: the part's own, else its nearest "
    "ancestor's, else [fdm] print_direction; an ancestor's is read in each child's own axes (not turned with it): "
    "set it on the part that prints; a part modelled in its print pose (bed face on z = 0) needs none, one "
    "modelled as assembled that prints another way up (a lid modelled plate up, printed plate down) sets it",
    "  the print lints, max_overhang(), teardrops, the hole checks and export --each read it; aicad render FILE "
    "--part kit.lid --print draws the part in its print pose",
    "",
    "The build's text: the first line counts (ok — 18 checks passed, 1 warning); each failure follows in full, then "
    "the warnings; --checks (MCP checks=\"all\") lists the passing checks too; once you have read the skills, "
    "--no-skills (MCP skills=false) leaves their Check items out",
    "aicad build FILE --brief prints only the counts line, the failures and the warnings, each in full (and the "
    "slowest-checks line of a long build): no part tree, info rows, allowed warnings or skills blocks; the exit code is unchanged. Use "
    "it instead of grep, tail or cut -c on the output, which cut fixes off (no MCP option: the MCP text is already "
    "the build's own)",
    "Some checks only: aicad build FILE --only cables_ok,turns (MCP only=\"cables_ok,turns\") runs the checks and "
    "card rules whose names, or the functions that declared them (--only tip_ok keeps tip_ok(..., name=\"wood\")), "
    "start with a prefix given, --skip reach (MCP skip=) all but those; the geometry still "
    "builds whole. The build is partial, never ok: partial — 4 of 156 checks run (--only cables_ok), 4 checks passed "
    "(exit 3; FAILED and exit 1 when one fails), so build without them at a checkpoint and before calling it done; "
    "aicad test takes them too and is then never ok. A prefix no check's name nor function starts with is "
    "unknown-check, listing the prefixes the names start with and the functions",
    "inspect, measure, query and render answer about the tree and the geometry: the checks do not run (fast, and "
    "a pose given by -o does not bury the answer under the checks it fails); --checks (MCP checks=true) runs them "
    "and prints the failures after the output; render --highlight diagnostics runs them to mark the failed ones",
)


def layout_text() -> str:
    """The text of `aicad help layout` and of `aicad://reference/layout` (no trailing newline)."""
    return "\n".join(_LINES)
