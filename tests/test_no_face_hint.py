"""A face that was fused away says so (friction log item 4): `measure`,
`query` and `inspect` of a role that has no face in the result name what
consumed it, and a face merged on placement suggests its opposite role."""
import pytest

from aicad import Box, Part, Shell, build, mm
from aicad.actions import ACTIONS, run
from aicad.kernel.measure_expr import measure
from aicad.kernel.query import query
from aicad.replies import inspect_text, query_text

MERGED = ("shelf.foot.bottom has no face in the result: it was merged into shelf.board when the feature was placed; "
          "did you mean shelf.foot.top?")
CONSUMED = "tray.base.top has no face in the result: it was consumed by a later feature, tray.hollow"


class Shelf(Part):
    """A board with a foot hanging from its underside, like the bookshelf's."""

    def build(self):
        self.board = Box(80 * mm, 30 * mm, 2 * mm)
        self.foot = Box(4 * mm, 4 * mm, 8 * mm).on(self.board.bottom, offset=(30 * mm, 10 * mm))


class Tray(Part):
    def build(self):
        self.base = Box(40 * mm, 30 * mm, 10 * mm)
        self.hollow = Shell(self.base.top, 1 * mm)


@pytest.fixture(scope="module")
def shelf():
    out = build(Shelf())
    assert out.ok, str(out)
    return out


@pytest.fixture(scope="module")
def tray():
    out = build(Tray())
    assert out.ok, str(out)
    return out


def test_measure_a_face_merged_on_placement_suggests_its_opposite(shelf):
    for expr in ("shelf.foot.bottom", "foot.bottom.center", "distance(shelf.foot.bottom, shelf.board.top)"):
        out = measure(shelf, expr)
        assert out["error"]["code"] == "not-measurable", out
        assert out["error"]["message"].endswith(MERGED.split(": ", 1)[1]), out
    assert measure(shelf, "shelf.foot.bottom")["error"]["message"] == MERGED


def test_the_suggested_face_measures(shelf):
    out = measure(shelf, "shelf.foot.top.normal")
    assert out["value"] == [0.0, 0.0, -1.0]


def test_measure_a_face_a_later_feature_consumed_has_no_suggestion(tray):
    out = measure(tray, "tray.base.top")
    assert out["error"] == {"code": "not-measurable", "message": CONSUMED, "column": 1}
    assert "did you mean" not in out["error"]["message"]


def test_query_of_a_consumed_face_says_why(shelf, tray):
    out = query(shelf, "shelf.foot.bottom")
    assert out["faces"] == [] and out["note"] == MERGED
    assert query_text(out) == ["shelf.foot.bottom: 0 faces", f"  {MERGED}"]
    out = query(tray, "base.top")
    assert out["faces"] == [] and out["note"] == CONSUMED
    assert "note" not in query(tray, "tray.base.bottom")


def test_inspect_of_a_consumed_face_says_why(shelf, tray):
    out = run(ACTIONS["inspect"], shelf, {"path": "foot.bottom"})
    assert "error" not in out
    assert out["node"]["faces"] == 0 and out["node"]["note"] == MERGED
    assert inspect_text(out, None) == ["ref shelf.foot.bottom  (role bottom of shelf.foot)", f"  {MERGED}"]
    out = run(ACTIONS["inspect"], tray, {"path": "tray.base.top"})
    assert out["node"]["note"] == CONSUMED
