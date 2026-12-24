"""W4 (mains): a cabled mains circuit is walked and checked. A pass-through's output takes its input's volts
(`passes=`), a supply's input draws its maker's current at rated load (`ac_amps=`), a fuse keeps its own 25%
(`margin=`), contacts in parallel onto one coil count once; `earthed` holds each bond to the PE's origin through earth
conductors; `estop_ok` holds a stop to cut its loads and nothing to restart on its own."""
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, V, mm
from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.power import Power, PowerError
from aicad.kits.wiring.kernel.electrics_measured import measure_rule
from aicad.kits.wiring import Cable, electrics_ok
from aicad.kits.wiring.circuits import circuits
from aicad.kits.wiring.electrics_checks import estop_ok

from tests.w4_fixtures import MAINS, Inlet, Mains, Stop, _Box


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


def test_estop_with_only_its_own_hold_in_can_never_start():
    """#218: a hold-in contact holds what already runs; read as closed from rest it passed a panel no one can start."""

    status, message = _estop(_run(button=False))
    assert status == FAIL and "psu.dc_out can never start" in message and "momentary" in message, message


def test_estop_reads_each_input_of_a_part_on_its_own():
    """#218: a part with an input before the stop and one behind it: only the one behind is cut."""

    class Two(Stop):
        def build(self):
            _Box.build(self)
            self._port("logic", -20, Power.into(230 * V, amps=0.1 * A, ac=True, source="fixture"))
            self._port("motor", 20, Power.into(230 * V, amps=1 * A, ac=True, source="fixture"))

    class Rig(Mains):
        def build(self):
            super().build()
            self.two = Two().at(500 * mm, 0 * mm, 0 * mm)
            self.w_logic = Cable(MAINS, ends=(self.inlet.line, self.two.logic))
            self.w_motor = Cable(MAINS, ends=(self.k.t1, self.two.motor))

    a = _run(Rig)
    found = {}
    for cut in (a.two.logic, a.two.motor):
        found[cut.name] = measure_rule(SimpleNamespace(part=a), estop_ok(a, a.stop, cuts=[cut]))[:2]
    assert found["logic"][0] == FAIL and "keeps its power" in found["logic"][1], found["logic"][1]
    assert found["motor"][0] == PASS, found["motor"][1]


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
    from aicad.kits.wiring.cables import CableError

    class Bad(Panel):
        cord = "CF9_4X05"  # no green-yellow core

    with pytest.raises(CableError, match="green-yellow core"):
        _run(Bad)


def test_part_refusals():
    from aicad.kits.devices import IecInlet
    from aicad.parts.bought import PartError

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
from aicad.kits.wiring import Cable, cables_ok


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
    from aicad.kits.wiring.kernel.fab_electrics import MAINS_CABLED, electrics_gaps
    from aicad.project import build_file

    root = tmp_path / "p"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "panel.py").write_text(
        "from aicad.kits.wiring import electrics_ok\nfrom tests.w4_fixtures import Panel\n\n\n"
        "class P(Panel):\n    def checks(self):\n        yield from electrics_ok(self)\n\n\n__main_part__ = P\n")
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    gaps = electrics_gaps(build_file("parts/panel.py", root=root))
    assert not [g for g in gaps if "not checked: mains" in g.what], gaps
    assert [g.what for g in gaps].count(MAINS_CABLED[0]) == 1, gaps


class TwoOut(_Box):
    """A supply with two outputs, its mains draw published at rated load (3.4A at 230V)."""

    def build(self):
        super().build()
        self._port("ac_in", -20, Power.into((90 * V, 264 * V), ac=True, feeds=("dc_out", "dc_aux"),
                                            ac_amps=((115 * V, 6.8 * A), (230 * V, 3.4 * A)), source="fixture"))
        self._port("dc_out", 20, Power.out(24 * V, 10 * A, source="fixture"))
        self._port("dc_aux", 10, Power.out(24 * V, 4 * A, source="fixture"))


def test_a_supply_with_an_uncabled_output_draws_its_rated_current():
    """#219: an output with no cable is not known to draw nothing: the input reads its maker's rated draw, never 0A."""

    class Rig(Assembly):
        def build(self):
            self.inlet = Inlet().at(0 * mm, 0 * mm, 0 * mm)
            self.psu = TwoOut().at(100 * mm, 0 * mm, 0 * mm)
            self.w = Cable(MAINS, ends=(self.inlet.line, self.psu.ac_in))

    a = _run(Rig)
    assert circuits(a).draw(a.inlet.line).amps.value == pytest.approx(3.4)


class Hub(_Box):
    """A mains hub whose `f1` is a contact in parallel with another part's, its `f2` its own: `kw` how it draws."""

    def __init__(self, kw, **params):
        super().__init__(**params)
        self.kw = kw

    def build(self):
        super().build()
        self._port("line", -20, Power.into(230 * V, ac=True, feeds=("f1", "f2"), source="fixture", **self.kw))
        self._port("f1", 20, Power.out(None, 10 * A, ac=True, passes="line", source="fixture"))
        self._port("f2", 10, Power.out(230 * V, 10 * A, ac=True, source="fixture"))


class AcLoad(_Box):
    def __init__(self, amps, **params):
        super().__init__(**params)
        self.amps = amps

    def build(self):
        super().build()
        self._port("line", -20, Power.into(230 * V, amps=self.amps, ac=True, source="fixture"))


@pytest.mark.parametrize("kw", [{"share": 1.0}, {"share": {"f1": 1.0, "f2": 1.0}}, {"efficiency": 1.0}])
def test_each_feed_is_shared_by_its_own_parallel_contacts_only(kw):
    """#235: two contacts share one 1A load; the hub's other output's 5A is its own, however its draw is given."""

    class Rig(Assembly):
        def build(self):
            self.inlet = Inlet().at(0 * mm, 0 * mm, 0 * mm)
            self.hub = Hub(kw).at(100 * mm, 0 * mm, 0 * mm)
            self.peer = Stop().at(100 * mm, 100 * mm, 0 * mm)
            self.shared = AcLoad(1 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.own = AcLoad(5 * A).at(200 * mm, 100 * mm, 0 * mm)
            self.w_hub = Cable(MAINS, ends=(self.inlet.line, self.hub.line))
            self.w_peer = Cable(MAINS, ends=(self.inlet.line, self.peer.line))
            self.w_1 = Cable(MAINS, ends=(self.hub.f1, self.shared.line))
            self.w_2 = Cable(MAINS, ends=(self.peer.load, self.shared.line))
            self.w_own = Cable(MAINS, ends=(self.hub.f2, self.own.line))

    a = _run(Rig)
    walk = circuits(a)
    assert walk.current(a.w_hub).amps.value == pytest.approx(0.5 + 5)
    assert walk.current(a.w_peer).amps.value == pytest.approx(0.5)


def test_a_mains_circuit_is_no_dc_pair():
    """#220: a mains cord's every loaded core lands; only a DC pair leaves the rest cut back."""
    from aicad.kits.wiring.links import is_dc

    walk = circuits(a := _run())
    assert walk.of(a.w_psu).ac and not is_dc(walk.of(a.w_psu))
    assert not walk.of(a.w_dc).ac and is_dc(walk.of(a.w_dc))


@pytest.mark.parametrize("source, said", [("line", "mains (230V)"), ("dc", "its 24V")])
def test_a_supply_wired_onto_a_signal_input_fails(source, said):
    """#217: a rail or the mains straight on a logic input destroys it: it was read as a load of a few mA."""

    class Logic(_Box):
        def build(self):
            super().build()
            self._port("sig", -20, Power.signal("in", volts=5 * V, source="fixture"))

    class Dc(_Box):
        def build(self):
            super().build()
            self._port("dc", 20, Power.out(24 * V, 5 * A, source="fixture"))

    class Rig(Assembly):
        def build(self):
            self.src = (Inlet() if source == "line" else Dc()).at(0 * mm, 0 * mm, 0 * mm)
            self.logic = Logic().at(100 * mm, 0 * mm, 0 * mm)
            self.w = Cable(MAINS if source == "line" else "CF9_4X05",
                           ends=(getattr(self.src, source), self.logic.sig))

    status, message = _rule(_run(Rig), f"electrics_ok(supply, src.{source})")
    assert status == FAIL and "logic.sig, a signal input" in message and said in message, message


def test_a_contact_is_rated_at_its_circuits_volts():
    """#129: a 240V button on a 480V line kept its 3A; over its rated volts a contact is rated nothing."""
    from aicad.errors import AicadError
    from aicad.kits.devices import MainsButton
    from aicad.kits.devices.mains_catalogue import button

    row = button("XB5AS8444")
    assert row.rating_at(240) == 3 and row.rating_at(241) == 0
    with pytest.raises(AicadError, match="480V is over its contacts' 240V rating"):
        MainsButton("XB5AS8444", mains=480 * V).record()

    class Rig(Assembly):
        volts = 480 * V

        def build(self):
            self.inlet = Inlet(volts=self.volts).at(0 * mm, 0 * mm, 0 * mm)
            self.stop = MainsButton("XB5AS8444").at(100 * mm, 0 * mm, 0 * mm)  # its mains= left at 230V
            self.load = AcLoad(1 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.w_in = Cable(MAINS, ends=(self.inlet.line, self.stop.line))
            self.w_out = Cable(MAINS, ends=(self.stop.load, self.load.line))

    status, message = _rule(_run(Rig), "electrics_ok(supply, stop.load)")
    assert status == FAIL and "on a 480V circuit, over the 240V its contact is rated for" in message, message
    status, message = _rule(_run(Rig, volts=230 * V), "electrics_ok(supply, stop.load)")
    assert status == PASS and "of its 3A" in message, message
    with pytest.raises(PowerError, match="passes="):
        Power.out(230 * V, 3 * A, ac=True, ratings=((3 * A, 240 * V),))
