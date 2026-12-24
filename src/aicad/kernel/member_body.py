"""A member's solid (engine spec §2.4, E4; `aicad.mechanism.member`): its ends read from its ports as placed (and
moved by a pose's moves: what holds each port), its `solve` there, and its shape's primitives made solids. The
kernel draws a member once its owner's parts are placed (`MemberBody.draw`) and a sweep re-solves it at every step and probe (`measure.sweep_bands.Bands`)."""
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

from aicad.core.graph import ModelError
from aicad.core.part import Assembly, port_origin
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
    """The bar as a cylinder, or with a bore a tube (an annulus revolved: no boolean, a sweep makes one at every
    probe)."""
    v = tuple(q - p for p, q in zip(rod.start, rod.end))
    h = sum(c * c for c in v) ** 0.5
    if h < LEAST or rod.radius < LEAST:
        return None
    if rod.bore < LEAST:
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*rod.start), gp_Dir(*v)), rod.radius, h).Shape()
    if rod.radius - rod.bore < LEAST:
        return None
    return _annulus(rod.start, v, rod.bore, rod.radius, 0.0, h)


def _annulus(centre, normal, inner: float, outer: float, low: float, high: float):
    """The solid between radii `inner` and `outer` about the axis through `centre` along `normal`, from `low` to
    `high` along it: a rectangle in a plane through the axis, revolved a full turn."""
    n = gp_Dir(*normal)
    x = gp_Ax2(gp_Pnt(*centre), n).XDirection()
    c = gp_Pnt(*centre)

    def at(r: float, z: float) -> gp_Pnt:
        return c.Translated(gp_Vec(x).Multiplied(r).Added(gp_Vec(n).Multiplied(z)))

    corners = [at(inner, low), at(outer, low), at(outer, high), at(inner, high)]
    wire = BRepBuilderAPI_MakePolygon(*corners, True).Wire()
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(c, n)).Shape()


def _ring(ring: Hoop):
    """The ring as a revolved rectangle (no boolean: a sweep makes one at every probe)."""
    if ring.thickness < LEAST or ring.inner < LEAST or ring.outer - ring.inner < LEAST:
        return None
    h = ring.thickness / 2
    return _annulus(ring.centre, ring.normal, ring.inner, ring.outer, -h, h)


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


class MemberBody(FlexibleBody):
    """A member's re-solver (`aicad.flexible.MEMBER`, held, E4: a part with the `member` trait): its `MemberState`
    between its ends as a sweep's pose puts them (recorded in `bands.ends`, which the sweep's member bounds read), its
    solids one piece per primitive."""

    shared = False

    def draw(self, built: Built, member) -> None:
        """Its body between its ports as placed. It keeps the empty part's cache key."""
        if not isinstance(built.part, Assembly):
            raise ModelError(f"{member.path} belongs in an Assembly's build(), beside the parts it runs between",
                             code="bad-feature-args", source=member.source)
        old = built.children[member.name]
        built.children[member.name] = member_built(member, state_at(built, member), key=old.key)

    def solve(self, bands, name: str, moves: dict, key):
        member = bands.belts[name]
        ends = tuple(end_of(bands.node, p, moves) for p in member.ends)
        bands.ends[(name, key)] = ends
        return member.solve(*ends)

    def cleared(self, bands, name: str, part, moves: dict, key) -> frozenset:
        """What sits on `part` by design (a loop round its pin), its coil swept (`seated`)."""
        return seated(bands.belts[name], bands.solved(name, moves, key), part)

    def unit(self, bands, name: str, state):
        """The member `name` at `state` as a `Pieces` (`Bands.placed`), a unit per primitive, kept in the sweep's
        shared store: `member_units` (name, item, its primitive) -> its `Unit`, `member_pieces` (name, its
        primitives) -> its `Pieces`."""
        from aicad.kernel.common import compound
        from aicad.kernel.measure.distance import Pieces, Unit

        units = bands.store.setdefault("member_units", {})
        pieces = bands.store.setdefault("member_pieces", {})
        member, keys, made, spans = bands.belts[name], [], [], []
        for i, item in enumerate(state.shape):
            # its points, then its sizes (`Pieces.keys`: a piece moved alike with its other is measured once)
            k = (item.start, item.end, item.radius) if not isinstance(item, Hoop) else (
                item.centre, tuple(c + n for c, n in zip(item.centre, item.normal)),
                (item.inner, item.outer, item.thickness))
            sizes = (item.bore,) if isinstance(item, Bar) else ()  # a tube's bore (#90): the spine reads its outside
            memo = (name, i, tuple(round(c, 9) for v in (*k, *sizes) for c in (v if isinstance(v, tuple) else (v,))))
            if memo not in units:
                solid = solid_of(item)
                units[memo] = None if solid is None else Unit(Built(member, TaggedShape(solid, TagTable({}))),
                                                               divide=False)
            if units[memo] is not None:
                keys.append(k)
                made.append(units[memo])
                spans.append(i)
        sig = (name, tuple(id(u) for u in made))
        if sig not in pieces:
            whole = Built(member, TaggedShape(compound([u.shape for u in made]), TagTable({})))
            pieces[sig] = Pieces(whole, None, keys, spans, units=made)
        return pieces[sig]
