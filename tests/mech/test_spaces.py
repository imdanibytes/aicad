"""Spaces (one motion state, W2 spec §2.5, #30, #82): `mech.poses_ok`, `mech.grid_ok`, `mech.Space` and
`mech.every_ok`.

The arm (#30's rig): two serial joints in the xy plane, the upper arm swinging 0 to 90deg about the shoulder at the
origin and carrying the forearm, which folds back 0 to 150deg about the elbow at the upper arm's end, one layer up. A
post stands in the forearm's layer where only the shoulder up AND the forearm folded back reach it: a sweep of either
joint alone (the other where built) passes, the grid and the named pose find the clash. `clear`: the forearm
folding to 120deg only, short of the post."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, SignedLength, build, deg, mm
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
    name = "grid(upper, fore)"  # named: this rig's poses fail, and the grid's heavy form would wait for them
    [fast], [heavy] = (build(rig(clear=True, lines=4), level=level, only=[name]).checks for level in ("fast", "heavy"))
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
    [sweep] = decl.sweeps  # one set of terms: a swing's lines
    assert isinstance(decl, Poses) and [label for label, _ in sweep.steps] == [
        "upper at 45deg, fore at 0deg", "upper at 0deg, fore at 0deg"]
    assert sweep.between is None and decl.levels == ("fast", "heavy")
    pairs = {frozenset((a.name, b.name)) for a, b in sweep.pairs}
    assert frozenset(("fore", "post")) in pairs and frozenset(("upper", "post")) in pairs
    assert len(grid.sweeps[0].steps) == 4 * 4  # 3 intervals, both ends (where built is an end)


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

    gap: SignedLength = 1 * mm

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
    clear = 0
    sign = 1
    unit = None  # the test's margins as Quantities of this unit (mm), else plain numbers
    heavy = None
    test_kind = "margin"

    def build(self):
        self.block = Plate()

    def checks(self):
        unit = 1 if self.unit is None else self.unit
        if self.test_kind == "margin":
            test = (lambda c: c["gap"] * unit) if self.sign > 0 else (lambda c: -c["gap"] * unit)
        else:
            test = lambda c: c["gap"] > 0
        yield mech.every_ok("gaps", GAPS, test, expect=self.expect, margin=self.margin, clear=self.clear, what="gap",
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


def test_every_ok_holds_failing_margins_to_margin_and_passing_ones_to_clear():
    """`margin=` binds the failing configurations alone (each fails by at least it) and `clear=` the passing ones (each
    passes by at least it): a wrong key blocked by 0.1mm says nothing of how far the true key clears."""
    assert configs(expect=2, margin=1, clear=1).passed
    assert configs(expect=2, margin=1.5, clear=0).passed is False
    assert configs(expect=2, margin=0, clear=1.5).passed is False
    failing = configs(expect=2, margin=1.5)
    assert "a failing gap 1 from passing, under the 1.5 margin= (gap=-1)" in failing.message, failing.message
    assert "a passing gap" not in failing.message, failing.message
    passing = configs(expect=2, clear=1.5)
    assert "a passing gap 1 from failing, under the 1.5 clear= (gap=1)" in passing.message, passing.message
    assert "a failing gap" not in passing.message, passing.message
    assert configs(expect=2, margin=1, clear=0.5).message.startswith("2 gaps of 4 pass")


@pytest.mark.parametrize("unit, margin, clear, ok", [
    (mm, 1 * mm, 1 * mm, True),  # lengths for a test of lengths
    (mm, 1, 0, False),  # a number for a test of lengths
    (None, 1 * mm, 0, False),  # a length for a test of numbers
    (mm, 0, 1 * deg, False),  # an angle for a test of lengths
    (mm, 0, 0, True),  # no band: any unit
])
def test_every_ok_holds_its_bands_to_the_tests_unit(unit, margin, clear, ok):
    c = configs(expect=2, unit=unit, margin=margin, clear=clear)
    assert c.passed is ok, c.message
    if not ok:
        assert c.code == "bad-check-args" and "give them in the test's unit" in c.message, (c.code, c.message)
    if unit is not None:
        assert "the passing gap of least margin: gap=1 at 1mm" in c.message, c.message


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
    ({"expect": "two"}, "expect=: one of one, all, none"), ({"margin": -1}, "margin=: how far past 0"),
    ({"margin": 3 * mm * mm}, "margin=: a length, an angle"), ({"clear": -1}, "clear=: how far past 0"),
    ({"clear": float("nan")}, "clear=: how far past 0"), ({"margin": 1 * mm, "clear": 1 * deg}, "in one unit"),
    ({"heavy": 3}, "heavy=: a function"),
    ({"k": 0}, "k=: how many"), ({"what": ""}, "what=: the word")])
def test_every_ok_refusals(kw, words):
    _refused(lambda: mech.every_ok.__wrapped__("x", GAPS, lambda c: 1, **kw), words)
    _refused(lambda: mech.every_ok.__wrapped__("x", [1, 2], lambda c: 1), "a mech.Space")
    _refused(lambda: mech.every_ok.__wrapped__("x", GAPS, 3), "test is a function")


# --- what poses read of turns_ok's sweeps (fix batch 3 of W2: bearing pairs, allows, each line's own terms) -----------


class Stopped(Assembly):
    """`tests.mech.test_nested.Bearing`'s lower arm, its stop fixed (no slide) at `height` up +y: at 22mm the bar
    `la` bears on it at the shoulder's -10deg end only (turns_ok forgives it there); at 30mm it overlaps the stop
    inside the range too, at -5deg, where no pose forgives it."""

    height = 22 * mm

    def build(self):
        from tests.mech import test_nested as nested

        self.ground = nested.link((0, -10), (0, 50), 0)
        self.la = nested.link(nested.G1, nested.E1, 6)
        self.lb = nested.link(nested.G2, nested.E2, 6)
        self.elbow_block = nested.link((100, -10), (100, 50), 0)
        self.stop = nested.Post().at(100 * mm, -45 * mm + self.height, 6.5 * mm)
        self.lower = mech.Linkage(self.ground, [
            mech.LinkPin("g1", self.ground, nested.G1, self.la, nested.G1),
            mech.LinkPin("g2", self.ground, nested.G2, self.lb, nested.G2),
            mech.LinkPin("e1", self.la, nested.E1, self.elbow_block, nested.E1),
            mech.LinkPin("e2", self.lb, nested.E2, self.elbow_block, nested.E2),
        ], drive="g1", range=nested.RANGE, at=0 * deg, name="shoulder", rides=[(self.la, self.stop)])

    def checks(self):
        yield mech.turns_ok(self, self.lower, name="turns")
        yield mech.grid_ok(self, [self.lower], lines=2, name="grid")
        yield mech.poses_ok(self, self.lower, at=[{self.lower: -10 * deg}, {self.lower: 40 * deg}],
                            names=["low end", "high end"], name="ends")
        yield mech.poses_ok(self, self.lower, at=[{self.lower: -5 * deg}], name="inside")


@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_a_linkages_bearing_pair_is_forgiven_at_its_range_end_as_turns_forgives_it(level):
    """Check levels: a grid at the range end may not fail where `turns_ok` passes (a stop the bar bears on there)."""
    got = checks(type("S", (Stopped,), {})(), level)
    for name in ("turns", "grid", "ends", "inside"):
        assert got[name].passed, (name, got[name].message)


@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_a_bearing_pair_is_read_as_any_pair_inside_the_range(level):
    got = checks(type("S", (Stopped,), {"height": 30 * mm})(), level)
    inside = got["inside"]
    assert not inside.passed and "shoulder at -5deg" in inside.message and "la" in inside.message \
        and "stop" in inside.message, inside.message


class Plunge(Assembly):
    """`tests.mech.test_turns_three_axes.Mill` with the pin's z slide plunging its tip 1mm into the board at its low end."""

    allow = None

    def build(self):
        from tests.mech import test_turns_three_axes as r1

        self.table = r1.Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = r1.Board()
        self.head = r1.Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = r1.Pin().at(0 * mm, 0 * mm, 50 * mm)

    def checks(self):
        z = mech.Slide(self.pin, along="+z", range=(-15 * mm, 0 * mm), at=0 * mm)
        allow = None if self.allow is None else [(self.pin, self.board, self.allow)]
        yield mech.turns_ok(self, z, allow=allow, name="turns")
        yield mech.grid_ok(self, [z], lines=1, allow=allow, name="grid")
        yield mech.poses_ok(self, z, at=[{z: -15 * mm}], allow=allow, name="pose")


@pytest.mark.parametrize("allow, passes", [(None, False), (2 * mm, True), (0.5 * mm, False)])
def test_poses_take_turns_allow(allow, passes):
    got = checks(type("P", (Plunge,), {"allow": allow})(), "heavy")
    for name in ("turns", "grid", "pose"):
        assert got[name].passed is passes, (name, got[name].message)


def test_every_field_of_turns_sweeps_is_carried_posed_left_or_refused():
    """A field added to `RigidSweep` must be placed in one of `spaces`' lists, so a pose family never drops a term of
    the sweep it reads (a bearing pair, an allow, a line's own clear) without a word."""
    import dataclasses

    from aicad.checks import RigidSweep
    from aicad.kits.mech import spaces

    placed = [*spaces.CARRIED, *spaces.POSED, *spaces.LEFT, *spaces.REFUSED, *spaces.DECLARATION]
    assert len(placed) == len(set(placed))
    assert set(placed) == {f.name for f in dataclasses.fields(RigidSweep)}
    assert set(spaces.TERMS) <= set(spaces.CARRIED)
