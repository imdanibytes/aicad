"""The aero kit read off a design: a model rocket whose tube and fins each say what of them is in the air, and what `aero.flies_straight` says
where they are too small, too fast or say nothing. `test_benchmarks` holds the sums."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Datum, Part, Sim, Sketch, Surroundings, attach, build, deg, kPa, m, mm, s
from aicad.core.features import Revolve
from aicad.core.graph import ModelError
from aicad.kernel.faces import bounds
from aicad.kits import aero, wing

WIDE = 20.0  # mm: the tube's radius
FAST = {"nose": (0, 0, 1), "speed": 20_000 * mm / s, "margin": 40 * mm}


class Tube(Part):
    """Nose up, its foot at z 0."""

    process, material = "none", "pa12"

    def build(self):
        self.half = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (WIDE * mm, 0 * mm), (WIDE * mm, 510 * mm), (0 * mm, 600 * mm)]).on(self.half))

        for k in range(4):
            around = math.pi * k / 2
            away = math.cos(around), math.sin(around), 0
            seat = Datum.frame(at=(WIDE * away[0] * mm, WIDE * away[1] * mm, 62 * mm), normal=away, up="-z")
            setattr(self, f"seat{k}", seat)
            self.port(f"side{k}", seat)

    def in_air(self):
        return [aero.RoundBody([(0, WIDE), (510, WIDE), (600, 0)])]


class Fin(wing.Wing):
    process, material = "none", "pa12"
    root, tip, span, sweep = 60 * mm, 30 * mm, 45 * mm, 25 * mm


class Rocket(Assembly):
    fins = 4
    fin = Fin
    how = {}

    def build(self):
        self.tube = Tube()
        for k in range(self.fins):
            setattr(self, f"fin{k}", self.fin())
            attach(getattr(self, f"fin{k}").foot, to=getattr(self.tube, f"side{k}"))

    def checks(self):
        yield aero.flies_straight(**{**FAST, **self.how}, name="straight")


def flown(top=Rocket, **how):
    result = build(type("Rocket", (top,), how)(), only=["straight"])
    [check] = result.checks
    return check, result


def code_of(check) -> str:
    return check.diagnostic.code if getattr(check, "diagnostic", None) else check.code


def test_a_rocket_with_fins_at_its_foot_turns_back_into_the_wind():
    check, _ = flown()
    assert check.status == "pass", check.message
    assert "hardest on fin" in check.message and "Not in these sums" not in check.message


def test_small_fins_do_not_and_it_says_so():
    small = type("Small", (Fin,), {"root": 25 * mm, "tip": 12 * mm, "span": 12 * mm, "sweep": 8 * mm})
    check, _ = flown(fin=small)
    assert check.status == "fail" and code_of(check) == "aero-turns-away"


def test_fins_the_wrong_way_round_or_sideways_are_named():
    for nose, off in ((0, 0, -1), 180), ((1, 0, 0), 90):
        check, _ = flown(how={"nose": nose})
        assert check.status == "fail" and code_of(check) == "aero-turned"
        assert "meets fin" in check.message and f"{off}deg off" in check.message


def test_the_answer_is_the_same_whichever_way_the_design_stands():
    """The wind and the shapes go by the assembly's own axes."""
    class Leaning(Assembly):
        def build(self):
            self.rocket = Rocket().at(300 * mm, 20 * mm, 70 * mm, axis=(1, 2, 0.5), turn=33 * deg)

    straight, _ = flown()
    [leant] = build(Leaning(), only=["straight"]).checks
    assert leant.measured.value == pytest.approx(straight.measured.value, abs=0.2)


def test_a_part_that_says_nothing_of_the_air_is_named():
    class Lugged(Rocket):
        def build(self):
            super().build()
            self.lug = Lug().at(WIDE * mm + 5 * mm, 5 * mm, 300 * mm)

    check, _ = flown(Lugged)
    assert "Not in these sums" in check.message and "lug" in check.message


class Lug(Part):
    process, material = "none", "pa12"

    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)


def test_nothing_that_says_so_too_fast_and_a_shape_that_is_not_the_body_each_fail():
    class Bare(Assembly):
        def build(self):
            self.lug = Lug()

        def checks(self):
            yield aero.flies_straight(**FAST, name="straight")

    class Wrong(Tube):
        def in_air(self):
            return [aero.RoundBody([(0, WIDE), (600, 0)], along=(0, 1, 0))]

    class Sideways(Assembly):
        def build(self):
            self.tube = Wrong()

        checks = Bare.checks

    assert code_of(flown(Bare)[0]) == "aero-nothing"
    assert code_of(flown(how={"speed": 150_000 * mm / s})[0]) == "aero-too-fast"
    check, _ = flown(Sideways)
    assert check.status == "fail" and "the part's body is from" in check.message


@pytest.mark.parametrize("wrong", [{"nose": (0, 0, 0)}, {"nose": 3}, {"speed": 0 * mm / s}, {"angle": 30}])
def test_the_check_refuses_what_it_cannot_reckon(wrong):
    with pytest.raises(ModelError):
        aero.flies_straight(**{**FAST, **wrong})


@pytest.mark.parametrize("wrong", [
    lambda: aero.RoundBody([(0, 1)]), lambda: aero.RoundBody([(0, 1), (0, 1)]), lambda: aero.RoundBody([(0, -1), (5, 1)]),
    lambda: aero.Vane(((0, 0, 0),), ((1, 0, 0),), (0.1,)), lambda: aero.Vane(((0, 0, 0), (0, 0, 9)), ((1, 0, 0), (0, 0, 9)), (0.1, 0.1)),
])
def test_a_shape_that_is_none_is_refused(wrong):
    with pytest.raises(ModelError):
        wrong()


def test_a_wing_says_what_its_body_is():
    fin = Fin()
    result = build(fin)
    assert result.ok
    [vane] = fin.in_air()  # its body rounds the cut trailing edge, by under 0.5mm
    low, high = vane.box()
    box = np.array(bounds(result.built.body.shape))
    assert box[[0, 2]] == pytest.approx(low[[0, 2]], abs=0.5) and box[[3, 5]] == pytest.approx(high[[0, 2]], abs=0.5)
    assert box[4] - box[1] == pytest.approx(0.08 * 60, rel=0.06)


@pytest.mark.parametrize("wrong", [{"span": 0 * mm}, {"thick": (0.5, 0.1)}, {"camber": 0.2}, {"edge": 9 * mm}])
def test_a_wing_that_cannot_be_is_refused(wrong):
    result = build(type("Bad", (Fin,), wrong)())
    assert [d.code for d in result.diagnostics] == ["bad-feature-args"]


def test_a_rocket_is_asked_again_where_a_sim_puts_it():
    """Thinner air is as sea level's to a rocket that flies as much faster as the air is slipperier; one too small for Mars's air
    is told so, not guessed at."""
    def sims(self):
        yield Sim("up", surroundings=Surroundings(altitude=3000 * m))
        yield Sim("Mars", surroundings=Surroundings("mars"))
        yield Sim("vacuum", surroundings=Surroundings(pressure=0 * kPa))

    rows = {c.name: c for c in build(type("Rocket", (Rocket,), {"sims": sims})(), only=["straight"]).checks}
    slower, _ = flown(how={"speed": FAST["speed"] / 1.2754})  # 3km up over sea level, the Standard Atmosphere's kinematic viscosity
    assert rows["straight in 'up'"].measured.value == pytest.approx(slower.measured.value, rel=0.005) != rows["straight"].measured.value
    assert rows["straight in 'Mars'"].code == "aero-thin-air" and rows["straight in 'vacuum'"].code == "bad-surroundings"
