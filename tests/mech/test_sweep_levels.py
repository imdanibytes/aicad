"""Check levels T4 (spec `2026-11-22-aicad-check-levels-design.md` §2, §3): the sweeps (`RigidSweep`, `Swept`,
`mech.turns_ok`) graduated. Fast reads the rest and end poses, medium 12 steps per coordinate (and fast's rest pose),
neither bisecting; heavy is today's certified sweep. A lower level may miss a clash, never invent one: every fixture
here that fails at fast or medium fails at heavy, and the "no invented failures" fixtures pass at fast and medium
and fail at heavy only (a clash between the sampled poses).

The toys: a carriage on one slide past a thin post (`Line`), and a tool on a two-slide stage past a post (`Stage`),
both of axis-aligned boxes, so where they touch is plain arithmetic; and curved bodies built tangent at a pose none of
heavy's steps reads (`Pins`, `Balls`), a touch so brief along the stroke that only reading the rest pose finds it."""
import re

import pytest

from aicad import Angle, Assembly, Box, Cylinder, Datum, Length, Part, Revolve, SignedLength, Sketch, build, deg, mm
from aicad.checks import RigidSweep, Swept
from aicad.kits import mech
from aicad.levels import forms
from tests.mech.gears import Gear


class Blk(Part):
    """A box `sx` x `sy` x `sz`, centred on its origin in plan, z 0 to `sz`."""

    process = "cnc"
    material = "aluminium_6061"
    sx: Length = 4 * mm
    sy: Length = 4 * mm
    sz: Length = 4 * mm

    def build(self):
        self.body = Box(self.sx, self.sy, self.sz)


class Line(Assembly):
    """A 4mm carriage built at `home` on a slide 0 to 100mm along x, past a 2mm post at `post_x`: they touch with
    the carriage within 3mm of the post. Heavy samples 0, 10, ..., 100mm (10 steps)."""

    post_x: Length = 45 * mm
    home: Length = 0 * mm
    steps = None

    def build(self):
        self.car = Blk().at(self.home, 0 * mm, 0 * mm)
        self.post = Blk(sx=2 * mm, sy=20 * mm).at(self.post_x, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.car, along=(1, 0, 0), range=(0 * mm, 100 * mm), at=self.home)

    def checks(self):
        yield mech.turns_ok(self, self.slide, **({} if self.steps is None else {"steps": self.steps}))


class Stage(Assembly):
    """A tool carried by x (0 to 50mm) and y (0 to 50mm, on x's carriage), both built at 0, past a 2mm post at
    (`px`, `py`)."""

    px: SignedLength = 50 * mm
    py: SignedLength = 50 * mm

    def build(self):
        self.cx = Blk().at(0 * mm, 0 * mm, 20 * mm)
        self.cy = Blk().at(0 * mm, 0 * mm, 40 * mm)
        self.tool = Blk().at(0 * mm, 0 * mm, 0 * mm)
        self.post = Blk(sx=2 * mm, sy=2 * mm).at(self.px, self.py, 0 * mm)
        self.x = mech.Slide(self.cx, along=(1, 0, 0), range=(0 * mm, 50 * mm), at=0 * mm,
                            carried=[self.cy, self.tool])
        self.y = mech.Slide(self.cy, along=(0, 1, 0), range=(0 * mm, 50 * mm), at=0 * mm, carried=[self.tool])

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y])


def turns(assembly, level: str):
    """The turns check of `assembly` built at `level`."""
    result = build(assembly, level=level)
    [check] = [c for c in result.checks if c.name.startswith("turns")]
    return check


def at_levels(make) -> dict:
    return {level: turns(make(), level) for level in ("fast", "medium", "heavy")}


def never_invented(got: dict) -> None:
    """A failure at fast or medium is a failure at heavy (and at medium, for fast's)."""
    if got["fast"].status == "fail":
        assert got["medium"].status == "fail", got["medium"].message
    if got["fast"].status == "fail" or got["medium"].status == "fail":
        assert got["heavy"].status == "fail", got["heavy"].message


def test_the_sweeps_have_three_forms():
    for klass in (RigidSweep, Swept):
        assert [str(f) for f in forms(klass)] == ["fast", "medium", "heavy"]


def test_each_level_measures_its_own_form_and_says_it():
    got = at_levels(lambda: Line(post_x=200 * mm))  # nothing in the way
    for level, check in got.items():
        assert check.status == "pass" and check.level == level, check.message
    assert got["fast"].message.startswith("clear at the end poses (fast): clear at 2 steps"), got["fast"].message
    assert got["medium"].message.startswith("clear at 11 poses, not swept between them (medium)"), got["medium"].message
    assert "(fast)" not in got["heavy"].message and "(medium)" not in got["heavy"].message
    assert got["heavy"].message.startswith("clear at 11 steps"), got["heavy"].message


def test_no_invented_failure_a_clash_between_the_sampled_poses_only_heavy_finds():
    """The post at 45mm lies between heavy's samples at 40 and 50mm: fast (0, 100) and medium (heavy's 11 samples,
    never bisected) pass; heavy bisects and fails where they first touch, 42mm."""
    got = at_levels(lambda: Line(post_x=45 * mm))
    assert got["fast"].status == "pass" and got["medium"].status == "pass", (got["fast"].message,
                                                                              got["medium"].message)
    assert got["heavy"].status == "fail" and "at car at 42.03" in got["heavy"].message, got["heavy"].message
    never_invented(got)


def test_a_clash_at_a_medium_sample_fails_medium_and_heavy_not_fast():
    got = at_levels(lambda: Line(post_x=70 * mm))
    assert got["fast"].status == "pass", got["fast"].message
    assert got["medium"].status == "fail", got["medium"].message
    assert got["medium"].message.startswith("at car at 70mm, line.car and line.post touch or overlap"), \
        got["medium"].message
    assert got["medium"].message.endswith("(medium: found at a sampled pose)"), got["medium"].message
    never_invented(got)


def test_fast_fails_at_the_end_pose_naming_the_pose_and_the_parts():
    got = at_levels(lambda: Line(post_x=100 * mm))
    assert got["fast"].status == "fail" and got["fast"].level == "fast"
    assert re.match(r"at car at 100mm, line\.car and line\.post touch or overlap: .*\(fast: found at a sampled "
                    r"pose\)$", got["fast"].message), got["fast"].message
    never_invented(got)


def test_fast_and_medium_read_the_rest_pose_a_clash_where_it_is_built():
    """Built at 45mm, onto the post: no heavy sample (40, 50) is there, but heavy proves between them, so the rest
    pose is read at fast and medium alike, and heavy fails too."""
    got = at_levels(lambda: Line(post_x=45 * mm, home=45 * mm))
    assert got["fast"].message.startswith("at car at 45mm, line.car and line.post"), got["fast"].message
    assert got["medium"].message.startswith("at car at 45mm, line.car and line.post"), got["medium"].message
    never_invented(got)
    clear = at_levels(lambda: Line(post_x=200 * mm, home=45 * mm))
    assert clear["fast"].message.startswith("clear at the rest and end poses (fast): clear at 3 steps"), \
        clear["fast"].message
    assert clear["medium"].message.startswith("clear at 12 poses"), clear["medium"].message
    assert clear["heavy"].message.startswith("clear at 12 steps"), clear["heavy"].message  # its 11 and the rest pose


class Pin(Part):
    """A pin `r` in radius, 10mm long up z from its origin."""

    process = "cnc"
    material = "aluminium_6061"
    r: Length = 5 * mm

    def build(self):
        self.body = Cylinder(self.r, 10 * mm)


class Ball(Part):
    """A ball `r` in radius about its origin."""

    process = "cnc"
    material = "aluminium_6061"
    r: Length = 5 * mm

    def build(self):
        self.axial = Datum.frame(normal="-y")
        half = Sketch.path(start=(0 * mm, -self.r)).arc_to((0 * mm, self.r), through=(self.r, 0 * mm)).close()
        self.body = Revolve(half.on(self.axial))


class Pins(Assembly):
    """Two 10mm pins side by side across the stroke, built tangent at x = 33.3mm on a slide -50 to 50mm (heavy's
    steps every 10mm): they touch over a few microns of travel, under heavy's 0.1mm bisection."""

    def build(self):
        self.cx = Blk().at(33.3 * mm, 0 * mm, 40 * mm)
        self.pin = Pin().at(33.3 * mm, 0 * mm, 0 * mm)
        self.post = Pin().at(33.3 * mm, 10 * mm, 0 * mm)
        self.x = mech.Slide(self.cx, along=(1, 0, 0), range=(-50 * mm, 50 * mm), at=33.3 * mm, carried=[self.pin])

    def checks(self):
        yield mech.turns_ok(self, self.x)


class Balls(Assembly):
    """A ball on a two-slide stage built at (33.3, 12.7)mm under a ball it touches from below: every move of x or y
    parts them, so they touch at the rest pose alone. `ride`: y rides on the upper ball (the pair swept along x
    alone, y held where built)."""

    ride = False

    def build(self):
        self.cx = Blk().at(33.3 * mm, 12.7 * mm, 40 * mm)
        self.cy = Blk().at(33.3 * mm, 12.7 * mm, 60 * mm)
        self.tool = Ball().at(33.3 * mm, 12.7 * mm, 0 * mm)
        self.post = Ball().at(33.3 * mm, 12.7 * mm, 10 * mm)
        self.x = mech.Slide(self.cx, along=(1, 0, 0), range=(-50 * mm, 50 * mm), at=33.3 * mm,
                            carried=[self.cy, self.tool])
        self.y = mech.Slide(self.cy, along=(0, 1, 0), range=(-50 * mm, 50 * mm), at=12.7 * mm, carried=[self.tool],
                            rides=[self.post] if self.ride else [])

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y])


class RidingBalls(Balls):
    ride = True


@pytest.mark.parametrize("make", [Pins, Balls, RidingBalls], ids=["line", "stage", "riding"])
def test_a_touch_only_at_the_rest_pose_fails_every_level_heavy_too(make):
    """Built tangent between heavy's steps: fast and medium read the rest pose and fail, so heavy must too (§2: a
    lighter form never reports a failure heavy would not). Heavy reads the rest pose exactly, as a step of its own
    (a line of a box: each slide's rest pose on it)."""
    got = at_levels(make)
    for level, check in got.items():
        assert check.status == "fail", (level, check.message)
        assert check.message.startswith("at cx at 33.3mm"), (level, check.message)
        assert " and " in check.message and ".post touch or overlap" in check.message, (level, check.message)
    never_invented(got)


def test_medium_reads_12_steps_of_a_longer_sweep_and_heavy_all_of_them():
    long = type("Long", (Line,), {"steps": 30})
    got = at_levels(lambda: long(post_x=200 * mm))
    assert got["medium"].message.startswith("clear at 13 poses"), got["medium"].message
    assert got["heavy"].message.startswith("clear at 31 steps"), got["heavy"].message


def test_a_box_of_slides_fast_reads_each_slide_with_the_others_built_and_medium_their_corners():
    """The post at the far corner (50, 50): fast moves each slide with the other where built and misses it; medium
    holds the other at its ends too, and finds it; heavy fails."""
    got = at_levels(lambda: Stage(px=50 * mm, py=50 * mm))
    assert got["fast"].status == "pass" and "the others where built (fast)" in got["fast"].message, \
        got["fast"].message
    assert got["medium"].status == "fail", got["medium"].message
    assert got["medium"].message.startswith("at cx at 50mm, cy at 50mm, stage.tool and stage.post"), \
        got["medium"].message
    never_invented(got)


def test_a_box_of_slides_only_heavy_finds_a_clash_inside_the_box():
    got = at_levels(lambda: Stage(px=25 * mm, py=25 * mm))
    assert got["fast"].status == "pass" and got["medium"].status == "pass"
    assert got["heavy"].status == "fail", got["heavy"].message
    never_invented(got)


def test_a_box_of_slides_clash_at_a_slide_end_fails_every_level():
    got = at_levels(lambda: Stage(px=50 * mm, py=0 * mm))
    assert got["fast"].message.startswith("at cx at 50mm, cy at 0mm, stage.tool and stage.post"), got["fast"].message
    never_invented(got)


A, B = mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
SPUR = mech.Mesh(A, B)


class Gears(Assembly):
    """A spur pair in mesh (`tests/mech/test_train.py`'s), its wheel turned `misphase` off its meshing phase: a
    misphased tooth clashes at every sample."""

    misphase: Angle = 0 * deg

    def build(self):
        self.a = Gear(spec=A).at(0 * mm, 0 * mm)
        p = SPUR.pose_b()
        self.b = Gear(spec=B).at(p.u, p.v, p.n, turn=p.turn + self.misphase)

    def checks(self):
        yield mech.turns_ok(self.a, self.b, SPUR)


@pytest.mark.parametrize("misphase", [0, 6])
def test_a_gear_pair_fast_reads_its_built_pose_and_last_sample(misphase):
    got = at_levels(lambda: Gears(misphase=misphase * deg))
    if not misphase:
        assert all(c.status == "pass" for c in got.values()), {k: c.message for k, c in got.items()}
        assert got["fast"].message.startswith("clear at the built pose and the last sample (fast)"), \
            got["fast"].message
        assert got["medium"].message.startswith("clear at 5 of its samples (medium)"), got["medium"].message
    else:
        assert got["fast"].status == "fail" and got["fast"].code == "gear-interference", got["fast"].message
    never_invented(got)


def test_the_heavy_test_helper_skips_build_order_alone_and_refuses_any_other_unknown_name():
    """`tests.helpers.swept_in_full`: heavy without the default build_order, a model owing none built plainly, and a
    misspelt `only=` refused as a plain build refuses it."""
    from tests.helpers import swept_in_full

    at_heavy = swept_in_full(build)
    names = [c.name for c in at_heavy(Line(post_x=200 * mm)).checks]
    assert names == ["turns(car)"], names
    lone = at_heavy(Blk())  # a part: no build_order to skip
    assert not [d for d in lone.diagnostics if d.level == "error"], lone.diagnostics
    typo = at_heavy(Line(post_x=200 * mm), only=["turnz"])
    assert [d.code for d in typo.diagnostics if d.level == "error"] == ["unknown-check"], typo.diagnostics
