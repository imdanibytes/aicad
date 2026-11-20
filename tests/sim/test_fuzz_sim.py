"""Property-based fuzz of simulation mode's pure pieces (`ci` runs a few examples, `--hypothesis-profile=fuzz` many):

- a range has its step count, starts and stops at its ends (in START's unit), and steps evenly and monotonically; each
  step's override text parses back to its value;
- a probe of a quantity read in one of its units is that quantity over the unit, and reads back;
- the chart's ticks cover any finite range, in order, with at most a dozen;
- the CSV has a row per step and a column per series, every reading round-tripping to 6 figures."""
import csv
import io

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import sim
from aicad.settings import _UNIT, parse_quantity
from aicad.sim import chart
from aicad.sim.sweep import Series, SweepStep, csv_text, parse_range

UNITS = sorted(_UNIT)
finite = st.floats(-1e4, 1e4, allow_nan=False, allow_infinity=False)


@given(finite, finite, st.integers(2, 60), st.sampled_from(UNITS))
def test_a_range_steps_evenly_from_end_to_end(a, b, n, unit):
    assume(abs(a - b) > 1e-6 * max(1.0, abs(a), abs(b)))
    r = parse_range(f"k={a!r}{unit}..{b!r}{unit}", n)
    assert len(r.texts) == len(r.xs) == n and r.unit == unit
    assert r.xs[0] == pytest.approx(a, abs=1e-9) and r.xs[-1] == pytest.approx(b, abs=1e-9)
    gaps = [y - x for x, y in zip(r.xs, r.xs[1:])]
    assert all((g > 0) == (b > a) for g in gaps)
    assert max(gaps) - min(gaps) <= 1e-6 * max(1.0, abs(b - a))
    for text, x in zip(r.texts, r.xs):
        q = parse_quantity(text)
        assert q is not None and q.value == pytest.approx(x * _UNIT[unit].value, rel=1e-9, abs=1e-12)


@given(st.floats(-1e3, 1e3, allow_nan=False), st.sampled_from(UNITS))
def test_a_probe_reads_in_the_unit_it_names(x, unit):
    q = x * _UNIT[unit]
    p = sim.probe("p", q, unit=unit)
    assert p.value == pytest.approx(x, rel=1e-9, abs=1e-12) and p.unit == unit and p.dim == q.dim


@given(finite, finite)
def test_ticks_cover_any_range(a, b):
    lo, hi = sorted((a, b))
    ticks = chart.nice_ticks(lo, hi)
    assert ticks == sorted(ticks) and len(ticks) <= 12
    assert ticks[0] <= lo + 1e-9 * max(1, abs(lo)) and ticks[-1] >= hi - 1e-9 * max(1, abs(hi))


@given(st.lists(st.lists(st.one_of(st.none(), finite), min_size=3, max_size=3), min_size=1, max_size=5))
def test_the_csv_has_a_row_a_step_and_a_column_a_series(columns):
    out = {"key": "k", "unit": "mm", "xs": [0.0, 1.0, 2.0], "texts": ["0mm", "1mm", "2mm"],
           "steps": [SweepStep(t, x) for t, x in zip(["0mm", "1mm", "2mm"], [0.0, 1.0, 2.0])],
           "series": [Series(f"s{k}", "N", "p", "probe", values) for k, values in enumerate(columns)]}
    rows = list(csv.reader(io.StringIO(csv_text(out))))
    assert len(rows) == 4 and all(len(r) == len(columns) + 2 for r in rows)
    for k, values in enumerate(columns):
        for row, v in zip(rows[1:], values):
            cell = row[k + 1]
            assert (cell == "") if v is None else float(cell) == pytest.approx(v, rel=1e-5, abs=1e-300)
