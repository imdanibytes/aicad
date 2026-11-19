"""`weld.tab` (plan rev 2 item 10 §2): a plate tab welded to a tube's side, its edge fitted to the tube as a profile
(a `TabFit`: the tube's outside seen square to the plate), so a laser-cut tab stays a profile; `weld.checks` checks
that it touches, leaves one piece, its weld down both sides and its dihedral angles; `weld vents` leaves it out;
`welds.md`'s schedule lists it. Refused: a tab whose plate lies neither along the tube nor across it."""
import math
import re

import pytest

from aicad import Assembly, Box, Cylinder, Part, build, deg, mm
from aicad.kits import weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel")
R, WALL, T = 12.7, 1.65, 5.0  # a 1in x .065 tube, a 5mm tab


class Lug(Part):
    """A 5mm lug in its own x-y plane, its thickness along its own z centred on 0: a bar from `start` (inside the
    tube's wall) out along +y to an eye at `reach`, `width` wide."""

    process = "cut"
    width = 20.0
    start = R - WALL / 2
    reach = 40.0

    def build(self):
        length = self.reach - self.start
        self.bar = Box(self.width * mm, length * mm, T * mm).at(0 * mm, (self.start + length / 2) * mm, -T / 2 * mm)
        self.eye = Cylinder(self.width / 2 * mm, T * mm).at(0 * mm, self.reach * mm, -T / 2 * mm)


def _frame(lug=Lug, turn=0.0, axis=None, start=None):
    class Frame(Assembly):
        def build(self):
            self.leg = weld.tube((-100 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=2 * R * mm, wall=WALL * mm)
            part = lug()
            if start is not None:
                part.start = start
            if turn or axis is not None:
                part.at(0 * mm, 0 * mm, 0 * mm, turn=turn * deg, axis=axis)
            self.lug = part
            self.j = weld.tab(self.lug, onto=self.leg)

        def checks(self):
            yield from weld.checks(self)

    return Frame()


def _joint(result):
    return next(c for c in result.checks if c.name.startswith("weld j:"))


def test_a_radial_lug_touches_welds_down_both_sides_and_stays_a_profile():
    r = build(_frame(), STEEL)
    c = _joint(r)
    assert c.passed and c.warns is None, c.message
    assert "welded onto leg" in c.name and "down both sides" in c.message
    m = re.search(r"weld ([\d.]+)mm down both sides, dihedral ([\d.]+) to ([\d.]+)deg", c.message)
    assert m, c.message
    assert math.isclose(float(m[1]), 2 * Lug.width, abs_tol=0.05)  # one weld a side, the tab's width long
    edge = 90 + math.degrees(math.atan2(T / 2, R + weld.FIT))  # the plate face meets the round off its top
    assert math.isclose(float(m[2]), edge, abs_tol=0.2) and math.isclose(float(m[3]), edge, abs_tol=0.2)
    assert f"leg about the thinner wall ({WALL:.3g}mm)" in c.message
    assert not [d for d in r.diagnostics if d.code in ("cut-profile", "parts-overlap")], \
        [(d.code, d.message) for d in r.diagnostics]
    vents = next(x for x in r.checks if x.name == "weld vents")
    assert "lug" not in vents.message


def test_a_tab_square_across_the_tube_is_cut_by_its_outside():
    """A gusset across the tube (its plate normal along the leg): the fit is the tube's round, square to it."""
    r = build(_frame(axis=(1, 0, 0)), STEEL)
    c = _joint(r)
    assert c.passed, c.message
    assert "dihedral 90.0 to 90.0deg" in c.message, c.message
    assert not [d for d in r.diagnostics if d.code == "cut-profile"]


def _error(result):
    [d] = [d for d in result.diagnostics if d.level == "error"]
    return d


def test_a_tab_short_of_the_tube_does_not_touch():
    d = _error(build(_frame(start=R + 2), STEEL))
    assert d.code == "no-effect" and "does not overlap" in d.message, d.message  # the Cut itself refuses it


def test_a_tab_through_the_tube_is_left_in_pieces():
    d = _error(build(_frame(start=-R - 5), STEEL))
    assert d.code == "invalid-solid" and "2 pieces" in d.message, d.message


def test_refusals():
    d = _error(build(_frame(axis=(1, 1, 0)), STEEL))
    assert d.code == "bad-joinery" and "lies neither" in d.message and "Cut(tab, by=tube)" in d.message, d.message

    class TubeTab(Assembly):
        def build(self):
            self.a = weld.tube((0 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=25.4 * mm, wall=1 * mm)
            self.b = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 100 * mm, 0 * mm), od=25.4 * mm, wall=1 * mm)
            self.j = weld.tab(self.b, onto=self.a)

    d = _error(build(TubeTab(), STEEL))
    assert d.code == "bad-feature-args" and "weld.cope it" in d.message, d.message

    class Bad(Assembly):
        def build(self):
            self.a = weld.tube((0 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=25.4 * mm, wall=1 * mm)
            self.lug = Lug()
            self.j = weld.tab(self.lug, onto=self.a, normal=(0, 0, 0))

    d = _error(build(Bad(), STEEL))
    assert d.code == "bad-feature-args" and "normal=" in d.message, d.message


def test_the_schedule_lists_the_tab(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.processes.tube.kernel.fab_welds import write_welds

    r = build(_frame(), STEEL)
    files, text, _ = write_welds(r.built, bom_build(r, STEEL), tmp_path, STEEL)
    schedule = text.split("## Weld schedule")[1].split("##")[0]
    [row] = [line for line in schedule.splitlines() if "| tab |" in line]
    assert "`lug`" in row and "`leg`" in row and "| 40 |" in row
    assert not files  # no tube end is coped


class Gusset(Lug):  # a lug beside a coped branch: its side flush with the branch's outside at x = R
    def build(self):
        length = self.reach - self.start
        self.bar = Box(self.width * mm, length * mm, T * mm).at((R + self.width / 2) * mm,
                                                                (self.start + length / 2) * mm, -T / 2 * mm)


def _tee(order: str, x: float = 0.0):
    class Tee(Assembly):
        def build(self):
            self.leg = weld.tube((-100 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=2 * R * mm, wall=WALL * mm)
            self.up = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 120 * mm, 0 * mm), od=2 * R * mm, wall=WALL * mm,
                                up=(0, 0, 1))
            self.g = Gusset().at(x * mm, 0 * mm, 0 * mm)
            if order == "tab":
                self.j = weld.tab(self.g, onto=self.leg)
            self.c = weld.cope(self.up, onto=self.leg, leg=2 * mm)
            if order == "cope":
                self.j = weld.tab(self.g, onto=self.leg)

        def checks(self):
            yield from weld.checks(self)

    return build(Tee(), STEEL)


@pytest.mark.parametrize("order", ["cope", "tab"])
def test_a_tab_beside_a_coped_joint_trims_its_bead(order):
    """Review: a bead was trimmed only by tubes, so a gusset beside the joint overlapped it (`parts-overlap`, its
    mass counted twice). Whichever call comes first, the plate trims the bead (by what they shared: the bead clear
    of the plate is the same less that) and the overlap check leaves the pair alone."""
    from aicad.kernel.faces import solids_of, volume
    from aicad.kernel.nondestructive import nd_common

    near, far = _tee(order), _tee(order, x=40.0)  # far: the plate clear of the bead, passed over
    for r in (near, far):
        assert not [d for d in r.diagnostics if d.code == "parts-overlap" or d.level == "error"], \
            [(d.code, d.message) for d in r.diagnostics if d.level != "info"]
        assert all(c.passed for c in r.checks), [c.message for c in r.checks if not c.passed]
    bead, plate = (near.built.children[n] for n in ("c_bead_leg", "g"))
    common = nd_common(bead.body.shape, plate.body.shape).Shape()
    assert sum(volume(s) for s in solids_of(common)) < 1e-6
    v_near, v_far = (volume(r.built.children["c_bead_leg"].local_body.shape) for r in (near, far))
    assert 5.0 < v_far - v_near < 15.0, (v_far, v_near)  # the 8.9mm³ the plate and the bead shared
    assert plate.part in near.built.children["c_bead_leg"].part.__dict__["_bead_against"]


@pytest.mark.parametrize("x, leg", [(0.0, 1.0), (-80.0, WALL)])
def test_a_tab_on_a_butted_tube_takes_the_wall_where_it_sits(x, leg):
    """Review: the tab's leg read the tube's `wall` (its butts') wherever the tab sat; in the middle of a
    double-butted tube it is the middle's wall, on a butt the butt's."""
    class Butted(Assembly):
        def build(self):
            self.leg = weld.tube((-100 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=2 * R * mm,
                                 wall=WALL * mm, butt=weld.Butt(1.0 * mm, length=40 * mm, taper=20 * mm))
            self.lug = Lug().at(x * mm, 0 * mm, 0 * mm)
            self.j = weld.tab(self.lug, onto=self.leg)

        def checks(self):
            yield from weld.checks(self)

    c = _joint(build(Butted(), STEEL))
    assert c.passed and f"leg about the thinner wall ({leg:.3g}mm)" in c.message, c.message
