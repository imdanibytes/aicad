"""GearSpec (G1 Task 2, spec §2.1, §2.7): KHK's dimensions, the auto shift,
undercut, tooth thickness and top land, the refusals with their fixes, the
project's gear backlash read when used, and the spec's own checks. Expected
values are KHK's worked examples ("Calculation of gear dimensions",
khkgears.net) or computed here from the formulas in
docs/superpowers/research/research_notes/Gears in CAD systems/engineering_and_printing.md."""
import math

import pytest

from aicad import Part, Extrude, Sketch, build, deg, mm
from aicad.core.units import UnitError
from aicad.kits import mech
from aicad.profile import Profile, using

A20 = math.radians(20)


def inv(a):
    return math.tan(a) - a


def test_a_standard_gear_has_khks_dimensions():
    """KHK's standard spur pair (m 3, 20deg): the 24-tooth gear's d 72, db 67.658, da 78, df 64.5."""
    s = mech.GearSpec(24, 3 * mm)
    assert s.shift == 0.0 and s.undercut is False
    assert s.pitch_d.value == pytest.approx(72.0)
    assert s.base_d.value == pytest.approx(67.658, abs=5e-4)
    assert s.tip_d.value == pytest.approx(78.0)
    assert s.root_d.value == pytest.approx(64.5)


def test_a_shifted_gear_has_khks_root_and_its_own_tip():
    """KHK's profile-shifted pair (m 3, z 12, x 0.6): df1 32.100; the tip is d + 2(1 + x)m, before the pair's
    tip shortening (KHK's da1 44.84 is the pair's)."""
    s = mech.GearSpec(12, 3 * mm, shift=0.6)
    assert s.root_d.value == pytest.approx(32.1)
    assert s.tip_d.value == pytest.approx(36 + 2 * 1.6 * 3)


def test_an_internal_gear_has_khks_dimensions():
    """KHK's internal pair (m 3, ring 24, x 0.5): da2 = d2 - 2(1 - x)m = 69, df2 = 82.5."""
    r = mech.GearSpec(24, 3 * mm, shift=0.5, internal=True, backlash=0 * mm)
    assert r.tip_d.value == pytest.approx(69.0) and r.root_d.value == pytest.approx(82.5)
    assert r.tooth_thickness.value == pytest.approx(math.pi * 3 / 2 - 2 * 0.5 * 3 * math.tan(A20))
    assert r.space_width.value == pytest.approx(math.pi * 3 / 2 + 2 * 0.5 * 3 * math.tan(A20))


def test_auto_shift_removes_undercut_on_a_small_external_gear():
    """Gear Solutions: x = 1 - z sin^2(a) / 2 avoids undercut; 0.298 for 12 teeth at 20deg."""
    s = mech.GearSpec(12, 1.5 * mm)
    assert s.shift == pytest.approx(1 - 12 * math.sin(A20) ** 2 / 2)
    assert s.min_shift == pytest.approx(s.shift) and s.undercut is False
    assert mech.GearSpec(18, 1.5 * mm).shift == 0.0
    assert mech.GearSpec(42, 1.5 * mm, internal=True).shift == 0.0


def test_an_explicit_shift_that_undercuts_is_bad_gear_naming_both_fixes():
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(12, 1 * mm, shift=0)
    err = exc.value
    assert err.code == "bad-gear" and err.source.startswith(__file__)
    assert err.message == ('a 12-tooth gear at module 1mm undercuts at shift 0: shift="auto" applies 0.30 '
                           '(or give shift >= 0.30), or use 16+ teeth')


def test_a_slight_undercut_is_accepted_as_khks_own_examples_do():
    assert mech.GearSpec(16, 3 * mm, shift=0).undercut is False  # KHK's internal-pair pinion is 16 teeth, unshifted
    assert mech.GearSpec(17, 1 * mm, shift=0).undercut is False


def test_tooth_thickness_and_top_land_are_thinned_by_the_backlash():
    s = mech.GearSpec(12, 1.2 * mm, backlash=0.1 * mm)
    m, x = 1.2, s.shift
    thick = math.pi * m / 2 + 2 * x * m * math.tan(A20) - 0.1
    assert s.tooth_thickness.value == pytest.approx(thick)
    r, rb, ra = 12 * m / 2, 12 * m / 2 * math.cos(A20), 12 * m / 2 + (1 + x) * m
    land = 2 * ra * (thick / (2 * r) + inv(A20) - inv(math.acos(rb / ra)))
    assert s.top_land.value == pytest.approx(land)
    assert s.top_land.value == pytest.approx(0.40, abs=0.01)  # the research's figure for the probe's sun


@pytest.mark.parametrize("kwargs, words", [
    (dict(teeth=5, module=1 * mm), "at least 6"),
    (dict(teeth=12.0, module=1 * mm), "whole number"),
    (dict(teeth=20, module=0 * mm), "more than 0mm"),
    (dict(teeth=20, module=1 * mm, pressure_angle=35 * deg), "14.5deg to 30deg"),
    (dict(teeth=20, module=1 * mm, backlash=-0.1 * mm), "backlash"),
    (dict(teeth=20, module=1 * mm, dedendum=0.9), "dedendum"),
    (dict(teeth=12, module=1 * mm, shift=1.2), "pointed"),
    (dict(teeth=20, module=1 * mm, shift="lots"), "shift"),
    (dict(teeth=20, module=1 * mm, root_fillet=-1 * mm), "root_fillet"),
])
def test_bad_specs_are_bad_gear_at_the_line(kwargs, words):
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(**kwargs)
    assert exc.value.code == "bad-gear" and exc.value.source.startswith(__file__)
    assert words in exc.value.message, exc.value.message


def test_a_module_that_is_not_a_length_is_unit_mismatch():
    with pytest.raises(UnitError):
        mech.GearSpec(20, 1.5)


def test_the_backlash_is_the_projects_when_used():
    s = mech.GearSpec(20, 1 * mm)
    assert s.given_backlash is None and s.backlash == 0.1 * mm
    with using(Profile(process="cnc")):
        assert s.backlash == 0.05 * mm
    with using(Profile(process="fdm", gear_backlash=0.15 * mm)):
        assert s.backlash == 0.15 * mm
    assert mech.GearSpec(20, 1 * mm, backlash=0.2 * mm).backlash == 0.2 * mm


class Wheel(Part):
    spec: mech.GearSpec = mech.GearSpec(20, 1 * mm)

    def build(self):
        self.body = Extrude(Sketch.circle(self.spec.root_d / 2), 3 * mm)


def test_the_tree_shows_the_backlash_used_and_where_it_came_from():
    result = build(Wheel(), Profile(process="cnc"))
    spec = result.tree["params"]["spec"]
    assert spec["backlash"] == {"value": 0.05, "unit": "mm"} and spec["backlash_from"] == "project"
    assert spec["teeth"] == 20 and spec["shift"] == 0.0


def test_the_specs_checks_on_fdm():
    with using(Profile(process="fdm")):
        checks = list(mech.GearSpec(12, 0.8 * mm).checks())
    module = next(c for c in checks if "module" in c.label)
    assert module.ok and module.note.startswith("warning")
    land = next(c for c in checks if "top land" in c.label)
    assert not land.ok and "fewer, larger teeth" in land.fix
    assert next(c for c in checks if "undercut" in c.label).ok
    assert all(c.source.startswith(__file__) for c in checks)


def test_a_bad_spec_at_module_level_is_bad_gear_at_its_line(tmp_path):
    from aicad import build_file

    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "g.py").write_text(
        "from aicad import Box, Part, mm\nfrom aicad.kits import mech\n\nSUN = mech.GearSpec(12, 1 * mm, shift=0)\n\n\n"
        "class G(Part):\n    def build(self):\n        self.body = Box(1 * mm, 1 * mm, 1 * mm)\n")
    result = build_file("parts/g.py", root=tmp_path)
    [error] = result.diagnostics
    assert error.code == "bad-gear" and error.source.endswith("g.py:4")


def test_a_large_gears_negative_shift_is_not_undercut():
    """Undercut is judged against h_a - z sin^2(a) / 2 itself, not the auto shift's floor of 0: 40 teeth at -0.3
    is fine (the limit is -1.34), as a large gear paired with a shifted pinion often is."""
    assert mech.GearSpec(40, 1 * mm, shift=-0.3).undercut is False
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(12, 1 * mm, shift=-0.5)
    assert exc.value.message.endswith("or use 25+ teeth")  # the count that does not undercut at shift -0.5
    assert mech.GearSpec(25, 1 * mm, shift=-0.5).undercut is False


class Pinion(Part):
    spec: mech.GearSpec = mech.GearSpec(12, 0.8 * mm)

    def build(self):
        self.body = Extrude(Sketch.circle(self.spec.root_d / 2), 3 * mm)

    def checks(self):
        yield from self.spec.checks(name="pinion")


def test_a_failed_checks_message_ends_with_its_fix_and_a_passed_one_reads_its_note():
    result = build(Pinion(), Profile(process="fdm"))
    by_name = {c.name: c for c in result.checks}
    land = by_name["pinion: top land"]
    assert land.status == "fail" and land.message.startswith("measured 0.22")
    assert land.message.endswith(": fewer, larger teeth (a larger module), or less shift; the top land is the tip's "
                                 "width after the backlash")
    assert land.source.startswith(__file__)
    assert by_name["pinion: module at least 1mm"].message.startswith("warning: module 0.8mm is under 1mm")
    assert by_name["pinion: no undercut"].message == "passed"
