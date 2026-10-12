"""`query(result, selector)` (plan 1d Task 5): which faces a path or a
`faces(<part>, filters...)` selector picks, with their tags, type, area,
centre and normal, and optionally a render with them highlighted. User
mistakes come back as `{selector, error}`, never raised."""
import io
import math

import numpy as np
import pytest
from PIL import Image

from aicad import Box, Cylinder, Holes, Part, build, mate, mm
from aicad.core.features import Fillet
from aicad.kernel.faces import faces_of
from aicad.kernel.query import parse_selector, query
from aicad.kernel.render import render

# rig
#   plate: a 40 x 20 x 10 box (x -20..20, y -10..10, z 0..10) with two 4mm
#          holes at x = +-12, a 12 x 12 x 2 pad on top (z 10..12), a r2 h5
#          pillar at x = -17 (z 10..15) and a r2 fillet on the front-left
#          vertical edge. Port `deck` is the pad's top.
#   post:  a r5 h20 cylinder, its `foot` mated onto the deck (z 12..32).

FILLET = "rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]"


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 10 * mm)
        self.holes = Holes(4 * mm, at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.base.top)
        self.pad = Box(12 * mm, 12 * mm, 2 * mm).on(self.base.top)
        self.pillar = Cylinder(2 * mm, 5 * mm).on(self.base.top, offset=(-17 * mm, 0 * mm))
        self.edge = Fillet(2 * mm, edges_between=(self.base.front, self.base.left))
        self.port("deck", self.pad.top)


class Post(Part):
    def build(self):
        self.rod = Cylinder(5 * mm, 20 * mm)
        self.port("foot", self.rod.bottom)


class Rig(Part):
    def build(self):
        self.plate = Plate()
        self.post = Post()
        mate(self.plate.deck, self.post.foot)


@pytest.fixture(scope="module")
def result():
    out = build(Rig())
    assert out.ok, str(out)
    return out


def faces(result, selector, **kwargs):
    out = query(result, selector, **kwargs)
    assert "error" not in out, out
    assert out["selector"] == selector
    return out["faces"]


def first_tags(result, selector) -> list[str]:
    """Each matched face's first tag, in reply order."""
    return [f["tags"][0] for f in faces(result, selector)]


def error(result, selector):
    out = query(result, selector)
    assert "faces" not in out, out
    return out["error"]


# --- the selector parser ----------------------------------------------------------------------------------


def test_parse_a_path_and_a_faces_call():
    assert parse_selector("rig.plate.base.top") == ("path", "rig.plate.base.top", [])
    assert parse_selector(" faces( rig.plate , type=plane, normal=<0, 0, 1>, largest ) ") == (
        "faces", "rig.plate", [("type", "plane"), ("normal", "<0, 0, 1>"), ("largest", None)],
    )
    assert parse_selector(f"{FILLET}") == ("path", FILLET, [])
    assert parse_selector("faces(rig, tag=rig.plate.edge.face[*])")[2] == [("tag", "rig.plate.edge.face[*]")]


# --- a path ----------------------------------------------------------------------------------------------


def test_a_face_ref_path_lists_its_faces(result):
    [face] = faces(result, "rig.plate.base.top")
    assert face["part"] == "rig.plate"
    assert face["tags"] == ["rig.plate.base.top"]
    assert face["type"] == "plane"
    assert face["normal"] == pytest.approx([0, 0, 1])
    top_area = 40 * 20 - 2 * math.pi * 2**2 - 12 * 12 - math.pi * 2**2 - (2**2 - math.pi * 2**2 / 4)
    assert face["area"] == {"value": pytest.approx(top_area), "unit": "mm2"}
    assert [c["unit"] for c in face["center"]] == ["mm"] * 3
    assert face["center"][2]["value"] == pytest.approx(10)
    plate = result.built.children["plate"].body.shape
    assert faces_of(plate)[face["index"]].IsSame(
        next(k.face for k in result.built.faces(result.built.part.plate.base.top)))


def test_a_cylinder_has_no_normal(result):
    walls = faces(result, "rig.plate.holes.wall")
    assert len(walls) == 2
    assert all(f["type"] == "cylinder" and "normal" not in f for f in walls)
    assert [f["index"] for f in walls] == sorted(f["index"] for f in walls)


def test_ports_parts_features_and_relative_paths(result):
    assert first_tags(result, "rig.plate.deck") == ["rig.plate.pad.top"]
    assert first_tags(result, "plate.base.top") == ["rig.plate.base.top"]
    assert first_tags(result, "rig.post") == ["rig.post.rod.side", "rig.post.rod.top", "rig.post.rod.bottom"]
    assert first_tags(result, "rig.plate.holes") == ["rig.plate.holes.wall"] * 2
    assert len(faces(result, "rig")) == 16 + 3  # the whole tree


def test_query_tags_list_derived_tags(result):
    [face] = faces(result, FILLET)
    assert face["tags"] == [FILLET, "rig.plate.edge.faces"]
    assert face["type"] == "cylinder"


def test_the_post_is_placed(result):
    [top] = faces(result, "rig.post.rod.top")
    assert top["center"][2]["value"] == pytest.approx(32)
    assert top["normal"] == pytest.approx([0, 0, 1])


# --- faces(...) ------------------------------------------------------------------------------------------


def test_faces_of_a_part_are_its_evaluated_faces(result):
    assert len(faces(result, "faces(rig.plate)")) == 16
    assert first_tags(result, "faces(post)") == ["rig.post.rod.side", "rig.post.rod.top", "rig.post.rod.bottom"]


def test_filter_by_type(result):
    cylinders = first_tags(result, "faces(rig.plate, type=cylinder)")
    assert sorted(cylinders) == sorted([FILLET, "rig.plate.holes.wall", "rig.plate.holes.wall", "rig.plate.pillar.side"])
    assert len(faces(result, "faces(rig.plate, type=plane)")) == 12
    assert faces(result, "faces(rig.plate, type=sphere)") == []


@pytest.mark.parametrize("normal, tags", [
    ("+z", ["rig.plate.base.top", "rig.plate.pad.top", "rig.plate.pillar.top"]),
    ("-z", ["rig.plate.base.bottom"]),
    ("+x", ["rig.plate.base.right", "rig.plate.pad.right"]),
    ("-y", ["rig.plate.base.front", "rig.plate.pad.front"]),
    ("<0,0,1>", ["rig.plate.base.top", "rig.plate.pad.top", "rig.plate.pillar.top"]),
    ("(0, 0, 2)", ["rig.plate.base.top", "rig.plate.pad.top", "rig.plate.pillar.top"]),
    ("[1,1,0]", []),
])
def test_filter_by_outward_normal(result, normal, tags):
    assert sorted(first_tags(result, f"faces(rig.plate, normal={normal})")) == sorted(tags)


def test_normal_over_the_tree_includes_the_placed_post(result):
    assert sorted(first_tags(result, "faces(rig, normal=+z)")) == [
        "rig.plate.base.top", "rig.plate.pad.top", "rig.plate.pillar.top", "rig.post.rod.top"]


def test_largest_and_smallest(result):
    assert first_tags(result, "faces(rig.plate, largest)") == ["rig.plate.base.bottom"]
    assert first_tags(result, "faces(rig.plate, normal=+z, largest)") == ["rig.plate.base.top"]
    assert first_tags(result, "faces(rig.plate, smallest)") == ["rig.plate.pillar.top"]
    assert first_tags(result, "faces(rig.plate, type=cylinder, smallest)") == [FILLET]


def test_near_keeps_the_nearest(result):
    assert first_tags(result, "faces(rig.plate, near=<25, 0, 5>)") == ["rig.plate.base.right"]
    assert first_tags(result, "faces(rig.plate, type=plane, near=(-12, 0, 5))") != []
    # ties are all kept: the pad's top and the post's bottom touch at z = 12
    assert sorted(first_tags(result, "faces(rig, near=<0, 0, 12>)")) == ["rig.plate.pad.top", "rig.post.rod.bottom"]


def test_filter_by_tag_glob(result):
    assert sorted(first_tags(result, "faces(rig.plate, tag=rig.plate.pad.*)")) == [
        "rig.plate.pad.back", "rig.plate.pad.front", "rig.plate.pad.left", "rig.plate.pad.right", "rig.plate.pad.top"]
    assert first_tags(result, "faces(rig.plate, tag=*.edge.*)") == [FILLET]
    assert first_tags(result, "faces(rig, tag=*rod.top)") == ["rig.post.rod.top"]
    assert first_tags(result, "faces(rig, tag=rig.?ost.rod.top)") == ["rig.post.rod.top"]


def test_tag_glob_brackets_are_literal(result):
    # a derived tag pasted verbatim from a reply matches its face
    assert first_tags(result, f"faces(rig, tag={FILLET})") == [FILLET]
    assert first_tags(result, "faces(rig, tag=rig.plate.edge.face[*])") == [FILLET]
    # an unbalanced bracket is literal too
    assert first_tags(result, "faces(rig, tag=*[rig.plate.base.front*)") == [FILLET]
    # not a character set: [b] does not match "b"
    assert first_tags(result, "faces(rig, tag=rig.plate.[b]ase.top)") == []
    assert first_tags(result, "faces(rig, tag=rig.plate.edge.face[rig.plate.base.left, *])") == []


def test_filters_combine(result):
    assert first_tags(result, "faces(rig, type=plane, tag=rig.plate.*, normal=+x, largest)") == ["rig.plate.base.right"]


# --- render ----------------------------------------------------------------------------------------------


def _red(png: bytes) -> int:
    """How many pixels are highlight red (shaded, so by range, as test_render does)."""
    pixels = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(int)
    r, g, b = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    return int(((r > 150) & (g < 90) & (b < 90)).sum())


def test_render_highlights_the_matches(result):
    out = query(result, "faces(rig, normal=+z)", render=True, view="top", size=(200, 150))
    assert out["png"].startswith(b"\x89PNG")
    assert "png" not in query(result, "faces(rig, normal=+z)")
    # no match: the plain render (whose only red is the triad's X axis)
    none = query(result, "faces(rig, type=sphere)", render=True, view="top", size=(200, 150))
    [plain] = render(result, views=("top",), size=(200, 150))
    assert none["faces"] == [] and none["png"] == plain.png
    assert _red(out["png"]) > _red(plain.png) + 1000


# --- mistakes --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("selector, code, fragment", [
    ("faces(rig.plate", "bad-query", "expected ',' or ')'"),
    ("faces()", "bad-query", "expected a part path"),
    ("faces(rig.plate, normal=+q)", "bad-query", "normal"),
    ("faces(rig.plate, normal=<1,2>)", "bad-query", "3 numbers"),
    ("faces(rig.plate, normal=<0,0,0>)", "bad-query", "zero"),
    ("faces(rig.plate, near=<a,b,c>)", "bad-query", "3 numbers"),
    ("faces(rig.plate, type=blob)", "bad-query", "plane"),
    ("faces(rig.plate, colour=red)", "bad-query", "unknown filter colour"),
    ("faces(rig.plate, largest=3)", "bad-query", "takes no value"),
    ("faces(rig.plate, type=)", "bad-query", "needs a value"),
    ("faces(rig.plate, type=plane, type=cylinder)", "bad-query", "twice"),
    ("faces(rig.plate, largest, smallest)", "bad-query", "largest"),
    ("faces(rig.plate) x", "bad-query", "unexpected"),
    ("faces(rig.plate.base)", "bad-query", "a part"),
    ("faces(rig.nope)", "unknown-path", "rig"),
    ("rig.plate.bse.top", "unknown-path", "rig.plate.base.top"),
    ("plate.holes[2]", "unknown-path", "rig.plate.holes has 2 holes (0-1)"),  # relative: the second try's reason
    ("", "bad-query", "empty"),
])
def test_mistakes_are_replies(result, selector, code, fragment):
    err = error(result, selector)
    assert err["code"] == code, err
    assert fragment in err["message"], err["message"]


def test_a_failed_build_has_nothing_to_query():
    class Bad(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.holes = Holes(2 * mm, at=[(40 * mm, 40 * mm)]).through(self.base.top)

    out = build(Bad())
    assert error(out, "faces(bad)")["code"] == "needs-body"
