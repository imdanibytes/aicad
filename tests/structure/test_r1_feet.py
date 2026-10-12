"""Rated feet and feet_ok (R1 spec §2): Sorbothane's hemispheres, Newport's and RS PRO's mounts with their load
windows; the machine's weight shared by equal-stiffness feet under it, rigid; over a window fails, under it warns
`foot-load`, an unrated foot (a Bumpon) is refused naming rated ones, feet in a line tip."""
import pytest

from aicad import Assembly, Box, Length, Part, Pose, build, feet_ok, kg, mm
from aicad.parts import Foot, drive_data as dd


def test_the_rated_feet():
    s = dd.foot("SORBOTHANE_150_70")
    assert s.d.value == pytest.approx(38.1) and s.h.value == pytest.approx(19.05)
    assert s.load_min.to(kg) == pytest.approx(14 * 0.4536) and s.load_max.to(kg) == pytest.approx(30 * 0.4536)
    assert s.load_max.source is dd.SORBOTHANE and s.window().startswith("6.35kg to 13.6kg per foot (Sorbothane")
    n = dd.foot("Newport M-SA2-FT-70")
    assert n is dd.NEWPORT_M_SA2_FT_70 and n.screw.name == "M6" and n.load_min.to(kg) == pytest.approx(8)
    assert dd.RS_PRO_1264314.load_min is None and dd.RS_PRO_1264314.window().startswith("up to 54.6kg per foot")
    assert dd.foot("SJ5003").window().startswith("no load rating")


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(400 * mm, 300 * mm, 12 * mm)


class Weight(Part):
    process = "none"
    material = "steel"
    h: Length = 40 * mm

    def build(self):
        self.body = Box(100 * mm, 100 * mm, self.h)


class Machine(Assembly):
    """A 400 x 300 plate on feet at (+/-180, +/-130), a steel block `h` tall on it at x = `off`."""

    foot = "SORBOTHANE_150_50"
    off: Length = 0 * mm
    h: Length = 154 * mm
    n = 4

    def build(self):
        self.base = Base()
        self.weight = Weight(h=self.h).at(self.off, 0 * mm, 12 * mm)
        points = [(-180, -130), (180, -130), (180, 130), (-180, 130)] if self.n == 4 else [(-180, 0), (180, 0)]
        self.feet = Foot(self.foot).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in points])

    def checks(self):
        yield feet_ok(self)


def _feet(**attrs):
    params = {k: attrs.pop(k) for k in ("off", "h") if k in attrs}  # Length params: given, not class attributes
    return next(c for c in build(type("M", (Machine,), attrs)(**params)).checks if c.name == "feet_ok")


def test_within_the_window():
    c = _feet()
    assert c.passed and c.warns is None, c.message
    assert c.message.startswith("16.1kg on 4 feet, its centre of mass at (0.0, 0.0)mm: 4.02kg to 4.02kg per foot")
    assert "within SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message


def test_an_offset_centre_of_mass_loads_the_near_feet():
    """W/n + the offset shared by each foot's lever: 16.1kg, 90.3mm off along x: 2.0kg and 6.03kg."""
    c = _feet(off=120 * mm)
    assert c.warns == "foot-load", c.message
    assert "2kg to 6.03kg per foot" in c.message and "feet[0] 2kg, feet[3] 2kg under SORBOTHANE_150_50's" in \
        c.message, c.message


def test_over_the_window_fails():
    c = _feet(h=300 * mm)
    assert not c.passed and "over SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message, c.message
    assert c.message.endswith("a foot rated higher, or more feet")


def test_under_the_window_warns():
    c = _feet(foot="SORBOTHANE_150_70")
    assert c.passed and c.warns == "foot-load" and "it isolates poorly" in c.message, c.message


def test_an_unrated_foot_is_refused_naming_rated_ones():
    c = _feet(foot="SJ5023")
    assert not c.passed and c.code == "bad-check-args"
    assert "SJ5023 has no load rating (3M publishes no load rating for a Bumpon)" in c.message
    assert 'Foot("SORBOTHANE_150_70")' in c.message and 'Foot("NEWPORT_M_SA2_FT_70")' in c.message


def test_feet_in_a_line_tip():
    c = _feet(n=2)
    assert not c.passed and "2 feet stand in a line, so the machine tips" in c.message, c.message
