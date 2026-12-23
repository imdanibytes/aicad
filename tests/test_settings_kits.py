"""The settings section of a kit (open core spec §4.4, `aicad.settings`, `aicad.kit.settings_section`): a kit declares its
`project.toml` sections as `Settings` classes on `Kit(settings=...)`; `load_profile` reads each with the one generic
reader, `Profile.settings(section)` gives it (its defaults where the file has none), `aicad help project` shows it, and a
section has one owner: a second kit taking one, or a kit taking the core's, is refused naming both."""
from dataclasses import dataclass
from typing import ClassVar

import pytest

from aicad import kit as registry
from aicad.core.units import Quantity, mm
from aicad.help.pages import project_text
from aicad.kit import Kit, KitError
from aicad.process import Process, processes
from aicad.profile import Profile, field_names, load_profile, not_checked, recording_reads
from aicad.settings import CORE, ProfileError, Settings, defaults, help_lines, keys, section_names, sections, setting

# the sections the built-in kits had at O3 and their owners: a kit added since is checked by the registry's own rules
# (one owner per section), not listed here (open core O6)
BUILT_IN = {"fdm": ("fdm", "sls"), "machining": ("cnc",), "cast": ("cast",), "mould": ("mould",), "sheet": ("sheet",),
            "cut": ("cut",), "sewn": ("sewn",), "wood": ("wood",), "framing": ("timber", "board")}


def _bad_glaze(value):
    return None if value in ("clear", "celadon") else f"glaze is \"clear\" or \"celadon\", got {value!r}"


@dataclass(frozen=True)
class KilnSettings(Settings):
    """A test kit's section, `[kiln_t1]`."""

    section: ClassVar[str] = "kiln_t1"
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
    owners = {c.section: k.name for k in registry.every_kit() for c in k.settings}
    assert {s: kit for kit, ss in BUILT_IN.items() for s in ss}.items() <= owners.items()
    every = [c.section for k in registry.every_kit() for c in k.settings]
    assert len(every) == len(set(every))  # one owner each
    assert list(sections()) == [c.section for k in registry.every_kit() for c in k.settings]
    assert section_names() == ("project", *sections(), *CORE[1:])
    for kind, p in processes().items():
        assert p.settings is None or p.settings in [c.section for c in registry.KITS[_owner(kind)].settings], kind


def _owner(kind):
    return next(k.name for k in registry.every_kit() for p in k.processes if p.kind == kind)


def test_a_kits_section_is_read_given_shown_and_taken_out_again(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[kiln_t1]\nlargest = "300mm"\nglaze = "celadon"\n')
    with registry.registered(_kit(KilnSettings)):
        assert "kiln_t1" in sections() and "kiln_t1" in section_names()
        got = load_profile(toml).settings("kiln_t1")
        assert (got.largest, got.glaze, got.cones) == (300 * mm, "celadon", 6)
        assert Profile().settings("kiln_t1") == KilnSettings()
        assert _section(project_text(), "kiln_t1") == [
            "[kiln_t1]  the kiln, read on slip-cast parts", "  its second line",
            '  largest = "400mm"  the kiln\'s largest piece', '  glaze = "clear"  the glaze', "    over two lines",
            "  cones = 6  the cone fired to"]
        assert {"kiln_t1.largest", "kiln_t1.glaze", "kiln_t1.cones"} <= set(field_names())
    assert "kiln_t1" not in sections() and "[kiln_t1]" not in project_text()
    with pytest.raises(ProfileError, match=r"unknown section \(sections: project, fdm, sls"):
        load_profile(toml)


@pytest.mark.parametrize("body, path, words", [
    ('[kiln_t1]\nsize = "3mm"\n', "kiln_t1.size", "unknown key (keys: largest, glaze, cones)"),
    ('[kiln_t1]\nlargest = "3"\n', "kiln_t1.largest", "expected a length like 3mm, got '3'"),
    ('[kiln_t1]\nlargest = "3deg"\n', "kiln_t1.largest", "expected a length like 3mm, got '3deg'"),
    ('[kiln_t1]\nglaze = "matt"\n', "kiln_t1.glaze", "glaze is \"clear\" or \"celadon\", got 'matt'"),
    ('[kiln_t1]\ncones = 5\n', "kiln_t1.cones", "expected one of 4, 6, 10, got int"),
    ('[kiln_t1]\nlargest = "3m"\n', "kiln_t1.largest", "the kiln holds at most 2m"),
    ('[oven_t1]\nlargest = "3m"\n', "oven_t1", "unknown section (sections: project, fdm, sls, "),
])
def test_the_reader_refuses_naming_the_section_and_key(tmp_path, body, path, words):
    toml = tmp_path / "project.toml"
    toml.write_text(body)
    with registry.registered(_kit(KilnSettings)):
        with pytest.raises(ProfileError) as err:
            load_profile(toml)
    assert (err.value.code, err.value.path, err.value.source) == ("bad-profile", path, "project.toml")
    assert err.value.message == words or (words.endswith(", ") and err.value.message.startswith(words))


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


def test_a_section_has_one_name():
    """No section has an old name read for it (`[printer]` is not `[fdm]`): a kit may take `printer`."""
    @dataclass(frozen=True)
    class Printer(Settings):
        section: ClassVar[str] = "printer"

    with registry.registered(_kit(Printer, name="printer_t1")):
        assert sections()["printer"] is Printer and sections()["fdm"] is not Printer
    assert not hasattr(Settings, "old_names")


def test_an_unknown_section_is_refused_in_one_wording(tmp_path):
    words = "unknown section (sections: " + ", ".join(section_names()) + ")"
    toml = tmp_path / "project.toml"
    toml.write_text("[kiln_t9]\n")
    for call in (lambda: load_profile(toml), lambda: Profile(sections={"kiln_t9": {}}),
                 lambda: Profile().settings("kiln_t9"), lambda: defaults("kiln_t9")):
        with pytest.raises(ProfileError) as err:
            call()
        assert (err.value.path, err.value.message) == ("kiln_t9", words)


def test_profile_gives_no_name_of_aicad_settings():
    import aicad.profile

    assert not hasattr(aicad.profile, "ProfileError") and not hasattr(aicad.profile, "section_names")


def test_a_value_is_checked_once(tmp_path, monkeypatch):
    calls = []

    def glaze(value):
        calls.append(value)
        return _bad_glaze(value)

    monkeypatch.setitem(KilnSettings.__dataclass_fields__["glaze"].metadata["setting"].__dict__, "check", glaze)
    toml = tmp_path / "project.toml"
    toml.write_text('[kiln_t1]\nglaze = "celadon"\n')
    with registry.registered(_kit(KilnSettings)):
        load_profile(toml)
    assert calls.count("celadon") == 1  # (the defaults, made once to compare, check "clear")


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


_KILN_KIT = '''from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.kit import Kit, register
from aicad.settings import Settings, setting


@dataclass(frozen=True)
class KilnSettings(Settings):
    section: ClassVar[str] = "kiln_t3"
    help: ClassVar[str] = "the kiln"

    largest: Quantity = setting(400 * mm, '"400mm"', "the kiln's largest piece", unit="length")


KIT = register(Kit(name="kiln_t3", module=__name__, settings=(KilnSettings,)))
'''


@pytest.fixture
def kiln_kit(tmp_path):
    """A project's own kit module, `kiln_kit_t3`, declaring `[kiln_t3]`; dropped from `sys.modules` and unregistered
    after the test."""
    import sys

    (tmp_path / "kiln_kit_t3.py").write_text(_KILN_KIT, encoding="utf-8")
    (tmp_path / "project.toml").write_text('[project]\nkits = ["kiln_kit_t3"]\n\n[kiln_t3]\nlargest = "300mm"\n',
                                           encoding="utf-8")
    yield tmp_path
    sys.modules.pop("kiln_kit_t3", None)
    if "kiln_t3" in registry.KITS:
        registry.unregister("kiln_t3")


def test_a_profile_outlives_its_kits_module_reloaded(kiln_kit):
    """A project's kit reloaded (`aicad.kit.register` replacing the kit, its section's class a new one): a profile read
    before is made again (`dataclasses.replace`, `with_settings`) with its section's values in the new class."""
    import importlib
    import sys
    from dataclasses import replace

    profile = load_profile(kiln_kit / "project.toml")
    old = type(profile.settings("kiln_t3"))
    sys.path.insert(0, str(kiln_kit))
    try:
        importlib.reload(sys.modules["kiln_kit_t3"])
    finally:
        sys.path.remove(str(kiln_kit))
    new = sections()["kiln_t3"]
    assert new is not old and new.__qualname__ == old.__qualname__
    again = replace(profile, process="none")
    assert type(again.settings("kiln_t3")) is new and again.settings("kiln_t3").largest == 300 * mm
    assert profile.with_settings("kiln_t3", largest=200 * mm).settings("kiln_t3").largest == 200 * mm


def test_another_sections_settings_are_refused_naming_the_class():
    with pytest.raises(ProfileError) as err:
        Profile(sections={"cnc": defaults("fdm")})
    assert err.value.path == "cnc"
    assert err.value.message.startswith("expected [cnc]'s settings (aicad.kits.machining.machining_settings."
                                        "CncSettings) or a mapping of its fields, got FdmSettings(")

