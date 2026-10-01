"""The 1:8 wheelset showcase (M2b Task 8, docs/superpowers/practice-parts.md):
two 60E1 rail sections at 179mm gauge, and a wheelset of two revolved
wheels pressed onto a revolved axle, jointed so each coned tread touches
its railhead's crown with the flange inside the railhead. Oracles are the
scale arithmetic and the contact geometry, computed here."""
import math
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.measure_expr import measure

ROOT = Path(__file__).parent / "fixtures" / "projects" / "m2b_wheelset"
PARTS = ["rail", "wheel", "axle", "wheelset", "display"]

_results: dict = {}


def result_of(name: str):
    if name not in _results:
        _results[name] = build_file(f"parts/{name}.py", root=ROOT)
    return _results[name]


def value(expr: str, name: str = "display"):
    out = measure(result_of(name), expr)
    assert "error" not in out, out
    return out["value"]


def number(expr: str, name: str = "display") -> float:
    return value(expr, name)["value"]


def box(expr: str, name: str = "display") -> tuple[list[float], list[float], list[float]]:
    out = value(f"bbox({expr})", name)
    return tuple([c["value"] for c in out[k]] for k in ("min", "max", "size"))


def approx_vec(v, abs=1e-6):
    return [pytest.approx(c, abs=abs) for c in v]


@pytest.mark.parametrize("name", PARTS)
def test_every_part_builds_and_passes_its_checks(name):
    result = result_of(name)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors == [], str(result)
    assert not any(d.code == "deprecated" for d in result.diagnostics)
    assert result.checks and all(c.passed for c in result.checks), str(result)
    assert result.ok


def test_the_rail_is_60e1_at_1_to_8():
    _, _, size = box("rail", "rail")
    assert size == approx_vec([150 / 8, 50.0, 172 / 8])  # foot 150mm, height 172mm full size
    assert number("rail.body.side[crown].radius", "rail") == pytest.approx(300 / 8, abs=1e-6)
    assert number("distance(rail.body.side[gauge], rail.body.side[mirror[gauge]])", "rail") == pytest.approx(9.0)
    assert value("rail.body.side[base].normal", "rail") == approx_vec([0.0, 0.0, -1.0])


def test_the_wheel_is_115mm_on_the_tread_with_a_3_5mm_flange():
    _, _, size = box("wheel", "wheel")
    assert size == approx_vec([115 + 7, 115 + 7, 16.9])
    assert number("wheel.body.side[bore].diameter", "wheel") == pytest.approx(24.0)
    _, hi_f, _ = box("wheel.body.side[flange_tip]", "wheel")
    assert hi_f[0] == pytest.approx(57.5 + 3.5)  # the tip, 3.5mm beyond the tread at the taping line


def test_the_axle_seats_are_24mm_and_the_wheel_bores_press_on():
    assert number("wheelset.axle.shaft.side[seat].diameter", "wheelset") == pytest.approx(24.0)
    assert number("wheelset.axle.shaft.side[mirror[seat]].diameter", "wheelset") == pytest.approx(24.0)
    for wheel in ("left_wheel", "right_wheel"):
        assert number(f"wheelset.{wheel}.body.side[bore].diameter", "wheelset") == pytest.approx(23.9)
    _, _, size = box("wheelset.axle", "wheelset")
    assert size[2] == pytest.approx(170 + 2 * (16.9 + 8))  # fits the Saturn 2's 250mm standing up


def test_the_wheel_back_faces_are_170mm_apart_on_the_seats():
    d = number("distance(display.wheelset.left_wheel.body.side[back], display.wheelset.right_wheel.body.side[back])")
    assert d == pytest.approx(170.0)


def test_the_rails_are_179mm_gauge():
    d = number("distance(display.left_rail.body.side[gauge], display.right_rail.body.side[gauge])")
    assert d == pytest.approx(179.0)


@pytest.mark.parametrize("side", ["left", "right"])
def test_each_tread_touches_its_railhead_crown(side):
    out = measure(result_of("display"),
                  f"distance(display.wheelset.{side}_wheel.body.side[tread], display.{side}_rail.body.side[crown])")
    assert out["value"]["value"] == pytest.approx(0.0, abs=1e-6)
    # where: just inside the rail's centre line, where the crown's slope is the tread's 1 in 20
    slope = math.atan(1 / 20)
    x = 179 / 2 + 4.5 - 37.5 * math.sin(slope)
    z = 21.5 - 37.5 * (1 - math.cos(slope))
    [px, _, pz] = out["location"][0]
    assert (abs(px), pz) == (pytest.approx(x, abs=1e-4), pytest.approx(z, abs=1e-4))
    assert (px < 0) == (side == "left")


@pytest.mark.parametrize("side", ["left", "right"])
def test_each_flange_runs_inside_its_railhead(side):
    # the flange's tip is below the crown, and the flange clears the gauge face
    lo, _, _ = box(f"display.wheelset.{side}_wheel.body.side[flange_tip]")
    assert lo[2] < 21.5 - 3
    gap = number(f"distance(display.wheelset.{side}_wheel.body.side[flange], "
                 f"display.{side}_rail.body.side[gauge])")
    assert 0.5 < gap < 3.0


def test_the_display_checks_each_flange_against_its_gauge_face():
    gaps = {c.name: c for c in result_of("display").checks if c.name.startswith("gap(")}
    assert sorted(gaps) == ["gap(wheelset.left_flange, left_rail.gauge)", "gap(wheelset.right_flange, right_rail.gauge)"]
    for c in gaps.values():
        assert c.passed, c.message
        assert c.measured.value == pytest.approx(1.81, abs=0.01)
    assert not any(d.code == "unused-port" for d in result_of("display").diagnostics)


def test_the_axle_is_level_at_the_contact_height():
    slope = math.atan(1 / 20)
    inside = 37.5 * math.sin(slope)
    contact = 21.5 - 37.5 * (1 - math.cos(slope))
    across = 179 / 2 + 4.5 - inside - 85  # the contact from the wheel's back face
    height = contact + 57.5 - (across - 8.75) / 20
    lo, hi, _ = box("display.wheelset.axle")
    assert (lo[2] + hi[2]) / 2 == pytest.approx(height, abs=1e-6)
    assert lo[1] == pytest.approx(-hi[1], abs=1e-6)  # square across the track
