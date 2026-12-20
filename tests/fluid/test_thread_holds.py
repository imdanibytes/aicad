"""`fluid.thread_holds_ok`: a threaded joint holding a pressure's end load inside its seal. The load is the
pressure over the seal's circle; the external thread strips over the minor diameter's circumference times the
engaged length, per pitch a tooth's root width (P/2 plus the flank's run from the minor to the pitch diameter);
the allowed shear is 0.58 yield over the safety. Worked by hand for the valve's bonnet thread (M36x1.5, 12mm
engaged, 15bar inside Ø30, 200MPa), then a pass turned to a fail by the pressure alone."""
import math

import pytest

from aicad import N, mm, thread
from aicad.kits import fluid

M36 = thread.metric("M36x1.5")
YIELD = 200 * N / mm / mm


def _hand(pressure_mpa, engaged, seal_d):
    P, D1, d2 = 1.5, 34.3762, 35.0257
    load = pressure_mpa * math.pi / 4 * seal_d ** 2
    area = math.pi * D1 * (P / 2 + (d2 - D1) * math.tan(math.radians(30))) / P * engaged
    return load, area, load / area


def test_the_bonnet_thread_holds_by_hand():
    [check] = fluid.thread_holds_ok(M36, 12 * mm, 15 * fluid.bar, 30 * mm, yield_strength=YIELD)
    load, area, tau = _hand(1.5, 12, 30)
    assert check.ok and check.name == "M36x1.5 joint: stripping"
    assert check.measured == f"{tau:.1f}MPa" and check.expected == "<= 58MPa"  # 0.58 x 200 / 2
    assert f"{load:.0f}N end load (15bar inside Ø30)" in check.note
    assert f"over {area:.0f}mm² of thread (12mm engaged" in check.note


def test_a_pressure_past_the_allowed_shear_fails_and_says_how_to_fix_it():
    # tau scales with the pressure: 58MPa / tau(1bar) bar is the limit; 10% over it strips
    limit_bar = 58.0 / _hand(0.1, 12, 30)[2]
    [check] = fluid.thread_holds_ok(M36, 12 * mm, 1.1 * limit_bar * fluid.bar, 30 * mm, yield_strength=YIELD,
                                    name="bonnet")
    assert not check.ok and check.name == "bonnet: stripping"
    assert check.fix == "a longer engagement or a larger thread"
    [held] = fluid.thread_holds_ok(M36, 12 * mm, 0.9 * limit_bar * fluid.bar, 30 * mm, yield_strength=YIELD)
    assert held.ok


def test_a_safety_of_one_doubles_the_allowed_shear():
    [check] = fluid.thread_holds_ok(M36, 12 * mm, 15 * fluid.bar, 30 * mm, yield_strength=YIELD, safety=1.0)
    assert check.expected == "<= 116MPa"


@pytest.mark.parametrize("arg", ["engaged", "pressure", "seal_d"])
def test_a_quantity_of_the_wrong_kind_is_a_coded_error(arg):
    from aicad.errors import AicadError

    kwargs = {"engaged": 12 * mm, "pressure": 15 * fluid.bar, "seal_d": 30 * mm}
    kwargs[arg] = 5 * N
    with pytest.raises(AicadError):
        list(fluid.thread_holds_ok(M36, kwargs["engaged"], kwargs["pressure"], kwargs["seal_d"], yield_strength=YIELD))
