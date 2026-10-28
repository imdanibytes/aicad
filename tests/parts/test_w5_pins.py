"""W5 Task 1 (spec §1, Principles): `Pin` valid at construction, every refusal `bad-pin` naming its field; a port's
`pins=` and `isolated=`, forwarded like `power=` and refused on an export; the agreement rules against the port's
Power and its socket's poles; pins derived from a Power, labelled assumed; a part's internal commons."""
import pytest

import aicad
from aicad import A, Assembly, Box, Part, Pin, Power, V, mm
from aicad.core.graph import ModelError
from aicad.core.pins import COIL_NETS, DERIVED, ROLES, commons, derived_pins, pins_of
from aicad.parts.elec_data import Socket

DC = (Pin("+V", "+"), Pin("GND", "-"))
OPTO = (Pin("PUL+", "in+", net="step", level=(5 * V, (0.007 * A, 0.016 * A))), Pin("PUL-", "in-", net="step"),
        Pin("DIR+", "in+", net="dir"), Pin("DIR-", "in-", net="dir"), Pin("ENA+", "in+", net="enable"),
        Pin("ENA-", "in-", net="enable"))


def test_pin_is_exported_and_carries_its_fields():
    assert aicad.Pin is Pin and "Pin" in aicad.__all__
    p = Pin("S", "out", net="step", level=5 * V, firmware="i2so.2", source="the DLC32 schematic")
    assert (p.name, p.role, p.net, p.level, p.firmware, p.source, p.derived) == \
        ("S", "out", "step", 5 * V, "i2so.2", "the DLC32 schematic", False)
    assert Pin("IO", "in", net="limit", level=[2 * V, 3.3 * V]).level == (2 * V, 3.3 * V)  # a list kept as a tuple
    assert Pin("PUL+", "in+", net="step", level=(5 * V, [0.007 * A, 0.016 * A])).level == \
        (5 * V, (0.007 * A, 0.016 * A))
    assert Pin("A+", "coil", net="A+") == Pin("A+", "coil", net="A+")  # a value: equal and hashable
    assert len({Pin("A+", "coil", net="A+"), Pin("A+", "coil", net="A+")}) == 1
    assert {Pin("x", r, net="A+" if r == "coil" else ("s" if r in ("out", "in", "in+", "in-") else None)).role
            for r in ROLES} == set(ROLES)


@pytest.mark.parametrize("make, field, example", [
    (lambda: Pin("", "+"), "name", 'Pin("PUL+", "in+"'),
    (lambda: Pin(13, "com"), "name", 'Pin("13", "com")'),
    (lambda: Pin("V+", "plus"), "role", 'Pin("+V", "+")'),
    (lambda: Pin("A+", "coil"), "net", 'net="A+"'),
    (lambda: Pin("A+", "coil", net="C+"), "net", "'A+', 'A-', 'B+', 'B-'"),
    (lambda: Pin("S", "out"), "net", 'net="step"'),
    (lambda: Pin("PUL+", "in+", net=""), "net", 'net="step"'),
    (lambda: Pin("+V", "+", net="rail"), "net", "leave net out"),
    (lambda: Pin("C", "com", net=""), "net", 'net="limit"'),
    (lambda: Pin("S", "out", net="step", level=5), "level", "level=5*V"),
    (lambda: Pin("S", "out", net="step", level=-1 * V), "level", "level=5*V"),
    (lambda: Pin("IO", "in", net="limit", level=3.3 * V), "level", "level=(2.4*V, 5.5*V)"),
    (lambda: Pin("IO", "in", net="limit", level=(3.3 * V, 1 * V)), "level", "the low end is over the high"),
    (lambda: Pin("PUL+", "in+", net="step", level=5 * V), "level", "level=(5*V, (0.007*A, 0.016*A))"),
    (lambda: Pin("PUL+", "in+", net="step", level=(5 * V, (16 * V, 7 * V))), "level", "each current over 0"),
    (lambda: Pin("PUL+", "in+", net="step", level=(5 * V, (0.016 * A, 0.007 * A))), "level", "i_min is over i_max"),
    (lambda: Pin("+V", "+", level=24 * V), "level", "leave level out"),
    (lambda: Pin("S", "out", net="step", firmware=""), "firmware", 'firmware="gpio.32"'),
    (lambda: Pin("S", "out", net="step", source=3), "source", "source="),
    (lambda: Pin("+", "+", derived="yes"), "derived", "leave it out"),
])
def test_each_pin_refusal_names_its_field_and_an_example(make, field, example):
    with pytest.raises(ModelError) as err:
        make()
    assert err.value.code == "bad-pin"
    assert field in str(err.value) and example in str(err.value), str(err.value)
    assert err.value.source is not None and err.value.source.startswith(__file__), err.value.source  # the user's line


def _part(power=None, pins=None, hardware=None, isolated=None, extra=()):
    """A one-port part (`p`, the port), `extra` more `(name, power, pins, isolated)` ports."""
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.port("p", self.body.top, power=power, pins=pins, hardware=hardware, isolated=isolated)
        for name, pw, pn, iso in extra:
            self.port(name, self.body.bottom, power=pw, pins=pn, isolated=iso)
    part = type("Brick", (Part,), {"build": build})()
    part.record()
    return part


def test_a_port_stores_its_pins_and_isolation():
    part = _part(Power.out(24 * V, 2 * A), [*DC], isolated=True)
    port = part.ports["p"]
    assert port.pins == DC and port.isolated is True and pins_of(port) == DC
    plain = _part(Power.out(24 * V, 2 * A)).ports["p"]
    assert plain.pins == () and plain.isolated is False
    bare = _part().ports["p"]
    assert bare.pins == () and pins_of(bare) == ()  # no Power, no pins: nothing derived


def test_pins_on_a_port_with_no_power_are_taken_as_given():
    """A W1 run can be wired with no Power: any roles, still unique names."""
    pins = (Pin("1", "com"), Pin("2", "+"), Pin("3", "unused"))
    assert pins_of(_part(pins=pins).ports["p"]) == pins


class Brick(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.port("dc_out", self.body.top, power=Power.out(24 * V, 2 * A), pins=DC, isolated=True)


class Holder(Assembly):
    def build(self):
        self.brick = Brick()
        self.port("rail", self.brick.dc_out)


def test_a_forwarded_port_keeps_its_childs_pins_and_isolation_two_levels_up():
    class Outer(Assembly):
        def build(self):
            self.holder = Holder()
            self.port("rail", self.holder.rail)

    o = Outer()
    o.record()
    assert o.ports["rail"].pins == DC and o.ports["rail"].isolated is True
    assert pins_of(o.ports["rail"]) == DC


def test_a_forwarding_port_may_give_its_own_pins_and_they_are_checked():
    named = (Pin("V+", "+"), Pin("V-", "-"))

    class Over(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, pins=named, isolated=False)

    o = Over()
    o.record()
    assert o.ports["rail"].pins == named and o.ports["rail"].isolated is False

    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, pins=(Pin("V+", "+"),))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-pin" and "a - pin" in str(err.value)


def test_a_forwarding_port_with_a_new_power_holds_its_childs_pins_against_it():
    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, power=Power.signal("in"))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-pin" and "a signal input" in str(err.value)


@pytest.mark.parametrize("given", [{"pins": DC}, {"isolated": True}])
def test_an_export_refuses_pins_and_isolated(given):
    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("whole", self.brick, **given)

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-port" and "on the child's own port" in str(err.value)


@pytest.mark.parametrize("kw, words", [
    ({"pins": "+V GND"}, "a tuple of aicad Pins"),
    ({"pins": Pin("+V", "+")}, "a tuple of aicad Pins"),
    ({"pins": ("+V", "GND")}, 'Pin("+V", "+")'),
    ({"pins": ()}, "at least one Pin"),
    ({"pins": (Pin("V+", "+"), Pin("V+", "-"))}, "twice"),
    ({"pins": (Pin("A+", "coil", net="A+"), Pin("A1", "coil", net="A+"))}, "two coil pins on net 'A+'"),
    ({"isolated": "yes"}, "isolated="),
])
def test_bad_pins_and_isolated_are_refused_at_the_port(kw, words):
    with pytest.raises(ModelError) as err:
        _part(**kw)
    assert err.value.code == "bad-pin" and words in str(err.value), str(err.value)
    assert err.value.path.endswith(".p") or "isolated" in kw


MOTOR = tuple(Pin(n, "coil", net=n) for n in COIL_NETS)


@pytest.mark.parametrize("power, pins", [
    (Power.out(48 * V, 7.3 * A), DC),
    (Power.into((20 * V, 45 * V), feeds=("motor",), share=0.67), (Pin("+V", "+"), Pin("GND", "-"), Pin("x", "unused"))),
    (Power.out(None, 5.6 * A, set_by="motor"), MOTOR),
    (Power.into(None, amps=2.8 * A), MOTOR),  # a motor's lead
    (Power.into(None, amps=0.5 * A), DC),  # a lead may be a DC pair (a DC motor)
    (Power.signal("in", form="logic"), OPTO),
    (Power.signal("in", volts=3.3 * V, supply=5 * V, form="logic"),
     (Pin("5V", "+"), Pin("GND", "-"), Pin("IO", "in", net="limit"))),
    (Power.signal("out", form="contact"), (Pin("C", "com"), Pin("NO", "no"), Pin("NC", "nc"))),
    (Power.signal("out", form="two_wire"), (Pin("BN", "com"), Pin("BU", "no"))),
    (Power.signal("out", form="logic", volts=5 * V),
     (Pin("E", "out", net="enable"), Pin("S", "out", net="step", level=5 * V), Pin("D", "out", net="dir"),
      Pin("G", "-"))),
    (Power.into((90 * V, 264 * V), ac=True), (Pin("L", "L"), Pin("N", "N"), Pin("FG", "PE"))),
    (Power.out(None, 10 * A, ac=True, passes="line"), (Pin("2", "L"),)),
    (Power.earth(), (Pin("FG", "PE"),)),
])
def test_pins_that_agree_with_their_power_are_accepted(power, pins):
    assert _part(power, pins).ports["p"].pins == pins


@pytest.mark.parametrize("power, pins, words", [
    (Power.out(48 * V, 7.3 * A), (Pin("+V", "+"),), "needs a - pin"),
    (Power.into(24 * V, amps=1 * A), (Pin("GND", "-"),), "needs a + pin"),
    (Power.out(48 * V, 7.3 * A), (*DC, Pin("S", "out", net="step")), "'out' pin on a DC port"),
    (Power.out(None, 5.6 * A, set_by="motor"), DC, "'+' pin on a driver's motor output"),
    (Power.out(None, 5.6 * A, set_by="motor"), (Pin("x", "unused"),), "needs its coil pins"),
    (Power.into(None, amps=2.8 * A), (*MOTOR, Pin("+", "+")), "not both"),
    (Power.into(None, amps=2.8 * A), (Pin("+", "+"),), "coil pins (or a + and a - pin)"),
    (Power.signal("in", form="logic"), DC, "needs an in pin, or an in+/in- pair"),
    (Power.signal("in", form="logic"), OPTO[:3], "net 'dir' has one"),
    (Power.signal("in"), (Pin("IO", "out", net="limit"),), "'out' pin on a signal input"),
    (Power.signal("out", form="contact"), (Pin("NO", "no"), Pin("NC", "nc")), "needs a com pin"),
    (Power.signal("out", form="contact"), (Pin("C", "com"),), "needs a no or nc pin"),
    (Power.signal("out", form="logic"), (Pin("G", "-"),), "needs an out pin"),
    (Power.signal("out", form="pwm"), (Pin("IN", "in", net="pwm"),), "'in' pin on a signal output"),
    (Power.into((90 * V, 264 * V), ac=True), (Pin("L", "L"), Pin("PE", "PE")), "needs an N pin"),
    (Power.into((90 * V, 264 * V), ac=True), DC, "'+' pin on a mains port"),
    (Power.out(None, 10 * A, ac=True, passes="line"), (Pin("PE", "PE"),), "an L (or N) pin"),
    (Power.earth(), (Pin("L", "L"),), "'L' pin on a protective earth"),
    (Power.earth("source"), (Pin("x", "unused"),), "needs a PE pin"),
])
def test_pins_that_disagree_with_their_power_are_refused_naming_the_fix(power, pins, words):
    with pytest.raises(ModelError) as err:
        _part(power, pins)
    assert err.value.code == "bad-pin" and words in str(err.value) and "pins=(Pin(" in str(err.value), str(err.value)
    assert err.value.source.startswith(__file__)


def test_a_socket_has_at_least_as_many_poles_as_its_pins():
    two = Socket("TWO_POLE_TEST", poles=2)
    assert _part(Power.out(24 * V, 2 * A), DC, hardware=two).ports["p"].pins == DC
    with pytest.raises(ModelError) as err:
        _part(Power.out(24 * V, 2 * A), (*DC, Pin("FG", "PE")), hardware=two)
    assert err.value.code == "bad-pin" and "TWO_POLE_TEST has 2 poles" in str(err.value) and "3 or more" in str(err.value)
    anycount = Socket("ANY_TEST")  # poles None: any count
    assert len(_part(Power.out(24 * V, 2 * A), (*DC, Pin("FG", "PE")), hardware=anycount).ports["p"].pins) == 3


@pytest.mark.parametrize("power, roles", [
    (Power.out(48 * V, 7.3 * A), ("+", "-")),
    (Power.into((20 * V, 45 * V), feeds=("motor",), share=0.67), ("+", "-")),
    (Power.out(None, 5.6 * A, set_by="motor"), ("coil",) * 4),
    (Power.into(None, amps=2.8 * A), ("coil",) * 4),
    (Power.signal("in", form="logic"), ("in", "-")),
    (Power.signal("in", volts=3.3 * V, supply=5 * V, form="logic"), ("+", "in", "-")),
    (Power.signal("out", form="pwm", volts=5 * V), ("out", "-")),
    (Power.signal("out", form="npn", supply=(6 * V, 36 * V)), ("+", "out", "-")),
    (Power.signal("out", form="contact"), ("com", "no")),
    (Power.into((90 * V, 264 * V), ac=True), ("L", "N")),
    (Power.out(230 * V, 6.3 * A, ac=True), ("L", "N")),
    (Power.into(None, feeds=("load",), share=1.0, ac=True), ("L",)),
    (Power.earth("source"), ("PE",)),
])
def test_derived_pins_follow_the_power_and_are_labelled_assumed(power, roles):
    port = _part(power).ports["p"]
    got = pins_of(port)
    assert tuple(p.role for p in got) == roles
    assert all(p.derived and p.source.startswith(DERIVED) for p in got)
    assert all(p.name == (p.net if p.role == "coil" else p.role) for p in got)  # named by its role
    assert [p.net for p in got if p.role == "coil"] == ([*COIL_NETS] if "coil" in roles else [])
    # the derived pins agree with their Power, as declared ones must
    assert _part(power, got).ports["p"].pins == got


def test_a_contacts_derived_pins_follow_its_parts_wiring():
    from aicad.parts import LimitSwitch
    nc = LimitSwitch("D2HW_ROLLER")
    nc.record()
    assert [p.role for p in pins_of(nc.ports["contacts"])] == ["com", "nc"]
    assert "its wiring 'nc'" in pins_of(nc.ports["contacts"])[1].source
    assert [p.role for p in derived_pins(Power.signal("out", form="contact"), "no")] == ["com", "no"]
    assert "normally open assumed" in derived_pins(Power.signal("out", form="contact"))[0].source


def test_a_catalogue_part_with_no_pins_still_records_and_derives():
    """No behaviour change: every existing port keeps working with no pins given."""
    from aicad.parts import PowerSupply, StepperDriver
    psu, drv = PowerSupply("LRS-350-48"), StepperDriver("DM556T")
    psu.record()
    drv.record()
    assert all(p.pins == () and p.isolated is False for p in (*psu.ports.values(), *drv.ports.values()))
    assert [p.role for p in pins_of(drv.ports["motor"])] == ["coil"] * 4
    assert [p.role for p in pins_of(drv.ports["control"])] == ["in", "-"]
    assert [p.role for p in pins_of(psu.ports["fg"])] == ["PE"]


def _node(group):
    return {(port.name, pin.name) for port, pin in group}


def test_commons_join_minus_pins_and_earth_unless_isolated():
    part = _part(Power.out(24 * V, 2 * A), (Pin("V+1", "+"), Pin("V+2", "+"), Pin("V-1", "-"), Pin("V-2", "-")),
                 isolated=True, extra=(
                     ("dc_in", Power.into(24 * V, amps=1 * A), (Pin("+V", "+"), Pin("GND", "-"), Pin("FG", "PE")), None),
                     ("sig", Power.signal("in"), None, None),  # derived: in, -
                     ("fg", Power.earth(), None, None),  # derived: PE
                 ))
    groups = [_node(g) for g in commons(part)]
    assert {("dc_in", "GND"), ("sig", "-")} in groups  # the board's ground plane
    assert {("p", "V-1"), ("p", "V-2")} in groups  # the isolated output's own return
    assert {("p", "V+1"), ("p", "V+2")} in groups  # one port's rail pins
    assert {("dc_in", "FG"), ("fg", "PE")} in groups  # the chassis
    assert len(groups) == 4
    seen = [n for g in groups for n in g]
    assert len(seen) == len(set(seen))  # disjoint


def test_commons_skip_forwarded_ports_and_single_pins():
    h = Holder()
    h.record()
    assert commons(h) == ()  # the rail is the brick's: in the brick's commons
    assert commons(_part(Power.out(24 * V, 2 * A))) == ()  # one + and one -: no node of two


def test_a_forwarding_port_with_new_hardware_holds_its_childs_pins_to_its_poles():
    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, hardware=Socket("ONE_POLE_TEST", poles=1))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "bad-pin" and "ONE_POLE_TEST has 1 pole:" in str(err.value)
