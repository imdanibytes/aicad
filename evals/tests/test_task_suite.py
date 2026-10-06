"""The real task suite, `evals/tasks/` (1e Task 5): the dev set converted from the practice rounds, the held-out
set and its leak check. It loads the real folders, not fixtures.

The held-out set and `LEAK-CHECK.md` exist now, so a missing task or file fails (it no longer skips). The fresh
set (1e Task 11a, Decision 37) is tested the same way, and so is the m2e set (M2e Task 11), which fails until its
six tasks and its leak check exist; its per-task tests are parametrised by task id, so `-k <id>` checks one task.
No test imports `aicad`: the skill and diagnostic names are read from the source text."""
import re
from pathlib import Path

import pytest

from evals.tasks import SETS, TASKS_DIR, load_set, load_task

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
    assert found, "evals/tasks/held-out/ has no task (the seven held-out tasks are part of Task 5)"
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
    # the re-run's agents saw each item's conventional design (the bookshelf and the enclosure are statements)
    for task in dev:
        if task.id.startswith("m2-") and task.id not in ("m2-bookshelf", "m2-enclosure"):
            assert "- Conventional design: " in task.task_text, f"{task.key}: task.md lacks its conventional design"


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


_HEADER = re.compile(r"\*\*[^*\n]+\*\*(\s*\([^)\n]*\))?")


def _request(task) -> str:
    """The user's quoted request: `task.md` without its closing sentence and without the optional header line
    (`**Title** (process, material)`), the blockquote markers and the surrounding quotation marks removed."""
    body = task.task_text.strip()
    assert body.endswith(CLOSING), f"{task.key}: task.md does not end with the closing sentence"
    lines = body[: -len(CLOSING)].strip().splitlines()
    if lines and _HEADER.fullmatch(lines[0].strip()):
        lines = lines[1:]
    request = " ".join(re.sub(r"^\s*>\s?", "", line) for line in lines)
    return " ".join(request.split()).strip("\"\u201c\u201d ")


def _plain(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').split())


def test_each_held_out_task_is_in_the_users_voice(held_out):
    for task in held_out:
        request = _request(task)
        words = request.split()
        assert 0 < len(words) <= 120, f"{task.key}: the quoted request is {len(words)} words (at most 120)"
        assert not _BULLET.search(request), f"{task.key}: the request has a bullet list"
        assert not _BULLET.search(task.task_text), f"{task.key}: task.md has a bullet list"
        assert "conventional design" not in task.task_text.lower(), f"{task.key}: task.md names the conventional design"


# the seven users' words, word for word, from `.superpowers/sdd/1e-task-5-brief.md` (Design, "The held-out set")
USERS_WORDS = {
    "pegboard_holder": "I've got a pegboard over my workbench, the usual kind with quarter-inch holes an inch apart. I'd like a printed holder for my six screwdrivers, handles up and shafts down through it. The biggest shaft is 8mm and the handles are about 30mm across. It mustn't come off the board when I pull a screwdriver out.",
    "pi_case": "A case for my Raspberry Pi 4. I need to plug in the USB-C power, both micro-HDMI, the four USB ports and the network cable with the case shut, and get the microSD card out without opening it. It'll sit on a shelf running all day, so it has to stay cool. I'd like to open it with a screwdriver if I need to.",
    "shaft_collar": "I need a clamp-on collar for a 12mm steel shaft on a small machine I'm building, to stop a pulley sliding along it. It has to grip hard, come off again, and not chew up the shaft. Machined aluminium.",
    "drawer_pull": "Handles for my kitchen drawers: plain machined aluminium bars, about 160mm long, screwed on from inside the drawer at the usual 128mm spacing. The drawer fronts are 19mm thick. I want to get my fingers behind them easily.",
    "step_stool": "A two-step stool in pine so my kids can reach the bathroom sink, with the top step about 450mm up. It mustn't tip or wobble when they stand on the edge of a step, and it should be light enough for them to move.",
    "planter_box": "A raised planter for my patio, about 900 by 400mm and 400mm deep, in cedar, on short legs so it's off the ground. I'll fill it with soil, so it has to take the weight and not rot or burst. I'm not a woodworker.",
    "spool_holder": "A wall-mounted holder for a 1kg filament spool next to my printer, so the spool turns freely as the printer pulls the filament. The spools are about 200mm across and 70mm wide with a 53mm hole. I'd rather not print anything that wears out.",
}


def test_the_held_out_set_is_the_seven_of_the_brief(held_out):
    assert sorted(task.id for task in held_out) == sorted(USERS_WORDS)


def test_each_held_out_request_is_the_briefs_words_word_for_word(held_out):
    for task in held_out:
        assert task.id in USERS_WORDS, f"{task.key}: not one of the brief's seven"
        assert _plain(_request(task)) == _plain(USERS_WORDS[task.id]), \
            f"{task.key}: the quoted request differs from the brief's table"


def test_the_header_line_is_allowed_and_is_not_part_of_the_request():
    class Fake:
        key = "held-out/x"
        task_text = f'**Raised planter** (woodwork, cedar)\n\n> "A raised planter. It is big."\n\n{CLOSING}\n'

    assert _request(Fake) == "A raised planter. It is big."
    Fake.task_text = f'A raised planter. It is big.\n\n{CLOSING}\n'
    assert _request(Fake) == "A raised planter. It is big."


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
    assert LEAK_CHECK.is_file(), "evals/tasks/held-out/LEAK-CHECK.md is missing"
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


# -- the fresh set (1e Task 11a, Decision 37) --------------------------------------------------------------

FRESH = TASKS_DIR / "fresh"
FRESH_LEAK_CHECK = FRESH / "LEAK-CHECK.md"

# the six users' words, word for word, from `.superpowers/sdd/task-11a-brief.md` ("The six")
FRESH_WORDS = {
    "battery_box": "I need a box to hold four AA batteries for a little project, wired in series so it gives about 6 volts. The lid should snap on so I can change the batteries without tools, with a hole for the two wires to come out. It'll be tucked inside something else, so nothing should rattle.",
    "switch_plate": "A cover plate for an ordinary single light switch in my house in the US, the standard toggle kind. Printed in white, screwed on with the two screws from the old plate. It should sit flat against the wall and not crack when I tighten it.",
    "arca_plate": "A quick-release plate for my camera so it clicks into my tripod head, which takes the usual Arca-Swiss plates. It screws into the camera's tripod socket and mustn't twist on the camera when I tilt the lens up or down. Machined aluminium, about 90mm long, the length of the camera's base.",
    "vesa_bracket": "I want to hang my 24-inch monitor under the shelf above my desk instead of using its stand. It has the usual VESA holes on the back, 100 by 100mm, and weighs about 4kg. The shelf is 18mm plywood. Machined aluminium is fine. It has to be safe hanging there every day.",
    "tool_tote": "A wooden tool carrier in pine, the open-top kind with a handle along the middle, about 500mm long, for carrying hand tools around the house. It'll get knocked about and carry maybe 10kg. I've got basic tools: a saw, a drill and some clamps.",
    "sawhorse": "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold under me.",
}


@pytest.fixture(scope="module")
def fresh():
    found = _load("fresh")
    assert found, "evals/tasks/fresh/ has no task (the six fresh tasks are part of Task 11a)"
    return found


def test_the_fresh_set_is_the_six_of_the_brief(fresh):
    assert sorted(task.id for task in fresh) == sorted(FRESH_WORDS)
    assert all(task.key == f"fresh/{task.id}" and task.start is None for task in fresh)


def test_the_fresh_set_spans_the_processes(fresh):
    processes = {p for task in fresh for p in task.processes}
    assert {"fdm", "cnc", "none"} <= processes, f"fresh processes: {sorted(processes)}"


def test_at_least_two_fresh_tasks_are_assemblies(fresh):
    assemblies = [task.id for task in fresh
                  if any("Assembly" in must.title or "Assembly" in must.body for must in task.must_haves)]
    assert len(assemblies) >= 2, f"fresh assemblies (the word Assembly in a must-have): {assemblies}"


def test_every_fresh_must_have_has_a_source(fresh):
    for task in fresh:
        for must in task.must_haves:
            assert must.sources and all(s.strip() for s in must.sources), \
                f"{task.key}: must-have {must.id} has no source"


def test_a_fresh_reference_has_six_to_twelve_must_haves_and_its_sections(fresh):
    for task in fresh:
        assert 6 <= len(task.must_haves) <= 12, f"{task.key}: {len(task.must_haves)} must-haves"
        names = _section_names(task)
        assert [n for n in names if n in _SECTIONS] == list(_SECTIONS), f"{task.key}: sections are {names}"
        assert task.keeps == () and task.start is None


def test_each_fresh_task_has_conventions_with_sources_and_a_checklist(fresh):
    for task in fresh:
        path = task.path / "conventions.md"
        assert path.is_file(), f"{task.key}: no conventions.md"
        text = path.read_text(encoding="utf-8")
        cited = [line for line in text.splitlines() if "http" in line or _STANDARD.search(line)]
        assert len(cited) >= 8, f"{task.key}: conventions.md cites {len(cited)} sources (lines with http or a standard); want 8"
        assert re.search(r"^(#+\s*|\*\*)checklist", text, re.IGNORECASE | re.MULTILINE), \
            f"{task.key}: conventions.md has no checklist section"


def test_each_fresh_task_is_in_the_users_voice(fresh):
    for task in fresh:
        request = _request(task)
        words = request.split()
        assert 0 < len(words) <= 120, f"{task.key}: the quoted request is {len(words)} words (at most 120)"
        assert not _BULLET.search(request), f"{task.key}: the request has a bullet list"
        assert not _BULLET.search(task.task_text), f"{task.key}: task.md has a bullet list"
        assert "conventional design" not in task.task_text.lower(), f"{task.key}: task.md names the conventional design"


def test_each_fresh_request_is_the_briefs_words_word_for_word(fresh):
    for task in fresh:
        assert task.id in FRESH_WORDS, f"{task.key}: not one of the brief's six"
        assert _plain(_request(task)) == _plain(FRESH_WORDS[task.id]), \
            f"{task.key}: the quoted request differs from the brief's table"


def test_the_fresh_fence_is_written():
    readme = FRESH / "README.md"
    assert readme.is_file(), "evals/tasks/fresh/README.md (the fence) is missing"
    text = readme.read_text(encoding="utf-8")
    for needle in ("Task 8, 9 or 10", "dev set", "baseline", "controller", "LEAK-CHECK.md"):
        assert needle in text, f"the fence does not mention {needle!r}"


def test_the_fresh_leak_check_lists_every_fresh_task_once_and_each_passes():
    assert FRESH_LEAK_CHECK.is_file(), "evals/tasks/fresh/LEAK-CHECK.md is missing (the leak check of Task 11a)"
    tasks = _load("fresh")
    assert tasks, "fresh/LEAK-CHECK.md exists but there are no fresh tasks"
    text = FRESH_LEAK_CHECK.read_text(encoding="utf-8")
    rows = [_cells(line) for line in text.splitlines() if line.lstrip().startswith("|")]
    rows = [cells for cells in rows if len(cells) >= 3 and not set(cells[0]) <= set("-: ")]
    for task in tasks:
        mine = [cells for cells in rows if cells[0] in (task.id, task.key)]
        assert len(mine) == 1, f"fresh/LEAK-CHECK.md lists {task.id} {len(mine)} times (want exactly once)"
        assert mine[0][2].lower() == "passes", f"fresh/LEAK-CHECK.md: {task.id} verdict is {mine[0][2]!r}, not passes"
    listed = {cells[0].removeprefix("fresh/") for cells in rows} & {t.id for t in tasks}
    assert listed == {t.id for t in tasks}
    assert not [c for c in rows if c[2].lower() == "leaks"], "fresh/LEAK-CHECK.md has a leaks verdict"
    assert re.search(r"commit\b.*\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b", text, re.IGNORECASE), \
        "fresh/LEAK-CHECK.md names no commit"


# -- the m2e set (M2e Task 11) -----------------------------------------------------------------------------

M2E = TASKS_DIR / "m2e"
M2E_LEAK_CHECK = M2E / "LEAK-CHECK.md"

# the six users' words, word for word, from the controller's Task 11 brief ("The six tasks and the user's exact
# words")
M2E_WORDS = {
    "vesa_adapter": "My new monitor arm only has the bigger 100mm VESA holes, but my old monitor only has the small 75mm pattern on the back. I need an adapter plate to go between them. The monitor weighs about 3kg. Machined aluminium, please, and it should look tidy since you can see it from the side.",
    "stepper_mount": "I'm building a little camera slider and need a printed bracket to hold a NEMA 17 stepper motor at the end of a 2020 aluminium extrusion, so a GT2 pulley on the motor can drive a belt running along the rail. It shouldn't flex when the belt is tight.",
    "gridfinity_baseplate": "I want to fill my desk drawer with Gridfinity. The inside of the drawer is 380mm by 290mm and 60mm deep. Can you make me baseplates that fill it as fully as possible, in pieces small enough for my printer's 220mm bed, and that don't slide around in the drawer?",
    "workbench": "I want a simple workbench for my garage, built from 2x4s with a sheet of plywood for the top, all screwed together, nothing fancy. About 1200mm long and 600mm deep, at a comfortable standing height for me (I'm 1.75m). It has to stay solid when I'm hammering on it, not wobble side to side, and have a shelf underneath for storage.",
    "bike_light_mount": "My bike light's rubber strap broke. I'd like a printed clamp that holds the light on my handlebar, the normal 31.8mm bar next to the stem. The light is a round tube about 25mm across and 90mm long. It needs to stay put on bumpy roads and not scratch the bar.",
    "cable_chain": "I need a printed cable chain, the snap-together kind, to guide the cables to my 3D printer's moving bed. The cables together are about 15mm wide and 8mm thick, and the chain has to bend round a curve about 80mm across without pinching them. I can snap the links together myself.",
}
M2E_IDS = tuple(M2E_WORDS)

# the cards that apply to each, set by the controller from spec §5's table (Task 11 brief, "cards = [...]")
M2E_CARDS = {
    "vesa_adapter": ["vesa"], "stepper_mount": ["nema_motor"], "gridfinity_baseplate": ["gridfinity"],
    "workbench": ["timber", "wood_screws"], "bike_light_mount": [], "cable_chain": [],
}


def _m2e_task(ident: str):
    """One m2e task, loaded on its own so a writer can check theirs with `-k <id>`."""
    path = M2E / ident
    assert path.is_dir(), f"evals/tasks/m2e/{ident}/ is missing (one of the six of M2e Task 11)"
    return load_task(path)


@pytest.fixture(scope="module")
def m2e():
    found = _load("m2e")
    assert found, "evals/tasks/m2e/ has no task (the six m2e tasks are part of M2e Task 11)"
    return found


def _is_assembly(task) -> bool:
    return any("Assembly" in must.title or "Assembly" in must.body for must in task.must_haves)


# - the set as a whole

def test_the_m2e_set_is_the_six_of_the_brief(m2e):
    assert sorted(task.id for task in m2e) == sorted(M2E_IDS)
    assert all(task.key == f"m2e/{task.id}" and task.start is None for task in m2e)


def test_the_m2e_set_spans_the_processes(m2e):
    processes = {p for task in m2e for p in task.processes}
    assert {"fdm", "cnc", "none"} <= processes, f"m2e processes: {sorted(processes)}"


def test_at_least_two_m2e_tasks_are_assemblies(m2e):
    assemblies = [task.id for task in m2e if _is_assembly(task)]
    assert len(assemblies) >= 2, f"m2e assemblies (the word Assembly in a must-have): {assemblies}"


def test_at_least_four_m2e_tasks_touch_a_card_and_two_touch_none(m2e):
    carded = [task.id for task in m2e if task.cards]
    uncarded = [task.id for task in m2e if not task.cards]
    assert len(carded) >= 4, f"m2e tasks with cards: {carded} (want at least 4)"
    assert len(uncarded) >= 2, f"m2e tasks with cards = []: {uncarded} (want at least 2)"


def test_each_m2e_task_names_the_cards_the_controller_set(m2e):
    assert {task.id: sorted(task.cards) for task in m2e} == {k: sorted(v) for k, v in M2E_CARDS.items()}


def test_the_m2e_fence_is_written():
    readme = M2E / "README.md"
    assert readme.is_file(), "evals/tasks/m2e/README.md (the fence) is missing"
    text = readme.read_text(encoding="utf-8")
    for needle in ("controller", "task writers", "leak-check reviewer", "harness", "card implementer", "skill",
                   "fresh set", "LEAK-CHECK.md"):
        assert needle in text, f"the fence does not mention {needle!r}"


def test_the_m2e_leak_check_lists_every_m2e_task_once_and_each_passes():
    assert M2E_LEAK_CHECK.is_file(), "evals/tasks/m2e/LEAK-CHECK.md is missing (the leak check of M2e Task 11)"
    tasks = _load("m2e")
    assert tasks, "m2e/LEAK-CHECK.md exists but there are no m2e tasks"
    text = M2E_LEAK_CHECK.read_text(encoding="utf-8")
    rows = [_cells(line) for line in text.splitlines() if line.lstrip().startswith("|")]
    rows = [cells for cells in rows if len(cells) >= 3 and not set(cells[0]) <= set("-: ")]
    for task in tasks:
        mine = [cells for cells in rows if cells[0] in (task.id, task.key)]
        assert len(mine) == 1, f"m2e/LEAK-CHECK.md lists {task.id} {len(mine)} times (want exactly once)"
        assert mine[0][2].lower() == "passes", f"m2e/LEAK-CHECK.md: {task.id} verdict is {mine[0][2]!r}, not passes"
    assert not [c for c in rows if c[2].lower() == "leaks"], "m2e/LEAK-CHECK.md has a leaks verdict"
    assert re.search(r"commit\b.*\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b", text, re.IGNORECASE), \
        "m2e/LEAK-CHECK.md names no commit"


# - each task, selectable with `-k <id>`

@pytest.mark.parametrize("ident", M2E_IDS)
def test_an_m2e_task_loads_in_its_set(ident):
    task = _m2e_task(ident)
    assert (task.set, task.key, task.start, task.keeps) == ("m2e", f"m2e/{ident}", None, ())


@pytest.mark.parametrize("ident", M2E_IDS)
def test_every_must_have_of_an_m2e_task_has_a_source(ident):
    task = _m2e_task(ident)
    for must in task.must_haves:
        assert must.sources and all(s.strip() for s in must.sources), f"{task.key}: must-have {must.id} has no source"


@pytest.mark.parametrize("ident", M2E_IDS)
def test_an_m2e_reference_has_six_to_twelve_must_haves_and_its_sections(ident):
    task = _m2e_task(ident)
    assert 6 <= len(task.must_haves) <= 12, f"{task.key}: {len(task.must_haves)} must-haves"
    names = _section_names(task)
    assert [n for n in names if n in _SECTIONS] == list(_SECTIONS), f"{task.key}: sections are {names}"


@pytest.mark.parametrize("ident", M2E_IDS)
def test_an_m2e_task_has_conventions_with_sources_and_a_checklist(ident):
    task = _m2e_task(ident)
    path = task.path / "conventions.md"
    assert path.is_file(), f"{task.key}: no conventions.md"
    text = path.read_text(encoding="utf-8")
    cited = [line for line in text.splitlines() if "http" in line or _STANDARD.search(line)]
    assert len(cited) >= 8, f"{task.key}: conventions.md cites {len(cited)} sources (lines with http or a standard); want 8"
    assert re.search(r"^(#+\s*|\*\*)checklist", text, re.IGNORECASE | re.MULTILINE), \
        f"{task.key}: conventions.md has no checklist section"


@pytest.mark.parametrize("ident", M2E_IDS)
def test_an_m2e_task_is_in_the_users_voice(ident):
    task = _m2e_task(ident)
    request = _request(task)
    words = request.split()
    assert 0 < len(words) <= 120, f"{task.key}: the quoted request is {len(words)} words (at most 120)"
    assert not _BULLET.search(request), f"{task.key}: the request has a bullet list"
    assert not _BULLET.search(task.task_text), f"{task.key}: task.md has a bullet list"
    assert "conventional design" not in task.task_text.lower(), f"{task.key}: task.md names the conventional design"


@pytest.mark.parametrize("ident", M2E_IDS)
def test_an_m2e_request_is_the_briefs_words_word_for_word(ident):
    task = _m2e_task(ident)
    assert _plain(_request(task)) == _plain(M2E_WORDS[ident]), f"{task.key}: the quoted request differs from the brief's table"
