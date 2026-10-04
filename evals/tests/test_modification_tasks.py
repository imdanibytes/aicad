"""The modification set, `evals/tasks/modification/` (1e Task 6): five passing projects, each with one change to
make. It loads the real folders, not fixtures.

Each `start/` is copied to `tmp_path` (so the task folder never gets a cache) and gated with the in-process aicad
command of the gate tests: all four gates pass and no warning is left unallowed; every keep measures on it (the copy
against itself, every keep `equal`). `START-CHECK.md` is the controller's record of a fresh scorer's check that each
`start/` meets its reference's must-haves, all but the change's own (`(the change)` in their title): a missing record
fails here, it does not skip. No test imports `aicad`."""
import re
import shutil
from pathlib import Path

import pytest

from evals.aicad import Aicad
from evals.gates import gate_project, measure_keeps
from evals.tasks import TASKS_DIR, load_set

from .conftest import AICAD_COMMAND

MODIFICATION = TASKS_DIR / "modification"
START_CHECK = MODIFICATION / "START-CHECK.md"
IDS = ("fasteners_m4", "walls_2_4", "fan_mount", "add_shelf", "bed_raise")
THE_CHANGE = "(the change)"
_HEADER = re.compile(r"\*\*[^*\n]+\*\* \([^)\n]+, [^)\n]+\)")

# the change each task asks for, word for word, from `.superpowers/sdd/1e-task-6-brief.md` (Design, "The five")
CHANGES = {
    "fasteners_m4": "Switch every fastener from M3 to M4.",
    "walls_2_4": "Make the walls 2.4mm and keep the board fit.",
    "fan_mount": "Add a 40mm fan mount without moving the mounting holes.",
    "add_shelf": "Add a shelf.",
    "bed_raise": "Raise the bed by 50mm.",
}


@pytest.fixture(scope="module")
def tasks():
    found = load_set("modification", TASKS_DIR)
    assert found, "evals/tasks/modification/ has no task (the five modification tasks are Task 6's)"
    return {task.id: task for task in found}


@pytest.fixture(scope="module")
def aicad() -> Aicad:
    return Aicad(list(AICAD_COMMAND))


@pytest.fixture(scope="module")
def started(tmp_path_factory, tasks):
    """Each task's `start/` copied without caches, once for the module: `{id: (task, project)}`."""
    out = {}
    for ident, task in tasks.items():
        project = tmp_path_factory.mktemp(ident) / "project"
        shutil.copytree(task.start, project, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
        out[ident] = (task, project)
    return out


# -- the set -------------------------------------------------------------------------------------------------

def test_the_set_is_exactly_the_five_each_with_a_start(tasks):
    assert sorted(tasks) == sorted(IDS)
    for task in tasks.values():
        assert task.set == "modification" and task.start is not None and task.start.is_dir(), task.key
        assert (task.start / "project.toml").is_file() and (task.start / task.main).is_file(), task.key
        assert (task.start / ".gitignore").is_file(), f"{task.key}: start/ has no .gitignore"
        assert task.main == f"parts/{task.main.removeprefix('parts/')}" and task.processes, task.key


def test_no_start_carries_a_cache_or_an_export(tasks):
    for task in tasks.values():
        for name in ("out", ".aicad", "__pycache__"):
            assert not list(task.start.rglob(name)), f"{task.key}: start/ holds {name}/"


def test_each_task_md_is_the_users_request_naming_their_project(tasks):
    for task in tasks.values():
        lines = [line for line in task.task_text.strip().splitlines() if line.strip()]
        assert _HEADER.fullmatch(lines[0].strip()), f"{task.key}: the first line is not '**Title** (process, material)'"
        quoted = " ".join(line.strip() for line in lines[1:])
        assert quoted.startswith('> "'), f"{task.key}: the request is not a quoted blockquote"
        assert "my project is in your directory" in quoted.lower(), f"{task.key}: the request does not name the project"
        assert CHANGES[task.id] in quoted, f"{task.key}: the request lacks the change's words {CHANGES[task.id]!r}"
        assert not re.search(r"^\s*([-*+]|\d+[.)])\s", task.task_text, re.M), f"{task.key}: task.md has a list"
        assert "conventional design" not in task.task_text.lower()


def test_each_reference_marks_the_change_and_keeps_the_rest(tasks):
    for task in tasks.values():
        changed = [m.id for m in task.must_haves if THE_CHANGE in m.title]
        before = [m.id for m in task.must_haves if THE_CHANGE not in m.title]
        assert changed, f"{task.key}: no must-have is marked {THE_CHANGE!r}"
        assert len(before) >= 3, f"{task.key}: {len(before)} must-haves for the object before the change (want 3+)"
        assert task.keeps, f"{task.key}: no keep"
        for keep in task.keeps:
            assert keep.expr.strip() and keep.sources, f"{task.key}: keep {keep.id}"


# -- the start projects ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("ident", IDS)
def test_each_start_passes_all_four_gates_with_no_unallowed_warning(ident, started, aicad, tmp_path):
    task, project = started[ident]
    result = gate_project(project, task.main, aicad, tmp_path / "export")
    failed = {name: result[name] for name in ("build", "test", "export", "determinism") if not result[name]["passed"]}
    assert result["passed"] is True, f"{task.key}: gates failed: {failed}"
    assert result["build"]["failed_checks"] == 0 and result["build"]["checks"] > 0, f"{task.key}: {result['build']}"
    reply = aicad.json(["build", task.main, "--root", str(project), "--json", "--timeout", "600"])
    loud = [f"{d.get('level')} {d.get('code')} {d.get('path')}: {d.get('message')}" for d in reply["diagnostics"]
            if d.get("level") in ("warning", "error") and d.get("suppressed_reason") is None]
    assert not loud, f"{task.key}: unallowed diagnostics:\n" + "\n".join(loud)
    assert reply["ok"] is True


@pytest.mark.parametrize("ident", IDS)
def test_each_keep_measures_on_the_start(ident, started, aicad):
    task, project = started[ident]
    keeps = measure_keeps(task, project, aicad)
    assert sorted(keeps) == sorted(k.id for k in task.keeps)
    bad = {k: v for k, v in keeps.items() if v["equal"] is not True}
    assert not bad, f"{task.key}: keeps that do not measure, or differ on the start itself: {bad}"


# -- the start check ------------------------------------------------------------------------------------------

def _cells(line: str) -> list[str]:
    return [c.strip().strip("`*").strip() for c in line.strip().strip("|").split("|")]


def test_the_start_check_lists_every_must_have_before_the_change_with_a_yes(tasks):
    assert START_CHECK.is_file(), (
        "evals/tasks/modification/START-CHECK.md is missing: the controller records a fresh scorer's check of "
        "each start/ against its reference's must-haves (all but the ones marked '(the change)')")
    text = START_CHECK.read_text(encoding="utf-8")
    rows = [_cells(line) for line in text.splitlines() if line.lstrip().startswith("|")]
    rows = [cells for cells in rows if len(cells) >= 4 and not set(cells[0]) <= set("-: ")]
    missing, wrong = [], []
    for task in tasks.values():
        for must in task.must_haves:
            if THE_CHANGE in must.title:
                continue
            mine = [c for c in rows if c[0] in (task.id, task.key) and c[1] in (must.id, f"must/{must.id}")]
            if len(mine) != 1:
                missing.append(f"{task.id} {must.id} ({len(mine)} rows)")
            elif mine[0][2].lower() != "yes" or not mine[0][3]:
                wrong.append(f"{task.id} {must.id}: {mine[0][2]!r}, evidence {mine[0][3]!r}")
    assert not missing, "START-CHECK.md lacks a row (or has several) for: " + "; ".join(missing)
    assert not wrong, "START-CHECK.md has a must-have not met, or no evidence: " + "; ".join(wrong)
