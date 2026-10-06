"""The manifest, its states and resumption; plan, prepare, collect, status; the brief; the adapter; the CLI.
Every run lives in `tmp_path`; the tasks are the two fixtures; no agent is ever started."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from evals import __main__ as cli
from evals import gates, model, runner, tasks
from evals.adapters import ADAPTERS, Adapter, ClaudeCodeAdapter
from evals.model import ALL_STATES, ARMS, FAILED, REPO, STATES, HarnessError, Manifest, SessionEntry, run_dir, session_dir

from .conftest import PLATE_START

DATE = "2026-10-03"
BOTH = ["held-out", "modification"]


def plan_both(runs, checkout, task_root, *, attempts=2, arm="baseline", **kw) -> Manifest:
    return runner.plan(sets=BOTH, arm=arm, attempts=attempts, checkout=checkout, date=DATE, runs=runs,
                       task_root=task_root, **kw)


def head(checkout: Path) -> str:
    return subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def tree_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        digest.update(str(item.relative_to(path)).encode())
        if item.is_file():
            digest.update(item.read_bytes())
    return digest.hexdigest()


@pytest.fixture
def briefs(tmp_path, monkeypatch) -> Path:
    """A briefs directory of its own (the real base brief, no arm files), swapped in for `runner.BRIEFS`."""
    path = tmp_path / "briefs"
    (path / "arms").mkdir(parents=True)
    shutil.copy(runner.BRIEFS / "base.md", path / "base.md")
    monkeypatch.setattr(runner, "BRIEFS", path)
    return path


# -- the model --------------------------------------------------------------------------------------------

def test_the_constants():
    assert STATES == ("planned", "prepared", "ran", "gated", "scored")
    assert ARMS == ("pilot", "baseline", "review", "strict", "reviewer", "combined", "web", "cards")
    assert model.RUNS == REPO / "evals" / "runs"
    assert (REPO / "evals" / "__init__.py").is_file()


def test_run_and_session_directories(tmp_path):
    assert run_dir("2026-10-03-baseline", tmp_path) == tmp_path / "2026-10-03-baseline"
    assert session_dir(tmp_path / "r", "plate-1") == tmp_path / "r" / "sessions" / "plate-1"


# -- plan -------------------------------------------------------------------------------------------------

def test_plan_lists_the_sessions_in_order_and_records_the_checkout(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    assert [(s.id, s.task, s.attempt, s.state, s.second, s.blind) for s in manifest.sessions] == [
        ("plate-1", "held-out/plate", 1, "planned", False, {}),
        ("plate-2", "held-out/plate", 2, "planned", False, {}),
        ("plate_wider-1", "modification/plate_wider", 1, "planned", False, {}),
        ("plate_wider-2", "modification/plate_wider", 2, "planned", False, {})]
    assert manifest.run == f"{DATE}-baseline"
    assert (manifest.sets, manifest.arm, manifest.attempts, manifest.tasks) == (BOTH, "baseline", 2, None)
    assert manifest.checkout == str(checkout) and manifest.commit == head(checkout)
    assert manifest.aicad == ["uv", "run", "--project", str(checkout), "aicad"]
    assert manifest.scoring_aicad == ["uv", "run", "--project", str(REPO), "aicad"]
    assert manifest.strict_aicad is None
    assert (manifest.adapter, manifest.agent_model, manifest.scorer_model) == ("claude-code", "sonnet", "opus")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", manifest.created)
    on_disk = json.loads((runs / manifest.run / "manifest.json").read_text())
    assert on_disk["manifest"] == 1 and list(on_disk)[:3] == ["manifest", "run", "sets"]
    assert Manifest.load(runs / manifest.run / "manifest.json") == manifest


def test_sessions_follow_set_order_then_task_id_then_attempt(runs, checkout, task_root):
    manifest = runner.plan(sets=["modification", "held-out"], arm="pilot", attempts=1, checkout=checkout,
                           date=DATE, runs=runs, task_root=task_root)
    assert [s.task for s in manifest.sessions] == ["held-out/plate", "modification/plate_wider"]
    assert manifest.sets == ["held-out", "modification"]


def test_replanning_with_the_same_arguments_returns_the_same_manifest(runs, checkout, task_root):
    first = plan_both(runs, checkout, task_root)
    path = runs / first.run / "manifest.json"
    before = path.read_bytes()
    assert plan_both(runs, checkout, task_root) == first
    assert path.read_bytes() == before


def test_replanning_with_other_arguments_is_refused_naming_the_difference(runs, checkout, task_root):
    plan_both(runs, checkout, task_root)
    with pytest.raises(HarnessError, match="attempts"):
        plan_both(runs, checkout, task_root, attempts=3)
    with pytest.raises(HarnessError, match="tasks"):
        plan_both(runs, checkout, task_root, tasks=["plate"])
    with pytest.raises(HarnessError, match="agent_model"):
        plan_both(runs, checkout, task_root, agent_model="opus")


def test_replanning_does_not_overwrite_progress(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    runner.prepare(manifest, run_dir(manifest.run, runs), task_root=task_root)
    again = plan_both(runs, checkout, task_root)
    assert [s.state for s in again.sessions] == ["prepared"] * 4


def test_plan_can_limit_the_tasks(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root, tasks=["plate_wider"], attempts=1)
    assert [s.id for s in manifest.sessions] == ["plate_wider-1"]
    assert manifest.tasks == ["plate_wider"]
    with pytest.raises(HarnessError, match="nope"):
        plan_both(runs, checkout, task_root, tasks=["nope"], arm="strict")


@pytest.mark.parametrize("kwargs, fragment", [
    ({"sets": ["weekly"]}, "weekly"), ({"sets": ["dev"]}, "dev"), ({"arm": "fancy"}, "fancy"),
    ({"attempts": 0}, "attempts"), ({"adapter": "carrier-pigeon"}, "carrier-pigeon"),
    ({"date": "10/03/2026"}, "date")])
def test_plan_refuses_bad_arguments(runs, checkout, task_root, kwargs, fragment):
    args = dict(sets=BOTH, arm="baseline", attempts=1, checkout=checkout, date=DATE, runs=runs, task_root=task_root)
    args.update(kwargs)
    with pytest.raises(HarnessError, match=fragment):
        runner.plan(**args)


def test_plan_refuses_a_checkout_that_is_not_a_git_directory(runs, tmp_path, task_root):
    (tmp_path / "plain").mkdir()
    with pytest.raises(HarnessError, match="plain"):
        plan_both(runs, tmp_path / "plain", task_root)


def test_the_manifest_refuses_what_it_does_not_know(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    path = runs / manifest.run / "manifest.json"
    data = json.loads(path.read_text())
    data["manifest"] = 2
    path.write_text(json.dumps(data))
    with pytest.raises(HarnessError, match="manifest"):
        Manifest.load(path)
    with pytest.raises(HarnessError, match="no-such"):
        manifest.entry("no-such")
    assert manifest.entry("plate-2").attempt == 2
    assert isinstance(manifest.entry("plate-2"), SessionEntry)


# -- prepare ----------------------------------------------------------------------------------------------

def files_of(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()
            and ".aicad" not in p.parts and "out" not in p.relative_to(root).parts[:1]}


def test_prepare_makes_each_sessions_directory(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    prepared = runner.prepare(manifest, rd, task_root=task_root)
    assert [sid for sid, _ in prepared] == [s.id for s in manifest.sessions]
    assert [s.state for s in manifest.sessions] == ["prepared"] * 4
    assert Manifest.load(rd / "manifest.json") == manifest
    for entry in manifest.sessions:
        task = tasks.find_task(entry.task, task_root)
        sdir = session_dir(rd, entry.id)
        assert (sdir / "task.md").read_text() == task.task_text
        assert (sdir / "brief.md").is_file() and (sdir / "bin" / "aicad").is_file()
        assert (sdir / "project").is_dir()
        if task.start is None:
            assert list((sdir / "project").iterdir()) == []
        else:
            assert files_of(sdir / "project") == files_of(task.start)
            assert (sdir / "project" / "parts" / "plate.py").is_file()


def test_a_modification_projects_copy_leaves_out_its_caches(runs, checkout, task_root, tmp_path):
    root = tmp_path / "tasks"
    shutil.copytree(task_root, root, ignore=shutil.ignore_patterns("out", ".aicad"))
    start = root / "modification" / "plate_wider" / "start"
    (start / "out").mkdir()
    (start / "out" / "plate-iso.png").write_text("x")
    (start / ".aicad").mkdir()
    (start / ".aicad" / "cache").write_text("x")
    (start / "parts" / "__pycache__").mkdir()
    (start / "parts" / "__pycache__" / "plate.pyc").write_text("x")
    manifest = plan_both(runs, checkout, root, attempts=1)
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=root)
    project = session_dir(rd, "plate_wider-1") / "project"
    assert sorted(p.name for p in project.iterdir()) == [".gitignore", "parts", "project.toml"]
    assert sorted(p.name for p in (project / "parts").iterdir()) == ["plate.py"]


def test_the_wrapper_names_the_trace_file_and_the_checkout(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root, attempts=1)
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=task_root)
    wrapper = session_dir(rd, "plate-1") / "bin" / "aicad"
    text = wrapper.read_text()
    assert os.access(wrapper, os.X_OK)
    assert text.startswith("#!/bin/sh\n")
    assert str(session_dir(rd, "plate-1") / "trace.jsonl") in text
    assert str(checkout) in text and "uv run --project" in text and '"$@"' in text


def test_the_wrapper_runs_its_command_with_the_trace_set(tmp_path):
    runner.write_wrapper(tmp_path / "bin" / "aicad", ["sh", "-c", 'echo "$AICAD_TRACE|$*"', "x"],
                         tmp_path / "my trace.jsonl")
    out = subprocess.run([str(tmp_path / "bin" / "aicad"), "build", "a b"], capture_output=True, text=True,
                         check=True, env={"PATH": os.environ["PATH"]}).stdout
    assert out == f"{tmp_path / 'my trace.jsonl'}|build a b\n"


def test_the_brief_is_filled_and_the_prompt_names_it(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    prompts = dict(runner.prepare(manifest, rd, task_root=task_root))
    for entry in manifest.sessions:
        sdir = session_dir(rd, entry.id)
        brief = (sdir / "brief.md").read_text()
        assert "{{" not in brief
        assert str(sdir / "project") in brief and "parts/plate.py" in brief
        assert str(sdir / "bin" / "aicad") in brief and str(sdir / "task.md") in brief
        assert str(checkout) in brief and f"Eval session `{entry.id}`" in brief
        assert prompts[entry.id] == ADAPTERS["claude-code"].session_prompt(sdir / "brief.md", entry.id)
        assert str(sdir / "brief.md") in prompts[entry.id]
    assert "Before you finish" not in brief


def test_a_second_prepare_changes_nothing_and_returns_no_prompt(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=task_root)
    before = tree_digest(rd)
    assert runner.prepare(manifest, rd, task_root=task_root) == []
    assert tree_digest(rd) == before


def test_prepare_can_limit_itself_to_one_session(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    assert [sid for sid, _ in runner.prepare(manifest, rd, task_root=task_root, session="plate-2")] == ["plate-2"]
    assert runner.status(manifest) == {"planned": 3, "prepared": 1}
    with pytest.raises(HarnessError, match="no-such"):
        runner.prepare(manifest, rd, task_root=task_root, session="no-such")


def test_an_arm_with_no_instruction_file_is_refused_at_prepare(runs, checkout, task_root, briefs):
    manifest = plan_both(runs, checkout, task_root, arm="review")
    rd = run_dir(manifest.run, runs)
    with pytest.raises(HarnessError, match="review.md"):
        runner.prepare(manifest, rd, task_root=task_root)
    assert [s.state for s in manifest.sessions] == ["planned"] * 4
    assert not (rd / "sessions").exists()


def test_an_arms_instruction_becomes_a_section_of_the_brief(runs, checkout, task_root, briefs):
    (briefs / "arms" / "review.md").write_text("Run the review before you finish.\n")
    manifest = plan_both(runs, checkout, task_root, arm="review", attempts=1)
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=task_root)
    brief = (session_dir(rd, "plate-1") / "brief.md").read_text()
    assert "\n## Before you finish\n\nRun the review before you finish.\n" in brief


def test_the_combined_arm_joins_the_three_in_order(runs, checkout, task_root, briefs):
    (briefs / "arms" / "strict.md").write_text("STRICT {{aicad}}\n")
    (briefs / "arms" / "reviewer.md").write_text("REVIEWER\n")
    manifest = plan_both(runs, checkout, task_root, arm="combined", attempts=1)
    rd = run_dir(manifest.run, runs)
    with pytest.raises(HarnessError, match="review.md"):  # one missing file refuses the whole arm
        runner.prepare(manifest, rd, task_root=task_root)
    (briefs / "arms" / "review.md").write_text("REVIEW\n")
    runner.prepare(manifest, rd, task_root=task_root)
    brief = (session_dir(rd, "plate-1") / "brief.md").read_text()
    section = brief.split("## Before you finish\n", 1)[1]
    assert section.index("REVIEW\n") < section.index("STRICT ") < section.index("REVIEWER")
    assert "{{" not in brief and str(session_dir(rd, "plate-1") / "bin" / "aicad") in section


def test_the_pilot_and_the_baseline_add_nothing(runs, checkout, task_root, briefs):
    for arm in ("pilot", "baseline"):
        manifest = plan_both(runs, checkout, task_root, arm=arm, attempts=1)
        rd = run_dir(manifest.run, runs)
        runner.prepare(manifest, rd, task_root=task_root)
        assert "Before you finish" not in (session_dir(rd, "plate-1") / "brief.md").read_text()


def test_the_web_arm_adds_the_web_to_the_sources(runs, checkout, task_root, briefs):
    manifest = plan_both(runs, checkout, task_root, arm="web", attempts=1)
    rd = run_dir(manifest.run, runs)
    with pytest.raises(HarnessError, match="web.md"):  # no instruction file: refused before anything is made
        runner.prepare(manifest, rd, task_root=task_root)
    assert not (rd / "sessions").exists()
    (briefs / "arms" / "web.md").write_text("- WEB, then {{aicad}}.\n")
    runner.prepare(manifest, rd, task_root=task_root)
    sdir = session_dir(rd, "plate-1")
    brief = (sdir / "brief.md").read_text()
    sources = brief.split("## Sources\n", 1)[1].split("You may **not**", 1)[0]
    assert sources.endswith(f"and this brief.\n- WEB, then {sdir / 'bin' / 'aicad'}.\n\n")
    assert "{{" not in brief and "Before you finish" not in brief


def test_the_cards_arm_has_the_baselines_brief_and_differs_only_by_its_checkout(runs, checkout, task_root,
                                                                                 briefs):
    briefs_seen = {}
    for arm in ("baseline", "cards"):  # no instruction file: the cards arm needs none
        manifest = plan_both(runs, checkout, task_root, arm=arm, attempts=1)
        rd = run_dir(manifest.run, runs)
        runner.prepare(manifest, rd, task_root=task_root)
        briefs_seen[arm] = (session_dir(rd, "plate-1") / "brief.md").read_text().replace(str(rd), "<run>")
    assert briefs_seen["cards"] == briefs_seen["baseline"]
    assert "Before you finish" not in briefs_seen["cards"]


def test_no_other_arm_mentions_the_web(runs, checkout, task_root, briefs):
    (briefs / "arms" / "web.md").write_text("- WEB\n")
    for arm in ("pilot", "baseline"):
        manifest = plan_both(runs, checkout, task_root, arm=arm, attempts=1)
        rd = run_dir(manifest.run, runs)
        runner.prepare(manifest, rd, task_root=task_root)
        brief = (session_dir(rd, "plate-1") / "brief.md").read_text()
        assert "WEB" not in brief and "and this brief.\n\nYou may **not**" in brief


def test_render_brief():
    assert runner.render_brief("a {{x}} b {{x}} {{y}}", {"x": "1", "y": "2", "z": "3"}) == "a 1 b 1 2"
    with pytest.raises(HarnessError, match="left"):
        runner.render_brief("a {{x}} {{missing}}", {"x": "1"})


def test_the_base_brief_uses_only_the_placeholders_it_documents():
    text = (runner.BRIEFS / "base.md").read_text()
    names = set(re.findall(r"\{\{(\w+)\}\}", text))
    assert names == {"session", "project", "task", "aicad", "checkout", "quiet", "main", "web"}
    values = {name: f"<{name}>" for name in names}
    filled = runner.render_brief(text, values)
    headings, fenced = [], False
    for line in filled.splitlines():
        fenced ^= line.startswith("```")
        if line.startswith("## ") and not fenced:
            headings.append(line)
    assert headings == ["## Who you are", "## Your directory and your report", "## Sources",
                        "## MCP resources and the CLI", "## The project", "## Done when", "## Rules",
                        "## Workflow", "## Report format"]
    for needed in ("`## Result`", "`## Design`", "`## Check items`", "`## Measurements`", "`## Friction`",
                   "`## Renders`", "designing-an-object", "never `uv run aicad`", "pkill -f"):
        assert needed in filled or needed.strip("`") in filled, needed


def test_the_base_brief_allows_any_aicad_commands_output_naming_aicad_card():
    # M2e card gaps A3: an agent unsure whether `aicad card` was allowed; the same brief for every arm, since a
    # checkout without cards simply errors on it
    text = (runner.BRIEFS / "base.md").read_text()
    sources = text.split("## Sources\n", 1)[1].split("You may **not**", 1)[0]
    assert "- the output of any `{{aicad}}` command, for example:\n" in sources
    assert "`{{aicad}} card` (the index of the spec cards) and `{{aicad}} card NAME` (a card)" in sources
    for named in ("`{{aicad}} --help`", "`{{aicad}} skill NAME`", "`{{aicad}} help lints`",
                  "`{{aicad}} catalog QUERY`"):
        assert named in sources, named
    table = text.split("## MCP resources and the CLI\n", 1)[1].split("## The project", 1)[0]
    assert "| `aicad://cards` | `{{aicad}} card` |" in table
    assert "| `aicad://cards/NAME` | `{{aicad}} card NAME` |" in table


# -- collect and status -----------------------------------------------------------------------------------

def prepared_run(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    runner.prepare(manifest, rd, task_root=task_root)
    return manifest, rd


def test_collect_saves_the_report_and_usage_and_advances_the_session(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="# Plate\n\nDone.\n", tokens=12345, tool_uses=42, wall_ms=987000)
    sdir = session_dir(rd, "plate-1")
    assert (sdir / "report.md").read_text() == "# Plate\n\nDone.\n"
    assert json.loads((sdir / "usage.json").read_text()) == {"tokens": 12345, "tool_uses": 42, "wall_ms": 987000}
    assert manifest.entry("plate-1").state == "ran"
    assert Manifest.load(rd / "manifest.json").entry("plate-1").state == "ran"


def test_collecting_a_planned_session_is_refused(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    with pytest.raises(HarnessError, match="planned"):
        runner.collect(manifest, rd, "plate-1", report="x", tokens=1, tool_uses=1, wall_ms=1)
    assert not (rd / "sessions" / "plate-1").exists()


def test_collecting_twice_keeps_the_first_collection(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="first", tokens=1, tool_uses=2, wall_ms=3)
    runner.collect(manifest, rd, "plate-1", report="second", tokens=9, tool_uses=9, wall_ms=9)
    assert (session_dir(rd, "plate-1") / "report.md").read_text() == "first"


def test_collection_notes_say_what_is_missing_without_refusing(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="x", tokens=1, tool_uses=1, wall_ms=1)  # an empty project
    notes = runner.collection_notes(rd, "plate-1", tasks.find_task("held-out/plate", task_root))
    assert any("project.toml" in n for n in notes) and any("parts/plate.py" in n for n in notes)
    assert any("trace.jsonl" in n for n in notes)
    assert manifest.entry("plate-1").state == "ran"
    runner.collect(manifest, rd, "plate_wider-1", report="x", tokens=1, tool_uses=1, wall_ms=1)
    session_dir(rd, "plate_wider-1").joinpath("trace.jsonl").write_text("{}\n")
    assert runner.collection_notes(rd, "plate_wider-1", tasks.find_task("modification/plate_wider", task_root)) == []


def test_a_failed_session_is_recorded_with_its_cause(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="", tokens=0, tool_uses=3, wall_ms=1800000,
                   failed="the agent timed out after 30 minutes")
    sdir = session_dir(rd, "plate-1")
    entry = manifest.entry("plate-1")
    assert (entry.state, entry.failure) == (FAILED, "the agent timed out after 30 minutes")
    assert json.loads((sdir / "usage.json").read_text()) == {
        "tokens": 0, "tool_uses": 3, "wall_ms": 1800000, "failure": "the agent timed out after 30 minutes"}
    assert not (sdir / "report.md").exists()
    on_disk = Manifest.load(rd / "manifest.json").entry("plate-1")
    assert (on_disk.state, on_disk.failure) == (FAILED, entry.failure)
    assert runner.status(manifest) == {"prepared": 3, "failed": 1}
    assert FAILED in ALL_STATES and FAILED not in STATES  # outside the progression


def test_a_failed_cause_cannot_be_empty(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    with pytest.raises(HarnessError, match="cause"):
        runner.collect(manifest, rd, "plate-1", failed="  ")
    assert manifest.entry("plate-1").state == "prepared"


def test_no_later_step_acts_on_a_failed_session(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", failed="crashed")
    manifest.aicad = ["no-such-aicad-command"]  # a gate that ran would raise
    assert gates.run_gates(manifest, rd, task_root=task_root) == []
    assert gates.run_gates(manifest, rd, task_root=task_root, session="plate-1") == []
    with pytest.raises(HarnessError, match="crashed"):
        gates.run_gates(manifest, rd, task_root=task_root, session="plate-1", force=True)
    assert runner.prepare(manifest, rd, task_root=task_root) == []
    runner.collect(manifest, rd, "plate-1", report="late", tokens=1, tool_uses=1, wall_ms=1)  # not forced: no change
    assert manifest.entry("plate-1").state == FAILED
    assert not (session_dir(rd, "plate-1") / "gates.json").exists()


def test_force_redoes_one_sessions_collection(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate-1", report="first", tokens=1, tool_uses=1, wall_ms=1)
    runner.collect(manifest, rd, "plate-1", report="second", tokens=2, tool_uses=2, wall_ms=2, force=True)
    sdir = session_dir(rd, "plate-1")
    assert (sdir / "report.md").read_text() == "second"
    assert json.loads((sdir / "usage.json").read_text()) == {"tokens": 2, "tool_uses": 2, "wall_ms": 2}
    assert manifest.entry("plate-1").state == "ran"

    manifest.entry("plate-1").state = "scored"  # a later step: forcing puts it back to `ran`
    runner.collect(manifest, rd, "plate-1", report="third", tokens=3, tool_uses=3, wall_ms=3, force=True)
    assert manifest.entry("plate-1").state == "ran"
    assert Manifest.load(rd / "manifest.json").entry("plate-1").state == "ran"

    # a failed collection is redone as a good one, and the other way round
    runner.collect(manifest, rd, "plate-1", failed="it died", force=True)
    assert manifest.entry("plate-1").state == FAILED and not (sdir / "report.md").exists()
    runner.collect(manifest, rd, "plate-1", report="recovered", tokens=4, tool_uses=4, wall_ms=4, force=True)
    entry = manifest.entry("plate-1")
    assert (entry.state, entry.failure) == ("ran", None)
    assert "failure" not in json.loads((sdir / "usage.json").read_text())


def test_forcing_a_planned_session_is_still_refused(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    with pytest.raises(HarnessError, match="planned"):
        runner.collect(manifest, run_dir(manifest.run, runs), "plate-1", report="x", force=True)


def test_a_save_keeps_what_another_command_saved_meanwhile(runs, checkout, task_root):
    """`gate` holds the manifest for a long time: a `collect` run in that time must not be reverted."""
    manifest, rd = prepared_run(runs, checkout, task_root)
    path = rd / "manifest.json"
    runner.collect(manifest, rd, "plate-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    gating = Manifest.load(path)  # what a long `gate` holds
    assert gating.entry("plate-2").state == "prepared"

    other = Manifest.load(path)  # a `collect`, run in another process meanwhile
    runner.collect(other, rd, "plate-2", report="r2", tokens=1, tool_uses=1, wall_ms=1)
    runner.collect(other, rd, "plate_wider-1", failed="crashed")

    gating.entry("plate-1").state = "gated"  # the gate finishes its session and saves it
    gating.save_session(path, gating.entry("plate-1"))
    disk = Manifest.load(path)
    assert [(s.id, s.state, s.failure) for s in disk.sessions] == [
        ("plate-1", "gated", None), ("plate-2", "ran", None), ("plate_wider-1", "failed", "crashed"),
        ("plate_wider-2", "prepared", None)]
    assert gating.entry("plate-2").state == "ran"  # and the holder sees it now


def test_a_save_refuses_a_session_another_command_changed_meanwhile(runs, checkout, task_root):
    """A `collect --force` made during a long `gate` of the same session (it resets the state and appends a
    history record) is never written over: the gate's save of that session is refused, not applied."""
    manifest, rd = prepared_run(runs, checkout, task_root)
    path = rd / "manifest.json"
    runner.collect(manifest, rd, "plate-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    gating = Manifest.load(path)  # what a long `gate` holds: plate-1 ran
    other = Manifest.load(path)  # a `collect --force` of the same session, in another process meanwhile
    runner.collect(other, rd, "plate-1", report="r2", tokens=2, tool_uses=1, wall_ms=1, force=True)
    entry = gating.entry("plate-1")
    entry.state, entry.gating = "gated", entry.gating + 1
    with pytest.raises(HarnessError, match="plate-1.*changed"):
        gating.save_session(path, entry)
    disk = Manifest.load(path).entry("plate-1")
    assert (disk.state, len(disk.history), disk.gating) == ("ran", 1, 0)


def test_a_command_saves_its_own_session_again_and_again(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    path = rd / "manifest.json"
    held = Manifest.load(path)
    runner.collect(held, rd, "plate-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    runner.collect(held, rd, "plate-1", report="r2", tokens=1, tool_uses=1, wall_ms=1, force=True)
    held.entry("plate-1").state = "gated"
    held.save_session(path, held.entry("plate-1"))
    assert Manifest.load(path).entry("plate-1").state == "gated"


def test_concurrent_saves_from_threads_lose_nothing(runs, checkout, task_root):
    import threading
    manifest, rd = prepared_run(runs, checkout, task_root)
    path = rd / "manifest.json"
    errors = []

    def work(session):
        try:
            mine = Manifest.load(path)
            for _ in range(5):
                entry = mine.entry(session)
                entry.state = "ran"
                mine.save_session(path, entry)
                entry.state = "prepared"
                mine.save_session(path, entry)
            entry.state = "ran"
            mine.save_session(path, entry)
        except Exception as error:  # noqa: BLE001 - reported below
            errors.append(error)

    threads = [threading.Thread(target=work, args=(s.id,)) for s in manifest.sessions]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert [s.state for s in Manifest.load(path).sessions] == ["ran"] * 4


def test_a_run_resumes_from_its_manifest(runs, checkout, task_root):
    manifest = plan_both(runs, checkout, task_root)
    rd = run_dir(manifest.run, runs)
    assert runner.status(manifest) == {"planned": 4}
    runner.prepare(manifest, rd, task_root=task_root)
    runner.collect(manifest, rd, "plate-1", report="r", tokens=1, tool_uses=1, wall_ms=1)

    fresh = Manifest.load(rd / "manifest.json")  # a fresh call: nothing but the manifest on disk
    assert runner.status(fresh) == {"prepared": 3, "ran": 1}
    assert runner.prepare(fresh, rd, task_root=task_root) == []
    for sid in ("plate-2", "plate_wider-1", "plate_wider-2"):
        runner.collect(fresh, rd, sid, report=sid, tokens=1, tool_uses=1, wall_ms=1)
    assert runner.status(Manifest.load(rd / "manifest.json")) == {"ran": 4}
    assert (session_dir(rd, "plate_wider-2") / "report.md").read_text() == "plate_wider-2"


def test_status_counts_every_state_and_lists_what_is_left(runs, checkout, task_root):
    manifest, rd = prepared_run(runs, checkout, task_root)
    manifest.entry("plate-1").state = "scored"
    manifest.entry("plate-2").state = "gated"
    assert runner.status(manifest) == {"prepared": 2, "gated": 1, "scored": 1}
    assert all(state in STATES for state in runner.status(manifest))


# -- adapters ---------------------------------------------------------------------------------------------

def test_the_claude_code_adapter_prompts():
    adapter = ADAPTERS["claude-code"]
    assert isinstance(adapter, ClaudeCodeAdapter) and adapter.name == "claude-code"
    assert adapter.session_prompt(Path("/x/brief.md"), "plate-1") == (
        "You are a practice agent in aicad's eval harness. Read /x/brief.md and follow it exactly: your session "
        "is plate-1. Return your report, in the brief's format, as your final message.")
    assert adapter.scorer_prompt(Path("/x/packet")) == (
        "You are a scorer in aicad's eval harness. Read /x/packet/prompt.md and follow it exactly. Return only "
        "the verdict JSON as your final message.")
    assert set(ADAPTERS) == {"claude-code"}
    assert Adapter is not None


# -- the command line -------------------------------------------------------------------------------------

@pytest.fixture
def sandbox(runs, task_root, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs)
    monkeypatch.setattr(tasks, "TASKS_DIR", task_root)
    return runs


def test_the_commands_end_to_end(sandbox, checkout, tmp_path, capsys):
    plan_args = ["plan", "--set", "held-out,modification", "--arm", "pilot", "--attempts", "1",
                 "--checkout", str(checkout), "--date", DATE]
    assert cli.main(plan_args) == 0
    assert "2026-10-03-pilot" in capsys.readouterr().out
    assert cli.main(plan_args) == 0  # a resume
    capsys.readouterr()

    assert cli.main(["prepare", "--run", "2026-10-03-pilot"]) == 0
    out = capsys.readouterr().out
    assert "== plate-1" in out and "== plate_wider-1" in out and "brief.md" in out

    assert cli.main(["status", "--run", "2026-10-03-pilot"]) == 0
    assert "prepared: 2" in capsys.readouterr().out

    report = tmp_path / "final-message.md"
    report.write_text("# Report\n")
    assert cli.main(["collect", "--run", "2026-10-03-pilot", "--session", "plate-1", "--report", str(report),
                     "--tokens", "100", "--tool-uses", "5", "--wall-ms", "60000"]) == 0
    capsys.readouterr()
    assert cli.main(["status", "--run", "2026-10-03-pilot"]) == 0
    out = capsys.readouterr().out
    assert "prepared: 1" in out and "ran: 1" in out and "plate_wider-1" in out
    assert (sandbox / "2026-10-03-pilot" / "sessions" / "plate-1" / "report.md").read_text() == "# Report\n"


def test_collect_failed_and_force_on_the_command_line(sandbox, checkout, tmp_path, capsys):
    assert cli.main(["plan", "--set", "held-out,modification", "--arm", "pilot", "--attempts", "1",
                     "--checkout", str(checkout), "--date", DATE]) == 0
    assert cli.main(["prepare", "--run", "2026-10-03-pilot"]) == 0
    capsys.readouterr()
    run = ["--run", "2026-10-03-pilot"]
    assert cli.main(["collect", *run, "--session", "plate-1", "--failed", "agent timed out"]) == 0  # no report needed
    assert "FAILED: agent timed out" in capsys.readouterr().out
    assert cli.main(["status", *run]) == 0
    out = capsys.readouterr().out
    assert "failed: 1" in out and "plate-1: agent timed out" in out
    assert "plate-1 (" not in out.split("failed sessions")[0]  # not "still to do"

    assert cli.main(["collect", *run, "--session", "plate_wider-1"]) == 1  # neither a report nor a failure
    assert "--report" in capsys.readouterr().err
    report = tmp_path / "r.md"
    report.write_text("# first\n")
    assert cli.main(["collect", *run, "--session", "plate_wider-1", "--report", str(report)]) == 1  # no usage
    assert "--tokens" in capsys.readouterr().err
    usage = ["--tokens", "1", "--tool-uses", "1", "--wall-ms", "1"]
    assert cli.main(["collect", *run, "--session", "plate_wider-1", "--report", str(report), *usage]) == 0
    report.write_text("# second\n")
    assert cli.main(["collect", *run, "--session", "plate_wider-1", "--report", str(report), *usage]) == 0
    assert "first collection stands" in capsys.readouterr().out.splitlines()[-1]
    assert cli.main(["collect", *run, "--session", "plate_wider-1", "--report", str(report), *usage, "--force"]) == 0
    sdir = sandbox / "2026-10-03-pilot" / "sessions" / "plate_wider-1"
    assert (sdir / "report.md").read_text() == "# second\n"


def test_a_harness_error_is_a_message_and_exit_one(sandbox, checkout, capsys):
    assert cli.main(["status", "--run", "no-such-run"]) == 1
    assert "no-such-run" in capsys.readouterr().err
    assert cli.main(["plan", "--set", "weekly", "--arm", "pilot", "--attempts", "1", "--checkout", str(checkout),
                     "--date", DATE]) == 1
    assert "weekly" in capsys.readouterr().err
    assert cli.main(["collect", "--run", "no-such-run", "--session", "x", "--report", "/no/such/file",
                     "--tokens", "1", "--tool-uses", "1", "--wall-ms", "1"]) == 1
    capsys.readouterr()


def test_python_dash_m_evals_is_the_entry_point():
    done = subprocess.run([sys.executable, "-m", "evals", "--help"], capture_output=True, text=True, cwd=REPO)
    assert done.returncode == 0
    for command in ("plan", "prepare", "collect", "gate", "status"):
        assert command in done.stdout


def test_the_handback_text_is_the_last_handback_message(tmp_path):
    from evals.adapters.claude_code import handback_text, main
    transcript = tmp_path / "agent.output"
    lines = [
        {"type": "user", "message": {"role": "user", "content": "go"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "working"},
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": "first, refused"}}]}},
        "not json",
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": "the resent verdict"}}]}},
    ]
    transcript.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines))
    assert handback_text(transcript) == "the resent verdict"
    out = tmp_path / "report.md"
    assert main([str(transcript), str(out)]) == 0
    assert out.read_text() == "the resent verdict"
    empty = tmp_path / "empty.output"
    empty.write_text(json.dumps({"type": "user", "message": {"content": "x"}}))
    with pytest.raises(ValueError):
        handback_text(empty)
    assert main([str(empty), str(out)]) == 1


def test_the_scorer_brief_asks_for_json_that_parses():
    text = (Path(__file__).parent.parent / "briefs" / "scorer.md").read_text(encoding="utf-8")
    assert "python3 -m json.tool" in text
