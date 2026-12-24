"""`aicad help jobs` (spec `2026-11-28-aicad-jobs-design.md` §2): the page, registered in `aicad.help.pages.TOPICS`.
Pure text: imports nothing."""


def jobs_text() -> str:
    """`aicad help jobs`."""
    return """jobs: a run that outlasts the call that started it (aicad run TASK --async, aicad jobs)

A heavy run is long (an engine's verify takes over an hour), and an agent's tool call or a shell ends long before it.
A job is an aicad run in a process of its own, detached from the terminal: closing the shell or ending the call
doesn't end it, and its record says what ran, where its output went and how it ended. Step 3 of the build file (1:
check levels, aicad help levels; 2: tasks, aicad help tasks).

Commands
  aicad run TASK [TARGET] --async   start the run as a job and return at once: job 3 started: verify on
                                    parts/engine.py at heavy. Every flag aicad run takes passes on (--level, --only,
                                    --skip, --on, --fail-fast, --timeout, -o); each step keeps its own limit
  aicad run TASK --async --new      start another even when the same run is running
  aicad jobs                        the project's jobs, newest first: id, task, target, state, how long, then
                                    (step i of n) while running or a failed job's first failure
  aicad jobs show ID [--tail N]     its state, its steps' results so far and its log's last N lines (20)
  aicad jobs wait ID [--timeout D]  block until it ends (or D: 90s, 20min, 2h; 0 for no limit), then print what
                                    show prints
  aicad jobs cancel ID              stop it (its process group: SIGTERM, then SIGKILL), state cancelled once it has
  aicad jobs clear                  remove the finished jobs' records (never a running one's)
  --json                            the records: {"jobs": [...]}, a job's record (with "log" for show and wait)

States: running; passed (exit 0); partial (exit 3: only, skip, on, fail_fast); failed (any other exit); cancelled;
died (its process is gone and it never wrote an end: a crash, a kill, the machine restarted). Read live, never stored
stale: each read checks a running job's process.
The record: <root>/.aicad/jobs/<id>/, job.json ({"id", "task", "target", "argv", "pid", "started", "updated",
"finished", "state", "exit", "steps": [a step's record as aicad run --json gives it], "step", "of"}) written whole as
each step starts and ends, and log.txt (the run's output). Ids count up per project. The newest 50 finished jobs are
kept; aicad cache --clear clears them with the cache.
The same run twice: --async for a task, target and flags equal to a running job's returns that job instead of
starting it again (job 3 already running), whoever asks (two agents, the CLI or the MCP tool); --checks, --brief,
--no-skills and --debug change only its log, so they don't count.
Exit codes: --async 0 when the job started or was running, 2 for bad usage (checked before it starts: an unknown
task, no target, a bad flag; a job that stops on one, as when project.toml changed after it started, is failed
with exit 2); jobs wait the job's own exit (1 for cancelled or died), 4 when --timeout ran out with it
running; show, wait and cancel 2 for no such job.
MCP: the run tool's async_=true (and new) starts the job and replies {"job": <record>, "started", "root"} at once; the jobs
tool takes {action: list|show|wait|cancel, id?, timeout?, tail?, root?} and replies with the --json records; wait
waits at most the server's limit per call (timeout 0: that limit), then returns the job as it stands ("waited_out":
true): wait again.

Working
  aicad run verify --async          the design is ready: start the done gate, carry on
  aicad build parts/x.py            keep working at edit meanwhile
  aicad jobs                        glance at it
  aicad jobs wait 3                 read it once it ends: passed is a pass of the design; failed names its failure
When a heavier level still has checks to run, the line under a build names the project's task for it where that
task is the plain one for the file built: aicad run verify --async for heavy (a job), aicad run check for medium."""


__all__ = ["jobs_text"]
