"""`aicad export --each` (M6a Task 7, spec §5, §9 criterion 4): one file per part with a body, each in its print
pose (print_direction up, its lowest point on z = 0, its footprint centred), a pattern of identical parts one file
with its count, tools and bodiless parts left out; and `aicad test --root`."""
import struct
from pathlib import Path

import anyio
import pytest

from aicad import Assembly, Box, Cylinder, Part, Pose, build, joint, mm
from aicad.cli import main
from aicad.client import WorkerClient
from aicad.core.boolean import Cut, Tool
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


# --- fix round 1 ------------------------------------------------------------------------------------


class Column(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 40 * mm)


class Notcher(Tool):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)


class Row(Assembly):
    """Two columns of one pattern, each notched by its own Cut: posts[0] on its +x face; posts[1] on its -x face
    (`mirror`) or, like posts[0], on its +x face."""

    mirror = True

    def build(self):
        self.posts = Column().at_each([(x * mm, 0 * mm, 0 * mm) for x in (0, 20)])
        self.n0 = Notcher().at(5 * mm, 0 * mm, 18 * mm)
        self.n1 = Notcher().at((15 if self.mirror else 25) * mm, 0 * mm, 18 * mm)
        self.c0 = Cut(self.posts[0], by=self.n0)
        self.c1 = Cut(self.posts[1], by=self.n1)


class SameRow(Row):
    mirror = False


def test_instances_cut_differently_are_each_their_own_file(tmp_path):
    out = export(build(Row()), "stl", out_dir=tmp_path, each=True)
    assert [(f["part"], f["count"]) for f in out["files"]] == [("row.posts", 1), ("row.posts[1]", 1)], out
    assert (tmp_path / "print" / "row.posts[1].stl").is_file()


def test_instances_cut_alike_are_one_file(tmp_path):
    out = export(build(SameRow()), "stl", out_dir=tmp_path, each=True)
    assert [(f["part"], f["count"]) for f in out["files"]] == [("same_row.posts", 2)], out


def test_one_instance_is_written_under_its_own_path(tmp_path):
    out = export(build(Kit()), "stl", part="kit.posts[1]", out_dir=tmp_path, each=True)
    assert [(f["part"], f["count"]) for f in out["files"]] == [("kit.posts[1]", 1)], out
    assert out["files"][0]["path"] == str((tmp_path / "print" / "kit.posts[1].stl").resolve())


class Knob(Part):
    """A 10mm cube with a 2mm nub on its +x face."""

    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.nub = Box(2 * mm, 2 * mm, 2 * mm).on(self.base.right)


@pytest.mark.parametrize("direction, nub_up", [((1, 0, 0), True), ((-1, 0, 0), False)])
def test_a_horizontal_print_direction_lands_the_right_way_up(tmp_path, direction, nub_up):
    out = export(build(Knob(), Profile(print_direction=direction)), "stl", out_dir=tmp_path, each=True)
    points = stl_points(Path(out["files"][0]["path"]))
    x0, y0, z0, x1, y1, z1 = extent(points)
    assert (z0, z1) == (pytest.approx(0, abs=1e-5), pytest.approx(12, abs=1e-5))
    assert (x0 + x1) / 2 == pytest.approx(0, abs=1e-5) and (y0 + y1) / 2 == pytest.approx(0, abs=1e-5)
    top = [p for p in points if abs(p[2] - z1) < 1e-5]
    bottom = [p for p in points if abs(p[2]) < 1e-5]
    small, large = (top, bottom) if nub_up else (bottom, top)
    assert max(p[0] for p in small) - min(p[0] for p in small) == pytest.approx(2, abs=1e-5)  # the nub's face
    assert max(p[0] for p in large) - min(p[0] for p in large) == pytest.approx(10, abs=1e-5)  # the cube's


def test_test_takes_a_dir_inside_the_root_it_names(project, capsys):
    assert main(["test", str(project / "parts"), "--root", str(project)]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "ok — 1 part passed"


@pytest.fixture(scope="module")
def tools():
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


def call(tool, **params):
    return anyio.run(lambda: tool(**params))


def test_the_mcp_export_takes_each(tools, project):
    result = call(tools.export, file="parts/kit.py", format="stl", each=True, root=str(project))
    assert not result.is_error, result.content[0].text
    out = result.structured_content
    assert out["each"] is True and [f["part"] for f in out["files"]] == ["kit.case", "kit.lid"]
    assert all(f["path"].endswith(f"print/{f['part']}.stl") for f in out["files"])
    assert "  kit.lid  " in result.content[0].text


def test_the_mcp_test_takes_root(tools, project, tmp_path):
    result = call(tools.test, root=str(project))
    assert not result.is_error and result.content[0].text.splitlines()[-1] == "ok — 1 part passed"
    assert not call(tools.test, dir=str(project / "parts"), root=str(project)).is_error
    refused = call(tools.test, dir=str(project), root=str(tmp_path))
    assert refused.is_error and "give the project as dir or root, not both" in refused.content[0].text


class Board(Part):
    """A bought-in board: not made, not printed."""

    process = "none"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 1.6 * mm)


class Housing(Assembly):
    """A printed case and lid round a bought-in board."""

    process = "fdm"

    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)
        self.board = Board().at(0 * mm, 0 * mm, 2 * mm)


def test_each_skips_a_bought_in_part_beside_made_ones(tmp_path):
    """P4: a part of process none is not written when the export holds a part someone makes (fdm, sls, cnc); the
    reply says which, and why."""
    from aicad.replies import export_text

    out = export(build(Housing()), "stl", out_dir=tmp_path, each=True)
    assert sorted(f["part"] for f in out["files"]) == ["housing.case", "housing.lid"]
    assert out["skipped"] == [{"part": "housing.board", "process": "none", "why": "bought in"}]
    assert not (tmp_path / "print" / "housing.board.stl").exists()
    assert "skipped: housing.board (process none: bought in)" in export_text(out)


def test_each_writes_every_part_of_a_project_that_makes_none(tmp_path):
    out = export(build(Kit()), "stl", out_dir=tmp_path, each=True)  # no process anywhere: every part "none"
    assert sorted(f["part"] for f in out["files"]) == ["kit.case", "kit.lid", "kit.posts"] and "skipped" not in out


def test_each_writes_a_bought_in_part_exported_on_its_own(tmp_path):
    out = export(build(Housing()), "stl", part="housing.board", out_dir=tmp_path, each=True)
    assert [f["part"] for f in out["files"]] == ["housing.board"] and "skipped" not in out
