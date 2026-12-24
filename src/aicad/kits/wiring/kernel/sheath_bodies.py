"""Sheaths in the kernel (sheaths spec §1): an assembly's cables solved first, then each sheath laid on its first
member's solved pieces (its clip's straight, or the span between its two clips) where every member is solved onto the
same pieces, either way round; each member drawn less the pieces a sheath holds (`cable_shape(skip=)`), and each
sheath drawn as a circle of its bundle's D/2 swept along its pieces, as a cable's body is.

All lengths mm, in the declaring assembly's frame."""
import math
from dataclasses import dataclass, replace

from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from aicad.kits.wiring.kernel.solve import Free
from aicad.kits.wiring.path import moved_piece
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import FaceKey, faces_of, volume
from aicad.kernel.flexible_body import FlexibleBody
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.units import rel
from aicad.refs.tags import Tag, TagTable

SAME_TOL = 1e-6  # mm: two members' pieces this close at their ends are one piece


@dataclass(frozen=True)
class LaidSheath:
    """A sheath as laid: `sheath`, its `members`, `pieces` (None: its members are solved apart, so each draws its
    own), `tags` (per member id: the tag of its piece the sheath holds, `clip<k>` or `span<i>`) and `apart` (the
    members solved off the first one's pieces, by path)."""

    sheath: object
    members: tuple
    pieces: tuple | None
    tags: dict
    apart: tuple = ()


def held_tag(solved, clip) -> tuple:
    """`(tag, pieces)` of `solved`'s straight through `clip` (`clip<k>`), else None."""
    for k, h in enumerate(solved.held):
        if h.clip is clip:
            return f"clip{k}", h.pieces
    return None


def span_tag(solved, a, b) -> tuple:
    """`(tag, pieces)` of `solved`'s free span straight from clip `a` to clip `b`, either way round (`span<i>`), else
    None."""
    ports = {id(a.ports["cable"]), id(b.ports["cable"])}
    for f in solved.free:
        ends = (f.stop_a, f.stop_b)
        if all(kind == "port" for kind, _ in ends) and {id(p) for _, p in ends} == ports:
            return f"span{f.index}", f.pieces
    return None


def _close(p, q) -> bool:
    return math.dist(p, q) <= SAME_TOL


def same_pieces(mine, theirs) -> bool:
    """Whether two members' pieces are one path: the same pieces, in order or reversed."""
    if len(mine) != len(theirs):
        return False

    def along(xs, ys):
        return all(_close(x.start, y.start) and _close(x.end, y.end) and type(x) is type(y) for x, y in zip(xs, ys))

    from aicad.kits.wiring.path import reversed_piece

    return along(mine, theirs) or along(mine, [reversed_piece(p) for p in reversed(theirs)])


def lay(sheath, solved: dict, node: Built, moves=None) -> LaidSheath:
    """`sheath` on its members' `solved` (id(cable) -> `SolvedCable`, in `node`'s frame): a clip's, the clip's straight on
    the bundle's axis (each member's own runs to its lane where it breaks out: `kernel.cables.laned`), where `moves` (a
    pose's, as `solve_cable`'s; None: as built) puts the clip; a span's, its first member's pieces where every member's
    are those, else no pieces (each member draws its own). Each member's tag of the piece it holds."""
    from aicad.kits.wiring.kernel.solve import stop_way
    from aicad.kits.wiring.path import PathLine
    from aicad.kits.wiring.cables import held_ways, stop_port

    members = tuple(m for m in sheath.members if id(m) in solved)
    found = []
    for m in members:
        got = held_tag(solved[id(m)], sheath.clips[0]) if not sheath.span else span_tag(solved[id(m)], *sheath.clips)
        found.append(got)
    if len(members) < 2 or any(g is None for g in found):
        return LaidSheath(sheath, members, None, {})
    if not sheath.span:
        clip = sheath.clips[0]
        entry, leave = held_ways(stop_way(node, stop_port(clip), moves), 1, clip.width)
        return LaidSheath(sheath, members, (PathLine(entry.point, leave.point),),
                    {id(m): tag for m, (tag, _) in zip(members, found)})
    first = found[0][1]
    apart = tuple(m.path for m, (_, p) in zip(members, found) if not same_pieces(first, p))
    if apart:
        return LaidSheath(sheath, members, None, {}, apart)
    return LaidSheath(sheath, members, tuple(first), {id(m): tag for m, (tag, _) in zip(members, found)})


def laid_all(built: Built, solved: dict) -> list:
    """Every sheath of `built`'s part laid on `solved`."""
    from aicad.kits.wiring.sheaths import sheaths_of

    return [lay(s, solved, built) for s in sheaths_of(built.part)]


def skipped(laid: list) -> dict:
    """id(cable) -> the tags of its pieces the sheaths in `laid` hold."""
    out: dict = {}
    for item in laid:
        for cid, tag in item.tags.items():
            out.setdefault(cid, set()).add(tag)
    return out


def sheath_shape(laid: LaidSheath) -> tuple:
    """`(shape, tags)`: a circle of the sheath's D/2 swept along each of its pieces at least `DRAW_TOL` long (one
    `MakePipe` each, volume-checked as a cable's), every face tagged `clip` or `span`; an empty compound when it is not
    laid (its members draw it)."""
    from aicad.kits.wiring.kernel.solve import DRAW_TOL, VOLUME_TOL, _pipe
    from aicad.kits.wiring.path import PIECE_TOL
    from aicad.kits.wiring.cables import CableError

    sheath = laid.sheath
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    tags: dict = {}
    if laid.pieces is None:
        return compound, tags
    r = sheath.bundle / 2
    tag = "span" if sheath.span else "clip"
    try:
        for piece in laid.pieces:
            if piece.length < max(DRAW_TOL, PIECE_TOL):
                continue
            pipe = _pipe(piece, r)
            want, got = math.pi * r * r * piece.length, volume(pipe)
            if abs(got - want) > VOLUME_TOL * want:
                raise CableError(f"OpenCascade swept {sheath.path} {'short' if got < want else 'long'} "
                                 f"({got / want:.0%} of its volume, OCCT-049): report the layout (aicad build --debug)",
                                 source=laid.members[0].source)
            builder.Add(compound, pipe)
            for f in faces_of(pipe):
                tags[FaceKey(f)] = tag
    except OCCT_ERRORS:
        raise CableError(f"OpenCascade could not sweep {sheath.path}: report the layout (aicad build --debug)",
                         source=laid.members[0].source) from None
    return compound, tags


def sheath_built(laid: LaidSheath, key=None) -> Built:
    shape, tags = sheath_shape(laid)
    table = TagTable({k: frozenset({Tag(laid.sheath, t)}) for k, t in tags.items()})
    return Built(laid.sheath, TaggedShape(shape, table), key=key)


def wiring_steps(built: Built, cables) -> None:
    """Give `built`'s cables and sheaths their bodies (sheaths spec §1): each cable gated and solved, the sheaths laid
    on them, each cable drawn less what a sheath holds, then each sheath. Each keeps its empty part's cache key."""
    from aicad.kits.wiring.kernel.solve import cable_built, cable_shape, gate, solve_cable

    solved = {}
    for cable in cables:
        gate(built, cable)
        solved[id(cable)] = solve_cable(built, cable)
    laid = laid_all(built, solved)
    skip = skipped(laid)
    for cable in cables:
        shape, tags, _ = cable_shape(solved[id(cable)], skip=frozenset(skip.get(id(cable), ())))
        old = built.children[cable.name]
        built.children[cable.name] = cable_built(cable, shape, tags, key=old.key)
    for item in laid:
        old = built.children[item.sheath.name]
        built.children[item.sheath.name] = sheath_built(item, key=old.key)


class SheathBody(FlexibleBody):
    """A sheath's (`aicad.flexible`, never swept: its cables stand for it): drawn with its owner's cables
    (`solve.CableBody.draw_all`) and laid again on them at a pose."""

    def draw_all(self, built, sheaths) -> None:
        """Nothing: its cables draw it."""

    def laid_on(self, sheath) -> tuple:
        return tuple(sheath.members)

    def lay_at(self, bands, sheath, moves: dict, key):
        """`sheath` laid on its cables' solves at `moves` as a still lays it (`lay`): its clip's straight where the pose
        puts the clip, a span's its members' span; each member's solve placed as `_Bands.placed` places its unit (one
        solved before up to a translation, moved by it; one its holders all carry, moved with them)."""
        solved = {}
        for cable in sheath.members:
            name = rel(bands.node, cable)
            if name not in bands.belts:
                continue
            got = bands.solved(name, moves, key)
            trsf = bands.carried(name, moves)
            if trsf is None and not bands.kept(name, moves):
                shift = bands.shift(name, moves)
                if any(abs(c) > 1e-12 for c in shift):
                    trsf = gp_Trsf()
                    trsf.SetTranslation(gp_Vec(*shift))
            if trsf is not None:
                def move(p, trsf=trsf):
                    q = gp_Pnt(*p).Transformed(trsf)
                    return q.X(), q.Y(), q.Z()

                got = replace(got, parts=tuple(
                    replace(p, pieces=tuple(moved_piece(x, move) for x in p.pieces)) if isinstance(p, Free) else p
                    for p in got.parts))
            solved[id(cable)] = got
        return sheath_shape(lay(sheath, solved, bands.node, moves))[0]
