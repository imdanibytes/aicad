"""The `parts-overlap` lint (every process): two parts that share volume as built, made or bought.

`no_interference(a, b)` checks the pairs an author names, and `mech.turns_ok` the pairs a motion moves; nothing read two
parts that stand still against each other, so two boxes placed into each other built clean. This reads every pair of
bodies in the tree, as placed: the pairs whose boxes meet (`kernel.boxes.bnd_meeting`) and whose tight boxes overlap
by more than `TOUCH` on every axis (a plate on a plate, a board on its standoffs: they touch, no boolean), measured by
the same boolean common as `no_interference` (`kernel.measure._overlap`, its box, centre and bounding faces). An
overlap over `MIN_VOLUME` is a warning at the pair's nearest common assembly, at the line that joints or places the
second, flagging both parts.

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
- a kit's part that overlaps another by design (`_kit_interferes`: a drawbore's peg in its tenon's offset hole, a
  wedge driven into its kerf, `aicad.kits.wood`);
- a part jointed at a port its part lists in `seats_inside` (a spindle's collet nut: the cutter's shank sits in its
  nose).
- a part with a body of its own and child parts (deprecated, an error from M3) against those children: its children
  are read among themselves.

A pair an author checks, with `no_interference` (an intended overlap is its `allow=`: a modelled press fit) or
`threads_mate` (a thread drawn at one phase in its tapped hole), is that check's: the build drops the lint's finding
for it once the checks are declared (`measured_by_checks`). `allow("parts-overlap", on=self.x, with_=self.y,
reason=...)` in an assembly accepts the overlap of its children `x` and `y` (or of anything in each) and no other
(#60.5: a plug in its host, not a clash of the plug with a third part); `on=self.x` alone accepts every overlap of
`x`, an unscoped allow every overlap at or below that assembly."""
import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.diagnostics import WARNING, Diagnostic
from aicad.core.graph import walk as _nodes
from aicad.kernel.member_body import seated_shape
from aicad.traits import has

CODE = "parts-overlap"
TOUCH = 0.01  # mm: tight boxes overlapping no more than this on some axis only touch (no boolean)
MIN_VOLUME = 1e-3  # mm³: a smaller common is the boolean's noise at a contact


def lint(built) -> list[Diagnostic]:
    from aicad.kernel.boxes import bnd_meeting
    from aicad.kernel.measure import PlacedPairs, _loose_box, _overlap, _volume

    units = [(node, body) for node, body in built.bodies() if not _left_out(node.part)]
    if len(units) < 2:
        return []
    boxes = [_loose_box(body.shape) for _, body in units]
    pairs = bnd_meeting(boxes)
    if not pairs:
        return []
    lo, hi = _tight([body.shape for _, body in units])
    held = _held(built)
    clear = PlacedPairs()  # pairs found clear, by shape and relative place: a pattern's like pairs measured once
    out = []
    for i, j in pairs:
        if (np.minimum(hi[i], hi[j]) - np.maximum(lo[i], lo[j])).min() <= TOUCH:
            continue
        (a, sa), (b, sb) = units[i], units[j]
        if _exempt(built, a.part, b.part, held):
            continue
        shape_a, shape_b = (_read(built, x.part, y.part, s.shape) for x, y, s in ((a, b, sa), (b, a, sb)))
        key = clear.key(shape_a, shape_b)
        if key is not None and key in clear.values:
            continue
        volume, point, where, _ = _overlap(built, a, b, shape_a, shape_b)
        if volume <= MIN_VOLUME:
            if key is not None:
                clear.values[key] = volume
            continue
        common = _common_path(a.part.path, b.part.path)
        message = (f"{a.part.path} and {b.part.path} overlap by {_volume(volume)}{where}: move one clear of the "
                   f"other; where they meet by design, check them with no_interference(..., allow=) or threads_mate, "
                   f"or allow('{CODE}', on=<the child holding one>, with_=<the child holding the other>, "
                   f"reason=...) in {common} (on= alone accepts that child's overlaps with every part)")
        out.append(Diagnostic(WARNING, CODE, common, message, source=_source(built, a.part, b.part),
                              measured=_volume(volume), expected="0mm³", location=point,
                              flags=frozenset({a.part, b.part})))
    return out


def measured_by_checks(diagnostics: list, pairs: list) -> list:
    """`diagnostics` less each `parts-overlap` whose two parts lie, one in each, under a pair of `pairs` (a declared
    `no_interference`'s or `threads_mate`'s parts: a part, an assembly or a part pattern, holding what it names)."""
    if not pairs:
        return diagnostics

    def under(part, top) -> bool:
        tops = getattr(top, "instances", None) or (top,)  # a part pattern: each instance
        while part is not None and not any(part is t for t in tops):
            part = part.owner
        return part is not None

    def checked(d) -> bool:
        if d.code != CODE or len(d.flags) != 2:
            return False
        x, y = d.flags
        return any((under(x, a) and under(y, b)) or (under(x, b) and under(y, a)) for a, b in pairs)

    return [d for d in diagnostics if not checked(d)]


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


def _held(built) -> set:
    """`(id, id)` of each pair of parts jointed at a port whose part lists it in `seats_inside` (what is jointed there
    sits inside it by design), both orders."""
    from aicad.core.part import Port, port_origin

    out = set()
    for node in _nodes(built):
        for j in node.part.joints:
            ends = [port_origin(p) for p in (j.anchor, j.moving) if isinstance(p, Port)]
            if len(ends) != 2:
                continue
            for mine, other in (ends, ends[::-1]):
                if mine.name in getattr(type(mine.owner), "seats_inside", ()):
                    out |= {(id(mine.owner), id(other.owner)), (id(other.owner), id(mine.owner))}
    return out


def _exempt(built, a, b, held) -> bool:
    from aicad.kits.mech.checks import _sits_on

    if (id(a), id(b)) in held or (_toothed(a) and _toothed(b)) or _holds(a, b) or _holds(b, a):
        return True
    if _seal(a) or _seal(b) or _bead(a, b) or _bead(b, a) or _declared(a, b) or _declared(b, a):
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


def _declared(part, other) -> bool:
    """A kit's part that overlaps another by design (`_kit_interferes`): a drawbore's peg in its tenon's offset hole,
    a wedge driven into its kerf (`aicad.kits.wood`); the joint's own check reads it."""
    return any(other is p for p in part.__dict__.get("_kit_interferes", ()))


def _holds(parent, part) -> bool:
    """Whether `part` is below `parent` in the tree."""
    owner = part.owner
    while owner is not None and owner is not parent:
        owner = owner.owner
    return owner is parent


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
