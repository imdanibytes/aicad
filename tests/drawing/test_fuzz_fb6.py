"""Fuzzing fix batch 6's invariants (M9 spec §10, §11, §16):

- stacked limits: any `(upper, lower)` tolerance `tolerance.tol_text` writes with two deviations reads back as them
  (`dimension.split_limits`), and `dim_texts` sets the lower on the nominal's baseline, the upper above it, both after
  the nominal, the block as wide as `text_width`;
- the lint per hole and per direction: a hole feature with every hole located along both axes and sized has no
  finding; taking away any one key, or leaving the record that holds it unplaced, gives exactly one finding for it."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing import text as metrics
from aicad.drawing.dimension import DEV, dim_texts, split_limits, text_width
from aicad.drawing.lint import LintFeature, undimensioned
from aicad.drawing.tolerance import num, tol_text

deviation = st.integers(-500, 500).map(lambda k: k / 1000)


@given(st.floats(0.5, 900.0, allow_nan=False), deviation, deviation, st.floats(-180.0, 180.0, allow_nan=False))
def test_limits_read_back_and_stack(value, a, b, angle):
    upper, lower = max(a, b), min(a, b)
    text = tol_text(value, (upper, lower))
    got = split_limits(text)
    if num(upper) == num(-lower) and num(upper) != "0":
        assert got is None and "±" in text  # equal and opposite: one line
        return
    assert got is not None
    main, up, lo, paren = got
    assert main == num(value, 3) and not paren
    assert float(up) == float(num(upper)) and float(lo) == float(num(lower))
    texts = dim_texts((3.0, -2.0), text, 3.5, "start", angle)
    assert [t.text for t in texts] == [main, up, lo]
    r = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    n = (-r[1], r[0])

    def local(t):
        d = (t.at[0] - 3.0, t.at[1] + 2.0)
        return d[0] * r[0] + d[1] * r[1], d[0] * n[0] + d[1] * n[1]

    (x0, y0), (xu, yu), (xl, yl) = (local(t) for t in texts)
    assert abs(x0) < 1e-9 and abs(y0) < 1e-9 and abs(yl) < 1e-9 and yu > DEV * 0.7
    assert abs(xu - xl) < 1e-9 and xu >= metrics.width(main, 3.5)
    assert abs(xu + max(metrics.width(up, DEV), metrics.width(lo, DEV)) - text_width(text, 3.5)) < 1e-9


@given(st.integers(1, 6), st.data())
def test_every_key_counts(n, data):
    ids = [f"A{i + 1}" for i in range(n)]
    feature = LintFeature("p.h", tuple(ids), "f.py:1", tuple(((f"located {h} {ax}",),) for h in ids for ax in "xy"),
                      tuple(((f"sized {h}",),) for h in ids))
    records = [{"covers": (f"located {h} {ax}",), "placed": "drawn"} for h in ids for ax in "xy"]
    records.append({"covers": tuple(f"sized {h}" for h in ids), "placed": "table"})
    assert undimensioned("p", [feature], records, []) == []
    i = data.draw(st.integers(0, len(records) - 1))
    how = data.draw(st.sampled_from(["drop", "unplaced"]))
    cut = [r for j, r in enumerate(records) if j != i] if how == "drop" else \
        [{**r, "placed": "not placed"} if j == i else r for j, r in enumerate(records)]
    split = data.draw(st.booleans())  # the same keys as declared records instead
    got = undimensioned("p", [feature], cut[:len(cut) // 2], cut[len(cut) // 2:]) if split else \
        undimensioned("p", [feature], cut, [])
    want = "p.h: not sized" if i == len(records) - 1 else "p.h: not located"
    assert [d.message for d in got] == [want]
