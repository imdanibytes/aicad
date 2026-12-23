"""E4 (engine spec §2.4, §4 row E4): members.

- **The protocol** (`aicad.mechanism.member`): a member solved between two ends gives its shape, the forces on its
  ends (equal and opposite), its length and its limits.
- **`mech.ExtensionSpec`** (EN 13906-2): rate, free length inside the loops, initial tension from a force or a stress,
  the force line past L0, slack under it, the body's corrected stress and a loop's bending and torsion against their
  parts of Rm, the longest length L_n.
- **`mech.ExtensionSpring(spec, a, b)`** between two ports: drawn between them as placed, re-solved by `turns_ok` at
  every pose (a still post the stretched spring reaches only part way through a swing is found there, which a spring
  carried rigidly by the arm would miss), and read by `springs_ok` at every pose.
- **`mech.SpringBetween(CompressionSpring, a, b)`**: a compression spring on the same protocol, its limits the rules
  its `checks` reads.
- **The depth lamp** (`tests/fixtures/lamp_probe/parts/lamp_springs.py`): its two extension springs between its arms in
  the mixed sweep of both linkages, and read at every pose.
"""
import math
import shutil
from pathlib import Path

import pytest

from aicad import Assembly, Box, Cylinder, Datum, N, Part, build, deg, mm
from aicad.kits import mech
from aicad.mechanism.member import MemberEnd, MemberKind, Hoop, Bar
from aicad.traits import has
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

REPO = Path(__file__).resolve().parents[2]
SPEC = mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial_stress=80.0)


# --- the spec ------------------------------------------------------------------------------------------------------


def test_the_spec_reads_en_13906_2():
    s = SPEC
    assert s.rate.value == pytest.approx(81500 * 1.6 ** 4 / (8 * 12 ** 3 * 30))
    assert s.body.value == pytest.approx(31 * 1.6)  # close wound: (n + 1) d
    assert s.free.value == pytest.approx(31 * 1.6 + 2 * (12 - 1.6))  # a full loop's L_H = D_i
    assert s.initial.value == pytest.approx(math.pi * 1.6 ** 3 * 80 / (8 * 12))
    assert s.initial_stress == pytest.approx(80.0)
    L = 100.0
    F = s.initial.value + s.rate.value * (L - s.free.value)
    assert s.force(L * mm).value == pytest.approx(F)
    w = 12 / 1.6
    assert s.stress(L * mm) == pytest.approx((w + 0.5) / (w - 0.75) * 8 * F * 12 / (math.pi * 1.6 ** 3))
    k1 = (4 * w * w - w - 1) / (4 * w * (w - 1))
    assert s.hook_bending(L * mm) == pytest.approx(F * (k1 * 16 * 12 / (math.pi * 1.6 ** 3) + 4 / (math.pi * 1.6 ** 2)))
    assert s.hook_torsion(L * mm) == pytest.approx(15 / 12 * 8 * F * 12 / (math.pi * 1.6 ** 3))
    assert s.force((s.free.value - 1) * mm).value == 0.0  # slack under L0
    assert s.length_at(s.force(L * mm)).value == pytest.approx(L)
    # L_n: where the first stress limit is reached
    rm = s.Rm
    at = s.longest
    assert max(s.stress(at) / (0.45 * rm), s.hook_bending(at) / (0.75 * rm), s.hook_torsion(at) / (0.40 * rm)) \
        == pytest.approx(1.0)
    assert mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial=10 * N).initial.value == pytest.approx(10)
    assert mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial=10 * N, longest=100 * mm).longest.value == 100


def test_the_specs_own_checks():
    ok = {c.name.split(": ")[1]: c for c in SPEC.checks()}
    assert ok["index"].ok and ok["initial tension"].ok
    hard = {c.name.split(": ")[1]: c for c in mech.ExtensionSpec(1.6 * mm, 12 * mm, 30,
                                                                       initial_stress=200.0).checks()}
    assert not hard["initial tension"].ok


@pytest.mark.parametrize("make, words", [
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10), "one of them"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=2 * N, initial_stress=50), "one of them"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=2 * N, loops="hooked"), "loops"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=2 * N, material="brass"), "spring wire"),
    (lambda: mech.ExtensionSpec(8 * mm, 1 * mm, 10, initial=2 * N), "thinner"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=2 * N, free=5 * mm), "free length"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=-2 * N), "initial tension"),
    (lambda: mech.ExtensionSpec(1 * mm, 8 * mm, 10, initial=2 * N, longest=10 * mm), "longest"),
])
def test_the_spec_refuses_what_it_cannot_be(make, words):
    with pytest.raises(mech.SpringError) as err:
        make()
    assert words in str(err.value)
    assert err.value.code == "bad-spring"


# --- the protocol --------------------------------------------------------------------------------------------------


def test_a_state_between_two_ends():
    a, b = MemberEnd((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), MemberEnd((100.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    st = SPEC.state(a, b, 4.0)
    assert st.length == pytest.approx(104.0)  # the pins' far sides: 100 + 4
    assert st.force == pytest.approx(SPEC.force(104 * mm).value)
    assert st.force_on_a == pytest.approx((st.force, 0, 0)) and st.force_on_b == pytest.approx((-st.force, 0, 0))
    [rod, ring_a, ring_b] = st.shape
    assert isinstance(rod, Bar) and rod.radius == pytest.approx((12 + 1.6) / 2)
    assert isinstance(ring_a, Hoop) and ring_a.normal == pytest.approx((0, 0, 1))
    # each loop's inside bears on its pin's far side
    assert ring_a.centre[0] - ring_a.inner == pytest.approx(-2.0)
    assert ring_b.centre[0] + ring_b.inner == pytest.approx(102.0)
    assert {x.name for x in st.limits} == {"stretched", "body stress", "loop bending", "loop torsion", "longest"}
    assert st.ok
    slack = SPEC.state(a, MemberEnd((50.0, 0.0, 0.0)), 4.0)
    assert slack.force == 0.0 and [x.name for x in slack.limits if not x.ok] == ["stretched"]


def test_a_compression_spring_on_the_protocol_reads_its_rules():
    spring = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)
    from aicad.kits.mech.extension import compression_state

    st = compression_state(spring, MemberEnd((0.0, 0.0, 0.0)), MemberEnd((0.0, 0.0, 30.0)))
    assert st.force == pytest.approx(-spring.force(30 * mm).value)  # it pushes
    assert st.force_on_a == pytest.approx((0, 0, -spring.force(30 * mm).value))
    assert sum(st.force_on_a[i] + st.force_on_b[i] for i in range(3)) == pytest.approx(0)
    by_check = {c.name.split(": ")[1]: c.ok for c in spring.checks(30 * mm, 40 * mm, axis_guided=True, name="s")}
    limits = {x.name: x.ok for x in st.limits}
    assert limits["shortest"] == by_check["shortest length"] and limits["stress"] == by_check["stress"]
    assert not {x.name: x.ok for x in compression_state(spring, MemberEnd((0, 0, 0)), MemberEnd((0, 0, 50))).limits}["preload"]


# --- a swing stretching a spring ------------------------------------------------------------------------------------


class Pin(Part):
    """A 4mm pin standing 25mm on its origin, a hook port 20mm up (n +z)."""

    def build(self):
        self.pin = Cylinder(2 * mm, 25 * mm)
        self.hook_at = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.port("hook", self.hook_at)


class Arm(Part):
    """An 90 x 10 x 10mm bar along +x from its pivot, a frame port there (n +z)."""

    def build(self):
        self.bar = Box(90 * mm, 10 * mm, 10 * mm).at(45 * mm, 0 * mm, 0 * mm)
        self.pivot_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("pivot", self.pivot_at)


class Post(Part):
    """A Ø6 x 10mm post in the spring's layer (z 15 to 25)."""

    def build(self):
        self.body = Cylinder(3 * mm, 10 * mm)


class Lever(Assembly):
    """An arm swinging 0 to `top` about +z at the origin, a spring from a still pin at (40, -60) to a pin on the arm 80
    out, in a layer above the arm's; a still post at `post` in that layer, which the stretched spring passes over at
    45deg (a spring carried rigidly with the arm would be at (63.6, 21.2) there, far from it)."""

    post = (47.0, -10.0)
    top = 45.0

    def build(self):
        self.arm = Arm()
        self.tail = Pin().at(80 * mm, 0 * mm, 0 * mm)
        self.anchor = Pin().at(40 * mm, -60 * mm, 0 * mm)
        self.block = Post().at(self.post[0] * mm, self.post[1] * mm, 15 * mm)
        self.spring = mech.ExtensionSpring(SPEC, self.anchor.hook, self.tail.hook, pin=4 * mm)
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, self.top * deg),
                                carried=[self.tail])

    def checks(self):
        yield mech.turns_ok(self, self.swing)
        yield mech.springs_ok(self, self.swing)


def _checks(**attrs) -> dict:
    result = build(type("Lever", (Lever,), attrs)())
    errors = [d.message for d in result.diagnostics if d.level == "error"]
    assert not errors, errors
    return {c.name: c for c in result.checks}


def test_a_spring_is_drawn_between_its_ports():
    result = build(Lever(), checks=False)
    from aicad.kernel.faces import bounds

    x0, y0, z0, x1, y1, z1 = bounds(result.built.children["spring"].shape)
    r = (12 + 1.6) / 2
    assert z0 == pytest.approx(20 - r, abs=1e-3) and z1 == pytest.approx(20 + r, abs=1e-3)
    assert y0 < -60 and y1 > 0 and x0 < 40 and x1 > 80  # its loops round both pins
    assert has(result.built.part.spring, "member") and isinstance(result.built.part.spring, MemberKind)
    assert not [d for d in result.diagnostics if "spring" in d.message]  # hooked on its pins by design


def test_turns_finds_the_stretched_spring_on_a_still_post():
    checks = _checks()
    turns = checks["turns(arm)"]
    assert not turns.passed
    assert "spring" in turns.message and "block" in turns.message, turns.message


def test_turns_passes_with_the_post_clear_of_the_stretching_spring():
    checks = _checks(post=(30.0, -10.0))
    assert checks["turns(arm)"].passed, checks["turns(arm)"].message
    springs = checks["springs_ok"]
    assert springs.passed, springs.message
    assert "every limit holds at every pose" in springs.message and "arm at 45deg" in springs.message


def test_springs_ok_reads_its_limits_at_every_pose():
    checks = _checks(post=(30.0, -10.0), top=90.0)
    springs = checks["springs_ok"]
    assert not springs.passed
    assert "body stress" in springs.message and "at arm at 90deg" in springs.message, springs.message
    assert "spring (extension spring d 1.6 x D 12" in springs.message


def test_springs_ok_refusals():
    class NoSpring(Assembly):
        def build(self):
            self.arm = Arm()

        def checks(self):
            yield mech.springs_ok(self)

    [c] = build(NoSpring()).checks
    assert not c.passed and "no spring member" in c.message


@pytest.mark.parametrize("make, words", [
    (lambda pin: mech.ExtensionSpring(mech.CompressionSpring(1 * mm, 8 * mm, 5, 20 * mm), pin.hook, pin.hook), "takes"),
    (lambda pin: mech.ExtensionSpring(SPEC, pin, pin.hook), "frame port"),
    (lambda pin: mech.ExtensionSpring(SPEC, pin.hook, pin.hook), "same"),
    (lambda pin: mech.ExtensionSpring(SPEC, pin.hook, Pin().record().hook, pin=-1 * mm), "pin"),
    (lambda pin: mech.ExtensionSpring(SPEC, pin.hook, Pin().record().hook, pin=12 * mm), "does not go through"),
])
def test_a_spring_member_refuses_what_it_cannot_be(make, words):
    pin = Pin().record()
    with pytest.raises(mech.SpringError) as err:
        make(pin)
    assert words in str(err.value)


# --- the depth lamp ------------------------------------------------------------------------------------------------

LAMP = REPO / "tests" / "fixtures" / "lamp_probe"


@pytest.fixture(scope="module")
def lamp_root(tmp_path_factory):
    return Path(shutil.copytree(LAMP, tmp_path_factory.mktemp("lamp") / "lamp",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def test_the_lamps_springs_are_in_its_sweep(lamp_root):
    """The probe's gap (FINDINGS.md: "turns_ok can't follow a part that stretches, so the springs were left out"):
    both springs are re-solved members of the mixed sweep of both arms, swept against the arms and the still parts,
    and their coils against the dowels they hang on."""
    from aicad import build_file
    from aicad.checks import _CHECKING

    lamp = build_file("parts/lamp_springs.py:SpringsOnly", root=lamp_root, checks=False).built.part
    token = _CHECKING.set(lamp)
    try:
        sweep = mech.turns_ok(lamp, [lamp.lower, lamp.upper])
    finally:
        _CHECKING.reset(token)
    springs = {lamp.spring_lower, lamp.spring_upper}
    for s in sweep.sweeps[:13]:
        assert springs <= set(s.belts)
    paired = {(a.name, b.name) for s in sweep.sweeps for a, b in s.pairs if a in springs}
    assert ("spring_lower", "l1b") in paired and ("spring_upper", "l2b") in paired
    # its coil is swept against the dowels it hangs on too: only its loops round them are left out (`_Bands.cleared`)
    assert any(b.name in ("anchor", "tail") and a is lamp.spring_lower and b.owner in (lamp.base, lamp.l1a)
               for s in sweep.sweeps for a, b in s.pairs)


def test_the_lamps_springs_are_read_at_every_pose(lamp_root):
    from aicad import build_file

    [c] = build_file("parts/lamp_springs.py:SpringsOnly", root=lamp_root, only=["springs_ok"]).checks
    for who in ("spring_lower", "spring_upper"):
        assert f"{who} (extension spring" in c.message, c.message
    assert "over 109 poses" in c.message and "shoulder at -25deg" in c.message and "elbow at 30deg" in c.message
    # the probe's lower spring, hooked on 4mm dowels, runs past its loops' torsion limit folded: a finding
    assert not c.passed and "spring_lower's loop torsion" in c.message, c.message


@pytest.mark.slow
def test_the_lamps_sweep_with_its_springs(lamp_root):
    """Swept stretching with both arms, the springs (their coils against everything, their loops against all but the
    dowels they hang on) meet nothing: the sweep's first finding is the probe's own, the upper arm folded onto the
    elbow's pivot bolt, as without them. (Drawn with loops the size of the coil, the upper spring's loop grazed the
    head's lower pivot bolt; a loop drawn L_H - d across, apart from the coil, clears it.)"""
    from aicad import build_file

    [c] = build_file("parts/lamp_springs.py:SpringsOnly", root=lamp_root, only=["turns"]).checks
    assert c.name == "turns(shoulder, elbow)"
    assert not c.passed and "l2a.bar and springs_only.pin_e2.bolt touch" in c.message, c.message
    assert "spring_" not in c.message, c.message


# --- review fixes ----------------------------------------------------------------------------------------------------


def test_a_states_solids_are_disjoint():
    """A spring's coil ends where its loops start (a compound of overlapping solids reads 0 in a boolean common), and
    each loop's inside holds its pin."""
    for loops in ("full", "half"):
        spec = mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial_stress=80.0, loops=loops)
        for gap in (100.0, 60.0, 20.0, 5.0):  # 20 and 5: slack, its loops drawn short to stay apart
            st = spec.state(MemberEnd((0.0, 0.0, 0.0)), MemberEnd((gap, 0.0, 0.0)), 4.0)
            rods = [x for x in st.shape if isinstance(x, Bar)]
            rings = [x for x in st.shape if isinstance(x, Hoop)]
            spans = [(r.centre[0] - r.outer, r.centre[0] + r.outer) for r in rings]  # along u, the ring's normal square
            spans += [tuple(sorted((r.start[0], r.end[0]))) for r in rods]
            spans.sort()
            assert all(a[1] < b[0] for a, b in zip(spans, spans[1:])), (loops, gap, spans)
            for r in rings:
                assert gap + 4 < spec.free.value or r.inner >= 2.0 - 1e-9  # the 4mm pin through it
    assert SPEC.loop_bore.value == pytest.approx(SPEC.loop.value - 1.6)


class Blk(Part):
    def build(self):
        self.bar = Box(60 * mm, 20 * mm, 20 * mm).at(75 * mm, 0 * mm, 0 * mm)


class Through(Assembly):
    """A spring between two still pins with a still box on its coil (a review's through9)."""

    def build(self):
        self.anchor = Pin().at(-60 * mm, 0 * mm, -20 * mm)
        self.tail = Pin().at(130 * mm, 0 * mm, -20 * mm)
        self.blk = Blk()
        self.spring = mech.ExtensionSpring(SPEC, self.anchor.hook, self.tail.hook)


def _overlaps(result) -> list:
    return [d for d in result.diagnostics if d.code == "parts-overlap"]


def test_the_overlap_lint_finds_a_coil_through_a_still_part():
    [d] = _overlaps(build(Through(), checks=False))
    assert {p.name for p in d.flags} == {"spring", "blk"}, d.message


class HookArm(Part):
    """A 90 x 20 x 20mm arm along +x from its pivot, a hook port inside it at 85 (a review's through)."""

    def build(self):
        self.bar = Box(90 * mm, 20 * mm, 20 * mm).at(45 * mm, 0 * mm, 0 * mm)
        self.h = Datum.frame(at=(85 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("hook", self.h)
        self.pivot_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("pivot", self.pivot_at)


class Inside(Assembly):
    """A spring hooked in its arm, its coil running 80mm inside the arm: only its loop is the arm's by design."""

    def build(self):
        self.arm = HookArm()
        self.anchor = Pin().at(-60 * mm, 0 * mm, -20 * mm)
        self.spring = mech.ExtensionSpring(SPEC, self.anchor.hook, self.arm.hook)

    def checks(self):
        yield mech.turns_ok(self, mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 20 * deg)))


def test_a_coil_inside_the_part_it_hangs_on_is_found():
    result = build(Inside())
    [d] = _overlaps(result)
    assert {p.name for p in d.flags} == {"spring", "arm"}, d.message
    [turns] = result.checks
    assert not turns.passed and "spring" in turns.message and "arm" in turns.message, turns.message


def test_a_loop_on_its_pin_is_no_finding():
    """The lever's loops round their pins (the pins' own parts): neither the lint nor the sweep reads them."""
    result = build(Lever(), checks=False)
    assert not [d for d in _overlaps(result) if "spring" in d.message]
    checks = _checks(post=(30.0, -10.0))
    assert checks["turns(arm)"].passed, checks["turns(arm)"].message


def _pen_rig():
    from aicad.kits.mech import Servo, ServoHorn
    from tests.mech.test_swing import PenLift

    class HookCollar(Part):
        def build(self):
            self.block = Box(5 * mm, 4 * mm, 4 * mm).at(33.5 * mm, 10 * mm, 3 * mm)
            self.h = Datum.frame(at=(33.5 * mm, 10 * mm, 5 * mm), normal="+x")
            self.port("hook", self.h)

    class Anchor(Part):
        def build(self):
            self.block = Box(5 * mm, 4 * mm, 4 * mm).at(33.5 * mm, 10 * mm, 90 * mm)
            self.h = Datum.frame(at=(33.5 * mm, 10 * mm, 88 * mm), normal="+x")
            self.port("hook", self.h)

    class Pen(PenLift):
        """The pen lift's collar pulled down by a spring from an anchor above it (a review's follower rig)."""

        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
            self.collar = HookCollar()
            self.anchor = Anchor()
            self.spring = mech.ExtensionSpring(SPEC, self.anchor.hook, self.collar.hook)

        def checks(self):
            swing = self.lift()
            pen = mech.Follower(self.collar, along="+z", rides_on=swing)
            yield mech.turns_ok(self, [swing, pen])
            yield mech.springs_ok(self, [swing, pen])

    return Pen()


def test_a_spring_on_a_follower_is_read_where_the_follower_rises():
    """The collar rises 4.8mm with the horn (`test_swing`): the spring hooked on it shortens with it, in springs_ok
    and in the sweep's probes as at its steps."""
    import re

    result = build(_pen_rig())
    checks = {c.name.split("(")[0]: c for c in result.checks}
    springs = checks["springs_ok"]
    found = re.search(r"over \d+ poses, ([\d.]+) to ([\d.]+)mm", springs.message)
    assert found and float(found[2]) - float(found[1]) == pytest.approx(4.8, abs=0.1), springs.message
    turns = checks["turns"]
    assert not turns.passed and "spring and" in turns.message, turns.message
    # the probes lift the collar as the steps do (unlifted, a probe read the spring where the collar was built and
    # met the horn first at 7.125deg)
    assert "at horn at 9deg" in turns.message, turns.message


def test_stainless_wire_reads_its_own_limits():
    """Shigley Table 10-7: austenitic stainless 35% of Sut in the body's torsion, 30% at a loop's bend, 55% in its
    bending (music wire 45, 40, 75); its longest length L_n follows."""
    s = mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial_stress=80.0, material="stainless_302")
    at = s.longest
    rm = s.Rm
    assert max(s.stress(at) / (0.35 * rm), s.hook_bending(at) / (0.55 * rm), s.hook_torsion(at) / (0.30 * rm)) \
        == pytest.approx(1.0)
    limits = {x.name: x for x in s.limits(at.value)}
    assert "0.35 Rm" in limits["body stress"].expected and "0.30 Rm" in limits["loop torsion"].expected
    assert "0.55 Rm" in limits["loop bending"].expected


class Seat(Part):
    def build(self):
        self.body = Box(30 * mm, 30 * mm, 4 * mm)
        self.top_at = Datum.frame(at=(0 * mm, 0 * mm, 2 * mm), normal="+z")
        self.port("seat", self.top_at)


class Plunger(Assembly):
    """A compression spring between two plates a slide squeezes together; long and unguided, it buckles."""

    guided = False

    def build(self):
        self.base = Seat()
        self.top = Seat().at(0 * mm, 0 * mm, 80 * mm)
        self.spring = mech.SpringBetween(mech.CompressionSpring(1 * mm, 8 * mm, 30, 90 * mm), self.base.seat,
                                         self.top.seat, axis_guided=self.guided)
        self.push = mech.Slide(self.top, along="-z", range=(0 * mm, 40 * mm))

    def checks(self):
        yield mech.springs_ok(self, self.push)


def test_springs_ok_reads_a_compression_springs_own_checks():
    [c] = build(Plunger()).checks
    assert not c.passed and "buckling" in c.message, c.message
    [guided] = build(type("Plunger", (Plunger,), {"guided": True})()).checks
    assert "buckling" not in guided.message, guided.message


class GuideRod(Part):
    """A rod standing on the base's seat up the spring's axis, 28mm tall."""

    d = 5.0

    def build(self):
        self.body = Cylinder(self.d / 2 * mm, 28 * mm).at(0 * mm, 0 * mm, 2 * mm)


class RodGuided(Plunger):
    """The plunger's spring on a rod inside its coils (7mm across inside, 9 outside), the slide squeezing it."""

    rod_d = 5.0

    def build(self):
        super().build()
        self.rod = type("Rod", (GuideRod,), {"d": self.rod_d})()

    def checks(self):
        yield mech.turns_ok(self, self.push)


def test_a_rod_inside_a_compression_springs_coils_is_clear_of_it():
    """GitHub #90: a compression spring is drawn as the tube its coils fill, from its inside diameter to its outside,
    so a rod (a valve's stem and guide) standing inside it is no clash at any pose; one wider than its bore is."""
    from aicad.kernel.faces import volume
    from aicad.kernel.member_body import state_at
    from aicad.kernel.units import rel

    node = build(RodGuided()).built
    [rod] = state_at(node, node.part.spring).shape
    assert (rod.radius, rod.bore) == pytest.approx((4.5, 3.5))
    [body] = [b for n, b in node.bodies() if rel(node, n.part) == "spring"]
    assert volume(body.shape) == pytest.approx(math.pi * (4.5 ** 2 - 3.5 ** 2) * 80, rel=1e-6)  # z 2 to 82
    [sweep] = build(RodGuided(), level="heavy", only=["turns"]).checks
    assert sweep.passed, sweep.message
    [wide] = build(type("Wide", (RodGuided,), {"rod_d": 8.0})(), level="heavy", only=["turns"]).checks
    assert not wide.passed and "spring" in wide.message and "rod" in wide.message, wide.message


def test_mass_weighs_a_member_by_its_wire_not_its_envelope():
    """GitHub #91: `mass()` and `centre_of_mass()` read a member's own grams (`own_grams()`, its wire, as statics
    does), at its drawn body's centre, never the tube or bar it is drawn as."""
    from aicad import centre_of_mass, check, mass

    class Weighed(RodGuided):
        def checks(self):
            wire = self.spring.own_grams()
            got = mass(self.spring).value
            yield check("the spring weighs its wire", got == pytest.approx(wire, rel=1e-9),
                        measured=f"{got}g", expected=f"{wire}g")
            com = tuple(c.value for c in centre_of_mass(self.spring))
            yield check("at its middle", com == pytest.approx((0.0, 0.0, 42.0), abs=1e-6), measured=str(com),
                        expected="z 42")

    for c in build(Weighed()).checks:
        assert c.passed, (c.name, c.measured, c.expected)
    envelope = math.pi * (4.5 ** 2 - 3.5 ** 2) * 80 / 1000 * 7.85
    assert Plunger().record().spring.own_grams() < envelope / 2  # the tube would weigh several times the wire


def test_a_compression_spring_refuses_a_pin():
    with pytest.raises(mech.SpringError) as err:
        mech.SpringBetween(mech.CompressionSpring(1 * mm, 8 * mm, 5, 20 * mm), Pin().record().hook,
                           Pin().record().hook, pin=2 * mm)
    assert "pin" in str(err.value)
    with pytest.raises(mech.SpringError) as err:
        mech.ExtensionSpring(SPEC, Pin().record().hook, Pin().record().hook, axis_guided=True)
    assert "axis_guided" in str(err.value)


def test_a_spring_across_a_linkages_layers_is_swept():
    """A linkage's pair side by side along its plane's normal is proved apart at once, as a planar motion keeps each
    point's height; a spring between two layers changes its height as it stretches (a review's tilt), so its pairs
    are swept, never proved apart so."""
    import re

    from tests.mech.test_linkage import FourBar, Link

    class HookedLink(Link):
        """A link with a hook port above its middle, 30mm and twice its layer's height over its own origin."""

        def build(self):
            super().build()
            self.h = Datum.frame(at=((self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, 30 * mm + 2 * self.z0),
                                 normal="+z")
            self.port("hook", self.h)

    class Hooked(FourBar):
        def build(self):
            super().build()
            self.spring = mech.ExtensionSpring(SPEC, self.ground.hook, self.coupler.hook)

    def counted(cls) -> int:
        sweep = next(c for c in build(cls()).checks if c.name == "turns(crank)")
        return int(re.search(r"; (\d+) pairs side by side", sweep.message)[1])

    import tests.mech.test_linkage as linkage

    plain = counted(FourBar)
    old = linkage.Link
    linkage.Link = HookedLink  # `link()` makes the four links: hooks on each, the spring on two
    try:
        assert counted(Hooked) == plain
    finally:
        linkage.Link = old


def test_a_members_bisection_bound_is_its_own_ends_speed():
    """`band_scale`: a member's share is its ends' own measured speed (a port off its owner's box moves faster than
    the sweep's largest), times `member.bound`, plus its loops turning with their pins; a re-solved belt paired with
    it keeps its doubled share (G2b)."""
    from types import SimpleNamespace

    from aicad.kernel.measure.sweep_bands import MEMBER_SAFETY, _Bands, band_scale
    from aicad.mechanism.member import bound

    bands = _Bands.__new__(_Bands)
    bands.belts, bands.rolled = {"m": object(), "belt": object()}, {}
    bands.members = {"m": bands.belts["m"]}
    still = MemberEnd((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    t = math.radians(30)
    ends = [(still, MemberEnd((100.0 + 40 * k, 0.0, 0.0), (0.0, -math.sin(t * k), math.cos(t * k)))) for k in range(3)]
    bands.ends = {("m", ("step", k)): e for k, e in enumerate(ends)}
    bands._solved = {("m", ("step", k)): SPEC.state(*e, 4.0) for k, e in enumerate(ends)}
    decl = SimpleNamespace(stroke=10.0, steps=[None] * 3, ts=[0.0, 0.5, 1.0])
    most = max(bound(s) for s in bands._solved.values())
    loop = max(math.hypot(x.outer, x.thickness / 2) for s in bands._solved.values() for x in s.shape
               if isinstance(x, Hoop))
    own = MEMBER_SAFETY * 80.0 * most + MEMBER_SAFETY * (t / 0.5) * loop  # 40mm and 30deg per half t
    assert band_scale(bands, decl, "m", "rigid", set()) == pytest.approx(own)
    assert band_scale(bands, decl, "m", "rigid", {"rigid"}) == pytest.approx(own + 10.0)
    assert band_scale(bands, decl, "m", "belt", set()) == pytest.approx(own + 20.0)
    slow = SimpleNamespace(stroke=1000.0, steps=[None] * 3, ts=[0.0, 0.5, 1.0])  # never under the sweep's largest
    assert band_scale(bands, slow, "m", "rigid", set()) == pytest.approx(1000.0 * most + MEMBER_SAFETY * (t / 0.5)
                                                                       * loop)
    # with E1's rates, its ends' owners' own rates are the floor (none here: its measured speed alone), the other
    # unit its own rate
    bands.members = {"m": SimpleNamespace(ends=())}
    assert band_scale(bands, slow, "m", "rigid", {"rigid"}, {"rigid": 3.0}) == pytest.approx(own + 3.0)


@pytest.mark.parametrize("post, passed", [(None, True), ((30, 40, 20), True), ((32, 14, 20), False)])
def test_a_spring_between_two_slides_is_swept_over_their_box(post, passed):
    """#193: a box of slides took every flexible part that is no cable for a belt, and asked the spring its wraps. Now
    each says what holds it: re-solved over both slides, it meets a post only their far corner brings it to."""

    class Pin(Part):
        def build(self):
            self.body = Cylinder(2 * mm, 20 * mm)
            self.hook_f = Datum.frame(at=(0 * mm, 0 * mm, 15 * mm), normal="+z")
            self.port("hook", self.hook_f)

    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class TwoSlides(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(60 * mm, 0 * mm, 0 * mm)
            self.pin_a = Pin().at(0 * mm, 0 * mm, 10 * mm)
            self.pin_b = Pin().at(60 * mm, 0 * mm, 10 * mm)
            self.spring = mech.ExtensionSpring(mech.ExtensionSpec(1.6 * mm, 12 * mm, 30, initial_stress=80.0),
                                               self.pin_a.hook, self.pin_b.hook, pin=4 * mm)
            if post is not None:
                self.post = Block().at(*(c * mm for c in post))
            self.sx = mech.Slide(self.a, along=(1, 0, 0), range=(0 * mm, 10 * mm), carried=[self.pin_a])
            self.sy = mech.Slide(self.b, along=(0, 1, 0), range=(0 * mm, 10 * mm), carried=[self.pin_b])

        def checks(self):
            yield mech.turns_ok(self, [self.sx, self.sy])

    (check,) = build(TwoSlides()).checks
    assert check.passed is passed, check.message
    assert passed or ("spring" in check.message and "post" in check.message), check.message
