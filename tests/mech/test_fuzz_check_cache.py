"""Fuzzing the check cache over a cable declared above the checking assembly (fix batch B2, fix-B-rereview I1): the
root's z passes the sub-assembly's clips (both, one or the other) or is gone, with any of three cables; the sub
checks its own cable sp (`cables_ok`) and `no_interference(sp, blk)` over sp's span a to b. Built edit after edit
with one cache, every cached result equals a fresh build's, and no check of the sub replays under a z it has not been
measured with."""
import pathlib
import tempfile

from hypothesis import given
from hypothesis import strategies as st

from aicad.cache import BuildCache
from aicad.project import build_file

from tests.mech.test_check_cache import ONE_CLIP, _results

VIA = {"both": "[self.sub.a, self.sub.b]", "a": "[self.sub.a]", "b": "[self.sub.b]"}
Z = '        self.z = Cable("{spec}", ends=(self.sub.j2, self.sub.t2), via={via})'
STATES = st.one_of(st.none(), st.tuples(st.sampled_from(("CF10_4X05C", "CF10_4G15C", "CF9_4X05")),
                                        st.sampled_from(sorted(VIA))))


def _write(root: pathlib.Path, state) -> None:
    z = "        pass" if state is None else Z.format(spec=state[0], via=VIA[state[1]])
    (root / "parts" / "run.py").write_text(ONE_CLIP.replace("{z}", z).replace("{down}", '"-z"')
                                           .replace("{{", "{").replace("}}", "}"))


@given(st.lists(STATES, min_size=2, max_size=3))
def test_a_cached_build_under_an_outer_cable_equals_a_fresh_one(states):
    with tempfile.TemporaryDirectory() as tmp:  # one per example, removed with it (fix batch F: it used to leak)
        root = pathlib.Path(tmp) / "rig"
        (root / "parts").mkdir(parents=True)
        (root / "project.toml").write_text('[project]\nprocess = "cnc"\n')
        cache, met = BuildCache(None), set()
        for state in states:
            _write(root, state)
            cached, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
            assert _results(cached) == _results(fresh), state
            if state is not None and state not in met:  # z shapes sp (or shares a clip)
                assert not [m for m in cached.check_cache["hits"] if m.startswith("top.sub:")], cached.check_cache
            met.add(state)
