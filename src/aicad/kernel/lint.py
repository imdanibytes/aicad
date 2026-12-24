"""Geometric lints (spec §4.2): heuristic manufacturability checks over
every body in an evaluated part tree, returned as `Diagnostic`s.

v1 lints: `thin-wall`, `potential-overhang`, `exceeds-build-volume` (all
warnings, FDM only) and `unused-port` (info, every process). M2d adds the
port and assembly lints (`port-obstructed`, `load-on-brace`,
`load-across-layers`, `opening-too-small`); `aicad.lints.lints()` lists them
all with what each measures and its fix, and `implemented()` here is held
equal to it. Each diagnostic carries `flags` (what it flagged, for
`allow(..., on=)`): a body lint's face tags, a port lint's port. Each part's
body gets the body lints of its own effective process
(`aicad.process.process_of`): `processes()[kind].lints` names them and
`body_lints()` runs them, so a part whose process is `"none"`, `"sls"` or
`"cnc"` gets none yet, while an FDM sibling of the same shape gets all
three. A part made in steps (`aicad.steps`: a casting's machined faces) gets
its first process's on the whole body and each later step's own on the faces
that step takes to size (`step_findings`). A body lint's `path` is the part that
owns the body. Its `source` is the line that created the feature behind the
flagged face(s), e.g. `self.lip = Box(...)`: of every tag on those faces, the
feature latest in the part's timeline (so a shell's thin walls point at the
shell). Without a tagged face (`exceeds-build-volume`) it is the part's
class. An `unused-port` diagnostic points at the port itself (`part.port`
and the line of its `self.port(...)` call).

There is no `fragile-reference` lint yet: it flags query selectors used
where a tagged reference exists, and query selectors don't exist yet.

Printed as modelled: every part is printed in the pose its own `build()`
modelled it in, never in the pose a mate puts it in. So the body lints run
on each part's `local_body`, before any mate moved it: a lid mated upside
down onto its case is checked for overhangs the way it was modelled (and
printed), and `exceeds-build-volume` measures that same body. Only
`location`s are mapped into world coordinates, for highlighting in the
assembly.

The lints themselves live beside this module: the printing lints in `aicad.kernel.print_lints`, the port and
assembly lints in `aicad.kernel.port_lints`, what they share in `aicad.kernel.lint_common`.

All lengths are in mm, all reported points in world coordinates."""
import importlib

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
from OCP.BRepClass3d import BRepClass3d
from OCP.TopLoc import TopLoc_Location

from aicad.core.datums import Datum
from aicad.core.graph import Ref
from aicad.core.part import Part, Port, kit_class
from aicad.core.units import Quantity
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.errors import AicadError
from aicad.hole.kernel import hole_edge as _hole_edge
from aicad.kernel import overlaps as _overlaps
from aicad.kernel import rests as _rests
from aicad.kernel import thread_engagement as _engagement
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import centroid, shells_of, solids_of, volume_props
from aicad.process import processes
from aicad.profile import Profile
from aicad.timing import span
from aicad.traits import has
from aicad.kernel.lint_common import (Vec, _evaluation_notes, _face_names, _face_sources,
                                     _nut_flange_loads, _placed, tight_bounds, _walk)
from aicad.kernel.port_lints import _listed, _openings, _port_lints, _unstated_loads, _unsupported_loads
from aicad.kernel.print_lints import _build_volume, _overhang, _thin_wall
from aicad.kernel.made import Made


def lint(built: Built, profile: Profile, kept=None) -> list[Diagnostic]:
    """Run every v1 lint over `built` and its children, in tree order: each
    body gets its own process's body lints (`body_lints`), and the whole
    tree the process-independent ones (`unused-port`). Each body is linted
    as modelled (`local_body`); locations are world points. A part with an
    unknown process raises `unknown-process`. `kept` (`aicad.kernel.kept_findings.KeptFindings`): each part's body
    findings are replayed from it where nothing they read has changed."""
    diags: list[Diagnostic] = []
    lints = body_lints()
    for node in _walk(built):
        diags += [_placed(d, node) for d in body_findings(node, profile, lints, kept)]
    for name, tree_lint, *args in (("port", _port_lints, profile), ("unsupported-loads", _unsupported_loads),
                                   ("unstated-loads", _unstated_loads), ("openings", _openings, profile),
                                   ("internal-voids", _internal_voids), ("unused-ports", _unused_ports),
                                   ("evaluation-notes", _evaluation_notes), ("load-path", _nut_flange_loads),
                                   *((code, run, profile) for code, (run, _) in tree_lints().items()),
                                   ("parts-overlap", _overlaps.lint), ("thread-engagement", _engagement.lint),
                                   ("rests-on-edge", _rests.lint)):
        with span(f"lint.{name}"):
            diags += tree_lint(built, *args)
    return diags


def body_findings(node: Built, profile: Profile, lints: dict, kept=None) -> list[Diagnostic]:
    """The body lints (`lints`, `body_lints()`) of `node`'s own body as modelled, for its process and each later step's, located in the
    part's own frame: the same for every copy of a part but for the paths they name."""
    if node.local_body is None or node.part.kind == "tool":  # a Tool only cuts: no lints
        return []
    return _made(node, profile, lints) if kept is None else kept.of(node, profile, lambda: _made(node, profile, lints))


def _made(node: Built, profile: Profile, lints: dict) -> list[Diagnostic]:
    made = Made(node, profile)
    first, *later = made.steps
    codes = processes()[first.process].lints
    if not codes and not later:
        return []
    shape, part = node.local_body.shape, node.part
    names, sources = _face_names(node), _face_sources(node)
    found = []
    for code in codes:
        with span(f"lint.{code}"):
            found += lints[code](shape, part, names, sources, profile)
    modules = _lints_modules() if later else {}
    for step in later:  # the faces it takes to size, read by its own process's rules
        with span(f"lint.step.{step.process}"):
            found += modules[step.process].step_findings(node, profile, made, step)
    return found


def body_lints() -> dict:
    """The body lints, by code: `(shape, part, names, sources, profile) -> diagnostics`. The registry
    (`aicad.process.processes()`) says which process runs which: the FDM lints and hole-edge are here, each process's
    own come from its `lints_module` (`CODES`, and `lint(code)`, the part's findings of that code, made once per
    part), read as the registry stands (a kit registered later is in it)."""
    return {
        "thin-wall": _thin_wall,
        "potential-overhang": _overhang,
        "exceeds-build-volume": lambda shape, part, _names, _sources, profile: _build_volume(shape, part, profile),
        **{code: module.lint(code) for module in dict.fromkeys(_lints_modules().values()) for code in module.CODES},
        # every process: a hole's wall to its body's edge (`kernel.hole_edge`)
        "hole-edge": _hole_edge.lint,
    }


def _lints_modules() -> dict:
    """kind -> its process's lints module (`Process.lints_module`, imported), for each process that has one."""
    return {kind: importlib.import_module(p.lints_module) for kind, p in processes().items()
            if p.lints_module is not None}


def tree_lints() -> dict:
    """The processes' lints over the whole tree, by code: `(run, kinds)`, `run(built, profile)` from a lints module's
    `TREE_LINTS` (the cnc kit's `rail-datum`), `kinds` the processes whose lints module it is."""
    out: dict = {}
    for kind, module in _lints_modules().items():
        for code, run in vars(module).get("TREE_LINTS", {}).items():
            out.setdefault(code, (run, []))[1].append(kind)
    return {code: (run, tuple(kinds)) for code, (run, kinds) in out.items()}


def implemented() -> dict[str, tuple[str, ...] | None]:
    """Each lint's processes (None: every process), held equal to `aicad.lints.lints()` by a meta-test: the body lints
    as the registry gives them, the rest as each implementation runs them."""
    every = processes()
    return {
        **{code: tuple(kind for kind, p in every.items() if code in p.lints) for code in body_lints()},
        "unused-port": None, "port-obstructed": None, "load-on-brace": None,
        "load-across-layers": tuple(kind for kind, p in every.items() if p.extruded),
        "opening-too-small": None, "load-unsupported": None, "load-unstated": None, "internal-void": None,
        "load-path": None, **{code: kinds for code, (_, kinds) in tree_lints().items()}, "parts-overlap": None,
        "thread-engagement": None, "rests-on-edge": None,
    }


# --- unused-port -------------------------------------------------------------------------


def _internal_voids(built: Built) -> list[Diagnostic]:
    """`internal-void` (friction 44): for each part an
    assembly cuts, when its body after the cuts has more shells than its own
    body before them, the cuts left a closed void inside it that no face
    reaches (a screw `Tool` modelled wholly inside a solid slab removes
    material nobody can see, and the part still builds as one solid). Each
    new inner shell is laid on the cut whose removed region holds it (by
    box; else the last cut on the part); one diagnostic per cut, at the
    cut's path and line, flagging the cut (`allow(..., on=self.cut)`),
    measured the voids' volume, located at the first void's centre."""
    diags = []
    for node in _walk(built):
        cuts = getattr(node.part, "cuts", None)
        if not cuts:
            continue
        for name, child in node.children.items():
            mine = [c for c in cuts if c.target.name == name]
            if not mine or child.part.kind == "tool" or child.local_body is None or child.own is None:
                continue
            before, after = child.own.shape, child.local_body.shape
            if len(shells_of(after)) <= len(shells_of(before)):
                continue
            voids = []
            for solid in solids_of(after):
                outer_shell = BRepClass3d.OuterShell_s(solid)
                voids += [sh for sh in shells_of(solid) if not sh.IsSame(outer_shell)]
            old = [tight_bounds(sh) for sh in shells_of(before)]
            found: dict[int, list] = {}
            for shell in voids:
                box = tight_bounds(shell)
                if any(all(abs(a - b) < 1e-6 for a, b in zip(box, o)) for o in old):
                    continue  # a void the part's own build() made
                owner = mine[-1]
                for cut in mine:
                    region = child.tools.get((cut, None))
                    if region and _box_holds(region[0], box):
                        owner = cut
                        break
                found.setdefault(id(owner), [owner]).append(shell)
            for owner, *shells in found.values():
                props = [volume_props(BRepBuilderAPI_MakeSolid(sh).Solid()) for sh in shells]
                volume = sum(abs(p.Mass()) for p in props)
                c = props[0].CentreOfMass()
                inside = _void_tools(node, child, owner, shells)
                one = len(inside) == 1
                message = (f"{owner.path} leaves a closed void of {round(volume, 3) + 0.0:g}mm³ inside "
                           f"{child.part.path}: {_listed(inside)} {'lies' if one else 'lie'} wholly inside it, so "
                           f"nothing reaches the space {'it' if one else 'they'} removed and the part still builds "
                           f"as one solid (a screw or pin modelled inside a solid part); make the tool reach a face "
                           f"(a hole from the outside), or allow it when the void is meant (a sealed cavity)")
                diags.append(Diagnostic(WARNING, "internal-void", owner.path, message,
                                        source=getattr(owner, "_source", None), measured=Quantity(volume, "volume"),
                                        location=child.to_world((c.X(), c.Y(), c.Z())),
                                        flags=frozenset({owner})))
    return diags


def _void_tools(node: Built, target: Built, cut, shells: list) -> list[str]:
    """The paths of `cut`'s tools whose placed body's box holds one of the
    void `shells` (in `target`'s own frame), in the cut's order: the tool
    that made the void, not every tool of a multi-tool cut (round 2 of the
    final review). All of them when none can be read (a meeting's region)."""
    loc = None if target.placement is None else TopLoc_Location(target.placement)
    boxes = [tight_bounds(sh, loc) for sh in shells]
    held = []
    for tool in cut.tools:
        tool_node = node.children.get(getattr(tool, "name", None)) if isinstance(tool, Part) else None
        if tool_node is None or tool_node.body is None:
            continue
        tool_box = tight_bounds(tool_node.body.shape)
        if any(_box_holds(tool_box, box) for box in boxes):
            held.append(tool.path)
    return held or [t.path for t in cut.tools]


def _box_holds(outer, inner, eps: float = 1e-3) -> bool:
    """Whether box `inner` lies within box `outer` (both `(xmin, ymin, zmin,
    xmax, ymax, zmax)`), give or take `eps`."""
    return all(outer[i] - eps <= inner[i] for i in range(3)) and all(inner[i] <= outer[i] + eps for i in range(3, 6))


def _parts(part: Part):
    yield part
    for child in part.children.values():
        yield from _parts(child)


def _belt_ports(part) -> tuple:
    """The ports a `mech.Belt` child reads (its `ends`, each wrap's `belt` port or a bearing stack's `centre`s, its
    tensioner's own: a swing's `about`), or a `Cable` (W1: its ends and clips, `Cable.stops`), else ()."""

    if has(part, "cable"):
        return part.stops
    if not has(part, "belt"):
        return ()
    wraps = tuple(getattr(p, "belt" if w.spec.kind != "bearing" else "centre", None) for w in part.wraps
                  for p in w.parts)
    tensioner = _read_by(part.tensioner)
    return tuple(p for p in (*(part.ends or ()), *wraps, *tensioner) if isinstance(p, Port))


def _read_by(value) -> tuple:
    """The ports `value` reads by its kit's own word (`ports_read()`: a swing's or a spin's `about`, a spring member's
    ends), or () for anything without one (a part, a port, plain data)."""
    if value is None or isinstance(value, (Part, Port, type)):
        return ()
    try:
        read = value.ports_read
    except AttributeError:
        return ()
    return tuple(read()) if callable(read) else ()


def _motion_ports(part) -> tuple:
    """The ports `part`'s motions and members read (W2): its own `ports_read()` when it is a member (a
    `mech.SpringBetween` between its ends), and each motion it holds (an attribute, or one in a list or tuple: a
    swing's or a spin's `about`)."""
    try:  # a kit's member says what it reads (`ports_read`); a plain part reads none
        out = list(part.ports_read())
    except AttributeError:
        out = []
    for value in vars(part).values():
        for item in (value if isinstance(value, (list, tuple)) else (value,)):
            out += _read_by(item)
    return tuple(p for p in out if isinstance(p, Port))


def read_by_checks(diagnostics: list, ported: list) -> list:
    """`diagnostics` less each `unused-port` on a port the run's checks read (`Declaration.ports_read`, the run's
    `ported`: an event's point and the plane it reaches), as a port a motion reads is (`_unused_ports`)."""
    if not ported:
        return diagnostics
    read = {id(p) for p in ported}
    return [d for d in diagnostics if not (d.code == "unused-port" and any(id(f) in read for f in d.flags))]


def _unused_ports(built: Built) -> list[Diagnostic]:
    """A port of a non-root part is used if some joint (or mate) anywhere in
    the tree names it, a child is placed on it (`.on()`), an assembly datum is built
    on it, a `follows()` anywhere in the tree binds it to a spec card's role
    (M2e card gaps A2: the card's rules read it), or if a port forwards it
    and that forwarding port is used or belongs to the root (the root's ports are the model's external
    interface). A port that states a load (`load=`) is an interface to the
    world by intent (a wall face the wall holds up), so it is not reported
   , and neither is a hole-pattern port given its `hardware=`
    (its screws bought in, listed for the bill of materials),
    nor a port of a kit's ready-made part (a Part class of the aicad
    package, or a subclass that only sets its params: `core.part.kit_class`,
    judged by the class that defines `build()`; `mech.SpurGear`'s `bottom`, `top` and
    `axis` are the kit's interface, offered whether or not this design
    joins by them; G1 Task 7, fix rounds 1 and 2), nor a port a `mech.Belt`
    reads (its clamps' `ends`, its wraps' ports; G2b) or a `Cable` runs through (its ends and clips; W1), nor one a
    motion or a member reads (`ports_read()`: a swing's or a spin's `about`, a spring's ends; W2), nor (after the
    checks are declared, `read_by_checks`) one a check reads (an event's point and plane).
    A port that is only forwarded is left to the forwarding port's own
    report, so one unused chain yields one diagnostic. A part placed with
    `.on()` hears that `joint()` would place it by the port."""
    root = built.part
    parts = list(_parts(root))
    mated = {id(p) for part in parts for j in part.joints for p in (j.anchor, j.moving)}
    # a port a child is placed on (`.on(self.left.shelf)`), or an assembly's datum is built on
    mated |= {id(c._placement.ref) for part in parts for c in part.children.values()
              if c._placement is not None and isinstance(c._placement.ref, Port)}
    mated |= {id(b) for part in parts for f in part.features if isinstance(f, Datum) for b in f._bases()
              if isinstance(b, Port)}
    # a port a spec card's role is bound to (`self.follows(spec, holes=self.side.screws)`): its rules read it
    mated |= {id(v) for part in parts for record in part.follows_records for v in record.roles.values()
              if isinstance(v, Port)}
    # a port a mech.Belt reads (G2b Task 6 fix round 1): its clamps' ends and its wraps' belt or centre ports; a
    # Cable's ends and clips (W1)
    mated |= {id(p) for part in parts for p in _belt_ports(part)}
    # a port a motion or a member reads (W2): a swing's or a spin's axis, a spring's ends (`ports_read`); an event's
    # are the checks', counted once they are declared (`read_by_checks`)
    mated |= {id(p) for part in parts for p in _motion_ports(part)}
    forwarded_by: dict[int, list[Port]] = {}
    for part in parts:
        for port in part.ports.values():
            if port.via is not None:
                forwarded_by.setdefault(id(port.via), []).append(port)

    def used(port: Port) -> bool:
        if port.owner is root or id(port) in mated:
            return True
        return any(used(q) for q in forwarded_by.get(id(port), []))

    diags = []
    for part in parts[1:]:
        if kit_class(type(part)):
            continue  # a kit's ready-made part: its ports are the kit's interface
        for name, port in part.ports.items():
            # a loaded port (`load=`) is an interface to the world by intent (a wall face, a shelf's seat); a
            # hole pattern given its hardware is there for the bill of materials, its screws bought in
            if used(port) or id(port) in forwarded_by or port.load is not None or port.kind in ("part", "motion") or (
                    port.kind == "pattern" and port.hardware is not None):
                continue
            message = f"port '{name}' is not used by any joint"
            placement = part._placement
            if placement is not None and placement.ref is not None:  # M2d Task 8 (friction 80)
                message += (f"; {part.path} is placed with .on(), which uses no port of its own: "
                            f"joint(<the port it sits on>, {port}, offset=...) places it by this port")
            # Points at the port itself: its path and its `self.port(...)` line.
            diags.append(Diagnostic(
                INFO, "unused-port", str(port), message,
                source=port._source, location=_port_location(built, port), flags=frozenset({port}),
            ))
    return diags


def _port_location(built: Built, port: Port) -> Vec | None:
    """A face port's first face centroid, a datum, frame or hole-pattern
    port's origin."""
    try:
        if port.kind == "pattern":
            return port_frame(built, port).origin
        if not isinstance(port.ref, Ref):
            return built.frame_of(port.ref).origin
        faces = built.faces(port.ref)
    except AicadError:
        return None
    keys = list(faces)
    return centroid(keys[0].face) if keys else None
