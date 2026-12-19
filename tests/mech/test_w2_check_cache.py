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
from aicad.parts import FERRULE_15, GX16, Cable, Clip, cables_ok

AXIS = {h} + 4.5


class Base(Part):
    process = "{process}"
    material = "{material}"

    def build(self):
        self.body = Box(500 * mm, 120 * mm, {t} * mm).at(0 * mm, 0 * mm, -{t} * mm)
        self.post = Box(10 * mm, 30 * mm, 30 * mm).at(205 * mm, 0 * mm, 0 * mm)
        self.block = Box(10 * mm, 30 * mm, 30 * mm).at(-205 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(195 * mm, 0 * mm, AXIS * mm), normal="-x")
        # W3 fix batch 7: GX16 plugs at this file's junctions (a JST XH holds neither a 1.5mm² nor a 0.5mm² core)
        self.port("j", self.j_frame, hardware=GX16)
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
from aicad.parts import FERRULE_05, FERRULE_15, GX16, Cable, Clip, cables_ok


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
            self.port(name, getattr(self, f"{{name}}_frame"), hardware=GX16)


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
    why = _uncached(result)  # fix batch B2: sp's identity names z (`Cable.cache_mates`): the sub's tree is uncached
    assert why.get("top.sub: cables_ok(sp): length") == "a part in its tree names a part above it", why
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
    from aicad.cables.ok import alongside, cables_ok
    from tests.mech.test_w1_cable_rules import Rig
    from tests.mech.test_w2_bundle import Shared

    shared, rig = Shared(), Rig()
    assert [c.name for c in alongside(shared.sp)] == ["z"] and [c.name for c in alongside(shared.z)] == ["sp"]
    assert [c.name for c in alongside(rig.z)] == ["lead"] and [c.name for c in alongside(rig.side)] == []
    rules = [d for d in cables_ok(shared, by=[]) if type(d).__name__ == "CableRule" and d.cable is shared.sp]
    assert rules and all(d.alongside == (shared.z,) for d in rules)


# --- the whole class: every check over a sub-assembly that reads a cable an outer one shapes (fix batch B2: I1) ------
# A cable's body is solved, not stored (`kernel.cables.cable_step` keeps the empty part's key), so the cache sees it
# only through what solves it: its own declaration, and the cables sharing its clips, its chains and its junctions.
# Each rig below has a sub-assembly whose cable an outer cable shapes, and a check of the sub's over that cable.

ONE_CLIP = NESTED.replace("""class Sub(Assembly):
    def build(self):
        self.base = Base()
""", """class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 40 * mm, 10 * mm)


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.blk = Blk().at(0 * mm, 0 * mm, 16 * mm)
""").replace("""        yield from cables_ok(self, by=[], down={down})
""", """        yield from cables_ok(self, by=[], down={down})
        yield no_interference(self.sp, self.blk)
""").replace("from aicad import Assembly, Box, Datum, Part, mm, xyz",
             "from aicad import Assembly, Box, Datum, Part, mm, no_interference, xyz")
assert ONE_CLIP.count("no_interference") == 2 and "class Blk" in ONE_CLIP
# the root's z passes the sub's b only: the sub's clip a is passed by sp alone, but hold(a) reads sp's span to b
Z_B = '        self.z = Cable("{spec}", ends=(self.sub.j2, self.sub.t2), via=[self.sub.b])'


def _sequence(tmp_path, template, z, state, edits):
    """`template` (with `{z}`, and `{down}` when it has one) built from `state`, then each of `edits` in turn, with one
    cache: every cached result equals a fresh build's. Returns each edit's cached build (a build back at an earlier
    state replays that state's whole verdicts, with no check cache stats)."""
    root, cache = tmp_path / "rig", BuildCache(None)

    def write():
        (root / "parts").mkdir(parents=True, exist_ok=True)
        line = z.format(**state) if state.get("z", True) else "        pass"
        (root / "parts" / "run.py").write_text(template.replace("{z}", line).replace("{down}", state.get(
            "down", '"-z"')).replace("{{", "{").replace("}}", "}"))
        (root / "project.toml").write_text('[project]\nprocess = "cnc"\n')

    write()
    build_file("parts/run.py", root=root, cache=cache)
    out = []
    for changes in edits:
        state.update(changes)
        write()
        result, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
        assert not [d for d in fresh.diagnostics if d.level == "error"], [d.message for d in fresh.diagnostics]
        assert _results(result) == _results(fresh), [
            (a[0], a[2], b[2]) for a, b in zip(_results(result), _results(fresh)) if a != b]
        out.append(result)
    return out


def test_a_clip_rule_beside_an_outer_cables_clip_never_replays_stale(tmp_path):
    """fix-B-rereview I1: z (the root's) passes only the sub's b, so a's rules list sp alone, but hold(a) solves sp's
    spans either side of a, and the span to b ends at b's bundle's height, which z's od sets: its load moves with z's
    spec. The sub's whole tree is measured every build, saying why."""
    first, _ = _sequence(tmp_path, ONE_CLIP, Z_B, {"spec": "CF10_4X05C"},
                         [{"spec": "CF10_4G15C"}, {"spec": "CF10_4X05C"}])
    why = _uncached(first)
    assert why.get("top.sub: cables_ok(a): hold") == "a part in its tree names a part above it", why


def test_a_check_over_a_cable_an_outer_cable_lifts_never_replays_stale(tmp_path):
    """fix-B-rereview I1: the block sits over sp's span a to b; z's od lifts sp in b, so no_interference(sp, blk)
    passes with the thin cable and fails (4.48mm³) with the thick one, and a cached build says the same."""
    [last] = _sequence(tmp_path, ONE_CLIP, Z_B, {"spec": "CF10_4X05C"}, [{"spec": "CF10_4G15C"}])
    check = {c.name: c for c in last.checks}["no_interference(sp, blk)"]
    assert not check.passed and "overlap" in check.message, check.message
    assert _uncached(last).get("top.sub: no_interference(sp, blk)") == "a part in its tree names a part above it"


CHAINED = """\
from aicad import Assembly, Box, Datum, Part, mm, no_interference
from aicad.kits import mech
from aicad.kits.cnc import DragChain, chain_data
from aicad.parts import Cable, cables_ok
from tests.mech.test_w1_chain_rules import Base, Carriage

SPEC = chain_data.drag_chain("IGUS_08_30_R48")


class Blk(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 6 * mm, 10 * mm).at(40 * mm, 0 * mm, 5 * mm)  # on the chain's middle, low


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.chain = DragChain(spec=SPEC, stroke=300 * mm, position=0 * mm, separator=0 * mm, tray=self.base)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 2 * SPEC.r + SPEC.outer_h / 2 - 160 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.c0 = Cable("CF10_4G15C", ends=(self.carriage.j0, self.base.t0), via=[self.chain])
        self.blk = Blk()
        self.port("chain", self.chain)
        self.port("j1", self.carriage.j1)
        self.port("t1", self.base.t1)

    def checks(self):
        yield no_interference(self.c0, self.blk)


class Top(Assembly):
    def build(self):
        self.sub = Sub()
        assert self.sub.base  # the sub is recorded here, with or without z: its state never tells them apart
{z}


__main_part__ = Top
"""


def test_a_check_over_a_cable_an_outer_chain_mate_moves_never_replays_stale(tmp_path):
    """fix-B-rereview m1: the root's z rides the sub's chain, whose layout lays c0's slot: c0 alone runs on the chain's
    middle; beside z it moves over. A block on the middle is met only when c0 rides alone."""
    z = '        self.z = Cable("CF10_4X05C", ends=(self.sub.j1, self.sub.t1), via=[self.sub.chain])'
    joined, *_ = _sequence(tmp_path, CHAINED, z, {"z": False}, [{"z": True}, {"z": False}, {"z": True}])
    check = {c.name: c for c in joined.checks}["no_interference(c0, blk)"]
    assert check.passed, check.message
    assert _uncached(joined).get("top.sub: no_interference(c0, blk)") == "a part in its tree names a part above it"


JOINED = """\
from aicad import Assembly, Box, Datum, Part, mm, no_interference
from aicad.parts import FERRULE_15, GX16, Cable


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 400 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)
        self.j_frame = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="+y")
        self.port("j", self.j_frame, hardware=GX16)
        self.u_frame = Datum.frame(at=(0 * mm, 150 * mm, 30 * mm), normal="-y")
        self.port("u", self.u_frame, hardware=FERRULE_15)


class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, 30 * mm, 25 * mm)  # in front of j, on its +y side


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.blk = Blk()
        self.lead = Cable("CF10_4G15C", ends=(self.base.t, self.base.j))
        self.port("j", self.base.j)
        self.port("u", self.base.u)

    def checks(self):
        yield no_interference(self.lead, self.blk)


class Top(Assembly):
    def build(self):
        self.sub = Sub()
        assert self.sub.base  # the sub is recorded here, with or without z: its state never tells them apart
{z}


__main_part__ = Top
"""


def test_a_check_over_a_cable_an_outer_junction_mate_turns_never_replays_stale(tmp_path):
    """A junction mate: the sub's lead ends at its j, where the root's z may start; then lead arrives along j's n (the
    run goes on through it), else along -n, as at any end (`parts.cables.end_sense`). Alone it comes into j from its
    +y side, through the block; joined, from its -y side."""
    z = '        self.z = Cable("CF10_4G15C", ends=(self.sub.j, self.sub.u))'
    joined, *_ = _sequence(tmp_path, JOINED, z, {"z": False}, [{"z": True}, {"z": False}, {"z": True}])
    check = {c.name: c for c in joined.checks}["no_interference(lead, blk)"]
    assert check.passed, check.message
    assert _uncached(joined).get("top.sub: no_interference(lead, blk)") == "a part in its tree names a part above it"


CLIPS_ONLY = ONE_CLIP.replace(
    '        self.sp = Cable("CF10_4G15C", ends=(self.base.j1, self.base.t1), via=[self.a, self.b])\n', "").replace(
    """        yield from cables_ok(self, by=[], down={down})
        yield no_interference(self.sp, self.blk)
""", """        yield no_interference(self.base, self.blk)
        yield no_interference(self.b, self.blk)
""")
assert "self.sp" not in CLIPS_ONLY and "cables_ok(self" not in CLIPS_ONLY


def test_a_sub_assembly_with_no_cable_of_its_own_stays_keyed_beside_an_outer_cable(tmp_path):
    """The router's x: its clips and its chain carry the root's cables, and its own checks read no cable body (its
    tree holds none), so they stay keyed and replay when only the root's cable changes."""
    first, _ = _sequence(tmp_path, CLIPS_ONLY, Z_B, {"spec": "CF10_4X05C"},
                         [{"spec": "CF10_4G15C"}, {"spec": "CF10_4X05C"}])
    stats = first.check_cache
    assert not [k for k, _ in stats["uncached"] if k.startswith("top.sub:")], stats["uncached"]
    assert {"top.sub: no_interference(base, blk)", "top.sub: no_interference(b, blk)"} <= set(stats["hits"]), stats


# --- a printed host's tie slots: a cable-free sub-assembly whose host's cut a root cable's bundle sizes (fix batch F) --
# `Base` below is printed and carries a TIE_SLOT clip; the sub declares no cable, so its tree holds no cable body and its
# checks stay keyed. The one thing a root cable moves there is the slots' distance apart (the bundle's width), and that
# reaches the host only through its mount cut, which the build cache keys by `mount_key`'s shapes: a changed bundle moves
# the cut, so the check over the host re-measures; an edit that moves nothing replays it.
TIE_HOST = """\
from aicad import Assembly, Box, Datum, Part, mm, no_interference, xyz
from aicad.parts import FERRULE_05, FERRULE_15, GX16, Cable, Clip


class Base(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(500 * mm, 300 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t1_frame = Datum.frame(at=(-220 * mm, 30 * mm, 4.5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-220 * mm, -30 * mm, 3.5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{{name}}_frame", Datum.frame(at=(220 * mm, y * mm, 20 * mm), normal="-x"))
            self.port(name, getattr(self, f"{{name}}_frame"), hardware=GX16)


class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(4 * mm, 8 * mm, 6 * mm).at(0 * mm, 6 * mm, -4 * mm)


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.blk = Blk()
        self.t = Clip("TIE_SLOT", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", tie="HT_T50R")
        self.port("t", self.t)
        self.port("j1", self.base.j1)
        self.port("t1", self.base.t1)
        self.port("j2", self.base.j2)
        self.port("t2", self.base.t2)

    def checks(self):
        yield no_interference(self.base, self.blk)


class Top(Assembly):
    def build(self):
        self.sub = Sub()
{z}


__main_part__ = Top
"""
TIE_Z = '        self.z = Cable("{spec}", ends=(self.sub.j2, self.sub.t2), via=[self.sub.t])\n{y}'
TIE_Y = '        self.y = Cable("CF10_4G15C", ends=(self.sub.j1, self.sub.t1), via=[self.sub.t])'


def test_a_printed_hosts_tie_slots_follow_a_root_cables_bundle_in_a_cable_free_sub(tmp_path):
    """The sub holds no cable, so its check over the host stays keyed; the root's z, then a second root cable joining
    the clip, widen the bundle and move the slots: `no_interference(base, blk)` re-measures each time (a miss, never a
    stale hit) and its overlap changes; an edit that changes nothing (a comment) replays it."""
    root, cache = tmp_path / "tie", BuildCache(None)
    state = {"spec": "CF10_4X05C", "y": ""}

    def write():
        (root / "parts").mkdir(parents=True, exist_ok=True)
        (root / "parts" / "run.py").write_text(TIE_HOST.replace("{z}", TIE_Z.format(**state))
                                               .replace("{{", "{").replace("}}", "}"))
        (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')

    def edit(**changes):
        state.update(changes)
        write()
        cached, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
        assert not [d for d in fresh.diagnostics if d.level == "error"], [d.message for d in fresh.diagnostics]
        assert _results(cached) == _results(fresh)
        return cached

    write()
    build_file("parts/run.py", root=root, cache=cache)
    messages = [{c.name: c for c in build_file("parts/run.py", root=root).checks}["no_interference(base, blk)"].message]
    wider = edit(spec="CF10_4G15C")
    joined = edit(y=TIE_Y)
    for result in (wider, joined):
        assert "top.sub: no_interference(base, blk)" in result.check_cache["misses"], result.check_cache
        assert not [k for k, _ in result.check_cache["uncached"] if k.startswith("top.sub:")], result.check_cache
        messages.append({c.name: c for c in result.checks}["no_interference(base, blk)"].message)
    assert len(set(messages)) == 3, messages  # each bundle puts the slots, and so the overlap, somewhere else
    same = edit(y=TIE_Y + "  # no-op")
    assert "top.sub: no_interference(base, blk)" in same.check_cache["hits"], same.check_cache


# --- the clip rule clear reads its neighbours (W2 fix E2) -------------------------------------------------------------

BESIDE = """\
from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_15, GX16, Cable, Clip, cables_ok


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(500 * mm, 120 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(195 * mm, 0 * mm, 9.2 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=GX16)
        self.t_frame = Datum.frame(at=(-195 * mm, 0 * mm, 9.2 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Wall(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 6 * mm, 30 * mm)


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.mid = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=[self.mid])


class Top(Assembly):
    def build(self):
        self.sub = Sub()
{z}

    def checks(self):
        yield from cables_ok(self, by=[])


__main_part__ = Top
"""
WALL = "        self.wall = Wall().at(0 * mm, {y} * mm, 0 * mm)"


def test_a_clips_clear_reruns_when_a_neighbour_moves_into_it(tmp_path):
    """The root's wall, beside the sub-assembly's clip, moves into it and back out: the root's cables_ok(sub.mid):
    clear reads every unit below the root, so it is measured again each time (never a stale pass), and a cached build
    equals a fresh one."""
    into, out = _sequence(tmp_path, BESIDE, WALL, {"y": 30}, [{"y": 15}, {"y": 40}])
    clear = {c.name: c for c in into.checks}["cables_ok(sub.mid): clear"]
    assert not clear.passed and "runs into wall" in clear.message, clear.message
    assert any(m.endswith("cables_ok(sub.mid): clear") for m in _measured(into)), into.check_cache
    assert {c.name: c for c in out.checks}["cables_ok(sub.mid): clear"].passed


PLACED = """\
from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_15, GX16, Cable, Clip, cables_ok

AXIS = 4.7 + 4.5


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(300 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=GX16)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t))

    def checks(self):
        yield from cables_ok(self, by=[])


class Top(Assembly):
    def build(self):
        self.s1 = Sub()
{z}


__main_part__ = Top
"""
SECOND = "        self.s2 = Sub().at(0 * mm, 400 * mm, 0 * mm)"


def test_a_sub_assemblys_span_line_never_replays_a_class_count_stale(tmp_path):
    """Fix E2's re-review Important 2 (probes/e2/cache_placed.py): Sub's own cables_ok proposes a clip in Sub's build();
    the root placing a second Sub left Sub's subtree, its key, unchanged, and the span line replayed without the
    "every Sub gets it" note a fresh build printed (it counted the class's instances up to the root). The line reads
    only what is below its node: a cached build equals a fresh one as Subs come and go."""
    added, removed = _sequence(tmp_path, PLACED, SECOND, {"z": False}, [{"z": True}, {"z": False}])
    spans = [c for c in added.checks if c.name == "cables_ok(sp): span"]
    assert len(spans) == 2 and all(not c.passed for c in spans), [c.message for c in spans]
    assert all(c.message.startswith("fix: add a clip on base's +z face: self.sp_c1 = Clip(") for c in spans), \
        [c.message for c in spans]


# --- every_ok: its test is user code run by design, keyed by the project's sources (fix batch 3) ----------------------


KEYS = """\
from aicad import Assembly, Box, Part, mm
from aicad.kits import mech

from lib.code import FIT, GAPS, margin


class Plate(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 2 * mm)


class Keys(Assembly):
    def build(self):
        self.plate = Plate()

    def checks(self):
        yield mech.every_ok("gaps", GAPS, margin, expect="{expect}", what="gap")


__main_part__ = Keys
"""

CODE = """\
from aicad.kits import mech

FIT = {fit}
GAPS = mech.Space(params={{"gap": range(-3, 4)}})


def margin(config):
    return FIT - abs(config["gap"])
"""


def _write_keys(root, fit, expect="all"):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "lib").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "keys.py").write_text(KEYS.format(expect=expect))
    (root / "lib" / "__init__.py").write_text("")
    (root / "lib" / "code.py").write_text(CODE.format(fit=fit))
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')


def test_every_ok_is_stored_keyed_by_the_projects_sources(tmp_path):
    """Its test runs user code (a function of another project module, reading that module's constant): stored all
    the same, replayed while every project source reads the same, and measured again when the module the test reads
    changes, though nothing the declaration holds (the function's place, the space's params) did."""
    root, cache = tmp_path / "keys", BuildCache(None)
    _write_keys(root, fit=3)
    first = build_file("parts/keys.py", root=root, cache=cache)
    [c] = [c for c in first.checks if c.name == "gaps"]
    assert c.passed and c.measured == 7, c.message
    assert "keys: gaps" in _measured(first) and not any(u[0] == "keys: gaps" for u in first.check_cache["uncached"])
    again = build_file("parts/keys.py", root=root, cache=cache)  # replayed (the whole build's verdicts, here)
    assert "keys: gaps" not in _measured(again)
    _write_keys(root, fit=1)  # the test's module's constant: 3 gaps of 7 pass now
    edited = build_file("parts/keys.py", root=root, cache=cache)
    [c] = [c for c in edited.checks if c.name == "gaps"]
    assert "keys: gaps" in _measured(edited) and not c.passed and c.measured == 3, c.message


def test_keyed_user_code_excuses_only_the_projects_own_code_and_reads_it(tmp_path):
    """Inside `keyed_user_code`, user code from a file under the project root is excused and that file listed in the
    check's reads with its digest (here code compiled from a project file no module holds); a function from a file
    outside the root (this test file's) still marks the block, as no read covers it."""
    import functools
    import hashlib
    import types

    from aicad import verdicts
    from aicad.check_cache import _WATCH, keyed_user_code

    root = tmp_path / "proj"
    root.mkdir()
    source = root / "code.py"
    source.write_text("def inside(c):\n    return 1.0\n")
    space = {"__aicad_root__": str(root)}
    exec(compile(source.read_text(), str(source), "exec"), space)
    outside = types.FunctionType(_outside.__code__, {"__aicad_root__": str(root)})
    for fn, clean in ((space["inside"], True), (outside, False)):
        reads: list = []
        token = verdicts._reads.set(reads)
        try:
            with keyed_user_code(fn):
                # the runner a builtin's (a lambda here would be this file's user code)
                _, got = _WATCH.watch(functools.partial(list, map(fn, [{"gap": g} for g in range(3)])))
        finally:
            verdicts._reads.reset(token)
        assert got is clean, fn
        if clean:
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            assert [str(root.resolve()), str(source.resolve()), digest] in reads, reads


def _outside(config):
    return 1.0
