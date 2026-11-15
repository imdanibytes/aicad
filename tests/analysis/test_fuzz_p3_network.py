"""P3 fuzz (analysis layer spec §4 row P3), on random lumped networks:

- energy balance: Σ sources = Σ flow to the ambient, within 1e-9 relative;
- monotone: raising any one source lowers no temperature (the conductance matrix is an M-matrix);
- every temperature at or above the ambient when every source is at or above 0;
- the plugin's band holds its nominal, and the network's values are the same whatever order its links are listed in.

    uv run pytest tests/analysis/test_fuzz_p3_network.py --hypothesis-profile=fuzz
"""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.analysis import Backbone, PartKey
from aicad.analysis.plugin import FacetValue
from aicad.analysis.thermal_network import ThermalLink, ThermalNetwork, ThermalNode, flows, solve_network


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
                hc = draw(st.floats(50.0, 20000.0))
                links[(keys[i], keys[j])] = ThermalLink(draw(st.floats(1e-6, 0.01)), (hc, hc / 3, hc * 3))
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
@given(networks(), st.randoms())
def test_the_plugin_bands_hold_nominal_and_listing_order_does_not_matter(case, rnd):
    nodes, links, heat, ambient, h = case
    if not _sheds(nodes, links):
        return

    def solved(order):
        listed = dict(order)
        bb = Backbone({"part": list(nodes)},
                      {"thermal_nodes:m": lambda: ({k: (v, "") for k, v in nodes.items()}, {}),
                       "thermal_links:m": lambda: ({k: (v, "") for k, v in listed.items()}, {})})

        class Heat:
            name, version, reads, writes, source = "test.heat", 1, (), ("heat",), None

            def solve(self, view):
                return {"heat": FacetValue(dict(heat), self.name)}

        net = ThermalNetwork("m", ambient, (h, h / 2, h * 2))
        return bb.solve(("temperature",), plugins=(net, Heat()))["temperature"]

    items = list(links.items())
    a = solved(items)
    rnd.shuffle(items)
    b = solved(items)
    for k, t in a.values.items():
        lo, hi = a.bands[k]
        assert lo - 1e-9 <= t <= hi + 1e-9
        assert math.isclose(t, b.values[k], rel_tol=1e-12, abs_tol=1e-9)
