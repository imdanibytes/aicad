"""The brand kit's invariants, fuzzed (router enclosure spec §2):

- palette membership is the colour's value, whatever its spelling: "#RRGGBB" in either case or mixed, "#RGB" where
  it stands for one, a name before it ("smoke #6b7682"); a colour of another value is never a member;
- a reveal's band takes both its edges, nominal ± tol exactly, and nothing a float's step past them;
- `brand.style_ok`'s verdict (its status, its code, its words) is the same whatever order the product makes its
  parts in.

    uv run pytest tests/brand/test_fuzz_brand.py --hypothesis-profile=fuzz
"""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import build
from aicad.kits import brand
from aicad.profile import Profile
from tests.brand import cabinet_fixture as fx

rgb = st.tuples(*[st.integers(0, 255)] * 3)


@st.composite
def spelt(draw, value):
    """`value` ((r, g, b)) spelt one of the ways `aicad.colour` reads."""
    text = "".join(f"{c:02x}" for c in value)
    if all(c % 17 == 0 for c in value) and draw(st.booleans()):
        text = "".join(f"{c // 17:x}" for c in value)  # #RGB
    text = "".join(ch.upper() if draw(st.booleans()) else ch for ch in text)
    name = draw(st.sampled_from(["", "graphite ", "my own grey ", "x "]))
    return f"{name}#{text}"


@given(st.data(), rgb, rgb)
def test_palette_membership_is_the_colours_value_not_its_spelling(data, value, other):
    shell = data.draw(spelt(value))
    b = brand.Brand("Test", palette={"shell": shell})
    assert b.admits(data.draw(spelt(value)))
    assert b.admits(data.draw(spelt(other))) == (other == value)
    safe = brand.Brand("Test", palette={"shell": "#000000"}, safety=(data.draw(spelt(value)),))
    assert safe.admits(data.draw(spelt(value)))


@given(st.floats(0.1, 50, allow_nan=False), st.floats(0, 0.95, allow_nan=False), st.floats(1e-6, 5))
def test_a_reveal_band_takes_its_edges_and_nothing_past_them(nominal, share, past):
    tol = nominal * share
    assume(tol < nominal)
    assert brand.in_band(nominal - tol, nominal, tol) and brand.in_band(nominal + tol, nominal, tol)
    assert brand.in_band(nominal, nominal, tol)
    step = past * max(1.0, nominal)
    assert not brand.in_band(nominal + tol + step, nominal, tol)
    assert not brand.in_band(nominal - tol - step, nominal, tol)


PROFILE = Profile(process="cnc", material="aluminium_6061")
_VERDICTS: dict = {}


def _verdict(base, k: int) -> tuple:
    if (base, k) not in _VERDICTS:
        [c] = build(fx.ordered(base, k)(), PROFILE).checks
        _VERDICTS[(base, k)] = (c.status, c.code, c.message, c.location)
    return _VERDICTS[(base, k)]


@given(st.sampled_from([fx.Cabinet, fx.TwoFaults]), st.integers(0, 11))
def test_the_verdict_is_the_same_in_any_part_order(base, k):
    assert _verdict(base, k) == _verdict(base, 0)
