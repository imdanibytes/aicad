"""`measure` and `query` of the M2b references (Task 7, spec §5.2, §6): a
split's pieces and a draft's faces measure as faces; the angle between a
drafted piece and the undrafted piece above it is the draft angle; `x.count`
counts faces and is `not-measurable` on a feature; a revolve's side is a
face like any other; `tag=` globs the piece tags literally (brackets
included)."""
import math
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.measure_expr import measure
from aicad.kernel.query import query

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2b_scene"


def _result(name: str):
    result = build_file(f"parts/scene.py:{name}", root=SCENE)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def post():
    return _result("Post")


@pytest.fixture(scope="module")
def knob():
    return _result("Knob")


@pytest.fixture(scope="module")
def bookshelf():
    return _result("Bookshelf")


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out["value"]


def error(result, expr):
    out = measure(result, expr)
    assert "value" not in out, out
    return out["error"]


def test_the_angle_between_a_drafted_piece_and_the_piece_above_is_the_draft(post):
    out = value(post, "angle(post.split.below[post.stock.side[+u]], post.split.above[post.stock.side[+u]])")
    assert out["unit"] == "deg"
    assert out["value"] == pytest.approx(2.0, abs=1e-9)


def test_a_drafted_piece_leans_into_the_material(post):
    a = math.radians(2)
    want = (math.cos(a), 0.0, -math.sin(a))  # +x tilted 2deg toward -z: the foot narrows below the knee
    got = value(post, "post.split.below[post.stock.side[+u]].normal")
    assert got == [pytest.approx(c, abs=1e-9) for c in want]


def test_count_counts_the_pieces(post):
    assert value(post, "post.split.below.count") == 2
    assert value(post, "post.split.above.count") == 2
    assert value(post, "post.draft.faces.count") == 2
    assert value(post, "post.stock.side[+u].count") == 2  # split at the knee: both pieces carry it


def test_count_of_a_feature_is_not_measurable(post):
    for expr in ("post.split.count", "post.draft.count"):
        err = error(post, expr)
        assert err["code"] == "not-measurable", expr
        assert "is a feature" in err["message"]


def test_the_drafted_faces_have_two_normals(post):
    err = error(post, "post.draft.faces.normal")
    assert err["code"] == "ambiguous-measure"
    assert err["message"].startswith("post.draft.faces has faces with different normals")


def test_a_revolves_side(knob):
    assert value(knob, "knob.body.side[1].diameter") == {"value": pytest.approx(20.0, abs=1e-9), "unit": "mm"}


def test_a_piece_in_a_part_pattern_instance(bookshelf):
    """posts[2] is turned 180deg: its +u face looks -x, drafted 2deg down."""
    a = math.radians(2)
    got = value(bookshelf, "bookshelf.posts[2].split.below[bookshelf.posts[2].stock.side[+u]].normal")
    assert got == [pytest.approx(c, abs=1e-9) for c in (-math.cos(a), 0.0, -math.sin(a))]


def test_query_globs_the_piece_tags_with_literal_brackets(post):
    out = query(post, "faces(post, tag=*.split.below*)")
    assert [f["tags"] for f in out["faces"]] == [
        ["post.draft.faces", "post.split.below", "post.split.below[post.stock.side[+u]]", "post.stock.side[+u]"],
        ["post.draft.faces", "post.split.below", "post.split.below[post.stock.side[+v]]", "post.stock.side[+v]"]]
    one = query(post, "faces(post, tag=post.split.below[post.stock.side[+v]])")
    assert len(one["faces"]) == 1
    assert query(post, "faces(post, tag=post.split.below[*u]])")["faces"][0]["tags"][2] == (
        "post.split.below[post.stock.side[+u]]")


def test_query_of_a_piece_path(post):
    out = query(post, "post.split.above[post.stock.side[+u]]")
    assert [f["normal"] for f in out["faces"]] == [[1.0, 0.0, 0.0]]
