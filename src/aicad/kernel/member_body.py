"""A member's solid (engine spec §2.4, E4; `aicad.mechanism.member`): its ends read from its ports as placed (and
moved by a pose's moves: what holds each port), its `solve` there, and its shape's primitives made solids. The
kernel draws a member once its owner's parts are placed (`member_step`, from `kernel.belts.band_step`'s solved
children) and a sweep re-solves it at every step and probe (`measure.sweep_bands._Bands`)."""
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

from aicad.core.part import port_origin
from aicad.kernel.common import compound, moved_point
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.flexible_body import FlexibleBody
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.units import rel
from aicad.mechanism.member import MemberEnd, MemberState, Hoop, Bar
from aicad.refs.tags import Tag, TagTable

LEAST = 1e-6  # mm: a primitive shorter or thinner than this is left out (a member solved to nothing there)


def end_of(node: Built, port, moves=None) -> MemberEnd:
    """A member's end at `port`: its frame's origin and n in `node`'s frame, moved at `moves` by what holds it (the
    part the port is declared on, keyed by its path below `node`)."""
    frame = port_frame(node, port)
    trsf = None if moves is None else moves.get(rel(node, port_origin(port).owner))
    point, n = moved_point(frame.origin, frame.n, trsf)
    return MemberEnd(point, n)


def state_at(node: Built, member, moves=None) -> MemberState:
    """`member` solved between its ends as `moves` puts them (None: as placed)."""
    a, b = member.ends
    return member.solve(end_of(node, a, moves), end_of(node, b, moves))


def _rod(rod: Bar):
    v = tuple(q - p for p, q in zip(rod.start, rod.end))
    h = sum(c * c for c in v) ** 0.5
    if h < LEAST or rod.radius < LEAST:
        return None
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*rod.start), gp_Dir(*v)), rod.radius, h).Shape()


def _ring(ring: Hoop):
    """The ring as a revolved rectangle (no boolean: a sweep makes one at every probe)."""
    if ring.thickness < LEAST or ring.inner < LEAST or ring.outer - ring.inner < LEAST:
        return None
    n = gp_Dir(*ring.normal)
    x = gp_Ax2(gp_Pnt(*ring.centre), n).XDirection()
    c, h = gp_Pnt(*ring.centre), ring.thickness / 2

    def at(r: float, z: float) -> gp_Pnt:
        return c.Translated(gp_Vec(x).Multiplied(r).Added(gp_Vec(n).Multiplied(z)))

    corners = [at(ring.inner, -h), at(ring.outer, -h), at(ring.outer, h), at(ring.inner, h)]
    wire = BRepBuilderAPI_MakePolygon(*corners, True).Wire()
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(c, n)).Shape()


def solid_of(item):
    """One primitive of a member's shape as a solid (None: solved to nothing there)."""
    try:
        return _rod(item) if isinstance(item, Bar) else _ring(item)
    except OCCT_ERRORS:
        return None


def member_shape(state: MemberState, without=()):
    """The solids of `state.shape` as one compound, less the items at the indices `without`. Its primitives are
    apart (a member's `solve` makes them so): a boolean common against a compound of overlapping solids can read 0."""
    return compound([s for i, item in enumerate(state.shape) if i not in without
                     for s in (solid_of(item),) if s is not None])


def seated(member, state: MemberState, part) -> frozenset:
    """The indices of `state.shape`'s items that sit on `part` by design: those of each end whose port is declared on
    it (`MemberState.seats`: a loop round its pin, a compression spring on its seat)."""
    return frozenset(i for port, seats in zip(member.ends, state.seats) if port_origin(port).owner is part
                     for i in seats)


def seated_shape(node: Built, member, part):
    """`member`'s solids as placed in `node` less what sits on `part` by design (the overlap lint's reading of a
    member against a part one of its ports is on: its coil is read, its loop round the pin not); None when nothing of
    it sits on `part` (its body as built is read)."""
    state = state_at(node, member)
    drop = seated(member, state, part)
    return member_shape(state, drop) if drop else None


def member_built(member, state: MemberState, key=None) -> Built:
    """`member`'s evaluated child at `state`: its solids, every face tagged `body`, in its owner's frame."""
    shape = member_shape(state)
    tag = Tag(member, "body")
    return Built(member, TaggedShape(shape, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)})),
                 key=key)


def member_step(built: Built, member) -> None:
    """Give `member` (a child of `built`'s part) its body between its ports as placed. It keeps the empty part's
    cache key, as a belt's band does (`kernel.belts.band_step`)."""
    old = built.children[member.name]
    built.children[member.name] = member_built(member, state_at(built, member), key=old.key)


class MemberBody(FlexibleBody):
    """A member's re-solver (`aicad.flexible.MEMBER`, held, E4: a part with the `member` trait): its `MemberState`
    between its ends as a sweep's pose puts them, its solids one piece per primitive (`_Bands._member_unit`)."""

    shared = False

    def holders(self, bands, member) -> tuple:
        return tuple(port_origin(p).owner for p in member.ends)

    def solve(self, bands, name: str, moves: dict, key):
        member = bands.belts[name]
        ends = tuple(end_of(bands.node, p, moves) for p in member.ends)
        bands._ends[(name, key)] = ends
        return member.solve(*ends)

    def unit(self, bands, name: str, solved):
        return bands._member_unit(name, solved)
