"""W4 fuzz: a mains input's drawn current never rises with its line's volts and never reads under the row above; a
fuse's verdict is its own 75% against the walk's draw; a pushbutton's AC-15 rating never rises with the volts; an
earth run passes exactly when each conductor has a green-yellow core at least its lines' section; an e-stop passes
exactly when it feeds a latched coil."""
from types import SimpleNamespace

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import A, V
from aicad.checks import FAIL, PASS
from aicad.core.power import Power
from aicad.kits.wiring.kernel.electrics_measured import measure_rule
from aicad.kits.wiring import electrics_ok, estop_ok
from aicad.kits.wiring.cable_catalogue import CABLES
from aicad.kits.wiring.circuits import circuits
from aicad.kits.devices.mains_catalogue import BUTTONS

from tests.w4_fixtures import Mains

volts = st.floats(min_value=50, max_value=300, allow_nan=False)
# a maker's rows: distinct volts, the amps never rising with them (Power.into refuses rows that do)
rows = st.lists(st.tuples(st.floats(min_value=90, max_value=264), st.floats(min_value=0.1, max_value=20)),
                min_size=1, max_size=3, unique_by=lambda r: round(r[0], 3)).map(
    lambda got: list(zip(sorted(v for v, _ in got), sorted((a for _, a in got), reverse=True))))


@given(rows, volts, volts)
def test_ac_draw_never_rises_with_volts(got, u1, u2):
    p = Power.into((50 * V, 300 * V), ac=True, ac_amps=tuple((v * V, a * A) for v, a in got))
    lo, hi = sorted((u1, u2))
    assert p.ac_draw(hi * V)[0].value <= p.ac_draw(lo * V)[0].value + 1e-9


@given(rows, volts)
def test_ac_draw_never_reads_under_the_row_above(got, u):
    p = Power.into((50 * V, 300 * V), ac=True, ac_amps=tuple((v * V, a * A) for v, a in got))
    above = [a for v, a in sorted(got) if v >= u]
    if above:
        assert p.ac_draw(u * V)[0].value >= above[0] - 1e-9


@given(st.sampled_from(sorted(BUTTONS)), volts, volts)
def test_a_buttons_rating_never_rises_with_volts(name, u1, u2):
    b, (lo, hi) = BUTTONS[name], sorted((u1, u2))
    assert b.rating_at(hi) <= b.rating_at(lo) + 1e-9


def _run(**kw):
    a = type("M", (Mains,), kw)()
    a.record()
    return a


def _rule(a, label):
    decl = {d.label: d for d in electrics_ok(a)}[label]
    return measure_rule(SimpleNamespace(part=a), decl)[0]


@settings(max_examples=25)
@given(st.sampled_from([115, 120, 200, 230, 240]), st.sampled_from([6.3, 8.0, 10.0, 16.0]))
def test_the_fuse_is_held_to_its_own_75_percent(line, fuse):
    a = _run(volts=line * V, fuse=fuse * A)
    drawn = circuits(a).draw(a.inlet.line).amps.value
    want = PASS if drawn <= 0.75 * fuse + 1e-9 else FAIL
    assert _rule(a, "electrics_ok(supply, inlet.line)") == want




@settings(max_examples=25)
@given(st.sampled_from(sorted(n for n, c in CABLES.items() if c.mm2 is not None)))
def test_an_earth_run_passes_exactly_with_a_large_enough_green_yellow_core(name):
    spec = CABLES[name]
    a = _run(earth=name)
    line = CABLES["CF5_4G075"].mm2.value
    ok = bool(spec.earth) and spec.mm2.value >= line - 1e-9 and not (spec.cores == 1 and spec.mm2.value < 2.5 - 1e-9)
    assert _rule(a, "electrics_ok(earthed, psu.fg)") == (PASS if ok else FAIL)


@settings(max_examples=10)
@given(st.booleans(), st.booleans())
def test_an_estop_passes_exactly_when_it_feeds_a_latched_coil(latch, on_coil):
    a = _run(latch=latch, stop_on_coil=on_coil)
    status = measure_rule(SimpleNamespace(part=a), estop_ok(a, a.stop, cuts=[a.psu.dc_out]))[0]
    assert status == (PASS if latch else FAIL)  # a latched circuit always runs through the stop (the fixture's)
