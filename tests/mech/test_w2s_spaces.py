"""Spaces (one motion state, W2 spec §2.5, #30, #82): `mech.poses_ok`, `mech.grid_ok`, `mech.Space` and
`mech.every_ok`.

The arm (#30's rig): two serial joints in the xy plane, the upper arm swinging 0 to 90deg about the shoulder at the
origin and carrying the forearm, which folds back 0 to 150deg about the elbow at the upper arm's end, one layer up. A
post stands in the forearm's layer where only the shoulder up AND the forearm folded back reach it: a sweep of either
joint alone (the other where built) passes, the grid and the named pose find the clash. `clear`: the forearm
folding to 120deg only, short of the post."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech.spaces import Every, EveryHeavy, Poses, scan
from tests.helpers import swept_in_full


class Bar(Part):
    length: Length = 100 * mm

    def build(self):
        self.body = Box(self.length, 10 * mm, 10 * mm).at(self.length / 2, 0 * mm, 0 * mm)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.port("pivot", self.pivot_frame)


class Post(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 10 * mm)


class Arm(Assembly):
    """The module docstring's arm. `clear`: the forearm folds to 120deg only, short of the post; `tied`: a bar on a
    pivot of its own (not carried) turned 5/3 of the upper arm's turn, reaching the post at 150deg."""

    clear = False
    tied = False
    lines = 2

    def build(self):
        self.upper = Bar(length=100 * mm)
        self.fore = Bar(length=80 * mm).at(100 * mm, 0 * mm, 12 * mm)
        if self.tied:  # a bar on its own pivot turned 5/3 of the shoulder's turn: one free coordinate
            self.post = Post().at(40 * mm, 35 * mm, 12 * mm)
            self.shoulder = mech.Swing(self.upper, about=self.upper.pivot, range=(0 * deg, 90 * deg))
            self.elbow = mech.Swing(self.fore, about=self.fore.pivot, range=None)
            mech.tie(self.elbow, to=self.shoulder, ratio=5 / 3)
            return
        self.post = Post().at(-30 * mm, 50 * mm, 12 * mm)
        self.shoulder = mech.Swing(self.upper, about=self.upper.pivot, range=(0 * deg, 90 * deg),
                                   carried=[self.fore])
        self.elbow = mech.Swing(self.fore, about=self.fore.pivot, range=(0 * deg, (120 if self.clear else 150) * deg),
                                at=0 * deg, rides=[self.upper])

    def checks(self):
        if not self.tied:
            yield mech.grid_ok(self, [self.shoulder, self.elbow], lines=self.lines)
            yield mech.poses_ok(self, [self.shoulder, self.elbow],
                                at=[{self.shoulder: 90 * deg}, {self.elbow: 150 * deg},
                                    {self.shoulder: 90 * deg, self.elbow: 150 * deg}],
                                names=["up", "folded", "up and folded"])
            yield mech.turns_ok(self, self.shoulder, name="shoulder alone")
            yield mech.turns_ok(self, self.elbow, name="elbow alone")
        else:
            yield mech.poses_ok(self, [self.elbow], at=[{self.elbow: 75 * deg}, {self.elbow: 150 * deg}],
                                name="tied poses")


def rig(**kw):
    return type("Arm", (Arm,), kw)()


def checks(r, level="fast"):
    got = (swept_in_full(build)(r) if level == "heavy" else build(r, level=level))
    return {c.name: c for c in got.checks}


@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_the_grid_finds_the_clash_neither_joint_alone_does(level):
    found = checks(rig(), level)
    assert found["shoulder alone"].passed and found["elbow alone"].passed
    grid = found["grid(upper, fore)"]
    assert not grid.passed and grid.level == level
    assert grid.message.startswith("8 of 9 grid points clear; upper at 90deg, fore at 150deg: arm.fore and arm.post "
                                   "touch or overlap"), grid.message


@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_named_poses_count_and_name_the_failing_one(level):
    poses = checks(rig(), level)["poses(upper, fore)"]
    assert not poses.passed
    assert poses.message.startswith("2 of 3 poses clear; up and folded (upper at 90deg, fore at 150deg): arm.fore and "
                                    "arm.post touch or overlap"), poses.message


@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_a_clear_grid_names_its_closest_pair_and_pose(level):
    grid = checks(rig(clear=True, lines=4), level)["grid(upper, fore)"]
    assert grid.passed, grid.message
    assert grid.message.startswith("all 25 grid points clear"), grid.message
    a, b, d, at = grid.closest
    assert {a, b} == {"arm.fore", "arm.post"} and float(d.value) == pytest.approx(float(grid.measured.value))
    assert at in grid.message and float(d.value) > 0


def test_the_two_forms_agree_on_the_closest_reading():
    fast = checks(rig(clear=True, lines=4), "fast")["grid(upper, fore)"]
    heavy = checks(rig(clear=True, lines=4), "heavy")["grid(upper, fore)"]
    assert fast.closest[:2] == heavy.closest[:2] and fast.closest[3] == heavy.closest[3]
    assert float(fast.closest[2].value) == pytest.approx(float(heavy.closest[2].value), abs=1e-9)
    assert "every pair read exactly" in heavy.message and "pairs past the margin skipped" in fast.message


def test_a_tied_motions_value_is_read_back_through_its_tie():
    poses = checks(rig(tied=True))["tied poses"]
    # fore at 150deg is the shoulder at 90deg (5/3 of it): the bar on the post
    assert not poses.passed and poses.message.startswith("1 of 2 poses clear; upper at 90deg"), poses.message


def test_the_declaration_holds_one_pose_per_entry_with_turns_pairs():
    r = rig().record()
    from aicad.run_context import checking_part

    token = checking_part.set(r)
    try:
        decl = mech.poses_ok(r, [r.shoulder, r.elbow], at=[{r.shoulder: 45 * deg}, {}])
        grid = mech.grid_ok(r, [r.shoulder, r.elbow], lines=3)
    finally:
        checking_part.reset(token)
    assert isinstance(decl, Poses) and [label for label, _ in decl.sweep.steps] == [
        "upper at 45deg, fore at 0deg", "upper at 0deg, fore at 0deg"]
    assert decl.sweep.between is None and decl.levels == ("fast", "heavy")
    pairs = {frozenset((a.name, b.name)) for a, b in decl.sweep.pairs}
    assert frozenset(("fore", "post")) in pairs and frozenset(("upper", "post")) in pairs
    assert len(grid.sweep.steps) == 4 * 4  # 3 intervals, both ends (where built is an end)


def _refused(fn, words):
    with pytest.raises(ModelError, match=words):
        fn()


def test_its_refusals():
    r = rig().record()
    from aicad.run_context import checking_part

    token = checking_part.set(r)
    try:
        s, e = r.shoulder, r.elbow
        _refused(lambda: mech.poses_ok.__wrapped__(r, [s, e], at=[{s: 10 * mm}]), "expected an angle")
        _refused(lambda: mech.poses_ok.__wrapped__(r, [s, e], at=[{s: 100 * deg}]), "outside its range 0 to 90deg")
        _refused(lambda: mech.poses_ok.__wrapped__(r, [s], at=[{e: 10 * deg}]), "no motion of these")
        _refused(lambda: mech.poses_ok.__wrapped__(r, [s, e], at=[]), "a list of poses")
        _refused(lambda: mech.poses_ok.__wrapped__(r, [s, e], at=[{}], names=["a", "b"]), "a name for each of the 1")
        _refused(lambda: mech.grid_ok.__wrapped__(r, [s, e], lines=0), "at least 1")
        _refused(lambda: mech.grid_ok.__wrapped__(r, [s, e], lines=80), "more than 4096")
    finally:
        checking_part.reset(token)
    _refused(lambda: mech.poses_ok.__wrapped__(r, [r.shoulder], at=[{}]), "in its checks")


# ---- spaces of configurations -----------------------------------------------------------------------------------


def test_a_space_is_its_filtered_product_in_order():
    space = mech.Space(params={"a": range(3), "b": [10, 20]}, where=lambda c: c["a"] != 1)
    assert list(space) == [{"a": 0, "b": 10}, {"a": 0, "b": 20}, {"a": 2, "b": 10}, {"a": 2, "b": 20}]
    assert len(space) == 4 and len(mech.Space(params={"x": range(5)})) == 5


@pytest.mark.parametrize("params, words", [({}, "a dict of name to values"), ({"a": 3}, "must be iterable"),
                                           ({"a": []}, "has no values"), ({1: [1]}, "each name a string")])
def test_a_bad_space_is_refused(params, words):
    _refused(lambda: mech.Space(params=params), words)


def test_scan_counts_and_keeps_the_nearest_each_side():
    space = mech.Space(params={"x": range(-5, 6)})
    got = scan(space, lambda c: c["x"] - 0.5, 2)  # 0.5 .. 4.5 pass
    assert (got.total, got.passing) == (11, 5)
    assert [m for m, _, _ in got.least] == [0.5, 1.5] and [m for m, _, _ in got.closest] == [-0.5, -1.5]
    flags = scan(space, lambda c: c["x"] % 2 == 0, 2)
    assert flags.passing == 5 and not flags.margins and [c["x"] for _, _, c in flags.least] == [-4, -2]


class Plate(Part):
    """A 10mm cube at x = `x0`."""

    x0: Length = 0 * mm

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(self.x0, 0 * mm, 0 * mm)


class Pair(Assembly):
    """Two cubes `gap` apart along x (under 0: overlapping by that much)."""

    gap: Length = 1 * mm

    def build(self):
        self.a = Plate()
        self.b = Plate(x0=10 * mm + self.gap)


GAPS = mech.Space(params={"gap": [-2, -1, 1, 3]})


def _gaps(c):
    return Pair(gap=c["gap"] * mm)


class Configs(Assembly):
    """An assembly whose checks read `GAPS` as told by its class attributes."""

    expect = "all"
    margin = 0
    sign = 1
    heavy = None
    test_kind = "margin"

    def build(self):
        self.block = Plate()

    def checks(self):
        if self.test_kind == "margin":
            test = (lambda c: c["gap"]) if self.sign > 0 else (lambda c: -c["gap"])
        else:
            test = lambda c: c["gap"] > 0
        yield mech.every_ok("gaps", GAPS, test, expect=self.expect, margin=self.margin, what="gap",
                            heavy=_gaps if self.heavy else None)


def configs(level="fast", **kw):
    got = build(type("C", (Configs,), kw)(), level=level, only=["gaps"])
    [c] = got.checks
    return c


@pytest.mark.parametrize("expect, ok", [("all", False), ("none", False), (2, True), ("one", False), (3, False)])
def test_every_ok_holds_the_count_to_expect(expect, ok):
    c = configs(expect=expect)
    assert c.passed is ok and c.measured == 2, c.message
    assert c.message.startswith("2 gaps of 4 pass; the passing gap of least margin: gap=1 at 1"), c.message
    assert "the closest failing gap: gap=-1 at -1" in c.message


def test_every_ok_holds_each_margin_clear_of_its_band():
    assert configs(expect=2, margin=1).passed
    fails = configs(expect=2, margin=1.5)
    assert not fails.passed and "a passing gap 1 from failing, under the 1.5 margin (gap=1)" in fails.message
    assert "a failing gap 1 from passing, under the 1.5 margin (gap=-1)" in fails.message


def test_a_bool_test_counts_with_no_margins():
    c = configs(expect=2, test_kind="bool")
    assert c.passed and "the passing gaps of least margin" not in c.message and " at " not in c.message, c.message


def test_the_heavy_form_builds_and_agrees():
    fast = configs(expect=2, heavy=True)
    assert fast.passed and fast.level == "fast" and "built" not in fast.message
    heavy = configs("heavy", expect=2, heavy=True)
    assert heavy.passed and heavy.level == "heavy", heavy.message
    assert heavy.message.endswith("built: 2 passing clear, 2 failing overlapping, as the test says")


def test_the_heavy_form_names_a_configuration_the_geometry_disagrees_with():
    wrong = configs("heavy", expect=2, sign=-1, heavy=True)  # the test says an overlap passes
    assert not wrong.passed and "but the passing gap gap=-1 builds with parts overlapping" in wrong.message, \
        wrong.message


def test_every_ok_without_heavy_has_the_fast_form_alone():
    assert Every.levels == ("fast",) and EveryHeavy.levels == ("fast", "heavy")


@pytest.mark.parametrize("kw, words", [
    ({"expect": "two"}, "expect=: one of one, all, none"), ({"margin": -1}, "margin=: how far clear"),
    ({"margin": 3 * mm * mm}, "margin=: a length, an angle"), ({"heavy": 3}, "heavy=: a function"),
    ({"k": 0}, "k=: how many"), ({"what": ""}, "what=: the word")])
def test_every_ok_refusals(kw, words):
    _refused(lambda: mech.every_ok.__wrapped__("x", GAPS, lambda c: 1, **kw), words)
    _refused(lambda: mech.every_ok.__wrapped__("x", [1, 2], lambda c: 1), "a mech.Space")
    _refused(lambda: mech.every_ok.__wrapped__("x", GAPS, 3), "test is a function")
