"""W3 Task 5 fuzz (spec §10.2): random trees of 1 to 12 loads under one source, built as fixture assemblies from a
drawn parent list (each load's `dc_in` a block a run goes on from), and a random extra load attached anywhere: each
cable's current is the sum of the loads in its subtree, the source draws them all, and no cable's current and not the
source's draw ever falls when a load is added."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Assembly, mm
from aicad.parts import Cable
from aicad.parts.circuits import circuits
from tests.w3_fixtures import Load, Src


@st.composite
def trees(draw):
    n = draw(st.integers(1, 12))
    parents = [draw(st.integers(0, i)) for i in range(n)]  # load i hangs from node parents[i]: 0 the source, k load k-1
    amps = [draw(st.integers(1, 800)) / 100 for _ in range(n)]
    return parents, amps


def _tree(parents, amps):
    class Tree(Assembly):
        def build(self):
            self.src = Src()
            ports = [self.src.dc_out]
            for i, (p, a) in enumerate(zip(parents, amps)):
                load = Load(amps=a * A, through=True).at((i + 1) * 100 * mm, (p * 50) * mm, 0 * mm)
                setattr(self, f"l{i}", load)
                setattr(self, f"c{i}", Cable("CF9_4X05", ends=(ports[p], load.dc_in)))
                ports.append(load.dc_in)

    tree = Tree()
    tree.record()
    c = circuits(tree)
    assert not c.refusals, c.refusals
    currents = {i: c.current(getattr(tree, f"c{i}")).amps.value for i in range(len(parents))}
    return currents, c.draw(tree.src.ports["dc_out"]).amps.value


def _subtree(parents, amps, i) -> float:
    """Load i's own amps and every load hanging below it."""
    return amps[i] + sum(_subtree(parents, amps, k) for k, p in enumerate(parents) if p == i + 1)


@given(trees())
def test_each_cable_carries_its_subtree_and_the_source_draws_all(tree):
    parents, amps = tree
    currents, draw = _tree(parents, amps)
    for i in range(len(parents)):
        assert currents[i] == pytest.approx(_subtree(parents, amps, i), abs=1e-9)
    assert draw == pytest.approx(sum(amps), abs=1e-9)


@given(trees(), st.data())
def test_a_load_added_never_lowers_a_current_or_the_draw(tree, data):
    parents, amps = tree
    at = data.draw(st.integers(0, len(parents)), label="attached at")
    extra = data.draw(st.integers(1, 800), label="extra centiamps") / 100
    before, draw0 = _tree(parents, amps)
    after, draw1 = _tree([*parents, at], [*amps, extra])
    assert all(after[i] >= before[i] - 1e-9 for i in before)
    assert draw1 >= draw0 - 1e-9 and draw1 == pytest.approx(draw0 + extra, abs=1e-9)
