"""GearSpec (G1 Task 2, spec §2.1, §2.7): KHK's dimensions, the auto shift,
undercut, tooth thickness and top land, the refusals with their fixes, the
project's gear backlash read when used, and the spec's own checks. Expected
values are KHK's worked examples ("Calculation of gear dimensions",
khkgears.net) or computed here from the formulas in
docs/sources/research_notes/Gears in CAD systems/engineering_and_printing.md."""
import math

import pytest

from aicad import Part, Extrude, Sketch, build, deg, mm
from aicad.checks import check_of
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
        checks = list(mech.GearSpec(12, 0.8 * mm).checks(process="fdm"))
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
        yield from self.spec.checks(name="pinion", part=self)


def test_a_failed_checks_message_ends_with_its_fix_and_a_passed_one_reads_its_note():
    result = build(Pinion(), Profile(process="fdm"))
    by_name = {c.name: c for c in result.checks}
    land = by_name["pinion: top land"]
    assert land.status == "fail" and land.message.startswith("measured 0.22")
    assert land.message.endswith(": fewer, larger teeth (a larger module), or less shift; the top land is the tip's "
                                 "width after the backlash")
    assert land.source.startswith(__file__)
    assert by_name["pinion: module at least 1mm"].message.startswith("warning: module 0.8mm is under 1mm")
    # with no note, a pass states its numbers (the valve's review: "passed" alone hid them)
    assert by_name["pinion: no undercut"].message == ("measured 0.298, expected >= 0.30 (down to 0.07 below it is a "
                                                       "slight undercut, accepted)")


# --- minors round ---------------------------------------------------------------------------------------------------


def test_pointedness_at_construction_is_geometry_not_the_backlash_in_force():
    """A spec is refused as pointed on its geometry (its given backlash, else none); the project's backlash is the
    `top land` check's. 12 teeth at shift 0.7: 0.11mm of tip at no backlash, none at 0.1mm."""
    with using(Profile(gear_backlash=0.3 * mm)):
        s = mech.GearSpec(12, 1 * mm, shift=0.7)
    assert s.top_land.value < 0  # 0.1mm, the default profile's, in force here
    land = next(c for c in s.checks(process="none") if "top land" in c.label)
    assert not land.ok and "fewer, larger teeth" in land.fix
    with pytest.raises(mech.GearError, match="pointed"):
        mech.GearSpec(12, 1 * mm, shift=0.7, backlash=0.1 * mm)


def test_a_small_auto_shifted_gear_that_is_pointed_names_more_teeth_not_less_shift():
    """At 20deg, 6 and 7 teeth on their auto shift are pointed on geometry alone; 8 keeps 0.04mm of tip, which the
    0.1mm backlash takes, so the advice is 9+, the fewest that keep a tip after the backlash in force."""
    for teeth, backlash in ((7, None), (8, 0.1 * mm)):
        with pytest.raises(mech.GearError) as exc:
            mech.GearSpec(teeth, 1 * mm, backlash=backlash)
        message = exc.value.message
        assert "pointed" in message and "less shift" not in message, message
        assert "9+ teeth" in message and "pressure_angle" in message and "addendum" in message, message
    assert mech.GearSpec(8, 1 * mm).top_land.value < 0  # accepted on geometry; the top land check fails it
    assert mech.GearSpec(9, 1 * mm).top_land.value > 0
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(12, 1 * mm, shift=1.2)  # an explicit shift past the auto one: less of it is the fix
    assert "less shift" in exc.value.message


def test_a_ring_whose_tip_is_inside_its_base_circle_is_bad_gear_naming_the_shift_or_the_teeth():
    """Ring 30 at m 1, x 0: tip radius 14.0 inside the base radius 14.095, where the ring's tooth has no involute;
    x >= h_a - z(1 - cos a)/2 = 0.095 clears it, as does 34+ teeth unshifted."""
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(30, 1 * mm, internal=True)
    message = exc.value.message
    assert exc.value.code == "bad-gear" and exc.value.source.startswith(__file__)
    assert "base circle" in message and "shift >= 0.096" in message and "34+ teeth" in message, message
    assert mech.GearSpec(30, 1 * mm, shift=0.1, internal=True).radii()[2] > mech.GearSpec(
        30, 1 * mm, shift=0.1, internal=True).radii()[1]
    mech.GearSpec(34, 1 * mm, internal=True)


def test_the_undercut_floor_is_one_number_in_the_message_and_the_check():
    """The floor is the undercut limit h_a - z sin^2(a)/2, unclamped: -0.46 for 25 teeth (a slight undercut, 0.07
    below it, is accepted)."""
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(25, 1 * mm, shift=-0.8)
    assert 'shift="auto" applies 0.00 (or give shift >= -0.46)' in exc.value.message
    check = next(c for c in mech.GearSpec(25, 1 * mm, shift=-0.5).checks(process="none") if "undercut" in c.label)
    assert check.ok and check.expected.startswith(">= -0.46")
    check = next(c for c in mech.GearSpec(12, 1 * mm).checks(process="none") if "undercut" in c.label)
    assert check.expected.startswith(">= 0.30")


def test_dataclasses_replace_remakes_the_spec_through_its_refusals():
    import dataclasses

    s = mech.GearSpec(20, 1 * mm, backlash=0.05 * mm)
    t = dataclasses.replace(s, shift=0.1)
    assert t == s.with_shift(0.1) and t.given_backlash == 0.05 * mm
    assert dataclasses.replace(s, backlash=0.2 * mm).given_backlash == 0.2 * mm
    with pytest.raises(mech.GearError) as exc:
        dataclasses.replace(mech.GearSpec(12, 1 * mm), shift=0)
    assert exc.value.source.startswith(__file__)


@pytest.mark.parametrize("a", [0.1, 0.35, 0.5, 0.9, math.radians(80)])
def test_inv_inverse_inverts_inv(a):
    assert mech.inv_inverse(mech.inv(a)) == pytest.approx(a, abs=1e-12)


@pytest.mark.parametrize("v", [-0.1, inv(math.radians(80.5)), float("nan")])
def test_inv_inverse_refuses_values_outside_0_to_inv_80deg(v):
    with pytest.raises(mech.GearError):
        mech.inv_inverse(v)


def test_with_shift_keeps_everything_else():
    s = mech.GearSpec(20, 1.5 * mm, 25 * deg, backlash=0.05 * mm, addendum=0.9, dedendum=1.2,
                      root_fillet=0.4 * mm)
    t = s.with_shift(0.25)
    assert t.shift == 0.25 and t.with_shift(s.shift) == s
    assert mech.GearSpec(12, 1 * mm, shift=0.5).with_shift("auto").shift == pytest.approx(mech.GearSpec(12, 1 * mm).shift)


def test_label_and_the_root_fillet_default():
    assert mech.GearSpec(12, 1.5 * mm).label == "12T m1.5mm"
    ring = mech.GearSpec(42, 1.5 * mm, internal=True)
    assert ring.label == "42T m1.5mm internal"
    assert ring.to_plain()["root_fillet"] == {"value": pytest.approx(0.38 * 1.5), "unit": "mm"}
    assert mech.GearSpec(42, 1.5 * mm, root_fillet=0.2 * mm).to_plain()["root_fillet"] == {"value": 0.2, "unit": "mm"}


def test_a_rings_tooth_and_space_half_angles():
    """At the reference circle a ring's space is pi m/2 + 2 x m tan a + b wide and its tooth the rest of the pitch;
    elsewhere the space follows the involute: eta(r) = e/(2r) + inv a - inv acos(r_b/r)."""
    ring = mech.GearSpec(42, 1.5 * mm, shift=0.3, internal=True, backlash=0.1 * mm)
    r, rb, _, _ = ring.radii()
    e = math.pi * 1.5 / 2 + 2 * 0.3 * 1.5 * math.tan(A20) + 0.1
    assert ring.space_half_angle(r) == pytest.approx(e / (2 * r))
    assert ring.tooth_half_angle(r) == pytest.approx(math.pi / 42 - e / (2 * r))
    r2 = r + 0.7
    assert ring.space_half_angle(r2) == pytest.approx(e / (2 * r) + inv(A20) - inv(math.acos(rb / r2)))
    assert ring.tooth_half_angle(r2) + ring.space_half_angle(r2) == pytest.approx(math.pi / 42)


class Fixed(Part):
    def build(self):
        self.body = Extrude(Sketch.circle(5 * mm), 3 * mm)

    def checks(self):
        yield check_of("bare", False, fix="do the thing")


def test_a_failed_check_with_a_fix_and_nothing_measured_reads_failed_then_the_fix():
    [result] = build(Fixed()).checks
    assert result.status == "fail" and result.message == "failed: do the thing"
