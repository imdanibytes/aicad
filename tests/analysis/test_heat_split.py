"""A part that is not at one temperature (`thermal_split`, #292) and air that warms along its way (#305): the split
network against answers made another way: a fin by its formula, a hot block on a sheet by finite differences, and the
air's rise by its heat balance."""
import math
import re
from dataclasses import replace

import numpy as np
import pytest

from aicad import Assembly, Box, Part, Sim, W, build, degC, given, hour, limit, mm
from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.analysis.plugin import FacetValue, TimeStep
from aicad.kits import growth, thermal
from aicad.kits.growth.growth_data import STEEL_A
from aicad.kits.thermal.thermal_network import AIR_RHO_CP, ThermalNetwork, flows, in_a_row, solve_network
from aicad.kits.thermal.thermal_nodes import CONDUCTOR, WIRE, TouchArea, Slabs, ThermalAir, ThermalLink, ThermalNode
from aicad.kits.thermal.thermal_split import STATIONS, refine, spreading
from tests.analysis.test_growth_kit import _grown

H = 10.0
AIR = thermal.convection(H, H, H)  # and nothing radiates: a fin has a formula of its own only where it sheds evenly
AMBIENT = 25.0


class Heater(Part):
    process, material, emissivity = "none", "copper", 0.0

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Bar(Part):
    process, material, emissivity = "none", "steel", 0.0
    size = (500, 10, 10)

    def build(self):
        self.body = Box(*(x * mm for x in self.size))


class Rod(Assembly):
    def build(self):
        self.heater = Heater()
        self.bar = Bar().at(255 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield thermal.source(self.heater, 20 * W)
        yield thermal.network(ambient=AMBIENT, convection=AIR)
        yield thermal.temps_ok(self.bar, below=200)


def _line(result, name):
    return next(c for c in result.checks if c.name.startswith(name))


def test_a_long_bar_heated_at_its_end_reads_as_a_fin():
    """T = q / sqrt(h P k A) at the hot end, q the heater's 20W less what its own five free faces shed."""
    found = _line(build(Rod(), only=["thermal"]), "thermal.temps_ok(bar)")
    k, area, round_it = 50.0, 1e-4, 0.04
    fin = math.sqrt(H * round_it * k * area) * math.tanh(math.sqrt(H * round_it / (k * area)) * 0.5)
    own = H * 5e-4
    joint = 1 / (4560.0 * area)
    # the heater at T + q_bar * joint sheds own * (T + q_bar * joint)
    rise = 20 / (fin + own * (1 + fin * joint))
    assert not found.passed and found.code == "too-hot"
    assert float(found.measured) - AMBIENT == pytest.approx(rise, rel=0.03)


def _sheet(size, t, k, h, q, chip, at, step=2e-3):
    """The mean rise under a `chip` square giving `q` W to a sheet, by finite differences, shedding from its free skin."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve

    nx, ny = (int(round(s / step)) for s in size)
    ids = np.arange(nx * ny).reshape(nx, ny)
    x, y = ((np.arange(n) + 0.5) * step - n * step / 2 for n in (nx, ny))
    under = ((abs(x[:, None] - at[0]) < chip / 2) & (abs(y[None] - at[1]) < chip / 2)).ravel()
    rim = np.zeros((nx, ny))
    for edge in (rim[0], rim[-1], rim[:, 0], rim[:, -1]):
        edge += 1
    diagonal = h * (step ** 2 * (2.0 - under) + rim.ravel() * step * t)
    rows, columns, values = [], [], []
    for a, b in ((ids[:-1].ravel(), ids[1:].ravel()), (ids[:, :-1].ravel(), ids[:, 1:].ravel())):
        rows += [a, b]
        columns += [b, a]
        values.append(np.full(2 * a.size, -k * t))
        for end in (a, b):
            np.add.at(diagonal, end, k * t)
    rows, columns, values = (np.concatenate(v) for v in ([*rows, ids.ravel()], [*columns, ids.ravel()],
                                                         [*values, diagonal]))
    rise = spsolve(coo_matrix((values, (rows, columns))).tocsr(), under / under.sum() * q)
    return float(rise[under].mean())


@pytest.mark.parametrize("size, t, k, material, q, chip, at", [
    ((200, 200), 2, 50, "steel", 5, 12, (0, 0)),
    ((200, 200), 2, 50, "steel", 5, 12, (80, 80)),
    ((200, 200), 2, 50, "steel", 5, 48, (0, 0)),
    ((400, 60), 3, 50, "steel", 10, 20, (-190, 0)),
    ((300, 300), 2, 160, "aluminium_6061", 20, 20, (-100, 50)),
    ((100, 100), 2, 0.19, "petg", 0.5, 12, (0, 0)),
])
def test_a_small_hot_block_on_a_plate_reads_near_a_finite_difference_sheet(size, t, k, material, q, chip, at):
    class Plate(Bar):
        pass

    class Chip(Part):
        process, material, emissivity = "none", "copper", 0.01

        def build(self):
            self.body = Box(chip * mm, chip * mm, 1 * mm)

    class Board(Assembly):
        def build(self):
            self.plate = Plate()
            self.chip = Chip().at(at[0] * mm, at[1] * mm, t * mm)

        def checks(self):
            yield thermal.source(self.chip, q * W)
            yield thermal.network(ambient=AMBIENT, convection=AIR)
            yield thermal.temps_ok(self.plate, below=290)

    Plate.material, Plate.size = material, (*size, t)
    result = build(Board(), only=["thermal"])
    rise = float(_line(result, "thermal.temps_ok(plate)").measured) - AMBIENT
    sheet = _sheet([s * 1e-3 for s in size], t * 1e-3, k, H, 1.0, chip * 1e-3, [x * 1e-3 for x in at])
    # the chip, over the sheet by the joint's own fall, sheds some of the heat itself
    under, own = (chip * 1e-3) ** 2, H * ((chip * 1e-3) ** 2 + 4 * chip * 1e-6)
    joint = 1 / ((300.0 if material == "petg" else 4560.0) * under)
    assert rise == pytest.approx(q * sheet / (1 + own * (sheet + joint)), rel=0.15)
    said = next(i for i in _line(result, "thermal.network").inputs if i.name == "not at one temperature")
    assert "plate" in said.value


def test_heat_that_covers_a_deep_body_meets_no_spreading():
    assert spreading(1e-4, 1e-4, 0.01, 50.0, 1.0) == 0.0
    # a small patch on a deep wide body: a disc of even heat on a half-space, 8 / (3 pi^2 k a) at its mean
    a = 1e-3
    assert spreading(math.pi * a * a, 1.0, 1.0, 50.0, 1e-3) == pytest.approx(8 / (3 * math.pi ** 2 * 50 * a), rel=0.08)


def _body(length, w, t):
    """A `length` x `w` x `t` m block's slabs along x, y and z, from 0."""
    out, sizes = [], (length, w, t)
    for i, axis in enumerate(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))):
        n, across = STATIONS, [s for j, s in enumerate(sizes) if j != i]
        sides = [2 * sum(across) * sizes[i] / n] * n
        sides[0] += across[0] * across[1]
        sides[-1] += across[0] * across[1]
        out.append(Slabs(axis, 0.0, sizes[i] / n, (length * w * t / n,) * n, tuple(sides)))
    return tuple(out)


def _block(length, w, t, k=50.0, contact=0.0):
    skin = 2 * (length * w + w * t + t * length)
    return ThermalNode(skin, skin - contact, (0.5, 0.5, 0.5), k, length * w * t / skin, body=_body(length, w, t))


def _solver(q, airs=()):
    def solve(nodes, links):
        heat = {k: q.get(n.of or k, 0.0) * n.share for k, n in nodes.items()}
        return solve_network(nodes, links, heat, AMBIENT, H, airs=airs)
    return solve


def test_a_part_at_one_temperature_is_left_whole():
    a, b = PartKey("m.a"), PartKey("m.b")
    nodes = {a: _block(0.1, 0.1, 0.01, k=160.0, contact=0.01), b: _block(0.1, 0.1, 0.01, k=160.0, contact=0.01)}
    patch = TouchArea(0.01, tuple((x, y, 0.01) for x in (0.02, 0.05, 0.08) for y in (0.02, 0.05, 0.08)), (0.0, 0.0, 1.0),
                  (0.01, 0.01))
    links = {(a, b, "metal"): ThermalLink(0.01, (4560.0,) * 3, "metal", (patch,))}
    split, after, joined, _ = refine(nodes, links, {a: 5.0}, AMBIENT, _solver({a: 5.0}))
    assert not split.slabs and not split.crowded and after == nodes and joined == links


def test_a_split_keeps_the_heat_the_skin_and_the_balance():
    hot, bar = PartKey("m.hot"), PartKey("m.bar")
    nodes = {hot: _block(0.01, 0.01, 0.01, k=380.0, contact=1e-4), bar: _block(0.5, 0.01, 0.01, contact=1e-4)}
    links = {(hot, bar, "metal"): ThermalLink(1e-4, (4560.0,) * 3, "metal", (
        TouchArea(1e-4, ((0.0, 0.005, 0.005),), (1.0, 0.0, 0.0), (0.01, 0.5)),))}
    q = {hot: 20.0, bar: 1.0}
    split, after, joined, _ = refine(nodes, links, q, AMBIENT, _solver(q))
    assert split.slabs == {bar: (0, STATIONS)}
    own = [n for n in after.values() if n.of == bar]
    assert sum(n.share for n in own) == pytest.approx(1.0)
    assert sum(n.exposed for n in own) == pytest.approx(nodes[bar].exposed)
    temps = _solver(q)(after, joined)
    assert flows(after, temps, AMBIENT, H) == pytest.approx(21.0, rel=1e-9)
    along = [temps[EntityKey("segment", f"m.bar#{i}")] for i in range(STATIONS)]
    assert along == sorted(along, reverse=True)


def test_air_in_a_row_warms_as_it_passes_each_part():
    ahead, heater, behind = (PartKey(f"m.{n}") for n in ("ahead", "heater", "behind"))
    nodes = {k: _block(0.02, 0.05, 0.05) for k in (ahead, heater, behind)}
    for i, k in enumerate(nodes):  # one after another along x
        moved = tuple(Slabs(s.axis, s.lo + (0.1 * i if s.axis[0] else 0.0), s.pitch, s.volumes, s.surfaces)
                      for s in nodes[k].body)
        nodes[k] = ThermalNode(**{**nodes[k].__dict__, "body": moved})
    flow, q = 30 / 3600, {heater: 240.0}
    whole = ThermalAir(EntityKey("air", "m#air0"), tuple(sorted(nodes)), (), flow, (60.0,) * 3)
    warmed = 240 / (AIR_RHO_CP * flow)
    for along, cold, hot in (((1.0, 0.0, 0.0), ahead, behind), ((-1.0, 0.0, 0.0), behind, ahead)):
        row = tuple(in_a_row(whole, nodes, along))
        temps = solve_network(nodes, {}, q, AMBIENT, H, airs=row)
        assert temps[cold] == pytest.approx(AMBIENT, abs=0.5)
        assert temps[hot] == pytest.approx(AMBIENT + warmed, abs=0.5)
        assert temps[whole.key] == pytest.approx(AMBIENT + warmed, rel=1e-9)
        assert flows(nodes, temps, AMBIENT, H, airs=row) == pytest.approx(240.0, rel=1e-9)
        for k in nodes:
            assert sum(air.shares.get(k, 0.0) for air in row) == pytest.approx(1.0)


class Tunnel(Assembly):
    order, along = (0, 100), "+z"

    def build(self):
        self.fan = Bar().at(0 * mm, 0 * mm, self.order[0] * mm)
        self.element = Bar().at(0 * mm, 0 * mm, self.order[1] * mm)

    def checks(self):
        yield thermal.source(self.element, 240 * W)
        yield thermal.source(self.fan, 0 * W)
        yield thermal.network(ambient=AMBIENT, enclosure=thermal.enclosure(
            (self.fan, self.element), flow=30, along=self.along, convection=thermal.convection(60, 40, 90)))
        yield thermal.temps_ok(self.fan, below=40)


def _tunnel(**kw):
    size = {"size": (50, 50, 20)}
    fan = type("Fan", (Bar,), size)

    class Here(Tunnel):
        def build(self):
            self.fan = fan().at(0 * mm, 0 * mm, self.order[0] * mm)
            self.element = fan().at(0 * mm, 0 * mm, self.order[1] * mm)

    for name, value in kw.items():
        setattr(Here, name, value)
    return _line(build(Here(), only=["thermal"]), "thermal.temps_ok(fan)")


def test_a_fan_behind_the_heater_is_too_hot_and_one_ahead_of_it_is_not():
    ahead, behind, unsaid = _tunnel(), _tunnel(order=(100, 0)), _tunnel(along=None)
    assert ahead.passed and float(ahead.measured) == pytest.approx(AMBIENT, abs=0.5)
    assert not behind.passed and float(behind.measured) == pytest.approx(AMBIENT + 23.9, abs=1.0)
    assert "which part the air meets first is not read" in unsaid.message and "not read" not in ahead.message



class Pad(Part):
    process, material, emissivity = "none", "copper", 0.0

    def build(self):
        self.body = Box(98 * mm, 98 * mm, 2 * mm)


class Plate(Part):
    process, material, emissivity = "none", "steel", 0.0

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 3 * mm)


class Post(Part):
    process, material, emissivity = "none", "copper", 0.9

    def build(self):
        self.body = Box(8 * mm, 8 * mm, 600 * mm)


class Stand(Assembly):
    def build(self):
        self.post = Post()
        self.plate = Plate().at(0 * mm, 0 * mm, 600 * mm)
        self.pad = Pad().at(0 * mm, 0 * mm, 603 * mm)

    def checks(self):
        yield thermal.source(self.pad, 20 * W)
        yield thermal.network(ambient=AMBIENT)
        yield thermal.temps_ok(self.plate, below=300)


def test_a_part_cooled_at_one_small_contact_is_read_where_it_is_hottest():
    """The heat comes in all over the plate and leaves at the post: only that contact has a node of its own, the
    coolest place on the plate, which is as hot as the pad on it everywhere else."""
    result = build(Stand(), only=["thermal"])
    plate = float(_line(result, "thermal.temps_ok(plate)").measured)
    pad = float(re.search(r"pad ([\d.]+)°C", _line(result, "thermal.network").message)[1])
    assert plate == pytest.approx(pad, abs=1.0)


class GrownRod(Rod):
    def checks(self):
        yield thermal.source(self.heater, 20 * W)
        yield thermal.network(ambient=AMBIENT, convection=AIR)
        yield growth.free(anchor=self.heater)


def test_a_part_grows_by_its_mean_temperature_not_its_hottest():
    """A bar hot at one end: its mean rise is what its skin sheds the heat at, 20W less the heater's own share; its hot
    end is several times that."""
    solved = _grown(GrownRod())[1]
    hot, mean, strain = (solved[f] for f in ("temperature", "mean_temperature", "strain"))
    heater, bar = (PartKey(f"grown_rod.{part}") for part in ("heater", "bar"))
    shed = 20 - H * 5e-4 * (hot.values[heater] - AMBIENT)
    assert mean.values[bar] - AMBIENT == pytest.approx(shed / (H * 0.0202), rel=0.03)
    assert hot.values[bar] - AMBIENT > 2 * (mean.values[bar] - AMBIENT)
    assert mean.bands[bar][0] <= mean.values[bar] <= mean.bands[bar][1] < hot.bands[bar][1]
    assert strain.values[bar] == pytest.approx(STEEL_A.number * (mean.values[bar] - 20), rel=1e-6)


def _stepped(split: dict, heat: float, steps: int, lasting: float) -> tuple:
    """`(nominal temperatures, each part's mean)` of the bar's network after `steps` steps of `lasting` s from AMBIENT."""
    bar = PartKey("bar")
    means = {bar: AMBIENT}
    for _ in range(steps):
        now = TimeStep(0.0, lasting, {"mean_temperature": FacetValue(means, "before")})
        nodes = NETWORK._holding(now, split)
        q = NETWORK._kept(now, nodes, {k: heat * (i == 0) for i, k in enumerate(sorted(nodes))}, AMBIENT)
        solved = solve_network(nodes, LINKS, q, AMBIENT, H)
        means = {bar: sum(nodes[k].share * solved[k] for k in nodes)}
    return solved, means[bar]


NETWORK = ThermalNetwork("bench", AMBIENT, (H, H, H))
SLABS = [EntityKey("segment", f"bar#{i}") for i in range(5)]
BAR = {k: ThermalNode(0.004, 0.004, (0.0, 0.0, 0.0), 50.0, 0.0025, of=PartKey("bar"), share=0.2, holds=180.0) for k in SLABS}
LINKS = {(a, b, CONDUCTOR): ThermalLink(0.05, WIRE, CONDUCTOR) for a, b in zip(SLABS, SLABS[1:])}


def test_a_split_part_in_time_holds_the_heat_it_was_given_and_ends_settled():
    """20W into one end of a bar of five nodes: in a second it holds 20J, spread through it and not at its hottest
    place alone; left for days, in long steps or short ones, each node is where the settled network has it."""
    _, mean = _stepped(BAR, 20.0, 1, 1.0)
    assert 180.0 * (mean - AMBIENT) == pytest.approx(20.0, rel=2e-3)
    settled = solve_network(BAR, LINKS, {SLABS[0]: 20.0}, AMBIENT, H)
    for steps, lasting in ((60, 1e4), (3000, 100.0)):
        late, _ = _stepped(BAR, 20.0, steps, lasting)
        assert late == pytest.approx(settled, abs=1e-3)
    assert settled[SLABS[0]] - settled[SLABS[-1]] > 100


def test_an_insulated_split_part_warms_by_what_it_is_given():
    """No way out for its heat: the network is no island in a step of time, and all of the heat stays."""
    shut = {k: replace(nd, exposed=0.0) for k, nd in BAR.items()}
    _, mean = _stepped(shut, 20.0, 10, 9.0)
    assert mean - AMBIENT == pytest.approx(20.0 * 90 / 180.0, rel=1e-9)


ROOM_AIR = thermal.convection(5.0, 2.5, 10.0)


class PaintedHeater(Heater):
    emissivity = 0.05


class PaintedBar(Bar):
    emissivity = 0.5


class WarmingRod(Rod):
    """The bar of `Rod`, cold, and left on; it radiates."""

    lasting = 60

    def build(self):
        self.heater = PaintedHeater()
        self.bar = PaintedBar().at(255 * mm, 0 * mm, 0 * mm)
        limit(self.bar, "temperature", at_most=1000 * degC)

    def checks(self):
        yield thermal.source(self.heater, 0 * W)
        yield thermal.network(ambient=AMBIENT, convection=ROOM_AIR)

    def sims(self):
        cold = given(self.bar, temperature=AMBIENT * degC) + given(self.heater, temperature=AMBIENT * degC)
        yield Sim("left on", given(self.heater, heat=2 * W), over=self.lasting * hour, start=cold)


class Settled(WarmingRod):
    def checks(self):
        yield thermal.source(self.heater, 2 * W)
        yield thermal.network(ambient=AMBIENT, convection=ROOM_AIR)

    def sims(self):
        return ()


def _hot(rod) -> tuple:
    return next((float(c.measured), tuple(map(float, re.search(r"\(([\d.]+) to ([\d.]+)\)", c.message).groups())))
                for c in build(rod, level="heavy").checks if "bar temperature" in c.name and ("in '" in c.name) == bool(list(rod.sims())))


def test_a_bar_left_on_ends_as_hot_and_as_unsure_as_the_settled_one():
    """What is not known (the air's convection, the joints) is one figure from start to finish, so the band at the end is
    the settled network's, and is found in a few steps for each of its ends. At the moment it goes furthest it is wider by
    what is allowed for between the places of a band that were tried (`scheduler._between`): never narrower, and by no more
    than one of the four steps from the value to its end."""
    (hot, band), (end, reach) = _hot(Settled()), _hot(WarmingRod())
    assert end == pytest.approx(hot, abs=0.1)
    for here, there in zip(reach, band):
        assert -0.2 <= abs(here - hot) - abs(there - hot) <= abs(there - hot) / 4 + 0.2
    assert _hot(type("Briefly", (WarmingRod,), {"lasting": 1 / 60})())[0] < AMBIENT + 0.5 * (hot - AMBIENT)
