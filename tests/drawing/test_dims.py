"""M9b Task 7 (spec §7): a part's `drawing()` and its declared dimensions. Every `Dim` is the `measure` expression it
names, its value that reply's (or, square across parallel planes and to an axis, the separation read from `measure`'s
own replies), within 1e-6mm, on a part placed turned in a nested assembly; its points in the shop frame; its view;
the refusals (`unknown-path`, `not-measurable`, `ambiguous-measure`, `bad-drawing-args`, `user-code-error`);
sections and notes declared there drawn beside the command line's; `drawing()` is reserved and a plain build never
runs it."""
import math
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import aicad
from aicad import (
    M4,
    M6,
    Assembly,
    Box,
    Detail,
    Dim,
    Holes,
    Note,
    Part,
    Section,
    build,
    deg,
    hole,
    mm,
    xyz,
)
from aicad.core.graph import PART_METHODS
from aicad.drawing.model import Text
from aicad.drawing.svg import write_svg
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_dims import declared, resolve_dims, run_drawing
from aicad.kernel.measure_expr import measure
from aicad.kernel.shop_frame import shop_frame

NS = "{http://www.w3.org/2000/svg}"


class Stepped(Part):
    """100 x 60 x 20 with a 40 x 60 x 10 boss on top (x 10 to 50), two M6 clearance holes, a bore through the boss
    and a tapped hole in the left end."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 20 * mm)
        self.boss = Box(40 * mm, 60 * mm, 10 * mm).at(30 * mm, 0 * mm, 20 * mm)
        self.cb = Holes(hole.clearance(M6), at=[xyz(x=-30 * mm, y=-10 * mm), xyz(x=-10 * mm, y=15 * mm)]).through(
            self.body.top)
        self.bore = Holes(10 * mm, at=[xyz(x=30 * mm, y=0 * mm)]).through(self.boss.top)
        self.side = Holes(hole.tapped(M4), 8 * mm, at=[xyz(y=0 * mm, z=10 * mm)]).through(self.body.left)

    def drawing(self):
        yield Dim.distance(self.body.top, self.body.bottom)  # 20, square across
        yield Dim.distance(self.boss.top, self.body.bottom)  # 30
        yield Dim.distance(self.body.left, "cb[0]")  # 20, the plane to the axis
        yield Dim.distance("cb[0]", "cb[1]")  # axis to axis, straight
        yield Dim.distance("cb[0]", "cb[1]", along="y", tol=0.05)  # 25 along y
        yield Dim.diameter(self.bore, fit="H7")
        yield Dim.diameter("cb[0]", view="front")  # side on: across its silhouettes
        yield Dim.angle(self.body.top, self.body.left)
        yield Dim.distance(self.body.left, self.boss.top)  # neither parallel: the nearest points
        yield Section("A", plane="x", at=30 * mm, view="top")
        yield Note("Break sharp edges 0.2")


class Sub(Assembly):
    def build(self):
        self.p = Stepped().at(200 * mm, 10 * mm, 5 * mm, turn=30 * deg)


class Plain(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 5 * mm)


class Rig(Assembly):
    def build(self):
        self.sub = Sub().at(0 * mm, 0 * mm, 50 * mm)
        self.other = Plain().at(0 * mm, 300 * mm, 0 * mm)


@pytest.fixture(scope="module")
def rig():
    r = build(Rig(), checks=False)
    node = r.built.children["sub"].children["p"]
    return r, node, shop_frame(node, r.profile)


@pytest.fixture(scope="module")
def drawn(rig):
    r, _, _ = rig
    return part_drawing(r, "sub.p", r.profile)


def _reply(r, expr):
    got = measure(r, expr)
    assert "error" not in got, got
    return got


def _pt(q):
    return np.array([float(v["value"]) if isinstance(v, dict) else float(v) for v in q])


def remeasured(r, rec) -> float:
    """The record's value read again from `measure`'s replies alone, in world coordinates (spec §7's cases)."""
    got = _reply(r, rec["expr"])
    if rec["kind"] != "distance" or rec["case"] == "nearest":
        return float(got["value"]["value"])
    a, b = rec["expr"][len("distance("):-1].split(", ")
    if rec["case"] == "planes":
        n = np.array(_reply(r, f"{a}.normal")["value"])
        p, q = (np.array(x) for x in got["location"])
        return abs(float(np.dot(q - p, n)))
    if rec["case"] == "plane-axis":
        plane, axis = (a, b) if "error" not in measure(r, f"{a}.normal") else (b, a)
        n = np.array(_reply(r, f"{plane}.normal")["value"])
        o = np.array(_reply(r, f"{plane}.normal")["location"])
        return abs(float(np.dot(_pt(_reply(r, f"{axis}.axis")["value"]["point"]) - o, n)))
    pa, pb = (_reply(r, f"{x}.axis")["value"] for x in (a, b))
    e, w = np.array(pa["direction"]), _pt(pb["point"]) - _pt(pa["point"])
    return float(np.linalg.norm(w - np.dot(w, e) * e))


def test_every_dimension_equals_measure(rig, drawn):
    r, _, _ = rig
    sh, _ = drawn
    dims = sh.dims
    assert [d["expr"] for d in dims] == [
        "distance(rig.sub.p.body.top, rig.sub.p.body.bottom)", "distance(rig.sub.p.boss.top, rig.sub.p.body.bottom)",
        "distance(rig.sub.p.body.left, rig.sub.p.cb[0])", "distance(rig.sub.p.cb[0], rig.sub.p.cb[1])",
        "distance(rig.sub.p.cb[0], rig.sub.p.cb[1])", "rig.sub.p.bore.diameter", "rig.sub.p.cb[0].diameter",
        "angle(rig.sub.p.body.top, rig.sub.p.body.left)", "distance(rig.sub.p.body.left, rig.sub.p.boss.top)"]
    assert [d["case"] for d in dims] == ["planes", "planes", "plane-axis", "axes", "axes", "axis", "axis",
                                         "plane-plane", "nearest"]
    for d in dims:
        if d["along"] is None:
            assert abs(d["value"] - remeasured(r, d)) < 1e-6, d["expr"]
        assert d["expr"] in d["basis"]  # the replies it was read from
    # square across faces that overlap seen along their normal: the reply's own value
    for d in dims[:2] + dims[5:]:
        assert abs(d["value"] - _reply(r, d["expr"])["value"]["value"]) < 1e-6, d["expr"]
    values = [d["value"] for d in dims]
    assert values == pytest.approx([20, 30, 20, math.hypot(20, 25), 25, 10, 6.6, 90, math.hypot(60, 10)], abs=1e-6)


def test_points_are_in_the_shop_frame(rig, drawn):
    r, node, frame = rig
    for d in drawn[0].dims:
        for p in (d["a_pt"], d["b_pt"]):
            if p is not None:
                assert all(-1e-6 <= p[i] <= frame.size[i] + 1e-6 for i in range(3)), (d["expr"], p)
        if d["kind"] == "distance":  # the anchors are the measured value apart along the measuring direction
            span = float(np.dot(np.subtract(d["b_pt"], d["a_pt"]), d["direction"]))
            assert span == pytest.approx(d["value"], abs=1e-6), d["expr"]
    top, _, left_axis = drawn[0].dims[:3]
    assert abs(top["direction"][2]) == pytest.approx(1)  # the plate's thickness is the shop's Z
    # the nearest points' reply, turned into the shop frame by hand: world -> the part's own axes -> the shop frame
    got = _reply(r, top["expr"])["location"]
    assert top["a_pt"] == pytest.approx(frame.apply(node.to_local(got[0])), abs=1e-6)
    assert left_axis["b_pt"][0] == pytest.approx(20, abs=1e-6)  # the hole's axis, 20 from the left end


def test_views_and_marks(drawn):
    sh, _ = drawn
    views = [d["view"] for d in sh.dims]
    assert views[0] == views[1] == "front"  # a height: front shows it true (right would too; front comes first)
    assert views[5] == "top"  # the bore end on, its circle
    assert views[6] == "front"  # as given: side on
    assert views[7] == "front"  # the top and the left meet along y: front sees the angle true
    dims_text = {p.text for v in sh.views for p in v.prims if isinstance(p, Text) and p.layer == "dims"}
    assert {"20", "30", "25 ±0.05", "⌀6.6", "90°"} <= dims_text
    assert {"⌀10 H7 (", "+0.015", "0", ")"} <= dims_text  # a fit's limits stacked (ISO 129-1 §8)
    root = ET.fromstring(write_svg(sh).encode())
    layer = next(g for g in root if g.get("id") == "dims")
    assert layer.find(NS + "g").get("stroke-width") == "0.25"


def test_sections_and_notes_from_drawing_join_the_given_ones(rig, drawn):
    r, _, _ = rig
    sh, _ = drawn
    assert "A" in {v.key for v in sh.views}
    assert "1. Break sharp edges 0.2" in {p.text for p in sh.frame if isinstance(p, Text)}
    both, _ = part_drawing(r, "sub.p", r.profile, sections=[Section("B", "y", 0, "top")],  # part y 0: shop y 30
                           details=[Detail("C", (20, 20), 6, 5, "top")])
    assert {"A", "B", "C"} <= {v.key for v in both.views}
    with pytest.raises(AicadError) as e:
        part_drawing(r, "sub.p", r.profile, sections=[Section("A", "y", 30, "front")])
    assert e.value.code == "bad-drawing-args" and "label A is used twice" in str(e.value)


def test_declared_runs_drawing_and_resolves(rig):
    r, node, frame = rig
    decls = run_drawing(node)
    assert [type(d).__name__ for d in decls] == ["Dim"] * 9 + ["Section", "Note"]
    assert [d["value"] for d in declared(r, node, frame)] == pytest.approx(
        [d["value"] for d in resolve_dims(r, node, frame, decls[:9])])


@pytest.mark.parametrize("dim, code, words", [
    (Dim.distance("nope", "body.top"), "unknown-path", "nope"),
    (Dim.distance("rig.other.body.top", "body.top"), "unknown-path", "is not of rig.sub.p"),
    (Dim.diameter("body.top"), "not-measurable", "no diameter"),
    (Dim.angle("body", "body.top"), "ambiguous-measure", "different normals"),
    (Dim.distance("body.top", "body.bottom", view="top"), "bad-drawing-args", "end on; put it in front"),
    (Dim.distance("body.top", "body.bottom", view="iso"), "bad-drawing-args", "cannot go in the iso"),
    (Dim.distance("body.top", "body.bottom", view="right"), "bad-drawing-args", "not drawn"),
    (Dim.distance("body.top", "body.bottom", along="x"), "bad-drawing-args", "along= is for two parallel hole axes"),
    (Dim.distance("cb[0]", "bore", along="z"), "bad-drawing-args", "no distance along it"),
    (Dim.distance("body.top", "body.top"), "bad-drawing-args", "one plane"),
    (Dim.angle("body.top", "body.bottom"), "bad-drawing-args", "parallel"),
    (Dim.diameter("bore", view="right"), "bad-drawing-args", "not drawn"),
    (Dim.diameter("bore", fit="H7x"), "bad-fit", "H7x"),
])
def test_refusals(rig, dim, code, words):
    r, node, frame = rig
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [dim], ["front", "top"])
    assert e.value.code == code and words in str(e.value), str(e.value)


def test_a_plane_through_a_holes_axis_is_no_distance():
    class Through(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 10 * mm)
            self.bore = Holes(10 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.step = Box(30 * mm, 40 * mm, 4 * mm).at(15 * mm, 0 * mm, 10 * mm)

    r = build(Through(), checks=False)
    with pytest.raises(AicadError, match="the axis lies in the plane, so there is no distance") as e:
        resolve_dims(r, r.built, shop_frame(r.built, r.profile), [Dim.distance("step.left", "bore")])
    assert e.value.code == "bad-drawing-args"


def test_a_view_that_sees_it_end_on_names_one_that_shows_it(rig):
    r, node, frame = rig
    (got,) = resolve_dims(r, node, frame, [Dim.distance("body.left", "body.right")], ["top"])
    assert got["view"] == "top" and got["value"] == pytest.approx(100, abs=1e-6)
    with pytest.raises(AicadError) as e:
        resolve_dims(r, node, frame, [Dim.distance("body.top", "body.bottom")], ["top"])
    assert "no drawn view shows it (top)" in str(e.value) and "add it with views=" in str(e.value)


def test_declarations_refuse_bad_arguments():
    for make in (lambda: Dim.distance("a", "b", along="w"), lambda: Dim.diameter("a", fit=7),
                 lambda: Dim.diameter("a", fit="H7", tol=0.05),
                 lambda: Dim.distance("a", "b", view=3), lambda: Dim.distance("a", "b", tol="x"),
                 lambda: Note(""), lambda: aicad.Auto("no")):
        with pytest.raises(AicadError) as e:
            make()
        assert e.value.code == "bad-drawing-args"
    assert Dim.distance("a", "b", tol=(0.1, 0)).tol == (0.1, 0.0) and aicad.Auto(False).on is False


class Broken(Stepped):
    def drawing(self):
        yield Dim.distance(self.body.top, self.body.bottom)
        yield 1 / 0  # marker: drawing-raises


class Junk(Stepped):
    def drawing(self):
        yield "a dimension"


def _made(cls):
    class Holder(Assembly):
        def build(self):
            self.p = cls()

    r = build(Holder(), checks=False)
    assert r.ok, r.diagnostics  # a plain build never runs drawing()
    return r


def test_a_failing_drawing_is_the_users_error_at_its_line():
    r = _made(Broken)
    with pytest.raises(AicadError) as e:
        part_drawing(r, "p", r.profile)
    assert e.value.code == "user-code-error" and "ZeroDivisionError" in str(e.value)
    assert e.value.source.endswith(f"test_dims.py:{_line('marker: drawing-raises')}")
    with pytest.raises(AicadError) as e:
        part_drawing(_made(Junk), "p", r.profile)
    assert e.value.code == "bad-drawing-args" and "must yield Dim" in str(e.value)


def _line(marker: str) -> int:
    with open(__file__) as f:
        return next(i for i, line in enumerate(f, 1) if marker in line and "_line(" not in line)


def test_drawing_is_a_part_method_and_reserved():
    assert "drawing" in PART_METHODS and tuple(Part().drawing()) == ()
    for name in ("Auto", "Detail", "Dim", "Note", "Section"):
        assert name in aicad.__all__ and getattr(aicad, name).__module__ == "aicad.drawing.decl"

    class Shadow(Part):
        def build(self):
            self.drawing = Box(10 * mm, 10 * mm, 10 * mm)

    r = build(Shadow(), checks=False)
    assert not r.ok and any("drawing" in d.message for d in r.diagnostics)
