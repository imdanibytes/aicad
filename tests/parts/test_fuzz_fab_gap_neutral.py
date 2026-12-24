"""Fab gaps 2026-11-07, fuzzed: whatever the supplies on a neutral splice and their draws, each cord's blue lands on
an opening of its own (a pin holds one conductor), every neutral is one net apart from the line, and the inlet's
return carries the sum of their draws. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Pin, Power, V, mm
from aicad.kits.devices import Splice
from aicad.kits.wiring import Cable
from aicad.kits.wiring.circuits import circuits
from aicad.kits.wiring.landing import NEUTRAL_DECLARED, Landings
from aicad.kits.wiring.nets import nets
from tests.parts.w5_bed import FIX, _machine, device


def _rig(draws):
    def build(self):
        self.inlet = device("Inlet", [("line", Power.out(230 * V, 16 * A, ac=True, source=FIX),
                                       (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False)], 0)
        self.nbar = Splice("WAGO_221_415").at(50 * mm, 50 * mm, 0 * mm)
        self.w_n = Cable("H07V_K_1", ends=(self.inlet.line, self.nbar.n), returns=True)
        for i, amps in enumerate(draws):
            s = device(f"Supply{i}", [("ac_in", Power.into(230 * V, amps=amps * A, ac=True, source=FIX),
                                       (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False)], 100 + 100 * i)
            setattr(self, f"s{i}", s)
            setattr(self, f"c{i}", Cable("H05VV_F_3G1", ends=(self.inlet.line, s.ac_in), neutral=(self.nbar.n, s.ac_in)))

    return _machine(build)


@given(st.lists(st.floats(0.05, 3.0), min_size=1, max_size=4))
def test_each_neutral_its_own_opening_one_net_and_the_return_carries_the_sum(draws):
    asm = _rig(draws)
    found = Landings(asm)
    openings = [found.of(asm.w_n).cores[0].b[0].pin.name]
    for i in range(len(draws)):
        [core] = [c for c in found.of(getattr(asm, f"c{i}")).cores if c.rule == NEUTRAL_DECLARED]
        openings.append(core.a[0].pin.name)
    assert len(set(openings)) == len(openings), openings
    n = nets(asm)
    neutral = n.of((asm.inlet.line, "N"))
    assert all(n.of((getattr(asm, f"s{i}").ac_in, "N")) is neutral for i in range(len(draws)))
    assert neutral is not n.of((asm.inlet.line, "L"))
    assert circuits(asm).current(asm.w_n).amps.value == pytest.approx(sum(draws))
