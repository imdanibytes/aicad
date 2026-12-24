"""Jobs (spec `2026-11-28-aicad-jobs-design.md` §4; plan T1): `aicad run TASK --async` and `aicad jobs` on a toy
project.

`kit.py` builds at once (its `min_wall` fails when `wall` is overridden thin); `hold.py` holds its build while the
project's `hold` file exists (writing `held` once it is in its build, and giving up after 1200 rounds of 0.1s), so a
job stays running for exactly as long as a test needs, with no wall-clock assert. Every job a test starts is ended and
reaped by the fixture."""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from aicad import jobs
from aicad.cli import main

KIT = '''
from aicad import Box, Length, Part, min_wall, mm


class Kit(Part):
    wall: Length = 10 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.wall)

    def checks(self):
        yield min_wall(5 * mm)


__main_part__ = Kit
'''

HOLD = '''
import time
from pathlib import Path

from aicad import Box, Length, Part, mm

HERE = Path({root!r})


class Hold(Part):
    size: Length = 10 * mm

    def build(self):
        (HERE / "held").write_text("")
        for _ in range(1200):
            if not (HERE / "hold").exists():
                break
            time.sleep(0.1)
        self.body = Box(self.size, self.size, self.size)


__main_part__ = Hold
'''


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[tasks]\ntarget = "parts/kit.py"\n')
    (root / "parts" / "kit.py").write_text(KIT)
    (root / "parts" / "hold.py").write_text(HOLD.format(root=str(root)))
    monkeypatch.chdir(root)
    yield root
    (root / "hold").unlink(missing_ok=True)
    for job in jobs.listing(root):
        if job.state == jobs.RUNNING:
            jobs.cancel(job, grace=2.0)
    jobs.reap()


KILL = 120  # seconds the tests wait for a process they started to end


def _cli(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def _hold(root: Path) -> None:
    (root / "hold").write_text("")


def _held(root: Path) -> None:
    """Wait (counting rounds) until a held job is in its build."""
    for _ in range(1200):
        if (root / "held").exists():
            return
        time.sleep(0.1)
    raise AssertionError("the held job never reached its build")


def _wait(root: Path, job_id: int) -> jobs.Job:
    return jobs.wait(jobs.find(root, job_id), timeout=300)


def test_async_returns_at_once_and_the_job_passes_with_the_run_s_records(project, capsys):
    _hold(project)
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--async")
    assert code == 0 and out.startswith("job 1 started: build on parts/hold.py at edit (aicad jobs show 1")
    job = jobs.find(project, 1)
    assert job.state == jobs.RUNNING and job.record["argv"][:3] == ["run", "build", "parts/hold.py"]
    code, out = _cli(capsys, "jobs")
    assert code == 0 and out.split()[:5] == ["1", "build", "parts/hold.py", "running", out.split()[4]]
    (project / "hold").unlink()
    job = _wait(project, 1)
    assert job.state == jobs.PASSED and job.record["exit"] == 0 and jobs.exit_code(job) == 0
    assert job.record["of"] == 1 and job.record["step"] is None and job.record["finished"] is not None
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--json")
    plain = json.loads(out)["steps"]
    drop = lambda steps: [{k: v for k, v in s.items() if k != "up_to_date"} for s in steps]
    assert drop(job.record["steps"]) == drop(plain)  # the second run is up to date: the job's run was cached
    assert "> build: parts/hold.py at edit" in (job.dir / jobs.LOG).read_text()


def test_a_failing_task_fails_with_its_exit_and_its_first_failure(project, capsys):
    assert _cli(capsys, "run", "build", "-o", "wall=2mm", "--async")[0] == 0
    code, out = _cli(capsys, "jobs", "wait", "1", "--tail", "0")
    assert code == 1 and out.startswith("job 1: build on parts/kit.py: failed")
    assert "min_wall: thinnest wall is 2mm" in out
    job = jobs.find(project, 1)
    assert job.state == jobs.FAILED and job.record["exit"] == 1
    assert job.record["steps"][0]["failure"].startswith("min_wall: thinnest wall is 2mm")
    code, out = _cli(capsys, "jobs")
    assert "failed" in out and "build: min_wall: thinnest wall is 2mm" in out
    code, out = _cli(capsys, "jobs", "show", "1", "--json", "--tail", "2")
    reply = json.loads(out)
    assert code == 0 and reply["state"] == "failed" and len(reply["log"]) == 2


def test_wait_times_out_with_4_and_cancel_stops_the_job(project, capsys):
    _hold(project)
    main(["run", "build", "parts/hold.py", "--async"])
    _held(project)
    capsys.readouterr()
    code, out = _cli(capsys, "jobs", "wait", "1", "--timeout", "0.2", "--tail", "0")
    assert code == 4 and "running" in out and "(step 1 of 1)" in out
    job = jobs.find(project, 1)
    pid = job.record["pid"]
    code, out = _cli(capsys, "jobs", "cancel", "1")
    assert code == 0 and out.strip() == "job 1 cancelled"
    job = jobs.find(project, 1)
    assert job.state == jobs.CANCELLED and not jobs.alive(pid) and job.record["finished"] is not None
    assert _cli(capsys, "jobs", "wait", "1")[0] == 1
    assert _cli(capsys, "jobs", "cancel", "1")[1].strip() == "job 1 had already ended: cancelled"


def test_a_job_whose_process_is_killed_outright_reads_died(project, capsys):
    _hold(project)
    main(["run", "build", "parts/hold.py", "--async"])
    _held(project)
    pid = jobs.find(project, 1).record["pid"]
    os.killpg(pid, signal.SIGKILL)
    job = _wait(project, 1)
    assert job.state == jobs.DIED and jobs.exit_code(job) == 1
    assert json.loads((job.dir / "job.json").read_text())["state"] == "running"  # read as died, never stored so
    capsys.readouterr()
    assert "died" in _cli(capsys, "jobs")[1]


def test_the_same_run_twice_returns_the_running_job_and_new_starts_another(project, capsys):
    _hold(project)
    assert _cli(capsys, "run", "build", "parts/hold.py", "--async")[0] == 0
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--async", "--checks")  # its log only: the same run
    assert code == 0 and out.startswith("job 1 already running: build on parts/hold.py")
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--async", "--json")
    assert json.loads(out)["id"] == 1
    assert _cli(capsys, "run", "build", "parts/hold.py", "--async", "--new")[1].startswith("job 2 started")
    assert _cli(capsys, "run", "build", "parts/hold.py", "--async", "--level", "heavy")[1].startswith("job 3 started")
    assert [job.id for job in jobs.listing(project)] == [3, 2, 1]
    elsewhere = project / "parts" / ".."  # the root spelled another way: the pids still read as the jobs' own
    assert [job.state for job in jobs.listing(elsewhere)] == ["running"] * 3


def test_clear_and_cache_clear_keep_a_running_job(project, capsys):
    assert _cli(capsys, "jobs")[1].strip() == "no jobs (aicad run TASK --async starts one)"
    main(["run", "build", "--async"])
    _wait(project, 1)
    _hold(project)
    main(["run", "build", "parts/hold.py", "--async"])
    capsys.readouterr()
    code, out = _cli(capsys, "jobs", "clear")
    assert code == 0 and out.strip() == "cleared 1 finished job(s); kept 1 running"
    assert [job.id for job in jobs.listing(project)] == [2]
    (project / "hold").unlink()
    _wait(project, 2)
    main(["run", "build", "--async", "--new"])
    _hold(project)
    main(["run", "build", "parts/hold.py", "-o", "size=11mm", "--async"])  # a build the cache has not seen: held
    _wait(project, 3)
    capsys.readouterr()
    code, out = _cli(capsys, "cache", "--clear")
    assert code == 0 and ".aicad/jobs: cleared 2 finished job(s)" in out
    assert [job.id for job in jobs.listing(project)] == [4]
    (project / "hold").unlink()
    main(["run", "build", "--async"])
    assert jobs.listing(project)[0].id == 5  # a cleared job's id is never handed out again


def test_the_50_newest_finished_are_kept(project, capsys):
    for _ in range(55):
        job_id, folder = jobs.allocate(project)
        jobs.write(folder, {"id": job_id, "task": "build", "target": "parts/kit.py", "state": "passed", "exit": 0,
                            "steps": [], "started": 0, "finished": 1})
    main(["run", "build", "--async"])
    ids = [job.id for job in jobs.listing(project)]
    assert ids == [56, *range(55, 5, -1)]  # the new one, and the newest 50 finished


def test_a_half_written_record_is_never_read(project):
    job_id, folder = jobs.allocate(project)
    record = {"id": job_id, "task": "build", "target": "parts/kit.py", "state": "passed", "exit": 0, "steps": []}
    text = json.dumps(record)
    (folder / "job.json").write_text(text[: len(text) // 2])  # what a writer without the rename could leave
    assert jobs.read(folder) is None and jobs.listing(project) == []
    jobs.write(folder, record)
    assert jobs.read(folder).record == record
    assert [p.name for p in folder.iterdir()] == ["job.json"]  # the temp file renamed over it, none left


def test_ids_count_up_across_processes(project):
    code = ("import sys; from aicad import jobs; "
            "print(' '.join(str(jobs.allocate(sys.argv[1])[0]) for _ in range(5)))")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(project)], stdout=subprocess.PIPE, text=True)
             for _ in range(4)]
    ids = [int(i) for proc in procs for i in proc.communicate(timeout=120)[0].split()]
    assert all(proc.returncode == 0 for proc in procs)
    assert sorted(ids) == list(range(1, 21))


def test_bad_usage_exits_2_and_starts_nothing(project, capsys):
    assert main(["run", "verfy", "--async"]) == 2
    assert main(["run", "build", "--async", "--dry-run"]) == 2
    assert main(["run", "build", "--new"]) == 2
    with pytest.raises(SystemExit):
        main(["run", "build", "--async", "--level", "slow"])
    assert jobs.listing(project) == [] and not jobs.jobs_dir(project).exists()
    capsys.readouterr()
    assert main(["jobs", "show", "7"]) == 2 and "no job 7" in capsys.readouterr().err
    assert main(["jobs", "cancel", "7"]) == 2 and main(["jobs", "wait"]) == 2
    assert main(["jobs", "wait", "7", "--timeout", "soon"]) == 2


def test_the_state_of_a_record_and_the_exit_of_a_job(tmp_path):
    def job(state, exit=None):
        return jobs.Job(tmp_path, {"id": 1, "state": state, "exit": exit})

    assert [jobs.exit_code(job(s, e)) for s, e in [("passed", 0), ("partial", 3), ("failed", 1), ("cancelled", None),
                                                    ("died", None), ("running", None)]] == [0, 3, 1, 1, 1, None]
    assert [jobs.state_for_exit(c) for c in (0, 3, 1, 2, 137)] == ["passed", "partial", "failed", "failed", "failed"]
    assert not jobs.alive(None) and not jobs.alive(0)


def test_a_target_relative_to_a_folder_below_the_root_names_the_same_file(project, capsys, monkeypatch):
    (project / "sub").mkdir()
    (project / "sub" / "local.py").write_text(HOLD.format(root=str(project)))
    _hold(project)
    monkeypatch.chdir(project / "sub")
    code, out = _cli(capsys, "run", "build", "local.py", "--async")
    assert code == 0 and out.startswith("job 1 started: build on sub/local.py")
    job = jobs.find(project, 1)
    assert job.record["argv"][:3] == ["run", "build", "sub/local.py"] and job.record["target"] == "sub/local.py"
    assert job.record["key"]["targets"] == ["sub/local.py"]
    monkeypatch.chdir(project)
    assert _cli(capsys, "run", "build", "./sub/local.py", "--async")[1].startswith("job 1 already running")
    monkeypatch.chdir(project / "sub")
    tools = _mcp()
    again = _call(tools.run, task="build", target="local.py", root=str(project), async_=True)
    assert again.structured_content["started"] is False and again.structured_content["job"]["id"] == 1
    (project / "hold").unlink()
    job = _wait(project, 1)
    assert job.state == jobs.PASSED, (job.dir / jobs.LOG).read_text()
    assert jobs.job_target("sub/local.py:Hold", project) == "sub/local.py:Hold"
    assert jobs.job_target(str(project.parent / "x.py"), project) == str(project.parent / "x.py")


@pytest.mark.parametrize("proc", ["/proc", "no /proc"])
def test_a_job_whose_leader_is_killed_runs_while_its_step_does(project, capsys, monkeypatch, tmp_path, proc):
    if proc != "/proc":
        monkeypatch.setattr(jobs, "PROC", str(tmp_path / "no-proc"))  # macOS's way: ps
    _hold(project)
    main(["run", "build", "parts/hold.py", "--async"])
    _held(project)
    pid = jobs.find(project, 1).record["pid"]
    os.kill(pid, signal.SIGKILL)  # the leader alone: the step's forked child carries on
    for _ in range(1200):
        if not jobs.alive(pid) or pid not in jobs._group(pid):
            break
        time.sleep(0.1)
    assert pid not in jobs._group(pid) and jobs._group(pid)  # the leader gone, its step's child still there
    assert jobs.find(project, 1).state == jobs.RUNNING
    capsys.readouterr()
    assert _cli(capsys, "jobs", "clear")[1].strip() == "cleared 0 finished job(s); kept 1 running"
    assert _cli(capsys, "cache", "--clear")[0] == 0 and (project / ".aicad" / "jobs" / "1" / "job.json").is_file()
    code, out = _cli(capsys, "jobs", "cancel", "1")
    assert code == 0 and out.strip() == "job 1 cancelled"
    assert jobs._group(pid) == {} and jobs.find(project, 1).state == jobs.CANCELLED


@pytest.mark.parametrize("proc", ["/proc", "no /proc"])
def test_a_pid_handed_out_again_is_not_the_job(project, monkeypatch, tmp_path, proc):
    if proc != "/proc":
        monkeypatch.setattr(jobs, "PROC", str(tmp_path / "no-proc"))
    other = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE,
                             start_new_session=True)  # a process in a group of its own, as a job's would be
    try:
        job_id, folder = jobs.allocate(project)
        jobs.write(folder, {"id": job_id, "task": "build", "target": "parts/kit.py", "pid": other.pid,
                            "started": time.time(), "state": "running", "exit": None, "steps": []})
        assert jobs.alive(other.pid) and not jobs.alive(other.pid, folder)
        job = jobs.read(folder)
        assert job.state == jobs.DIED
        assert jobs.cancel(job).state == jobs.DIED and other.poll() is None  # never signalled
    finally:
        other.stdin.close()
        other.wait(KILL)


def test_a_record_whose_starter_died_before_its_pid_reads_died_after_a_grace(project):
    job_id, folder = jobs.allocate(project)
    record = {"id": job_id, "task": "build", "target": "parts/kit.py", "pid": None, "state": "running", "exit": None,
              "steps": []}
    jobs.write(folder, {**record, "started": time.time()})
    assert jobs.read(folder).state == jobs.RUNNING  # its process may still be starting
    jobs.write(folder, {**record, "started": time.time() - 2 * jobs.START_GRACE})
    assert jobs.read(folder).state == jobs.DIED
    jobs.write(folder, {**record, "started": None})
    assert jobs.read(folder).state == jobs.DIED
    assert jobs.clear(project) == [job_id]


def test_a_late_sigterm_never_undoes_the_end_state(project):
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "task": "build", "state": "running", "pid": None, "started": 0, "steps": []})
    def run(then: str) -> int:
        code = (f"import os, signal, sys\nfrom aicad.jobs import Recorder, run_job\ndef main():\n"
                f"    r = Recorder(sys.argv[1]); r.begin(1); {then}\n    return 0\nsys.exit(run_job(main))")
        return subprocess.run([sys.executable, "-c", code, str(folder)], timeout=120, check=False).returncode

    assert run("r.end(0); os.kill(os.getpid(), signal.SIGTERM)") == 128 + signal.SIGTERM
    record = json.loads((folder / "job.json").read_text())
    assert record["state"] == "passed" and record["exit"] == 0
    jobs.write(folder, {"id": job_id, "task": "build", "state": "running", "pid": None, "started": 0, "steps": []})
    assert run("os.kill(os.getpid(), signal.SIGTERM)") == 143
    assert json.loads((folder / "job.json").read_text())["state"] == "cancelled"


def test_a_sigterm_while_the_log_or_the_record_is_written_still_ends_the_job_cancelled(project):
    """Its handler only unwinds the run (#108): flushing or locking there could meet the same lock half way."""
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "task": "build", "state": "running", "pid": None, "started": 0, "steps": []})
    code = ("import os, signal, sys\nfrom aicad import jobs, whole\nreal = whole.replace\n"
            "def cut(*a):\n    real(*a)\n    os.kill(os.getpid(), signal.SIGTERM)\n"
            "def main():\n    r = jobs.Recorder(sys.argv[1]); r.begin(1); whole.replace = cut; r.step(0)\n"
            "    return 0\nsys.exit(jobs.run_job(main))")
    done = subprocess.run([sys.executable, "-c", code, str(folder)], timeout=120, check=False)
    assert done.returncode == 143 and jobs.read(folder).state == jobs.CANCELLED


def test_a_cancel_as_the_job_starts_stops_its_process(project, monkeypatch):
    """The process and its pid are recorded in one step (#108), so a cancel never finds a job without its process."""
    made, real = threading.Event(), subprocess.Popen
    procs = []

    def slow(*args, **kwargs):
        procs.append(real(*args, **kwargs))
        made.set()
        time.sleep(0.5)  # the cancel arrives here
        return procs[0]

    monkeypatch.setattr(jobs.subprocess, "Popen", slow)
    argv = jobs.run_argv("build", "parts/kit.py", project, [])
    starter = threading.Thread(target=jobs.start, args=(project, argv), kwargs={"task": "build", "target": "x"})
    starter.start()
    assert made.wait(60)
    monkeypatch.setattr(jobs.subprocess, "Popen", real)
    assert jobs.cancel(jobs.find(project, 1)).state == jobs.CANCELLED
    starter.join()
    assert procs[0].wait(60) is not None and jobs.find(project, 1).state == jobs.CANCELLED


def test_a_run_whose_job_was_cancelled_before_it_began_does_nothing(project):
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "state": "cancelled", "pid": None, "started": 0, "steps": []})
    before = signal.getsignal(signal.SIGTERM)
    try:
        with pytest.raises(jobs.Terminated):
            jobs.Recorder(folder).begin(1)
    finally:
        signal.signal(signal.SIGTERM, before)


def test_the_log_s_tail_is_read_from_its_end(project, monkeypatch):
    from aicad.cli import jobs_command

    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "state": "passed", "steps": []})
    text = "".join(f"line {i} \N{DEGREE SIGN}\n" for i in range(400))
    (folder / jobs.LOG).write_text(text, encoding="utf-8")
    monkeypatch.setattr(jobs_command, "BLOCK", 7)  # blocks end inside a line, and inside a character
    job = jobs.read(folder)
    for n in (0, 1, 3, 399, 400, 1000):
        assert jobs_command.tail(job, n) == (text.splitlines()[-n:] if n else [])


def test_a_cancelled_mcp_wait_ends_its_thread(project):
    """#109: `jobs(action="wait")` on a thread that ends when the call is cancelled, not at its timeout."""
    import anyio

    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "state": "running", "pid": None, "started": time.time(), "steps": []})
    began, ended = threading.Event(), threading.Event()
    real, tools = jobs.wait, _mcp()

    def wait(*args, **kwargs):
        began.set()
        try:
            return real(*args, **kwargs)
        finally:
            ended.set()

    async def go():
        async with anyio.create_task_group() as group:
            group.start_soon(lambda: tools.jobs(action="wait", id=job_id, timeout=600, root=str(project)))
            while not began.is_set():
                await anyio.sleep(0.01)
            group.cancel_scope.cancel()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(jobs, "wait", wait)
        anyio.run(go)
    assert ended.wait(30)


def test_without_process_groups_async_is_refused_and_nothing_is_signalled(project, capsys, monkeypatch):
    from aicad.cli import run_command

    monkeypatch.setattr(jobs, "SUPPORTED", False)
    assert main(["run", "build", "--async"]) == 2 and "process groups" in capsys.readouterr().err
    refused = _call(_mcp().run, task="build", root=str(project), async_=True)
    assert refused.is_error and "process groups" in refused.content[0].text
    assert not jobs.jobs_dir(project).exists()

    def kill(*_):
        raise AssertionError("signalled")

    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", kill)
    assert not jobs.alive(os.getppid())
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "task": "build", "pid": os.getppid(), "started": 0, "state": "running",
                        "steps": []})
    assert jobs.cancel(jobs.read(folder)).state == jobs.DIED
    monkeypatch.delattr(os, "killpg")
    assert run_command._alive(os.getppid())


# --- the MCP run tool's async_ and the jobs tool -------------------------------------------------------------------


def _mcp(limit: float = 120):
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    return AicadTools(WorkerClient(timeout=limit))  # never started: neither tool calls the worker


def _call(tool, **params):
    import anyio

    return anyio.run(lambda: tool(**params))


def test_the_mcp_run_tool_starts_a_job_and_shares_it_with_the_cli(project, capsys):
    tools = _mcp()
    _hold(project)
    result = _call(tools.run, task="build", target="parts/hold.py", root=str(project), async_=True)
    reply = result.structured_content
    assert not result.is_error and reply["started"] and reply["job"]["id"] == 1 and reply["job"]["state"] == "running"
    assert result.content[0].text.startswith("job 1 started: build on parts/hold.py at edit")
    # the same run from the CLI (its key is the tool's): the running job, not a second one
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--async")
    assert code == 0 and out.startswith("job 1 already running")
    again = _call(tools.run, task="build", target="parts/hold.py", root=str(project), async_=True, debug=True)
    assert again.structured_content["started"] is False and again.structured_content["job"]["id"] == 1
    other = _call(tools.run, task="build", target="parts/hold.py", root=str(project), async_=True, new=True,
                  only="min_wall", overrides={"size": "11mm"})
    assert other.structured_content["started"] and other.structured_content["job"]["id"] == 2
    assert other.structured_content["job"]["argv"][5:] == ["--only", "min_wall", "-o", "size=11mm"]
    code, out = _cli(capsys, "run", "build", "parts/hold.py", "--only", "min_wall", "-o", "size=11mm", "--async")
    assert out.startswith("job 2 already running")
    listed = _call(tools.jobs, root=str(project))
    assert [j["id"] for j in listed.structured_content["jobs"]] == [2, 1]
    assert listed.content[0].text.splitlines()[0].split()[:4] == ["2", "build", "parts/hold.py", "running"]
    cancelled = _call(tools.jobs, action="cancel", id=2, root=str(project))
    assert not cancelled.is_error and cancelled.structured_content["state"] == "cancelled"
    (project / "hold").unlink()
    done = _call(tools.jobs, action="wait", id=1, root=str(project), tail=3)
    reply = done.structured_content
    assert reply["state"] == "passed" and reply["exit"] == 0 and not reply["waited_out"] and len(reply["log"]) <= 3
    assert done.content[0].text.startswith("job 1: build on parts/hold.py: passed")
    assert reply["steps"][0]["task"] == "build" and reply["steps"][0]["build"]["ok"]


def test_the_mcp_jobs_wait_returns_at_its_own_limit_and_refuses_bad_requests(project):
    _hold(project)
    tools = _mcp(limit=0.3)  # the server's limit per call: a wait returns the job as it stands
    _call(tools.run, task="build", target="parts/hold.py", root=str(project), async_=True)
    _held(project)
    waited = _call(tools.jobs, action="wait", id=1, root=str(project), timeout="1h", tail=0)
    assert not waited.is_error and waited.structured_content["state"] == "running"
    assert waited.structured_content["waited_out"] and waited.structured_content["log"] == []
    waited = _call(tools.jobs, action="wait", id=1, root=str(project), timeout=0.1)
    assert waited.structured_content["waited_out"]
    for params in ({"action": "show"}, {"action": "show", "id": 9}, {"action": "wait", "id": 1, "timeout": "soon"}):
        refused = _call(tools.jobs, root=str(project), **params)
        assert refused.is_error and refused.structured_content["error"]["code"] == "bad-request", params
    refused = _call(tools.run, task="build", root=str(project), new=True)  # new goes with async_
    assert refused.is_error
    refused = _call(tools.run, task="build", root=str(project), async_=True, only=[""])  # refused as the worker would
    assert refused.is_error and refused.structured_content["error"]["code"] == "bad-request"
    refused = _call(tools.run, task="verfy", root=str(project), async_=True)
    assert refused.is_error and refused.structured_content["error"]["code"] == "unknown-task"
    assert [job.id for job in jobs.listing(project)] == [1]  # none of them started a job
    below = _call(tools.jobs, root=str(project / "parts"))  # the root as given, as run's: not the project above it
    assert below.structured_content == {"jobs": []}
    shown = _call(tools.jobs, action="show", id=1, root=str(project / "parts"))
    assert shown.is_error and shown.structured_content["error"]["code"] == "bad-request"


def test_aicad_help_jobs_and_the_pages_that_point_to_it(capsys):
    code = main(["help", "jobs"])
    out = capsys.readouterr().out
    assert code == 0 and out.startswith("jobs:")
    for words in ("aicad run TASK [TARGET] --async", "aicad jobs wait ID", "aicad jobs cancel ID", "aicad jobs clear",
                  "died", "<root>/.aicad/jobs/<id>/", "already running", "4 when --timeout ran out", "async_=true",
                  "action: list|show|wait|cancel", "aicad run verify --async"):
        assert words in out, words
    for topic in ("tasks", "levels"):
        main(["help", topic])
        assert "aicad help jobs" in capsys.readouterr().out, topic
    from aicad.skills import skill_text

    text = skill_text("designing-an-object")
    item = next(line for line in text.splitlines() if "checks-pass" in line)
    assert "aicad run verify --async" in item and "aicad jobs wait" in item


def test_the_mcp_async_reply_names_its_root_and_a_target_relative_to_the_server_s_folder(project, capsys,
                                                                                         monkeypatch, tmp_path):
    tools = _mcp()
    _hold(project)
    monkeypatch.chdir(project.parent)  # the server's folder above the project: the target relative to it
    result = _call(tools.run, task="build", target="proj/parts/hold.py", async_=True)
    reply = result.structured_content
    assert reply["started"] and reply["root"] == str(project) and reply["job"]["target"] == "parts/hold.py"
    assert reply["job"]["argv"][:3] == ["run", "build", "parts/hold.py"]
    assert f"root={str(project)!r}" in result.content[0].text
    monkeypatch.chdir(tmp_path)  # elsewhere: the jobs tool finds the job by the root the reply gave
    shown = _call(tools.jobs, action="show", id=1, root=reply["root"], tail=0)
    assert not shown.is_error and shown.structured_content["state"] == "running"
    monkeypatch.chdir(project)
    assert _cli(capsys, "run", "build", "parts/hold.py", "--async")[1].startswith("job 1 already running")


def test_fail_fast_false_turns_a_task_s_fail_fast_off_in_a_job_too(project, capsys):
    with open(project / "project.toml", "a") as toml:
        toml.write('[tasks.ff]\ntarget = "parts/hold.py"\nfail_fast = true\n')
    assert jobs.run_flags(fail_fast=False) == ["--no-fail-fast"] and jobs.run_flags(fail_fast=None) == []
    assert "--fail-fast" not in _cli(capsys, "run", "ff", "--no-fail-fast", "--dry-run")[1]
    assert "--fail-fast" in _cli(capsys, "run", "ff", "--dry-run")[1]
    assert main(["run", "ff", "--fail-fast", "--no-fail-fast"]) == 2
    _hold(project)
    tools = _mcp()
    first = _call(tools.run, task="ff", root=str(project), async_=True).structured_content
    off = _call(tools.run, task="ff", root=str(project), async_=True, fail_fast=False).structured_content
    assert first["started"] and off["started"] and off["job"]["id"] == 2  # another run: not the first's key
    assert "--no-fail-fast" in off["job"]["argv"] and "--no-fail-fast" not in first["job"]["argv"]
    code, out = _cli(capsys, "run", "ff", "--no-fail-fast", "--async")
    assert code == 0 and out.startswith("job 2 already running")


def test_a_job_that_stops_before_its_first_step_records_its_exit(project, capsys):
    job, _ = jobs.start(project, ["run", "verfy", "--root", str(project)], task="verfy", target="parts/kit.py")
    assert _wait(project, job.id).state == jobs.FAILED
    capsys.readouterr()
    code, _ = _cli(capsys, "jobs", "wait", str(job.id), "--tail", "0")
    assert code == 2 and jobs.find(project, job.id).record["exit"] == 2
    assert "verfy" in (job.dir / jobs.LOG).read_text()
    (project / "project.toml").write_text("not toml [")  # changed between --async and the job's own read
    job, _ = jobs.start(project, ["run", "build", "--root", str(project)], task="build", target="parts/kit.py")
    job = _wait(project, job.id)
    assert job.state == jobs.FAILED and job.record["exit"] == 2 and jobs.exit_code(job) == 2
    job, _ = jobs.start(project, ["run", "build", "--root", str(project), "--level", "slow"], task="build",
                        target="parts/kit.py")  # argparse's own exit 2
    job = _wait(project, job.id)
    assert job.state == jobs.FAILED and job.record["exit"] == 2


def test_wait_timeout_0_is_no_limit(project, capsys):
    main(["run", "build", "--async"])
    capsys.readouterr()
    code, out = _cli(capsys, "jobs", "wait", "1", "--timeout", "0", "--tail", "0")
    assert code == 0 and out.startswith("job 1: build on parts/kit.py: passed")
    main(["run", "build", "--async", "--new"])
    done = _call(_mcp().jobs, action="wait", id=2, root=str(project), timeout=0, tail=0)
    assert done.structured_content["state"] == "passed" and not done.structured_content["waited_out"]


def test_a_job_that_ends_while_its_state_is_read_reads_its_end_not_died(project, monkeypatch):
    """The race seen under load: `read` loads the record (running), then the job writes its end and exits before
    `alive` looks, so the process is gone; the end it wrote is the state, never `died`."""
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "task": "build", "state": "running", "pid": 999999, "started": 0, "steps": []})

    def ends_then_gone(pid, where=None):
        jobs.update(folder, state="failed", exit=1, finished=1.0)
        return False

    monkeypatch.setattr(jobs, "alive", ends_then_gone)
    job = jobs.read(folder)
    assert job.state == "failed" and job.record["exit"] == 1


# --- another project's jobs, and a target that looks like a flag -------------------------------------------------------


@pytest.mark.parametrize("linked", ["", "jobs", "jobs/1"])
def test_another_project_s_job_is_never_reached_through_a_link(project, tmp_path, capsys, linked):
    _hold(project)
    main(["run", "build", "parts/hold.py", "--async"])
    _held(project)
    other = tmp_path / "other"
    other.mkdir()
    (other / "project.toml").write_text("")
    link = other / ".aicad" / linked
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(project / ".aicad" / linked)
    capsys.readouterr()
    r = ["--root", str(other)]
    for verb in ("show", "cancel"):
        assert main(["jobs", verb, "1", *r]) == 2
        said = capsys.readouterr()
        assert "hold.py" not in said.out and ("is a link" in said.err or "no job 1" in said.err)
    main(["jobs", "clear", *r])
    refused = _call(_mcp().jobs, action="cancel", id=1, root=str(other))
    assert refused.is_error
    assert jobs.find(project, 1).state == jobs.RUNNING
    (project / "hold").unlink()
    assert _wait(project, 1).state == jobs.PASSED
    main(["jobs", "clear", *r])
    assert main(["cache", "--clear", *r]) == (2 if linked != "jobs/1" else 0)
    assert jobs.find(project, 1) is not None


def test_a_record_cannot_claim_another_process(project):
    """A record that came with the project names a live group that is no job's: not running, and never signalled."""
    code = "import subprocess, sys; subprocess.Popen(['sleep', '60'])"
    leader = subprocess.Popen([sys.executable, "-c", code], start_new_session=True)
    leader.wait()  # its child is left in the group, the leader gone
    try:
        assert jobs._group(leader.pid)
        job_id, folder = jobs.allocate(project)
        jobs.write(folder, {"id": job_id, "pid": leader.pid, "started": 0, "state": "running", "steps": []})
        assert jobs.cancel(jobs.find(project, job_id)).state == jobs.DIED
        assert jobs._group(leader.pid)
        jobs.write(folder, {"id": job_id + 1, "state": "passed"})  # and none stands for a job of another id
        assert jobs.find(project, job_id) is None
    finally:
        os.killpg(leader.pid, signal.SIGKILL)


def test_a_log_that_is_a_link_is_not_read(project, tmp_path, capsys):
    secret = tmp_path / "secret.txt"
    secret.write_text("private")
    job_id, folder = jobs.allocate(project)
    jobs.write(folder, {"id": job_id, "task": "build", "started": 0, "state": "passed", "steps": []})
    (folder / jobs.LOG).symlink_to(secret)
    code, out = _cli(capsys, "jobs", "show", str(job_id))
    assert code == 0 and "private" not in out


@pytest.mark.parametrize("target", ["--timeout=0", "-o", "--help", "-x.py:Kit"])
def test_a_target_is_never_read_as_a_flag(project, target):
    from aicad.cli import parser

    argv = jobs.run_argv("build", target, project, ["--timeout", "60"])
    args = parser().parse_args([*argv, "--job", "somewhere"])
    assert args.target == f"./{target}" and args.timeout in (60, "60")
