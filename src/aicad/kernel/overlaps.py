"""The `parts-overlap` lint (every process): two parts that share volume as built, made or bought.

`no_interference(a, b)` checks the pairs an author names, and `mech.turns_ok` the pairs a motion moves; nothing read two
parts that stand still against each other, so two boxes placed into each other built clean. This reads every pair of
bodies in the tree, as placed: the pairs whose boxes meet (`kernel.boxes.bnd_meeting`) and whose tight boxes overlap
by more than `TOUCH` on every axis (a plate on a plate, a board on its standoffs: they touch, no boolean), measured by
the same boolean common as `no_interference` (`kernel.measure._overlap`, its box, centre and bounding faces). An
overlap over `MIN_VOLUME` is a warning at the pair's nearest common assembly, at the line that joints or places the
second, flagging both parts.

A related pair (W1, relations spec §5.1: `kernel.related.relations`, declared, found or a kit's) is read less what
its relation's kind explains (`RelationKind.explains_overlap`), its **zone** (world solids, `ZONES`):
- `thread`: a solid cylinder on the thread's axis of the major diameter's half plus `BAND`, over the engaged span
  plus a pitch each way and, in a tapped hole, over its whole bore from its mouth to its drilled depth (a plain shank
  in its tap drill);
- `press`: an annulus about each shared round (`Related.rounds`), the smaller radius ± (half the fit's most
  interference on the diameter, an ISO 286 pair's or a length's, else `PRESS`'s, plus `BAND`), over the round's span
  plus `BAND` each way;
- a kind that explains an overlap with no zone here (`seal`; a kit's: the wood kit's `drawbored` peg and `wedged`
  wedges, the cnc kit's `collet`) explains the whole of it, between its own two parts only: a relation of such a kind
  whose end is an assembly explains no overlap of the parts below it (a zoned kind's zone is geometric, so a thread or
  press related through an assembly still explains what lies in it).
What is left over `MIN_VOLUME` is still a warning, naming the relation ("past what M6 in its tapped hole ...
explains") and the features of each part that bound the leftover; its flags are still the two parts. A kind that
explains nothing (`rests`, `turns`, ...) is read as any pair.

Left out, as their own checks read them:
- a `Tool` (it only cuts; `no_interference` checks its envelope where an author asks);
- a cable: drawn on its idealised path, its clearance from every part is `cables_ok`'s (`clear`), at its contact;
- a belt against its own wraps and its clamps' parts (`mech.belt_ok`; its teeth sit in a pulley's grooves);
- a member (E4: a spring between two ports) against a part a port of it is on: only what sits on that part by design
  is left out (a loop round its pin, a compression spring on its seat: `kernel.member_body.seated_shape`), its coil
  is read;
- two toothed parts (gears, worms, racks): their mesh is `mech.meshes_ok`' and `mech.turns_ok`' (at zero backlash their
  flanks touch by design, an overlap of microns, which those forgive);
- a seal (trait "seal", `fluid.ORing`) against anything: it is squeezed into its groove and onto the cylinder it seals
  on by design; its gland's checks read the squeeze (`fluid.Gland.checks`) and `fluid.passages_ok` the seal it makes;
- a weld bead (`weld.Bead`) against the tubes it was trimmed by and against another bead: it fills between them by
  design, kept `weld.FIT` clear of each, and welds that meet run into one pool;
- a part with a body of its own and child parts (deprecated, an error from M3) against those children: its children
  are read among themselves.

A pair an author checks with `no_interference` (an intended overlap is its `allow=`: a modelled press fit) is that
check's: the build drops the lint's finding for it once the checks are declared (`measured_by_checks`). A pair a
`threads_mate` declares is a thread relation only in the run that declares it (`kernel.related`), after the lint:
`measured_by_checks` reads its finding again less that thread's zone, and drops it only where nothing is left.
`allow("parts-overlap", on=self.x, with_=self.y, reason=...)` in an assembly accepts the overlap of its children `x`
and `y` (or of anything in each) and no other (#60.5: a plug in its host, not a clash of the plug with a third part);
`on=self.x` alone accepts every overlap of `x`, an unscoped allow every overlap at or below that assembly."""
import math

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.checks import NoInterference, ThreadsMate
from aicad.core.iso286 import ToleranceError, limits
from aicad.core.units import Quantity, value_text
from aicad.diagnostics import WARNING, Diagnostic
from aicad.core.features import Holes
from aicad.core.graph import walk as _nodes
from aicad.core.part import Part
from aicad.allows import covered
from aicad.core.relations import KINDS, Relation, below, end_part
from aicad.kernel.envelope import _tube
from aicad.kernel.faces import volume_props
from aicad.kernel.nondestructive import nd_common, non_destructive
from aicad.kernel.measure import PlacedPairs, _loose_box, _overlap, _volume, declared_of
from aicad.kernel.related import relations, resolve
from aicad.kernel.member_body import seated_shape
from aicad.traits import has

CODE = "parts-overlap"
TOUCH = 0.01  # mm: tight boxes overlapping no more than this on some axis only touch (no boolean)
MIN_VOLUME = 1e-3  # mm³: a smaller common is the boolean's noise at a contact
BAND = 0.05  # mm: a zone reaches this far past what its relation states (relations spec §5.1)
PRESS = 0.1  # mm: a press relation's interference where its fit states none aicad can read


def lint(built) -> list[Diagnostic]:
    from aicad.kernel.boxes import bnd_meeting

    units = [(node, body) for node, body in built.bodies() if not _left_out(node.part)]
    if len(units) < 2:
        return []
    boxes = [_loose_box(body.shape) for _, body in units]
    pairs = bnd_meeting(boxes)
    if not pairs:
        return []
    lo, hi = _tight([body.shape for _, body in units])
    related = _Related(built)
    clear = PlacedPairs()  # pairs found clear, by shape and relative place: a pattern's like pairs measured once
    out = []
    for i, j in pairs:
        if (np.minimum(hi[i], hi[j]) - np.maximum(lo[i], lo[j])).min() <= TOUCH:
            continue
        (a, sa), (b, sb) = units[i], units[j]
        if _exempt(built, a.part, b.part):
            continue
        shapes = tuple(_read(built, x.part, y.part, s.shape) for x, y, s in ((a, b, sa), (b, a, sb)))
        key = clear.key(*shapes)
        if key is not None and key in clear.values:
            continue
        found = _finding(built, a, b, shapes, related)
        if found is None:
            continue
        if isinstance(found, float):  # clear as a pair of shapes: like pairs are too
            if key is not None:
                clear.values[key] = found
            continue
        out.append(found)
    return out


class _Related:
    """The relations of a built tree whose kinds explain an overlap (`kernel.related.relations`), read on the first
    pair that overlaps (none read where none does: a build with no overlap pays nothing)."""

    def __init__(self, built):
        self.built = built
        self._explaining: list | None = None

    def of(self, a, b) -> list:
        """The explaining relations between parts `a` and `b` (an end on either, or holding it), either way round."""
        if self._explaining is None:
            self._explaining = explaining(relations(self.built))
        return [r for r in self._explaining if (_on(a, r.a) and _on(b, r.b)) or (_on(a, r.b) and _on(b, r.a))]


def _explains(kind: str) -> bool:
    k = KINDS.get(kind)
    return k is not None and k.explains_overlap


def _on(part, end) -> bool:
    return part is end or below(end, part)


def _finding(built, a, b, shapes, related, more=()) -> "Diagnostic | float | None":
    """The pair `a`, `b` (placed units; `shapes` what of each is read against the other) as the lint reads it: a
    warning where they overlap past what their relations (`related.of`, and `more`, a check's) explain; else the
    volume where they share none as shapes (no relation needed: like pairs are as clear); else None."""

    got = _overlap(built, a, b, *shapes)
    if got.volume <= MIN_VOLUME:
        return got.volume
    zones, told = zones_of([*related.of(a.part, b.part), *more], a.part, b.part)
    if zones is None:
        return None  # a kind with no zone explains the whole overlap of its own two parts (a seal; a kit's: a peg,
        # a wedge, a collet)
    past = ""
    if zones:
        got = _overlap(built, a, b, *shapes, less=tuple(zones))
        if got.volume <= MIN_VOLUME:
            return None
        told = list(dict.fromkeys(told))  # a pair's thread found and declared by a threads_mate: one
        past = f" past what {' and '.join(told)} explain{'s' if len(told) == 1 else ''}"
    common = _common_path(a.part.path, b.part.path)
    ran = _ran_past(got.bounds, (a.part, b.part)) if zones else ""
    message = (f"{a.part.path} and {b.part.path} overlap by {_volume(got.volume)}{past}{got.where}{ran}: move one "
               f"clear of the other; where they meet by design, relate them (relate(..., \"press\", fit=...), a "
               f"thread in its tapped hole) or check them with no_interference(..., allow=), or allow('{CODE}', "
               f"on=<the child holding one>, with_=<the child holding the other>, reason=...) in {common} (on= "
               f"alone accepts that child's overlaps with every part)")
    return Diagnostic(WARNING, CODE, common, message, source=_source(built, a.part, b.part),
                      measured=_volume(got.volume), expected="0mm³", location=got.point,
                      flags=frozenset({a.part, b.part}))


def zones_of(explaining, a, b) -> tuple:
    """`(zones, told)`: what the explaining relations `explaining` (resolved, `kernel.related.Related`, each of a kind
    that `explains_overlap`) explain of the overlap of parts `a` and `b`, as world solids (each kind's `ZONES`
    maker's), and the words naming each relation that made one (`_told`); `(None, [])` where one of them explains the
    whole: a kind with no zone here (a seal; a kit's: a peg, a wedge, a collet) whose two ends' parts are `a` and `b`
    themselves (one relating what holds them explains nothing of theirs). The one reading the lint and the build
    order's start overlap (`kernel.relation_ways`, #75) share."""
    zones, told = [], []
    for r in explaining:
        make = ZONES.get(r.kind)
        if make is None:
            if {id(r.a), id(r.b)} == {id(a), id(b)}:
                return None, []
            continue
        made = make(r)
        if made is not None:
            zones += made
            told.append(_told(r))
    return zones, told


def explaining(relations) -> list:
    """Those of `relations` (resolved) whose kind explains an overlap (`RelationKind.explains_overlap`)."""
    return [r for r in relations if _explains(r.kind)]


def allowed(a, b) -> bool:
    """Whether an `allow("parts-overlap", ...)` accepts an overlap of parts `a` and `b` as it accepts the lint's
    finding of the pair (`aicad.allows.apply_allows`): an unscoped one in an assembly holding both, or a scoped one
    in an assembly holding either that covers the pair (`aicad.allows.covered`: its `on=` is, or holds, either part;
    with `with_=`, one part in each side)."""
    for start in (a, b):
        node = vars(start).get("_owner")
        while node is not None:
            if not isinstance(node, Part):  # a part pattern: no allow of its own
                node = vars(node).get("_owner")
                continue
            if start is a and below(b, node) and CODE in node.allows:
                return True
            for x in node.scoped_allows:
                if x.code == CODE and covered(x, frozenset({a, b}), CODE):
                    return True
            node = vars(node).get("_owner")
    return False


def accepted(built, a, b) -> bool:
    """Whether an overlap of parts `a` and `b` is accepted as the lint's finding of the pair would be: the lint leaves
    the pair to its own checks (`_exempt`: a seal squeezed in its gland, two gears in mesh, a weld bead, a belt or a
    member on what it sits on), an `allow` covers it (`allowed`), or a `no_interference(..., allow=)` some assembly
    of `built`'s tree declared in this run holds the pair (`kernel.measure.declared_of`: none outside a run)."""
    if _exempt(built, a, b) or allowed(a, b):
        return True
    return any(d.allow is not None and _pair_under(a, b, d.a, d.b)
               for node in _nodes(built) if node.children for d in declared_of(node, NoInterference))


def left_past(sa, sb, zones) -> float:
    """The volume (mm³) shapes `sa` and `sb` (world) share outside `zones` (world solids, `zones_of`); inf where a
    boolean fails (it proves nothing explained)."""
    op = nd_common(sa, sb)
    if not op.IsDone():
        return math.inf
    shape = op.Shape()
    if zones:
        cut = non_destructive(BRepAlgoAPI_Cut(), (shape,), tuple(zones))
        if not cut.IsDone():
            return math.inf
        shape = cut.Shape()
    return max(volume_props(shape).Mass(), 0.0)


def _ran_past(bounds, parts) -> str:
    """`; past it: <features>`: the features of each part whose faces bound what is left past a zone (#60.5: a bolt
    head into the belt), each part's in turn; "" where none is named."""
    names = []
    for part in parts:
        for bound in bounds:
            if bound.part is part:
                names += [str(f) for f in bound.features[:1]]
    names = list(dict.fromkeys(names))
    return f"; past it: {', '.join(names)}" if names else ""


def _told(r) -> str:
    """A relation as a message names it: `M6x1 in its tapped hole block.taps hole 2`, `the press fit H7/p6 of pin in
    plate`."""
    if r.kind == "thread":
        e = r.thread
        h = None if e.hole is None else e.hole[0]
        if not isinstance(h, Holes):
            return f"{e.spec.designation} in its nut {r.b.path if r.a is _threaded(r) else r.a.path}"
        index, number = e.hole[1], e.hole[2]
        name = h.path if index is None else f"{h.path}[{index}]"
        return f"{e.spec.designation} in its tapped hole {name}{f' hole {number}' if len(h.at) > 1 else ''}"
    fit = r.relation.fit
    fit = "" if fit is None else f" {fit if isinstance(fit, str) else value_text(fit)}"
    return f"the {r.kind} fit{fit} of {r.a.path} and {r.b.path}"


def _threaded(r):
    return end_part(r.thread.threaded)


def _thread_zone(r) -> list | None:
    """A thread relation's zone (relations spec §5.1): a solid cylinder on its axis of the major diameter's half plus
    `BAND`, from a pitch before the engaged span to a pitch past it, and in a tapped hole over its whole bore, from a
    pitch outside its mouth to its drilled depth (a plain shank in the tap drill); None where the two are not on one
    axis."""
    e = r.thread
    if e is None:
        return None
    pitch = e.spec.pitch.value
    lo, hi = e.start - pitch, e.end + pitch
    hole = None if e.hole is None else e.hole[0]
    if isinstance(hole, Holes):  # a tapped hole: its whole bore, the mouth to its drilled depth (a plain shank in it)
        lo = min(lo, -pitch)
        deep = float(hole.depth) if hole.depth is not None else e.tapped
        if math.isfinite(deep):
            hi = max(hi, deep)
    return [_tube(e.at(lo), e.axis, 0.0, e.spec.major_d.value / 2 + BAND, hi - lo)]


def _press_zone(r) -> list | None:
    """A press relation's zone (relations spec §5.1): an annulus about each shared round, the smaller radius ± (half
    the fit's most interference on the diameter, else half of `PRESS`, plus `BAND`), over the round's span plus `BAND`
    each way; None for no shared round."""
    out = []
    for c in r.rounds:
        radius = min(c.ra, c.rb)
        band = _interference(r.relation.fit, 2 * radius) / 2 + BAND  # a diameter's interference, half a side
        lo = c.lo - BAND
        start = tuple(p + lo * d for p, d in zip(c.point, c.axis))
        out.append(_tube(start, c.axis, max(radius - band, 0.0), radius + band, c.hi + BAND - lo))
    return out or None


def _interference(fit, d: float) -> float:
    """The most interference (mm, on the diameter) `fit` states at diameter `d`: a length as given; an ISO 286 pair
    (`"H7/p6"`) its shaft's upper limit less its hole's lower (0 for a clearance fit); else `PRESS`."""
    if isinstance(fit, Quantity) and fit.dim == "length":
        return abs(fit.value)
    if isinstance(fit, str) and fit.count("/") == 1:
        hole, shaft = (x.strip() for x in fit.split("/"))
        try:
            return max(limits(shaft, d)[0] - limits(hole, d)[1], 0.0)
        except ToleranceError:  # not a class pair the tables hold
            return PRESS
    return PRESS


ZONES = {"thread": _thread_zone, "press": _press_zone}  # kind -> its zone maker; another explaining kind: the whole


def measured_by_checks(built, diagnostics: list, declared: list) -> list:
    """`diagnostics` as the checks the run `declared` leave them (`declared`: its `no_interference` and
    `threads_mate` declarations, `CheckRun.overlap_checks`): each `parts-overlap` whose two parts lie, one in each,
    under a `no_interference`'s pair (a part, an assembly or a part pattern, holding what it names) dropped, that
    check's to report; each under a `threads_mate`'s pair read again less that thread's zone (`ZONES`), dropped
    where nothing is left over `MIN_VOLUME`, else its finding past the thread in its place."""
    if not declared:
        return diagnostics
    whole = [(d.a, d.b) for d in declared if isinstance(d, NoInterference)]
    mates = [d for d in declared if isinstance(d, ThreadsMate)]
    related = None
    out = []
    for d in diagnostics:
        if d.code != CODE or len(d.flags) != 2:
            out.append(d)
            continue
        x, y = d.flags
        if any(_pair_under(x, y, a, b) for a, b in whole):
            continue
        mine = [m for m in mates if _pair_under(x, y, m.screw.owner, m.nut.owner)]
        if not mine:
            out.append(d)
            continue
        related = related or _Related(built)
        got = _again(built, x, y, mine, related, d)
        if got is not None:
            out.append(got)
    return out


def _again(built, x, y, mates, related, d) -> "Diagnostic | None":
    """The finding of parts `x` and `y` read again with the thread relations `mates` (`threads_mate`s) declare; the
    lint's own finding `d` where the two are not two bodies of the tree to read again."""
    nodes = [node for node, _ in built.bodies() if node.part is x or node.part is y]
    if len(nodes) != 2:
        return d
    more = []
    for m in mates:
        rel = Relation("thread", m.screw, m.nut)
        object.__setattr__(rel, "_how", "threads_mate()")
        object.__setattr__(rel, "_source", m.source)
        got = resolve(built, rel)
        if got is not None:
            more.append(got)
    a, b = nodes
    shapes = tuple(_read(built, p.part, q.part, p.body.shape) for p, q in ((a, b), (b, a)))
    found = _finding(built, a, b, shapes, related, more)
    return found if isinstance(found, Diagnostic) else None


def _pair_under(x, y, a, b) -> bool:
    """Whether parts `x` and `y` lie one under `a`, the other under `b` (each a part, an assembly or a part pattern)."""
    return (_under(x, a) and _under(y, b)) or (_under(x, b) and _under(y, a))


def _under(part, top) -> bool:
    tops = getattr(top, "instances", None) or (top,)  # a part pattern: each instance
    while part is not None and not any(part is t for t in tops):
        part = part.owner
    return part is not None


def _read(built, part, other, shape):
    """What of `part` is read against `other`: a member less what sits on `other` by design (`seated_shape`), any
    other part its body."""
    if not has(part, "member"):
        return shape
    less = seated_shape(built, part, other)
    return shape if less is None else less


def _left_out(part) -> bool:

    return part.kind == "tool" or has(part, "cable")


def _tight(shapes) -> tuple[np.ndarray, np.ndarray]:
    """Each shape's tight box (its geometry, no tolerance), as lower and upper corner arrays."""
    lo, hi = np.empty((len(shapes), 3)), np.empty((len(shapes), 3))
    for k, shape in enumerate(shapes):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        a, b = box.CornerMin(), box.CornerMax()
        lo[k], hi[k] = (a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z())
    return lo, hi


def _exempt(built, a, b) -> bool:
    from aicad.kits.mech.checks import _sits_on

    if (_toothed(a) and _toothed(b)) or below(a, b) or below(b, a):
        return True
    if _seal(a) or _seal(b) or _bead(a, b) or _bead(b, a):
        return True
    for band, other in ((a, b), (b, a)):
        if has(band, "belt", "member") and any(p is other for p in _sits_on(band, built.part)):
            return True
    return False


def _seal(part) -> bool:
    """A seal (trait "seal": `fluid.ORing`) overlaps the parts it seals between by its squeeze, by design: its gland's
    checks read the squeeze, and `fluid.passages_ok` that it closes the gap."""
    from aicad.traits import has

    return has(part, "seal")


def _bead(bead, other) -> bool:
    """A weld bead (`weld.Bead`) against a tube it was trimmed by (it lies `weld.FIT` clear of each by
    construction, so no boolean is spent proving it) or another bead (welds that meet run into one pool)."""
    against = bead.__dict__.get("_bead_against")
    if against is None:
        return False
    return any(other is p for p in against) or other.__dict__.get("_bead_against") is not None


def _toothed(part) -> bool:
    from aicad.traits import capable

    return capable(part, "meshes")


def _common_path(a: str, b: str) -> str:
    """The nearest assembly holding both paths."""
    x, y = a.split("."), b.split(".")
    n = 0
    while n < min(len(x), len(y)) and x[n] == y[n]:
        n += 1
    if n == min(len(x), len(y)):  # one holds the other: a part with its own body and a child part
        return ".".join(x[:n])
    return ".".join(x[:n]) or x[0]


def _source(built, a, b) -> str | None:
    """The line that joints `a` and `b`, else the one that places or joints `b` (the later in the tree), else its
    part's."""
    from aicad.core.part import Port, port_origin, source_of

    later = None
    for node in _nodes(built):
        for j in node.part.joints:
            owners = {id(port_origin(p).owner) for p in (j.anchor, j.moving) if isinstance(p, Port)}
            if owners == {id(a), id(b)}:
                return getattr(j, "_source", None)
            if id(b) in owners and getattr(j, "moving", None) is not None and isinstance(j.moving, Port) \
                    and port_origin(j.moving).owner is b:
                later = later or getattr(j, "_source", None)
    placement = getattr(b, "_placement", None)
    return later or getattr(placement, "source", None) or source_of(b)
