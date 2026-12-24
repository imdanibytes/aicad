"""W5 Task 2 fuzz (spec §2, §9 criterion 5): a matched landing is symmetric under swapping the cable's ends (the same
pairs, mirrored), on wide cables and on 2- and 3-core ones (the same pair goes short, the same pins stay open), on
ports with a `Power` and pins derived from it (net None), and through a junction (whichever way each cable runs and
whichever is first in the tree, the same pins meet); every core lands on at most one pin set per end, each pin once;
no needed pin is left unlanded but it is `open`, and needed pins left open at both ends are refused (or a short core
count, the `cores` rule's); a pin takes two cores only by a declared wiring, and then only cores that share a node at
their other end too; a bad declaration is always `bad-wiring`, never a built-in exception."""
from dataclasses import replace

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import A, Assembly, Box, Datum, Part, Pin, Power, V, mm
from aicad.core.pins import PinError
from aicad.kits.wiring import Cable, WiringError
from aicad.kits.wiring.cable_catalogue import JST_XH, CableSpec
from aicad.kits.wiring.landing import landings
from tests.w3_fixtures import BLOCK, Junction

POOL = (Pin("P", "+"), Pin("P2", "+"), Pin("M", "-"), Pin("M2", "-"), Pin("L", "L"), Pin("N", "N"), Pin("E", "PE"),
        Pin("A+", "coil", net="A+"), Pin("A-", "coil", net="A-"), Pin("B+", "coil", net="B+"),
        Pin("B-", "coil", net="B-"), Pin("S", "out", net="step"), Pin("D", "out", net="dir"),
        Pin("En", "out", net="enable"), Pin("Si", "in", net="step"), Pin("Di", "in", net="dir"),
        Pin("S+", "in+", net="step"), Pin("S-", "in-", net="step"),
        Pin("En+", "in+", net="enable", open_ok=True, source="its sheet: may be left unconnected"),
        Pin("En-", "in-", net="enable", open_ok=True, source="its sheet: may be left unconnected"), Pin("C", "com"),
        Pin("NC", "nc"), Pin("NO", "no"), Pin("U", "unused"), Pin("Lim", "in", net="limit"))

pin_lists = st.lists(st.sampled_from(POOL), min_size=1, max_size=8, unique_by=lambda p: p.name)
WIDE = CableSpec(name="FUZZ_12", od=8 * mm, cores=12, k_moving=7.5, k_fixed=4, source="aicad's W5 fuzz")
TWO = CableSpec(name="FUZZ_2", od=5 * mm, cores=2, k_moving=7.5, k_fixed=4, source="aicad's W5 fuzz")
specs = st.sampled_from(("CF9_3X014", "CF9_4X05", WIDE))
narrow = st.sampled_from((TWO, "CF9_3X014"))
POWERS = {
    None: lambda: None,
    "dc_out": lambda: Power.out(24 * V, 10 * A, source="aicad's W5 fuzz"),
    "dc_in": lambda: Power.into(24 * V, amps=2 * A, source="aicad's W5 fuzz"),
    "logic_out": lambda: Power.signal("out", volts=5 * V, form="logic"),
    "logic_in": lambda: Power.signal("in", form="logic"),
    "limit_in": lambda: Power.signal("in", volts=3.3 * V, supply=5 * V),
    "sensor": lambda: Power.signal("out", form="npn", supply=(6 * V, 36 * V)),
    "contact": lambda: Power.signal("out", form="contact"),
    "motor": lambda: Power.out(None, 5.6 * A, set_by="motor", source="aicad's W5 fuzz"),
    "lead": lambda: Power.into(None, amps=2 * A, source="aicad's W5 fuzz"),
    "ac_in": lambda: Power.into(230 * V, amps=1 * A, ac=True, source="aicad's W5 fuzz"),
    "ac_out": lambda: Power.out(230 * V, 10 * A, ac=True, source="aicad's W5 fuzz"),
}


def brick(pins, x, power=None):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.frame = Datum.frame(at=(10 * mm, 0 * mm, 2.5 * mm), normal="+x")
        self.port("p", self.frame, pins=None if pins is None else tuple(pins), hardware=BLOCK,
                  power=POWERS[power]())

    return type("Brick", (Part,), {"build": build, "process": "none", "material": "aluminium_6061"})().at(
        x * mm, 0 * mm, 0 * mm)


def bed(a, b, spec, pa=None, pb=None, **cable):
    class Bed(Assembly):
        def build(self):
            self.a = brick(a, 0, pa)
            self.b = brick(b, 200, pb)
            self.c = Cable(spec, ends=(self.a.p, self.b.p), **cable)

    asm = Bed()
    asm.record()
    return landings(asm).of(asm.c)


def pairs(ld, mirror=False) -> set:
    out = set()
    for c in ld.landed:
        a, b = frozenset(t.pin.name for t in c.a), frozenset(t.pin.name for t in c.b)
        out.add((b, a, c.rule) if mirror else (a, b, c.rule))
    for a, b, rule in ld.short:
        a, b = frozenset(t.pin.name for t in a), frozenset(t.pin.name for t in b)
        out.add((b, a, rule) if mirror else (a, b, rule))
    return out


def _names(found, mirror=False) -> set:
    return {((1 - e) if mirror else e, t.pin.name) for e, t in found}


def _symmetric(forth, back):
    assert pairs(forth) == pairs(back, mirror=True)
    assert (forth.refusal is None) == (back.refusal is None)
    assert _names(forth.open) == _names(back.open, mirror=True)
    assert _names(forth.optional_open) == _names(back.optional_open, mirror=True)
    assert [c.how for c in forth.cores] == [c.how for c in back.cores]


@given(pin_lists, pin_lists)
def test_matching_is_symmetric_under_swapping_the_ends(a, b):
    _symmetric(bed(a, b, WIDE), bed(b, a, WIDE))


def _sig(pins) -> list:
    return [(p.role, p.net, p.name) for p in pins]


@given(pin_lists, pin_lists, narrow)
def test_with_too_few_cores_the_same_pairs_go_short_whichever_way_the_cable_runs(a, b, spec):
    # two ends with the same pins in the same order make mirror-image pairs (a's NC to b's Si, b's NC to a's Si) that
    # no order can tell apart: end a's goes first (`_Pair.key`'s documented tie)
    assume(_sig(a) != _sig(b))
    _symmetric(bed(a, b, spec), bed(b, a, spec))


@given(st.sampled_from(list(POWERS)), st.sampled_from(list(POWERS)), st.one_of(st.none(), pin_lists),
       st.one_of(st.none(), pin_lists), st.sampled_from((TWO, "CF9_3X014", WIDE)))
def test_ports_with_a_power_and_derived_pins_land_symmetrically_and_once(pa, pb, a, b, spec):
    if pa is None and a is None:
        a = [POOL[0], POOL[2]]
    if pb is None and b is None:
        b = [POOL[0], POOL[2]]
    assume(spec == WIDE or pa != pb or a is None or b is None or _sig(a) != _sig(b))
    try:
        forth = bed(a, b, spec, pa, pb)
        back = bed(b, a, spec, pb, pa)
    except PinError:
        assume(False)
    _symmetric(forth, back)
    _each_core_once(forth)
    derived = [t for c in forth.landed for e in (0, 1) for t in c.at(e) if t.pin.derived]
    assert all(t.pin.source.startswith("assumed") for t in derived)


def _each_core_once(ld):
    for c in ld.cores:
        for end in (0, 1):
            keys = [t.key for t in c.at(end)]
            assert len(keys) == len(set(keys))
            assert all(t.port is ld.ends[end] for t in c.at(end))
            assert all(t.pin.role != "unused" for t in c.at(end))
    assert [c.number for c in ld.cores] == list(range(1, len(ld.cores) + 1))


@given(pin_lists, pin_lists, specs)
def test_every_core_lands_on_one_pin_set_per_end_and_no_pin_takes_two_cores_unless_declared(a, b, spec):
    ld = bed(a, b, spec)
    _each_core_once(ld)
    for end in (0, 1):
        landed = [t.key for c in ld.cores for t in c.at(end)]
        assert len(landed) == len(set(landed))  # matched: one core a pin


@given(pin_lists, pin_lists, specs)
def test_no_needed_pin_is_left_unlanded_but_it_is_open_and_both_ends_open_is_refused(a, b, spec):
    ld = bed(a, b, spec)
    landed = {(e, t.key) for c in ld.cores for e in (0, 1) for t in c.at(e)}
    short = {t.key for x, y, _ in ld.short for t in (*x, *y)}
    optional = {(e, t.key) for e, t in ld.optional_open}
    loose = {0: [], 1: []}  # needed groups left open, not for want of cores
    for end, pins in enumerate((a, b)):
        groups = {}
        for p in pins:
            if p.role == "unused":
                continue
            key = p.role if p.role in ("+", "-", "L", "N", "PE") else p.name
            groups.setdefault(key, []).append(p)
        for group in groups.values():
            keys = [(ld.ends[end], p.name) for p in group]
            if any((end, k) in landed for k in keys):
                continue
            if all(p.open_ok for p in group) or any((end, k) in optional for k in keys):
                continue  # optional: open_ok, or paired with an optional pin
            assert any(t.key in keys for e, t in ld.open if e == end), (a, b, keys)
            if not any(k in short for k in keys):
                loose[end].append(group)
    if loose[0] and loose[1] or any(p.role == "in-" for g in loose[0] + loose[1] for p in g):
        assert ld.refusal is not None, (a, b, loose)


def _through(found, runs) -> set:
    """The nets through the junction: each set of pins joined by the cores (a bridge joins its pins, a junction pin
    the cores on it), as `frozenset((side, pin name))`, for each net with pins at both A and B (a pin only one side
    lands is open: a fan-out)."""
    parent = {}

    def root(x):
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x

    def join(x, y):
        parent[root(x)] = root(y)

    for cable, side in runs:
        ld = found.of(cable)
        j = 0 if ld.junction[0] else 1
        for c in ld.cores:
            ts = [("J", t.pin.name) for t in c.at(j)] + [(side, t.pin.name) for t in c.at(1 - j)]
            for x in ts:
                root(x)
            for x in ts[1:]:
                join(ts[0], x)
    nets = {}
    for x in parent:
        if x[0] != "J":
            nets.setdefault(root(x), set()).add(x)
    return {frozenset(n) for n in nets.values() if {s for s, _ in n} == {"A", "B"}}


TWELVE = replace(JST_XH, name="FUZZ_JUNCTION_12", pins=12)


def _run(a, b, flip_a, flip_b, b_first):
    class Run(Assembly):
        def build(self):
            self.ma = brick(a, 0)
            self.join = Junction(TWELVE).at(100 * mm, 0 * mm, 0 * mm)
            self.mb = brick(b, 300)
            ca = (self.join.j, self.ma.p) if flip_a else (self.ma.p, self.join.j)
            cb = (self.mb.p, self.join.j) if flip_b else (self.join.j, self.mb.p)
            if b_first:
                self.cb = Cable(WIDE, ends=cb)
                self.ca = Cable(WIDE, ends=ca)
            else:
                self.ca = Cable(WIDE, ends=ca)
                self.cb = Cable(WIDE, ends=cb)

    run = Run()
    run.record()
    found = landings(run)
    return found, _through(found, ((run.ca, "A"), (run.cb, "B"))), [found.of(run.ca), found.of(run.cb)]


@given(pin_lists, pin_lists, st.booleans(), st.booleans(), st.booleans())
def test_through_a_junction_the_same_pins_meet_whichever_way_each_cable_runs_and_whichever_lands_first(
        a, b, flip_a, flip_b, b_first):
    _, base, lds = _run(a, b, False, False, False)
    _, other, more = _run(a, b, flip_a, flip_b, b_first)
    assert other == base
    for ld in (*lds, *more):
        _each_core_once(ld) if ld.cores else None
        assert sum(ld.junction) == 1


core_keys = st.one_of(st.integers(min_value=-1, max_value=6), st.sampled_from(("BK", "GN", "x")), st.none(),
                      st.floats(allow_nan=False))
ends_ = st.one_of(st.none(), st.sampled_from(("+V", "GND", "FG", "ZZ")),
                  st.lists(st.sampled_from(("+V", "GND", "FG")), min_size=1, max_size=3).map(tuple), st.integers())
DC = (Pin("+V", "+"), Pin("GND", "-"), Pin("FG", "PE"))


@given(st.dictionaries(core_keys, st.one_of(st.tuples(ends_, ends_), ends_), max_size=5),
       st.one_of(st.none(), st.lists(core_keys, max_size=4)))
def test_a_declared_wiring_is_landed_or_refused_with_bad_wiring_and_doubles_only_paralleled_cores(wiring, spare):
    try:
        ld = bed(DC, DC, "CF9_4X05", wiring=wiring, spare=spare)
    except WiringError as err:
        assert err.code == "bad-wiring"
        return
    assert ld.how == "declared"
    _each_core_once(ld)
    for end in (0, 1):
        by_pin = {}
        for c in ld.cores:
            for t in c.at(end):
                by_pin.setdefault(t.key, []).append(c)
        for cores in by_pin.values():
            for i, c in enumerate(cores):
                for d in cores[i + 1:]:  # a pin with two cores: they share a node at the other end (a doubled pair)
                    assert {_node(t) for t in c.at(1 - end)} & {_node(t) for t in d.at(1 - end)}


def _node(t):
    """A pin's node at its port: a rail role's pins are one (its commons), any other pin its own."""
    return (t.port, t.pin.role) if t.pin.role in ("+", "-", "L", "N", "PE") else t.key
