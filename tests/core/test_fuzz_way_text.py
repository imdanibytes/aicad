"""W10's invariants on random input (fuzz):

- a way said by `states.way_text` is an axis only within a degree of it, else its stated tilt is its angle off the
  axis it names (to the degree it prints), and that axis is the nearest one;
- `drawing.sheet.choose` never puts views on a sheet that cannot hold them, and takes A1 or A0 only for views no
  sheet up to A2 holds at 1:50.

    uv run pytest tests/core/test_fuzz_way_text.py --hypothesis-profile=fuzz
"""
import math
import re

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.drawing.sheet import LARGE, SCALES, _fit, choose, scale_value
from aicad.kernel.states import SQUARE_DEG, way_text

pytestmark = pytest.mark.fuzz

COMPONENT = st.floats(-1, 1, allow_nan=False)


@given(COMPONENT, COMPONENT, COMPONENT)
def test_a_way_names_its_nearest_axis_and_its_tilt(x, y, z):
    norm = math.sqrt(x * x + y * y + z * z)
    assume(norm > 1e-3)
    v = (x / norm, y / norm, z / norm)
    i = max(range(3), key=lambda k: abs(v[k]))
    axis = f"{'+' if v[i] > 0 else '-'}{'xyz'[i]}"
    lean = math.degrees(math.acos(min(1.0, abs(v[i]))))
    text = way_text(v)
    assert text.startswith(axis)
    if text == axis:
        assert lean <= SQUARE_DEG
    else:
        got = re.match(r"[+-][xyz] tilted (\d+)° toward ", text)
        assert got and abs(int(got.group(1)) - lean) <= 0.5 + 1e-9
        assert lean > SQUARE_DEG


@given(st.floats(10, 100_000), st.floats(0.2, 5))
def test_views_go_on_a_sheet_that_holds_them(width, aspect):
    def size_at(k):
        return width * k, width * aspect * k

    try:
        name, portrait, scale = choose(size_at)
    except Exception:  # builtin-ok: no sheet holds them at 1:50, which the next lines check
        assert all(_fit(size_at, n, SCALES[-1]) is None for n in ("A2", *LARGE))
        return
    assert _fit(size_at, name, scale) is not None
    if name in LARGE:
        assert _fit(size_at, "A2", SCALES[-1]) is None
    assert scale_value(scale) > 0
