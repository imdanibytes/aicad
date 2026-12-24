"""W3 fix batch 16 (the final review's Importants and Minors): each fact one figure.

- I1: a motor on a driver that sets less than its winding is carried at the driver's top by the circuit walk, so the
  cables, the supply and `wired` read one figure (`driver-current` still warns, naming the winding it asks); a
  pass-through takes a share per feed (a chopper's 0.67, a linear regulator's 1.0), and the EiBotBoard's row does.
- I2: `drives`' set current is the walk's, through a junction too.
- I3: a load's draw carries a basis, and `rated` lists each not read from its maker.
- I4: a servo's stall is its lead's `peak`, reported beside the supply verdict; the library `Servo`'s source is
  generic.
- I5: `electrics_ok` and `cables_ok` on one machine read one ambient, or `rated` fails naming both.
- M4, M5, M6: the margin and the ambient are numbers on the records; `share=` with `efficiency=` is refused."""
from types import SimpleNamespace

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, build, mm
from aicad.checks import PASS
from aicad.core.graph import ModelError
from aicad.kits.wiring.kernel.harness import electrics_records, power_table
from aicad.kits.wiring.kernel.electrics_measured import measure_rule
from aicad.kits.wiring.kernel.fab_electrics import machines
from aicad.kits.wiring.circuits import circuits_for
from aicad.kits.mech.balance import set_current
from aicad.kits.cnc import Board
from aicad.kits.wiring import Cable, cables_ok, electrics_ok
from aicad.kits.mech import Servo
from aicad.kits.wiring.circuits import circuits
from aicad.kits.cnc.board_data import EIBOTBOARD
from aicad.kits.mech.catalogue.drive_data import SG90
from tests.w3_fixtures import BLOCK, FIXTURE, Load, Src, motor_on


def _rule(a, label, **kw):
    decls = {d.label: d for d in electrics_ok(a, **kw)}
    assert label in decls, sorted(decls)
    status, message, code, inputs = measure_rule(SimpleNamespace(part=a), decls[label])
    return status, message, code, {i.name: i for i in inputs}


class LowPass(Part):
    """A chopper driver's stand-in whose motor output sets at most 1.25A (a board's own driver)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(118 * mm, 75 * mm, 34 * mm)
        self.dc_frame = Datum.frame(at=(20 * mm, -37.5 * mm, 17 * mm), normal="-y")
        self.motor_frame = Datum.frame(at=(40 * mm, -37.5 * mm, 17 * mm), normal="-y")
        self.port("dc_in", self.dc_frame, hardware=BLOCK,
                  power=Power.into((20 * V, 50 * V), feeds=("motor",), share=0.67, source=FIXTURE))
        self.port("motor", self.motor_frame, hardware=BLOCK,
                  power=Power.out(None, 1.25 * A, set_by="motor", source=FIXTURE, basis="maker"))


# --- I1 and I2: the set current, one figure -------------------------------------------------------------------------

def test_a_motor_over_its_drivers_top_is_carried_at_the_top_through_a_junction():
    """The 23HS22 (2.8A) through a junction to a driver that sets at most 1.25A: the lead, the chain cable and the
    feed (0.67 x 1.25A) all read 1.25A; `wired` still warns `driver-current`, naming the 2.8A the motor asks."""
    a = motor_on(driver_cls=LowPass)
    a.record()
    walk = circuits(a)
    for cable in (a.lead, a.motor_cable):
        assert walk.current(cable).amps.value == pytest.approx(1.25), walk.current(cable).rule
    (load,) = walk.of(a.lead).loads
    assert load.asked.value == pytest.approx(2.8) and "the most driver.motor sets" in load.rule, load
    assert walk.current(a.feed).amps.value == pytest.approx(0.67 * 1.25), walk.current(a.feed).rule
    status, message, code, inputs = _rule(a, "electrics_ok(wired, driver.motor)")
    assert status == PASS and code == "driver-current" and "asks 2.8A" in message, message
    assert inputs["motor"].value.value == pytest.approx(2.8), inputs


def test_drives_reads_the_set_current_through_a_junction():
    """The final review's I2: the router's wiring (a stock lead to a junction, a chain cable on to the driver)."""
    a = motor_on(driver_cls=LowPass)
    a.record()
    amps, words = set_current(a.motor)
    assert amps is not None and amps.value == pytest.approx(1.25), words
    assert "driver.motor sets at most 1.25A" in words and "the 2.8A winding" in words, words


def test_a_driver_whose_top_is_over_the_winding_sets_nothing():
    """The router's DM556T stand-in (5.6A over the 23HS22's 2.8A): the motor's own figure, no set current."""
    a = motor_on()
    a.record()
    assert set_current(a.motor) == (None, "")
    (load,) = circuits(a).of(a.lead).loads
    assert load.asked is None and load.amps.value == pytest.approx(2.8)


def test_a_share_per_feed():
    p = Power.into(24 * V, feeds=("motor", "servo"), share={"motor": 0.67, "servo": 1.0})
    assert p.share_for("motor") == 0.67 and p.share_for("servo") == 1.0 and p.share == (("motor", 0.67),
                                                                                        ("servo", 1.0))
    with pytest.raises(ModelError, match="names each of its feeds once"):
        Power.into(24 * V, feeds=("motor", "servo"), share={"motor": 0.67})
    with pytest.raises(ModelError, match="share of servo"):
        Power.into(24 * V, feeds=("motor", "servo"), share={"motor": 0.67, "servo": 1.5})


def test_share_with_efficiency_is_refused():
    """The final review's M6: one figure, never one silently over the other."""
    with pytest.raises(ModelError, match="share= .* or efficiency= .*not both"):
        Power.into(24 * V, feeds=("motor",), share=0.67, efficiency=0.9)


def test_the_eibotboards_servo_feed_counts_whole():
    """The EBB's V+ takes 0.67 of each motor output and the whole of its servo regulator's (an LM317M, linear), the
    share assumed and said so; its motor outputs set at most 1.25A, the maker's (the schematic's note)."""
    ports = {p.name: p.power for p in EIBOTBOARD.ports}
    dc = ports["dc_in"]
    assert [dc.share_for(f) for f in ("motor1", "motor2", "servo")] == [0.67, 0.67, 1.0]
    assert dc.basis == "assumed" and "linear regulator" in dc.source and "1.6 times" not in dc.source, dc.source
    assert ports["motor1"].amps.value == 1.25 and ports["motor1"].basis == "maker"


# --- I3: a draw's basis ---------------------------------------------------------------------------------------------

def test_a_draws_basis_labels_its_source_and_rated_lists_one_not_the_makers():
    class Two(Assembly):
        def build(self):
            self.src = Src()
            self.maker = Load(amps=1 * A, basis="maker").at(300 * mm, 0 * mm, 0 * mm)
            self.mine = Load(amps=1 * A).at(300 * mm, 60 * mm, 0 * mm)
            self.c0 = Cable("CF9_4X05", ends=(self.src.dc_out, self.maker.dc_in))
            self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.mine.dc_in))

    a = Two()
    a.record()
    loads = {ld.port.owner.name: ld for ld in circuits(a).of(a.c0).loads}
    assert (loads["maker"].basis, loads["maker"].source.kind) == ("maker", "maker")
    assert (loads["mine"].basis, loads["mine"].source.kind) == ("declared", "typical")
    status, message, _, inputs = _rule(a, "electrics_ok(rated, two)")
    assert status == PASS and "1 load's draw not its maker's" in message, message
    assert "mine.dc_in: 1A from its draw, declared" in message and "maker.dc_in: 1A" not in message, message
    assert [i.value.split(":")[0] for n, i in inputs.items() if n.startswith("draw ")] == ["mine.dc_in"], inputs
    with pytest.raises(ModelError, match="Power basis is where its figure comes from"):
        Power.into(24 * V, amps=1 * A, basis="recalled")


# --- I4: a servo's stall ---------------------------------------------------------------------------------------------

class Rail(Assembly):
    """An SG90 on a 5V, 0.5A rail of its own (a board's servo regulator)."""

    def build(self):
        self.src = Src(volts=5 * V, amps=0.5 * A)
        self.servo = Servo("SG90").at(300 * mm, 0 * mm, 0 * mm)
        self.c = Cable("CF9_3X014", ends=(self.src.dc_out, self.servo.lead))


def test_the_servos_stall_is_its_leads_peak_reported_beside_the_supply_verdict():
    a = Rail()
    a.record()
    pw = a.servo.lead.power
    assert pw.amps.value == SG90.run_amps and pw.peak.value == SG90.stall_amps and pw.basis == "typical"
    assert "pen" not in pw.source and "100 to 250mA" not in pw.source.split(":")[-1], pw.source  # generic
    status, message, _, inputs = _rule(a, "electrics_ok(supply, src.dc_out)")
    assert status == PASS and "0.25A of its 0.5A" in message, message  # the stall is not counted ...
    assert "peaks not counted" in message and "servo.lead 0.65A over its 0.25A, over the 0.5A available" in message
    assert "servo.lead 0.65A" in inputs["peaks"].value  # ... and it is said, on any model
    with pytest.raises(ModelError, match="peak is the short-term draw over amps"):
        Power.into(5 * V, amps=1 * A, peak=0.5 * A)


# --- I5: one ambient -------------------------------------------------------------------------------------------------

class TwoAirs(Assembly):
    """A source and a load, `cables_ok` at `cables` and `electrics_ok` at `electrics` °C."""

    cables, electrics = 40, 50

    def build(self):
        self.src = Src()
        self.load = Load(amps=1 * A, basis="maker").at(300 * mm, 0 * mm, 0 * mm)
        self.c = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    def checks(self):
        yield from cables_ok(self, ambient=self.cables)
        yield from electrics_ok(self, ambient=self.electrics)


def test_two_ambients_on_one_machine_fail_rated_naming_both():
    result = build(TwoAirs(), level="heavy")
    (rated,) = [c for c in result.checks if c.name.startswith("electrics_ok(rated")]
    assert rated.status == "fail" and "one bay, two ambients" in rated.message, rated.message
    assert "at 50°C" in rated.message and "40°C (cables_ok on self)" in rated.message, rated.message
    result = build(type("Same", (TwoAirs,), {"electrics": 40})(), level="heavy")
    (rated,) = [c for c in result.checks if c.name.startswith("electrics_ok(rated")]
    assert rated.status == "pass" and "two ambients" not in rated.message, rated.message


def test_the_check_cache_keys_rated_on_the_cables_ok_current_rules():
    """`rated` reads the sibling `cables_ok`'s ambient, so the cache keys it on those declarations."""
    a = TwoAirs()
    a.record()
    declared = list(a.checks())
    (rated,) = [d for d in declared if type(d).__name__ == "ElectricsRule" and d.rule == "rated"]
    sib = rated.depends_on(declared)
    assert sib and all(type(d).__name__ == "CableRule" and d.rule == "current" for d in sib), sib
    (supply,) = [d for d in declared if type(d).__name__ == "ElectricsRule" and d.rule == "supply"]
    assert supply.depends_on(declared) == []


# --- M4 and M5: numbers on the records -------------------------------------------------------------------------------

class Tight(Assembly):
    """A 10A source and an 8.7A load: 87%, inside a 12.5% margin (8.75A), over Mean Well's 70%, at 35°C."""

    def build(self):
        self.src = Src()
        self.load = Load(amps=8.7 * A, basis="maker").at(300 * mm, 0 * mm, 0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    def checks(self):
        yield from cables_ok(self, ambient=35)
        yield from electrics_ok(self, margin=0.125, ambient=35)


def test_the_power_table_reads_the_margin_and_the_gaps_the_ambient_as_numbers():
    result = build(Tight(), level="heavy")
    (supply,) = [c for c in result.checks if c.name.startswith("electrics_ok(supply")]
    got = {i.name: i for i in supply.inputs}
    assert got["margin"].value == 0.125 and got["ambient"].value == 35.0, got
    assert supply.status == "pass", supply.message  # 8.7 of 10A, within 87.5%
    text = power_table("m", circuits_for(result.built.part), electrics_records(result))
    assert "87% (12.5% margin: passes; Mean Well's 70%: over)" in text, text
    (rated,) = [c for c in result.checks if c.name.startswith("electrics_ok(rated")]
    assert {i.name: i.value for i in rated.inputs}["ambient"] == 35.0
    assert [amb for _, amb in machines(result)] == [35.0]


def test_a_board_with_no_supply_record_reads_its_ambient_from_rated():
    """The final review's M5: a machine whose only source is a set_by="motor" port has no supply record; GAPS.md's
    ambient is the rated record's, never an assumed 40."""
    class OnlyDriver(Assembly):
        def build(self):
            self.board = Board(spec=EIBOTBOARD)

        def checks(self):
            yield from electrics_ok(self, ambient=55)

    result = build(OnlyDriver(), level="heavy")
    assert [amb for _, amb in machines(result)] == [55.0]
