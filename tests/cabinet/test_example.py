"""The cabinet kit's worked example (`examples/cabinet`): it builds, every check passing, and its check lines are
the golden's (`tests/cabinet/golden/cabinet_checks.txt`: name, status and message, one a line, in order); swung open
(`-o door_angle=95deg`) the door clears and the shell still reads sealed.

Re-record the golden on a deliberate change: `AICAD_RECORD_GOLDEN=1 uv run pytest tests/cabinet/test_example.py`."""
import os
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "cabinet"
GOLDEN = Path(__file__).parent / "golden" / "cabinet_checks.txt"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(EXAMPLE, tmp_path_factory.mktemp("c") / "cabinet", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/cabinet.py", root=root)


def _lines(result) -> str:
    return "".join(f"{c.name} | {c.status} | {c.message}\n" for c in result.checks)


def test_it_builds_and_every_check_passes(result):
    assert result.built is not None and result.ok
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert not errors, [(d.code, d.message[:200]) for d in errors]
    names = {c.name for c in result.checks}
    assert {"shell sealed", "shell entries", "shell vents"} <= names


def test_the_check_lines_are_the_goldens(result):
    got = _lines(result)
    if os.environ.get("AICAD_RECORD_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(got, encoding="utf-8")
    assert got == GOLDEN.read_text(encoding="utf-8")


def test_open_the_door_clears_and_still_reads_sealed(root):
    r = build_file("parts/cabinet.py", root=root, overrides={"door_angle": "95deg"})
    assert r.ok, [(c.name, c.message) for c in r.checks if not c.passed]
    sealed = next(c for c in r.checks if c.name == "shell sealed")
    assert "compressed 37.5% to 37.5%" in sealed.message
