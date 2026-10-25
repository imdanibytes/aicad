"""M6c Task 3b fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §11): for random pattern assemblies, some instances
cut (by their own Cut, or each sub-assembly of a pattern by its own), a build that shares the shapes of one key
(`evaluate.SHARE_INSTANCES`) reads the same as one that gives every part its own copy, cold and warm: the same hits
and misses, every part's tags, datums, roles, tool boxes and own geometry, and its placed bounds; and every pair of
parts of one effective key shares one `TShape`. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""
from hypothesis import given
from hypothesis import strategies as st
from OCP.TopLoc import TopLoc_Location

from aicad import Assembly, Box, Cut, Holes, Length, Part, Tool, build, mm
from aicad.cache import BuildCache
from aicad.kernel import evaluate as E
from aicad.kernel import serialize as S
from aicad.kernel.faces import bounds
from tests.test_m6c_build_instancing import _own_geometry


class Slab(Part):
    holes: Length = 0 * mm  # how many holes (a Length, so the key holds it)

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 6 * mm)
        n = round(self.holes.value)
        if n:
            self.drill = Holes(3 * mm, at=[((i - (n - 1) / 2) * 7 * mm, 0 * mm) for i in range(n)]).through(
                self.body.top)


class Nick(Tool):
    def build(self):
        self.body = Box(12 * mm, 12 * mm, 30 * mm)


class Pod(Assembly):
    """A slab and, when `cut` is 1mm, a nick cut from its corner: every pod's cut has one key."""

    cut: Length = 0 * mm

    def build(self):
        self.slab = Slab(holes=1 * mm)
        if self.cut.value:
            self.nick = Nick().at(15 * mm, 10 * mm, -10 * mm)
            self.c = Cut(self.slab, by=self.nick)


class Yard(Assembly):
    """`slabs` slabs of `holes` holes in a row, those in the bitmask `nicked` nicked at a corner (`corner`: 0 to 3),
    and `pods` pods, nicked when `pod_cut` is 1mm. Each count is a Length, so the key holds it."""

    slabs: Length = 3 * mm
    holes: Length = 0 * mm
    nicked: Length = 0 * mm
    corner: Length = 0 * mm
    pods: Length = 0 * mm
    pod_cut: Length = 0 * mm

    def build(self):
        n = round(self.slabs.value)
        self.row = Slab(holes=self.holes).at_each([(i * 40 * mm, 0 * mm, 0 * mm) for i in range(n)])
        mask, corner = round(self.nicked.value), round(self.corner.value)
        sx, sy = (1, -1)[corner % 2], (1, -1)[corner // 2]
        for i in range(n):
            if mask >> i & 1:
                setattr(self, f"n{i}", Nick().at((i * 40 + sx * 15) * mm, sy * 10 * mm, -10 * mm))
                setattr(self, f"c{i}", Cut(self.row[i], by=getattr(self, f"n{i}")))
        pods = round(self.pods.value)
        if pods:
            self.pods_ = Pod(cut=self.pod_cut).at_each([(i * 40 * mm, 50 * mm, 0 * mm) for i in range(pods)])


@st.composite
def yards(draw):
    slabs = draw(st.integers(1, 6))
    return dict(slabs=slabs * mm, holes=draw(st.integers(0, 2)) * mm, nicked=draw(st.integers(0, 2 ** slabs - 1)) * mm,
                corner=draw(st.integers(0, 3)) * mm, pods=draw(st.integers(0, 3)) * mm,
                pod_cut=draw(st.integers(0, 1)) * mm)


def _nodes(built):
    yield built
    for child in built.children.values():
        yield from _nodes(child)


def _reading(built) -> dict:
    """What each part reads, by path: its tables (paths for nodes), its own geometry and its placed bounds."""
    out = {}
    for node in _nodes(built):
        header = None
        if node.local_body is not None or node.datums or node.tools:
            header, _ = S._header(node.local_body, lambda n: n.path, node.datums, node.roles, node.notes, node.tools,
                                  node.drilled, node.points)
        geometry = None if node.local_body is None else _own_geometry(node.local_body.shape)
        placed = None if node.body is None else [round(c, 9) for c in bounds(node.body.shape)]
        out[node.part.path] = (header, geometry, placed, node.key is None)
    return out


def _builds(kw: dict) -> list:
    """`(cache stats, reading, built)` of a cold then a warm build through one memory cache."""
    cache = BuildCache(None)
    out = []
    for _ in range(2):
        result = build(Yard(**kw), cache=cache, checks=False)
        assert result.ok, str(result)
        out.append((result.cache, _reading(result.built), result.built))
    return out


@given(yards())
def test_sharing_reads_as_a_copy_per_part(kw):
    E.SHARE_INSTANCES = False
    try:
        own = _builds(kw)
    finally:
        E.SHARE_INSTANCES = True
    shared = _builds(kw)
    for (stats_a, reading_a, _), (stats_b, reading_b, built) in zip(own, shared):
        assert stats_a == stats_b
        assert reading_a == reading_b
        by_key: dict = {}
        bodies = [node for node in _nodes(built) if node.local_body is not None]
        assert all(node.key is not None for node in bodies)  # every part cached: what sharing runs on
        for node in bodies:
            by_key.setdefault(node.key, []).append(node.local_body.shape.Located(TopLoc_Location()))
        for shapes in by_key.values():
            assert all(s.IsSame(shapes[0]) for s in shapes), "one effective key, one TShape"
        unnicked = sum(1 for node in bodies if node.part.path.startswith("yard.row[") and node.key == node.own_key)
        if unnicked > 1:
            assert len(by_key) < len(bodies)
