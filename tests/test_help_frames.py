"""`aicad help frames` (`reference.frames_text()`), `aicad guide [NAME]` on
the real package directory, and the packaging of the guides (M2c Task 3)."""
import importlib.resources

import pytest

from aicad import guides
from aicad.cli import main
from aicad.reference import DEFAULT_FRAMES, _frame_rows, frames_text

HEADINGS = [
    "aicad frames: how u, v and n are chosen",
    "Directions",
    "Face frames",
    "Placement",
    "Datums",
    "Default-pose frames (on the part's origin, no .on())",
]

AXIAL = {"+z": ("+x", "+z", "-y"), "-z": ("+x", "-z", "+y"), "+x": ("+y", "+x", "-z"),
         "-x": ("+y", "-x", "+z"), "+y": ("+x", "+y", "+z"), "-y": ("+x", "-y", "-z")}


@pytest.fixture(autouse=True)
def package_guides(monkeypatch):
    monkeypatch.delenv("AICAD_GUIDE_DIRS", raising=False)


def test_help_frames_prints_frames_text(capsys):
    assert main(["help", "frames"]) == 0
    assert capsys.readouterr().out == frames_text() + "\n"


def test_frames_text_has_no_trailing_newline():
    assert not frames_text().endswith("\n")


def test_frames_text_has_every_default_frame_row():
    lines = frames_text().split("\n")
    rows = _frame_rows()
    assert len(rows) == len(DEFAULT_FRAMES) + 1
    for row in rows:
        assert row in lines


def test_frames_text_has_the_axial_table():
    lines = [line.split() for line in frames_text().split("\n")]
    for axis, (u, v, n) in AXIAL.items():
        assert [axis, u, v, n] in lines, axis
    assert ["axis", "u", "v", "n"] in lines


def test_the_axial_table_agrees_with_default_frames():
    for axis, (u, v, n) in AXIAL.items():
        assert (f'Datum.axial("{axis}")', "—", n, u, v) in DEFAULT_FRAMES


def test_each_heading_appears_once_in_order():
    lines = frames_text().split("\n")
    positions = []
    for heading in HEADINGS:
        assert lines.count(heading) == 1, heading
        positions.append(lines.index(heading))
    assert positions == sorted(positions)
    assert lines[0] == HEADINGS[0] and lines[1] == ""


def test_frames_text_states_the_conventions():
    text = frames_text()
    for words in ("u = v x n", "+y when n is along z", "counterclockwise seen from the n side",
                  ".on(self.origin, offset=(x, y), lift=z, turn=turn)", "n opposed",
                  "a Box hung under a shelf has its top facing down",
                  'Revolve(sketch.on(Datum.axial("+z"))) turns the sketch about the z axis'):
        assert words in text, words


def test_help_still_takes_features(capsys):
    assert main(["help", "features"]) == 0
    assert capsys.readouterr().out.startswith("aicad features:")


# --- aicad guide on the package directory -------------------------------------------------------------


def test_guide_lists_the_package_guides(capsys):
    assert main(["guide"]) == 0
    assert capsys.readouterr().out == guides.index_text() + "\n"


def test_guide_name_prints_a_guide(capsys):
    names = list(guides.load_guides())
    if not names:
        pytest.skip("no guide shipped yet (M2c Task 5)")
    assert main(["guide", names[0]]) == 0
    assert capsys.readouterr().out == guides.guide_text(names[0]) + "\n"


def test_an_unknown_guide_exits_2(capsys):
    assert main(["guide", "nope"]) == 2
    captured = capsys.readouterr()
    names = ", ".join(guides.load_guides()) or "none"
    assert captured.err == ("aicad guide is deprecated: use aicad skill (guides are removed in M3)\n"  # M2d
                            f"aicad guide: no guide named 'nope' (guides: {names})\n")
    assert captured.out == ""


def test_the_guides_ship_as_package_data():
    files = importlib.resources.files("aicad.guides")
    assert files.is_dir()
    shipped = sorted(p.name[:-3] for p in files.iterdir() if p.name.endswith(".md"))
    assert sorted(guides.load_guides(strict=True)) == shipped
    assert guides.GUIDE_DIRS[0] == guides.PACKAGE_DIR


# --- aicad guide's exit codes with a broken file (fix round 1) ----------------------------------------


GOOD = """+++
name = "good"
title = "Good guide"
summary = "One sentence."
processes = ["none"]
materials = []
+++
# Good guide

Body.
"""


@pytest.fixture
def broken(tmp_path, monkeypatch):
    """`AICAD_GUIDE_DIRS`: a good guide, a README without front matter and a
    missing directory."""
    import os

    (tmp_path / "extra").mkdir()
    (tmp_path / "extra" / "good.md").write_text(GOOD)
    (tmp_path / "extra" / "README.md").write_text("# Guides\n")
    monkeypatch.setenv("AICAD_GUIDE_DIRS", os.pathsep.join([str(tmp_path / "extra"), str(tmp_path / "gone")]))
    monkeypatch.setenv("AICAD_GUIDE_DIRS_ONLY", "1")  # these only: the index's column width is theirs
    return tmp_path


def test_a_broken_file_elsewhere_does_not_stop_a_good_guide(broken, capsys):
    assert main(["guide", "good"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "# Good guide\n\nBody.\n"
    assert captured.err == ("aicad guide is deprecated: use aicad skill (guides are removed in M3)\n"  # M2d
                            f"aicad guide: note: {broken / 'gone'}: AICAD_GUIDE_DIRS names it, but it is not a "
                            "directory (skipped)\n")


def test_a_guide_that_did_not_load_exits_1_and_the_index_skips_it(broken, capsys):
    readme = broken / "extra" / "README.md"
    assert main(["guide", "README"]) == 1
    assert f"aicad guide: {readme}: a guide starts with front matter" in capsys.readouterr().err
    assert main(["guide"]) == 0  # the index lists what loads and names what it skipped
    captured = capsys.readouterr()
    assert "good  Good guide" in captured.out
    assert captured.out.rstrip().endswith(f"skipped: {readme}: a guide starts with front matter: a first line "
                                          "+++, TOML, then a line +++")


def test_an_unknown_name_still_exits_2_with_a_broken_file_elsewhere(broken, capsys):
    assert main(["guide", "nope"]) == 2
    assert "aicad guide: no guide named 'nope' (guides: " in capsys.readouterr().err


def test_a_wheel_ships_the_guides(tmp_path):
    """A wheel built from a copy of the project (with a probe guide) holds
    `aicad/guides/*.md` (hatchling ships package data). Skipped without
    `uv`, or when the build backend is not available offline."""
    import shutil
    import subprocess
    import zipfile
    from pathlib import Path

    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH")
    repo = Path(__file__).resolve().parents[1]
    copy = tmp_path / "project"
    copy.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(repo / name, copy / name)
    shutil.copytree(repo / "src", copy / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "src" / "aicad" / "guides" / "probe-guide.md").write_text("+++\n+++\n")
    done = subprocess.run([uv, "build", "--wheel", "--offline", "-o", str(tmp_path / "dist"), str(copy)],
                          capture_output=True, text=True, timeout=60, check=False)
    if done.returncode != 0 and ("offline" in done.stderr or "network" in done.stderr.lower()):
        pytest.skip(f"the build backend is not available offline: {done.stderr.strip()[-200:]}")
    assert done.returncode == 0, done.stderr
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    assert "aicad/guides/__init__.py" in names and "aicad/guides/probe-guide.md" in names
