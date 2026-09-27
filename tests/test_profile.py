"""Printer profile: defaults, TOML loading, and walking up to find `project.toml`.

Pure Python: `aicad.profile` must not import OCP or `aicad.kernel`."""
import re

import pytest

from aicad.core.units import cm, deg, mm
from aicad.errors import AicadError
from aicad.profile import Profile, find_profile, load_profile


def test_defaults_suit_a_generic_0_4mm_fdm_printer():
    profile = Profile()
    assert profile.nozzle == 0.4 * mm
    assert profile.layer_height == 0.2 * mm
    assert profile.min_wall == 0.8 * mm
    assert profile.max_overhang == 45 * deg
    assert profile.print_direction == (0, 0, 1)
    assert profile.build_volume == (220 * mm, 220 * mm, 250 * mm)
    assert profile.fits == {"clearance": 0.3 * mm, "close": 0.15 * mm, "press": -0.1 * mm}


def test_profile_is_frozen():
    profile = Profile()
    with pytest.raises(Exception):
        profile.nozzle = 1 * mm


def test_load_profile_with_none_path_returns_defaults():
    assert load_profile(None) == Profile()


def test_load_profile_with_missing_file_returns_defaults(tmp_path):
    assert load_profile(tmp_path / "no-such-project.toml") == Profile()


def test_full_toml_round_trip(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        nozzle = "0.6mm"
        layer_height = "0.3mm"
        min_wall = "1.2mm"
        max_overhang = "50deg"
        print_direction = [0, 0, 1]
        build_volume = ["256mm", "256mm", "256mm"]

        [fits]
        clearance = "0.25mm"
        close = "0.1mm"
        press = "-0.05mm"
        """
    )
    profile = load_profile(path)
    assert profile == Profile(
        nozzle=0.6 * mm,
        layer_height=0.3 * mm,
        min_wall=1.2 * mm,
        max_overhang=50 * deg,
        print_direction=(0, 0, 1),
        build_volume=(256 * mm, 256 * mm, 256 * mm),
        fits={"clearance": 0.25 * mm, "close": 0.1 * mm, "press": -0.05 * mm},
    )


def test_partial_file_keeps_other_defaults(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        nozzle = "0.6mm"
        """
    )
    profile = load_profile(path)
    assert profile.nozzle == 0.6 * mm
    assert profile.layer_height == Profile().layer_height
    assert profile.min_wall == Profile().min_wall
    assert profile.max_overhang == Profile().max_overhang
    assert profile.build_volume == Profile().build_volume
    assert profile.fits == Profile().fits


def test_cm_and_in_units_are_accepted(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        min_wall = "0.1cm"
        [fits]
        clearance = "0.01in"
        """
    )
    profile = load_profile(path)
    assert profile.min_wall == 1 * mm
    assert profile.min_wall == 0.1 * cm
    assert profile.fits["clearance"] == pytest.approx((0.01 * 25.4) * mm)


def test_bad_unit_string_raises_bad_profile_with_exact_message(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        min_wall = "1.2"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.min_wall: expected a length like 1.2mm, got '1.2'"


def test_unknown_unit_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        min_wall = "1.2parsecs"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.min_wall: expected a length like 1.2mm, got '1.2parsecs'"


def test_wrong_dimension_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        max_overhang = "50mm"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.max_overhang: expected an angle like 50deg, got '50mm'"


def test_unknown_key_in_printer_section_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        nozle = "0.6mm"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.nozle: unknown key"


def test_unknown_section_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [nozzle_settings]
        foo = "bar"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: nozzle_settings: unknown section"


def test_build_volume_wrong_dimension_count_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        build_volume = ["220mm", "220mm"]
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.build_volume: expected 3 lengths, got 2"


def test_print_direction_wrong_dimension_count_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [printer]
        print_direction = [0, 0]
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: printer.print_direction: expected 3 numbers, got 2"


def test_find_profile_from_nested_directory_walks_up(tmp_path):
    root = tmp_path / "project"
    (root / "project.toml").parent.mkdir(parents=True, exist_ok=True)
    (root / "project.toml").write_text(
        """
        [printer]
        nozzle = "0.6mm"
        """
    )
    nested = root / "a" / "b" / "c"
    nested.mkdir(parents=True)
    profile = find_profile(nested)
    assert profile.nozzle == 0.6 * mm
    assert profile.min_wall == Profile().min_wall


def test_find_profile_with_no_project_toml_anywhere_returns_defaults(tmp_path):
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_profile(nested) == Profile()


def _load(tmp_path, body: str):
    path = tmp_path / "project.toml"
    path.write_text(body)
    return load_profile(path)


def test_bad_profile_error_carries_file_and_key_in_path(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[printer]\nmin_wall = "1.2"\n')
    err = exc.value
    assert err.path == "project.toml: printer.min_wall"
    assert err.message == "expected a length like 1.2mm, got '1.2'"
    assert str(err) == "project.toml: printer.min_wall: expected a length like 1.2mm, got '1.2'"
    assert err.to_dict()["path"] == "project.toml: printer.min_wall"


def test_unknown_section_carries_file_and_section_in_path(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, "[slicer]\nspeed = 1\n")
    assert exc.value.path == "project.toml: slicer"
    assert str(exc.value) == "project.toml: slicer: unknown section"


@pytest.mark.parametrize(
    "raw, want",
    [("1.2 mm", 1.2 * mm), ("1e-1mm", 0.1 * mm), ("1.5E+1 mm", 15 * mm), (" 0.12cm ", 1.2 * mm), (".8mm", 0.8 * mm)],
)
def test_values_may_have_a_space_or_scientific_notation(tmp_path, raw, want):
    assert _load(tmp_path, f'[printer]\nmin_wall = "{raw}"\n').min_wall == pytest.approx(want)


@pytest.mark.parametrize(
    "raw, example",
    [("1e-1parsecs", "1e-1mm"), ("2.5.1mm", "1.2mm"), ("12 furlongs", "12mm"), ("abc", "1.2mm")],
)
def test_unparseable_value_is_echoed_whole(tmp_path, raw, example):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f'[printer]\nmin_wall = "{raw}"\n')
    assert exc.value.message == f"expected a length like {example}, got {raw!r}"
