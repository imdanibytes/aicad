"""Tagged shapes to bytes and back (spec §5.3, "identity in memory, paths on
disk"). Never pickles: the format is JSON plus OCCT's binary BRep.

    MAGIC | sha256 (32 bytes) | header length (4 bytes, big-endian) | JSON header | BRep bytes | tool BReps

The sha256 covers everything after it (length, header and BRep), so a
damaged entry is refused before OCCT ever reads it (a bad read can crash
OCCT, not just raise) and a tampered header (a moved frame) never loads.
The header is

    {"format": 9,
     "body": true (false: a part with no body of its own, and no BRep bytes),
     "faces": [[face_index, [tag_json, ...]], ...],
     "frames": [[tag_json, [origin, u, v, n]], ...],
     "last_change": [[tag_json, feature_path], ...],
     "history": [[tag_json, [feature_path, ...]], ...],
     "datums": [[datum_path, index, origin, u, v, n], ...],
     "roles": [[tag_json, [x, y, z] | "curved" | "several normals"], ...],
     "notes": [[feature_path, code, message] (+ [[feature_path, index], ...]), ...],
     "tools": [[feature_path, index, [xmin, ymin, zmin, xmax, ymax, zmax]] (+ [solid]), ...],
     "tool_breps": [length, ...],
     "drilled": [[holes_path, index, origin, u, v, n], ...],
     "points": [[feature_path, x, y, z, u, v], ...]}

- `face_index` is the 1-based index of the face in
  `TopExp.MapShapes(shape, FACE)`; the order is the same on the written and
  the read-back shape (tested in `tests/kernel/test_serialize.py`). Every
  face of the shape is listed, untagged ones too (with no tags); a header
  listing a different number of faces is refused.
- `tag_json` is `{"f": feature_path, "r": role, "s": null | tag_json |
  [tag_json, ...]}`, plus `"key"` (a sketch edge's key, a string or an
  int) and `"index"` (a pattern instance, an int), each left out when
  None; sources nest.
- `datums` holds the part's datum frames (`LocalBody.datums`): `index` is
  null for a single datum, else the pattern instance; a part with no body
  keeps its datums too.
- `roles` holds `LocalBody.roles`: each face role a feature produced, as
  a tag (feature, role, key, index), with the normal it had when the
  feature was applied (what scoped selectors choose from); consumed roles
  are kept.
- `notes` holds `LocalBody.notes`: the warnings evaluation found (a
  `draft-reduces`), each by its feature's path, so a cache hit reports
  them as the miss did (format 5, M2b Task 6 fix round 1); a note that
  flags what it holds (`cut-second-wall`: the hole's pattern instance, or
  its feature) has a fourth element, those as `[feature_path, index]`
  (index null for a feature), so a hit's allow(on=) covers it as the
  miss's did (format 11).
- `tools` holds `LocalBody.tools`: the axis-aligned box of each of a
  feature's tools (its placed solid before the boolean), one row per tool
  (a `Holes` with several holes under one index has several rows for one
  key), `index` null for a feature that is not a pattern, so `bbox()` of a
  feature reads the same on a hit (format 6, M2c Task 1 fix rounds 1 and
  2; an entry written by round 1, one union box per key, still reads, as
  one coarser box). A tool that does not fill its box (`ToolBox.solid`: a
  turned, round or tapered tool) has a fourth element, `solid`, the
  0-based index of its BRep among the tool BReps that follow the body's
  BRep bytes, each zlib-compressed and `tool_breps[i]` bytes long
  (format 7, harden 3); only a tool that shares a face of the body with
  another feature's tool keeps its solid (`evaluate._shared_tool_solids`); a
  box-shaped tool has none, so an entry of only box tools stores no BRep
  beyond the body's.
- `drilled` holds `LocalBody.drilled`: the frame of the face each `Holes`
  instance was drilled on, as it was when the holes were cut, `index` null
  for a `Holes` that is no pattern, so a hit's hole checks, `screw_fits`
  and hole-pattern ports read the holes where they were drilled (format 9,
  M6a frames fix).
- `points` holds `LocalBody.points`: each `xyz` a feature's placement or
  holes resolved (x, y or z null when left out) and the (u, v) it resolved
  to on the face it was used on, so a hit's `aicad inspect` shows them too
  (format 10, L1).
- Frames are plain floats, and only those of tags still on some face are
  kept (`prune_frames`), which drops those of consumed faces (a shell's openings).

A cut result (format 8) is an ordinary entry under the cut's
key (`aicad.cache.cut_key`): the target's cut body in its own frame, its
`cut_by` tags naming each cut of the assembly as `@<name>`
(`aicad.cache.cut_paths`), and one `tools` row, `@<name>` with index null,
whose solid is the region the cut removed.

Feature paths come from `path_of(node)` and go back through `node_of(path)`,
which resolves them in the freshly recorded feature graph. `graph_paths(part)`
makes the pair for one part, with paths relative to that part, so the same
entry serves the part wherever it sits in a tree.

Errors are `SerializeError`s: `cache-corrupt` (unreadable bytes) or
`cache-mismatch` (a path the fresh graph does not have). Both are internal:
the build cache treats them as a miss."""
import hashlib
import io
import json
import struct
import zlib
from collections.abc import Callable, Hashable
from dataclasses import dataclass

from OCP.BinTools import BinTools, BinTools_FormatVersion
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Shape

from aicad.core.datums import Datum
from aicad.core.graph import FeatureInstance
from aicad.core.part import Part
from aicad.core.xyz import PartPoint
from aicad.errors import AicadError
from aicad.kernel.faces import FaceKey
from aicad.kernel.frames import Frame
from aicad.kernel.tagged import LocalBody, TaggedShape, ToolBox
from aicad.refs.tags import Tag, TagTable, display_role

MAGIC = b"AICB"
FORMAT = 11  # 3: adds "history"; 4: adds a tag's "key" and "index"; 5: adds "notes";
# 6: adds "tools" (M2c Task 1 fix round 1; one row per tool box, so one per hole: fix round 2);
# 7: adds "tool_breps", the solids of tools that are not their own box (harden 3);
# 8: an entry may be a cut result: a target's cut body, keyed by `aicad.cache.cut_key`;
# 9: adds "drilled", the frame each Holes was drilled on when it was cut (M6a frames fix);
# 10: adds "points", each xyz a feature resolved and its (u, v) (L1);
# 11: a note's flags, a fourth element (`cut-second-wall`'s hole instance: findings and allows round two)
_DIGEST = 32
_LENGTH = struct.Struct(">I")


class SerializeError(AicadError):
    """Bytes that are not a readable entry (`cache-corrupt`), or tags whose
    feature path the fresh feature graph lacks (`cache-mismatch`). Internal:
    a cache treats either as a miss."""

    code = "cache-corrupt"


def _mismatch(message: str) -> SerializeError:
    return SerializeError(message, code="cache-mismatch")


# --- paths <-> nodes ---------------------------------------------------------------------------


def graph_paths(part: Part) -> tuple[Callable[[Hashable], str], Callable[[str], Hashable]]:
    """`(path_of, node_of)` for `part`'s recorded tree: paths are relative
    to `part` (`"base"`, `"lid.plate"`; `""` is `part` itself) and cover
    its features and its descendant parts and their features. Either raises
    `cache-mismatch` for a node or path outside the tree."""
    nodes: dict[str, Hashable] = {"": part}

    def walk(p: Part, prefix: str) -> None:
        for feature in p.features:
            nodes[prefix + feature.name] = feature
        for name, child in p.children.items():
            nodes[prefix + name] = child
            walk(child, f"{prefix}{name}.")

    walk(part, "")
    paths = {id(node): path for path, node in nodes.items()}

    def path_of(node: Hashable) -> str:
        path = paths.get(id(node))
        if path is None or nodes[path] is not node:
            raise _mismatch(f"{node} is not in {part.path}'s feature graph")
        return path

    def node_of(path: str) -> Hashable:
        node = nodes.get(path) if isinstance(path, str) else None
        if node is None:
            raise _mismatch(f"{part.path} has no feature or part at {path!r}")
        return node

    return path_of, node_of


def _tag_json(tag: Tag, path_of) -> dict:
    source = tag.source
    if isinstance(source, tuple):
        source = [_tag_json(s, path_of) for s in source]
    elif source is not None:
        source = _tag_json(source, path_of)
    # A Box's or Cylinder's role is stored by its alias (`top`, not `end`), as
    # it was before M2a, so a header reads the same; `Tag` maps it back on load.
    alias = display_role(tag.feature, tag.role, tag.key)
    role, key = (alias, None) if alias is not None else (tag.role, tag.key)
    out = {"f": path_of(tag.feature), "r": role, "s": source}
    if key is not None:
        out["key"] = key
    if tag.index is not None:
        out["index"] = tag.index
    return out


def _tag(data, node_of) -> Tag:
    if not isinstance(data, dict) or not isinstance(data.get("r"), str):
        raise SerializeError(f"not a tag: {data!r}")
    source = data.get("s")
    if isinstance(source, list):
        source = tuple(_tag(s, node_of) for s in source)
    elif source is not None:
        source = _tag(source, node_of)
    key, index = data.get("key"), data.get("index")
    if key is not None and type(key) not in (str, int):
        raise SerializeError(f"not a tag key: {key!r}")
    if index is not None and type(index) is not int:
        raise SerializeError(f"not a tag index: {index!r}")
    return Tag(node_of(data.get("f")), data["r"], source, key=key, index=index)


def _sorted_tags(tags, path_of) -> list[dict]:
    out = [_tag_json(t, path_of) for t in tags]
    out.sort(key=lambda t: json.dumps(t, sort_keys=True))
    return out


# --- shapes ------------------------------------------------------------------------------------


def _face_map(shape: TopoDS_Shape) -> ShapeMap:
    faces = ShapeMap()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    return faces


def _write_brep(shape: TopoDS_Shape) -> bytes:
    stream = io.BytesIO()
    BinTools.Write_s(shape, stream, False, False, BinTools_FormatVersion.BinTools_FormatVersion_CURRENT)
    return stream.getvalue()


def brep_digest(shape: TopoDS_Shape) -> str:
    """What the shape is, to the last bit, whatever made it: two parts of unlike source and one shape share it.
    Read back first, since a body made and the same one from the cache are written unlike."""
    return hashlib.sha256(_write_brep(_read_brep(_write_brep(shape)))).hexdigest()


def _read_brep(data: bytes) -> TopoDS_Shape:
    shape = TopoDS_Shape()
    try:
        BinTools.Read_s(shape, io.BytesIO(data))
    except Exception as err:
        raise SerializeError(f"unreadable BRep: {type(err).__name__}") from err
    if shape.IsNull():
        raise SerializeError("unreadable BRep: no shape")
    return shape


# --- dump / load -------------------------------------------------------------------------------


def prune_frames(ts: TaggedShape) -> TaggedShape:
    """`ts` with only the frames of tags still on some face: what a cache
    entry keeps (a consumed face's frame goes)."""
    live = ts.table.all_tags()
    frames = {tag: frame for tag, frame in ts.frames.items() if tag in live}
    return ts if len(frames) == len(ts.frames) else TaggedShape(ts.shape, ts.table, frames)


def _frame_json(f: Frame) -> list[list[float]]:
    return [list(map(float, v)) for v in (f.origin, f.u, f.v, f.n)]


def _datums_json(datums, path_of) -> list:
    rows = [[path_of(datum), index, *_frame_json(f)] for (datum, index), f in (datums or {}).items()]
    return sorted(rows, key=lambda r: (r[0], -1 if r[1] is None else r[1]))


def _roles_json(roles, path_of) -> list:
    rows = [
        [_tag_json(Tag(feature, role, key=key, index=index), path_of),
         normal if isinstance(normal, str) else [float(c) for c in normal]]
        for (feature, index), entry in (roles or {}).items() for (role, key), normal in entry.items()
    ]
    return sorted(rows, key=lambda r: json.dumps(r[0], sort_keys=True))


def _load_roles(rows, node_of) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed roles: {rows!r}")
    roles: dict = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise SerializeError(f"malformed role: {row!r}")
        tag, normal = _tag(row[0], node_of), row[1]
        if normal not in ("curved", "several normals"):
            normal = _floats(normal, 3)
        roles.setdefault((tag.feature, tag.index), {})[(tag.role, tag.key)] = normal
    return roles


def _notes_json(notes, path_of) -> list:
    """`LocalBody.notes` as rows `[feature path, code, message]`, and a note that flags what it holds (a fourth
    element: features and pattern instances) `[..., [[feature path, index | null], ...]]`."""
    rows = []
    for feature, code, message, *flags in notes or ():
        row = [path_of(feature), code, message]
        if flags:
            row.append([[path_of(f.feature), f.index] if isinstance(f, FeatureInstance) else [path_of(f), None]
                        for f in flags[0]])
        rows.append(row)
    return rows


def _load_notes(rows, node_of) -> tuple:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed notes: {rows!r}")
    out = []
    for row in rows:
        if (not isinstance(row, list) or len(row) not in (3, 4) or not all(isinstance(x, str) for x in row[:3])):
            raise SerializeError(f"malformed note: {row!r}")
        note = (node_of(row[0]), row[1], row[2])
        if len(row) == 4:
            if not isinstance(row[3], list) or not all(
                    isinstance(f, list) and len(f) == 2 and isinstance(f[0], str)
                    and (f[1] is None or type(f[1]) is int) for f in row[3]):
                raise SerializeError(f"malformed note flags: {row!r}")
            note += (tuple(node_of(p) if i is None else FeatureInstance(node_of(p), i) for p, i in row[3]),)
        out.append(note)
    return tuple(out)


def _tool_rows(tools, path_of) -> tuple[list, list]:
    """The `tools` rows, sorted, and each tool solid a row's fourth element
    indexes (a tool that is not its own box), in that order."""
    rows = sorted(([path_of(feature), index, [float(c) for c in box], getattr(box, "solid", None)]
                   for (feature, index), boxes in (tools or {}).items() for box in boxes),
                  key=lambda r: (r[0], -1 if r[1] is None else r[1], r[2]))
    solids = []
    for row in rows:
        solid = row.pop()
        if solid is not None:
            row.append(len(solids))
            solids.append(solid)
    return rows, solids


def _load_tools(rows, node_of, solids: list) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed tools: {rows!r}")
    tools = {}
    for row in rows:
        if not isinstance(row, list) or len(row) not in (3, 4) or not isinstance(row[0], str):
            raise SerializeError(f"malformed tool: {row!r}")
        path, index, box, *rest = row
        if index is not None and type(index) is not int:
            raise SerializeError(f"not a tool index: {index!r}")
        solid = None
        if rest:
            if type(rest[0]) is not int or not 0 <= rest[0] < len(solids):
                raise SerializeError(f"not a tool solid: {rest[0]!r}")
            solid = solids[rest[0]]
        key = (node_of(path), index)
        tools[key] = (*tools.get(key, ()), ToolBox(_floats(box, 6), solid))  # a key with several tools has a row for each
    return tools


def _header(
    ts: TaggedShape | None, path_of: Callable[[Hashable], str], datums=None, roles=None, notes: tuple = (),
    tools=None, drilled=None, points=None, consumed: bool = False,
) -> tuple[dict, list]:
    """`(header, tool solids)` of an entry (see the module docstring), less
    `"tool_breps"`, which only the bytes have: what `dump_tagged` writes and
    `entry_of` keeps. Raises `cache-mismatch` as `dump_tagged` does."""
    tool_rows, solids = _tool_rows(tools, path_of)
    common = {"datums": _datums_json(datums, path_of), "roles": _roles_json(roles, path_of),
              "notes": _notes_json(notes, path_of), "tools": tool_rows,
              "drilled": _drilled_json(drilled, path_of), "points": _points_json(points, path_of)}
    if ts is None:
        return {"format": FORMAT, "body": False, "faces": [], "frames": [], "last_change": [], "history": [],
                **common}, solids
    faces = _face_map(ts.shape)
    entries = []
    for key, tags in ts.table.faces.items():
        index = faces.FindIndex(key.face)
        if index == 0:
            raise _mismatch("a tagged face is not a face of the shape")
        entries.append([index, _sorted_tags(tags, path_of)])
    entries.sort(key=lambda e: e[0])
    if len({e[0] for e in entries}) != faces.Extent():
        raise _mismatch("the tag table does not list every face of the shape")
    live = ts.table.all_tags()
    frames = [
        [_tag_json(tag, path_of), _frame_json(f)]
        for tag, f in ts.frames.items()
        if consumed or tag in live
    ]
    last_change = [[_tag_json(tag, path_of), path_of(feature)] for tag, feature in ts.table.last_change.items()]
    history = [[_tag_json(tag, path_of), [path_of(f) for f in features]] for tag, features in ts.table.history.items()]
    return {
        "format": FORMAT,
        "body": True,
        "faces": entries,
        "frames": sorted(frames, key=lambda e: json.dumps(e[0], sort_keys=True)),
        "last_change": sorted(last_change, key=lambda e: json.dumps(e[0], sort_keys=True)),
        "history": sorted(history, key=lambda e: json.dumps(e[0], sort_keys=True)),
        **common,
    }, solids


def dump_tagged(
    ts: TaggedShape | None, path_of: Callable[[Hashable], str],
    datums: dict[tuple[Hashable, int | None], Frame] | None = None,
    roles: dict | None = None,
    notes: tuple = (),
    tools: dict | None = None,
    drilled: dict | None = None,
    points: dict | None = None,
    consumed: bool = False,
) -> bytes:
    """`ts`, the part's `datums` frames, its selector `roles`, its `notes`
    and its features' `tools` boxes, `drilled` frames and resolved `points` as bytes
    (see the module docstring); `None` (a part with no body of its own) is
    stored too. `consumed` keeps the frames of tags no face carries any more, which a step inside a timeline
    (`kernel.timeline`) hands on to the features after it.
    Raises `cache-mismatch` if a tag's feature or a datum has no path, or
    the tag table does not cover exactly the shape's faces."""
    header, solids = _header(ts, path_of, datums, roles, notes, tools, drilled, points, consumed)
    tool_breps = [zlib.compress(_write_brep(solid), 6) for solid in solids]  # a few kB of BRep, about 5x smaller
    header["tool_breps"] = [len(b) for b in tool_breps]
    brep = b"" if ts is None else _write_brep(ts.shape)
    return _pack(header, brep + b"".join(tool_breps))


def _pack(header: dict, brep: bytes) -> bytes:
    text = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    payload = _LENGTH.pack(len(text)) + text + brep
    return MAGIC + hashlib.sha256(payload).digest() + payload


def _unpack(data: bytes) -> tuple[dict, bytes]:
    if not isinstance(data, (bytes, bytearray)) or not data.startswith(MAGIC):
        raise SerializeError("not an aicad cache entry")
    data = bytes(data)
    begin = len(MAGIC) + _DIGEST
    start = begin + _LENGTH.size
    if len(data) < start:
        raise SerializeError("truncated entry")
    if hashlib.sha256(data[begin:]).digest() != data[len(MAGIC):begin]:
        raise SerializeError("checksum mismatch")
    (length,) = _LENGTH.unpack(data[begin:start])
    if len(data) < start + length:
        raise SerializeError("truncated entry")
    try:
        header = json.loads(data[start:start + length])
    except ValueError as err:
        raise SerializeError("unreadable header") from err
    if not isinstance(header, dict) or header.get("format") != FORMAT:
        raise SerializeError(f"unknown entry format {header.get('format') if isinstance(header, dict) else None!r}")
    return header, data[start + length:]


def _floats(values, n: int) -> tuple[float, ...]:
    if not isinstance(values, list) or len(values) != n:
        raise SerializeError(f"expected {n} numbers, got {values!r}")
    try:
        return tuple(float(v) for v in values)
    except (TypeError, ValueError) as err:
        raise SerializeError(f"expected numbers, got {values!r}") from err


def _drilled_json(drilled, path_of) -> list:
    """`LocalBody.drilled` as rows `[holes path, index, origin, u, v, n]`, sorted."""
    rows = [[path_of(holes), index, *_frame_json(f)] for (holes, index), f in (drilled or {}).items()]
    return sorted(rows, key=lambda r: (r[0], -1 if r[1] is None else r[1]))


def _load_drilled(rows, node_of) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed drilled: {rows!r}")
    drilled = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise SerializeError(f"malformed drilled frame: {row!r}")
        path, index, *frame = row
        if index is not None and type(index) is not int:
            raise SerializeError(f"not a pattern index: {index!r}")
        drilled[(node_of(path), index)] = Frame(*(_floats(x, 3) for x in frame))
    return drilled


def _points_json(points, path_of) -> list:
    """`LocalBody.points` as rows `[feature path, x, y, z, u, v]` (x, y or z null when left out), in the order
    evaluation resolved them (a `Holes`' `at` order), never sorted: a hit lists them as the miss did, and the
    order is as deterministic as the evaluation."""
    return [[path_of(f), *p.coords, u, v] for f, resolved in (points or {}).items() for p, u, v in resolved]


def _load_points(rows, node_of) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed points: {rows!r}")
    points: dict = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise SerializeError(f"malformed point: {row!r}")
        path, *coords, u, v = row
        try:
            point = PartPoint(*(None if c is None else float(c) for c in coords))
            u, v = float(u), float(v)
        except (TypeError, ValueError) as err:
            raise SerializeError(f"malformed point: {row!r}") from err
        feature = node_of(path)
        points[feature] = (*points.get(feature, ()), (point, u, v))
    return points


def _load_datums(rows, node_of) -> dict:
    if not isinstance(rows, list):
        raise SerializeError(f"malformed datums: {rows!r}")
    datums = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise SerializeError(f"malformed datum: {row!r}")
        path, index, *frame = row
        if index is not None and type(index) is not int:
            raise SerializeError(f"not a datum index: {index!r}")
        datum = node_of(path)
        if not isinstance(datum, Datum):
            raise _mismatch(f"{path!r} is not a datum")
        datums[(datum, index)] = Frame(*(_floats(x, 3) for x in frame))
    return datums


@dataclass(frozen=True)
class Entry:
    """A cache entry read once (`parse_entry`) or a local body's own
    (`entry_of`): its header, its body's shape (None: the part has no body)
    and its tool solids, no tag resolved yet. `resolve_entry` makes each
    part's `LocalBody` from it, the tags against that part's own graph and
    every shape shared: how a build gives a pattern's instances one
    `TShape` (M6c Task 3b). Nothing may change these shapes in place."""

    header: dict
    shape: TopoDS_Shape | None
    solids: tuple


def parse_entry(data: bytes) -> Entry:
    """`data`'s header and shapes, the BRep read (a load's costly step).
    Raises `cache-corrupt` for bytes that are not a readable entry."""
    header, brep = _unpack(data)
    for name in ("datums", "roles", "notes", "tools", "tool_breps", "drilled", "points"):
        if name not in header:
            raise SerializeError(f"header lacks '{name}'")
    lengths = header["tool_breps"]
    if not isinstance(lengths, list) or not all(type(n) is int and n > 0 for n in lengths) or sum(lengths) > len(brep):
        raise SerializeError(f"malformed tool_breps: {lengths!r}")
    start = len(brep) - sum(lengths)
    brep, rest, solids = brep[:start], brep[start:], []
    for n in lengths:  # each tool solid's BRep, in order after the body's
        try:
            solids.append(_read_brep(zlib.decompress(rest[:n])))
        except zlib.error as err:
            raise SerializeError(f"unreadable tool BRep: {err}") from err
        rest = rest[n:]
    body = header.get("body")
    if body is False:
        if brep or header.get("faces"):
            raise SerializeError("an entry without a body has BRep bytes or faces")
        return Entry(header, None, tuple(solids))
    if body is not True or not brep:
        raise SerializeError("an entry with a body lacks its BRep bytes")
    return Entry(header, _read_brep(brep), tuple(solids))


def entry_of(local: LocalBody, path_of: Callable[[Hashable], str]) -> Entry:
    """`local` as an `Entry`, its shapes as they are (no BRep written):
    what a build shares with its later parts of the same key. Raises
    `cache-mismatch` as `dump_tagged` does."""
    header, solids = _header(local.body, path_of, local.datums, local.roles, local.notes, local.tools,
                             local.drilled, local.points)
    return Entry(header, None if local.body is None else local.body.shape, tuple(solids))


def resolve_entry(entry: Entry, node_of: Callable[[str], Hashable]) -> LocalBody:
    """The `LocalBody` `entry` holds, its tags and datums resolved through
    `node_of` (which raises `cache-mismatch` for an unknown path), its
    shapes `entry`'s own (shared, not copied). Raises `cache-corrupt` for a
    malformed header."""
    header, solids = entry.header, list(entry.solids)
    datums = _load_datums(header["datums"], node_of)
    try:
        roles = _load_roles(header["roles"], node_of)
    except (TypeError, ValueError) as err:
        raise SerializeError(f"malformed roles: {err}") from err
    notes = _load_notes(header["notes"], node_of)
    tools = _load_tools(header["tools"], node_of, solids)
    drilled = _load_drilled(header["drilled"], node_of)
    points = _load_points(header["points"], node_of)
    if entry.shape is None:
        return LocalBody(None, datums, roles, notes, tools, drilled, points)
    try:
        faces_json, frames_json, changes_json = header["faces"], header["frames"], header["last_change"]
        history_json = header["history"]
    except KeyError as err:
        raise SerializeError(f"header lacks {err}") from err
    shape = entry.shape
    face_map = _face_map(shape)
    if not isinstance(faces_json, list) or len(faces_json) != face_map.Extent():
        raise SerializeError("the header does not list every face of the shape")
    faces = {}
    try:
        for index, tags in faces_json:
            if type(index) is not int or not 1 <= index <= face_map.Extent():
                raise SerializeError(f"face index {index!r} out of range")
            faces[FaceKey(TopoDS.Face(face_map.FindKey(index)))] = frozenset(_tag(t, node_of) for t in tags)
        frames = {}
        for tag, (origin, u, v, n) in frames_json:
            frames[_tag(tag, node_of)] = Frame(*(_floats(x, 3) for x in (origin, u, v, n)))
        last_change = {_tag(tag, node_of): node_of(path) for tag, path in changes_json}
        history = {}
        for tag, paths in history_json:
            if not isinstance(paths, list) or not paths:
                raise SerializeError(f"malformed history: {paths!r}")
            history[_tag(tag, node_of)] = tuple(node_of(path) for path in paths)
    except (TypeError, ValueError) as err:
        raise SerializeError(f"malformed header: {err}") from err
    if len(faces) != face_map.Extent():
        raise SerializeError("the header lists a face twice")
    return LocalBody(TaggedShape(shape, TagTable(faces, last_change, history), frames), datums, roles, notes, tools,
                     drilled, points)


def load_local(data: bytes, node_of: Callable[[str], Hashable]) -> LocalBody:
    """The `LocalBody` `data` holds: the body (None when the part has none)
    and its datum frames, tags and datums resolved through `node_of` (which
    raises `cache-mismatch` for an unknown path). Raises `cache-corrupt` for
    bytes that are not a readable entry."""
    return resolve_entry(parse_entry(data), node_of)


def load_tagged(data: bytes, node_of: Callable[[str], Hashable]) -> TaggedShape | None:
    """The body `data` holds (`load_local(data, node_of).body`)."""
    return load_local(data, node_of).body


# --- instances within one build (M6c Task 3b) ----------------------------------------------------


def shared_local(shared: dict | None, slot, node_of: Callable[[str], Hashable]) -> LocalBody | None:
    """The local body `shared[slot]` holds (`share_local`), resolved for a
    part through its own `node_of`, its shapes the same `TShape`s; None
    when there is none, or its paths do not fit this part's graph."""
    entry = None if shared is None else shared.get(slot)
    if entry is None:
        return None
    try:
        return resolve_entry(entry, node_of)
    except SerializeError:
        return None


def share_local(shared: dict | None, slot, local: LocalBody, path_of: Callable[[Hashable], str]) -> None:
    """Keep `local` (resolved through `path_of`) as `shared[slot]`, for the
    later parts of one build with its key; one that cannot be serialized
    is not kept, as the cache would not keep it."""
    if shared is None or slot in shared:
        return
    try:
        shared[slot] = entry_of(local, path_of)
    except Exception:  # what `BuildCache.store` skips, this skips too
        return
