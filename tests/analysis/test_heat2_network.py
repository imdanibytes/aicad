"""Heat round two in the thermal network (analysis layer spec §4 row P7's carry-overs): an enclosure's inside air as
one more node (its parts shed to it, its walls half to it, it sheds to the room by the flow through it), and a cable
split along its length, linked to the parts its ends land on through its conductors. A hand-computed golden for each,
and fuzz: energy balance with enclosures, more flow never warms anything, a cable's segments fall away from a hot end,
and a split cable's temperature is its hottest segment's within the band the corners give."""
import itertools
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, W, build, mm
from aicad.kits import thermal
from aicad.analysis import PartKey
from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.plugin import FacetValue
from aicad.errors import AicadError
from aicad.kits.thermal.thermal_network import (
    AIR_RHO_CP,
    SIGMA,
    ThermalAir,
    ThermalLink,
    ThermalNetwork,
    ThermalNode,
    flows,
    solve_network,
)

KELVIN = 273.15
WIRE = (1.0, 1.0, 1.0)


def _node(area, exposed=None, e=0.5, **kw):
    return ThermalNode(area, area if exposed is None else exposed, (e, e, e), None, 0.005, **kw)


def test_a_block_in_a_ventilated_box_matches_the_hand_computation():
    block, air = PartKey("m.block"), EntityKey("air", "m#air0")
    q, t_amb, h_in, flow, area, e = 5.0, 25.0, 20.0, 10 / 3600, 0.01, 0.5
    nodes = {block: _node(area, e=e)}
    airs = (ThermalAir(air, (block,), (), flow, (h_in, h_in, h_in)),)
    temps = solve_network(nodes, {}, {block: q}, t_amb, 5.0, airs=airs)
    g_block = (h_in + 4 * e * SIGMA * (t_amb + KELVIN) ** 3) * area
    t_air = t_amb + q / (AIR_RHO_CP * flow)
    assert temps[air] == pytest.approx(t_air, rel=1e-12)
    assert temps[block] == pytest.approx(t_air + q / g_block, rel=1e-12)


def test_a_sealed_box_sheds_through_its_walls_half_inside():
    part, wall, air = PartKey("m.p"), PartKey("m.wall"), EntityKey("air", "m#air0")
    nodes = {part: _node(0.01), wall: _node(0.2)}
    airs = (ThermalAir(air, (part,), (wall,), 0.0, (5.0, 5.0, 5.0)),)
    temps = solve_network(nodes, {}, {part: 3.0}, 20.0, 5.0, airs=airs)
    assert temps[part] > temps[air] > temps[wall] > 20.0
    assert flows(nodes, temps, 20.0, 5.0, airs=airs) == pytest.approx(3.0, rel=1e-9)


def test_a_box_with_no_way_out_is_refused():
    part, air = PartKey("m.p"), EntityKey("air", "m#air0")
    with pytest.raises(AicadError, match="no exposed surface") as err:
        solve_network({part: _node(0.01)}, {}, {part: 1.0}, 20.0, 5.0,
                      airs=(ThermalAir(air, (part,), (), 0.0, (5.0, 5.0, 5.0)),))
    assert err.value.code == "missing-input"


@st.composite
def boxes(draw):
    n = draw(st.integers(1, 6))
    keys = [PartKey(f"m.p{i}") for i in range(n)]
    nodes = {k: _node(draw(st.floats(1e-3, 0.1)), e=draw(st.floats(0.05, 0.95))) for k in keys}
    walls = tuple(k for k in keys if draw(st.booleans()))
    members = tuple(k for k in keys if k not in walls and draw(st.booleans()))
    flow = draw(st.one_of(st.just(0.0), st.floats(1e-5, 0.05)))
    if not walls and flow == 0:
        flow = 0.01
    links = {}
    for i in range(n):
        for j in range(i + 1, n):
            if draw(st.booleans()):
                links[(keys[i], keys[j])] = ThermalLink(draw(st.floats(1e-5, 1e-2)), (2000.0, 1000.0, 5000.0))
    heat = {k: draw(st.floats(0.0, 20.0)) for k in keys}
    h_in = draw(st.floats(2.0, 50.0))
    air = ThermalAir(EntityKey("air", "m#air0"), members, walls, flow, (h_in, h_in, h_in))
    return nodes, links, heat, air, draw(st.floats(-10.0, 45.0)), draw(st.floats(2.0, 20.0))


@settings(deadline=None)
@given(boxes())
def test_energy_balance_with_an_enclosure(case):
    nodes, links, heat, air, t_amb, h = case
    temps = solve_network(nodes, links, heat, t_amb, h, airs=(air,))
    total = sum(heat.values())
    assert math.isclose(flows(nodes, temps, t_amb, h, airs=(air,)), total, rel_tol=1e-9, abs_tol=1e-9 * max(1, total))
    assert all(t >= t_amb - 1e-9 for t in temps.values())


@settings(deadline=None)
@given(boxes(), st.floats(1.0, 10.0))
def test_more_flow_never_warms_anything(case, more):
    nodes, links, heat, air, t_amb, h = case
    base = solve_network(nodes, links, heat, t_amb, h, airs=(air,))
    fanned = ThermalAir(air.key, air.members, air.walls, air.flow * more + 1e-3, air.h)
    cooler = solve_network(nodes, links, heat, t_amb, h, airs=(fanned,))
    assert all(cooler[k] <= base[k] + 1e-9 for k in base)


def _cable(n, hot_end_heat, own=0.5):
    """A cable of `n` segments between a hot box (end 0) and a cold block (end n-1)."""
    cable = PartKey("m.c")
    hot, cold = PartKey("m.hot"), PartKey("m.cold")
    segs = [EntityKey("segment", f"m.c#{i}") for i in range(n)]
    nodes = {hot: _node(0.005), cold: _node(0.05)}
    nodes.update({s: _node(0.004 / n, cable=True, of=cable, share=1 / n) for s in segs})
    g = 385 * 2e-6 / (1.0 / n)
    links = {(segs[i], segs[i + 1]): ThermalLink(g, WIRE, "conductor") for i in range(n - 1)}
    links[(segs[0], hot)] = ThermalLink(2 * g, WIRE, "conductor")
    links[(segs[-1], cold)] = ThermalLink(2 * g, WIRE, "conductor")
    heat = {hot: hot_end_heat, **{s: own / n for s in segs}}
    return nodes, links, heat, segs, hot, cold


@settings(deadline=None)
@given(st.integers(2, 8), st.floats(0.5, 20.0))
def test_a_cables_segments_fall_away_from_a_hot_end(n, q):
    nodes, links, heat, segs, hot, _ = _cable(n, q, own=0.0)
    temps = solve_network(nodes, links, heat, 25.0, 5.0)
    along = [temps[s] for s in segs]
    assert temps[hot] >= along[0] - 1e-9
    assert all(a >= b - 1e-9 for a, b in itertools.pairwise(along))


def test_a_split_cables_temperature_is_its_hottest_segment_within_its_band():
    from aicad.analysis import Backbone, CableKey

    nodes, links, _, segs, hot, cold = _cable(4, 5.0)
    keys = [k for k in nodes if k.kind == "part"]
    bone = Backbone({"part": [*keys, PartKey("m.c")], "cable": [CableKey("m.c")]},
                    {"thermal_nodes:m": lambda: ({k: (v, "") for k, v in nodes.items()}, {}),
                     "thermal_links:m": lambda: ({k: (v, "") for k, v in links.items()}, {})})

    class View:
        def attribute(self, name):
            return bone.attribute(name)

        def read(self, facet):
            return FacetValue({hot: 5.0, cold: 0.0, PartKey("m.c"): 0.5}, "test")

    temps = ThermalNetwork("m", 25.0, (5.0, 2.5, 10.0)).solve(View())["temperature"]
    plain = solve_network(nodes, links, {hot: 5.0, **{s: 0.5 / 4 for s in segs}}, 25.0, 5.0)
    for key in (PartKey("m.c"), CableKey("m.c")):
        assert temps.values[key] == pytest.approx(max(plain[s] for s in segs), rel=1e-12)
        lo, hi = temps.bands[key]
        assert lo <= temps.values[key] <= hi
    assert "its hottest of 4 segments" in temps.origins[PartKey("m.c")]
    assert not any(k.kind == "segment" for k in temps.values)


class Board(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 5 * mm)


class Panel(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 200 * mm, 2 * mm)


class Box2(Assembly):
    flow = 20.0

    def build(self):
        self.board = Board().at(0 * mm, 0 * mm, 50 * mm)
        self.lid = Panel().at(0 * mm, 0 * mm, 150 * mm)

    def checks(self):
        yield thermal.source(self.board, 2 * W)
        yield thermal.network(ambient=25, enclosure=thermal.enclosure(self.board, walls=self.lid, flow=self.flow,
                                                                       name="box air"))
        yield thermal.temps_ok(self.board, below=90)


def test_an_enclosure_in_a_model_reports_its_air_and_more_flow_cools():
    def run(flow):
        result = build(type("B", (Box2,), {"flow": flow})(), only=["thermal"])
        return {c.name: c for c in result.checks}

    warm, cool = run(2.0), run(50.0)
    line = warm["thermal.network"]
    assert line.passed, line.message
    said = [i for i in line.inputs if i.name == "inside air box air"]
    assert said and "2m³/h through it" in said[0].source, said
    t_warm = float(warm["thermal.temps_ok(board)"].measured)
    t_cool = float(cool["thermal.temps_ok(board)"].measured)
    assert t_cool < t_warm


@pytest.mark.parametrize("kw, why", [
    ({"flow": 0}, "a sealed box"),
    ({"flow": -1}, "flow=\\) is the air through it"),
    ({"flow": 5, "convection": 10}, "convection=\\) takes"),
])
def test_bad_enclosures_are_refused(kw, why):
    from aicad.checks import _CHECKING

    with pytest.raises(AicadError, match=why) as err:
        token = _CHECKING.set(Board())
        try:
            thermal.enclosure(Board(), **kw)
        finally:
            _CHECKING.reset(token)
    assert err.value.code == "bad-check-args"


def test_two_enclosures_of_one_name_are_refused():
    from aicad.checks import _CHECKING

    token = _CHECKING.set(Board())
    try:
        a = thermal.enclosure(Board(), flow=5, name="bay")
        with pytest.raises(AicadError, match="two enclosures are named 'bay'") as err:
            thermal.network(enclosure=(a, a))
    finally:
        _CHECKING.reset(token)
    assert err.value.code == "bad-check-args"


def test_cables_touching_or_landing_on_each_other_link_segment_to_segment():
    from types import SimpleNamespace as NS

    from aicad.kits.thermal.kernel.thermal_reader import _relink, _Split

    a, b, c = PartKey("m.a"), PartKey("m.b"), PartKey("m.c")
    seg = {k: tuple(EntityKey("segment", f"{k.path}#{i}") for i in range(2)) for k in (a, b)}
    splits = {
        a: _Split(a, seg[a], (0.0, 0, 0), (100.0, 0, 0), {b: [(1, 3.0)], c: [(0, 2.0), (1, 2.0)]},
                  ((0, "m.x"), (1, "m.x")), 1.0, "a's"),
        b: _Split(b, seg[b], (90.0, 0, 0), (300.0, 0, 0), {a: [(0, 3.0)]}, ((0, "m.a"), (1, "m.x")), 1.0, "b's"),
    }
    raw = {n: (NS(part=NS(path=n)),) for n in ("m.a", "m.b", "m.c", "m.x")}
    unit_of = {n: n for n in raw}
    links = {(a, b): (ThermalLink(6.0, WIRE), "contact"), (c, a): (ThermalLink(4.0, WIRE), "contact")}
    _relink(splits, links, raw, unit_of)
    assert links[(seg[a][1], seg[b][0])][0].area == pytest.approx(6.0)  # the contact both sides placed
    assert links[(c, seg[a][0])][0].area == pytest.approx(2.0) and links[(c, seg[a][1])][0].area == pytest.approx(2.0)
    assert (seg[b][0], seg[a][1]) not in links  # b's end lands where it touches a: that contact stands for it
    assert not any(k in (a, b) for pair in links for k in pair)  # no link names a split cable's own key
