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
    assert code == 0 and out.startswith("job 1 started: build on parts/hold.py at fast (aicad jobs show 1")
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
    assert "> build: parts/hold.py at fast" in (job.dir / jobs.LOG).read_text()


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
