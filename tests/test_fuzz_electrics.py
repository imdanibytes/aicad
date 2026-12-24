"""W3 Task 7 fuzz (spec §10.2): adding a load to a supply's tree never lowers the `supply` rule's draw, and never turns
a failing `supply` into a passing one (all loads at once, Decision 2), at any ambient and margin."""
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Assembly, mm
from aicad.checks import FAIL
from aicad.kits.wiring.kernel.electrics_measured import measure_rule
from aicad.kits.devices import PowerSupply
from aicad.kits.wiring import Cable, electrics_ok
from aicad.kits.devices.device_catalogue import SUPPLIES
from tests.w3_fixtures import Load

amps = st.floats(0.05, 6.0, allow_nan=False)
supplies_24 = st.sampled_from(sorted(n for n, s in SUPPLIES.items() if s.volts == 24))


def _tree(psu: str, loads: list):
    class Tree(Assembly):
        def build(self):
            self.psu = PowerSupply(psu)
            for i, a in enumerate(loads):
                load = Load(amps=a * A).at(400 * mm, (i * 60) * mm, 0 * mm)
                setattr(self, f"load{i}", load)
                setattr(self, f"c{i}", Cable("CF9_4X05", ends=(self.psu.dc_out, load.dc_in)))

    t = Tree()
    t.record()
    return t


def _supply(tree, ambient, margin):
    [decl] = [d for d in electrics_ok(tree, ambient=ambient, margin=margin) if d.rule == "supply"]
    status, _, _, inputs = measure_rule(SimpleNamespace(part=tree), decl)
    draw = next(i for i in inputs if i.name == "draw")
    return status, draw.value.value


@given(supplies_24, st.lists(amps, min_size=1, max_size=5), amps, st.floats(20, 70), st.floats(0, 0.85))
def test_a_load_added_never_lowers_the_draw_nor_passes_a_failing_supply(psu, loads, extra, ambient, margin):
    before, draw_before = _supply(_tree(psu, loads), ambient, margin)
    after, draw_after = _supply(_tree(psu, [*loads, extra]), ambient, margin)
    assert draw_after >= draw_before - 1e-9
    assert draw_after == pytest.approx(draw_before + extra)
    if before == FAIL:
        assert after == FAIL
