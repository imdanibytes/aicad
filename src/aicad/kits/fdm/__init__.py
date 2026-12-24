"""The FDM kit (E1 spec §5): `fdm.split`, a printed part too large for the bed cut into pieces, each its own printed
part, joined by seams the frame model checks (`holds`). Assign it in an Assembly's `build()`:

    from aicad.kits import fdm

    self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam="lap", screws=M3_FLAT, pitch=30 * mm)

registers `self.base_0`, `self.base_1`, ... (`self.base[i]`, `self.base.pieces`; cut on both axes in one call,
`self.base_0_0`, ... `self.base[i, j]`); a lap's screws and their nuts (or inserts) are in each piece
(`seam_screws_<k>`, `seam_nuts_<k>`), checked by `screw_fits` automatically (`seam_checks`). Each piece keeps the
template's holes that lie on it (given as `xyz(x=..., y=...)`), so the parent names a piece's holes on it:
`self.base[1, 0].x_mount`, the piece `self.base.holding("x_mount")`. `aicad help fdm` (`fdm_text`) explains print
direction, splitting and the across-layer rule.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, replace

from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part
from aicad.core.units import mm, positive, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits import KitJoint
from aicad.core.part_fields import optional

__all__ = ["Seam", "PrintSplit", "fdm_text", "plate_extent", "seam_checks", "split"]

SEAMS = ("lap", "dovetail", "pins")
FASTENERS = ("nut_trap", "insert")
PIN = 3 * mm  # a steel dowel pin's diameter (typical: 3mm dowels are stock)
# a dovetail key (assumed: a 1:4 flank, the woodworker's softwood slope): its neck and tail widths and its length, in
# screw diameters (an M3's key 6mm at the neck, 9mm at the tail, 6mm long)
KEY_NECK, KEY_TAIL, KEY_LENGTH = 2.0, 3.0, 2.0


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source)


@dataclass(frozen=True)
class _Block:
    """One Box or Cylinder instance of a template, as `plate_extent` reads it (mm, the part's own axes): its centre
    (`x`, `y`) and `turn` (deg), half its size (`hx`, `hy`; a cylinder's radius both), from `z0` up to `z1`."""

    name: str
    x: float
    y: float
    turn: float
    hx: float
    hy: float
    round: bool
    z0: float
    z1: float

    def reach(self) -> tuple[float, float]:
        """How far it reaches from its centre along x and y, turned as it is."""
        if self.round:
            return self.hx, self.hx
        c, s = abs(math.cos(math.radians(self.turn))), abs(math.sin(math.radians(self.turn)))
        return c * self.hx + s * self.hy, s * self.hx + c * self.hy

    def covers(self, px: float, py: float) -> bool:
        dx, dy = px - self.x, py - self.y
        if self.round:
            return math.hypot(dx, dy) <= self.hx + 1e-6
        c, s = math.cos(math.radians(self.turn)), math.sin(math.radians(self.turn))
        return abs(c * dx + s * dy) <= self.hx + 1e-6 and abs(-s * dx + c * dy) <= self.hy + 1e-6


def _blocks(part: Part, source) -> list:
    """The `_Block`s of `part` (recorded): each Box and Cylinder it adds, placed on its origin (`.at()`,
    `.at_each()`); one placed on a face is refused, asking for `extent=`."""
    from aicad.core.features import Box, Cylinder

    part.record()
    out = []
    for f in part._features:
        if not isinstance(f, (Box, Cylinder)) or getattr(f, "cut", False):
            continue
        p = f.placement
        if p is not None and p.ref is not None:
            raise _bad(f"fdm.split reads {type(part).__name__}'s size from its Boxes and Cylinders placed with .at(); "
                       f"{f.path} is placed on {p.ref}: give extent=((x0, y0, z0), (x1, y1, z1)) in its own axes",
                       source)
        if isinstance(f, Box):
            hx, hy, h = f.size[0] / 2, f.size[1] / 2, f.size[2]
        else:
            r = f.sketch.dims["r"] if hasattr(f.sketch, "dims") else f.size[0] / 2
            hx, hy, h = r, r, f.depth
        poses = [(0.0, 0.0, 0.0, 0.0)] if p is None else [(pl.offset[0], pl.offset[1], pl.lift, pl.turn)
                                                          for _, pl in p.instances()]
        out += [_Block(f"{type(part).__name__}.{f._name}", x, y, turn, hx, hy, isinstance(f, Cylinder), z, z + h)
                for x, y, z, turn in poses]
    return out


def plate_extent(part: Part, source=None) -> tuple:
    """`(lo, hi)` (x, y, z mm in its own axes) of a part made of `Box`es and `Cylinder`s placed on its origin
    (`.at()`, `.at_each()`), read from its recorded features: the size `fdm.split` cuts. Anything else is
    `bad-feature-args`, asking for `extent=`."""
    blocks = _blocks(part, source)
    if not blocks:
        raise _bad(f"fdm.split found no Box or Cylinder in {type(part).__name__} to read its size from: give "
                   f"extent=((x0, y0, z0), (x1, y1, z1)) in its own axes", source)
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for b in blocks:
        for i, (at, reach) in enumerate(zip((b.x, b.y), b.reach())):
            lo[i], hi[i] = min(lo[i], at - reach), max(hi[i], at + reach)
        lo[2], hi[2] = min(lo[2], b.z0), max(hi[2], b.z1)
    return tuple(lo), tuple(hi)


def _under_seams(part: Part, seams: tuple, lo: tuple, hi: tuple, source) -> None:
    """Refuse an extent read from the template (`plate_extent`) that the material under a seam's screws does not
    fill: something standing on the plate (a standoff) or hanging under it raised it, and the laps and the screws
    would be sized for it; or a screw where the part has no material (a cut running on past the part's outline).
    Read only when the template adds nothing but Boxes and Cylinders (else what is under a screw is not known)."""
    from aicad.core.features import Box, Cylinder

    if any(getattr(f, "cut", None) is False and not isinstance(f, (Box, Cylinder)) for f in part._features):
        return
    blocks, template = _blocks(part, source), type(part).__name__
    for s in seams:
        for p in s.positions:
            x, y = (s.at, p) if s.axis == 0 else (p, s.at)
            under = [b for b in blocks if b.covers(x, y)]
            where = f"the seam at {'xy'[s.axis]}={s.at:g}mm"
            if not under:
                raise _bad(f"fdm.split: {where} has a screw at ({x:g}, {y:g})mm where {template} has no material "
                           f"(none of its Boxes and Cylinders stands there): fdm.split cuts each plane across the "
                           f"whole part, so cut where the part runs whole across the cut", source)
            spans = sorted((b.z0, b.z1) for b in under)
            bottom = top = spans[0][0]
            for start, end in spans:  # how far up from the lowest the material runs unbroken
                if start > top + 1e-6:
                    break
                top = max(top, end)
            if bottom <= lo[2] + 1e-6 and top >= hi[2] - 1e-6:
                continue
            up = [f"{b.name} reaches up to z {hi[2]:g}mm" for b in blocks if b.z1 >= hi[2] - 1e-6] \
                if top < hi[2] - 1e-6 else []
            down = [f"{b.name} reaches down to z {lo[2]:g}mm" for b in blocks if b.z0 <= lo[2] + 1e-6] \
                if bottom > lo[2] + 1e-6 else []
            raised = list(dict.fromkeys(up + down))  # each feature once, not each instance
            extent = f"(({lo[0]:g}, {lo[1]:g}, {bottom:g}), ({hi[0]:g}, {hi[1]:g}, {top:g}))"
            raise _bad(f"fdm.split took {template} as {hi[2] - lo[2]:g}mm thick (z {lo[2]:g} to {hi[2]:g}mm, from its "
                       f"Boxes and Cylinders: {', '.join(raised)}), but {where} has {top - bottom:g}mm of it at its "
                       f"screws (z {bottom:g} to {top:g}mm): its laps and screws would be sized for "
                       f"{hi[2] - lo[2]:g}mm. Give the plate alone, extent={extent} (mm, its own axes)", source)


@dataclass(frozen=True)
class Seam:
    """One seam between two pieces: `index` its cut's (the x cuts first, then the y cuts, in order), its cut `axis`
    (0 x, 1 y) at `at` (mm), the plate's stacking axis z from `z0` to `z1`, its `overlap`, its `kind`, the screws'
    `positions` along the seam (mm) and `screw`, the `fastener` under the lower ply, the `length` of screw that fits;
    a nut trap's `pocket` depth (mm, from the plate's underside), an insert's catalog `insert`, the head's `recess`
    below the upper ply's face (mm; None: hole.clearance's own); `pieces` the keys of the piece before the cut and
    the piece after it, `lower` the key of the one keeping the lower ply. Cut on both axes, a cut is a seam per row
    (or column) of pieces it crosses."""

    index: int
    axis: int
    at: float
    z0: float
    z1: float
    overlap: float
    kind: str
    positions: tuple
    screw: object
    fastener: str
    length: float
    pocket: float | None = None
    insert: object = None
    recess: float | None = None
    pieces: tuple = ()
    lower: str = ""

    @property
    def mid(self) -> float:
        return (self.z0 + self.z1) / 2


@dataclass(eq=False)
class PrintSplit(KitJoint):
    """`fdm.split`'s result (a kit call): its pieces (`self.base[i]`, cut on both axes `self.base[i, j]`;
    `.pieces`, x index first), `seams`, and `holes`, of each piece (by key) the template's holes it keeps
    (`{name: numbers}`, `_holes_on`): `holding` reads it."""

    seams: tuple = ()
    holes: dict = field(default_factory=dict)

    def load_path(self) -> tuple:
        return tuple(self.pieces)

    def holding(self, name: str) -> Part:
        """The one piece holding the template's `Holes` `name` (`self.base.holding("x_mount")`, the piece to name
        its holes on and to give holds_ok() with the parts on it); refused when its holes lie on several pieces (a
        Holes across a seam: each piece keeps its own) or the template has no Holes `name`."""
        split = self.kit.name if self.kit is not None else "split"
        found = [key for key, kept in self.holes.items() if kept.get(name)]
        if len(found) == 1:
            return self.nodes[found[0]]
        if found:
            each = ", ".join(f"self.{split}[{key.replace('_', ', ')}].{name}" for key in found)
            raise _bad(f"{split}.holding({name!r}): the holes of {name} lie on "
                       f"{' and '.join(f'{split}_{key}' for key in found)}: name each piece's, {each}",
                       caller_source())
        names = sorted({h for kept in self.holes.values() for h in kept})
        template = type(self.pieces[0]).__bases__[0].__name__
        raise _bad(f"{split}.holding({name!r}): {template} has no Holes {name!r} (its Holes: "
                   f"{', '.join(names) or 'none'})", caller_source())

    @property
    def pieces(self) -> tuple:
        return tuple(self.nodes.values())

    def __getitem__(self, i):
        if isinstance(i, tuple):
            return self.nodes["_".join(str(k) for k in i)]
        return self.pieces[i]

    def __len__(self) -> int:
        return len(self.nodes)


def _insert_for(screw, ply: float, source):
    """The catalog's heat-set insert for `screw`, refusing a size it has none for, or a lower ply too thin for its
    hole (the insert goes in from the lapped face, its hole blind, a `[fdm] min_wall` floor under it)."""
    from aicad.catalog import Insert
    from aicad.library.catalogue_search import all_items
    from aicad.profile import active_profile

    found = next((i for i in all_items() if isinstance(i, Insert) and abs(i.bolt.d.value - screw.d.value) < 1e-9),
                 None)
    if found is None:
        raise _bad(f"fdm.split fastener='insert': the catalog has no heat-set insert for {screw.name}; use "
                   f"fastener='nut_trap' (the default)", source)
    hole_depth = found.depth.value + 1  # hole.insert's: the insert's depth + 1mm
    floor = active_profile().settings("fdm").min_wall.value
    if hole_depth + floor > ply + 1e-9:
        raise _bad(f"fdm.split fastener='insert': {found.name}'s hole is {hole_depth:g}mm deep, and with a "
                   f"{floor:g}mm floor ([fdm] min_wall) it needs a lower ply {hole_depth + floor:g}mm thick, the "
                   f"plate's half is {ply:g}mm: use fastener='nut_trap' (the default), or a plate at least "
                   f"{2 * (hole_depth + floor):g}mm thick", source)
    return found


def _fastening(screw, thick: float, fastener: str, insert) -> tuple | None:
    """`(length, pocket, recess)`: the stock length through the upper ply into the lower, a nut trap's pocket depth
    (mm, None for an insert) and how far the head sits below the upper ply's face (mm, hole.clearance's `recess`; None
    for its own 0.2mm), deeper to suit a stock length while a `[fdm] min_wall` stays under the seat. A nut trap: the
    screw's tip inside the plate and one pitch past the nut (pulled to the pocket's end), the pocket deepened and the
    head sunk so that the material left over the nut and under the seat are as thick as they can both be (at least a
    `[fdm] min_wall`), the length that leaves most; None when no length does (`split` refuses it, naming the plate
    it needs). An insert: the screw engaging its length less 1mm without bottoming in its hole; the head sunk least,
    then the shortest screw (else the nearest length, which screw_fits then names)."""
    from aicad import hole
    from aicad.hole.checks import stock_lengths
    from aicad.hole import DEFAULT_RECESS
    from aicad.hole.make import NUT_DEPTH
    from aicad.profile import active_profile

    STOCK = stock_lengths(screw)
    wall, ply, recess = active_profile().settings("fdm").min_wall.value, thick / 2, DEFAULT_RECESS.value
    seat = hole.clearance(screw, seat="countersink" if screw.head in ("flat", "oval") else "counterbore").segments[0]
    # where the length starts below the face: a flat head's overall length from its top, a socket head's under it
    start = recess if screw.head in ("flat", "oval") else seat.length.value
    sink = ply - seat.length.value - wall  # how much deeper the head may sit, a min_wall left under its seat
    if fastener == "insert":
        least, most = ply + insert.depth.value - 1, ply + insert.depth.value + 1
        fits = [(max(0.0, least - L - start), L) for L in STOCK]
        fits = [(e, L) for e, L in fits if e <= sink + 1e-9 and L + start + e <= most + 1e-9]
        if fits:
            extra, length = min(fits)
            return float(length), None, round(recess + extra, 6) if extra > 1e-9 else None
        return float(min(STOCK, key=lambda L: max(least - L - start, L + start - most))), None, None
    nut, pitch = screw.nut_h.value, screw.pitch.value
    pocket = nut + NUT_DEPTH.value  # hole.nut_trap's own pocket, the nut pulled to its end
    best = None
    # A worked example, a 10mm plate and M3_FLAT (start 0.2mm, its countersink 1.86mm deep, a 2.9mm pocket over a
    # 2.4mm nut): an M3x8's tip is 8.2mm down, 1.8mm above the underside. To pass the nut by a pitch the nut's far
    # face must sit 0.5mm above the tip, 2.3mm up: `short` 1.8mm more than the pocket's 2.9 less the nut's 2.4. The
    # head sinks `extra` and the pocket deepens by the rest, sharing it so the walls left match: extra 1.42mm (the
    # head 1.62mm down), the pocket 3.28mm, `over` (ply less the pocket) and `under` (ply less the seat) 1.72mm each.
    for length in STOCK:
        tip = length + start  # how far below the face the tip is, the head where hole.clearance puts it
        if tip > thick + 1e-9:
            continue
        short = thick - tip + nut + pitch - pocket  # how much deeper the pocket must go with the head where it is
        extra = min(max(0.0, (pocket + short - seat.length.value) / 2), max(short, 0.0), thick - tip)
        over = ply - pocket - max(0.0, short - extra)  # the material over the nut, and under the seat
        under = ply - seat.length.value - extra
        if min(over, under) >= wall - 1e-9 and (best is None or min(over, under) > best[0] + 1e-9):
            best = (min(over, under), length, ply - over, extra)
    if best is None:
        return None
    _, length, deep, extra = best
    return float(length), round(deep, 6), round(recess + extra, 6) if extra > 1e-9 else None


def _thinnest(screw) -> float:
    """The thinnest plate (in 0.5mm steps) a nut-trap seam's `screw` fits, its tip inside (`_fastening`)."""
    thick = 2.0
    while _fastening(screw, thick, "nut_trap", None) is None:
        thick += 0.5
        if thick > 100:
            return math.inf
    return thick


def _template(part, source) -> None:
    """Refuse what `fdm.split` cannot cut: not a printed part, a piece of another split (review T9-I3: its seams'
    holes and print direction are its split's), a part already assigned (it would stay, overlapping its pieces) or
    already split."""
    if not isinstance(part, Part) or isinstance(part, Assembly):
        raise _bad(f"fdm.split cuts a printed part (BasePlate()), got {value_text(part)}", source)
    if optional(type(part), "fdm_split") is not None:
        raise _bad(f"fdm.split cuts a whole part, not a piece of another fdm.split "
                   f"({part.name or type(part).__name__}): cut both axes in one call, "
                   f"fdm.split(BasePlate(), at=[xyz(x=...), xyz(y=...)])", source)
    if part.__dict__.get("_consumed_by") is not None:
        raise _bad(f"fdm.split: {type(part).__name__}() is already split; make another for a second split", source)
    if part._owner is not None:
        raise _bad(f"fdm.split cuts a part made for it (fdm.split({type(part).__name__}(), ...)), not one already "
                   f"assigned as {part.name}: its pieces replace it", source)


def _room(values: list, lo: float, hi: float, need: float, name: str, why: str, source) -> None:
    """Refuse cuts along one axis whose laps would overlap or run past the part's ends (review T9-I2): `need` (mm)
    each side of each cut, `why` what it is."""
    for v in values:
        for end, toward in ((lo, 1), (hi, -1)):
            if abs(v - end) < need - 1e-9:
                raise _bad(f"fdm.split: the lap at {name}={v:g}mm runs past the part's end at {name}={end:g}mm: cut "
                           f"at {name}={end + toward * need:g}mm or further in, or give a smaller overlap= (a cut "
                           f"needs {need:g}mm each side: {why})", source)
    for a, b in zip(values, values[1:]):
        if b - a < 2 * need - 1e-9:
            raise _bad(f"fdm.split: the cuts at {name}={a:g}mm and {name}={b:g}mm are {b - a:g}mm apart, closer than "
                       f"their laps need ({2 * need:g}mm): cut at {name}={a + 2 * need:g}mm or further, or give a "
                       f"smaller overlap= (a cut needs {need:g}mm each side: {why})", source)


def _without(allow, holes):
    """A piece's scoped `allow` with its targets about `holes` (gone from the piece) left out: None when a side it
    names (`on`, or `with_` when given) is left with none."""
    on = tuple(t for t in allow.on if not _about(t, holes))
    with_ = tuple(t for t in allow.with_ if not _about(t, holes))
    if not on or (allow.with_ and not with_):
        return None
    return replace(allow, on=on, with_=with_)


def _about(value, holes) -> bool:
    """Whether `value` (an allow's `on=`, a port's ref, a feature's input) is `holes`, one of its holes or faces, or
    a port on it."""
    from aicad.core.part import Port

    if isinstance(value, Port):
        value = value.ref
    return value is holes or getattr(value, "node", None) is holes or getattr(value, "feature", None) is holes


def _spots(part: Part, source) -> dict:
    """`{name: ((x, y), ...), reach}` for each `Holes` of the template `part` (recorded): where its holes lie (mm, its
    own axes), read from their `xyz` points, and how far one reaches round its axis (mm: its widest section's
    half). A hole given as (u, v), or an xyz without x or y, is refused: a piece keeps the holes on it (`_piece`),
    and where a (u, v) lies only the kernel knows."""
    from aicad.core.features import Holes
    from aicad.core.xyz import PartPoint

    out = {}
    for f in part._features:
        if not isinstance(f, Holes):
            continue
        spots = [(p.x, p.y) for p in f.at if isinstance(p, PartPoint) and p.x is not None and p.y is not None]
        if f.pattern or len(spots) < len(f.at):
            how = ("drills (u, v) offsets on several faces" if f.pattern else "gives a hole as (u, v)"
                   if any(not isinstance(p, PartPoint) for p in f.at) else "gives an xyz without both x and y")
            raise _bad(f"fdm.split keeps each of the template's holes on the piece it lies on, read from its xyz "
                       f"point: {type(part).__name__}.{f._name} {how}: give at=[xyz(x=..., y=...)] in the part's own "
                       f"axes (one Holes per face)", source)
        if f.spec is None:
            reach = f.r
        else:  # a hex pocket across its corners, a belt clamp's slot along its length
            widest = [s.d.value / math.cos(math.pi / 6) if s.shape == "hex" else s.d.value for s in f.spec.segments]
            reach = max(widest + [f.spec.clamp_length.value if f.spec.clamp_length else 0.0]) / 2
        out[f._name] = (tuple(spots), reach)
    return out


def _slab(key: str, seams: tuple) -> list:
    """Piece `key`'s extent `[[x0, x1], [y0, y1]]` (mm, its laps included, unbounded past the part's ends)."""
    box = [[-math.inf, math.inf], [-math.inf, math.inf]]
    for s in seams:
        if key == s.pieces[0]:
            box[s.axis][1] = min(box[s.axis][1], s.at + s.overlap / 2)
        elif key == s.pieces[1]:
            box[s.axis][0] = max(box[s.axis][0], s.at - s.overlap / 2)
    return box


def _holes_on(part: Part, keys: list, seams: tuple, source) -> dict:
    """`{piece key: {name: numbers}}`: of each of the template's `Holes`, the holes (by their place in `at`) that
    meet the piece, its laps included (`_slab`). Refused: a feature built on holes that some piece has none of."""
    spots = _spots(part, source)
    out = {}
    for key in keys:
        box = _slab(key, seams)
        out[key] = {name: tuple(k for k, (x, y) in enumerate(at) if box[0][0] - r < x < box[0][1] + r
                                and box[1][0] - r < y < box[1][1] + r) for name, (at, r) in spots.items()}
    for name in spots:
        off = [key for key in keys if not out[key][name]]
        if not off:
            continue
        holes = part.__dict__[name]
        for f in part._features:
            if f is not holes and any(_about(ref, holes) for ref in f.inputs()):
                raise _bad(f"fdm.split keeps each of the template's holes on the piece it lies on, and piece {off[0]} "
                           f"has none of {type(part).__name__}.{name}'s, which {f._name} is built on: make {f._name} "
                           f"on holes of its own piece, or in the assembly", source)
    return out


def _positions(lo: float, hi: float, screw, pitch: float, where: str, source) -> tuple:
    """The screws along a seam running from `lo` to `hi` (mm): at least two, 2·d in from its ends, about `pitch`
    apart; refused when two heads would not fit apart."""
    d, head = screw.d.value, screw.head_d.value
    room = (hi - lo) - 4 * d
    if room < head - 1e-9:
        raise _bad(f"fdm.split: the seam {where} runs {hi - lo:g}mm, too short for two {screw.name} 2·d in from its "
                   f"ends with their heads apart ({4 * d + head:g}mm): a smaller screw, cuts further apart, or a "
                   f"wider part", source)
    count = max(2, int(room // pitch) + 1)
    step = room / (count - 1)
    return tuple(round(lo + 2 * d + step * i, 9) for i in range(count))


def split(part, at, *, seam: str = "lap", screws=None, pitch=30 * mm, overlap=None, fastener: str = "nut_trap",
          extent=None, reason: str | None = None) -> PrintSplit:
    """Cut `part` (a printed part too large for the bed) along the planes `at` (`xyz(x=...)`, `xyz(y=...)`, square
    to the part's print direction, on one axis or both) into pieces, each its own printed part, joined by a `seam`:
    "lap" a half-lap `overlap` long (default 3 x the plate's thickness) with a row of `screws` every `pitch` (at least
    two, 2·d from the ends) through the upper ply into nut traps (or `fastener="insert"`: heat-set inserts from the
    lapped face) in the lower, the stock length chosen so its tip stays inside the plate (`_fastening`; a plate too
    thin for any is refused, naming the plate it needs); "pins" the same with a 3mm steel dowel pin's press bore
    between each pair of screws (they locate the pieces; the frame model does not count them); "dovetail" the lap
    with a dovetail key between each pair of screws, from the upper ply's end into a socket `[fits] clearance` wider
    in the next piece's upper half (the keys hold the pieces together across the seam). Each piece keeps one ply on
    all its seams: the lower when its index (cut on both axes, the sum of its two) is even, the upper otherwise,
    printed upside down, so every tongue lies on the bed. Cut on both axes, where two cuts cross the lap across x
    runs on through the crossing for the pieces before the y cut; those after it stop short. Its size comes from the
    part's Boxes and Cylinders (`plate_extent`), else `extent=((x0, y0, z0), (x1, y1, z1))` in its own axes, mm; read
    so, a seam whose screws stand in less than its thickness (a standoff raised it) is refused (`_under_seams`).
    Each piece keeps the part's holes that meet it, its laps included (`_holes_on`): a `Holes` keeps its holes on the
    piece, in their order, and one with none there is not on it (nor its allows and ports), so the parent names a
    piece's holes `self.base[i, j].x_mount` (`self.base.holding("x_mount")` is the piece), and naming them on another
    piece says which holds them. Its holes are given as `xyz(x=..., y=...)` (where a (u, v) lies only the kernel
    knows: refused)."""
    from aicad.catalog import M3_FLAT, Bolt
    from aicad.core.xyz import PartPoint

    source = caller_source()
    _template(part, source)
    if seam not in SEAMS:
        raise _bad(f"fdm.split seam is 'lap', 'dovetail' or 'pins', got {value_text(seam)}", source)
    if fastener not in FASTENERS:
        raise _bad(f"fdm.split fastener is 'nut_trap' or 'insert', got {value_text(fastener)}", source)
    screw = M3_FLAT if screws is None else screws
    if not isinstance(screw, Bolt):
        raise _bad(f"fdm.split screws is a screw like M3_FLAT (a flat head lies flush), got {value_text(screws)}",
                   source)
    pitch = positive(pitch, "fdm.split pitch", source)
    cuts = [at] if isinstance(at, PartPoint) else list(at)
    planes = ([], [])
    for c in cuts:
        given = {k: v for k, v in (("x", c.x), ("y", c.y), ("z", c.z)) if v is not None} if isinstance(c, PartPoint) \
            else {}
        if len(given) != 1 or "z" in given:
            raise _bad(f"fdm.split at takes planes as xyz(x=...) or xyz(y=...) (one coordinate, square to the plate), "
                       f"got {value_text(c)}", source)
        (axis, value), = given.items()
        planes["xy".index(axis)].append(float(value))  # an xyz holds mm
    if not cuts:
        raise _bad("fdm.split at takes one plane or more, at=[xyz(x=0*mm)]", source)
    if extent is None:
        lo, hi = plate_extent(part, source)
    else:
        try:
            lo, hi = (tuple(float(v) for v in extent[0]), tuple(float(v) for v in extent[1]))
        except (TypeError, ValueError, IndexError):
            raise _bad(f"fdm.split extent is ((x0, y0, z0), (x1, y1, z1)) in the part's own axes, mm, got "
                       f"{value_text(extent)}", source) from None
        if len(lo) != 3 or len(hi) != 3 or not all(a < b for a, b in zip(lo, hi)):
            raise _bad(f"fdm.split extent is ((x0, y0, z0), (x1, y1, z1)), each low below its high, got "
                       f"{value_text(extent)}", source)
    for axis, values in enumerate(planes):
        values.sort()
        if not all(lo[axis] < v < hi[axis] for v in values):
            raise _bad(f"fdm.split at {'xy'[axis]}={', '.join(f'{v:g}' for v in values)}mm: each plane must cut the "
                       f"part, which runs {lo[axis]:g} to {hi[axis]:g}mm along {'xy'[axis]}", source)
    thick = hi[2] - lo[2]
    o = 3 * thick if overlap is None else positive(overlap, "fdm.split overlap", source)
    d = screw.d.value
    # each side of a cut, its lap's half and (a dovetail) its key: the side that takes the key alternates
    need = o / 2 + (KEY_LENGTH * d if seam == "dovetail" else 0.0)
    why = f"half the {o:g}mm overlap" + (f" and a dovetail key's {KEY_LENGTH * d:g}mm" if seam == "dovetail" else "")
    for axis, values in enumerate(planes):
        _room(values, lo[axis], hi[axis], need, "xy"[axis], why, source)
    insert = _insert_for(screw, thick / 2, source) if fastener == "insert" else None
    fits = _fastening(screw, thick, fastener, insert)
    if fits is None:
        raise _bad(f"fdm.split: no stock {screw.name} keeps its tip inside a {thick:g}mm plate one pitch past its nut "
                   f"with a [fdm] min_wall over the nut and under the head: a plate at least {_thinnest(screw):g}mm "
                   f"thick, or a smaller screw (screws=)", source)
    length, pocket, recess = fits
    xs, ys = planes
    both = bool(xs and ys)

    def key(i: int, j: int) -> str:
        return f"{i}_{j}" if both else str(i if xs else j)

    def span(values: list, axis: int, n: int) -> tuple:
        """Where row (or column) `n` of the other axis's cuts leaves a seam's screws room: off the crossings."""
        return (lo[axis] if n == 0 else values[n - 1] + o / 2, hi[axis] if n == len(values) else values[n] - o / 2)

    seams = []
    for k, v in enumerate(xs):
        for j in range(len(ys) + 1):
            a, b = span(ys, 1, j)
            where = f"at x={v:g}mm" + (f" (pieces {key(k, j)} and {key(k + 1, j)})" if both else "")
            positions = _positions(a, b, screw, pitch, where, source)
            seams.append(Seam(k, 0, v, lo[2], hi[2], o, seam, positions, screw, fastener, length, pocket, insert,
                              recess, (key(k, j), key(k + 1, j)), key(k, j) if (k + j) % 2 == 0 else key(k + 1, j)))
    for m, v in enumerate(ys):
        for i in range(len(xs) + 1):
            a, b = span(xs, 0, i)
            where = f"at y={v:g}mm" + (f" (pieces {key(i, m)} and {key(i, m + 1)})" if both else "")
            positions = _positions(a, b, screw, pitch, where, source)
            seams.append(Seam(len(xs) + m, 1, v, lo[2], hi[2], o, seam, positions, screw, fastener, length, pocket,
                              insert, recess, (key(i, m), key(i, m + 1)),
                              key(i, m) if (i + m) % 2 == 0 else key(i, m + 1)))
    seams = tuple(seams)
    if extent is None:
        _under_seams(part, seams, lo, hi, source)
    big = 2 * max(h - l for l, h in zip(lo, hi)) + 100
    keys = [key(i, j) for i in range(len(xs) + 1) for j in range(len(ys) + 1)]
    holes = _holes_on(part.record(), keys, seams, source)
    object.__setattr__(part, "_consumed_by", "fdm.split")  # its pieces are assigned; it is not
    pieces = {}
    for i in range(len(xs) + 1):
        for j in range(len(ys) + 1):
            # the crossings on the piece's low-y side: the pieces after a y cut stop short of them
            corners = [(xs[k], ys[j - 1]) for k in (i - 1, i) if j > 0 and 0 <= k < len(xs)]
            pieces[key(i, j)] = _piece(part, key(i, j), (i + j) % 2 == 0, seams, corners, o, big, holes)
    args = {"at": xs or ys, "seam": seam, "pitch": pitch} if not both else \
        {"at": {"x": xs, "y": ys}, "seam": seam, "pitch": pitch}
    return PrintSplit("fdm.split", reason, pieces, source, args, seams=seams, holes=holes)


def _key(s: Seam, centres: list, toward: int) -> list:
    """Each dovetail key's outline (x, y) at the seam `s`, one at each of `centres` along it: its neck on the upper
    ply's end (the overlap's edge toward the lower ply's piece, `toward` -1 or +1 along the cut axis), its tail
    `KEY_LENGTH` x d beyond, counterclockwise."""
    d = s.screw.d.value
    neck, tail, length = KEY_NECK * d / 2, KEY_TAIL * d / 2, KEY_LENGTH * d
    start = s.at + toward * s.overlap / 2
    end = start + toward * length
    out = []
    for c in centres:
        pts = [(start, c - neck), (end, c - tail), (end, c + tail), (start, c + neck)]
        if s.axis == 1:
            pts = [(v, u) for u, v in pts]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
        out.append(pts if area > 0 else pts[::-1])
    return out


def _grown(pts: list, by: float) -> list:
    """A convex counterclockwise outline grown outward by `by` (mm) on every side: each edge moved out along its
    normal, each corner where its two moved edges meet."""
    lines = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        nx, ny = dy / length, -dx / length  # outward, for a counterclockwise outline
        lines.append(((x0 + nx * by, y0 + ny * by), (dx, dy)))
    out = []
    for ((px, py), (ax, ay)), ((qx, qy), (bx, by_)) in zip(lines[-1:] + lines[:-1], lines):
        t = ((qx - px) * by_ - (qy - py) * bx) / (ax * by_ - ay * bx)
        out.append((px + ax * t, py + ay * t))
    return out


def _keep(piece: Part, keep: dict, holders: dict) -> None:
    """Cut `piece`'s own copy of each of its template's `Holes` down to the holes `keep` names (by their place in
    `at`); one with none left goes, with the allows and ports on it, each named in `_fdm_gone` with the pieces that
    hold it (`holders`), for the piece's `__getattr__`."""
    gone = {}
    for name, numbers in keep.items():
        holes = piece.__dict__.get(name)
        if holes is None:  # a template whose build() made it only as the whole part
            continue
        if numbers:
            holes.at = [holes.at[k] for k in numbers]
            continue
        piece._features.remove(holes)
        del piece.__dict__[name]
        piece._scoped_allows[:] = [kept for a in piece._scoped_allows if (kept := _without(a, holes))]
        for port in [p for p, v in piece._ports.items() if _about(v, holes)]:
            del piece._ports[port]
            gone[port] = holders[name]
        gone[name] = holders[name]
    object.__setattr__(piece, "_fdm_gone", gone)


def _piece(part: Part, name: str, lower: bool, seams: tuple, corners: list, o: float, big: float,
           holes: dict) -> Part:
    """Piece `name`: `part`'s class made again, cut to its slab between its seams, its laps (the lower plies when
    `lower`, else the upper, printed upside down) and seam holes; at each of `corners` (x, y), a crossing of two cuts
    whose lap it stops short of, cut away through. Of the template's holes it keeps those `holes[name]` names (the
    ones on it, `_holes_on`); naming one that is not says which pieces hold it."""
    from aicad import hole
    from aicad.core.datums import Datum
    from aicad.core.features import Extrude, Holes
    from aicad.core.sketch import Sketch
    from aicad.core.xyz import xyz
    from aicad.errors import UnknownRoleError
    from aicad.profile import active_profile

    base = type(part)
    # each seam of the piece and the side it lies on: +1 the piece is before the cut, -1 after it
    mine = [(s, 1 if s.pieces[0] == name else -1) for s in seams if name in s.pieces]
    holders = {h: tuple(k for k, kept in holes.items() if kept[h]) for h in holes[name]}

    def build(self):
        base.build(self)
        _keep(self, holes[name], holders)  # before the seams' own holes
        for s, side in mine:
            k, o = s.index, s.overlap
            n = ("+x", "-x") if s.axis == 0 else ("+y", "-y")
            def at(along, z):
                return (along * mm, 0 * mm, z * mm) if s.axis == 0 else (0 * mm, along * mm, z * mm)
            # beyond the overlap's far edge: gone
            edge = s.at + side * o / 2
            frame = Datum.frame(at=at(edge, s.mid), normal=n[1] if side > 0 else n[0])
            setattr(self, f"seam_edge_{k}", frame)
            setattr(self, f"seam_cut_{k}", Extrude(Sketch.rect(big * mm, big * mm).on(frame), big * mm, cut=True))
            # the other ply over the overlap: gone
            top = s.z1 + 1 if lower else s.mid
            bottom = s.mid if lower else s.z0 - 1
            start = Datum.frame(at=at(s.at - o / 2, (top + bottom) / 2), normal=n[1])
            setattr(self, f"seam_lap_frame_{k}", start)
            setattr(self, f"seam_lap_{k}", Extrude(Sketch.rect(big * mm, (top - bottom) * mm).on(start), o * mm,
                                                   cut=True))
            points = [xyz(x=s.at * mm, y=p * mm) if s.axis == 0 else xyz(x=p * mm, y=s.at * mm) for p in s.positions]
            between = [(a + b) / 2 for a, b in zip(s.positions, s.positions[1:])]
            if s.kind == "pins":  # a dowel's press bore between each pair of screws, through this piece's ply
                pins = [xyz(x=s.at * mm, y=p * mm) if s.axis == 0 else xyz(x=p * mm, y=s.at * mm) for p in between]
                face = Datum.frame(at=(0 * mm, 0 * mm, (s.z0 if lower else s.z1) * mm), normal="-z" if lower else "+z")
                setattr(self, f"seam_pin_face_{k}", face)
                setattr(self, f"seam_pins_{k}", Holes(hole.bore(PIN, fit="press"), at=pins).through(face))
            if s.kind == "dovetail":  # a key from the upper ply's end into the next piece's upper ply
                toward = side if not lower else -side  # from the upper ply's piece toward the lower ply's
                key = _key(s, between, toward)
                if lower:  # its socket, from above the top down to the plies' joint, [fits] clearance wider
                    play = active_profile().fits["clearance"].value / 2
                    face = Datum.frame(at=(0 * mm, 0 * mm, (s.z1 + 1) * mm), normal="+z")
                    key, depth = [_grown(outline, play) for outline in key], s.z1 + 1 - s.mid + play
                else:  # the key, on the upper ply's underside, up through it
                    face = Datum.frame(at=(0 * mm, 0 * mm, s.mid * mm), normal="+z")
                    depth = s.z1 - s.mid
                setattr(self, f"seam_key_face_{k}", face)
                for j, outline in enumerate(key):
                    sketch = Sketch.polygon(points=[(u * mm, v * mm) for u, v in outline]).on(face)
                    setattr(self, f"seam_key_{k}_{j}", Extrude(sketch, depth * mm, cut=lower))
            if lower and s.fastener == "insert":  # the insert from the lapped face, the screw pulling it home
                face = Datum.frame(at=(0 * mm, 0 * mm, s.mid * mm), normal="+z")
                setattr(self, f"seam_lapped_{k}", face)
                setattr(self, f"seam_nuts_{k}", Holes(hole.insert(s.insert), at=points).through(face))
            elif lower:  # the nut trap from below, deep enough that the screw reaches one pitch past its nut
                face = Datum.frame(at=(0 * mm, 0 * mm, s.z0 * mm), normal="-z")
                setattr(self, f"seam_under_{k}", face)
                setattr(self, f"seam_nuts_{k}", Holes(hole.nut_trap(s.screw, depth=s.pocket * mm), at=points)
                        .through(face))
            else:
                face = Datum.frame(at=(0 * mm, 0 * mm, s.z1 * mm), normal="+z")
                setattr(self, f"seam_over_{k}", face)
                seat = "countersink" if s.screw.head in ("flat", "oval") else "counterbore"
                sunk = None if s.recess is None else s.recess * mm
                screws = Holes(hole.clearance(s.screw, seat=seat, recess=sunk), at=points).through(face)
                setattr(self, f"seam_screws_{k}", screws)
                if seat == "counterbore":  # upside down, each counterbore's floor prints over its bore
                    spec = screws.spec
                    across = spec.segments[0].d.value
                    self.allow("potential-overhang", on=screws, reason=(
                        f"each counterbore's floor, printed upside down: a {across:g}mm bridge round its "
                        f"{spec.segments[-1].d.value:g}mm bore, under the typical 10mm (a flat head's "
                        f"countersink prints as a cone instead)"))
        for c, (x, y) in enumerate(corners):  # a crossing it stops short of: cut through
            frame = Datum.frame(at=((x - o / 2) * mm, y * mm, mine[0][0].mid * mm), normal="-x")
            setattr(self, f"seam_crossing_frame_{c}", frame)
            setattr(self, f"seam_crossing_{c}", Extrude(Sketch.rect(o * mm, big * mm).on(frame), o * mm, cut=True))

    def __getattr__(self, attr):
        if not attr.startswith("_"):
            self.record()
            where = self.__dict__.get("_fdm_gone", {}).get(attr)
            if where is not None and attr not in self.__dict__:
                own = self.__dict__.get("_name") or ""
                split = own[:-len(name)] if own.endswith(f"_{name}") else ""
                named = ", ".join(f"self.{split[:-1]}[{k.replace('_', ', ')}].{attr}" for k in where) if split else ""
                raise UnknownRoleError(f"{self.path} has no '{attr}': fdm.split keeps each hole on the piece it lies "
                                       f"on, and {attr}'s holes lie on {', '.join(split + k for k in where)}"
                                       + (f": {named}" if named else ""), source=caller_source())
        return base.__getattr__(self, attr)

    attrs = {"build": build, "__getattr__": __getattr__, "__doc__": f"{base.__name__}, piece {name} of an fdm.split",
             "__module__": base.__module__,
             # its seams as public plain data (class state), so the build cache keys a piece by them: two splits of
             # one template make pieces of one class name, from the template's module, whatever their seams; a
             # piece's class having it marks a piece (not split again)
             "fdm_split": (name, tuple(s for s, _ in mine), tuple(corners))}
    if not lower:
        attrs["print_direction"] = (0, 0, -1)
    cls = type(f"{base.__name__}Piece{name}", (base,), attrs)
    piece = cls(**part.params())
    if part.__dict__.get("_placement") is not None:  # where the template was placed, the piece is
        object.__setattr__(piece, "_placement", part.__dict__["_placement"])
        object.__setattr__(piece, "_placed_by", part.__dict__.get("_placed_by"))
    return piece


def seam_checks(part) -> list:
    """The `screw_fits` of each seam of each `fdm.split` an Assembly's build() assigned (`Kit(part_checks=)`: `kernel.measure` appends them
    to its own checks(), as a Holes' spec checks are): the upper ply's screws into the lower ply's nuts or inserts,
    sourced at the split's line."""
    from aicad.hole.screw_fits import ScrewFits
    from aicad.core.units import mm as _mm

    out = []
    for name, value in list(vars(part).items()):
        if not isinstance(value, PrintSplit):
            continue
        both = any("_" in key for key in value.nodes)
        for s in value.seams:
            upper = next(key for key in s.pieces if key != s.lower)
            through = getattr(value.nodes[upper], f"seam_screws_{s.index}")
            into = getattr(value.nodes[s.lower], f"seam_nuts_{s.index}")
            pair = f" ({name}_{s.pieces[0]}–{name}_{s.pieces[1]})" if both else ""
            out.append(ScrewFits(s.screw, s.length * _mm, through, into,
                                 name=f"{name} seam {s.index}{pair}: screw_fits", source=value.source))
    return out


def fdm_text() -> str:
    """`aicad help fdm` (MCP aicad://reference/fdm): print direction, splitting a part larger than the bed and its
    seams, and the across-layer rule."""
    return "\n".join([
        "FDM printing in aicad: the print direction, splitting a part larger than the bed, and the across-layer rule.",
        "",
        "Print direction",
        "  [fdm] print_direction (the profile) or a part's own print_direction = (0, 0, 1) says which way its layers",
        "  stack; max_overhang, the bed-face lints and holds_ok() read it. A part printed upside down: (0, 0, -1).",
        "",
        "The across-layer rule",
        "  A printed part is weak across its layers: 0.3 to 0.55 of its in-plane strength in bond tests; aicad takes",
        "  0.5, or the datasheet's Z share when lower (0.3 for ABS/ASA printed without an enclosure). A tab or lug that",
        "  bends across its layers is the classic printed failure: orient the print so loads run in the layers.",
        "  holds_ok() checks each member and tab along or across its part's print direction (aicad help structure).",
        "",
        "Splitting a part larger than the bed: fdm.split",
        "  from aicad.kits import fdm  (a kit: not in from aicad import ...)",
        "  self.base = fdm.split(BasePlate(), at=[xyz(x=0*mm)], seam=\"lap\", screws=M3_FLAT, pitch=30*mm)",
        "  cuts a flat printed part (exceeds-build-volume names it) along planes square to x or y into pieces",
        "  self.base_0, self.base_1, ... (self.base[i], .pieces, .seams), each its own printed part, placed where the",
        "  part was. Too large both ways, cut both axes in one call: at=[xyz(x=0*mm), xyz(y=0*mm)] makes",
        "  self.base_0_0, self.base_0_1, self.base_1_0, self.base_1_1 (self.base[i, j], x index first); a piece is",
        "  not split again (refused). Where two cuts cross, the lap across x runs on through the crossing for the",
        "  pieces before the y cut, and those after it stop short. Its size, the plate's thickness too, comes from its",
        "  Boxes and Cylinders placed with .at(): everything on the plate counts (a standoff, a boss), so a seam whose",
        "  screws stand in less, or in none, is refused, naming the extent= of the plate alone; a part made of other",
        "  features gives extent=((x0, y0, z0), (x1, y1, z1)) in its own axes, mm. Each cut needs half its overlap on",
        "  each side (and a dovetail key's 2·d): cuts closer together, or nearer the part's end, are refused naming",
        "  the nearest plane that fits.",
        "  Each piece keeps the part's holes that lie on it (laps included): give them as xyz(x=..., y=...) points",
        "  (a (u, v) offset is refused), and name a piece's holes on the piece holding them, self.base[1, 0].x_mount;",
        "  self.base.holding(\"x_mount\") is that piece (refused when they lie on several). A Holes with no hole on",
        "  a piece is not on it (its allows and ports go with it), and naming it there says which piece holds it.",
        "  Keep holes clear of the laps, or both pieces get them.",
        "  seam=\"lap\": a half-lap overlap= long (default 3 x the thickness) with one row of screws along its middle",
        "    (at least two, 2·d in from the ends, about pitch apart) through a countersink (a flat head, M3_FLAT, the",
        "    default) or a counterbore (a socket head: printed upside down, each counterbore's floor is a short",
        "    bridge round its bore, allowed on the seam's screws alone) in the upper ply into nut traps from below.",
        "    fastener=\"insert\": the catalog's heat-set insert for the screw, set from the lapped face; its hole (the",
        "    insert's depth + 1mm) and a [fdm] min_wall floor must fit in half the plate (an M3's: a plate 15mm thick",
        "    or more), else it is refused. The lap's shoulders meet with no play: trim a tight print to fit.",
        "  seam=\"pins\": the lap and a 3mm steel dowel pin's press bore between each pair of screws (they locate; the",
        "    frame model does not count them).",
        "  seam=\"dovetail\": the lap and a dovetail key between each pair of screws, standing 2·d out of the upper",
        "    ply's end into a socket in the next piece's upper half ([fits] clearance wider; 1:4 flanks, assumed),",
        "    printed, glued and screwed. The keys lengthen the odd pieces by 2·d: leave room on the bed.",
        "  Each piece keeps one ply on all its seams: the lower when its index (both axes: i + j) is even, else the",
        "  upper, printed upside down (print_direction (0, 0, -1)), so every tongue lies on the bed. A piece is the",
        "  part's class with that print_direction, so the part's build() can allow what only those pieces need",
        "  (a blind hole's floor, a bridge there) under if self.print_direction == (0, 0, -1). The kit chooses",
        "  the screws' stock length: its tip inside the plate, one pitch past its nut, the nut's pocket deepened and",
        "  the head sunk (hole.clearance recess=) to leave equal walls over the nut and under the seat, the length",
        "  leaving most (a 10mm plate: an M3_FLAT x8, 1.72mm each). A plate too thin for any length to keep a",
        "  [fdm] min_wall there is refused, naming the plate it needs (M3_FLAT and M3: 8.5mm). Each seam's",
        "  screw_fits is checked automatically ('<name> seam <k>: screw_fits').",
        "  What one piece alone carries: in build(), type(self).fdm_split is (the piece's key, its seams, its",
        "  crossings) on a piece, and the part itself has none. piece = getattr(type(self), \"fdm_split\", None),",
        "  then if piece and piece[0] == \"1_0\": adds a controller's standoffs to that piece only; the size is read",
        "  from the part itself, so it stays the plate's.",
        "",
        "Seams carry load",
        "  holds_ok() takes each seam as a joint: its screws' pull-out, head bearing and slip or shank bearing (aicad help",
        "  structure) and the shoulders' bearing. Its lap's moment, in the pinned bound (the plies free to hinge about",
        "  the screws' row), is the couple across its plies: the moment over the plies' spacing (about half the",
        "  thickness: a 10mm plate's lap turns 12N·m into about 2.4kN across three M3), in the plane of the plies,",
        "  on the screws; in the rigid bound the lap grips its plies and the moment pries the screws instead. Each",
        "  ply is half the plate: a quarter of its bending strength, an eighth of its stiffness: a lap's plies or",
        "  its screws give first (holds names both: the plies as members, the screws as the seam's joint). No seam",
        "  test data exists: its capacity is the screws' and the bearing's only (labelled so). A seam is where a",
        "  split base's load path breaks: split it away from the belt loop's highest moment, or bridge it with ribs.",
    ])

from aicad.kits.fdm.fdm_process import PROCESSES  # noqa: E402 (its processes, declared beside it)
from aicad.kits.fdm.fdm_settings import SETTINGS  # noqa: E402 (its settings, declared beside it)
from aicad.kits.fdm import fdm_materials  # noqa: E402 (its materials, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/fdm.kit`
KIT = register(Kit(
    name="fdm", module=__name__,
    summary="printing: fdm.split, a part larger than the bed cut into printed pieces joined by seams",
    processes=PROCESSES, settings=SETTINGS, part_checks=("aicad.kits.fdm:seam_checks",),
    # its printing data (`fdm_materials`): the properties along and across the layers, the `printed` model, and the
    # coupons' values for the core's plastics under fdm
    properties=fdm_materials.PROPERTIES, models=fdm_materials.MODELS, material_values=fdm_materials.MATERIAL_VALUES))
