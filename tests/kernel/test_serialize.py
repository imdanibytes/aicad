"""Serializing tagged shapes (plan 1c Task 3, spec §5.3 "identity in memory,
paths on disk"): JSON header plus OCCT binary BRep, faces stored by their
index in `TopExp.MapShapes`, tags stored as paths and resolved back to
nodes of the freshly recorded feature graph."""
import io
import json
import math
import struct

import pytest
from OCP.BinTools import BinTools
from OCP.TopoDS import TopoDS_Shape

from aicad import Box, Cylinder, Fillet, Holes, Part, Shell, mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, evaluate
from aicad.kernel.faces import area, centroid, faces_of
from aicad.kernel.fingerprint import fingerprint
from aicad.kernel.serialize import MAGIC, SerializeError, _pack, _unpack, dump_tagged, graph_paths, load_tagged


class Tray(Part):
    """Every kind of tag: primitive roles, a shell's inner faces (source
    tags), a fillet face between two faces (a pair source) nested over shell
    tags, a boss on the top, a hole, and a consumed opening whose frame must be pruned."""

    def build(self):
        self.base = Box(40 * mm, 30 * mm, 12 * mm)
        self.shell = Shell(self.base.bottom, 2 * mm)
        self.boss = Cylinder(4 * mm, 5 * mm).on(self.base.top, (8 * mm, 3 * mm))
        self.hole = Holes(3 * mm, at=[(-9 * mm, 5 * mm)]).through(self.base.top)
        self.round = Fillet(1 * mm, edges_between=(self.base.top, self.base.front))


def _geometry(face) -> tuple:
    return (round(area(face), 6), tuple(round(c, 6) for c in centroid(face)))


class Grooved(Part):
    """`base.top` split twice: by groove `a` (a hole along y poking out of
    the top), then by groove `b` (along x)."""

    def build(self):
        self.base = Box(40 * mm, 30 * mm, 10 * mm)
        self.a = Holes(6 * mm, at=[(0 * mm, 5 * mm)]).through(self.base.front)
        self.b = Holes(6 * mm, at=[(0 * mm, 5 * mm)]).through(self.base.left)


def _round_trip(part: Part, body=None):
    body = body if body is not None else evaluate(part).body
    path_of, node_of = graph_paths(part)
    return body, load_tagged(dump_tagged(body, path_of), node_of)


DIGEST = 32  # sha256 of everything after it: header length, header and BRep


def test_format_is_magic_digest_header_length_json_header_and_brep():
    import hashlib

    part = Tray()
    body = evaluate(part).body
    path_of, _ = graph_paths(part)
    data = dump_tagged(body, path_of)
    assert data.startswith(MAGIC)
    start = len(MAGIC) + DIGEST
    assert data[len(MAGIC):start] == hashlib.sha256(data[start:]).digest()
    (length,) = struct.unpack(">I", data[start:start + 4])
    header = json.loads(data[start + 4:start + 4 + length])
    assert header["format"] == 11
    assert {"faces", "frames", "last_change", "history"} <= set(header)
    # tags are paths relative to the part, never pickled objects
    [first_tag] = [tags for _, tags in header["faces"] if tags][0][:1]
    assert set(first_tag) == {"f", "r", "s"} and isinstance(first_tag["f"], str)
    brep = data[start + 4 + length:]
    shape = TopoDS_Shape()
    BinTools.Read_s(shape, io.BytesIO(brep))
    assert len(faces_of(shape)) == len(faces_of(body.shape))


def test_round_trip_keeps_fingerprint_tags_frames_and_last_change():
    part = Tray()
    body, loaded = _round_trip(part)
    assert fingerprint(Built(part, loaded)) == fingerprint(Built(part, body))

    before, after = Built(part, body), Built(part, loaded)
    refs = [part.base.top, part.base.front, part.base.bottom, part.boss.side, part.boss.top, part.hole.wall,
            part.shell.rim, part.shell.inner(part.base.top), part.round.faces,
            part.round.between(part.base.top, part.base.front)]
    for ref in refs:
        expected = sorted(_geometry(k.face) for k in before.faces(ref))
        assert sorted(_geometry(k.face) for k in after.faces(ref)) == expected, ref
    # every tag, including nested sources, comes back as the same Tag object value
    assert loaded.table.all_tags() == body.table.all_tags()
    assert dict(loaded.table.last_change) == dict(body.table.last_change)
    assert dict(loaded.table.history) == dict(body.table.history)
    live = body.table.all_tags()
    assert dict(loaded.frames) == {tag: frame for tag, frame in body.frames.items() if tag in live}
    inner = part.shell.inner(part.base.front).tag  # a shell inner face's nominal frame (a source tag)
    assert inner in loaded.frames and loaded.frames[inner] == body.frames[inner]

    grooved = Grooved()
    body, loaded = _round_trip(grooved)
    assert loaded.table.history_of(grooved.base.top.tag) == (grooved.a, grooved.b)  # not just the last one
    assert dict(loaded.table.history) == dict(body.table.history)


def test_nested_source_tags_round_trip():
    class Rounded(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.shell = Shell(self.base.top, 2 * mm)
            self.round = Fillet(0.5 * mm, edges_between=(self.shell.inner(self.base.bottom),
                                                         self.shell.inner(self.base.front)))

    part = Rounded()
    body, loaded = _round_trip(part)
    nested = [t for t in body.table.all_tags() if isinstance(t.source, tuple) and t.source[0].source is not None]
    assert nested, "the fixture must produce a tag whose sources have sources"
    assert loaded.table.all_tags() == body.table.all_tags()
    ref = part.round.between(part.shell.inner(part.base.bottom), part.shell.inner(part.base.front))
    assert len(Built(part, loaded).faces(ref)) == len(Built(part, body).faces(ref)) >= 1


def test_face_order_is_stable_across_a_round_trip():
    part = Tray()
    body = evaluate(part).body
    path_of, node_of = graph_paths(part)
    data = dump_tagged(body, path_of)
    loaded = load_tagged(data, node_of)
    original = [_geometry(f) for f in faces_of(body.shape)]
    assert [_geometry(f) for f in faces_of(loaded.shape)] == original
    # and each face index in the header names the same face on both sides
    for key, tags in body.table.faces.items():
        [twin] = [k for k in loaded.table.faces if _geometry(k.face) == _geometry(key.face)]
        assert loaded.table.faces[twin] == tags


def test_pruning_drops_frames_of_consumed_tags():
    part = Tray()
    body, loaded = _round_trip(part)
    assert not {t for t in body.frames if t.feature is part.hole}, "a hole tool's ends are untagged"
    opening = part.base.bottom.tag  # consumed by the shell, but its frame is still carried
    assert opening in body.frames and opening not in loaded.frames
    assert set(loaded.frames) == {t for t in body.frames if t in body.table.all_tags()}
    assert part.base.top.tag in loaded.frames


def test_loaded_faces_are_fresh_and_valid():
    from aicad.kernel.faces import is_valid

    part = Tray()
    body, loaded = _round_trip(part)
    assert is_valid(loaded.shape)
    assert len(loaded.table.faces) == len(body.table.faces)


def test_unknown_feature_path_is_a_cache_mismatch():
    part = Tray()
    body = evaluate(part).body
    path_of, _ = graph_paths(part)
    data = dump_tagged(body, path_of)

    other = Tray()
    _, node_of = graph_paths(other)

    def renamed(path):
        return node_of("gone" if path == "base" else path)

    with pytest.raises(SerializeError) as info:
        load_tagged(data, renamed)
    assert info.value.code == "cache-mismatch"
    assert isinstance(info.value, AicadError)


def test_node_of_raises_cache_mismatch_for_an_unknown_path():
    _, node_of = graph_paths(Tray())
    assert node_of("base") is not None
    with pytest.raises(SerializeError) as info:
        node_of("nope")
    assert info.value.code == "cache-mismatch"


def test_paths_are_relative_to_the_part_so_any_parent_can_reuse_them():
    class Holder(Part):
        def build(self):
            self.tray = Tray()

    holder = Holder()
    tray = holder.tray
    body = evaluate(tray).body
    path_of, _ = graph_paths(tray)
    assert path_of(tray.base) == "base"
    fresh = Tray()
    _, node_of = graph_paths(fresh)
    loaded = load_tagged(dump_tagged(body, path_of), node_of)
    assert fresh.base.top.tag in loaded.table.all_tags()


def _pack_raw(header: bytes, data: bytes) -> bytes:
    """A correctly signed entry with an arbitrary header, keeping `data`'s BRep."""
    import hashlib

    _, brep = _unpack(data)
    body = struct.pack(">I", len(header)) + header + brep
    return MAGIC + hashlib.sha256(body).digest() + body


def _tamper_header(data: bytes) -> bytes:
    """One byte of the JSON header changed, the digest left as it was."""
    start = len(MAGIC) + DIGEST + 4
    i = data.index(b'"top"', start) + 1
    return data[:i] + b"T" + data[i + 1:]


@pytest.mark.parametrize(
    "damage", ["empty", "garbage", "truncated", "flipped", "bad-json", "bad-magic", "header-byte"],
)
def test_corrupt_data_is_a_serialize_error(damage):
    part = Tray()
    body = evaluate(part).body
    path_of, node_of = graph_paths(part)
    data = dump_tagged(body, path_of)
    bad = {
        "empty": b"",
        "garbage": b"\x00\x01garbage" * 20,
        "truncated": data[: len(data) - 200],
        "flipped": data[:-100] + bytes([data[-100] ^ 0xFF]) + data[-99:],
        "bad-json": _pack_raw(b"{nope", data),
        "header-byte": _tamper_header(data),
        "bad-magic": b"XXXX" + data[len(MAGIC):],
    }[damage]
    with pytest.raises(SerializeError) as info:
        load_tagged(bad, node_of)
    assert info.value.code == "cache-corrupt"


def test_a_part_without_a_body_round_trips_as_none():
    class Empty(Part):
        def build(self):
            pass

    part = Empty()
    path_of, node_of = graph_paths(part)
    assert load_tagged(dump_tagged(None, path_of), node_of) is None


def test_a_frame_changed_in_the_header_is_refused():
    """The digest covers the header too: a frame moved by 1mm (valid JSON,
    same length) is corrupt, not a silently shifted mate."""
    part = Tray()
    body = evaluate(part).body
    path_of, node_of = graph_paths(part)
    data = dump_tagged(body, path_of)
    header, brep = _unpack(data)
    frame = next(f for tag, f in header["frames"] if tag["f"] == "base" and tag["r"] == "top")
    text = json.dumps(frame[0], separators=(",", ":")).encode()
    frame[0][2] += 1.0
    moved = json.dumps(frame[0], separators=(",", ":")).encode()
    assert text in data and len(text) == len(moved)
    with pytest.raises(SerializeError) as info:
        load_tagged(data.replace(text, moved), node_of)
    assert info.value.code == "cache-corrupt"


def test_a_header_listing_too_few_faces_is_refused():
    part = Tray()
    body = evaluate(part).body
    path_of, node_of = graph_paths(part)
    header, brep = _unpack(dump_tagged(body, path_of))
    header["faces"] = header["faces"][1:]
    with pytest.raises(SerializeError) as info:
        load_tagged(_pack(header, brep), node_of)
    assert info.value.code == "cache-corrupt"


def test_a_body_header_without_brep_is_refused():
    """"No body" is explicit in the header, never inferred from missing
    BRep bytes: a signed entry whose BRep went missing is corrupt."""
    part = Tray()
    path_of, node_of = graph_paths(part)
    header, _ = _unpack(dump_tagged(evaluate(part).body, path_of))
    assert header["body"] is True
    with pytest.raises(SerializeError) as info:
        load_tagged(_pack(header, b""), node_of)
    assert info.value.code == "cache-corrupt"
    empty, brep = _unpack(dump_tagged(None, path_of))
    assert empty["body"] is False and brep == b""


# --- M2a: keyed and indexed tags (format 4) ---------------------------------------------------


def test_keyed_and_indexed_tags_round_trip():
    from aicad.kernel.frames import WORLD
    from aicad.kernel.ops import extrude
    from aicad.kernel.sketch import sketch_face

    prism = extrude("post", sketch_face("rect", {"du": 30, "dv": 20}, WORLD), 10, index=2)
    data = dump_tagged(prism, str)
    header, _ = _unpack(data)
    stored = [t for _, tags in header["faces"] for t in tags]
    assert {"f": "post", "r": "side", "s": None, "key": "+u", "index": 2} in stored
    assert {"f": "post", "r": "end", "s": None, "index": 2} in stored  # a None key is left out
    loaded = load_tagged(data, lambda path: path)
    assert loaded.table.all_tags() == prism.table.all_tags()
    assert loaded.frames == prism.frames
    from aicad.refs.tags import Tag

    assert Tag("post", "side", key="+u", index=2) in loaded.table.all_tags()


def test_integer_keys_stay_integers():
    from aicad.kernel.frames import WORLD
    from aicad.kernel.ops import extrude
    from aicad.kernel.sketch import sketch_face
    from aicad.refs.tags import Tag

    tri = extrude("tri", sketch_face("polygon", {"points": [(0, 0), (10, 0), (0, 10)]}, WORLD), 5)
    loaded = load_tagged(dump_tagged(tri, str), lambda path: path)
    assert Tag("tri", "side", key=0) in loaded.table.all_tags()
    assert Tag("tri", "side", key="0") not in loaded.table.all_tags()


def test_an_entry_of_format_3_is_a_miss():
    from aicad.kernel import serialize

    assert serialize.FORMAT == 11
    old = _pack({"format": 3, "body": False, "faces": [], "frames": [], "last_change": [], "history": []}, b"")
    with pytest.raises(SerializeError, match="unknown entry format 3"):
        load_tagged(old, lambda path: path)


def test_an_entry_of_format_4_is_a_miss():
    """Format 5 (M2b Task 6, fix round 1) adds the evaluation's notes."""
    old = _pack({"format": 4, "body": False, "faces": [], "frames": [], "last_change": [], "history": [],
                 "datums": [], "roles": []}, b"")
    with pytest.raises(SerializeError, match="unknown entry format 4"):
        load_tagged(old, lambda path: path)


def test_an_entry_of_format_5_is_a_miss():
    """Format 6 (M2c Task 1, fix round 1) adds the features' tool boxes."""
    old = _pack({"format": 5, "body": False, "faces": [], "frames": [], "last_change": [], "history": [],
                 "datums": [], "roles": [], "notes": []}, b"")
    with pytest.raises(SerializeError, match="unknown entry format 5"):
        load_tagged(old, lambda path: path)


def test_an_entry_of_format_6_is_a_miss():
    """Format 7 (harden 3) adds the solids of tools that are not their own box."""
    old = _pack({"format": 6, "body": False, "faces": [], "frames": [], "last_change": [], "history": [],
                 "datums": [], "roles": [], "notes": [], "tools": []}, b"")
    with pytest.raises(SerializeError, match="unknown entry format 6"):
        load_tagged(old, lambda path: path)


def test_an_entry_of_format_8_is_a_miss():
    """Format 9 (M6a frames fix) adds the frame each Holes was drilled on."""
    old = _pack({"format": 8, "body": False, "faces": [], "frames": [], "last_change": [], "history": [],
                 "datums": [], "roles": [], "notes": [], "tools": [], "tool_breps": []}, b"")
    with pytest.raises(SerializeError, match="unknown entry format 8"):
        load_tagged(old, lambda path: path)


def test_the_drilled_frames_round_trip():
    """Format 9: `LocalBody.drilled`, by (holes, index), one row each, sorted, with or without a body."""
    from aicad.kernel.frames import WORLD, Frame
    from aicad.kernel.ops import extrude
    from aicad.kernel.serialize import load_local
    from aicad.kernel.sketch import sketch_face

    drilled = {("screws", None): Frame((0, 21, 56), (1, 0, 0), (0, 0, 1), (0, -1, 0)),
               ("bolts", 1): WORLD, ("bolts", 0): Frame((1, 2, 3), (0, 1, 0), (0, 0, 1), (1, 0, 0))}
    tri = extrude("tri", sketch_face("polygon", {"points": [(0, 0), (10, 0), (0, 10)]}, WORLD), 5)
    for body in (None, tri):
        data = dump_tagged(body, str, drilled=drilled)
        assert [row[:2] for row in _unpack(data)[0]["drilled"]] == [["bolts", 0], ["bolts", 1], ["screws", None]]
        assert load_local(data, lambda path: path).drilled == drilled


def test_a_tool_that_is_not_its_box_keeps_its_solid():
    """Format 7 (harden 3): a tool whose solid does not fill its box (a
    turned, round or tapered tool) stores that solid's BRep after the
    body's, indexed by a fourth element of its row; a box tool stores none."""
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.GProp import GProp_GProps

    from aicad.kernel.frames import WORLD
    from aicad.kernel.ops import extrude
    from aicad.kernel.serialize import load_local
    from aicad.kernel.sketch import sketch_face
    from aicad.kernel.tagged import ToolBox

    cylinder = BRepPrimAPI_MakeCylinder(5.0, 10.0).Solid()
    tools = {("pin", None): (ToolBox((-5, -5, 0, 5, 5, 10), cylinder),),
             ("block", None): (ToolBox((0, 0, 0, 1, 1, 1)),)}
    tri = extrude("tri", sketch_face("polygon", {"points": [(0, 0), (10, 0), (0, 10)]}, WORLD), 5)
    for body in (None, tri):
        data = dump_tagged(body, str, tools=tools)
        header, _ = _unpack(data)
        assert header["tools"] == [["block", None, [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]],
                                   ["pin", None, [-5.0, -5.0, 0.0, 5.0, 5.0, 10.0], 0]]
        assert len(header["tool_breps"]) == 1
        loaded = load_local(data, lambda path: path)
        assert loaded.tools == tools
        assert loaded.tools[("block", None)][0].solid is None
        solid = loaded.tools[("pin", None)][0].solid
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, props)
        assert props.Mass() == pytest.approx(math.pi * 25 * 10, rel=1e-9)
        if body is not None:
            assert len(loaded.body.table.faces) == len(tri.table.faces)
    # a real payload (one BRep, index 0), and a row that points at index 1
    header, payload = _unpack(dump_tagged(None, str, tools=tools))
    bad = _pack({**header, "tools": [["pin", None, [-5, -5, 0, 5, 5, 10], 1]]}, payload)
    with pytest.raises(SerializeError, match="not a tool solid"):
        load_local(bad, lambda path: path)


def test_tool_boxes_round_trip():
    """`LocalBody.tools` (format 6): each feature's tool boxes, by feature
    path and instance, come back as stored, one row per box (a `Holes`
    keeps one per hole)."""
    from aicad.kernel.serialize import load_local

    tools = {("ribs", 0): ((14.0, -0.8, 0.0, 16.0, 0.8, 15.0),), ("body", None): ((-15.0, -15.0, 0.0, 15.0, 15.0, 16.0),),
             ("holes", None): ((-14.0, -2.0, 5.0, -10.0, 2.0, 10.0), (10.0, -2.0, 5.0, 14.0, 2.0, 10.0))}
    header, _ = _unpack(dump_tagged(None, str, tools=tools))
    assert header["tools"] == [["body", None, [-15.0, -15.0, 0.0, 15.0, 15.0, 16.0]],
                               ["holes", None, [-14.0, -2.0, 5.0, -10.0, 2.0, 10.0]],
                               ["holes", None, [10.0, -2.0, 5.0, 14.0, 2.0, 10.0]],
                               ["ribs", 0, [14.0, -0.8, 0.0, 16.0, 0.8, 15.0]]]
    assert load_local(dump_tagged(None, str, tools=tools), lambda path: path).tools == tools
    bad = _pack({**header, "tools": [["ribs", "0", [0, 0, 0, 1, 1, 1]]]}, b"")
    with pytest.raises(SerializeError, match="not a tool index"):
        load_local(bad, lambda path: path)
