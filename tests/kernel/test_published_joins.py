"""The pairs a kit's calls join (`Kit.joins`), in a build order that knows no kit: what a made-up kit says of a pair is
the step's word, and a pair joined for good goes on as one."""
from aicad import Assembly, Box, Part, build, build_order, kits, mm
from aicad.kernel import build_order as order
from aicad.kernel.build_order import orders_of


class Slab(Part):
    process = "cnc"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)


class Stack(Assembly):
    def build(self):
        self.low = Slab()
        self.mid = Slab().at(0 * mm, 0 * mm, 5 * mm)
        self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield build_order(self)


def _joining(monkeypatch, **join) -> None:
    made = (lambda a: [kits.Join(a.high, a.mid, **join)] if isinstance(a, Stack) else [],)
    monkeypatch.setattr(kits, "finders", lambda field: made)


def _hows() -> dict:
    [plan] = orders_of(build(Stack(), level="heavy"))
    return {st.part: st.how for st in plan.steps}


def test_a_kits_word_is_the_steps(monkeypatch):
    assert "riveted" not in "".join(_hows().values())
    _joining(monkeypatch, verb="riveted")
    assert "riveted" in _hows()["high"]


def test_a_pair_joined_for_good_may_come_off_as_one_made_up_as_the_kit_says(monkeypatch):
    names = ["low", "mid", "high"]
    _joining(monkeypatch, verb="riveted", bench="riveted up in a jig")
    assert order.glue_ups(Stack(), names) == []  # not for good: each comes off alone or not at all
    _joining(monkeypatch, verb="riveted", for_good=True, bench="riveted up in a jig")
    assert order.glue_ups(Stack(), names) == [("mid", "high")]
    assert order._made_up(Stack(), ("mid", "high")) == "riveted up in a jig"


class Pair(Stack):
    def build(self):
        self.mid = Slab()
        self.high = Slab().at(0 * mm, 0 * mm, 5 * mm)


def test_parts_a_kit_fuses_are_one_weldment(monkeypatch):
    _joining(monkeypatch, for_good=True)
    assert not order.weldment(build(Pair()).built)
    _joining(monkeypatch, for_good=True, fused=True)
    assert order.weldment(build(Pair()).built)
