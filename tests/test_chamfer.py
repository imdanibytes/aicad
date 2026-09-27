"""`Chamfer(d, edges_of=face | edges_between=(a, b))`: an equal-distance
bevel, the counterpart of `Fillet`. Its faces are tagged as a fillet's are
(`<chamfer>.faces`, `<chamfer>.face[a, b]`), so they can be named, queried
and used; a chamfer too big for its faces is `feature-failed`; a countersink
is a chamfer between a plate's top and a hole's `wall`."""
import math
import re

import pytest

import aicad
from aicad import Box, Chamfer, Holes, Part, build, evaluate, mm
from aicad.core.graph import ModelError
from aicad.kernel.fingerprint import fingerprint
from aicad.kernel.measure_expr import measure
from aicad.kernel.query import query
from aicad.kernel.tagged import KernelOpError
from aicad.paths import resolve


class Bevelled(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)
        self.edge = Chamfer(2 * mm, edges_between=(self.base.top, self.base.front))


class AllRound(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)
        self.chamfer = Chamfer(1 * mm, edges_of=self.base.top)


class Countersunk(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 5 * mm)
        self.hole = Holes(4 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)
        self.sink = Chamfer(1 * mm, edges_between=(self.plate.top, self.hole.wall))


class Plain(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 5 * mm)
        self.hole = Holes(4 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.plate.top)


class Oversized(Part):
    def build(self):
        self.base = Box(20 * mm, 30 * mm, 10 * mm)
        self.chamfer = Chamfer(12 * mm, edges_between=(self.base.top, self.base.front))


def _ok(part):
    out = build(part)
    assert out.ok, str(out)
    return out


def test_chamfer_is_exported_like_fillet():
    assert "Chamfer" in aicad.__all__
    assert aicad.Chamfer is Chamfer


def test_a_box_edge_chamfer_removes_a_triangular_prism():
    out = _ok(Bevelled())
    volume = measure(out, "volume(bevelled)")["value"]["value"]
    assert volume == pytest.approx(20 * 30 * 10 - 0.5 * 2 * 2 * 20)


def test_the_chamfer_face_is_tagged_like_a_fillet_face():
    out = _ok(Bevelled())
    between = "bevelled.edge.face[bevelled.base.front, bevelled.base.top]"
    # a tag glob matches feature paths, not op names: this feature is `edge`
    assert query(out, "faces(bevelled, tag=*chamfer*)")["faces"] == []
    [face] = query(out, "faces(bevelled, tag=bevelled.edge.*)")["faces"]
    assert face["tags"] == [between, "bevelled.edge.faces"]
    assert face["type"] == "plane"
    assert face["normal"] == pytest.approx([0, -math.sqrt(0.5), math.sqrt(0.5)])
    assert face["area"]["value"] == pytest.approx(20 * 2 * math.sqrt(2))
    # the derived path resolves, as `Fillet.between` does
    p = Bevelled().record()
    assert str(resolve(p, between)) == between
    assert str(p.edge.between(p.base.top, p.base.front)) == between
    assert measure(out, f"{between}.area")["value"]["value"] == pytest.approx(40 * math.sqrt(2))


def test_the_edge_feature_base_cannot_be_built_directly():
    from aicad.core.features import _EdgeFeature

    p = Bevelled().record()
    with pytest.raises(ModelError, match="use Fillet or Chamfer"):
        _EdgeFeature(p.base.top, None)


def test_chamfer_edges_of_a_face_bevels_every_edge_of_it():
    out = _ok(AllRound())
    faces = query(out, "all_round.chamfer.faces")["faces"]
    assert len(faces) == 4 and all(f["type"] == "plane" for f in faces)
    volume = measure(out, "volume(all_round)")["value"]["value"]
    # four 1mm prisms along the top's edges, mitred at the corners
    removed = 0.5 * (2 * 20 + 2 * 30) - 4 * (1 / 3)
    assert volume == pytest.approx(20 * 30 * 10 - removed)


def test_a_countersink_is_a_chamfer_between_a_top_and_a_hole_wall():
    sunk, plain = _ok(Countersunk()), _ok(Plain())
    cones = query(sunk, "faces(countersunk, tag=*sink*)")["faces"]
    assert len(cones) == 2 and all(f["type"] == "cone" for f in cones)
    assert all("countersunk.sink.face[countersunk.hole.wall, countersunk.plate.top]" in f["tags"] for f in cones)
    ring = math.pi * (2 + 1 / 3) * 1  # the revolved 1mm x 1mm triangle, per hole (Pappus)
    before = measure(plain, "volume(plain)")["value"]["value"]
    after = measure(sunk, "volume(countersunk)")["value"]["value"]
    assert before - after == pytest.approx(2 * ring, rel=1e-6)


def test_an_oversized_chamfer_is_feature_failed_with_a_cause():
    out = build(Oversized())
    [d] = out.diagnostics
    assert d.code == "feature-failed" and d.path == "oversized.chamfer"
    assert d.message.startswith("chamfer d=12mm failed")
    assert re.fullmatch(r"adjacent face oversized\.base\.(top|front) is only 10mm wide", d.cause), d.cause


def test_an_oversized_chamfer_keeps_the_builder_status():
    try:
        evaluate(Oversized())
    except KernelOpError as err:
        assert err.code == "feature-failed"
        assert err.builder_status.startswith("BRepFilletAPI_MakeChamfer: IsDone()=False")
    else:
        raise AssertionError("the chamfer should fail")
    [d] = build(Oversized(), debug=True).diagnostics
    assert d.detail.splitlines()[0].startswith("OCCT: BRepFilletAPI_MakeChamfer: IsDone()=False")


def test_chamfer_needs_exactly_one_of_edges_of_and_edges_between():
    class Neither(Part):
        def build(self):
            self.base = Box(20 * mm, 30 * mm, 10 * mm)
            self.chamfer = Chamfer(1 * mm)

    [d] = build(Neither()).diagnostics
    assert d.code == "bad-feature-args" and "Chamfer needs exactly one of edges_of= or edges_between=" in d.message
    with pytest.raises(ModelError):
        Chamfer(0 * mm, edges_of=None, edges_between=None)


def test_chamfer_on_faces_that_share_no_edge_is_no_effect():
    class Apart(Part):
        def build(self):
            self.base = Box(20 * mm, 30 * mm, 10 * mm)
            self.chamfer = Chamfer(1 * mm, edges_between=(self.base.top, self.base.bottom))

    [d] = build(Apart()).diagnostics
    assert d.code == "no-effect" and "share no edge" in d.message


@pytest.mark.parametrize("part", [Bevelled, AllRound, Countersunk])
def test_chamfer_is_deterministic(part):
    assert fingerprint(evaluate(part())) == fingerprint(evaluate(part()))
