"""Face frames made visible (friction log item 3): `inspect` of a face shows
its frame (origin, n, u, v), and `inspect` of a feature lists each of its
faces with the direction its normal points, so an AI can see that a box
placed `.on(x.bottom)` has its `top` pointing down."""
import pytest

from aicad import Box, Cylinder, Holes, Part, Shell, build, mm
from aicad.actions import ACTIONS, run
from aicad.replies import inspect_text


class Plain(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)


class Hung(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)
        self.foot = Box(4 * mm, 4 * mm, 6 * mm).on(self.base.bottom, offset=(3 * mm, 5 * mm))
        self.pin = Cylinder(2 * mm, 5 * mm).on(self.base.top)


def _inspect(result, path):
    out = run(ACTIONS["inspect"], result, {"path": path})
    assert "error" not in out, out
    return out


@pytest.fixture(scope="module")
def plain():
    out = build(Plain())
    assert out.ok, str(out)
    return out


@pytest.fixture(scope="module")
def hung():
    out = build(Hung())
    assert out.ok, str(out)
    return out


def _q(v):
    return {"value": v, "unit": "mm"}


# role -> (origin, n, u, v) of a 20 x 30 x 10 box in the default pose (x -10..10, y -15..15, z 0..10)
BOX_FRAMES = {
    "top": ((0, 0, 10), (0, 0, 1), (1, 0, 0), (0, 1, 0)),
    "bottom": ((0, 0, 0), (0, 0, -1), (-1, 0, 0), (0, 1, 0)),
    "front": ((0, -15, 5), (0, -1, 0), (1, 0, 0), (0, 0, 1)),
    "back": ((0, 15, 5), (0, 1, 0), (-1, 0, 0), (0, 0, 1)),
    "right": ((10, 0, 5), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "left": ((-10, 0, 5), (-1, 0, 0), (0, -1, 0), (0, 0, 1)),
}


@pytest.mark.parametrize("role", BOX_FRAMES)
def test_every_box_role_frame_in_the_default_pose(plain, role):
    origin, n, u, v = BOX_FRAMES[role]
    out = _inspect(plain, f"plain.base.{role}")
    assert out["kind"] == "ref"
    frame = out["node"]["frame"]
    assert frame == {"origin": [_q(float(c)) for c in origin], "n": list(map(float, n)),
                     "u": list(map(float, u)), "v": list(map(float, v))}


def test_frame_text_prints_signed_axes(plain):
    lines = inspect_text(_inspect(plain, "plain.base.top"), None)
    assert lines == ["ref plain.base.top  (role top of plain.base)",
                     "  frame  origin (0, 0, 10)mm  n +z  u +x  v +y"]
    lines = inspect_text(_inspect(plain, "base.back"), None)
    assert lines[1] == "  frame  origin (0, 15, 5)mm  n +y  u -x  v +z"


def test_a_box_placed_on_a_bottom_has_its_top_pointing_down(hung):
    out = _inspect(hung, "hung.foot.top")
    frame = out["node"]["frame"]
    assert frame["n"] == [0.0, 0.0, -1.0]
    assert frame["origin"] == [_q(-3.0), _q(5.0), _q(-6.0)]  # u is world -x on a bottom face
    assert inspect_text(out, None)[1] == "  frame  origin (-3, 5, -6)mm  n -z  u -x  v +y"


def test_inspect_of_a_feature_lists_each_face_with_its_normal(hung):
    out = _inspect(hung, "hung.foot")
    assert out["kind"] == "feature"
    faces = {f["role"]: f for f in out["node"]["faces"]}
    assert list(faces) == ["top", "bottom", "front", "back", "left", "right"]
    assert faces["top"] == {"role": "top", "path": "hung.foot.top", "faces": 1, "n": [0.0, 0.0, -1.0]}
    assert faces["front"]["n"] == [0.0, -1.0, 0.0]
    assert faces["bottom"]["faces"] == 0 and "n" not in faces["bottom"]
    assert "hung.foot.top" in faces["bottom"]["note"]
    lines = inspect_text(out, None)
    assert lines[1] == "  roles  top, bottom, front, back, left, right; also start, end, side[±u], side[±v]"
    assert "  face hung.foot.top (end)  n -z" in lines
    assert "  face hung.foot.left (side[-u])  n +x" in lines  # placed upside down: its left faces world +x
    bottom = next(line for line in lines if line.startswith("  face hung.foot.bottom"))
    assert bottom.startswith("  face hung.foot.bottom (start)  no face: ")


def test_a_curved_face_has_no_frame_and_is_listed_as_curved(hung):
    out = _inspect(hung, "hung.pin.side")
    assert "frame" not in out["node"]
    assert inspect_text(out, None) == ["ref hung.pin.side  (role side of hung.pin)", "  curved"]
    lines = inspect_text(_inspect(hung, "hung.pin"), None)
    assert "  face hung.pin.side  curved" in lines
    assert "  face hung.pin.top (end)  n +z" in lines


def test_a_non_axis_direction_prints_as_a_rounded_vector():
    from aicad.replies import direction_text

    assert direction_text([0.0, 0.0, -1.0]) == "-z"
    assert direction_text([0.7071067811865476, 0.0, 0.7071067811865476]) == "(0.707, 0, 0.707)"
    assert direction_text([1e-12, 1.0, 0.0]) == "+y"


def test_inspect_json_frame_is_schema_1(plain):
    out = _inspect(plain, "plain.base.left")
    assert out["schema"] == 1
    assert set(out["node"]["frame"]) == {"origin", "n", "u", "v"}
    assert all(set(c) == {"value", "unit"} for c in out["node"]["frame"]["origin"])


class Hollow(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)
        self.pin = Cylinder(2 * mm, 5 * mm).on(self.base.right)
        self.hollow = Shell(self.base.top, 1 * mm)


class Upright(Part):
    def build(self):
        self.pin = Cylinder(2 * mm, 5 * mm)


# The spec's §5.2 table: (n, u, v) of each Cylinder role and Shell inner face in the default pose.
@pytest.mark.parametrize("part, path, n, u, v", [
    (Upright, "upright.pin.top", "+z", "+x", "+y"),
    (Upright, "upright.pin.bottom", "-z", "-x", "+y"),
    (Hollow, "hollow.hollow.inner[hollow.base.bottom]", "+z", "+x", "+y"),
    (Hollow, "hollow.hollow.inner[hollow.base.front]", "+y", "-x", "+z"),
    (Hollow, "hollow.hollow.inner[hollow.base.back]", "-y", "+x", "+z"),
    (Hollow, "hollow.hollow.inner[hollow.base.left]", "+x", "+y", "+z"),
])
def test_cylinder_and_shell_inner_frames_match_the_spec_table(part, path, n, u, v):
    out = build(part())
    assert out.ok, str(out)
    line = inspect_text(_inspect(out, path), None)[1]
    assert line.endswith(f"n {n}  u {u}  v {v}"), line


class Split(Part):
    """A board whose back face is split in two by a post across its full height."""

    def build(self):
        self.board = Box(40 * mm, 10 * mm, 4 * mm)
        self.post = Box(4 * mm, 4 * mm, 20 * mm).on(self.board.back)


def test_a_split_face_still_shows_its_nominal_frame():
    out = build(Split())
    assert out.ok, str(out)
    got = _inspect(out, "split.board.back")
    assert got["node"]["faces"] == 2
    assert got["node"]["frame"] == {"origin": [_q(0.0), _q(5.0), _q(2.0)], "n": [0.0, 1.0, 0.0],
                                    "u": [-1.0, 0.0, 0.0], "v": [0.0, 0.0, 1.0]}
    assert inspect_text(got, None)[1:] == ["  2 faces", "  frame  origin (0, 5, 2)mm  n +y  u -x  v +z"]
    lines = inspect_text(_inspect(out, "split.board"), None)
    assert "  face split.board.back (side[+v])  2 faces  n +y" in lines


class Drilled(Part):
    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4 * mm)
        self.through = Holes(3 * mm).through(self.plate.top)
        self.blind = Holes(3 * mm, 10 * mm, at=[(5 * mm, 5 * mm)]).through(self.plate.top)  # deeper than the plate


def test_a_role_never_produced_says_so():
    out = build(Drilled())
    assert out.ok, str(out)
    got = _inspect(out, "drilled.through.bottom")
    assert got["node"]["faces"] == 0
    assert got["node"]["note"] == ("drilled.through.bottom has no face in the result: never produced "
                                   "(through holes have no bottom)")
    lines = inspect_text(_inspect(out, "drilled.through"), None)
    assert "  face drilled.through.bottom  no face: never produced (through holes have no bottom)" in lines
    # a blind hole deep enough to go through made a bottom, and its own cut dropped it
    lines = inspect_text(_inspect(out, "drilled.blind"), None)
    assert ("  face drilled.blind.bottom  no face: never produced (the holes are at least as deep as the body, "
            "so they go through)") in lines


def test_inspect_of_a_shell_lists_its_inner_faces():
    out = build(Hollow())
    assert out.ok, str(out)
    faces = {f["path"]: f for f in _inspect(out, "hollow.hollow")["node"]["faces"]}
    assert "hollow.hollow.rim" in faces
    assert faces["hollow.hollow.inner[hollow.base.bottom]"]["n"] == [0.0, 0.0, 1.0]
    assert faces["hollow.hollow.inner[hollow.base.front]"]["n"] == [0.0, 1.0, 0.0]
    lines = inspect_text(_inspect(out, "hollow.hollow"), None)
    assert "  face hollow.hollow.inner[hollow.base.bottom]  n +z" in lines


def test_inspect_of_a_chamfer_lists_its_between_faces():
    from aicad import Chamfer

    class Bevel(Part):
        def build(self):
            self.base = Box(20 * mm, 30 * mm, 10 * mm)
            self.edge = Chamfer(2 * mm, edges_between=(self.base.top, self.base.front))

    out = build(Bevel())
    paths = [f["path"] for f in _inspect(out, "bevel.edge")["node"]["faces"]]
    assert paths == ["bevel.edge.faces", "bevel.edge.face[bevel.base.front, bevel.base.top]"]
