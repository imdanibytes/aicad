"""W5 Task 2 fuzz (spec §2, §9 criterion 5): a matched landing is symmetric under swapping the cable's ends (the same
pairs, mirrored); every core lands on at most one pin set per end, each pin once; no needed pin is left unlanded
without a refusal (or a short core count, the `cores` rule's); a pin takes two cores only by a declared wiring, and
then only cores that share a pin at their other end too; a bad declaration is always `bad-wiring`, never a built-in
exception."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Part, Pin, mm
from aicad.parts import Cable, WiringError
from aicad.parts.cable_data import CableSpec
from aicad.parts.landing import landings
from tests.w3_fixtures import BLOCK

POOL = (Pin("P", "+"), Pin("P2", "+"), Pin("M", "-"), Pin("M2", "-"), Pin("L", "L"), Pin("N", "N"), Pin("E", "PE"),
        Pin("A+", "coil", net="A+"), Pin("A-", "coil", net="A-"), Pin("B+", "coil", net="B+"),
        Pin("B-", "coil", net="B-"), Pin("S", "out", net="step"), Pin("D", "out", net="dir"),
        Pin("En", "out", net="enable"), Pin("Si", "in", net="step"), Pin("Di", "in", net="dir"),
        Pin("S+", "in+", net="step"), Pin("S-", "in-", net="step"), Pin("En+", "in+", net="enable"),
        Pin("En-", "in-", net="enable"), Pin("C", "com"), Pin("NC", "nc"), Pin("NO", "no"), Pin("U", "unused"),
        Pin("Lim", "in", net="limit"))

pin_lists = st.lists(st.sampled_from(POOL), min_size=1, max_size=8, unique_by=lambda p: p.name)
WIDE = CableSpec(name="FUZZ_12", od=8 * mm, cores=12, k_moving=7.5, k_fixed=4, source="aicad's W5 fuzz")
specs = st.sampled_from(("CF9_3X014", "CF9_4X05", WIDE))


def brick(pins, x):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.frame = Datum.frame(at=(10 * mm, 0 * mm, 2.5 * mm), normal="+x")
        self.port("p", self.frame, pins=tuple(pins), hardware=BLOCK)

    return type("Brick", (Part,), {"build": build, "process": "none", "material": "aluminium_6061"})().at(
        x * mm, 0 * mm, 0 * mm)


def bed(a, b, spec, **cable):
    class Bed(Assembly):
        def build(self):
            self.a = brick(a, 0)
            self.b = brick(b, 200)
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


@given(pin_lists, pin_lists)
def test_matching_is_symmetric_under_swapping_the_ends(a, b):
    forth, back = bed(a, b, WIDE), bed(b, a, WIDE)
    assert pairs(forth) == pairs(back, mirror=True)
    assert (forth.refusal is None) == (back.refusal is None)
    assert sorted(t.pin.name for _, t in forth.open) == sorted(t.pin.name for _, t in back.open)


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
def test_no_needed_pin_is_left_unlanded_without_a_refusal(a, b, spec):
    ld = bed(a, b, spec)
    landed = {(e, t.key) for c in ld.cores for e in (0, 1) for t in c.at(e)}
    short = {t.key for x, y, _ in ld.short for t in (*x, *y)}
    for end, pins in enumerate((a, b)):
        groups = {}
        for p in pins:
            if p.role == "unused":
                continue
            key = p.role if p.role in ("+", "-", "L", "N", "PE") else p.name
            groups.setdefault(key, []).append((ld.ends[end], p.name))
        for keys in groups.values():
            if any((end, k) in landed for k in keys):
                continue
            if any(p.net == "enable" for p in pins if (ld.ends[end], p.name) in keys):
                continue  # optional (needed: an enable signal may stay open)
            assert ld.refusal is not None or any(k in short for k in keys), (a, b, keys)
            assert any(t.key in keys for e, t in ld.open if e == end)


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
                for d in cores[i + 1:]:  # a pin with two cores: they share a pin at the other end (a doubled pair)
                    assert {t.key for t in c.at(1 - end)} & {t.key for t in d.at(1 - end)}
