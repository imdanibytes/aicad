"""What a build and its worker processes hand each other (`aicad.kernel.workers`): whole results or none."""
import pickle

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.kernel.workers import LENGTH, PoolWorker, Workers, Writer


def _reader(base) -> PoolWorker:
    worker = PoolWorker.__new__(PoolWorker)  # its files alone: no process
    worker.base, worker._read = base, 0
    return worker


@settings(max_examples=60, deadline=None)
@given(results=st.lists(st.binary(max_size=300), max_size=6), data=st.data())
def test_a_result_is_read_whole_and_once_wherever_the_file_ends(tmp_path_factory, results, data):
    base = tmp_path_factory.mktemp("w") / "worker-0"
    reader = _reader(base)
    assert reader.results() == []  # nothing written yet
    writer = Writer(base)
    for result in results:
        writer.write(result)
    whole = base.with_suffix(".results").read_bytes()
    cut = data.draw(st.integers(0, len(whole)))
    base.with_suffix(".results").write_bytes(whole[:cut])
    first = reader.results()
    end, n = 0, 0
    for result in results:
        end += LENGTH + len(pickle.dumps(result))
        n += end <= cut
    assert first == results[:n]
    base.with_suffix(".results").write_bytes(whole)
    assert first + reader.results() == results and reader.results() == []


def test_a_recipe_that_does_not_pickle_starts_no_worker_and_says_so(capfd):
    pool = Workers("check")
    assert pool.start("aicad.kernel.check_pool", lambda: None, ()) is None
    pool.close()
    assert len(pool.failed) == 1 and "a check worker not started:" in capfd.readouterr().err
