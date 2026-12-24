"""The IDE actions (spec §6), as the build worker serves them (spec §5.6).

`ACTIONS` maps each action name to an `ActionSpec(fn, params, needs_build,
flat)`:

- `params` is the action's parameter schema, `name -> Param`. `validate()`
  checks a request against it in one place: a missing or malformed field,
  or one the action does not take, is a `WorkerError` naming it.
- A `needs_build` action first builds its `target` with
  `aicad.project.build_file` (normally a cache hit in the worker) and then
  calls `fn(result, params)` on that `BuildResult`, in the same request, so
  it always acts on the file as it is now. The others call
  `fn(params, cache)`.
- `run()` normalises what `fn` returns: a dict carrying `"schema": 1`, or
  None (`build`, whose reply is the build itself). A user's mistake (an
  `AicadError` whose code is not INTERNAL) is always an output `{"schema":
  1, "error": {"code", "message"}}`, never an exception; `measure`,
  `query` and `export` already answer that way. An aicad bug raises.
- Binary outputs (PNGs) are base64 strings; exported files are written to
  disk and their absolute paths returned.

| action | params (beyond `target`, `overrides`, `root`, `debug` when it builds) | output |
|---|---|---|
| `build` | `checks?` (L1: the text lists the passing checks too), `only?`, `skip?` (check-name prefixes: a partial build), `on?` (part paths: their checks and their parts' below, partial too), `level?` (`edit`, the default, `fast`, `medium`, `heavy`: check levels), `fail_fast?` | none: the reply is the build |
| `inspect` | `path?`, `checks?`, `depth?`, `kinds?` (M6c: the levels of parts below, what each lists) | `{"path", "kind": "part"/"feature"/"port"/"ref", "node"}`; a part's carries `depth`/`kinds` when given, and when its text pages its node's parts gain `collapsed` (the range they print as) and `below` (leaf parts) |
| `measure` | `expr` (a string, or a list of them: M2d Task 8) or `clearances` (a motion port, W2), `all?`, `checks?` | `aicad.kernel.measure_expr.measure`: `{"expr", "value", "location"?}`; for a list, `{"results": [...]}`; `{"clearances": {...}}` (`kernel.measure.clearances`) |
| `query` | `selector`, `render?`, `view?`, `size?`, `checks?` | `aicad.kernel.query.query`, `png` base64 |
| `render` | `part?` (full, or relative to the root), `views?`, `size?`, `highlight?` (paths, full or relative to the root), `labels?`, `section?`, `ghost?` (part paths drawn translucent, W2), `print_pose?`, `explode?`, `explode_depth?`, `steps?`, `show_flexible?` (X1), `animate?`, `frames?` (the folding chair), `format?`, `camera?`, `field?` (viewing round two; `section` and `ghost` combine with `animate`, W2), `checks?` | `{"views": [{"view", "width", "height", "png", "markers", "legend"}]}` (a marker's `number` an int for a face label, a string for a step: `"2.3"`); exploding adds `"not_exploded": [{"path", "why"}]`, for parts drawn overlapping that did not as built `"overlaps": [{"a", "b"}]` (and `"overlaps_unchecked"` for a pair OCCT could not check), and, for a build order that failed, `"build_orders_failed": [{"path", "message"}]`; `field` puts its range, peak and note in each view's `legend`; `animate` (or `camera` alone) returns `{"animations": [{"view", "width", "height", "frames", "format", "data", "png", "camera", "motions": [{"motion", "low", "high", "unit"}]}]}` instead (`data` the file's bytes, base64) |
| `drawing` | `part?` (full, or relative to the root; default every made part), `sheet?`, `scale?`, `views?`, `sections?` (`[{"label", "plane", "at", "view"?}]`, plane and at in the part's own axes and coordinates),`details?` (`[{"label", "around", "radius", "scale", "view"?}]`), `formats?` (`svg`, `pdf`, `png`, `dxf`; default the profile's `[drawing] formats`, else svg, pdf and png), `out_dir?`, `width?` (the PNG's px), `assembly?` (true, or a node's path: the assembly drawing instead, M9c), `wiring?` (true: the wiring diagram instead, W5: `drawings/wiring.pdf`, `.svg`, `.png`, `wiring-2.svg` for sheet 2), `checks?` (M9) | `{"drawings": [{"id", "part", "designation", "number", "sheet", "scale", "files", "removed", "notes", "diagnostics", "png"?}]}` (`removed`: the stale files of formats not written now) (`diagnostics`: the `undimensioned-feature` infos, M9b, and the `drawing-tolerance` warnings, M9c; the assembly's row has `"id": "ASM"` and `"sheets"`, the wiring diagram's `"id": "WIR"`): files under `<out>/drawings/`, the first drawing's PNG base64 |
| `export` | `format` (`stl`, `3mf`, `step`, W1's `cables`, or F1's `fab`), `part?`, `out_dir?`, `each?`, `checks?` (W1: false skips them for a geometry format) | `aicad.kernel.export.export`: `{"format", "files", ...}` |
| `catalog` | `query?`, `root?`, `origin?`, `show?`, `sources?`, `manage?` | `{"query", "items": [...], "fits", "cards": [{"name", "title"}], "parts": [entry]}` (`parts`: the parts catalog's entries, `aicad.library.Entry.to_dict`); a miss adds `"nearest": {"kinds", "names"}` and `"not_yet"`; no query, `{"query": null, "kinds": [{"kind", "count", "try", "names"}], "sources": [...], ...}`; `show`, `{"entry"}`; `sources`, `{"sources": [{"name", "origin", "summary", "count"}]}`; `manage` (`{"op", ...}`: add_source, remove_source, refresh, install, install_locked, update, uninstall, publish), `{"manage": {"op", "done"}}` |
| `card` | `name?` | `{"cards": [{"name", "title", "keywords", "summary"}]}` (and `"broken": [{"name", "error"}]` when a card module does not import), or `{"card": ...}` (`aicad.cards.card_data`) |
| `test` | `dir`, `debug?`, `determinism?`, `checks?` (L1), `only?`, `skip?`, `level?` | `run_tests()` |
| `compare` | `options` (`[{"name"?, "file", "overrides"?}]`, two or more), `root?`, `out?`, `debug?` | `{"options": [row], "differences", "sheet", "png"}` (`_compare`) |
| `ping` | | `{"pong", "pid"}`, flat in the reply |

`inspect`, `measure`, `query`, `render` and `drawing` (`READS`) build without the
model's checks unless `checks` is true (`runs_checks`): they read the tree
and the geometry, the checks are `build`'s verdict and most of a cold
build, and a pose given by override fails checks by design. `render` with
`highlight=["diagnostics"]` runs them, since it marks the failed checks,
unless `checks` is false. `export` runs them unless `checks` is false (W1:
a STEP of the router waited six minutes on them): it reports the failed
checks of what it writes; `format="cables"` reads `cables_ok`'s records, so
it refuses `checks=false`, and `format="fab"` (F1) reads the checked build and
runs it at the heavy level (`run_level`: `build_order` too), so it refuses `checks=false`,
`part` and `each`. X1: `render` with `explode` (not 0) and a build that ran no
`build_order` runs the build orders alone after it, at heavy, through the check
cache (`_with_build_orders`, as `--only build_order` does); with `checks` true
its build runs every check at the request's level first; `checks=false` runs none, and
every assembly is then reported not exploded. The others' builds run at the
request's `level` (check levels: `edit` by default for `build`, `fast` for the rest).

`run_tests(dir)` is the directory runner behind `aicad test`: it builds the
main part of every `parts/*.py` under `dir` (the project root), skips
helper modules (a file that defines no part), and reports a file with
several parts and no `__main_part__` as its `ambiguous-part` error.

This is orchestration: it imports the kernel (lazily, per action), so the
pure client never imports it."""
import base64
import dataclasses
import os
from pathlib import Path
from typing import Callable, NamedTuple

from aicad.client import WorkerError
from aicad.diagnostics import ERROR, INTERNAL, SCHEMA, format_result
from aicad.errors import AicadError, _plain
from aicad.levels import BUILD, DEFAULT, NAMES as LEVEL_NAMES
from aicad.profile import PROJECT_FILE, Profile, cache_max_size, find_profile, find_root, using
from aicad.replies import KINDS as INSPECT_KINDS  # what an inspected part lists (M6c §2), the `kinds` param
from aicad.replies import FRAMES, MAX_FRAMES, MIN_FRAMES, annotate_tree, pose_suffix
from aicad.timing import span
from aicad.run_context import action_cache as ACTION_CACHE, on_test_file
from aicad.fastener import designation as screw_designation

# --- the parameter schema ---------------------------------------------------------------------------


class Param(NamedTuple):
    """One request field: `check(value)` says whether it is well formed,
    `expect` how it should be (`"must be true or false"`). A required field
    is a string (`"measure needs an 'expr' string"`); an optional one
    defaults to `default` when absent or null."""

    check: Callable[[object], bool]
    expect: str
    required: bool = False
    default: object = None


def _string(value) -> bool:
    return isinstance(value, str)


def _optional(check):
    return lambda value: value is None or check(value)


def _bool(value) -> bool:
    return isinstance(value, bool)


def _int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _whole(low: int, high: int | None = None) -> Param:
    """A whole number from `low` (to `high`), or null: the bounds checked are the bounds said."""
    said = f">= {low}" if high is None else f"from {low} to {high}"
    return Param(_optional(lambda v: _int(v) and low <= v and (high is None or v <= high)),
                 f"must be a whole number {said} or null")


def _size(value) -> bool:
    return isinstance(value, (list, tuple)) and len(value) == 2 and all(_int(v) for v in value)


def _strings(value) -> bool:
    return isinstance(value, str) or (isinstance(value, list) and all(isinstance(v, str) for v in value))


REQUIRED_STRING = Param(_string, "string", required=True)
# check levels (`aicad.levels`): the level a build's checks run at; null for the action's default (`run_level`)
LEVEL = Param(_optional(lambda v: isinstance(v, str) and v in LEVEL_NAMES),
              f"must be {', '.join(LEVEL_NAMES)} or null", default=str(BUILD))
# a read's (and export's) `level`: null when not given, so a read whose build runs no checks refuses one given
# (`run`); its build runs at `run_level`'s fast by default
READ_LEVEL = LEVEL._replace(default=None)
TEST_LEVEL = LEVEL._replace(default=str(DEFAULT))  # `test` is a project's gate: every check it can read cheaply
# `--on`: the part paths whose checks (and their parts' below) run; null or [] for every part
PATHS = Param(_optional(lambda v: isinstance(v, list) and all(isinstance(p, str) and p.strip() for p in v)),
              "must be a list of part paths (non-empty strings) or null")
STRING_OR_NULL = Param(_optional(_string), "must be a string or null")
BOOL = Param(_bool, "must be true or false", default=False)
CHECKS = Param(_optional(_bool), "must be true, false or null")  # null: the action's own default (`runs_checks`)
# `--only`, `--skip`: check-name prefixes (`aicad.checks.CheckFilter`); null or [] for none
PREFIXES = Param(_optional(lambda v: isinstance(v, list) and all(isinstance(p, str) and p.strip() for p in v)),
                 "must be a list of check-name prefixes (non-empty strings) or null")

BUILD_PARAMS = {
    "target": REQUIRED_STRING,
    "overrides": Param(_optional(lambda v: isinstance(v, dict)), "must be an object"),
    "root": STRING_OR_NULL,
    "debug": BOOL,
}


def validate(name: str, action: "ActionSpec", request: dict) -> dict:
    """The action's params from `request` (every field but `id`, `action`,
    `cwd` and `timeout`), defaults filled in: a `WorkerError` naming the
    first bad field, or a field the action does not take."""
    fields = {k: v for k, v in request.items() if k not in ("id", "action", "cwd", "timeout")}
    for field in fields:
        if field not in action.params:
            takes = ", ".join(action.params) or "nothing"
            raise WorkerError(f"{name} takes no {field!r} (it takes: {takes})")
    out = {}
    for field, param in action.params.items():
        value = fields.get(field)
        if param.required:
            if not param.check(value):
                article = "an" if field[0] in "aeiou" else "a"
                raise WorkerError(f"{name} needs {article} {field!r} {param.expect}")
        elif field in fields and not param.check(value):
            raise WorkerError(f"{field} {param.expect}")
        out[field] = value if value is not None else param.default
    refused = action.refuse(out) if action.refuse is not None else None
    if refused:
        raise WorkerError(f"{name} {refused}")
    return out


# --- running an action ------------------------------------------------------------------------------


# the actions that read the tree or the geometry: their builds skip the checks unless asked (`runs_checks`)
READS = ("inspect", "measure", "query", "render", "drawing")


def runs_checks(name: str, params: dict) -> bool:
    """Whether the build behind action `name` runs the model's checks: every
    action's does but those in `READS`, which do when `checks` is true, and
    `render`'s with `highlight=["diagnostics"]` (it marks the failed checks)
    unless `checks` is false; `drawing`'s with `assembly` unless `checks` is false (M9c: its BOM's
    row ids are the pack's); `export`'s unless `checks` is false (W1)."""
    if name not in READS:
        return name != "export" or params.get("checks") is not False
    if params.get("checks") is not None:
        return params["checks"]
    if name == "drawing" and params.get("assembly") not in (None, False):
        return True  # the BOM's cable rows need `cables_ok`: the pack's row ids, not others
    return name == "render" and params.get("highlight") == ["diagnostics"]


def run_level(name: str, params: dict) -> str:
    """The check level the build behind action `name` runs at (check levels, `aicad.levels`): the request's `level`
    (by default `edit` for `build`, `fast` for the rest); `heavy` for the fab pack's export, so a pack never ships on a coarse pass (it replays what is
    current). An exploded render's build runs at the request's level too; the build orders it reads, heavy alone, run
    by themselves after it, at heavy (`_with_build_orders`)."""
    if name == "export" and str(params.get("format", "")).lower() == "fab":
        return "heavy"
    return params.get("level") or str(BUILD if name == "build" else DEFAULT)


class ActionSpec(NamedTuple):
    fn: Callable
    params: dict
    needs_build: bool
    flat: bool = False  # the output is the reply itself (`ping`), not its `action`
    # the params together, filled in: what is wrong with them (after the action's name), or None (`validate`)
    refuse: Callable | None = None


LEVEL_NEEDS_CHECKS = ("{name}: --level (level=) is the level the checks run at, and this {name} runs none: give "
                      "--checks too (checks=true), or drop --level")


def run(action: ActionSpec, *args) -> dict | None:
    """`action.fn(*args)`, normalised (see the module docstring). A read given a `level` whose build ran no checks
    is refused (`bad-check-args`): the level would say nothing."""
    name = action.fn.__name__.lstrip("_")
    try:
        if name in READS and len(args) > 1 and args[1].get("level") is not None and not runs_checks(name, args[1]):
            raise AicadError(LEVEL_NEEDS_CHECKS.format(name=name), code="bad-check-args")
        with span(f"action.{name}"):
            out = action.fn(*args)
    except AicadError as err:
        if err.code in INTERNAL:  # an aicad bug, not the user's mistake
            raise
        out = {"error": {"code": err.code, "message": str(err)}}
    if out is None:
        return None
    return {"schema": SCHEMA, **out}


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


# --- the actions ------------------------------------------------------------------------------------


def _build(result, params):
    return None


def _inspect(result, params) -> dict:
    """`_inspected` under the build's own profile (a project's `[materials.*]`, its settings): what a node's
    geometry reads (a grown body's mass, from its material) is read as the build read it."""
    with using(result.profile or Profile()):
        return _inspected(result, params)


def _inspected(result, params) -> dict:
    """The part tree, or the node at `path` (full, or relative to the root):
    a part, part pattern, feature, feature-pattern instance, datum, port or
    face ref (`kind` `"part"`, `"pattern"`, `"feature"`, `"instance"`,
    `"datum"`, `"port"`, `"ref"`; from M2d an assembly's cut, `"cut"`, meeting, `"meeting"`, and kit call, `"kit"`). It reads the recorded tree, so it works on a failed build too;
    the evaluated build adds geometry (faces and their normals, frames, a
    pattern port's hole centres, what a selector resolves to), and a
    derived ref or a selector needs it."""
    from aicad.paths import UnknownPathError, resolve

    tree = result.tree
    if tree is None:
        raise AicadError("nothing to inspect: the part file did not load; fix its errors first", code="needs-body")
    root_path = tree["path"]
    path = params["path"]
    if isinstance(path, list):  # probe FINDINGS quick fix 13: several paths from one build, as measure takes
        out = []
        for one in path:
            try:
                out.append(_inspected(result, {**params, "path": one}))
            except AicadError as err:  # one path's error is its own reply; the others still inspect
                out.append({"path": one, "error": {"code": err.code, "message": err.message}})
        return {"results": out}
    if path is None:
        return _paged({"path": root_path, "kind": "part", "node": _drill_notes(tree, result)}, params, result)
    index = _tree_index(tree)
    for candidate in (path, f"{root_path}.{path}"):
        if candidate in index:
            kind, node = index[candidate]
            if result.built is not None and kind not in ("cut", "meeting", "kit"):  # their records hold it all
                node = {**node, **_geometry(result.built, resolve(result.built.part, candidate))}
            if kind == "part":
                node = _drill_notes(node, result)
            return _paged({"path": candidate, "kind": kind, "node": node}, params, result)
    if result.built is not None:  # a derived ref or a selector, or an unknown path with close matches
        part = result.built.part
        full = path if path == root_path or path.startswith(root_path + ".") else f"{root_path}.{path}"
        found = resolve(part, full)
        if str(found) in index:  # A1: a path through an export (`x.tool.shank`) inspects as the node it names
            kind, node = index[str(found)]
            if kind not in ("cut", "meeting", "kit"):
                node = {**node, **_geometry(result.built, found)}
            return _paged({"path": str(found), "kind": kind, "node": node}, params, result)
        kind = "datum" if _is_datum(found) else "ref"
        return {"path": str(found), "kind": kind, "node": {"path": str(found), **_geometry(result.built, found)}}
    import difflib

    close = difflib.get_close_matches(path, list(index), n=3, cutoff=0.6)
    hint = f"; did you mean {', '.join(close)}?" if close else f"; paths start with '{root_path}'"
    raise UnknownPathError(f"no part, feature, face or port under {root_path} at this path{hint}", path=path)


def _drill_notes(node: dict, result) -> dict:
    """`node` with `drill_notes`: the build's `drilled-in-assembly` infos on it (a part an assembly of its file
    drills, inspected without that assembly: matched holes spec §6), or `node` as it is when there are none."""
    notes = [d.message for d in getattr(result, "diagnostics", ()) if d.code == "drilled-in-assembly"
             and d.path == node.get("path")]
    return {**node, "drill_notes": notes} if notes else node


def _paged(out: dict, params: dict, result) -> dict:
    """M6c §2: a part's reply carries the `depth` and `kinds` asked for (its text obeys them), and, when its text
    pages, its tree annotated (`replies.annotate_tree`: `collapsed` ranges, `below` counts; the JSON is never
    cut). Any other reply, and a small part's, is `out` as it was."""

    if out["kind"] != "part":
        return out
    depth, kinds = params.get("depth"), params.get("kinds")
    out = {**out, **({"depth": depth} if depth is not None else {}), **({"kinds": kinds} if kinds is not None else {})}
    root = getattr(result, "root", None) or params.get("root")  # the text's root: its sources, so its bytes
    return {**out, "node": annotate_tree(out["node"], root, depth=depth, kinds=kinds)}


def _is_datum(found) -> bool:
    from aicad.core.datums import Datum, DatumRef

    return isinstance(found, (Datum, DatumRef))


def _geometry(built, found) -> dict:
    """What the evaluated build adds to an inspected node: a feature's
    `faces` (each role and its normal), or a datum's `frames`; an
    instance's `faces`; a datum's or origin's `frame`; a face ref's `frame`
    (or why it has no face), and a selector's `selects` (the role it
    resolves to); a datum, frame or pattern port's `frame` (and a pattern's
    `points` and `spacing`); a feature placed or drilled by `xyz` its
    `points`, each as given and the (u, v) it resolved to (L1)."""
    from aicad.core.datums import Datum, DatumRef
    from aicad.core.graph import Feature, FeatureInstance, Ref, SelectorRef
    from aicad.core.part import Port
    from aicad.kernel.query import (datum_frames, feature_faces, frame_detail, grown_detail, port_detail,
                                     ref_detail)

    if isinstance(found, Datum) and found.name != "origin":
        return {"frames": datum_frames(built, found)}
    if isinstance(found, (Datum, DatumRef)):
        return {"frame": frame_detail(built.frame_of(found))}
    if isinstance(found, FeatureInstance):
        return {"faces": feature_faces(built, found.feature, found.index)}
    if isinstance(found, Feature):
        from aicad.core.features import Extrude
        from aicad.kernel.evaluate import cut_direction_of
        from aicad.kernel.measure_expr import _find

        out = {"faces": feature_faces(built, found)}
        if isinstance(found, Extrude) and found.cut:
            direction = cut_direction_of(built, found)
            if direction is not None:
                out["cuts"] = direction
        owner = _find(built, found.owner)
        resolved = owner.points.get(found) if owner is not None else None
        if resolved:  # L1: each xyz the feature took, and the (u, v) it resolved to
            out["points"] = [{"xyz": list(p.coords), "uv": [round(u, 6) + 0.0, round(v, 6) + 0.0]}
                             for p, u, v in resolved]
        grown = grown_detail(owner, found) if owner is not None else None
        if grown is not None:  # grown bodies: how it was grown
            out["grown"] = grown
        return out
    if isinstance(found, SelectorRef):
        detail = ref_detail(built, found)
        if "note" not in detail:
            detail["selects"] = str(built.selected(found))
        return detail
    if isinstance(found, Ref):
        return ref_detail(built, found)
    if isinstance(found, Port):
        return port_detail(built, found)
    return {}


def _tree_index(tree: dict) -> dict:
    """`path -> (kind, node)` for every part, part pattern (`"pattern"`:
    `{path, class, count, instances, source}`), feature, face ref (a
    feature's role: a Box's or Cylinder's aliases, then its canonical
    names), port, datum (each instance of a datum pattern, and each part's
    origin) and feature-pattern instance (and its roles) in a `part_tree()`
    dict."""
    out = {}

    def refs(feature_path: str, names: list[str]) -> None:
        for role in names:
            ref = f"{feature_path}.{role}"
            out.setdefault(ref, ("ref", {"path": ref, "feature": feature_path, "role": role}))

    def walk(node: dict) -> None:
        out[node["path"]] = ("part", node)
        out.setdefault(f"{node['path']}.origin", ("datum", {"path": f"{node['path']}.origin"}))
        for feature in node["features"]:
            path = feature["path"]
            out[path] = ("feature", feature)
            names = list(feature.get("aliases", {})) + feature["roles"]
            refs(path, names)
            for i in range(feature.get("count", 0)):
                instance = f"{path}[{i}]"
                if feature["type"] == "Datum":
                    out.setdefault(instance, ("datum", {"path": instance}))
                    continue
                out.setdefault(instance, ("instance", {**feature, "path": instance, "feature": path, "index": i}))
                refs(instance, names)
        for port in node["ports"]:
            out.setdefault(port["path"], ("port", port))
        for cut in node.get("cuts", ()):  # an assembly's cuts
            out[cut["path"]] = ("cut", cut)
        for meeting in node.get("meetings", ()):  # its meetings and kit calls
            out[meeting["path"]] = ("meeting", meeting)
        for call in node.get("kit_calls", ()):
            out[f"{node['path']}.{call['name']}"] = ("kit", call)
        for child in node["children"]:
            if "pattern" in child:  # a part pattern, as a whole: its class, count and instances
                kind, pattern = out.get(child["pattern"], (None, None))
                if kind != "pattern":  # a port exporting the pattern under its own name (A1) has its path: it is it
                    kind, pattern = out[child["pattern"]] = ("pattern", {
                        "path": child["pattern"], "class": child["class"], "count": 0, "instances": [],
                        "source": (child.get("placement") or {}).get("source")})
                pattern["count"] += 1
                pattern["instances"].append(child["path"])
            walk(child)

    walk(tree)
    return out


def _posed(result, params):
    """`result` with its build at the request's `pose` (`kernel.measure.at_pose.at_pose`), nothing rebuilt; as built
    without one, or where the build made no geometry (the action says so)."""
    if params.get("pose") is None or result.built is None:
        return result
    from aicad.kernel.measure.at_pose import at_pose

    return dataclasses.replace(result, built=at_pose(result.built, params["pose"]))


def _measure(result, params) -> dict:
    """One expression: its reply (`{"expr", "value", "location"?}` or
    `{"expr", "error"}`). A list (friction 41): `{"results":
    [reply, ...]}`, one per expression in order, all from the one build; a
    bad expression is its own reply's error and the others still measure. `clearances` (in place of `expr`, W2
    #63.3): `{"clearances": {"motion", "check", "clear", "pairs": [{"a", "b", "distance", "flag"?}], "of", "more"?:
    {"count", "at_least"}}}`, the nearest 20 pairs the motion's sweep would check at the build pose (all with
    `all`), `aicad.kernel.measure.clearances`."""
    from aicad.kernel.measure_expr import clearances, measure

    result, expr, motion = _posed(result, params), params["expr"], params.get("clearances")
    if motion is not None:  # W2 (#63.3): every pair the motion's sweep would check, at the build pose
        if result.built is None:
            raise AicadError("the build failed, so nothing was evaluated to measure; fix its errors first",
                             code="not-measurable")
        return {"clearances": _plain(clearances(result.built, motion, every=params["all"]))}
    if isinstance(expr, list):
        return {"results": [measure(result, e) for e in expr]}
    return measure(result, expr)


def _query(result, params) -> dict:
    from aicad.kernel.query import query

    out = query(result, params["selector"], render=params["render"], view=params["view"],
                size=tuple(params["size"]))
    if "png" in out:
        out["png"] = _b64(out["png"])
    return out


def _render(result, params) -> dict:
    from aicad.kernel.query import part_node
    from aicad.kernel.render import check_args, render
    from aicad.kernel.render_scene import BAD_ARGS_CODE
    from aicad.paths import UnknownPathError

    part = params["part"]
    if part is not None and result.built is not None:  # full, or relative to the root (as `export` takes it)
        try:  # A1: a part port renders as the part it exports; a datum or a whole pattern is named for what it is
            part = part_node(result.built, part, code="bad-target").part.path
        except UnknownPathError as err:  # why, and the close matches among the paths --part takes
            raise AicadError(f"{part}: no such part in this build{_part_hint(result.built.part, part, err.why)}",
                             code="bad-target") from None
    highlight = params["highlight"]
    if isinstance(highlight, list) and "diagnostics" in highlight:
        # the CLI (`--highlight`, repeatable) and MCP (`highlight: list[str]`) can only ever send a list, so a
        # bare "diagnostics" string never reaches here; a list is `["diagnostics"]` for the build's own findings,
        # never mixed with paths (ambiguous: which faces would "diagnostics" plus a path highlight together?).
        if len(highlight) != 1:
            raise AicadError(f"highlight: \"diagnostics\" cannot be mixed with paths, got {highlight!r}",
                             code=BAD_ARGS_CODE)
        highlight = "diagnostics"
    if params.get("animate") or params.get("camera"):  # the folding chair: a motion's range as an animation a view
        return _animate(result, params)
    for key in ("format", "camera"):
        if params.get(key) is not None:
            raise AicadError(f"{key} shapes an animation: give animate (a motion port) or camera too",
                             code="bad-render-args")
    result, explode, ran = _posed(result, params), params.get("explode", None), True
    # every refusal before the build orders run: a refused request never waits for them (minutes, cold)
    check_args(part=part, views=params["views"], size=tuple(params["size"]), highlight=highlight,
               labels=params["labels"], section=params["section"], print_pose=params["print_pose"], explode=explode,
               explode_depth=params.get("explode_depth", None), show_flexible=params.get("show_flexible", False), steps=params.get("steps", False),
               field=params.get("field"), ghost=params.get("ghost"))
    if explode is not None and explode != 0 and result.built is not None and not _ran_orders(result):
        if params["checks"] is False:
            ran = False
        else:  # X1: the build ran none (a read's build skips the checks): run them now
            result = _with_build_orders(result)
    views = render(result, part=part, views=params["views"], size=tuple(params["size"]),
                   highlight=highlight, labels=params["labels"], section=params["section"],
                   print_pose=params["print_pose"], explode=explode, explode_depth=params.get("explode_depth", None),
                   steps=params.get("steps", False), show_flexible=params.get("show_flexible", False),
                   field=params.get("field"), ghost=params.get("ghost"))
    out = {"views": [{
        "view": v.view, "width": v.width, "height": v.height, "png": _b64(v.png),
        "markers": [{"number": m.number, "text": m.text, "x": m.x, "y": m.y, "face": m.face} for m in v.markers],
        "legend": list(v.legend),
    } for v in views]}
    if explode is not None:
        rows = views[0].not_exploded if views else ()
        if not ran:  # nothing says whether an assembly declares one: the orders were not run, said once
            rows = [(p, why) for p, why in rows if why != "no build order"]
            rows = [(part or result.built.part.path, NOT_RUN), *rows]
        out["not_exploded"] = [{"path": p, "why": why} for p, why in rows]
        crossed = views[0].overlaps if views else ()
        if crossed:
            out["overlaps"] = [{"a": a, "b": b} for a, b in crossed]
        unsure = views[0].overlaps_unchecked if views else ()
        if unsure:
            out["overlaps_unchecked"] = [{"a": a, "b": b} for a, b in unsure]
        failed = [{"path": c.path, "message": c.message} for c in result.checks
                  if c.name.startswith("build_order") and not c.passed]
        if failed:
            out["build_orders_failed"] = failed
    return out


def _animate(result, params) -> dict:
    """`render(animate=)`: each view's GIF over the named motions' ranges (`kernel.animate`); of the other render
    arguments only `views`, `size`, `frames`, `format`, `camera`, `field`, `section` and `ghost` combine with it."""
    from aicad.kernel.animate import animate, check_animate
    from aicad.kernel.render_scene import BAD_ARGS_CODE

    for key in ("part", "highlight", "explode"):
        if params.get(key) is not None:
            raise AicadError(f"animate and {key} don't combine: an animation draws the whole build moving",
                             code=BAD_ARGS_CODE)
    for key in ("labels", "print_pose", "steps", "show_flexible"):
        if params.get(key):
            raise AicadError(f"animate and {key} don't combine: an animation draws the whole build moving",
                             code=BAD_ARGS_CODE)
    if result.built is None:
        raise AicadError("nothing to animate: the build failed before any geometry was made", code="needs-body")
    frames = FRAMES if params.get("frames") is None else params["frames"]
    motions, sweep = params["animate"], None
    check_animate(fmt=params.get("format") or "gif", camera=params.get("camera"), motions=motions,
                  size=params["size"], frames=frames)  # before a sweep's builds
    if motions and "=" in motions:  # a param swept (`travel=-2.4mm:2.4mm`): a build a frame, each as built
        sweep, motions = _swept(params, frames), None
    got = animate(result, motions, views=params["views"], size=tuple(params["size"]), frames=frames,
                  fmt=params.get("format") or "gif", camera=params.get("camera"), sweep=sweep,
                  field=params.get("field"), section=params.get("section"), ghost=params.get("ghost"))
    return {"animations": [{"view": a.view, "width": a.width, "height": a.height, "frames": a.frames,
                            "format": a.format, "data": _b64(a.data), "png": _b64(a.png), "camera": a.camera,
                            "motions": [{"motion": m, "low": lo, "high": hi, "unit": unit}
                                        for m, lo, hi, unit in a.motions]} for a in got]}


def _swept(params, frames: int) -> tuple:
    """`render(animate="travel=-2.4mm:2.4mm")`: `(name, unit, [(value, result)])`, the target built at `frames`
    values of the param from low to high (checks off, through the action's build cache), as `kernel.animate` takes a
    sweep; a frame that does not build is `bad-render-args` naming its value and why."""
    from aicad.kernel.animate import parse_sweep
    from aicad.project import build_file

    name, lo, hi, unit = parse_sweep(params["animate"])
    made = []
    for k in range(frames):
        value = lo + (hi - lo) * k / (frames - 1)
        given = {**(params["overrides"] or {}), name: f"{value:.6g}{unit}"}
        built = build_file(params["target"], overrides=given, root=params["root"], cache=ACTION_CACHE.get(),
                           checks=False)
        if built.built is None:
            errors = [d.message for d in built.diagnostics if d.level == ERROR][:1]
            raise AicadError(f"animate {params['animate']}: it does not build at {name}={value:.6g}{unit}"
                             f"{': ' + errors[0] if errors else ''}", code="bad-render-args")
        made.append((value, built))
    return name, unit, made


NOT_RUN = "build orders not run: checks off"  # X1: an exploded render with checks=false (--no-checks)


def _ran_orders(result) -> bool:
    """Whether the build ran any `build_order` check, passed or failed (X1: then it is not run again)."""
    return any(c.name.startswith("build_order") for c in result.checks)


def _with_build_orders(result):
    """`result` with its `build_order` checks run at heavy (X1: an exploded render reads their plans), as `aicad
    build --level heavy --only build_order` runs them: a default order on every assembly that declares none, each
    through the check cache (`ACTION_CACHE`), no other check run."""
    from dataclasses import replace

    from aicad._build import _check_error, _kept
    from aicad.checks import CheckFilter
    from aicad.kernel.measure import run_checks

    profile = result.profile or Profile()
    chosen = CheckFilter(("build_order",), (), False)
    store, _ = _kept(ACTION_CACHE.get(), profile, result.built)
    # the worker runs a render under its progress hook (`on_stage`): each part's `checks` line, as a build sends
    with using(profile), span("action.build-orders"):
        checks = run_checks(result.built, profile, on_error=_check_error, level="heavy",
                            select=lambda *chosen_from: chosen.wants, store=store,
                            named=chosen.names)
    if store is not None:
        store.write_index()
    # they ran: no longer listed above the build's level
    return replace(result, checks=[*result.checks, *checks],
                   above=[a for a in result.above if not a.name.startswith("build_order")])


def _export(result, params) -> dict:
    from aicad.kernel.export import export
    from aicad.kernel.query import part_node
    from aicad.paths import UnknownPathError

    if str(params["format"]).lower() == "cables" and params.get("checks") is False:  # W1: before an unchecked build
        from aicad.cables.kernel.harness import NO_CHECKS  # (export_cables refuses an unchecked result in the same words)

        return {"format": "cables", "error": {"code": "bad-export-args", "message": NO_CHECKS}}
    if str(params["format"]).lower() == "fab" and params.get("checks") is False:  # F1: the same, in the pack's words
        from aicad.kernel.fab_export import NO_CHECKS

        return {"format": "fab", "error": {"code": "bad-export-args", "message": NO_CHECKS}}
    out = export(_posed(result, params), params["format"], part=params["part"], out_dir=params["out_dir"],
                 each=params["each"], suffix=pose_suffix(params.get("pose")))
    error = out.get("error") if isinstance(out, dict) else None
    if error and error.get("code") == "unknown-path" and params["part"] is not None and result.built is not None:
        try:  # audit m18: the close matches among the paths --part takes, not every feature and face
            part_node(result.built, params["part"])
        except UnknownPathError as err:
            if err.hint and err.message.endswith(err.hint):
                hint = _part_hint(result.built.part, params["part"], err.why)
                error["message"] = f"{params['part']}: {err.message[:-len(err.hint)]}{hint}"
    return out


def _drawing(result, params) -> dict:
    """M9: each drawing written under `<out_dir>/drawings/` (`kernel.drawing_export.write_drawings`; the out dir as
    `export` resolves it), a row each, the first's PNG base64 (the one an agent reads back). Like `render`, it draws a
    build with errors (their rows follow); one with no geometry is refused with its first error's code (`bad-profile`), else `needs-body`."""
    from aicad.drawing.decl import refused
    from aicad.drawing.kernel.drawing_export import DIR, write_assembly, write_drawings
    from aicad.kernel.export import out_root

    if result.built is None:  # headed by what stopped it (a bad profile is `bad-profile`), else needs-body
        first = next((d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None), None)
        if first is not None:
            raise AicadError(f"nothing to draw: the build stopped at {first.path}: {first.message}; fix it first",
                             code=first.code)
        raise AicadError("nothing to draw: the part file did not build; fix its errors first", code="needs-body")
    profile = result.profile or Profile()
    folder = out_root(result, params["out_dir"]) / DIR
    assembly = params["assembly"]
    if params.get("wiring"):  # W5: the wiring diagram (spec §5) instead of the part drawings
        given = [k for k in ("part", "views", "sections", "details", "scale") if params[k]] + \
            (["assembly"] if assembly not in (None, False) else [])
        if given:
            raise refused(f"the wiring diagram takes no {', '.join(given)}: it is the machine's block diagram on A3, "
                          f"every landed port's pins and where their cores go")
        from aicad.electrics.kernel.drawing_wiring import write_wiring

        rows = [write_wiring(result, folder, formats=params["formats"], width=params["width"])]
    elif assembly not in (None, False):  # M9c: the assembly drawing (spec §12) instead of the part drawings
        given = [k for k in ("part", "views", "sections", "details") if params[k]]
        if given:
            raise refused(f"an assembly drawing takes no {', '.join(given)}: it is the iso of the assembly with its "
                          f"balloons and BOM table (draw a part without assembly)")
        rows = [write_assembly(result, profile, folder, path=None if assembly in (True, "") else assembly,
                               formats=params["formats"], sheet=params["sheet"], scale=params["scale"],
                               width=params["width"])]
    else:
        rows = write_drawings(result, profile, folder, part=params["part"], formats=params["formats"],
                              views=params["views"], sections=params["sections"], details=params["details"],
                              sheet=params["sheet"], scale=params["scale"], width=params["width"])
    undrilled = {}  # matched holes spec §6: a part an assembly of its file drills, drawn without that assembly
    for d in result.diagnostics:
        if d.code == "drilled-in-assembly":
            undrilled.setdefault(d.path, []).append(d.message)
    out = []
    for i, row in enumerate(rows):
        png = row.pop("png")
        if row.get("part") in undrilled:
            row = {**row, "notes": [*row.get("notes", ()), *undrilled[row["part"]]]}
        out.append({**row, **({"png": _b64(png)} if i == 0 and png is not None else {})})
    return {"drawings": out}


def _part_paths(root) -> list[str]:
    """The paths `render --part` and `export --part` take under `root`: each part (a pattern's instances
    included), and each part port's (an export of a part, or of a pattern's instances, A1)."""
    from aicad.core.part import Part, PartPattern, export_target
    from aicad.tree import part_state

    out = [root.path]

    def walk(part) -> None:
        _, children, ports, _ = part_state(part)
        for port in ports.values():
            target = export_target(port) if port.kind == "part" else None
            if isinstance(target, Part):
                out.append(str(port))
            elif isinstance(target, PartPattern):
                out.extend(f"{port}[{i}]" for i in range(len(target.instances)))
        for child in children.values():
            out.append(child.path)
            walk(child)

    walk(root)
    return list(dict.fromkeys(out))


def _part_hint(root, text, why: str | None) -> str:
    """What follows `--part`'s refusal of an unknown `text` (audit m18): why (when known), then the close matches
    among `_part_paths` (as `paths` matches a path relative to the root: with the root's name left out), else where
    paths start. A feature or a face is never suggested: `--part` refuses it."""
    import difflib

    paths, prefix, close = _part_paths(root), f"{root.path}.", []
    if isinstance(text, str):
        if not (text == root.path or text.startswith(prefix)):
            under = {p[len(prefix):]: p for p in paths if p.startswith(prefix)}
            close = [under[p] for p in difflib.get_close_matches(text, list(under), n=3, cutoff=0.6)]
        close = close or difflib.get_close_matches(text, paths, n=3, cutoff=0.6)
    hint = f" ({why})" if why else ""
    return hint + (f"; did you mean {', '.join(close)}?" if close else f"; paths start with '{root.path}'")


def catalog_item(item, profile) -> dict:
    """A catalog item as JSON-ready data, with the hole sizes to model
    under `profile`: a bolt's clearance hole per fit (`clearance()`), and
    `hole.clearance`'s, ISO 273 as drilled (`hole_clearance`), with the
    `[fits] hole` an FDM part adds (`hole_allowance`), an
    insert's hole, a bearing's housing bore per fit (`fit()`); a
    connector's sizes, its `values` `"typical"` or `"datasheet"` (M2d); a
    battery contact's maker, style, cell, sizes and source (those
    it has, a spring's reaches, a button's, a dual's pitch, a snap-on's
    panel); a wood screw's gauge, sizes, head, pilot holes, shank (clearance)
    holes per fit (`clearance()`) and source; a flat head's head,
    angle and source; a shaft's sizes and source; a panel part's thread, hole,
    flat, panel range, source and `what` it is (M6a); `import`, the
    name to import it by, when that is not its `name`."""
    from aicad.catalog import (Bearing, Bolt, Connector, Contact, Insert, PanelPart, Shaft, WoodScrew, clearance,
                               clearance_table, fit, import_name)

    if getattr(item, "bought_in", False):  # D1: a bought-in part, its dimensions sourced, the call that places it
        from aicad.library.catalogue_search import module_of
        from aicad.parts.data import check_reply_keys

        check_reply_keys(item)  # a dimension named like the reply's own keys would overwrite them
        out = {"kind": item.kind, "name": item.name, "module": module_of(item), "part": item.part}
        if item.import_name is not None:
            out["import"] = item.import_name
        out.update({k: _plain(v) for k, v in item.values().items()})
        out.update(item.extra())
        if isinstance(item, Bearing):
            out["fit"] = {mode: _plain(fit(item, mode, profile)) for mode in profile.fits}
        out["values"] = "typical" if item.typical else "datasheet"
        out["source"] = item.source_text
        return out
    out = {"kind": item.kind, "name": item.name}
    imported = import_name(item)
    if imported is not None and imported != item.name:  # the bolt "6-32" is UNC6_32 in Python
        out["import"] = imported
    if isinstance(item, Bolt):
        out.update({k: _plain(getattr(item, k)) for k in ("d", "head_d", "head_h", "nut_af", "nut_h")
                    if getattr(item, k) is not None})
        if item.head != "socket":  # M6a: a flat head says so; a socket head's line is as before
            out["head"] = item.head
            out["head_angle"] = _plain(item.head_angle)
            if item.source is not None:
                out["source"] = item.source
        if item.standard is not None:  # the fasteners spec: the standard it is made to, its drive and stock lengths
            out["standard"] = item.standard
            out["designation"] = screw_designation(item)
            if item.drive is not None:
                out["drive"] = item.drive
            if item.lengths:
                out["lengths"] = ", ".join(f"{v:g}" for v in item.lengths) + "mm"
            out["source"] = item.source
        out["clearance"] = {f: _plain(clearance(item, f, profile)) for f in (clearance_table(item) or {})}
        # hole.clearance's sizes, ISO 273 as drilled, and what FDM adds to them
        out["hole_clearance"] = {f: _plain(d) for f, d in (clearance_table(item) or {}).items()}
        out["hole_allowance"] = _plain(profile.hole_allowance)
    elif isinstance(item, Insert):
        out.update({"bolt": item.bolt.name, "hole_d": _plain(item.hole_d), "depth": _plain(item.depth)})
    elif isinstance(item, Bearing):
        out.update({k: _plain(getattr(item, k)) for k in ("bore", "od", "width")})
        out["fit"] = {mode: _plain(fit(item, mode, profile)) for mode in profile.fits}
    elif isinstance(item, Connector):
        out.update({k: _plain(getattr(item, k)) for k in ("socket_w", "socket_h", "tip_w", "tip_h", "tip_length",
                                                          "overmold_w", "overmold_h", "overmold_length", "max_recess")})
        out["values"] = "typical" if item.typical else "datasheet"
    elif isinstance(item, Contact):
        out.update({k: getattr(item, k) for k in ("maker", "style", "cell")})
        out.update({k: _plain(getattr(item, k)) for k in ("spring_free", "spring_working", "button_reach", "pitch",
                                                          "width", "height", "panel_min", "panel_max", "layout")
                    if getattr(item, k) is not None})
        if item.mate is not None:
            out["mate"] = item.mate
        out["source"] = item.source
    elif isinstance(item, WoodScrew):
        out.update({"gauge": item.gauge, "head": item.head})
        out.update({k: _plain(getattr(item, k)) for k in ("d", "root_d", "head_d", "head_h", "head_angle",
                                                          "pilot_softwood", "pilot_hardwood")
                    if getattr(item, k) is not None})
        out["clearance"] = {f: _plain(clearance(item, f, profile)) for f in (clearance_table(item) or {})}
        out["source"] = item.source
    elif isinstance(item, Shaft):
        out.update({k: _plain(getattr(item, k)) for k in ("d", "flat", "length") if getattr(item, k) is not None})
        out["source"] = item.source
    elif isinstance(item, PanelPart):
        if item.what is not None:
            out["what"] = item.what
        if item.thread is not None:
            out["thread"] = item.thread
        out.update({k: _plain(getattr(item, k)) for k in ("hole_d", "flat", "panel_min", "panel_max")
                    if getattr(item, k) is not None})
        out["source"] = item.source
    return out


def _catalog(params, cache) -> dict:
    """`aicad catalog QUERY`: the items `lookup` finds, the fits their holes include and the cards the query names;
    a miss adds `"nearest"` (the close kinds and names) and `"not_yet"` (a common ask aicad has no part for, or
    null: `aicad.library.lookup_kinds`). No query (null or blank): `"kinds"`, each with its count and a query to try."""
    from aicad.library.catalogue_search import lookup
    from aicad.library.lookup_kinds import kinds, nearest, not_yet
    from aicad.cards import find_cards
    from aicad import library
    from aicad.library.builtin import is_row

    start = Path(params["root"] or os.getcwd())
    profile = find_profile(start)
    toml = find_root(start) / "project.toml"
    # M2d Task 8 (friction 74): which [fits] allowances the hole sizes include, and from where
    fits = {"from": str(toml) if toml.is_file() else "defaults",
            **{mode: _plain(value) for mode, value in profile.fits.items()},
            "custom": profile.fits != Profile().fits}
    query = params["query"]
    origin = params.get("origin")
    if origin is not None and origin not in library.ORIGINS:
        raise library.LibraryError(f"origin is one of {', '.join(library.ORIGINS)}, got {origin!r}")
    if params.get("manage") is not None:  # a change to the project's remote catalogs (aicad.library.installs)
        return {"query": None, "items": [], "fits": fits, "cards": [],
                "manage": library.installs.manage(library.project_root(start), params["manage"])}
    if params.get("show"):  # the parts catalog: one entry, with its params and the line that uses it
        return {"query": query, "items": [], "fits": fits, "cards": [],
                "entry": library.find(params["show"], start).to_dict()}
    if params.get("sources") or query is None or not query.strip():
        counts = [{"name": s.name, "origin": s.origin, "summary": s.summary, "count": len(list(s.entries(start)))}
                  for s in library.sources()]
        if params.get("sources"):
            return {"query": None, "items": [], "fits": fits, "cards": [], "sources": counts}
    if query is None or not query.strip():  # quick fix 8: the kinds, each with a query to try
        return {"query": None, "items": [], "fits": fits, "cards": [], "kinds": kinds(), "sources": counts}
    # the spec cards whose name, title or keywords match, so a lookup by a standard's name finds its card
    cards = [{"name": c.name, "title": c.title} for c in find_cards(query)]
    items = [catalog_item(item, profile) for item in lookup(query)] if origin in (None, "builtin") else []
    # the parts catalog (aicad.library): the part classes aicad, its kits and the project define, and the kits' rows;
    # the catalogue's own rows are `items`, found by lookup's rules
    parts = [e.to_dict() for e in library.search(query, start, origin=origin)
             if not is_row(e)]
    out = {"query": query, "items": items, "fits": fits, "cards": cards, "parts": parts}
    if not out["items"] and origin in (None, "builtin"):  # quick fix 8: a miss leads on (a row query)
        out.update(nearest=nearest(query), not_yet=not_yet(query))
    return out


def _card(params, cache) -> dict:
    """`aicad card`: `{"cards": [entry]}`, the index (`aicad.cards.card_entry`), with `"broken": [{"name",
    "error"}]` when a card module does not import (the others still listed), or with `name`, `{"card": ...}`
    (`aicad.cards.card_data`). A name no card has is `unknown-card`, naming the close matches; a broken one's is
    `bad-card`."""
    from aicad.cards import broken_modules, card_data, card_entry, card_index, get_card

    if params["name"] is None:
        out = {"cards": [card_entry(c) for c in card_index()]}
        broken = broken_modules()
        if broken:
            out["broken"] = [{"name": name, "error": why} for name, why in broken.items()]
        return out
    return {"card": card_data(get_card(params["name"]))}


def _test(params, cache) -> dict:
    return run_tests(params["dir"], cache=cache, debug=params["debug"], determinism=params["determinism"],
                     checks=params["checks"], only=params["only"], skip=params["skip"], level=params["level"])


def use_cache_of(cache, root: Path) -> None:
    """Point `cache`'s disk store at `root`'s project cache: only a project
    (a root holding project.toml) gets one, never an `.aicad/` next to
    loose files (the worker does this for each request's root), capped at
    its `[cache] max_size` (M6c). What was stored to the old store is
    accounted to it first (`BuildCache.after_build`)."""

    project = (root / PROJECT_FILE).is_file()
    new = root / ".aicad" / "cache" if project else None
    if new != cache.dir:
        cache.after_build()
    cache.dir = new
    cache.max_size = cache_max_size(root) if project else None


COMPARE_SIZE = (600, 450)  # px, each option's iso render on the comparison sheet


def _compare(params, cache) -> dict:
    """`aicad compare`: build each option (`aicad.compare`:
    a name, a file and its overrides), one after another through `cache`
    (each in its own project's disk cache), measure its box and mass
    (`bbox(<root>)`, `mass(<root>)`) and render its iso view, every view at
    one scale (`render(fit=...)`, the largest size along each axis of any
    option); then write the sheet to `<out>/compare/` (`out` defaults to
    the first option's `<root>/out`): each render as `<name>-iso.png`, the
    renders side by side as `compare.png` (`aicad.kernel.compare_sheet`)
    and the table and differences as `compare.md`.

    A failed build is a row (`status` `"FAILED"`, its `errors`, and no
    render when it made no geometry), never the command's failure. Too few
    options, or a malformed one, is `bad-request` before anything builds; a
    file that cannot be written, `export-failed`. Output: `{"options":
    [row], "differences": [line], "difference_kinds": [kind], "sheet":
    <path of compare.png>, "png": <it, base64>}` (a row as `aicad.compare`
    describes it; every difference, each with its kind, which the text
    caps per kind; a failed option is left out of the differences). `on_test_file`,
    when set, is called with the option's file as each option starts its
    build and its render, so the CLI's time limit bounds each one."""
    from aicad.cache import BuildCache
    from aicad.compare import difference_groups, numbers, options_from, overrides_of, sheet_markdown
    from aicad.kernel.compare_sheet import compose
    from aicad.project import build_file, resolve_target

    options = options_from(params["options"])
    cache = cache if cache is not None else BuildCache(None)
    hook = on_test_file.get()
    builds = []
    for option in options:
        if hook is not None:
            hook(option.file)
        target, root = resolve_target(option.file, params["root"])
        use_cache_of(cache, root)
        result = build_file(target, overrides=overrides_of(option) or None, root=root, cache=cache,
                            debug=params["debug"])
        builds.append((option, target, result, *_measured(result)))
    first_root = resolve_target(options[0].file, params["root"])[1]
    out_dir = (Path(params["out"]).resolve() if params["out"] else first_root / "out") / "compare"
    sizes = [size for *_, size, _ in builds if size]
    fit = [max(s[axis]["value"] for s in sizes) for axis in range(3)] if sizes else None
    rows, trees, figures, images, files = [], {}, {}, [], set()
    for option, target, result, size, mass in builds:
        if hook is not None:
            hook(option.file)
        path = _compare_render(result, _file_name(option.name, files), out_dir, fit)
        data = result.to_dict()
        figures[option.name] = numbers({"result": data, "size": size, "mass": mass})
        errors = [{"code": d["code"], "path": d["path"], "message": d["message"]} for d in data["diagnostics"]
                  if d["level"] == ERROR and d["suppressed_reason"] is None]
        # one that did not build (an error) is a row, not a design to compare: its tree and numbers stay out of
        # the differences; one whose checks fail built, and compares
        trees[option.name] = data["tree"] if not errors and result.built is not None else None
        rows.append({"name": option.name, "file": option.file, "overrides": list(option.overrides),
                     "target": target, "status": "ok" if result.ok else "FAILED", **figures[option.name],
                     "errors": errors, "render": str(path) if path is not None else None})
        images.append((option.name, path))
    groups = difference_groups(trees, {k: v for k, v in figures.items() if trees.get(k) is not None})
    lines, kinds = [line for _, line in groups], [kind for kind, _ in groups]
    sheet = out_dir / "compare.png"
    try:
        compose(images, sheet)
        (out_dir / "compare.md").write_text(sheet_markdown(rows, lines, sheet.name, kinds), encoding="utf-8")
        png = sheet.read_bytes()
    except OSError as err:
        raise AicadError(f"{out_dir}: cannot write the comparison sheet ({err.strerror or err})",
                         code="export-failed") from None
    return {"options": rows, "differences": lines, "difference_kinds": kinds, "sheet": str(sheet),
            "png": _b64(png)}


def _file_name(name: str, taken: set) -> str:
    """An option's name as a file name: anything but letters, digits, `_`,
    `.` and `-` becomes `_`; a clash gets `-2`, `-3`, ..., compared without
    case (`Thick` and `thick` are one file on a case-insensitive disk)."""
    import re

    base = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip(".") or "option"
    out, n = base, 1
    while out.lower() in taken:
        n += 1
        out = f"{base}-{n}"
    taken.add(out.lower())
    return out


def _measured(result) -> tuple[list | None, dict | None]:
    """`(size, mass)` of a build's root (`bbox(<root>).size`, three
    quantities in mm, and `mass(<root>)` in g), each None when the build
    has no geometry to measure."""
    if result.built is None or result.tree is None:
        return None, None
    from aicad.kernel.measure_expr import measure

    root, out = result.tree["path"], []
    for expr in (f"bbox({root})", f"mass({root})"):
        try:
            out.append(measure(result, expr)["value"])
        except AicadError as err:
            if err.code in INTERNAL:
                raise
            out.append(None)
    size, mass = out
    return (size["size"] if size else None), mass


def _compare_render(result, name: str, out_dir: Path, fit) -> Path | None:
    """An option's iso render at the sheet's scale, written to
    `<out_dir>/<name>-iso.png`; None when its build has nothing to render."""
    if result.built is None:
        return None
    from aicad.kernel.render import render

    try:
        (view,) = render(result, views=["iso"], size=COMPARE_SIZE, fit=fit)
    except AicadError as err:
        if err.code in INTERNAL:
            raise
        return None
    path = out_dir / f"{name}-iso.png"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_bytes(view.png)
    except OSError as err:
        raise AicadError(f"{path}: cannot write the render ({err.strerror or err})", code="export-failed") from None
    return path


def _ping(params, cache) -> dict:
    return {"pong": True, "pid": os.getpid()}


def run_tests(directory: str | os.PathLike, *, cache=None, debug: bool = False, determinism: bool = False,
              checks: bool = False, only=None, skip=None, level="fast") -> dict:
    """Build the main part of every `parts/*.py` under `directory` (the
    project root; `__init__.py` left out), in name order:

    `{"root", "ok", "parts": [{"target", "file", "ok", "result", "text",
    "determinism"?}], "skipped": [target]}`. A file that defines no part
    (a helper module: its only diagnostic is `no-part`) is skipped; any
    other loading error, `ambiguous-part` included, is that file's failed
    result. `ok` is True when every part built with no unsuppressed error
    and no failed check. With `determinism`, each part that built is
    checked with `aicad.determinism.check_determinism` too and
    `determinism` lists what it found (a finding fails the part). With
    `checks`, each entry's `text` lists the passing checks too (L1).
    A `directory` without a `parts/` directory is a `bad-target` error.

    `only` and `skip` (`aicad test --only`, `--skip`) build each file
    running only the checks they keep (`aicad.build`): each build is
    partial, and so is the test, whose `ok` is then false and which adds
    `"partial": {"only", "skip", "run", "of", "passed"}` (the files' counts
    summed; `passed` whether every file passed what ran). A prefix that
    starts no check's name in this file is kept; one that starts none in any
    file is refused once every file is built (`unknown-check`, an error
    listing the prefixes their names start with), unless a file failed
    before its checks were named.

    `level` (`aicad test --level`, check levels) builds each file at that
    level; the reply's `"level"` says it."""
    from aicad.checks import CheckFilter
    from aicad.project import build_file

    chosen = CheckFilter.of(only, skip)
    directory = Path(directory).resolve()
    parts_dir = directory / "parts"
    if not parts_dir.is_dir():
        raise AicadError(f"{directory}: no parts/ directory to test", code="bad-target")
    entries, skipped, partials = [], [], []
    for file in sorted(p for p in parts_dir.glob("*.py") if p.name != "__init__.py"):
        target = file.relative_to(directory).as_posix()
        hook = on_test_file.get()
        if hook is not None:
            hook(target)
        result = build_file(target, root=directory, cache=cache, debug=debug, only=only, skip=skip,
                            refuse_unknown=False, level=level)
        if [d.code for d in result.diagnostics] == ["no-part"]:
            skipped.append(target)
            continue
        partials.append(result.partial)
        entry = {"target": target, "file": str(file), "ok": result.ok, "result": result.to_dict(),
                 "text": format_result(result, root=directory, passed=checks)}
        if determinism and result.built is not None:
            from aicad.determinism import check_determinism

            found = check_determinism(target, root=directory)
            entry["determinism"] = [d.to_dict() for d in found]
            entry["ok"] = entry["ok"] and not any(d.level == ERROR for d in found)
        entries.append(entry)
    out = {"root": str(directory), "ok": all(e["ok"] for e in entries), "parts": entries, "skipped": skipped,
           "level": str(level)}
    if chosen is None:
        return out
    if partials and all(p is not None for p in partials):  # every file's checks named: a prefix none has is refused
        refused = chosen.refusal([n for p in partials for n in p.names], "the part files in parts/",
                                 [f for p in partials for f in p.functions])
        if refused is not None:
            raise AicadError(refused, code="unknown-check")
    run = sum(p.run for p in partials if p is not None)
    of = sum(p.of for p in partials if p is not None)
    passed = all(_passed(e) for e in entries)
    return {**out, "ok": False, "partial": {"only": list(chosen.only), "skip": list(chosen.skip), "run": run,
                                             "of": of, "passed": passed}}


def _passed(entry: dict) -> bool:
    """Whether a test entry passed what ran: ok, or a partial build that passed with no determinism finding."""
    return entry["ok"] or bool((entry["result"].get("partial") or {}).get("passed") and not entry.get("determinism"))


# --- the table --------------------------------------------------------------------------------------

SIZE = Param(_size, "must be [width, height] in whole pixels", default=[800, 600])

POSE = Param(_optional(lambda v: _string(v) and bool(v.strip())), "must be a pose a check names (landing_pad), motion "
             "ports' values (fold=90deg,x.travel=20mm), or null")


def _unposed(params, *others) -> str | None:
    """Why a request with a `pose` is refused: one of `others` is given too, which reads the model as built."""
    given = [k for k in others if params[k]] if params["pose"] is not None else ()
    return f"takes a 'pose' or {given[0]!r}, not both" if given else None


ACTIONS: dict[str, ActionSpec] = {
    "build": ActionSpec(_build, {**BUILD_PARAMS, "checks": BOOL, "only": PREFIXES, "skip": PREFIXES,
                                 "fail_fast": BOOL, "on": PATHS, "level": LEVEL}, needs_build=True),
    "test": ActionSpec(_test, {"dir": REQUIRED_STRING, "debug": BOOL, "determinism": BOOL, "checks": BOOL,
                           "only": PREFIXES, "skip": PREFIXES, "level": TEST_LEVEL}, needs_build=False),
    "inspect": ActionSpec(_inspect, {**BUILD_PARAMS, "path": Param(
        _optional(lambda v: _string(v) or (isinstance(v, list) and bool(v) and all(isinstance(p, str) for p in v))),
        "must be a string, a non-empty list of strings or null"), "checks": CHECKS, "level": READ_LEVEL,
        # M6c §2: the levels of parts below the path (0: the node alone), and what each part lists
        "depth": _whole(0),
        "kinds": Param(_optional(lambda v: isinstance(v, list) and bool(v) and all(k in INSPECT_KINDS for k in v)),
                       "must be a non-empty list of part, feature, port, param, or null")}, needs_build=True),
    "measure": ActionSpec(_measure, {**BUILD_PARAMS, "expr": Param(
        _optional(lambda v: _string(v) or (isinstance(v, list) and bool(v) and all(isinstance(e, str) for e in v))),
        "must be a string, a non-empty list of strings or null"),
        # W2 (#63.3): a motion port's path (several comma-separated) whose sweep's pairs are listed, in place of expr
        "clearances": Param(_optional(lambda v: _string(v) and bool(v.strip())),
                            "must be a motion port's path (cycle, x.travel), several comma-separated, or null"),
        "all": BOOL, "pose": POSE, "checks": CHECKS, "level": READ_LEVEL}, needs_build=True, refuse=lambda p: (
            "needs an 'expr' string (or 'clearances', a motion port's path)" if p["expr"] is None and
            p["clearances"] is None else "takes an 'expr' or 'clearances', not both" if p["expr"] is not None and
            p["clearances"] is not None else "takes 'all' with 'clearances' only" if p["all"] and
            p["clearances"] is None else _unposed(p, "clearances"))),
    "query": ActionSpec(_query, {
        **BUILD_PARAMS, "selector": REQUIRED_STRING, "render": BOOL,
        "view": Param(_string, "must be a view name", default="iso"), "size": SIZE, "checks": CHECKS,
        "level": READ_LEVEL,
    }, needs_build=True),
    "render": ActionSpec(_render, {
        **BUILD_PARAMS, "part": STRING_OR_NULL,
        "views": Param(_strings, "must be a view name or a list of them", default=["iso", "front", "top"]),
        "size": SIZE,
        "highlight": Param(_optional(_strings), "must be a path, \"diagnostics\", a list of paths, "
                          "[\"diagnostics\"] alone, or null"),
        "labels": BOOL,
        "section": Param(_optional(lambda v: isinstance(v, dict)), "must be an object or null"),
        "print_pose": BOOL,
        "explode": Param(_optional(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)),
                         "must be a number >= 0 (the factor) or null"),
        "explode_depth": Param(_optional(_int), "must be a whole number >= 1 or null"),
        "steps": BOOL,
        "show_flexible": BOOL,
        "animate": Param(_optional(_string), "must be a motion port's path (fold, x.travel), several "
                         "comma-separated, or null"),
        "frames": _whole(MIN_FRAMES, MAX_FRAMES),
        "field": Param(_optional(_string), "must be a field's name (stress, deflection) or null"),
        "ghost": Param(_optional(lambda v: isinstance(v, list) and bool(v) and all(_string(x) for x in v)),
                       "must be a list of part paths or null"),
        "format": Param(_optional(_string), "must be an animation format (gif, webp, mp4, webm) or null"),
        "camera": Param(_optional(_string), "must be \"orbit\", views to move between (iso,front,top), or null"),
        "pose": POSE, "checks": CHECKS, "level": READ_LEVEL,
    }, needs_build=True, refuse=lambda p: _unposed(p, "explode", "print_pose", "animate", "camera", "field")),
    "export": ActionSpec(_export, {
        **BUILD_PARAMS, "format": REQUIRED_STRING, "part": STRING_OR_NULL, "out_dir": STRING_OR_NULL,
        "each": BOOL, "pose": POSE, "checks": CHECKS, "level": READ_LEVEL, "fail_fast": BOOL,
    }, needs_build=True, refuse=lambda p: _unposed(p, "each") or (
        "takes a 'pose' for stl, 3mf and step only" if p["pose"] is not None and
        p["format"].lower() not in ("stl", "3mf", "step") else None)),
    "drawing": ActionSpec(_drawing, {
        **BUILD_PARAMS, "part": STRING_OR_NULL, "sheet": STRING_OR_NULL,
        "scale": Param(_optional(lambda v: _string(v) or (isinstance(v, (int, float)) and not isinstance(v, bool))),
                       "must be an ISO 5455 scale (\"1:2\", or a number: 0.5) or null"),
        "views": Param(_optional(lambda v: isinstance(v, list) and bool(v) and all(isinstance(x, str) for x in v)),
                       "must be a non-empty list of view names or null"),
        "sections": Param(_optional(lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v)),
                          "must be a list of {\"label\", \"plane\", \"at\", \"view\"?} or null", default=[]),
        "details": Param(_optional(lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v)),
                         "must be a list of {\"label\", \"around\", \"radius\", \"scale\", \"view\"?} or null",
                         default=[]),
        "formats": Param(_optional(lambda v: isinstance(v, list) and bool(v) and all(isinstance(x, str) for x in v)),
                         "must be a non-empty list of svg, pdf, png, dxf or null"),
        "out_dir": STRING_OR_NULL,
        "width": Param(_optional(lambda v: _int(v) and 200 <= v <= 8000), "must be whole pixels, 200 to 8000, or null"),
        "assembly": Param(_optional(lambda v: isinstance(v, bool) or _string(v)),
                          "must be true (the root's assembly drawing), a node's path, false or null"),
        "wiring": Param(_optional(lambda v: isinstance(v, bool)), "must be true (the wiring diagram), false or null"),
        "checks": CHECKS, "level": READ_LEVEL,
    }, needs_build=True),
    "catalog": ActionSpec(_catalog, {"query": STRING_OR_NULL, "root": STRING_OR_NULL, "origin": STRING_OR_NULL,
                                     "show": STRING_OR_NULL, "sources": BOOL,
                                     "manage": Param(_optional(lambda v: isinstance(v, dict)), "must be an object "
                                                     "with an op, or null")}, needs_build=False),
    "card": ActionSpec(_card, {"name": STRING_OR_NULL}, needs_build=False),
    "compare": ActionSpec(_compare, {
        "options": Param(lambda v: isinstance(v, list), "list (of {\"name\", \"file\", \"overrides\"})",
                         required=True),
        "root": STRING_OR_NULL, "out": STRING_OR_NULL, "debug": BOOL,
    }, needs_build=False),
    "ping": ActionSpec(_ping, {}, needs_build=False, flat=True),
}
