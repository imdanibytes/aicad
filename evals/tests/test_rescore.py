"""`rescore`: a brief round sets a scored session's verdicts aside, versions its blind ids by the round and returns
it to `gated`. Runs are canned as in test_scoring: no agent is ever started."""
import json
from dataclasses import asdict

import pytest

from evals import __main__ as cli
from evals import model, report, scoring, tasks
from evals.model import HarnessError, Manifest, blind_root, session_dir
from evals.scoring import awaiting_rulings, blind_id, final_items, rescore, rule, score_collect, score_prep

from .conftest import TASK_ROOT
from .test_scoring import (WRONG_MEASURE, bid, canned_run, collect_verdict, items_of, other, save, verdict_for)

REASON = "the scorer brief did not say how to read a keep"


def score_all(manifest, rd, tmp_path, tag="a"):
    """Prepare and collect every packet still out: each gated session ends scored (a sampled one with a second)."""
    score_prep(manifest, rd, task_root=TASK_ROOT)
    for entry in manifest.sessions:
        if entry.state == "gated":
            for scorer in ("primary", "second") if entry.second else ("primary",):
                collect_verdict(manifest, rd, tmp_path, entry.id, scorer, name=f"{entry.id}-{scorer}-{tag}.json")


@pytest.fixture
def scored(runs, checkout, task_root, tmp_path):
    manifest, rd = canned_run(runs, checkout, task_root)
    score_all(manifest, rd, tmp_path)
    assert {e.state for e in manifest.sessions} == {"scored"}
    return manifest, rd


def sampled_of(manifest) -> str:
    return next(e.id for e in manifest.sessions if e.second)


# -- blind ids ----------------------------------------------------------------------------------------------

def test_a_blind_id_is_versioned_by_the_scoring_round():
    args = ("2026-10-03-baseline", "plate-1", "primary")
    first = blind_id(*args)
    assert blind_id(*args, 0, 0) == first and blind_id(*args, gating=0, scoring_round=0) == first
    rounds = [blind_id(*args, 0, n) for n in (1, 2)]
    assert len({first, *rounds}) == 3
    assert blind_id(*args, 1, 1) not in {first, *rounds}  # gating and round are both in the key


def test_a_round_zero_blind_id_is_the_old_one_even_with_a_gating():
    import hashlib
    assert blind_id("r", "s", "primary", 2) == "b" + hashlib.sha256(b"r:s:primary:2").hexdigest()[:8]
    assert blind_id("r", "s", "primary", 0, 1) == "b" + hashlib.sha256(b"r:s:primary:r1").hexdigest()[:8]


def test_an_old_manifest_without_scoring_round_loads_with_zero(scored):
    manifest, rd = scored
    path = rd / "manifest.json"
    data = json.loads(path.read_text())
    for session in data["sessions"]:
        del session["scoring_round"]
    path.write_text(json.dumps(data))
    assert [e.scoring_round for e in Manifest.load(path).sessions] == [0, 0]


# -- rescore ------------------------------------------------------------------------------------------------

def test_a_rescore_sets_the_verdicts_and_rulings_aside_and_returns_the_session_to_gated(runs, checkout, task_root,
                                                                                         tmp_path):
    manifest, rd = canned_run(runs, checkout, task_root)
    score_prep(manifest, rd, task_root=TASK_ROOT)
    sampled = sampled_of(manifest)
    plain = other(manifest, sampled)
    bad = {"must/size": {"evidence": [WRONG_MEASURE]}}
    collect_verdict(manifest, rd, tmp_path, plain, "primary", override=bad)
    score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    collect_verdict(manifest, rd, tmp_path, plain, "recheck", override=bad)
    rule(manifest, rd, plain, "must/size", "no", "the plate is 5mm thick, by hand", cls="author")
    collect_verdict(manifest, rd, tmp_path, sampled, "primary")
    collect_verdict(manifest, rd, tmp_path, sampled, "second")
    sdir = session_dir(rd, plain)
    before = {n: (sdir / "verdicts" / n).read_text() for n in ("primary.json", "recheck.json")}
    rulings = (sdir / "rulings.json").read_text()
    (sdir / "verdicts" / "notes.txt").write_text("anything else in it moves too")

    assert rescore(manifest, rd, [plain], REASON) == [plain]
    entry = manifest.entry(plain)
    assert (entry.state, entry.scoring_round, entry.blind, entry.second) == ("gated", 1, {}, False)
    assert Manifest.load(rd / "manifest.json").entry(plain) == entry  # saved
    assert not (sdir / "verdicts").exists() and not (sdir / "rulings.json").exists()
    kept = sdir / "scoring-rounds" / "0"
    assert {n: (kept / "verdicts" / n).read_text() for n in before} == before
    assert (kept / "verdicts" / "notes.txt").read_text() == "anything else in it moves too"
    assert (kept / "rulings.json").read_text() == rulings
    info = json.loads((kept / "round.json").read_text())
    assert (info["round"], info["reason"]) == (0, REASON)
    assert info["set_aside"].endswith("Z") and info["set_aside"][:2] == "20"
    assert manifest.entry(sampled).state == "scored"  # nobody else was touched
    assert not (session_dir(rd, sampled) / "scoring-rounds").exists()


def test_a_recheck_and_a_ruling_in_round_one(scored, tmp_path):
    manifest, rd = scored
    plain = other(manifest, sampled_of(manifest))
    rescore(manifest, rd, [plain], REASON)
    bad = {"must/size": {"evidence": [WRONG_MEASURE]}}
    score_prep(manifest, rd, task_root=TASK_ROOT)
    assert collect_verdict(manifest, rd, tmp_path, plain, "primary", name="r1-primary.json",
                           override=bad) == ["must/size"]
    entry = manifest.entry(plain)
    assert entry.state == "gated" and entry.scoring_round == 1
    assert bid(manifest, plain, "primary") == blind_id(manifest.run, plain, "primary", 0, 1)  # the `:r1` id
    rechecks = score_prep(manifest, rd, recheck=True, task_root=TASK_ROOT)
    assert [h.split()[1] for h, _ in rechecks] == ["(recheck)"]
    assert bid(manifest, plain, "recheck") == blind_id(manifest.run, plain, "recheck", 0, 1)
    assert bid(manifest, plain, "recheck") != blind_id(manifest.run, plain, "recheck")  # not the round-0 id
    assert rechecks[0][0].split()[0] == bid(manifest, plain, "recheck")
    assert items_of(rd, bid(manifest, plain, "recheck")) == ["must/size"]
    assert collect_verdict(manifest, rd, tmp_path, plain, "recheck", name="r1-recheck.json",
                           override=bad) == ["must/size"]
    assert entry.state == "gated" and awaiting_rulings(rd, entry) == ["must/size"]
    assert rule(manifest, rd, plain, "must/size", "no", "the plate is 5mm thick, by hand", cls="author") is True
    assert entry.state == "scored"
    assert (final_items(rd, entry)["must/size"]["source"]) == "ruling"
    assert Manifest.load(rd / "manifest.json").entry(plain).state == "scored"
    assert (session_dir(rd, plain) / "scoring-rounds" / "0" / "verdicts" / "primary.json").is_file()  # round 0 kept


def test_a_session_without_rulings_is_set_aside_without_one(scored):
    manifest, rd = scored
    plain = other(manifest, sampled_of(manifest))
    rescore(manifest, rd, [plain], REASON)
    kept = session_dir(rd, plain) / "scoring-rounds" / "0"
    assert (kept / "verdicts" / "primary.json").is_file() and (kept / "round.json").is_file()
    assert not (kept / "rulings.json").exists()


def test_the_second_rescore_goes_to_round_one_and_the_sample_stays(scored, tmp_path):
    manifest, rd = scored
    sampled = sampled_of(manifest)
    rescore(manifest, rd, [sampled], REASON)
    score_all(manifest, rd, tmp_path, "b")
    assert manifest.entry(sampled).state == "scored" and manifest.entry(sampled).second is True
    rescore(manifest, rd, [sampled], "round two")
    sdir = session_dir(rd, sampled)
    assert [p.name for p in sorted((sdir / "scoring-rounds").iterdir())] == ["0", "1"]
    assert (sdir / "scoring-rounds" / "1" / "verdicts" / "second.json").is_file()
    info = json.loads((sdir / "scoring-rounds" / "1" / "round.json").read_text())
    assert (info["round"], info["reason"]) == (1, "round two")
    assert manifest.entry(sampled).scoring_round == 2 and manifest.entry(sampled).second is True
    assert [e for e in manifest.sessions if e.second] == [manifest.entry(sampled)]


def test_after_a_rescore_score_prep_makes_fresh_packets_under_round_versioned_ids(scored, tmp_path):
    manifest, rd = scored
    sampled = sampled_of(manifest)
    plain = other(manifest, sampled)
    old = {s: bid(manifest, sampled, s) for s in ("primary", "second")}
    old_plain = bid(manifest, plain, "primary")
    rescore(manifest, rd, [sampled, plain], REASON)
    made = score_prep(manifest, rd, task_root=TASK_ROOT)
    assert sorted(h.split()[1] for h, _ in made) == ["(primary)", "(primary)", "(second)"]
    for scorer in ("primary", "second"):
        new = bid(manifest, sampled, scorer)
        assert new == blind_id(manifest.run, sampled, scorer, 0, 1) and new != old[scorer]
        assert (blind_root(rd) / new / "items.json").is_file()
    assert bid(manifest, plain, "primary") == blind_id(manifest.run, plain, "primary", 0, 1) != old_plain
    assert (blind_root(rd) / old_plain).is_dir()  # the old packets may stay; nothing collects them
    for entry in manifest.sessions:  # the normal flow works unchanged
        collect_verdict(manifest, rd, tmp_path, entry.id, "primary", name=f"n-{entry.id}.json")
    collect_verdict(manifest, rd, tmp_path, sampled, "second", name="n-second.json")
    assert {e.state for e in manifest.sessions} == {"scored"}


def test_a_packet_of_an_earlier_round_cannot_be_collected(scored, tmp_path):
    manifest, rd = scored
    sampled = sampled_of(manifest)
    old = bid(manifest, sampled, "primary")
    stale = save(tmp_path, "stale.json", verdict_for(old, "primary", items_of(rd, old)))
    rescore(manifest, rd, [sampled], REASON)
    with pytest.raises(HarnessError, match=f"no packet '{old}'.*round 0.*round 1"):
        score_collect(manifest, rd, old, stale)  # now: no packet is the session's at all
    score_prep(manifest, rd, task_root=TASK_ROOT)
    with pytest.raises(HarnessError, match=f"no packet '{old}'.*round 0.*round 1"):
        score_collect(manifest, rd, old, stale)  # and with the new packets made
    assert not (session_dir(rd, sampled) / "verdicts").exists()
    with pytest.raises(HarnessError, match="no packet 'bnotapacket'") as error:
        score_collect(manifest, rd, "bnotapacket", stale)
    assert "round" not in str(error.value)


# -- which sessions, and the refusals -----------------------------------------------------------------------

@pytest.mark.parametrize("state", ["planned", "prepared", "ran", "gated", "failed"])
def test_only_a_scored_session_is_set_aside(runs, checkout, task_root, state):
    manifest, rd = canned_run(runs, checkout, task_root, attempts=1, states={"plate-1": state})
    with pytest.raises(HarnessError, match=f"plate-1 is {state}"):
        rescore(manifest, rd, ["plate-1"], REASON)
    assert manifest.entry("plate-1").state == state and manifest.entry("plate-1").scoring_round == 0


def test_a_refusal_changes_nothing_for_the_other_sessions(scored):
    manifest, rd = scored
    manifest.entry("plate-2").state = "ran"
    with pytest.raises(HarnessError, match="plate-2 is ran"):
        rescore(manifest, rd, ["plate-1", "plate-2"], REASON)  # checked before anything is moved
    assert (session_dir(rd, "plate-1") / "verdicts").is_dir() and manifest.entry("plate-1").state == "scored"
    assert manifest.entry("plate-1").scoring_round == 0


def test_a_collision_on_a_later_session_changes_nothing_for_the_earlier_ones(scored):
    manifest, rd = scored
    first, second = [e.id for e in manifest.sessions]
    taken = session_dir(rd, second) / "scoring-rounds" / "0" / "verdicts"
    taken.mkdir(parents=True)
    (taken / "old.json").write_text("a round set aside before")
    before = [asdict(e) for e in manifest.sessions]
    saved = (rd / "manifest.json").read_text()
    names = sorted(p.name for p in (session_dir(rd, first) / "verdicts").iterdir())
    with pytest.raises(HarnessError, match=f"{second}.*already there"):
        rescore(manifest, rd, [first, second], REASON)  # checked before anything is moved
    assert sorted(p.name for p in (session_dir(rd, first) / "verdicts").iterdir()) == names
    assert not (session_dir(rd, first) / "scoring-rounds").exists()
    assert (session_dir(rd, second) / "verdicts").is_dir()
    assert [p.name for p in taken.iterdir()] == ["old.json"]
    assert [asdict(e) for e in manifest.sessions] == before and (rd / "manifest.json").read_text() == saved


def test_a_collision_on_the_rulings_changes_nothing_either(scored):
    manifest, rd = scored
    plain = other(manifest, sampled_of(manifest))
    sdir = session_dir(rd, plain)
    (sdir / "rulings.json").write_text("[]")
    kept = sdir / "scoring-rounds" / "0"
    kept.mkdir(parents=True)
    (kept / "rulings.json").write_text("[1]")  # `verdicts/` itself is free to move: still nothing moves
    with pytest.raises(HarnessError, match="rulings.json: already there"):
        rescore(manifest, rd, [plain], REASON)
    assert (sdir / "verdicts").is_dir() and (sdir / "rulings.json").read_text() == "[]"
    assert not (kept / "verdicts").exists() and manifest.entry(plain).state == "scored"


def test_a_rescore_needs_a_reason(scored):
    manifest, rd = scored
    for reason in ("", "   ", None):
        with pytest.raises(HarnessError, match="--reason"):
            rescore(manifest, rd, [sampled_of(manifest)], reason)
    assert {e.scoring_round for e in manifest.sessions} == {0}


def test_an_unknown_session_is_refused(scored):
    manifest, rd = scored
    with pytest.raises(HarnessError, match="no session 'nope'"):
        rescore(manifest, rd, ["nope"], REASON)


def test_a_rescore_with_no_sessions_is_refused(scored):
    manifest, rd = scored
    with pytest.raises(HarnessError, match="no sessions"):
        rescore(manifest, rd, [], REASON)


# -- the command --------------------------------------------------------------------------------------------

@pytest.fixture
def sandbox(runs, task_root, monkeypatch):
    monkeypatch.setattr(model, "RUNS", runs)
    monkeypatch.setattr(tasks, "TASKS_DIR", task_root)


def run_of(scored) -> list[str]:
    return ["--run", scored[0].run]


def test_sample_picks_the_second_scorers_sessions(sandbox, scored, capsys):
    manifest, rd = scored
    sampled = sampled_of(manifest)
    assert cli.main(["rescore", *run_of(scored), "--sample", "--reason", REASON]) == 0
    assert capsys.readouterr().out.splitlines() == [f"set aside round 0 of {sampled}: now gated"]
    loaded = Manifest.load(rd / "manifest.json")
    assert (loaded.entry(sampled).state, loaded.entry(other(manifest, sampled)).state) == ("gated", "scored")


def test_all_picks_every_scored_session(sandbox, scored, tmp_path, capsys):
    manifest, rd = scored
    plain = other(manifest, sampled_of(manifest))
    rescore(manifest, rd, [plain], "once")  # the plain one is round 1 afterwards, gated
    score_all(manifest, rd, tmp_path, "b")  # the plain one is scored again, in round 1
    assert cli.main(["rescore", *run_of(scored), "--all", "--reason", REASON]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert sorted(lines) == sorted([f"set aside round 1 of {plain}: now gated",
                                    f"set aside round 0 of {sampled_of(manifest)}: now gated"])
    assert {e.state for e in Manifest.load(rd / "manifest.json").sessions} == {"gated"}


def test_all_skips_sessions_that_are_not_scored(sandbox, scored, capsys):
    manifest, rd = scored
    plain = other(manifest, sampled_of(manifest))
    rescore(manifest, rd, [plain], "once")
    assert cli.main(["rescore", *run_of(scored), "--all", "--reason", REASON]) == 0
    assert capsys.readouterr().out.splitlines() == [f"set aside round 0 of {sampled_of(manifest)}: now gated"]


def test_session_is_repeatable(sandbox, scored, capsys):
    manifest, rd = scored
    ids = [e.id for e in manifest.sessions]
    assert cli.main(["rescore", *run_of(scored), "--session", ids[0], "--session", ids[1], "--reason", REASON]) == 0
    assert capsys.readouterr().out.splitlines() == [f"set aside round 0 of {i}: now gated" for i in ids]


def test_a_named_session_that_is_not_scored_is_a_message_and_exit_one(sandbox, scored, capsys):
    manifest, rd = scored
    rescore(manifest, rd, [sampled_of(manifest)], "once")
    assert cli.main(["rescore", *run_of(scored), "--session", sampled_of(manifest), "--reason", REASON]) == 1
    assert f"{sampled_of(manifest)} is gated" in capsys.readouterr().err


def test_exactly_one_selector_and_a_reason_are_needed(sandbox, scored, capsys):
    manifest, rd = scored
    run = run_of(scored)
    for selectors in ([], ["--sample", "--all"], ["--sample", "--session", "plate-1"],
                      ["--all", "--session", "plate-1"], ["--sample", "--all", "--session", "plate-1"]):
        assert cli.main(["rescore", *run, *selectors, "--reason", REASON]) == 1
        assert "exactly one of --sample, --all, --session" in capsys.readouterr().err
    assert cli.main(["rescore", *run, "--all", "--reason", " "]) == 1
    assert "--reason" in capsys.readouterr().err
    with pytest.raises(SystemExit):  # argparse: the reason is required
        cli.main(["rescore", *run, "--all"])
    capsys.readouterr()
    assert {e.state for e in Manifest.load(rd / "manifest.json").sessions} == {"scored"}
    assert [asdict(e) for e in Manifest.load(rd / "manifest.json").sessions] == [asdict(e) for e in manifest.sessions]


def test_metrics_and_agreement_read_only_the_current_verdicts(sandbox, scored, tmp_path):
    manifest, rd = scored
    sampled = sampled_of(manifest)
    assert [t for t, *_ in scoring.double_scored(manifest, rd)] == [manifest.entry(sampled).task]
    rescore(manifest, rd, [sampled], REASON)
    assert scoring.double_scored(manifest, rd) == []  # the set-aside round is not read
    full = '{"tokens": 1, "tool_uses": 1, "wall_ms": 1}\n'  # the canned usage is short of what metrics needs
    (session_dir(rd, other(manifest, sampled)) / "usage.json").write_text(full)
    now = report.results_for(manifest, rd, task_root=TASK_ROOT)  # what `metrics` writes
    assert (now["scored"], now["unscored"], now["unscored_sessions"]) == (1, 1, [sampled])
    assert [r["session"] for r in now["sessions"]] == [other(manifest, sampled)]
    assert now["agreement"]["double_scored"] == 0
