"""`overload.carries_ok` read from a design: its loads from the assembly's `sims()`, what it yields and moves by held to its
limits. CalculiX is stood in for by a hand formula (`_reckoned`) but in the test that needs it; `test_benchmarks` holds
the real one to closed forms."""
import shutil

import numpy as np
import pytest

from aicad import Assembly, Box, MPa, N, Part, Sim, build, degC, given, mm
from aicad.analysis.program import Answer, Program, ProgramError, ProgramRun, Settled
from aicad.checks import Input
from aicad.core.graph import ModelError
from aicad.kits import overload
from aicad.kits.overload.ccx_run import OFF, OVER, WORKING, LoadStage
from aicad.kits.overload.kernel import overloaded

pytest.importorskip("netgen")
LONG, WIDE, DEEP = 80.0, 10.0, 12.0
YIELDS = 250 * WIDE * DEEP**2 / 6 / LONG  # N: steel's yield reached at the bar's root


class Arm(Part):
    """A bar held at its left end and pushed down at its right."""

    material = "steel"
    process = "cnc"

    def build(self):
        self.bar = Box(LONG * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Stepped(Arm):
    """The same with a block on it: a sharp inside corner."""

    def build(self):
        super().build()
        self.block = Box(20 * mm, WIDE * mm, 10 * mm).at(-20 * mm, 0 * mm, DEEP * mm)


class Rig(Assembly):
    Arm = Arm
    load = 1.2 * YIELDS
    asked = {}

    def build(self):
        self.arm = self.Arm()

    def sims(self):
        yield Sim("pushed", given(self.arm.tip, force=(0 * N, 0 * N, -self.load * N)))

    def checks(self):
        yield overload.carries_ok(self.arm, held=[self.arm.root], name="holds", **{"strain": 0.05, "margin": 1.1, **self.asked})


def holds(**how):
    result = build(type("Rig", (Rig,), how)(), level="heavy", only=["holds"])
    assert len(result.checks) == 1, result.diagnostics
    return result.checks[0]


def _reckoned(strain, moves=2.0, sets=0.2, off=0.0):
    """CalculiX's place taken: `strain` everywhere, by `off` of itself less on the first mesh asked for."""
    asked = []

    def overloaded_(case, **how):
        asked.append(case)
        now = strain * (1 - off if len(asked) == 1 else 1)
        flat = np.full((len(case.mesh.tets), 4), now)
        got = {name: LoadStage(np.full_like(case.mesh.points, far / 3**0.5), flat) for name, far in
               ((WORKING, moves), (OFF, sets), (OVER, moves))}
        return Answer(got, (Settled("nothing", 0, 1),), (Input("program", "by hand", "derived"),))
    overloaded_.asked = asked
    return overloaded_


@pytest.mark.parametrize("answers, asked, code", [
    ({"strain": 0.02}, {}, None),
    ({"strain": 0.06}, {}, "over-strained"),
    ({"strain": 0.045, "off": 0.3}, {}, "strain-unresolved"),  # under the limit, and not by what it is sure of
    ({"strain": 0.02}, {"moves": 2.5 * mm, "sets": 0.3 * mm}, None),
    ({"strain": 0.02}, {"moves": 1.5 * mm}, "moves-too-far"),
    ({"strain": 0.02}, {"sets": 0.1 * mm}, "moves-too-far"),
])
def test_what_comes_back_is_held_to_each_limit(monkeypatch, answers, asked, code):
    monkeypatch.setattr(overloaded, "overloaded", _reckoned(**answers))
    check = holds(asked=asked)
    assert (check.code if not check.passed else None) == code, check.message
    assert any(i.name == "program" for i in check.inputs)


def test_what_goes_out_is_the_design_s(monkeypatch):
    stood_in = _reckoned(0.01)
    monkeypatch.setattr(overloaded, "overloaded", stood_in)
    check = holds(asked={"curve": ((260 * MPa, 0), (400 * MPa, 0.15))})
    coarse, fine = stood_in.asked
    assert len(fine.mesh.tets) > len(coarse.mesh.tets)
    assert fine.curve == ((260, 0), (400, 0.15)) and fine.margin == 1.1
    assert fine.dead.sum(axis=0) == pytest.approx((0, 0, -Rig.load))
    assert np.ptp(fine.mesh.points[fine.fast.any(axis=1), 0]) < 1e-6  # the root's face and nothing else
    assert "curve = " in "\n".join(map(str, check.inputs))


def test_a_sharp_corner_that_yields_is_no_pass(monkeypatch):
    monkeypatch.setattr(overloaded, "overloaded", _reckoned(0.04))
    check = holds(Arm=Stepped)
    assert check.code == "strain-unresolved" and "sharp inside corner" in check.message


def test_one_that_did_not_settle_is_a_failed_check_at_its_line(monkeypatch):
    def never(case, **how):
        raise ProgramError("CalculiX did not settle on an answer", code="program-unsettled")
    monkeypatch.setattr(overloaded, "overloaded", never)
    check = holds()
    assert not check.passed and check.code == "program-unsettled" and '"pushed"' in check.message


def test_without_the_program_the_check_fails_and_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr("aicad.analysis.program.shutil.which", lambda name: None)
    check = holds()
    assert not check.passed and check.code == "program-missing" and "calculix-ccx" in check.message


@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_a_bar_past_its_yield_holds_until_all_of_its_root_yields():
    """A rectangle carries 1.5 times the moment it first yields at (its plastic modulus over its elastic one)."""
    check = holds(asked={"margin": 1.1})  # 1.32 times
    assert check.passed and 0 < check.measured < 0.05, check.message
    assert any("CalculiX" in str(i.value) for i in check.inputs)
    check = holds(load=1.5 * YIELDS, asked={"margin": 1.5})  # 2.25 times
    assert not check.passed and check.code in ("program-unsettled", "over-strained"), check.message


def test_what_it_is_told_is_checked():
    arm = Arm()
    with pytest.raises(ModelError, match="a share: 0.05 for 5%"):
        overload.carries_ok(arm, held=[arm.root], strain=5)
    with pytest.raises(ModelError, match="rising plastic strains"):
        overload.carries_ok(arm, held=[arm.root], strain=0.05, curve=((400 * MPa, 0), (250 * MPa, 0.1)))


def test_a_part_nothing_loads_is_told_so():
    check = holds(sims=lambda self: ())
    assert not check.passed and "say what pushes on it" in check.message


@pytest.mark.parametrize("arm, code, words", [({"material": "aluminium_6061"}, "over-strained", "no strength at"),
                                              ({"material": "pla", "process": "fdm"}, "bad-check-args", "printed")])
def test_a_metal_too_hot_for_its_figures_and_a_print_are_never_passed(arm, code, words):
    class Hot(Rig):
        Arm = type("Arm", (Arm,), arm)

        def sims(self):
            yield Sim("hot", given(self.arm.tip, force=(0 * N, 0 * N, -1 * N)), given(self.arm, temperature=300 * degC))

    [check] = build(Hot(), level="heavy", only=["holds"]).checks
    assert check.code == code and words in check.message, check.message


def test_a_program_killed_on_the_way_says_how_far_it_got(monkeypatch):
    """Stopped by the machine (out of memory), not by its own words: hours of a solve would else say nothing."""
    monkeypatch.setattr(Program, "version", property(lambda self: "by hand"))

    def killed(run, command, *args):
        (run.folder / "run.sta").write_text("  STEP  INC  ATT  ITRS  TOT TIME  STEP TIME  INC TIME\n"
                                            "     1         41     1     6  0.430000E+00  0.430000E+00  0.810915E-02\n")
        raise ProgramError("CalculiX (ccx) stopped, exit -9", code="program-failed")
    monkeypatch.setattr(ProgramRun, "do", killed)
    check = holds()
    assert check.code == "program-failed" and "It stopped at 43% of the load" in check.message
