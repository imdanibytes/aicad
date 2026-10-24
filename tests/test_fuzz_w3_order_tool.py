"""W3 Task 11 fuzz: build_order drives a step's screws with the tool the model's own `reach` gives their holes, so
it agrees with that reach. On `tests/test_w3_order_tool.py`'s rig, the hood's beam at a height and a reach over the
tap's axis drawn from a grid, a straight key or a ball-end key named in reach: the tab's step is blocked in the build
order exactly where reach blocks its screw (the base, the hood's part, has no screws and goes on first)."""
import functools

from hypothesis import given
from hypothesis import strategies as st

from aicad import M3, Box, Datum, Holes, ball_key, build, hex_key, hole, mm, xyz
from tests.test_w3_order_tool import Hooded, Rig

TOOLS = {"own": None, "hex": hex_key(), "ball": ball_key()}


@functools.cache
def _rig(height: int, over: int, tool: str) -> tuple[bool, bool]:
    """(reach passes, build_order passes): the beam's underside `height` mm over the plate, its free end `over` mm
    past the tap's axis (+x), the tab's screw reached with `tool`."""

    class Hood(Hooded):
        def build(self):
            self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
            self.column = Box(10 * mm, 20 * mm, (height + 5) * mm).at(-50 * mm, 0 * mm, 0 * mm)
            self.beam = Box((55 + over) * mm, 20 * mm, 5 * mm).at((over - 55) / 2 * mm, 0 * mm, height * mm)
            self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
            self.tap = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck)

    rig = type("R", (Rig,), {"tool": TOOLS[tool], "hood": Hood})
    r = build(rig(), deferred=True)
    got = {c.name.split("(")[0]: c.passed for c in r.checks}
    return got["reach"], got["build_order"]


@given(st.integers(15, 40), st.integers(-10, 10), st.sampled_from(sorted(TOOLS)))
def test_the_order_blocks_the_tabs_screw_where_reach_does(height, over, tool):
    reached, ordered = _rig(height, over, tool)
    assert reached == ordered, (height, over, tool, reached, ordered)
