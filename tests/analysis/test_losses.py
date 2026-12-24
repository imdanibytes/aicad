"""P2's kernel reader (`aicad.kits.electrics_facets.kernel.heat_reader`) on built circuits: a pass-through's loss is (1 − η)/η × its
output, its output every load's draw; a load on that output with no figure makes the loss unknown (`missing-input` naming the
load), never a loss of the loads that have one alone. And `thermal.source` is read from the whole model, so an
enclosing assembly states a sub-assembly's part's heat."""
import math

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, W, mm
from aicad.kits import thermal
from aicad.kits.wiring import Cable
from tests.w3_fixtures import BLOCK, FIXTURE, Load, Src

ETA = 0.9


class Buck(Part):
    """A 24V to 12V converter at η 0.9: `dc_in` at -x, `dc_out` at +x."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.out_frame = Datum.frame(at=(20 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_in", self.in_frame, hardware=BLOCK,
                  power=Power.into(24 * V, efficiency=ETA, feeds=("dc_out",), source=FIXTURE))
        self.port("dc_out", self.out_frame, hardware=BLOCK,
                  power=Power.out(12 * V, 5 * A, source=FIXTURE))


def _rig(second_amps, *, extra=()):
    class Rig(Assembly):
        def build(self):
            self.src = Src()
            self.buck = Buck().at(200 * mm, 0 * mm, 0 * mm)
            self.a = Load(amps=2 * A, volts=12 * V, through=True).at(400 * mm, 0 * mm, 0 * mm)
            self.b = Load(amps=second_amps, volts=12 * V).at(400 * mm, -200 * mm, 0 * mm)
            self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.buck.dc_in))
            self.c2 = Cable("CF9_4X05", ends=(self.buck.dc_out, self.a.dc_in))
            self.c3 = Cable("CF9_4X05", ends=(self.a.dc_in, self.b.dc_in))

        def checks(self):
            yield from extra

    return Rig()


def _heat(part):
    from aicad import build
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.kits.electrics_facets.kernel.heat_reader import heat_of

    result = build(part, checks=False)
    assert result.built is not None, result.diagnostics
    with running(CheckRun(mass=MassReader(result.built, result.profile))):
        return heat_of(result.built, result.profile)["heat"]


def _key(heat, name):
    return next(k for k in (*heat.values, *heat.missing) if k.path.endswith("." + name))


def test_a_pass_throughs_loss_is_its_whole_outputs():
    heat = _heat(_rig(1 * A))
    buck = _key(heat, "buck")
    want = (1 - ETA) / ETA * (2 + 1) * 12  # both loads' 3A at 12V
    assert heat.values[buck] == pytest.approx(want, rel=1e-9), heat.origins[buck]


def test_a_load_with_no_figure_makes_the_loss_unknown_naming_it():
    heat = _heat(_rig(None))
    buck = _key(heat, "buck")
    assert buck not in heat.values
    why = heat.missing[buck]
    assert "b.dc_in on its dc_out draws no figure" in why and "thermal.source(self.buck, <W>)" in why, why


def test_a_stated_heat_stands_for_the_unknown_loss():
    rig = _rig(None)
    heat = _heat(type("Stated", (type(rig),), {"checks": lambda self: iter([thermal.source(self.buck, 3 * W),
                                                                              thermal.source(self.b, 1 * W)])})())
    assert heat.values[_key(heat, "buck")] == pytest.approx(3.0)
    assert math.isfinite(sum(heat.values.values()))


class Inner(Assembly):
    def build(self):
        from tests.analysis.test_thermal import Block

        self.bottom = Block()
        self.top = Block().at(0 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield thermal.network(ambient=20)
        yield thermal.temps_ok(self.top, below=30)


class Outer(Assembly):
    def build(self):
        self.bay = Inner()

    def checks(self):
        yield thermal.source(self.bay.top, 5 * W)


def test_an_enclosing_assemblys_statement_reaches_a_sub_assemblys_network():
    from aicad import build

    lines = {(c.path, c.name): c for c in build(Outer(), only=["thermal"]).checks}
    net = lines[("outer.bay", "thermal.network")]
    assert "5W in all" in net.message, net.message
    ok = lines[("outer.bay", "thermal.temps_ok(top)")]
    assert not ok.passed and ok.code == "too-hot", ok.message  # 36 to 87°C: all over 30


def test_a_supply_with_no_mains_cable_still_loses_its_share():
    """#221: a supply's mains lead is often left out of a model; its loss is by what is drawn from it all the same."""
    from aicad.kits.devices import PowerSupply

    class Rig(Assembly):
        def build(self):
            self.psu = PowerSupply("LRS-350-48")
            self.spare = PowerSupply("LRS-350-48").at(0 * mm, 400 * mm, 0 * mm)
            self.load = Load(amps=5 * A, volts=48 * V).at(400 * mm, 0 * mm, 0 * mm)
            self.w = Cable("CF9_4X05", ends=(self.psu.dc_out, self.load.dc_in))

    heat = _heat(Rig())
    eta = 0.89
    psu = _key(heat, "psu")
    assert heat.values[psu] == pytest.approx((1 - eta) / eta * 240), heat.origins[psu]
    assert heat.values[_key(heat, "spare")] == 0.0  # nothing drawn from it


def test_a_cables_heat_counts_the_cores_that_carry_its_current():
    """#239: a pair heats in 2 cores, a stepper's lead in 4 (both phases on), one pole's wire in 1, cores in parallel
    share; a switch's two are in series, and a return alone brings its signals' current back; a cable no pin of is
    known takes every core but its earth."""
    from types import SimpleNamespace as NS

    from aicad.analysis.entity_keys import CableKey
    from aicad.kits.electrics_facets.kernel.heat_reader import carriers
    from tests.parts import w5_bed as bed

    def of(asm, *cables):
        found, _ = carriers(NS(root_part=asm, cables=cables))
        return [found[CableKey(c.path)] for c in cables]

    drive = bed.drive()
    (pair, _), (stepper, which) = of(drive, drive.feed, drive.motor_cable)
    assert (pair, stepper) == (2, 4) and "A+, A-, B+, B-" in which
    mains = bed.mains()
    assert [n for n, _ in of(mains, mains.w_in, mains.w_out)] == [1, 1]
    doubled = bed._machine(lambda self: (
        setattr(self, "psu", bed.supply()), setattr(self, "drv", bed.driver()),
        setattr(self, "w", Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in), wiring={
            1: ("+V", "+V"), 2: ("+V", "+V"), 3: ("GND", "GND"), 4: ("GND", "GND")}))))
    (n, which), = of(doubled, doubled.w)
    assert n == 1 and "parallel" in which
    from aicad import Pin, Power

    switched = bed._machine(lambda self: (
        setattr(self, "board", bed.board()),
        setattr(self, "sw", bed.device("Switch", [("contacts", Power.signal("out", form="contact"), (
            Pin("C", "com", net="limit"), Pin("NC", "nc", net="limit")), False)], 300, wiring="nc")),
        setattr(self, "w", Cable("CF9_3X014", ends=(self.sw.contacts, self.board.limit)))))
    (n, which), = of(switched, switched.w)
    assert n == 2 and "parallel" not in which
    stepped = bed.step()
    (n, which), = of(stepped, stepped.x_step)
    assert n == 1.5 and "its signals" in which  # step and direction out, one return
    bare = bed._machine(lambda self: (
        setattr(self, "a", bed.device("Vfd", [("out", None, None, False)])),
        setattr(self, "b", bed.device("Spindle", [("lead", None, None, False)], 100)),
        setattr(self, "w", Cable("CF5_4G075", ends=(self.a.out, self.b.lead)))))
    (n, which), = of(bare, bare.w)
    assert n == 3 and "assumed" in which


def test_a_cables_heat_is_its_cores_squared_current():
    rig = _rig(1 * A)
    heat = _heat(rig)
    c1 = _key(heat, "c1")
    assert " a core x 2 cores carrying it, on +, -" in heat.origins[c1], heat.origins[c1]
