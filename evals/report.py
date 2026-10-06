"""Run results, reports, the adoption rule and the bar (1e spec §5, §7).

`results_for` turns a run into `results.json`: every `scored` session's metrics (`evals.metrics`) and a record
for every `failed` one, which counts as an unsuccessful session in every figure and is never read for verdicts;
a session in any other state is listed as unscored and left out of every figure. Everything keys on the
manifest's state, never on files that happen to be on disk. `report_text` writes `REPORT.md`; `adopt` is the
adoption rule, coded before any result; `worst_tasks` picks the tasks an arm runs on; `freeze` writes the bar.

Agreement before arms (spec §4.3, §8.3): what selects or plans arm runs from a baseline (`select_worst`,
`freeze`) refuses when the baseline's scorer agreement did not pass, and `report_text` flags it at the top of an
arm's report."""
import dataclasses
import json
import os
import random
import re
import statistics
from dataclasses import dataclass
from fractions import Fraction
from math import comb, isfinite
from pathlib import Path

from evals import metrics, scoring
from evals.model import FAILED, REPO, HarnessError, Manifest, SessionEntry, session_dir
from evals.tasks import TASKS_DIR, TaskError, find_task
from evals.trace import read_trace
from evals.verdicts import CLASSES

BARS = REPO / "evals" / "bars"
RESULTS_FORMAT = 1
BAR_FORMAT = 1
ADOPTION_FORMAT = 1
COUNTED = ("scored", FAILED)  # the states whose sessions are in every figure
HEADLINE_SETS = ("held-out", "modification", "fresh", "m2e")  # fresh (Decision 37) and m2e count once, as held-out
_ONCE_SETS = ("fresh", "m2e")  # the held-out sets after the first, each reported on its own when it has sessions
MAX_TOKEN_RATIO = 1.5
_EPS = 1e-9  # the rule's two thresholds are exact; floating point must not turn "exactly 1.5x" into a miss
_BAR_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")


# -- the adoption rule (spec §7.3, Decision 17) -----------------------------------------------------------

@dataclass(frozen=True)
class ArmStats:
    sessions: int
    successes: int
    must_met: int
    must_total: int
    tokens_mean: float  # over the sessions with recorded usage
    tokens_unknown: int = 0  # sessions left out of that mean: a failed session with zero or unknown usage

    @property
    def must_fraction(self) -> float:
        return self.must_met / self.must_total if self.must_total else 0.0


@dataclass(frozen=True)
class Adoption:
    ships: bool
    success_gain: int
    must_gain: float
    token_ratio: float
    quality: bool
    cost: bool
    why: str


def _share(stats: ArmStats) -> Fraction:
    return Fraction(stats.must_met, stats.must_total) if stats.must_total else Fraction(0)


def adopt(arm: ArmStats, base: ArmStats) -> Adoption:
    """Spec §7.3, on one arm's tasks: ships when (successes up by at least 2, or must-haves met up by at least
    10 percentage points with no drop in successes) and mean tokens per session up by no more than 50%. The
    must-have comparison is exact: 70 of 100 against 60 of 100 is 10 points, not the 9.999...97 that floats give."""
    success_gain = arm.successes - base.successes
    must_gain = arm.must_fraction - base.must_fraction
    known = arm.sessions > arm.tokens_unknown and base.sessions > base.tokens_unknown
    token_ratio = arm.tokens_mean / base.tokens_mean if known and base.tokens_mean else float("inf")
    quality = success_gain >= 2 or (_share(arm) - _share(base) >= Fraction(1, 10) and success_gain >= 0)
    cost = token_ratio <= MAX_TOKEN_RATIO + _EPS
    why = (f"successes {base.successes} -> {arm.successes} of {arm.sessions} ({success_gain:+d}); must-haves "
           f"{base.must_fraction:.0%} -> {arm.must_fraction:.0%} ({must_gain * 100:+.0f} points); "
           f"tokens x{token_ratio:.2f}")
    if arm.tokens_unknown or base.tokens_unknown:
        why += (f" (no usage recorded for {arm.tokens_unknown} arm and {base.tokens_unknown} baseline "
                f"session(s): left out of the token means)")
    return Adoption(quality and cost, success_gain, must_gain, token_ratio, quality, cost, why)


def _counted(sessions: list[dict]) -> list[dict]:
    return [s for s in sessions if s.get("state", "scored") in COUNTED]


def _tokens_known(s: dict) -> bool:
    """Whether a session's tokens were recorded: always for a scored session; for a failed one only when its
    usage says more than zero (a figure never given is null, and an old zero default means the same)."""
    return s.get("state", "scored") != FAILED or bool(s["cost"]["tokens"])


def arm_stats(sessions: list[dict], tasks: set[str]) -> ArmStats:
    """The sessions of `tasks` that are scored or failed (a failed one is an unsuccessful session that met
    nothing; an unscored one is left out), so an arm is always compared with the baseline's sessions on the same
    tasks."""
    mine = [s for s in _counted(sessions) if s["task"] in tasks]
    tokens = [s["cost"]["tokens"] for s in mine if _tokens_known(s)]
    return ArmStats(len(mine), sum(1 for s in mine if s["success"]), sum(s["must_haves"]["met"] for s in mine),
                    sum(s["must_haves"]["total"] for s in mine), sum(tokens) / len(tokens) if tokens else 0.0,
                    len(mine) - len(tokens))


def stack(combined: Adoption, singles: dict[str, Adoption], single_stats: dict[str, ArmStats]) -> list[str]:
    """Which improvements ship (Decision 20). The winners are the singles that ship. If the combined arm also
    ships against the baseline, all of them do; otherwise only the best winner: the most successes, then the
    higher must-have fraction, then the lower token ratio, then the name. The others are not stacking."""
    winners = [name for name, decision in singles.items() if decision.ships]
    if not winners or combined.ships:
        return winners
    best = min(winners, key=lambda n: (-single_stats[n].successes, -_share(single_stats[n]),
                                       singles[n].token_ratio, n))
    return [best]


# -- the worst tasks and the headline ---------------------------------------------------------------------

def worst_tasks(sessions: list[dict], n: int = 6) -> list[str]:
    """The `n` held-out, fresh, m2e or modification tasks that did worst (Decision 18): per task, the must-haves met
    over the must-haves total, pooled over its attempts (a failed session meets none); ascending. Ties go to
    modification tasks, then to fewer successes, then to the task key."""
    pooled: dict[str, list] = {}
    for s in _counted(sessions):
        if s["set"] not in HEADLINE_SETS:
            continue
        row = pooled.setdefault(s["task"], [0, 0, 0, s["set"]])
        row[0] += s["must_haves"]["met"]
        row[1] += s["must_haves"]["total"]
        row[2] += bool(s["success"])

    def order(task: str):
        met, total, successes, set_ = pooled[task]
        return (Fraction(met, total) if total else Fraction(1), set_ != "modification", successes, task)

    return sorted(pooled, key=order)[:n]


def headline(sessions: list[dict]) -> dict:
    """The spec §1 headline: `(S_h + S_f + S_e + 2 S_m) / (N_h + N_f + N_e + 2 N_m)` over held-out (h), fresh (f,
    Decision 37), m2e (e, M2e's held-out set) and modification (m) sessions, fresh and m2e counted once, as
    held-out; a failed session counts as one that did not succeed. Each set's count is reported on its own
    (`held_out`, `fresh`, `m2e`, `modification`)."""
    counts = {}
    for name in HEADLINE_SETS:
        mine = [s for s in _counted(sessions) if s["set"] == name]
        counts[name] = {"successes": sum(1 for s in mine if s["success"]), "sessions": len(mine)}
    once = [counts["held-out"]] + [counts[name] for name in _ONCE_SETS]
    mod = counts["modification"]
    numerator = sum(c["successes"] for c in once) + 2 * mod["successes"]
    denominator = sum(c["sessions"] for c in once) + 2 * mod["sessions"]
    return {"rate": numerator / denominator if denominator else None, "numerator": numerator,
            "denominator": denominator, "held_out": counts["held-out"],
            **{name: counts[name] for name in _ONCE_SETS}, "modification": mod}


# -- noise (Decision 19) ----------------------------------------------------------------------------------

def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    """Two-sided p of the 2x2 table [[a, b], [c, d]]: the summed probability of every table with the same
    margins that is no likelier than this one."""
    n1, n2, k = a + b, c + d, a + c

    def p(x: int) -> float:
        return comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)

    seen = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1) if p(x) <= seen * (1 + 1e-9)))


def _percentiles(values: list[float], level: float) -> tuple[float, float]:
    values = sorted(values)
    alpha = (1 - level) / 2
    return values[int(alpha * len(values))], values[min(len(values) - 1, int((1 - alpha) * len(values)))]


def bootstrap_interval(arm: list[float], base: list[float], *, seed: str, draws: int = 2000,
                       level: float = 0.9) -> tuple[float, float]:
    """The `level` interval of the difference in means (arm minus baseline) over `draws` resamples of each
    group's sessions, seeded so a report can be made again."""
    if not arm or not base:
        raise ValueError("a bootstrap needs at least one value on each side")
    rng = random.Random(seed)
    diffs = [statistics.fmean(rng.choices(arm, k=len(arm))) - statistics.fmean(rng.choices(base, k=len(base)))
             for _ in range(draws)]
    return _percentiles(diffs, level)


def _bootstrap_mean(sample: list[float], *, seed: str, draws: int = 2000, level: float = 0.9
                    ) -> tuple[float, float]:
    rng = random.Random(seed)
    return _percentiles([statistics.fmean(rng.choices(sample, k=len(sample))) for _ in range(draws)], level)


def _must_share(s: dict) -> float:
    total = s["must_haves"]["total"]
    return s["must_haves"]["met"] / total if total else 0.0


def noise_for(arm_sessions: list[dict], base_sessions: list[dict], *, arm_run: str, base_run: str) -> dict:
    """Each difference between an arm's sessions and the baseline's on the same tasks, and whether it is inside
    the noise: successes by Fisher's exact test (inside at p >= 0.05); the per-session must-have share and the
    tokens by a 90% bootstrap interval of the difference (inside when it holds 0)."""
    arm_sessions, base_sessions = _counted(arm_sessions), _counted(base_sessions)
    if not arm_sessions or not base_sessions:
        raise HarnessError(f"{arm_run} against {base_run}: nothing to compare (the arm has {len(arm_sessions)} "
                           f"sessions, the baseline {len(base_sessions)} on its tasks)")
    won = sum(1 for s in arm_sessions if s["success"])
    base_won = sum(1 for s in base_sessions if s["success"])
    p = fisher_exact(won, len(arm_sessions) - won, base_won, len(base_sessions) - base_won)
    out = {"successes": {"arm": won, "arm_sessions": len(arm_sessions), "base": base_won,
                         "base_sessions": len(base_sessions), "difference": won - base_won, "p": p,
                         "inside": p >= 0.05}}
    for name, pick in (("must_haves", _must_share), ("tokens", lambda s: float(s["cost"]["tokens"]))):
        arm_rows, base_rows = arm_sessions, base_sessions
        if name == "tokens":  # a failed session with no recorded usage has no tokens to compare
            arm_rows = [s for s in arm_sessions if _tokens_known(s)]
            base_rows = [s for s in base_sessions if _tokens_known(s)]
        unknown = {"arm_unknown": len(arm_sessions) - len(arm_rows),
                   "base_unknown": len(base_sessions) - len(base_rows)}
        if not arm_rows or not base_rows:
            out[name] = {"arm": None, "base": None, "difference": None, "interval": None, "inside": None, **unknown}
            continue
        arm_values, base_values = [pick(s) for s in arm_rows], [pick(s) for s in base_rows]
        low, high = bootstrap_interval(arm_values, base_values, seed=f"{arm_run}:{base_run}:{name}")
        arm_mean, base_mean = statistics.fmean(arm_values), statistics.fmean(base_values)
        out[name] = {"arm": arm_mean, "base": base_mean, "difference": arm_mean - base_mean,
                     "interval": [low, high], "inside": low <= 0 <= high, **unknown}
    return out


def _side(inside: bool) -> str:
    return "inside the noise" if inside else "outside the noise"


def _p_text(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}" if p < 0.01 else f"p = {p:.2f}"


def _tokens_sentence(t: dict) -> str:
    left_out = ""
    if t.get("arm_unknown") or t.get("base_unknown"):
        left_out = (f" ({t['arm_unknown']} arm and {t['base_unknown']} baseline session(s) have no recorded usage "
                    f"and are left out)")
    if t["interval"] is None:
        return f"- Tokens per session: not compared, no recorded usage on one side{left_out}."
    return (f"- Tokens per session: {t['arm']:.0f} against {t['base']:.0f} ({t['difference']:+.0f}; 90% interval for "
            f"the difference {t['interval'][0]:+.0f} to {t['interval'][1]:+.0f}): {_side(t['inside'])}{left_out}.")


def noise_sentences(noise: dict) -> list[str]:
    """One plain sentence for each difference, saying which side of the noise it is on."""
    s, m, t = noise["successes"], noise["must_haves"], noise["tokens"]
    return [
        f"- Successes: {s['arm']} of {s['arm_sessions']} against {s['base']} of {s['base_sessions']} "
        f"(Fisher's exact {_p_text(s['p'])}): {_side(s['inside'])}.",
        f"- Must-haves met: {m['arm']:.0%} against {m['base']:.0%} per session ({m['difference'] * 100:+.0f} points; "
        f"90% interval for the difference {m['interval'][0] * 100:+.0f} to {m['interval'][1] * 100:+.0f} points): "
        f"{_side(m['inside'])}.",
        _tokens_sentence(t),
    ]


# -- results.json -----------------------------------------------------------------------------------------

def _load(path: Path, what: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as error:
        raise HarnessError(f"{path}: cannot read {what} ({error.strerror})") from None
    except ValueError as error:
        raise HarnessError(f"{path}: {what} is not JSON ({error})") from None


def _find(key: str, task_root: Path):
    try:
        return find_task(key, task_root)
    except TaskError as error:
        raise HarnessError(str(error)) from None


def _failed_record(entry: SessionEntry, rd: Path, task_root: Path) -> dict:
    """A failed session: unsuccessful, met nothing (of the task's must-haves and keeps), its cost from the
    `usage.json` the collection wrote. Nothing else of it is read: its other files, if any, are stale."""
    task = _find(entry.task, task_root)
    usage = _load(session_dir(rd, entry.id) / "usage.json", "usage.json")
    return {"session": entry.id, "task": task.key, "set": task.set, "attempt": entry.attempt, "state": FAILED,
            "failure": entry.failure or (usage.get("failure") if isinstance(usage, dict) else None),
            "gates": None, "success": False,
            "must_haves": {"met": 0, "total": len(task.must_haves) + len(task.keeps), "fraction": 0.0},
            "check_items": None, "iterations": None, "regressions": None, "edits": None, "regression_rate": None,
            "cost": metrics.cost(entry, usage, allow_null=True), "calibration": None, "attribution": [],
            "check_quality": None, "trace": None,
            # the card measures: the task's cards, and nothing measured (it followed none, fixed none)
            "cards_applicable": list(task.cards), "cards_followed": None, "follows_failed_last": None,
            "follows_failed_seen": None, "follows_fixed": None}


def _scored_record(entry: SessionEntry, rd: Path, task_root: Path, table: dict) -> dict:
    unresolved = scoring.unresolved(rd, entry)
    if unresolved:
        raise HarnessError(f"session {entry.id} is scored but has unresolved items ({', '.join(unresolved)}): "
                           f"they need a recheck or a ruling before it can be measured")
    task = _find(entry.task, task_root)
    sdir = session_dir(rd, entry.id)
    final = scoring.final_items(rd, entry)
    log = read_trace(sdir / "trace.jsonl")
    report = sdir / "report.md"
    return metrics.session_metrics(
        entry, task, _load(sdir / "gates.json", "gates.json"), final, log.records,
        report.read_text(encoding="utf-8", errors="replace") if report.is_file() else "",
        _load(sdir / "usage.json", "usage.json"), table, bad_lines=log.bad_lines)


def _mean(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def _task_rows(sessions: list[dict]) -> dict[str, dict]:
    out = {}
    for key in dict.fromkeys(s["task"] for s in sessions):
        mine = [s for s in sessions if s["task"] == key]
        measured = [s["check_quality"] for s in mine if s["check_quality"]]
        quality = [q for q in measured if not q.get("failed")]  # a failed measurement counts no checks
        failed = len(measured) - len(quality)
        pooled = None
        if measured:
            tested = sum(q["tested"] for q in quality)
            never = sum(q["never_fail"] for q in quality)
            pooled = {"checks": sum(q["checks"] for q in quality), "tested": tested, "never_fail": never,
                      "share": round(never / tested, 3) if tested else None}
            if failed:
                pooled["failed"] = failed
        out[key] = {"sessions": len(mine), "successes": sum(1 for s in mine if s["success"]),
                    "must_met": sum(s["must_haves"]["met"] for s in mine),
                    "must_total": sum(s["must_haves"]["total"] for s in mine),
                    "iterations_mean": _mean([s["iterations"] for s in mine]),
                    "regression_rate_mean": _mean([s["regression_rate"] for s in mine]),
                    "tokens_mean": _mean([s["cost"]["tokens"] for s in mine if _tokens_known(s)]),
                    "tokens_unknown": sum(1 for s in mine if not _tokens_known(s)), "check_quality": pooled}
    return out


def _agreement(manifest: Manifest, rd: Path) -> dict:
    """Task 3's agreement over the double-scored sessions that are `scored` (a session in any other state has
    stale or incomplete verdicts and is not read)."""
    scored = dataclasses.replace(manifest, sessions=[e for e in manifest.sessions if e.state == "scored"])
    pairs = scoring.double_scored(scored, rd)
    found = scoring.agreement(pairs)
    return {"passes": found.passes, "failing": found.failing(), "overall": list(found.overall),
            "kinds": {k: list(v) for k, v in found.kinds.items()},
            "items": {k: list(v) for k, v in found.items.items()}, "double_scored": len(pairs),
            "accepted": read_acceptance(rd)}


ACCEPTANCE = "agreement-accepted.json"


def read_acceptance(run_dir: Path) -> dict | None:
    """The user's recorded acceptance of a failed agreement (`accept-agreement`), or None."""
    path = Path(run_dir) / ACCEPTANCE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise HarnessError(f"{path}: not JSON ({error})") from None


def accept_agreement(results: dict, run_dir: Path, reason: str) -> Path:
    """Record that the user accepts this run's failed agreement as it stands (its failing items and figures), with
    their reason. The acceptance holds only while the failing items are the same: a re-score that changes them
    voids it. Refused when the agreement passes or nothing was compared."""
    ag = results["agreement"]
    if ag["passes"]:
        raise HarnessError(f"{results['run']}: the agreement passes; there is nothing to accept")
    if not ag["double_scored"]:
        raise HarnessError(f"{results['run']}: nothing was compared (no double-scored session is scored)")
    if not reason.strip():
        raise HarnessError("an acceptance needs the user's reason")
    path = Path(run_dir) / ACCEPTANCE
    write_text(path, json.dumps({"failing": ag["failing"], "overall": ag["overall"], "kinds": ag["kinds"],
                                 "reason": reason.strip()}, indent=2) + "\n")
    return path


def results_for(manifest: Manifest, run_dir: Path, *, task_root: Path = TASKS_DIR) -> dict:
    """The run's `results.json` (`"results": 1`): its identity, every scored or failed session's record, per-task
    figures, the headline and the agreement. Sessions in other states are listed as unscored and left out of every
    figure. A scored session with an unresolved item is refused (`HarnessError`)."""
    rd = Path(run_dir)
    table = metrics.load_signals()
    sessions, unscored = [], []
    for entry in manifest.sessions:
        if entry.state == FAILED:
            sessions.append(_failed_record(entry, rd, task_root))
        elif entry.state == "scored":
            sessions.append(_scored_record(entry, rd, task_root, table))
        else:
            unscored.append(entry.id)
    return {"results": RESULTS_FORMAT, "run": manifest.run, "arm": manifest.arm, "commit": manifest.commit,
            "agent_model": manifest.agent_model, "scorer_model": manifest.scorer_model, "sets": manifest.sets,
            "sessions": sessions, "tasks": _task_rows(sessions), "headline": headline(sessions),
            "agreement": _agreement(manifest, rd),
            "scored": sum(1 for s in sessions if s["state"] == "scored"),
            "failed": sum(1 for s in sessions if s["state"] == FAILED),
            "unscored": len(unscored), "unscored_sessions": unscored,
            "reruns": [{"session": e.id, **{k: h.get(k) for k in ("attempt", "kind", "cause", "reason", "calls")}}
                       for e in manifest.sessions for h in e.history]}


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_results(run_dir: Path, results: dict) -> Path:
    path = Path(run_dir) / "results.json"
    write_text(path, json.dumps(results, indent=2, allow_nan=False) + "\n")
    return path


# -- agreement before arms --------------------------------------------------------------------------------

def _agreement_problem(results: dict) -> str | None:
    """Why the run's scorer agreement does not stand, or None when it passes."""
    ag = results["agreement"]
    if ag["passes"]:
        return None
    if not ag["double_scored"]:
        return "nothing was compared: no double-scored session is scored"
    accepted = ag.get("accepted")
    if accepted and accepted.get("failing") == ag["failing"]:
        return None
    stale = " (an acceptance is recorded for other failing items: accept again)" if accepted else ""
    return f"short of 80% on {', '.join(ag['failing'])}{stale}"


def agreement_accepted(results: dict) -> bool:
    """The agreement failed and the user accepted it as it stands."""
    ag = results["agreement"]
    return not ag["passes"] and bool(ag["double_scored"]) and _agreement_problem(results) is None


def require_baseline_ready(results: dict, doing: str) -> None:
    """Refuse unless the baseline's agreement passed (spec §4.3, §8.3) and every one of its sessions is scored
    or failed: an arm run is planned from the baseline's figures, so they must be final."""
    problem = _agreement_problem(results)
    if problem:
        raise HarnessError(f"{results['run']}: cannot {doing}: the scorer agreement did not pass ({problem}); "
                           f"spec §8.3 needs at least 80% per item on the double-scored sample before any arm "
                           f"runs: fix the scorer brief and re-score the sample first")
    if results["unscored"]:
        raise HarnessError(f"{results['run']}: cannot {doing}: {results['unscored']} session(s) not yet scored "
                           f"({', '.join(results['unscored_sessions'])}); the baseline must be complete")


def select_worst(results: dict, n: int = 6) -> list[str]:
    """The baseline's `n` worst tasks (spec §7.2), refusing a run that is not the baseline, one without
    agreement and one with unscored sessions."""
    if results["arm"] != "baseline":
        raise HarnessError(f"{results['run']}: the worst tasks are the baseline's (spec §7.2); this is the "
                           f"{results['arm']} arm")
    require_baseline_ready(results, "select the worst tasks")
    return worst_tasks(results["sessions"], n)


def arm_task_note(arm_tasks: set[str], base_sessions: list[dict]) -> str | None:
    """A note when an arm's tasks are not the baseline's worst (`len(arm_tasks)` of them), else None."""
    worst = worst_tasks(base_sessions, len(arm_tasks))
    if set(worst) == set(arm_tasks):
        return None
    return (f"the arm's tasks are not the baseline's {len(arm_tasks)} worst (spec §7.2): the worst are "
            f"{', '.join(sorted(worst))}; the arm lacks {', '.join(sorted(set(worst) - arm_tasks)) or 'none'} "
            f"and adds {', '.join(sorted(arm_tasks - set(worst))) or 'none'}")


# -- the cards (M2e spec §7.4) ----------------------------------------------------------------------------

def _must_pool(rows: list[dict]) -> dict:
    met, total = sum(s["must_haves"]["met"] for s in rows), sum(s["must_haves"]["total"] for s in rows)
    return {"sessions": len(rows), "met": met, "total": total, "fraction": met / total if total else None}


def card_figures(sessions: list[dict]) -> dict:
    """The card figures of a run's scored and failed sessions (M2e spec §7.4), from the per-session card measures
    (`metrics.card_measures`). A session is on a carded task when its `cards_applicable` is not empty.
    `carded` and `uncarded`: the must-haves met pooled over each kind's sessions. `follow`: of the sessions on a
    carded task, those whose final build follows at least one of the task's cards (a failed session follows none).
    `fix`: the card-rule failures seen in the traces that pass in the final build, over all those seen. A rate with
    nothing under it is None. A record without the card keys (a results.json from before them) reads as an
    uncarded session that saw nothing, so a baseline never fails here."""
    rows = _counted(sessions)
    carded = [s for s in rows if s.get("cards_applicable")]
    uncarded = [s for s in rows if not s.get("cards_applicable")]
    followed = sum(1 for s in carded if set(s.get("cards_followed") or ()) & set(s["cards_applicable"]))
    seen = sum(len(s.get("follows_failed_seen") or ()) for s in rows)
    fixed = sum(len(s.get("follows_fixed") or ()) for s in rows)
    return {"carded": _must_pool(carded), "uncarded": _must_pool(uncarded),
            "follow": {"followed": followed, "sessions": len(carded),
                       "rate": followed / len(carded) if carded else None},
            "fix": {"fixed": fixed, "seen": seen, "rate": fixed / seen if seen else None}}


def _carded(figures: dict) -> bool:
    return bool(figures["carded"]["sessions"])


def _pool_text(pool: dict) -> str:
    if not pool["sessions"]:
        return "n/a (no session)"
    return f"{_pct(pool['fraction'])} ({pool['met']} of {pool['total']}, {_plural(pool['sessions'], 'session')})"


def card_lines(arm_run: str, base_run: str, cards: dict) -> list[str]:
    """The report's lines for the spec §7.4 figures, arm then baseline; none when neither side has a session on a
    carded task (a 1e run: nothing to say)."""
    arm_, base_ = cards["arm"], cards["base"]
    if not (_carded(arm_) or _carded(base_)):
        return []

    def follow(f: dict) -> str:
        if not f["sessions"]:
            return "n/a (no session on a carded task)"
        return f"{f['followed']} of {f['sessions']} ({_pct(f['rate'])})"

    def fix(f: dict) -> str:
        return f"{f['fixed']} of {f['seen']} ({_pct(f['rate'])})" if f["seen"] else "n/a (none seen)"

    return ["", "### Cards", "",
            "M2e spec §7.4, on the arm's tasks; a task is carded when its `task.toml` names the cards that apply.", "",
            f"- Must-haves met on carded tasks against uncarded: {arm_run} {_pool_text(arm_['carded'])} against "
            f"{_pool_text(arm_['uncarded'])}; {base_run} {_pool_text(base_['carded'])} against "
            f"{_pool_text(base_['uncarded'])}.",
            f"- Follow rate (sessions on a carded task whose final build follows at least one of its cards): "
            f"{arm_run} {follow(arm_['follow'])}; {base_run} {follow(base_['follow'])}.",
            f"- Fix rate (`follows-rule` failures seen in the trace that pass in the final build): {arm_run} "
            f"{fix(arm_['fix'])}; {base_run} {fix(base_['fix'])}."]


# -- an arm against the baseline --------------------------------------------------------------------------

def compare(results: dict, against: dict) -> dict:
    """An arm run's results against the baseline's, on the arm's own tasks: the tasks, both `ArmStats`, the
    `Adoption`, the noise for each difference, the card figures of each side (`card_figures`), and the `warnings`
    and `notes` the report must say. `against`
    must be a run of the baseline arm, as `select_worst` and `freeze` require."""
    if against["arm"] != "baseline":
        raise HarnessError(f"{results['run']} against {against['run']}: {against['run']} is not a baseline run "
                           f"(its arm is {against['arm']!r}); an arm is judged against the baseline (spec §7)")
    arm_sessions = _counted(results["sessions"])
    tasks = {s["task"] for s in arm_sessions}
    base_sessions = [s for s in _counted(against["sessions"]) if s["task"] in tasks]
    missing = sorted(tasks - {s["task"] for s in base_sessions})
    if not tasks or missing:
        raise HarnessError(f"{results['run']} against {against['run']}: the baseline has no scored session on "
                           f"{', '.join(missing) or 'any task of the arm (the arm has none)'}")
    arm, base = arm_stats(arm_sessions, tasks), arm_stats(base_sessions, tasks)
    warnings, notes = [], []
    problem = _agreement_problem(against)
    if problem:
        warnings.append(f"WARNING: the baseline's scorer agreement did not pass ({problem}): no arm may run from "
                        f"it (spec §8.3), so nothing below stands until the scorer is fixed and the sample "
                        f"re-scored")
    if against["unscored"]:
        warnings.append(f"WARNING: the baseline has {against['unscored']} session(s) not yet scored "
                        f"({', '.join(against['unscored_sessions'])}): its figures are not final")
    if _agreement_problem(results):
        notes.append(f"this arm run's own scorer agreement did not pass ({_agreement_problem(results)}); it is "
                     f"reported, not re-scored")
    if results["unscored"]:
        notes.append(f"{results['unscored']} session(s) of this arm are not yet scored and are left out")
    if arm.sessions != base.sessions:
        notes.append(f"the arm has {arm.sessions} sessions, the baseline {base.sessions} on the same tasks; "
                     f"successes are compared as counts")
    note = arm_task_note(tasks, against["sessions"])
    if note:
        notes.append(note)
    for name, rows in (("arm", arm_sessions), ("baseline", base_sessions)):
        silent = [s["session"] for s in rows if not _tokens_known(s)]
        if silent:
            notes.append(f"{len(silent)} failed {name} session(s) have no recorded usage ({', '.join(silent)}) and "
                         f"are left out of the token means")
    reasons = [w.removeprefix("WARNING: ") for w in warnings]
    return {"tasks": sorted(tasks), "arm_stats": arm, "base_stats": base, "decision": adopt(arm, base),
            "noise": noise_for(arm_sessions, base_sessions, arm_run=results["run"], base_run=against["run"]),
            "cards": {"arm": card_figures(arm_sessions), "base": card_figures(base_sessions)},
            "warnings": warnings, "notes": notes,
            # a result that rests on a baseline that is not final or not trusted is provisional: it never ships
            "provisional": bool(warnings), "provisional_reason": "; ".join(reasons) or None}


def _finite(value):
    return value if not isinstance(value, float) or isfinite(value) else None


def adoption_record(results: dict, against: dict, *, found: dict | None = None) -> dict:
    """`adoption.json` (`"adoption": 1`): what `report --against` decides, with everything it decides from.
    When the baseline's agreement failed or its figures are not final the record is `provisional` and
    `decision.ships` is false (`decision.computed_ships` keeps what the rule alone said), so a reader of
    `ships` never sees a ship the baseline cannot back."""
    found = found if found is not None else compare(results, against)
    decision = {k: _finite(v) for k, v in dataclasses.asdict(found["decision"]).items()}
    decision["computed_ships"] = decision["ships"]
    if found["provisional"]:
        decision["ships"] = False
        decision["why"] = f"provisional, not shipped ({found['provisional_reason']}); the rule alone: {decision['why']}"
    return {"adoption": ADOPTION_FORMAT, "arm": results["run"], "baseline": against["run"], "tasks": found["tasks"],
            "arm_stats": dataclasses.asdict(found["arm_stats"]),
            "base_stats": dataclasses.asdict(found["base_stats"]),
            "decision": decision, "provisional": found["provisional"],
            "provisional_reason": found["provisional_reason"], "noise": found["noise"], "cards": found["cards"],
            "agreement": {"baseline": against["agreement"]["passes"], "arm": results["agreement"]["passes"]},
            "warnings": found["warnings"], "notes": found["notes"]}


def write_adoption(run_dir: Path, record: dict) -> Path:
    path = Path(run_dir) / "adoption.json"
    write_text(path, json.dumps(record, indent=2, allow_nan=False) + "\n")
    return path


# -- REPORT.md --------------------------------------------------------------------------------------------

def _pct(value) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def _num(value, digits: int = 0) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _quality_cell(q: dict | None) -> str:
    if q is None:
        return "n/a"
    failed = q.get("failed", 0)
    if failed and not q["checks"] and not q["tested"]:
        return f"measurement failed ({failed})"
    cell = f"{q['never_fail']}/{q['tested']} never fail ({_pct(q['share'])})"
    return cell + (f"; {_plural(failed, 'measurement')} failed" if failed else "")


def _agreement_lines(results: dict) -> list[str]:
    ag = results["agreement"]
    if ag["passes"]:
        agreed, total = ag["overall"]
        must, check = ag["kinds"]["must"], ag["kinds"]["check"]
        return [f"Agreement: passes. {agreed} of {total} verdicts agree ({agreed / total:.0%}) over "
                f"{_plural(ag['double_scored'], 'double-scored session')}; must-haves and keeps {must[0]} of "
                f"{must[1]}, Check items {check[0]} of {check[1]}."]
    if agreement_accepted(results):
        agreed, total = ag["overall"]
        return [f"Agreement: does not pass, ACCEPTED by the user. {agreed} of {total} verdicts agree "
                f"({agreed / total:.0%}); short of 80% on {', '.join(ag['failing'])}.",
                f"The user's reason: {ag['accepted']['reason']}"]
    if results["arm"] == "baseline":
        then = ("No arm may run from this baseline until the scorer brief is fixed and the sample re-scored "
                "(spec §8.3: at least 80% per item, per kind and overall).")
    else:
        then = "An arm run's agreement is reported, not re-scored (the scorer brief was fixed before any arm ran)."
    return [f"Agreement: DOES NOT PASS ({_agreement_problem(results)}).", then]


def _spread_lines(results: dict) -> list[str]:
    sessions = _counted(results["sessions"])
    if not sessions:
        return ["There are no scored sessions yet, so there is nothing to measure."]
    wins = [1.0 if s["success"] else 0.0 for s in sessions]
    shares = [_must_share(s) for s in sessions]
    low, high = _bootstrap_mean(wins, seed=f"{results['run']}:spread:successes")
    mlow, mhigh = _bootstrap_mean(shares, seed=f"{results['run']}:spread:must_haves")
    return [f"This report compares nothing, so no difference is inside or outside the noise. How far this run "
            f"alone could be off by chance, from resampling its {len(sessions)} sessions (90% interval): success "
            f"rate {statistics.fmean(wins):.0%} ({low:.0%} to {high:.0%}); must-haves met per session "
            f"{statistics.fmean(shares):.0%} ({mlow:.0%} to {mhigh:.0%}). A difference between two runs smaller "
            f"than that is inside the noise; `report --against` tests each one."]


def _against_lines(results: dict, against: dict, found: dict) -> list[str]:
    arm_, base_ = found["arm_stats"], found["base_stats"]
    out = [f"## Against {against['run']}", "", f"Tasks: {', '.join(found['tasks'])}"]
    out += [f"Note: {note}." for note in found["notes"]]
    out += ["", "| Arm | Sessions | Successes | Must-haves | Tokens per session |", "|---|---|---|---|---|"]
    for name, stats in ((results["run"], arm_), (against["run"], base_)):
        out.append(f"| {name} | {stats.sessions} | {stats.successes} | {stats.must_met}/{stats.must_total} "
                   f"({_pct(stats.must_fraction)}) | {stats.tokens_mean:.0f} |")
    decision = found["decision"]
    if found["provisional"]:
        line = (f"Adoption: PROVISIONAL, does not ship ({found['provisional_reason']}); the rule alone would say: "
                f"{'ships' if decision.ships else 'does not ship'} ({decision.why}).")
    else:
        line = f"Adoption: {'ships' if decision.ships else 'does not ship'} ({decision.why})."
    out += ["", line,
            "The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no "
            "drop in successes; and mean tokens per session up by no more than 50%.", "",
            "Each difference, and which side of the noise it is on:"]
    return out + noise_sentences(found["noise"]) + card_lines(results["run"], against["run"], found["cards"])


def report_text(results: dict, against: dict | None = None, *, found: dict | None = None) -> str:
    """`REPORT.md`: the run's identity, headline, agreement, per-task table, gate failures, misses, attribution,
    calibration, noise, and with `against` (the baseline's results) the arm's comparison and adoption."""
    sessions = results["sessions"]
    if found is None and against is not None:
        found = compare(results, against)
    scored = [s for s in sessions if s["state"] == "scored"]
    out = [f"# Run {results['run']}", ""]
    for warning in (found["warnings"] if found else []):
        out += [warning, ""]
    out += [f"- Arm: {results['arm']}", f"- Commit: {results['commit']}",
            f"- Models: agent {results['agent_model']}, scorer {results['scorer_model']}",
            f"- Sessions: {len(sessions) + results['unscored']} ({results['scored']} scored, {results['failed']} "
            f"failed, {results['unscored']} not yet scored)",
            f"- Retries: {sum(1 for r in results.get('reruns', ()) if r['kind'] == 'retry')} (a failed session is "
            f"run again at most once, for an infrastructure cause only)", ""]
    if results["unscored"]:
        out += [f"{_plural(results['unscored'], 'session')} not yet scored, left out of every figure: "
                f"{', '.join(results['unscored_sessions'])}.", ""]
    failed = [s for s in sessions if s["state"] == FAILED]
    if failed:
        out += [f"{_plural(len(failed), 'session')} failed (counted as unsuccessful in every figure, never read "
                f"for verdicts):"]
        out += [f"- {s['session']}: {s['failure']}" + ("" if _tokens_known(s) else
                " (NO USAGE RECORDED: zero or unknown tokens, left out of the token figures)") for s in failed]
        out += [""]
    if results.get("reruns"):
        out += ["Kept attempts (the first attempt's files are under `sessions/<id>/attempts/<n>/`):"]
        out += [f"- {r['session']} attempt {r['attempt']}: {r['kind']}"
                + (f", cause {r['cause']}" if r["cause"] else "") + (f": {r['reason']}" if r["reason"] else "")
                + f" ({r['calls']} aicad call(s) in its trace)" for r in results["reruns"]] + [""]

    h = results["headline"]
    out += ["## Headline", ""]
    # a results.json from before Decision 37 (or M2e) has no fresh (or m2e) count
    once = [("held-out", h["held_out"])] + [(name, h[name]) for name in _ONCE_SETS
                                            if (h.get(name) or {}).get("sessions")]
    if h["rate"] is None:
        out += [f"No held-out, {', '.join(_ONCE_SETS)} or modification session is scored yet."]
    else:
        mod = h["modification"]
        out += [f"Success rate on {', '.join(name for name, _ in once)} and modification sessions, modification "
                f"counted twice: **{h['rate']:.0%}** (({' + '.join(str(c['successes']) for _, c in once)} + 2 x "
                f"{mod['successes']}) / ({' + '.join(str(c['sessions']) for _, c in once)} + 2 x "
                f"{mod['sessions']})). A session succeeds when its gates pass, every must-have and keep is met and "
                f"every applicable Check item holds."]
    out += ["", "## Agreement", ""] + _agreement_lines(results) + [""]

    out += ["## Tasks", "",
            "| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |",
            "|---|---|---|---|---|---|---|---|"]
    for key, t in results["tasks"].items():
        share = t["must_met"] / t["must_total"] if t["must_total"] else None
        out.append(f"| {key} | {t['sessions']} | {t['successes']} | {t['must_met']}/{t['must_total']} "
                   f"({_pct(share)}) | {_num(t['iterations_mean'], 1)} | {_pct(t['regression_rate_mean'])} | "
                   f"{_num(t['tokens_mean'])} | {_quality_cell(t['check_quality'])} |")
    out += ["", "## Gates", ""]
    broken = [(s["session"], [n for n in ("build", "test", "export", "determinism") if not s["gates"][n]])
              for s in scored if not s["gates"]["passed"]]
    out += [f"- {session}: {', '.join(names) or 'a gate'} failed" for session, names in broken] or [
        "No gate failed in a scored session."]
    out += [f"- {s['session']}: the check-quality measurement failed: {s['check_quality']['failed']}"
            for s in scored if (s["check_quality"] or {}).get("failed")]

    misses = [(s["session"], row) for s in scored for row in s["attribution"]]
    by_class = {c: sum(1 for _, r in misses if r["class"] == c) for c in CLASSES}
    out += ["", "## Misses", ""]
    if misses:
        counts = sorted((c for c in by_class if by_class[c]), key=lambda c: (-by_class[c], CLASSES.index(c)))
        out += [f"Items judged no in scored sessions, by class: {', '.join(f'{c} {by_class[c]}' for c in counts)}."]
        for s in scored:
            if s["attribution"]:
                out.append(f"- {s['session']}: " + ", ".join(f"{r['item']} ({r['class']})" for r in s["attribution"]))
    else:
        out += ["No item was judged no."]

    tally = {k: sum(1 for _, r in misses if r["signal"] == k) for k in ("none", "ignored", "acted")}
    out += ["", "## Attribution", "",
            f"Of {len(misses)} {'miss' if len(misses) == 1 else 'misses'}: "
            + ", ".join(f"{k} {v}" for k, v in tally.items()) + ".",
            "- none: nothing in the trace pointed at it (a feedback gap).",
            "- ignored: something pointed at it and the agent did not fix it.",
            "- acted: something pointed at it and the agent edited it away."]
    never_read = sum(1 for _, r in misses if r["skill_read"] is False)
    skilled = sum(1 for _, r in misses if r["skill_read"] is not None)
    if skilled:
        out += [f"The skill behind the miss was listed and never read in {never_read} of {skilled} misses that "
                f"name one."]
    gaps = [(s, r) for s, r in misses if r["signal"] == "none"]
    if gaps:
        out += ["", "Feedback gaps named:"]
        out += [f"- {s} {r['item']} ({r['class']}): {r['gap'] or 'no gap recorded'}" for s, r in gaps]

    claimed = sum(s["calibration"]["claimed_holds"] for s in scored)
    agreed = sum(s["calibration"]["agreed"] for s in scored)
    claims = {k: sum(1 for s in scored if s["calibration"]["claimed_conventional"] == k)
              for k in ("yes", "partially", "no")}
    out += ["", "## Calibration", "",
            f"Check items the agents marked holds that the scorer judged yes or no: {claimed}; the scorer agreed "
            f"with {agreed} of {claimed} (precision {_pct(agreed / claimed if claimed else None)}).",
            "Agents' claims to match the conventional design: " + ", ".join(f"{k} {v}" for k, v in claims.items())
            + f", not stated {len(scored) - sum(claims.values())}.", "", "## Noise", ""]

    if found is None:
        out += _spread_lines(results)
    else:
        out += ["Each difference is against the baseline, on the arm's tasks, below.", ""]
        out += _against_lines(results, against, found)
    return "\n".join(out) + "\n"


# -- the bar ----------------------------------------------------------------------------------------------

def freeze(results: dict, name: str, bars: Path = BARS) -> Path:
    """Write `<bars>/<name>.json`, the bar M3a's breaking change must not regress (spec §7.4): the baseline's
    tasks and scores. Only a finished baseline whose agreement passed, or was accepted (`accept-agreement`), can
    be frozen; an accepted bar records the failing items and the reason. A frozen bar is not overwritten."""
    if not _BAR_NAME.fullmatch(name or ""):
        raise HarnessError(f"{name!r}: a bar's name is lower-case letters, digits, '-' and '_' (it names a file)")
    if results["arm"] != "baseline":
        raise HarnessError(f"{results['run']}: only a baseline run can be frozen as a bar (this is the "
                           f"{results['arm']} arm)")
    require_baseline_ready(results, "freeze a bar")
    path = Path(bars) / f"{name}.json"
    if path.exists():
        raise HarnessError(f"{path}: this bar is already frozen (a bar is never overwritten)")
    bar = {"bar": BAR_FORMAT, "name": name, "run": results["run"], "commit": results["commit"],
           "tasks": {k: {"sessions": t["sessions"], "successes": t["successes"], "must_met": t["must_met"],
                         "must_total": t["must_total"]} for k, t in results["tasks"].items()},
           "headline": results["headline"]}
    ag = results["agreement"]
    if not ag["passes"]:
        bar["agreement"] = {"passes": False, "failing": ag["failing"], "overall": ag["overall"],
                            "accepted": ag["accepted"]["reason"]}
    write_text(path, json.dumps(bar, indent=2, allow_nan=False) + "\n")
    return path
