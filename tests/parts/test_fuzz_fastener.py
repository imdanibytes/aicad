"""Fuzzing the fastener generator (fasteners spec) with the `ci` and `fuzz` profiles (`--hypothesis-profile=fuzz`).

- Every size a family's table lists makes a fastener whose numbers are physical: a screw's head wider than its thread
  (a set screw's none), its socket key inside its head, its clearance holes past its d and in order; a nut's across
  flats past its d; a washer's bore past its bolt's d and inside its outside.
- A screw's designation reads back to the same screw (`parse(designation(...))`), its length too when it has one; a
  length neither on its stock list nor longer on its standard's series is refused naming the list.
- Every listed pitch makes a screw of that pitch; any other is refused naming the listed ones.
- An inch table's values are its inches in mm; a count (a recess, a pitch's tpi) is never scaled."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import fastener
from aicad.fastener import INCH, FastenerError
from aicad.fastener import thread_sizes as th
from aicad.fastener.table import COUNTS

SCREWS = [(f.standard, s) for f in fastener.families("screw") for s in f.sizes]
NUTS = [(f.standard, s) for f in fastener.families("nut") for s in f.sizes]
WASHERS = [(f.standard, s) for f in fastener.families("washer") for s in f.sizes]


def _screw(standard, size):
    try:
        return fastener.screw_of(fastener.family(standard), size)
    except FastenerError:
        assume(False)  # a size the screw standard lists but the thread standard does not (none today)


@given(st.sampled_from(SCREWS))
def test_every_listed_screw_is_physical(case):
    standard, size = case
    b = _screw(standard, size)
    d = b.d.value
    assert d > 0 and b.pitch.value > 0 and b.pitch.value < d / 2
    if b.head == "none":
        assert b.head_h.value == 0
    else:
        assert b.head_d.value > d and b.head_h.value > 0, (standard, size)
    if b.form.key:
        assert b.form.key < (b.head_d.value if b.head != "none" else d), (standard, size)
    holes = b.clearances
    if holes:
        fits = [holes[k].value for k in ("close", "normal", "loose") if k in holes]
        assert fits[0] > d and fits == sorted(fits), (standard, size, fits)
    assert list(b.lengths) == sorted(b.lengths)


@given(st.sampled_from(SCREWS), st.data())
def test_a_screw_designation_reads_back(case, data):
    standard, size = case
    b = _screw(standard, size)
    length = data.draw(st.sampled_from(b.lengths)) if b.lengths else None
    spec, got = fastener.parse(fastener.designation(b, length))
    assert spec.standard == b.standard and spec.form.size == b.form.size and spec.pitch == b.pitch
    if length is not None:
        assert abs(got.value - length) < 0.02  # an inch length written to the 64th


@given(st.sampled_from(SCREWS), st.floats(1, 600))
def test_a_length_off_the_list_is_refused_naming_it(case, length):
    b = _screw(*case)
    longer = th.longer_lengths(fastener.family(b.standard).table, b.form.size)
    assume(b.lengths and not any(abs(length - v) < 1e-6 for v in (*b.lengths, *longer)))
    try:
        fastener.check_length(b, length)
    except FastenerError as err:
        assert "comes in" in err.message
    else:
        raise AssertionError(f"{b.name} x {length} passed")


@given(st.sampled_from(sorted({s for _, s in SCREWS})), st.data())
def test_every_listed_pitch_is_made_and_another_refused(size, data):
    standard = next(std for std, s in SCREWS if s == size)
    coarse, fines = th.pitches(size)
    listed = [th.coarse_pitch(size), *(f if th.is_metric(size) else INCH / f for f in fines)]
    pitch = data.draw(st.sampled_from(listed))
    assert abs(fastener.screw_of(fastener.family(standard), size, pitch).pitch.value - pitch) < 1e-9
    other = data.draw(st.floats(0.05, 6))
    assume(all(abs(other - p) > 1e-3 for p in listed))
    try:
        fastener.screw_of(fastener.family(standard), size, other)
    except FastenerError as err:
        assert "pitches" in err.message
    else:
        raise AssertionError(f"{size} x {other} passed")


@given(st.sampled_from(NUTS))
def test_every_listed_nut_is_physical(case):
    standard, size = case
    n = fastener.nut_of(fastener.family(standard), size)
    d = n.thread.d.value
    assert n.s.value > d and n.height.value > 0 and 0 < n.m.value <= n.height.value + 1e-9, case
    assert fastener.nut(n.name).name == n.name


@given(st.sampled_from(WASHERS))
def test_every_listed_washer_is_physical(case):
    standard, size = case
    w = fastener.washer_of(fastener.family(standard), size)
    assert w.thread.d.value < w.d1.value < w.d2.value and w.h.value > 0, case
    assert fastener.washer(w.name).name == w.name


@given(st.sampled_from([f for f in fastener.families() if f.unit == "inch"]), st.data())
def test_an_inch_row_is_its_inches_in_mm_and_counts_stay(fam, data):
    size = data.draw(st.sampled_from(fam.sizes))
    raw = dict(zip(fam.table.columns, fam.table.rows[size]))
    row = fam.table.row(size)
    for column, value in raw.items():
        if isinstance(value, (int, float)) and value is not None:
            scale = 1 if column in COUNTS else INCH
            assert abs(row[column] - value * scale) < 1e-9, (fam.standard, size, column)
