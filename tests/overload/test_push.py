"""`overload.push` read from a design: the way a sim moves a face, the four figures it writes, and what a limit makes of them.
CalculiX is stood in for by a force written by hand (`by_hand`) but in the last test; `test_benchmarks` holds the real one to
closed forms."""
import shutil

import numpy as np
import pytest

from aicad import Assembly, Box, MPa, N, Part, Sim, build, given, limit, m, mm
from aicad.analysis.program import Answer, Program, ProgramError, Settled
from aicad.core.graph import ModelError
from aicad.kits import overload, solid
from aicad.kits.overload import pushing
from aicad.kits.overload.ccx_run import Followed, Stance, way_deck

pytest.importorskip("netgen")
LONG, WIDE, DEEP, FAR = 40.0, 8.0, 4.0, 4.0


class Strip(Part):
    """A clip's arm: held at its left end, its right pushed down."""

    material = "steel"
    process = "cnc"

    def build(self):
        self.bar = Box(LONG * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)
        self.port("side", self.bar.front)


class Rig(Assembly):
    by = (0 * mm, 0 * mm, -FAR * mm)
    limits = {}
    asked = {}

    def build(self):
        self.arm = Strip()
        for facet, ends in self.limits.items():
            limit(self, facet, **ends)

    def sims(self):
        yield Sim("snapped", given(self.arm.tip, moved=self.by))

    def checks(self):
        yield overload.push(self.arm, held=[self.arm.root], name="push", **self.asked)


def checks(cls=Rig, **how) -> dict:
    result = build(type("Rig", (cls,), how)(), level="heavy")
    assert result.checks, result.diagnostics
    return {c.name: c for c in result.checks}


@pytest.fixture
def by_hand(monkeypatch):
    """CalculiX's place taken: a force that rises to `peak` halfway and falls to nothing, by `off` of itself more on the first
    mesh, half as much again as the metal's strength over steel's 250MPa is, the part bent as `shape` (a function of its points) says at the end."""
    monkeypatch.setattr(Program, "version", property(lambda self: "by hand"))

    def stand_in(peak=100.0, off=0.0, shape=np.zeros_like):
        asked = []

        def followed_(case, closely=1.0, **how):
            asked.append((case, closely))
            shares = np.linspace(0, 1, 41)
            coarse = len(case.mesh.tets) == len(asked[0][0].mesh.tets)
            size = peak * (1 + off * coarse) * (0.5 + case.stuff[0].curve[0][0] / 500) * (1 - np.abs(2 * shares - 1))
            way = np.array(case.loads[0].by)
            still = np.zeros_like(case.mesh.points)
            none = np.zeros((len(still), 6)), np.zeros(len(still))
            shapes = tuple(Stance(at, bent, *none) for at, bent in ((0.25, still), (0.75, still), (1.0, shape(case.mesh.points))))
            return Answer(Followed(shares, size[:, None] * way / np.linalg.norm(way), shapes), (Settled("nothing", 0, 1),))
        monkeypatch.setattr(pushing, "followed", followed_)
        return asked
    return stand_in


def test_the_figures_are_read_along_the_way_and_held_to_the_limits(by_hand):
    asked = by_hand()
    got = checks(limits={"push_peak": {"at_most": 120 * N}, "push_mean": {"at_least": 60 * N},
                         "push_energy": {"at_least": 0.15 * N * m}})
    push = got["push in 'snapped'"]
    assert push.passed and push.measured == pytest.approx(100, rel=0.02), push.message
    # steel yields at 250 to 390MPa (AISC's survey), 1.56 times as much, and half of that goes into this force
    assert "push_peak 100N (100 to 128), push_mean 50N (50 to 64), push_energy 0.2J" in push.message, push.message
    assert f"{FAR / 2:g}mm along the way" in push.message
    judged = {name.split()[1]: c.passed for name, c in got.items() if "at" in name.split() and "in 'snapped'" in name}
    assert judged == {"push_peak": True, "push_mean": False, "push_energy": True}
    coarse, fine, weakest, strongest = asked  # solved once for them all
    assert [c[0].stuff[0].curve[0][0] for c in asked] == pytest.approx([250, 250, 250, 390])
    assert weakest[0].mesh is strongest[0].mesh is coarse[0].mesh
    assert len(fine[0].mesh.tets) > len(coarse[0].mesh.tets)
    assert coarse[1] == 1.0 and fine[1] == pytest.approx(1.0)
    [way] = {load.by for case, _ in asked for load in case.loads}
    assert way == pytest.approx((0, 0, -FAR))
    assert np.nanmax(np.abs(coarse[0].moves)) == pytest.approx(FAR) and not coarse[0].pushes


def test_two_meshes_apart_widen_the_range_a_limit_reads(by_hand):
    by_hand(off=0.02)
    got = checks(limits={"push_peak": {"at_most": 102 * N}})
    judged = next(c for name, c in got.items() if "push_peak" in name and "in 'snapped'" in name)
    assert "95.3 to 134.0" in judged.message and "its range crosses the limit" in judged.message


def test_a_curve_is_taken_as_the_middle_of_what_the_metal_does(by_hand):
    asked = by_hand()
    curve = ((300 * MPa, 0), (400 * MPa, 0.2))
    got = checks(checks=lambda self: [overload.push(self.arm, held=[self.arm.root], curve=curve, name="push")])
    assert [c[0].stuff[0].curve[1][0] for c in asked[2:]] == pytest.approx([400 * 250 / 320, 400 * 390 / 320])
    said = {i.name: i for i in got["push in 'snapped'"].inputs}
    assert "78% to 122%" in said["varies"].value and "MTR Survey" in said["varies"].source
    assert "the parts' sizes" in said["range"].value


def test_a_metal_that_can_t_be_followed_at_an_end_shows_no_limit_to_hold(monkeypatch, by_hand):
    by_hand()
    stand_in = pushing.followed

    def followed_(case, closely=1.0, **how):
        if case.stuff[0].curve[0][0] > 300:
            raise ProgramError("CalculiX did not settle on an answer", code="program-unsettled")
        return stand_in(case, closely, **how)
    monkeypatch.setattr(pushing, "followed", followed_)
    judged = next(c for name, c in checks(limits={"push_peak": {"at_most": 500 * N}}).items() if "push_peak" in name and "in 's" in name)
    assert judged.code == "not-shown" and "of the strongest material it may be made of" in judged.message


def test_a_part_that_runs_into_itself_shows_no_limit_to_hold(by_hand):
    def folded(points):  # the outer half laid back over the inner
        x = points[:, 0]
        return np.column_stack([np.where(x > 0, -1.9 * x, 0), np.zeros(len(x)), np.where(x > 0, 0.3, 0)])
    by_hand(shape=folded)
    got = checks(limits={"push_peak": {"at_most": 500 * N}})
    judged = next(c for name, c in got.items() if "push_peak" in name and "in 'snapped'" in name)
    assert "runs into itself" in got["push in 'snapped'"].message and f"{0.75 * FAR:g}mm of the {FAR:g}mm" in judged.message
    assert judged.code == "not-shown"


def test_a_push_that_can_t_be_followed_fails_and_is_asked_once(monkeypatch, by_hand):
    by_hand()
    asked = []

    def never(case, closely=1.0, **how):
        asked.append(case)
        raise ProgramError("CalculiX did not settle on an answer", code="program-unsettled")
    monkeypatch.setattr(pushing, "followed", never)
    got = checks(limits={"push_peak": {"at_most": 120 * N}, "push_mean": {"at_least": 60 * N}})
    push = got["push in 'snapped'"]
    assert not push.passed and push.code == "program-unsettled" and "did not settle" in push.message
    assert len(asked) == 1


def test_a_face_pushed_free_is_pushed_evenly(by_hand):
    asked = by_hand()

    class Free(Rig):
        def checks(self):
            yield overload.push(self.arm, held=[self.arm.root], free=[self.arm.tip], curve=((250 * MPa, 0), (400 * MPa, 0.2)))
    build(Free(), level="heavy")
    case = asked[0][0]
    [(far, pull)] = case.pushes
    assert far == pytest.approx(FAR) and pull.sum(axis=0) == pytest.approx((0, 0, -1)) and np.isnan(case.moves).all()
    assert case.stuff[0].curve == ((250, 0), (400, 0.2))


def test_a_stress_check_says_it_can_t_follow_a_face_moved():
    class Asked(Rig):
        def checks(self):
            yield solid.strong_ok(self.arm, held=[self.arm.root], name="strong")
    result = build(Asked(), level="heavy")
    said = " ".join([c.message for c in result.checks if not c.passed] + [d.message for d in result.diagnostics])
    assert "overload.push" in said, said


def test_a_part_no_sim_moves_is_told_how_to(by_hand):
    asked = by_hand()
    got = checks(sims=lambda self: ())
    assert not asked and "moved=(0 * mm, 0 * mm, -3 * mm)" in got["push"].message


class Stop(Strip):
    """What the strip is pushed against, a little under it."""

    material = "petg"
    process = "fdm"


class Pressed(Rig):
    held = ("arm", "stop")

    def build(self):
        super().build()
        self.stop = Stop().at(0 * mm, 0 * mm, -(DEEP + 1) * mm)

    def checks(self):
        yield overload.push(self.arm, self.stop, held=[getattr(self, name).root for name in self.held], name="push", friction=0.2,
                            curve={self.arm: ((250 * MPa, 0), (400 * MPa, 0.2))})


def test_two_parts_go_out_each_of_its_own_stuff(by_hand):
    asked = by_hand()
    got = checks(cls=Pressed)["push in 'snapped'"]
    first, _, weakest, strongest = (case for case, _ in asked)
    assert first.friction == 0.2 and 0 < first.glide < 0.5 and set(first.mesh.body) == {0, 1}
    metal, print_ = (next(of for of in first.stuff if bool(of.curve) == curved) for curved in (True, False))
    assert len(metal.curve) == 2 and 500 < print_.modulus < 1500  # PETG's, less at its infill
    soft, stiff = (min(of.modulus for of in case.stuff) for case in (weakest, strongest))
    assert stiff / print_.modulus == pytest.approx(print_.modulus / soft) == pytest.approx(3431 / 2300) and "petg may be 67% to 149% as stiff" in " ".join(str(i.value) for i in got.inputs)
    assert "MEET1_2" in way_deck(first) and "*PLASTIC" in way_deck(first)


def test_a_part_that_nothing_holds_is_refused(by_hand):
    by_hand()
    got = checks(cls=Pressed, held=("arm",))
    assert "nothing holds or moves" in got["push in 'snapped'"].message


def test_a_curve_says_whose_it_is():
    arm, stop = Strip(), Stop()
    with pytest.raises(ModelError, match="says whose each is"):
        overload.push(arm, stop, held=[arm.root], curve=((250 * MPa, 0),))
    with pytest.raises(ModelError, match="a part it is not asked about"):
        overload.push(arm, held=[arm.root], curve={stop: ((250 * MPa, 0),)})


@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_a_small_push_takes_what_a_beam_does():
    """An end pushed evenly and free to turn: 3EI/L³ of the distance, half that times the distance in work."""
    far = 0.2
    got = checks(by=(0 * mm, 0 * mm, -far * mm),
                 checks=lambda self: [overload.push(self.arm, held=[self.arm.root], free=[self.arm.tip], name="push")])
    push = got["push in 'snapped'"]
    e = 205000.0
    beam = 3 * e * WIDE * DEEP ** 3 / 12 / LONG ** 3 * far
    assert push.passed and push.measured == pytest.approx(beam, rel=0.06), push.message
