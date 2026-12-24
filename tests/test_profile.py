"""Project profile: process, defaults, TOML loading, and walking up to find `project.toml`.

Pure Python: `aicad.profile` must not import OCP or `aicad.kernel`."""

import pytest

from aicad.core.units import Quantity, cm, deg, mm
from aicad.errors import AicadError
from aicad.materials import Material, Value, project_source
from aicad.profile import Profile, find_profile, load_profile
from aicad.process import process_kinds
from aicad.settings import ProfileError, section_names


def test_defaults_suit_a_generic_0_4mm_fdm_printer():
    profile = Profile()
    assert profile.settings("fdm").nozzle == 0.4 * mm
    assert profile.settings("fdm").layer_height == 0.2 * mm
    assert profile.settings("fdm").min_wall == 0.8 * mm
    assert profile.settings("fdm").max_overhang == 45 * deg
    assert profile.settings("fdm").print_direction == (0, 0, 1)
    assert profile.settings("fdm").build_volume == (220 * mm, 220 * mm, 250 * mm)
    assert profile.fits == {"clearance": 0.3 * mm, "close": 0.15 * mm, "press": -0.1 * mm}


def test_profile_is_frozen():
    profile = Profile()
    with pytest.raises(Exception):
        profile.process = "cnc"
    with pytest.raises(Exception):
        profile.settings("fdm").nozzle = 1 * mm


def test_load_profile_with_none_path_returns_defaults():
    assert load_profile(None) == Profile()


def test_load_profile_with_missing_file_returns_defaults(tmp_path):
    assert load_profile(tmp_path / "no-such-project.toml") == Profile()


def test_full_toml_round_trip(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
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
    assert profile == Profile(fits={"clearance": 0.25 * mm, "close": 0.1 * mm, "press": -0.05 * mm}, process="fdm",
                              sections={"fdm": {"nozzle": 0.6 * mm, "layer_height": 0.3 * mm, "min_wall": 1.2 * mm,
                                                "max_overhang": 50 * deg, "print_direction": (0, 0, 1),
                                                "build_volume": (256 * mm, 256 * mm, 256 * mm)}})


def test_partial_file_keeps_other_defaults(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        nozzle = "0.6mm"
        """
    )
    profile = load_profile(path)
    assert profile.settings("fdm").nozzle == 0.6 * mm
    assert profile.settings("fdm").layer_height == Profile().settings("fdm").layer_height
    assert profile.settings("fdm").min_wall == Profile().settings("fdm").min_wall
    assert profile.settings("fdm").max_overhang == Profile().settings("fdm").max_overhang
    assert profile.settings("fdm").build_volume == Profile().settings("fdm").build_volume
    assert profile.fits == Profile().fits


def test_cm_and_in_units_are_accepted(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        min_wall = "0.1cm"
        [fits]
        clearance = "0.01in"
        """
    )
    profile = load_profile(path)
    assert profile.settings("fdm").min_wall == 1 * mm
    assert profile.settings("fdm").min_wall == 0.1 * cm
    assert profile.fits["clearance"] == pytest.approx((0.01 * 25.4) * mm)


def test_bad_unit_string_raises_bad_profile_with_exact_message(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        min_wall = "1.2"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.min_wall: expected a length like 1.2mm, got '1.2'"


def test_unknown_unit_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        min_wall = "1.2parsecs"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.min_wall: expected a length like 1.2mm, got '1.2parsecs'"


def test_wrong_dimension_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        max_overhang = "50mm"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.max_overhang: expected an angle like 50deg, got '50mm'"


def test_unknown_key_in_fdm_section_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        nozle = "0.6mm"
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.nozle: unknown key"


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
    assert str(exc.value) == (
        "project.toml: nozzle_settings: unknown section "
        f"(sections: {', '.join(section_names())})"  # the registry's (open core O6)
    )


def test_build_volume_wrong_dimension_count_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        build_volume = ["220mm", "220mm"]
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.build_volume: expected 3 lengths, got 2"


def test_print_direction_wrong_dimension_count_raises_bad_profile(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text(
        """
        [fdm]
        print_direction = [0, 0]
        """
    )
    with pytest.raises(AicadError) as exc:
        load_profile(path)
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == "project.toml: fdm.print_direction: expected 3 numbers, got 2"


def test_find_profile_from_nested_directory_walks_up(tmp_path):
    root = tmp_path / "project"
    (root / "project.toml").parent.mkdir(parents=True, exist_ok=True)
    (root / "project.toml").write_text(
        """
        [fdm]
        nozzle = "0.6mm"
        """
    )
    nested = root / "a" / "b" / "c"
    nested.mkdir(parents=True)
    profile = find_profile(nested)
    assert profile.settings("fdm").nozzle == 0.6 * mm
    assert profile.settings("fdm").min_wall == Profile().settings("fdm").min_wall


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
        _load(tmp_path, '[fdm]\nmin_wall = "1.2"\n')
    err = exc.value
    assert err.path == "fdm.min_wall"
    assert err.source == "project.toml"
    assert err.message == "expected a length like 1.2mm, got '1.2'"
    assert str(err) == "project.toml: fdm.min_wall: expected a length like 1.2mm, got '1.2'"
    assert (err.to_dict()["path"], err.to_dict()["source"]) == ("fdm.min_wall", "project.toml")


def test_unknown_section_carries_the_file_in_source_and_the_section_in_path(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, "[slicer]\nspeed = 1\n")
    assert (exc.value.path, exc.value.source) == ("slicer", "project.toml")
    assert str(exc.value).startswith("project.toml: slicer: unknown section (sections: project, fdm, ")


# --- final review: malformed TOML, print_direction, [fits] keys ---------------------------------


def test_malformed_toml_is_bad_profile_with_line_and_column(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[fdm]\nnozzle = "0.4mm"\nmin_wall = \n')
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
        _load(tmp_path, f"[fdm]\nprint_direction = {raw}\n")
    assert exc.value.code == "bad-profile"
    assert (exc.value.path, exc.value.message) == ("fdm.print_direction", message)


def test_unknown_fits_key_is_bad_profile_listing_the_valid_ones(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[fits]\nclearence = "0.3mm"\n')
    assert exc.value.code == "bad-profile"
    assert exc.value.path == "fits.clearence"
    assert exc.value.message == "unknown key (keys: clearance, close, gear_backlash, hole, nut, press, thread)"


@pytest.mark.parametrize(
    "raw, want",
    [("1.2 mm", 1.2 * mm), ("1e-1mm", 0.1 * mm), ("1.5E+1 mm", 15 * mm), (" 0.12cm ", 1.2 * mm), (".8mm", 0.8 * mm)],
)
def test_values_may_have_a_space_or_scientific_notation(tmp_path, raw, want):
    assert _load(tmp_path, f'[fdm]\nmin_wall = "{raw}"\n').settings("fdm").min_wall == pytest.approx(want)


@pytest.mark.parametrize(
    "raw, example",
    [("1e-1parsecs", "1e-1mm"), ("2.5.1mm", "1.2mm"), ("12 furlongs", "12mm"), ("abc", "1.2mm")],
)
def test_unparseable_value_is_echoed_whole(tmp_path, raw, example):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f'[fdm]\nmin_wall = "{raw}"\n')
    assert exc.value.message == f"expected a length like {example}, got {raw!r}"


@pytest.mark.parametrize("body, key", [("fdm = 3\n", "fdm"), ('fits = "x"\n', "fits")])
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


# --- [project]: the default process and material; [fdm], [materials.*] ----------------------


def test_the_built_in_processes_are_registered():
    from aicad.process import processes

    # the built-in kits' processes at O3; a kit adds its own (open core O6: not a closed set)
    assert set(processes()) >= {"fdm", "sls", "cnc", "cast", "mould", "turn", "gear", "tube", "sheet", "cut", "timber", "wood", "wound", "board", "sewn", "none"}
    assert processes()["fdm"].settings == "fdm"
    # hole-edge: every process (a hole breaking out of its body's edge)
    assert processes()["fdm"].lints == ("thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge")
    assert processes()["sls"].lints == processes()["none"].lints == ("hole-edge",)
    # R2 Tasks 10 and 11: the CNC lints from features, then from the B-rep
    assert processes()["cnc"].lints == ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
                                      "cnc-hole-entry", "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall",
                                      "cnc-tall-wall", "cnc-undercut", "cnc-setups", "cnc-size", "cnc-stock",
                                      "cnc-acute-edge", "hole-edge")
    # the PC case: the sheet lints, read off the flat pattern
    assert processes()["sheet"].lints == ("sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length",
                                        "sheet-hole-bend", "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre",
                                        "sheet-blank", "sheet-clinch", "sheet-corner", "sheet-hem", "sheet-form",
                                        "sheet-bend-order", "sheet-brake-force", "hole-edge")
    # the garden shed: the timber lints, read off each framing member
    assert processes()["timber"].lints == ("timber-stock", "timber-length", "hole-edge")
    # the shed's sheet goods: the board lints, read off each sheet
    assert processes()["board"].lints == ("board-stock", "board-size", "hole-edge")


def test_default_profile_declares_no_process_and_no_material():
    assert Profile().process == "none"
    assert Profile().material is None
    assert Profile().materials == {}


def test_no_project_toml_means_no_process(tmp_path):
    assert load_profile(None).process == "none"
    assert load_profile(tmp_path / "project.toml").process == "none"
    assert find_profile(tmp_path).process == "none"


def test_a_file_without_an_fdm_section_or_a_project_process_means_no_process(tmp_path):
    assert _load(tmp_path, '[material]\ndensity = "0.6g/cm3"\n').process == "none"
    assert _load(tmp_path, "").process == "none"


def test_an_fdm_section_alone_means_fdm(tmp_path):
    assert _load(tmp_path, '[fdm]\nmin_wall = "1.2mm"\n').process == "fdm"


def test_printer_is_no_section(tmp_path):
    """`[printer]`, the FDM section's name before processes existed, is no name of it: one name a section."""
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[printer]\nmin_wall = "1.2mm"\n')
    assert (exc.value.code, exc.value.path) == ("bad-profile", "printer")
    assert exc.value.message.startswith("unknown section (sections: project, fdm, sls, ")


@pytest.mark.parametrize("kind", ["fdm", "sls", "cnc", "none"])
def test_the_project_process_is_read(tmp_path, kind):
    assert _load(tmp_path, f'[project]\nprocess = "{kind}"\n').process == kind


def test_an_explicit_process_wins_over_an_fdm_section(tmp_path):
    profile = _load(tmp_path, '[project]\nprocess = "none"\n\n[fdm]\nmin_wall = "1.2mm"\n')
    assert profile.process == "none"
    assert profile.settings("fdm").min_wall == 1.2 * mm  # kept, for the parts that are fdm


def test_fdm_is_the_printers_section(tmp_path):
    profile = _load(tmp_path, '[fdm]\nmin_wall = "1.2mm"\nbuild_volume = ["300mm", "300mm", "300mm"]\n')
    assert profile.settings("fdm").min_wall == 1.2 * mm
    assert profile.settings("fdm").build_volume == (300 * mm, 300 * mm, 300 * mm)


def test_fdm_errors_name_the_fdm_section(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[fdm]\nnozle = "0.4mm"\n')
    assert str(exc.value) == "project.toml: fdm.nozle: unknown key"


@pytest.mark.parametrize("section", ["sls", "cnc"])
def test_sls_and_cnc_sections_may_be_empty_but_have_no_keys_yet(tmp_path, section):
    assert _load(tmp_path, f"[{section}]\n").process == "none"
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f'[{section}]\ntool = "3mm"\n')
    assert (exc.value.code, exc.value.path) == ("bad-profile", f"{section}.tool")


@pytest.mark.parametrize("raw", ['"laser"', '"FDM"', '""', "3", '["fdm"]'])
def test_an_unknown_project_process_is_bad_profile_listing_the_kinds(tmp_path, raw):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f"[project]\nprocess = {raw}\n")
    assert (exc.value.code, exc.value.path) == ("bad-profile", "project.process")
    assert str(exc.value) == f"project.toml: project.process: unknown process {eval(raw)!r} (kinds: {process_kinds()})"


def test_an_unknown_project_key_is_bad_profile(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[project]\nprocess = "fdm"\nkind = "fdm"\n')
    assert str(exc.value) == "project.toml: project.kind: unknown key (keys: process, material, kits)"


def test_the_project_material_may_be_built_in_or_defined(tmp_path):
    assert _load(tmp_path, '[project]\nmaterial = "pine"\n').material == "pine"
    profile = _load(tmp_path, '[project]\nmaterial = "walnut"\n\n[materials.walnut]\ndensity = "0.65g/cm3"\n')
    assert profile.material == "walnut"
    assert profile.materials == {"walnut": Material("walnut", "project", values={
        "density": Value(0.65, "g/cm³", project_source("walnut", "density"))})}


def test_a_project_material_overrides_a_built_in_one(tmp_path):
    from aicad.process import material_density

    profile = _load(tmp_path, '[materials.pine]\ndensity = "0.45g/cm3"\n')
    assert material_density("pine", profile) == Quantity(0.45, "density")
    assert material_density("pine", Profile()) == Quantity(0.55, "density")


def test_an_unknown_project_material_is_bad_profile(tmp_path):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, '[project]\nmaterial = "unobtainium"\n')
    assert (exc.value.code, exc.value.path) == ("bad-profile", "project.material")
    assert "unknown material 'unobtainium' (materials: abs, alsn20, aluminium_2219, aluminium_6061," in exc.value.message


@pytest.mark.parametrize("body, key, message", [
    ('[materials.oak]\ncolour = "brown"\n', "materials.oak.colour", "unknown key (keys: extends, then the declared "
                                                                     "properties: "),
    ("[materials.oak]\n", "materials.oak", 'missing density, like density = "1.2g/cm3" (or extends = "<a material>", '
                                          'whose density it takes)'),
    ('[materials.oak]\ndensity = "0.7"\n', "materials.oak.density", "expected a density like 1.24g/cm3, got '0.7'"),
    ('[materials]\noak = "0.7g/cm3"\n', "materials.oak", None),
])
def test_bad_material_entries_are_bad_profile(tmp_path, body, key, message):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, body)
    assert (exc.value.code, exc.value.path) == ("bad-profile", key)
    if message is not None and message.endswith(": "):  # then every declared property, in the registry's order
        from aicad.materials import properties

        assert exc.value.message == message + ", ".join(properties()) + ")"
        assert "density, modulus" in exc.value.message and "conductivity" in exc.value.message
    elif message is not None:
        assert exc.value.message == message


def test_profile_rejects_an_unknown_process_or_material():
    with pytest.raises(AicadError) as exc:
        Profile(process="laser")
    assert exc.value.code == "bad-profile"
    with pytest.raises(AicadError) as exc:
        Profile(material="unobtainium")
    assert exc.value.code == "bad-profile"
    assert Profile(material="oak", materials={}).material == "oak"


@pytest.mark.parametrize("body, message", [
    ('layer_height = "0mm"', "must be > 0 and at most the nozzle (0.4mm), got 0mm"),
    ('layer_height = "-0.1mm"', "must be > 0 and at most the nozzle (0.4mm), got -0.1mm"),
    ('layer_height = "0.5mm"', "must be > 0 and at most the nozzle (0.4mm), got 0.5mm"),
    ('nozzle = "0.15mm"', "must be > 0 and at most the nozzle (0.15mm), got 0.2mm"),
])
def test_a_layer_height_must_be_positive_and_at_most_the_nozzle(tmp_path, body, message):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f"[fdm]\n{body}\n")
    assert exc.value.code == "bad-profile"
    assert str(exc.value) == f"project.toml: fdm.layer_height: {message}"


def test_a_layer_height_up_to_the_nozzle_is_accepted(tmp_path):
    profile = _load(tmp_path, '[fdm]\nnozzle = "0.6mm"\nlayer_height = "0.6mm"\n')
    assert profile.settings("fdm").layer_height == 0.6 * mm
    with pytest.raises(AicadError) as exc:
        Profile(sections={"fdm": {"layer_height": 0 * mm}})
    assert (exc.value.code, exc.value.path) == ("bad-profile", "fdm.layer_height")


def test_gear_backlash_defaults_by_process_and_reads_from_fits(tmp_path):
    from aicad.profile import gear_backlash_for

    assert gear_backlash_for(Profile()) == 0.1 * mm
    assert gear_backlash_for(Profile(process="fdm")) == 0.1 * mm
    assert gear_backlash_for(Profile(process="cnc")) == 0.05 * mm
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\ngear_backlash = "0.15mm"\n')
    p = load_profile(tmp_path / "project.toml")
    assert p.gear_backlash == 0.15 * mm and gear_backlash_for(p) == 0.15 * mm
    assert "gear_backlash" not in p.fits  # the fits are fit() modes


def test_a_negative_gear_backlash_is_bad_profile(tmp_path):
    (tmp_path / "project.toml").write_text('[fits]\ngear_backlash = "-0.1mm"\n')
    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert exc.value.path == "fits.gear_backlash"


def test_a_profile_refuses_a_gear_backlash_that_is_negative_or_not_a_length():
    for bad in (-0.1 * mm, 0.1):
        with pytest.raises(ProfileError) as exc:
            Profile(gear_backlash=bad)
        assert exc.value.path == "fits.gear_backlash"
    assert Profile(gear_backlash=0 * mm).gear_backlash == 0 * mm


def test_the_drawing_section(tmp_path):
    """M9c: `[drawing]` projection, sheet and formats, read as written; absent, first angle and no defaults."""
    p = _load(tmp_path, '[drawing]\nprojection = "third"\nsheet = "A2"\nformats = ["svg", "dxf"]\n')
    assert (p.drawing_projection, p.drawing_sheet, p.drawing_formats) == ("third", "A2", ("svg", "dxf"))
    p = _load(tmp_path, "[drawing]\n")
    assert (p.drawing_projection, p.drawing_sheet, p.drawing_formats) == ("first", None, None)


def test_the_drawing_values_read_in_any_case(tmp_path):
    """M9 fix batch 7: `"Third"`, `"a3"` and `["SVG", "Dxf"]` read as `third`, `A3` and `("svg", "dxf")`."""
    p = _load(tmp_path, '[drawing]\nprojection = "Third"\nsheet = "a3"\nformats = ["SVG", " Dxf"]\n')
    assert (p.drawing_projection, p.drawing_sheet, p.drawing_formats) == ("third", "A3", ("svg", "dxf"))


@pytest.mark.parametrize("line, key, says", [
    ('projection = "second"', "projection", 'projection is "first"'),
    ("projection = 3", "projection", 'or "third", got 3'),
    ('sheet = "A5"', "sheet", "sheet is one of A4, A3, A2, A1, A0"),
    ('formats = ["svg", "jpg"]', "formats", "formats is a list of svg, pdf, png, dxf"),
    ("formats = []", "formats", "formats is a list"),
    ('formats = "svg"', "formats", "formats is a list"),
    ('formats = ["pdf", "pdf"]', "formats", "each once"),
    ('scale = "1:2"', "scale", "unknown key (keys: projection, sheet, formats)"),
])
def test_a_bad_drawing_value_is_bad_profile(tmp_path, line, key, says):
    with pytest.raises(AicadError) as exc:
        _load(tmp_path, f"[drawing]\n{line}\n")
    assert (exc.value.code, exc.value.path) == ("bad-profile", f"drawing.{key}")
    assert says in exc.value.message
