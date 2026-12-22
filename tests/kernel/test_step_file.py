"""`StepFile`: a STEP file's solid as a part's body (`aicad.step_file`, `aicad.kernel.step_import`)."""
import json
import textwrap

import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TopoDS import TopoDS_Compound

from aicad import build_file
from aicad.cache import BuildCache
from aicad.cli import main
from aicad.kernel.export import _step_settings
from aicad.kernel.faces import bounds, faces_of, volume

PLATE = 40 * 20 * 10
BORE = 3.141592653589793 * 9 * 10


def _plate():
    """40 x 20 x 10, its least corner at (100, 0, 0), a Ø6 bore through at (110, 10)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    box = BRepPrimAPI_MakeBox(gp_Pnt(100, 0, 0), 40, 20, 10).Shape()
    return BRepAlgoAPI_Cut(box, _rod(110, 10)).Shape()


def _rod(x, y, z=0.0, h=10.0):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), 3, h).Shape()


def _together(*shapes):
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


@pytest.fixture
def project(tmp_path):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "vendor").mkdir()

    class Project:
        root = tmp_path

        def write(self, name, shape, unit="MM"):
            from OCP.Interface import Interface_Static

            with _step_settings():
                Interface_Static.SetCVal_s("write.step.unit", unit)
                writer = STEPControl_Writer()
                writer.Transfer(shape, STEPControl_AsIs)
                writer.Write(str(tmp_path / "vendor" / name))

        def part(self, *lines, cls="Part"):
            body = textwrap.indent("\n".join(lines), " " * 8)
            (tmp_path / "parts" / "p.py").write_text(
                f"from aicad import *\n\n\nclass P({cls}):\n    def build(self):\n{body}\n")
            return str(tmp_path / "parts" / "p.py")

        def build(self, *lines, cls="Part", **kwargs):
            return build_file(self.part(*lines, cls=cls), root=str(tmp_path), **kwargs)

    p = Project()
    p.write("plate.step", _plate())
    return p


def _shape(result):
    assert result.ok, str(result)
    return result.built.body.shape


def _error(result):
    assert not result.ok
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert d.source and d.source.split(":")[-2].endswith("p.py")
    return d


def test_the_files_solid_is_the_body_and_takes_features(project):
    result = project.build('self.body = StepFile("vendor/plate.step")',
                           "self.hole = Holes(4*mm, at=[(10*mm, 0*mm)]).through(self.body.top)",
                           'self.port("seat", self.body.bottom)')
    shape = _shape(result)
    assert volume(shape) == pytest.approx(PLATE - BORE - 3.141592653589793 * 4 * 10)
    assert bounds(shape)[0] == pytest.approx(100, abs=1e-5)
    [note] = [d for d in result.diagnostics if d.code == "step-file"]
    assert note.level == "info" and "40 x 20 x 10mm" in note.message and "1 round hole " in note.message


def test_an_inch_file_is_read_in_mm(project):
    project.write("inch.step", _plate(), unit="INCH")
    assert volume(_shape(project.build('self.body = StepFile("vendor/inch.step")'))) == pytest.approx(PLATE - BORE)


def test_a_bore_split_in_halves_is_one_face(project):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse

    left = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 10, 20, 10).Shape()
    right = BRepPrimAPI_MakeBox(gp_Pnt(10, 0, 0), 10, 20, 10).Shape()
    split = BRepAlgoAPI_Fuse(left, right).Shape()
    assert len(faces_of(split)) == 10
    project.write("split.step", split)
    assert len(faces_of(_shape(project.build('self.body = StepFile("vendor/split.step")')))) == 6


def test_side_names_follow_the_parts_axes_once_placed(project):
    result = project.build('self.body = StepFile("vendor/plate.step").at(0*mm, 0*mm, 5*mm, axis="+x")',
                           'self.port("up", self.body.top)', 'self.port("side", self.body.right)')
    x0, _, z0, x1, _, z1 = bounds(_shape(result))
    from aicad.kernel.evaluate import port_frame

    up = port_frame(result.built, result.built.part.ports["up"]).frame
    side = port_frame(result.built, result.built.part.ports["side"]).frame
    assert x1 - x0 == pytest.approx(10, abs=1e-5)
    assert up.n == pytest.approx((0, 0, 1)) and up.origin[2] == pytest.approx(z1, abs=1e-5)
    assert side.n == pytest.approx((1, 0, 0)) and side.origin[0] == pytest.approx(x1, abs=1e-5)


@pytest.mark.parametrize("point", ["(110*mm, 10*mm, 5*mm)", "(113*mm, 10*mm, 2*mm)"], ids=["centre", "on it"])
def test_a_face_is_named_by_its_centre_or_a_point_on_it(project, point, capsys):
    target = project.part(f'self.body = StepFile("vendor/plate.step", faces={{"bore": {point}}})')
    assert main(["measure", target, "p.body.faces[bore].diameter", "--root", str(project.root)]) == 0
    assert "= 6mm" in capsys.readouterr().out
    assert main(["inspect", target, "p.body", "--root", str(project.root)]) == 0
    text = capsys.readouterr().out
    assert "file=vendor/plate.step" in text and "face p.body.faces[bore]  curved" in text


@pytest.mark.parametrize("point, why", [("(110*mm, 10*mm, 30*mm)", "is on no face"),
                                        ("(100*mm, 0*mm, 5*mm)", "names 2 faces")])
def test_a_point_that_names_no_one_face_is_refused(project, point, why):
    d = _error(project.build(f'self.body = StepFile("vendor/plate.step", faces={{"x": {point}}})'))
    assert d.code == "bad-step-file" and why in d.message and "nearest centres" in d.message


def test_a_side_that_ends_in_a_round_has_no_name(project):
    project.write("ball.step", BRepPrimAPI_MakeSphere(5).Shape())
    d = _error(project.build('self.body = StepFile("vendor/ball.step")',
                             "self.hole = Holes(2*mm).through(self.body.top)"))
    assert "no flat face at its top" in d.message and "faces=" in d.message


def test_a_file_of_several_solids_needs_solid(project):
    project.write("motor.step", _together(_plate(), _rod(130, 10, 10)))
    d = _error(project.build('self.body = StepFile("vendor/motor.step")'))
    assert d.code == "bad-step-file" and "2 solids" in d.message and "1: 6 x 6 x 10mm" in d.message
    one = _shape(project.build('self.body = StepFile("vendor/motor.step", solid=1)'))
    assert volume(one) == pytest.approx(BORE)
    both = _shape(project.build('self.body = StepFile("vendor/motor.step", solid=[0, 1])'))
    assert volume(both) == pytest.approx(PLATE)
    assert "has no solid 2" in _error(project.build('self.body = StepFile("vendor/motor.step", solid=2)')).message


def test_solids_that_do_not_touch_do_not_join(project):
    project.write("apart.step", _together(_plate(), _rod(0, 0)))
    d = _error(project.build('self.body = StepFile("vendor/apart.step", solid=[0, 1])'))
    assert d.code == "bad-step-file" and "do not join" in d.message


def test_a_file_that_is_no_solid_is_refused_and_prints_nothing(project, capfd):
    whole = (project.root / "vendor" / "plate.step").read_text()
    (project.root / "vendor" / "cut.step").write_text(whole[:len(whole) // 2])
    (project.root / "vendor" / "junk.step").write_text("hello")
    project.write("skin.step", faces_of(_plate())[0])
    for name, why in (("cut", "cut short"), ("junk", "not a STEP file"), ("skin", "only surfaces")):
        capfd.readouterr()
        target = project.part(f'self.body = StepFile("vendor/{name}.step")')
        assert main(["build", target, "--root", str(project.root), "--json"]) == 1
        [d] = json.loads(capfd.readouterr().out)["diagnostics"]  # OCCT's parser wrote nothing beside the reply
        assert d["code"] == "bad-step-file" and why in d["message"]


@pytest.mark.parametrize("path", ["../secret.step", "vendor/missing.step", "vendor/link.step"])
def test_a_file_outside_the_project_or_missing_is_bad_project_path(project, path):
    outside = project.root.parent / "secret.step"
    outside.write_text("ISO-10303-21;")
    (project.root / "vendor" / "link.step").symlink_to(outside)
    assert _error(project.build(f'self.body = StepFile("{path}")')).code == "bad-project-path"


@pytest.mark.parametrize("args", ['"vendor/plate.stl"', "3*mm", '"vendor/plate.step", solid=-1',
                                  '"vendor/plate.step", solid=[0, 0]', '"vendor/plate.step", solid=[]',
                                  '"vendor/plate.step", faces=["a"]', '"vendor/plate.step", faces={"a b": (0*mm, 0*mm, 0*mm)}'])
def test_wrong_arguments_are_bad_feature_args(project, args):
    assert _error(project.build(f"self.body = StepFile({args})")).code == "bad-feature-args"


def test_the_part_is_cached_and_rebuilds_when_the_file_changes(project):
    cache = BuildCache(project.root / ".aicad" / "cache")
    line = 'self.body = StepFile("vendor/plate.step", faces={"bore": (110*mm, 10*mm, 5*mm)})'
    first = project.build(line, cache=cache)
    again = project.build(line, 'self.port("seat", self.body.top)', cache=cache)
    assert volume(_shape(first)) == volume(_shape(again))
    hit = project.build(line, 'self.port("seat", self.body.top)', cache=BuildCache(project.root / ".aicad" / "cache"))
    assert volume(_shape(hit)) == pytest.approx(PLATE - BORE)
    assert [d.message for d in hit.diagnostics] == [d.message for d in again.diagnostics]
    project.write("plate.step", BRepPrimAPI_MakeBox(gp_Pnt(100, 0, 0), 40, 20, 10).Shape())
    changed = project.build('self.body = StepFile("vendor/plate.step")', 'self.port("seat", self.body.top)', cache=cache)
    assert volume(_shape(changed)) == pytest.approx(PLATE)


def test_an_assembly_cannot_hold_one(project):
    assert _error(project.build('self.body = StepFile("vendor/plate.step")', cls="Assembly")).code == "assembly-feature"


def test_an_exported_part_comes_back_the_same(project, capsys):
    target = project.part("self.base = Box(30*mm, 20*mm, 8*mm)", "self.bore = Holes(6*mm).through(self.base.top)",
                          "self.round = Fillet(2*mm, edges_of=self.base.top)")
    out = project.root / "vendor"
    assert main(["export", target, "--format", "step", "--out", str(out), "--root", str(project.root)]) == 0
    want = _shape(build_file(target, root=str(project.root)))
    got = _shape(project.build('self.body = StepFile("vendor/p.step")'))
    assert volume(got) == pytest.approx(volume(want), rel=1e-9)
    assert len(faces_of(got)) == len(faces_of(want))
