"""`aicad jobs` (spec `2026-11-28-aicad-jobs-design.md` §2): the project's jobs (`aicad run TASK --async`,
`aicad.cli.run_command.start_job`) read, waited on, cancelled and cleared (`aicad.jobs`).

- `add_arguments(cmd)`, `cmd_jobs(args)`: `aicad jobs [show|wait|cancel|clear] [ID] [--json] [--tail N] [--timeout
  DUR]`. No verb lists the jobs, newest first, a line each: id, task, target, state, how long, then `(step i of n)`
  while running or a failed job's first failure. `show` prints the job, its steps' results so far and the last
  `--tail` lines of its log (20); `wait` blocks until the job ends or `--timeout` runs out, then prints what `show`
  prints; `cancel` stops it; `clear` removes the finished jobs' records. `--json`: `{"jobs": [<record>]}`, a job's
  record (with `"log"`, its last lines, for show and wait), `{"cleared": [ids], "running": [ids]}`.

Exit codes: 0; `wait` the job's own exit (1 for one cancelled or died), 4 when `--timeout` (0: no limit) ran out with it running; 2
for bad usage (no ID where one is needed, no such job, a bad `--timeout`)."""
import os
import sys
import time
from pathlib import Path

from aicad import jobs
from aicad.cli.run_command import print_json
from aicad.profile import find_root
from aicad.project_state import opener
from aicad.supervise import TimeoutSettingError, parse_timeout

HELP = ("the project's jobs (aicad run TASK --async): a line each, newest first; show ID, wait ID, cancel ID, or "
        "clear the finished ones (aicad help jobs)")
VERBS = ("show", "wait", "cancel", "clear")
TAIL = 20  # the log lines `show` and `wait` print by default
BLOCK = 1 << 16  # bytes of a log read at a time
WAITED_OUT = 4  # `jobs wait`'s exit when its --timeout ran out with the job still running


def add_arguments(cmd) -> None:
    """`aicad jobs`'s arguments (its `--json` comes from the parser's shared parent)."""
    cmd.add_argument("verb", nargs="?", choices=VERBS, help="what to do with a job (none: list them)")
    cmd.add_argument("id", nargs="?", type=int, help="the job's id (aicad jobs lists them)")
    cmd.add_argument("--tail", type=int, default=TAIL, metavar="N", help=f"show and wait: the last N lines of the "
                     f"job's log (default {TAIL}; 0 for none)")
    cmd.add_argument("--timeout", metavar="DUR", help="wait: stop waiting after this long (seconds, or a time like "
                     "90s, 20min or 2h; 0 for no limit), exit 4 when the job still runs")
    cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")


def cmd_jobs(args) -> int:
    """`aicad jobs ...` (see the module docstring)."""
    root = Path(args.root).resolve() if args.root else find_root(Path.cwd())
    if args.verb is None:
        found = jobs.listing(root)
        if args.json:
            print_json({"jobs": [job.record for job in found]})
        else:
            print("\n".join(row(job) for job in found) if found else "no jobs (aicad run TASK --async starts one)")
        return 0
    if args.verb == "clear":
        gone = jobs.clear(root)
        running = [job.id for job in jobs.listing(root) if job.state == jobs.RUNNING]
        if args.json:
            print_json({"cleared": gone, "running": running})
        else:
            print(f"cleared {len(gone)} finished job(s)" + (f"; kept {len(running)} running" if running else ""))
        return 0
    if args.id is None:
        print(f"aicad jobs {args.verb}: which job? (aicad jobs {args.verb} ID; aicad jobs lists them)", file=sys.stderr)
        return 2
    job = jobs.find(root, args.id)
    if job is None:
        print(f"aicad jobs {args.verb}: no job {args.id} (aicad jobs lists them)", file=sys.stderr)
        return 2
    if args.verb == "cancel":
        was = job.state
        job = jobs.cancel(job)
        print_json(job.record) if args.json else print(
            f"job {job.id} cancelled" if was == jobs.RUNNING else f"job {job.id} had already ended: {job.state}")
        return 0
    code = 0
    if args.verb == "wait":
        try:
            limit = (None if args.timeout is None else parse_timeout(args.timeout)) or None  # 0: no limit
        except TimeoutSettingError as err:
            print(f"aicad jobs wait: {err}", file=sys.stderr)
            return 2
        job = jobs.wait(job, limit)
        code = jobs.exit_code(job)
        code = WAITED_OUT if code is None else code
    lines = tail(job, args.tail)
    if args.json:
        print_json({**job.record, "log": lines})
    else:
        print("\n".join(show_lines(job, lines)))
    return code


def duration(job: jobs.Job, now: float | None = None) -> str:
    """How long `job` ran (or has run): `45s`, `12m`, `1h05m`."""
    started = job.record.get("started") or 0
    end = job.record.get("finished") or job.record.get("updated") if job.state != jobs.RUNNING else None
    seconds = max(0, int((end or (time.time() if now is None else now)) - started))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"


def detail(job: jobs.Job) -> str:
    """What a job's row says after its time: `(step i of n)` while it runs, a failed job's first failure, a dead
    job's pointer to its log."""
    record = job.record
    if job.state == jobs.RUNNING:
        return f"(step {record['step']} of {record['of']})" if record.get("step") else "(starting)"
    if job.state == jobs.DIED:
        return "its process ended without a record (see its log: aicad jobs show " + f"{job.id})"
    if job.state == jobs.FAILED:
        for step in record.get("steps") or []:
            said = step.get("failure") or (step.get("error") or {}).get("message")
            if said:
                return f"{step['task']}: {said}".splitlines()[0]
    return ""


def row(job: jobs.Job) -> str:
    """`aicad jobs`'s line for `job`."""
    record = job.record
    return (f"{job.id:>3}  {record.get('task', '?'):<10} {record.get('target', '?'):<18} {job.state:<9} "
            f"{duration(job):>5}  {detail(job)}").rstrip()


def tail(job: jobs.Job, lines: int) -> list[str]:
    """The last `lines` lines of `job`'s log ([] for 0 or none)."""
    if lines <= 0:
        return []
    end = b""
    try:
        with open(job.dir / jobs.LOG, "rb", opener=opener) as f:
            at = f.seek(0, os.SEEK_END)
            while at > 0 and end.count(b"\n") <= lines:  # from the end, a block at a time: a log may be large
                size = min(at, BLOCK)
                at = f.seek(at - size)
                end = f.read(size) + end
    except OSError:
        return []
    return end.decode("utf-8", errors="replace").splitlines()[-lines:]


def _step_line(step: dict) -> str:
    build = step.get("build")
    if step.get("error") is not None:
        said = f"error: {step['error'].get('code')}: {step['error'].get('message')}"
    elif build is None:
        said = "no result"
    else:
        said = "passed" if build.get("ok") else "partial" if (build.get("partial") or {}).get("passed") else "failed"
        said += " (up to date)" if step.get("up_to_date") else ""
        said += f": {step['failure']}" if step.get("failure") else ""
    return f"> {step['task']}: {step['target']} at {step['level']}: {said}"


def show_lines(job: jobs.Job, log: list[str]) -> list[str]:
    """`aicad jobs show`'s text: the job's row, its steps so far, and `log` (its last lines)."""
    record = job.record
    started = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(record.get("started") or 0))
    lines = [f"job {job.id}: {record.get('task')} on {record.get('target')}: {job.state} {duration(job)} "
             f"{detail(job)}".rstrip(),
             f"  started {started}; aicad {' '.join(record.get('argv') or [])}",
             *(_step_line(step) for step in record.get("steps") or [])]
    if log:
        lines += [f"--- its log, the last {len(log)} line(s) ({job.dir / jobs.LOG}) ---", *log]
    return lines


__all__ = ["HELP", "add_arguments", "cmd_jobs", "row", "show_lines"]
