"""W5 Task 1 (spec §1, Principles): `Pin` valid at construction, every refusal `bad-pin` naming its field; a port's
`pins=` and `isolated=`, forwarded like `power=` and refused on an export; the agreement rules against the port's
Power and its socket's poles; pins derived from a Power, labelled assumed; a part's internal commons."""
import pytest

import aicad
from aicad import A, Assembly, Box, Part, Pin, Power, V, mm
from aicad.core.graph import ModelError
from aicad.core.pins import COIL_NETS, DERIVED, ROLES, commons, derived_pins, needed, pins_of, wired_pins
from aicad.kits.wiring.device_sockets import Socket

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
    (lambda: Pin("IO", "in"), "net", 'net="step"'),  # net None only on a derived pin
    (lambda: Pin("PUL+", "in+", net=""), "net", 'net="step"'),
    (lambda: Pin("+V", "+", net="rail"), "net", "leave net out"),
    (lambda: Pin("C", "com", net=""), "net", 'net="limit"'),
    (lambda: Pin("S", "out", net="step", level=5), "level", "level=5*V"),
    (lambda: Pin("S", "out", net="step", level=-1 * V), "level", "level=5*V"),
    (lambda: Pin("IO", "in", net="limit", level=3.3 * V), "level", "level=(2.4*V, 5.5*V)"),
    (lambda: Pin("IO", "in", net="limit", level=(3.3 * V, 1 * V)), "level", "the low end is over the high"),
    (lambda: Pin("IO", "in", net="limit", level=(-1 * V, 10 * V)), "level", "low a voltage 0 or over"),
    (lambda: Pin("IO", "in", net="limit", level=(0 * V, 0 * V)), "level", "high a voltage over 0"),
    (lambda: Pin("S", "out", net="step", level=0 * V), "level", "a voltage over 0"),
    (lambda: Pin("PUL+", "in+", net="step", level=(0 * V, (0.007 * A, 0.016 * A))), "level", "volts a voltage over 0"),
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


@pytest.mark.parametrize("given", [{"pins": (Pin("V+", "+"), Pin("V-", "-"))}, {"isolated": False}])
def test_a_forwarding_port_may_not_give_its_own_pins_or_isolation(given):
    """One physical terminal, one pin set: a forwarding port that renamed the pins would escape the child's commons."""
    class Over(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("rail", self.brick.dc_out, **given)

    with pytest.raises(ModelError) as err:
        Over().record()
    assert err.value.code == "bad-pin" and "declare them on the child's own port" in str(err.value), str(err.value)
    assert ".brick.dc_out" in str(err.value) and err.value.source.startswith(__file__)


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
    ({"pins": (Pin("+V", "+"), Pin("+V", "+"), Pin("+V", "+"), Pin("-V", "-"))}, '"+V(1)", "+V(2)", "+V(3)"'),
    ({"pins": (Pin("V+", "+"), Pin("V+", "-"))}, '"V+(1)", "V+(2)"'),
    ({"pins": (Pin("IO1", "in", net="limit"), Pin("IO2", "in", net="limit"))}, "two 'in' pins on net 'limit'"),
    ({"pins": (Pin("S", "out", net="step"), Pin("S2", "out", net="step"))}, "two 'out' pins on net 'step'"),
    ({"pins": (Pin("P1", "in+", net="step"), Pin("P2", "in+", net="step"))}, "two 'in+' pins on net 'step'"),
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
    (Power.out(None, 10 * A, passes="line"), (Pin("2", "+"),)),  # a DC switch's pole
    (Power.into(None, feeds=("load",), share=1.0), (Pin("1", "-"), Pin("FG", "PE"))),  # a DC fuse in the return
    (Power.into(None, feeds=("load",), share=1.0, ac=True), (Pin("1/L1", "L"),)),
    (Power.signal("in", form="analog"), (Pin("AI", "in", net="speed", level=(0 * V, 10 * V)), Pin("GND", "-"))),
    (Power.signal("in"), (Pin("P+", "in+", net="step"), Pin("P-", "in-", net="step"), Pin("D+", "in+", net="dir"),
                          Pin("D-", "in-", net="dir"))),  # in+ and in- share a net: only same-role pins may not
    (Power.earth(), (Pin("FG", "PE"),)),
])
def test_pins_that_agree_with_their_power_are_accepted(power, pins):
    assert _part(power, pins).ports["p"].pins == pins


@pytest.mark.parametrize("power, pins, words", [
    (Power.out(48 * V, 7.3 * A), (Pin("+V", "+"),), "needs a - pin"),
    (Power.into(24 * V, amps=1 * A), (Pin("GND", "-"),), "needs a + pin"),
    (Power.out(48 * V, 7.3 * A), (*DC, Pin("S", "in", net="step")), "'in' pin on a DC port"),  # an out may ride a DC header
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
    (Power.out(None, 10 * A, passes="line"), (Pin("1", "+"), Pin("2", "-")), "exactly one of a + or a - pin"),
    (Power.out(None, 10 * A, passes="line"), (Pin("PE", "PE"),), "a + (or -) pin"),
    (Power.out(None, 10 * A, passes="line"), (Pin("1", "L"),), "'L' pin on a DC switch's or fuse's pole"),
    (Power.out(None, 10 * A, passes="line", ac=True), (Pin("1", "+"),), "'+' pin on a mains switch's pole"),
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
    (Power.into(None, feeds=("load",), share=1.0), ("+",)),  # a DC pole: one conductor
    (Power.out(None, 10 * A, passes="line"), ("+",)),
    (Power.earth("source"), ("PE",)),
])
def test_derived_pins_follow_the_power_and_are_labelled_assumed(power, roles):
    port = _part(power).ports["p"]
    got = pins_of(port)
    assert tuple(p.role for p in got) == roles
    assert all(p.derived and p.source.startswith(DERIVED) for p in got)
    assert all(p.name == (p.net if p.role == "coil" else p.role) for p in got)  # named by its role
    assert all(p.net is None for p in got if p.role in ("out", "in"))  # the port's one signal, unnamed
    assert [p.net for p in got if p.role == "coil"] == ([*COIL_NETS] if "coil" in roles else [])
    # the derived pins agree with their Power, as declared ones must
    assert _part(power, got).ports["p"].pins == got


def test_a_contacts_derived_pins_follow_its_parts_wiring():
    """A switch of your own (W5 Task 4: the catalogue's rows declare their pins) derives its contacts."""
    import dataclasses

    from aicad.kits.devices import LimitSwitch
    from aicad.kits.devices.device_catalogue import switch
    nc = LimitSwitch(spec=dataclasses.replace(switch("D2HW_ROLLER"), name="MY_SWITCH"))
    nc.record()
    assert [p.role for p in pins_of(nc.ports["contacts"])] == ["com", "nc"]
    assert "its wiring 'nc'" in pins_of(nc.ports["contacts"])[1].source
    assert [p.role for p in derived_pins(Power.signal("out", form="contact"), "no")] == ["com", "no"]
    assert "normally open assumed" in derived_pins(Power.signal("out", form="contact"))[0].source


def test_a_catalogue_part_with_no_pins_still_records_and_derives():
    """No behaviour change: every port of a part of your own keeps working with no pins given (W5 Task 4: the
    catalogue's rows declare theirs, so these are rows of your own)."""
    import dataclasses

    from aicad.kits.devices import PowerSupply, StepperDriver
    from aicad.kits.devices.device_catalogue import driver, supply
    psu = PowerSupply(spec=dataclasses.replace(supply("LRS-350-48"), name="MY_PSU"))
    drv = StepperDriver(spec=dataclasses.replace(driver("DM556T"), name="MY_DRIVER"))
    psu.record()
    drv.record()
    assert all(p.pins == () for p in (*psu.ports.values(), *drv.ports.values()))
    assert [n for n, p in drv.ports.items() if p.isolated] == ["control"]  # its opto inputs
    assert [n for n, p in psu.ports.items() if p.isolated] == ["dc_out"]  # isolated from its AC side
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


def test_an_input_window_may_start_at_0v():
    assert Pin("AI", "in", net="speed", level=(0 * V, 10 * V)).level == (0 * V, 10 * V)  # a 0-10V analog input


def test_a_derived_signal_pin_carries_no_net_and_a_declared_one_must():
    got = derived_pins(Power.signal("in", form="logic"))
    assert [(p.role, p.net) for p in got] == [("in", None), ("-", None)]
    assert Pin("in", "in", derived=True).net is None
    with pytest.raises(ModelError) as err:
        Pin("in", "in")
    assert err.value.code == "bad-pin"


def _wired(power, pins=None):
    port = _part(power, pins).ports["p"]
    return [p.name for p in wired_pins(port)], [p.name for p in pins_of(port) if not needed(port, p)]


def test_needed_pins_leave_out_what_a_cable_need_not_land():
    # unused: never needed
    assert _wired(Power.out(24 * V, 2 * A), (*DC, Pin("NC1", "unused"))) == (["+V", "GND"], ["NC1"])
    # a header's 5V supply pin is optional, its signal and ground needed
    assert _wired(Power.signal("in", volts=3.3 * V, supply=5 * V, form="logic"),
                  (Pin("5V", "+"), Pin("GND", "-"), Pin("IO", "in", net="limit"))) == (["GND", "IO"], ["5V"])
    # a fed sensor's + is its own feed: needed (I2); a board's output header's rail (no supply) is one it offers
    assert _wired(Power.signal("out", form="npn", supply=(6 * V, 36 * V))) == (["+", "out", "-"], [])
    assert _wired(Power.signal("out", form="pwm", volts=5 * V),
                  (Pin("12/24V", "+"), Pin("GND", "-"), Pin("IO32", "out", net="pwm"))) == (["GND", "IO32"], ["12/24V"])
    # open_ok: the part works with the pin unconnected, as its source says (the DM556T's ENA)
    ena = "the DM556T manual, §3.1: 'By default it is left UNCONNECTED (ENABLED)'"
    opto = (*OPTO[:4], Pin("ENA+", "in+", net="enable", open_ok=True, source=ena),
            Pin("ENA-", "in-", net="enable", open_ok=True, source=ena))
    assert _wired(Power.signal("in", form="logic"), opto) == (["PUL+", "PUL-", "DIR+", "DIR-"], ["ENA+", "ENA-"])
    # without open_ok an enable input is needed like any other (no net is optional by its name)
    assert _wired(Power.signal("in", form="logic"), OPTO)[1] == []
    # an ac load's N and PE are optional: W4 holds its earth by `pe=` cores, its neutral a carry-over
    assert _wired(Power.into((90 * V, 264 * V), ac=True), (Pin("L", "L"), Pin("N", "N"), Pin("FG", "PE"))) == \
        (["L"], ["N", "FG"])
    # an ac source's are needed
    assert _wired(Power.out(230 * V, 6.3 * A, ac=True), (Pin("L", "L"), Pin("N", "N"))) == (["L", "N"], [])
    # a DC port and a pole: all needed
    assert _wired(Power.out(None, 10 * A, passes="line")) == (["+"], [])
    # no Power: every pin but an unused one
    assert _wired(None, (Pin("1", "com"), Pin("2", "+"), Pin("3", "unused"))) == (["1", "2"], ["3"])


def test_a_contacts_needed_pins_follow_its_switchs_wiring():
    from aicad.kits.devices import LimitSwitch
    three = (Pin("C", "com"), Pin("NO", "no"), Pin("NC", "nc"))
    assert _wired(Power.signal("out", form="contact"), three) == (["C", "NO"], ["NC"])  # no wiring: NO assumed
    assert _wired(Power.signal("out", form="contact"), (Pin("C", "com"), Pin("NC", "nc"))) == (["C", "NC"], [])
    nc = LimitSwitch("D2HW_ROLLER")
    nc.record()
    port = nc.ports["contacts"]
    assert [p.role for p in wired_pins(port)] == ["com", "nc"]

    class Wired(Part):
        wiring = "nc"

        def build(self):
            self.body = Box(20 * mm, 10 * mm, 5 * mm)
            self.port("p", self.body.top, power=Power.signal("out", form="contact"), pins=three)

    w = Wired()
    w.record()
    assert [p.name for p in wired_pins(w.ports["p"])] == ["C", "NC"]

    class Holds(Assembly):
        def build(self):
            self.switch = Wired()
            self.port("contacts", self.switch.p)

    h = Holds()
    h.record()
    assert [p.name for p in wired_pins(h.ports["contacts"])] == ["C", "NC"]  # read through the forwarding


def test_a_wiring_other_than_nc_or_no_is_passed_over():
    """Another part's `wiring` (not a contact's) never stops the walk: the switch's own is found below it."""
    from aicad.core.pins import _wiring

    class Switch(Part):
        wiring = "nc"

        def build(self):
            self.body = Box(20 * mm, 10 * mm, 5 * mm)
            self.port("p", self.body.top, power=Power.signal("out", form="contact"))

    class Harness(Assembly):
        wiring = "star"

        def build(self):
            self.switch = Switch()
            self.port("contacts", self.switch.p)

    h = Harness()
    h.record()
    assert _wiring(h.ports["contacts"]) == "nc"
    assert [p.role for p in pins_of(h.ports["contacts"])] == ["com", "nc"]


@pytest.mark.parametrize("kw, words", [
    (dict(open_ok=1, source="x"), ("open_ok is True where the part works",)),
    (dict(open_ok=True), ("give the source that says so",)),
])
def test_open_ok_is_a_flag_with_its_source(kw, words):
    with pytest.raises(ModelError) as err:
        Pin("ENA+", "in+", net="enable", **kw)
    assert err.value.code == "bad-pin"
    for w in words:
        assert w in str(err.value)
    with pytest.raises(ModelError, match="unused"):
        Pin("NC1", "unused", open_ok=True, source="x")
    assert Pin("ENA+", "in+", net="enable", open_ok=True, source="its manual").open_ok


# ---- fix batch 3 -----------------------------------------------------------------------------------------------------

def _switched(common):
    """A speed controller of the bed's: its control's GND and its spindle's - (`common=` on the spindle port)."""
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.port("control", self.body.top, power=Power.signal("in", form="analog"),
                  pins=(Pin("0-10V", "in", net="speed"), Pin("GND", "-")))
        self.port("dc_in", self.body.bottom, power=Power.into(24 * V, amps=1 * A), pins=DC)
        self.port("spindle", self.body.front, power=Power.out(24 * V, 2 * A),
                  pins=(Pin("M+", "+"), Pin("M-", "-", source="low-side switched: M- is not GND")), common=common)
    return type("Governor", (Part,), {"build": build})


def _made(common):
    part = _switched(common)()
    part.record()
    return part


def test_a_common_false_ports_minus_is_kept_off_its_parts_ground():
    """Critical 1: `common=False` (a low-side switched output: its M- the MOSFET's drain) keeps its `-` out of the
    part's 0V, so a reversed load on it reads as reversed, never as a short through the control's GND."""
    joined = [_node(g) for g in commons(_made(None))]
    assert {("control", "GND"), ("dc_in", "GND"), ("spindle", "M-")} in joined
    part = _made(False)
    assert part.ports["spindle"].common is False and part.ports["control"].common is True
    kept = [_node(g) for g in commons(part)]
    assert {("control", "GND"), ("dc_in", "GND")} in kept and not any(("spindle", "M-") in g for g in kept)


def test_common_is_a_flag_forwarded_with_the_port_and_refused_on_a_forwarding_port():
    with pytest.raises(ModelError) as err:
        _made("no")
    assert err.value.code == "bad-pin" and "common= is False for a port whose - is not its part's 0V" in str(err.value)
    governor = _switched(False)

    class Holds(Assembly):
        def build(self):
            self.gov = governor()
            self.port("out", self.gov.spindle)

    h = Holds()
    h.record()
    assert h.ports["out"].common is False

    class Over(Assembly):
        def build(self):
            self.gov = governor()
            self.port("out", self.gov.spindle, common=True)

    with pytest.raises(ModelError) as err:
        Over().record()
    assert err.value.code == "bad-pin" and "common= on a forwarded port" in str(err.value)


def test_an_opto_level_takes_its_high_window_and_typical_current():
    """Important 3: the DM556T's '4-5V when PUL-HIGH' and 'Logic signal current 7 10 16 mA'."""
    import pickle

    from aicad.core.pins import OptoLevel

    pin = Pin("PUL+", "in+", net="step", level=((4 * V, 5 * V), (0.007 * A, 0.016 * A), 0.010 * A))
    level = pin.level
    assert isinstance(level, OptoLevel) and tuple(level) == (5 * V, (0.007 * A, 0.016 * A))
    volts, (_lo, _hi) = level  # a 2-tuple as before
    assert (volts, level.low, level.typical) == (5 * V, 4 * V, 0.010 * A)
    plain = Pin("PUL+", "in+", net="step", level=(5 * V, (0.007 * A, 0.016 * A))).level
    assert plain.low is None and plain.typical is None and plain == (5 * V, (0.007 * A, 0.016 * A))
    assert level != plain
    assert pickle.loads(pickle.dumps(level)) == level


@pytest.mark.parametrize("level, words", [
    (((5 * V, 4 * V), (0.007 * A, 0.016 * A)), "its low is over its high"),
    ((5 * V, (0.007 * A, 0.016 * A), 0.020 * A), "outside its i_min to i_max"),
    (((4 * V,), (0.007 * A, 0.016 * A)), "its high window (low, high)"),
    ((5 * V, (0.007 * A, 0.016 * A), 0.01 * V), "each current over 0"),
])
def test_a_bad_opto_level_is_refused_naming_the_field(level, words):
    with pytest.raises(ModelError) as err:
        Pin("PUL+", "in+", net="step", level=level)
    assert err.value.code == "bad-pin" and words in str(err.value), str(err.value)
