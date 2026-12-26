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

from aicad import Assembly, Box, N, Part, W, build, mm
from aicad.kits import structure
from aicad.kits import thermal
from aicad.analysis import PartKey
from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.plugin import FacetValue
from aicad.errors import AicadError
from aicad.kits.thermal.thermal_network import (
    AIR_RHO_CP,
    ThermalNetwork,
    flows,
    solve_network,
)
from aicad.kits.thermal.thermal_nodes import ThermalAir, ThermalLink, ThermalNode

KELVIN, SIGMA = 273.15, 5.670374419e-8
WIRE = (1.0, 1.0, 1.0)


def _node(area, exposed=None, e=0.5, **kw):
    return ThermalNode(area, area if exposed is None else exposed, (e, e, e), None, 0.005, **kw)


def test_a_block_in_a_ventilated_box_matches_the_hand_computation():
    block, air = PartKey("m.block"), EntityKey("air", "m#air0")
    q, t_amb, h_in, flow, area, e = 5.0, 25.0, 20.0, 10 / 3600, 0.01, 0.5
    nodes = {block: _node(area, e=e)}
    airs = (ThermalAir(air, (block,), (), flow, (h_in, h_in, h_in)),)
    temps = solve_network(nodes, {}, {block: q}, t_amb, 5.0, airs=airs)
    t_air = t_amb + q / (AIR_RHO_CP * flow)
    assert temps[air] == pytest.approx(t_air, rel=1e-12)
    warm, cold = temps[block] + KELVIN, t_air + KELVIN
    assert (h_in * (warm - cold) + e * SIGMA * (warm ** 4 - cold ** 4)) * area == pytest.approx(q, rel=1e-9)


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
                links[(keys[i], keys[j], "metal")] = ThermalLink(draw(st.floats(1e-5, 1e-2)), (2000.0, 1000.0, 5000.0))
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
    links = {(segs[i], segs[i + 1], "conductor"): ThermalLink(g, WIRE, "conductor") for i in range(n - 1)}
    links[(segs[0], hot, "conductor")] = ThermalLink(2 * g, WIRE, "conductor")
    links[(segs[-1], cold, "conductor")] = ThermalLink(2 * g, WIRE, "conductor")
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
        now = None

        def given(self, facet):
            return {}

        def leaning(self, figure):
            return None

        def attribute(self, name):
            return bone.attribute(name)

        def read(self, facet):
            return FacetValue({hot: 5.0, cold: 0.0, PartKey("m.c"): 0.5}, "test")

        def entities(self, kind):
            return ()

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
    ({"walls": Board(), "along": "+z"}, "give the flow too"),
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
    links = {(a, b, "metal"): (ThermalLink(6.0, WIRE), "contact"), (c, a, "metal"): (ThermalLink(4.0, WIRE), "contact")}
    _relink(splits, links, raw, unit_of)
    assert links[(seg[a][1], seg[b][0], "metal")][0].area == pytest.approx(6.0)  # the contact both sides placed
    assert links[(c, seg[a][0], "metal")][0].area == pytest.approx(2.0) and links[(c, seg[a][1], "metal")][0].area == pytest.approx(2.0)
    # b's end lands where its jacket touches a: its conductors carry heat into it beside that contact
    assert links[(seg[b][0], seg[a][1], "conductor")][0].area == pytest.approx(1.0)
    assert not any(k in (a, b) for pair in links for k in pair)  # no link names a split cable's own key


# ---- the 2026-12 review --------------------------------------------------------------------------------------------

def _shared_wall(flow=1e-4):
    """Two bays behind one bulkhead, 10W in the first: `(nodes, the airs)`."""
    wall, one, two = PartKey("m.wall"), PartKey("m.one"), PartKey("m.two")
    nodes = {wall: _node(2.0, e=1e-9), one: _node(0.1, e=1e-9), two: _node(0.1, e=1e-9)}
    airs = tuple(ThermalAir(EntityKey("air", f"m#{k.path}"), (k,), (wall,), f, (10.0,) * 3)
                 for k, f in ((one, flow), (two, flow / 2)))
    return nodes, {wall: 0.0, one: 10.0, two: 0.0}, airs


def test_a_wall_between_two_enclosures_sheds_half_to_each_in_either_order():
    """#240: the second enclosure listed took the wall from the first (80°C apart by their order)."""
    nodes, heat, airs = _shared_wall()
    temps = solve_network(nodes, {}, heat, 20.0, 5.0, airs=airs)
    assert temps == pytest.approx(solve_network(nodes, {}, heat, 20.0, 5.0, airs=airs[::-1]), rel=1e-12)
    g = AIR_RHO_CP * 1e-4  # W/K: the first air's flow; the second's is half; the wall couples them at 5 W/K
    a1, a2 = airs[0].key, airs[1].key
    assert temps[PartKey("m.wall")] == pytest.approx((temps[a1] + temps[a2]) / 2)
    assert g * (temps[a1] - 20) + g / 2 * (temps[a2] - 20) == pytest.approx(10.0)
    assert flows(nodes, temps, 20.0, 5.0, airs=airs) == pytest.approx(10.0)


def test_an_inner_boxs_wall_stands_in_the_outer_boxs_air():
    wall = PartKey("m.wall")
    nodes = {wall: _node(1.0)}
    inner = ThermalAir(EntityKey("air", "m#in"), (), (wall,), 1e-3, (10.0,) * 3)
    outer = ThermalAir(EntityKey("air", "m#out"), (wall,), (), 1e-3, (10.0,) * 3)
    temps = solve_network(nodes, {}, {wall: 5.0}, 20.0, 5.0, airs=(inner, outer))
    assert temps[inner.key] == pytest.approx(temps[outer.key]) and temps[inner.key] > 20


@pytest.mark.parametrize("role, n", [("walls", 3), ("members", 2)])
def test_a_part_in_more_enclosures_than_it_has_faces_is_refused(role, n):
    part = PartKey("m.p")
    held = {"walls": (), "members": (), role: (part,)}
    airs = tuple(ThermalAir(EntityKey("air", f"m#{i}"), flow=1e-3, h=(5.0,) * 3, **held) for i in range(n))
    with pytest.raises(AicadError, match="several enclosures") as err:
        solve_network({part: _node(0.01)}, {}, {part: 1.0}, 20.0, 5.0, airs=airs)
    assert err.value.code == "bad-check-args"


@pytest.mark.parametrize("bad", [(math.inf,), (25.0, 10.0, math.inf), (math.nan,)])
def test_a_convection_is_finite(bad):
    with pytest.raises(AicadError, match="finite") as err:
        thermal.convection(*bad)
    assert err.value.code == "bad-check-args"


def test_a_parts_biot_number_reads_the_air_it_sheds_to():
    """#224: in a fan's draught (50 W/m²K) a 1 W/mK block is not isothermal; in the room's still air it is."""
    from aicad.analysis.plugin import FacetValue as Value
    from aicad.kits.thermal.thermal_network import Air

    part = PartKey("m.block")
    node = ThermalNode(0.01, 0.01, (0.05,) * 3, 1.0, 0.008)

    class View:
        now = None

        def given(self, facet):
            return {}

        def leaning(self, figure):
            return None

        def attribute(self, name):
            return {part: (node, "")} if "nodes" in name else {}

        def read(self, name):
            return Value({part: 2.0}, "test")

        def entities(self, kind):
            return ()

    fan = Air(("m.block",), (), 0.02, (50.0, 40.0, 60.0), "fan")
    for airs, said in (((), []), ((fan,), ["block (Bi 0.4)"])):
        temps = ThermalNetwork("m", 25.0, (5.0, 2.5, 10.0), airs=airs).solve(View())["temperature"]
        assert [i.value for i in temps.assumed if i.name == "not isothermal"] == said


def test_a_jacket_touching_the_part_its_cable_ends_in_only_adds_a_path():
    """#223: a grazing contact (0.1mW/K) replaced the conductors' path (50mW/K); the two are in parallel, and a short
    cable with both ends in one part has two conductor paths into it."""
    from types import SimpleNamespace as NS

    from aicad.kits.thermal.kernel.thermal_reader import _relink, _Split

    cable, dev = PartKey("m.c"), PartKey("m.dev")
    seg = EntityKey("segment", "m.c#0")
    split = _Split(cable, (seg,), (0.0, 0, 0), (100.0, 0, 0), {dev: [(0, 1.0)]}, ((0, "m.dev"), (0, "m.dev")), 0.05, "c's")
    raw = {n: (NS(part=NS(path=n)),) for n in ("m.c", "m.dev")}
    links = {(cable, dev, "polymer"): (ThermalLink(1e-6, (100.0, 50.0, 200.0), "polymer"), "1mm²")}
    _relink({cable: split}, links, raw, {n: n for n in raw})
    assert {k: lk.area for k, (lk, _) in links.items()} == {
        (seg, dev, "polymer"): 1e-6, (seg, dev, "conductor"): pytest.approx(0.1)}
    nodes = {seg: _node(0.004), dev: _node(0.01)}
    both = {k: lk for k, (lk, _) in links.items()}
    wires = {k: lk for k, lk in both.items() if k[2] == "conductor"}
    hot = [solve_network(nodes, x, {dev: 10.0}, 25.0, 5.0)[dev] for x in (both, wires)]
    assert hot[0] <= hot[1]


def test_a_build_from_python_reads_the_solved_temperature_as_the_command_line_does():
    """#284: the plain serial run (`aicad.build`, no selection, no workers) registers the analyses it solves too, so a
    PETG arm in 60°C air is rated at 60°C, not at its declared 25°C."""
    class Block(Part):
        process, material = "fdm", "petg"

        def build(self):
            self.b = Box(200 * mm, 20 * mm, 20 * mm)
            self.port("root", self.b.left)
            self.port("tip", self.b.right)

    class Arm(Assembly):
        def build(self):
            self.arm = Block()

        def checks(self):
            yield thermal.source(self.arm, 0 * W)
            yield thermal.network(ambient=60)
            yield structure.holds_ok(self.arm, loads=[structure.Load(self.arm.tip, (0 * N, 0 * N, -10 * N))],
                                     supports=[structure.Support(self.arm.root, "fixed")])

    (held,) = [c for c in build(Arm(), level="heavy").checks if c.name.startswith("holds")]
    assert held.status == "fail" and "2.03MPa over its 1.41MPa" in held.message
