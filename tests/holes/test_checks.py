"""A spec-made Holes adds its own checks to its part's results (M6a Task 5, spec §4, §9 criterion 3): insert wall,
pilot wall, under seat and panel, named after the feature, passing and failing on real models with measured and
expected values and a fix."""
import pytest

from aicad import (M3, M3_FLAT, M3_HEATSET, PANEL_M8, PANEL_M12, Box, Cylinder, Holes, Length, Part, build, hole,
                   mm)


def checks(result, kind) -> list:
    return [c for c in result.checks if c.name.endswith(f": {kind}")]


class Boss(Part):
    process = "fdm"
    boss_d: Length = 8 * mm

    def build(self):
        self.base = Box(30 * mm, 30 * mm, 3 * mm)
        self.boss = Cylinder(self.boss_d / 2, 10 * mm).on(self.base.top)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


def test_an_insert_boss_wide_enough_passes():
    result = build(Boss())
    [c] = checks(result, "insert wall")
    assert (c.name, c.path, c.passed) == ("inserts: insert wall", "boss", True)
    assert c.measured.value == pytest.approx((8 - 4.2) / 2, abs=1e-3) and c.expected.value == 1.6 * mm
    assert c.message.startswith("insert wall 1.9mm ≥ 1.6mm (M3_HEATSET's min wall)")


def test_a_thin_insert_boss_fails_naming_its_fix():
    result = build(Boss(boss_d=6 * mm))
    [c] = checks(result, "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.9, abs=1e-3)
    assert c.message == ("insert wall 0.9mm < 1.6mm (M3_HEATSET's min wall): widen the boss to ≥ 7.4mm, or use "
                         "M2_5_HEATSET")
    assert c.source is not None and c.source.startswith(__file__) and c.location is not None


@pytest.mark.parametrize("boss_d, passed, wall", [(6, True, 1.8), (5, False, 1.3)])
def test_a_pilot_wall_is_half_the_screw(boss_d, passed, wall):
    class Pilot(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(boss_d / 2 * mm, 10 * mm).on(self.base.top)
            self.pilot = Holes(hole.pilot(M3, kind="forming"), 8 * mm).through(self.boss.top)

    [c] = checks(build(Pilot()), "pilot wall")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=1e-3)
    if not passed:
        assert c.message == "pilot wall 1.3mm < 1.5mm (EJOT: a boss about 2·d): widen the boss to ≥ 5.4mm"


def lid(spec, thickness):
    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, thickness * mm)
            self.screws = Holes(spec, at=[(-8 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.plate.bottom)

    return Lid()


@pytest.mark.parametrize("thickness, passed, left", [(3, True, 1.14), (2, False, 0.14)])
def test_under_a_countersink(thickness, passed, left):
    [c] = checks(build(lid(hole.clearance(M3_FLAT, seat="countersink"), thickness)), "under seat")
    assert c.name == "screws: under seat" and c.passed is passed
    assert c.measured.value == pytest.approx(left, abs=2e-3)
    if not passed:  # two holes: the worst is named
        assert c.message.startswith("under seat 0.14mm < 0.8mm (the profile's min_wall) (in lid.screws[")
        assert "thicken the part to ≥ 2.66mm at the hole" in c.message


@pytest.mark.parametrize("thickness, passed", [(4, True), (3.5, False)])
def test_under_a_counterbore(thickness, passed):
    [c] = checks(build(lid(hole.clearance(M3, seat="counterbore"), thickness)), "under seat")
    assert c.passed is passed and c.measured.value == pytest.approx(thickness - 3.2, abs=2e-3)


def panel(part, wall):
    class Panel(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, wall * mm)
            self.mount = Holes(hole.panel(part)).through(self.plate.top)

    return Panel()


@pytest.mark.parametrize("part, wall, passed", [(PANEL_M8, 3, True), (PANEL_M8, 5, False), (PANEL_M8, 1.5, False),
                                                (PANEL_M12, 4.5, True), (PANEL_M12, 1, True)])
def test_a_panel_parts_wall(part, wall, passed):
    [c] = checks(build(panel(part, wall)), "panel")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=2e-3)
    if part is PANEL_M8 and wall == 5:
        assert c.message.startswith("panel 5mm > 4mm (PANEL_M8's panel, 2mm to 4mm): thin the wall at the hole to "
                                    "4mm or less")


def test_a_diameter_hole_brings_no_checks():
    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.h = Holes(4 * mm).through(self.body.top)

    assert build(Plain()).checks == []


def test_the_automatic_checks_run_even_when_checks_raises():
    class Raising(Boss):
        def checks(self):
            raise RuntimeError("boom")

    result = build(Raising())
    assert checks(result, "insert wall") and any(c.name == "checks" and not c.passed for c in result.checks)


def test_a_through_pilot_in_a_boss_thinner_than_its_rays_reads_its_wall_inside_the_boss():
    """A through hole's depth comes from rays beside it; in a boss too thin for the outer ring (1.25·r + 0.05mm)
    the ring just outside the bore finds it, so the wall is read inside the boss, not in its top face's plane."""
    class Thin(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(1.5 * mm, 10 * mm).on(self.base.top)
            self.pilot = Holes(hole.pilot(M3, kind="forming")).through(self.boss.top)

    [c] = checks(build(Thin()), "pilot wall")
    assert not c.passed and c.measured.value == pytest.approx(0.3, abs=1e-3)
    assert 3 < c.location[2] < 12  # inside the boss (its top face is at z=13)
