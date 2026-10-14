"""W2 and the check cache (master's per-check cache, merged into W2 while planning): a clip's checks and its cables'
are keyed on everything they read, so a rebuild never replays a stale clip check. A plate with a screwed HT_MB4A and
a cable through it, on disk, is built, edited and built again with one cache; each edit a clip rule reads (the
host's wall under the clip, the clip's place, its row, the profile's printed-hole allowance) re-runs the cable's and
the clip's checks, and every cached result equals an uncached build's."""
import pytest

from aicad.cache import BuildCache
from aicad.project import build_file

RUN = """\
from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_15, JST_XH, Cable, Clip, cables_ok

AXIS = {h} + 4.5


class Base(Part):
    process = "{process}"
    material = "{material}"

    def build(self):
        self.body = Box(500 * mm, 120 * mm, {t} * mm).at(0 * mm, 0 * mm, -{t} * mm)
        self.post = Box(10 * mm, 30 * mm, 30 * mm).at(205 * mm, 0 * mm, 0 * mm)
        self.block = Box(10 * mm, 30 * mm, 30 * mm).at(-205 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(195 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-195 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Run(Assembly):
    def build(self):
        self.base = Base()
        self.mid = Clip("{row}", on=self.base, face="+z", at=xyz(x={x} * mm, y=0 * mm), along="x", fix={fix})
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=[self.mid])

    def checks(self):
        yield from cables_ok(self, by=[])


__main_part__ = Run
"""

START = {"process": "cnc", "material": "aluminium_6061", "t": 12, "row": "HT_MB4A", "h": 4.7, "x": 0, "fix": '"screw"',
         "allowance": 0.2}


def _write(root, state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "run.py").write_text(RUN.format(**state))
    (root / "project.toml").write_text(f'[project]\nprocess = "fdm"\n\n[fits]\nhole = "{state["allowance"]}mm"\n')


def _results(result):
    return [[c.name, c.status, c.message, c.warns, [[i.name, repr(i.value)] for i in c.inputs]] for c in result.checks]


@pytest.fixture
def run(tmp_path):
    root, cache = tmp_path / "run", BuildCache(None)
    _write(root, START)
    first = build_file("parts/run.py", root=root, cache=cache)
    assert all(c.passed for c in first.checks), [(c.name, c.message) for c in first.checks if not c.passed]
    state = dict(START)

    def edit(**changes):
        state.update(changes)
        _write(root, state)
        cached, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
        assert _results(cached) == _results(fresh)
        return cached

    return edit


def _measured(result) -> set:
    stats = result.check_cache
    return set() if stats is None else set(stats["misses"])


def test_the_clip_and_cable_checks_are_keyed(run):
    result = run(x=10)  # the whole verdicts miss: each check looked up on its own
    stats = result.check_cache
    assert stats["uncached"] == [], stats["uncached"]
    assert any(": cables_ok(mid): mount" in m for m in stats["misses"]), stats


@pytest.mark.parametrize("change, rule, words", [
    ({"t": 4}, "mount", "short-engagement"),  # the wall under the clip: 4mm of thread, under 2·d
    ({"x": 60}, "span", "of 250mm"),  # the clip's place: its spans
    ({"row": "HT_MB3A", "h": 3.8, "fix": '"adhesive"'}, "tie", "HT_T18R"),  # its row: its tie
    ({"process": "fdm", "material": "petg"}, "mount", "heat-set"),  # the host's process: its mount
])
def test_each_input_a_clip_rule_reads_reruns_it(run, change, rule, words):
    result = run(**change)
    checks = {c.name: c for c in result.checks}
    name = f"cables_ok(mid): {rule}" if rule in ("mount", "tie") else f"cables_ok(sp): {rule}"
    assert any(m.endswith(name) for m in _measured(result)), (name, _measured(result))
    message = checks[name].message + " " + str(checks[name].warns)
    assert words in message, message


def test_the_profiles_allowance_reruns_a_printed_mount(run):
    """The push mount's hole is its window's middle plus the profile's `[fits] hole`: a profile edit re-runs it."""
    first = run(process="fdm", material="petg", row="HT_157_04130", h=6.0, fix="None", t=3)
    mount = {c.name: c for c in first.checks}["cables_ok(mid): mount"]
    assert "6.7mm hole (6.5, its window's middle, + 0.2mm [fits] hole)" in mount.message, mount.message
    result = run(allowance=0.3)
    assert any(m.endswith("cables_ok(mid): mount") for m in _measured(result)), _measured(result)
    mount = {c.name: c for c in result.checks}["cables_ok(mid): mount"]
    assert "6.8mm hole (6.5, its window's middle, + 0.3mm [fits] hole)" in mount.message, mount.message
