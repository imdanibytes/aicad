"""The public DSL surface and the shipped examples, built through the CLI as
a user would. Output goes to `tmp_path`; the enclosure project is copied
there first, so its build cache never lands in the repo."""
import json
import runpy
import shutil
from pathlib import Path

import pytest

import aicad
from aicad.cli import main
from aicad.kernel.faces import is_valid, plane_normal
from tests.kernel.invariants import assert_all_faces_tagged
from tests.skill_blocks import EVERY_BUILD, FDM, ends

EXAMPLES = Path(__file__).parent / "fixtures" / "projects" / "examples_1d"
BRACKET = str(EXAMPLES / "wall_bracket.py")


def run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_star_import_exposes_the_dsl():
    for name in ["Part", "Box", "Cylinder", "Holes", "Fillet", "Shell", "mate", "evaluate", "mm", "Length"]:
        assert name in aicad.__all__


# --- the wall bracket ------------------------------------------------------------------------------------


def test_wall_bracket_runs_as_a_script(capsys):
    runpy.run_path(BRACKET, run_name="__main__")
    assert capsys.readouterr().out.strip() == "ok — 2 checks passed"


def test_wall_bracket_builds_through_the_cli(capsys):
    code, out = run(capsys, "build", BRACKET)
    assert code == 0, out
    # M2d: the skills block replaces the guides line
    assert ends(out.splitlines(), [*EVERY_BUILD, FDM, ("fitting-parts", "hardware insert on wall_bracket.shelf"),
                                   ("reviewing-a-design", "checks() in wall_bracket")]) == [
        "wall_bracket  width=40mm depth=30mm height=50mm wall=4mm floor=8mm screw=M4 insert=M3_HEATSET  2 ports",
        "ok — 2 checks passed",
    ]


def test_wall_bracket_holes_come_from_the_catalog(capsys):
    code, out = run(capsys, "measure", BRACKET, "wall_bracket.wall_screws.wall.diameter")
    assert code == 0 and out.startswith("wall_bracket.wall_screws.wall.diameter = 4.8mm"), out  # M4 4.5 + 0.3
    code, out = run(capsys, "measure", BRACKET, "wall_bracket.inserts.wall.diameter")
    assert code == 0 and out.startswith("wall_bracket.inserts.wall.diameter = 4mm"), out  # M3_HEATSET
    code, out = run(capsys, "measure", BRACKET, "distance(wall_bracket.inserts.bottom, wall_bracket.base.top)")
    assert code == 0 and out.startswith("distance(wall_bracket.inserts.bottom, wall_bracket.base.top) = 5.7mm"), out


def test_wall_bracket_exports_through_the_cli(capsys, tmp_path):
    code, out = run(capsys, "export", BRACKET, "--format", "stl", "--out", str(tmp_path))
    assert code == 0, out
    assert (tmp_path / "wall_bracket.stl").stat().st_size > 0
    assert out.startswith(f"wrote {tmp_path / 'wall_bracket.stl'}")


def test_shelf_port_faces_up():
    module = runpy.run_path(BRACKET)
    bracket = module["WallBracket"]()
    built = aicad.evaluate(bracket)
    shelf = built.faces(bracket.shelf.ref).one().face
    assert plane_normal(shelf) == (0.0, 0.0, 1.0)


def test_wall_bracket_is_valid_and_fully_tagged():
    module = runpy.run_path(BRACKET)
    built = aicad.evaluate(module["WallBracket"]())
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)


# --- the enclosure project -------------------------------------------------------------------------------


@pytest.fixture
def enclosure(tmp_path) -> Path:
    return Path(shutil.copytree(EXAMPLES / "enclosure", tmp_path / "enclosure",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def test_the_enclosure_example_is_a_project():
    assert (EXAMPLES / "enclosure" / "project.toml").is_file()
    assert sorted(p.name for p in (EXAMPLES / "enclosure" / "parts").glob("*.py")) == ["enclosure.py", "pcb.py"]


def test_the_enclosure_passes_aicad_test(capsys, enclosure):
    code, out = run(capsys, "test", str(enclosure))
    assert code == 0, out
    assert out.splitlines() == [
        "parts/enclosure.py  ok — 4 checks passed, 3 warnings",  # its Part-with-children and 2 mate() `deprecated` (M2a)
        "parts/pcb.py  ok — 0 checks passed",
        "ok — 2 parts passed",
    ]


def test_the_enclosure_checks_all_pass_with_no_diagnostics(capsys, enclosure):
    code, out = run(capsys, "build", "parts/enclosure.py", "--root", str(enclosure), "--json")
    assert code == 0, out
    result = json.loads(out)
    # exactly the `deprecated` warnings of the 1d Part with child parts and its two mate() lines (M2a)
    assert result["ok"] and [(d["level"], d["code"], d["path"]) for d in result["diagnostics"]] == [
        ("warning", "deprecated", "enclosure")] * 3
    assert [d["message"].split(":")[0] for d in result["diagnostics"]][1:] == ["mate() is deprecated"] * 2
    assert {c["name"]: c["status"] for c in result["checks"]} == {
        "fits(pcb, case)": "pass", "no_interference(lid, case)": "pass", "no_interference(lid, pcb)": "pass",
        "min_wall": "pass",
    }


def test_the_board_sits_on_the_standoffs_over_their_inserts(capsys, enclosure):
    def measure(expr):
        code, out = run(capsys, "measure", "parts/enclosure.py", expr, "--root", str(enclosure), "--json")
        assert code == 0, out
        return json.loads(out)["value"]

    floor = "enclosure.case.cavity.inner[enclosure.case.body.bottom]"
    assert measure(f"distance(enclosure.pcb.board.bottom, {floor})") == {"value": pytest.approx(6), "unit": "mm"}
    for i in range(1, 5):
        assert measure(f"distance(enclosure.pcb.board.bottom, enclosure.case.standoff{i}.top)")["value"] == 0
    assert measure("enclosure.case.insert1.wall.diameter")["value"] == pytest.approx(4)


def test_the_enclosure_renders_and_exports_through_the_cli(capsys, enclosure, tmp_path):
    out_dir = tmp_path / "out"
    code, out = run(capsys, "render", "parts/enclosure.py", "--root", str(enclosure), "--views", "iso,top",
                    "--size", "160x120", "--out", str(out_dir))
    assert code == 0, out
    assert sorted(p.name for p in out_dir.iterdir()) == ["enclosure-iso.png", "enclosure-top.png"]
    for fmt in ("stl", "3mf", "step"):
        code, out = run(capsys, "export", "parts/enclosure.py", "--root", str(enclosure), "--format", fmt,
                        "--part", "lid", "--out", str(out_dir))
        assert code == 0, out
        assert (out_dir / f"enclosure.lid.{fmt}").stat().st_size > 0
    assert not (enclosure / "out").exists()


# --- the 1d enclosure, unchanged, under M2a (spec §10, M2a success criterion 3) ----------------------------

# sha256 of each file of examples/enclosure as merged with the M2 spec (9cc723c), the last 1d version
ENCLOSURE_1D = {
    "project.toml": "8b7fcb9c221ef828fe9c46fcd3f64cc0ed400fa740070662bc6863fd8e7aff49",
    "parts/enclosure.py": "3fdf7c61a51f031f0bc5cd1d383551d79b9dadae49d48d9a81f0396778988fee",
    "parts/pcb.py": "b12a6519b2488c4f0e25f27a82c8201b6654839167b9b3010635c1f7e4b79b3d",
}


def test_the_1d_enclosure_is_unchanged_on_disk():
    import hashlib

    for name, digest in ENCLOSURE_1D.items():
        assert hashlib.sha256((EXAMPLES / "enclosure" / name).read_bytes()).hexdigest() == digest, name


def test_the_1d_enclosure_builds_with_deprecated_warnings_only(capsys, enclosure):
    """One `deprecated` per `mate()` call site (2) and one for the Part with
    child parts; no error and nothing else."""
    code, out = run(capsys, "build", "parts/enclosure.py", "--root", str(enclosure), "--json")
    assert code == 0, out
    result = json.loads(out)
    assert result["ok"]
    rows = [(d["level"], d["code"]) for d in result["diagnostics"]]
    assert rows == [("warning", "deprecated")] * 3
    messages = [d["message"] for d in result["diagnostics"]]
    assert sum("mate() is deprecated" in m for m in messages) == 2
    assert sum("is a Part with child parts" in m for m in messages) == 1
    assert all(m.endswith(")") and "M3" in m for m in messages)


def test_the_1d_enclosure_keeps_its_geometry_fingerprint():
    """Its `describe()` equals the golden captured from the 1d code (Task 4),
    once the Box and Cylinder role names are mapped to the canonical ones."""
    from tests.kernel.golden_examples import capture, golden_path
    from tests.kernel.test_aliases import _canonical_names, _faces_sorted

    golden = json.loads(golden_path("enclosure").read_text())
    now = capture("enclosure")
    assert now["features"] == golden["features"]
    assert _faces_sorted(now["describe"]) == _faces_sorted(_canonical_names(golden))


# --- the bookshelf project -------------------------------------------------------------------------------


@pytest.fixture
def bookshelf(tmp_path) -> Path:
    return Path(shutil.copytree(EXAMPLES / "bookshelf", tmp_path / "bookshelf",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def test_the_bookshelf_is_furniture_not_a_print():
    text = (EXAMPLES / "bookshelf" / "project.toml").read_text()
    assert 'process = "none"' in text and 'material = "pine"' in text
    assert "allow(" not in (EXAMPLES / "bookshelf" / "parts" / "bookshelf.py").read_text()


def test_the_bookshelf_builds_clean_through_the_cli(capsys, bookshelf):
    code, out = run(capsys, "build", "parts/bookshelf.py", "--root", str(bookshelf))
    assert code == 0, out
    # no warnings: 1.6m tall, yet no build-volume lint
    lines = ends(out.splitlines(), [*EVERY_BUILD, ("making-joints", "process none; material pine"),
                                    ("reviewing-a-design", "checks() in bookshelf")])  # M2d; 1e Task 10
    assert lines[-1] == "ok — 1 check passed"


def test_the_bookshelf_has_no_diagnostics_and_weighs_as_pine(capsys, bookshelf):
    code, out = run(capsys, "build", "parts/bookshelf.py", "--root", str(bookshelf), "--json")
    assert code == 0, out
    result = json.loads(out)
    assert result["ok"] and result["diagnostics"] == []
    assert result["profile"] == {"process": "none", "material": "pine"}
    code, out = run(capsys, "measure", "parts/bookshelf.py", "bookshelf", "--root", str(bookshelf), "--json")
    value = json.loads(out)["value"]
    assert (value["process"], value["material"]) == ("none", "pine")
    assert value["mass"]["value"] == pytest.approx(value["volume"]["value"] / 1000 * 0.55)


def test_the_enclosure_mixes_a_printed_case_and_a_bought_board(capsys, enclosure):
    code, out = run(capsys, "measure", "parts/enclosure.py", "enclosure.pcb", "--root", str(enclosure), "--json")
    assert code == 0, out
    value = json.loads(out)["value"]
    assert (value["process"], value["material"]) == ("none", "fr4")
    code, out = run(capsys, "measure", "parts/enclosure.py", "enclosure.case", "--root", str(enclosure), "--json")
    value = json.loads(out)["value"]
    assert (value["process"], value["material"]) == ("fdm", "petg")
