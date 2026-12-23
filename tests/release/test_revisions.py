"""Released parts: what a file froze stays, and a new revision does wherever the old one did."""
from pathlib import Path

import pytest

from aicad.kits import release
from aicad.project import build_file

DESIGN = '''
from aicad import *
from aicad.kits import gdt, release


class Base(Part):
    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.b = Box(100*mm, 60*mm, 20*mm)
        self.h = Holes(hole.bore(20*mm, fit="slide"), depth=15*mm).through(self.b.top)


class Plug(Part):
    process, material = "cnc", "<material>"

    def build(self):
        self.f = Cylinder(20*mm, <flange>)
        self.s = Cylinder(10*mm, <length>).at(0*mm, 0*mm, -<length>)
        self.fit(self.s, "<fit>")
        gdt.datum(self, "A", self.f.bottom)
        gdt.perpendicular(self, self.s, <square>, "A")
        release.part_number(self, "T-002", <revision>)
        <more>


class Rig(Assembly):
    def build(self):
        self.base = Base()
        self.plug = Plug().at(0*mm, 0*mm, 20*mm)
        relate(self.plug.f.bottom, self.base.b.top, "rests")
        relate(self.plug.s, self.base.h, "slides")

    def checks(self):
        yield release.revisions_ok(self)


__main_part__ = Rig
'''
AS_IS = {"material": "aluminium_6061", "flange": "8*mm", "length": "10*mm", "fit": "g6", "square": "0.02*mm",
         "revision": '"A"', "more": "pass"}
B = {"revision": '"B", was="A"'}


@pytest.fixture
def design(tmp_path):
    """`design(**changes)`: the rig built with the plug changed so, in one project."""
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()

    def built(**changes):
        text = DESIGN
        for key, value in {**AS_IS, **changes}.items():
            text = text.replace(f"<{key}>", value)
        (tmp_path / "parts" / "rig.py").write_text(text)
        return build_file("parts/rig.py", root=tmp_path, level="medium")

    return built


@pytest.fixture
def released(design):
    """The same, with the plug's revision A released."""
    path, = release.freeze(design())
    assert Path(path).name == "T-002-A.step"
    return design


def verdict(result):
    return next(c for c in result.checks if c.name.startswith("release.revisions_ok"))


def test_a_part_not_released_yet_is_said_to_be(design):
    assert "is not released yet" in verdict(design()).message


def test_a_released_part_is_as_released(released):
    got = verdict(released())
    assert got.status == "pass" and "is as released" in got.message


@pytest.mark.parametrize("change, said", [
    ({"length": "12*mm"}, "gone, moved or of another size"),
    ({"fit": "g5"}, "-0.007/-0.016 was not said"),
    ({"square": "0.01*mm"}, "perpendicularity 0.01 to A was not said"),
    ({"material": "brass"}, "is now of brass"),
])
def test_a_released_revision_cannot_change(released, change, said):
    got = verdict(released(**change))
    assert (got.status, got.code) == ("fail", "release-changed") and said in got.message


@pytest.mark.parametrize("change", [
    {"fit": "g5"},
    {"square": "0.01*mm"},
    {"more": 'self.x = Holes(hole.bore(4*mm, fit="slide"), at=[(15*mm, 0*mm)], depth=3*mm).through(self.f.top)'},
    {"flange": "9*mm"},  # no part meets its top, and nothing was promised of it
])
def test_a_revision_that_does_wherever_the_old_one_did_passes(released, change):
    got = verdict(released(**B, **change))
    assert got.status == "pass" and "does wherever A did" in got.message
    assert ("asks more than A" in got.message) == ("fit" in change or "square" in change)
    assert ("larger by" in got.message) == ("flange" in change)


@pytest.mark.parametrize("change, said", [
    ({"fit": "f7"}, "was held to -0.007/-0.02 and is now -0.02/-0.041"),
    ({"square": "0.03*mm"}, "nothing holds rig.plug.s perpendicularity 0.02 to A"),
    ({"length": "9*mm"}, "does not reach as far"),
    ({"material": "brass"}, "is now of brass"),
])
def test_a_revision_that_does_not_is_another_part(released, change, said):
    got = verdict(released(**B, **change))
    assert (got.status, got.code) == ("fail", "release-breaks")
    assert said in got.message and "new part number" in got.message


def test_a_release_is_never_written_over(released):
    assert release.freeze(released()) == []


def test_only_a_build_that_passed_is_released(released):
    with pytest.raises(Exception, match="checks ran and passed"):
        release.freeze(released(fit="g5"))


def test_a_revision_replaces_one_that_was_released(design):
    assert "bad-release" in [d.code for d in design(revision='"C", was="B"').diagnostics]


CAST = '''self.lug = Extrude(Sketch.ellipse(30*mm, 18*mm).on(self.f.top), 20*mm, taper=2*deg)
        self.pocket = Extrude(Sketch.slot(12*mm, 5*mm).on(self.lug.end), 12*mm, cut=True, taper=2*deg)
        self.root = Fillet(1*mm, edges_between=(self.pocket.side, self.pocket.end))'''


def test_drafted_and_filleted_faces_read_back_as_the_same(design):
    """STEP may keep a face as another kind of surface, its edges cut and run another way: it is the same face."""
    release.freeze(design(more=CAST))
    again, = [c for c in design(more=CAST).checks if "revisions_ok" in c.name]
    assert again.status == "pass" and "is as released" in again.message
