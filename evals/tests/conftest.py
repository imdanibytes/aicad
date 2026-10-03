"""Fixtures for the harness's tests: the two fixture tasks, a git checkout in `tmp_path`, an aicad
command that runs in the test's own interpreter. Nothing here starts an agent."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
TASK_ROOT = FIXTURES / "tasks"
PLATE_START = TASK_ROOT / "modification" / "plate_wider" / "start"
AICAD_COMMAND = [sys.executable, "-c", "import sys; from aicad.cli import main; sys.exit(main())"]
_GIT = ["git", "-c", "user.name=evals", "-c", "user.email=evals@example.invalid"]


@pytest.fixture
def task_root() -> Path:
    return TASK_ROOT


@pytest.fixture
def runs(tmp_path) -> Path:
    return tmp_path / "runs"


@pytest.fixture
def checkout(tmp_path) -> Path:
    """A git directory with one commit: what a run's checkout looks like to `plan`."""
    path = tmp_path / "checkout"
    path.mkdir()
    (path / "README.md").write_text("a checkout\n")
    subprocess.run([*_GIT, "init", "-q"], cwd=path, check=True)
    subprocess.run([*_GIT, "add", "."], cwd=path, check=True)
    subprocess.run([*_GIT, "commit", "-q", "-m", "one"], cwd=path, check=True)
    return path


@pytest.fixture
def aicad_command() -> list[str]:
    return list(AICAD_COMMAND)


def copy_project(dest: Path) -> Path:
    """The fixture's `start/` as a finished project under `dest`, without caches."""
    shutil.copytree(PLATE_START, dest, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    return dest


@pytest.fixture
def plate_project(tmp_path) -> Path:
    return copy_project(tmp_path / "plate-project")
