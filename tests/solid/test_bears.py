"""What `solid.strong_ok` holds a stress to, and what it says it did not judge: a material's strength at its temperature,
along and across a print's layers and for as long as the load stays; swings between sims; what holds parts together."""
import numpy as np
import pytest

from aicad import Assembly, Box, MPa, N, Part, Phase, Sim, build, degC, given, limit, minute, mm
from aicad.core.graph import ModelError
from aicad.kits import solid
from aicad.kits.solid.bears import crossing
from aicad.strength.data import infill_strength, material

LONG, WIDE, DEEP = 80.0, 10.0, 12.0
PLA = material("pla")


def bent(load: float) -> float:
    """The stress (MPa) at the root of the bar."""
    return 6 * load * LONG / (WIDE * DEEP ** 2)


class Bar(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(LONG * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Print(Bar):
    material, process = "pla", "fdm"
    print_direction = (1, 0, 0)


def built(part=Bar, sims=lambda s: [Sim("pushed", s.push(-400))], **asked):
    """The build of an assembly that asks about a `part` held at one end, in `sims(rig)`, asked with `asked`."""
    class Rig(Assembly):
        def build(self):
            self.arm = part()

        def push(self, load):
            return given(self.arm.tip, force=(0 * N, 0 * N, load * N))

        def sims(self):
            return sims(self)

        def checks(self):
            yield solid.strong_ok(self.arm, held=[self.arm.root], name="strong", **asked)

    return build(Rig(), level="heavy", only=["strong"])


def rig(*args, **asked):
    """The one verdict of `built`."""
    result = built(*args, **asked)
    assert len(result.checks) == 1, result.diagnostics
    return result.checks[0]


def warm(load, celsius):
    return lambda s: [Sim("warm", s.push(load), given(s.arm, temperature=celsius * degC))]


def held(load):
    return lambda s: [Sim("held", s.push(load))]


@pytest.mark.parametrize("up, share", [((1, 0, 0), min(PLA.k_across.value, PLA.z_ratio.value)), ((0, 0, 1), 1.0)])
def test_a_print_is_held_to_what_it_bears_along_and_across_its_layers(up, share):
    check = rig(type("Up", (Print,), {"print_direction": up}), held(-10))
    bears = PLA.s_xy.value * infill_strength(0.4).value * share
    assert check.measured == pytest.approx(bears / bent(10), rel=0.05), check.message
    assert "across them" in check.message and any("infill" in str(i.value) for i in check.inputs)


def test_a_print_needs_more_under_a_load_that_stays_than_under_one_soon_gone():
    stays, gone = rig(Print, held(-15)), rig(Print, held(-15), short=["held"])
    assert (stays.code, stays.expected, gone.passed, gone.expected) == ("over-stressed", 4.0, True, 2.5), stays.message
    assert stays.measured == gone.measured and "short=" in stays.message


def test_a_print_is_as_strong_as_its_temperature_leaves_it():
    mild, hot = (rig(Print, warm(-5, t)) for t in (37.5, 60))
    left = PLA.s_xy.value * infill_strength(0.4).value / 2  # half way from its HDT - 30°C to its HDT - 5°C
    assert f"the {left:.3g}MPa it bears along its layers" in mild.message, mild.message
    assert hot.code == "over-stressed" and hot.measured == 0 and "at 60°C" in hot.message


def test_a_metal_over_the_heat_its_figures_hold_to_bears_nothing():
    check = rig(type("Alu", (Bar,), {"material": "aluminium_6061"}), warm(-1, 200))
    assert check.code == "over-stressed" and "170°C" in check.message


def test_only_what_pulls_a_prints_layers_apart_or_slides_them_crosses_them():
    pull, press, slide, along = [0, 0, 9, 0, 0, 0], [0, 0, -9, 0, 0, 0], [0, 0, 0, 0, 0, 9], [9, 9, 0, 9, 0, 0]
    assert crossing(np.array([pull, press, slide, along], float), (0, 0, 1)) == pytest.approx([9, 0, 9 * 3 ** 0.5, 0])


def ways(s):
    return [Sim("up", s.push(450)), Sim("down", s.push(-450))]


def test_loads_that_differ_from_sim_to_sim_warn_of_the_swing_nobody_read():
    check = rig(sims=ways, margin=1.2)
    assert check.passed and check.warns == "fatigue-unread" and "between=[('up', 'down')]" in check.message, check.message
    small = rig(sims=lambda s: [Sim("up", s.push(40)), Sim("down", s.push(-40))])
    assert small.passed and small.warns is None  # a swing any steel bears, however it is finished


def test_a_swing_said_to_go_between_two_sims_is_held_to_what_the_part_bears_endlessly():
    check = rig(sims=ways, margin=1.2, between=[("up", "down")], endurance=100 * MPa)
    assert check.code == "over-stressed" and "endlessly through up and down" in check.message, check.message
    fine = rig(sims=ways, margin=1.2, between=[("up", "down")], endurance=240 * MPa)
    assert fine.passed and fine.warns is None and fine.measured == pytest.approx(240 / bent(450), rel=0.05), fine.message


@pytest.mark.parametrize("asked, words", [({"between": [("up", "sideways")], "surface": "ground"}, "sideways"),
                                          ({"short": ["later"]}, "later")])
def test_a_sim_the_design_does_not_have_is_refused(asked, words):
    check = rig(sims=ways, **asked)
    assert check.code == "bad-check-args" and words in check.message, check.message


@pytest.mark.parametrize("between, words", [([("up", "down")], "surface="), (["up"], "two sims or more")])
def test_a_swing_with_no_finish_or_one_end_is_refused(between, words):
    arm = Bar()
    with pytest.raises(ModelError, match=words):
        solid.strong_ok(arm, held=[arm.root], between=between)


def test_the_loads_of_each_stage_of_a_sim_in_time_are_read():
    check = rig(sims=lambda s: [Sim("day", over=10 * minute, phases=[Phase("kick", s.push(-4000), at=1 * minute, lasting=2 * minute)])])
    assert check.code == "over-stressed" and "day: kick" in check.message, check.message


class Half(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(LONG / 2 * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Glued(Assembly):
    def build(self):
        self.near, self.far = (Half().at(x * mm, 0 * mm, 0 * mm) for x in (-LONG / 4, LONG / 4))

    def sims(self):
        yield Sim("pushed", given(self.far.tip, force=(0 * N, 0 * N, -100 * N)))

    def checks(self):
        yield solid.strong_ok(self.near, self.far, held=[self.near.root], as_one=[(self.near, self.far)], name="strong")


def test_what_holds_parts_as_one_is_named_with_what_it_carries_and_never_passed_in_silence():
    [check] = build(Glued(), level="heavy", only=["strong"]).checks
    assert check.passed and check.warns == "joint-unread", check.message
    assert "(100N and 4N·m over 120mm²)" in check.message, check.message


class Slender(Assembly):
    """A printed post pushed along its length, warm."""

    def __init__(self, celsius):
        super().__init__()
        self.celsius = celsius

    def build(self):
        self.arm = type("Post", (Print,), {"print_direction": (0, 0, 1)})()
        limit(self, "buckling_factor", at_least=1)

    def sims(self):
        yield Sim("pushed", given(self.arm.tip, force=(-10 * N, 0 * N, 0 * N)), given(self.arm, temperature=self.celsius * degC))

    def checks(self):
        yield solid.buckling(self.arm, held=[self.arm.root], name="buckles")


def test_a_warm_print_buckles_under_less_and_one_with_no_strength_left_has_no_factor():
    cold, mild = ({c.name: c for c in build(Slender(t), level="heavy").checks}["buckles in 'pushed'"].measured for t in (20, 45))
    assert mild == pytest.approx(cold * PLA.at(45).e.value / PLA.e.value, rel=0.01)
    hot = build(Slender(60), level="heavy")
    assert not all(c.passed for c in hot.checks), [(c.name, c.message) for c in hot.checks]
