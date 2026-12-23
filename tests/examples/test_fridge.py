"""The small refrigerator (`examples/fridge`): its circuit, its heat and its thermostat solved together through two days, one
it passes and one too hot for it, and its energy accounted for."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import build_file
from tests.examples.golden import golden_test
from tests.helpers import example_lib

ROOT = Path(__file__).resolve().parents[2] / "examples" / "fridge"
test_unchanged = golden_test("fridge/parts/fridge.py")


@pytest.fixture(scope="module")
def rows():
    return {r.name: r for r in build_file(str(ROOT / "parts" / "fridge.py"), root=str(ROOT)).checks}


def test_a_normal_day_holds_every_limit(rows):
    day = [r for name, r in rows.items() if "'normal day'" in name]
    assert len(day) == 4 and all(r.status == "pass" for r in day)


def test_a_hot_day_breaks_the_pressure_limit_and_no_other(rows):
    broken = [r for r in rows.values() if r.status == "fail"]
    assert [r.code for r in broken] == ["limit-broken"] and "discharge" in broken[0].name and "'hot day'" in broken[0].name
    assert broken[0].measured > 200 * 0.0689476  # bar


def _loop():
    return SimpleNamespace(
        compressor=SimpleNamespace(path="c", swept=3.0e-6, turns=50.0, fills=0.65, efficiency=0.55, warms=0.35),
        evaporator=SimpleNamespace(passes=25.0), condenser=SimpleNamespace(passes=25.0))


@pytest.mark.parametrize("cold, warm", [(-10.0, 30.0), (0.0, 45.0), (10.0, 50.0)])
def test_what_the_circuit_takes_in_and_is_driven_by_is_what_it_gives_off(cold, warm):
    with example_lib(ROOT):
        from refrigeration.circuit import cycle
        got = cycle(_loop(), cold, warm)
    shell = 0.35 * got["power"]
    assert got["given"] + shell == pytest.approx(got["taken"] + got["power"], rel=1e-9)
    assert got["taken"] == pytest.approx(25.0 * (cold - got["boils"]), rel=1e-6)
    assert got["given"] == pytest.approx(25.0 * (got["condenses"] - warm), rel=1e-6)
    ideal = (got["boils"] + 273.15) / (got["condenses"] - got["boils"])
    assert 0.2 * ideal < got["taken"] / got["power"] < 0.55 * ideal  # no better than its compressor's share of Carnot's
