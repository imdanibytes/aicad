"""W3 fix batch 3: the values read from the maker PDFs (on the user's server): each supply's derating at its knee and
its hot end, the drivers' outlines and holes, the D2F's and D2HW's mounting."""
import pytest

from aicad.kits.devices.device_catalogue import DRIVERS, SUPPLIES, SWITCHES

# name: (knee C, fraction past the knee at the hot end, hot end C, hot fraction, lowest C)
CURVES = {
    "LRS-350-24": (50, 70, 0.6, -25), "LRS-350-48": (50, 70, 0.6, -25),
    "LRS-600-24": (45, 65, 0.6, -20), "LRS-600-48": (45, 65, 0.6, -20),
    "RSP-500-48": (50, 70, 0.5, -30), "SE-600-48": (40, 60, 0.6, -20),
    "LRS-50-12": (50, 70, 0.6, -30), "LRS-50-24": (50, 70, 0.6, -30),
}


@pytest.mark.parametrize("name", sorted(CURVES))
def test_each_supply_is_full_at_its_knee_and_derated_at_its_hot_end(name):
    knee, hot, frac, cold = CURVES[name]
    s = SUPPLIES[name]
    assert s.curve is not None and s.curve[0][0] == cold and s.curve[-1] == (hot, frac)
    assert s.derate(knee)[0] == 1.0 and s.derate(cold)[0] == 1.0
    assert s.derate(hot)[0] == pytest.approx(frac)
    assert s.derate((knee + hot) / 2)[0] == pytest.approx((1 + frac) / 2)
    assert s.derate(hot + 1)[0] is None and s.derate(cold - 1)[0] is None
    assert "derating not read" not in s.derate(knee + 1)[1]
    src = s.source_of("curve")
    assert src.kind == "maker" and src.url.endswith("-SPEC.PDF") and "user's server" in src.note
    assert "datasheet (20" in src.title


def test_a_curve_reading_by_eye_says_so_in_its_basis():
    assert "read by eye" in SUPPLIES["LRS-350-48"].derate(60)[1]


@pytest.mark.parametrize("name,size,holes,thread", [
    ("LRS-350-48", (215, 115, 30), (150, 50), (4, "M4", 3)), ("LRS-600-48", (225, 124, 41), (150, 50), (4, "M4", 3)),
    ("RSP-500-48", (230, 127, 40.5), (159.7, 89), (5, "M4", 4)), ("SE-600-48", (247, 127, 63.5), (220, 20), (4, "M3", 4)),
    ("LRS-50-24", (99, 82, 30), None, (2, "M3", 3.0))])
def test_supply_outlines_and_holes(name, size, holes, thread):
    s = SUPPLIES[name]
    assert (s.size, s.holes, s.base_thread) == (size, holes, thread)
    assert "user's server" in s.source_of("base_thread").note


@pytest.mark.parametrize("name,height", [("DM556", 34), ("DM556T", 34), ("DM542T", 25.5)])
def test_a_drivers_outline_and_base_holes(name, height):
    d = DRIVERS[name]
    assert d.size == (118, 75.5, height) and d.holes == (112, 22.5)  # rows 25.3 and 47.8
    for f in ("size", "holes"):
        src = d.source_of(f)
        assert src.kind == "maker" and "user's server" in src.note and "4.5 wide" in src.where
        assert "3.5mm" in src.where and "25.3 and 47.8" in src.where
    assert "check it against a unit" in DRIVERS["DM542T"].source_of("size").note


def test_the_d2f_holes_and_height():
    sw = SWITCHES["D2F-L"]
    assert (sw.hole_d, sw.hole_pitch, sw.body) == (2.0, 6.5, (12.7, 5.8, 6.5))
    assert "read by eye" in sw.source_of("body").where and "user's server" in sw.source_of("hole_d").note
    assert SWITCHES["D2F"].hole_pitch == 6.5


def test_the_d2hw_mounting():
    sw = SWITCHES["D2HW_ROLLER"]
    assert (sw.hole_d, sw.hole_pitch, sw.body) == (3.3, 13.0, (13.3, 5.3, 6.5))
    w = sw.source_of("hole_d").where
    assert "2.6" in w and "M3" in w and sw.source_of("body").url.endswith("en-d2hw.pdf")
