"""The per-session metrics (1e spec §5): success, iterations, regressions, cost, self-score calibration, signal
attribution and check quality, and the card measures (M2e spec §7.4), from a session's trace, verdicts, report,
usage and gates.

Only a session whose manifest state is `scored` is measured here; a `failed` one is an unsuccessful session
that no step reads (`evals.report` builds its record). The trace's records are read as `evals.trace` keeps
them: any record may lack any key but `"trace": 1`, so every key is read with a default."""
import re
import tomllib
from pathlib import Path

from evals.gates import FOLLOWS_RULE
from evals.model import HarnessError, SessionEntry
from evals.tasks import Signal, Task

SIGNALS = Path(__file__).resolve().parent / "signals.toml"
_SIGNAL_KEYS = {"codes": list, "checks": list, "warnings": bool}
# "review" stays though `aicad review` did not ship (evals/ADOPTION.md): the review arm's committed traces
# hold `review` records, and their metrics must read them as before
STATEFUL = frozenset({"build", "test", "inspect", "measure", "query", "render", "export", "review"})
_GATES = ("build", "test", "export", "determinism")
_USAGE = ("tokens", "tool_uses", "wall_ms")
# a record that points at an item is named by its most specific signal: a code before a check, a check before
# a warning, a listed skill last
_PRIORITY = {"code": 0, "check": 1, "warning": 2, "skill": 3}
_STANDING = ("code", "check", "warning")  # kinds that can still point in the final build


# -- the table of signals ---------------------------------------------------------------------------------

def load_signals(path: Path = SIGNALS) -> dict[str, dict]:
    """`evals/signals.toml`: `"<skill>/<item>"` -> `{"codes": [...], "checks": [...], "warnings": bool}` (each
    key optional). Anything else is refused, naming the file and the key."""
    path = Path(path)
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise HarnessError(f"{path}: cannot read the signals table ({error.strerror})") from None
    except tomllib.TOMLDecodeError as error:
        raise HarnessError(f"{path}: not valid TOML ({error})") from None
    for key, entry in table.items():
        if not isinstance(entry, dict):
            raise HarnessError(f"{path}: {key!r} must be a table of codes, checks and warnings")
        for name, value in entry.items():
            kind = _SIGNAL_KEYS.get(name)
            if kind is None:
                raise HarnessError(f"{path}: {key!r} has unknown key {name!r} (keys: {', '.join(_SIGNAL_KEYS)})")
            if not isinstance(value, kind) or (kind is list and not all(isinstance(v, str) and v for v in value)):
                raise HarnessError(f"{path}: {key!r}: {name} must be "
                                   f"{'true or false' if kind is bool else 'a list of non-empty strings'}")
    return table


# -- iterations and regressions ---------------------------------------------------------------------------

def iterations(records: list[dict]) -> int:
    """The calls with a source hash whose hash differs from the previous hashed call's; the first counts (the
    first write->build cycle)."""
    count, last = 0, None
    for record in records:
        digest = record.get("source_hash")
        if digest is None:
            continue
        if digest != last:
            count += 1
        last = digest
    return count


def regressions(records: list[dict]) -> tuple[int, int]:
    """`(regressions, edits)` over a session's trace (1e spec §5). Per target the last call is kept (its source
    hash, `ok`, the set of passing checks). A call on a target that has one, whose hash differs from that
    call's, is an edit observed on that target (so a `test .` after an edit to a part, and a new target seen first
    after it, each count on their own); it regressed when the target was ok and is not, or a check that passed
    now fails. A partial build or test (`--only`, `--skip`) regressed when the target was ok and what ran failed,
    or a check that passed now fails; it says nothing of the checks it left out, so the target keeps the ok it had
    (a partial pass never makes it ok) and the checks that passed before, less those that failed now. Calls with no
    hash, and commands that do not build, are skipped."""
    state: dict[str, tuple[str, bool, frozenset]] = {}
    edits = regressed = 0
    for record in records:
        digest = record.get("source_hash")
        if digest is None or record.get("command") not in STATEFUL:
            continue
        target = record.get("target")
        checks = record.get("checks") or {}
        passed, failed = frozenset(checks.get("passed", ())), frozenset(checks.get("failed", ()))
        partial = record.get("partial")  # --only, --skip: its `ok` is false whatever ran; `passed` is what ran's
        ok = bool(partial.get("passed")) if isinstance(partial, dict) else bool(record.get("ok"))
        if target in state and state[target][0] != digest:
            edits += 1
            _, was_ok, passed_before = state[target]
            if (was_ok and not ok) or (passed_before & failed):
                regressed += 1
        if isinstance(partial, dict):  # it says nothing of the checks it left out
            _, was_ok, passed_before = state.get(target, (digest, False, frozenset()))
            state[target] = (digest, was_ok and ok, (passed_before - failed) | passed)
        else:
            state[target] = (digest, ok, passed)
    return regressed, edits


# -- calibration ------------------------------------------------------------------------------------------

_CHECK_LINE = re.compile(r"^- `([^`\s/]+/[^`\s]+)`: \*\*(holds|not applicable|does not hold)\*\*")
_CONVENTIONAL = re.compile(r"\*\*Matches the conventional design:\*\*\s*(yes|partially|no)\b", re.IGNORECASE)
_CHECK_HEADING = re.compile(r"^## Check items\s*$", re.IGNORECASE)


def _check_claims(report: str) -> dict[str, str]:
    """`<skill>/<item>` -> what the agent's `## Check items` section says of it (the last line wins)."""
    claims, inside = {}, False
    for line in report.splitlines():
        if line.startswith("## "):
            inside = bool(_CHECK_HEADING.match(line))
        elif inside:
            found = _CHECK_LINE.match(line)
            if found:
                claims[found.group(1).removeprefix("check/")] = found.group(2)
    return claims


def calibration(report: str, final: dict[str, dict]) -> dict:
    """How far the agent's own marks held up. `claimed_holds` is the Check items the agent marked "holds" that
    the scorer judged yes or no (a "holds" the scorer judged not applicable, or never saw, is left out);
    `agreed` those the scorer judged yes; `precision` their share (null with none). `claimed_conventional` is
    `yes`, `partially` or `no` from the report's header line, else null."""
    claimed = agreed = 0
    for name, claim in _check_claims(report).items():
        verdict = (final.get(f"check/{name}") or {}).get("verdict")
        if claim == "holds" and verdict in ("yes", "no"):
            claimed += 1
            agreed += verdict == "yes"
    conventional = _CONVENTIONAL.search(report)
    return {"claimed_holds": claimed, "agreed": agreed, "precision": round(agreed / claimed, 3) if claimed else None,
            "claimed_conventional": conventional.group(1).lower() if conventional else None}


# -- attribution ------------------------------------------------------------------------------------------

def signals_for(item: str, task: Task, table: dict) -> list[Signal]:
    """The signals that would point at a final item. A Check item `check/S/I`: its skill `S` being listed (the
    build pushed the item; shown as `skill S/I`), then the entry for `S/I` in `table` (codes, checks, warnings).
    A must-have: its reference's `Signals:` line. A keep: none (the harness measures it)."""
    kind, _, rest = item.partition("/")
    if kind == "check":
        skill, slash, name = rest.partition("/")
        if not slash or not skill or not name:
            raise HarnessError(f"{task.key}: {item!r} is not check/<skill>/<item>")
        entry = table.get(rest, {})
        out = [Signal("skill", rest)]
        out += [Signal("code", code) for code in entry.get("codes", ())]
        out += [Signal("check", prefix) for prefix in entry.get("checks", ())]
        if entry.get("warnings"):
            out.append(Signal("warning", "*"))
        return out
    if kind == "must" and any(m.id == rest for m in task.must_haves):
        return list(task.must_have(rest).signals)
    if kind == "keep" and any(k.id == rest for k in task.keeps):
        return []
    raise HarnessError(f"{task.key}: no item {item!r}")


def _check_name(entry: str) -> str:
    """A trace's check entry is `<path>: <name>`."""
    return entry.partition(": ")[2] or entry


def _points(signal: Signal, record: dict) -> bool:
    diagnostics = [d for d in record.get("diagnostics") or () if not d.get("allowed")]
    if signal.kind == "code":
        return any(d.get("code") == signal.value for d in diagnostics)
    if signal.kind == "warning":
        return any(d.get("level") == "warning" for d in diagnostics)
    if signal.kind == "check":
        failed = (record.get("checks") or {}).get("failed", ())
        return bool(failed) if signal.value == "*" else any(_check_name(f).startswith(signal.value) for f in failed)
    if signal.kind == "skill":
        return signal.value.partition("/")[0] in (record.get("skills") or ())
    return False


def _reads(record: dict, skill: str) -> bool:
    """A `skill` record that reads `skill`: the skill itself, one of its resources or its example."""
    target = record.get("target") or ""
    return record.get("command") == "skill" and (target == skill or target.startswith(skill + "/"))


def _edit_after(records: list[dict], index: int) -> bool:
    """Whether the source changed after `records[index]`: a later hashed call whose hash differs from that
    call's (or, when it has none, from the last hash before it; with none at all, any later hashed call)."""
    base = records[index].get("source_hash")
    if base is None:
        base = next((r["source_hash"] for r in reversed(records[:index]) if r.get("source_hash") is not None), None)
    return any(h is not None and (base is None or h != base)
               for h in (r.get("source_hash") for r in records[index + 1:]))


def attribution(final: dict[str, dict], records: list[dict], task: Task, table: dict) -> list[dict]:
    """For each final item judged no (Decision 16): whether anything in the trace pointed at it.
    `signal` is `none` (nothing did: a feedback gap, with the scorer's `gap`), `acted` (an edit came after the
    first pointing record, and no code, check or warning signal still points in the final stateful record) or
    `ignored`. `pointers` lists every pointing call (1-based) with its most specific signal; `skill_read` is
    whether a `skill` record read a skill the item names (null when it names none)."""
    stateful = [r for r in records if r.get("command") in STATEFUL]
    last = stateful[-1] if stateful else None
    out = []
    for item, row in final.items():
        if row.get("verdict") != "no":
            continue
        signals = signals_for(item, task, table)
        pointers, first = [], None
        for index, record in enumerate(records):
            matched = [s for s in signals if _points(s, record)]
            if matched:
                best = min(matched, key=lambda s: _PRIORITY[s.kind])
                pointers.append({"call": index + 1, "command": record.get("command"),
                                 "signal": f"{best.kind} {best.value}"})
                first = index if first is None else first
        if first is None:
            outcome = "none"
        else:
            standing = last is not None and any(_points(s, last) for s in signals if s.kind in _STANDING)
            outcome = "acted" if _edit_after(records, first) and not standing else "ignored"
        skills = {s.value.partition("/")[0] for s in signals if s.kind == "skill"}
        skill_read = any(_reads(r, skill) for r in records for skill in skills) if skills else None
        out.append({"item": item, "class": row.get("class"), "signal": outcome, "pointers": pointers,
                    "skill_read": skill_read, "gap": row.get("gap")})
    return out


# -- check quality ----------------------------------------------------------------------------------------

def check_quality(gates: dict) -> dict | None:
    """From `gates.json`'s `strict` block (`aicad test --strict`, summed over the project's parts): `checks`,
    `tested`, `never_fail` and `share` (never_fail over tested; null with none tested). Null until a strict
    measurement exists. A measurement that failed (`strict_measure` got no test reply and left a `note`: a
    checkout without `--strict`, a timeout) also carries `failed`, the note, so it never reads as a project
    with no checks."""
    strict = gates.get("strict")
    if strict is None:
        return None
    numbers = [strict.get(k) if isinstance(strict, dict) else None for k in ("checks", "tested", "never_fail")]
    if not all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in numbers):
        raise HarnessError(f"gates.json: the strict block needs whole numbers checks, tested and never_fail; "
                           f"got {strict!r}")
    checks, tested, never_fail = numbers
    out = {"checks": checks, "tested": tested, "never_fail": never_fail,
           "share": round(never_fail / tested, 3) if tested else None}
    if strict.get("note"):
        out["failed"] = str(strict["note"])
    return out


# -- the cards (M2e Task 12) ------------------------------------------------------------------------------

def follows_failures(records: list[dict], build: dict | None = None) -> list[str]:
    """The card rules seen failing in the trace: the names of the failed checks of every record that carries checks
    (each command that builds, and `test`), each once, in the order first seen. A failed check is a card rule's when
    its code (`checks.codes`, since M2e Task 12) is `follows-rule`, or, for a rule that raised (its error's code,
    or none), when its name is one of the final build's card rules (`build.follows_checks`, passed or failed) or
    starts with `"<spec>: "` for a spec the final build follows (`build.follows`). A check is named by its name
    alone (`"<spec>: <rule>"`), not its part path, so a rule that failed in a part built alone is the same rule in
    the assembly it sits in. A trace from a checkout with no cards has none."""
    build = build or {}
    final = build.get("follows_checks") or {}
    known = {_check_name(e) for key in ("passed", "failed") for e in final.get(key, ())}
    prefixes = tuple(f"{f['spec']}: " for f in build.get("follows") or () if isinstance(f, dict) and f.get("spec"))
    seen: dict[str, None] = {}
    for record in records:
        checks = record.get("checks") or {}
        codes = checks.get("codes") or {}
        for entry in checks.get("failed", ()):
            name = _check_name(entry)
            if codes.get(entry) == FOLLOWS_RULE or name in known or (prefixes and name.startswith(prefixes)):
                seen.setdefault(name, None)
    return list(seen)


def card_measures(task: Task, gates: dict, records: list[dict]) -> dict:
    """The card measures of a session (M2e spec §7.4): `cards_applicable`, the task's `cards`; `cards_followed`,
    the cards the final gated build's tree follows (`gates.json`'s `build.follows`), sorted; `follows_failed_last`,
    the card rules failing in that build (`build.follows_checks`); `follows_failed_seen`, those seen failing in the
    trace (`follows_failures`); and `follows_fixed`, the ones seen that pass in the final build. Rules are named as
    in `follows_failures`. A baseline's checkout has no cards: everything but `cards_applicable` is empty, as it is
    for a `gates.json` from before these keys."""
    build = gates.get("build") or {}
    followed = sorted({f["card"] for f in build.get("follows") or () if isinstance(f, dict) and f.get("card")})
    final = build.get("follows_checks") or {}
    failed_last = list(dict.fromkeys(_check_name(e) for e in final.get("failed", ())))
    passed_last = {_check_name(e) for e in final.get("passed", ())}
    seen = follows_failures(records, build)
    return {"cards_applicable": list(task.cards), "cards_followed": followed, "follows_failed_last": failed_last,
            "follows_failed_seen": seen,
            "follows_fixed": [n for n in seen if n in passed_last and n not in failed_last]}


# -- a session --------------------------------------------------------------------------------------------

def _fraction(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def cost(entry: SessionEntry, usage: dict, *, allow_null: bool = False) -> dict:
    """The session's `{tokens, tool_uses, wall_ms}` from its `usage.json`. A failed session's figures may be
    null (`allow_null`): the Agent result never came back, so they are not known."""
    out = {}
    for key in _USAGE:
        value = usage.get(key) if isinstance(usage, dict) else None
        if value is None and allow_null:
            out[key] = None
            continue
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise HarnessError(f"{entry.id}: usage.json lacks a whole number {key!r} (got {usage!r})")
        out[key] = value
    return out


def session_metrics(entry: SessionEntry, task: Task, gates: dict, final: dict[str, dict], records: list[dict],
                    report: str, usage: dict, table: dict, *, bad_lines: int = 0) -> dict:
    """One scored session's record, as `results.json` keeps it. **Success** (Decision 31): the gates passed,
    every `must/` and `keep/` item is yes, and every applicable (not n/a) `check/` item is yes. `must_haves`
    counts the `must/` and `keep/` items together."""
    musts = [v for k, v in final.items() if k.startswith(("must/", "keep/"))]
    checks = [v for k, v in final.items() if k.startswith("check/") and v["verdict"] != "n/a"]
    met = sum(v["verdict"] == "yes" for v in musts)
    held = sum(v["verdict"] == "yes" for v in checks)
    flags = {name: bool((gates.get(name) or {}).get("passed")) for name in _GATES}
    flags["passed"] = gates.get("passed") is True
    regressed, edits = regressions(records)
    return {
        "session": entry.id, "task": task.key, "set": task.set, "attempt": entry.attempt, "state": "scored",
        "gates": flags,
        "success": flags["passed"] and met == len(musts) and held == len(checks),
        "must_haves": {"met": met, "total": len(musts), "fraction": _fraction(met, len(musts))},
        "check_items": {"held": held, "applicable": len(checks), "fraction": _fraction(held, len(checks))},
        "iterations": iterations(records), "regressions": regressed, "edits": edits,
        "regression_rate": round(regressed / edits, 3) if edits else None,
        "cost": cost(entry, usage),
        "calibration": calibration(report, final),
        "attribution": attribution(final, records, task, table),
        "check_quality": check_quality(gates),
        "trace": {"calls": len(records), "bad_lines": bad_lines},
        **card_measures(task, gates, records),
    }
