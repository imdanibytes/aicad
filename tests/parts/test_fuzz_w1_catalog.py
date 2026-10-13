"""Fuzzing a cable of your own (W1 spec §1, Decision 38; pure Python): whatever values a `CableSpec` is given, it is
either refused with a `PartError` naming the field at your line, or every value it holds names its source (your
own labelled given, its source your text) and its catalogue line and bend radius read without an error.
"""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.actions import catalog_item
from aicad.cards import Source
from aicad.cards._core import Sourced
from aicad.core.units import Quantity
from aicad.parts import CableSpec, PartError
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
