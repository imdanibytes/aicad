"""`aicad export --each` (M6a Task 7, spec §5, §9 criterion 4): one file per part with a body, each in its print
pose (print_direction up, its lowest point on z = 0, its footprint centred), a pattern of identical parts one file
with its count, tools and bodiless parts left out; and `aicad test --root`."""
import struct
from pathlib import Path

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, Pose, build, joint, mm
from aicad.cli import main
from aicad.core.boolean import Tool
from aicad.kernel.export import export
from aicad.profile import Profile


def stl_points(path: Path) -> list[tuple[float, float, float]]:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


def extent(points) -> tuple:
    return tuple(min(p[i] for p in points) for i in range(3)) + tuple(max(p[i] for p in points) for i in range(3))


class Case(Part):
    """A 40 x 30 x 15mm tub, floor on the bed, its rim the port."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.port("rim", self.body.top)


class Lid(Part):
    """A 40 x 30 x 2mm plate with a 3mm lip, modelled plate down: in the assembly it lies on the rim, upside down."""

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(30 * mm, 20 * mm, 3 * mm).on(self.plate.top)
        self.port("seat", self.plate.top)


class Post(Part):
    def build(self):
        self.body = Cylinder(2 * mm, 6 * mm)


class Cutter(Tool):
    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)


class Kit(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)
        self.posts = Post().at_each([Pose(30 * mm, 0 * mm), Pose(40 * mm, 0 * mm), Pose(50 * mm, 0 * mm)])
        self.cutter = Cutter().at(100 * mm, 0 * mm, 0 * mm)


def test_each_part_is_written_in_its_print_pose(tmp_path):
    out = export(build(Kit()), "stl", out_dir=tmp_path, each=True)
    assert out["each"] is True and "error" not in out, out
    files = {f["part"]: f for f in out["files"]}
    assert set(files) == {"kit.case", "kit.lid", "kit.posts"}  # the tool is left out
    assert files["kit.posts"]["count"] == 3 and files["kit.case"]["count"] == 1
    for name, f in files.items():
        assert f["path"] == str((tmp_path / "print" / f"{name}.stl").resolve()) and f["triangles"] > 0
    x0, y0, z0, x1, y1, z1 = extent(stl_points(tmp_path / "print" / "kit.lid.stl"))
    assert z0 == pytest.approx(0, abs=1e-5) and z1 == pytest.approx(5, abs=1e-5)  # plate on the bed, lip up
    assert (x0 + x1) / 2 == pytest.approx(0, abs=1e-5) and (y0 + y1) / 2 == pytest.approx(0, abs=1e-5)
    assert out["triangles"] == sum(f["triangles"] for f in out["files"])


def test_the_print_direction_turns_each_part(tmp_path):
    result = build(Kit(), Profile(print_direction=(0, 0, -1)))
    export(result, "stl", out_dir=tmp_path, each=True)
    x0, y0, z0, x1, y1, z1 = extent(stl_points(tmp_path / "print" / "kit.lid.stl"))
    assert (z0, z1) == (pytest.approx(0, abs=1e-5), pytest.approx(5, abs=1e-5))
    # printed lip down: the lip, 30 x 20mm, is now the bottom layer
    bottom = [p for p in stl_points(tmp_path / "print" / "kit.lid.stl") if abs(p[2]) < 1e-5]
    assert max(abs(p[0]) for p in bottom) == pytest.approx(15, abs=1e-5)


def test_part_and_each_export_that_subtree(tmp_path):
    out = export(build(Kit()), "3mf", part="kit.lid", out_dir=tmp_path, each=True)
    assert [f["part"] for f in out["files"]] == ["kit.lid"] and out["files"][0]["path"].endswith("print/kit.lid.3mf")


def test_step_each_writes_one_file_per_part(tmp_path):
    out = export(build(Kit()), "step", out_dir=tmp_path, each=True)
    assert sorted(f["part"] for f in out["files"]) == ["kit.case", "kit.lid", "kit.posts"] and "triangles" not in out


PROJECT = '''from aicad import Assembly, Box, Part, joint, mm


class Case(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.port("rim", self.body.top)


class Lid(Part):
    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.port("seat", self.plate.top)


class Kit(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)


__main_part__ = Kit
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "kit"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "kit.py").write_text(PROJECT)
    monkeypatch.chdir(tmp_path)
    return root


def test_the_cli_lists_each_file_with_its_part(project, capsys):
    assert main(["export", "parts/kit.py", "--root", str(project), "--format", "stl", "--each"]) == 0
    lines = capsys.readouterr().out.splitlines()
    [lid] = [line for line in lines if line.startswith("wrote ") and "print/kit.lid.stl" in line]
    assert lid.split("  ")[2] == "kit.lid" and lid.endswith("triangles"), lid


def test_test_takes_root_as_its_dir_does(project, capsys):
    assert main(["test", "--root", str(project)]) == 0
    by_root = capsys.readouterr().out.splitlines()
    assert main(["test", str(project)]) == 0
    by_dir = capsys.readouterr().out.splitlines()
    assert by_root[0].startswith("parts/kit.py  ok") and by_root[-1] == by_dir[-1] == "ok — 1 part passed"


def test_test_refuses_two_different_projects(project, tmp_path, capsys):
    assert main(["test", str(project), "--root", str(tmp_path)]) == 2
    assert "give the project as DIR or --root, not both" in capsys.readouterr().err
