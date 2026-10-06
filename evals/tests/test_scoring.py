"""Blind packets, the second-scorer sample, collecting verdicts, rechecks and rulings, final items, agreement,
and the three scoring commands. Runs are canned: sessions in state `gated`, with a project, a report and a
`gates.json` written as fixtures. The aicad command is the test's own interpreter; no agent is ever started."""
import copy
import hashlib
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from evals import __main__ as cli
from evals import gates, model, runner, scoring, tasks
from evals.model import FAILED, HarnessError, Manifest, blind_root, run_dir, session_dir
from evals.scoring import (MIN_PAIRS, MIN_RATE, SCORERS, Agreement, agreement, awaiting_rulings, blind_id,
                           double_scored, final_items, make_packet, pending_rechecks, rule, score_collect,
                           score_prep, second_sample, unresolved)
from evals.verdicts import VerdictError, expected_items

from .conftest import AICAD_COMMAND, TASK_ROOT, copy_project
from .test_verdicts import SKILLS, VERDICTS_DIR

DATE = "2026-10-03"
ARM = "baseline"
SESSION = "plate-1"
CHECK_IDS = ["check/designing-an-object/intake", "check/designing-an-object/loads", "check/designing-for-fdm/walls"]
GOOD_MEASURE = {"args": ["measure", "parts/plate.py", "bbox(plate)"], "saw": "size (60mm, 40mm, 4mm)"}
WRONG_MEASURE = {"args": ["measure", "parts/plate.py", "bbox(plate)"], "saw": "size (60mm, 40mm, 5mm)"}


# -- a canned run -------------------------------------------------------------------------------------------

def canned_run(runs, checkout, task_root, *, set_="held-out", task="plate", attempts=2, skills=SKILLS,
               keeps=None, states=None) -> tuple[Manifest, Path]:
    """A planned run whose sessions are all `gated`: a copy of the fixture project, a report that names the
    session's own paths, and a `gates.json` (with `skills`, and `keeps` when given)."""
    manifest = runner.plan(sets=[set_], arm=ARM, attempts=attempts, tasks=[task], checkout=checkout, date=DATE,
                           runs=runs, task_root=task_root)
    manifest.scoring_aicad = list(AICAD_COMMAND)
    rd = run_dir(manifest.run, runs)
    manifest.save(rd / "manifest.json")
    for entry in manifest.sessions:
        sdir = session_dir(rd, entry.id)
        copy_project(sdir / "project")
        (sdir / "project" / "out").mkdir()
        (sdir / "project" / "out" / "iso.png").write_bytes(b"\x89PNG not really")
        (sdir / "project" / ".aicad").mkdir()
        (sdir / "project" / ".aicad" / "cache").write_text("a cache")
        (sdir / "bin").mkdir()
        (sdir / "trace.jsonl").write_text("{}\n")
        (sdir / "usage.json").write_text('{"tokens": 1}\n')
        (sdir / "report.md").write_text(
            f"# Plate (session {entry.id}): fdm, pla\n\nRenders: {sdir}/project/out/iso.png\n"
            f"I ran {sdir}/bin/aicad build parts/plate.py --root {sdir}/project from {checkout}.\n"
            f"The run was {manifest.run}.\n")
        (sdir / "gates.json").write_text(json.dumps({
            "gates": 1, "passed": True, "keeps": keeps or {}, "strict": None,
            "build": {"passed": True, "errors": 0, "deprecated": 0, "checks": 1, "failed_checks": 0,
                      "skills": skills, "follows": [{"card": "vesa", "spec": "vesa MIS-D 100"}],
                      "follows_checks": {"passed": ["plate: vesa MIS-D 100: holes"], "failed": []}},
            "export": {"passed": True, "files": [str(sdir / "gates" / "export" / "plate.step")]},
            "test": {"passed": True}, "determinism": {"passed": True, "findings": 0}}, indent=2))
        entry.state = (states or {}).get(entry.id, "gated")
        manifest.save_session(rd / "manifest.json", entry)
    return manifest, rd


@pytest.fixture
def canned(runs, checkout, task_root):
    return canned_run(runs, checkout, task_root)


def verdict_for(packet: str, scorer: str, items: list[str], *, override=None) -> dict:
    """A verdict that says yes (a file quote the fixture project holds) to every must/keep and n/a to every
    check; `override` maps an id to a dict of changes."""
    out = []
    for ident in items:
        if ident.startswith("check/"):
            item = {"id": ident, "verdict": "n/a", "class": None, "reason": "no", "gap": None, "evidence": []}
        else:
            item = {"id": ident, "verdict": "yes", "class": None, "reason": "it is", "gap": None,
                    "evidence": [{"file": "project.toml", "saw": "process = \"fdm\""}]}
        item.update((override or {}).get(ident, {}))
        out.append(item)
    return {"verdict": 1, "packet": packet, "scorer": scorer, "items": out}


def save(tmp_path, name, data) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def items_of(rd, packet) -> list[str]:
    return list(json.loads((blind_root(rd) / packet / "items.json").read_text())["items"])


def bid(manifest, session, scorer) -> str:
    return manifest.entry(session).blind[scorer]


def collect_verdict(manifest, rd, tmp_path, session, scorer, *, override=None, items=None, name=None):
    packet = bid(manifest, session, scorer)
    data = verdict_for(packet, scorer, items or items_of(rd, packet), override=override)
    return score_collect(manifest, rd, packet, save(tmp_path, name or f"{session}-{scorer}.json", data))


def other(manifest, session) -> str:
    return next(e.id for e in manifest.sessions if e.id != session)


# -- blind ids and the sample -------------------------------------------------------------------------------

def test_the_constants():
    assert SCORERS == ("primary", "second", "recheck")
    assert MIN_RATE == 0.8 and MIN_PAIRS == 3


def test_blind_id_is_stable_and_differs_per_scorer_and_session():
    one = blind_id("2026-10-03-baseline", "plate-1", "primary")
    assert one == blind_id("2026-10-03-baseline", "plate-1", "primary")
    assert one == "b" + hashlib.sha256(b"2026-10-03-baseline:plate-1:primary").hexdigest()[:8]
    assert len({one, blind_id("2026-10-03-baseline", "plate-1", "second"),
                blind_id("2026-10-03-baseline", "plate-1", "recheck"),
                blind_id("2026-10-03-baseline", "plate-2", "primary"),
                blind_id("2026-10-04-baseline", "plate-1", "primary")}) == 5
    assert len(one) == 9 and one[0] == "b"


def test_a_blind_id_is_versioned_by_the_gating():
    first = blind_id("2026-10-03-baseline", "plate-1", "primary")
    assert blind_id("2026-10-03-baseline", "plate-1", "primary", 0) == first  # no gating: the plain hash
    again = [blind_id("2026-10-03-baseline", "plate-1", "primary", n) for n in (1, 2)]
    assert len({first, *again}) == 3 and again[0] == blind_id("2026-10-03-baseline", "plate-1", "primary", 1)


@pytest.mark.parametrize("n, k", [(0, 0), (1, 1), (2, 1), (4, 1), (5, 2), (12, 3), (24, 6)])
def test_the_second_sample_is_a_quarter_rounded_up(n, k):
    ids = [f"task{i // 2}-{i % 2 + 1}" for i in range(n)]
    sample = second_sample(ids, "2026-10-03-baseline")
    assert len(sample) == k and sample <= set(ids)


def test_the_second_sample_is_stable_for_a_run_name_and_ignores_the_order():
    ids = [f"t{i}-1" for i in range(24)]
    first = second_sample(ids, "2026-10-03-baseline")
    assert first == second_sample(list(reversed(ids)), "2026-10-03-baseline")
    assert first == second_sample(ids, "2026-10-03-baseline")
    assert any(second_sample(ids, f"run-{n}") != first for n in range(5))  # it depends on the run's name


# -- make_packet --------------------------------------------------------------------------------------------

def make_one(manifest, rd, session=SESSION, scorer="primary", items=None):
    task = tasks.find_task(manifest.entry(session).task, TASK_ROOT)
    items = items or expected_items(task, SKILLS)
    return make_packet(manifest, rd, manifest.entry(session), task, scorer, items)


def test_a_packet_holds_the_documented_files(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd)
    bid_ = blind_id(manifest.run, SESSION, "primary")
    assert packet == blind_root(rd) / bid_
    assert sorted(p.name for p in packet.iterdir()) == sorted(
        ["project", "report.md", "reference.md", "task.md", "gates.json", "items.json", "bin", "prompt.md"])
    assert (packet / "reference.md").read_text() == (TASK_ROOT / "held-out/plate/reference.md").read_text()
    assert (packet / "task.md").read_text() == (TASK_ROOT / "held-out/plate/task.md").read_text()
    items = json.loads((packet / "items.json").read_text())
    assert items["packet"] == bid_ and items["scorer"] == "primary"
    assert list(items["items"]) == ["must/four-holes", "must/edge-distance", "must/size", *CHECK_IDS]
    assert "Four screw holes" in items["items"]["must/four-holes"]
    assert (packet / "project" / "parts" / "plate.py").is_file() and (packet / "project" / "project.toml").is_file()
    gates_json = json.loads((packet / "gates.json").read_text())
    assert gates_json["build"]["skills"] == SKILLS and gates_json["passed"] is True
    # the card measures' keys are the harness's, not the scorer's (M2e Task 12)
    assert "follows" not in gates_json["build"] and "follows_checks" not in gates_json["build"]
    assert manifest.entry(SESSION).blind == {"primary": bid_}
    assert Manifest.load(rd / "manifest.json").entry(SESSION).blind == {"primary": bid_}  # the manifest keeps the map


def test_the_packet_project_has_no_out_or_aicad_cache(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd)
    assert not (packet / "project" / "out").exists() and not (packet / "project" / ".aicad").exists()
    assert (session_dir(rd, SESSION) / "project" / "out" / "iso.png").is_file()  # the session's own is untouched


def test_nothing_in_a_packet_names_the_run_the_arm_or_the_session(canned):
    manifest, rd = canned
    for session in ("plate-1", "plate-2"):
        for scorer in ("primary", "second"):
            make_one(manifest, rd, session, scorer)
    secrets = [manifest.run, ARM, "plate-1", "plate-2", str(rd), str(session_dir(rd, "plate-1")),
               manifest.checkout]
    for packet in blind_root(rd).iterdir():
        assert not any(secret in str(packet.resolve()) for secret in (manifest.run, ARM, "plate-1", "plate-2")), packet
        for path in [packet, *packet.rglob("*")]:
            relative = str(path.relative_to(packet))
            assert not any(s in relative for s in secrets if s != manifest.checkout), relative
            if path.is_file() and not path.is_symlink():
                text = path.read_text(errors="replace")
                for secret in secrets:
                    assert secret not in text, f"{secret!r} in {path.relative_to(rd)}"


def test_the_report_and_the_gates_keep_their_meaning_with_paths_made_relative(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd)
    report = (packet / "report.md").read_text()
    assert "# Plate (session <session>): fdm, pla" in report
    assert "Renders: project/out/iso.png" in report
    assert "I ran bin/aicad build parts/plate.py --root project from <checkout>." in report
    assert "The run was <run>." in report
    export = json.loads((packet / "gates.json").read_text())["export"]["files"]
    assert export == ["<session>/gates/export/plate.step"]


def test_a_session_with_no_report_gets_a_note_not_a_crash(canned):
    manifest, rd = canned
    (session_dir(rd, SESSION) / "report.md").unlink()
    assert "no report" in (make_one(manifest, rd) / "report.md").read_text()


def test_the_wrapper_runs_the_scoring_aicad_and_is_not_traced(canned, tmp_path):
    manifest, rd = canned
    stub = tmp_path / "stub"
    stub.write_text("#!/bin/sh\necho \"trace=[$AICAD_TRACE] $@\"\n")
    stub.chmod(0o755)
    manifest.scoring_aicad = [str(stub), "x"]
    packet = make_one(manifest, rd)
    wrapper = packet / "bin" / "aicad"
    assert wrapper.stat().st_mode & stat.S_IXUSR
    done = subprocess.run([str(wrapper), "measure", "a"], capture_output=True, text=True,
                          env={**os.environ, "AICAD_TRACE": "/tmp/should-not-be-used"})
    assert done.stdout.strip() == "trace=[] x measure a"
    assert manifest.checkout not in wrapper.read_text()


def test_the_prompt_is_the_scorer_brief_with_its_packet_and_scorer_filled(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd, scorer="second")
    prompt = (packet / "prompt.md").read_text()
    assert "{{" not in prompt
    assert blind_id(manifest.run, SESSION, "second") in prompt
    assert '"scorer": "second"' in prompt or "second" in prompt
    assert "items.json" in prompt and "bin/aicad" in prompt


def test_a_recheck_packet_lists_only_the_items_it_is_given_and_adds_the_recheck_text(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd, scorer="recheck", items={"must/size": "Size"})
    assert list(json.loads((packet / "items.json").read_text())["items"]) == ["must/size"]
    prompt = (packet / "prompt.md").read_text()
    assert "Your evidence will be re-run; quote exactly what the command prints." in prompt
    assert "You are the third scorer" in prompt


def test_make_packet_refuses_an_unknown_scorer(canned):
    manifest, rd = canned
    with pytest.raises(HarnessError, match="unknown scorer"):
        make_one(manifest, rd, scorer="third")


# -- score_prep ---------------------------------------------------------------------------------------------

def test_score_prep_makes_primary_packets_and_second_ones_for_the_sample(canned):
    manifest, rd = canned
    prepped = score_prep(manifest, rd, task_root=TASK_ROOT)
    sampled = [e for e in manifest.sessions if e.second]
    assert len(sampled) == 1  # ceil(2 / 4)
    assert sampled[0].id in second_sample(["plate-1", "plate-2"], manifest.run)
    headings = [h for h, _ in prepped]
    assert len(headings) == 3
    assert sorted(h.split()[1] for h in headings) == ["(primary)", "(primary)", "(second)"]
    for heading, prompt in prepped:
        packet = heading.split()[0]
        assert (blind_root(rd) / packet / "prompt.md").is_file()
        assert str(blind_root(rd) / packet) in prompt and "prompt.md" in prompt
    reloaded = Manifest.load(rd / "manifest.json")
    assert [e.second for e in reloaded.sessions] == [e.second for e in manifest.sessions]
    assert all("primary" in e.blind for e in reloaded.sessions)


def test_the_sample_is_drawn_once_and_kept(canned):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    drawn = [e.second for e in manifest.sessions]
    fresh = Manifest.load(rd / "manifest.json")
    score_prep(fresh, rd, task_root=TASK_ROOT)
    assert [e.second for e in fresh.sessions] == drawn


def test_score_prep_again_returns_the_packets_not_yet_collected_without_rebuilding_them(canned):
    manifest, rd = canned
    first = score_prep(manifest, rd, task_root=TASK_ROOT)
    packet = blind_root(rd) / first[0][0].split()[0]
    (packet / "project" / "out").mkdir(exist_ok=True)
    (packet / "project" / "out" / "mine.png").write_text("a scorer's render")
    again = score_prep(manifest, rd, task_root=TASK_ROOT)
    assert [h for h, _ in again] == [h for h, _ in first]
    assert (packet / "project" / "out" / "mine.png").exists()  # an agent may be working in it


def test_score_prep_makes_a_packet_again_when_its_directory_is_gone(canned):
    manifest, rd = canned
    first = score_prep(manifest, rd, task_root=TASK_ROOT)
    packet = blind_root(rd) / first[0][0].split()[0]
    shutil.rmtree(packet)
    again = score_prep(manifest, rd, task_root=TASK_ROOT)
    assert [h for h, _ in again] == [h for h, _ in first] and (packet / "prompt.md").is_file()


def test_packets_live_outside_the_run(canned):
    manifest, rd = canned
    packet = make_one(manifest, rd)
    assert packet.parent == blind_root(rd) == rd.parent.parent / "blind"
    assert not (rd / "blind").exists()  # nothing of a packet is inside the run
    assert manifest.run not in str(packet) and ARM not in str(packet)


def test_score_prep_waits_until_no_session_is_before_gated_so_the_sample_is_the_whole_run(runs, checkout, task_root):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=4,
                              states={"plate-1": "planned", "plate-2": "ran", "plate-3": FAILED, "plate-4": "prepared"})
    manifest.entry("plate-3").failure = "it timed out"
    with pytest.raises(HarnessError, match="until every session is gated, scored or failed.*plate-1, plate-2, plate-4"):
        score_prep(manifest, rd, task_root=TASK_ROOT)
    assert not any(e.second for e in manifest.sessions) and not blind_root(rd).exists()
    for sid in ("plate-1", "plate-2", "plate-4"):  # gate the rest: the sample is drawn over all four sessions
        manifest.entry(sid).state = "gated"
    score_prep(manifest, rd, task_root=TASK_ROOT)
    assert sum(e.second for e in manifest.sessions) == 1  # ceil(3 non-failed / 4)
    assert not manifest.entry("plate-3").blind


def test_score_prep_skips_sessions_by_manifest_state(runs, checkout, task_root):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=4,
                              states={"plate-3": FAILED, "plate-4": "scored", "plate-2": "ran"})
    manifest.entry("plate-3").failure = "it timed out"
    manifest.entry("plate-1").second = True  # the sample has been drawn: later sessions are skipped, not refused
    manifest.save_session(rd / "manifest.json", manifest.entry("plate-1"))
    prepped = score_prep(manifest, rd, task_root=TASK_ROOT)
    assert sorted(h.split()[1] for h, _ in prepped) == ["(primary)", "(second)"]  # plate-1 alone is `gated`
    assert [e.id for e in manifest.sessions if e.blind] == ["plate-1"]


def test_the_sample_does_not_count_failed_sessions(runs, checkout, task_root):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=5, states={"plate-5": FAILED})
    score_prep(manifest, rd, task_root=TASK_ROOT)
    assert manifest.entry("plate-5").second is False
    assert sum(e.second for e in manifest.sessions) == 1  # ceil(4 / 4)
    assert not manifest.entry("plate-5").blind


def test_score_prep_keys_on_the_manifest_not_on_stale_files(runs, checkout, task_root):
    """After `collect --force` a session's old verdicts stay on disk; it is `ran` until gated again."""
    manifest, rd = canned_run(runs, checkout, task_root, states={"plate-1": "ran"})
    manifest.entry("plate-2").second = True  # the sample has been drawn
    manifest.save_session(rd / "manifest.json", manifest.entry("plate-2"))
    sdir = session_dir(rd, "plate-1")
    (sdir / "verdicts").mkdir()
    (sdir / "verdicts" / "primary.json").write_text("not even json")
    prepped = score_prep(manifest, rd, task_root=TASK_ROOT)
    assert all(not h.startswith(blind_id(manifest.run, "plate-1", "primary")) for h, _ in prepped)
    assert len(prepped) == 2 and manifest.entry("plate-1").blind == {}


def test_score_collect_refuses_a_session_that_is_not_gated(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    packet = bid(manifest, SESSION, "primary")
    data = verdict_for(packet, "primary", items_of(rd, packet))
    manifest.entry(SESSION).state = "ran"
    with pytest.raises(HarnessError, match="plate-1 is ran: only a gated session"):
        score_collect(manifest, rd, packet, save(tmp_path, "v.json", data))
    manifest.entry(SESSION).state = FAILED
    manifest.entry(SESSION).failure = "it crashed"
    with pytest.raises(HarnessError, match="never scored"):
        score_collect(manifest, rd, packet, save(tmp_path, "v.json", data))
    assert not (session_dir(rd, SESSION) / "verdicts").exists()


def test_regating_a_session_clears_its_stale_scoring(runs, checkout, task_root, tmp_path, monkeypatch):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=1)
    score_prep(manifest, rd, task_root=TASK_ROOT)
    collect_verdict(manifest, rd, tmp_path, SESSION, "primary")
    collect_verdict(manifest, rd, tmp_path, SESSION, "second")  # one session: the sample is that session
    packet = blind_root(rd) / bid(manifest, SESSION, "primary")
    assert manifest.entry(SESSION).state == "scored" and packet.is_dir()
    monkeypatch.setattr(gates, "gate_session", lambda *a, **k: {})
    assert gates.run_gates(manifest, rd, task_root=TASK_ROOT, session=SESSION, force=True) == [SESSION]
    sdir = session_dir(rd, SESSION)
    assert manifest.entry(SESSION).state == "gated" and manifest.entry(SESSION).blind == {}
    assert manifest.entry(SESSION).gating == 1 and Manifest.load(rd / "manifest.json").entry(SESSION).gating == 1
    assert not (sdir / "verdicts").exists() and not (sdir / "rulings.json").exists() and not packet.exists()
    assert Manifest.load(rd / "manifest.json").entry(SESSION).blind == {}
    again = score_prep(manifest, rd, task_root=TASK_ROOT)  # it is scored from scratch
    assert sorted(h.split()[1] for h, _ in again) == ["(primary)", "(second)"]


# -- the flow: collect, recheck, ruling ---------------------------------------------------------------------

def test_a_collected_verdict_is_saved_processed_and_its_unreproduced_items_reported(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    session = next(e.id for e in manifest.sessions if not e.second)
    packet = bid(manifest, session, "primary")
    wrong = verdict_for(packet, "primary", items_of(rd, packet), override={
        "must/size": {"evidence": [WRONG_MEASURE]}})
    assert score_collect(manifest, rd, packet, save(tmp_path, "v.json", wrong)) == ["must/size"]
    saved = json.loads((session_dir(rd, session) / "verdicts" / "primary.json").read_text())
    assert [i["reproduced"] for i in saved["items"]] == [True, True, False, True, True, True]
    assert saved["items"][2]["evidence"][0]["reran"] == {"exit": 0, "matched": False}
    assert manifest.entry(session).state == "gated"  # an item is unreproduced: not scored yet
    assert pending_rechecks(rd, manifest.entry(session)) == ["must/size"]


def test_a_refused_verdict_leaves_nothing_saved(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    packet = bid(manifest, SESSION, "primary")
    bad = verdict_for(packet, "primary", items_of(rd, packet)[:-1])  # an item missing
    with pytest.raises(VerdictError, match="check/designing-for-fdm/walls: not judged"):
        score_collect(manifest, rd, packet, save(tmp_path, "v.json", bad))
    (tmp_path / "w.json").write_text("{")
    with pytest.raises(VerdictError, match="not JSON"):
        score_collect(manifest, rd, packet, tmp_path / "w.json")
    assert not (session_dir(rd, SESSION) / "verdicts").exists()
    assert manifest.entry(SESSION).state == "gated"


def test_collecting_needs_a_known_packet_a_readable_file_and_happens_once(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    packet = bid(manifest, SESSION, "primary")
    with pytest.raises(HarnessError, match="no packet 'bdeadbeef'"):
        score_collect(manifest, rd, "bdeadbeef", tmp_path / "x.json")
    with pytest.raises(HarnessError, match="cannot read the verdict"):
        score_collect(manifest, rd, packet, tmp_path / "missing.json")
    collect_verdict(manifest, rd, tmp_path, SESSION, "primary")
    with pytest.raises(HarnessError, match="already collected"):
        collect_verdict(manifest, rd, tmp_path, SESSION, "primary", name="again.json")


def test_a_verdict_for_another_packet_is_refused(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    here, there = bid(manifest, "plate-1", "primary"), bid(manifest, "plate-2", "primary")
    data = verdict_for(there, "primary", items_of(rd, here))
    with pytest.raises(VerdictError, match=f"packet is '{there}', expected '{here}'"):
        score_collect(manifest, rd, here, save(tmp_path, "v.json", data))


def test_a_session_is_scored_when_primary_and_second_are_in_and_nothing_is_unresolved(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    sampled = next(e.id for e in manifest.sessions if e.second)
    plain = other(manifest, sampled)
    assert collect_verdict(manifest, rd, tmp_path, plain, "primary") == []
    assert manifest.entry(plain).state == "scored"
    assert Manifest.load(rd / "manifest.json").entry(plain).state == "scored"
    collect_verdict(manifest, rd, tmp_path, sampled, "primary")
    assert manifest.entry(sampled).state == "gated"  # its second scorer is still out
    assert scoring.waiting(rd, manifest.entry(sampled)) == ["a second scorer"]
    collect_verdict(manifest, rd, tmp_path, sampled, "second")
    assert manifest.entry(sampled).state == "scored"
    assert score_prep(manifest, rd, task_root=TASK_ROOT) == []  # nothing left to prepare


def test_the_recheck_flow_resolves_by_reproducing(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    plain = other(manifest, next(e.id for e in manifest.sessions if e.second))
    entry = manifest.entry(plain)
    bad = {"must/size": {"evidence": [WRONG_MEASURE]}}
    assert collect_verdict(manifest, rd, tmp_path, plain, "primary", override=bad) == ["must/size"]
    rechecks = score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    assert [h.split()[1] for h, _ in rechecks] == ["(recheck)"]  # one packet, for the one session that needs it
    packet = rechecks[0][0].split()[0]
    assert items_of(rd, packet) == ["must/size"]  # listing only the unreproduced item
    assert unresolved(rd, entry) == ["must/size"]
    good = {"must/size": {"evidence": [GOOD_MEASURE]}}
    assert collect_verdict(manifest, rd, tmp_path, plain, "recheck", override=good) == []
    assert entry.state == "scored" and unresolved(rd, entry) == []
    items = final_items(rd, entry)
    assert items["must/size"]["source"] == "recheck" and items["must/size"]["reproduced"] is True
    assert items["must/four-holes"]["source"] == "primary"
    assert score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT) == []


def test_a_recheck_that_does_not_reproduce_leaves_the_session_unscored_until_a_ruling(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    plain = other(manifest, next(e.id for e in manifest.sessions if e.second))
    entry = manifest.entry(plain)
    bad = {"must/size": {"evidence": [WRONG_MEASURE]}}
    collect_verdict(manifest, rd, tmp_path, plain, "primary", override=bad)
    score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    assert collect_verdict(manifest, rd, tmp_path, plain, "recheck", override=bad) == ["must/size"]
    assert entry.state == "gated" and awaiting_rulings(rd, entry) == ["must/size"]
    assert pending_rechecks(rd, entry) == []
    assert score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT) == []  # a second recheck is not offered
    assert scoring.waiting(rd, entry) == ["the controller's ruling on must/size"]

    assert rule(manifest, rd, plain, "must/size", "no", "the plate is 5mm thick, by hand", cls="author") is True
    assert entry.state == "scored"
    assert json.loads((session_dir(rd, plain) / "rulings.json").read_text()) == [
        {"item": "must/size", "verdict": "no", "class": "author", "reason": "the plate is 5mm thick, by hand"}]
    ruled = final_items(rd, entry)["must/size"]
    assert (ruled["verdict"], ruled["class"], ruled["source"], ruled["reproduced"]) == ("no", "author", "ruling", True)


def test_a_ruling_is_refused_unless_an_item_awaits_it(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    plain = other(manifest, next(e.id for e in manifest.sessions if e.second))
    collect_verdict(manifest, rd, tmp_path, plain, "primary", override={"must/size": {"evidence": [WRONG_MEASURE]}})
    with pytest.raises(HarnessError, match="no recheck has been collected"):
        rule(manifest, rd, plain, "must/size", "yes", "x")
    score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    collect_verdict(manifest, rd, tmp_path, plain, "recheck", override={"must/size": {"evidence": [WRONG_MEASURE]}})
    for args, fragment in ((("must/four-holes", "yes", "x"), "not awaiting a ruling"),
                           (("must/size", "partially", "x"), "yes or no"),
                           (("must/size", "no", "x"), "needs --class")):
        with pytest.raises(HarnessError, match=fragment):
            rule(manifest, rd, plain, *args)
    with pytest.raises(HarnessError, match="takes no --class"):
        rule(manifest, rd, plain, "must/size", "yes", "x", cls="author")
    with pytest.raises(HarnessError, match="needs its --reason"):
        rule(manifest, rd, plain, "must/size", "yes", "  ")
    assert not (session_dir(rd, plain) / "rulings.json").exists()
    rule(manifest, rd, plain, "must/size", "yes", "the plate is 4mm thick, by hand")
    assert manifest.entry(plain).state == "scored"
    with pytest.raises(HarnessError, match="plate-.* is scored: only a gated session"):
        rule(manifest, rd, plain, "must/size", "no", "again", cls="author")  # a scored session is done


def test_a_failed_session_cannot_be_ruled_on(canned):
    manifest, rd = canned
    manifest.entry(SESSION).state = FAILED
    manifest.entry(SESSION).failure = "timed out"
    with pytest.raises(HarnessError, match="never scored"):
        rule(manifest, rd, SESSION, "must/size", "yes", "x")


def test_a_sampled_sessions_second_verdict_is_not_rechecked(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    sampled = next(e.id for e in manifest.sessions if e.second)
    collect_verdict(manifest, rd, tmp_path, sampled, "primary")
    collect_verdict(manifest, rd, tmp_path, sampled, "second", override={"must/size": {"evidence": [WRONG_MEASURE]}})
    assert pending_rechecks(rd, manifest.entry(sampled)) == []  # only the primary's items are rechecked
    assert manifest.entry(sampled).state == "scored"
    assert score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT) == []


# -- final items, with keeps --------------------------------------------------------------------------------

KEEP_IDS = ["must/wider", "must/holes-stay-put", "keep/holes-fixed", "keep/corner-hole-fixed"]


def keep_run(runs, checkout, task_root, keeps):
    return canned_run(runs, checkout, task_root, set_="modification", task="plate_wider", attempts=1,
                      skills=[], keeps=keeps)


def test_final_items_apply_recheck_then_ruling_then_the_harness_measurement(runs, checkout, task_root, tmp_path):
    keeps = {"holes-fixed": {"before": {"x": 1}, "after": {"x": 1}, "equal": True},
             "corner-hole-fixed": {"before": {"x": 1}, "after": {"error": {"code": "no-reply"}}, "equal": None}}
    manifest, rd = keep_run(runs, checkout, task_root, keeps)
    entry = manifest.entry("plate_wider-1")
    score_prep(manifest, rd, task_root=TASK_ROOT)
    assert items_of(rd, bid(manifest, entry.id, "primary")) == KEEP_IDS
    override = {"must/wider": {"evidence": [WRONG_MEASURE]},           # unreproduced: rechecked, then ruled
                "keep/holes-fixed": {"verdict": "no", "class": "author", "evidence": [WRONG_MEASURE]},  # decided
                "keep/corner-hole-fixed": {"verdict": "no", "class": "guidance"}}  # the scorer's, kept
    collect_verdict(manifest, rd, tmp_path, entry.id, "primary", override=override)
    collect_verdict(manifest, rd, tmp_path, entry.id, "second")  # one session: it is the sample
    assert pending_rechecks(rd, entry) == ["must/wider"]  # the unreproduced keep is decided by measurement
    score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    assert items_of(rd, bid(manifest, entry.id, "recheck")) == ["must/wider"]
    collect_verdict(manifest, rd, tmp_path, entry.id, "recheck", override={"must/wider": {
        "verdict": "no", "class": "language", "evidence": [WRONG_MEASURE]}})
    assert entry.state == "gated" and awaiting_rulings(rd, entry) == ["must/wider"]
    assert final_items(rd, entry)["must/wider"]["source"] == "recheck"  # before the ruling
    rule(manifest, rd, entry.id, "must/wider", "yes", "80mm wide, measured by hand")
    assert entry.state == "scored"
    final = final_items(rd, entry)
    assert list(final) == KEEP_IDS
    assert (final["must/wider"]["verdict"], final["must/wider"]["source"]) == ("yes", "ruling")
    assert (final["must/holes-stay-put"]["verdict"], final["must/holes-stay-put"]["source"]) == ("yes", "primary")
    held = final["keep/holes-fixed"]
    assert (held["verdict"], held["class"], held["source"]) == ("yes", None, "harness")
    assert held["evidence"] == [{"before": {"x": 1}, "after": {"x": 1}}]
    kept = final["keep/corner-hole-fixed"]  # equal is null: the scorer's verdict stands
    assert (kept["verdict"], kept["class"], kept["source"]) == ("no", "guidance", "primary")


def test_a_keep_measured_unequal_is_a_no_of_class_author(runs, checkout, task_root, tmp_path):
    keeps = {"holes-fixed": {"before": 1, "after": 2, "equal": False},
             "corner-hole-fixed": {"before": 1, "after": 1, "equal": True}}
    manifest, rd = keep_run(runs, checkout, task_root, keeps)
    entry = manifest.entry("plate_wider-1")
    score_prep(manifest, rd, task_root=TASK_ROOT)
    collect_verdict(manifest, rd, tmp_path, entry.id, "primary")  # the scorer said yes to both keeps
    final = final_items(rd, entry)
    assert (final["keep/holes-fixed"]["verdict"], final["keep/holes-fixed"]["class"]) == ("no", "author")
    assert final["keep/corner-hole-fixed"]["verdict"] == "yes"
    assert final["keep/holes-fixed"]["evidence"] == [{"before": 1, "after": 2}]


def test_final_items_need_a_gated_or_scored_session_with_a_primary_verdict(canned, tmp_path):
    manifest, rd = canned
    entry = manifest.entry(SESSION)
    with pytest.raises(HarnessError, match="no primary verdict"):
        final_items(rd, entry)
    for state in ("planned", "prepared", "ran", FAILED):
        entry.state = state
        with pytest.raises(HarnessError, match=f"plate-1 is {state}"):
            final_items(rd, entry)


def test_double_scored_pairs_come_from_sessions_with_both_verdicts(canned, tmp_path):
    manifest, rd = canned
    score_prep(manifest, rd, task_root=TASK_ROOT)
    sampled = next(e.id for e in manifest.sessions if e.second)
    collect_verdict(manifest, rd, tmp_path, sampled, "primary")
    assert double_scored(manifest, rd) == []
    collect_verdict(manifest, rd, tmp_path, sampled, "second")
    pairs = double_scored(manifest, rd)
    assert [p[0] for p in pairs] == ["held-out/plate"]
    result = agreement(pairs)
    assert result.overall == (6, 6) and result.failing() == [] and result.passes is True


# -- agreement ----------------------------------------------------------------------------------------------

def v(**items) -> dict:
    return {"items": [{"id": i.replace("__", "/"), "verdict": x} for i, x in items.items()]}


def pairs_of(task, *rows):
    return [(task, v(**a), v(**b)) for a, b in rows]


def test_agreement_rates_per_item_per_kind_and_overall():
    a = dict(must__x="yes", must__y="no", check__s__i="yes", check__s__j="n/a")
    b = dict(must__x="yes", must__y="yes", check__s__i="yes", check__s__j="n/a")
    result = agreement(pairs_of("held-out/plate", (a, b)) + pairs_of("held-out/hook", (a, b)))
    assert result.items == {"check/s/i": (2, 2), "check/s/j": (2, 2), "held-out/hook:must/x": (1, 1),
                            "held-out/hook:must/y": (0, 1), "held-out/plate:must/x": (1, 1),
                            "held-out/plate:must/y": (0, 1)}
    assert result.kinds == {"must": (2, 4), "check": (4, 4)}
    assert result.overall == (6, 8)


def test_an_item_key_is_task_specific_for_must_and_keep_but_shared_for_checks():
    row = (dict(must__x="yes", keep__k="yes", check__s__i="yes"), dict(must__x="no", keep__k="yes", check__s__i="no"))
    result = agreement(pairs_of("held-out/a", row) + pairs_of("held-out/b", row))
    assert set(result.items) == {"held-out/a:must/x", "held-out/b:must/x", "held-out/a:keep/k", "held-out/b:keep/k",
                                 "check/s/i"}
    assert result.items["check/s/i"] == (0, 2) and result.kinds["must"] == (2, 4)  # must and keep pool


def test_an_item_with_two_disagreeing_pairs_does_not_fail_but_three_at_two_of_three_does():
    filler = {f"check__s__ok{n}": "yes" for n in range(40)}
    two = [("t", v(check__s__i="yes", **filler), v(check__s__i="no", **filler))] * 2
    result = agreement(two)
    assert result.items["check/s/i"] == (0, 2)  # 0 of 2, but under MIN_PAIRS pairs: not held to MIN_RATE alone
    assert result.passes is True and result.failing() == []
    three = [("t", v(check__s__i="yes", **filler), v(check__s__i="yes", **filler))] * 2
    three += [("t", v(check__s__i="yes", **filler), v(check__s__i="no", **filler))]
    result = agreement(three)
    assert result.items["check/s/i"] == (2, 3)  # 67% over MIN_PAIRS pairs: it fails, though the kind and overall pass
    assert result.failing() == ["check/s/i"] and result.passes is False


def test_failing_names_what_fell_short_and_passes_follows():
    ok = dict(must__x="yes", check__s__i="yes", check__s__j="no")
    swap = dict(must__x="yes", check__s__i="no", check__s__j="no")
    many = [("t", v(**ok), v(**ok))] * 7 + [("t", v(**ok), v(**swap))] * 3  # check/s/i: 7 of 10
    result = agreement(many)
    assert result.passes is False
    assert result.items["check/s/i"] == (7, 10) and result.kinds["check"] == (17, 20) and result.overall == (27, 30)
    assert result.failing() == ["check/s/i"]  # the kind (85%) and overall (90%) are fine
    exactly = agreement([("t", v(**ok), v(**ok))] * 4 + [("t", v(**ok), v(**swap))])  # 4 of 5 is 80%: enough
    assert exactly.items["check/s/i"] == (4, 5) and exactly.passes is True


def test_a_kind_or_the_overall_rate_can_fail_on_its_own():
    # many items with one or two pairs each: no item is held to MIN_RATE, but the pooled kind is
    rows = [("t", v(**{f"check__s__i{n}": "yes"}), v(**{f"check__s__i{n}": "no" if n % 2 else "yes"}))
            for n in range(10)]
    result = agreement(rows)
    assert result.kinds["check"] == (5, 10) and result.items["check/s/i1"] == (0, 1)
    assert result.failing() == ["overall", "check"] and result.passes is False


def test_nothing_compared_does_not_pass():
    empty = agreement([])
    assert empty.overall == (0, 0) and empty.passes is False and empty.failing() == []
    assert isinstance(empty, Agreement)
    with pytest.raises(Exception):
        empty.overall = (1, 1)  # frozen


# -- the commands -------------------------------------------------------------------------------------------

@pytest.fixture
def sandbox(runs, task_root, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs)
    monkeypatch.setattr(tasks, "TASKS_DIR", task_root)


def test_the_scoring_commands_end_to_end(sandbox, runs, checkout, task_root, tmp_path, capsys):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=1)
    run = ["--run", manifest.run]
    assert cli.main(["score-prep", *run]) == 0
    out = capsys.readouterr().out
    loaded = Manifest.load(rd / "manifest.json")
    packet, second = bid(loaded, SESSION, "primary"), bid(loaded, SESSION, "second")
    assert f"== {packet} (primary)" in out and f"== {second} (second)" in out and "prompt.md" in out

    bad = verdict_for(packet, "primary", items_of(rd, packet), override={"must/size": {"evidence": [WRONG_MEASURE]}})
    assert cli.main(["score-collect", *run, "--packet", packet, "--file", str(save(tmp_path, "v.json", bad))]) == 0
    out = capsys.readouterr().out
    assert "must/size" in out and "not reproduced" in out
    assert cli.main(["score-collect", *run, "--packet", packet, "--file", str(tmp_path / "v.json")]) == 1  # twice
    assert "already collected" in capsys.readouterr().err

    assert cli.main(["score-prep", *run, "--recheck"]) == 0
    recheck = capsys.readouterr().out
    rpacket = recheck.split("== ")[1].split()[0]
    still = verdict_for(rpacket, "recheck", ["must/size"], override={"must/size": {"evidence": [WRONG_MEASURE]}})
    assert cli.main(["score-collect", *run, "--packet", rpacket, "--file", str(save(tmp_path, "r.json", still))]) == 0
    assert "ruling" in capsys.readouterr().out

    assert cli.main(["rule", *run, "--session", SESSION, "--item", "must/size", "--verdict", "no", "--class", "author",
                     "--reason", "measured by hand"]) == 0
    assert "waiting for a second scorer" in capsys.readouterr().out
    fine = verdict_for(second, "second", items_of(rd, second))
    assert cli.main(["score-collect", *run, "--packet", second, "--file", str(save(tmp_path, "s.json", fine))]) == 0
    assert "plate-1 is scored" in capsys.readouterr().out
    assert Manifest.load(rd / "manifest.json").entry(SESSION).state == "scored"
    assert cli.main(["score-prep", *run]) == 0
    assert "nothing to prepare" in capsys.readouterr().err


def test_a_refused_verdict_is_a_message_and_exit_one(sandbox, runs, checkout, task_root, tmp_path, capsys):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=1)
    cli.main(["score-prep", "--run", manifest.run])
    capsys.readouterr()
    packet = bid(Manifest.load(rd / "manifest.json"), SESSION, "primary")
    bad = verdict_for(packet, "primary", items_of(rd, packet))
    bad["items"][0]["verdict"] = "partially"
    assert cli.main(["score-collect", "--run", manifest.run, "--packet", packet,
                     "--file", str(save(tmp_path, "v.json", bad))]) == 1
    assert "must/four-holes: verdict must be one of" in capsys.readouterr().err
    assert cli.main(["rule", "--run", manifest.run, "--session", SESSION, "--item", "must/size",
                     "--verdict", "maybe", "--reason", "x"]) == 1
    assert "error:" in capsys.readouterr().err


def test_a_scorer_working_on_a_stale_packet_cannot_be_collected_after_a_regate(runs, checkout, task_root, tmp_path,
                                                                             monkeypatch):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=1)
    score_prep(manifest, rd, task_root=TASK_ROOT)
    old = bid(manifest, SESSION, "primary")
    stale = save(tmp_path, "stale.json", verdict_for(old, "primary", items_of(rd, old)))
    monkeypatch.setattr(gates, "gate_session", lambda *a, **k: {})
    gates.run_gates(manifest, rd, task_root=TASK_ROOT, session=SESSION, force=True)
    with pytest.raises(HarnessError, match=f"no packet '{old}'"):
        score_collect(manifest, rd, old, stale)  # the packet is gone and its id is not the session's any more
    score_prep(manifest, rd, task_root=TASK_ROOT)
    new = bid(manifest, SESSION, "primary")
    assert new != old and blind_id(manifest.run, SESSION, "primary", 1) == new
    with pytest.raises(HarnessError, match="no packet"):
        score_collect(manifest, rd, old, stale)
    assert not (session_dir(rd, SESSION) / "verdicts").exists()
