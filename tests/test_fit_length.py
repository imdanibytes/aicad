"""`fit(d, mode)` of a plain diameter (M2b Task 8 fix round 1): the bore for
a shaft of diameter `d` is `d` plus the profile's `[fits]` allowance for
`mode`, as `fit(bearing, mode)` is the bearing's OD plus it. A part that
calls it is keyed on `fits`, and the wheelset's wheel bores follow the
project's `[fits] press`."""
import shutil
from pathlib import Path

import pytest

from aicad import BEARING_608, Box, Holes, Part, Shaft, build, build_file, deg, fit, mm
from aicad.cache import part_key
from aicad.catalog import CatalogError
from aicad.errors import AicadError
from aicad.kernel.measure_expr import measure
from aicad.profile import Profile

WHEELSET = Path(__file__).parent / "fixtures" / "projects" / "m2b_wheelset"
FITS = {"clearance": 0.4 * mm, "close": 0.2 * mm, "press": -0.15 * mm}


@pytest.mark.parametrize("mode", ["clearance", "close", "press"])
def test_fit_of_a_length_adds_the_profiles_allowance(mode):
    profile = Profile(fits=FITS)
    assert fit(24 * mm, mode, profile) == 24 * mm + FITS[mode]
    assert fit(24 * mm, mode) == 24 * mm + Profile().fits[mode]  # outside a build: the default profile


def test_fit_of_a_length_matches_fit_of_a_bearing_of_that_od():
    for mode in ("clearance", "close", "press"):
        assert fit(BEARING_608.od, mode) == fit(BEARING_608, mode)


def test_fit_of_a_shaft_matches_fit_of_its_nominal_diameter():
    shaft = Shaft(name="TEST_SHAFT", d=6 * mm, source="test")
    profile = Profile(fits=FITS)
    for mode in ("clearance", "close", "press"):
        assert fit(shaft, mode, profile) == fit(shaft.d, mode, profile)
        assert fit(shaft, mode) == fit(6 * mm, mode)


def test_fit_of_a_length_rejects_an_unknown_mode():
    with pytest.raises(CatalogError, match="unknown fit 'snug'"):
        fit(24 * mm, "snug")


@pytest.mark.parametrize("bad", [24, "24mm", 5 * deg])
def test_fit_needs_a_bearing_or_a_length(bad):
    with pytest.raises(AicadError):
        fit(bad, "press")


class Seat(Part):
    def build(self):
        self.block = Box(40 * mm, 40 * mm, 10 * mm)
        self.bore = Holes(fit(10 * mm, "press")).through(self.block.top)


def test_a_part_calling_fit_of_a_length_is_keyed_on_fits():
    assert part_key(Seat(), Profile()) != part_key(Seat(), Profile(fits={**Profile().fits, "press": -0.2 * mm}))
    # a field it never read
    assert part_key(Seat(), Profile()) == part_key(Seat(), Profile(sections={"fdm": {"nozzle": 0.6 * mm}}))


def test_fit_of_a_length_follows_the_active_profile_in_a_build():
    result = build(Seat(), Profile(fits=FITS))
    assert result.ok, str(result)
    assert measure(result, "seat.bore.wall.diameter")["value"]["value"] == pytest.approx(10 - 0.15)


def test_the_wheel_bores_follow_the_projects_fits_press(tmp_path):
    root = Path(shutil.copytree(WHEELSET, tmp_path / "wheelset", ignore=shutil.ignore_patterns(".aicad", "out")))
    default = build_file("parts/wheelset.py", root=root)
    assert measure(default, "wheelset.left_wheel.body.side[bore].diameter")["value"]["value"] == pytest.approx(
        24 - 0.1)
    toml = root / "project.toml"
    text = toml.read_text()
    assert 'press = "-0.1mm"' in text
    toml.write_text(text.replace('press = "-0.1mm"', 'press = "-0.2mm"'))
    tighter = build_file("parts/wheelset.py", root=root)
    assert tighter.ok, str(tighter)
    for wheel in ("left_wheel", "right_wheel"):
        got = measure(tighter, f"wheelset.{wheel}.body.side[bore].diameter")["value"]["value"]
        assert got == pytest.approx(23.8)
