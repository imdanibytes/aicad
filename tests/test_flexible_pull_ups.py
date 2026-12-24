"""Open core O5 T3's review fixes (spec `2026-11-19-aicad-open-core-design.md` §4.7): a controller's pull-up never
read off another board (`aicad.kits.wiring.pull_ups.of`), a signal with no pull-up given carries no heat (the thermal
reader) and never derates its chain-mates (`cable_lengths._grouping`: over a signal's 5mA, as before), a `Flexible`
checked when declared, and the catalogue's kit modules read once per registry generation."""
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Datum, Part, Power, mm


class _Input(Part):
    """A part with one signal input that states no pull-up (a speed controller's control input, say)."""

    def build(self):
        self.end = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("x_limit", self.end, power=Power.signal("in"))


def _wired(board, also=None):
    """A limit switch wired to `board.x_limit`, with `also` (a grbl board, say) elsewhere in the model."""
    from aicad.kits.devices import LimitSwitch
    from aicad.kits.wiring import Cable

    class Wired(Assembly):
        def build(self):
            self.board = board
            if also is not None:
                self.other = also.at(300 * mm, 0 * mm, 0 * mm)
            self.s = LimitSwitch("D2HW_LONG_HINGE").at(0 * mm, 200 * mm, 0 * mm)
            self.w = Cable("CF9_3X014", ends=(self.s.contacts, self.board.x_limit))

    a = Wired()
    a.record()
    return a


def _current(a):
    from aicad.kits.wiring.kernel.cable_lengths import cable_current

    return cable_current(SimpleNamespace(part=a), a.w)


def test_an_undeclared_boards_input_never_reads_another_boards_pull_up():
    """An input on a controller board no kit declares a pull-up for has none, though a grbl board (the MKS DLC32,
    5mA) is elsewhere in the model; an input on a part that is no controller board (a speed controller's) reads the
    model's controller's, as the router's governor does."""
    import dataclasses

    from aicad.kits.cnc import MKS_DLC32, Board
    from aicad.kits.cnc.pull_up import SIGNAL_RULE

    mine = dataclasses.replace(MKS_DLC32, name="my_board")  # its ports, an undeclared board
    amps, rule = _current(_wired(Board(spec=mine), also=Board(spec=MKS_DLC32)))
    assert amps is None and "not given" in rule and "grbl" not in rule
    assert _current(_wired(_Input(), also=Board(spec=MKS_DLC32))) == (pytest.approx(0.005), SIGNAL_RULE)
    amps, rule = _current(_wired(_Input()))  # no controller anywhere: none
    assert amps is None and "not given" in rule


@pytest.mark.slow
@pytest.mark.parametrize("target, prefix", [("parts/router.py", ""), ("parts/enclosed.py", "router."),
                                            ("variants/remote_router.py", "")])
def test_the_routers_signals_read_grbls_pull_up(target, prefix):
    """Router, EnclosedRouter and RemoteRouter: all 8 signal loads read the cnc kit's 5mA, the governor's control and
    the converter's pwm (no board at the input or its source) the model's MKS DLC32's."""
    from pathlib import Path

    from aicad.kits.wiring.circuits import circuits_for
    from aicad.project import load_part_class

    root = Path(__file__).resolve().parents[1] / "examples" / "router"
    part = load_part_class(target, root=root)()
    part.record()
    loads = [ld for c in circuits_for(part)._circuits if c.kind == "signal" for ld in c.loads]
    assert len(loads) == 8
    assert all(ld.amps is not None and ld.amps.value == pytest.approx(0.005) and "grbl" in ld.rule for ld in loads)
    names = {ld.rule.split(":")[0] for ld in loads}
    assert {f"{prefix}governor.control", f"{prefix}converter.pwm"} <= names, names


def test_a_signal_with_no_pull_up_given_carries_no_heat():
    """The thermal reader: a signal cable whose input's pull-up is not given reads 0W (its 5mA read ~0W before), never
    a missing heat; a declared board's reads its pull-up."""
    from aicad.kits.cnc import MKS_DLC32, Board
    from aicad.kits.electrics_facets.kernel.heat_reader import currents

    for board, amps in ((_Input(), 0.0), (Board(spec=MKS_DLC32), 0.005)):
        a = _wired(board)
        values, _ = currents(SimpleNamespace(cables=[a.w], node=SimpleNamespace(part=a)))
        [(got, why)] = values.values()
        assert got == pytest.approx(amps), why


def _grouping(currents: dict, signals: set):
    """`_grouping` of a cable `me` in one chain with the others `currents` names (name -> amps or None), `signals` those
    on a signal circuit."""
    from aicad.kits.wiring.kernel import cable_lengths as cl

    me = SimpleNamespace(name="me", chains=("chain",))
    others = [SimpleNamespace(name=n) for n in currents]
    saved = cl.chain_cables, cl.cable_current, cl._signal, cl.rel
    cl.chain_cables = lambda chain: [me, *others]
    cl.cable_current = lambda node, c: (currents[c.name], "")
    cl._signal = lambda c: c.name in signals
    cl.rel = lambda node, c: c.name
    try:
        return cl._grouping(None, me)
    finally:
        cl.chain_cables, cl.cable_current, cl._signal, cl.rel = saved


def test_a_chain_mate_is_counted_over_a_signals_current():
    """W3 Decision 7, unchanged by O5 T3: a chain-mate over 5mA derates (0.8); one at 5mA or under (a small current
    stated, a pull-up's) never; a signal with no pull-up given is a signal's, never unknown; a power cable with no
    current known is unknown."""
    assert _grouping({"a": 0.004, "b": 0.005}, set()) == (1.0, 0, ())
    assert _grouping({"a": 0.004, "b": 2.0}, set()) == (0.8, 1, ())
    assert _grouping({"sig": None}, {"sig"}) == (1.0, 0, ())
    assert _grouping({"p": None}, set()) == (1.0, 0, ("p",))


@given(st.floats(0.0, 10.0, allow_nan=False))
def test_fuzz_a_chain_mate_derates_only_over_5mA(amps):
    grouped, riding, _ = _grouping({"a": amps}, set())
    assert (grouped, riding) == ((0.8, 1) if amps > 0.005 + 1e-12 else (1.0, 0))


def test_a_flexible_is_checked_when_declared():
    """A rolled or held body names its re-solver ("module:Class"); only one no sweep measures has none."""
    from aicad.errors import AicadError
    from aicad.flexible import Flexible

    for kw, words in ((dict(rolled=True), "rolled body needs its re-solver"), (dict(), "held"),
                      (dict(body="no_colon"), "is not \"module:Class\""),
                      (dict(body="m:C", rolled=True, swept=False), "a rolled body is swept")):
        with pytest.raises(AicadError, match=words):
            Flexible(**kw)
    assert Flexible(swept=False).body is None
    assert Flexible("m:C", rolled=True).rolled


def test_a_rows_kit_module_is_read_once_per_registry_generation():
    """`module_of`: a kit's row its kit's module, any other row aicad.parts'; the map is rebuilt only when the
    registry changes."""
    from aicad.library import catalogue_search as cs
    from aicad.kit import Kit, registered
    from aicad.kits.cnc import MKS_DLC32

    assert cs.module_of(MKS_DLC32) == "aicad.kits.cnc"
    built = cs._row_modules()
    assert cs.module_of(object()) == "aicad.parts" and cs._row_modules() is built
    with registered(Kit(name="kiln", module="tests.kiln")):
        assert cs._row_modules() is not built and cs.module_of(MKS_DLC32) == "aicad.kits.cnc"
