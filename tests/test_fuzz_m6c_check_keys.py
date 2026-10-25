"""M6c Task 5 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §5, §11): random leaf edits of the bench
(`tests/test_m6c_check_keys.py`) never replay a stale narrowed check. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from aicad.cache import BuildCache
from tests.test_m6c_check_keys import EDITS, START, _bench, _results, _write


@given(edits=st.lists(st.lists(EDITS, min_size=1, max_size=3), min_size=1, max_size=3))
def test_a_random_leaf_edit_never_replays_a_stale_result(edits):
    """Edits to the bench's leaves (a pattern instance's place, a class's size, the exported peg, the jointed cap's
    offset, a check's allow, the cut block and its pin, the datum's offset), each build with one disk cache held to a build of the same files with no cache: the
    same results, field by field, whichever checks replayed."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "bench"
        state = dict(START)
        _write(root, state)
        _bench(root, BuildCache.for_root(root))
        for step in edits:
            state.update(dict(step))
            _write(root, state)
            cached = _bench(root, BuildCache.for_root(root))
            assert _results(cached) == _results(_bench(root)), (step, str(cached)[:400])
