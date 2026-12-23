"""`aicad run` (build tasks, spec `2026-11-28-aicad-build-tasks-design.md` §3): a project's task by name, its steps
(`aicad.tasks.plan`) each a build, and an export step's export after it, through `aicad.cli`'s own build and text form.

- `add_arguments(cmd, parse_override, parse_prefixes)`: the subcommand's arguments (`aicad.cli.parser` adds it).
- `run_tasks(args, build)`: the command. `build` is `aicad.cli._build` (validate, build through the project's cache,
  run the action: `(result, output, root, params)` or an exit code), passed in so this module never imports
  `aicad.cli`.
- `show_build(args, result, root)`: a build's text as `aicad build` prints it (`aicad.cli.cmd_build`'s too), and
  `project_cache(root)` the project's build cache (None outside a project).

No task lists the tasks (`aicad.tasks.listing`); `--dry-run` prints the build lines. A task runs its plan in order,
each step's fields under the line's flags (`aicad.tasks.with_flags`): a header per step (`> verify: parts/engine.py at
heavy`), `up to date` when it measured nothing (`aicad.tasks.up_to_date`), then what `aicad build` prints (`--brief`,
`--checks` and `--no-skills` pass through) and an export step's `aicad export` text (only after a full pass: a partial
build's export is not run). The first step that fails stops
the run, the rest listed as not run. In the `aicad` script (`args.supervise`, set by `aicad.cli.main`) each step runs
in a child of its own under its own limit (`aicad.supervise.supervised`: `--timeout`, else the task's timeout, else
`AICAD_TIMEOUT`, else 600s), so the run's own process never loads the kernel; from `main(argv)` in-process, unlimited.
Exit codes: the last step's, as `aicad build`'s (0, 1, 3 partial and passed); 2 for bad usage (a bad `[tasks]`, an
unknown task, no target, a bad timeout). `--json`: `{"task", "target", "steps": [{"task", "target", "level",
"up_to_date", "build": <build_summary>, "export"?: <export reply> or None (not run), "error"?}], "not_run", "ok"}`
(`"build": None` and an `"error"` for a step refused, stopped or crashed, forked or not; a failed build's step
also its `"failure"`, the first failure in one line). A forked step's record comes
back through a file under `<root>/.aicad/run/`, those of a run that died cleared at the next run's start.

`--async` (jobs, spec `2026-11-28-aicad-jobs-design.md`): the task, target and flags checked as above, then the run
started as a job of its own (`start_job`, `aicad.jobs`), or a running job of the same run returned (`--new` starts
another anyway); exit 0. The hidden `--job DIR` is the job's own run: it writes its record as it goes
(`aicad.jobs.Recorder`)."""
import argparse
import contextlib
import io
import json
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path

from aicad import jobs
from aicad.help.commands import BRIEF_HELP, NO_SKILLS_HELP
from aicad.diagnostics import ERROR, format_result
from aicad.jobs import Recorder
from aicad.levels import NAMES as LEVEL_NAMES
from aicad.profile import PROJECT_FILE, find_root
from aicad.replies import (
    build_summary,
    cards_lines,
    error_text,
    export_text,
    short_tree,
    skills_lines,
)
from aicad.settings import ProfileError
from aicad.supervise import (
    MAX_TIMEOUT,
    TimeoutSettingError,
    resolve_timeout,
    supervised,
)
from aicad.tasks import (
    NoTargetError,
    UnknownTaskError,
    build_line,
    header,
    listing,
    listing_lines,
    plan,
    read_tasks,
    step_exit,
    step_target,
    up_to_date,
    with_flags,
)

HELP = ("run a project's task by name (its [tasks] in project.toml, and the built-in build, check, verify and fab): its "
        "depends first, then its build, and its export; no task lists them (aicad help tasks)")
PARTIAL_EXIT = 3  # `aicad.cli`'s: a partial build whose checks that ran passed


def add_arguments(cmd: argparse.ArgumentParser, parse_override, parse_prefixes) -> None:
    """`aicad run`'s arguments (its `--json` and `--timeout` come from the parser's shared parents)."""
    cmd.add_argument("task", nargs="?", help="the task to run (aicad run lists them)")
    cmd.add_argument("target", nargs="?", help="the part file every step builds, relative to the root (default: the "
                     "task's target, else [tasks] target, else the one parts/*.py)")
    cmd.add_argument("-o", "--override", action="append", default=[], type=parse_override, metavar="KEY=VALUE",
                     help="override a parameter in every step (repeatable), laid over the task's overrides key by key")
    cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    cmd.add_argument("--debug", action="store_true", help="show the exception chain under each error")
    cmd.add_argument("--checks", action="store_true", help="also list the passing checks of each step")
    cmd.add_argument("--no-skills", action="store_true", help=NO_SKILLS_HELP)
    cmd.add_argument("--brief", action="store_true", help=BRIEF_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help="the check level, over the task's (a fab export stays heavy)")
    cmd.add_argument("--only", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...",
                     help="check-name prefixes to run, over the task's only")
    cmd.add_argument("--skip", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...",
                     help="check-name prefixes to leave out, over the task's skip")
    cmd.add_argument("--on", action="append", default=[], type=parse_prefixes, metavar="PATH,...",
                     help="part paths whose checks run, over the task's on")
    cmd.add_argument("--fail-fast", action="store_true", help="stop each step at its first failing check")
    cmd.add_argument("--no-fail-fast", action="store_true", help=argparse.SUPPRESS)  # a task's fail_fast off (a job's
    # own line, where the MCP run tool was given fail_fast=false)
    cmd.add_argument("--dry-run", action="store_true", help="print the build lines the task stands for; run nothing")
    cmd.add_argument("--async", dest="run_async", action="store_true", help="start the run as a job of its own, "
                     "detached, and return at once (a running job of the same task, target and flags is returned "
                     "instead); aicad jobs reads it (aicad help jobs)")
    cmd.add_argument("--new", action="store_true", help="with --async: start a new job even when the same run is "
                     "running")
    cmd.add_argument("--job", metavar="DIR", help=argparse.SUPPRESS)  # the job's folder: the run writes its record


def joined(groups: list[list[str]]) -> list[str] | None:
    """The prefixes of a repeated `--only` (`--skip`, `--on`), in order, or None when not given (`aicad.cli`'s
    too)."""
    return [p for group in groups for p in group] or None


def print_json(value) -> None:
    """`value` as one line of JSON (each command's `--json`)."""
    print(json.dumps(value, ensure_ascii=False))


def project_cache(root: Path):
    """`root`'s build cache (`aicad.cache.BuildCache.for_root`) when it holds `project.toml`, else None."""
    from aicad.cache import BuildCache

    return BuildCache.for_root(root) if (root / PROJECT_FILE).is_file() else None


def show_build(args, result, root) -> None:
    """`aicad build`'s text form of `result` (each `aicad run` step's too): with `--brief` the counts line, the
    failures and the warnings; else the short tree, the text form, `--only`'s analysis tables and the skills and
    cards blocks (unless `--no-skills`)."""
    if args.brief:  # the counts line, the failures and the warnings, each in full: no tree, info or skills blocks
        print(format_result(result, root=root, passed=args.checks, brief=True))
        return
    lines = [*(short_tree(result.tree) if result.tree else []), format_result(result, root=root, passed=args.checks)]
    if args.only:  # P4: `--only <kind>` prints `aicad analyse`'s tables, replayed from the facet store
        from aicad.analyse import scoped_tables

        lines += scoped_tables(result, project_cache(root))
    reply = result.to_dict()
    if not args.no_skills:  # D1: the cards block goes with it
        lines += [*skills_lines(reply["skills"]), *cards_lines(reply["cards"])]
    for line in lines:
        print(line)


def run_tasks(args, build) -> int:
    """`aicad run [TASK [TARGET]]` (see the module docstring)."""
    root = Path(args.root).resolve() if args.root else find_root(Path.cwd())
    try:
        tasks = read_tasks(root)
    except ProfileError as err:
        print(f"aicad run: {err}", file=sys.stderr)
        return 2
    if args.task is None:
        rows = listing(root, tasks)
        print_json({"tasks": rows}) if args.json else print("\n".join(listing_lines(rows)))
        return 0
    try:
        steps = [with_flags(task, level=args.level, only=joined(args.only), skip=joined(args.skip),
                            on=joined(args.on), fail_fast=_fail_fast(args), timeout=args.timeout,
                            overrides=dict(args.override)) for task in plan(tasks, args.task)]
        targets = [step_target(root, tasks, task, args.target) for task in steps]
        limits = [resolve_timeout(task.timeout) for task in steps]
    except (UnknownTaskError, NoTargetError, ProfileError, TimeoutSettingError) as err:
        print(f"aicad run: {err}", file=sys.stderr)
        return 2
    target = args.target or targets[-1]
    if args.fail_fast and args.no_fail_fast:
        print("aicad run: --fail-fast or --no-fail-fast, not both", file=sys.stderr)
        return 2
    if args.new and not args.run_async or args.run_async and (args.dry_run or args.job):
        print("aicad run: --new goes with --async, and --async with neither --dry-run nor --job", file=sys.stderr)
        return 2
    if args.run_async:
        return start_job(args, root, steps, targets)
    if args.dry_run:
        rows = [{"task": t.name, "target": tg, "level": t.level, "line": build_line(t, tg)}
                for t, tg in zip(steps, targets)]
        print_json({"task": args.task, "target": target, "steps": rows}) if args.json else print(
            "\n".join(row["line"] for row in rows))
        return 0
    records, code, not_run, failed = [], 0, [], None
    forked = getattr(args, "supervise", False)
    job = Recorder(args.job) if args.job else None
    if job:
        job.begin(len(steps))
    with _record_dir(root) if forked else contextlib.nullcontext(None) as run_dir:
        for i, (task, step_on, limit) in enumerate(zip(steps, targets, limits)):
            if job:
                job.step(i)
            if not args.json:
                print(header(task, step_on), flush=True)
            if forked:
                code, record = _supervised_step(args, task, step_on, root, limit, build, folder=run_dir)
            else:
                code, record = _run_step(args, task, step_on, root, build)
            records.append(record)
            if job:
                job.steps(records)
            if code not in (0, PARTIAL_EXIT):
                not_run, failed = [t.name for t in steps[i + 1:]], task.name
                break
    if args.json:
        print_json({"task": args.task, "target": target, "steps": records, "not_run": not_run,
                     "ok": code == 0 and not not_run})
    elif not_run:
        print(f"not run: {', '.join(not_run)} ({failed} failed)")
    if job:
        sys.stdout.flush()
        job.end(code)
    return code


def _fail_fast(args) -> bool | None:
    """`--fail-fast` True, `--no-fail-fast` False (over a task's `fail_fast = true`), else None (the task's own)."""
    return True if args.fail_fast else False if args.no_fail_fast else None


def _flags(args) -> tuple[list[str], list[str]]:
    """`(the flags that change what runs, those that change only the log)` of a parsed `aicad run`, as its line
    (`aicad.jobs.run_flags`: the MCP `run` tool's in the same order)."""
    runs = jobs.run_flags(level=args.level, only=joined(args.only), skip=joined(args.skip), on=joined(args.on),
                          overrides=args.override, fail_fast=_fail_fast(args), timeout=args.timeout)
    looks = [flag for flag, on in (("--checks", args.checks), ("--brief", args.brief), ("--no-skills", args.no_skills),
                                   ("--debug", args.debug)) if on]
    return runs, looks


def start_job(args, root: Path, steps: list, targets: list[str]) -> int:
    """`aicad run TASK --async`, once `run_tasks` has checked the task, target and flags: the job's own `aicad run`
    line (the task, the target relative to the root, `--root`, every flag) started (`aicad.jobs.start`), or the running job whose
    key is this run's (the task, each step's target and the flags that change what runs: not `--checks`, `--brief`,
    `--no-skills` or `--debug`, which change only its log) returned (`--new` starts another anyway). Prints `job N
    started: ...` or `job N already running: ...` (`--json`: the job's record); exit 0. Exit 2 where there are no
    process groups (Windows: `aicad.jobs.SUPPORTED`)."""
    if not jobs.SUPPORTED:
        print(f"aicad run: {jobs.UNSUPPORTED}", file=sys.stderr)
        return 2
    runs, looks = _flags(args)
    argv = jobs.run_argv(args.task, args.target, root, runs, looks)
    key = jobs.run_key(args.task, targets, runs, root)
    target = jobs.job_target(args.target or targets[-1], root)
    job, started = jobs.start(root, argv, task=args.task, target=target, key=key, reuse=not args.new)
    if args.json:
        print_json(job.record)
    elif started:
        print(f"job {job.id} started: {args.task} on {target} at {steps[-1].level} (aicad jobs show {job.id}; "
              f"aicad jobs wait {job.id})")
    else:
        print(f"job {job.id} already running: {job.record['task']} on {job.record['target']} (aicad jobs show "
              f"{job.id}; --new starts another)")
    return 0


NO_RECORD = "no-record"  # a step whose process ended without saying what it did
REFUSED = "bad-request"  # a step's build the request validation refuses (the MCP server's `BAD_REQUEST_CODE`)


def _record(task, target: str, **fields) -> dict:
    """A step's `--json` record: `{"task", "target", "level", "up_to_date", "build"}` and `fields` over them."""
    return {"task": task.name, "target": target, "level": task.level, "up_to_date": False, "build": None, **fields}


def _run_step(args, task, target: str, root: Path, build) -> tuple[int, dict]:
    """One step: `task`'s build of `target` (its text printed as `aicad build`'s, under `up to date` when it measured
    nothing), then its export when it has one and the build passed in full (exit 0: a partial build's export is not
    run, `"export": None` and a line saying so; `aicad export`'s text). `(exit code, the step's --json record)`; a
    request the build refuses exits 2, its record `"build": None` with the refusal as `"error"` (as the forked
    path's, which hands this record back)."""
    step = argparse.Namespace(target=target, root=str(root), override=list(task.overrides.items()), debug=args.debug,
                              level=task.level, trace=None, json=False, checks=args.checks, brief=args.brief,
                              no_skills=args.no_skills, only=[list(task.only)] if task.only else [], refusal=None)
    built = build(step, "build", checks=args.checks, only=list(task.only) or None, skip=list(task.skip) or None,
                  on=list(task.on) or None, fail_fast=task.fail_fast)
    if isinstance(built, int):
        return built, _refused(task, target, step)
    result, _, built_root, _ = built
    reply = result.to_dict()
    summary = build_summary(reply)
    fresh = up_to_date(result)
    record = _record(task, target, up_to_date=fresh, build=summary)
    if not args.json:
        if fresh:
            print("up to date")
        show_build(step, result, built_root)
    code = step_exit(summary)
    if code == 1:  # a job's list names the first failure (`aicad jobs`)
        record["failure"] = first_failure(reply)
    if task.export is None or code == 1:
        return code, record
    if code != 0:  # a partial build (exit 3): an export runs only after a full pass, as `build_line`'s `&&`
        record["export"] = None
        if not args.json:
            print(f"{task.export} export not run: a partial build (an export runs only after a full pass)")
        return code, record
    built = build(step, "export", format=task.export, part=None, out_dir=None, each=False, checks=None)
    if isinstance(built, int):
        record["export"] = None
        return built, {**record, "error": _refused(task, target, step)["error"]}
    result, out, built_root, _ = built
    record["export"] = {**out, "build": build_summary(result.to_dict())}
    if not args.json:
        print("\n".join(error_text(out["error"]) if "error" in out else export_text(out)))
        if not result.ok:
            print(format_result(result, root=built_root))
    return (1 if ("error" in out or not result.ok) else 0), record


def first_failure(reply: dict) -> str | None:
    """A failed build's first failure in one line (a `result.to_dict()`): its first error diagnostic, `code:
    message`, else its first failing check, `name: message`; None when it has neither."""
    error = next((d for d in reply["diagnostics"] if d["level"] == ERROR and d.get("suppressed_reason") is None), None)
    if error is not None:
        return f"{error['code']}: {error['message']}".splitlines()[0]
    check = next((c for c in reply["checks"] if c["status"] != "pass"), None)
    return None if check is None else f"{check['name']}: {check['message']}".splitlines()[0]


def _refused(task, target: str, step) -> dict:
    """The record of a step whose build (or export) request was refused: `"build": None`, its `"error"`."""
    message = step.refusal or "the build refused the request"
    return _record(task, target, error={"code": REFUSED, "message": message})


_RECORD_FILE = re.compile(r"^\d+-[0-9a-f]+\.json$")


def records_dir(root: Path) -> Path | None:
    """Where a forked step's child hands its record back inside a project: `<root>/.aicad/run/` (the build cache's
    folder), else None (a private temporary directory is created per run). Each file is `<run's pid>-<hex>.json`."""
    if (root / PROJECT_FILE).is_file():
        return root / ".aicad" / "run"
    return None


@contextlib.contextmanager
def _record_dir(root: Path):
    """Yield `<root>/.aicad/run/` (cleared of dead runs) inside a project unless it is a symlink; otherwise yield a
    private `0700` temporary directory removed on exit."""
    folder = records_dir(root)
    if folder is not None:
        clear_stale(folder)
        if not folder.is_symlink():
            folder.mkdir(parents=True, exist_ok=True)
            yield folder
            return
    with tempfile.TemporaryDirectory(prefix="aicad-run-") as tmp:
        yield Path(tmp)


def clear_stale(folder: Path | None) -> None:
    """Remove the records left in `folder` by a run that died (by a signal, before its `finally`): each non-symlink
    `<pid>-<hex>.json` file whose run's process is gone. Never raises."""
    if folder is None or folder.is_symlink() or not folder.is_dir():
        return
    try:
        entries = list(folder.iterdir())
    except OSError:
        return
    for file in entries:
        if file.is_symlink() or not _RECORD_FILE.fullmatch(file.name) or not file.is_file():
            continue
        pid = int(file.name.partition("-")[0])
        if _alive(pid):
            continue
        with contextlib.suppress(OSError):
            file.unlink()


def _alive(pid: int) -> bool:
    """Whether process `pid` is running (one of another user's counts). Where signal 0 is no probe (Windows, whose
    `os.kill` ends the process), every pid counts as running."""
    if pid == os.getpid() or not hasattr(os, "killpg"):
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def _supervised_step(args, task, target: str, root: Path, limit: float | None, build,
                     *, folder: Path | None = None) -> tuple[int, dict]:
    """`_run_step` in a child of its own under `limit` (`supervise.supervised`; None: no limit, still forked, so the
    kernel never loads in this process and every later step forks too). The child hands its record back through a
    file in `folder` (or `_record_dir(root)`); a step the parent stopped (`kernel-timeout`) or saw crash is a record
    made from the parent's report, its text form printed as `aicad build`'s (with `--json`, read back from its JSON)."""
    with _record_dir(root) if folder is None else contextlib.nullcontext(folder) as run_dir:
        path = run_dir / f"{os.getpid()}-{secrets.token_hex(6)}.json"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | (os.O_NOFOLLOW if hasattr(os, "O_NOFOLLOW") else 0)
        fd = os.open(path, flags, 0o600)
        os.close(fd)

        def child() -> int:
            code, record = _run_step(args, task, target, root, build)
            with tempfile.NamedTemporaryFile(dir=run_dir, prefix=f".{os.getpid()}-", suffix=".tmp",
                                             delete=False, mode="w", encoding="utf-8") as tmp:
                tmp_name = tmp.name
                try:
                    tmp.write(json.dumps(record))
                except BaseException:
                    Path(tmp_name).unlink(missing_ok=True)
                    raise
            try:
                os.replace(tmp_name, path)
            except BaseException:
                Path(tmp_name).unlink(missing_ok=True)
                raise
            return code

        report = io.StringIO()
        try:
            with contextlib.redirect_stdout(report) if args.json else contextlib.nullcontext():
                code = supervised(child, timeout=MAX_TIMEOUT if limit is None else limit, command="run", target=target,
                                  root=str(root), json_out=args.json, debug=args.debug)
            try:
                written = path.read_text(encoding="utf-8")
            except OSError:
                written = ""
        finally:
            path.unlink(missing_ok=True)
    if written:
        try:
            return code, json.loads(written)
        except ValueError:
            pass
    record = _record(task, target)
    lines = report.getvalue().strip().splitlines()
    if lines:  # --json: the parent's report, `{"schema", "error", "build"}`
        try:
            reply = json.loads(lines[-1])
        except ValueError:
            reply = None
        if isinstance(reply, dict):
            record["build"], record["error"] = reply.get("build"), reply.get("error")
            return code, record
    record["error"] = {"code": NO_RECORD,
                       "message": f"the step ended with exit code {code} and left no readable record"}
    return code, record


__all__ = ["HELP", "add_arguments", "first_failure", "joined", "print_json", "project_cache", "run_tasks",
           "show_build", "start_job"]
