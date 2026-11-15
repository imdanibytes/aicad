"""The skills block a build's text ends with, written out literally for the
tests that compare a whole build text (M2d Task 5, from Task 4's note): the
`skills:` line and each `check NAME (why):` line exactly, and each Check
item by its binding id (`  [ ] intake: ...`). The items' wording may be
tightened by the proof loop's revisions; their ids may not."""

IDS = {
    "designing-an-object": ["intake", "options", "pieces", "loads", "skills-answered", "checks-pass", "measured",
                            "explained"],
    "making-joints": ["corner-joint", "plywood-corner", "bottom-groove", "shelf-housed", "back-rebated",
                      "depth-limit", "sliding-lid", "hinged-lid", "front-rail"],
    "mounting-and-bracing": ["load-stated", "arm-under-shelf", "brace-below", "arm-length", "wall-fixing",
                             "shelf-fixing", "hanging", "print-orientation"],
    "fitting-parts": ["from-mating-part", "plug-envelope", "reach", "bearing-seat", "insert-boss", "press-stated",
                      "sliding-fit"],
    "housing-electronics": ["board-part", "standoffs", "connectors-declared", "connector-flush", "board-clearance",
                            "lid", "vents", "walls"],
    # M2d Task 9
    "designing-for-fdm": ["orientation", "layers", "bed-face", "overhangs", "round-tops", "bridges", "walls",
                          "hollow", "corners", "flex", "bed-chamfer", "standard"],
    "machining-parts": ["stock", "setups", "inside-corners", "pocket-depth", "walls", "holes", "heads", "tolerances",
                        "edges", "turned", "standard"],
    # D1 Task 9
    "building-mechanisms": ["bought-in", "guide-rods", "lead-screw", "motor-mount", "stroke",
                            "reach", "nut-traps", "load-path",
                            "belt", "drive-sizing",  # G2b Task 11: the tensioner in belt (at most 12)
                            "stiffness",  # E7: pen-lift to building-a-cnc-machine, stiffness_ok its own
                            "cables"],  # W1 Task 11: bearing-retention in guide-rods, the cables their own
    # E7 (engine spec §2.7): a machine that moves a tool
    "building-a-cnc-machine": ["axes", "travel", "tool", "cut", "drives", "tip", "pen-lift", "feet", "switches",
                               "controller"],
}

FDM = ("designing-for-fdm", "process fdm")  # M2d Task 9: every fdm build

EVERY_BUILD = [("designing-an-object", "every build")]


def expected(spec: list[tuple[str, str]]) -> list[str]:
    """The block's lines for `spec` (each skill's name and why, in order):
    the headers in full, each item line up to its id."""
    lines = [f"skills: {', '.join(name for name, _ in spec)} (aicad skill NAME, aicad://skills/NAME)"]
    for name, why in spec:
        lines.append(f"check {name} ({why}):")
        lines += [f"  [ ] {i}: " for i in IDS[name]]
    return lines


def ends(lines: list[str], spec: list[tuple[str, str]]) -> list[str]:
    """Assert `lines` end with the skills block of `spec`; return the lines before it."""
    want = expected(spec)
    tail = lines[len(lines) - len(want):]
    assert len(lines) >= len(want), lines
    for got, line in zip(tail, want):
        assert got == line if not line.startswith("  [ ] ") else (got.startswith(line) and len(got) > len(line)), (
            got, line)
    return lines[:len(lines) - len(want)]
