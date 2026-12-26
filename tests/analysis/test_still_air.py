"""What still air and the room take from skin that faces its own part (`thermal_still`, `thermal_openings`): the formulas'
limits, exact shapes, and heat sinks that were built and measured, none of them used to choose a figure here."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Count, Extrude, Length, Part, Shell, Sketch, Surroundings, W, build, kPa, mm
from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.kits import thermal
from aicad.kits.thermal.thermal_network import flows, solve_network
from aicad.kits.thermal.thermal_nodes import ThermalAir, ThermalNode
from aicad.kits.thermal.thermal_still import (
    CONDUCTIVITY,
    DRIVE,
    PRANDTL,
    StillSkin,
    air_round,
    coefficient,
    emitted,
    passing,
    still_air,
)

ROOM = 20.0


class Sink(Part):
    """An extruded sink, its fins along +y and up z, or lying where `level`."""

    process, material = "none", "aluminium_6063"
    fins: Count = 11
    fin: Length = 3 * mm
    width: Length = 123 * mm
    high: Length = 30 * mm
    tall: Length = 100 * mm
    base: Length = 6 * mm

    def build(self):
        pitch, base = (self.width - self.fin) / (self.fins - 1), self.base
        points = [(0 * mm, 0 * mm), (self.width, 0 * mm)]
        for i in reversed(range(self.fins)):
            a = pitch * i
            points += [(a + self.fin, base), (a + self.fin, base + self.high), (a, base + self.high), (a, base)]
        self.body = Extrude(Sketch.polygon(points=[p for i, p in enumerate(points) if i not in (2, len(points) - 1)]), self.tall)


class Black(Sink):
    emissivity = 1.0


def _rises(parts: dict, watts=10.0, room=ROOM, convection=thermal.FREE_AIR, insulated=lambda model: ()) -> dict:
    """name -> `(rise, least, most)` K of each of `parts`, far apart in one room, each giving `watts`."""
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.kits.thermal.kernel.thermal_reader import network_of

    class Room(Assembly):
        def build(self):
            for i, (name, part) in enumerate(parts.items()):
                setattr(self, name, part.at(1000 * i * mm, 0 * mm, 0 * mm))

        def checks(self):
            for name in parts:
                yield thermal.source(getattr(self, name), watts * W)

    result = build(Room())
    decl = thermal.network(ambient=room, convection=convection, insulated=insulated(result.built.part))
    with running(CheckRun(mass=MassReader(result.built, result.profile))):
        found = network_of(result.built, decl, result.profile)["temperature"]
    return {k.path.rpartition(".")[2]: (t - room, found.bands[k][0] - room, found.bands[k][1] - room)
            for k, t in found.values.items() if k.kind == "part"}


def test_a_gap_reads_as_the_two_limits_of_elenbaas():
    for el in (0.01, 1.0, 50.0, 1e5):
        plate = 0.59 * el ** 0.25
        assert passing(el) * plate == pytest.approx((576 / el ** 2 + 2.873 / el ** 0.5) ** -0.5, rel=1e-3)
    assert passing(0.01) * 0.59 * 0.01 ** 0.25 == pytest.approx(0.01 / 24, rel=1e-2)
    assert passing(1e6) == pytest.approx(1.0, abs=1e-6) and passing(0.0) == 0.0
    open_ = StillSkin(0.5, 0, 0.1)
    assert coefficient((open_, open_._replace(gap=0.0)), 20.0, ROOM, still_air()) == pytest.approx(coefficient((open_,), 20.0, ROOM, still_air()))  # half shut in


def test_a_hollow_gives_the_room_what_its_mouth_does():
    assert emitted(0.3, ()) == 0.3
    # a black hollow as its mouth; a bright one more than its share of the room, by what it reflects
    assert emitted(1.0, ((1.0, 0.25),)) == pytest.approx(0.25)
    assert 0.1 * 0.25 < emitted(0.1, ((1.0, 0.25),)) < 0.1


def _read(part) -> tuple:
    from aicad.kernel.triangulate import body_mesh
    from aicad.kits.thermal.kernel.thermal_openings import openings
    nodes, corners, whole = body_mesh(build(part).built.body.shape, 0.2, 0.5)
    assert whole
    return openings(nodes[corners])


class Cup(Part):
    """A box 100mm square and 60mm high, 10mm thick, open at the top."""

    process, material = "none", "aluminium_6063"

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 60 * mm)
        self.hollow = Shell(self.body.top, 10 * mm)


def test_a_cups_inside_sees_the_room_through_its_mouth_alone():
    sees, _ = _read(Cup())
    # every line that leaves the inside goes out by the mouth, so skin times its share of the room is the mouth's area
    assert sum(area * room for area, room in sees) == pytest.approx(0.08 ** 2, rel=0.05)
    assert sum(area for area, _ in sees) == pytest.approx(0.08 ** 2 + 4 * 0.08 * 0.05, rel=0.02)


def test_a_block_faces_nothing_of_its_own():
    class Block(Part):
        process, material = "none", "aluminium_6063"

        def build(self):
            self.body = Box(100 * mm, 50 * mm, 20 * mm)

    sees, skin = _read(Block())
    assert sees == () and all(x.gap == math.inf for x in skin)
    # up and down by their area over their rim, its sides by their height
    assert {x.faces: x.length for x in skin} == {1: pytest.approx(5 / 300), -1: pytest.approx(5 / 300), 0: pytest.approx(0.02)}


def test_an_upright_gap_is_read_by_its_width_and_height():
    held, = (x for x in _read(Sink())[1] if x.gap < math.inf)
    area, per = held.share, held.gap
    assert held.length == pytest.approx(0.1) and per == pytest.approx(DRIVE * 0.009 ** 4 / 0.1, rel=1e-3)
    assert area == pytest.approx(10 * (2 * 0.03 + 0.009) * 0.1, rel=0.02)  # both fins and the base between


def test_fins_too_close_for_air_run_hotter_not_cooler():
    got = _rises({"few": Sink(fin=1 * mm), "many": Sink(fins=62, fin=1 * mm)})
    assert got["many"][0] > 1.5 * got["few"][0]


def test_dark_fins_radiate_as_the_box_round_them_less_what_passes_through():
    # radiation alone: a stated convection that is next to nothing
    got = _rises({"sink": Black()}, watts=2.0, convection=thermal.convection(1e-6))
    box = 2 * (0.123 * 0.1 + 0.036 * 0.1 + 0.123 * 0.036)
    cold, warm = ROOM + 273.15, ROOM + 273.15 + got["sink"][0]
    per = 5.670374419e-8 * (warm ** 4 - cold ** 4) / (warm - cold)
    # a line that goes in at the foot of a gap and out at its head meets no fin: the box's by a few hundredths less
    assert 0.94 * per * box < 2.0 / got["sink"][0] < per * box


def test_a_stated_convection_is_taken_as_it_is():
    got = _rises({"sink": Sink(fins=62, fin=1 * mm)}, convection=thermal.convection(5.0))
    area = 2 * 0.123 * 0.1 + 0.012 * 0.1 + 62 * 0.06 * 0.1 + 2 * (0.123 * 0.006 + 62 * 0.001 * 0.03)
    assert 10.0 / got["sink"][0] == pytest.approx(5.0 * area, rel=0.03)  # and a little radiation


# --- built and measured ---------------------------------------------------------------------------------------------


class PlateFins(Part):
    """Nine 150 x 200 x 2mm aluminium plates with eight blocks 50 x 200 x 16.5mm between their middles, upright."""

    process, material = "none", "aluminium_6063"
    emissivity = 0.09  # the paper's own

    def build(self):
        points, back = [], []
        for i in range(9):
            a = i * 18.5
            points += ([(a, -25)] if i else []) + [(a, -75), (a + 2, -75)] + ([(a + 2, -25)] if i < 8 else [])
            back = ([(a + 2, 25)] if i < 8 else []) + [(a + 2, 75), (a, 75)] + ([(a, 25)] if i else []) + back
        self.body = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in points + back]), 200 * mm)


def test_what_is_insulated_gives_nothing_off():
    air = thermal.convection(1000.0)  # radiation next to nothing
    open_ = _rises({"sink": Sink()}, convection=air)["sink"][0]
    shut = _rises({"sink": Sink()}, convection=air, insulated=lambda room: room.sink.body.side[0])["sink"][0]
    area = 2 * 0.123 * 0.1 + 2 * 0.006 * 0.1 + 11 * 0.06 * 0.1 + 2 * (0.123 * 0.006 + 11 * 0.003 * 0.03)
    assert open_ / shut == pytest.approx((area - 0.0123) / area, rel=1e-3)


class Backed(Assembly):
    """A sink on a warm wall, the wall under foam: as a part, and by the face of the sink that is on it."""

    def build(self):
        self.wall = Wall().at(61.5 * mm, -5 * mm, 0 * mm)
        self.sink = Sink()

    def checks(self):
        yield thermal.source(self.wall, 10 * W)
        yield thermal.network(ambient=ROOM, insulated=(self.wall,), name="wall")
        yield thermal.network(ambient=ROOM, insulated=(self.wall, self.sink.body.side[0]), name="both")


class Wall(Part):
    process, material = "none", "aluminium_6063"

    def build(self):
        self.body = Extrude(Sketch.rect(123 * mm, 10 * mm), 100 * mm)


def test_a_wall_under_foam_and_a_face_on_it_count_once():
    lines = [c for c in build(Backed(), only=["thermal"]).checks if c.name in ("wall", "both")]
    assert len(lines) == 2 and all(c.passed for c in lines), lines
    hottest = {c.message.split("hottest: ")[1].split(";")[0] for c in lines}
    assert len(hottest) == 1, hottest  # the face is covered by the wall already


def test_a_measured_plate_fin_sink_is_in_its_range():
    """"Thermal Analysis of Vertical Plate Fin Heat Sink", E3S Web of Conferences 170, 01022 (2020): 25W in a room at
    28.3°C held its skin at 41.4°C."""
    rise, low, high = _rises({"sink": PlateFins()}, watts=25.0, room=28.3)["sink"]
    assert low < 41.4 - 28.3 < high
    assert rise == pytest.approx(41.4 - 28.3, rel=0.05)


class Yazicioglu(Sink):
    """A sink that was measured with its base sunk in concrete (so 1mm here: only its front gives heat off)."""

    emissivity = 0.0  # the watts below are what the air took


MEASURED = {  # (fin height, gap, mm): fins, W the air took, K over the room
    (5, 5.85): (21, 47.65, 96.07), (5, 8.8): (16, 48.39, 93.98), (5, 14.7): (11, 48.56, 95.84),
    (5, 32.4): (6, 47.2, 105.32), (5, 85.5): (3, 46.1, 110.92),
    (15, 5.85): (21, 16.18, 30.72), (15, 8.8): (16, 17.0, 30.41), (15, 14.7): (11, 17.41, 30.83),
    (15, 32.4): (6, 16.66, 36.32), (15, 85.5): (3, 15.79, 41.55),
    (25, 5.85): (21, 16.87, 25.61), (25, 8.8): (16, 17.85, 23.16), (25, 14.7): (11, 18.33, 24.46),
    (25, 32.4): (6, 17.54, 27.19), (25, 85.5): (3, 16.41, 35.48)}


def test_fifteen_measured_sinks_are_in_their_ranges():
    """Yazicioglu's sinks (METU, 2005), fins 250mm tall on a 180mm base: the rises are measured, the watts Tari and Mehrtash's
    (2012, table 4), who solved for what the back lost. The misses over a tenth stay shown here, never fitted: all read cool
    but the widest gap of the lowest fins."""
    off = {}
    for (high, gap), (fins, watts, measured) in MEASURED.items():
        sink = Yazicioglu(fins=fins, width=(3 * fins + (fins - 1) * gap) * mm, high=high * mm, tall=250 * mm, base=1 * mm)
        rise, low, most = _rises({"sink": sink}, watts=watts, insulated=lambda room: room.sink.body.side[0])["sink"]
        assert low < measured < most, (high, gap)
        if abs(rise / measured - 1) > 0.1:
            off[high, gap] = round(rise / measured, 2)
    assert off == {(5, 85.5): 1.11, (15, 8.8): 0.82, (25, 8.8): 0.86, (25, 14.7): 0.9}


def test_a_low_wall_leaves_the_skin_beside_it_open():
    """Between walls half as high as their gap and more the base is in the gap; between lower ones it is open."""
    for high, base in ((6, 0.009), (3, 0.0)):
        held = sum(x.share for x in _read(Sink(high=high * mm))[1] if x.gap < math.inf)
        assert held == pytest.approx(10 * (2 * high / 1000 + base) * 0.1, rel=0.03)


# --- open skin --------------------------------------------------------------------------------------------------------


def _open(tri) -> tuple:
    from aicad.kits.thermal.kernel.thermal_openings import openings
    sees, skin = openings(tri)
    assert sees == ()
    return tuple(x._replace(share=x.share / sum(y.share for y in skin)) for x in skin)


def _turned(outline) -> np.ndarray:
    """The triangles of `outline` (`(r, x)` from one end of the x axis to the other) turned about x."""
    turn = np.linspace(0, 2 * np.pi, 73)
    at = np.array([[(x, r * np.cos(a), r * np.sin(a)) for a in turn] for r, x in outline])
    a, b, c, d = at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]
    return np.concatenate([np.stack(t, axis=2).reshape(-1, 3, 3) for t in ((a, c, b), (a, d, c))])


@pytest.mark.parametrize("across", (5.0, 20.0, 50.0, 150.0))
def test_a_lying_cylinder_reads_as_the_formula_for_one(across):
    """Churchill and Chu's own formula for a long lying cylinder (1975), which aicad does not use."""
    skin = _open(_turned([(0, 1000), (across / 2, 1000), (across / 2, 0), (0, 0)]))
    for rise in (5.0, 40.0):
        ra = DRIVE * rise * (across / 1e3) ** 3
        nu = (0.6 + 0.387 * ra ** (1 / 6) / (1 + (0.559 / PRANDTL) ** (9 / 16)) ** (8 / 27)) ** 2
        assert coefficient(skin, rise, 40 - rise / 2, still_air()) == pytest.approx(nu * CONDUCTIVITY / (across / 1e3), rel=0.08)


def test_a_ball_reads_as_the_formula_for_one():
    """Churchill's for a ball. A small one gives off more than ours says (air all round it conducts): it errs hot."""
    for across, low, high in ((10.0, 0.5, 1.0), (50.0, 0.7, 1.0), (200.0, 0.9, 1.15)):
        arc = np.linspace(0, np.pi, 37)
        skin = _open(_turned([(across / 2 * np.sin(a), across / 2 * np.cos(a)) for a in arc]))
        for rise in (5.0, 40.0):
            ra = DRIVE * rise * (across / 1e3) ** 3
            nu = 2 + 0.589 * ra ** 0.25 / (1 + (0.469 / PRANDTL) ** (9 / 16)) ** (4 / 9)
            assert low < coefficient(skin, rise, 40 - rise / 2, still_air()) / (nu * CONDUCTIVITY / (across / 1e3)) < high


def test_cold_skin_facing_down_sheds_as_warm_skin_facing_up():
    up, down = ((StillSkin(1.0, faces, 0.05),) for faces in (1, -1))
    assert coefficient(up, 20.0, 30.0, still_air()) == coefficient(down, -20.0, 50.0, still_air()) == pytest.approx(  # one film
        2 * coefficient(down, 20.0, 30.0, still_air()))


def test_what_a_contact_covers_is_the_skin_on_that_side():
    node = ThermalNode(1.0, 1.0, (0.5,) * 3, 100.0, 0.01, skin=(StillSkin(0.4, 1, 0.1), StillSkin(0.4, -1, 0.1), StillSkin(0.2, 0, 0.1)))
    left = node.covered(0.4, (0.0, 0.0, -1.0))
    assert left.exposed == pytest.approx(0.6)
    assert {x.faces: x.share for x in left.skin} == {1: pytest.approx(2 / 3), 0: pytest.approx(1 / 3)}


@pytest.mark.parametrize("watts", (0.01, 1.0, 100.0))
def test_the_coefficient_agrees_with_the_rise_it_leads_to(watts):
    """A plate in a box's still air, the box's wall in the room's: what each gives off is what it is given."""
    plate, wall, air = PartKey("m.plate"), PartKey("m.wall"), EntityKey("air", "m#air0")
    skin = (StillSkin(0.5, 1, 0.02), StillSkin(0.3, -1, 0.02), StillSkin(0.2, 0, 0.1, 1.0, 5.0))
    nodes = {k: ThermalNode(0.02, 0.02, (0.0,) * 3, 100.0, 0.01, skin=skin) for k in (plate, wall)}
    box = ThermalAir(air, (plate,), (wall,), 0.0, (1.0, 0.67, 1.33), still=still_air())
    t = solve_network(nodes, {}, {plate: watts}, ROOM, 1.0, airs=(box,), still=still_air())
    for over, area, around in ((t[plate] - t[air], 0.02, t[air]), (t[wall] - ROOM, 0.01, ROOM)):
        assert coefficient(skin, over, around, still_air()) * over * area == pytest.approx(watts, rel=1e-6)
    assert -coefficient(skin, t[wall] - t[air], t[air], still_air()) * (t[wall] - t[air]) * 0.01 == pytest.approx(watts, rel=1e-6)
    assert flows(nodes, t, ROOM, 1.0, airs=(box,), still=still_air()) == pytest.approx(watts, rel=1e-6)


@pytest.mark.parametrize("said, gravity, conductivity, kinematic, spreads", [  # W/(m·K), m²/s and m²/s at 300K and one atmosphere
    ({"gas": "helium"}, 9.80665, 0.156, 19.9e-6 / 0.1625, 0.156 / 0.1625 / 5193),
    ({"gas": "carbon dioxide"}, 9.80665, 0.0168, 15.0e-6 / 1.797, 0.0168 / 1.797 / 853),
    ({"gravity": 1.62}, 1.62, 0.0263, 1.59e-5, 2.25e-5),
])
def test_an_upright_plate_in_another_gas_or_gravity(said, gravity, conductivity, kinematic, spreads):
    """Churchill and Chu's formula written out with the gas's published figures, a 1m plate 20K over it."""
    rayleigh = gravity / 300 * 20 / kinematic / spreads
    by_hand = conductivity * (0.825 + 0.387 * rayleigh ** (1 / 6) / (1 + (0.492 * spreads / kinematic) ** (9 / 16)) ** (8 / 27)) ** 2
    assert coefficient((StillSkin(1.0, 0, 1.0),), 20.0, 16.85, still_air(Surroundings(**said))) == pytest.approx(by_hand, rel=0.06)


def test_air_is_read_at_the_film_between_the_skin_and_what_it_meets():
    """Air's figures at 100°C in White's Viscous Fluid Flow, table A-2: a plate at 180°C in air at 20°C."""
    conductivity, drive, prandtl = still_air().at(100.0)
    assert conductivity == pytest.approx(0.0314, rel=0.02) and prandtl == pytest.approx(0.70, rel=0.03)
    assert drive == pytest.approx(9.80665 / 373.15 / 2.31e-5 / 3.29e-5, rel=0.05)


def test_no_air_takes_no_heat_but_what_shines():
    empty = air_round(Surroundings(pressure=0 * kPa))
    assert coefficient((StillSkin(1.0, 0, 1.0),), 20.0, ROOM, empty.still) == 0 and empty.draught == (0, 0, 0)
