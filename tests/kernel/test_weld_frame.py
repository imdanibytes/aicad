"""The weld kit's frame checks (`weld.frame_checks`, the bicycle's finding 4): a tee's branch as a cantilever from
its weld against PL³/3EI, its stress at the weld's toe, the fatigue range against FAT 71, the stiffness, ISO 4210-6's
pedalling loads, and the refusals."""
import math

import pytest

from aicad import Assembly, N, mm
from aicad.core.graph import ModelError
from aicad.kits import weld
from aicad.kits.weld.weld_frame import FAT
from aicad.profile import Profile, using

STEEL = Profile(process="none", material="steel_4130")
E = 190000.0
G = E / (2 * 1.29)
RUN, BRANCH, L = (38.1, 1.651), (19.05, 0.889), 300.0


class Tee(Assembly):
    """A run along x through the origin and a branch straight up from its axis, coped onto it."""

    def build(self):
        self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=RUN[0] * mm, wall=RUN[1] * mm)
        self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, L * mm), od=BRANCH[0] * mm,
                                wall=BRANCH[1] * mm)
        self.j = weld.cope(self.branch, onto=self.run)


def _tee():
    t = Tee()
    t.record()
    return t


def _section(od, wall):
    d = od - 2 * wall
    return math.pi / 4 * (od ** 2 - d ** 2), math.pi / 64 * (od ** 4 - d ** 4)


def _checks(p=50.0, **over):
    t = _tee()
    at0 = (0 * mm, 0 * mm, 0 * mm)
    tip = (0 * mm, 0 * mm, L * mm)
    args = {"holds": [weld.Hold(at0, fix="all", on=t.run)],
                "cases": {"push": [weld.FrameLoad(tip, (p * N, 0 * N, 0 * N))], "pull": [weld.FrameLoad(tip, (-p * N, 0 * N, 0 * N))]},
                "fatigue": [weld.Cycles(("push", "pull"), 100_000), weld.Cycles(("push",), 2_000_000)],
                "stiffness": [weld.Stiffness("push", at=tip, along=(1, 0, 0))]}
    args.update(over)
    with using(STEEL):
        return t, weld.frame_checks(t, **args)


def test_the_branch_is_a_cantilever_from_its_weld():
    """P 50N sideways at the branch's top, the run held at the weld: the top moves PL³/3EI + PL/(G A/2), L 300mm (the
    run's own length carries nothing); the stiffness is P over that. The branch's stress is read at the weld's toe,
    the run's radius (19.05mm) up from the node: M = P (L - 19.05), sigma = M r / I against 4130's 440MPa."""
    _, (push, pull, fat, saddle, stiff) = _checks()
    a, i = _section(*BRANCH)
    moved = 50 * L ** 3 / (3 * E * i) + 50 * L / (G * a / 2)
    assert stiff.ok and stiff.measured.dim == "stiffness"
    assert stiff.measured.value == pytest.approx(50 / moved, rel=1e-6) and stiff.expected == "information"
    sigma = 50 * (L - RUN[0] / 2) * BRANCH[0] / 2 / i
    assert push.ok and push.measured.value == pytest.approx(sigma, rel=1e-6) and "440MPa" in push.expected
    assert "branch" in push.note and pull.measured.value == pytest.approx(sigma, rel=1e-6)
    # push to pull: twice the stress, against FAT 71 at 1e5 cycles, 71 (2e6/1e5)^(1/3) = 192.7MPa
    allow = FAT.value * (2e6 / 1e5) ** (1 / 3)
    assert fat.measured.value == pytest.approx(2 * sigma, rel=1e-6) and allow == pytest.approx(192.7, abs=0.05)
    assert fat.ok == (2 * sigma <= allow) and f"{allow:.3g}MPa" in fat.expected and "the weld" in fat.expected
    # 0 to push at 2e6 cycles: FAT 71 itself
    assert saddle.measured.value == pytest.approx(sigma, rel=1e-6) and "71MPa" in saddle.expected


def test_the_checks_go_as_the_load_and_fail_naming_the_fix():
    _, (push, _, fat, _, stiff) = _checks(p=200.0)
    _, (push1, _, _fat1, _, stiff1) = _checks(p=50.0)
    assert push.measured.value == pytest.approx(4 * push1.measured.value, rel=1e-9)
    assert stiff.measured.value == pytest.approx(stiff1.measured.value, rel=1e-9)
    assert not fat.ok and "a larger or thicker tube" in fat.fix and "branch" in fat.fix
    _, (yielded, *_) = _checks(p=600.0)
    assert not yielded.ok and "branch yields" in yielded.fix


def test_a_stiffness_floor():
    t = _tee()
    tip = (0 * mm, 0 * mm, L * mm)
    _, checks = _checks(stiffness=[weld.Stiffness("push", at=tip, along=(1, 0, 0), floor=50 * N / mm)])
    assert not checks[-1].ok and "under 50N/mm" in checks[-1].fix
    _, checks = _checks(stiffness=[weld.Stiffness("push", at=tip, along=(1, 0, 0), floor=1 * N / mm)])
    assert checks[-1].ok and checks[-1].expected == ">= 1N/mm"
    del t


def test_iso_4210_6_pedalling_loads_balance_on_the_spindle():
    """1100N down on a pedal 175mm out at 45deg forward and down: the crank's torque about the spindle, 1100 x 175
    cos 45deg = 136.1N·m, is taken by the chain's top run at the ring's 101mm, so the two loads' moments about y add to
    nothing; the pedal's lever sideways, 150mm, twists the shell by 1100 x 0.15 = 165N·m about x."""
    cases = weld.pedalling((0 * mm, 0 * mm, 0 * mm), (-400 * mm, 0 * mm, 70 * mm))
    assert sorted(cases) == ["pedal left", "pedal right"]
    for name, side in (("pedal left", 1), ("pedal right", -1)):
        pedal, chain = cases[name]
        assert [f.value for f in pedal.force] == pytest.approx([0, 0, -1100])
        my = pedal.moment[1].value + chain.moment[1].value
        assert my == pytest.approx(0, abs=1e-9)
        assert pedal.moment[1].value == pytest.approx(1100 * 0.175 * math.cos(math.radians(45)))
        assert pedal.moment[0].value == pytest.approx(-side * 1100 * 0.150)
        tension = math.sqrt(sum(f.value ** 2 for f in chain.force))
        assert 1300 < tension < 1400 and chain.force[0].value < 0  # pulled back toward the rear axle


@pytest.mark.parametrize("over, words", [
    ({"holds": []}, "holds= is a list of weld.Hold"),
    ({"cases": {}}, "cases= is a dict"),
    ({"cases": {"far": [weld.FrameLoad((500 * mm, 500 * mm, 0 * mm), (1 * N, 0 * N, 0 * N))]}, "fatigue": (),
          "stiffness": ()}, "no tube's centreline passes within"),
    ({"holds": [weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="z")]}, "free to move"),
    ({"fatigue": [weld.Cycles(("push", "nope"), 100)]}, "fatigue= takes weld.Cycles"),
    ({"stiffness": [weld.Stiffness("nope", at=(0 * mm, 0 * mm, 0 * mm))]}, "stiffness= takes weld.Stiffness"),
    ({"holds": [weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="q")]}, "weld.Hold fix="),
])
def test_refusals(over, words):
    with pytest.raises(ModelError) as err:
        _checks(**over)
    assert words in str(err.value) and err.value.code == "bad-check-args"


def test_a_tube_with_no_metal_is_refused():
    t = _tee()
    with using(Profile(process="none")), pytest.raises(ModelError, match="has no stiffness or strength data"):
        weld.frame_checks(t, holds=[weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="all")],
                          cases={"push": [weld.FrameLoad((0 * mm, 0 * mm, L * mm), (1 * N, 0 * N, 0 * N))]})


def test_a_stiffness_off_the_tubes_moves_with_its_part():
    """A point 50mm beside the top on an arm (on=the branch), read with its node in place before the solve: pushed
    along x at the top, the point moves as the top does (the arm along y turns only about z, which a push along x
    does not)."""
    t = _tee()
    tip, beside = (0 * mm, 0 * mm, L * mm), (0 * mm, 50 * mm, L * mm)
    with using(STEEL):
        *_, off, at_tip = weld.frame_checks(
            t, holds=[weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="all", on=t.run)],
            cases={"push": [weld.FrameLoad(tip, (50 * N, 0 * N, 0 * N))]},
            stiffness=[weld.Stiffness("push", at=beside, along=(1, 0, 0), on=t.branch),
                       weld.Stiffness("push", at=tip, along=(1, 0, 0))])
    assert off.measured.value == pytest.approx(at_tip.measured.value, rel=1e-9)
    with using(STEEL), pytest.raises(ModelError, match="no tube's centreline passes within"):
        weld.frame_checks(t, holds=[weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="all", on=t.run)],
                          cases={"push": [weld.FrameLoad(tip, (50 * N, 0 * N, 0 * N))]},
                          stiffness=[weld.Stiffness("push", at=beside)])


def test_the_chains_top_run_is_the_tangent_over_ring_and_cog():
    """Equal ring and cog on a level axle: the top run is level, r above both centres, so the chain pulls straight
    back with T = 1100 x 175 cos 45deg / r. A smaller cog tilts it down toward the axle: (r - r2) / L of a radian."""
    level = weld.pedalling((0 * mm, 0 * mm, 0 * mm), (-400 * mm, 0 * mm, 0 * mm), ring=50 * mm, cog=50 * mm)
    _, chain = level["pedal right"]
    fx, fy, fz = (f.value for f in chain.force)
    assert fz == pytest.approx(0, abs=1e-9) and fy == pytest.approx(0, abs=1e-9)
    assert -fx == pytest.approx(1100 * 175 * math.cos(math.radians(45)) / 50)
    _, chain = weld.pedalling((0 * mm, 0 * mm, 0 * mm), (-400 * mm, 0 * mm, 0 * mm), ring=101 * mm,
                              cog=34.7 * mm)["pedal right"]
    fx, _, fz = (f.value for f in chain.force)
    assert math.atan2(-fz, -fx) == pytest.approx(math.asin((101 - 34.7) / 400), rel=1e-9)


def test_a_branch_beside_its_run_has_its_toe_nearer():
    """A branch ending 10mm off the run's axis (a seat stay beside the seat tube) leaves the run's outside
    sqrt(19.05² - 10²) = 16.21mm along it from its end, where a centred one leaves at the run's radius."""

    class Beside(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=RUN[0] * mm,
                                 wall=RUN[1] * mm)
            self.branch = weld.tube((0 * mm, 10 * mm, 0 * mm), (0 * mm, 10 * mm, L * mm), od=12.7 * mm,
                                    wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

    t = Beside()
    t.record()
    with using(STEEL):
        tf = weld.tube_frame(t)
    [toe] = {e for m, ends in enumerate(tf.toes) for e in ends if tf.member_parts[m] is t.branch and e is not None}
    assert toe == pytest.approx(math.sqrt(19.05 ** 2 - 10 ** 2))


class ButtedTee(Assembly):
    """`Tee` with a double-butted branch: its butts the plain branch's wall, its middle thinner."""

    def build(self):
        self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=RUN[0] * mm, wall=RUN[1] * mm)
        self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, L * mm), od=BRANCH[0] * mm,
                                wall=BRANCH[1] * mm, butt=weld.Butt(0.6 * mm, length=60 * mm, taper=30 * mm))
        self.j = weld.cope(self.branch, onto=self.run)


def test_a_butted_branch_reads_its_butt_at_the_weld():
    """Merge review: a butted tube is split where its butts, tapers and middle meet, each stretch its own wall, a
    taper at its thinner end. Its worst stress is where the taper starts, 60mm up, on the middle's 0.6mm wall (the
    taper read thin: conservative), over the plain branch's toe; the thinner middle makes the top move more."""
    t = ButtedTee()
    t.record()
    tip = (0 * mm, 0 * mm, L * mm)
    with using(STEEL):
        push, stiff = weld.frame_checks(t, holds=[weld.Hold((0 * mm, 0 * mm, 0 * mm), fix="all", on=t.run)],
                                        cases={"push": [weld.FrameLoad(tip, (50 * N, 0 * N, 0 * N))]},
                                        stiffness=[weld.Stiffness("push", at=tip, along=(1, 0, 0))])
    _, (plain, *rest) = _checks()
    _, i = _section(BRANCH[0], 0.6)
    assert push.measured.value == pytest.approx(50 * (L - 60) * BRANCH[0] / 2 / i, rel=1e-6)
    assert push.measured.value > plain.measured.value
    assert stiff.measured.value < 0.9 * rest[-1].measured.value


def test_a_stiffness_under_a_case_of_weight_alone_needs_its_force():
    """A stiffness is a force over a motion: a case with no FrameLoad to read the force from is refused where it is
    asked for, naming per= (#137)."""
    tip = (0 * mm, 0 * mm, L * mm)
    alone = {"cases": {"gravity": [weld.Weight()]}, "fatigue": []}
    with pytest.raises(ModelError, match="per="):
        _checks(**alone, stiffness=[weld.Stiffness("gravity", at=tip, along=(0, 0, -1))])
    _checks(**alone, stiffness=[weld.Stiffness("gravity", at=tip, along=(0, 0, -1), per=10 * N)])
