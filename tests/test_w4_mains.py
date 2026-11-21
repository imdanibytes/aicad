"""W4 (mains): a cabled mains circuit is walked and checked. A pass-through's output takes its input's volts
(`passes=`), a supply's input draws its maker's current at rated load (`ac_amps=`), a fuse keeps its own 25%
(`margin=`), contacts in parallel onto one coil count once; `earthed` holds each bond to the PE's origin through earth
conductors; `estop_ok` holds a stop to cut its loads and nothing to restart on its own."""
from types import SimpleNamespace

import pytest

from aicad import A, V, mm
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.power import Power, PowerError
from aicad.electrics.kernel.electrics_measured import measure_rule
from aicad.parts import electrics_ok
from aicad.electrics.circuits import circuits
from aicad.electrics.electrics_ok import estop_ok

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


def test_an_unwired_pass_through_input_is_said_not_checked_not_a_crash():
    """A mains pass-through's input (a stop's line: no window of its own, its source's) with no cable passes as not
    checked, saying so, where its volts rule once raised unpacking the missing window."""

    class Spare(Mains):
        def build(self):
            super().build()
            from tests.w4_fixtures import Stop
            self.spare = Stop().at(100 * mm, 200 * mm, 0 * mm)

    status, message = _rule(_run(Spare), "electrics_ok(volts, spare.line)")
    assert status == PASS and "not checked: mains, no cable reaches it (its window its source's)" in message, message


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
    from aicad.cables.cable import CableError

    class Bad(Panel):
        cord = "CF9_4X05"  # no green-yellow core

    with pytest.raises(CableError, match="green-yellow core"):
        _run(Bad)


def test_part_refusals():
    from aicad.kits.devices import IecInlet
    from aicad.parts.data import PartError

    with pytest.raises(PartError, match="over its own"):
        IecInlet(fuse="LF218_T10A", spec=__import__("dataclasses").replace(
            __import__("aicad.kits.devices.mains_catalogue", fromlist=["inlet"]).inlet(), amps=6.0)).record()
    with pytest.raises(PartError, match="rating"):
        IecInlet(mains=400 * V).record()


def test_ac_amps_rows_refusals():
    with pytest.raises(PowerError, match="twice"):
        Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 6.8 * A), (115 * V, 3.4 * A)))
    with pytest.raises(PowerError, match="no more at a higher line"):
        Power.into((90 * V, 264 * V), ac=True, ac_amps=((115 * V, 3.4 * A), (230 * V, 6.8 * A)))


GLAND_PROJECT = '''
from aicad import *
from aicad import hole
from aicad.kits.devices import GLAND_M16, CableGland
from aicad.parts import Cable, cables_ok


class Plate(Part):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 4 * mm).at(0 * mm, 0 * mm, -4 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -4 * mm), normal="-z")
        self.hole = Holes(hole.panel(GLAND_M16), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.under)


class Block(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("end", self.end_frame)


class Box_(Assembly):
    def build(self):
        self.plate = Plate()
        self.gland = CableGland(wall=4 * mm).at(0 * mm, 0 * mm, -4 * mm, axis="-z")
        self.top = Block().at(0 * mm, 0 * mm, 80 * mm, axis="-z")
        self.bottom = Block().at(0 * mm, 0 * mm, -120 * mm)
        self.cord = Cable("H05VV_F_3G1", ends=(self.top.end, self.bottom.end), via=[self.gland.cable, self.gland.out])

    def checks(self):
        yield from cables_ok(self)


__main_part__ = Box_
'''


def test_a_cord_through_a_gland_sits_on_it(tmp_path):
    """A gland's ports are the cord's ways into and out of it, on its axis: the cord sits on the gland (its bore), not
    8mm off a bare hole's wall, and runs straight through it."""
    from aicad.project import build_file

    root = tmp_path / "g"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "box.py").write_text(GLAND_PROJECT)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    result = build_file("parts/box.py", root=root)
    got = {c.name: c for c in result.checks}
    assert "cables_ok(cord): seated" in got, (sorted(got), getattr(result, "errors", None))
    seated = got["cables_ok(cord): seated"]
    assert seated.status == PASS and "gland.cable" in seated.message, seated.message
    assert got["cables_ok(cord): clear"].status == PASS, got["cables_ok(cord): clear"].message


def test_the_fab_pack_lists_a_cabled_mains_side_once_not_each_input(tmp_path):
    from aicad.electrics.kernel.fab_electrics import MAINS_CABLED, electrics_gaps
    from aicad.project import build_file

    root = tmp_path / "p"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "panel.py").write_text(
        "from aicad.parts import electrics_ok\nfrom tests.w4_fixtures import Panel\n\n\n"
        "class P(Panel):\n    def checks(self):\n        yield from electrics_ok(self)\n\n\n__main_part__ = P\n")
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    gaps = electrics_gaps(build_file("parts/panel.py", root=root))
    assert not [g for g in gaps if "not checked: mains" in g.what], gaps
    assert [g.what for g in gaps].count(MAINS_CABLED[0]) == 1, gaps
