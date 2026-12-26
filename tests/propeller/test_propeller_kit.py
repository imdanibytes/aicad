"""The propeller kit read from a design: the blade it works out, its body for either hand, and what its two checks say of a
propeller that is too weak, too hungry, too fast or of a material nobody described. `test_benchmarks` holds the sums."""
import math
import re

import numpy as np
import pytest

from aicad import A, Assembly, Box, N, Part, Sim, V, build, m, mm, rpm
from aicad.core.graph import ModelError
from aicad.core.units import UnitError
from aicad.kernel.faces import exact_volume
from aicad.kits import propeller
from aicad.core.surroundings import Surroundings
from aicad.kits.aero.wing_sections import AIR_ROUGH, AIR_SMOOTH, polygon
from aicad.kits.propeller.blade_air import blow
from aicad.profile import load_profile

BLADES = propeller.shape(thrust=2 * N, diameter=200 * mm, speed=8000 * rpm)
MOTOR = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.4 * A, 9857 * rpm), most=17 * A)
ON = {"motor": MOTOR, "volts": (14 * V, 16.8 * V)}


class Rotor(Assembly):
    process, material = "sls", "aluminium_6061"  # stiff: a blade that hardly twists
    blades = BLADES
    flies = {}
    holds = {}

    def build(self):
        self.prop = propeller.Propeller(shape=self.blades)

    def checks(self):
        yield propeller.flies_ok(self.prop, **{**ON, "thrust": 2 * N, "reserve": 1, **self.flies}, name="flies")
        yield propeller.blades_ok(self.prop, **{**ON, **self.holds}, name="holds")


def rotor(profile=None, **how):
    result = build(type("Rotor", (Rotor,), how)(), profile)
    return {c.name: c for c in result.checks}, result


def test_a_propeller_that_does_its_job_passes_and_says_how():
    checks, result = rotor()
    assert result.ok and not result.diagnostics
    flies, holds = checks["flies"], checks["holds"]
    assert "2N takes" in flies.message and flies.measured.value >= flies.expected.value == 2
    assert holds.measured.value < holds.expected.value == pytest.approx(276 / 3)
    assert [i.name for i in flies.inputs][:2] == ["motor", "air"]


@pytest.mark.parametrize("name, code, how", [
    ("flies", "propeller-thrust", {"flies": {"reserve": 2}}),
    ("flies", "propeller-current", {"flies": {"motor": propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.4 * A, 9857 * rpm),
                                                                      most=7 * A)}}),
    ("flies", "propeller-tip-speed", {"flies": {"volts": (14 * V, 30 * V)}}),
    ("holds", "propeller-stress", {"holds": {"margin": 40}}),
])
def test_one_that_does_not_fails_by_its_own_code(name, code, how):
    checks, _ = rotor(**how)
    assert {n: c.code for n, c in checks.items() if c.status == "fail"} == {name: code}, checks[name].message


def test_a_material_nobody_described_is_asked_for():
    checks, _ = rotor(material="pa12")
    assert {c.code for c in checks.values()} == {"unknown-material"}
    assert "modulus" in checks["holds"].message


def test_a_soft_blade_turns_coarser_and_draws_more(tmp_path):
    (tmp_path / "project.toml").write_text("[materials.pa12]\nmodulus = 1650\nyield_strength = 48\n")
    (stiff, _), (soft, _) = rotor(), rotor(load_profile(tmp_path / "project.toml"), material="pa12")
    assert soft["holds"].expected.value == 16
    amps = [float(c["flies"].message.split("takes ")[-1].split(" ")[0]) for c in (stiff, soft)]
    assert amps[1] > 1.03 * amps[0]


def test_the_two_hands_are_mirror_images():
    class Pair(Assembly):
        process, material = "sls", "aluminium_6061"

        def build(self):
            self.left = propeller.Propeller(shape=BLADES)
            self.right = propeller.Propeller(shape=BLADES.other_hand()).at(0 * mm, 60 * mm, 0 * mm)

    result = build(Pair())
    assert result.ok, result.diagnostics
    left, right = (exact_volume(result.built.children[n].local_body.shape) for n in ("left", "right"))
    assert left == pytest.approx(right, rel=1e-6)
    hub = math.pi / 4 * (BLADES.hub**2 - 36)
    r = np.linspace(BLADES.hub / 2, 100, 400)
    blades = 2 * np.trapezoid([polygon(BLADES.section(x))[0] for x in r], r)
    root = BLADES.section(BLADES.hub / 2)[:, 1]
    assert left == pytest.approx(blades + hub * (np.ptp(root) + 2), rel=0.02)


def test_the_blade_gives_the_thrust_it_was_asked_for_and_wastes_little():
    both = [blow(BLADES, 8000, Surroundings().air(), state) for state in (AIR_ROUGH, AIR_SMOOTH)]
    assert np.mean([b.thrust for b in both]) == pytest.approx(2, rel=0.01)
    power = np.mean([b.torque for b in both]) * 8000 * math.pi / 30
    ideal = 2**1.5 / math.sqrt(2 * Surroundings().air().density * math.pi * 0.1**2)  # momentum alone: no drag, no swirl, no tips
    assert 0.5 < ideal / power < 0.8


def test_thin_air_takes_more_speed():
    low, high = (propeller.shape(thrust=2 * N, diameter=200 * mm, speed=8000 * rpm, air=Surroundings(altitude=h)) for h in (0 * mm, 3e6 * mm))
    assert high.chords[7] > 1.2 * low.chords[7]


@pytest.mark.parametrize("how, says", [
    ({"thrust": 60 * N}, "at most about"),
    ({"blades": 1}, "from 2 to 8"),
    ({"blades": 2.0}, "from 2 to 8"),
    ({"thick": 0.1}, "two shares"),
    ({"hub": 210 * mm}, "half the diameter"),
    ({"speed": 8000}, "speed"),
    ({"lift": 1.4}, "0.2 to 1"),
])
def test_what_no_blade_can_be_is_refused(how, says):
    with pytest.raises((ModelError, UnitError), match=says):
        propeller.shape(**{"thrust": 2 * N, "diameter": 200 * mm, "speed": 8000 * rpm, **how})


@pytest.mark.parametrize("how, says", [
    ({"volts": (16 * V, 14 * V)}, "nearly flat"),
    ({"motor": 920}, "Motor"),
    ({"thrust": 0 * N}, "over 0"),
    ({"reserve": 0.5}, "reserve"),
])
def test_a_check_asked_wrong_is_refused(how, says):
    prop = propeller.Propeller(shape=BLADES)
    with pytest.raises(ModelError, match=says):
        propeller.flies_ok(prop, **{**ON, "thrust": 2 * N, **how})


def test_a_motor_turns_slower_under_load_than_with_none():
    with pytest.raises(ModelError, match="slower than"):
        propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.4 * A, 15000 * rpm), most=17 * A)


def test_a_hub_too_small_for_its_hole_is_refused():
    result = build(propeller.Propeller(shape=BLADES, hole=19 * mm))
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["bad-feature-args"]


class Boom(Part):
    process, material = "none", "aluminium_6061"

    def build(self):
        self.bar = Box(100 * mm, 20 * mm, 20 * mm)


class OnABoom(Rotor):
    def build(self):
        super().build()
        self.boom = Boom().at(60 * mm, 0 * mm, -40 * mm)


def test_what_stands_in_its_air_takes_some_of_its_lift():
    def flat_out(kind, **how):
        [flies] = build(type("Craft", (kind,), {"flies": how})(), only=["flies"]).checks
        return flies.message, float(re.search(r"it lifts ([\d.]+)", flies.message)[1]), flies.foretells[1].likely
    (none, bare, stand), (names, left, under), (_, alone, _) = flat_out(Rotor), flat_out(OnABoom), flat_out(OnABoom, alone=True)
    assert "Nothing in craft stands in its air" in none and "takes 3% of its lift: boom" in names
    assert alone == bare and 0.95 * bare < left < 0.99 * bare
    assert under == stand  # a thrust stand has no boom


def test_a_thrust_stand_can_try_what_the_check_worked_out():
    """What `aicad canary` asks for: the power at the thrust asked, and the thrust and the current flat out."""
    [flies] = [c for c in build(Rotor(), only=["flies"]).checks if c.name == "flies"]
    power, thrust, amps = flies.foretells
    assert flies.status == "pass" and (power.unit, thrust.unit, amps.unit) == ("W", "N", "A")
    assert 2.0 < thrust.at_least < 2.5  # more than the check asks: a drone in the propeller's air takes some of it
    assert amps.at_most == ON["motor"].most
    for f in flies.foretells:
        assert f.low < f.likely < f.high and f.stage == "running" and f.parts == ("rotor.prop",)


def test_a_propeller_lifts_less_up_a_mountain_and_nothing_on_mars():
    def sims(self):
        yield Sim("up", surroundings=Surroundings(altitude=4000 * m))
        yield Sim("Mars", surroundings=Surroundings("mars"))

    checks, _ = rotor(sims=sims)
    assert checks["flies in 'up'"].measured.value == pytest.approx(checks["flies"].measured.value * 0.669, rel=0.15)  # its air's weight
    assert checks["flies in 'Mars'"].code == "propeller-thin-air"
