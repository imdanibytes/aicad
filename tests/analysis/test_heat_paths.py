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
        self.film = thermal.HeatPath(conductance=12.0)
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
    assert got["bath.heater temperature at most 36.0"].measured == pytest.approx(20 + 60 / 6 + 60 / 12)
    assert got["bath.water temperature at most 100.0"].measured == pytest.approx(30.0)


def test_a_bath_that_warms():
    class Warming(Bath):
        def sims(self):
            yield Sim("switched on", given(self.room, temperature=20 * degC), over=1 * hour,
                      start=given(self.heater, temperature=20 * degC) + given(self.water, temperature=20 * degC))

    got = rows(Warming())["warming.water temperature at most 100.0 in 'switched on'"].measured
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

    assert rows(Stirred())["stirred.water temperature at most 100.0"].measured == pytest.approx(20 + 90 / 6)


def test_a_design_joined_to_nothing_whose_temperature_is_known_is_refused():

    class Lone(Assembly):
        def build(self):
            self.a, self.b, self.link = thermal.HeatMass(holds=1.0), thermal.HeatMass(holds=1.0), thermal.HeatPath(conductance=1.0)
            connect(self.a.skin, self.link.a)
            connect(self.link.b, self.b.skin)
            limit(self.a, "temperature", at_most=30 * degC)

    got = rows(Lone())["lone.a temperature at most 30.0"]
    assert got.status == "fail" and "connect it, through a HeatPath, to a room" in got.message


def test_heat_that_reaches_no_junction_is_refused():
    class Leaky(Bath):
        def build(self):
            super().build()
            self.lamp = Lamp().at(300 * mm, 0 * mm)

        def checks(self):
            yield from super().checks()
            yield thermal.source(self.lamp, 5 * W)

    got = rows(Leaky())["leaky.water temperature at most 100.0"]
    assert got.status == "fail" and "the 5W of leaky.lamp reach no junction" in got.message
