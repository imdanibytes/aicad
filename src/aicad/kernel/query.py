"""`query(result, selector)` (plan 1d Task 5): which faces a selector
picks, so the AI can see what a path names or find a face by its geometry.

A selector is either

- a dotted path (`aicad.paths`): a face ref (derived refs included:
  `rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]`) or a
  port gives its faces; a feature, every face carrying one of its tags; a
  part, every face of its subtree. Full, or relative to the root; or
- `faces(<part path>, filter, ...)`: the faces of that part's subtree (its
  own body, then its children's, as placed) that pass every filter:
  - `type=plane|cylinder|cone|sphere|torus|bezier|bspline|revolution|extrusion|offset|other`
  - `normal=+x|-x|+y|-y|+z|-z|<x,y,z>`: planar faces whose outward normal
    is within 1e-6 of that direction (any length; `(x,y,z)` and `[x,y,z]`
    read too)
  - `tag=<glob>`: a face with a tag the whole glob matches. Tags are
    paths (`rig.plate.sink.faces`), so a glob matches feature names, not
    op names: `tag=*chamfer*` finds a Chamfer only if it is named so. Only `*` (any
    run of characters) and `?` (one character) are wildcards; everything
    else, brackets, commas and spaces included, is literal, so a derived tag
    pasted from a reply matches itself and `rig.plate.edge.face[*]` matches
    that fillet's derived tags. An unbalanced bracket in a value is literal
    too (`tag=*[rig.plate.base.front*`)
  - then, in the order given, `largest` / `smallest` (by area) or
    `near=<x,y,z>` (by distance to that point, mm) keep the best face, and
    any within 1e-6 of it (ties are kept). `largest` and `smallest` exclude
    each other.

The selector is read by a small tokenizer, never evaluated. The reply is
`{"selector", "faces": [{"part", "index", "tags", "type", "area", "center",
"normal"?}], "note"?, "png"?}`: faces in tree order (by distance for `near`),
`index` the face's position in its part body's `faces_of()` (as placed),
`tags` every tag on it (sorted), `area` and `center` quantities, `normal`
the outward unit normal of a planar face. With `render=True`, `png` is a
render (`aicad.kernel.render`, one `view`) of the whole tree with the
matched faces in red. A face ref that resolves to no faces adds a `note`
saying why (`Built.no_face_message`: what consumed it, and for a face
fused away on placement, which role was probably meant).

A user mistake is never raised: the reply is `{"selector", "error": {"code",
"message"}}` with code `bad-query` (a malformed selector or filter),
`unknown-path`, `needs-body` (the build failed, or the part has no body) or
the code of the reference error behind a face ref that did not resolve.
Only an aicad bug raises."""
import math
import re

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_SurfaceType as S
from OCP.gp import gp_Pnt

from aicad.core.datums import Datum, DatumPattern, DatumRef, Origin
from aicad.core.features import Draft
from aicad.core.graph import Feature, FeatureInstance, Ref
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.units import Quantity
from aicad.diagnostics import INTERNAL
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import FaceKey, area, faces_of, is_planar, plane_normal, surface_props
from aicad.kernel.frames import face_frame
from aicad.kernel.grow.check import how_of as grown_detail  # noqa: F401  (inspect's `grown`, `actions._geometry`)
from aicad.paths import _derived_roles, resolve_from_root
from aicad.refs.faceset import FaceSet, SelectorError, UnknownReferenceError
from aicad.refs.tags import Tag, most_specific
from aicad.step_file import StepFile
from aicad.kernel.common import find_node

BAD_QUERY_CODE = "bad-query"
TOL = 1e-6  # unit-normal components, mm and mm2: closer than this agree

TYPES = {
    S.GeomAbs_Plane: "plane", S.GeomAbs_Cylinder: "cylinder", S.GeomAbs_Cone: "cone",
    S.GeomAbs_Sphere: "sphere", S.GeomAbs_Torus: "torus", S.GeomAbs_BezierSurface: "bezier",
    S.GeomAbs_BSplineSurface: "bspline", S.GeomAbs_SurfaceOfRevolution: "revolution",
    S.GeomAbs_SurfaceOfExtrusion: "extrusion", S.GeomAbs_OffsetSurface: "offset",
    S.GeomAbs_OtherSurface: "other",
}
AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
FILTERS = ("type", "normal", "tag")  # key=value, all must pass
PICKERS = ("largest", "smallest", "near")  # keep the best, in the order given
FLAGS = ("largest", "smallest")  # take no value

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_VECTOR = re.compile(rf"[<(\[]\s*({_NUMBER})\s*,\s*({_NUMBER})\s*,\s*({_NUMBER})\s*[>)\]]")
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_CLOSE = {"(": ")", "[": "]", "<": ">"}


class BadQuery(AicadError):
    code = BAD_QUERY_CODE


# --- paths ------------------------------------------------------------------------------------------------


def resolve_path(built: Built, text: str) -> tuple[str, object]:
    """`(full path, the part, feature, ref or port)` of `text`: a full path
    under the build's root, else one relative to the root."""
    return resolve_from_root(built.part, text)


def part_node(built: Built, part, code: str = "bad-export-args") -> Built:
    """The evaluated subtree of `part` (a `Part`, or its path); an error
    with `code` when the path names something else."""
    if isinstance(part, Part):
        name, found = part.path, part
    else:
        name, found = resolve_path(built, part)
        if isinstance(found, Port) and found.kind == "motion":  # R1 carry-over 18: name the part, as --highlight
            raise AicadError(f"{name}: is a motion (a slide or a swing), not a part: {_moved(found)}", code=code)
        found = export_target(found)  # A1: a part port stands for the part it exports
    node = find_node(built, found) if isinstance(found, Part) else None
    if node is None:
        hint = f" (one instance, as in {name}[0])" if isinstance(found, PartPattern) else ""
        raise AicadError(f"{name}: is {_what(found)}, not a part of this build; give a part's path{hint}", code=code)
    return node


def part_nodes(built: Built, part, code: str = "bad-export-args") -> list[Built]:
    """`part_node`, except that a whole part pattern (`bookshelf.posts`)
    gives every instance's subtree, in index order."""
    found = part if isinstance(part, (Part, PartPattern)) else export_target(resolve_path(built, part)[1])
    if isinstance(found, PartPattern):
        return [part_node(built, instance, code) for instance in found.instances]
    return [part_node(built, part, code)]


def _moved(port: Port) -> str:
    """The fix for a motion port given where a part is wanted: the part its slide or swing moves, as
    `render --highlight` names it."""
    moved = getattr(export_target(port), "part", None)
    return f"give the part it moves, {moved.path}" if isinstance(moved, Part) else "give a part it moves"


def _what(found) -> str:
    """What `found` is, in the words of the DSL (never a class name)."""
    if isinstance(found, Part):
        return "a part outside this build"
    if isinstance(found, PartPattern):
        return "a part pattern"
    if isinstance(found, Origin):
        return "a datum (the origin)"
    if isinstance(found, DatumPattern):
        return "a datum pattern"
    if isinstance(found, (Datum, DatumRef)):
        return "a datum"
    if isinstance(found, FeatureInstance):
        return "one instance of a feature pattern"
    if isinstance(found, Feature):
        return "a feature"
    if isinstance(found, Port):
        return "a port"
    if isinstance(found, Ref):
        return "a face reference"
    return "something other than a part"


# --- the selector -----------------------------------------------------------------------------------------


def _value_end(text: str, i: int) -> int:
    """The end of a filter value starting at `text[i]`: the first `,` or
    `)` outside brackets; when the brackets never balance (a literal `[` in
    a tag glob), the first `,` or `)` at all."""
    start, stack = i, []
    while i < len(text):
        ch = text[i]
        if ch in _CLOSE:
            stack.append(_CLOSE[ch])
        elif stack and ch == stack[-1]:
            stack.pop()
        elif not stack and ch in ",)":
            return i
        i += 1
    if stack:
        return next((j for j in range(start, len(text)) if text[j] in ",)"), len(text))
    return i


def _glob(pattern: str) -> re.Pattern:
    """`pattern` as a regex: `*` and `?` are wildcards, all else literal."""
    return re.compile(re.escape(pattern).replace(r"\*", ".*").replace(r"\?", "."), re.DOTALL)


def parse_selector(selector: str) -> tuple[str, str, list[tuple[str, str | None]]]:
    """`("path", path, [])` or `("faces", part path, [(key, value or None)])`."""
    if not isinstance(selector, str):
        raise BadQuery(f"a selector is a string, got {type(selector).__name__}")
    text = selector.strip()
    if not text:
        raise BadQuery("empty selector: give a path (rig.plate.base.top) or faces(<part path>, filters...)")
    match = re.match(r"faces\s*\(", text)
    if match is None:
        return "path", text, []
    i = match.end()
    end = _value_end(text, i)
    path = text[i:end].strip()
    if not path:
        raise BadQuery(f"faces(): expected a part path at character {i + 1}")
    args: list[tuple[str, str | None]] = []
    i = end
    while True:
        if i >= len(text):
            raise BadQuery(f"faces(): expected ',' or ')' at character {i + 1}")
        if text[i] == ")":
            i += 1
            break
        i += 1  # the ','
        end = _value_end(text, i)
        arg = text[i:end].strip()
        key, eq, value = arg.partition("=")
        key = key.strip()
        if not _KEY.fullmatch(key):
            raise BadQuery(f"faces(): expected a filter name at character {i + 1}, got {arg!r}")
        args.append((key, value.strip() if eq else None))
        i = end
    if text[i:].strip():
        raise BadQuery(f"unexpected {text[i:].strip()!r} after faces(...)")
    return "faces", path, args


def _vector(key: str, value: str) -> tuple[float, float, float]:
    match = _VECTOR.fullmatch(value)
    if match is None:
        raise BadQuery(f"{key}={value}: expected 3 numbers, like <0, 0, 1>")
    return tuple(float(v) for v in match.groups())


def _direction(value: str) -> tuple[float, float, float]:
    if value.lower() in AXES:
        return AXES[value.lower()]
    if value[:1] not in _CLOSE:
        raise BadQuery(f"normal={value}: expected one of {', '.join(AXES)} or a direction <x,y,z>")
    v = _vector("normal", value)
    length = math.sqrt(sum(c * c for c in v))
    if length == 0:
        raise BadQuery(f"normal={value}: a direction cannot be zero")
    return tuple(c / length for c in v)


def _checked(args):
    """`args` validated: `[(key, parsed value)]`."""
    seen, out = set(), []
    for key, value in args:
        if key not in FILTERS + PICKERS:
            raise BadQuery(f"faces(): unknown filter {key}; use {', '.join(FILTERS + PICKERS)}")
        if key in seen:
            raise BadQuery(f"faces(): {key} given twice")
        seen.add(key)
        if key in FLAGS:
            if value is not None:
                raise BadQuery(f"faces(): {key} takes no value")
        elif not value:
            raise BadQuery(f"faces(): {key} needs a value ({key}=...)")
        elif key == "type" and value not in TYPES.values():
            raise BadQuery(f"type={value}: use one of {', '.join(TYPES.values())}")
        elif key == "normal":
            value = _direction(value)
        elif key == "near":
            value = _vector(key, value)
        out.append((key, value))
    if {"largest", "smallest"} <= seen:
        raise BadQuery("faces(): largest and smallest exclude each other")
    return out


# --- faces ------------------------------------------------------------------------------------------------


class _Face:
    __slots__ = ("node", "index", "face", "tags")

    def __init__(self, node: Built, index: int, face, tags: list[str]):
        self.node, self.index, self.face, self.tags = node, index, face, tags


def _nodes(built: Built) -> list[Built]:
    """Every node of the subtree with a body, own first, in tree order."""
    own = [built] if built.body is not None else []
    return own + [n for child in built.children.values() for n in _nodes(child)]


def _faces(nodes, keep=lambda tags: True) -> list[_Face]:
    out = []
    for node in nodes:
        table = node.body.table.faces
        for i, face in enumerate(faces_of(node.body.shape)):
            tags = table.get(FaceKey(face), ())
            if keep(tags):
                out.append(_Face(node, i, face, sorted(str(t) for t in tags)))
    return out


def _datum_error(name: str) -> BadQuery:
    return BadQuery(f"{name} is a datum (a frame, no faces): inspect or measure it, or render it with highlight")


def _by_path(built: Built, text: str) -> list[_Face]:
    name, found = resolve_path(built, text)
    if isinstance(found, Port):
        if found.kind in ("datum", "frame"):
            raise _datum_error(name)
        found = found.ref  # a face port's face; a hole-pattern port's `Holes` feature
    if isinstance(found, (Datum, DatumRef)):
        raise _datum_error(name)
    if isinstance(found, Ref):
        owner = built.owner_of(found)
        try:
            keys = built.faces(found)
        except SelectorError as err:
            if err.no_face:  # as a plain role with no face: none, and a note says why
                return []
            raise
        wanted = [k.face for k in keys]
        return [f for f in _faces([owner]) if any(f.face.IsSame(w) for w in wanted)]
    if isinstance(found, PartPattern):  # every instance's faces
        return _faces([n for part in found.instances for n in _nodes(part_node(built, part, BAD_QUERY_CODE))])
    if isinstance(found, FeatureInstance):
        feature, index = found.feature, found.index
        return _faces(_nodes(built), lambda tags: any(t.feature is feature and t.index == index for t in tags))
    if isinstance(found, Feature):
        return _faces(_nodes(built), lambda tags: any(t.feature is found for t in tags))
    return _faces(_nodes(part_node(built, found, BAD_QUERY_CODE)))


def _no_face_note(built: Built, text: str) -> str | None:
    """Why the face ref (or face port) at path `text` has no face, if it is one."""
    name, found = resolve_path(built, text)
    if isinstance(found, Port):
        found = found.ref
    if not isinstance(found, Ref):
        return None
    try:
        built.faces(found)
    except SelectorError as err:
        if err.no_face:
            return err.message
    return built.no_face_message(found, name)


def _surface_type(face) -> str:
    return TYPES.get(BRepAdaptor_Surface(face).GetType(), "other")


def _distance(face, point) -> float:
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    dist = BRepExtrema_DistShapeShape(vertex, face)
    return dist.Value() if dist.IsDone() else math.inf


def _best(found: list[_Face], score) -> list[_Face]:
    """The faces scoring within TOL of the lowest, lowest first (stable)."""
    if not found:
        return found
    scored = sorted(((score(f), n, f) for n, f in enumerate(found)), key=lambda s: (s[0], s[1]))
    best = scored[0][0]
    return [f for s, _, f in scored if s <= best + TOL]


def _filter(found: list[_Face], args) -> list[_Face]:
    for key, value in args:
        if key == "type":
            found = [f for f in found if _surface_type(f.face) == value]
        elif key == "normal":
            found = [f for f in found if is_planar(f.face)
                     and all(abs(a - b) <= TOL for a, b in zip(plane_normal(f.face), value))]
        elif key == "tag":
            pattern = _glob(value)
            found = [f for f in found if any(pattern.fullmatch(t) for t in f.tags)]
    for key, value in args:
        if key == "largest":
            found = _best(found, lambda f: -area(f.face))
        elif key == "smallest":
            found = _best(found, lambda f: area(f.face))
        elif key == "near":
            found = _best(found, lambda f, p=value: _distance(f.face, p))
    return found


def _q(value: float, dim: str) -> dict:
    return Quantity(round(value, 9) + 0.0, dim).to_plain()


def _entry(f: _Face) -> dict:
    props = surface_props(f.face)  # exact on a freeform face
    centre = props.CentreOfMass()
    out = {
        "part": f.node.part.path,
        "index": f.index,
        "tags": f.tags,
        "type": _surface_type(f.face),
        "area": _q(props.Mass(), "area"),
        "center": [_q(c, "length") for c in (centre.X(), centre.Y(), centre.Z())],
    }
    if is_planar(f.face):
        out["normal"] = [round(c, 9) + 0.0 for c in plane_normal(f.face)]
    return out


# --- frames, for inspect ------------------------------------------------------------------------------


def _unit_list(v) -> list[float]:
    return [round(c, 9) + 0.0 for c in v]


def ref_detail(built: Built, ref: Ref) -> dict:
    """What `inspect` adds to a face ref: `{"faces": count}`, plus its
    `frame` `{"origin": [quantities], "n", "u", "v"}` when it has a nominal
    frame (however many faces it now is: the frame placements use) or is one
    planar face (that face's own frame); for several planar faces without
    one, `n` when they share a normal; `"curved": true` for curved faces;
    and for none (consumed, or never produced) a `note` saying why
    (`Built.no_face_message`). `{}` when the ref is not this build's."""
    try:
        owner = built.owner_of(ref)
        faces = built.faces(ref)
        role = built.selected(ref)
    except UnknownReferenceError:
        return {"faces": 0, "note": built.no_face_message(ref)}
    except SelectorError as err:
        return {"faces": 0, "note": err.message} if err.no_face else {"note": err.message}
    except AicadError:
        return {}
    out: dict = {"faces": len(faces)}
    if not faces:
        out["note"] = built.no_face_message(ref)
        return out
    shapes = [key.face for key in faces]
    if not all(is_planar(f) for f in shapes):
        out["curved"] = True
        return out
    frame = owner.body.frames.get(role.tag)
    if frame is None and len(shapes) == 1:
        frame = face_frame(shapes[0])
    if frame is not None:
        out["frame"] = {"origin": [_q(c, "length") for c in frame.origin], "n": _unit_list(frame.n),
                        "u": _unit_list(frame.u), "v": _unit_list(frame.v)}
    else:
        normals = [_unit_list(plane_normal(f)) for f in shapes]
        if all(all(abs(a - b) <= TOL for a, b in zip(n, normals[0])) for n in normals):
            out["n"] = normals[0]
    return out


def _ref_of(tag: Tag) -> Ref | None:
    """The DSL ref naming `tag` (sources converted too), or None when its
    derived role takes another number of sources than `tag` has (a shell's
    inner blend between two faces, which no path can name)."""
    if tag.source is None:
        return Ref(tag.feature, tag.role, key=tag.key, index=tag.index)
    sources = tag.source if isinstance(tag.source, tuple) else (tag.source,)
    if _derived_roles(tag.feature).get(tag.role) != len(sources):
        return None
    refs = [_ref_of(t) for t in sources]
    if any(r is None for r in refs):
        return None
    return Ref(tag.feature, tag.role, refs[0] if len(refs) == 1 else tuple(refs), key=tag.key, index=tag.index)


def _derived_refs(built: Built, feature: Feature) -> list[Ref]:
    """`feature`'s derived refs in the build (`shell.inner[...]`,
    `fillet.face[a, b]`, `split.below[...]`), consumed ones included, in
    the order of the roles they derive from (a split's `below` pieces
    first), then by path."""
    if not _derived_roles(feature):
        return []
    try:
        owner = built.owner_of(Ref(feature, type(feature).ROLES[0]))
    except AicadError:
        return []
    if owner.body is None:
        return []
    table = owner.body.table
    tags = {t for t in table.all_tags() | set(table.last_change) if t.feature is feature and t.source is not None}
    refs = [r for r in map(_ref_of, tags) if r is not None]
    roles = type(feature).ROLES  # a split's below pieces, then its above ones
    return sorted(refs, key=lambda r: (roles.index(r.role) if r.role in roles else len(roles), str(r)))


def _role_refs(feature: Feature, index: int | None) -> list[Ref]:
    """The role refs `inspect` lists for `feature` (of instance `index`, or
    every instance): a Box's or Cylinder's declared names (its aliases,
    which messages show), an operation's `start`, `end` and each keyed side
    (`side` of a circle), else its declared roles."""
    from aicad.core.features import Extrude, Loft, Revolve, Sweep
    from aicad.core.freeform import Skin

    if isinstance(feature, Skin):  # its caps, where an end is not a tip, and its side
        return [Ref(feature, role, index=index) for role in feature.role_names()]
    if isinstance(feature, StepFile):
        return [Ref(feature, role) for role in feature.ROLES] + [Ref(feature, "faces", key=k) for k in feature.points]
    if getattr(type(feature), "ALIASES", None) or not isinstance(feature, (Extrude, Revolve, Loft, Sweep)):
        return [Ref(feature, role, index=index) for role in type(feature).ROLES]
    keys = feature.keys if isinstance(feature, (Loft, Sweep)) else feature.sketch.keys
    sides = [Ref(feature, "side", key=k, index=index) for k in keys] or [
        Ref(feature, "side", index=index)]
    if isinstance(feature, Revolve) and feature.full:  # a whole turn has no start or end
        return sides
    if isinstance(feature, Sweep) and feature.along.closed:  # a ring
        return sides
    return [Ref(feature, "start", index=index), Ref(feature, "end", index=index), *sides]


def _role_name(ref: Ref) -> str:
    return ref.role if ref.key is None else f"{ref.role}[{ref.key}]"


def feature_faces(built: Built, feature: Feature, index: int | None = None) -> list[dict]:
    """Each of `feature`'s roles (of instance `index`, for a pattern), then
    its derived refs (a shell's `inner[...]`, a fillet's or chamfer's
    `face[a, b]`), as `{"role", "path", "faces", "n"?, "curved"?, "note"?}`:
    `n` the outward normal of its face (or faces, when they share a nominal
    frame or one normal); a role never produced has `faces` 0 and a `note`.
    An operation lists its keyed sides (`side[+u]`); a Box or Cylinder its
    declared names (the tree's `aliases` give the canonical ones). A
    draft's `faces` adds `each` (`_each_face`): each face and its current
    direction."""
    out = []
    derived = _derived_refs(built, feature) if index is None else []
    for ref in _role_refs(feature, index) + derived:
        detail = ref_detail(built, ref)
        if not detail or "faces" not in detail:
            continue
        entry = {"role": _role_name(ref), "path": str(ref), "faces": detail["faces"]}
        if "frame" in detail:
            entry["n"] = detail["frame"]["n"]
        for key in ("n", "curved", "note"):
            if key in detail:
                entry[key] = detail[key]
        if isinstance(feature, Draft) and detail["faces"]:
            entry["each"] = _each_face(built, ref)
        out.append(entry)
    return out


def _each_face(built: Built, ref: Ref) -> list[dict]:
    """`[{"path", "n"}]`: each face `ref` (a draft's `faces`) names, by the
    most specific tag it carries besides `ref`'s own feature's
    (`post.split.below[post.stock.side[+u]]`), with its current outward
    normal; sorted by path. A drafted face is planar."""
    owner = built.owner_of(ref)
    out = []
    for key in built.faces(ref):
        tags = [t for t in owner.body.table.faces.get(key, ()) if t.feature is not ref.node]
        entry = {"path": str(most_specific(tags) or ref)}
        if is_planar(key.face):
            entry["n"] = _unit_list(plane_normal(key.face))
        out.append(entry)
    return sorted(out, key=lambda e: e["path"])


def frame_detail(frame) -> dict:
    """A frame as `inspect` gives it: `{"origin": [quantities], "n", "u", "v"}`."""
    return {"origin": [_q(c, "length") for c in frame.origin], "n": _unit_list(frame.n), "u": _unit_list(frame.u),
            "v": _unit_list(frame.v)}


def datum_frames(built: Built, datum) -> list[dict]:
    """`[{"path", "frame"}]`: each frame of a datum (one), or of a datum
    pattern (each instance, in order), placed."""
    from aicad.core.datums import DatumRef

    count = datum.pattern_count
    refs = [DatumRef(datum, None)] if count is None else [DatumRef(datum, i) for i in range(count)]
    return [{"path": str(ref), "frame": frame_detail(built.frame_of(ref))} for ref in refs]


def port_detail(built: Built, port: Port) -> dict:
    """What `inspect` adds to a datum, frame or hole-pattern port: its
    placed `frame`, and for a hole pattern its hole centres as `points`
    ([u, v] quantities in that frame) and their `spacing` (`4 holes 43 x
    23mm`). A face port's face is inspected at its ref's path; a part or
    motion port (A1) has no frame: its part or motion is inspected at its own
    path."""
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.frames import spacing_text

    if port.kind in ("face", "part", "motion"):
        return {}
    try:
        pf = port_frame(built, port)
    except AicadError as err:
        return {"note": str(err)}
    out = {"frame": frame_detail(pf.frame)}
    if pf.points is not None:
        out["points"] = [[_q(u, "length"), _q(v, "length")] for u, v in pf.points]
        out["spacing"] = spacing_text(pf.points)
    return out


def query(result, selector: str, *, render: bool = False, view: str = "iso", size=(800, 600)) -> dict:
    """The faces `selector` picks on `result` (a `BuildResult`); see the
    module docstring. Never raises for a user mistake."""
    try:
        kind, path, args = parse_selector(selector)
        args = _checked(args)
        built = result.built
        if built is None:
            raise AicadError("the build failed, so nothing was evaluated to query; fix its errors first",
                             code="needs-body")
        if kind == "path":
            found = _by_path(built, path)
        else:
            tops = part_nodes(built, path, BAD_QUERY_CODE)
            nodes = [n for top in tops for n in _nodes(top)]
            if not nodes:
                name = tops[0].part.path if len(tops) == 1 else path
                raise AicadError(f"{name}: no part in it has a body", code="needs-body")
            found = _filter(_faces(nodes), args)
        out = {"selector": selector, "faces": [_entry(f) for f in found]}
        note = _no_face_note(built, path) if kind == "path" and not found else None
        if note is not None:
            out["note"] = note
        if render:
            out["png"] = _png(result, found, view, size)
    except AicadError as err:
        if err.code in INTERNAL:  # an aicad bug, not the user's mistake
            raise
        return {"selector": selector, "error": {"code": err.code, "message": str(err)}}
    return out


def _png(result, found: list[_Face], view: str, size) -> bytes:
    from aicad.kernel.render import render as _render  # numpy and Pillow, only for a picture

    highlight = FaceSet(None, tuple(FaceKey(f.face) for f in found), None) if found else None
    [picture] = _render(result, views=(view,), size=size, highlight=highlight)
    return picture.png
