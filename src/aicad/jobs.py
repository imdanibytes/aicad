"""Jobs (spec `2026-11-28-aicad-jobs-design.md`): an `aicad run` in a process of its own, detached from the terminal,
its record under the project's cache, read by `aicad jobs` (`aicad.cli.jobs_command`) and the MCP `jobs` tool.

- `jobs_dir(root)`: `<root>/.aicad/jobs/`, a folder per job (`<id>/`) holding `job.json` (`{"id", "task", "target",
  "argv", "key", "pid", "started", "updated", "finished", "state", "exit", "steps", "step", "of"}`, plus `"cancel"`
  once a cancel was asked) and `log.txt` (the run's stdout and stderr). A record is always written whole
  (`aicad.whole.replace`), so a reader never sees half of one; a change to it (`update`) is made under the job's
  `lock` file (`aicad.whole.locked`), so two writers never lose each other's fields. Ids count up per project (`last`, under the
  jobs folder's own lock, and the folder made with `os.mkdir`): a cleared job's id is never handed out again.
- `start(root, argv, task=, target=, key=)`: the next id and its folder, then `aicad run ... --job <folder>` started
  as the `aicad` script runs it (`aicad.cli.main()` reading `sys.argv`, so each step is supervised under its own
  limit) in a new session (`start_new_session`: closing the shell or ending the caller doesn't end it), stdin from
  `/dev/null`, its output in the log. With `reuse`, a running job of equal `key` (`same`) is returned instead (checked
  under the same lock as the id, so two starters never both start it). The 50 newest finished jobs are kept (`KEEP`;
  `prune`, at each start).
- States (`STATES`): `running`, `passed` (exit 0), `partial` (exit 3), `failed` (any other exit), `cancelled`, and
  `died`: the record says running but its process is gone (a crash past `aicad run`'s own handling, a kill, the
  machine restarted). Never stored stale: `read` checks a running job's process group each time (`state_of`,
  `alive`: running while any process of it is left, a step's child outliving its leader too); a record whose starter
  died before writing its pid reads `died` after `START_GRACE` seconds.
- `Recorder`: the run's side (`aicad run --job DIR`): the step running (`step`/`of`), each step's record as it ends,
  and the end state and exit; SIGTERM between steps ends the run, recorded `cancelled` (during a step, the step's
  supervisor ends the run by the signal itself, and `cancel` records it).
- `cancel(job)`: SIGTERM to the job's process group, SIGKILL after `GRACE` seconds, then `cancelled`. `wait(job,
  timeout)`: polls the record every `POLL` seconds until it ends (or the limit). `clear(root)`: removes the finished
  jobs, never a running one. `exit_code(job)`: `aicad jobs wait`'s exit.
- `job_target(target, root)`: a target as the job's run (working in the root) names it; `run_argv` and `run_key` use
  it. Where there are no process groups (`SUPPORTED` false: Windows) no job starts and nothing is signalled.

Pure Python: never imports the kernel (nor `aicad.cli`)."""
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from aicad import whole
from aicad.project_state import opener, own
from aicad.whole import locked

RUNNING, PASSED, PARTIAL, FAILED, CANCELLED, DIED = "running", "passed", "partial", "failed", "cancelled", "died"
STATES = (RUNNING, PASSED, PARTIAL, FAILED, CANCELLED, DIED)
FINISHED = STATES[1:]
RECORD, LOG, LOCK, LAST = "job.json", "log.txt", "lock", "last"
KEEP = 50  # the newest finished jobs kept; older ones are cleared when a job starts
GRACE = 5.0  # seconds between `cancel`'s SIGTERM and its SIGKILL
KILL_WAIT = 10.0  # the longest `cancel` waits for the process to go after SIGKILL
POLL = 0.25  # seconds between `wait`'s reads of the record
PARTIAL_EXIT = 3
SCRIPT = ("import sys; from aicad.cli import main; from aicad.jobs import run_job; "
          "sys.exit(run_job(main))")  # the `aicad` script's entry, as `-c`, its exit recorded (`run_job`)
START_GRACE = 60.0  # seconds a record may go without its pid (its starter died first) before it reads died
SUPPORTED = hasattr(os, "fork") and hasattr(os, "killpg")  # process groups: no jobs without them (Windows)
UNSUPPORTED = "jobs need process groups (os.fork and os.killpg), which this platform lacks: run without --async"
PROC = "/proc"  # where processes are read (a path; none on macOS: `ps` is read instead)

_children: dict[int, subprocess.Popen] = {}  # the jobs this process started, polled (so reaped) as they are read


@dataclass(frozen=True)
class Job:
    """A job's folder and its record as read (its `state` the live one: `state_of`)."""

    dir: Path
    record: dict

    @property
    def id(self) -> int:
        return self.record["id"]

    @property
    def state(self) -> str:
        return self.record["state"]


def jobs_dir(root) -> Path:
    """`<root>/.aicad/jobs`: the project's jobs, a folder each (`LinkedStateError` when a link stands in its place:
    another project's jobs are not this one's)."""
    return own(Path(root) / ".aicad" / "jobs")


def state_of(stored, alive: bool | None, cancel_asked: bool) -> str:
    """The live state of a record whose stored state is `stored`, its process `alive` (None: not known yet, as before
    its pid is written), and a cancel asked or not: an end state as stored; `running` while the process is (or may be)
    alive; once it is gone, `cancelled` when a cancel was asked, else `died`. A stored state that is none of
    `STATES` (a record from elsewhere) reads `died`. Total: one of `STATES` for any input."""
    if stored in FINISHED:
        return stored
    if stored != RUNNING:
        return DIED
    if alive is not False:
        return RUNNING
    return CANCELLED if cancel_asked else DIED


def state_for_exit(code: int) -> str:
    """The end state of a run that exited `code`: 0 passed, 3 partial, anything else failed."""
    return PASSED if code == 0 else PARTIAL if code == PARTIAL_EXIT else FAILED


def exit_code(job: Job) -> int | None:
    """`aicad jobs wait`'s exit for `job`: the run's own exit (0, 3, 1, ...), 1 for a job cancelled or died, None
    while it runs."""
    if job.state == RUNNING:
        return None
    if job.state in (CANCELLED, DIED):
        return 1
    code = job.record.get("exit")
    return code if isinstance(code, int) else 1


def alive(pid, folder: Path | None = None) -> bool:
    """Whether the job whose process is `pid` is running: any live process left in its process group (the job runs
    in a session of its own, so the group's id is `pid`; a step's forked child outlives a leader killed outright, and
    the job is running while it does). A child this process started is polled first (so reaped once it ends). With
    `folder`, one of the group must be the job's run (its command line names the job's folder, and a forked step keeps
    it): a pid the system handed out again, or one a record made up, is not the job. Read from `/proc` where there is one (`PROC`), else from `ps`; never signals a process
    (where there is no process group, Windows: only a child of ours is known running)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    child = _children.get(pid)
    if child is not None and child.poll() is not None:
        _children.pop(pid, None)
    if not SUPPORTED:
        return child is not None and child.poll() is None
    members = _group(pid)
    if members is None:  # neither /proc nor ps: signal 0 to the group (a zombie or a reused pid reads alive)
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    if not members:
        return False
    return folder is None or any(_runs_job(words(), Path(folder)) for words in members.values())


def _group(pgid: int) -> dict | None:
    """The live (not zombie) processes of process group `pgid`: `{pid: a call giving its command line's words}`, from
    `/proc` (`PROC`) or, without it, `ps`; None when neither can be read."""
    proc = Path(PROC)
    if proc.is_dir():
        members = {}
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rpartition(")")[2].split()
            except OSError:
                continue  # gone since the listing
            if len(fields) > 2 and fields[2] == str(pgid) and fields[0] not in ("Z", "X"):
                members[int(entry.name)] = lambda entry=entry: _cmdline(entry)
        return members
    rows = _ps("-A", "-o", "pid=,pgid=,stat=")
    if rows is None:
        return None
    members = {}
    for row in rows.splitlines():
        words = row.split()
        if len(words) >= 3 and words[1] == str(pgid) and not words[2].startswith("Z") and words[0].isdigit():
            members[int(words[0])] = lambda pid=int(words[0]): _ps_command(pid)
    return members


def _runs_job(argv: list[bytes], folder: Path) -> bool:
    """Whether a command line (its words) is the run of the job in `folder`: its `--job DIR` names that folder,
    however either is spelled."""
    named = [argv[i + 1] for i, word in enumerate(argv[:-1]) if word == b"--job"]
    try:
        return any(os.path.samefile(os.fsdecode(name), folder) for name in named)
    except OSError:
        return False


def _cmdline(entry: Path) -> list[bytes]:
    try:
        return (entry / "cmdline").read_bytes().split(b"\0")
    except OSError:
        return []


def _ps(*args: str) -> str | None:
    """`ps ARGS`'s output, or None when `ps` cannot run."""
    try:
        done = subprocess.run(["ps", *args], capture_output=True, text=True, timeout=KILL_WAIT, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout


def _ps_command(pid: int) -> list[bytes]:
    """Process `pid`'s command line as `_runs_job` reads it, from `ps` (no `/proc`): the words up to the last `--job`,
    then the rest whole (a job's folder is its last word, and may hold spaces)."""
    line = (_ps("-ww", "-o", "command=", "-p", str(pid)) or "").strip()
    head, sep, folder = line.rpartition(" --job ")
    if not sep:
        return [os.fsencode(word) for word in line.split()]
    return [*(os.fsencode(word) for word in head.split()), b"--job", os.fsencode(folder)]


# --- the record ---------------------------------------------------------------------------------------


def _load(folder: Path) -> dict | None:
    """The record in `folder`, or None: unreadable, a link on the way to it, or another job's (its id not the
    folder's name)."""
    try:
        with open(Path(folder) / RECORD, encoding="utf-8", opener=opener) as f:
            record = json.load(f)
    except (OSError, ValueError):
        return None
    mine = isinstance(record, dict) and isinstance(record.get("id"), int) and str(record["id"]) == Path(folder).name
    return record if mine else None


def write(folder: Path, record: dict) -> None:
    """`record` as `folder`'s `job.json`, whole (`aicad.whole.replace`)."""
    whole.replace(Path(folder) / RECORD, json.dumps(record))


def update(folder: Path, **fields) -> dict | None:
    """Lay `fields` over `folder`'s record (and `updated` now), under the job's lock: the record written, or None when
    there is none to change."""
    folder = Path(folder)
    with locked(folder / LOCK):
        record = _load(folder)
        if record is None:
            return None
        record.update(fields, updated=time.time())
        write(folder, record)
        return record


def read(folder: Path) -> Job | None:
    """The job in `folder` with its live state (`state_of`), or None when it holds no readable record."""
    record = _load(folder)
    if record is None:
        return None
    pid = record.get("pid")
    if isinstance(pid, int) and pid in _children:
        alive(pid)  # reap an ended child of ours, whatever its record says
    if record.get("state") == RUNNING:
        live = alive(pid, Path(folder)) if pid is not None else _starting(record)
        if live is False:  # it may have written its end and exited since the record was read: read it again
            again = _load(folder)
            if again is not None and again.get("state") != RUNNING:
                record, live = again, False
    else:
        live = False
    record["state"] = state_of(record.get("state"), live, "cancel" in record)
    return Job(Path(folder), record)


def _starting(record: dict) -> bool | None:
    """A running record with no pid yet: None (its process may be starting) for `START_GRACE` seconds after its
    `started`, then False (its starter died before writing the pid)."""
    started = record.get("started")
    if isinstance(started, (int, float)) and not isinstance(started, bool) and time.time() - started < START_GRACE:
        return None
    return False


def listing(root) -> list[Job]:
    """The project's jobs, newest (highest id) first."""
    base = jobs_dir(root)
    try:
        folders = [f for f in base.iterdir() if f.name.isdigit() and f.is_dir()]
    except OSError:
        return []
    jobs = [job for job in (read(f) for f in folders) if job is not None]
    return sorted(jobs, key=lambda job: job.id, reverse=True)


def find(root, job_id: int) -> Job | None:
    """Job `job_id` of the project, or None."""
    return read(jobs_dir(root) / str(job_id))


def same(root, key) -> Job | None:
    """The newest running job whose `key` (a run's task, targets and flags) equals `key`, or None."""
    return next((job for job in listing(root) if job.state == RUNNING and job.record.get("key") == key), None)


# --- starting -----------------------------------------------------------------------------------------


def run_flags(*, level: str | None = None, only=None, skip=None, on=None, overrides=None,
              fail_fast: bool | None = None, timeout: float | None = None) -> list[str]:
    """The flags of an `aicad run` line that change what it runs, in one order whoever starts it (`aicad run --async`,
    the MCP `run` tool), so the same run has the same `run_key`: `--level`, `--only`/`--skip`/`--on` each once with
    its prefixes joined by commas, `-o KEY=VALUE` per override, `--fail-fast` (fail_fast True) or `--no-fail-fast`
    (False: over a task's `fail_fast = true`; None: the task's own), `--timeout`."""
    flags = ["--level", level] if level else []
    for flag, prefixes in (("--only", only), ("--skip", skip), ("--on", on)):
        flags += [flag, ",".join(prefixes)] if prefixes else []
    items = overrides.items() if isinstance(overrides, dict) else overrides or ()
    flags += [part for key, value in items for part in ("-o", f"{key}={value}")]
    flags += ["--fail-fast"] if fail_fast else ["--no-fail-fast"] if fail_fast is False else []
    flags += ["--timeout", repr(timeout)] if timeout is not None else []
    return flags


def job_target(target: str, root) -> str:
    """`target` as a job's own run names it, relative to `root` (the job runs with the root as its working directory):
    a relative file is the root's, else (with the root holding no such file) the working directory's when that one
    exists, as `aicad.project.resolve_target` reads it, so `aicad run build local.py --async` from a folder below the
    root names the same file; kept absolute when it lies outside the root; `:Class` kept. Never read as a flag of the
    job's line: a file named `-x.py` is `./-x.py`."""
    file, sep, name = target.rpartition(":")
    if not (sep and name.isidentifier()):
        file, name = target, ""
    path = Path(file)
    if not path.is_absolute():
        path = Path.cwd() / path if not (Path(root) / path).is_file() and path.is_file() else Path(root) / path
    path = path.resolve()
    try:
        file = path.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        file = str(path)
    file = f"./{file}" if file.startswith("-") else file
    return file + (f":{name}" if name else "")


def run_key(task: str, targets: list[str], flags: list[str], root) -> dict:
    """A run's key (`same`'s): its task, each step's target (relative to `root`: `job_target`) and the flags that
    change what runs (`run_flags`)."""
    return {"task": task, "targets": [job_target(target, root) for target in targets], "flags": list(flags)}


def run_argv(task: str, target: str | None, root, flags: list[str], looks=()) -> list[str]:
    """A job's own `aicad run` line: the task, the target given relative to `root` (`job_target`; None: the task's
    own), `--root`, the flags that change what runs, then `looks` (those that change only its log: `--checks`,
    `--brief`, `--no-skills`, `--debug`)."""
    return ["run", task, *([job_target(target, root)] if target else []), "--root", str(root), *flags, *looks]


def _next_folder(base: Path) -> tuple[int, Path]:
    """The next id and its new folder (under the jobs folder's lock): one past the highest ever handed out."""
    try:
        with open(base / LAST, opener=opener) as f:
            last = int(f.read().strip() or 0)
    except (OSError, ValueError):
        last = 0
    taken = [int(f.name) for f in base.iterdir() if f.name.isdigit()]
    job_id = max([last, *taken]) + 1
    while True:
        try:
            (base / str(job_id)).mkdir()
            break
        except FileExistsError:
            job_id += 1
    with open(base / LAST, "w", opener=opener) as f:
        f.write(str(job_id))
    return job_id, base / str(job_id)


def allocate(root) -> tuple[int, Path]:
    """The next id of the project's jobs and its new, empty folder, safe across processes (`start`'s own)."""
    base = jobs_dir(root)
    base.mkdir(parents=True, exist_ok=True)
    with locked(base / LOCK):
        return _next_folder(base)


def start(root, argv: list[str], *, task: str, target: str, key=None, reuse: bool = False,
          env: dict | None = None) -> tuple[Job, bool]:
    """Start `aicad <argv> --job <folder>` as a job of the project at `root` (see the module docstring): `(the job,
    True)`; with `reuse`, `(the running job of equal key, False)` when there is one. The finished jobs past the newest
    `KEEP` are cleared first. A process that cannot start leaves its job `failed`, the reason in its log. The record,
    the process and its pid are made under the job's lock, so whoever changes the record (`cancel`) finds the pid of
    the process it stands for."""
    root = Path(root)
    base = jobs_dir(root)
    base.mkdir(parents=True, exist_ok=True)
    for pid in list(_children):  # those that ended since: none stays a zombie because nobody read its job
        alive(pid)
    with locked(base / LOCK):
        _remove(_finished(root)[KEEP:])
        running = same(root, key) if reuse else None
        if running is not None:
            return running, False
        job_id, folder = _next_folder(base)
        with locked(folder / LOCK):
            now = time.time()
            record = {"id": job_id, "task": task, "target": target, "argv": list(argv), "key": key, "pid": None,
                      "started": now, "updated": now, "finished": None, "state": RUNNING, "exit": None,
                      "steps": [], "step": None, "of": None}
            write(folder, record)
            command = [sys.executable, "-c", SCRIPT, *argv, "--job", str(folder)]
            with open(folder / LOG, "ab", opener=opener) as log:
                try:
                    proc = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                            stderr=subprocess.STDOUT, start_new_session=True)
                except OSError as err:
                    log.write(f"aicad jobs: the job could not start: {err}\n".encode())
                    record.update(state=FAILED, exit=1, finished=time.time())
                else:
                    _children[proc.pid] = proc
                    record.update(pid=proc.pid)
            write(folder, record)
    return read(folder), True


def _finished(root) -> list[Job]:
    return [job for job in listing(root) if job.state != RUNNING]


def prune(root, keep: int = KEEP) -> list[int]:
    """Clear the finished jobs past the newest `keep`: the ids removed."""
    base = jobs_dir(root)
    if not base.is_dir():
        return []
    with locked(base / LOCK):
        return _remove(_finished(root)[keep:])


def clear(root) -> list[int]:
    """Remove every finished job's folder (never a running job's): the ids removed."""
    return prune(root, keep=0)


def _remove(jobs: list[Job]) -> list[int]:
    gone = []
    for job in jobs:
        shutil.rmtree(job.dir, ignore_errors=True)
        if not job.dir.exists():
            gone.append(job.id)
    return gone


# --- waiting and cancelling ---------------------------------------------------------------------------


def wait(job: Job, timeout: float | None = None, poll: float = POLL, stop: threading.Event | None = None) -> Job:
    """`job` once it has ended, or as it stands when `timeout` seconds (None: no limit) have passed or `stop` is set
    (by another thread, for a caller that no longer waits): its record read every `poll` seconds."""
    stop = threading.Event() if stop is None else stop
    deadline = None if timeout is None else time.monotonic() + timeout
    while True:
        now = read(job.dir) or job
        if now.state != RUNNING:
            return now
        left = None if deadline is None else deadline - time.monotonic()
        if left is not None and left <= 0:
            return now
        if stop.wait(poll if left is None else min(poll, left)):
            return now


def cancel(job: Job, grace: float = GRACE) -> Job:
    """Stop a running `job`: the cancel noted in its record, SIGTERM to its process group, SIGKILL after `grace`
    seconds, then its state `cancelled` (unless it ended first). A job that has ended is returned as it is."""
    now = read(job.dir) or job
    if now.state != RUNNING:
        return now
    asked = update(job.dir, cancel=time.time()) or now.record  # once a `start` still making the process is done
    pid = asked.get("pid")
    if isinstance(pid, int) and alive(pid, job.dir):
        _signal_group(pid, signal.SIGTERM)
        if not _gone(pid, job.dir, grace):
            _signal_group(pid, signal.SIGKILL)
            _gone(pid, job.dir, KILL_WAIT)
    with locked(job.dir / LOCK):
        record = _load(job.dir)
        if record is not None and record.get("state") == RUNNING:
            record.update(state=CANCELLED, finished=time.time(), updated=time.time())
            write(job.dir, record)
    return read(job.dir) or now


def _signal_group(pid: int, signum: int) -> None:
    if not SUPPORTED:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signum)  # its own session: its group's id is its pid


def _gone(pid: int, folder: Path, within: float) -> bool:
    deadline = time.monotonic() + within
    while alive(pid, folder):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


def reap(timeout: float = KILL_WAIT) -> None:
    """Wait for every job this process started to end (killing the group of one still running after `timeout`
    seconds), so none is left a zombie (the tests' fixtures)."""
    for pid, proc in list(_children.items()):
        try:
            proc.wait(timeout)
        except subprocess.TimeoutExpired:
            _signal_group(pid, signal.SIGKILL)
            proc.wait(KILL_WAIT)
        _children.pop(pid, None)


def run_job(main) -> int:
    """A job's process: `main()` (`aicad.cli.main`, reading `sys.argv`, whose last word is the job's folder), then
    its exit recorded when the run ended without writing its own end state (`Recorder.end`): it stopped before
    `Recorder.begin` (a bad `[tasks]`, an unknown task, no target, a bad flag: exit 2) or crashed. The exit is
    `main`'s, a `SystemExit`'s code, 143 for a SIGTERM between steps (`Terminated`), or 1 for an exception (its
    traceback in the log)."""
    folder, pid = Path(sys.argv[-1]), os.getpid()
    try:
        code = main()
    except Terminated as stop:
        code = 128 + stop.signum
    except SystemExit as err:
        code = err.code if isinstance(err.code, int) else 0 if err.code is None else 1
    except Exception:  # noqa: BLE001 builtin-ok: a crash past aicad run's own handling is the job's failure, recorded below
        import traceback

        traceback.print_exc()
        code = 1
    code = code if isinstance(code, int) else 1
    if os.getpid() == pid:  # never a forked step's child, should one return this far
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # the end is being recorded; `cancel` has SIGKILL after it
        sys.stdout.flush()
        ended(folder, code)
    return code


def ended(folder: Path, code: int) -> None:
    """Record that `folder`'s run exited `code` (`state_for_exit`; SIGTERM's is `cancelled`), only while its record
    still says running: a late signal never undoes the end the run wrote."""
    with contextlib.suppress(OSError), locked(Path(folder) / LOCK):
        record = _load(Path(folder))
        if record is not None and record.get("state") == RUNNING:
            now = time.time()
            stopped = code == 128 + signal.SIGTERM
            record.update(state=CANCELLED if stopped else state_for_exit(code), exit=None if stopped else code,
                          finished=now, updated=now, step=None)
            write(Path(folder), record)


# --- the run's side -----------------------------------------------------------------------------------


class Terminated(BaseException):
    """SIGTERM reached a job's run between steps: raised by its handler, so `run_job` writes the record once whatever
    was under way has unwound, never the handler."""

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


class Recorder:
    """`aicad run --job DIR`'s record writer: `begin(of)` (its pid, the steps' count, SIGTERM handled), `step(i)`
    before each step, `steps(records)` after each, `end(code)` at the end."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.pid = os.getpid()

    def begin(self, of: int) -> None:
        """Raises `Terminated` when a cancel was asked before the run got here."""
        signal.signal(signal.SIGTERM, self._terminated)
        record = update(self.folder, pid=self.pid, of=of, step=None)
        if record is not None and (record["state"] != RUNNING or "cancel" in record):
            raise Terminated(signal.SIGTERM)

    def step(self, index: int) -> None:
        update(self.folder, step=index + 1)

    def steps(self, records: list[dict]) -> None:
        update(self.folder, steps=list(records))

    def end(self, code: int) -> None:
        update(self.folder, state=state_for_exit(code), exit=code, finished=time.time(), step=None)

    def _terminated(self, signum, frame) -> None:
        if os.getpid() != self.pid:  # a step's forked child: the run's own process answers for the job
            os._exit(128 + signum)
        signal.signal(signum, signal.SIG_IGN)  # once: a second one does not cut into the unwinding
        raise Terminated(signum)


__all__ = [
    "CANCELLED",
    "DIED",
    "FAILED",
    "FINISHED",
    "GRACE",
    "KEEP",
    "PARTIAL",
    "PASSED",
    "RUNNING",
    "STATES",
    "SUPPORTED",
    "UNSUPPORTED",
    "Job",
    "Recorder",
    "Terminated",
    "alive",
    "allocate",
    "cancel",
    "clear",
    "ended",
    "exit_code",
    "find",
    "job_target",
    "jobs_dir",
    "listing",
    "prune",
    "read",
    "reap",
    "run_argv",
    "run_flags",
    "run_job",
    "run_key",
    "same",
    "start",
    "state_for_exit",
    "state_of",
    "update",
    "wait",
    "write",
]
