"""Property-based fuzz of the clearance listing (one motion state, W2 spec §2.5, #63.3) on `clearance_rig.Rig`, its
car lifted and its wall placed at random (the wall anywhere, overlapping the car or not):

- the listing is sorted, nearest first, and its nearest `limit` pairs are the whole listing's first `limit`;
- each pair's distance is what `aicad measure "distance(a, b)"` reads between the two parts (to 1e-3mm), and what
  the rig's geometry says it is;
- a pair is flagged `touch` or `overlap` exactly when it lies at or under the sweep's clear.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_CLEARANCES` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w2s_clearances.py --hypothesis-profile=fuzz
"""
import os

import pytest
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import build
from aicad.kernel.measure.clearances import clearances
from aicad.kernel.measure_expr import measure
from tests.mech import clearance_rig as C

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_CLEARANCES", "100"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


def _expected(a: str, b: str, lift: float, wall_x: float) -> float:
    """The rig's own distance between two of its parts (the car at x -10 to 10, z lift to lift + 10)."""
    if {a, b} == {"f.car", "f.base"}:
        return lift
    gap = max(wall_x - 2.5 - 10.0, -10.0 - (wall_x + 2.5), 0.0)  # along x; the wall spans the car's y and z
    return gap


@examples(5)
@given(st.floats(0.0, 5.0).map(lambda v: round(v, 3)), st.floats(-60.0, 120.0).map(lambda v: round(v, 3)),
       st.integers(1, 2))
def test_the_listing_is_sorted_exact_and_flagged(lift, wall_x, limit):
    built = build(type("F", (C.Rig,), {"lift": lift, "wall_x": wall_x})(), checks=False)
    every = clearances(built.built, "travel", every=True)
    head = clearances(built.built, "travel", limit=limit)
    distances = [p["distance"].value for p in every["pairs"]]
    assert distances == sorted(distances)
    assert [d["distance"].value for d in head["pairs"]] == pytest.approx(distances[:limit], abs=1e-9)
    assert head["of"] == every["of"] == 2 and len(head["pairs"]) == limit
    clear = every["clear"].value
    for p in every["pairs"]:
        read = measure(built, f"distance({p['a']}, {p['b']})")["value"]["value"]
        assert p["distance"].value == pytest.approx(read, abs=1e-3)
        assert p["distance"].value == pytest.approx(_expected(p["a"], p["b"], lift, wall_x), abs=1e-3)
        assert ("flag" in p) == (p["distance"].value <= clear)
