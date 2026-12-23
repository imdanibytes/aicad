"""`aicad help frames` (`reference.frames_text()`), and the packaging of the skills' files."""
import pytest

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


def test_a_wheel_ships_the_skills_files(tmp_path):
    """A wheel built from a copy of the project (with a probe resource) holds
    `aicad/skills/**/*.md` (hatchling ships package data). Skipped without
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
    (copy / "docs" / "guide").mkdir(parents=True)
    shutil.copy(repo / "docs/guide/kits.md", copy / "docs/guide/kits.md")  # the wheel carries it as `aicad help kitguide`
    shutil.copytree(repo / "src", copy / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "src" / "aicad" / "skills" / "fitting-parts" / "resources" / "probe.md").write_text("probe\n")
    done = subprocess.run([uv, "build", "--wheel", "--offline", "-o", str(tmp_path / "dist"), str(copy)],
                          capture_output=True, text=True, timeout=60, check=False)
    if done.returncode != 0 and ("offline" in done.stderr or "network" in done.stderr.lower()):
        pytest.skip(f"the build backend is not available offline: {done.stderr.strip()[-200:]}")
    assert done.returncode == 0, done.stderr
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    names = zipfile.ZipFile(wheel).namelist()
    assert "aicad/skills/__init__.py" in names and "aicad/skills/fitting-parts/resources/probe.md" in names
