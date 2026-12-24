"""Fuzzing a cable and a terminal of your own (W1 spec §1, Decision 38; pure Python): whatever values a `CableSpec` or
a `Terminal` is given, it is either refused with a `PartError` naming the field at your line, or every value it holds
names its source (your own labelled given, its source your text) and its catalogue line (and a cable's bend radius)
read without an error; a terminal's allowance is never under 0 (never short). A drag chain of your own is refused,
or its inside is inside its outside: walls over 0, a finite density over 0.
"""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.actions import catalog_item
from aicad.cards import Source
from aicad.cards._core import Sourced
from aicad.core.units import Quantity
from aicad.parts import PartError
from aicad.kits.wiring import CableSpec, Terminal
from aicad.kits.cnc import chain_data
from aicad.profile import Profile

numbers = st.one_of(st.floats(allow_nan=True, allow_infinity=True), st.integers(-5, 2000))


def _value(dim: str):
    """None, a bare number, a Quantity of `dim` (any float, nan and inf too) or one of another dimension."""
    other = "area" if dim != "area" else "length"
    return st.one_of(st.none(), numbers, numbers.map(lambda v: Quantity(float(v), dim)),
                     numbers.map(lambda v: Quantity(float(v), other)))


@st.composite
def own_cables(draw):
    od = draw(st.one_of(st.floats(0.5, 30).map(lambda v: Quantity(v, "length")), _value("length")))
    return {"name": draw(st.sampled_from(["MY_CABLE", "", 5])), "od": od,
            "cores": draw(st.one_of(st.integers(-1, 12), st.just(True))),
            "k_moving": draw(st.one_of(st.none(), st.floats(0.5, 15))),
            "k_fixed": draw(st.one_of(st.none(), st.floats(0.5, 15))),
            "mm2": draw(_value("area")), "g_per_m": draw(_value("linear density")), "stock": draw(_value("length")),
            "tolerance": draw(_value("length")), "flex_rated": draw(st.booleans()),
            "life": draw(st.one_of(st.just(()), st.lists(st.tuples(numbers, numbers), max_size=3).map(tuple))),
            "life_source": draw(st.one_of(st.none(), st.just("igus"))),
            "colors": draw(st.one_of(st.just(()), st.just(("BK", "GN")), st.just("BK"))),
            "source": draw(st.one_of(st.just(""), st.just("its datasheet"), st.just(5)))}


@given(own_cables())
def test_a_cable_of_your_own_is_refused_or_says_where_every_value_is_from(args):
    try:
        spec = CableSpec(**args)
    except PartError as e:
        assert e.message.startswith(("CableSpec ", "a CableSpec's name")) and e.source is not None, e.message
        return
    title = args["source"] or "your own cable (no source given)"
    for what in ("od", "mm2", "g_per_m", "stock", "tolerance"):
        value = getattr(spec, what)
        if value is None:
            assert args[what] is None, what
            continue
        assert isinstance(value, Sourced) and isinstance(value.source, Source) and value.value == args[what].value
        assert math.isfinite(value.value) and value.value >= 0 and value.source.title == title and value.typical
    assert spec.od.value > 0 and (spec.stock is None or spec.stock.value > 0)
    assert spec.tolerance is None or spec.tolerance.value < spec.stock.value
    assert all(isinstance(f.source, Source) for f in (spec.k_moving, spec.k_fixed))
    assert not spec.life or isinstance(spec.life_source, Source)
    assert spec.radius(True) > 0 and spec.radius(False) > 0
    out = catalog_item(spec, Profile())
    assert out["name"] == spec.name and "k_moving" in out


@st.composite
def own_terminals(draw):
    return {"name": draw(st.sampled_from(["MY_PLUG", "", None])), "allowance": draw(_value("length")),
            "rating": draw(st.one_of(st.none(), numbers, st.just("4A"), st.just(True))),
            "rating_source": draw(st.one_of(st.none(), st.just(Source("its datasheet", "4A", "maker")),
                                            st.just("JST"))),
            "pins": draw(st.one_of(st.none(), st.integers(-1, 12), st.just(4.0))),
            "source": draw(st.one_of(st.just(""), st.just("its datasheet"), st.just(5)))}


@given(own_terminals())
def test_a_terminal_of_your_own_is_refused_or_says_where_every_value_is_from(args):
    """Never short: its allowance (added to every cut it ends) is 0mm or more; a rating it has names its source."""
    try:
        term = Terminal(**args)
    except PartError as e:
        assert e.message.startswith(("Terminal ", "a Terminal's name")) and e.source is not None, e.message
        return
    a = term.allowance
    assert isinstance(a, Sourced) and isinstance(a.source, Source) and a.value == args["allowance"].value
    assert math.isfinite(a.value) and a.value >= 0
    assert a.source.title == (args["source"] or "your own terminal (no source given)") and a.typical
    assert term.rating is None or (term.rating > 0 and isinstance(term.rating_source, Source))
    assert term.pins is None or (isinstance(term.pins, int) and term.pins > 0)
    out = catalog_item(term, Profile())
    assert out["name"] == term.name and "rating" in out


sizes = st.one_of(st.floats(-5, 60), st.sampled_from([0.0, 15.0, 19.3, 20.0, 28.2, math.nan, math.inf]))


@given(sizes, sizes, sizes, sizes, st.one_of(st.none(), st.floats(-2, 3)))
def test_a_chain_of_your_own_is_refused_or_has_walls(inner_h, inner_w, outer_h, outer_w, separator):
    """A `ChainSpec` of your own in a `DragChain`: refused with a `PartError` (never a ZeroDivisionError, never a
    negative density or a clockwise section later), or its walls are over 0 and its density finite and over 0."""
    from aicad import mm
    from aicad.kits.cnc import DragChain

    spec = chain_data.ChainSpec("MINE", inner_h * mm, inner_w * mm, outer_h * mm, outer_w * mm, 38 * mm, 95 * mm, 110 * mm,
                        pitch=20 * mm, separator=None if separator is None else separator * mm)
    try:
        chain = DragChain(spec=spec, stroke=300 * mm)
    except PartError as e:
        assert e.message.startswith('DragChain("MINE")') and e.source is not None, e.message
        return
    assert 0 < inner_h < outer_h and 0 < inner_w < outer_w and (separator is None or separator >= 0)
    assert all(w.value > 0 for w in chain._walls())
    density = chain.own_density(chain.material).value
    assert math.isfinite(density) and density > 0
