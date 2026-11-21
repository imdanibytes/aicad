"""Heat round two (analysis layer spec §4 row P7's carry-overs): the electrics kit's loss figures by what a load is
(`aicad.kits.electrics_facets.loss_data`), each from its draw on its circuit, and fuzzed: never negative, finite, and
never falling as its current rises."""
import math
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, V, W
from aicad.kits.devices.device_catalogue import controller, driver
from aicad.kits.devices.mains_catalogue import button, contactor
from aicad.kits.cnc.tool_data import spindle
from aicad.kits.electrics_facets import loss_data as ld
from aicad.kits.mech.catalogue.data import nema


def _load(amps, feeds=()):
    return NS(amps=None if amps is None else amps * A, port=NS(power=NS(feeds=feeds, role="into")))


def _circuit(volts):
    return NS(volts=None if volts is None else volts * V)


class _Walk:
    def __init__(self, motor_amps=None, out_watts=None):
        self.motor_amps, self.out_watts = motor_amps, out_watts

    def draw(self, port):
        if port == "motor" and self.motor_amps is not None:
            return NS(amps=self.motor_amps * A, watts=None, loads=())
        if port == "out" and self.out_watts is not None:
            return NS(amps=1 * A, watts=NS(value=self.out_watts), loads=())
        return None


def _owner(spec, ports=None):
    return NS(spec=spec, ports=ports or {})


def _motor(ohm):
    m = nema(17)
    return replace(m, torque=replace(m.torque, resistance=ohm))


def test_a_steppers_windings_are_two_phases_at_its_current():
    owner = _owner(_motor(0.9))
    watts, words = ld.rule_loss(owner, _load(2.8), _circuit(None), _Walk())
    assert watts == pytest.approx(2 * 2.8 ** 2 * 0.9) and "0.9Ω" in words


def test_a_drivers_loss_is_its_logic_bridges_and_switching():
    owner = _owner(driver("DM556"), ports={"motor": "motor"})
    watts, words = ld.rule_loss(owner, _load(1.876), _circuit(48), _Walk(motor_amps=2.8))
    assert watts == pytest.approx(1.0 + 2 * 0.1 * 2.8 ** 2 + 2 * 0.004 * 48 * 2.8) and "assumed" in words
    # its motor's current not found: its feed's draw over its share
    watts2, _ = ld.rule_loss(owner, _load(1.876), _circuit(48), _Walk())
    assert watts2 == pytest.approx(1.0 + 2 * 0.1 * 2.8 ** 2 + 2 * 0.004 * 48 * 2.8, rel=1e-3)


def test_a_governor_loses_its_efficiencys_share_of_what_it_gives():
    owner = _owner(controller(), ports={"out": "out"})
    watts, _ = ld.rule_loss(owner, _load(4.25, feeds=("out",)), _circuit(230), _Walk(out_watts=500.0))
    assert watts == pytest.approx(0.1 / 0.9 * 500)


def test_a_contactors_coil_and_poles():
    owner = _owner(replace(contactor(), coil_va=2.0))
    coil, _ = ld.rule_loss(owner, _load(0.0087), _circuit(230), _Walk())
    pole, _ = ld.rule_loss(owner, _load(4.25, feeds=("t1",)), _circuit(230), _Walk())
    assert coil == pytest.approx(1.0) and pole == pytest.approx(4.25 ** 2 * 0.003)


def test_a_spindles_body_keeps_a_share_of_its_losses():
    owner = _owner(replace(spindle(), power_in=500 * W, power_out=173 * W))
    watts, words = ld.rule_loss(owner, _load(5.0), _circuit(100), _Walk())
    assert watts == pytest.approx(0.05 * (1 - 173 / 500) * 500) and "its own fan" in words


def test_a_part_of_your_own_gives_its_heat_share():
    class Fan:
        heat_share = 1.0

        def __init__(self):
            self.ports = {}

    watts, words = ld.rule_loss(Fan(), _load(0.1), _circuit(24), _Walk())
    assert watts == pytest.approx(2.4) and "Fan.heat_share" in words


def test_no_rule_no_figure():
    assert ld.rule_loss(_owner(None), _load(1.0), _circuit(5), _Walk()) is None
    assert ld.rule_loss(_owner(_motor(None)), _load(1.0), _circuit(5), _Walk()) is None
    assert ld.rule_loss(_owner(_motor(1.0)), _load(None), _circuit(5), _Walk()) is None


KINDS = {
    "motor": lambda: _owner(_motor(0.9)),
    "stepper_driver": lambda: _owner(driver("DM556")),
    "contactor": lambda: _owner(replace(contactor(), coil_va=2.0)),
    "pushbutton": lambda: _owner(button()),
    "spindle": lambda: _owner(replace(spindle(), power_in=500 * W, power_out=173 * W)),
}


@given(st.sampled_from(sorted(KINDS)), st.floats(0.0, 50.0), st.floats(0.0, 50.0), st.floats(1.0, 400.0),
       st.booleans())
def test_a_rules_loss_is_finite_never_negative_and_never_falls_with_current(kind, a, b, volts, through):
    owner = KINDS[kind]()
    lo, hi = sorted((a, b))
    feeds = ("t1",) if through else ()
    small = ld.rule_loss(owner, _load(lo, feeds), _circuit(volts), _Walk())
    big = ld.rule_loss(owner, _load(hi, feeds), _circuit(volts), _Walk())
    assert small is not None and big is not None
    assert all(math.isfinite(w) and w >= 0 for w, _ in (small, big))
    assert big[0] >= small[0] - 1e-12
