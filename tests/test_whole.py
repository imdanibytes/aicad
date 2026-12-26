"""`aicad.whole`'s locks: what several processes write or work out at once."""
import threading

import pytest

from aicad import whole


@pytest.mark.skipif(whole.fcntl is None, reason="no file locks here")
def test_one_at_a_time_is_alone_and_the_lock_file_goes(tmp_path):
    path, inside, met, turns = tmp_path / "made" / "key.solving", [], [], []
    together = threading.Barrier(6)

    def work():
        together.wait()
        for _ in range(20):
            with whole.alone(path):
                inside.append(1)
                met.append(len(inside))
                turns.append(1)
                inside.pop()
    threads = [threading.Thread(target=work) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert len(turns) == 120 and set(met) == {1}
    assert not path.exists()


def test_where_no_lock_can_be_made_the_work_is_done_all_the_same(tmp_path):
    (tmp_path / "file").write_text("no folder")
    done = []
    with whole.alone(tmp_path / "file" / "key.solving"):
        done.append(1)
    assert done
