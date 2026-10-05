"""plan, prepare, collect, status (1e spec §3): the commands that make a run, hand its sessions out and take
their results back. Every one saves the manifest as it goes and skips what is already past it, so a run resumes
from `manifest.json` alone.

States: planned -> prepared (`prepare`) -> ran (`collect`) -> gated (`gate`, evals.gates) -> scored (Task 3)."""
import datetime
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from evals.adapters import ADAPTERS
from evals.model import (ALL_STATES, ARMS, FAILED, REPO, RUNS, STATES, HarnessError, Manifest, SessionEntry,
                         clear_scoring, run_dir as _run_dir, session_dir)
from evals.tasks import SETS, TASKS_DIR, Task, TaskError, find_task, load_set
from evals.trace import read_trace

BRIEFS = REPO / "evals" / "briefs"
COMBINED_ARMS = ("review", "strict", "reviewer")  # the order `combined` joins them
_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def _git_head(checkout: Path) -> str:
    try:
        done = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise HarnessError(f"{checkout}: cannot run git ({error})") from None
    if done.returncode != 0:
        raise HarnessError(f"{checkout}: not a git checkout with a commit ({done.stderr.strip() or 'no output'})")
    return done.stdout.strip()


def plan(*, sets, arm, attempts, checkout, date, tasks=None, adapter="claude-code", agent_model="sonnet",
         scorer_model="opus", runs=RUNS, task_root=TASKS_DIR) -> Manifest:
    """Write `<runs>/<date>-<arm>/manifest.json`, or return the run already planned with these arguments.
    The manifest is the record of what was meant to run: other arguments for the same run are refused."""
    sets = list(sets or [])
    if not sets:
        raise HarnessError(f"no set given (sets: {', '.join(SETS)})")
    unknown = [s for s in sets if s not in SETS]
    if unknown:
        raise HarnessError(f"unknown set {', '.join(map(repr, unknown))} (sets: {', '.join(SETS)})")
    sets = [s for s in SETS if s in sets]  # in set order, once each
    if arm not in ARMS:
        raise HarnessError(f"unknown arm {arm!r} (arms: {', '.join(ARMS)})")
    if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 1:
        raise HarnessError(f"attempts must be a whole number, 1 or more; got {attempts!r}")
    if adapter not in ADAPTERS:
        raise HarnessError(f"unknown adapter {adapter!r} (adapters: {', '.join(ADAPTERS)})")
    if not isinstance(date, str) or not _DATE.fullmatch(date):
        raise HarnessError(f"date must be YYYY-MM-DD; got {date!r}")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise HarnessError(f"date must be YYYY-MM-DD; got {date!r}") from None
    checkout = Path(checkout).resolve()
    commit = _git_head(checkout)

    loaded: list[Task] = []
    try:
        for name in sets:
            found = load_set(name, task_root)
            if not found:
                raise HarnessError(f"no tasks in set {name!r} (under {task_root})")
            loaded += found
    except TaskError as error:
        raise HarnessError(str(error)) from None
    wanted = sorted(set(tasks)) if tasks else None
    if wanted:
        missing = [t for t in wanted if t not in {task.id for task in loaded}]
        if missing:
            raise HarnessError(f"no task {', '.join(missing)} in {', '.join(sets)} "
                               f"(tasks: {', '.join(task.id for task in loaded)})")
        loaded = [task for task in loaded if task.id in wanted]
    ids = [task.id for task in loaded]
    if len(ids) != len(set(ids)):
        twice = sorted({i for i in ids if ids.count(i) > 1})
        raise HarnessError(f"task id used in two sets: {', '.join(twice)} (session directories are named by id)")

    loaded.sort(key=lambda task: (SETS.index(task.set), task.id))
    sessions = [SessionEntry(f"{task.id}-{n}", task.key, n) for task in loaded for n in range(1, attempts + 1)]
    run = f"{date}-{arm}"
    manifest = Manifest(
        run=run, sets=sets, arm=arm, attempts=attempts, tasks=sorted(tasks) if tasks else None,
        checkout=str(checkout), commit=commit, aicad=["uv", "run", "--project", str(checkout), "aicad"],
        scoring_aicad=["uv", "run", "--project", str(REPO), "aicad"], strict_aicad=None, adapter=adapter,
        agent_model=agent_model, scorer_model=scorer_model,
        created=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), sessions=sessions)

    path = _run_dir(run, runs) / "manifest.json"
    if path.exists():
        existing = Manifest.load(path)
        differences = [f"{key}: planned {existing.plan_args()[key]!r}, now {value!r}"
                       for key, value in manifest.plan_args().items() if existing.plan_args()[key] != value]
        if differences:
            raise HarnessError(f"{run} is already planned, differently ({'; '.join(differences)}); "
                               f"the manifest is the record of what was meant to run: use another date or arm")
        return existing
    manifest.save(path)
    return manifest


# -- the brief ----------------------------------------------------------------------------------------------

def render_brief(text: str, values: dict[str, str]) -> str:
    """Fill `{{name}}` placeholders (a plain replace); a `{{` left over is an error."""
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    if "{{" in text:
        left = text[text.index("{{"):][:40].splitlines()[0]
        raise HarnessError(f"a placeholder is left in the brief, near {left!r}")
    return text


def _arm_text(arm: str) -> str:
    """The `## Before you finish` section an arm adds: empty for the pilot and the baseline."""
    names = COMBINED_ARMS if arm == "combined" else (arm,) if arm in COMBINED_ARMS else ()
    parts = []
    for name in names:
        path = BRIEFS / "arms" / f"{name}.md"
        if not path.is_file():
            raise HarnessError(f"arm {arm}: no instruction file {path} (a run of this arm cannot be prepared "
                               f"until it exists)")
        parts.append(path.read_text(encoding="utf-8").strip())
    return "\n\n".join(parts)


def _web_text(arm: str) -> str:
    """What the `web` arm adds to the end of the brief's sources (the public web); empty for every other arm."""
    if arm != "web":
        return ""
    path = BRIEFS / "arms" / "web.md"
    if not path.is_file():
        raise HarnessError(f"arm {arm}: no instruction file {path} (a run of this arm cannot be prepared "
                           f"until it exists)")
    return "\n" + path.read_text(encoding="utf-8").strip()


def write_wrapper(path: Path, aicad: list[str], trace_file: Path) -> None:
    """`bin/aicad`: the session's aicad (its arm's checkout), every call traced to `trace_file`
    (Claude Code cannot set a subagent's environment, so the session calls this instead)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n"
                    "# aicad for one eval session (1e spec §3): its arm's checkout, traced\n"
                    f"AICAD_TRACE={shlex.quote(str(trace_file))} exec {shlex.join(aicad)} \"$@\"\n",
                    encoding="utf-8")
    path.chmod(0o755)


# -- prepare ----------------------------------------------------------------------------------------------

def _copy_start(start: Path, project: Path) -> None:
    def skip(directory, names):
        top = {"out", ".aicad"} if Path(directory) == start else set()
        return {n for n in names if n in top or n == "__pycache__"}

    shutil.copytree(start, project, ignore=skip)


def prepare(manifest: Manifest, run_dir: Path, *, task_root: Path = TASKS_DIR, session: str | None = None
            ) -> list[tuple[str, str]]:
    """Make the directory of every planned session (or of `session`) and return `(id, prompt)` for each:
    the prompt the adapter gives for it. Sessions already past `planned` are left alone."""
    run_dir = Path(run_dir)
    if session is not None:
        manifest.entry(session)  # a HarnessError for an unknown id
    todo = [e for e in manifest.sessions if e.state == "planned" and session in (None, e.id)]
    if not todo:
        return []
    try:
        base = (BRIEFS / "base.md").read_text(encoding="utf-8")
    except OSError:
        raise HarnessError(f"{BRIEFS / 'base.md'}: the base brief is missing") from None
    arm = _arm_text(manifest.arm)  # before anything is made: a missing arm file refuses the whole step
    web = _web_text(manifest.arm)
    text = base.rstrip("\n") + "\n"
    if arm:
        text += f"\n## Before you finish\n\n{arm}\n"
    adapter = ADAPTERS[manifest.adapter]
    checkout = manifest.checkout
    prompts = []
    for entry in todo:
        try:
            task = find_task(entry.task, task_root)
        except TaskError as error:
            raise HarnessError(str(error)) from None
        sdir = session_dir(run_dir, entry.id)
        project = sdir / "project"
        if project.exists():  # a `prepare` that died half way: nothing has run in a planned session
            shutil.rmtree(project)
        sdir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(task.path / "task.md", sdir / "task.md")
        if task.start is not None:
            _copy_start(task.start, project)
        else:
            project.mkdir()
        write_wrapper(sdir / "bin" / "aicad", manifest.aicad, sdir / "trace.jsonl")
        (sdir / "trace.jsonl").write_text("", encoding="utf-8")  # empty: a session that never calls aicad leaves it so
        brief = render_brief(text, {  # `web` first: its text may hold the other placeholders
            "web": web, "session": entry.id, "project": str(project), "task": str(sdir / "task.md"),
            "aicad": str(sdir / "bin" / "aicad"), "checkout": checkout, "main": task.main,
            "quiet": f"uv run --project {checkout} python {checkout}/tools/quiet.py"})
        (sdir / "brief.md").write_text(brief, encoding="utf-8")
        entry.state = "prepared"
        manifest.save_session(run_dir / "manifest.json", entry)
        prompts.append((entry.id, adapter.session_prompt(sdir / "brief.md", entry.id)))
    return prompts


# -- collect ----------------------------------------------------------------------------------------------

def collect(manifest: Manifest, run_dir: Path, session: str, *, report: str = "", tokens: int | None = 0,
            tool_uses: int | None = 0, wall_ms: int | None = 0, failed: str | None = None,
            force: bool = False) -> None:
    """Save a prepared session's returned report and usage, and advance it to `ran`. `failed` is the cause when
    the agent session itself failed (crashed, timed out, returned nothing): the session goes to the terminal
    state `failed` with the cause in `usage.json` and the manifest, and no later step acts on it. A session past
    `prepared` keeps its first collection; `force` redoes it (and puts a gated or scored session back to `ran`,
    or to `failed`; its gates and verdicts are then stale; the report and usage it replaces are kept under
    `attempts/<n>/`, see `archive`). For a failed session a usage figure may be `None` (not known: the Agent result
    never came back): it is written as null and the session's tokens are left out of the token means.
    `collection_notes` says what the session left."""
    run_dir = Path(run_dir)
    entry = manifest.entry(session)
    if entry.state == "planned":
        raise HarnessError(f"session {session} is planned: prepare it before collecting its report")
    if entry.state != "prepared" and not force:
        return
    if failed is not None and not failed.strip():
        raise HarnessError("a failed session needs its cause: --failed \"<what went wrong>\"")
    for name, value in (("tokens", tokens), ("tool_uses", tool_uses), ("wall_ms", wall_ms)):
        if value is None and failed is not None:
            continue
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise HarnessError(f"{name} must be a whole number, 0 or more; got {value!r}")
    sdir = session_dir(run_dir, session)
    if entry.state != "prepared":  # a forced redo: what it replaces is kept
        archive(manifest, run_dir, entry, kind="recollect", files=("report.md", "usage.json"), move=False)
    if report.strip() or failed is None:
        (sdir / "report.md").write_text(report, encoding="utf-8")
    else:  # a failed session with no report: no stale one from an earlier collection
        (sdir / "report.md").unlink(missing_ok=True)
    usage = {"tokens": tokens, "tool_uses": tool_uses, "wall_ms": wall_ms}
    if failed is not None:
        usage["failure"] = failed.strip()
    (sdir / "usage.json").write_text(json.dumps(usage, indent=2) + "\n", encoding="utf-8")
    entry.state = FAILED if failed is not None else "ran"
    entry.failure = failed.strip() if failed is not None else None
    manifest.save_session(run_dir / "manifest.json", entry)


# -- keeping a first attempt's evidence ---------------------------------------------------------------------

RETRY_CAUSES = {"api-error": "the agent service failed (an API error, a rate limit, a dropped connection)",
                "harness-error": "the harness or the dispatcher failed (the agent never got its brief, or a "
                                 "tool of the controller broke)",
                "no-aicad-call": "the session crashed before its first aicad call (its trace is empty)"}
# The codes aicad gives a failure that is its own: the worker or the kernel died or hung (copied from
# src/aicad/client.py: the harness never imports aicad). A trace record with one of these, as its `error` or as a
# diagnostic's code, shows an aicad-caused failure, which is never re-rolled by a retry.
AICAD_FAILURES = ("kernel-crash", "kernel-timeout", "worker-exit")
_ATTEMPT_FILES = ("project", "report.md", "usage.json", "trace.jsonl", "gates.json", "gates", "verdicts",
                  "rulings.json", "scoring-rounds")


def archive(manifest: Manifest, run_dir: Path, entry: SessionEntry, *, kind: str, files, move: bool,
            cause: str | None = None, reason: str | None = None) -> Path | None:
    """Keep what a re-run or a redone collection is about to replace: `files` of the session's directory go
    (moved, or copied) to `sessions/<id>/attempts/<n>/`, and a record goes into `entry.history` (the caller saves
    the entry). Returns the directory, or None when there was nothing to keep."""
    sdir = session_dir(run_dir, entry.id)
    present = [name for name in files if (sdir / name).exists() or (sdir / name).is_symlink()]
    if not present:
        return None
    n = len(entry.history) + 1
    dest = sdir / "attempts" / str(n)
    if dest.exists():
        raise HarnessError(f"{dest}: already exists (the manifest's history and the folder disagree)")
    dest.mkdir(parents=True)
    calls = len(read_trace(sdir / "trace.jsonl").records)
    for name in present:
        src = sdir / name
        if move:
            shutil.move(str(src), str(dest / name))
        elif src.is_dir():
            shutil.copytree(src, dest / name, symlinks=True)
        else:
            shutil.copy2(src, dest / name)
    entry.history.append({"attempt": n, "kind": kind, "state": entry.state, "failure": entry.failure,
                          "cause": cause, "reason": reason, "calls": calls, "archived": present})
    return dest


def retry(manifest: Manifest, run_dir: Path, session: str, *, cause: str, reason: str) -> Path:
    """Run a failed session again (1e spec Decision 32), keeping the first attempt. Allowed only for a `failed`
    session and only for an infrastructure cause: `api-error`, `harness-error`, or `no-aicad-call` (the trace
    must then be empty). A crash or hang that aicad caused (a native crash, a stuck build) stays a failure and
    is never retried. The session's project, report, usage, trace, gates and verdicts move to
    `attempts/<n>/`, the cause goes into the manifest's history for that session, and the session is `planned`
    again: `prepare` makes it afresh. The same rule holds for every arm."""
    run_dir = Path(run_dir)
    entry = manifest.entry(session)
    if entry.state != FAILED:
        raise HarnessError(f"session {session} is {entry.state}: only a failed session can be retried (one that "
                           f"returned is scored as it is; `collect --force` redoes its collection)")
    if cause not in RETRY_CAUSES:
        raise HarnessError(f"{cause!r} is not a cause a session may be re-run for; the causes are: "
                           + "; ".join(f"{k} ({v})" for k, v in RETRY_CAUSES.items())
                           + ". A crash or hang caused by aicad stays a failure.")
    if not reason or not reason.strip():
        raise HarnessError("a re-run needs its --reason: what happened, in words")
    if any(h.get("kind") == "retry" for h in entry.history):
        cause = next(h for h in entry.history if h.get("kind") == "retry").get("cause")
        raise HarnessError(f"session {session} has already been retried once ({cause}): a "
                           f"session is run again at most once, so a second failure stands")
    trace = session_dir(run_dir, session) / "trace.jsonl"
    log = read_trace(trace)
    calls = len(log.records)
    for number, record in enumerate(log.records, 1):
        codes = [c for c in [record.get("error"), *[d.get("code") for d in record.get("diagnostics") or ()
                                                    if isinstance(d, dict)]] if c in AICAD_FAILURES]
        if codes:
            raise HarnessError(f"session {session}: call {number} of its trace is an aicad failure ({codes[0]}): "
                               f"a crash or hang that aicad caused stays a failure and is never retried")
    if cause == "no-aicad-call":
        if not trace.is_file():
            raise HarnessError(f"session {session}: trace.jsonl does not exist, so nothing shows the session never "
                               f"called aicad (it may have bypassed bin/aicad); `prepare` makes an empty one for "
                               f"each session, and only an empty one counts")
        if calls or log.bad_lines:
            raise HarnessError(f"session {session}: the trace shows {calls or log.bad_lines} aicad call(s), so the "
                               f"session did not crash before its first: a crash after it may be aicad's, and stays "
                               f"a failure (use api-error or harness-error if the cause really was the service or "
                               f"the harness)")
    dest = archive(manifest, run_dir, entry, kind="retry", files=_ATTEMPT_FILES, move=True, cause=cause,
                   reason=reason.strip())
    if dest is None:  # nothing was on disk: still record the retry
        entry.history.append({"attempt": len(entry.history) + 1, "kind": "retry", "state": entry.state,
                              "failure": entry.failure, "cause": cause, "reason": reason.strip(), "calls": 0,
                              "archived": []})
        dest = session_dir(run_dir, session) / "attempts"
    clear_scoring(run_dir, entry)
    entry.state, entry.failure = "planned", None
    manifest.save_session(run_dir / "manifest.json", entry)
    return dest


def collection_notes(run_dir: Path, session: str, task: Task) -> list[str]:
    """What a collected session lacks, as notes: not a refusal, since a session without a project simply
    fails its gates, and one without a trace simply has nothing to measure."""
    sdir = session_dir(run_dir, session)
    notes = []
    for needed in ("project.toml", task.main):
        if not (sdir / "project" / needed).is_file():
            notes.append(f"{session}: project/{needed} is missing (the session will fail its gates)")
    trace = sdir / "trace.jsonl"
    if not trace.is_file() or trace.stat().st_size == 0:
        notes.append(f"{session}: trace.jsonl is {'missing' if not trace.is_file() else 'empty'} (no aicad call "
                     f"was recorded)")
    return notes


def status(manifest: Manifest) -> dict[str, int]:
    """The number of sessions in each state (states with none are left out; `failed` last)."""
    counts = {state: sum(1 for e in manifest.sessions if e.state == state) for state in ALL_STATES}
    return {state: n for state, n in counts.items() if n}
