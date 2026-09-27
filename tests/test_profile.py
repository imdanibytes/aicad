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


def test_bad_profile_error_carries_the_file_in_source_and_the_key_in_path(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[printer]\nmin_wall = "1.2"\n')
    err = exc.value
    assert err.path == "printer.min_wall"
    assert err.source == "project.toml"
    assert err.message == "expected a length like 1.2mm, got '1.2'"
    assert str(err) == "project.toml: printer.min_wall: expected a length like 1.2mm, got '1.2'"
    assert (err.to_dict()["path"], err.to_dict()["source"]) == ("printer.min_wall", "project.toml")


def test_unknown_section_carries_the_file_in_source_and_the_section_in_path(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, "[slicer]\nspeed = 1\n")
    assert (exc.value.path, exc.value.source) == ("slicer", "project.toml")
    assert str(exc.value) == "project.toml: slicer: unknown section"


# --- final review: malformed TOML, print_direction, [fits] keys ---------------------------------


def test_malformed_toml_is_bad_profile_with_line_and_column(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[printer]\nnozzle = "0.4mm"\nmin_wall = \n')
    err = exc.value
    assert err.code == "bad-profile"
    assert err.source == "project.toml:3"
    assert err.path is None
    assert err.message.startswith("invalid TOML at line 3, column 12: ")
    assert str(err) == f"project.toml:3: {err.message}"
    assert not isinstance(err, __import__("tomllib").TOMLDecodeError)


@pytest.mark.parametrize(
    "raw, message",
    [
        ("[0, 0, 0]", "expected a non-zero direction like [0, 0, 1], got [0, 0, 0]"),
        ("[0.0, 0, 0.0]", "expected a non-zero direction like [0, 0, 1], got [0.0, 0, 0.0]"),
        ('[0, 0, "1"]', "expected 3 numbers, got [0, 0, '1']"),
        ("[true, 0, 1]", "expected 3 numbers, got [True, 0, 1]"),
        ("[0, 1]", "expected 3 numbers, got 2"),
        ("1", "expected 3 numbers, got 1"),
    ],
)
def test_print_direction_is_validated(tmp_path, raw, message):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f"[printer]\nprint_direction = {raw}\n")
    assert exc.value.code == "bad-profile"
    assert (exc.value.path, exc.value.message) == ("printer.print_direction", message)


def test_unknown_fits_key_is_bad_profile_listing_the_valid_ones(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[fits]\nclearence = "0.3mm"\n')
    assert exc.value.code == "bad-profile"
    assert exc.value.path == "fits.clearence"
    assert exc.value.message == "unknown key (keys: clearance, close, press)"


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


@pytest.mark.parametrize("body, key", [("printer = 3\n", "printer"), ('fits = "x"\n', "fits")])
def test_a_section_that_is_not_a_table_is_bad_profile(tmp_path, body, key):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, body)
    assert (exc.value.code, exc.value.path) == ("bad-profile", key)
    assert exc.value.message.startswith("expected a table")


# --- material density (plan 1d Task 3: `mass()` in `measure`) ---------------------------------------------


def test_default_density_is_pla():
    from aicad.core.units import Quantity

    assert Profile().density == Quantity(1.24, "density")
    assert str(Profile().density) == "1.24g/cm³"


@pytest.mark.parametrize("raw, expected", [("1.24g/cm3", 1.24), ("2.7 g/cm3", 2.7), ("1.05g/cm³", 1.05)])
def test_material_density_from_toml(tmp_path, raw, expected):
    from aicad.core.units import Quantity

    path = tmp_path / "project.toml"
    path.write_text(f'[material]\ndensity = "{raw}"\n')
    assert load_profile(path).density == Quantity(expected, "density")


@pytest.mark.parametrize("raw, message", [
    ('"1.24"', "expected a density like 1.24g/cm3, got '1.24'"),
    ('"1.24mm"', "expected a density like 1.24g/cm3, got '1.24mm'"),
    ('"0g/cm3"', "must be > 0, got '0g/cm3'"),
    ("1.24", "expected a density like 1.24g/cm3, got 1.24"),
])
def test_bad_material_density_is_a_bad_profile(tmp_path, raw, message):
    path = tmp_path / "project.toml"
    path.write_text(f"[material]\ndensity = {raw}\n")
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == f"project.toml: material.density: {message}"


def test_unknown_material_key_is_a_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text('[material]\nname = "PLA"\n')
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert str(exc.value) == "project.toml: material.name: unknown key (keys: density)"
