"""E1 amendment (e), the first gain (engine spec §2.1 "Nesting", §2.2): nested motions and mixed lists in one `turns`.

- **Nested linkages.** A `mech.Linkage` whose ground is a link another linkage moves (the depth lamp's upper arm on
  its elbow block): `place()` places its links relative to that ground as built, and in any pose its motions compose
  with the outer's (the outer moves the whole inner linkage rigidly, then the inner turns within it).
- **Mixed lists.** `turns_ok(self, [lower, upper])`, and any mix of Slides, Swings and Linkages: one check, each
  coordinate's line swept continuously at a grid of the others' values (ends and where they are built included), every
  moving body against the others and the still ones; a failure names the pose by every coordinate's value.

The rigs are small: a two-parallelogram arm (`Arm`) with a post its upper bar reaches only with both arms raised, so
only the mixed sweep finds it; a slide carrying a swing (`Carried`) whose arm reaches a wall only slid out and swung;
a swing carrying a linkage (`Tilted`), its poses only."""
import math

import pytest

from aicad import Angle, Assembly, Box, Datum, Part, build, deg, mm
from aicad.checks import Composed, Planar, Rotate, Shift, Swept
from aicad.kits import mech
from aicad.mechanism import Mech
from tests.mech.test_linkage import link
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

G1, G2 = (0.0, 0.0), (0.0, 40.0)  # the lower arm's pivots on the ground
E1, E2 = (100.0, 0.0), (100.0, 40.0)  # its pins on the elbow block, which the upper arm's pivots share
H1, H2 = (200.0, 0.0), (200.0, 40.0)  # the upper arm's pins on the head
RANGE = (-10 * deg, 40 * deg)


class Post(Part):
    """A 10 x 10 x 5mm block standing on its own origin."""

    def build(self):
        self.block = Box(10 * mm, 10 * mm, 5 * mm)


class Arm(Assembly):
    """Two parallelograms in the xy plane (normal +z), layers along z: the ground (z 0), the lower bars (z 6), the
    elbow block (z 0), the upper bar a (z -6) and b (z -12), the head (z -18). The upper linkage is grounded on the
    elbow block, which the lower one moves. `post`: a block in upper bar a's layer at (150, 126), which that bar
    reaches only with both arms near 40deg (not with either at 0); `clear`: the post moved out of reach."""

    shoulder: Angle = 0 * deg
    elbow: Angle = 0 * deg
    post = False
    clear = False

    def build(self):
        self.ground = link((0, -10), (0, 50), 0)
        self.la = link(G1, E1, 6)
        self.lb = link(G2, E2, 6)
        self.elbow_block = link((100, -10), (100, 50), 0)
        self.ua = link(E1, H1, -6)
        self.ub = link(E2, H2, -12)
        self.head = link((200, -10), (200, 50), -18)
        if self.post:
            self.block = Post().at(150 * mm, (180 if self.clear else 126) * mm, -5.5 * mm)
        self.lower = mech.Linkage(self.ground, [
            mech.LinkPin("g1", self.ground, G1, self.la, G1), mech.LinkPin("g2", self.ground, G2, self.lb, G2),
            mech.LinkPin("e1", self.la, E1, self.elbow_block, E1), mech.LinkPin("e2", self.lb, E2, self.elbow_block, E2),
        ], drive="g1", range=RANGE, at=self.shoulder, name="shoulder")
        self.lower.place()
        self.upper = mech.Linkage(self.elbow_block, [
            mech.LinkPin("u1", self.elbow_block, E1, self.ua, E1), mech.LinkPin("u2", self.elbow_block, E2, self.ub, E2),
            mech.LinkPin("h1", self.ua, H1, self.head, H1), mech.LinkPin("h2", self.ub, H2, self.head, H2),
        ], drive="u1", range=RANGE, at=self.elbow, name="elbow")
        self.upper.place()  # its ground placed by the lower one: its links placed on the elbow block as built

    def checks(self):
        yield mech.turns_ok(self, [self.lower, self.upper])
        yield mech.turns_ok(self, self.lower, name="lower alone")
        yield mech.turns_ok(self, self.upper, name="upper alone")


def _turn(axis, degrees, p):
    """`p` turned `degrees` about unit `axis` through the origin (Rodrigues)."""
    t = math.radians(degrees)
    dot = sum(a * b for a, b in zip(axis, p))
    cross = (axis[1] * p[2] - axis[2] * p[1], axis[2] * p[0] - axis[0] * p[2], axis[0] * p[1] - axis[1] * p[0])
    return tuple(p[i] * math.cos(t) + cross[i] * math.sin(t) + axis[i] * dot * (1 - math.cos(t)) for i in range(3))


def applied(motion, p):
    """A planar (or composed, in order) motion of the arm's own axes applied to point `p` by hand."""
    if isinstance(motion, Composed):
        for m in motion.motions:
            p = applied(m, p)
        return p
    assert isinstance(motion, Planar), motion
    rel = tuple(a - o for a, o in zip(p, motion.origin))
    return tuple(o + r + s for o, r, s in zip(motion.origin, _turn(motion.normal, motion.turn, rel), motion.shift))


def motion_of(moved, part):
    found = [m for u, m in moved.moves if u is part]
    assert len(found) == 1, (part, moved.moves)
    return found[0]


@pytest.mark.parametrize("shoulder, elbow", [(0, 0), (20, 0), (25, -7), (-10, 40)])
def test_the_upper_linkage_is_placed_on_its_ground_as_built(shoulder, elbow):
    arm = Arm(shoulder=shoulder * deg, elbow=elbow * deg).record()
    lo, up = arm.lower, arm.upper
    # its pins on the elbow block stand where the lower linkage puts the block's points
    for pin, point in (("u1", E1), ("u2", E2)):
        want = lo.world(*lo.point(arm.elbow_block, point))
        assert math.dist(up.world(*up.pin_point(pin)), want) < 1e-9
    # and the head where the upper bar's far end is, the elbow kept level
    a, b = math.radians(shoulder), math.radians(elbow)
    want = (100 * math.cos(a) + 100 * math.cos(b), 100 * math.sin(a) + 100 * math.sin(b), 0.0)
    assert math.dist(up.world(*up.pin_point("h1")), want) < 1e-9


@pytest.mark.parametrize("shoulder, elbow", [(0, 0), (20, 5)])
@pytest.mark.parametrize("q", [(0, 0), (40, 40), (-10, 25), (12.5, -10)])
def test_a_pose_moves_the_upper_arm_with_the_lower_then_within_it(shoulder, elbow, q):
    arm = Arm(shoulder=shoulder * deg, elbow=elbow * deg).record()
    lo, up = arm.lower, arm.upper
    m = Mech(arm, [lo, up])
    moved = m.moves(q)
    assert moved.label == f"shoulder at {q[0]:g}deg, elbow at {q[1]:g}deg"
    for part, p in ((arm.ua, (150.0, 3.0)), (arm.head, (200.0, 30.0)), (arm.ub, (120.0, 40.0))):
        built = up.world(*up.point(part, p))
        # by hand: where the upper linkage puts the point in the elbow block's frame, then the lower carries it
        want = lo.world(*lo.point(arm.elbow_block, up.point(part, p, q[1]), q[0]))
        assert math.dist(applied(motion_of(moved, part), built), want) < 1e-6, part
    for part, p in ((arm.la, (50.0, 0.0)), (arm.elbow_block, (100.0, 20.0))):
        built = lo.world(*lo.point(part, p))
        assert math.dist(applied(motion_of(moved, part), built), lo.world(*lo.point(part, p, q[0]))) < 1e-6


def test_the_built_pose_moves_nothing():
    arm = Arm(shoulder=15 * deg, elbow=-5 * deg).record()
    m = Mech(arm, [arm.lower, arm.upper])
    for _, motion in m.moves(m.built).moves:
        p = (37.0, -11.0, 4.0)
        assert math.dist(applied(motion, p), p) < 1e-9


def test_either_order_moves_alike():
    arm = Arm(shoulder=15 * deg).record()
    a, b = Mech(arm, [arm.lower, arm.upper]), Mech(arm, [arm.upper, arm.lower])
    pa = a.moves((30.0, 10.0))
    pb = b.moves((10.0, 30.0))
    for part in (arm.ua, arm.head, arm.la):
        p = (123.0, 4.0, -2.0)
        assert math.dist(applied(motion_of(pa, part), p), applied(motion_of(pb, part), p)) < 1e-9


def test_the_mixed_sweep_is_one_check_of_lines():
    arm = type("A", (Arm,), {"post": True})().record()
    sweep = mech.turns_ok(arm, [arm.lower, arm.upper])
    assert isinstance(sweep, Swept) and sweep.name == "turns(shoulder, elbow)"
    labels = [label for s in sweep.sweeps for label, _ in s.steps]
    assert "shoulder at 40deg, elbow at 40deg" in labels
    assert all(s.between is not None and s.ts for s in sweep.sweeps)


def _checks(**kw):
    result = build(type("A", (Arm,), kw)())
    return {c.name: c for c in result.checks}


def test_only_the_mixed_sweep_finds_the_post():
    checks = _checks(post=True)
    assert checks["lower alone"].passed, checks["lower alone"].message
    assert checks["upper alone"].passed, checks["upper alone"].message
    mixed = checks["turns(shoulder, elbow)"]
    assert not mixed.passed
    assert "block" in mixed.message and "ua" in mixed.message, mixed.message
    assert "shoulder at 40deg" in mixed.message or "elbow at 40deg" in mixed.message, mixed.message
    assert "shoulder at" in mixed.message and "elbow at" in mixed.message, mixed.message


def test_the_mixed_sweep_passes_with_the_post_clear():
    checks = _checks(post=True, clear=True)
    mixed = checks["turns(shoulder, elbow)"]
    assert mixed.passed, mixed.message


# --- a slide carrying a swing ---------------------------------------------------------------------------------------


class Bar(Part):
    """An 80 x 10 x 10mm arm along its own +x from its pivot, a frame port there (normal +z)."""

    def build(self):
        self.body = Box(80 * mm, 10 * mm, 10 * mm).at(40 * mm, 0 * mm, 0 * mm)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.port("pivot", self.pivot_frame)


class Carriage(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Carried(Assembly):
    """A carriage sliding 0 to 60mm along +x, an arm on it swinging 0 to 90deg about +z (along +x at 0), a wall post
    at (60, 75) in the arm's layer: reached only slid out and swung up. `listed`: the arm in the slide's `carried=`
    (else the swing rides on the carriage, `rides=`); `clear`: the post out of reach."""

    listed = False
    clear = False

    def build(self):
        self.carriage = Carriage().at(0 * mm, 0 * mm, 0 * mm)
        self.arm = Bar().at(0 * mm, 0 * mm, 20 * mm)
        self.wall = Post().at(60 * mm, (100 if self.clear else 75) * mm, 18 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 60 * mm),
                                carried=[self.arm] if self.listed else [])
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 90 * deg),
                                rides=[] if self.listed else [self.carriage])

    def checks(self):
        yield mech.turns_ok(self, [self.slide, self.swing])
        yield mech.turns_ok(self, self.slide, name="slide alone")
        yield mech.turns_ok(self, self.swing, name="swing alone")


@pytest.mark.parametrize("listed", [False, True])
def test_a_slide_carries_a_swing(listed):
    rig = type("C", (Carried,), {"listed": listed})().record()
    m = Mech(rig, [rig.slide, rig.swing])
    moved = m.moves((60.0, 90.0))
    arm = motion_of(moved, rig.arm)
    # the arm turned about its pivot as built, then carried along the slide
    assert isinstance(arm, Composed) and isinstance(arm.motions[0], Rotate) and isinstance(arm.motions[1], Shift)
    assert arm.motions[1].vector == pytest.approx((60.0, 0.0, 0.0))
    assert motion_of(moved, rig.carriage).vector == pytest.approx((60.0, 0.0, 0.0))


@pytest.mark.parametrize("listed", [False, True])
def test_only_the_mixed_sweep_finds_the_wall(listed):
    checks = {c.name: c for c in build(type("C", (Carried,), {"listed": listed})()).checks}
    assert checks["slide alone"].passed, checks["slide alone"].message
    assert checks["swing alone"].passed, checks["swing alone"].message
    mixed = checks["turns(carriage, arm)"]
    assert not mixed.passed and "wall" in mixed.message and "arm" in mixed.message, mixed.message
    assert "carriage at" in mixed.message and "arm at" in mixed.message, mixed.message


def test_the_slide_and_swing_pass_with_the_wall_clear():
    checks = {c.name: c for c in build(type("C", (Carried,), {"clear": True})()).checks}
    assert checks["turns(carriage, arm)"].passed, checks["turns(carriage, arm)"].message


def test_the_mixed_pass_says_what_it_proves():
    message = build(type("C", (Carried,), {"clear": True})()).checks[0].message
    assert message.startswith("clear: each pair proved clear continuously along each coordinate"), message
    assert "sampled, not proved" in message and "every 1/4 of the range and where built" in message, message


# --- a swing carrying a linkage (poses only) ------------------------------------------------------------------------


class Tilted(Assembly):
    """A plate swinging about its pivot (+z, at the origin), a four-bar in the xy plane grounded on it."""

    def build(self):
        self.plate = Bar().at(0 * mm, 0 * mm, -20 * mm)
        self.crank = link((0, 0), (40, 80), 6)
        self.coupler = link((40, 80), (190, 110), 12)
        self.rocker = link((200, 0), (190, 110), 6)
        self.swing = mech.Swing(self.plate, about=self.plate.pivot, range=(0 * deg, 30 * deg))
        self.lk = mech.Linkage(self.plate, [
            mech.LinkPin("a", self.plate, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("c", self.crank, (40, 80), self.coupler, (40, 80)),
            mech.LinkPin("d", self.coupler, (190, 110), self.rocker, (190, 110)),
            mech.LinkPin("b", self.rocker, (200, 0), self.plate, (200, 0))],
            drive="a", range=(-20 * deg, 40 * deg), name="crank")


def test_a_swing_carries_a_linkage():
    rig = Tilted().record()
    m = Mech(rig, [rig.swing, rig.lk])
    moved = m.moves((30.0, 25.0))
    coupler = motion_of(moved, rig.coupler)
    assert isinstance(coupler, Composed)
    assert isinstance(coupler.motions[0], Planar) and isinstance(coupler.motions[1], Rotate)
    assert coupler.motions[1].degrees == 30.0 and coupler.motions[0] == rig.lk.planar(rig.coupler, 25.0)
    assert motion_of(moved, rig.plate).degrees == 30.0


def test_the_sampler_walks_each_line_on_a_grid_of_the_others():
    arm = Arm().record()
    m = Mech(arm, [arm.lower, arm.upper])
    assert m.grid_values(0, 2) == (-10.0, 0.0, 15.0, 40.0)  # both ends, 2 intervals, and where it is built
    poses = m.poses(steps=2, lines=2)
    assert len(poses) == 2 * 4 * 3
    along = [p.q for p in poses[:12]]  # the shoulder's lines, the elbow held at each of its values
    assert [q[1] for q in along[::3]] == [-10.0, 0.0, 15.0, 40.0]
    assert [q[0] for q in along[:3]] == [-10.0, 15.0, 40.0]
    assert poses[5].label == "shoulder at 40deg, elbow at 0deg"


# --- a swing riding the top carriage of a slide stack ---------------------------------------------------------------


class Stack(Assembly):
    """An x carriage carrying a y carriage, an arm swinging on the y carriage (`rides=`): the arm must move with
    both slides, the outer one included (slides on slides have no parent of their own)."""

    def build(self):
        self.xcar = Carriage().at(0 * mm, 0 * mm, 0 * mm)
        self.ycar = Carriage().at(0 * mm, 0 * mm, 10 * mm)
        self.arm = Bar().at(0 * mm, 0 * mm, 20 * mm)
        self.x = mech.Slide(self.xcar, along="+x", range=(0 * mm, 60 * mm), carried=[self.ycar])
        self.y = mech.Slide(self.ycar, along="+y", range=(0 * mm, 60 * mm), rides=[self.xcar])
        self.sw = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 90 * deg), rides=[self.ycar])


def _shift_of(motion):
    """The summed shift of a motion's Shift parts (a Rotate at 0deg moves nothing)."""
    parts = motion.motions if isinstance(motion, Composed) else (motion,)
    total = [0.0, 0.0, 0.0]
    for p in parts:
        if isinstance(p, Shift):
            total = [a + b for a, b in zip(total, p.vector)]
    return tuple(total)


@pytest.mark.parametrize("q, want", [((50.0, 0.0, 0.0), (50.0, 0.0, 0.0)), ((50.0, 30.0, 0.0), (50.0, 30.0, 0.0)),
                                     ((0.0, 30.0, 0.0), (0.0, 30.0, 0.0))])
def test_a_swing_on_the_top_carriage_of_a_slide_stack_moves_with_both_slides(q, want):
    rig = Stack().record()
    moved = Mech(rig, [rig.x, rig.y, rig.sw]).moves(q)
    assert _shift_of(motion_of(moved, rig.ycar)) == pytest.approx(want)
    assert _shift_of(motion_of(moved, rig.arm)) == pytest.approx(want)


# --- a linkage grounded on a part a joint places ---------------------------------------------------------------------


class Jointed(Assembly):
    """The four-bar of `Tilted`, its ground plate placed by `joint()` on a base: `place()` refuses it plainly."""

    def build(self):
        from aicad import joint

        self.base = Bar()
        self.plate = Bar()
        joint(self.base.pivot, self.plate.pivot, offset=(0 * mm, 0 * mm, 20 * mm))
        self.crank = link((0, 0), (40, 80), 6)
        self.coupler = link((40, 80), (190, 110), 12)
        self.rocker = link((200, 0), (190, 110), 6)
        self.lk = mech.Linkage(self.plate, [
            mech.LinkPin("a", self.plate, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("c", self.crank, (40, 80), self.coupler, (40, 80)),
            mech.LinkPin("d", self.coupler, (190, 110), self.rocker, (190, 110)),
            mech.LinkPin("b", self.rocker, (200, 0), self.plate, (200, 0))],
            drive="a", range=(-20 * deg, 40 * deg), name="crank")
        self.lk.place()


def test_a_linkage_grounded_on_a_jointed_part_is_refused_plainly():
    from aicad.errors import AicadError

    with pytest.raises(AicadError) as err:
        Jointed().record()
    assert "joint()" in str(err.value) and "place()" in str(err.value) and ".at()" in str(err.value), str(err.value)
    assert "already placed" not in str(err.value), str(err.value)


# --- a linkage's bearing pair on another coordinate's line ------------------------------------------------------------


class Bearing(Assembly):
    """The lower arm of `Arm`, built at 0deg, its bar `la` declared to bear on a stop (`rides=`) that a slide moves up
    +y toward it: at the shoulder's -10deg end and the stop slid to 22mm they overlap. Along the shoulder (the stop
    held at 22mm) that is the bearing pose at its range end, forgiven; along the stop's slide it is a clash."""

    def build(self):
        self.ground = link((0, -10), (0, 50), 0)
        self.la = link(G1, E1, 6)
        self.lb = link(G2, E2, 6)
        self.elbow_block = link((100, -10), (100, 50), 0)
        self.stop = Post().at(100 * mm, -45 * mm, 6.5 * mm)
        self.lower = mech.Linkage(self.ground, [
            mech.LinkPin("g1", self.ground, G1, self.la, G1), mech.LinkPin("g2", self.ground, G2, self.lb, G2),
            mech.LinkPin("e1", self.la, E1, self.elbow_block, E1), mech.LinkPin("e2", self.lb, E2, self.elbow_block, E2),
        ], drive="g1", range=RANGE, at=0 * deg, name="shoulder", rides=[(self.la, self.stop)])
        self.slide = mech.Slide(self.stop, along="+y", range=(0 * mm, 22 * mm))

    def checks(self):
        yield mech.turns_ok(self, [self.lower, self.slide])
        yield mech.turns_ok(self, self.lower, name="lower alone")
        yield mech.turns_ok(self, self.slide, name="slide alone")


def test_a_bearing_pair_bears_only_on_its_own_linkages_lines():
    checks = {c.name: c for c in build(Bearing()).checks}
    assert checks["lower alone"].passed and checks["slide alone"].passed
    mixed = checks["turns(shoulder, stop)"]
    assert not mixed.passed, mixed.message
    assert "shoulder at -10deg" in mixed.message and "la" in mixed.message and "stop" in mixed.message, mixed.message


# --- the bisection's bound per pair (E1 speed (a)) --------------------------------------------------------------------


def test_a_pair_is_bound_by_its_own_units_rates():
    from aicad.kernel.measure.sweep import _pair_scale

    decl = type("D", (), {"stroke": 10.0})()
    rates = {"a": 4.0, "b": 3.0, "held": 0.0}
    moving = {"a", "b", "held", "unrated"}
    assert _pair_scale(decl, rates, "a", "b", moving, set()) == 7.0  # both move: their rates summed, not 2 x 10
    assert _pair_scale(decl, rates, "a", "held", moving, set()) == 4.0  # held along this line: 0, not doubled
    assert _pair_scale(decl, rates, "a", "still", moving, set()) == 4.0  # moves at no step
    assert _pair_scale(decl, rates, "a", "unrated", moving, set()) == 14.0  # moves, no rate: the largest
    assert _pair_scale(decl, rates, "x", "y", moving, set()) == 10.0  # neither known: the largest, as before
    assert _pair_scale(decl, rates, "a", "b", moving, {"b"}) == 20.0  # a re-solved band: as before, doubled
    assert _pair_scale(decl, None, "a", "b", moving, set()) == 20.0  # no rates (a slide): as before


def test_a_mixed_line_names_the_units_it_holds():
    arm = Arm().record()
    sweep = mech.turns_ok(arm, [arm.lower, arm.upper])
    lower = [s for s, w in zip(sweep.sweeps, sweep.what) if w.startswith("along shoulder")][0]
    upper = [s for s, w in zip(sweep.sweeps, sweep.what) if w.startswith("along elbow")][0]
    held = {id(u) for parts, w, s, *_ in upper.planar[3] if w == s == 0.0 for u in parts}
    assert {id(arm.la), id(arm.lb), id(arm.elbow_block)} <= held  # the lower arm stands still along the elbow
    assert not any(w == s == 0.0 for _, w, s, *_ in lower.planar[3])  # along the shoulder everything moves


# --- a check worker's key (the check pool) -----------------------------------------------------------------------------


def test_a_linkages_check_key_holds_no_ids():
    """A check worker rebuilds the tree and keys each check it measures; a key the parent's does not match ends the
    worker (exit 6) and the parent measures its share. A linkage kept its carried parts (its pins' bolts) by id(link),
    which differ between processes, so a mixed sweep was never spread. Its key reads the links themselves now."""
    import json

    from aicad.check_cache import _canon, _Context

    class Keyed(Arm):
        def build(self):
            super().build()
            self.keyed = mech.Linkage(self.ground, self.lower.pins, drive="g1", range=RANGE, at=0 * deg,
                                      carried={self.la: [self.ground]}, guess={self.lb: (0 * mm, 0 * mm, 0 * deg)})

    rig = Keyed().record()
    lk = rig.keyed
    assert lk.carried[id(rig.la)] == (rig.ground,) and lk.guess[id(rig.lb)] == (0.0, 0.0, 0.0)
    text = json.dumps(_canon(lk, _Context(rig)))
    for link in (rig.ground, rig.la, rig.lb, rig.elbow_block):
        assert str(id(link)) not in text


def test_solving_a_pose_leaves_a_mixed_sweeps_key_as_it_was():
    """A worker keys each task before it measures it: the key of the mixed sweep must not change once a line was
    measured (a linkage's solve cache was part of it, so the worker quit after its first line)."""
    import json

    from aicad.check_cache import _canon, _Context

    arm = Arm().record()
    sweep = mech.turns_ok(arm, [arm.lower, arm.upper])
    before = json.dumps(_canon(sweep, _Context(arm)))
    for s in sweep.sweeps:
        s.between(0.37)
    assert json.dumps(_canon(sweep, _Context(arm))) == before
