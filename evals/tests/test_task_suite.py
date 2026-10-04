"""The real task suite, `evals/tasks/` (1e Task 5): the dev set converted from the practice rounds, the held-out
set and its leak check. It loads the real folders, not fixtures.

The held-out tests skip, with a reason, while `evals/tasks/held-out/` holds no task, and enforce fully once it does;
the `LEAK-CHECK.md` test skips until that file exists. No test imports `aicad`: the skill and diagnostic names are
read from the source text."""
import re
from pathlib import Path

import pytest

from evals.tasks import SETS, TASKS_DIR, load_set

REPO = Path(__file__).resolve().parents[2]
HELD_OUT = TASKS_DIR / "held-out"
LEAK_CHECK = HELD_OUT / "LEAK-CHECK.md"
CLOSING = "Anything the user did not say, assume the conventional answer and mark it assumed in the docstring."

DEV_IDS = (
    "m2-wall_hook", "m2-cable_clip", "m2-hex_organizer", "m2-gridfinity_bin", "m2-knob", "m2-shelf_bracket",
    "m2-sliding_box", "m2-enclosure", "m2-pipe_flange", "m2-pillow_block", "m2-picture_frame", "m2-bookshelf",
    "m2d-shelf_bracket", "m2d-sliding_box", "m2d-enclosure", "m2d-spice_rack", "m2d-storage_box",
    "bed-slat_bed",
)
_STANDARD = re.compile(r"\b(ISO|DIN|EN|ANSI|ASME)\b")
_BULLET = re.compile(r"^\s*([-*+•]|\d+[.)])\s", re.MULTILINE)
_SECTIONS = ("Also expected", "Key measures", "Scoring")


def _load(name: str):
    return load_set(name, TASKS_DIR)


@pytest.fixture(scope="module")
def dev():
    return _load("dev")


@pytest.fixture(scope="module")
def held_out():
    found = _load("held-out")
    if not found:
        pytest.skip("evals/tasks/held-out/ has no task yet (Task 5 parts B and C write the seven); "
                    "this test enforces fully once they exist")
    return found


def _text(task, name: str) -> str:
    return (task.path / name).read_text(encoding="utf-8")


def _section_names(task) -> list[str]:
    return [line[3:].strip() for line in _text(task, "reference.md").splitlines() if line.startswith("## ")]


# -- every set ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", SETS)
def test_every_task_of_every_set_loads_and_ids_are_unique(name):
    found = _load(name)  # a malformed task raises TaskError, naming its file and item
    ids = [task.id for task in found]
    assert len(ids) == len(set(ids)), f"{name}: duplicate ids {sorted({i for i in ids if ids.count(i) > 1})}"
    assert all(task.set == name for task in found)


def test_every_must_have_has_a_source():
    for name in SETS:
        for task in _load(name):
            for must in task.must_haves:
                assert must.sources and all(s.strip() for s in must.sources), \
                    f"{task.key}: must-have {must.id} has no source"
            for keep in task.keeps:
                assert keep.sources and all(s.strip() for s in keep.sources), \
                    f"{task.key}: keep {keep.id} has no source"


def _skill_items() -> dict[str, set[str]]:
    skills = REPO / "src" / "aicad" / "skills"
    found = {}
    for folder in sorted(skills.iterdir()):
        card = folder / "SKILL.md"
        if card.is_file():
            found[folder.name] = set(re.findall(r"^- \[ \] ([a-z0-9-]+):", card.read_text(encoding="utf-8"), re.M))
    return found


def test_every_signal_names_a_real_diagnostic_code_or_skill_item():
    """`Signals:` feed Task 4's attribution; a misspelt one would silently never point at anything."""
    items = _skill_items()
    codes = (REPO / "src" / "aicad" / "diagnostics.py").read_text(encoding="utf-8")
    bad = []
    for name in SETS:
        for task in _load(name):
            for must in task.must_haves:
                for signal in must.signals:
                    where = f"{task.key} must/{must.id}: {signal.kind} {signal.value}"
                    if signal.kind == "code" and f'"{signal.value}"' not in codes:
                        bad.append(f"{where} (no such diagnostic code)")
                    elif signal.kind == "skill":
                        skill, _, item = signal.value.partition("/")
                        if skill not in items or (item and item not in items[skill]):
                            bad.append(f"{where} (no such skill or Check item)")
                    elif signal.kind == "check" and not signal.value.strip():
                        bad.append(f"{where} (empty)")
    assert not bad, "\n".join(bad)


# -- the dev set -------------------------------------------------------------------------------------------

def test_the_dev_set_is_exactly_the_eighteen(dev):
    assert sorted(task.id for task in dev) == sorted(DEV_IDS)
    assert len(dev) == 18


def test_each_dev_task_names_an_origin_that_exists(dev):
    for task in dev:
        assert task.origin, f"{task.key}: task.toml has no origin"
        assert (REPO / task.origin).is_file(), f"{task.key}: origin {task.origin} does not exist"


def test_each_dev_task_is_complete(dev):
    for task in dev:
        assert sorted(p.name for p in task.path.iterdir()) == ["reference.md", "task.md", "task.toml"], task.key
        assert task.main == f"parts/{task.id.split('-', 1)[1]}.py", task.key
        assert task.must_haves, task.key
        assert task.task_text.rstrip().endswith(CLOSING), f"{task.key}: task.md lacks the closing sentence"
        names = _section_names(task)
        assert [n for n in names if n in _SECTIONS] == list(_SECTIONS), f"{task.key}: sections are {names}"
        assert task.keeps == (), f"{task.key}: only a modification task has keeps"


def test_a_dev_task_keeps_its_practice_round_wording(dev):
    by_id = {task.id: task for task in dev}
    # the knob's sizes, the enclosure's board and the bookshelf's numbers are the re-run's fixed wordings
    assert "40mm across and 22mm tall" in by_id["m2-knob"].task_text
    assert "84 × 45 × 1.6mm" in by_id["m2-enclosure"].task_text
    assert "1200mm tall, 800mm wide and 280mm deep" in by_id["m2-bookshelf"].task_text
    assert "60 × 80in foam mattress" in by_id["bed-slat_bed"].task_text
    assert "pine board, 200mm deep" in by_id["m2d-shelf_bracket"].task_text
    # the re-run's task.md does not carry its conventional design: that is the reference's
    assert not any("onventional design" in task.task_text for task in dev if task.id.startswith("m2-"))


def test_the_named_lints_are_signals_of_the_must_haves_they_point_at(dev):
    by_id = {task.id: task for task in dev}
    for ident in ("m2-shelf_bracket", "m2d-shelf_bracket"):
        arm = [m for m in by_id[ident].must_haves if any(s.value == "port-obstructed" for s in m.signals)]
        assert arm, f"{ident}: no must-have names code port-obstructed (the arm)"
    for ident in ("m2-enclosure", "m2d-enclosure"):
        reach = [m for m in by_id[ident].must_haves if any(s.value == "opening-too-small" for s in m.signals)]
        assert reach, f"{ident}: no must-have names code opening-too-small (the reach)"


def test_the_beds_struck_bullet_is_left_out_and_the_controllers_note_is_kept(dev):
    bed = next(task for task in dev if task.id == "bed-slat_bed")
    ledgers = bed.must_have("ledgers")
    assert "glued and screwed" in ledgers.body
    assert "below the rail" not in ledgers.body and "slat's thickness" not in ledgers.body
    reference = _text(bed, "reference.md")
    assert "## Scoring" in reference and "struck" in reference and "recorded, not scored" in reference
    assert len(bed.must_haves) == 11


# -- the held-out set --------------------------------------------------------------------------------------

def test_the_held_out_set_has_seven_tasks_spanning_the_processes(held_out):
    assert len(held_out) == 7
    processes = {p for task in held_out for p in task.processes}
    assert {"fdm", "cnc", "none"} <= processes, f"held-out processes: {sorted(processes)}"


def test_at_least_two_held_out_tasks_are_assemblies(held_out):
    assemblies = [task.id for task in held_out
                  if any("Assembly" in must.title or "Assembly" in must.body for must in task.must_haves)]
    assert len(assemblies) >= 2, f"held-out assemblies (the word Assembly in a must-have): {assemblies}"


def test_a_held_out_reference_has_six_to_twelve_must_haves_and_its_sections(held_out):
    for task in held_out:
        assert 6 <= len(task.must_haves) <= 12, f"{task.key}: {len(task.must_haves)} must-haves"
        names = _section_names(task)
        assert [n for n in names if n in _SECTIONS] == list(_SECTIONS), f"{task.key}: sections are {names}"
        assert task.keeps == () and task.start is None


def test_each_held_out_task_has_conventions_with_sources_and_a_checklist(held_out):
    for task in held_out:
        path = task.path / "conventions.md"
        assert path.is_file(), f"{task.key}: no conventions.md"
        text = path.read_text(encoding="utf-8")
        cited = [line for line in text.splitlines() if "http" in line or _STANDARD.search(line)]
        assert len(cited) >= 8, f"{task.key}: conventions.md cites {len(cited)} sources (lines with http or a standard); want 8"
        assert re.search(r"^(#+\s*|\*\*)checklist", text, re.IGNORECASE | re.MULTILINE), \
            f"{task.key}: conventions.md has no checklist section"


def test_each_held_out_task_is_in_the_users_voice(held_out):
    for task in held_out:
        text = task.task_text
        assert text.rstrip().endswith(CLOSING), f"{task.key}: task.md does not end with the closing sentence"
        request = text.rstrip()[: -len(CLOSING)]
        request = re.sub(r"^\s*>\s?", "", request, flags=re.MULTILINE)
        words = request.split()
        assert 0 < len(words) <= 120, f"{task.key}: the quoted request is {len(words)} words (at most 120)"
        assert not _BULLET.search(text), f"{task.key}: task.md has a bullet list"
        assert "conventional design" not in text.lower(), f"{task.key}: task.md names the conventional design"


def test_the_held_out_fence_is_written():
    readme = HELD_OUT / "README.md"
    assert readme.is_file(), "evals/tasks/held-out/README.md (the fence) is missing"
    text = readme.read_text(encoding="utf-8")
    for needle in ("Task 8, 9 or 10", "dev set", "baseline", "controller"):
        assert needle in text, f"the fence does not mention {needle!r}"


# -- the leak check ----------------------------------------------------------------------------------------

def _cells(line: str) -> list[str]:
    return [c.strip().strip("`*").strip() for c in line.strip().strip("|").split("|")]


def test_the_leak_check_lists_every_held_out_task_once_and_each_passes():
    if not LEAK_CHECK.is_file():
        pytest.skip("evals/tasks/held-out/LEAK-CHECK.md does not exist yet (the controller records it after "
                    "the held-out references are written)")
    held = _load("held-out")
    assert held, "LEAK-CHECK.md exists but there are no held-out tasks"
    text = LEAK_CHECK.read_text(encoding="utf-8")
    rows = [_cells(line) for line in text.splitlines() if line.lstrip().startswith("|")]
    rows = [cells for cells in rows if len(cells) >= 3 and not set(cells[0]) <= set("-: ")]
    for task in held:
        mine = [cells for cells in rows if cells[0] in (task.id, task.key)]
        assert len(mine) == 1, f"LEAK-CHECK.md lists {task.id} {len(mine)} times (want exactly once)"
        assert mine[0][2].lower() == "passes", f"LEAK-CHECK.md: {task.id} verdict is {mine[0][2]!r}, not passes"
    listed = {cells[0].removeprefix("held-out/") for cells in rows} & {t.id for t in held}
    assert listed == {t.id for t in held}
    assert not [c for c in rows if c[2].lower() == "leaks"], "LEAK-CHECK.md has a leaks verdict"
    assert re.search(r"commit\b.*\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b", text, re.IGNORECASE), "LEAK-CHECK.md names no commit"
