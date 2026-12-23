"""Sizes, datums and tolerances through a STEP file: written, read back, and written again as source."""
import re

import pytest

from aicad import Assembly, Cylinder, Extrude, Length, Part, Sketch, build, deg, mm
from aicad.kernel import pmi
from aicad.kernel.evaluate import Built
from aicad.kernel.export import _with_bodies, export
from aicad.kernel.step_source import project
from aicad.kits import gdt
from aicad.kits.gdt.kernel.step_marks import lines
from aicad.pmi_text import DatumFace, ZoneMark
from aicad.project import build_file
from tests.gdt.rigs import Rig, Shaft

A = DatumFace((1,), "A")


@pytest.fixture(scope="module")
def rig(tmp_path_factory):
    """`(the build, its STEP file)`."""
    built = build(Rig(), checks=False)
    out = export(built, "step", out_dir=tmp_path_factory.mktemp("rig"))
    return built, out["files"][0]["path"]


def marks_in(path) -> list:
    doc, reader = pmi.read(path)
    marks, notes = pmi.taken(doc, reader, path)
    assert notes == []
    return [set(m) for m in marks.values()]


def nodes(built: Built) -> list:
    return list(_with_bodies(built))


def test_every_part_reads_back_as_it_was_said(rig):
    built, path = rig
    base, plug, shaft, _ = [set(pmi.marks_of(n)) for n in nodes(built.built)]
    assert len(shaft) == 11
    assert sorted(map(len, marks_in(path))) == sorted(map(len, (base, plug, shaft)))
    assert all(marks in (base, plug, shaft) for marks in marks_in(path))


def test_the_file_itself_has_the_limits_with_their_signs(rig):
    """Read as text, not through the kernel, whose writer and reader were wrong the same way (OCCT-1082)."""
    text = " ".join(open(rig[1], encoding="latin-1").read().split())
    entity = dict(re.findall(r"#(\d+) ?= ?([^;]*);", text))
    value = {k: float(m.group(1)) for k, v in entity.items() if (m := re.match(r"MEASURE_WITH_UNIT\(([-+.\dE]+),", v))}
    limits = {tuple(value[i] for i in re.findall(r"#(\d+)", v)) for v in entity.values() if v.startswith("TOLERANCE_VALUE")}
    assert (0.002, 0.015) in limits  # k6
    assert (-0.02, -0.007) in limits  # g6
    assert "SI_UNIT($,.METRE.)" not in text


def test_each_part_has_datums_of_its_own(rig):
    text = " ".join(open(rig[1], encoding="latin-1").read().split())
    assert len(re.findall(r"= ?DATUM\(", text)) == 2 + 2 + 3  # base, plug, shaft
    assert "@" not in "".join(re.findall(r"= ?DATUM\([^;]*;", text))


@pytest.mark.parametrize("place", [0, 2, 3])
def test_a_part_alone_carries_its_marks(rig, tmp_path, place):
    built, _ = rig
    node = nodes(built.built)[place]
    alone = export(built, "step", part=node.part.path, out_dir=tmp_path)["files"][0]["path"]
    assert marks_in(alone) == [set(pmi.marks_of(node))]


def test_alike_bodies_with_other_tolerances_are_two_products(tmp_path):
    class Rod(Part):
        process, material = "cnc", "steel"
        fine: Length = 0.01 * mm

        def build(self):
            self.a = Cylinder(10 * mm, 20 * mm)
            gdt.cylindrical(self, self.a, self.fine)

    class Two(Assembly):
        def build(self):
            self.rods = [Rod(), Rod(fine=0.02 * mm).at(50 * mm, 0 * mm)]

    out = export(build(Two(), checks=False), "step", out_dir=tmp_path)["files"][0]
    assert out["products"] == 3
    assert {m.t for marks in marks_in(out["path"]) for m in marks} == {0.01, 0.02}


def test_a_file_that_reads_back_otherwise_is_refused(monkeypatch, tmp_path):
    """Each file is read again before it is handed over: here the writer's datum names are left as they were."""
    monkeypatch.setattr(pmi, "finished", lambda text, marks: text)
    out = export(build(Shaft(), checks=False), "step", out_dir=tmp_path)
    assert out["error"]["code"] == "export-failed" and "not those of the model" in out["error"]["message"]


def test_a_part_with_nothing_said_is_written_as_before(tmp_path):
    class Plain(Part):
        process, material = "cnc", "steel"

        def build(self):
            self.a = Cylinder(10 * mm, 20 * mm)

    path = export(build(Plain(), checks=False), "step", out_dir=tmp_path)["files"][0]["path"]
    assert "AUTOMOTIVE_DESIGN" in open(path).read()  # AP214, with no reading back


def test_a_step_assembly_becomes_source_that_says_the_same(rig, tmp_path):
    built, path = rig
    made = project(path, tmp_path)
    assert (made["parts"], made["assemblies"], made["notes"]) == (3, 1, [])
    again = build_file(made["main"], root=tmp_path, checks=False)
    assert again.ok
    for was, now in zip(nodes(built.built), nodes(again.built), strict=True):
        assert [b for b in _box(now)] == pytest.approx([b for b in _box(was)], abs=1e-5)
        said, read = (sorted(re.sub(r"faces=\([^)]*\)", "", str(m)) for m in pmi.marks_of(n)) for n in (was, now))
        assert _apart(said) == _apart(read)


def test_a_profile_on_a_cone_is_in_the_file(tmp_path):
    class Nose(Part):
        process, material = "cnc", "steel"

        def build(self):
            self.a = Extrude(Sketch.circle(10 * mm), 20 * mm, taper=5 * deg)
            gdt.profile(self, self.a.side, 0.1 * mm)

    built = build(Nose(), checks=False)
    assert [(m.kind, m.t) for m in pmi.marks_of(built.built)] == [("profile", 0.1)]
    out = export(built, "step", out_dir=tmp_path)["files"][0]["path"]
    assert marks_in(out) == [set(pmi.marks_of(built.built))]


@pytest.mark.parametrize("marks, kept, why", [
    ([ZoneMark((0,), "position", 0.1, to=("B",))], 0, "datum B is not on the faces"),
    ([ZoneMark((0,), "parallel", 0.1)], 0, "from no datums"),
    ([ZoneMark((0,), "flat", 0.0)], 0, "a zone of no width"),
    ([A, ZoneMark((0,), "position", 0.1, to=("A",), mmc=True)], 1, "held to at every size"),
    ([A, ZoneMark((0,), "position", 0.3, to=("A",)), ZoneMark((0,), "position", 0.1, to=("A",))], 1, "the tighter is kept"),
], ids=["datum elsewhere", "no datums", "no width", "no size", "twice"])
def test_what_gdt_would_refuse_is_a_note(marks, kept, why):
    notes = []
    said = [x for x in lines(marks, lambda m: "f", notes) if not x.startswith(("from ", "gdt.datum"))]
    assert len(said) == kept and why in notes[0]
    assert not said or ("0.1*mm" in said[0] and "mmc" not in said[0])


def _box(node):
    from aicad.kernel.faces import bounds

    return bounds(node.body.shape)


def _apart(marks: list) -> set:
    """A pattern's one tolerance comes back as one for each hole, so marks are compared as a set."""
    return set(marks)
