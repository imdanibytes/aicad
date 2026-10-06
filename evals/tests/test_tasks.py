"""Task folders: `task.toml`, `task.md`, `reference.md` (a grammar the harness parses), `start/`."""
import ast
import shutil
from pathlib import Path

import pytest

from evals import tasks
from evals.tasks import Keep, MustHave, Signal, TaskError, find_task, load_set, load_task, parse_reference

from .conftest import PLATE_START, TASK_ROOT

GOOD = """# A task

## Must-haves

### first-one: The first
- Detail of the first.
  carried on a second line.
- Source: U "words"
- Signals: code thin-wall; check min_wall; skill designing-for-fdm/walls

### second: The second
- Source: R checklist 1
"""

WITH_KEEPS = GOOD + """
## Must not change

### holes: The holes
- Measure: `plate.holes[0].center`
- Source: U "stay"

## Scoring

Free text the parser ignores.
"""


def test_the_held_out_fixture_loads_with_its_must_haves():
    task = load_task(TASK_ROOT / "held-out" / "plate")
    assert (task.id, task.set, task.key, task.main) == ("plate", "held-out", "held-out/plate", "parts/plate.py")
    assert task.processes == ("fdm",)
    assert task.start is None and task.keeps == ()
    assert task.task_text.startswith("I need a flat plate")
    assert [m.id for m in task.must_haves] == ["four-holes", "edge-distance", "size"]
    holes = task.must_have("four-holes")
    assert holes.title == "Four screw holes, one near each corner"
    assert holes.sources == ('U "a screw hole near each corner"',)
    assert holes.signals == (Signal("check", "holes clear"), Signal("skill", "designing-for-fdm/walls"))
    assert "- One clearance hole for an M3 screw" in holes.body
    assert "Source" not in holes.body and "Signals" not in holes.body
    assert task.must_have("edge-distance").signals == (Signal("code", "thin-wall"), Signal("check", "min_wall"))
    assert task.must_have("size").signals == ()
    assert task.must_have("size").sources == ('U "about 60mm by 40mm"; R checklist 1',)


def test_the_modification_fixture_loads_with_its_keeps_and_start():
    task = load_task(TASK_ROOT / "modification" / "plate_wider")
    assert task.key == "modification/plate_wider"
    assert task.start == TASK_ROOT / "modification" / "plate_wider" / "start"
    assert [m.id for m in task.must_haves] == ["wider", "holes-stay-put"]
    assert task.keeps == (
        Keep("holes-fixed", "The first hole's position", "plate.holes[0].center",
             ('U "the holes must stay exactly where they are"',)),
        Keep("corner-hole-fixed", "The last hole's position", "plate.holes[3].center",
             ('U "the holes must stay exactly where they are"',)))
    assert isinstance(task.must_haves[0], MustHave)


def test_find_task_and_load_set():
    task = find_task("held-out/plate", TASK_ROOT)
    assert task.id == "plate"
    assert [t.key for t in load_set("modification", TASK_ROOT)] == ["modification/plate_wider"]
    assert load_set("dev", TASK_ROOT) == []  # a set with no folder has no tasks
    with pytest.raises(TaskError, match="no-such"):
        find_task("held-out/no-such", TASK_ROOT)
    with pytest.raises(TaskError, match="plate"):
        find_task("plate", TASK_ROOT)
    with pytest.raises(TaskError, match="weekly"):
        find_task("weekly/plate", TASK_ROOT)
    with pytest.raises(TaskError, match="weekly"):
        load_set("weekly", TASK_ROOT)


def test_the_real_task_directory_and_the_sets():
    assert tasks.SETS == ("dev", "held-out", "modification", "fresh", "m2e")  # fresh: Decision 37; m2e: M2e Task 11
    assert tasks.TASKS_DIR.name == "tasks" and tasks.TASKS_DIR.parent.name == "evals"


def test_parse_reference_reads_sources_signals_and_keeps():
    must, keeps = parse_reference(WITH_KEEPS, "ref.md")
    assert [m.id for m in must] == ["first-one", "second"]
    first = must[0]
    assert first.body == "- Detail of the first. carried on a second line."
    assert first.sources == ('U "words"',)
    assert first.signals == (Signal("code", "thin-wall"), Signal("check", "min_wall"),
                             Signal("skill", "designing-for-fdm/walls"))
    assert keeps == (Keep("holes", "The holes", "plate.holes[0].center", ('U "stay"',)),)


@pytest.mark.parametrize("text, fragment", [
    ("# T\n\n## Scoring\n\nx\n", "Must-haves"),
    ("# T\n\n## Must-haves\n\n### no-source: Title\n- A detail.\n", "must-have no-source"),
    ("# T\n\n## Must-haves\n\n### Bad_Id: Title\n- Source: U\n", "Bad_Id"),
    ("# T\n\n## Must-haves\n\n### dup: One\n- Source: U\n\n### dup: Two\n- Source: U\n", "dup"),
    ("# T\n\n## Must-haves\n\n### a: A\n- Source: U\n\n## Must not change\n\n### k: K\n- Source: U\n", "keep k"),
    ("# T\n\n## Must-haves\n\n### a: A\n- Source: U\n\n## Must not change\n\n### k: K\n"
     "- Measure: `x.y`\n- Measure: `x.z`\n- Source: U\n", "keep k"),
    ("# T\n\n## Must-haves\n\n### a: A\n- Source: U\n- Signals: smell thin-wall\n", "smell"),
    ("# T\n\n## Must-haves\n\n### a: A\n- Source: U\n- Signals: code\n", "must-have a"),
    ("# T\n\n## Must-haves\n\n### a: A\n- Source: U\n\n## Must not change\n\n### a: Same\n"
     "- Measure: `x.y`\n- Source: U\n", "used twice"),
])
def test_a_malformed_reference_names_the_file_and_the_item(text, fragment):
    with pytest.raises(TaskError) as caught:
        parse_reference(text, "evals/tasks/x/ref.md")
    assert "evals/tasks/x/ref.md" in str(caught.value)
    assert fragment in str(caught.value)


def make_task(root: Path, set_: str, ident: str, *, toml: dict | None = None, folder: str | None = None,
              reference: str = GOOD, start: bool = False, keeps: bool = False, task_md: str = "Make it.\n") -> Path:
    fields = {"id": ident, "set": set_, "title": "A title", "main": "parts/thing.py", "processes": ["fdm"]}
    fields.update(toml or {})
    path = root / set_ / (folder or ident)
    path.mkdir(parents=True)
    lines = []
    for key, value in fields.items():
        if value is None:
            continue
        lines.append(f"{key} = {value!r}".replace("'", '"'))
    (path / "task.toml").write_text("\n".join(lines) + "\n")
    (path / "task.md").write_text(task_md)
    (path / "reference.md").write_text(WITH_KEEPS if keeps else reference)
    if start:
        shutil.copytree(PLATE_START, path / "start", ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    return path


def test_make_task_builds_a_loadable_task(tmp_path):
    path = make_task(tmp_path, "held-out", "thing")
    assert load_task(path).must_have("second").title == "The second"


def test_the_folder_name_must_equal_the_id(tmp_path):
    path = make_task(tmp_path, "held-out", "thing", folder="other")
    with pytest.raises(TaskError, match="other"):
        load_task(path)


def test_the_set_must_equal_the_parent_folder(tmp_path):
    path = make_task(tmp_path, "held-out", "thing", toml={"set": "dev"})
    with pytest.raises(TaskError, match="set"):
        load_task(path)


@pytest.mark.parametrize("main", ["plate.py", "parts/plate.txt", "src/plate.py", ""])
def test_main_must_be_a_part_file(tmp_path, main):
    path = make_task(tmp_path, "held-out", "thing", toml={"main": main})
    with pytest.raises(TaskError, match="main"):
        load_task(path)


def test_a_bad_id_or_process_or_missing_field_is_refused(tmp_path):
    with pytest.raises(TaskError, match="id"):
        load_task(make_task(tmp_path, "held-out", "Bad Id"))
    with pytest.raises(TaskError, match="processes"):
        load_task(make_task(tmp_path, "held-out", "thing", toml={"processes": ["laser"]}))
    with pytest.raises(TaskError, match="title"):
        load_task(make_task(tmp_path, "dev", "thing", toml={"title": None}))


def test_an_empty_task_md_is_refused(tmp_path):
    path = make_task(tmp_path, "held-out", "thing", task_md="  \n")
    with pytest.raises(TaskError, match="task.md"):
        load_task(path)


def test_a_non_modification_task_with_a_start_is_refused(tmp_path):
    path = make_task(tmp_path, "held-out", "thing", start=True)
    with pytest.raises(TaskError, match="start"):
        load_task(path)
    with pytest.raises(TaskError, match="start"):
        load_task(make_task(tmp_path, "dev", "thing", start=True))


def test_a_fresh_task_loads_as_a_held_out_one_does(tmp_path):
    path = make_task(tmp_path, "fresh", "thing")
    task = load_task(path)
    assert (task.set, task.key, task.start, task.keeps) == ("fresh", "fresh/thing", None, ())
    assert [t.key for t in load_set("fresh", tmp_path)] == ["fresh/thing"]
    assert find_task("fresh/thing", tmp_path).id == "thing"
    with pytest.raises(TaskError, match="start"):
        load_task(make_task(tmp_path / "a", "fresh", "thing", start=True))


def test_an_m2e_task_loads_as_a_held_out_one_does(tmp_path):
    task = load_task(make_task(tmp_path, "m2e", "thing"))
    assert (task.set, task.key, task.start, task.keeps) == ("m2e", "m2e/thing", None, ())
    assert find_task("m2e/thing", tmp_path).id == "thing"
    with pytest.raises(TaskError, match="start"):
        load_task(make_task(tmp_path / "a", "m2e", "thing", start=True))


def test_the_cards_of_a_task_are_parsed_in_order(tmp_path):
    task = load_task(make_task(tmp_path, "m2e", "stool", toml={"cards": ["timber", "wood_screws"]}))
    assert task.cards == ("timber", "wood_screws")
    every = load_task(make_task(tmp_path / "a", "held-out", "thing", toml={"cards": list(tasks.CARDS)}))
    assert every.cards == tasks.CARDS


def test_a_task_with_no_cards_or_an_empty_list_has_none(tmp_path):
    assert load_task(make_task(tmp_path, "m2e", "thing")).cards == ()
    assert load_task(make_task(tmp_path / "a", "m2e", "thing", toml={"cards": []})).cards == ()
    assert load_task(TASK_ROOT / "held-out" / "plate").cards == ()


def test_the_card_names_are_the_products_card_modules():
    # read from the product's source, as `test_metrics` reads the skills' Check items: a card added to aicad (or
    # renamed) must be added here, or a task naming it fails to load
    source = Path(__file__).resolve().parents[2] / "src" / "aicad" / "cards" / "_core.py"
    [card_modules] = [ast.literal_eval(node.value) for node in ast.parse(source.read_text(encoding="utf-8")).body
                      if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets]
                      == ["CARD_MODULES"]]
    assert tasks.CARDS == card_modules


@pytest.mark.parametrize("cards", [["vesa", "dovetail"], ["VESA"], "vesa", ["vesa", "vesa"], [1]],
                         ids=["unknown", "wrong-case", "not-a-list", "twice", "not-a-name"])
def test_an_unknown_card_or_a_bad_cards_value_is_refused(tmp_path, cards):
    path = make_task(tmp_path, "m2e", "thing", toml={"cards": cards})
    with pytest.raises(TaskError, match="cards"):
        load_task(path)


def test_a_modification_task_needs_a_start_with_its_main_and_a_keep(tmp_path):
    ok = make_task(tmp_path, "modification", "plate", toml={"main": "parts/plate.py"}, start=True, keeps=True)
    assert load_task(ok).start == ok / "start"
    no_start = make_task(tmp_path / "a", "modification", "plate", keeps=True)
    with pytest.raises(TaskError, match="start"):
        load_task(no_start)
    no_keep = make_task(tmp_path / "b", "modification", "plate", toml={"main": "parts/plate.py"}, start=True)
    with pytest.raises(TaskError, match="keep"):
        load_task(no_keep)
    no_main = make_task(tmp_path / "c", "modification", "plate", toml={"main": "parts/other.py"}, start=True,
                        keeps=True)
    with pytest.raises(TaskError, match="parts/other.py"):
        load_task(no_main)
    no_project = make_task(tmp_path / "d", "modification", "plate", toml={"main": "parts/plate.py"}, start=True,
                           keeps=True)
    (no_project / "start" / "project.toml").unlink()
    with pytest.raises(TaskError, match="project.toml"):
        load_task(no_project)


def test_a_missing_file_is_refused(tmp_path):
    path = make_task(tmp_path, "held-out", "thing")
    (path / "reference.md").unlink()
    with pytest.raises(TaskError, match="reference.md"):
        load_task(path)
    with pytest.raises(TaskError, match="task.toml"):
        load_task(tmp_path / "held-out" / "nowhere")
