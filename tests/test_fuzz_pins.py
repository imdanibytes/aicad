"""W5 Task 1 fuzz (spec §1): a valid Pin round-trips its fields and a bad one is always `bad-pin`, never a built-in
exception; pins derived from a Power always agree with that Power and name no signal; a port's wired pins are its needed ones,
never an unused one; a part's internal commons are disjoint groups of
its own pins."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import A, Box, Part, Pin, Power, V, mm
from aicad.core.graph import ModelError
from aicad.core.pins import COIL_NETS, ROLES, SIGNALS, check_pins, commons, derived_pins, needed, pins_of, wired_pins

names = st.text(alphabet="ABCDEGINOPSUV+-0123456789/", min_size=1, max_size=5).filter(str.strip)
volts = st.floats(min_value=0.1, max_value=60, allow_nan=False)
currents = st.floats(min_value=0.001, max_value=0.05, allow_nan=False)


@st.composite
def pins(draw):
    role = draw(st.sampled_from(ROLES))
    net = draw(st.sampled_from(COIL_NETS)) if role == "coil" else (
        draw(st.sampled_from(("step", "dir", "enable", "limit", "pwm"))) if role in SIGNALS else None)
    level = None
    if role == "out" and draw(st.booleans()):
        level = draw(volts) * V
    elif role == "in" and draw(st.booleans()):
        lo, hi = sorted((draw(st.one_of(volts, st.just(0.0))), draw(volts)))  # a window may start at 0V
        level = (lo * V, hi * V)
    elif role == "in+" and draw(st.booleans()):
        lo, hi = sorted((draw(currents), draw(currents)))
        level = (draw(volts) * V, (lo * A, hi * A))
    firmware = draw(st.one_of(st.none(), st.sampled_from(("gpio.32", "i2so.1"))))
    return dict(name=draw(names), role=role, net=net, level=level, firmware=firmware,
                source=draw(st.one_of(st.none(), st.just("its sheet"))))


@given(pins())
def test_a_valid_pin_round_trips(fields):
    pin = Pin(fields.pop("name"), fields.pop("role"), **fields)
    again = Pin(pin.name, pin.role, net=pin.net, level=pin.level, firmware=pin.firmware, source=pin.source)
    assert again == pin and hash(again) == hash(pin) and not pin.derived


junk = st.one_of(st.none(), st.integers(), st.floats(allow_nan=True), st.text(max_size=3), st.just(3 * mm),
                 st.tuples(st.integers(), st.integers()))


@given(st.sampled_from(ROLES), junk, junk)
def test_a_bad_pin_is_always_bad_pin_never_a_builtin_error(role, net, level):
    try:
        Pin("x", role, net=net, level=level)
    except ModelError as err:
        assert err.code == "bad-pin"


powers = st.one_of(
    st.builds(lambda v, a: Power.out(v * V, a * A), volts, st.floats(0.1, 20)),
    st.builds(lambda lo, d: Power.into((lo * V, (lo + d) * V), amps=1 * A), volts, st.floats(0, 30)),
    st.builds(lambda a: Power.out(None, a * A, set_by="motor"), st.floats(0.1, 8)),
    st.builds(lambda a: Power.into(None, amps=a * A), st.floats(0.1, 8)),
    st.builds(lambda f, s: Power.signal("in", form=f, supply=s), st.sampled_from(("contact", "logic", "pwm", "npn")),
              st.one_of(st.none(), st.just(5 * V))),
    st.builds(lambda f, s: Power.signal("out", form=f, supply=s),
              st.sampled_from(("contact", "two_wire", "npn", "pnp", "logic", "pwm", "analog")),
              st.one_of(st.none(), st.just(5 * V))),
    st.builds(lambda: Power.into((90 * V, 264 * V), ac=True)),
    st.builds(lambda: Power.out(None, 10 * A, ac=True, passes="line")),
    st.builds(lambda ac: Power.out(None, 10 * A, ac=ac, passes="line"), st.booleans()),  # a pole, mains or DC
    st.builds(lambda ac: Power.into(None, feeds=("load",), share=1.0, ac=ac), st.booleans()),
    st.builds(lambda k: Power.earth(k), st.sampled_from(("source", "bond"))),
)


@given(powers, st.sampled_from((None, "nc", "no")))
def test_derived_pins_always_agree_with_their_power(power, wiring):
    got = derived_pins(power, wiring)
    assert got and all(p.derived for p in got)
    assert check_pins(got, power) == got  # the agreement rules a declared port is held to
    assert all(p.net is None for p in got if p.role in ("out", "in"))  # a derived signal is unnamed


@given(powers, st.lists(st.sampled_from(("unused", "+", "-", "N", "PE", "no", "nc")), max_size=3))
def test_wired_pins_are_needed_pins_in_order_never_unused(power, extra_roles):
    derived = derived_pins(power)
    pins = (*derived, *(Pin(f"x{i}", r) for i, r in enumerate(extra_roles)))
    try:
        check_pins(pins, power)
    except ModelError:
        assume(False)  # extras the Power does not take: the agreement test's ground
    part = _part([(power, False)], pins=[pins])
    port = part.ports["p0"]
    wired = wired_pins(port)
    assert wired == tuple(p for p in pins_of(port) if needed(port, p))
    assert not any(p.role == "unused" for p in wired)
    assert all(needed(port, p) for p in derived if p.role in ("-", "coil", "out", "in", "com", "L"))


def _part(specs, pins=None):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        for i, (power, isolated) in enumerate(specs):
            self.port(f"p{i}", self.body.top, power=power, isolated=isolated, pins=None if pins is None else pins[i])
    part = type("Brick", (Part,), {"build": build})()
    part.record()
    return part


@given(st.lists(st.tuples(powers, st.booleans()), min_size=1, max_size=6))
def test_commons_are_disjoint_groups_of_the_parts_own_pins(specs):
    part = _part(specs)
    groups = commons(part)
    nodes = [(port.name, pin.name) for g in groups for port, pin in g]
    assert len(nodes) == len(set(nodes))  # disjoint
    own = {(port.name, pin.name) for port in part.ports.values() for pin in pins_of(port)}
    assert set(nodes) <= own
    for g in groups:
        assert len(g) >= 2 and len({pin.role for _, pin in g}) == 1  # one role a node: never + on -
        if g[0][1].role == "-" and len({port.name for port, _ in g}) > 1:
            assert not any(port.isolated for port, _ in g)  # an isolated port's return is its own
