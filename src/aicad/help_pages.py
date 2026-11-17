"""`aicad help addressing`, `aicad help api` and `aicad help materials` (D1 spec §5): how faces, patterns, points,
frames and sub-assemblies' exports are named and when each is refused (every snippet built by
tests/addressing/test_help.py and tests/test_a1_discovery.py, in tests/addressing/parts.py); the exported names by
area; the materials and their densities. `aicad help project`: every key project.toml takes, its default and what
reads it (tests/test_help_discovery.py holds it to the parser's own keys). `TOPICS` is every `aicad help` topic:
the CLI's choices and its index (`aicad help` alone) are made from it, and the MCP server serves each page
(aicad://reference/<topic>) and the index (aicad://reference). Pure Python."""
import textwrap
from collections.abc import Sequence
from importlib import import_module

from aicad.analysis.kits import kits, topics

from aicad.errors import ADDRESSING  # noqa: F401 - the end of every refusal that touches the page's rules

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
    "yield mech.turns_ok(self, [self.x.travel, self.y.travel])",
)

# A build state as `help addressing` shows it (R2 spec §7): tests/test_r2_help.py builds it on the bench of
# tests/reach/test_r2_states.py
STATES_EXAMPLE = 'yield reach(self.bracket.screw, without=[self.over, self.lid], out={self.lid: "+z"})'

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
    "  children (a pattern instance's: self.pads[0].screw); into= also takes several parts' holes, each screw paired",
    "  with the one on its axis (T-nuts: into=self.nuts, their pattern, or into=[n.thread for n in self.nuts]); a",
    "  pattern of pads screwed down takes one screw_fits each:",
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
    "  aicad measure, inspect, render --part and export --part read a part's export as the part: bbox(x.tool),",
    "  x.tool.shank.top, x.posts[1]. A motion port has no body to measure: measure a part it moves.",
    "",
    "Build and service states: reach(..., without=[...]) takes the parts off in that order (a build step's \"fitted",
    "  after these screws\", or a service's), each with its own screws reached once the earlier ones are off and its",
    "  straight way out verified (its extent plus 5mm, along out= or the first clear of its screws' axes, its",
    "  contacts' normals and the six axes); what is held to it by joint() alone comes off with it:",
    "    " + STATES_EXAMPLE,
    "  out={part: \"+z\"} declares a part's way out, in this assembly's axes; none clear fails no-straight-escape",
    "  (its fix a state that passes, what is in the way off first, verified, or else the part to change). A",
    "  failing reach offers the state that passes, the parts in the way taken off first (reach(...,",
    "  without=[self.over, self.lid]) clears it, verified: ...): paste it, or drive the screw before those parts go",
    "  on. A part a target screw is driven into or clamps is never taken off (the screw would hold nothing). No",
    "  state is offered while the desk under the feet alone blocks a target (taking parts off can't clear it):",
    "  drive it from above, or at the bench (reach(..., desk=False)). Every clearance hole over a screw-taking hole",
    "  reads as a screw; holes no screw is in at that step (a spoilboard's clamp grid, spare holes) are never a",
    "  part's fastening screws with reach(..., empty=[self.spoil.clamp]).",
)


def addressing_text() -> str:
    return "\n".join(_LINES)


FAB_AREA = "the fab pack (aicad export --format fab: aicad help fab)"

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
    "aicad.structure": "structure (aicad.structure: loads, supports, holds_ok)",
    "aicad.fab.declare": FAB_AREA,
    "aicad.drawing.decl": "drawings (a part's drawing(): aicad help drawing)",
    "aicad.sim": "simulation mode (a part's probes(): aicad help sim)",
}
_SUBPACKAGES = ("aicad.parts", "aicad.hole", "aicad.thread", "aicad.kits.mech", "aicad.kits.fdm", "aicad.cards",
                "aicad.sim")


def api_text() -> str:
    """aicad's exported names by area (`from aicad import ...`), then each subpackage's own (`__all__`)."""
    import aicad

    groups: dict[str, list[str]] = {}
    for name in sorted(aicad.__all__, key=str.lower):
        module = aicad._LAZY.get(name, f"aicad.{name}")
        groups.setdefault(_AREAS.get(module, "subpackages (aicad.<name>)"), []).append(name)
    lines = ["aicad's names by area: from aicad import <name>; each subpackage by its own import",
             "aicad help <name> prints one's signature, docstring and fields (aicad help mech.Swing, aicad help "
             "BallBearingSpec, aicad help parts.NEMA17); aicad help --find WORD searches every page",
             "Your project's own modules: a part file imports another by its path from the project root (on the path, "
             "not parts/): from parts.pcb import Pcb", ""]
    notes = _area_notes()
    for area, names in groups.items():
        lines += [f"{area}: {', '.join(names)}", *notes.get(area, ())]
    lines.append("")
    for sub in _SUBPACKAGES:
        lines.append(f"{sub}: {', '.join(sorted(getattr(import_module(sub), '__all__', ()), key=str.lower))}")
    lines += ["", *_SAME_NAMES]
    return "\n".join(lines)


# A call `help api` shows as is (the A1 after-probe 3 tried any_of(a, b, c) first); tests/test_help_discovery.py
# builds it
ANY_OF_EXAMPLE = "yield reach(self.block.holes, at=any_of([self.slide.to(0 * mm), self.slide.to(60 * mm)]))"


def _area_notes() -> dict[str, tuple[str, ...]]:
    """Lines under an area's names: the signatures a name alone does not give (any_of's from the function itself)."""
    from inspect import signature

    from aicad.access import any_of
    from aicad.fab.declare import build_order, buy, step_note

    any_of_signature = signature(any_of).replace(return_annotation=signature(any_of).empty)

    def fab(f):
        return f"{f.__name__}{signature(f).replace(return_annotation=signature(f).empty)}"

    return {"checks (aicad.checks, aicad.access)": (
        f"  any_of{any_of_signature}: reach's at=, each screw reachable in one of the positions at least; "
        "positions a list",
        "    of two or more, each a slide.to(...) or a list of them together (not checks, not several arguments):",
        "    " + ANY_OF_EXAMPLE),
        FAB_AREA: (f"  {fab(buy)}: a BOM row for what the model draws no body for; {fab(step_note)}: a note on one "
                   "build step;",
                   f"    {fab(build_order)}: the verified order the children go on; all three go in checks() and are",
                   "    records or deferred, not checks that fail a plain build (aicad help fab)")}


# Names exported twice, meaning different things (the tool for reach() versus the part's data).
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
    lines += ["", "  mdf, hdf and hardboard are typical, from makers' datasheets (Roseburg MDF, Kronospan thin HDF, "
              "EN 622-2 hardboard at 0.9 or more)",
              "  your own, in project.toml: [materials.<name>] density = \"1.2g/cm3\" (it overrides a built-in of "
              "that name); [material] density = ... for parts that name none",
              "  the woods and boards (pine, oak, plywood, mdf, hdf, hardboard) have no strength data: holds fails a "
              "path part of them, naming it; make it a Support instead (aicad help structure)"]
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
    out.append("  metals on a path (steel, stainless_316, aluminium_6061 and brass assumed: textbook values from "
               "Engineering ToolBox, not in the research; carbide typical, Goodfellow's WC-6%Co; EN AW-6063 and the "
               "extrusions the maker's, Hydro's data sheet; a datasheet replaces them): "
               + ", ".join(
        f"{m.name} E {m.e.value / 1000:g}GPa, yield {m.yield_.value:g}MPa" for m in d.METAL.values()))
    out += ["  allowable = in-plane strength x k_orient (1 along the layers; 0.5 across, 0.3 ABS/ASA unenclosed; the "
            "datasheet's Z share when lower) x k_infill x k_temp / SF (2.5 short, 4 sustained: design choices; "
            "[fdm] safety overrides)",
            "  PETG, sustained: 11.8MPa along the layers, 5.88MPa across (aicad help structure)"]
    return out


_PROCESS_LINE = object()  # where `_PROJECT_LINES` takes the `[project] process` lines (`_process_lines`)
_KIT_MATERIAL_LINE = object()  # and the analysis kits' `[materials.<name>]` keys (`_kit_material_lines`)


def _kit_material_lines() -> list:
    """Each analysis kit's material property (`aicad.analysis.kits.MaterialProperty`), as `[materials.<name>]` takes
    it: its example value, what it means, its unit and its kit."""
    out = []
    for kit in kits():
        for m in kit.materials:
            where = f"aicad help {kit.topic.name}" if kit.topic is not None else f"the {kit.name} kit"
            out += textwrap.wrap(f"{m.name} = {m.example}  {m.means}, in {m.unit} ({where}); a built-in's own figure "
                                 f"stands unless it is given", 116, initial_indent="  ", subsequent_indent="    ")
    return out
PAGE_WIDTH = 116  # the project page's widest line


def _process_lines() -> list[str]:
    """The `[project] process` key's lines: every process kind in the registry's order (`aicad.process.PROCESSES`),
    wrapped as the page wraps, under the key's indent."""
    import textwrap

    from aicad.process import PROCESSES

    kinds = list(PROCESSES)
    text = (f"process = \"fdm\"  the process of a part that sets none (its own, else an ancestor's, else this): "
            f"{', '.join(kinds[:-1])} or {kinds[-1]}. Default fdm when the file has an [fdm] section, else none. fdm "
            f"parts get the printing lints (aicad help lints) and the printed holes' allowances (aicad help holes); a "
            f"part's class sets its own:")
    return textwrap.wrap(text, PAGE_WIDTH, initial_indent="  ", subsequent_indent="    ", break_long_words=False,
                         break_on_hyphens=False)


# `aicad help project`: each `  key = value` line is TOML as project.toml takes it, the value its default unless the
# line says otherwise (tests/test_help_discovery.py loads them all and holds the keys to `aicad.profile`'s parser).
_PROJECT_LINES = (
    "aicad project: the keys project.toml takes, each with its default and what reads it",
    "",
    "project.toml marks the project's root: aicad builds from the nearest directory holding one. Every section and",
    "  key is optional; one aicad does not know is refused (bad-profile, naming the keys it takes). Lengths and angles",
    "  are strings with a unit (\"0.4mm\", \"45deg\"), densities \"1.24g/cm3\". Each value below is the default unless",
    "  the line says otherwise; with no project.toml every default holds and the process is none.",
    "",
    "[project]",
    _PROCESS_LINE,  # written out by `project_text`: every process, from the registry
    "    process = \"cnc\"",
    "  material = \"petg\"  an example (default: none named, the anonymous material of [material] density): the",
    "    material of a part that sets none, a built-in (aicad help materials) or one of [materials.<name>]; mass()",
    "    weighs by its density, holds and screw_fits(load=) read its strength",
    "  kits = []  the default: none; the project's own analysis kits (like [\"noise_kit\"]), modules found from",
    "    its folder, each registering an AnalysisKit on import (aicad help analyses), imported before [materials]",
    "",
    "[fdm]  the printer, read on fdm parts unless a line says otherwise ([printer] is its old name: not both)",
    "  nozzle = \"0.4mm\"  the extrusion width: a printed section's solid perimeters are walls x nozzle (holds,",
    "    screw_fits(load=)); a gear's top land is one nozzle at least (aicad help gears)",
    "  layer_height = \"0.2mm\"  over 0, at most the nozzle: potential-overhang and max_overhang() skip a face within",
    "    the first layer; a nut trap's bridge layer (hole.nut_trap); export's mesh tolerance (a quarter of it)",
    "  min_wall = \"0.8mm\"  thin-wall; min_wall() with no argument, on any process; a hole spec's under-seat check",
    "    (aicad help holes); the floor under fdm.split's seam inserts and nut traps; the gear kit's bore and rim walls",
    "  max_overhang = \"45deg\"  from vertical: potential-overhang; max_overhang() with no argument, on any process; a",
    "    printed hole across the layers turns teardrop past it (aicad help holes)",
    "  max_round_top = \"5mm\"  potential-overhang and max_overhang() leave alone a round top (a hole's roof) or",
    "    a round underside on the plate this wide or narrower",
    "  print_direction = [0, 0, 1]  the way the layers stack, in each part's own axes (a part's class sets its own:",
    "    print_direction = (0, 0, -1)): potential-overhang, load-across-layers, the hole teardrop rule, holds' across-",
    "    layer allowables, export --each's print pose (aicad help layout)",
    "  build_volume = [\"220mm\", \"220mm\", \"250mm\"]  exceeds-build-volume, axis by axis; mech.Rack's longest",
    "    piece; a part larger than the bed is cut with fdm.split (aicad help fdm)",
    "  walls = 3  the perimeters a slicer lays round each section: holds and screw_fits(load=) count them solid",
    "  infill = 0.4  the core's density, over 0 and at most 1: holds' sections, screw_fits(load=)'s boss",
    "  safety = { short = 2.5, sustained = 4 }  holds' and screw_fits(load=)'s safety factors (the default: E1's",
    "    design choices, as shown); safety = 3 sets both (aicad help structure)",
    "",
    "[sls]  no keys yet: the section may stand, empty; a key in it is refused",
    "[cnc]  no keys yet, as [sls]",
    "",
    "[cast]  sand casting, read on cast parts (the casting lints, aicad help lints; the fab pack's castings/); each",
    "  default typical, on its source in aicad.processes.cast.cast_rules: a foundry's own figures go here",
    "  min_wall = \"4mm\"  cast-thin-wall: a cast wall thinner warns (grey iron 3 to 6mm)",
    "  draft = \"1deg\"  cast-draft: a cast wall standing nearer the pull direction warns (2deg standard), 0 to 30deg",
    "  fillet = \"3mm\"  cast-inside-corner: a sharp inside corner, or a fillet under this, warns",
    "  allowance = \"3mm\"  what each face marked Part.machined() is cast proud by, in the fab pack's as-cast STEP",
    "  shrinkage = 0.01  the pattern maker's contraction allowance, 0 to 0.05: the fab pack's pattern STEP is the",
    "    casting scaled up by it",
    "  pull_direction = [0, 0, 1]  the way the pattern is drawn from the sand, in each part's own axes (a part's",
    "    class sets its own: pull_direction = (1, 0, 0))",
    "",
    "[mould]  moulding (rubber, or plastics injection moulded), read on mould parts (the moulding lints, aicad help lints);",
    "  each default typical, on its source in aicad.processes.mould.mould_rules: a moulder's own figures go here",
    "  min_wall = \"1mm\"  mould-thin-wall: a moulded wall thinner warns",
    "  draft = \"0.5deg\"  mould-draft: a face standing nearer its mould piece's way out warns (2deg in most",
    "    situations), 0 to 30deg",
    "  fillet = \"0.5mm\"  mould-inside-corner: a sharp inside corner, or a fillet under this, warns",
    "  pull_direction = [0, 0, 1]  the way a two-plate mould opens, in each part's own axes (a part's class sets its",
    "    own mould: mould = Mould.segmented(axis=\"+z\", split=290*mm, segments=9) or Mould.two_plate(pull=\"+x\",",
    "    parting=Parting.stepped(0*mm, steps=[Parting.step(points, at=8*mm)])): a parting surface reads each face by",
    "    its place against it; self.mould_slide(..., toward=) and self.mould_lifter(..., toward=, angle=) name the side actions)",
    "  shrinkage = 0.025  the cavity is the part scaled up by this (rubber's 2.5%; ABS 0.004 to 0.007): the fab",
    "    pack's mould/ pieces, a fraction from 0 to 0.05",
    "  sink = 0.6  mould-sink: a rib or boss thicker than this times the wall it stands on sinks the face opposite",
    "  shutoff = \"3deg\"  the draft of a stepped parting surface's risers in the fab pack's mould pieces",
    "",
    "[sheet]  sheet metal, read on sheet parts (Flange, Louvres, Corner, Hem, Jog, the forms, the flat pattern, the bend",
    "  order, nesting, the sheet lints, aicad help lints);",
    "  each default typical, on its source in aicad.processes.sheet.sheet_rules: a shop's own figures go here",
    "  radius = \"1mm\"  an example (default: the sheet's thickness): every Flange's inside bend radius unless it",
    "    gives radius=",
    "  k_factor = 0.4  an example (default: DIN 6935's, (0.65 + 0.5 lg(r/t)) / 2): the neutral layer's place in the",
    "    thickness, 0.2 to 0.5, which sets each bend's developed length in the flat",
    "  sheet_size = [\"1250mm\", \"2500mm\"]  the stock sheet: sheet-size, and sheet-blank's parts per sheet",
    "  brake_length = \"1250mm\"  the press brake's longest bend: sheet-size",
    "  tooling = [\"straight\", \"gooseneck\"]  the punches the shop's brake has (aicad.processes.sheet.sheet_rules.PUNCHES): the",
    "    bend order (sheet-bend-order, the bend table's order and punch columns) tries them in this order",
    "  brake_force = \"400kN\"  the brake's force: sheet-brake-force, against each bend's air-bending force",
    "  nest_gap = \"5mm\"  the fab pack's nesting: the gap between nested parts and from the sheet's edge",
    "",
    "[cut]  profile cutting from plate, read on cut parts (the cut lints, aicad help lints; the fab pack's cut.md and",
    "  cut/); each default typical, on its source in aicad.processes.cut.cut_rules: a shop's own figures go here",
    "  method = \"laser\"  or \"waterjet\" or \"plasma\": cut-small-hole's least hole (a laser about the thickness, a",
    "    waterjet 1mm, a plasma 1.5 times the thickness) and cut-thickness's thickest plate",
    "  kerf = \"0.2mm\"  an example (default: the method's, laser 0.2, waterjet 0.9, plasma 1.5mm): no hole is cut",
    "    narrower; cut.md names it (the shop offsets its path by half of it)",
    "  thickest = { steel = \"12mm\" }  an example (default: the method's, a laser's mild steel 20mm): the thickest",
    "    plate the shop cuts, by material name or family (steel, stainless, aluminium, brass): cut-thickness",
    "",
    "[sewn]  sewn textile, read on sewn panels (aicad.kits.sewn; the sewn lints, aicad help lints; the fab pack's",
    "  sewn.md and sewn/)",
    "  roll_width = \"1524mm\"  the fabric roll's width (60in, typical): sewn-width, and sewn.md's length of roll",
    "",
    "[timber]  sawn timber's cut list (the fab pack's timber.md, aicad.kits.framing)",
    "  longest = \"4.8m\"  an example (default: any length the timber card sells): the longest length the cut list",
    "    buys; a piece no shorter length holds is still bought, over it, and timber.md says so",
    "",
    "[board]  sheet goods' cut list (plywood, OSB, MDF, cladding: the fab pack's boards.md, aicad.kits.framing.sheet)",
    "  sheets = [[\"2440mm\", \"1220mm\"], [\"2400mm\", \"1200mm\"]]  an example (default: each product's own, the",
    "    timber card's, else these two): the sheet sizes the pieces are nested on and bought as (board-size)",
    "  kerf = \"3mm\"  the saw's kerf between pieces on a sheet",
    "",
    "[wood]  solid wood's year, read on wood parts (wood-stock's movement, wood.seasonal, wood.movement_ok, the fab",
    "  pack's wood.md); the sorption model and coefficients are in aicad.processes.wood.wood_rules",
    "  rh = [\"30%\", \"65%\"]  the year's driest and dampest indoor relative humidity: the wood's moisture content",
    "    swings between their equilibria",
    "  temperature = 21  degrees C the humidities are read at, -10 to 50",
    "  made = \"8%\"  the moisture content the wood is worked at: it shrinks from it to the driest, swells to the",
    "    dampest",
    "  stock = [{ quarter = \"5/4\", width = \"200mm\", length = \"3m\" }]  an example (default: 150, 200 and 250mm",
    "    wide by 2.4, 3.0 and 3.6m in every quarter): the boards the yard sells, each a quarter, width and length",
    "    and optionally species; wood.md's boards to buy are laid out on them",
    "",
    "[drawing]  the drawings (aicad drawing, the fab pack's drawings/; aicad help drawing)",
    "  projection = \"first\"  ISO 5456-2's first angle (top below front, right to its left), or \"third\" (top",
    "    above, right to the right); the title block's projection symbol follows it",
    "  sheet = \"A3\"  an example (default: none, each drawing's sheet chosen): A4, A3 or A2, every part drawing's",
    "    sheet unless --sheet names one",
    "  formats = [\"svg\", \"pdf\", \"dxf\"]  an example (default: svg, pdf and png; the fab pack adds dxf): any of",
    "    svg, pdf, png and dxf, what aicad drawing and the fab pack write unless --format names them",
    "",
    "[fits]  allowances, on every process, read where a size is made (aicad catalog M3 prints the holes with yours)",
    "  clearance = \"0.3mm\"  added to clearance(M3)'s ISO 273 hole and to fit(d, \"clearance\"); a belt clamp's slot",
    "    (hole.belt_clamp) and a dovetail seam's socket (fdm.split)",
    "  close = \"0.15mm\"  fit(d, \"close\")",
    "  press = \"-0.1mm\"  fit(d, \"press\"): negative, the bore smaller than what is pressed in",
    "  gear_backlash = \"0.1mm\"  each gear's tooth thinning at the pitch circle, summed per mesh (default 0.1mm,",
    "    0.05mm on cnc; aicad help gears)",
    "  hole = \"0.2mm\"  what every printed spec hole gains on fdm (hole.clearance, hole.insert; a bore takes its",
    "    fit's own, a pilot none); 0mm for a slicer that compensates holes itself (aicad help holes)",
    "  thread = \"0.2mm\"  a printed thread's clearance per side (Thread, hole.tapped; aicad help threads)",
    "  nut = \"0.3mm\"  the play hole.nut_trap's pocket adds to the nut's across-flats, on every process",
    "",
    "[materials.cf_petg]  a material of your own, named after the dot (cf_petg is an example); it replaces a built-in",
    "  of that name",
    "  density = \"1.3g/cm3\"  required (unless only the analysis kits' keys below are given, for a built-in): mass()",
    "    weighs a part of material = \"cf_petg\" by it",
    _KIT_MATERIAL_LINE,
    "",
    "[material]  the anonymous material, of a part with no material named anywhere",
    "  density = \"1.24g/cm3\"  its one key (PLA's): mass()",
    "",
    "[cache]  the project's build cache, <root>/.aicad/cache (M6c)",
    "  max_size = \"2GB\"  its size cap (B, KB, MB, GB, TB or KiB ... TiB; $AICAD_CACHE_MAX wins when set): a hit",
    "    marks an entry used, and a build that stores past the cap deletes the least recently used down to 80% of",
    "    it; the cap never changes a result. aicad cache reports both stores, --gc collects now, --clear empties",
    "    the project's (the solve store, shared by every project, takes $AICAD_CACHE_MAX or 2GB)",
    "",
    "[catalog]  the parts catalog's project source (aicad help catalog)",
    "  local = [\".\"]  the folders (or .py files) under the root whose part classes the catalog lists, read and never",
    "    run; the default, the whole project (hidden folders, tests and out/ left out); e.g. [\"parts\", \"lib\"]",
)


def project_text() -> str:
    lines = []
    for line in _PROJECT_LINES:
        lines += _process_lines() if line is _PROCESS_LINE else _kit_material_lines() \
            if line is _KIT_MATERIAL_LINE else [line]
    return "\n".join(lines)


_KIT_TOPICS = object()  # where the analysis kits' topics go (`aicad.analysis.kits.topics`, spec §2.8)

# Every `aicad help` topic, in the index's order: (name, "module:function" printing its page, a one-line summary).
_CORE_TOPICS = (
    ("features", "aicad.reference:features_text",
     "every feature and sketch: arguments, roles, aliases, sketch keys and default-pose frames"),
    ("frames", "aicad.reference:frames_text", "how u, v and n are chosen"),
    ("lints", "aicad.lints:lints_text", "every lint: what it measures and its fix"),
    ("gears", "aicad.kits.mech:gears_text", "the gear kit: layers, conventions, checks and fixes"),
    ("belts", "aicad.kits.mech:belts_text", "GT2 belt drives: mech.Belt, belt_ok, hole.belt_clamp, drives, sag, lifts"),
    ("screws", "aicad.parts.help:screws_text",
     "ball and lead screw drives: BallScrew, BallNut, EndSupport, mech.BallScrewPair, drives' speed, thrust, holding"),
    ("machines", "aicad.parts.help:machines_text",
     "a machine's travel, reach, stance and frame: turns(allow=), covers_ok, drag chains, feet_ok, extrusions"),
    ("cutting", "aicad.kits.cnc.help:cutting_text",
     "the CNC kit's head and cut: Spindle, EndMill, collets, cutting_force (a machine tool's tip: aicad help tip)"),
    ("cables", "aicad.parts.help:cables_text",
     "cable runs: Cable, junctions, clamps, cables_ok, the cut list and the WireViz harness"),
    ("clips", "aicad.parts.help:clips_text",
     "cable clips and their mounts: Clip, the families, the mount by process, bundles, spans and proposals"),
    ("electrics", "aicad.electrics.elec_help:electrics_text",
     "electrics: power= on ports, circuits, cables_ok's current, electrics_ok, limit switches and mech.trips_ok"),
    ("wiring", "aicad.electrics.wiring_help:wiring_text",
     "wiring to the pin: pins= on ports, cores landed by role or wiring=, wiring_ok, wiring.md, the diagram"),
    ("controller", "aicad.kits.cnc.controller:controller_text",
     "the controller's settings: controller_ok, steps/mm, rates, homing, soft limits, grbl and FluidNC files"),
    ("fab", "aicad.fab_help:fab_text", "the fab pack: BOM, shop files, hole tables, cut list, build order, gaps"),
    ("render", "aicad.render_help:render_text",
     "render's views, highlight, labels, sections, print pose and exploded views (--explode, --steps)"),
    ("drawing", "aicad.drawing.help:drawing_text",
     "drawings of the made parts: views, sections, details, the sheet, the title block and what they leave out"),
    ("holes", "aicad.hole:holes_text", "the hole vocabulary: specs, the process rule, checks and refusals"),
    ("layout", "aicad.layout_help:layout_text",
     "Stack, xyz, what measures and checks take, and a part's print direction"),
    ("threads", "aicad.thread:threads_text",
     "modelled threads: specs, [fits] thread, Thread, hole.tapped, threads_mate"),
    ("fluid", "aicad.kits.fluid.help:fluid_text",
     "sealed passages and pressure: O-ring glands, fluid.passages_ok and walls, springs, pipe threads"),
    ("composite", "aicad.kits.composite.help:composite_text",
     "filament-wound pressure vessels: domes, a liner and its plies, burst, autofrettage and liner fatigue"),
    ("addressing", "aicad.help_pages:addressing_text",
     "how faces, patterns, points, frames and sub-assemblies' exports are named, and when each is refused"),
    ("catalog", "aicad.library.help:catalog_text",
     "the parts catalog: aicad's rows, its and its kits' part classes and your project's own, searched and used alike"),
    ("api", "aicad.help_pages:api_text", "the exported names by area, and the signatures a name alone does not give"),
    ("materials", "aicad.help_pages:materials_text", "the materials, their densities and printed strengths"),
    ("traits", "aicad.traits:traits_text",
     "part traits: what a part is to the engineering checks (rail, carriage, foot, ...), for parts of your own"),
    ("fdm", "aicad.kits.fdm:fdm_text",
     "print direction, splitting a part larger than the bed (fdm.split) and its seams, the across-layer rule"),
    ("flex", "aicad.kits.flex:flex_text",
     "the flexure kit: one-piece compliant mechanisms, leaves that bend, poses, stress, fatigue and print checks"),
    ("structure", "aicad.structure:structure_text",
     "holds_ok(): loads, supports, the frame model, its bounds and validity, allowables, joints and seams"),
    ("stiffness", "aicad.structure.stiffness_help:stiffness_text",
     "stiffness_ok at any point: the loop, springs, joints, plates, sections, bands, the report, the first mode"),
    ("tip", "aicad.kits.cnc.help:tip_text",
     "the CNC kit's tip_ok at a tool tip: the cutter, the spindle's nose, a dial's calibration, the router worked"),
    ("analyses", "aicad.analysis.help:analyses_text",
     "the analysis layer: its facets, their writers and fallbacks, the checks that read them, and the kits"),
    _KIT_TOPICS,
    ("sim", "aicad.sim:sim_text",
     "simulation mode: probes (a part's probes()), aicad sim's sweeps of a pose, load or size, the CSV and chart"),
    ("project", "aicad.help_pages:project_text",
     "every project.toml key: its default and the lint or check that reads it"),
)


class _Topics(Sequence):
    """`TOPICS`: the core's topics with each registered analysis kit's spliced in after `analyses`, read when used
    (a kit registered later has its page)."""

    def _all(self) -> tuple:
        return tuple(t for entry in _CORE_TOPICS for t in (
            [(k.name, k.page, k.summary) for k in topics()] if entry is _KIT_TOPICS else [entry]))

    def __getitem__(self, i):
        return self._all()[i]

    def __len__(self) -> int:
        return len(self._all())


TOPICS = _Topics()


def core_topic_names() -> frozenset:
    """The core's own topics' names: what no analysis kit's topic may take."""
    return frozenset(entry[0] for entry in _CORE_TOPICS if entry is not _KIT_TOPICS)


def topic_names() -> tuple:
    """Every topic's name, in the index's order."""
    return tuple(name for name, _, _ in TOPICS)


def topic_text(name: str) -> str:
    """The page of `aicad help <name>`, one of `TOPICS`."""
    [where] = [where for topic, where, _ in TOPICS if topic == name]
    module, function = where.split(":")
    return getattr(import_module(module), function)()


def help_index_text() -> str:
    """`aicad help` alone: each topic and what its page has."""
    width = max(len(name) for name, _, _ in TOPICS)
    return "\n".join([
        "aicad help: the reference pages; aicad help <topic> prints one (the MCP server's aicad://reference/<topic>)",
        "", *(f"  {name:<{width}}  {summary}" for name, _, summary in TOPICS), "",
        "aicad help <name>: an exported name's signature, docstring and fields (aicad help mech.Swing, aicad help",
        "  BallBearingSpec, aicad help parts.NEMA17).",
        "aicad help --find WORD [WORD ...]: one search over every topic, name, guide, skill and example, best first",
        "  (the MCP tool find).",
        "Commands of their own: aicad skill (how to design, step by step, with checklists), aicad card (the spec",
        "  cards: VESA, NEMA, ...), aicad catalog QUERY (hardware sizes and holes: aicad catalog M3), aicad cache",
        "  (the build, facet and solve stores: size and cap; --gc collects, --clear empties; aicad help project).",
        "A large model: a part tree over 9 KB pages (alike pattern instances as one range, then depth-limited, its",
        "  last line naming the calls): aicad inspect FILE PATH, --depth N, --kinds part,feature,port,param reach any",
        "  node. aicad export --format step of an assembly is structured: a product per part class, an instance per",
        "  placement."])
