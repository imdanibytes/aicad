"""P2's kernel reader (`aicad.kits.electrics_facets.kernel.heat_reader`) on built circuits: a pass-through's loss is (1 − η)/η × its
output, its output every load's draw; a load on that output with no figure makes the loss unknown (`missing-input` naming the
load), never a loss of the loads that have one alone. And `thermal.source` is read from the whole model, so an
enclosing assembly states a sub-assembly's part's heat."""
import math

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, W, mm
from aicad.kits import thermal
from aicad.parts import Cable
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
        from tests.analysis.test_p3_thermal import Block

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
