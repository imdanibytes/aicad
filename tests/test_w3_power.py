"""W3 Task 1 (spec §1 units, §2; Decisions 1-5): volts as a unit, Power's three forms and their refusals, a port's
power=, forwarded like hardware and refused on an export."""
import pytest

from aicad import A, Assembly, Box, Part, Power, V, W, mm
from aicad.core.graph import ModelError


def test_volts_times_amps_is_watts_and_back():
    p = 48 * V * (7.3 * A)
    assert p.dim == "power" and p.to(W) == pytest.approx(350.4)
    assert (350 * W / (48 * V)).dim == "current"
    assert str(24 * V) == "24V"


def test_the_three_forms_carry_their_fields():
    out = Power.out(48 * V, 7.3 * A)
    assert out.role == "out" and out.volts == 48 * V and out.amps == 7.3 * A
    into = Power.into((20 * V, 45 * V), feeds=["motor"], share=0.67)
    assert into.role == "into" and into.window == (20 * V, 45 * V) and into.share == 0.67
    one = Power.into(24 * V, amps=0.5 * A)
    assert one.window == (24 * V, 24 * V)
    sig = Power.signal("in", volts=3.3 * V, supply=5 * V, form="logic")
    assert sig.role == "signal_in" and sig.supply == 5 * V


@pytest.mark.parametrize("make, field, example", [
    (lambda: Power.out(48, 7.3 * A), "volts", "Power.out(48*V, 7.3*A)"),
    (lambda: Power.out(48 * V, -1 * A), "amps", "7.3*A"),
    (lambda: Power.into((45 * V, 20 * V)), "volts", "(20*V, 45*V)"),
    (lambda: Power.into(24 * V, amps=1 * A, watts=24 * W), "amps", "amps= or watts="),
    (lambda: Power.into(24 * V, share=1.5), "share", "share=0.67"),
    (lambda: Power.into(24 * V, efficiency=0), "efficiency", "efficiency=0.89"),
    (lambda: Power.signal("sideways"), "direction", '"in" or "out"'),
    (lambda: Power.signal("out", form="relay"), "form", '"contact"'),
    (lambda: Power.signal("out", rating=5 * A), "rating", "rating=(5*A, 30*V)"),
    (lambda: Power.signal("out", rating=(30 * V, 5 * A)), "rating", "(current, voltage) in that order"),
    (lambda: Power.out(48 * V, 2 * A, peak=1 * A), "peak", "peak=11*A"),
    (lambda: Power.out(48 * V, 2 * A, set_by="driver"), "set_by", '"motor"'),
    (lambda: Power.into(24 * V, feeds="motor"), "feeds", 'feeds=("motor",)'),
    (lambda: Power.into(24 * V, ac="yes"), "ac", "ac=True"),
    (lambda: Power.signal("in", shared="yes"), "shared", "two signals"),
    (lambda: Power.into(24 * V, source=5), "source", "source="),
    (lambda: Power.out(48 * V, 2 * A, source=""), "source", "source="),
    (lambda: Power.signal("in", source=b"x"), "source", "source="),
    (lambda: Power("weird", 48), "role", "Power.out(48*V, 7.3*A)"),
    (lambda: Power("out", 48), "volts", "Power.out(48*V, 7.3*A)"),
])
def test_each_refusal_names_its_field_and_an_example(make, field, example):
    with pytest.raises(ModelError) as err:
        make()
    assert err.value.code == "bad-power"
    assert field in str(err.value) and example in str(err.value), str(err.value)


class Brick(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.port("dc_out", self.body.top, power=Power.out(24 * V, 2 * A))


class Holder(Assembly):
    def build(self):
        self.brick = Brick()
        self.port("rail", self.brick.dc_out)  # forwarded: keeps the brick's power


def test_a_forwarded_port_keeps_its_childs_power():
    h = Holder()
    h.record()
    assert h.ports["rail"].power == Power.out(24 * V, 2 * A)


def test_an_export_refuses_power():
    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("whole", self.brick, power=Power.out(24 * V, 2 * A))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert "power=" in str(err.value) and "on the child's own port" in str(err.value)
    assert err.value.code == "bad-port"


def test_drives_takes_volts():
    from aicad.kits.mech.sizing import _supply_volts
    assert _supply_volts(48 * V) == _supply_volts(48) == 48.0 and _supply_volts(None) is None
    with pytest.raises(ModelError) as err:
        _supply_volts(48 * mm)
    assert "48*V" in str(err.value)


def test_unusual_but_valid_forms_are_accepted():
    assert Power.out(None, 5.6 * A, set_by="motor").volts is None
    assert Power.into(None, feeds=("motor",)).window is None
    assert Power.out(48 * V, 7.3 * A, peak=11 * A).peak == 11 * A
    assert Power.signal("in", supply=(6 * V, 36 * V)).supply == (6 * V, 36 * V)
    assert Power.into(24 * V, ac=True, source="its label").source == "its label"


def test_a_signal_supply_window_the_wrong_way_round_is_refused():
    with pytest.raises(ModelError) as err:
        Power.signal("in", supply=(36 * V, 6 * V))
    assert err.value.code == "bad-power" and "(6*V, 36*V)" in str(err.value)


def test_port_power_that_is_not_a_power_is_refused_as_bad_power():
    class Bad(Part):
        def build(self):
            self.body = Box(20 * mm, 10 * mm, 5 * mm)
            self.port("dc", self.body.top, power="24V")

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-power" and "Power.out(48*V, 7.3*A)" in str(err.value)


def test_a_forwarding_port_may_give_its_own_power_and_it_wins():
    class Over(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, power=Power.out(12 * V, 1 * A))

    o = Over()
    o.record()
    assert o.ports["rail"].power == Power.out(12 * V, 1 * A)


def test_forwarding_two_levels_up_keeps_the_power():
    class Outer(Assembly):
        def build(self):
            self.holder = Holder()
            self.port("rail", self.holder.rail)

    o = Outer()
    o.record()
    assert o.ports["rail"].power == Power.out(24 * V, 2 * A)


def test_re_exporting_a_part_port_with_power_is_bad_port():
    class Inner(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("whole", self.brick)

    class Bad(Assembly):
        def build(self):
            self.inner = Inner()
            self.port("again", self.inner.whole, power=Power.out(24 * V, 2 * A))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-port"


@pytest.mark.parametrize("bad", [-48 * V, float("nan") * V, float("inf") * V, float("inf"), 0])
def test_drives_supply_refusal_echoes_the_users_value_and_rejects_inf(bad):
    from aicad.kits.mech.sizing import _supply_volts
    with pytest.raises(ModelError) as err:
        _supply_volts(bad)
    assert "finite" in str(err.value)


def test_drives_supply_refusal_names_the_volts_the_user_gave():
    from aicad.kits.mech.sizing import _supply_volts
    with pytest.raises(ModelError) as err:
        _supply_volts(-48 * V)
    assert "-48V" in str(err.value)
