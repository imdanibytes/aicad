"""Check quality (1e spec §5; Decisions 9 and 38): `aicad test --strict` run by the harness with a strict-capable
checkout (`manifest.strict_aicad`), summed into `gates.json`'s `strict`; `gate --strict-aicad DIR` sets that
checkout and `gate --strict-only` fills `strict` alone for sessions already gated. The aicad command is the strict
arm's checkout (`STRICT_AICAD`); the project is written here (Task 9's plate: a good check, a constant one, one
with margin)."""
import json
from pathlib import Path

import pytest

from evals import __main__ as cli
from evals import gates, model, runner, tasks
from evals.aicad import Aicad, Completed
from evals.model import HarnessError, Manifest, session_dir

from .test_gates import collected_run

# `test --strict` left this checkout with Task 9's revert (it did not ship, evals/ADOPTION.md): the measure runs
# with the strict arm's checkout, as the runs' manifests do (`gate --strict-aicad`)
STRICT_CHECKOUT = model.REPO / ".worktrees" / "1e-arm-strict"
STRICT_AICAD = ["uv", "run", "--project", str(STRICT_CHECKOUT), "aicad"]


def strict_aicad() -> list[str]:
    if not (STRICT_CHECKOUT / "src" / "aicad" / "strict.py").is_file():
        pytest.skip(f"no strict-capable checkout at {STRICT_CHECKOUT} (git worktree add it at 5d29f89 or later)")
    return list(STRICT_AICAD)

PART = '''"""A plate with a good check, a constant one and one with margin."""
from aicad import Box, Length, Part, check, mm


class Plate(Part):
    width: Length = 40 * mm
    depth: Length = 30 * mm

    def build(self):
        self.base = Box(self.width, self.depth, 4 * mm)

    def checks(self):
        yield check("width is the user's 40mm", self.width == 40 * mm, measured=self.width, expected="40mm")
        yield check("width equals itself", self.width == self.width)
        yield check("depth under 100mm", self.depth < 100 * mm, measured=self.depth, expected="< 100mm")
'''


def plate_project(root: Path) -> Path:
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "pla"\n')
    (root / "parts" / "plate.py").write_text(PART)
    return root


def test_strict_measure_sums_the_checks_over_the_parts(tmp_path):
    project = plate_project(tmp_path / "project")
    assert gates.strict_measure(project, Aicad(strict_aicad())) == {
        "checks": 3, "tested": 3, "never_fail": 2, "rebuilds": 4}


def test_strict_measure_without_a_reply_counts_nothing_and_says_why(tmp_path):
    class Stub(Aicad):
        def run(self, args, *, timeout=1800):
            return Completed(124, "", "timed out after 5s")

    out = gates.strict_measure(tmp_path, Stub(["stub"]))
    assert (out["checks"], out["tested"], out["never_fail"], out["rebuilds"]) == (0, 0, 0, 0)
    assert "no JSON reply" in out["note"] and "exit 124" in out["note"]


def test_strict_measure_s_backstop_is_scaled_to_the_rebuilds_and_the_part_files(tmp_path):
    """Each rebuild is bounded by the CLI's `--timeout 600`, restarted per rebuild; the whole call's backstop is
    (the rebuild cap + 1) × 600s × the part files, so it never kills a large project's run the CLI would finish."""
    calls = []

    class Stub(Aicad):
        def run(self, args, *, timeout=1800):
            calls.append((args, timeout))
            return Completed(0, json.dumps({"schema": 1, "ok": True, "parts": [], "skipped": []}), "")

    project = tmp_path / "project"
    (project / "parts").mkdir(parents=True)
    for name in ("a.py", "b.py", "c.py", "__init__.py"):
        (project / "parts" / name).write_text("")
    gates.strict_measure(project, Stub(["stub"]))
    (args, timeout), = calls
    assert args == ["test", str(project), "--strict", "--strict-rebuilds", "24", "--json", "--timeout", "600"]
    assert timeout == (24 + 1) * 600 * 3 == 45000
    calls.clear()
    gates.strict_measure(tmp_path / "empty", Stub(["stub"]))  # no parts/: one file's worth, never zero
    assert calls[0][1] == 25 * 600


@pytest.fixture
def sandbox(runs, task_root, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs)
    monkeypatch.setattr(tasks, "TASKS_DIR", task_root)
    return runs


CANNED = {"gates": 1, "build": {"passed": True, "errors": 0, "deprecated": 0, "checks": 3, "failed_checks": 0,
                                "skills": []},
          "test": {"passed": True}, "export": {"passed": True, "files": []},
          "determinism": {"passed": True, "findings": 0}, "passed": True, "keeps": {}, "strict": None}


def gated_session(runs, checkout, task_root) -> tuple[Manifest, Path, Path]:
    """`plate_wider-1` gated (a canned `gates.json`), its project Task 9's plate."""
    manifest, rd = collected_run(runs, checkout, task_root)
    runner.collect(manifest, rd, "plate_wider-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    sdir = session_dir(rd, "plate_wider-1")
    plate_project(sdir / "project")
    (sdir / "gates.json").write_text(json.dumps(CANNED, indent=2) + "\n")
    manifest.entry("plate_wider-1").state = "gated"
    manifest.save(rd / "manifest.json")
    return manifest, rd, sdir


def test_gate_strict_only_fills_strict_and_leaves_the_rest(sandbox, checkout, task_root, capsys):
    manifest, rd, sdir = gated_session(sandbox, checkout, task_root)
    manifest.strict_aicad = strict_aicad()
    manifest.save(rd / "manifest.json")
    assert cli.main(["gate", "--run", manifest.run, "--strict-only"]) == 0
    out = capsys.readouterr().out
    assert "plate_wider-1" in out and "never fail" in out
    after = json.loads((sdir / "gates.json").read_text())
    assert after == {**CANNED, "strict": {"checks": 3, "tested": 3, "never_fail": 2, "rebuilds": 4}}
    on_disk = Manifest.load(rd / "manifest.json")
    assert on_disk.entry("plate_wider-1").state == "gated"  # nothing else moves
    assert on_disk.entry("plate-1").state == "prepared"  # not gated: not touched
    assert not (session_dir(rd, "plate-1") / "gates.json").exists()


def test_gate_strict_only_needs_a_strict_checkout(sandbox, checkout, task_root, capsys):
    manifest, rd, _ = gated_session(sandbox, checkout, task_root)
    assert cli.main(["gate", "--run", manifest.run, "--strict-only"]) == 1
    assert "--strict-aicad" in capsys.readouterr().err


def test_gate_strict_aicad_sets_the_manifest_s_command(sandbox, checkout, task_root, tmp_path, monkeypatch):
    manifest, rd = collected_run(sandbox, checkout, task_root)
    runner.collect(manifest, rd, "plate_wider-1", report="r", tokens=1, tool_uses=1, wall_ms=1)
    strict = tmp_path / "strict-checkout"
    strict.mkdir()
    seen = []

    def gate_session(m, run, entry, **kwargs):
        seen.append(m.strict_aicad)
        (session_dir(run, entry.id) / "gates.json").write_text(json.dumps(CANNED))
        return CANNED

    monkeypatch.setattr(gates, "gate_session", gate_session)
    assert cli.main(["gate", "--run", manifest.run, "--strict-aicad", str(strict)]) == 0
    command = ["uv", "run", "--project", str(strict.resolve()), "aicad"]
    assert Manifest.load(rd / "manifest.json").strict_aicad == command
    assert seen == [command]  # the ran session was gated with it


def test_gate_session_fills_strict_when_the_manifest_has_a_strict_checkout(sandbox, checkout, task_root,
                                                                           monkeypatch):
    manifest, rd = collected_run(sandbox, checkout, task_root)
    monkeypatch.setattr(gates, "gate_project", lambda *a, **k: json.loads(json.dumps(CANNED)))
    monkeypatch.setattr(gates, "measure_keeps", lambda *a, **k: {})
    calls = []
    monkeypatch.setattr(gates, "strict_measure", lambda project, aicad: calls.append((project, aicad.command))
                        or {"checks": 1, "tested": 1, "never_fail": 0, "rebuilds": 2})
    entry = manifest.entry("plate_wider-1")
    assert gates.gate_session(manifest, rd, entry, task_root=task_root)["strict"] is None
    assert calls == []
    manifest.strict_aicad = ["strict-aicad"]
    result = gates.gate_session(manifest, rd, entry, task_root=task_root)
    assert result["strict"] == {"checks": 1, "tested": 1, "never_fail": 0, "rebuilds": 2}
    assert calls == [(session_dir(rd, "plate_wider-1") / "project", ["strict-aicad"])]


def test_strict_only_refuses_a_session_not_yet_gated(sandbox, checkout, task_root):
    manifest, rd, _ = gated_session(sandbox, checkout, task_root)
    manifest.strict_aicad = ["strict-aicad"]  # refused before any call
    with pytest.raises(HarnessError, match="prepared"):
        gates.run_strict(manifest, rd, session="plate-1")


def test_gate_strict_aicad_keeps_a_collect_made_after_it_loaded_the_manifest(sandbox, checkout, task_root,
                                                                              tmp_path, monkeypatch):
    """`gate --strict-aicad` stores the command by reloading the manifest under the lock, as every other write
    does, so a `collect` saved between its load and its save is not reverted."""
    manifest, rd = collected_run(sandbox, checkout, task_root)
    strict = tmp_path / "strict-checkout"
    strict.mkdir()
    real_load = cli._load

    def load_then_collect_elsewhere(run):
        held = real_load(run)
        other = Manifest.load(rd / "manifest.json")  # a `collect` in another process, meanwhile
        runner.collect(other, rd, "plate-1", failed="crashed")
        return held

    monkeypatch.setattr(cli, "_load", load_then_collect_elsewhere)
    monkeypatch.setattr(gates, "gate_session", lambda *a, **k: pytest.fail("nothing is ran, so nothing is gated"))
    cli.main(["gate", "--run", manifest.run, "--strict-aicad", str(strict)])
    disk = Manifest.load(rd / "manifest.json")
    assert disk.strict_aicad == ["uv", "run", "--project", str(strict.resolve()), "aicad"]
    assert (disk.entry("plate-1").state, disk.entry("plate-1").failure) == ("failed", "crashed")


def test_save_fields_sets_run_fields_and_keeps_the_sessions_on_disk(sandbox, checkout, task_root):
    manifest, rd = collected_run(sandbox, checkout, task_root)
    path = rd / "manifest.json"
    held = Manifest.load(path)
    runner.collect(Manifest.load(path), rd, "plate-1", failed="crashed")
    held.save_fields(path, strict_aicad=["strict-aicad"])
    disk = Manifest.load(path)
    assert disk.strict_aicad == ["strict-aicad"] and disk.entry("plate-1").state == "failed"
    assert held.strict_aicad == ["strict-aicad"] and held.entry("plate-1").state == "failed"  # brought up to date
    with pytest.raises(HarnessError, match="sessions"):
        held.save_fields(path, sessions=[])
