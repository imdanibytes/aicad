"""F1 Task 7: pure properties. For any rail length from 60 to 2000mm both of `RailSpec.holes`' end distances lie within
the maker's `[end_min, end_max]` (so a centred rail never warns), and `cuts_tsv` round-trips every row's id and
length through `csv.reader(delimiter="\\t")`."""
import csv
import io

from hypothesis import given, strategies as st

from aicad.core.units import mm
from aicad.fab.tables import CutRow, cuts_md, cuts_tsv
from aicad.kits.mech.catalogue.data import RAILS

cell = st.text(st.characters(blacklist_categories=("Cs",), blacklist_characters="\r\n"), max_size=12)


@given(st.sampled_from(sorted(RAILS)), st.floats(60, 2000, allow_nan=False))
def test_a_centred_rails_ends_are_within_the_makers_bounds(name, length):
    spec = RAILS[name]
    xs = [x.value for x in spec.holes(length * mm)]
    lo, hi = spec.end_min.value, spec.end_max.value
    assert lo - 1e-6 <= xs[0] <= hi + 1e-6 and lo - 1e-6 <= length - xs[-1] <= hi + 1e-6


@given(st.lists(st.tuples(st.from_regex(r"C[0-9]{2}", fullmatch=True), st.floats(1, 5000, allow_nan=False), cell,
                          cell), min_size=1, max_size=8))
def test_cuts_tsv_round_trips_ids_and_lengths(items):
    rows = [CutRow(i, "bought", f"part {k}", f"{length:g}", a, b, "", "") for k, (i, length, a, b) in enumerate(items)]
    got = list(csv.reader(io.StringIO(cuts_tsv(rows, "")), delimiter="\t"))
    body = [r for r in got if r and r[0] in {i for i, *_ in items}]
    assert [(r[0], r[3]) for r in body] == [(row.id, row.length) for row in rows]
    assert cuts_md(rows, "")  # renders
