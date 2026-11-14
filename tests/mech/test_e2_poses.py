"""E2 (engine spec §2.2, §4): `cables_ok(by=)`, `reach(at=)` and `render --animate` walk the mechanism's poses, for
any kind it samples itself (`MotionKind.posed`) and for mixed and nested motions.

- **cables_ok over a linkage**: a cable from a four-bar's coupler, from the head of a two-arm linkage grounded on
  another's link (the depth lamp's arms, `test_e1_nested.Arm`), and from an arm a slide carries swinging: each span's
  sampled worst and shortest are its length solved with the parts moved there by hand (`Mech.moves`, the kernel's
  transform, `cables.path.span`), the bound on top of the worst; and every hand-solved pose of a grid lies within
  them.
- **the depth lamp** (`tests/fixtures/lamp_probe`, the probe's cable test): its cable checked over both arms, its
  worst and shortest the lamp built at those poses.
- **reach(at=)**: positions of nested linkages listed in either order move each unit as the mechanism's pose does;
  a `Posed` is a position.
- **animate**: a frame of nested linkages is the mechanism's pose.
"""
import math
import shutil
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, Part, build, build_file, deg, mm, reach
from aicad.cables.path import Way, span
from aicad.kits import mech
from aicad.mechanism import Mech, together
from aicad.parts import Cable, CableSpec, cables_ok
from tests.mech.test_e1_nested import (
    E1, E2, G1, G2, H1, H2, RANGE, Arm, Bar, Carriage, Post, applied, motion_of,
)
from tests.mech.test_linkage import A, B, C, D, Link, link

REPO = Path(__file__).resolve().parents[2]
SPEC = CableSpec(name="E2_2X05", od=5 * mm, cores=2, k_moving=7.5, k_fixed=4, source="a test flex (assumed)")


class Tip(Link):
    """A link bar with a frame port `j` at its far end (x1, y1), on its top face, the cable leaving along +z."""

    def build(self):
        super().build()
        self.j_frame = Datum.frame(at=(self.x1, self.y1, self.z0 + 5 * mm), normal="+z")
        self.port("j", self.j_frame)


def tip(a, b, z0):
    return Tip(x0=a[0] * mm, y0=a[1] * mm, x1=b[0] * mm, y1=b[1] * mm, z0=z0 * mm)


class Anchor(Part):
    """A still 10mm block with a frame port `t` on its top, the cable leaving along +z."""

    def build(self):
        self.block = Box(10 * mm, 10 * mm, 10 * mm)
        self.t_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("t", self.t_frame)


class WiredFourBar(Assembly):
    """`test_linkage.FourBar` with a cable from its coupler's far end (d) to a still anchor."""

    def build(self):
        self.ground = link(A, B, 0)
        self.input = link(A, C, 6)
        self.coupler = tip(C, D, 12)
        self.output = link(B, D, 6)
        self.anchor = Anchor().at(-80 * mm, -60 * mm, 0 * mm)
        self.lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, A, self.input, A), mech.LinkPin("c", self.input, C, self.coupler, C),
            mech.LinkPin("d", self.coupler, D, self.output, D), mech.LinkPin("b", self.output, B, self.ground, B)],
            drive="a", range=(-20 * deg, 40 * deg), name="crank")
        self.lk.place()
        self.cable = Cable(SPEC, ends=(self.coupler.j, self.anchor.t))

    def checks(self):
        yield from cables_ok(self, by=[self.lk])

    def motions(self):
        return [self.lk]


class WiredArm(Arm):
    """`test_e1_nested.Arm` (the lower linkage carries the upper by nesting alone, no `carried=`) with a cable from
    its head to a still anchor. `order`: the motions as listed in by=."""

    order = ("lower", "upper")

    def build(self):
        self.ground = link((0, -10), (0, 50), 0)
        self.la = link(G1, E1, 6)
        self.lb = link(G2, E2, 6)
        self.elbow_block = link((100, -10), (100, 50), 0)
        self.ua = link(E1, H1, -6)
        self.ub = link(E2, H2, -12)
        self.head = tip((200, -10), (200, 50), -18)
        self.anchor = Anchor().at(-60 * mm, -40 * mm, 0 * mm)
        self.lower = mech.Linkage(self.ground, [
            mech.LinkPin("g1", self.ground, G1, self.la, G1), mech.LinkPin("g2", self.ground, G2, self.lb, G2),
            mech.LinkPin("e1", self.la, E1, self.elbow_block, E1), mech.LinkPin("e2", self.lb, E2, self.elbow_block, E2),
        ], drive="g1", range=RANGE, at=self.shoulder, name="shoulder")
        self.lower.place()
        self.upper = mech.Linkage(self.elbow_block, [
            mech.LinkPin("u1", self.elbow_block, E1, self.ua, E1), mech.LinkPin("u2", self.elbow_block, E2, self.ub, E2),
            mech.LinkPin("h1", self.ua, H1, self.head, H1), mech.LinkPin("h2", self.ub, H2, self.head, H2),
        ], drive="u1", range=RANGE, at=self.elbow, name="elbow")
        self.upper.place()
        self.cable = Cable(SPEC, ends=(self.head.j, self.anchor.t))

    def checks(self):
        yield from cables_ok(self, by=self.motions())

    def motions(self):
        return [getattr(self, n) for n in self.order]


class ArmTip(Bar):
    """`test_e1_nested.Bar` with a frame port `j` at its far end, the cable leaving along +x."""

    def build(self):
        super().build()
        self.j_frame = Datum.frame(at=(80 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("j", self.j_frame)


class WiredCarried(Assembly):
    """`test_e1_nested.Carried`: a carriage sliding 0 to 60mm along +x, an arm on it swinging 0 to 90deg; the cable
    from the arm's tip to a still anchor. `listed`: the arm in the slide's `carried=` (else the swing rides on the
    carriage, which the mechanism nests)."""

    listed = False

    def build(self):
        self.carriage = Carriage().at(0 * mm, 0 * mm, 0 * mm)
        self.arm = ArmTip().at(0 * mm, 0 * mm, 20 * mm)
        self.wall = Post().at(160 * mm, 175 * mm, 18 * mm)
        self.anchor = Anchor().at(260 * mm, 220 * mm, -60 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 60 * mm),
                                carried=[self.arm] if self.listed else [])
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 90 * deg),
                                rides=[] if self.listed else [self.carriage])
        self.cable = Cable(SPEC, ends=(self.arm.j, self.anchor.t))

    def checks(self):
        yield from cables_ok(self, by=self.motions())

    def motions(self):
        return [self.slide, self.swing]


class Listed(WiredCarried):
    listed = True


def _hand(node, mech_, free, q) -> float:
    """`free` (a solved free span) at coordinates `q`, its stops' parts moved there by hand: `Mech.moves`, each
    unit's motion as the kernel places it, the span solved again."""
    from OCP.gp import gp_Pnt, gp_Vec

    from aicad.core.part import port_origin
    from aicad.kernel.measure import _motion_trsf

    moved = dict((id(u), m) for u, m in mech_.moves(q).moves)

    def place(stop, way):
        kind, what = stop
        motion = moved.get(id(port_origin(what).owner)) if kind == "port" else None
        if motion is None:
            return way
        t = _motion_trsf(node, motion)
        p, d = gp_Pnt(*way.point).Transformed(t), gp_Vec(*way.direction).Transformed(t)
        return Way((p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z()))

    found = span(place(free.stop_a, free.way_a), place(free.stop_b, free.way_b), free.radius)
    return math.nan if found is None else found.length


def _sampled(rig):
    """The rig built (no checks), its cable solved and sampled over its motions: `(node, mech, facts)`."""
    from aicad.cables.kernel.measured import facts

    result = build(rig, checks=False)
    node = result.built
    part = node.part
    motions = part.motions()
    return node, Mech(part, motions), facts(node, part.cable, tuple(motions))


def _full(mech_, s, q) -> tuple:
    """`q` over the sampled motions `s.motions`, the others where they are built."""
    out = list(mech_.built)
    for k, v in zip(s.motions, q):
        out[k] = v
    return tuple(out)


@pytest.mark.parametrize("rig", [WiredFourBar, WiredArm, type("Reversed", (WiredArm,), {"order": ("upper", "lower")}),
                                 WiredCarried, Listed], ids=lambda r: r.__name__)
def test_a_span_sampled_over_the_mechanism_is_its_length_moved_by_hand(rig):
    node, m, f = _sampled(rig())
    moving = [(fr, s) for fr, s in zip(f.solved.free, f.sampled) if s is not None and s.motions]
    assert moving, "no span moves"
    for fr, s in moving:
        assert s.broken is None
        worst = _hand(node, m, fr, _full(m, s, s.worst_at))
        assert s.worst == pytest.approx(worst + s.bound, abs=1e-6)
        assert s.shortest == pytest.approx(_hand(node, m, fr, _full(m, s, s.shortest_at)), abs=1e-6)
        # every pose of a 7-step grid over the coordinates that move it lies within them
        cs = [m.coordinates[k] for k in s.motions]
        grid = [()]
        for c in cs:
            grid = [(*q, c.lo + i / 6 * (c.hi - c.lo)) for q in grid for i in range(7)]
        for q in grid:
            length = _hand(node, m, fr, _full(m, s, q))
            assert s.shortest - 1e-6 <= length <= s.worst + 1e-6, q


def test_nesting_moves_the_head_by_the_lower_arm_too():
    """The head's stop is moved by both linkages (the lower by nesting alone: its `moving` holds no upper link)."""
    from aicad.cables.kernel.measured import stop_moves

    result = build(WiredArm(), checks=False)
    node, arm = result.built, result.built.part
    moves = stop_moves(node, ("port", arm.cable.ends[0]), (arm.lower, arm.upper))
    assert set(moves) == {0, 1} and {m[0] for m in moves.values()} == {"pose"}
    assert moves[1][2] < moves[0][2]  # the upper linkage's first: it turns within the elbow block


@pytest.mark.parametrize("rig", [WiredFourBar, WiredArm, WiredCarried], ids=lambda r: r.__name__)
def test_cables_ok_runs_over_the_motions(rig):
    result = build(rig(), only=["cables_ok"])
    checks = {c.name: c for c in result.checks}
    assert "cables_ok" not in checks, checks.get("cables_ok")  # no refusal
    length = checks["cables_ok(cable): length"]
    assert "sampled at" in length.message and "deg" in length.message, length.message


def test_a_follower_and_a_train_are_still_refused():
    """A kind cables_ok does not sample itself (`MotionKind.posed` false) is refused as before."""
    from tests.mech.test_w1_chain_rules import PenLift, _refused

    message = _refused(type("P", (PenLift,), {"listed": ("swing", "follow")})())
    assert "a Follower" in message and "which cables_ok can't sample" in message, message


# --- the depth lamp ------------------------------------------------------------------------------------------------

LAMP = REPO / "tests" / "fixtures" / "lamp_probe"


@pytest.fixture(scope="module")
def lamp_root(tmp_path_factory):
    return Path(shutil.copytree(LAMP, tmp_path_factory.mktemp("lamp") / "lamp",
                                ignore=shutil.ignore_patterns(".aicad", "out", "__pycache__")))


@pytest.mark.slow
def test_the_lamps_cable_is_checked_over_both_arms(lamp_root):
    """The probe's gap (docs/superpowers/practice/depth-lamp-probe/REPORT.md, finding 4): its cable_ok refused a
    Linkage. Its cable, head to foot, is now checked over both arms, the upper grounded on the lower's elbow block."""
    from aicad.cables.kernel.measured import facts
    from aicad.cables.kernel.solve import cable_plan, solve_cable

    result = build_file("parts/lamp.py", root=lamp_root, only=["cables_ok"])
    checks = {c.name: c for c in result.checks}
    assert "cables_ok" not in checks, checks.get("cables_ok")
    length = checks["cables_ok(cable): length"]
    assert "-o shoulder=" in length.message and "-o elbow=" in length.message, length.message
    turn = checks["cables_ok(cable): turn"]
    assert turn.passed and "k_moving: its ends move apart" in turn.message, turn.message
    # its worst and shortest: the lamp built at those poses, its one span's length there
    node = build_file("parts/lamp.py", root=lamp_root, checks=False).built
    lamp = node.part
    [s] = facts(node, lamp.cable, (lamp.lower, lamp.upper)).sampled
    for q, want in ((s.worst_at, s.worst - s.bound), (s.shortest_at, s.shortest)):
        at = build_file("parts/lamp.py", root=lamp_root, checks=False,
                        overrides={"shoulder": f"{q[0]!r}deg", "elbow": f"{q[1]!r}deg"}).built
        [free] = solve_cable(at, at.part.cable, None, cable_plan(at, at.part.cable)).free
        assert free.length == pytest.approx(want, abs=1e-6), q


# --- reach(at=) and animate ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("q", [(0.0, 0.0), (40.0, 40.0), (-10.0, 25.0), (12.5, -10.0)])
def test_reach_positions_of_nested_linkages_move_as_the_mechanism(q):
    arm = Arm(shoulder=10 * deg, elbow=-5 * deg).record()
    want = Mech(arm, [arm.lower, arm.upper]).moves(q)
    for listed in ([arm.lower.to(q[0] * deg), arm.upper.to(q[1] * deg)],
                   [arm.upper.to(q[1] * deg), arm.lower.to(q[0] * deg)]):
        got = together(listed)
        assert got.label == " and ".join(m.label for m in listed)
        for part in (arm.ua, arm.head, arm.la, arm.elbow_block):
            p = (123.0, -7.0, 4.0)
            assert math.dist(applied(motion_of(got, part), p), applied(motion_of(want, part), p)) < 1e-9, part


def test_reach_takes_a_pose():
    """A `Posed` (a pose of `Mech.poses()`) is a position: the box's cover slid off its screw (tests/reach)."""
    from tests.reach.test_a1_reach import _reach

    c = _reach(lambda b: reach(b.box.block.holes, at=Mech(b, [b.box.lid]).poses(steps=1)[1]))
    assert c.status == "pass" and c.name == "reach(box.block.holes) at box.cover at 60mm", c.name


def test_an_animation_frame_of_nested_linkages_is_the_mechanisms_pose():
    from aicad.checks import RigidSweep
    from aicad.kernel.animate import _frame_moves, _span
    from aicad.kernel.measure import _motion_trsf

    result = build(WiredArm(), checks=False)
    node, arm = result.built, result.built.part
    assert _span(arm.lower) == (-10.0, 40.0, "angle", "deg")
    m = Mech(arm, [arm.lower, arm.upper])
    for t in (0.0, 0.37, 1.0):
        got = _frame_moves(node, [arm.lower, arm.upper], t, RigidSweep(name="animate"))
        q = tuple(c.lo + t * (c.hi - c.lo) for c in m.coordinates)
        for unit, motion in m.moves(q).moves:
            want, have = _motion_trsf(node, motion), got[unit.path.removeprefix(arm.path + ".")]
            for i in range(1, 4):
                for j in range(1, 5):
                    assert have.Value(i, j) == pytest.approx(want.Value(i, j), abs=1e-9)


def test_animate_still_refuses_what_has_no_pose():
    from aicad.errors import AicadError
    from aicad.kernel.animate import _span
    from tests.mech.test_w1_chain_rules import PenLift

    pen = PenLift().record()
    with pytest.raises(AicadError, match="animate takes a Slide, a Swing or a Linkage"):
        _span(pen.follow)


def test_a_nested_linkage_listed_without_what_carries_it_is_refused():
    """The upper arm listed alone would be sampled as if its elbow block stood still: refused, naming the lower."""
    from tests.mech.test_w1_chain_rules import _refused

    message = _refused(type("UpperOnly", (WiredArm,), {"order": ("upper",)})())
    assert "which rides on ground's motion (Linkage(shoulder" in message and "which by= does not list" in message, \
        message
