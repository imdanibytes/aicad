"""How far a cutter bends where it makes a wall (`toolpath.kernel.bending`), against sums by hand."""
import math

import numpy as np
import pytest

from aicad import N, build, mm, rpm
from aicad.core.units import minute
from aicad.kits import making, toolpath
from aicad.kits.making.kernel.route_checks import CORE, bend
from aicad.kits.toolpath.kernel import gcode_checks
from aicad.kits.toolpath.kernel.bending import first_cut, push_of
from tests.toolpath.test_cutting_run import run
from tests.toolpath.test_gcode_ok import CLEAR, CUTS, FORCE, HOLDER, MAKES, Tray, by_hand, checked, failed, freecad  # noqa: F401


def test_a_rod_bends_as_a_cantilever():
    whole = making.mill("m", d=8 * mm, flute=30 * mm, out=30 * mm, holder=HOLDER, force=300 * N)
    stiff = whole.young * math.pi * (CORE * 8) ** 4 / 64
    assert bend(whole, 100) == pytest.approx(100 * 30 ** 3 / (3 * stiff))
    assert bend(whole, 100, 4) == pytest.approx(100 * 26 ** 2 * (3 * 30 - 26) / (6 * stiff))
    necked = making.mill("m", d=8 * mm, flute=10 * mm, out=30 * mm, holder=HOLDER, force=300 * N)
    neck = necked.young * math.pi * 8 ** 4 / 64
    s = (np.arange(200_000) + 0.5) / 200_000 * 26  # the bending moment's own integral, along the rod to the push 4mm up
    assert bend(necked, 100, 4) == pytest.approx(float((100 * (26 - s) * (30 - s) / np.where(s < 20, neck, stiff)).sum()) * 26 / 200_000)


def test_the_pass_that_takes_a_point_first():
    """A slot 10mm wide, then one 0.3mm further over and twice as deep."""
    cuts = run("G0 Z5\nG1 X120 F500\nG0 Y0.3\nG1 Z0\nG1 X-20\n").cuts
    group, which, way = first_cut(cuts, np.array([[50, 4.9, 6], [50, 5.2, 6], [50, 0, 2], [50, 5.4, 6]]))
    assert list(group) == [0, 0, 0, -1]
    assert way[0] < 145 < way[1] and way[1] == pytest.approx(way[2], abs=3)


def test_the_push_on_a_mill_is_the_worst_angle_of_a_tooths():
    """One edge, a coefficient of its own: k x depth x chip along the cut and half that square to it."""
    c = toolpath.cut(CUTS[1].tool, speed=1000 * rpm, feed=100 * mm / minute, down=4 * mm, over=2 * mm, flutes=1)
    for wide in (0.1, 0.2, 1.0, 3.0, 8.0):
        turn = np.linspace(0, math.acos(1 - 2 * wide / 8), 20_001)
        tooth = 700 * 3 * 0.1 * np.sin(turn)
        off, into = push_of("steel", c, 100, 1000, 3, wide, 700)
        assert off >= (tooth * (np.sin(turn) + 0.5 * np.cos(turn))).max() - 1e-6
        assert into >= max((tooth * (np.sin(turn) - 0.3 * np.cos(turn))).max(), 0) - 1e-6
        assert (into == 0) == (wide < 0.2)  # a thin cut only pushes the mill off the wall
    assert push_of("steel", c, 100, 1000, 3, 0.2, 700)[0] == pytest.approx(
        700 * 3 * 0.1 * math.sin(turn_ := math.acos(1 - 0.05)) * (math.sin(turn_) + 0.5 * math.cos(turn_)), rel=1e-6)


@pytest.fixture
def spots(freecad, monkeypatch):  # noqa: F811
    """What the check read of each spot on the walls."""
    seen, was = [], gcode_checks.bent
    monkeypatch.setattr(gcode_checks, "bent", lambda *a: seen.extend(got := was(*a)) or got)
    return seen


def test_what_the_last_pass_takes_is_read_off_the_file(spots):
    """The bore by hand: its last ring takes 1mm off the wall, 3mm deep, and as deep at every level."""
    got = checked()
    assert not failed(got)
    assert "counting how far each mill bends (at most 0.0" in got[MAKES].message and "the 8mm end mill under" in got[MAKES].message
    bore = [b for b in spots if b.cut.tool.name == "8mm end mill"]
    assert len(bore) > 100
    assert np.median([b.wide for b in bore]) == pytest.approx(1.0, rel=0.15)
    assert np.median([b.deep for b in bore]) == pytest.approx(3.0, rel=0.15)


def long_mill(out):
    """The tray cut with its end mill standing `out` from its holder."""
    end = making.mill("8mm end mill", d=8 * mm, flute=20 * mm, out=out * mm, holder=HOLDER, force=300 * N)

    class Long(Tray):
        def route(self):
            r = Tray.route(self)
            s = r.setups[0]
            return making.route(r.blank, making.setup("op10", up="+z", tools=(s.tools[0], end, *s.tools[2:]), hold=s.hold), fine=1 * mm)

    return Long, (CUTS[0], toolpath.cut(end, speed=10000 * rpm, feed=1200 * mm / minute, down=4 * mm, over=2 * mm, flutes=3), *CUTS[2:])


def test_a_cutter_that_bends_too_far(freecad):  # noqa: F811
    part, cuts = long_mill(80)
    got = checked(part, cuts=cuts)
    assert failed(got) == {MAKES} and got[MAKES].code == "gcode-off"
    assert "bore" in got[MAKES].message and "the 8mm end mill bends 0." in got[MAKES].message
    from aicad.kernel.export import export
    assert "error" in export(build(type("Asked", (part,), {"ask": {"cuts": cuts}})(), level="heavy"), "gcode")


@pytest.mark.parametrize("short, stout, long", [(0.0, True, True), (0.02, True, False), (0.035, False, False), (0.045, False, False)])
def test_a_bend_adds_to_how_far_the_path_is_off(freecad, short, stout, long):  # noqa: F811
    """The bore's path `short` of its wall, with 0.05mm to spend: the mill bends 0.018mm standing 30mm out, 0.036mm at 40mm."""
    freecad["text"] = by_hand(r=7 - short)
    part, cuts = long_mill(40)
    for got, right in ((checked(), stout), (checked(part, cuts=cuts), long)):
        assert failed(got) == (set() if right else {MAKES}), got[MAKES].message
        assert "8mm end mill" in got[MAKES].message


@pytest.mark.parametrize("out, rings, right", [(30, (2, 4, 6.97), True), (75, (2, 4, 6.97), False), (75, (2, 4, 6.75, 6.97), True)])
def test_a_roughing_pass_that_bends_through_what_it_leaves(spots, freecad, out, rings, right):  # noqa: F811
    """The bore's rings at 2 and 4mm, then one 3mm deep and nearly 3mm wide that leaves 0.03mm, or 0.25mm
    for a light one to follow, then the wall's own."""
    left = 0.03
    freecad["text"] = by_hand(rings=rings)
    part, cuts = long_mill(out)
    got = checked(part, cuts=cuts)
    earlier = [b for b in spots if b.keeps is not None]
    assert failed(got) == (set() if right else {MAKES}), got[MAKES].message
    assert bool(earlier) != right
    if right:
        return
    assert "bore.wall is cut into before it is finished: the 8mm end mill can bend 0." in got[MAKES].message
    turn = math.acos(1 - 2 * (3 - left) / 8)
    chip = 3 * 0.04 * math.sin(turn)  # all three teeth's on one, by the runout assumed for so light a feed
    pull = 350 * chip ** -0.25 * chip * 3 * (math.sin(turn) - 0.3 * math.cos(turn))
    assert np.median([b.into for b in earlier]) == pytest.approx(bend(cuts[1].tool, pull, 1.5), rel=0.2)
    assert np.median([b.keeps for b in earlier]) == pytest.approx(left, abs=0.01)
