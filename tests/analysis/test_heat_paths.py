"""Heat along the connections a design declares (`thermal.paths`), against sums done by hand."""

import pytest

from aicad import Assembly, Box, FlowPort, Part, Sim, Thing, W, build, connect, degC, given, hour, limit, m, mm
from aicad.kits import thermal


class Room(Thing):
    temperature = 20 * degC

    def build(self):
        self.air = FlowPort("heat")


class Heater(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)  # 0.648 kg, 570 J/K
        self.skin = FlowPort("heat")


class Lamp(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Bath(Assembly):
    """A heater in a tank of water, insulated from the room: 6 W/K out."""

    watts = 60 * W

    def build(self):
        self.heater, self.room = Heater(), Room()
        self.water = thermal.HeatMass(holds=4186.0)
        self.film = thermal.HeatPath(passes=12.0)
        self.wall = thermal.Insulation(area=1 * m * m, thickness=5 * mm, conductivity=0.03)
        connect(self.heater.skin, self.film.a)
        connect(self.film.b, self.water.skin, self.wall.a)
        connect(self.wall.b, self.room.air)
        limit(self.heater, "temperature", at_most=36 * degC)
        limit(self.water, "temperature", at_most=100 * degC)

    def checks(self):
        yield thermal.source(self.heater, self.watts)


def rows(asm, **kw):
    return {r.name: r for r in build(asm, **kw).checks}


def test_a_settled_bath():
    got = rows(Bath())
    assert got["bath.heater temperature at most 36 °C"].measured == pytest.approx(20 + 60 / 6 + 60 / 12)
    assert got["bath.water temperature at most 100 °C"].measured == pytest.approx(30.0)


def test_a_bath_that_warms():
    class Warming(Bath):
        def sims(self):
            yield Sim("switched on", given(self.room, temperature=20 * degC), over=1 * hour,
                      start=given(self.heater, temperature=20 * degC) + given(self.water, temperature=20 * degC))

    got = rows(Warming())["warming.water temperature at most 100 °C in 'switched on'"].measured
    from scipy.linalg import expm
    import numpy as np
    c = np.array([0.24 * 2.7 * 880, 4186.0])
    a = np.array([[-12.0, 12.0], [12.0, -18.0]]) / c[:, None]
    settled = np.array([15.0, 10.0])
    assert got == pytest.approx(20 + (settled - expm(a * 3600) @ settled)[1], abs=0.05)


def test_heat_put_into_the_water_is_counted():
    class Stirred(Bath):
        def checks(self):
            yield from super().checks()
            yield thermal.source(self.water, 30 * W)

    assert rows(Stirred())["stirred.water temperature at most 100 °C"].measured == pytest.approx(20 + 90 / 6)


def test_a_design_joined_to_nothing_whose_temperature_is_known_is_refused():

    class Lone(Assembly):
        def build(self):
            self.a, self.b, self.link = thermal.HeatMass(holds=1.0), thermal.HeatMass(holds=1.0), thermal.HeatPath(passes=1.0)
            connect(self.a.skin, self.link.a)
            connect(self.link.b, self.b.skin)
            limit(self.a, "temperature", at_most=30 * degC)

    got = rows(Lone())["lone.a temperature at most 30 °C"]
    assert got.status == "fail" and "connect it, through a HeatPath, to a room" in got.message


def test_heat_that_reaches_no_junction_is_refused():
    class Leaky(Bath):
        def build(self):
            super().build()
            self.lamp = Lamp().at(300 * mm, 0 * mm)

        def checks(self):
            yield from super().checks()
            yield thermal.source(self.lamp, 5 * W)

    got = rows(Leaky())["leaky.water temperature at most 100 °C"]
    assert got.status == "fail" and "the 5W of leaky.lamp reach no junction" in got.message


def test_a_wall_known_within_a_tenth_gives_a_band():
    class Wall(thermal.Insulation):
        within = 0.1

    class Banded(Assembly):
        def build(self):
            self.room, self.water = Room(), thermal.HeatMass(holds=4186.0)
            self.block = Heater()
            self.wall = Wall(area=1 * m * m, thickness=5 * mm, conductivity=0.03)
            connect(self.block.skin, self.water.skin, self.wall.a)
            connect(self.wall.b, self.room.air)
            limit(self.water, "temperature", at_most=30.5 * degC)  # 30, or 31.1 through the poorest wall: 31.3 with what is allowed for between the places tried

        def checks(self):
            yield thermal.source(self.water, 60 * W)

    got = rows(Banded())["banded.water temperature at most 30.5 °C"]
    assert got.status == "pass" and got.warns == "limit-band" and "to 31.3)" in got.message


def test_the_flow_out_of_an_end_falls_as_more_flows_in_so_it_is_not_said_to_rise_with_heat():
    from aicad.analysis.plugin import one_way
    from aicad.kits.thermal.thermal_paths import HeatPaths
    assert "heat_flow" in HeatPaths.writes and one_way(HeatPaths()) == (frozenset(), frozenset())


def test_a_path_that_passes_less_than_nothing_is_refused():
    class Backwards(Bath):
        def build(self):
            super().build()
            self.leak = thermal.HeatPath(passes=-3.0)
            connect(self.water.skin, self.leak.a)
            connect(self.leak.b, self.room.air)

    got = [d for d in build(Backwards()).diagnostics if d.level == "error"]
    assert [d.code for d in got] == ["bad-call-args"] and "HeatPath passes -3 W/K" in got[0].message


def test_a_path_uncertain_by_more_than_all_of_it_is_refused():
    class Vague(Bath):
        def build(self):
            super().build()
            self.leak = thermal.HeatPath(passes=3.0, within=-0.5)

    got = [d for d in build(Vague()).diagnostics if d.level == "error"]
    assert [d.code for d in got] == ["bad-call-args"] and "within=-0.5" in got[0].message


def test_what_a_start_does_not_name_settles_in_the_sims_own_room():
    class Two(Assembly):
        def build(self):
            self.room = Room()
            self.a, self.b = thermal.HeatMass(holds=1000.0), thermal.HeatMass(holds=1000.0)
            self.to_a, self.to_b = thermal.HeatPath(passes=1.0), thermal.HeatPath(passes=1.0)
            connect(self.room.air, self.to_a.a, self.to_b.a)
            connect(self.to_a.b, self.a.skin)
            connect(self.to_b.b, self.b.skin)
            limit(self.b, "temperature", at_least=79 * degC, during="heat")

        def sims(self):
            yield Sim("oven", given(self.room, temperature=80 * degC), over=1 * hour, start=given(self.a, temperature=80 * degC),
                      doing="heat")

    got = rows(Two())["two.b temperature at least 79 °C in 'oven'"]
    assert got.status == "pass" and got.measured == pytest.approx(80.0, abs=0.01), got.message
    assert "started with two.a temperature as given" in got.message


def test_a_start_holds_for_everything_joined_to_what_it_names():
    """The water and the liner are at one temperature: a start that names the water is the liner's too."""
    class Lined(Bath):
        def build(self):
            super().build()
            self.liner = thermal.HeatMass(holds=500.0)
            connect(self.water.skin, self.liner.skin)
            limit(self.liner, "temperature", at_most=100 * degC)

        def sims(self):
            yield Sim("from hot", given(self.room, temperature=20 * degC), over=1 * hour, start=given(self.water, temperature=80 * degC))

    got = rows(Lined())
    for what in ("water", "liner"):
        row = got[f"lined.{what} temperature at most 100 °C in 'from hot'"]
        assert row.measured == pytest.approx(80.0, abs=0.01), row.message
        assert "started with lined.water temperature as given and the rest settled" in row.message
