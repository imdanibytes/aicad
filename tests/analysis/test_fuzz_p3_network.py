"""P3 fuzz (analysis layer spec §4 row P3), on random lumped networks:

- energy balance: Σ sources = Σ flow to the ambient, within 1e-9 relative;
- monotone: raising any one source lowers no temperature (the conductance matrix is an M-matrix);
- every temperature at or above the ambient when every source is at or above 0;
- the plugin's band holds every temperature solved with h, every emissivity and each joint family's conductance drawn
  anywhere in their bands (a family's joints together): what the band says it covers (`BAND_COVERS`); its nominal
  among them, and the same whatever order the links are listed in;
- a group of nodes with no way to the ambient is held at it when it gives no heat, and refused when it gives some.

    uv run pytest tests/analysis/test_fuzz_p3_network.py --hypothesis-profile=fuzz
"""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.analysis import Backbone, PartKey
from aicad.analysis.plugin import FacetValue
from aicad.kits.thermal.thermal_network import ThermalLink, ThermalNetwork, ThermalNode, flows, node_heat, solve_network

FAMILIES = {"metal": (4560.0, 1894.0, 11000.0), "polymer": (300.0, 100.0, 1000.0), "unknown": (1000.0, 100.0, 11000.0)}


@st.composite
def networks(draw):
    n = draw(st.integers(1, 10))
    keys = [PartKey(f"m.p{k}") for k in range(n)]
    nodes = {}
    for k in keys:
        area = draw(st.floats(1e-4, 0.2))
        exposed = area * draw(st.one_of(st.just(0.0), st.floats(0.05, 1.0)))
        e = draw(st.floats(0.03, 0.95))
        nodes[k] = ThermalNode(area, exposed, (e, max(0.02, e - 0.1), min(1.0, e + 0.1)), None, 0.005)
    links = {}
    for i in range(n):
        for j in range(i + 1, n):
            if draw(st.booleans()):
                family = draw(st.sampled_from(sorted(FAMILIES)))
                links[(keys[i], keys[j])] = ThermalLink(draw(st.floats(1e-6, 0.01)), FAMILIES[family], family)
    # every node sheds somewhere: the first exposed, the rest exposed or linked
    if all(nd.exposed == 0 for nd in nodes.values()):
        k0 = keys[0]
        nodes[k0] = ThermalNode(nodes[k0].area, nodes[k0].area, nodes[k0].emissivity, None, 0.005)
    heat = {k: draw(st.floats(0.0, 50.0)) for k in keys}
    ambient = draw(st.floats(-10.0, 45.0))
    h = draw(st.floats(1.0, 30.0))
    return nodes, links, heat, ambient, h


def _sheds(nodes, links) -> bool:
    """Every node reaches the ambient through exposed surface, by links."""
    reach = {k for k, nd in nodes.items() if nd.exposed > 0}
    grew = True
    while grew:
        grew = False
        for a, b in links:
            if (a in reach) != (b in reach):
                reach |= {a, b}
                grew = True
    return reach == set(nodes)


@settings(deadline=None)
@given(networks())
def test_energy_balance(case):
    nodes, links, heat, ambient, h = case
    if not _sheds(nodes, links):
        return
    temps = solve_network(nodes, links, heat, ambient, h)
    total = sum(heat.values())
    out = flows(nodes, temps, ambient, h)
    assert math.isclose(out, total, rel_tol=1e-9, abs_tol=1e-9 * max(1.0, total))


@settings(deadline=None)
@given(networks(), st.data())
def test_monotone_and_above_ambient(case, data):
    nodes, links, heat, ambient, h = case
    if not _sheds(nodes, links):
        return
    base = solve_network(nodes, links, heat, ambient, h)
    assert all(t >= ambient - 1e-9 for t in base.values())
    k = data.draw(st.sampled_from(sorted(nodes)))
    more = dict(heat)
    more[k] += data.draw(st.floats(0.001, 20.0))
    raised = solve_network(nodes, links, more, ambient, h)
    for key in nodes:
        assert raised[key] >= base[key] - 1e-9 * max(1.0, abs(base[key]))


@settings(deadline=None, max_examples=30)
@given(networks(), st.randoms(), st.data())
def test_the_band_holds_every_family_shared_draw_and_listing_order_does_not_matter(case, rnd, data):
    nodes, links, heat, ambient, h = case
    if not _sheds(nodes, links):
        return
    band_h = (h, h / 2, h * 2)

    def solved(order):
        listed = dict(order)
        bb = Backbone({"part": list(nodes)},
                      {"thermal_nodes:m": lambda: ({k: (v, "") for k, v in nodes.items()}, {}),
                       "thermal_links:m": lambda: ({k: (v, "") for k, v in listed.items()}, {})})

        class Heat:
            name, version, reads, writes, source = "test.heat", 1, (), ("heat",), None

            def solve(self, view):
                return {"heat": FacetValue(dict(heat), self.name)}

        net = ThermalNetwork("m", ambient, band_h)
        return bb.solve(("temperature",), plugins=(net, Heat()))["temperature"]

    items = list(links.items())
    a = solved(items)
    rnd.shuffle(items)
    b = solved(items)
    for k, t in a.values.items():
        assert math.isclose(t, b.values[k], rel_tol=1e-12, abs_tol=1e-9)
    # h, every emissivity, and each family's conductance (its joints together) drawn inside their bands
    for _ in range(5):
        hh = data.draw(st.floats(band_h[1], band_h[2]))
        e = {k: data.draw(st.floats(nd.emissivity[1], nd.emissivity[2])) for k, nd in nodes.items()}
        fam = {f: data.draw(st.floats(lo, hi)) for f, (_, lo, hi) in FAMILIES.items()}
        drawn_nodes = {k: ThermalNode(nd.area, nd.exposed, (e[k],) * 3, None, nd.length) for k, nd in nodes.items()}
        temps = solve_network(drawn_nodes, links, heat, ambient, hh, "nominal", fam)
        for k, t in temps.items():
            lo, hi = a.bands[k]
            slack = 1e-9 * max(1.0, abs(t)) + 1e-6 * (hi - lo)
            assert lo - slack <= t <= hi + slack, (k, lo, t, hi)


def test_an_island_with_no_heat_sits_at_the_ambient_and_one_with_heat_is_refused():
    import pytest

    from aicad.analysis import AnalysisError

    a, b, c = (PartKey(f"m.{x}") for x in "abc")
    nodes = {a: ThermalNode(0.01, 0.0, (0.9, 0.85, 0.95), None, 0.005),
             b: ThermalNode(0.01, 0.0, (0.9, 0.85, 0.95), None, 0.005),
             c: ThermalNode(0.01, 0.01, (0.9, 0.85, 0.95), None, 0.005)}
    links = {(a, b): ThermalLink(1e-4, FAMILIES["metal"], "metal")}  # a and b touch each other only
    temps = solve_network(nodes, links, {c: 1.0}, 20.0, 5.0)
    assert temps[a] == temps[b] == 20.0 and temps[c] > 20.0
    with pytest.raises(AnalysisError) as err:
        solve_network(nodes, links, {a: 1.0}, 20.0, 5.0)
    assert err.value.code == "missing-input" and "m.a, m.b give 1W" in str(err.value), str(err.value)


def test_a_group_nodes_heat_is_its_parts_and_unknown_where_one_is():
    group, inside, other = PartKey("m.bay"), PartKey("m.bay.drv"), PartKey("m.bay.fan")
    node = ThermalNode(0.01, 0.01, (0.9, 0.85, 0.95), None, 0.005)
    q, missing = node_heat({group: node}, FacetValue({inside: 2.0, other: 0.5}, "test"))
    assert q == {group: 2.5} and not missing
    q, missing = node_heat({group: node}, FacetValue({inside: 2.0}, "test", missing={other: "fan: say its heat"}))
    assert not q and missing == {group: "fan: say its heat"}
