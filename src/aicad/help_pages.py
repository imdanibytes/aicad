"""`aicad help addressing`, `aicad help api` and `aicad help materials` (D1 spec §5): how faces, patterns, points,
frames and sub-assemblies' exports are named and when each is refused (every snippet built by
tests/addressing/test_help.py and tests/test_a1_discovery.py, in tests/addressing/parts.py); the exported names by
area; the materials and their densities. The CLI prints them and the MCP server serves them
(aicad://reference/addressing, /api, /materials). Pure Python."""
from importlib import import_module

ADDRESSING = " (aicad help addressing)"  # the end of every refusal that touches the page's rules

SNIPPETS = (
    'self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")',
    "Holes(hole.nut_trap(M3), at=[xyz(x=-12 * mm, y=0 * mm)]).through(self.top_plane)",
    'self.mark = Holes(1 * mm, 1 * mm).through(self.pedestal.face("+x"))',
    'self.port("seat", self.top_plane)',
    "Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each([xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)])",
    "Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)",
    "Pad().at_each([Pose(-12 * mm, 0 * mm, 10 * mm), Pose(12 * mm, 0 * mm, 10 * mm)])",
    "screw_fits(M3, 10 * mm, through=self.pads[0].screw, into=self.base.left_trap)",
    'self.port("carriage", self.carriage)',
    'self.port("travel", self.slide)',
    'self.port("carriage", self.x.carriage)',
    "yield mech.turns(self, [self.x.travel, self.y.travel])",
)

_LINES = (
    "aicad addressing: how faces, patterns, points and frames are named, and when each is refused",
    "",
    "Faces by role: a feature's faces are its roles (aicad help features): self.block.top, self.pedestal.side;",
    "  a scoped selector picks a feature's face by the way it faces: " + SNIPPETS[2],
    "",
    "A face split by a later feature is its pieces: a union across it (a pedestal on a plate's top), a cut through it.",
    "  .on(face), joint() and Holes.through(face) need one face, so they refuse it (reference-cardinality, naming",
    "  the split); gap(), distance() and aicad measure take the pieces as they are.",
    "  Anchor on a datum on that plane instead, and drill or place from it:",
    "    " + SNIPPETS[0],
    "    " + SNIPPETS[1],
    "  Holes.through(<a datum>) drills along -n from where the holes meet material at or under its plane (a seat",
    "  or a nut trap's pocket starts there); one datum frame per Holes (a pattern of datums or a list is refused).",
    "",
    "Points: (u, v) offsets on one face's frame, or xyz(x=, y=, z=) in the part's own axes.",
    "  xyz on one face: give the in-plane coordinates; the one along the face's normal may be left out, and a point",
    "  more than 0.01mm off the face's plane is refused (bad-point).",
    "  xyz on a pattern of faces (bosses' tops) is refused: each face has its own (u, v); give (u, v) offsets, or none",
    "  for the faces' centres:",
    "    " + SNIPPETS[5],
    "",
    "Placing several: .at_each([Pose(x, y, z, turn), ...]) places copies in the part's own axes (z allowed):",
    "    " + SNIPPETS[6],
    "  .on(face).at_each([xyz(...)]) places on a face: its xyz leave out z (the face's plane gives it):",
    "    " + SNIPPETS[4],
    "",
    "Frames: Datum.frame(at=, normal=, turn=) is a frame of the part's own; Datum.offset(face, h) one parallel to a",
    "  face; Datum.offsets(face, [h0, h1]) a pattern of them (one each: levels[i]); each takes .on(), Holes.through()",
    "  and port() as a face does (aicad help frames).",
    "",
    "Ports and names: a part has one namespace for its features, children, params and ports; a port names a frame",
    "  for its parent (a face, a datum, a Holes pattern); inside the part use the face itself, outside joint() the",
    "  ports (joint(self.base.seat, self.lid.underside)); a child's port is never a feature's input.",
    "    " + SNIPPETS[3],
    "",
    "screw_fits pairs one through hole per into hole, each with its nearest: as many holes on each side, of direct",
    "  children (a pattern instance's: self.pads[0].screw); a pattern of pads screwed down takes one screw_fits each:",
    "    " + SNIPPETS[7],
    "",
    "Sub-assemblies: exports. A check names its own children, or what a child sub-assembly exports: a check that",
    "  reaches a part inside a child is refused (encapsulation), naming the port to add and where. A sub-assembly",
    "  exports a child part (or a part pattern) under its own name, and a motion of its own children (a mech.Slide,",
    "  Swing, Follower or Train; a Follower on its own export, not through its swing's):",
    "    " + SNIPPETS[8],
    "    " + SNIPPETS[9],
    "  A level up, a parent re-exports its child's export, one step at a time:",
    "    " + SNIPPETS[10],
    "  A port forwards a direct child's export, never a grandchild named through the child's insides",
    "  (self.port(\"pen\", self.gantry.head.pen) is refused, naming the one-level form). A pattern's export is",
    "  indexed a level up (self.mid.posts[1]).",
    "  A machine placing the axes names them through the child (self.x.carriage, self.x.travel) in any check:",
    "  no_interference, gap, screw_fits, threads_mate, reach (at=self.x.travel.to(40 * mm)), belt_ok, drives, sag,",
    "  lifts, holds and turns, alone or together:",
    "    " + SNIPPETS[11],
    "  drives, sag, lifts and belt_ok are measured in the lowest sub-assembly holding the part and the motion, and",
    "  refuse a motion a child holds but does not export. holds takes an exported part, or a whole sub-assembly, in",
    "  its path and supports, and an exported Belt (self.x.belt) or a Load on an exported part in loads=.",
    "  A motion moves in its own sub-assembly's axes, wherever that is placed and turned; a message names a part by",
    "  its path from the checking part (x.carriage at 40mm). An export is for checks: joint() still takes a face,",
    "  datum or frame port. Build once, place many: one sub-assembly class placed twice, the second turned",
    "  (.at(..., turn=90 * deg)), checks as two flat copies would (examples/plotter).",
)


def addressing_text() -> str:
    return "\n".join(_LINES)


# The areas `aicad help api` groups aicad's own names by: module -> area.
_AREAS = {
    "aicad.core.features": "features", "aicad.core.sketch": "features", "aicad.core.datums": "features",
    "aicad.thread.feature": "features", "aicad.core.boolean": "assemblies and tools",
    "aicad.core.part": "parts and assemblies",
    "aicad.core.pattern": "placement", "aicad.core.xyz": "placement", "aicad.core.stack": "placement",
    "aicad.checks": "checks (aicad.checks, aicad.access)", "aicad.access": "checks (aicad.checks, aicad.access)",
    "aicad.thread.mate": "checks (aicad.checks, aicad.access)", "aicad.catalog": "hardware (aicad.catalog)",
    "aicad.core.units": "units", "aicad._build": "building", "aicad.project": "building",
    "aicad.kernel.evaluate": "building", "aicad.diagnostics": "building",
    "aicad.structure": "structure (aicad.structure: loads, supports, holds)",
}
_SUBPACKAGES = ("aicad.parts", "aicad.hole", "aicad.thread", "aicad.kits.mech", "aicad.kits.fdm", "aicad.cards")


def api_text() -> str:
    """aicad's exported names by area (`from aicad import ...`), then each subpackage's own (`__all__`)."""
    import aicad

    groups: dict[str, list[str]] = {}
    for name in sorted(aicad.__all__, key=str.lower):
        module = aicad._LAZY.get(name, f"aicad.{name}")
        groups.setdefault(_AREAS.get(module, "subpackages (aicad.<name>)"), []).append(name)
    lines = ["aicad's names by area: from aicad import <name>; each subpackage by its own import",
             "Your project's own modules: a part file imports another by its path from the project root (on the path, "
             "not parts/): from parts.pcb import Pcb", ""]
    lines += [f"{area}: {', '.join(names)}" for area, names in groups.items()]
    lines.append("")
    for sub in _SUBPACKAGES:
        lines.append(f"{sub}: {', '.join(sorted(getattr(import_module(sub), '__all__', ()), key=str.lower))}")
    lines += ["", *_SAME_NAMES]
    return "\n".join(lines)


# Names exported twice, meaning different things (D1 Task 8: the tool for reach() versus the part's data).
_SAME_NAMES = (
    "Same name, different things:",
    "  aicad.hex_key(size=None, room=None) is a key tool for reach(): reach(self.lid.screws, tool=hex_key(3)) sweeps",
    "    a 3mm key from each screw's head; use it to say which key the check holds (None: each screw's own).",
    "    room= is where the hand grips it: the free length from the head's top to where the Ø20mm hand zone starts",
    "    (default its long arm, DIN 911's l1, in the socket; room=18*mm on a 2.5mm key is its short arm); ball_key()",
    "    takes room= too.",
    "  aicad.parts.hex_key(2.5) is the DIN 911 key's data (across flats and corners, its long and short arms);",
    "    use it to read a key's sizes, e.g. to size an access hole (aicad.parts.key_for(M3) gives a screw's own key).",
    "  aicad.screwdriver(tip, room) and aicad.parts.screwdriver(tip) are the same pair: the reach() tool and the",
    "    driver's data (PH1, PH2).",
)


# Not real material densities: fitted so a bought-in part's solid envelope (aicad.parts) weighs what the part does.
_EFFECTIVE = {
    "stepper_motor": "  (an effective density, not a material's: fitted so aicad.parts.Nema(17, 40mm) weighs a"
                     " NEMA 17-40's 280g; a NEMA 23-55's ~575g from it is an estimate)",
    "rolling_bearing": "  (an effective density, not a material's: fitted so an LM8UU's and a 608's solid rings weigh"
                       " about their typical 14g and 12g: 14.9g and 11.3g)",
    "gt2_belt": "  (an effective density, not a material's: a GT2 belt's 11.0 g/m over its 6 x 1.38mm bounding section)",
}


def materials_text() -> str:
    """The built-in materials and their densities; a project's [materials.<name>] adds one or overrides it."""
    from aicad.process import MATERIALS

    lines = ["aicad materials: a part's material = \"<name>\" (or [project] material); mass = volume x density", ""]
    lines += [f"  {name}  {density:g}g/cm³{_EFFECTIVE.get(name, '')}" for name, density in MATERIALS.items()]
    lines += ["", "  your own, in project.toml: [materials.<name>] density = \"1.2g/cm3\" (it overrides a built-in of "
              "that name); [material] density = ... for parts that name none"]
    lines += ["", *strength_lines()]
    return "\n".join(lines)


def strength_lines() -> list[str]:
    """E1: the printed materials' stiffness and strength, as `holds` reads them, each value with its source and
    specimen recipe; the metals' typical E and yield; how an allowable is composed."""
    from aicad.structure import data as d

    out = ["Strength (aicad help structure; holds reads these): printed specimens, 100% infill, as the makers test them",
           "  material  E  across-layer E  in-plane strength  across the layers  compressive  HDT (ABS, ASA: a hook "
           "test's softening, assumed)  week's clamp left"]
    for p in d.PRINTED.values():
        comp = f"{p.s_c.value:g}MPa" if p.s_c is not None else f"none sourced ({p.s_xy.value:g}MPa stands in)"
        creep = f"{p.creep.value:g}" if p.creep is not None else f"none sourced ({d.CREEP_ASSUMED.value:g} assumed)"
        out.append(f"  {p.name}  {p.e.value:g}MPa  x{p.e_ratio.value:g}  {p.s_xy.value:g}MPa  {p.s_z.value:.3g}MPa "
                   f"(x{min(p.k_across.value, p.z_ratio.value):g})  {comp}  {p.hdt.value:g}°C  {creep}")
    out.append("  sources:")
    seen = []
    for p in d.PRINTED.values():
        for src in (p.e.source, p.e_ratio.source, p.s_xy.source, p.z_ratio.source, p.k_across.source,
                    *((p.s_c.source,) if p.s_c is not None else ()), p.hdt.source):
            if src not in seen:
                seen.append(src)
    out += [f"    {src} ({src.kind}{': ' + src.note if src.note else ''})" for src in seen]
    out.append("  metals on a path (assumed: textbook values from Engineering ToolBox, not in the research; a "
               "datasheet replaces them): " + ", ".join(
        f"{m.name} E {m.e.value / 1000:g}GPa, yield {m.yield_.value:g}MPa" for m in d.METAL.values()))
    out += ["  allowable = in-plane strength x k_orient (1 along the layers; 0.5 across, 0.3 ABS/ASA unenclosed; the "
            "datasheet's Z share when lower) x k_infill x k_temp / SF (2.5 short, 4 sustained: design choices; "
            "[fdm] safety overrides)",
            "  PETG, sustained: 11.8MPa along the layers, 5.88MPa across (aicad help structure)"]
    return out
