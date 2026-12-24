"""W3 fix batch 16 fuzz (the final review's I1): a driver that sets the current holds its motor there, and a
pass-through takes each feed at its own share.

- On a circuit from a `Power.out(..., set_by="motor")` port, a load draws the least of its own figure and the
  port's top, and keeps its own as `asked` exactly when the top is under it; the cable carries what the load draws.
- A pass-through with a share per feed draws the sum of each feed's draw times its share, and never less when a
  feed's share rises."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import Cable
from aicad.kits.wiring.circuits import circuits
from tests.w3_fixtures import BLOCK, FIXTURE, Src

amps_ = st.integers(5, 600).map(lambda c: c / 100)
shares = st.integers(1, 100).map(lambda k: k / 100)


class Twin(Part):
    """A pass-through of two set-current outputs `a` and `b` (tops `top_a`, `top_b`), `share` one per feed."""

    process = "none"
    material = "aluminium_6061"

    def __init__(self, top_a=1.0, top_b=1.0, share=None, **params):
        super().__init__(**params)
        self.top_a, self.top_b, self.share = top_a, top_b, share

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        for k, (name, y) in enumerate((("dc_in", -10), ("a", 0), ("b", 10))):
            setattr(self, f"f{k}", Datum.frame(at=(30 * mm, y * mm, 10 * mm), normal="+x"))
        self.port("dc_in", self.f0, hardware=BLOCK,
                  power=Power.into(24 * V, feeds=("a", "b"), share=self.share, source=FIXTURE))
        self.port("a", self.f1, hardware=BLOCK, power=Power.out(None, self.top_a * A, set_by="motor", source=FIXTURE))
        self.port("b", self.f2, hardware=BLOCK, power=Power.out(None, self.top_b * A, set_by="motor", source=FIXTURE))


class Coil(Part):
    process = "none"
    material = "aluminium_6061"

    def __init__(self, amps=1.0, **params):
        super().__init__(**params)
        self.amps = amps

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.f = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("lead", self.f, hardware=BLOCK, power=Power.into(None, amps=self.amps * A, source=FIXTURE))


def _rig(top_a, top_b, own_a, own_b, share):
    class Rig(Assembly):
        def build(self):
            self.src = Src()
            self.drv = Twin(top_a, top_b, share).at(200 * mm, 0 * mm, 0 * mm)
            self.ma = Coil(own_a).at(400 * mm, 0 * mm, 0 * mm)
            self.mb = Coil(own_b).at(400 * mm, 100 * mm, 0 * mm)
            self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.drv.dc_in))
            self.ca = Cable("CF9_4X05", ends=(self.drv.a, self.ma.lead))
            self.cb = Cable("CF9_4X05", ends=(self.drv.b, self.mb.lead))

    rig = Rig()
    rig.record()
    return rig, circuits(rig)


@given(amps_, amps_, amps_, amps_)
def test_a_set_current_holds_its_load_at_the_least_of_the_two(top_a, top_b, own_a, own_b):
    rig, walk = _rig(top_a, top_b, own_a, own_b, 0.67)
    assert not walk.refusals, walk.refusals
    for cable, top, own in ((rig.ca, top_a, own_a), (rig.cb, top_b, own_b)):
        (load,) = walk.of(cable).loads
        assert load.amps.value == pytest.approx(min(top, own), abs=1e-9)
        assert (load.asked is not None) == (own > top + 1e-9)
        assert load.asked is None or load.asked.value == pytest.approx(own)
        assert walk.current(cable).amps.value == pytest.approx(min(top, own), abs=1e-9)


@given(amps_, amps_, shares, shares, shares)
def test_a_share_per_feed_sums_each_feed_at_its_share_and_rises_with_it(own_a, own_b, sa, sb, more):
    rig, walk = _rig(10.0, 10.0, own_a, own_b, {"a": sa, "b": sb})
    got = walk.current(rig.feed).amps.value
    assert got == pytest.approx(sa * own_a + sb * own_b, abs=1e-9)
    _, walk2 = _rig(10.0, 10.0, own_a, own_b, {"a": min(1.0, sa + more), "b": sb})
    assert walk2.draw(walk2.root.src.ports["dc_out"]).amps.value >= got - 1e-9
