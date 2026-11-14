"""E4 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.4, §4 row E4): members.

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
    both springs are re-solved members of the mixed sweep of both arms, swept against the arms and the still parts
    but the dowels they hang on."""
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
    assert not any(b.name in ("anchor", "tail") and a is lamp.spring_lower and b.owner in (lamp.base, lamp.l1a)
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
    from aicad import build_file

    """Swept stretching, the probe's upper spring meets the head's lower pivot bolt (pin_h2) with the upper arm
    folded down: a clash the probe's own line-to-nut check (the elbow's nuts only) did not look for."""
    [c] = build_file("parts/lamp_springs.py:SpringsOnly", root=lamp_root, only=["turns"]).checks
    assert c.name == "turns(shoulder, elbow)"
    assert not c.passed and "spring_upper and springs_only.pin_h2.bolt touch" in c.message, c.message
    assert "elbow at -5" in c.message, c.message
