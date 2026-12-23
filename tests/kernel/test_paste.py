"""A solid joined along the faces it shares (`kernel.paste`), and when an `until=` add is (`kernel.until.joined`)."""
import gzip
from pathlib import Path

import pytest
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepTools import BRepTools
from OCP.TopoDS import TopoDS, TopoDS_Iterator, TopoDS_Shape

from aicad import Cylinder, Datum, Extrude, Part, Sketch, mm
from aicad.kernel import until
from aicad.kernel.embedded import clear_of
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, sound_solid, surface_props, volume
from aicad.kernel.ops import cylinder
from aicad.kernel.paste import _pieces
from aicad.kernel.tagged import KernelOpError


DATA = Path(__file__).parents[1] / "occt" / "data"


class Boss(Part):
    """A boss grown down onto a round bar's side."""

    def build(self):
        self.bar = Cylinder(20 * mm, 60 * mm)
        self.above = Datum.frame(at=(30 * mm, 0 * mm, 30 * mm), normal="-x")
        self.boss = Extrude(Sketch.circle(5 * mm).on(self.above), until="next")


def no_union(monkeypatch):
    def fails(body, tool, feature):
        raise KernelOpError(feature, "boolean fuse failed: result is not a valid solid")
    monkeypatch.setattr(until, "fuse", fails)


def test_an_outline_lying_in_a_face_splits_it(tmp_path):
    path = tmp_path / "shapes.brep"
    path.write_bytes(gzip.decompress((DATA / "occt_1032_face_and_outline.brep.gz").read_bytes()))
    shape = TopoDS_Shape()
    BRepTools.Read_s(shape, str(path), BRep_Builder())
    children = TopoDS_Iterator(shape)
    face = TopoDS.Face(children.Value())
    children.Next()
    cap = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), TopoDS.Wire(children.Value())).Face()
    areas = sorted(surface_props(f).Mass() for f in _pieces(face, [cap]))
    assert len(areas) == 2 and areas[0] == pytest.approx(547, abs=0.5)


def test_where_the_union_fails_a_boss_is_pasted_on_the_face_it_ends_on(monkeypatch):
    joined = evaluate(Boss()).body
    no_union(monkeypatch)
    pasted = evaluate(Boss()).body
    assert sound_solid(pasted.shape)
    assert volume(pasted.shape) == pytest.approx(volume(joined.shape), rel=1e-6)
    names = [sorted(str(t) for tags in b.table.faces.values() for t in tags) for b in (joined, pasted)]
    assert names[0] == names[1] and len(faces_of(joined.shape)) == len(faces_of(pasted.shape))


def test_a_boss_that_runs_into_the_body_is_not_pasted(monkeypatch):
    no_union(monkeypatch)
    monkeypatch.setattr(until, "clear_of", lambda solid, body: False)
    with pytest.raises(KernelOpError, match="boolean fuse failed"):
        evaluate(Boss())


def test_clear_of_reads_touching_apart_from_overlapping():
    bar = cylinder("bar", 10, 40).shape
    assert clear_of(cylinder("on", 5, 10, at=(0, 0, 40)).shape, bar)
    assert not clear_of(cylinder("in", 5, 10, at=(0, 0, 35)).shape, bar)
    assert not clear_of(cylinder("round", 20, 60, at=(0, 0, -10)).shape, bar)
