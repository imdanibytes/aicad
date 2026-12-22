"""P2 fuzz (analysis layer spec §4 row P2): on random circuits, Σheat = ΣI²R + Σlosses + Σstated (+ Σ the loss rules'
figures not stated: heat round two, a stated heat stands for its part's rule figure).

A random circuit: a source at V volts feeding a tree of pass-throughs (each an efficiency η) and loads (each a power),
a cable to every node. The test walks it as W3's circuits do (a node draws its loads' power over η, at the source's
volts; each cable carries the current of everything beyond it) and hands the plugins what the backbone reader would:
each cable's current and resistance, each pass-through's (η, output W), the stated heats. `electrics.losses` must
write each leaf's heat so the totals agree, every value finite and at least 0, and a stated heat on an unknown load
stand for its missing figure."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.analysis import Backbone, CableKey, PartKey
from aicad.kits.electrics_facets import electrics_fallbacks, through_loss


@st.composite
def circuits(draw):
    volts = draw(st.sampled_from([5.0, 12.0, 24.0, 48.0]))
    n = draw(st.integers(1, 12))
    parent = [None] + [draw(st.integers(0, k - 1)) for k in range(1, n)]
    eta = [draw(st.floats(0.5, 0.99)) for _ in range(n)]
    load = [draw(st.floats(0.0, 50.0)) for _ in range(n)]
    ohms = [draw(st.floats(0.001, 2.0)) for _ in range(n)]
    stated = [draw(st.one_of(st.none(), st.floats(0.0, 10.0))) for _ in range(n)]
    unknown = [draw(st.booleans()) and stated[k] is not None for k in range(n)]  # a load with no figure, stated
    ruled = [None if unknown[k] else draw(st.one_of(st.none(), st.floats(0.0, 20.0))) for k in range(n)]
    return volts, parent, eta, load, ohms, stated, unknown, ruled


def _walk(volts, parent, eta, load):
    """Each node's output and input power (W): a node with children passes their input through at its η."""
    n = len(parent)
    kids = {k: [j for j in range(n) if parent[j] == k] for k in range(n)}
    out, inp = [0.0] * n, [0.0] * n
    for k in reversed(range(n)):  # children have larger indices
        out[k] = sum(inp[j] for j in kids[k])
        inp[k] = (out[k] / eta[k] if kids[k] else 0.0) + load[k]
    return kids, out, inp


@settings(deadline=None)
@given(circuits())
def test_heat_sums_to_the_circuits_losses_and_the_stated(case):
    volts, parent, eta, load, ohms, stated, unknown, ruled = case
    kids, out, inp = _walk(volts, parent, eta, load)
    n = len(parent)
    cores = [k % 4 + 1 for k in range(n)]
    nodes = [PartKey(f"m.n{k}") for k in range(n)]
    cables = [CableKey(f"m.c{k}") for k in range(n)]
    leaves = {*nodes, *(PartKey(c.path) for c in cables)}
    current = {cables[k]: (inp[k] / volts, "walk") for k in range(n)}
    resistance = {cables[k]: (ohms[k], "IEC") for k in range(n)}
    losses = {}
    for k in range(n):
        if unknown[k]:
            losses[nodes[k]] = (None, f"n{k}: no loss figure: thermal.source(self.n{k}, W)")
        elif kids[k]:
            losses[nodes[k]] = ((eta[k], out[k]), "η")
    said = {nodes[k]: (stated[k], "line") for k in range(n) if stated[k] is not None}
    rules = {nodes[k]: (ruled[k], "rule") for k in range(n) if ruled[k] is not None}
    bb = Backbone({"part": [*leaves, PartKey("m")], "cable": cables},
                  {"leaf": lambda: ({k: (True, "") for k in leaves}, {}), "cable_current": lambda: (current, {}),
                   "cable_carriers": lambda: ({c: (float(k), "cores") for c, k in zip(cables, cores)}, {}),
                   "cable_resistance": lambda: (resistance, {}), "losses": lambda: (losses, {}),
                   "rule_losses": lambda: (rules, {}), "stated_heat": lambda: (said, {})})
    heat = bb.solve(("heat",), fallbacks=electrics_fallbacks())["heat"]
    i2r = sum((inp[k] / volts) ** 2 * ohms[k] / 2 * cores[k] for k in range(n))
    passed = sum(through_loss(eta[k], out[k]) for k in range(n) if kids[k] and not unknown[k])
    total_stated = sum(s for s in stated if s is not None)
    total_ruled = sum(ruled[k] for k in range(n) if ruled[k] is not None and stated[k] is None)
    assert not heat.missing
    assert set(heat.values) == leaves
    assert all(math.isfinite(v) and v >= 0 for v in heat.values.values())
    assert math.isclose(sum(heat.values.values()), i2r + passed + total_stated + total_ruled, rel_tol=1e-9,
                        abs_tol=1e-12)
    # a pass-through's loss is its input less its output
    for k in range(n):
        if kids[k] and not unknown[k]:
            assert math.isclose(through_loss(eta[k], out[k]), inp[k] - load[k] - out[k], rel_tol=1e-9, abs_tol=1e-9)


@settings(deadline=None)
@given(st.integers(1, 6))
def test_an_unknown_load_unstated_is_missing_input_naming_its_line(n):
    nodes = [PartKey(f"m.n{k}") for k in range(n)]
    losses = {k: (None, f"{k.path[2:]}: no loss figure: yield thermal.source(self.{k.path[2:]}, <W>)") for k in nodes}
    bb = Backbone({"part": nodes, "cable": []},
                  {"leaf": lambda: ({k: (True, "") for k in nodes}, {}), "cable_current": lambda: ({}, {}),
                   "cable_carriers": lambda: ({}, {}), "cable_resistance": lambda: ({}, {}), "losses": lambda: (losses, {}),
                   "rule_losses": lambda: ({}, {}), "stated_heat": lambda: ({}, {})})
    heat = bb.solve(("heat",), fallbacks=electrics_fallbacks())["heat"]
    assert set(heat.missing) == set(nodes) and not heat.values
    import pytest

    from aicad.analysis import AnalysisError

    with pytest.raises(AnalysisError) as err:
        heat.of(nodes[0])
    assert err.value.code == "missing-input" and "thermal.source(self.n0" in str(err.value)
