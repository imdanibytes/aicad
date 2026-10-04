"""The webs `aicad review` measures (1e Task 8, Decision 35): the thinnest
material between two faces that share no edge or vertex, round a hole, an
insert or a boss and behind a holed face, which `thin_walls` (flat opposite
faces, one point at the centre of their overlap) never sees; and the parts
of an assembly with no loaded port. `lint.webs` is not called by the build."""
import json
import math
import shutil
from pathlib import Path

import pytest

from aicad import Box, Chamfer, Cylinder, Fillet, Holes, Part, Shell, build, mm
from aicad.cli import main
from aicad.core.graph import ModelError
from aicad.kernel import lint
from aicad.kernel.evaluate import evaluate
from aicad.kernel.lint import thin_walls, webs

PROJECT = (Path(__file__).parent / "fixtures" / "projects" / "review").resolve()
SKILLS = (Path(__file__).parent / "fixtures" / "review_skills").resolve()


def shape(part: Part):
    return evaluate(part).local_body.shape


def thicknesses(found) -> list[float]:
    return sorted(round(t, 6) for t, *_ in found)


class Counterbore(Part):
    """A 2.4mm-walled box, its floor holed by an 8mm counterbore 1.6mm deep from outside and a 4mm recess
    (narrower) 0.8mm deep from inside: a stepped hole whose counterbore floor leaves a 0.8mm web."""

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2.4 * mm)
        self.cbore = Holes(8 * mm, 1.6 * mm).through(self.body.bottom)
        self.recess = Holes(4 * mm, 0.8 * mm).through(self.cavity.inner(self.body.bottom))


class TwoHoles(Part):
    def build(self):
        self.body = Box(30 * mm, 20 * mm, 5 * mm)
        self.holes = Holes(3 * mm, at=[(-2.2 * mm, 0 * mm), (2.2 * mm, 0 * mm)]).through(self.body.top)


class Boss(Part):
    def build(self):
        self.base = Box(30 * mm, 30 * mm, 3 * mm)
        self.boss = Cylinder(3.5 * mm, 6 * mm).on(self.base.top)
        self.hole = Holes(3.5 * mm, 5 * mm).through(self.boss.top)


class Plain(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)


class Chamfered(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.hole = Holes(3 * mm).through(self.body.top)
        self.mouth = Chamfer(0.5 * mm, edges_between=(self.body.top, self.hole.wall))


class Rounded(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.round = Fillet(1 * mm, edges_of=self.body.top)


def test_a_counterbore_against_an_inside_recess_leaves_a_web_thin_walls_misses():
    body = shape(Counterbore())
    found = webs(body, 2.0)
    assert thicknesses(found) == [pytest.approx(0.8)]
    t, a, b, at = min(found, key=lambda w: w[0])
    assert all(isinstance(c, float) for c in at) and len(at) == 3
    # the reason for webs: thin_walls' one point at the centre of the overlap lies in the hole
    assert not any(abs(t - 0.8) < 1e-6 for t, *_ in thin_walls(body, 2.0))


def test_two_holes_close_together_leave_the_web_between_them():
    assert thicknesses(webs(shape(TwoHoles()), 2.0)) == [pytest.approx(1.4)]


def test_a_boss_round_a_hole_is_a_web():
    assert thicknesses(webs(shape(Boss()), 2.0)) == [pytest.approx(1.75)]


def test_a_blind_holes_floor_rim_against_the_bosss_root_is_no_web():
    # the rim of the hole's floor and the base's top round the boss are nearest all round (2.02mm, at 30deg
    # to both normals): the mean of those solutions lies on the axis, on no nearest segment, so is no web
    found = webs(shape(Boss()), 2.5)
    assert thicknesses(found) == [pytest.approx(1.75)]  # the radial wall only
    assert not any(math.hypot(at[0], at[1]) < 1.0 for *_, at in found)


def test_a_plain_2mm_walled_box_has_no_web_under_2mm():
    body = shape(Plain())
    assert webs(body, 2.0) == []
    assert min(thicknesses(webs(body, 4.0))) == pytest.approx(2.0)  # its walls, found under a larger bound


def test_adjacent_faces_and_rounded_edges_are_no_web():
    # a chamfered hole mouth: the hole's wall and the top meet through the chamfer, never through material
    assert webs(shape(Chamfered()), 2.0) == []
    # a rounded edge: the top and a side face across a 1mm fillet are a corner, not a web
    assert webs(shape(Rounded()), 2.0) == []


def test_the_build_never_calls_webs(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the build called lint.webs")

    monkeypatch.setattr(lint, "webs", refuse)
    result = build(Counterbore())
    assert result.built is not None
    assert not [d for d in result.diagnostics if d.level == "error"]


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(PROJECT, tmp_path / "review"))
    monkeypatch.chdir(root)
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(SKILLS))
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY", raising=False)
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    return root


def _review(capsys, *argv) -> dict:
    main(["review", "parts/case.py", "--json", *argv])
    return {i["id"]: i for i in json.loads(capsys.readouterr().out)["items"]}


def test_the_review_of_the_case_names_the_web_between_its_holes(project, capsys):
    items = _review(capsys)
    walls = items["designing-for-fdm/walls"]
    assert walls["status"] in ("fails", "needs-judgement")
    [web] = [e for e in walls["evidence"] if e.startswith("web ")]
    # the two walls share their name (one Holes, no index to tell them apart): each carries its number,
    # as aicad query numbers the part's faces
    assert web.startswith("web 1.4mm between housing.case.holes.wall (#10) and housing.case.holes.wall (#11) at (")
    assert web.endswith("under 2mm: a screw, insert or clamp load through it needs 2mm")
    assert walls["look"][0].startswith("measure each hole's, insert's and boss's wall")
    # under the project's min_wall (1.2mm, overridden to 1.5mm) the same web fails
    (project / "project.toml").write_text((project / "project.toml").read_text().replace("1.2mm", "1.5mm"))
    walls = _review(capsys)["designing-for-fdm/walls"]
    assert walls["status"] == "fails" and any(e.endswith("under min_wall 1.5mm") for e in walls["evidence"])


def test_an_assemblys_placed_part_with_no_loaded_port_is_listed_under_loads(project, capsys):
    loads = _review(capsys)["designing-an-object/loads"]
    assert loads["status"] == "needs-judgement"
    assert "housing.lid: no port states a load (it carries or is carried?)" in loads["evidence"]
    assert not any(e.startswith("housing.case:") for e in loads["evidence"])  # its rim states one


def test_webs_that_raise_need_judgement_and_never_fail_the_review(project, capsys, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("BRepExtrema gave up")

    monkeypatch.setattr(lint, "webs", broken)
    code = main(["review", "parts/case.py", "--json"])
    out = json.loads(capsys.readouterr().out)
    walls = {i["id"]: i for i in out["items"]}["designing-for-fdm/walls"]
    assert code == 0 and "error" not in out
    assert walls["status"] == "needs-judgement"
    assert "webs could not be measured: BRepExtrema gave up" in walls["evidence"]


def test_a_build_with_an_error_measures_no_webs(project, capsys, monkeypatch):
    def erring(*args):  # a lint that cannot run: an error diagnostic, the geometry still built
        raise ModelError("a lint that cannot run", path="housing.case", code="bad-feature-args")

    calls = []
    monkeypatch.setattr(lint, "_unused_ports", erring)
    monkeypatch.setattr(lint, "webs", lambda *args: calls.append(args) or [])
    code = main(["review", "parts/case.py", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["build"]["errors"] == 1
    assert calls == []
    walls = {i["id"]: i for i in out["items"]}["designing-for-fdm/walls"]
    assert walls["evidence"] == ["the build has errors: review it once it builds"]
