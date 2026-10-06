"""The evidence-bound scorer's side of the harness (1e spec §4.2, §4.3): blind packets, the seeded second-scorer
sample, collecting and re-running a verdict, rechecks and the controller's rulings, the final items of a
session, and scorer agreement.

States, keyed on the manifest and never on files on disk: only a session in state `gated` is prepared or
collected for scoring; a `failed` session is unsuccessful and never scored; `scored` is reached when its primary
(and, when sampled, second) verdicts are in and no item is unresolved. Re-gating a session (`gate --force`)
clears its verdicts, rulings and packets (`model.clear_scoring`), so a `gated` session's files are its own.

On disk, per session: `sessions/<id>/verdicts/<scorer>.json` (the processed verdict: `reran` on each evidence
entry, `reproduced` on each item) and `sessions/<id>/rulings.json` (a list of the controller's rulings); per
the packets live outside every run, in `evals/blind/<blind id>/` (`model.blind_root`, gitignored), so their paths
name neither the run nor the arm."""
import datetime
import hashlib
import json
import math
import os
import random
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path

from evals import runner
from evals.aicad import Aicad
from evals.model import FAILED, STATES, HarnessError, Manifest, SessionEntry, blind_root, session_dir
from evals.tasks import TASKS_DIR, Task, TaskError, find_task
from evals.verdicts import CLASSES, VerdictError, expected_items, rerun, validate

SCORERS = ("primary", "second", "recheck")
MIN_RATE = 0.8  # scorer agreement, per item, per kind and overall (Decision 13)
MIN_PAIRS = 3  # an item needs this many double-scored pairs to be held to MIN_RATE on its own
_COPY_SKIP_TOP = {"out", ".aicad"}


def blind_id(run: str, session: str, scorer: str, gating: int = 0, scoring_round: int = 0) -> str:
    """The name a scorer sees instead of the session: stable, different for each scorer of one session, and
    for each gating of it (`gating` > 0 is part of the hash), so a verdict on a packet made for an earlier
    gating can never be collected against the project as it was gated since; and for each scoring round
    (`scoring_round` > 0, after `rescore`), so a packet of an earlier round is never collected into the new one."""
    key = (f"{run}:{session}:{scorer}" + (f":{gating}" if gating else "")
           + (f":r{scoring_round}" if scoring_round else ""))
    return "b" + hashlib.sha256(key.encode()).hexdigest()[:8]


def second_sample(ids: list[str], run: str) -> set[str]:
    """The sessions a second scorer also scores: `ceil(n / 4)` of them, seeded by the run's name."""
    ids = sorted(ids)
    if not ids:
        return set()
    return set(random.Random(f"second:{run}").sample(ids, math.ceil(len(ids) / 4)))


# -- files of a session -----------------------------------------------------------------------------------

def _read_json(path: Path, what: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise HarnessError(f"{path}: cannot read {what} ({error.strerror})") from None
    except ValueError as error:
        raise HarnessError(f"{path}: {what} is not JSON ({error})") from None


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _verdict(run_dir: Path, entry: SessionEntry, scorer: str) -> dict | None:
    path = session_dir(run_dir, entry.id) / "verdicts" / f"{scorer}.json"
    return _read_json(path, "a verdict") if path.is_file() else None


def _rulings(run_dir: Path, entry: SessionEntry) -> list[dict]:
    path = session_dir(run_dir, entry.id) / "rulings.json"
    return _read_json(path, "the rulings") if path.is_file() else []


def _gates(run_dir: Path, entry: SessionEntry) -> dict:
    path = session_dir(run_dir, entry.id) / "gates.json"
    if not path.is_file():
        raise HarnessError(f"{path}: session {entry.id} is {entry.state} but has no gates.json (gate it)")
    return _read_json(path, "gates.json")


def _decided_keeps(run_dir: Path, entry: SessionEntry) -> set[str]:
    """The keep items the harness's own measurement decides (`equal` true or false), so no scorer is needed."""
    return {f"keep/{k}" for k, v in (_gates(run_dir, entry).get("keeps") or {}).items()
            if isinstance(v, dict) and v.get("equal") is not None}


def _require_gated(entry: SessionEntry, doing: str) -> None:
    if entry.state == FAILED:
        raise HarnessError(f"session {entry.id} failed ({entry.failure}): it is an unsuccessful session and is "
                           f"never scored")
    if entry.state != "gated":
        raise HarnessError(f"session {entry.id} is {entry.state}: only a gated session can be {doing} "
                           f"(gate it first; a scored session is done)")


# -- packets ----------------------------------------------------------------------------------------------

def _scrub_pairs(manifest: Manifest, run_dir: Path, entry: SessionEntry) -> list[tuple[str, str]]:
    """What must not reach a scorer, and what stands in its place, longest first: the session's own paths
    (relative to the packet instead), the run, the checkout, the session's id (the blind id's place is the
    packet's)."""
    sdir = session_dir(run_dir, entry.id)
    pairs = [(str(sdir / "project"), "project"), (str(sdir / "bin" / "aicad"), "bin/aicad"),
             (str(sdir), "<session>"), (str(run_dir), "<run>"), (str(Path(run_dir).resolve()), "<run>"),
             (str(sdir.resolve()), "<session>"), (manifest.checkout, "<checkout>"),
             (entry.id, "<session>"), (manifest.run, "<run>")]
    return sorted(set(pairs), key=lambda pair: -len(pair[0]))


def _scrub(text: str, pairs: list[tuple[str, str]]) -> str:
    for old, new in pairs:
        if old:
            text = text.replace(old, new)
    return text


_HARNESS_ONLY = ("follows", "follows_checks")  # the build gate's keys for the card measures (M2e Task 12)


def _packet_gates(text: str) -> str:
    """`gates.json` as a scorer gets it: without the build gate's card-measure keys, which no scorer reads. Text
    that is not a gates object is passed on as it is."""
    try:
        gates = json.loads(text)
    except ValueError:
        return text
    build = gates.get("build") if isinstance(gates, dict) else None
    if not isinstance(build, dict) or not any(k in build for k in _HARNESS_ONLY):
        return text
    gates["build"] = {k: v for k, v in build.items() if k not in _HARNESS_ONLY}
    return json.dumps(gates, indent=2) + "\n"


def _copy_project(source: Path, dest: Path) -> None:
    def skip(directory, names):
        return {n for n in names if (Path(directory) == source and n in _COPY_SKIP_TOP) or n == "__pycache__"}

    if source.is_dir():
        shutil.copytree(source, dest, ignore=skip, symlinks=True)
    else:
        dest.mkdir(parents=True)


def _prompt(scorer: str, packet_id: str) -> str:
    text = (runner.BRIEFS / "scorer.md").read_text(encoding="utf-8").rstrip("\n") + "\n"
    if scorer == "recheck":
        text += "\n" + (runner.BRIEFS / "recheck.md").read_text(encoding="utf-8").rstrip("\n") + "\n"
    return runner.render_brief(text, {"packet": packet_id, "scorer": scorer})


def make_packet(manifest: Manifest, run_dir: Path, entry: SessionEntry, task: Task, scorer: str,
                items: dict[str, str]) -> Path:
    """Build `evals/blind/<blind id>/` (outside the run) for one scorer of one session and record the blind id in
    the manifest. Nothing in it names the run, the arm or the session (the agent's report and the gates are
    scrubbed of paths and ids; the project is the artefact and is copied as it is). Returns the packet's
    directory."""
    if scorer not in SCORERS:
        raise HarnessError(f"unknown scorer {scorer!r} (scorers: {', '.join(SCORERS)})")
    run_dir = Path(run_dir)
    sdir = session_dir(run_dir, entry.id)
    bid = blind_id(manifest.run, entry.id, scorer, entry.gating, entry.scoring_round)
    root = blind_root(run_dir)
    final = root / bid
    tmp = root / f".{bid}.tmp"
    for stale in (tmp, final):
        shutil.rmtree(stale, ignore_errors=True)
    tmp.mkdir(parents=True)
    pairs = _scrub_pairs(manifest, run_dir, entry)
    _copy_project(sdir / "project", tmp / "project")
    report = sdir / "report.md"
    (tmp / "report.md").write_text(
        _scrub(report.read_text(encoding="utf-8"), pairs) if report.is_file() else "(the agent returned no report)\n",
        encoding="utf-8")
    shutil.copyfile(task.path / "reference.md", tmp / "reference.md")
    shutil.copyfile(task.path / "task.md", tmp / "task.md")
    (tmp / "gates.json").write_text(_scrub(_packet_gates((sdir / "gates.json").read_text(encoding="utf-8")), pairs),
                                    encoding="utf-8")
    _write_json(tmp / "items.json", {"packet": bid, "scorer": scorer, "items": items})
    wrapper = tmp / "bin" / "aicad"
    wrapper.parent.mkdir()
    wrapper.write_text("#!/bin/sh\n# aicad for scoring: not traced\nunset AICAD_TRACE\n"
                       f"exec {shlex.join(manifest.scoring_aicad)} \"$@\"\n", encoding="utf-8")
    wrapper.chmod(0o755)
    (tmp / "prompt.md").write_text(_prompt(scorer, bid), encoding="utf-8")
    os.replace(tmp, final)
    entry.blind[scorer] = bid
    manifest.save_session(run_dir / "manifest.json", entry)
    return final


def _draw_second(manifest: Manifest, run_dir: Path) -> None:
    """Draw the second scorer's sample once, at the first `score-prep`, over every session that has not failed.
    It is drawn only when no session is before `gated`, so the sample is `ceil(n / 4)` of the whole run and the
    same however the run was batched (a session still running or ungated would change n)."""
    if any(e.second for e in manifest.sessions):
        return
    early = [e.id for e in manifest.sessions if e.state != FAILED and STATES.index(e.state) < STATES.index("gated")]
    if early:
        raise HarnessError(f"{manifest.run}: score-prep draws the second scorer's sample over the whole run, so it "
                           f"waits until every session is gated, scored or failed; still before gated: "
                           f"{', '.join(early)} (collect and gate them, or `collect --failed` the ones that died)")
    picked = second_sample([e.id for e in manifest.sessions if e.state != FAILED], manifest.run)
    for entry in manifest.sessions:
        if entry.id in picked:
            entry.second = True
            manifest.save_session(Path(run_dir) / "manifest.json", entry)


def _heading(bid: str, scorer: str) -> str:
    return f"{bid} ({scorer})"


def score_prep(manifest: Manifest, run_dir: Path, *, recheck: bool = False, task_root: Path = TASKS_DIR
               ) -> list[tuple[str, str]]:
    """Make the packets still to be scored and return `("<blind id> (<scorer>)", prompt)` for each.
    Without `recheck`: a primary packet for each `gated` session with no primary verdict, and a second one for
    each sampled session with no second verdict (the sample is drawn at the first call). With `recheck`: a
    recheck packet for each `gated` session whose primary verdict has unreproduced items not yet rechecked,
    listing only those. A packet already made and not yet collected is returned again, not rebuilt (its
    scorer may be working in it)."""
    run_dir = Path(run_dir)
    if not recheck:
        _draw_second(manifest, run_dir)
    adapter = runner.ADAPTERS[manifest.adapter]
    out = []
    for entry in manifest.sessions:
        if entry.state != "gated":
            continue
        try:
            task = find_task(entry.task, task_root)
        except TaskError as error:
            raise HarnessError(str(error)) from None
        if recheck:
            pending = pending_rechecks(run_dir, entry)
            jobs = [("recheck", pending)] if pending else []
        else:
            jobs = [(s, None) for s in ("primary", "second") if (s == "primary" or entry.second)
                    and _verdict(run_dir, entry, s) is None]
        for scorer, wanted in jobs:
            bid = blind_id(manifest.run, entry.id, scorer, entry.gating, entry.scoring_round)
            packet = blind_root(run_dir) / bid
            if not packet.is_dir() or entry.blind.get(scorer) != bid:
                items = expected_items(task, _gates(run_dir, entry)["build"]["skills"])
                if wanted is not None:
                    items = {i: items[i] for i in wanted}
                make_packet(manifest, run_dir, entry, task, scorer, items)
            out.append((_heading(bid, scorer), adapter.scorer_prompt(packet)))
    return out


# -- collecting a verdict ---------------------------------------------------------------------------------

def find_packet(manifest: Manifest, packet: str) -> tuple[SessionEntry, str]:
    """The session and the scorer a packet's blind id stands for (the manifest keeps the map)."""
    for entry in manifest.sessions:
        for scorer, bid in entry.blind.items():
            if bid == packet:
                return entry, scorer
    for entry in manifest.sessions:  # a packet of a round that `rescore` set aside
        for scorer in SCORERS:
            for gating in range(entry.gating + 1):
                for earlier in range(entry.scoring_round):
                    if blind_id(manifest.run, entry.id, scorer, gating, earlier) == packet:
                        raise HarnessError(
                            f"{manifest.run}: no packet {packet!r}: it was made for round {earlier} of {entry.id}'s "
                            f"scoring, which is now in round {entry.scoring_round} (`rescore` set that round's "
                            f"verdicts aside; score-prep makes the current packets)")
    raise HarnessError(f"{manifest.run}: no packet {packet!r} (score-prep makes them; the manifest keeps their "
                       f"blind ids)")


def score_collect(manifest: Manifest, run_dir: Path, packet: str, file: Path) -> list[str]:
    """Validate a scorer's verdict (a file holding its final message), re-run every piece of evidence on the
    session's own project with `scoring_aicad`, save the processed verdict and advance the session if it is
    now complete. Returns the ids of the unreproduced items. A `VerdictError` (or any refusal) leaves nothing
    saved. A packet is collected once."""
    run_dir = Path(run_dir)
    entry, scorer = find_packet(manifest, packet)
    _require_gated(entry, "collected for scoring")
    if _verdict(run_dir, entry, scorer) is not None:
        raise HarnessError(f"{entry.id}: the {scorer} verdict is already collected (a scorer is collected once; "
                           f"gate --force starts the session's scoring over)")
    try:
        text = Path(file).read_text(encoding="utf-8")
    except OSError as error:
        raise HarnessError(f"{file}: cannot read the verdict ({error.strerror})") from None
    try:
        data = json.loads(text)
    except ValueError as error:
        raise VerdictError(f"verdict: not JSON ({error})") from None
    items_file = blind_root(run_dir) / packet / "items.json"
    if not items_file.is_file():
        raise HarnessError(f"{items_file}: the packet is gone (score-prep makes it again after `gate --force`)")
    expected = _read_json(items_file, "the packet's items")["items"]
    clean = validate(data, expected, scorer=scorer, packet=packet)
    done = rerun(clean, Aicad(list(manifest.scoring_aicad)), session_dir(run_dir, entry.id) / "project")
    _write_json(session_dir(run_dir, entry.id) / "verdicts" / f"{scorer}.json", done)
    _advance(manifest, run_dir, entry)
    return [item["id"] for item in done["items"] if not item["reproduced"]]


# -- rechecks and rulings ---------------------------------------------------------------------------------

def pending_rechecks(run_dir: Path, entry: SessionEntry) -> list[str]:
    """The items of the primary verdict that did not reproduce and have not been rechecked: what a recheck
    packet would list. A keep the harness's own measurement decides is left out."""
    primary = _verdict(run_dir, entry, "primary")
    if primary is None or _verdict(run_dir, entry, "recheck") is not None:
        return []
    decided = _decided_keeps(run_dir, entry)
    return [i["id"] for i in primary["items"] if not i["reproduced"] and i["id"] not in decided]


def awaiting_rulings(run_dir: Path, entry: SessionEntry) -> list[str]:
    """The items still unreproduced after their recheck, with no ruling yet: the controller's to decide."""
    recheck = _verdict(run_dir, entry, "recheck")
    if recheck is None:
        return []
    ruled = {r["item"] for r in _rulings(run_dir, entry)}
    decided = _decided_keeps(run_dir, entry)
    return [i["id"] for i in recheck["items"] if not i["reproduced"] and i["id"] not in ruled
            and i["id"] not in decided]


def unresolved(run_dir: Path, entry: SessionEntry) -> list[str]:
    """Every item that still needs a recheck or a ruling."""
    return pending_rechecks(run_dir, entry) + awaiting_rulings(run_dir, entry)


def waiting(run_dir: Path, entry: SessionEntry) -> list[str]:
    """What a `gated` session still needs before it is scored, in words."""
    out = []
    if _verdict(run_dir, entry, "primary") is None:
        out.append("a primary scorer")
    if entry.second and _verdict(run_dir, entry, "second") is None:
        out.append("a second scorer")
    pending = pending_rechecks(run_dir, entry)
    if pending:
        out.append(f"a recheck of {', '.join(pending)}")
    rulings = awaiting_rulings(run_dir, entry)
    if rulings:
        out.append(f"the controller's ruling on {', '.join(rulings)}")
    return out


def _advance(manifest: Manifest, run_dir: Path, entry: SessionEntry) -> bool:
    """Move a `gated` session to `scored` when it is complete; return whether it did."""
    if entry.state != "gated" or waiting(run_dir, entry):
        return False
    entry.state = "scored"
    manifest.save_session(Path(run_dir) / "manifest.json", entry)
    return True


def rule(manifest: Manifest, run_dir: Path, session: str, item: str, verdict: str, reason: str,
         cls: str | None = None) -> bool:
    """The controller's ruling on an item still unreproduced after its recheck, appended to `rulings.json`.
    Returns whether the session is now scored."""
    run_dir = Path(run_dir)
    entry = manifest.entry(session)
    _require_gated(entry, "ruled on")
    if verdict not in ("yes", "no"):
        raise HarnessError(f"a ruling is yes or no, not {verdict!r}")
    if verdict == "no" and cls not in CLASSES:
        raise HarnessError(f"a ruling of no needs --class, one of {', '.join(CLASSES)}; got {cls!r}")
    if verdict == "yes" and cls is not None:
        raise HarnessError("a ruling of yes takes no --class")
    if not reason or not reason.strip():
        raise HarnessError("a ruling needs its --reason")
    awaiting = awaiting_rulings(run_dir, entry)
    if item not in awaiting:
        why = ("it is not unreproduced after its recheck" if _verdict(run_dir, entry, "recheck") is not None
               else "no recheck has been collected for the session yet (score-prep --recheck)")
        raise HarnessError(f"{session}: {item} is not awaiting a ruling: {why}"
                           + (f" (awaiting: {', '.join(awaiting)})" if awaiting else ""))
    rulings = _rulings(run_dir, entry)
    rulings.append({"item": item, "verdict": verdict, "class": cls if verdict == "no" else None,
                    "reason": reason.strip()})
    _write_json(session_dir(run_dir, session) / "rulings.json", rulings)
    return _advance(manifest, run_dir, entry)


def rescore(manifest: Manifest, run_dir: Path, sessions: list[str], reason: str) -> list[str]:
    """Start the scoring of each named `scored` session over, for a new round of the scorer brief (spec §8.3): its
    `verdicts/` and `rulings.json` move to `scoring-rounds/<r>/` (`r` the round being set aside, with a
    `round.json` holding the reason and the time), `scoring_round` goes up by one (so the session's blind ids
    are new), its blind ids are cleared and it is `gated` again; `second` stays, so the sample stays. Every
    session is checked before any is touched. Old packets stay in `evals/blind/`; nothing can collect them.
    Returns the session ids."""
    run_dir = Path(run_dir)
    if not reason or not reason.strip():
        raise HarnessError("a rescore needs its --reason")
    if not sessions:
        raise HarnessError(f"{manifest.run}: no sessions to rescore (only a scored session is set aside)")
    entries = [manifest.entry(s) for s in dict.fromkeys(sessions)]
    for entry in entries:
        if entry.state != "scored":
            raise HarnessError(f"session {entry.id} is {entry.state}: only a scored session can be rescored "
                               f"(a gated one is still being scored)")
        sdir = session_dir(run_dir, entry.id)
        dest = sdir / "scoring-rounds" / str(entry.scoring_round)
        for name in ("verdicts", "rulings.json"):
            if (sdir / name).exists() and (dest / name).exists():
                raise HarnessError(f"{dest / name}: already there (round {entry.scoring_round} of {entry.id} "
                                   f"was set aside before)")
    for entry in entries:
        sdir = session_dir(run_dir, entry.id)
        dest = sdir / "scoring-rounds" / str(entry.scoring_round)
        for source in (sdir / "verdicts", sdir / "rulings.json"):
            if source.exists():
                dest.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(dest / source.name))
        _write_json(dest / "round.json", {"round": entry.scoring_round, "reason": reason.strip(),
                                          "set_aside": datetime.datetime.now(datetime.timezone.utc)
                                          .strftime("%Y-%m-%dT%H:%M:%SZ")})
        entry.scoring_round += 1
        entry.blind = {}
        entry.state = "gated"
        manifest.save_session(run_dir / "manifest.json", entry)
    return [e.id for e in entries]


def final_items(run_dir: Path, entry: SessionEntry) -> dict[str, dict]:
    """The session's items as they stand: the primary verdict, each item replaced by its recheck's, then by the
    controller's ruling; then each `keep/` item replaced by the harness's own measurement where `gates.json`
    has `equal` true or false (yes; or no, class `author`, with the two values as evidence), the scorer's
    verdict standing only where the measurement is null. Each item says its `source`. Only for a session whose
    manifest state is `gated` or `scored`; an item may still be unreproduced (see `unresolved`)."""
    if entry.state not in ("gated", "scored"):
        raise HarnessError(f"session {entry.id} is {entry.state}: it has no final items")
    primary = _verdict(run_dir, entry, "primary")
    if primary is None:
        raise HarnessError(f"session {entry.id} has no primary verdict")
    items = {i["id"]: {**i, "source": "primary"} for i in primary["items"]}
    recheck = _verdict(run_dir, entry, "recheck")
    for i in (recheck or {"items": []})["items"]:
        items[i["id"]] = {**i, "source": "recheck"}
    for r in _rulings(run_dir, entry):
        items[r["item"]] = {"id": r["item"], "verdict": r["verdict"], "class": r["class"], "reason": r["reason"],
                            "gap": None, "evidence": [], "reproduced": True, "source": "ruling"}
    for keep, measured in (_gates(run_dir, entry).get("keeps") or {}).items():
        ident = f"keep/{keep}"
        if ident not in items or not isinstance(measured, dict) or measured.get("equal") is None:
            continue
        same = measured["equal"] is True
        items[ident] = {"id": ident, "verdict": "yes" if same else "no", "class": None if same else "author",
                        "reason": "measured by the harness: " + ("the same before and after" if same
                                                                 else "changed from the user's project"),
                        "gap": None, "evidence": [{"before": measured.get("before"), "after": measured.get("after")}],
                        "reproduced": True, "source": "harness"}
    return items


# -- agreement --------------------------------------------------------------------------------------------

def _rate(agree: int, total: int) -> float:
    return agree / total if total else 1.0


def _meets(rate_pair: tuple[int, int]) -> bool:
    """Whether `(agreed, compared)` reaches `MIN_RATE`."""
    agree, total = rate_pair
    return total > 0 and _rate(agree, total) >= MIN_RATE - 1e-12


@dataclass(frozen=True)
class Agreement:
    """How often two scorers of one session gave the same verdict, as `(agreed, compared)`: per item (a
    `must/` or `keep/` item is keyed `<task>:<id>`, a `check/` item by its id), per kind (`must` pools must and
    keep items; `check`) and overall."""
    items: dict[str, tuple[int, int]]
    kinds: dict[str, tuple[int, int]]
    overall: tuple[int, int]

    def failing(self) -> list[str]:
        """What fell short of `MIN_RATE`: `overall`, a kind, or an item with at least `MIN_PAIRS` pairs."""
        out = []
        if self.overall[1] and not _meets(self.overall):
            out.append("overall")
        out += [k for k, v in self.kinds.items() if v[1] and not _meets(v)]
        out += [k for k, v in self.items.items() if v[1] >= MIN_PAIRS and not _meets(v)]
        return out

    @property
    def passes(self) -> bool:
        """True when something was compared and nothing fell short."""
        return self.overall[1] > 0 and not self.failing()


def agreement(pairs: list[tuple[str, dict, dict]]) -> Agreement:
    """Scorer agreement over double-scored sessions: each pair is `(task key, primary verdict, second verdict)`
    (the raw verdicts); every item's yes, no or n/a must be equal."""
    items: dict[str, list[int]] = {}
    kinds: dict[str, list[int]] = {"must": [0, 0], "check": [0, 0]}
    overall = [0, 0]
    for task, first, second in pairs:
        a = {i["id"]: i["verdict"] for i in first["items"]}
        b = {i["id"]: i["verdict"] for i in second["items"]}
        for ident in list(a) + [i for i in b if i not in a]:
            kind = "check" if ident.startswith("check/") else "must"
            key = ident if kind == "check" else f"{task}:{ident}"
            same = int(a.get(ident) == b.get(ident))
            for tally in (items.setdefault(key, [0, 0]), kinds[kind], overall):
                tally[0] += same
                tally[1] += 1
    return Agreement({k: (v[0], v[1]) for k, v in sorted(items.items())},
                     {k: (v[0], v[1]) for k, v in kinds.items()}, (overall[0], overall[1]))


def double_scored(manifest: Manifest, run_dir: Path) -> list[tuple[str, dict, dict]]:
    """`(task key, primary, second)` for every `gated` or `scored` session that has both verdicts: the input of
    `agreement`."""
    out = []
    for entry in manifest.sessions:
        if entry.state in ("gated", "scored"):
            first, second = _verdict(run_dir, entry, "primary"), _verdict(run_dir, entry, "second")
            if first is not None and second is not None:
                out.append((entry.task, first, second))
    return out
