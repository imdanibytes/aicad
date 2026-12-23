"""A build's check levels (spec `2026-11-22-aicad-check-levels-design.md` §5): the forms above its level its checks
declared (`check_run.Above`), stored beside its verdicts and read back with their state (`AboveCheck`: current, out of
date or never run, from the check cache and the last-result index, `aicad.check_index`), `BuildResult.to_dict()`'s
`"above"`; and `--on PATH`'s paths made full against the evaluated tree."""
import difflib
import hashlib
import json
from dataclasses import dataclass, field, replace

from aicad import check_index, verdicts
from aicad.check_run import Above
from aicad.checks import CheckFilter, CheckResult
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.kernel.evaluate import Built
from aicad.kernel.mass import nodes
from aicad.levels import NAMES as LEVELS

ABOVE_FORMAT = 3  # the stored forms above a build's level (`store_above`); 3: each with the check it is held by


def on_paths(chosen: CheckFilter, built: Built) -> CheckFilter:
    """`chosen` with its `on` paths made full (one given relative to the root is under it); a path that names no part
    of the evaluated tree, nor a pattern of parts (`engine.blocks`: each of its instances, `CheckFilter.wants`),
    refuses the checks (`unknown-path`), naming the near ones."""
    root = built.part.path
    paths = [n.part.path for n in nodes(built)]
    known = set(paths)
    patterns = {q.rsplit("[", 1)[0] for q in paths if q.endswith("]")}  # `engine.blocks` of `engine.blocks[0]`
    full = []
    for p in chosen.on:
        candidate = p if p == root or p.startswith(root + ".") else f"{root}.{p}"
        if candidate not in known and candidate not in patterns:
            close = difflib.get_close_matches(candidate, paths, n=3, cutoff=0.6)
            hint = f"; did you mean {', '.join(close)}?" if close else f"; paths start with {root!r}"
            raise ModelError(f"--on {p} names no part of {root}{hint}", path=root, code="unknown-path")
        full.append(candidate)
    return replace(chosen, on=tuple(dict.fromkeys(full)))


def above_key(key: str) -> str:
    """The key of the forms above the build's level (`check_run.Above`) stored beside the verdicts under `key`."""
    return hashlib.sha256(f"above:{key}".encode()).hexdigest()


def stored_above(cache, key: str) -> list:
    """The forms above its level of the checks a build whose verdicts are stored under `key` declared (none stored:
    none); their state is read afresh (`resolved_above`): a heavier build since may have made one current."""
    data = cache.get(above_key(key))
    try:
        got = json.loads(data) if data is not None else {}
    except ValueError:
        return []
    items = got.get("above") if isinstance(got, dict) and got.get("format") == ABOVE_FORMAT else None
    return [a for a in (Above.of(x) for x in items) if a is not None] if isinstance(items, list) else []


def store_above(cache, key: str | None, above: list) -> None:
    """`above` beside the verdicts stored under `key`, as `{"format", "above"}` (a JSON entry, as the verdicts')."""
    if key is not None and above:
        cache.put(above_key(key), json.dumps({"format": ABOVE_FORMAT, "above": [a.to_list() for a in above]}).encode())


@dataclass(frozen=True)
class AboveCheck:
    """One form above a build's level (check levels spec §5), with its state: `"current"` (the check cache holds
    its key, or a heavier form's: `result` is that stored result, counted as if it ran), `"stale"` (out of date: a
    miss, the last-result index has it: `status` and `at` are its last), `"never"` (never run), or `"uncached"`
    (not cached: the check cache keys no result of it, an analysis kit's, so it is never current and its last
    result says nothing of this model). `analysis`: an analysis kit's, which `aicad analyse FILE` runs too."""

    level: str
    form: str
    path: str
    name: str
    state: str
    status: str | None = None
    at: float | None = None
    result: CheckResult | None = field(default=None, repr=False)
    analysis: bool = False
    held: str | None = None  # the failed check it waits for (`check_run.Above.held`)

    @property
    def failed(self) -> bool:
        """A current result that failed: the build fails, as if it ran."""
        return self.state == "current" and self.status != "pass"


def _held(cache, keys) -> tuple[str | None, CheckResult | None]:
    """The first of `keys` the check cache holds a result under, and that result; `(None, None)` for none."""
    for k in keys:
        data = cache.get(k) if cache is not None else None
        got = verdicts.load_check(data) if data is not None else None
        if got is not None:
            return k, got[0]
    return None, None


def resolved_above(cache, part: Part, above: list) -> list[AboveCheck]:
    """Each of `above` (`check_run.Above`) with its state, read now from the check cache and the last-result index
    (`aicad.check_index`), in order. A current result counts once, under the form that produced it (its `level`):
    an entry that resolves to the stored result the run's own row used (`Above.own`'s first held: a heavier form's
    result replayed for the lighter run) or a lighter entry of the same check already used is left out."""
    index = check_index.read(check_index.index_path(cache)) if above else {}
    root = check_index.root_of(part)
    used: dict[str, set] = {}  # a check (its heaviest form's key) -> the stored keys already counted
    out = []
    for a in above:
        if a.unkeyed:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "uncached", analysis=a.analysis, held=a.held))
            continue
        key, result = _held(cache, a.keys)
        if result is not None:
            seen = used.get(a.keys[-1])
            if seen is None:
                own, _ = _held(cache, a.own)
                seen = used[a.keys[-1]] = {own} - {None}
            if key in seen:
                continue
            seen.add(key)
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "current", result.status, result=result,
                                  analysis=a.analysis, held=a.held))
            continue
        last = check_index.entry(index, root, a.path, a.label, a.form)
        if last is not None:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "stale", last["status"], last["at"],
                                  analysis=a.analysis, held=a.held))
        else:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "never", analysis=a.analysis, held=a.held))
    return out


def above_dict(above: list) -> dict:
    """`BuildResult.to_dict()`'s `"above"`: by level, `{"current": [{"path", "name", "form", "status"}], "stale":
    [{"path", "name", "form", "status", "at"}], "never": [{"path", "name", "form"}], "uncached": [{"path", "name",
    "form"}]}`, a failed current entry with its `message`, one a lighter failure held with that check's label, `held`; a level with nothing above is left out, and so is
    `"uncached"` when empty."""
    out: dict = {}
    for a in sorted(above, key=lambda a: LEVELS.index(a.level)):  # lightest first
        row = {"path": a.path, "name": a.name, "form": a.form}
        if a.state not in ("never", "uncached"):
            row["status"] = a.status
        if a.state == "stale":
            row["at"] = a.at
        if a.held is not None:
            row["held"] = a.held
        if a.failed and a.result is not None:
            row["message"] = a.result.message
        out.setdefault(a.level, {"current": [], "stale": [], "never": []}).setdefault(a.state, []).append(row)
    return out


__all__ = ["AboveCheck", "above_dict", "above_key", "on_paths", "resolved_above", "store_above", "stored_above"]
