"""What a part is sliced with (`printer_profiles`): a printer's own profiles, or a configuration beside the project, under aicad's
`[fdm]` and `[sla]`; and each that would print another part than the checks read is refused."""
import textwrap
from dataclasses import replace

import pytest

from aicad import mm
from aicad.core.graph import ModelError
from aicad.kits.slicing import printer_profiles
from aicad.kits.slicing.printer_profiles import Profiles, filament_config, resin_config
from aicad.kits.slicing.slicing_settings import SlicingSettings
from aicad.profile import Profile
from aicad.run_context import verdict_reads

BUNDLE = """
    [vendor]
    name = Maker
    # a note = nothing

    [print:*common*]
    perimeters = 2
    fill_density = 15%
    layer_height = 0.3

    [print:0.20mm]
    inherits = *common*
    layer_height = 0.2

    [filament:Generic PETG]
    filament_type = PETG
    filament_diameter = 1.75
    post_process = rm -rf /

    [filament:Generic PLA]
    inherits = Generic PETG
    filament_type = PLA

    [printer:*base*]
    bed_shape = 0x0,250x0,250x210,0x210
    max_print_height = 220
    default_print_profile = 0.20mm
    default_filament_profile = "Generic PLA"

    [printer:Maker One]
    inherits = *base*
    nozzle_diameter = 0.4
    post_process = rm -rf /

    [printer:Maker Resin]
    printer_technology = SLA
    bed_shape = 1x2,121x2,121x70,1x70
    max_print_height = 150
    default_sla_print_profile = 0.05 Normal
    default_sla_material_profile = Grey

    [sla_print:0.05 Normal]
    layer_height = 0.05

    [sla_material:Grey]
    exposure_time = 8
    initial_exposure_time = 40

    [sla_material:Unsaid]
    exposure_time = 8
"""


@pytest.fixture(autouse=True)
def bundle(tmp_path, monkeypatch):
    (tmp_path / "Maker.ini").write_text(textwrap.dedent(BUNDLE))
    monkeypatch.setattr(printer_profiles, "profiles_of", lambda program, made=Profiles(tmp_path): made)


def filament(material="pla", folder=None, fdm=(), **asked):
    return filament_config(SlicingSettings(**asked), replace(Profile().settings("fdm"), **dict(fdm)), material, 1.24, folder, "")


def resin(layer=0.05 * mm, **asked):
    return resin_config(SlicingSettings(**asked), replace(Profile().settings("sla"), layer_height=layer), 1.1, None, "")


def test_a_printer_s_profiles_lie_under_aicad_s_own_settings():
    config = filament(printer="Maker One", fdm={"walls": 4, "infill": 0.4})
    assert config.keys["perimeters"] == "4" and config.keys["fill_density"] == "40%"  # what the strength checks count on
    assert config.keys["filament_type"] == "PLA" and config.keys["filament_diameter"] == "1.75"  # its own, and what that inherits
    assert config.bed == ((0, 0), (250, 210)) and config.height == 220 and config.middle == (125, 105)
    assert "inherits" not in config.keys and config.named == "Maker One"


def test_a_program_a_profile_names_is_never_run():
    assert filament(printer="Maker One").keys["post_process"] == ""


def test_with_no_printer_named_it_is_a_plain_one_of_the_settings_size():
    config = filament()
    assert config.named == "" and config.height > 100
    assert resin().keys["printer_technology"] == "SLA" and resin().named == ""


@pytest.mark.parametrize("asked, words", [
    ({"printer": "Maker On"}, "no printer profile 'Maker On': 'Maker One'"),
    ({"printer": "Maker One", "material": "petg"}, "the part is petg.*is PLA.*'Generic PETG'"),
    ({"printer": "Maker One", "fdm": {"nozzle": 0.6 * mm}}, "has a 0.4mm nozzle and .fdm. nozzle is 0.6"),
    ({"printer": "Maker Resin"}, "is a resin printer: it goes in .slicing. resin_printer"),
    ({"printer": "gone.ini"}, "'gone.ini'.*export it"),
    ({"printer": "Maker One", "print_profile": "0.1mm"}, "no print profile '0.1mm' among Maker's"),
])
def test_what_is_not_the_part_s_is_refused(asked, words, tmp_path):
    with pytest.raises(ModelError, match=words) as err:
        filament(folder=tmp_path, **asked)
    assert err.value.code == "bad-profile"


def test_a_resin_exposed_for_another_layer_is_refused():
    assert resin(resin_printer="Maker Resin").middle == (61, 36)
    with pytest.raises(ModelError, match="set for layers of 0.05mm and .sla. layer_height is 0.1"):
        resin(0.1 * mm, resin_printer="Maker Resin")


def test_a_resin_whose_exposure_is_not_said_is_refused():
    """The program would take its own printer's, and a print would be torn off or cooked."""
    with pytest.raises(ModelError, match="how long this resin is exposed: give it exposure_time and initial_exposure_time"):
        resin(resin_printer="Maker Resin", resin="Unsaid")


def test_a_configuration_exported_beside_the_project_is_read_and_noted(tmp_path):
    (tmp_path / "mine.ini").write_text("# exported\nbed_shape = 0x0,100x0,100x90,0x90\nmax_print_height = 80\nnozzle_diameter = 0.4\n"
                                       "filament_type = PLA\npost_process = x\n")
    token = verdict_reads.set([])
    try:
        config = filament(folder=tmp_path, printer="mine.ini")
        assert [r[1] for r in verdict_reads.get()] == [str(tmp_path / "mine.ini")]  # a kept result holds only while it is the same
    finally:
        verdict_reads.reset(token)
    assert config.bed == ((0, 0), (100, 90)) and config.keys["post_process"] == ""
