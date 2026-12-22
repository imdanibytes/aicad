"""Fuzzing jobs' records (spec `2026-11-28-aicad-jobs-design.md` §4).

Properties:
- random sequences of job records written concurrently by two processes (`jobs.update`: a shared field and one of
  its own, each record written whole through a temp file and a rename) never give a reader a torn record: every read
  is a whole record, each field one a writer wrote; once both are done, each writer's last field is there (the lock:
  no update lost);
- a record's stored state, its process alive, gone or not known, and a cancel asked or not map to exactly one live
  state (`jobs.state_of`), an end state as stored, and `running` only while the process may be alive."""
import json
import subprocess
import sys

from hypothesis import given
from hypothesis import strategies as st

from aicad import jobs

WRITER = r'''
import json, sys
from aicad import jobs
folder, side, values = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
for round in range(3):
    for value in values:
        jobs.update(folder, whole=value, by=side, **{side: value})
'''

payloads = st.recursive(st.none() | st.booleans() | st.integers() | st.text(max_size=40),
                        lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(max_size=8), inner,
                                                                                     max_size=4), max_leaves=12)


@given(a=st.lists(payloads, min_size=1, max_size=8), b=st.lists(payloads, min_size=1, max_size=8))
def test_concurrent_writers_never_give_a_reader_a_torn_record(tmp_path_factory, a, b):
    folder = tmp_path_factory.mktemp("job") / "1"  # a job's folder is named by its id
    folder.mkdir()
    jobs.write(folder, {"id": 1, "state": "running"})
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(folder), side, json.dumps(values)])
             for side, values in (("a", a), ("b", b))]
    written = {"a": [json.loads(json.dumps(v)) for v in a], "b": [json.loads(json.dumps(v)) for v in b]}
    reads = 0
    try:
        while any(proc.poll() is None for proc in procs) or reads == 0:
            job = jobs.read(folder)
            assert job is not None, "a reader met a torn or missing record"
            record = job.record
            reads += 1
            assert record["id"] == 1
            if "whole" in record:
                assert record["whole"] in written[record["by"]]
            for side in ("a", "b"):
                if side in record:
                    assert record[side] in written[side]
    finally:
        for proc in procs:
            proc.wait(120)
    assert all(proc.returncode == 0 for proc in procs)
    final = jobs.read(folder).record
    assert final["a"] == written["a"][-1] and final["b"] == written["b"][-1]  # neither writer's update lost


@given(stored=st.sampled_from([*jobs.STATES, "", "queued", None, 3]), alive=st.sampled_from([True, False, None]),
       cancel=st.booleans())
def test_every_state_and_pid_maps_to_exactly_one_state(stored, alive, cancel):
    state = jobs.state_of(stored, alive, cancel)
    assert state in jobs.STATES and [s for s in jobs.STATES if s == state] == [state]
    if stored in jobs.FINISHED:
        assert state == stored
    elif stored == jobs.RUNNING:
        assert state == (jobs.RUNNING if alive is not False else jobs.CANCELLED if cancel else jobs.DIED)
    else:
        assert state == jobs.DIED
    assert (state == jobs.RUNNING) == (stored == jobs.RUNNING and alive is not False)
