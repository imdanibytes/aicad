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


# --- nested: a cable declared above the checking node through its clips (fix batch B: T3 I2, T5 I1, T8 m1) ---------

NESTED = """\
from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_05, FERRULE_15, JST_XH, Cable, Clip, cables_ok


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(500 * mm, 300 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t1_frame = Datum.frame(at=(-220 * mm, 30 * mm, 4.5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-220 * mm, -30 * mm, 3.5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{{name}}_frame", Datum.frame(at=(220 * mm, y * mm, 20 * mm), normal="-x"))
            self.port(name, getattr(self, f"{{name}}_frame"), hardware=JST_XH)


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.base.j1, self.base.t1), via=[self.a, self.b])
        self.port("a", self.a)
        self.port("b", self.b)
        self.port("j2", self.base.j2)
        self.port("t2", self.base.t2)

    def checks(self):
        yield from cables_ok(self, by=[], down={down})


class Top(Assembly):
    def build(self):
        self.sub = Sub()
{z}


__main_part__ = Top
"""
Z = '        self.z = Cable("{spec}", ends=(self.sub.j2, self.sub.t2), via=[self.sub.a, self.sub.b], span={span})'
NESTED_START = {"z": True, "spec": "CF10_4X05C", "span": "None", "down": '"-z"'}


def _write_nested(root, state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    z = Z.format(**state) if state["z"] else "        pass"
    (root / "parts" / "run.py").write_text(NESTED.format(z=z, down=state["down"]))
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\n')


def _nested(tmp_path, **start):
    root, cache = tmp_path / "nested", BuildCache(None)
    state = {**NESTED_START, **start}
    _write_nested(root, state)
    build_file("parts/run.py", root=root, cache=cache)

    def edit(**changes):
        state.update(changes)
        _write_nested(root, state)
        cached, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
        assert not [d for d in fresh.diagnostics if d.level == "error"], [d.message for d in fresh.diagnostics]
        assert _results(cached) == _results(fresh)
        return cached

    return edit


def _uncached(result) -> dict:
    return dict((result.check_cache or {}).get("uncached", []))


def test_a_root_cables_spec_through_a_sub_assemblys_clips_never_replays_stale(tmp_path):
    """Task 5's probe: the root's Z through the sub-assembly's clips sets their bundle's D, so the span the sub's
    cable shares with it turns at R53 (7mm) or R54 (9mm) and its cut carries its lane. Swapping Z's cable re-measures
    the sub's cable rules (they read a cable declared above their node: measured, not stored)."""
    edit = _nested(tmp_path)
    result = edit(spec="CF10_4G15C")
    checks = {c.name: c for c in result.checks}
    assert "R54" in checks["cables_ok(sp): turn"].message, checks["cables_ok(sp): turn"].message
    assert "cut 510mm" in checks["cables_ok(sp): length"].message, checks["cables_ok(sp): length"].message
    why = _uncached(result)
    assert why.get("top.sub: cables_ok(sp): length") == "it names a part outside the checking part's tree", why
    edit(spec="CF10_4X05C")  # and back


def test_a_root_cable_joining_a_sub_assemblys_clips_never_replays_stale(tmp_path):
    """Membership: a second cable, declared at the root, joins the sub's clips; then leaves again."""
    edit = _nested(tmp_path, z=False)
    joined = edit(z=True)
    assert "R53" in {c.name: c for c in joined.checks}["cables_ok(sp): turn"].message
    edit(z=False)


def test_a_root_cables_span_through_a_sub_assemblys_clips_never_replays_stale(tmp_path):
    """`Cable(span=)` of the root's cable, then the sub's `cables_ok(down=)`: cached == fresh after each."""
    edit = _nested(tmp_path)
    edit(span="300 * mm")
    edit(span="None")
    turned = edit(down='"+x"')
    assert any(m.endswith("cables_ok(sp): span") for m in _measured(turned)) or \
        "top.sub: cables_ok(sp): span" in _uncached(turned), turned.check_cache


def test_a_sub_assemblys_cables_with_no_cable_above_stay_keyed(tmp_path):
    """No cable above the sub-assembly passes its clips: its cable rules are keyed and stored (the router's and the
    plotter's case: their cables_ok at the root), and a down= edit re-runs them."""
    edit = _nested(tmp_path, z=False)
    result = edit(down='"+x"')
    assert not [k for k in _uncached(result) if "cables_ok(sp)" in k], _uncached(result)
    assert any(m.endswith("cables_ok(sp): span") for m in _measured(result)), result.check_cache


def test_a_cables_rules_name_every_cable_they_read():
    """`CableRule.alongside`: the cables through its clips (the bundle), riding its chains (the layout) and joined to
    it through junctions, so the check cache keys each (or measures the rule every build when one is declared above
    the checking assembly)."""
    from aicad.parts.cable_checks import alongside, cables_ok
    from tests.mech.test_w1_cable_rules import Rig
    from tests.mech.test_w2_bundle import Shared

    shared, rig = Shared(), Rig()
    assert [c.name for c in alongside(shared.sp)] == ["z"] and [c.name for c in alongside(shared.z)] == ["sp"]
    assert [c.name for c in alongside(rig.z)] == ["lead"] and [c.name for c in alongside(rig.side)] == []
    rules = [d for d in cables_ok(shared, by=[]) if type(d).__name__ == "CableRule" and d.cable is shared.sp]
    assert rules and all(d.alongside == (shared.z,) for d in rules)
