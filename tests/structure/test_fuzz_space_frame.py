"""Property-based fuzz of the space frame of tubes (`aicad.structure.space_frame`) and the weld kit's frame checks
(`weld.frame_checks`): over random frames of tubes and random loads,

- the reactions and the loads add to nothing, forces and moments about the origin (equilibrium);
- the displacements and stresses go as the load (a linear frame), and two loads' displacements add (superposition);
- a welded tee's stiffness does not change with its load, and its stress goes as the load.

`ci` runs a few examples; `--hypothesis-profile=fuzz` runs many."""
import itertools
import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, N, mm
from aicad.kits import weld
from aicad.profile import Profile, using
from aicad.structure.space_frame import SpaceFrame

E, G = 190000.0, 190000.0 / 2.58
coords = st.floats(-400, 400)
points = st.tuples(coords, coords, coords)
loads = st.tuples(*[st.floats(-500, 500)] * 3, *[st.floats(-2e4, 2e4)] * 3)
tubes = st.tuples(st.floats(12, 40), st.floats(0.05, 0.2))  # OD, wall as a share of the OD


def _frame(pts, sizes):
    """A chain of tubes through `pts` (the first node held by the caller), every node a rigid joint."""
    sf = SpaceFrame()
    nodes = [sf.node(p) for p in pts]
    for (a, b), (od, share) in zip(itertools.pairwise(nodes), sizes):
        sf.tube(a, b, od=od, wall=od * share, e=E, g=G, y=(0.3, 0.5, 0.8))
    return sf, nodes


def _spread(pts) -> bool:
    return all(math.dist(p, q) > 20 for p, q in itertools.pairwise(pts))


@given(st.lists(points, min_size=2, max_size=6), st.lists(tubes, min_size=5, max_size=5),
       st.lists(loads, min_size=1, max_size=3), st.integers(0, 5))
def test_equilibrium(pts, sizes, loaded, at):
    if not _spread(pts):
        return
    sf, nodes = _frame(pts, sizes)
    f = {}
    for k, v in enumerate(loaded):
        n = nodes[(at + k) % len(nodes)]
        f[n] = f.get(n, np.zeros(6)) + np.array(v)
    sol = sf.solve({nodes[0]: "all"}, f)
    xyz = sf.frame.nodes
    force = sum(np.asarray(r[:3]) for r in sol.reactions.values()) + sum(v[:3] for v in f.values())
    moment = (sum(np.asarray(r[3:]) + np.cross(xyz[n], r[:3]) for n, r in sol.reactions.items())
              + sum(v[3:] + np.cross(xyz[n], v[:3]) for n, v in f.items()))
    size = 1 + sum(np.abs(v).sum() for v in f.values())
    assert np.abs(force).max() <= 1e-7 * size and np.abs(moment).max() <= 1e-7 * size * 1000


@given(st.lists(points, min_size=2, max_size=5), st.lists(tubes, min_size=4, max_size=4), loads, loads,
       st.floats(0.1, 20))
def test_linear_and_superposed(pts, sizes, f1, f2, k):
    if not _spread(pts):
        return
    sf, nodes = _frame(pts, sizes)
    tip, held = nodes[-1], {nodes[0]: "all"}
    a = sf.solve(held, {tip: f1})
    b = sf.solve(held, {tip: f2})
    ka = sf.solve(held, {tip: tuple(k * x for x in f1)})
    both = sf.solve(held, {tip: tuple(x + y for x, y in zip(f1, f2))})
    scale = np.abs(a.u).max() + np.abs(b.u).max() + 1e-12
    assert np.abs(ka.u - k * a.u).max() <= 1e-7 * k * scale
    assert np.abs(both.u - a.u - b.u).max() <= 1e-7 * scale
    for m in range(len(sf.members)):
        assert ka.von_mises(m, 0) == pytest.approx(k * a.von_mises(m, 0), rel=1e-6, abs=1e-9)


STEEL = Profile(process="none", material="steel_4130")


@given(st.floats(30, 90), st.floats(100, 500), st.floats(1, 500), st.floats(1.5, 10))
def test_a_welded_tees_stiffness_is_its_own(angle, length, p, k):
    a = math.radians(angle)
    top = (length * math.cos(a), 0.0, length * math.sin(a))

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-200 * mm, 0 * mm, 0 * mm), (200 * mm, 0 * mm, 0 * mm), od=38.1 * mm,
                                 wall=1.651 * mm)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), tuple(c * mm for c in top), od=22.225 * mm,
                                    wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

    t = Tee()
    t.record()
    tip = tuple(c * mm for c in top)
    holds = [weld.Hold((-200 * mm, 0 * mm, 0 * mm), fix="all"), weld.Hold((200 * mm, 0 * mm, 0 * mm), fix="all")]

    def read(force):
        with using(STEEL):
            yielded, stiff = weld.frame_checks(t, holds=holds,
                                               cases={"c": [weld.FrameLoad(tip, (0 * N, force * N, 0 * N))]},
                                               stiffness=[weld.Stiffness("c", at=tip, along=(0, 1, 0))])
        return yielded.measured.value, stiff.measured.value

    s1, k1 = read(p)
    s2, k2 = read(k * p)
    assert k2 == pytest.approx(k1, rel=1e-6) and s2 == pytest.approx(k * s1, rel=1e-6)
