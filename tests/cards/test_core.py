"""The card machinery (`aicad.cards._core`): sourced values, specs, rules, the registry, the comparisons."""
from dataclasses import dataclass
from typing import ClassVar

import pytest

from aicad.cards import (CARDS, Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, at_least,
                         at_most, card_index, equal, find_cards, get_card, register_card, rule, sourced, within)
from aicad.core.units import Quantity, UnitError, deg, mm
from aicad.errors import AicadError

S = Source("Toy standard", "table 1", "standard")


def test_a_sourced_value_is_its_plain_quantity():
    d = Sourced(100, "length", source=S)
    assert d == 100 * mm and 100 * mm == d
    assert hash(d) == hash(100 * mm)
    assert d.source is S and d.typical is False and d.tolerance is None
    total = d + 15 * mm
    assert total == 115 * mm and type(total) is Quantity
    assert type(d * 2) is Quantity and type(-d) is Quantity
    assert d < 115 * mm and d >= 100 * mm
    assert str(d) == "100mm"
    with pytest.raises(UnitError):
        d + 3 * deg


def test_sourced_keeps_tolerance_and_typical_and_the_convenience_constructor():
    tol = (-0.5 * mm, 0.5 * mm)
    d = sourced(75 * mm, S, tolerance=tol, typical=True)
    assert isinstance(d, Sourced) and d == 75 * mm
    assert d.tolerance == tol and d.typical is True and d.source is S


def test_a_value_sourced_to_common_practice_is_typical():
    # an author's own screw or contact rests on a `typical` source: `aicad card` must say so (M2e final review)
    own = Source("my drawer", "measured", "typical")
    assert sourced(4 * mm, own).typical is True
    assert sourced(4 * mm, S).typical is False


def test_a_sourced_value_must_have_a_source():
    with pytest.raises(CardError) as e:
        Sourced(1, "length")
    assert e.value.code == "bad-card" and isinstance(e.value, AicadError)


def test_a_source_given_as_text_names_the_working_form():
    """The orrery probe: `sourced(33*mm, "NSK")` said "bad-card: 33mm has no Source", and the agent introspected
    Source and SOURCE_KINDS to learn the form. The message names it."""
    from aicad.cards import sourced

    with pytest.raises(CardError) as e:
        sourced(33 * mm, "NSK's 6806 page")
    message = e.value.message
    assert message.startswith("33mm has no Source: give one, sourced(33*mm, Source(\"NSK's 6806 page\", "), message
    assert "standard, maker, public or typical" in message, message


def test_source_kind_is_checked():
    with pytest.raises(CardError) as e:
        Source("Hearsay", "somewhere", "rumour")
    assert e.value.code == "bad-card"
    assert "rumour" in str(e.value)
    for kind in ("standard", "maker", "public", "typical"):
        Source("t", "w", kind)


def test_source_reads_title_then_where():
    assert str(S) == "Toy standard, table 1"
    assert Source("T", "w", "maker", url="https://x.test", note="n").url == "https://x.test"


def test_role_kinds_are_checked():
    assert Role("pad", "face", "the pad").optional is False
    with pytest.raises(CardError) as e:
        Role("pad", "wall", "the pad")
    assert e.value.code == "bad-card"


def test_a_role_may_take_several_kinds():
    # M2e Task 8: "face or part", each a known kind
    assert Role("seat", "face or part", "a seat").kinds == ("face", "part")
    assert Role("pad", "face", "the pad").kinds == ("face",)
    for kind in ("face or wall", "face or", "face, part"):
        with pytest.raises(CardError) as e:
            Role("seat", kind, "a seat")
        assert e.value.code == "bad-card", kind


PITCH = Sourced(100, "length", source=S)
LIMIT = Sourced(115, "length", source=S)


@rule("pad-size", "the pad is no larger than 115mm", source=S, needs=("pad",))
def _pad_size(m, spec):
    return at_most(m.extent("pad")[0], spec.limit)


@dataclass(frozen=True)
class ToySpec(Spec):
    card: ClassVar[str] = "toy"
    roles: ClassVar[tuple[Role, ...]] = (Role("pad", "face", "the pad"),)
    rules: ClassVar[tuple[Rule, ...]] = (_pad_size,)
    conventions: ClassVar[tuple[Convention, ...]] = (Convention("c1", "label it", S),)

    pitch: Sourced = PITCH
    limit: Sourced = LIMIT
    count: int = 4
    name: str = "n"


def test_rule_decorator_builds_a_rule():
    assert isinstance(_pad_size, Rule)
    assert (_pad_size.id, _pad_size.needs, _pad_size.source) == ("pad-size", ("pad",), S)
    assert _pad_size.text.startswith("the pad")

    class M:
        def extent(self, role):
            return (129 * mm, 90 * mm)

    assert _pad_size.fn(M(), ToySpec("T 1")) == Outcome(False, 129 * mm, "<= 115mm")


def test_spec_values_are_only_the_sourced_fields():
    spec = ToySpec("MIS-D 100")
    assert spec.values() == {"pitch": PITCH, "limit": LIMIT}
    assert all(isinstance(v, Sourced) for v in spec.values().values())
    assert str(spec) == "toy MIS-D 100"
    assert spec.label == "MIS-D 100"
    with pytest.raises(Exception):
        spec.label = "x"


def test_comparisons():
    assert at_most(129 * mm, 115 * mm) == Outcome(False, 129 * mm, "<= 115mm")
    assert at_most(115 * mm, 115 * mm).ok and at_most(100 * mm, 115 * mm).ok
    assert at_least(3 * mm, 4 * mm) == Outcome(False, 3 * mm, ">= 4mm")
    assert at_least(4 * mm, 4 * mm).ok
    lo, hi = 10 * mm, 20 * mm
    assert within(10 * mm, lo, hi).ok and within(20 * mm, lo, hi).ok
    assert not within(9.9 * mm, lo, hi).ok and not within(20.1 * mm, lo, hi).ok
    assert within(25 * mm, lo, hi).expected == "10mm to 20mm"
    assert equal(100.5 * mm, 100 * mm, 0.5 * mm).ok
    assert equal(99.5 * mm, 100 * mm, 0.5 * mm).ok
    assert not equal(100.6 * mm, 100 * mm, 0.5 * mm).ok
    out = equal(101 * mm, 100 * mm, 0.5 * mm)
    assert out.measured == 101 * mm and "100mm" in out.expected and "0.5mm" in out.expected


@pytest.fixture
def toy_card():
    card = Card("toycard", "A toy card", "for tests", ("vesa", "MIS-D"), ("ToySpec",), "tests.cards.test_core")
    register_card(card)
    yield card
    CARDS.pop("toycard", None)


def test_register_card_refuses_a_duplicate(toy_card):
    with pytest.raises(CardError) as e:
        register_card(toy_card)
    assert e.value.code == "bad-card" and "toycard" in str(e.value)
    assert CARDS["toycard"] is toy_card


def test_find_cards_by_name_title_or_keyword(toy_card):
    assert toy_card in find_cards("vesa")
    assert toy_card in find_cards("MIS-d")
    assert toy_card in find_cards("TOYCARD")
    assert toy_card in find_cards("a toy")
    assert toy_card not in find_cards("nothing-like-it")


def test_get_card_and_its_close_matches(toy_card):
    assert get_card("toycard") is toy_card
    with pytest.raises(CardError) as e:
        get_card("vsea")
    assert e.value.code == "unknown-card"
    assert "vesa" in str(e.value) and "toycard" in str(e.value)
    with pytest.raises(CardError) as e:
        get_card("zzzzzz")
    assert e.value.code == "unknown-card"


def test_card_index_is_sorted_by_name_and_tolerates_missing_modules(toy_card):
    names = [c.name for c in card_index()]
    assert names == sorted(names) and "toycard" in names


def test_cards_is_a_lazy_export_of_aicad_and_a_card_module_loads_by_attribute():
    import aicad
    import aicad.cards

    assert aicad.cards.CARD_MODULES[0] == "vesa" and "cards" in aicad.__all__
    with pytest.raises(AttributeError):
        aicad.cards.not_a_card


def test_comparisons_refuse_mismatched_dimensions():
    for call in (lambda: at_most(3 * deg, 115 * mm), lambda: at_least(3 * deg, 4 * mm),
                 lambda: within(3 * mm, 1 * deg, 5 * mm), lambda: equal(3 * mm, 3 * deg, 1 * mm),
                 lambda: equal(3 * mm, 3 * mm, 1 * deg)):
        with pytest.raises(UnitError):
            call()


def test_a_card_module_is_not_an_attribute_before_it_exists(monkeypatch):
    import aicad.cards

    monkeypatch.setattr(aicad.cards, "CARD_MODULES", (*aicad.cards.CARD_MODULES, "absent_card"))
    assert not hasattr(aicad.cards, "absent_card")  # listed but not written yet: AttributeError, not ImportError
    assert not hasattr(aicad.cards, "not_a_card")
