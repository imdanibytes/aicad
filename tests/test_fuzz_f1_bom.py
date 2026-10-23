"""F1 Task 4: ids and the three formats over any rows."""
import csv
import io
import json

from hypothesis import given, strategies as st

from aicad.fab.bom import Row, bom_csv, bom_json, ids

text = st.text(st.characters(blacklist_categories=("Cs",)), max_size=30)
rows = st.lists(st.builds(Row, id=st.just(""), kind=st.sampled_from(["made", "bought", "fastener", "stock"]),
                          designation=text, qty=st.integers(1, 500), unit=st.sampled_from(["each", "m", "ml"]),
                          process=text, material=text, stock=text, file=text, used_on=text, source=text),
                max_size=40)


@given(rows)
def test_ids_are_unique_and_prefixed_by_kind_in_order(rs):
    out = ids(rs)
    assert len({r.id for r in out}) == len(out)
    for r in out:
        assert r.id[0] == {"made": "P", "bought": "B", "fastener": "F", "stock": "C"}[r.kind]
    for k in "PBFC":
        mine = [int(r.id[1:]) for r in out if r.id[0] == k]
        assert mine == list(range(1, len(mine) + 1))


@given(rows)
def test_csv_and_json_round_trip(rs):
    out = ids(rs)
    back = list(csv.DictReader(io.StringIO(bom_csv(out))))
    assert [(b["id"], b["designation"], int(b["qty"])) for b in back] == [(r.id, r.designation, r.qty) for r in out]
    data = json.loads(bom_json(out, {}))
    assert [d["designation"] for d in data["rows"]] == [r.designation for r in out]
