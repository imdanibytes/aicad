"""Fab gaps 2026-11-07: the mains neutral modelled. A cord's `neutral=(a, b)` lands its blue core from a neutral
splice's N to the supply's N (matched, never "unmodelled"); a `returns=True` wire (the inlet's N, a coil's A2) lands
on its ends' N pins and carries its circuit's current back without joining the circuit walk."""
import pytest

from aicad import A, Pin, Power, V, mm
from aicad.checks import PASS
from aicad.kits.wiring.cables import CableError
from aicad.kits.devices import Splice
from aicad.kits.wiring import Cable, wiring_ok
from aicad.kits.wiring.circuits import circuits
from aicad.kits.wiring.landing import NEUTRAL_DECLARED, Landings
from aicad.kits.wiring.nets import nets
from aicad.kits.wiring.wiring_checks import measure
from tests.parts.w5_bed import FIX, _machine, device


def _inlet(x=0):
    return device("Inlet", [("line", Power.out(230 * V, 10 * A, ac=True, source=FIX),
                             (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False)], x)


def _supply(x, amps=1, name="Supply"):
    return device(name, [("ac_in", Power.into(230 * V, amps=amps * A, ac=True, source=FIX),
                          (Pin("L", "L", source=FIX), Pin("N", "N", source=FIX)), False)], x)


def bed(*, neutral=True, splice="WAGO_221_415"):
    def build(self):
        self.inlet = _inlet(0)
        self.k = device("Contactor", [("l1", Power.into(None, feeds=("t1",), share=1.0, ac=True, source=FIX),
                                       (Pin("1/L1", "L", source=FIX),), False),
                                      ("t1", Power.out(None, 16 * A, ac=True, passes="l1", source=FIX),
                                       (Pin("2/T1", "L", source=FIX),), False)], 100)
        self.psu = _supply(200, 1)
        self.psu2 = _supply(300, 2, name="Supply2")
        self.nbar = Splice(splice).at(150 * mm, 50 * mm, 0 * mm)
        self.w_in = Cable("H07V_K_1", ends=(self.inlet.line, self.k.l1))
        self.w_n = Cable("H07V_K_1", ends=(self.inlet.line, self.nbar.n), returns=True)
        kw = (lambda s: {"neutral": (self.nbar.n, s.ac_in)}) if neutral else (lambda s: {})
        self.c1 = Cable("H05VV_F_3G1", ends=(self.k.t1, self.psu.ac_in), **kw(self.psu))
        self.c2 = Cable("H05VV_F_3G1", ends=(self.k.t1, self.psu2.ac_in), **kw(self.psu2))

    return _machine(build)


def _neutral_core(landing):
    return next(c for c in landing.cores if c.rule == NEUTRAL_DECLARED or c.how == "unmodelled")


def test_a_cords_neutral_lands_from_the_splice_to_its_supply():
    asm = bed()
    found = Landings(asm)
    used = set()
    for cable, supply in ((asm.c1, asm.psu), (asm.c2, asm.psu2)):
        core = _neutral_core(found.of(cable))
        assert core.how == "matched" and core.rule == NEUTRAL_DECLARED, core
        [a], [b] = core.a, core.b
        assert a.pin.role == "N" and b.pin.role == "N" and b.pin.name == "N", core
        used.add(a.pin.name)
    [n] = found.of(asm.w_n).cores
    assert n.how == "matched" and n.a[0].pin.name == "N" and n.b[0].pin.role == "N"
    used.add(n.b[0].pin.name)
    assert len(used) == 3, used  # each conductor its own opening
    found_nets = nets(asm)
    net = found_nets.of((asm.psu.ac_in, "N"))
    assert net is not None and net is found_nets.of((asm.inlet.line, "N")) is found_nets.of((asm.psu2.ac_in, "N"))
    assert net is not found_nets.of((asm.psu.ac_in, "L"))


def test_without_neutral_the_core_stays_unmodelled():
    asm = bed(neutral=False)
    core = _neutral_core(Landings(asm).of(asm.c1))
    assert core.how == "unmodelled"


def test_a_return_carries_its_circuits_current_back_and_is_off_the_walk():
    asm = bed()
    found = circuits(asm)
    assert asm.w_n not in found.cables and asm.w_n in found.returns
    assert found.of(asm.w_n) is found.of(asm.w_in)
    assert found.current(asm.w_n).amps.value == pytest.approx(3.0)  # both supplies' draw, back to the inlet
    assert not found.refusals, found.refusals


def test_wiring_passes_with_the_neutral_modelled():
    asm = bed()
    found = nets(asm)
    bad = {d.label: m for d in wiring_ok(asm) for s, m, *_ in [measure(d, found)] if s != PASS}
    assert bad == {}, bad


def test_neutral_and_returns_are_checked():
    with pytest.raises(CableError, match="neutral is"):
        bed_bad = None  # noqa: F841

        def build(self):
            self.a = _inlet(0)
            self.b = _supply(100)
            self.c = Cable("H05VV_F_3G1", ends=(self.a.line, self.b.ac_in), neutral=(self.a.line,))

        _machine(build)
    with pytest.raises(CableError, match="returns is True or False"):
        def build2(self):
            self.a = _inlet(0)
            self.b = _supply(100)
            self.c = Cable("H07V_K_1", ends=(self.a.line, self.b.ac_in), returns="yes")

        _machine(build2)
    with pytest.raises(CableError, match="neutral= is a cord's neutral core"):
        def build3(self):
            self.a = _inlet(0)
            self.b = _supply(100)
            self.c = Cable("H07V_K_1", ends=(self.a.line, self.b.ac_in), neutral=(self.a.line, self.b.ac_in))

        _machine(build3)


def test_a_splice_is_a_catalogue_socket_of_several_poles():
    s = Splice("WAGO_221_415")
    s.record()
    assert [p.name for p in s.ports["n"].pins] == ["N1", "N2", "N3", "N4", "N5"]
    assert s.model.rating_source.kind == "typical"


def test_a_splice_states_its_source_for_the_bom():
    assert Splice("WAGO_221_415").bought_source.title.startswith("WAGO 221-415")
