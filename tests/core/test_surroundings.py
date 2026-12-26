"""`Surroundings`: the planets' and gases' figures against published ones, what goes over what, and how a sim, a run and a
project say them."""
import pytest

from aicad import Assembly, Box, Part, Phase, Sim, W, build, degC, given, kPa, m, minute, mm
from aicad.core.graph import ModelError
from aicad.core.surroundings import AIRY, HEAVY, Surroundings, SurroundingsError
from aicad.kits import thermal
from aicad.profile import Profile, load_profile, split_overrides


@pytest.mark.parametrize("said, kelvin, pressure, density", [
    ({}, 288.15, 101325, 1.225),  # the US Standard Atmosphere 1976, its table
    ({"altitude": 5000 * m}, 255.7, 54020, 0.7361),
    ({"altitude": 11000 * m}, 216.65, 22632, 0.3639),
    ({"altitude": 20000 * m}, 216.65, 5475, 0.0880),
    ({"planet": "venus"}, 737, 9.2e6, 65),  # NSSDC's fact sheet
    ({"planet": "titan"}, 93.65, 146700, 5.3),  # Huygens
])
def test_the_air_is_the_published_one(said, kelvin, pressure, density):
    air = Surroundings(**said).air()
    assert (air.kelvin, air.pressure, air.density) == (pytest.approx(kelvin, rel=2e-3), pytest.approx(pressure, rel=2e-3),
                                                       pytest.approx(density, rel=1e-2))


@pytest.mark.parametrize("gas, density, viscosity, sound, conductivity", [  # at 300K and one atmosphere (NIST's webbook)
    ("helium", 0.1625, 19.9e-6, 1019, 0.156),
    ("carbon dioxide", 1.797, 15.0e-6, 269, 0.0168),
    ("hydrogen", 0.0819, 8.95e-6, 1319, 0.186),
])
def test_a_gas_is_its_own(gas, density, viscosity, sound, conductivity):
    air = Surroundings(gas=gas, temperature=26.85).air()
    assert [air.density, air.viscosity, air.sound, air.conductivity] == [
        pytest.approx(density, rel=0.01), pytest.approx(viscosity, rel=0.02), pytest.approx(sound, rel=0.01),
        pytest.approx(conductivity, rel=0.03)]


def test_the_narrower_goes_over_the_wider():
    up = Surroundings(altitude=3000 * m, temperature=30 * degC, gravity=9.7)
    assert Surroundings(gas="helium").over(up) == Surroundings(gas="helium", altitude=3000 * m, temperature=30, gravity=9.7)
    assert Surroundings(altitude=1000 * m).over(up) == Surroundings(altitude=1000 * m, gravity=9.7)
    assert Surroundings("mars").over(up) == Surroundings("mars")
    assert Surroundings().over(up) == up and not Surroundings()


def test_it_says_what_it_changes():
    assert Surroundings("mars").changes == {AIRY, HEAVY}
    assert Surroundings(gas="helium").changes == {AIRY} and Surroundings(gravity=1).changes == {HEAVY}
    assert not Surroundings().changes


@pytest.mark.parametrize("said, why", [
    ({"planet": "pluto"}, "planet is one of earth, mars"),
    ({"gas": "phlogiston"}, "gas is one of air"),
    ({"altitude": 3000}, "altitude is like 3000 \\* m"),
    ({"temperature": -300}, "temperature is a number of °C"),
    ({"gravity": -1}, "gravity is like 3.7"),
])
def test_what_makes_no_sense_is_refused(said, why):
    with pytest.raises(SurroundingsError, match=why):
        Surroundings(**said)


@pytest.mark.parametrize("said, why", [
    ({"altitude": 200_000 * m}, "the air of earth is known from -500 to 84000m"),
    ({"planet": "venus", "altitude": 50_000 * m}, "known at its ground"),
    ({"planet": "moon", "pressure": 1 * kPa}, "has no air of its own"),
    ({"gas": "carbon dioxide", "pressure": 9000 * kPa}, "carbon dioxide"),  # half way to a liquid
])
def test_air_nobody_gave_figures_for_is_refused(said, why):
    with pytest.raises(SurroundingsError, match=why):
        Surroundings(**said).air()


def test_a_run_goes_over_the_project(tmp_path):
    (tmp_path / "project.toml").write_text('[surroundings]\naltitude = "3km"\ngravity = 9.7\n')
    project = load_profile(tmp_path / "project.toml")
    assert project.surroundings == Surroundings(altitude=3000 * m, gravity=9.7)
    laid, left = split_overrides(project, {"surroundings.temperature": "-20degC", "width": "3mm"})
    assert laid.surroundings == Surroundings(altitude=3000 * m, gravity=9.7, temperature=-20) and left == {"width": "3mm"}


@pytest.mark.parametrize("line, why", [('height = "3km"', "unknown key"), ("altitude = 3", "surroundings.altitude"),
                                       ('planet = "pluto"', "planet is one of")])
def test_a_project_that_says_nonsense_is_refused_by_the_key(tmp_path, line, why):
    (tmp_path / "project.toml").write_text(f"[surroundings]\n{line}\n")
    with pytest.raises(Exception, match=why) as refused:
        load_profile(tmp_path / "project.toml")
    assert refused.value.code == "bad-profile"


class Block(Part):
    process, material = "none", "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)


def _built(*sims):
    class Bench(Assembly):
        def build(self):
            self.block = Block()

    Bench.sims = lambda self: iter(sims)
    return build(Bench())


def test_a_sim_nothing_feels_is_refused():
    [row] = [c for c in _built(Sim("up", surroundings=Surroundings(altitude=3000 * m))).checks if c.status == "fail"]
    assert row.code == "bad-sim" and "nothing in the design feels the air round it" in row.message


def test_a_sim_in_time_stands_in_one_place():
    block = Block()
    with pytest.raises(ModelError, match="hold all through a sim in time"):
        Sim("up", over=2 * minute, phases=[Phase("on", given(block, temperature=20 * degC), at=0 * minute, lasting=1 * minute,
                                                 surroundings=Surroundings("mars"))])


def test_what_the_run_stands_in_is_what_a_check_reads():
    """The same design and check in four places: nothing kept from one is read in another."""
    class Bench(Assembly):
        def build(self):
            self.block = Block()

        def checks(self):
            yield thermal.source(self.block, 5 * W)
            yield thermal.network(ambient=20 * degC)
            yield thermal.temps_ok(self.block, below=290 * degC, name="hot")

    def hot(**said):
        [row] = build(Bench(), Profile(surroundings=Surroundings(**said)), only=["hot"]).checks
        return getattr(row.measured, "value", row.measured)

    here = hot()
    alike = {"temperature": 20 * degC}
    assert hot(gas="helium", **alike) < here < hot(planet="mars", **alike) < hot(pressure=0 * kPa, **alike)
    assert hot() == here
