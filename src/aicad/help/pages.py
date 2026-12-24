"""`aicad help addressing`, `aicad help api` and `aicad help materials` (D1 spec §5): how faces, patterns, points,
frames and sub-assemblies' exports are named and when each is refused (every snippet built by
tests/addressing/test_help.py and tests/test_addressing_help.py, in tests/addressing/parts.py); the exported names by
area; the materials and their densities. `aicad help project`: every key project.toml takes, its default and what
reads it (tests/test_help_discovery.py holds it to the parser's own keys). `TOPICS` is every `aicad help` topic:
the CLI's choices and its index (`aicad help` alone) are made from it, and the MCP server serves each page
(aicad://reference/<topic>) and the index (aicad://reference). Pure Python."""
import textwrap
from collections.abc import Sequence
from dataclasses import replace
from importlib import import_module
from pathlib import Path

from aicad.analysis.kits import material_properties
from aicad.kit import every_kit
from aicad.help.kit_files import gathered, kits as kit_helps, of as kit_help_of, refuse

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

# A build state as `help addressing` shows it (R2 spec §7): tests/test_stiffness_help.py builds it on the bench of
# tests/reach/test_states.py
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
    "  no_interference, gap (at=self.x.travel.to(40 * mm)), screw_fits, threads_mate, reach (at= too), belt_ok, drives, sag,",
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
    "aicad.step_file": "features", "aicad.thread.feature": "features", "aicad.core.boolean": "assemblies and tools",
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
_SUBPACKAGES = ("aicad.parts", "aicad.hole", "aicad.thread", "aicad.cards", "aicad.sim")  # then every kit's


def api_text() -> str:
    """aicad's exported names by area (`from aicad import ...`), then each subpackage's own (`__all__`, those with
    any)."""
    import aicad

    groups: dict[str, list[str]] = {}
    for name in sorted(aicad.__all__, key=str.lower):
        module = aicad._LAZY.get(name, f"aicad.{name}")
        groups.setdefault(_AREAS.get(module, "subpackages (aicad.<name>)"), []).append(name)
    lines = ["aicad's names by area: from aicad import <name>; each subpackage by its own import",
             "aicad help <name> prints one's signature, docstring and fields (aicad help mech.Swing, aicad help "
             "BallBearingSpec, aicad help mech.NEMA17); aicad help --find WORD searches every page",
             "Your project's own modules: a part file imports another by its path from the project root (on the path, "
             "not parts/): from parts.pcb import Pcb", ""]
    notes = _area_notes()
    for area, names in groups.items():
        lines += [f"{area}: {', '.join(names)}", *notes.get(area, ())]
    lines.append("")
    for sub in (*_SUBPACKAGES, *(h.module for h in kit_helps())):
        names = sorted(getattr(import_module(sub), '__all__', ()), key=str.lower)
        if names:  # a kit that exports no names (a process kit: its processes only) has no line
            lines.append(f"{sub}: {', '.join(names)}")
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
                   "    records or heavy alone, not checks that fail a fast build (aicad help fab, aicad help levels)")}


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
    "  aicad.socket_wrench(size=None, drive=None, room=None) is a hex head's reach() tool: an ISO 2725-1 socket on a",
    "    ratchet (room= an extension bar's reach); aicad.parts.hand_socket(16) and socket_for(bolt) are its data.",
)


def materials_text() -> str:
    """The registered materials and their densities, in the registry's order (`aicad.materials`: the core's, then each
    kit's); a project's [materials.<name>] adds one or overrides it."""
    from aicad import materials as registry

    lines = ["aicad materials: a part's material = \"<name>\" (or [project] material); mass = volume x density", ""]
    def how(name: str) -> str:  # a pseudo-material's density says how it was fitted (`aicad.materials.pseudo`)
        src = registry.value(name, "density").source
        return "" if src is None else f"  ({src.title}: {src.where})"

    lines += [f"  {name}  {registry.density(name):g}g/cm³{how(name)}" for name in registry.names()]
    lines += ["", "  mdf, hdf and hardboard are typical, from makers' datasheets (Roseburg MDF, Kronospan thin HDF, "
              "EN 622-2 hardboard at 0.9 or more)",
              "  your own, in project.toml: [materials.<name>] density = \"1.2g/cm3\" (or extends = \"<name>\"; your "
              "values of a built-in of that name override its own); [material] density = ... for parts that name none",
              "  the woods and boards (pine, oak, plywood, mdf, hdf, hardboard) have no strength data: holds fails a "
              "path part of them, naming it; make it a Support instead (aicad help structure)"]
    lines += ["", *property_lines(), "", *strength_lines()]
    return "\n".join(lines)


def property_lines() -> list[str]:
    """The declared material properties (`aicad.materials.properties()`, the core's then each kit's) and the models
    the checks ask of a material, from the registry: what `[materials.<name>]` takes."""
    from aicad import materials as registry

    out = ["Properties (a material's values; [materials.<name>] <property> = ... gives your own, extends = \"<name>\" "
           "takes the rest):"]
    for p in registry.properties().values():
        owner = "" if p.owner == registry.CORE else f", the {p.owner} kit's"
        out += textwrap.wrap(f"{p.name} ({p.unit or 'no unit'}{owner})  {p.meaning}", PAGE_WIDTH,
                             initial_indent="  ", subsequent_indent="    ")
    out.append("Models (the properties a check asks of a material; a material lacking one is refused naming the "
               "project.toml lines):")
    out += textwrap.wrap(", ".join(f"{m.name} ({', '.join(m.properties)})" for m in registry.models().values()),
                         PAGE_WIDTH, initial_indent="  ", subsequent_indent="  ")
    return out


def strength_lines() -> list[str]:
    """E1: the printed materials' stiffness and strength, as `holds` reads them, each value with its source and
    specimen recipe; the metals' typical E and yield; how an allowable is composed."""
    from aicad.structure import data as d

    out = ["Strength (aicad help structure; holds reads these): printed specimens, 100% infill, as the makers test them",
           "  material  E  across-layer E  in-plane strength  across the layers  compressive  HDT (ABS, ASA: a hook "
           "test's softening, assumed)  week's clamp left"]
    for p in d.printed().values():
        comp = f"{p.s_c.value:g}MPa" if p.s_c is not None else f"none sourced ({p.s_xy.value:g}MPa stands in)"
        creep = f"{p.creep.value:g}" if p.creep is not None else f"none sourced ({d.CREEP_ASSUMED.value:g} assumed)"
        out.append(f"  {p.name}  {p.e.value:g}MPa  x{p.e_ratio.value:g}  {p.s_xy.value:g}MPa  {p.s_z.value:.3g}MPa "
                   f"(x{min(p.k_across.value, p.z_ratio.value):g})  {comp}  {p.hdt.value:g}°C  {creep}")
    out.append("  sources:")
    seen = []
    for p in d.printed().values():
        for src in (p.e.source, p.e_ratio.source, p.s_xy.source, p.z_ratio.source, p.k_across.source,
                    *((p.s_c.source,) if p.s_c is not None else ()), p.hdt.source):
            if src not in seen:
                seen.append(src)
    out += [f"    {src} ({src.kind}{': ' + src.note if src.note else ''})" for src in seen]
    out.append("  metals on a path (steel, stainless_316, aluminium_6061 and brass assumed: textbook values from "
               "Engineering ToolBox, not in the research; carbide typical, Goodfellow's WC-6%Co; EN AW-6063 and the "
               "extrusions the maker's, Hydro's data sheet; a datasheet replaces them): "
               + ", ".join(
        f"{m.name} E {m.e.value / 1000:g}GPa, yield {m.yield_.value:g}MPa" for m in d.metals().values()))
    out += ["  allowable = in-plane strength x k_orient (1 along the layers; 0.5 across, 0.3 ABS/ASA unenclosed; the "
            "datasheet's Z share when lower) x k_infill x k_temp / SF (2.5 short, 4 sustained: design choices; "
            "[fdm] safety overrides)",
            "  PETG, sustained: 11.8MPa along the layers, 5.88MPa across (aicad help structure)"]
    return out


_PROCESS_LINE = object()  # where `_PROJECT_LINES` takes the `[project] process` lines (`_process_lines`)
_KIT_MATERIAL_LINE = object()  # and the analysis kits' `[materials.<name>]` keys (`_kit_material_lines`)
_KIT_SECTIONS = object()  # and each kit's settings section (`_kit_section_lines`)


def _kit_material_lines() -> list:
    """Each material property that `[materials.<name>]` takes (`aicad.materials.Property` with a `parse`), the core's
    then each kit's: its example value, what it means, its unit and the page of the kit that owns it (a core
    property's: of each kit that gives the built-in materials their values)."""
    out = []
    for m in material_properties().values():
        # a kit's own property: its page; the core's: the page of each kit that gives the built-in materials theirs
        readers = [k for k in every_kit() if k.name == m.owner or (m.owner == "core" and any(
            m.name in v.values or any(p == m.name for _, p in v.process_values) for v in k.material_values))]
        pages = []
        for kit in readers:
            helped = kit_help_of(kit.module)
            pages.append(f"aicad help {helped.topics[0].name}" if helped and helped.topics else f"the {kit.name} kit")
        where = ", ".join(pages) or "aicad help materials"
        out += textwrap.wrap(f"{m.name} = {m.example}  {m.meaning}, in {m.unit} ({where}); a built-in's own figure "
                             f"stands unless it is given", 116, initial_indent="  ", subsequent_indent="    ")
    return out
PAGE_WIDTH = 116  # the project page's widest line


def _process_lines() -> list[str]:
    """The `[project] process` key's lines: every process kind in the registry's order (`aicad.process.processes()`),
    wrapped as the page wraps, under the key's indent."""
    import textwrap

    from aicad.process import processes

    kinds = list(processes())
    given = next((p for p in processes().values() if p.default_when_given), None)  # `Process.default_when_given`
    default = f"{given.kind} when the file has an [{given.settings}] section, else none" if given else "none"
    text = (f"process = \"fdm\"  the process of a part that sets none (its own, else an ancestor's, else this): "
            f"{', '.join(kinds[:-1])} or {kinds[-1]}. Default {default}. fdm "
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
    "  kits = []  the default: none; the project's own kits (like [\"noise_kit\"]), modules found from its folder,",
    "    each registering a Kit on import (aicad help analyses), imported before any section is read: their sections and",
    "    material keys read as the built-in kits' do",
    "",
    _KIT_SECTIONS,  # written out by `project_text`: each kit's settings section, from the registry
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
    "    (mech.belt_clamp) and a dovetail seam's socket (fdm.split)",
    "  close = \"0.15mm\"  fit(d, \"close\")",
    "  press = \"-0.1mm\"  fit(d, \"press\"): negative, the bore smaller than what is pressed in",
    "  gear_backlash = \"0.1mm\"  each gear's tooth thinning at the pitch circle, summed per mesh (default 0.1mm,",
    "    0.05mm on cnc; aicad help gears)",
    "  hole = \"0.2mm\"  what every printed spec hole gains on fdm (hole.clearance, hole.insert; a bore takes its",
    "    fit's own, a pilot none); 0mm for a slicer that compensates holes itself (aicad help holes)",
    "  thread = \"0.2mm\"  a printed thread's clearance per side (Thread, hole.tapped; aicad help threads)",
    "  nut = \"0.3mm\"  the play hole.nut_trap's pocket adds to the nut's across-flats, on every process",
    "",
    "[materials.cf_petg]  a material of your own, named after the dot (cf_petg is an example), or your values of a",
    "  built-in of that name (it keeps the rest of its own); either joins the registry for the project's builds",
    "  density = \"1.3g/cm3\"  required for a new material that extends none: mass() weighs a part of",
    "    material = \"cf_petg\" by it",
    "  extends = \"petg\"  the material it takes any value it lacks from (its density, a print's coupons, E and yield)",
    _KIT_MATERIAL_LINE,
    "  any other declared material property by its name (aicad help materials lists them), a number in its unit or",
    "    the number and its unit (modulus = 3500 or \"3500 MPa\"): mechanical_of, holds and the kits read it",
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
    "",
    "[tasks]  named builds, each [tasks.<name>] a build's flags under a name: description, target, level, only, skip,",
    "  on, fail_fast, timeout, overrides, depends and export; build, check, verify and fab are there with none, each",
    "  changed by a table of its name; aicad run TASK runs one (aicad help tasks). A task decides what runs, never a",
    "  result: it misses no cache entry",
    "  target = \"parts/main.py\"  the file every task builds that names none (a task's own target wins)",
    "  level = \"fast\"  fast, medium or heavy: a task's level where it sets none (the built-ins keep their own)",
    "  timeout = \"20min\"  seconds, or 90s, 20min, 2h; 0 for no limit (an example: by default the build's own)",
    "  fail_fast = false  stop at the first failing check",
    "  overrides = { x_pos = \"150mm\" }  params, as -o takes them (an example), under each task's own",
)


def _kit_section_lines() -> list[str]:
    """Each kit's settings section (`aicad.settings.sections()`, in the registry's order), as its `Settings` class
    declares it (`aicad.settings.help_lines`), a blank line after each."""
    from aicad.settings import help_lines, sections

    return [line for cls in sections().values() for line in (*help_lines(cls), "")]


def project_text() -> str:
    lines = []
    for line in _PROJECT_LINES:
        lines += _process_lines() if line is _PROCESS_LINE else _kit_material_lines() \
            if line is _KIT_MATERIAL_LINE else _kit_section_lines() if line is _KIT_SECTIONS else [line]
    return "\n".join(lines)


# The core's `aicad help` topics, in the index's order: (name, "module:function" printing its page, a one-line
# summary, the MCP resource's description). A kit's topics are not here: each kit ships them in its help file
# (`aicad.help.kit_files`), and the index lists them after the core's, grouped under their kit.
_CORE_TOPICS = (
    ("features", "aicad.reference:features_text",
     "every feature and sketch: arguments, roles, aliases, sketch keys and default-pose frames",
     ("every feature and sketch: arguments, roles, aliases, sketch keys and default-pose frames (the text of `aicad "
      "help features`)")),
    ("frames", "aicad.reference:frames_text",
     "how u, v and n are chosen",
     ("the frame conventions: directions, face frames (u, v, n), placement, datums including Datum.axial, and the "
      "default-pose frames (the text of aicad help frames)")),
    ("lints", "aicad.lints:lints_text",
     "every lint: what it measures and its fix",
     "every lint: its level, the processes it runs for, what it measures and its fix (the text of aicad help lints)"),
    ("machines", "aicad.parts.help:machines_text",
     "a machine's travel, reach, stance and frame: turns(allow=), covers_ok, drag chains, feet_ok, extrusions",
     ("a machine's travel, reach, stance and frame: turns(allow=), covers_ok, drag chains, feet_ok, extrusions (the "
      "text of aicad help machines)")),
    ("cables", "aicad.parts.help:cables_text",
     "cable runs: Cable, junctions, clamps, cables_ok, the cut list and the WireViz harness",
     ("cable runs: Cable, junctions, clamps, cables_ok's rules, the cut and its WireViz harness (the text of aicad "
      "help cables)")),
    ("clips", "aicad.parts.help:clips_text",
     "cable clips and their mounts: Clip, the families, the mount by process, bundles, spans and proposals",
     ("cable clips and their mounts: Clip, the families, the mount by process, bundles, the clip and span rules, "
      "proposals (the text of aicad help clips)")),
    ("electrics", "aicad.electrics.elec_help:electrics_text",
     "electrics: power= on ports, circuits, cables_ok's current, electrics_ok, limit switches and mech.trips_ok",
     ("electrics: power= on ports, circuits, cables_ok's current, electrics_ok, limit switches and mech.trips_ok "
      "(the text of aicad help electrics)")),
    ("wiring", "aicad.electrics.wiring_help:wiring_text",
     "wiring to the pin: pins= on ports, cores landed by role or wiring=, wiring_ok, wiring.md, the diagram",
     ("wiring to the pin: a port's pins, cores landed by role or wiring=, bridges and junctions, wiring_ok's rules, "
      "wiring.md, the wiring diagram and FluidNC's pins (the text of aicad help wiring)")),
    ("levels", "aicad.levels:levels_text",
     "check levels: edit, fast, medium and heavy, --level, runs_at=, --on, and what a build says above its level",
     ("check levels: edit for what an edit touched, fast, medium and heavy forms of a check, aicad build --level, runs_at= on a declaration, --on, "
      "and the line a build prints for what a heavier level would still check (the text of aicad help levels)")),
    ("tasks", "aicad.tasks:tasks_text",
     "build tasks: a project's named builds in project.toml's [tasks], aicad run TASK, the built-in verify and fab",
     ("build tasks: a project's named builds in project.toml's [tasks] (each a build's flags under a name), aicad run "
      "TASK and its steps, the built-in build, check, verify and fab, up to date, the flags-win rule (the text of "
      "aicad help tasks)")),
    ("jobs", "aicad.help.job_runs:jobs_text",
     "jobs: a run in a process of its own, aicad run TASK --async, aicad jobs show, wait and cancel",
     ("jobs: a run in a process of its own that outlasts the call (aicad run TASK --async), aicad jobs, show, wait, "
      "cancel and clear, the states, the record, the same run twice, the MCP jobs tool (the text of aicad help "
      "jobs)")),
    ("fab", "aicad.help.fab:fab_text",
     "the fab pack: BOM, shop files, hole tables, cut list, build order, gaps",
     ("the fab pack: BOM, a file per made part in its shop frame, hole tables, cut list, build order, buy, "
      "step_note, build_order, GAPS (the text of aicad help fab)")),
    ("render", "aicad.help.rendering:render_text",
     "render's views, highlight, labels, sections, print pose and exploded views (--explode, --steps)",
     ("render: views, highlight, labels, sections, the print pose and exploded views (what they read and move; the "
      "text of aicad help render)")),
    ("drawing", "aicad.drawing.help:drawing_text",
     "drawings of the made parts: views, sections, details, the sheet, the title block and what they leave out",
     ("drawings of the made parts: the views, sections, details, the sheet and scale, the title block, the files, "
      "and what a drawing reads and leaves out (the text of aicad help drawing)")),
    ("holes", "aicad.hole:holes_text",
     "the hole vocabulary: specs, the process rule, checks and refusals",
     ("the hole vocabulary (aicad.hole): the specs, the process rule, the checks and refusals (the text of aicad "
      "help holes)")),
    ("layout", "aicad.help.layouts:layout_text",
     "Stack, xyz, what measures and checks take, and a part's print direction",
     ("layout without hand arithmetic: Stack, xyz, what measures and checks take, a part's print direction (the text "
      "of aicad help layout)")),
    ("threads", "aicad.thread:threads_text",
     "modelled threads: specs, [fits] thread, Thread, hole.tapped, threads_mate",
     ("the modelled threads' reference: the text of aicad help threads (aicad.thread: specs, [fits] thread, Thread, "
      "hole.tapped, threads_mate)")),
    ("fasteners", "aicad.fastener.help:fasteners_text",
     "any standard screw, bolt, nut or washer: aicad.fastener's standards, designations, Screw, Nut and Washer",
     ("the fastener generator: every standard screw, bolt, nut and washer aicad makes from its table, the "
      "designations it reads and the parts (the text of aicad help fasteners)")),
    ("relations", "aicad.help.relation_kinds:relations_text",
     "what two parts are to each other: relate(), rests(), the kinds, found threads and bearings, their readers",
     ("relations between parts: relate(a, b, kind, fit=, along=), joint/attach kind=, rests(), the kinds (the core's "
      "and the kits'), the threads and bearings the build finds, and the readers: parts-overlap zones, "
      "thread-engagement, screw_fits, fits_ok, the build order, nested linkages (the text of aicad help relations)")),
    ("addressing", "aicad.help.pages:addressing_text",
     "how faces, patterns, points, frames and sub-assemblies' exports are named, and when each is refused",
     "how faces, patterns, points and frames are named and when each is refused (the text of aicad help addressing)"),
    ("catalog", "aicad.library.help:catalog_text",
     "the parts catalog: aicad's rows, its and its kits' part classes and your project's own, searched and used alike",
     ("the parts catalog: aicad's rows, the part classes aicad and its kits export and your project's own, searched "
      "and used alike (aicad help catalog)")),
    ("api", "aicad.help.pages:api_text",
     "the exported names by area, and the signatures a name alone does not give",
     "aicad's exported names by area (aicad help api)"),
    ("materials", "aicad.help.pages:materials_text",
     "the materials, their densities and printed strengths",
     "the built-in materials and their densities (aicad help materials)"),
    ("traits", "aicad.help.trait_kinds:traits_text",
     "part traits: what a part is to the engineering checks (rail, carriage, foot, ...), for parts of your own",
     ("part traits: what a part is to the engineering checks (rail, carriage, foot, ...), for parts of your own "
      "(aicad help traits)")),
    ("structure", "aicad.structure:structure_text",
     "holds_ok(): loads, supports, the frame model, its bounds and validity, allowables, joints and seams",
     ("frame strength: holds_ok(), loads and supports, the frame model's bounds and validity, printed allowables, "
      "joints and seams (the text of aicad help structure)")),
    ("stiffness", "aicad.structure.stiffness_help:stiffness_text",
     "stiffness_ok at any point: the loop, springs, joints, plates, sections, bands, the report, the first mode",
     ("a point's stiffness: structure.stiffness_ok: the loop, springs, the joint table, bands, break-evens, play and "
      "the accuracy evidence (the text of aicad help stiffness)")),
    ("grow", "aicad.help.grown_bodies:grow_text",
     "grown bodies: Grow's brief, the layout, forms, flat or flanged, each process's rules, grown_ok's reads",
     ("grown bodies: a part's body grown from its brief (space, keep, avoid, loads, supports), forms, flanged "
      "sections, the process's rules and grown_ok's reads (the text of aicad help grow)")),
    ("analyses", "aicad.analysis.help:analyses_text",
     "the analysis layer: its facets, their writers and fallbacks, the checks that read them, and the kits",
     ("the analysis layer: facets (temperature, modulus), their writers and fallbacks, and the checks that read them "
      "(the text of aicad help analyses)")),
    ("sims", "aicad.help.systems:sims_text",
     "a whole system: things with no shape, connections, sims (what happens) and limits (what must hold)",
     ("a design as a whole system: Thing, FlowPort and connect, Sim, Phase and given, limit (the text of aicad help "
      "sims)")),
    ("sim", "aicad.sim:sim_text",
     "simulation mode: probes (a part's probes()), aicad sim's sweeps of a pose, load or size, the CSV and chart",
     ("simulation mode: a part's probes(), aicad sim's sweeps of a pose, load or size, the CSV and chart (the text "
      "of aicad help sim)")),
    ("trials", "aicad.trials:trials_text",
     "a finished design tried: aicad mutate (would the checks notice a mistake) and aicad fuzz (where it stops working)",
     ("trying a finished design: aicad mutate breaks it one small way at a time and lists what no check noticed; aicad "
      "fuzz builds it at other parameter values (the text of aicad help trials)")),
    ("kits", "aicad.help.pages:kits_text",
     "writing a kit: Kit(...) and its sections, project kits, the lint signature and helpers (docs/guide/kits.md)",
     ("writing a kit: the Kit(...) declaration and what each section adds, project, built-in and installed kits, the "
      "lint signature and the lint helpers (the text of aicad help kits; docs/guide/kits.md walks one through)")),
    ("kitguide", "aicad.help.pages:kit_guide_text", "writing a kit, the whole guide, a fired-clay kit worked through",
     "the guide to writing a kit, a worked kit in it (docs/guide/kits.md)"),
    ("project", "aicad.help.pages:project_text",
     "every project.toml key: its default and the lint or check that reads it",
     ("every key project.toml takes: its default and the lint or check that reads it (the text of aicad help "
      "project)")),
)


def kits_text() -> str:
    """`aicad help kits`: the kit contract in short (docs/guide/kits.md is the whole of it, with a worked kit)."""
    return """writing a kit: aicad help kitguide (docs/guide/kits.md: a fired-clay kit worked through)

A kit is a package that ends with one declaration, registered on import:

  from aicad.kit import Kit, register
  KIT = register(Kit(name="clay", module=__name__, summary="...", requires=(), processes=..., settings=...))

  name, module, summary   the kit's name (aicad help shows it), always __name__, one line on what it adds
  requires=("mech",)      the kits it imports, loaded first; one missing or a cycle is refused by name
  parts="my_kit.parts"    the module the parts catalog reads its part classes from (default: module)

Its sections (each handler module's docstring is the contract; a name has one owner, a clash is refused):
  processes=(Process(...),)   aicad.process.Process: kind, settings section, lints, lints_module, lint_infos,
                              scopable, pack, plain fields (printed, plate, part_file, colour, ...) and hooks
                              named by "module:function" (aicad.kit.process_section)
  packs, warnings, stops      its own fab-pack folders; codes allow() takes; codes that stop a build
  settings=(MySettings,)      project.toml sections: aicad.settings.Settings, fields setting(default, shown,
                              help, unit=, check=, read=); read as profile.settings("section")
  properties, models, materials, material_values   aicad.materials: Property, Model, Material, Values
  traits=(Trait(...),)        part traits and the capabilities the core reads them by (aicad help traits)
  rows, rank, kinds           catalogue rows ("module:ITEMS"), their rank, new row kinds
  relation_kinds=(RelationKind(...),)   relation kinds relate() takes beyond the core's (aicad help relations)
  facets, solvers, ...        analyses (aicad help analyses)
Keep the declaration light (no OCP, no aicad.kernel); name the heavy modules by string.

Where a kit is found:
  a project's own   [project] kits = ["clay_kit"]: a module or package in the project folder, imported when
                    the profile loads (the folder is on sys.path only then and while a build loads the parts:
                    make a kit of several files a package and name its modules in full, "clay_kit.lints").
                    aicad help inside the project (or --root DIR) shows it; the build cache keys its files.
  built in          src/aicad/builtin_kits/<name>.kit, its manifest
  installed         a package's aicad.kits entry point: <name> = "<module>", its manifest beside the module
A design loads the installed kits it names, by an import or a name they own (a process, section, material, trait, code).
  python -m aicad.kit manifest clay_kit   writes the manifest, the names it owns, from the declaration; ship it
  python -m aicad.kit check clay_kit      what it imports that a release may change (aicad/kit/public.txt: what stays)

A process's lints module: CODES (its codes) and lint(code), each lint called on each part of the process as
  lint(shape, part, names, sources, profile) -> [Diagnostic]
  shape     the part's body (OCP TopoDS_Shape), in its own axes, mm
  part      the part (part.path names the finding)
  names     names(face): the face's name ("base.hollow.end")
  sources   sources(*faces): the file:LINE of the feature that made them; sources.flags(*faces): what
            allow(code, on=...) matches; sources.node: the built part
  profile   the project's profile: profile.settings("sla")
Helpers (aicad.kernel.lint_common): diag(level, code, part, message, source=None, **fields),
  face_diag(level, code, part, message, sources, faces, **fields) (source and flags from the faces),
  flags_of(sources, *faces), tight_bounds(shape) -> (xmin, ymin, zmin, xmax, ymax, zmax), mm_text(x);
  aicad.kernel.print_lints.thin_walls(shape, limit) -> (t, face_a, face_b, midpoint), ... (flat and curved walls);
  aicad.kernel.common.findings_lint(findings, code).

A kit's help: help.toml in its package (format, prefix, imports, [[topic]] name, page, summary: aicad.help.kit_files)."""


def kit_guide_text() -> str:
    """`aicad help kitguide`: docs/guide/kits.md, which the wheel carries beside this module."""
    here = Path(__file__).with_name("kit-guide.md")
    return (here if here.is_file() else Path(__file__).parents[3] / "docs" / "guide" / "kits.md").read_text(encoding="utf-8")


class _Topics(Sequence):
    """`TOPICS`: the core's topics, then every kit's (`aicad.help.kit_files.topics`, kit by kit), read when used (a kit
    registered later has its page)."""

    def _all(self) -> tuple:
        return (*((name, page, summary) for name, page, summary, _ in _CORE_TOPICS),
                *((k.name, k.page, k.summary) for h in _kit_topics()[0] for k in h.topics))

    def __getitem__(self, i):
        return self._all()[i]

    def __len__(self) -> int:
        return len(self._all())


def _kit_topics() -> tuple:
    """`(helps, refused)`: `aicad.help.kit_files.gathered`'s, each kit's help without the topics that take a core
    topic's name: a built-in kit's raises `KitHelpError`, a project's kit's is named in `refused`."""
    core = core_topic_names()
    helps, refused = gathered()
    kept = []
    for h in helps:
        for t in h.topics:
            if t.name in core:
                refuse(refused, t.kit, f"{t.kit}'s help file: topic {t.name!r} is the core's (aicad help {t.name})")
        kept.append(replace(h, topics=tuple(t for t in h.topics if t.name not in core)))
    return tuple(kept), refused


TOPICS = _Topics()


def core_topic_names() -> frozenset:
    """The core's own topics' names: what no kit's topic may take."""
    return frozenset(entry[0] for entry in _CORE_TOPICS)


def topic_resources() -> tuple:
    """`(name, description)` of every topic's MCP resource (aicad://reference/<name>), in `TOPICS`' order: the core's
    as `_CORE_TOPICS` gives them, each kit's from its help file (`resource`, else its summary)."""
    return (*((name, resource) for name, _, _, resource in _CORE_TOPICS),
            *((t.name, t.resource) for h in _kit_topics()[0] for t in h.topics))


def topic_names() -> tuple:
    """Every topic's name, in the index's order."""
    return tuple(name for name, _, _ in TOPICS)


def topic_text(name: str) -> str:
    """The page of `aicad help <name>`, one of `TOPICS`."""
    [where] = [where for topic, where, _ in TOPICS if topic == name]
    module, function = where.split(":")
    return getattr(import_module(module), function)()


def _kit_names() -> dict:
    """kit module -> the kit's name (`Kit.name`), for the index's kit lines: a kit is named as it registers, not by
    its module ("clay kit", not "clay_kit kit")."""
    return {k.module: k.name for k in every_kit()}


def load_project_kits(root=None) -> int | None:
    """Load the project's profile, so its own kits (`[project] kits`) are registered and `aicad help`, its topics,
    pages, `--find` and the MCP resources show their sections, lints, processes, materials and help topics. The
    project is `root`'s, else the nearest one holding the working directory (`aicad.profile.find_root`); none, nothing
    is loaded. A `root` that is no directory is bad usage (2, said on stderr); a `project.toml` that does not load is
    a note on stderr, never an error: help still shows the rest (None)."""
    import sys
    from pathlib import Path

    from aicad.errors import AicadError
    from aicad.profile import PROJECT_FILE, find_root, load_profile

    if root is not None and not Path(root).is_dir():
        print(f"aicad help: --root {root} is not a directory", file=sys.stderr)
        return 2
    path = (Path(root).resolve() if root is not None else find_root(Path.cwd())) / PROJECT_FILE
    if not path.is_file():
        return None
    try:
        load_profile(path)
    except AicadError as err:
        print(f"aicad help: note: {path} does not load, so its own kits are left out: {err}", file=sys.stderr)
    return None


def help_index_text() -> str:
    """`aicad help` alone: the core's topics, then each kit's under the kit (its name and import), and what each
    topic's page has."""
    helps, refused = _kit_topics()
    kits = [(h, h.topics) for h in helps if h.topics]
    names = _kit_names()
    width = max([len(name) for name, *_ in _CORE_TOPICS] + [len(t.name) + 2 for _, topics in kits for t in topics])
    lines = [f"  {name:<{width}}  {summary}" for name, _, summary, _ in _CORE_TOPICS]
    if kits:
        lines += ["", "The kits' topics, by kit (each kit's names: aicad help <kit>.<Name>):"]
        for h, topics in kits:
            lines += [f"  {names.get(h.module, h.prefix)} kit ({h.imports})",
                      *(f"    {t.name:<{width - 2}}  {t.summary}" for t in topics)]
    return "\n".join([
        "aicad help: the reference pages; aicad help <topic> prints one (the MCP server's aicad://reference/<topic>)",
        "", *lines, "",
        *(f"A kit's help left out: {why}" for why in refused.values()),
        "aicad help <name>: an exported name's signature, docstring and fields (aicad help mech.Swing, aicad help",
        "  BallBearingSpec, aicad help mech.NEMA17).",
        "aicad help --find WORD [WORD ...]: one search over every topic, name, guide, skill and example, best first",
        "  (the MCP tool find).",
        "Commands of their own: aicad skill (how to design, step by step, with checklists), aicad card (the spec",
        "  cards: VESA, NEMA, ...), aicad catalog QUERY (hardware sizes and holes: aicad catalog M3), aicad cache",
        "  (the build, facet and solve stores: size and cap; --gc collects, --clear empties; aicad help project).",
        "A large model: a part tree over 9 KB pages (alike pattern instances as one range, then depth-limited, its",
        "  last line naming the calls): aicad inspect FILE PATH, --depth N, --kinds part,feature,port,param reach any",
        "  node. aicad export --format step of an assembly is structured: a product per part class, an instance per",
        "  placement."])
