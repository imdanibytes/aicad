"""The settings section of a kit (open core spec §4.4, `aicad.settings`, `aicad.settings_kits`): a kit declares its
`project.toml` sections as `Settings` classes on `Kit(settings=...)`; `load_profile` reads each with the one generic
reader, `Profile.settings(section)` gives it (its defaults where the file has none), `aicad help project` shows it, and a
section has one owner: a second kit taking one, or a kit taking the core's, is refused naming both."""
from dataclasses import dataclass
from typing import ClassVar

import pytest

from aicad import kit as registry
from aicad.core.units import Quantity, mm
from aicad.help_pages import project_text
from aicad.kit import Kit, KitError
from aicad.process import Process, processes
from aicad.profile import Profile, ProfileError, field_names, load_profile, not_checked, recording_reads, section_names
from aicad.settings import CORE, Settings, help_lines, keys, sections, setting

BUILT_IN = {"fdm": ("fdm", "sls"), "machining": ("cnc",), "cast": ("cast",), "mould": ("mould",), "sheet": ("sheet",),
            "cut": ("cut",), "sewn": ("sewn",), "wood": ("wood",), "framing": ("timber", "board")}


def _bad_glaze(value):
    return None if value in ("clear", "celadon") else f"glaze is \"clear\" or \"celadon\", got {value!r}"


@dataclass(frozen=True)
class KilnSettings(Settings):
    """A test kit's section, `[kiln_t1]`."""

    section: ClassVar[str] = "kiln_t1"
    old_names: ClassVar[tuple] = ("oven_t1",)
    help: ClassVar[str] = "the kiln, read on slip-cast parts\nits second line"

    largest: Quantity = setting(400 * mm, '"400mm"', "the kiln's largest piece", unit="length")
    glaze: str = setting("clear", '"clear"', "the glaze\nover two lines", check=_bad_glaze)
    cones: int = setting(6, "6", "the cone fired to", values=(4, 6, 10))

    def invalid(self):
        return ("largest", "the kiln holds at most 2m") if self.largest.value > 2000 else None


def _kit(*classes, name="pottery_t1", processes_=()):
    return Kit(name=name, module=f"tests.{name}", settings=classes, processes=processes_)


def _section(text: str, name: str) -> list:
    lines = text.splitlines()
    start = lines.index(next(line for line in lines if line.startswith(f"[{name}]")))
    end = next(i for i in range(start + 1, len(lines)) if not lines[i])
    return lines[start:end]


def test_each_built_in_section_is_its_kits_in_the_kits_order():
    owners = {c.section: k.name for k in registry.kits() for c in k.settings}
    assert owners == {s: kit for kit, ss in BUILT_IN.items() for s in ss}
    assert list(sections()) == [c.section for k in registry.kits() for c in k.settings]
    assert section_names() == ("project", "fdm", "printer", *[s for s in sections() if s != "fdm"], *CORE[1:])
    for kind, p in processes().items():
        assert p.settings is None or p.settings in [c.section for c in registry.KITS[_owner(kind)].settings], kind


def _owner(kind):
    return next(k.name for k in registry.kits() for p in k.processes if p.kind == kind)


def test_a_kits_section_is_read_given_shown_and_taken_out_again(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[kiln_t1]\nlargest = "300mm"\nglaze = "celadon"\n')
    with registry.registered(_kit(KilnSettings)):
        assert "kiln_t1" in sections() and "oven_t1" in section_names()
        got = load_profile(toml).settings("kiln_t1")
        assert (got.largest, got.glaze, got.cones) == (300 * mm, "celadon", 6)
        assert Profile().settings("kiln_t1") == KilnSettings()
        assert _section(project_text(), "kiln_t1") == [
            "[kiln_t1]  the kiln, read on slip-cast parts", "  its second line",
            '  largest = "400mm"  the kiln\'s largest piece', '  glaze = "clear"  the glaze', "    over two lines",
            "  cones = 6  the cone fired to"]
        assert {"kiln_t1.largest", "kiln_t1.glaze", "kiln_t1.cones"} <= set(field_names())
    assert "kiln_t1" not in sections() and "[kiln_t1]" not in project_text()
    with pytest.raises(ProfileError, match=r"unknown section \(sections: project, fdm, printer"):
        load_profile(toml)


@pytest.mark.parametrize("body, path, words", [
    ('[kiln_t1]\nsize = "3mm"\n', "kiln_t1.size", "unknown key (keys: largest, glaze, cones)"),
    ('[kiln_t1]\nlargest = "3"\n', "kiln_t1.largest", "expected a length like 3mm, got '3'"),
    ('[oven_t1]\nlargest = "3deg"\n', "oven_t1.largest", "expected a length like 3mm, got '3deg'"),
    ('[kiln_t1]\nglaze = "matt"\n', "kiln_t1.glaze", "glaze is \"clear\" or \"celadon\", got 'matt'"),
    ('[kiln_t1]\ncones = 5\n', "kiln_t1.cones", "expected one of 4, 6, 10, got int"),
    ('[oven_t1]\nlargest = "3m"\n', "oven_t1.largest", "the kiln holds at most 2m"),
    ('[kiln_t1]\n[oven_t1]\n', "oven_t1", "[oven_t1] is the old name of [kiln_t1]; keep one of them (use [kiln_t1])"),
])
def test_the_reader_refuses_naming_the_section_and_key(tmp_path, body, path, words):
    toml = tmp_path / "project.toml"
    toml.write_text(body)
    with registry.registered(_kit(KilnSettings)):
        with pytest.raises(ProfileError) as err:
            load_profile(toml)
    assert (err.value.code, err.value.path, err.value.message, err.value.source) == (
        "bad-profile", path, words, "project.toml")


def test_settings_made_in_code_are_checked_and_at_their_defaults_dropped():
    with registry.registered(_kit(KilnSettings)):
        with pytest.raises(ProfileError) as err:
            Profile(sections={"kiln_t1": {"glaze": "matt"}})
        assert err.value.path == "kiln_t1.glaze"
        with pytest.raises(ProfileError, match="unknown section"):
            Profile(sections={"kiln_t2": {}})
        assert Profile(sections={"kiln_t1": {"cones": 6}}) == Profile() and Profile().sections == {}
        own = Profile().with_settings("kiln_t1", glaze="celadon")
        assert own.settings("kiln_t1").glaze == "celadon" and own.with_settings("kiln_t1", glaze="clear") == Profile()


def test_a_settings_read_is_noted_as_its_section_and_key():
    profile = Profile(sections={"cnc": {"cutter": 6 * mm}})
    with recording_reads() as reads:
        profile.settings("cnc").cutter
        profile.settings("fdm").nozzle
        profile.process
    assert reads == {"cnc.cutter", "fdm.nozzle", "process"}
    with recording_reads() as reads:
        Profile(sections={"fdm": {"nozzle": 0.6 * mm, "layer_height": 0.3 * mm}})  # its own check reads nothing
    assert reads == set()


def test_only_the_fab_packs_settings_are_left_out_of_the_checks_keys():
    assert not_checked() == {"drawing_projection", "drawing_sheet", "drawing_formats", "cnc.tolerance"}


def test_a_section_another_kit_has_is_refused_naming_both():
    @dataclass(frozen=True)
    class Cnc(Settings):
        section: ClassVar[str] = "cnc"

    with pytest.raises(KitError, match=r"kit 'mill_t1' \(tests.mill_t1\): its settings section 'cnc' is the "
                                       r"machining kit's \(aicad.kits.machining\); a name has one kit") as err:
        registry.register(_kit(Cnc, name="mill_t1"))
    assert err.value.code == "bad-kit" and "mill_t1" not in registry.KITS


def test_an_old_name_another_kit_has_is_refused():
    @dataclass(frozen=True)
    class Printer(Settings):
        section: ClassVar[str] = "printer"

    with pytest.raises(KitError, match=r"its settings section 'printer' is the fdm kit's"):
        registry.register(_kit(Printer, name="printer_t1"))


@pytest.mark.parametrize("name", CORE)
def test_the_cores_sections_are_refused(name):
    cls = dataclass(frozen=True)(type("Core", (Settings,), {"section": name, "__annotations__": {}}))
    with pytest.raises(KitError, match=rf"its settings section '{name}' is the core's \(\[{name}\] in project.toml\)"):
        registry.register(_kit(cls, name="core_t1"))


@dataclass(frozen=True)
class _Bare(Settings):
    section: ClassVar[str] = "bare_t1"
    size: int = 3


@dataclass(frozen=True)
class _Upper(Settings):
    section: ClassVar[str] = "Kiln"


@pytest.mark.parametrize("fields, why", [
    ({"settings": [KilnSettings]}, "settings is a tuple of aicad.settings.Settings classes"),
    ({"settings": (Settings,)}, "settings is a tuple of aicad.settings.Settings classes"),
    ({"settings": (_Bare,)}, "settings _Bare: its field 'size' is declared with aicad.settings.setting"),
    ({"settings": (_Upper,)}, "settings _Upper: section is a lower-case name"),
    ({"settings": (KilnSettings, KilnSettings)}, "its settings section 'kiln_t1' is declared twice"),
    ({"processes": (Process("slipcast", "x", "slip"),)},
     "its process 'slipcast' names the settings section 'slip', which the kit does not declare"),
])
def test_a_malformed_settings_section_is_refused(fields, why):
    with pytest.raises(KitError, match=why.replace("(", r"\(").replace(")", r"\)")):
        Kit(name="bad_t1", module="tests.bad_t1", **fields)


def test_each_built_in_class_declares_help_for_every_key():
    for cls in sections().values():
        lines = help_lines(cls)
        assert lines[0].startswith(f"[{cls.section}]  ") and all(len(line) <= 125 for line in lines), cls.section
        for key in keys(cls):
            assert any(line.startswith(f"  {key} = ") for line in lines), (cls.section, key)


def test_the_kits_tables_kept_one():
    from aicad.kits.cut import cut_rules, cut_settings

    assert cut_settings.METHODS == cut_rules.METHODS


def test_a_process_gives_its_gear_backlash():
    from aicad.profile import gear_backlash_for

    assert processes()["cnc"].gear_backlash == 0.05 * mm
    assert gear_backlash_for(Profile(process="cnc")) == 0.05 * mm and gear_backlash_for(Profile()) == 0.1 * mm
    with pytest.raises(KitError, match="gear_backlash is a length of 0mm or more, or None"):
        Kit(name="bad_t1", module="tests.bad_t1", processes=(Process("slipcast", "x", None, gear_backlash=0.1),))
