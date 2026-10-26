"""W4 (mains): a cabled mains circuit is walked and checked. A pass-through's output takes its input's volts
(`passes=`), a supply's input draws its maker's current at rated load (`ac_amps=`), a fuse keeps its own 25%
(`margin=`), contacts in parallel onto one coil count once; `earthed` holds each bond to the PE's origin through earth
conductors; `estop_ok` holds a stop to cut its loads and nothing to restart on its own."""
from types import SimpleNamespace

import pytest

from aicad import A, V
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.power import Power, PowerError
from aicad.kernel.electrics import measure_rule
from aicad.parts import electrics_ok
from aicad.parts.circuits import circuits
from aicad.parts.electrics import estop_ok

from tests.w4_fixtures import Mains


def _run(cls=Mains, **kw):
    a = type("M", (cls,), kw)() if kw else cls()
    a.record()
    return a


def _rule(a, label):
    decls = {d.label: d for d in electrics_ok(a)}
    assert label in decls, sorted(decls)
    status, message, code, _ = measure_rule(SimpleNamespace(part=a), decls[label])
    return status, message


def _estop(a):
    decl = estop_ok(a, a.stop, cuts=[a.psu.dc_out])
    status, message, _, _ = measure_rule(SimpleNamespace(part=a), decl)
    return status, message


# --- Power --------------------------------------------------------------------------------------------------------

def test_power_refusals():
    with pytest.raises(PowerError, match="volts=None"):
        Power.out(230 * V, 10 * A, ac=True, passes="line")
    with pytest.raises(PowerError, match="margin"):
        Power.out(230 * V, 10 * A, ac=True, margin=1.5)
    with pytest.raises(PowerError, match="ac=True"):
        Power.into((90 * V, 264 * V), ac_amps=((115 * V, 6.8 * A),))
    with pytest.raises(PowerError, match="not two"):
        Power.into((90 * V, 264 * V), ac=True, amps=1 * A, ac_amps=((115 * V, 6.8 * A),))
    with pytest.raises(PowerError, match="source"):
        Power.earth("ground")


def test_ac_draw_holds_volt_amps_between_rows():
    p = Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 6.8 * A), (230 * V, 3.4 * A)))
    assert p.ac_draw(230 * V)[0].value == pytest.approx(3.4)
    assert p.ac_draw(120 * V)[0].value == pytest.approx(6.8 * 115 / 120)
    assert p.ac_draw(100 * V)[0].value == pytest.approx(6.8 * 115 / 100)
    assert p.ac_draw(240 * V)[0].value == pytest.approx(3.4)  # over the top row: never under-read


# --- the walk -----------------------------------------------------------------------------------------------------

def test_pass_through_takes_its_inputs_volts_and_parallel_contacts_count_once():
    a = _run()
    walk = circuits(a)
    assert walk.of(a.w_psu).volts.value == pytest.approx(230)
    assert walk.of(a.w_coil).volts.value == pytest.approx(230)
    # the supply's input at 230V: 3.4A; the coil's 0.04A once on the inlet, though two contacts feed it
    assert walk.draw(a.inlet.line).amps.value == pytest.approx(3.4 + 0.04)
    assert walk.draw(a.k.n14).amps.value == pytest.approx(0.04)  # each parallel contact held to the whole coil
    assert walk.draw(a.start.load).amps.value == pytest.approx(0.04)


def test_fuse_keeps_its_own_margin():
    status, message = _rule(_run(), "electrics_ok(supply, inlet.line)")
    assert status == PASS and "25%" in message
    status, message = _rule(_run(volts=115 * V, fuse=8 * A), "electrics_ok(supply, inlet.line)")
    assert status == FAIL and "6.84A" in message  # 6.8 + 0.04 over 75% of 8A


def test_mains_volts_window_is_checked():
    status, message = _rule(_run(volts=120 * V, fuse=10 * A), "electrics_ok(volts, k.a1)")
    assert status == FAIL and "195.5 to 253V" in message
    status, _ = _rule(_run(), "electrics_ok(volts, psu.ac_in)")
    assert status == PASS


# --- earthed ------------------------------------------------------------------------------------------------------

def test_earthed_passes_bonded_and_fails_unbonded():
    status, message = _rule(_run(), "electrics_ok(earthed, psu.fg)")
    assert status == PASS and "inlet.pe" in message
    status, message = _rule(_run(fg=False), "electrics_ok(earthed, psu.ac_in)")
    assert status == FAIL and "no earth bond" in message
    status, _ = _rule(_run(), "electrics_ok(earthed, k.a1)")  # double insulated
    assert status == PASS


def test_earth_conductor_must_carry_an_earth_core_as_large_as_its_lines():
    status, message = _rule(_run(earth="CF9_4X05"), "electrics_ok(earthed, psu.fg)")
    assert status == FAIL and "no green-yellow core" in message
    status, message = _rule(_run(earth="CF130UL_4G05"), "electrics_ok(earthed, psu.fg)")
    assert status == FAIL and "under the 0.75mm²" in message


# --- estop_ok -----------------------------------------------------------------------------------------------------

def test_estop_cuts_through_a_latched_contactor():
    status, message = _estop(_run())
    assert status == PASS and "k.t1" in message


def test_estop_not_on_the_coil_fails():
    status, message = _estop(_run(latch=False, stop_on_coil=False))
    assert status == FAIL and "keeps its power" in message


def test_estop_without_a_latch_restarts_on_its_own():
    status, message = _estop(_run(latch=False))
    assert status == FAIL and "comes back on its own" in message


def test_estop_refusals():
    a = _run()
    with pytest.raises(ModelError, match="cuts="):
        estop_ok(a, a.stop, cuts=[])
    with pytest.raises(ModelError, match="NC contact"):
        estop_ok(a, a.motor, cuts=[a.psu.dc_out])


# --- the catalogue's parts, wired as the router wires them -----------------------------------------------------------

from tests.w4_fixtures import Panel  # noqa: E402


def _all(a):
    return {d.label: measure_rule(SimpleNamespace(part=a), d)[:2] for d in electrics_ok(a)}


def test_catalogue_panel_passes_and_its_estop_cuts_both_supplies():
    a = _run(Panel)
    got = _all(a)
    assert all(status == PASS for status, _ in got.values()), {k: v for k, v in got.items() if v[0] != PASS}
    status, message = measure_rule(SimpleNamespace(part=a),
                                   estop_ok(a, a.stop, cuts=[a.psu.dc_out, a.governor.spindle]))[:2]
    assert status == PASS and "positively" in message
    # the supply draws its maker's input current scaled by its output's load: 3A of motor at 48V
    assert "144W of its 350.4W" in got["electrics_ok(fed, psu.ac_in)"][1]


def test_catalogue_panel_cord_without_its_earth_core_fails():
    status, message = _all(_run(Panel, bonded=False))["electrics_ok(earthed, governor.pe)"]
    assert status == FAIL and "not bonded" in message


def test_catalogue_panel_at_115v_overloads_its_inlet_fuse():
    # at 115V the governor's 10.2A (assumed) alone is over 75% of a T10A
    status, message = _all(_run(Panel, mains=115 * V))["electrics_ok(supply, inlet.line)"]
    assert status == FAIL


def test_cable_pe_refusals():
    from aicad.parts.cables import CableError

    class Bad(Panel):
        cord = "CF9_4X05"  # no green-yellow core

    with pytest.raises(CableError, match="green-yellow core"):
        _run(Bad)


def test_part_refusals():
    from aicad.parts import IecInlet
    from aicad.parts.data import PartError

    with pytest.raises(PartError, match="over its own"):
        IecInlet(fuse="LF218_T10A", spec=__import__("dataclasses").replace(
            __import__("aicad.parts.mains_data", fromlist=["inlet"]).inlet(), amps=6.0)).record()
    with pytest.raises(PartError, match="rating"):
        IecInlet(mains=400 * V).record()


def test_ac_amps_rows_refusals():
    with pytest.raises(PowerError, match="twice"):
        Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 6.8 * A), (115 * V, 3.4 * A)))
    with pytest.raises(PowerError, match="no more at a higher line"):
        Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 3.4 * A), (230 * V, 6.8 * A)))
