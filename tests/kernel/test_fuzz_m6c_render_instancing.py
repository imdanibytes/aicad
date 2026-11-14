"""Fuzz M6c's render instancing (spec §3, §11): random small patterns of parts, turned and nested (a pattern of
sub-assemblies, each holding a pattern of its own) and parts laid along another axis (`.at(..., axis=)`), rendered with shared meshes and with a mesh per body, plain or
with one instance highlighted, with labels or not, give byte-identical PNGs, and the shared render meshes each part class once.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import (
    Assembly,
    Box,
    Cylinder,
    Extrude,
    Length,
    Part,
    Pose,
    Sketch,
    build,
    deg,
    mm,
)
from aicad.cache import BuildCache
from aicad.kernel import render as R
from aicad.kernel import render_scene as S  # the scene meshes the bodies

PITCH = 40.0  # mm: a cell of the outer grid; an inner pattern stays inside its cell


class Peg(Part):
    radius: Length = 3 * mm
    height: Length = 10 * mm

    def build(self):
        self.body = Cylinder(self.radius, self.height)


class Tile(Part):
    """A block with a round hole through it: planes, a cylinder and their curved edges."""
    size: Length = 12 * mm
    hole: Length = 4 * mm

    def build(self):
        self.block = Box(self.size, self.size * 0.6, 4 * mm)
        self.bore = Extrude(Sketch.circle(self.hole / 2).on(self.block.top), cut=True)


class Cell(Assembly):
    """A tile with pegs on it (the pegs' poses set per drawn example)."""
    inner: tuple = ()

    def build(self):
        self.tile = Tile()
        if self.inner:
            self.pins = Peg(radius=1.5 * mm, height=6 * mm).at_each(list(self.inner))


class Rig(Assembly):
    pegs: tuple = ()
    cells: tuple = ()
    peg_radius = 3.0
    inner: tuple = ()
    tilted: tuple = ()  # ((x, y, z), turn, axis): tiles laid along another axis than z, one by one

    def build(self):
        for i, (at, turned, axis) in enumerate(self.tilted):
            setattr(self, f"tilted_{i}", Tile().at(*(c * mm for c in at), turned * deg, axis=axis))
        if self.pegs:
            self.pegs_ = Peg(radius=self.peg_radius * mm).at_each(list(self.pegs))
        if self.cells:
            cell = type("RigCell", (Cell,), {"inner": self.inner})
            self.cells_ = cell().at_each(list(self.cells))


turn = st.floats(-360, 360, allow_nan=False)
axes = st.one_of(st.sampled_from(["+x", "-x", "+y", "-y", "-z"]),
                 st.tuples(*[st.floats(-1, 1)] * 3).filter(lambda v: sum(c * c for c in v) > 0.05))


def _poses(draw, cells, spread, z=(0.0, 30.0)):
    picked = draw(st.lists(st.integers(0, 8), min_size=1, max_size=cells, unique=True))
    return tuple(Pose(((c % 3) - 1) * spread * mm + draw(st.floats(-2, 2)) * mm,
                      ((c // 3) - 1) * spread * mm + draw(st.floats(-2, 2)) * mm,
                      draw(st.floats(*z)) * mm, turn=draw(turn) * deg) for c in picked)


@st.composite
def rigs(draw):
    attrs = {"peg_radius": draw(st.floats(1.0, 5.0))}
    if draw(st.booleans()):
        attrs["pegs"] = _poses(draw, 5, PITCH)
    if draw(st.booleans()) or "pegs" not in attrs:
        attrs["cells"] = _poses(draw, 4, PITCH, z=(-40.0, -10.0))
        attrs["inner"] = _poses(draw, 3, 3.0, z=(4.0, 4.0)) if draw(st.booleans()) else ()
    if draw(st.booleans()):
        attrs["tilted"] = tuple(((PITCH * 3 + 30.0 * i, draw(st.floats(-40, 40)), draw(st.floats(0, 40))), draw(turn),
                                 draw(axes)) for i in range(draw(st.integers(1, 3))))
    return (type("Rig", (Rig,), attrs), draw(st.booleans()), draw(st.booleans()),
            draw(st.sampled_from(["iso", "from+x-y+z", "top"])))


def _pngs(result, view, **kw) -> list[bytes]:
    return [v.png for v in R.render(result, views=(view,), size=(200, 150), **kw)]


@given(rigs())
def test_shared_meshes_render_byte_identical(program):
    cls, lit, labels, view = program
    result = build(cls(), cache=BuildCache(None), checks=False)
    assert result.ok, str(result)
    bodies = result.built.bodies()
    assert all(n.key is not None for n, _ in bodies)  # cached, so the instances share a key: the case to fuzz
    kw = {"highlight": bodies[len(bodies) // 2][0].part.path} if lit else {}
    kw["labels"] = labels
    calls, mesh = [], S._mesh
    try:
        S._mesh = lambda shape, *a, **k: calls.append(shape) or mesh(shape, *a, **k)
        S.SHARE_MESHES = True
        shared = _pngs(result, view, **kw)
        classes = len({(type(n.part), n.key) for n, _ in bodies})
        assert len(calls) == classes, (len(calls), classes)
        S.SHARE_MESHES = False
        own = _pngs(result, view, **kw)
        assert len(calls) == classes + len(bodies)
    finally:
        S._mesh, S.SHARE_MESHES = mesh, True
    assert shared == own
