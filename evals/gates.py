"""Gates (1e spec §4.1): the checks the harness re-runs itself on a session's project, with the session's own
checkout, and never takes from the agent's report. `gates.json` (`"gates": 1`):

    {"gates": 1, "build": {"passed", "errors", "deprecated", "checks", "failed_checks", "skills", "follows",
                           "follows_checks"},
     "test": {"passed"}, "export": {"passed", "files"}, "determinism": {"passed", "findings"},
     "passed": all four, "keeps": {"<id>": {"before", "after", "equal"}},
     "strict": null | {"checks", "tested", "never_fail", "rebuilds", "note"?}}

`keeps` (modification tasks) measures each "must not change" expression on the task's `start/` and on the
session's project. `strict` is check quality (1e spec §5; Decisions 9 and 38): `aicad test --strict` run with a
strict-capable checkout (`manifest.strict_aicad`, set by `gate --strict-aicad DIR`), null without one; `gate
--strict-only` fills it alone for sessions already gated (`run_strict`)."""
import json
import shutil
import tempfile
from pathlib import Path

from evals.aicad import Aicad, Completed, cause
from evals.model import FAILED, STATES, HarnessError, Manifest, SessionEntry, clear_scoring, session_dir
from evals.tasks import TASKS_DIR, Task, TaskError, find_task

GATES_FORMAT = 1
_TIMEOUT = ["--timeout", "600"]  # the building commands' own limit; `Aicad`'s timeout is the backstop


def _note(reply: dict | None, done: Completed | None = None) -> str:
    """Why a gate had nothing to read: no reply at all (with the call's exit code, a timeout's message and its
    stderr tail), or the reply's own error."""
    if reply is None:
        return "no JSON reply" + (f" ({cause(done)})" if done is not None else "")
    error = reply.get("error")
    if isinstance(error, dict):
        return f"{error.get('code', 'error')}: {error.get('message', '')}".strip()
    return "the reply has no diagnostics"


FOLLOWS_RULE = "follows-rule"  # the code of a card rule's own check (M2e)


def _tree_nodes(node):
    if isinstance(node, dict):
        yield node
        for child in node.get("children") or ():
            yield from _tree_nodes(child)


def _follows(tree) -> list[dict]:
    """Every `{"card", "spec"}` the tree's nodes follow (their `follows`, M2e), each once, in tree order; none for a
    tree without (a checkout with no cards) or no tree at all."""
    out = []
    for node in _tree_nodes(tree):
        for record in node.get("follows") or ():
            if isinstance(record, dict):
                row = {"card": record.get("card"), "spec": record.get("spec")}
                if row not in out:
                    out.append(row)
    return out


def _card_rule_prefixes(tree) -> set[tuple[str, str]]:
    """`(part path, "<spec>: ")` for every `follows` record of the tree: a card rule's check is named
    `"<spec>: <rule>"` on the path of the part that called `follows()` (`aicad.kernel.cards`)."""
    return {(node.get("path"), f"{record.get('spec')}: ") for node in _tree_nodes(tree)
            for record in node.get("follows") or () if isinstance(record, dict) and record.get("spec")}


def _follows_checks(checks: list[dict], tree) -> dict:
    """The card rules' checks, passed and failed, `"<path>: <name>"` as the trace names a check. A check is a card
    rule when its code is `follows-rule` or when its name starts with `"<spec>: "` for a spec its part follows, so a
    rule that raised (its error's code, `not-measurable` or `bad-card`, or none) is still known as one."""
    prefixes = _card_rule_prefixes(tree)
    out = {"passed": [], "failed": []}
    for c in checks:
        path, name = c.get("path"), c.get("name") or ""
        if c.get("code") == FOLLOWS_RULE or any(path == p and name.startswith(s) for p, s in prefixes):
            out["passed" if c.get("status") == "pass" else "failed"].append(f"{path}: {name}")
    return out


def build_gate(reply: dict | None, done: Completed | None = None) -> dict:
    """Passes with no unsuppressed error and no `deprecated` diagnostic; records the skills the build listed
    (for the scorer's Check items), the checks' count, and (M2e) the cards the build's tree follows (`follows`)
    and the card rules' checks, passed and failed (`follows_checks`), for the card measures."""
    if reply is None or "diagnostics" not in reply:
        return {"passed": False, "errors": 0, "deprecated": 0, "checks": 0, "failed_checks": 0, "skills": [],
                "follows": [], "follows_checks": {"passed": [], "failed": []}, "note": _note(reply, done)}
    diagnostics = reply["diagnostics"]
    errors = sum(1 for d in diagnostics if d.get("level") == "error" and d.get("suppressed_reason") is None)
    deprecated = sum(1 for d in diagnostics if d.get("code") == "deprecated")
    checks = reply.get("checks", [])
    skills = [{"name": s["name"], "why": list(s.get("why", [])),
               "checks": [{"id": c["id"], "text": c["text"]} for c in s.get("checks", [])]}
              for s in reply.get("skills", [])]
    return {"passed": errors == 0 and deprecated == 0, "errors": errors, "deprecated": deprecated,
            "checks": len(checks), "failed_checks": sum(1 for c in checks if c.get("status") != "pass"),
            "skills": skills, "follows": _follows(reply.get("tree")),
            "follows_checks": _follows_checks(checks, reply.get("tree"))}


def tests_gate(reply: dict | None, done: Completed | None = None) -> dict:
    return {"passed": bool(reply) and reply.get("ok") is True} | ({} if reply else {"note": _note(reply, done)})


def export_gate(reply: dict | None, done: Completed | None = None) -> dict:
    """Passes when the export reports no error and every file it lists exists."""
    files = [f.get("path") for f in (reply or {}).get("files", []) if isinstance(f, dict)]
    ok = bool(reply) and "error" not in reply and bool(files) and all(f and Path(f).is_file() for f in files)
    out = {"passed": ok, "files": files}
    if not ok:
        out["note"] = _note(reply, done) if not reply or "error" in reply else "an exported file is missing"
    return out


def determinism_gate(reply: dict | None, done: Completed | None = None) -> dict:
    """Passes when `aicad test --determinism` is ok and no part has a determinism finding."""
    findings = sum(len(p.get("determinism") or []) for p in (reply or {}).get("parts", []))
    out = {"passed": bool(reply) and reply.get("ok") is True and findings == 0, "findings": findings}
    if not reply:
        out["note"] = _note(reply, done)
    return out


def gate_project(project: Path, main: str, aicad: Aicad, out_dir: Path) -> dict:
    """The four gates on `project`, `main` being its main part file (relative to it). The STEP export goes
    into `out_dir` (`<session>/gates/export`)."""
    project, out_dir = Path(project), Path(out_dir)
    root = str(project)
    out_dir.mkdir(parents=True, exist_ok=True)
    build = build_gate(*aicad.call(["build", main, "--root", root, "--json", *_TIMEOUT]))
    test = tests_gate(*aicad.call(["test", root, "--json", *_TIMEOUT]))
    export = export_gate(*aicad.call(["export", main, "--format", "step", "--root", root, "--out", str(out_dir),
                                      "--json", *_TIMEOUT]))
    determinism = determinism_gate(*aicad.call(["test", root, "--determinism", "--json", *_TIMEOUT]))
    return {"gates": GATES_FORMAT, "build": build, "test": test, "export": export, "determinism": determinism,
            "passed": all(g["passed"] for g in (build, test, export, determinism)), "keeps": {}, "strict": None}


# -- check quality ----------------------------------------------------------------------------------------

STRICT_STATUSES = ("never-fails", "fails-sometimes")  # a check a rebuild that built held; the rest are untested


STRICT_REBUILDS = 24  # the rebuild cap per part file, passed explicitly so the backstop's sum holds


def strict_backstop(project: Path) -> float:
    """The whole call's time limit: (the rebuild cap + 1 for the build under test) × the per-build `--timeout`
    × the part files (at least one). The CLI restarts its clock per build, so a run it would finish is never
    killed; this only catches a CLI that stops answering."""
    parts = project / "parts"
    files = sum(1 for f in parts.glob("*.py") if f.name != "__init__.py") if parts.is_dir() else 0
    return (STRICT_REBUILDS + 1) * float(_TIMEOUT[1]) * max(1, files)


def strict_measure(project: Path, aicad: Aicad) -> dict:
    """`aicad test <project> --strict` summed over its part entries: `checks` (the checks that passed in the build
    under test, the kit's guards left out), `tested` (never-fails or fails-sometimes), `never_fail` and
    `rebuilds`. A call with no test reply (a checkout without `--strict` refuses it) counts nothing and says why in
    `note`. The call's backstop is `strict_backstop`, not the default 1800s, which a large project's rebuilds
    exceed."""
    reply, done = aicad.call(["test", str(project), "--strict", "--strict-rebuilds", str(STRICT_REBUILDS), "--json",
                              *_TIMEOUT], timeout=strict_backstop(project))
    out = {"checks": 0, "tested": 0, "never_fail": 0, "rebuilds": 0}
    parts = (reply or {}).get("parts")
    if not isinstance(parts, list):
        return {**out, "note": _note(reply, done)}
    for part in parts:
        strict = part.get("strict") if isinstance(part, dict) else None
        if not isinstance(strict, dict):  # a part that did not build is not rebuilt
            continue
        statuses = [c.get("status") for c in strict.get("checks", [])]
        out["checks"] += len(statuses)
        out["tested"] += sum(s in STRICT_STATUSES for s in statuses)
        out["never_fail"] += statuses.count("never-fails")
        out["rebuilds"] += strict.get("rebuilds", 0)
    return out


def _strict_aicad(manifest: Manifest) -> Aicad | None:
    return Aicad(list(manifest.strict_aicad)) if manifest.strict_aicad else None


# -- keeps ------------------------------------------------------------------------------------------------

def values_equal(a, b, tol: float = 0.01) -> bool:
    """Whether two measured values match: every number within `tol` (mm), every other leaf (a unit, a name)
    equal, the same keys and lengths throughout."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol + 1e-9
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(values_equal(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y, tol) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _measure(aicad: Aicad, main: str, expr: str, root: Path):
    """The measured value, or `{"error": ...}` when the measure failed (or gave no reply)."""
    reply, done = aicad.call(["measure", main, expr, "--root", str(root), "--json", *_TIMEOUT])
    if reply is None:
        return {"error": {"code": "no-reply", "message": f"aicad printed no JSON reply ({cause(done)})"}}
    if "value" in reply and "error" not in reply:
        return reply["value"]
    return {"error": reply.get("error") or {"code": "no-value", "message": "the reply holds no value"}}


def _failed(value) -> bool:
    return isinstance(value, dict) and set(value) == {"error"}


def measure_keeps(task: Task, project: Path, aicad: Aicad) -> dict:
    """Each keep's expression measured on the task's `start/` (a scratch copy, so the task folder never gets
    a cache) and on the session's project: `equal` is `values_equal(before, after)`, or None when either
    measure failed (its `{"error": ...}` is kept as the value)."""
    if not task.keeps:
        return {}
    if task.start is None:
        raise HarnessError(f"task {task.key} has keeps but no start/")
    keeps = {}
    with tempfile.TemporaryDirectory(prefix="evals-start-") as scratch:
        start = Path(scratch) / "start"
        shutil.copytree(task.start, start, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
        for keep in task.keeps:
            before = _measure(aicad, task.main, keep.expr, start)
            after = _measure(aicad, task.main, keep.expr, Path(project))
            equal = None if _failed(before) or _failed(after) else values_equal(before, after)
            keeps[keep.id] = {"before": before, "after": after, "equal": equal}
    return keeps


# -- a session, and the command ---------------------------------------------------------------------------

def gate_session(manifest: Manifest, run_dir: Path, entry: SessionEntry, *, task_root: Path = TASKS_DIR) -> dict:
    """Gate one session with the checkout it ran with (`manifest.aicad`) and write its `gates.json`."""
    try:
        task = find_task(entry.task, task_root)
    except TaskError as error:
        raise HarnessError(str(error)) from None
    sdir = session_dir(run_dir, entry.id)
    aicad = Aicad(list(manifest.aicad))
    result = gate_project(sdir / "project", task.main, aicad, sdir / "gates" / "export")
    if task.keeps:
        result["keeps"] = measure_keeps(task, sdir / "project", aicad)
    strict = _strict_aicad(manifest)
    if strict is not None:
        result["strict"] = strict_measure(sdir / "project", strict)
    (sdir / "gates.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def run_gates(manifest: Manifest, run_dir: Path, *, task_root: Path = TASKS_DIR, session: str | None = None,
              force: bool = False) -> list[str]:
    """Gate every `ran` session (or `session`) and advance it to `gated`; return the ids gated. A session past
    `ran` is skipped, and so is a `failed` one; `force` (one session) redoes it, and puts a session that was
    already scored back to `gated` (its verdicts, if any, are stale: score it again)."""
    run_dir = Path(run_dir)
    if force and session is None:
        raise HarnessError("gate --force redoes one session's gates: name it with --session")
    ran = STATES.index("ran")
    if session is not None:
        entry = manifest.entry(session)
        if entry.state == FAILED:  # an agent that failed has no project to gate: it stays an unsuccessful session
            if force:
                raise HarnessError(f"session {session} failed ({entry.failure}): there is nothing to gate; "
                                   f"`collect --force` redoes its collection")
            return []
        if STATES.index(entry.state) < ran:
            raise HarnessError(f"session {session} is {entry.state}: collect its report before gating it")
        targets = [entry] if STATES.index(entry.state) == ran or force else []
    else:
        targets = [e for e in manifest.sessions if e.state == "ran"]
    chosen = {e.id: e.state for e in targets}
    done = []
    for entry in targets:
        # Each save refreshes the other sessions in memory, so a `collect --force` or `--failed` made meanwhile
        # (by another command, during a long gate) shows here: a session that is no longer in the state it was
        # chosen in is not gated on its old project.
        if manifest.entry(entry.id).state != chosen[entry.id]:
            continue
        clear_scoring(run_dir, entry)  # a re-gated session's verdicts, rulings and packets are stale
        entry.gating += 1  # and a packet made for the old gating can never be collected against the new one
        gate_session(manifest, run_dir, entry, task_root=task_root)
        entry.state = "gated"
        manifest.save_session(run_dir / "manifest.json", entry)
        done.append(entry.id)
    return done


def run_strict(manifest: Manifest, run_dir: Path, *, session: str | None = None) -> list[str]:
    """Fill `strict` alone in the `gates.json` of every session already gated (or `session`), with the manifest's
    strict-capable checkout; return the ids measured. The rest of `gates.json` and the session's state are left as
    they were (check quality changes no gate or verdict). A failed session has no project to measure."""
    strict = _strict_aicad(manifest)
    if strict is None:
        raise HarnessError(f"{manifest.run} has no strict-capable checkout: set one with gate --strict-aicad DIR")
    gated = STATES.index("gated")
    if session is not None:
        entry = manifest.entry(session)
        if entry.state == FAILED or STATES.index(entry.state) < gated:
            raise HarnessError(f"session {session} is {entry.state}: only a gated session's check quality is "
                               f"measured alone (gate it first)")
        targets = [entry]
    else:
        targets = [e for e in manifest.sessions if e.state != FAILED and STATES.index(e.state) >= gated]
    done = []
    for entry in targets:
        path = session_dir(run_dir, entry.id) / "gates.json"
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise HarnessError(f"{path}: cannot read the gates of {entry.id} ({error})") from None
        result["strict"] = strict_measure(session_dir(run_dir, entry.id) / "project", strict)
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        done.append(entry.id)
    return done
