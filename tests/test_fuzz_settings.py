"""The settings reader (open core spec §4.4, `aicad.settings.Settings.read`): pure properties, run under the `ci` and
`fuzz` Hypothesis profiles (`--hypothesis-profile=fuzz` for the long run).

- Any valid table round-trips: written as TOML and read by `load_profile`, each key holds the value written, the rest
  their defaults, and the profile equals one made in code from the same values.
- An unknown key, or a quantity in a bad unit (another dimension's, an unknown word, a bare number), is refused as
  `bad-profile` naming the file, the section and the key."""
import json
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import kit as registry
from aicad.core.units import Quantity, deg, mm
from aicad.kit import Kit
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError, Settings, keys, read_direction, read_number, setting


def _bad_glaze(value):
    return None if value in GLAZES else f"glaze is one of {', '.join(GLAZES)}, got {value!r}"


def _bad_fraction(value):
    ok = isinstance(value, float) and math.isfinite(value) and 0 <= value <= 1
    return None if ok else f"expected a fraction from 0 to 1, got {value!r}"


GLAZES = ("clear", "celadon", "tenmoku")


@dataclass(frozen=True)
class FuzzSettings(Settings):
    """A test kit's section, `[fuzz_t3]`: a field of each kind the reader reads."""

    section: ClassVar[str] = "fuzz_t3"
    help: ClassVar[str] = "a fuzzed section"

    largest: Quantity = setting(400 * mm, '"400mm"', "a length", unit="length")
    slope: Quantity = setting(5 * deg, '"5deg"', "an angle", unit="angle")
    glaze: str = setting("clear", '"clear"', "a checked string", check=_bad_glaze)
    cones: int = setting(6, "6", "one of its values", values=(4, 6, 10))
    up: tuple = setting((0, 0, 1), "[0, 0, 1]", "a direction", read=read_direction)
    fill: float = setting(0.5, "0.5", "a number, checked", read=read_number, check=_bad_fraction)


KIT = Kit(name="fuzz_t3", module="tests.fuzz_t3", settings=(FuzzSettings,))

finite = dict(allow_nan=False, allow_infinity=False)
VALUES = {
    "largest": st.floats(0, 1e6, **finite).map(lambda v: (f'"{v!r}mm"', v * mm)),
    "slope": st.floats(-360, 360, **finite).map(lambda v: (f'"{v!r} deg"', v * deg)),
    "glaze": st.sampled_from(GLAZES).map(lambda g: (f'"{g}"', g)),
    "cones": st.sampled_from((4, 6, 10)).map(lambda c: (str(c), c)),
    "up": st.lists(st.integers(-5, 5), min_size=3, max_size=3).filter(any).map(lambda v: (str(v), tuple(v))),
    "fill": st.floats(0, 1, **finite).map(lambda v: (repr(v), v)),
}


@pytest.fixture(scope="module", autouse=True)
def registered():
    with registry.registered(KIT):
        yield


def _load(body: str) -> Profile:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "project.toml"
        path.write_text(body, encoding="utf-8")
        return load_profile(path)


tables = st.fixed_dictionaries({}, optional=VALUES)


@given(tables)
def test_any_valid_table_round_trips(table):
    body = "[fuzz_t3]\n" + "".join(f"{key} = {shown}\n" for key, (shown, _) in table.items())
    profile = _load(body)
    got = profile.settings("fuzz_t3")
    want = {key: value for key, (_, value) in table.items()}
    for key in keys(FuzzSettings):
        assert getattr(got, key) == want.get(key, getattr(FuzzSettings(), key)), key
    assert profile == Profile(sections={"fuzz_t3": want})


names = st.from_regex(r"[a-z][a-z0-9_]{0,12}", fullmatch=True).filter(lambda k: k not in keys(FuzzSettings))


@given(tables, names)
def test_an_unknown_key_is_refused_naming_section_and_key(table, name):
    body = "[fuzz_t3]\n" + "".join(f"{key} = {shown}\n" for key, (shown, _) in table.items()) + f"{name} = 1\n"
    with pytest.raises(ProfileError) as err:
        _load(body)
    assert (err.value.code, err.value.source, err.value.path) == ("bad-profile", "project.toml", f"fuzz_t3.{name}")
    assert err.value.message == "unknown key (keys: largest, slope, glaze, cones, up, fill)"


bad_lengths = st.one_of(
    st.floats(-1e3, 1e3, **finite).map(lambda v: f'"{v!r}deg"'),  # another dimension's unit
    st.floats(0, 1e3, **finite).map(lambda v: f'"{v!r}"'),  # a bare number, as a string
    st.floats(0, 1e3, **finite).map(lambda v: f'"{v!r}parsec"'),  # an unknown word
    st.floats(0, 1e3, **finite).map(repr),  # a TOML number, no unit
    st.text(st.characters(codec="ascii", categories=("L", "N", "P")), max_size=8).map(json.dumps),  # any text
)


@given(tables, bad_lengths)
def test_a_bad_unit_is_refused_naming_section_and_key(table, raw):
    import tomllib

    from aicad.settings import parse_quantity

    value = tomllib.loads(f"x = {raw}")["x"]
    q = parse_quantity(value) if isinstance(value, str) else None
    if q is not None and q.dim == "length":
        return  # a length after all (a text that reads as one)
    table = {k: v for k, v in table.items() if k != "largest"}
    body = "[fuzz_t3]\n" + "".join(f"{key} = {shown}\n" for key, (shown, _) in table.items()) + f"largest = {raw}\n"
    with pytest.raises(ProfileError) as err:
        _load(body)
    assert (err.value.code, err.value.source, err.value.path) == ("bad-profile", "project.toml", "fuzz_t3.largest")
    assert err.value.message.startswith("expected a length like ")
