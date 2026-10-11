"""The FDM kit (E1 spec §5): `fdm.split`, a printed part too large for the bed cut into pieces, each its own printed
part, joined by seams the frame model checks (`holds`). Assign it in an Assembly's `build()`:

    self.base = fdm.split(BasePlate(), at=[xyz(x=0 * mm)], seam="lap", screws=M3_FLAT, pitch=30 * mm)

registers `self.base_0`, `self.base_1`, ... (`self.base[i]`, `self.base.pieces`); a lap's screws and their nuts (or
inserts) are in each piece (`seam_screws_<k>`, `seam_nuts_<k>`), checked by `screw_fits` automatically
(`seam_checks`). `aicad help fdm` (`fdm_text`) explains print direction, splitting and the across-layer rule.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part
from aicad.core.units import mm, require, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint

__all__ = ["Seam", "Split", "fdm_text", "plate_extent", "seam_checks", "split"]

SEAMS = ("lap", "dovetail", "pins")
FASTENERS = ("nut_trap", "insert")
PIN = 3 * mm  # a steel dowel pin's diameter (typical: 3mm dowels are stock)
# a dovetail key (assumed: a 1:4 flank, the woodworker's softwood slope): its neck and tail widths and its length, in
# screw diameters (an M3's key 6mm at the neck, 9mm at the tail, 6mm long)
KEY_NECK, KEY_TAIL, KEY_LENGTH = 2.0, 3.0, 2.0


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source)


def plate_extent(part: Part, source=None) -> tuple:
    """`(lo, hi)` (x, y, z mm in its own axes) of a part made of `Box`es and `Cylinder`s placed on its origin
    (`.at()`, `.at_each()`), read from its recorded features: the size `fdm.split` cuts. Anything else is
    `bad-feature-args`, asking for `extent=`."""
    from aicad.core.features import Box, Cylinder

    part.record()
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    found = False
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
        for x, y, z, turn in poses:
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            for dx in (-hx, hx):
                for dy in (-hy, hy):
                    px, py = x + c * dx - s * dy, y + s * dx + c * dy
                    for i, v in enumerate((px, py)):
                        lo[i], hi[i] = min(lo[i], v), max(hi[i], v)
            lo[2], hi[2] = min(lo[2], z), max(hi[2], z + h)
            found = True
    if not found:
        raise _bad(f"fdm.split found no Box or Cylinder in {type(part).__name__} to read its size from: give "
                   f"extent=((x0, y0, z0), (x1, y1, z1)) in its own axes", source)
    return tuple(lo), tuple(hi)


@dataclass(frozen=True)
class Seam:
    """One seam: `index`, its cut `axis` (0 x, 1 y) at `at` (mm), the plate's stacking axis z from `z0` to `z1`, its
    `overlap`, its `kind`, the screws' `positions` along the seam (mm) and `screw`, the `fastener` under the lower
    ply, the `length` of screw that fits; a nut trap's `pocket` depth (mm, from the plate's underside), an insert's
    catalog `insert`, the head's `recess` below the upper ply's face (mm; None: hole.clearance's own)."""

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

    @property
    def mid(self) -> float:
        return (self.z0 + self.z1) / 2


@dataclass(eq=False)
class Split(KitJoint):
    """`fdm.split`'s result (a kit call): its pieces (`self.base[i]`, `.pieces`) and `seams`."""

    seams: tuple = ()

    @property
    def pieces(self) -> tuple:
        return tuple(self.nodes[str(i)] for i in range(len(self.nodes)))

    def __getitem__(self, i: int):
        return self.pieces[i]

    def __len__(self) -> int:
        return len(self.nodes)


def _insert_for(screw, ply: float, source):
    """The catalog's heat-set insert for `screw`, refusing a size it has none for, or a lower ply too thin for its
    hole (the insert goes in from the lapped face, its hole blind, a `[fdm] min_wall` floor under it)."""
    from aicad.catalog import Insert, all_items
    from aicad.profile import active_profile

    found = next((i for i in all_items() if isinstance(i, Insert) and abs(i.bolt.d.value - screw.d.value) < 1e-9),
                 None)
    if found is None:
        raise _bad(f"fdm.split fastener='insert': the catalog has no heat-set insert for {screw.name}; use "
                   f"fastener='nut_trap' (the default)", source)
    hole_depth = found.depth.value + 1  # hole.insert's: the insert's depth + 1mm
    floor = active_profile().min_wall.value
    if hole_depth + floor > ply + 1e-9:
        raise _bad(f"fdm.split fastener='insert': {found.name}'s hole is {hole_depth:g}mm deep, and with a "
                   f"{floor:g}mm floor ([fdm] min_wall) it needs a lower ply {hole_depth + floor:g}mm thick, the "
                   f"plate's half is {ply:g}mm: use fastener='nut_trap' (the default), or a plate at least "
                   f"{2 * (hole_depth + floor):g}mm thick", source)
    return found


def _fastening(screw, thick: float, fastener: str, insert) -> tuple:
    """`(length, pocket, recess)`: the stock length through the upper ply into the lower, a nut trap's pocket depth
    (mm, None for an insert) and how far the head sits below the upper ply's face (mm, hole.clearance's `recess`; None
    for its own 0.2mm), deeper to suit a stock length while a `[fdm] min_wall` stays under the seat. A nut trap: the
    screw's tip inside the plate and one pitch past the nut (pulled to the pocket's end), the pocket deepened and the
    head sunk so that the material left over the nut and under the seat are as thick as they can both be (at least a
    `[fdm] min_wall`), the length that leaves most. When none does, the shortest that reaches one pitch past the nut
    in hole.nut_trap's own pocket (its tip then stands out of the underside). An insert: the screw engaging its
    length less 1mm without bottoming in its hole; the head sunk least, then the shortest screw (else the nearest
    length, which screw_fits then names)."""
    from aicad import hole
    from aicad.hole.checks import STOCK_MM
    from aicad.hole.make import DEFAULT_RECESS, NUT_DEPTH
    from aicad.profile import active_profile

    wall, ply, recess = active_profile().min_wall.value, thick / 2, DEFAULT_RECESS.value
    seat = hole.clearance(screw, seat="countersink" if screw.head == "flat" else "counterbore").segments[0]
    # where the length starts below the face: a flat head's overall length from its top, a socket head's under it
    start = recess if screw.head == "flat" else seat.length.value
    sink = ply - seat.length.value - wall  # how much deeper the head may sit, a min_wall left under its seat
    if fastener == "insert":
        least, most = ply + insert.depth.value - 1, ply + insert.depth.value + 1
        fits = [(max(0.0, least - L - start), L) for L in STOCK_MM]
        fits = [(e, L) for e, L in fits if e <= sink + 1e-9 and L + start + e <= most + 1e-9]
        if fits:
            extra, length = min(fits)
            return float(length), None, (recess + extra) if extra > 1e-9 else None
        return float(min(STOCK_MM, key=lambda L: max(least - L - start, L + start - most))), None, None
    nut, pitch = screw.nut_h.value, screw.pitch.value
    pocket = nut + NUT_DEPTH.value
    best = None
    for length in STOCK_MM:
        tip = length + start
        if tip > thick + 1e-9:
            continue
        short = thick - tip + nut + pitch - pocket  # how much deeper the pocket must go with the head where it is
        extra = min(max(0.0, (pocket + short - seat.length.value) / 2), max(short, 0.0), thick - tip)
        over = ply - pocket - max(0.0, short - extra)  # the material over the nut, and under the seat
        under = ply - seat.length.value - extra
        if min(over, under) >= wall - 1e-9 and (best is None or min(over, under) > best[0] + 1e-9):
            best = (min(over, under), length, ply - over, extra)
    if best is not None:
        _, length, deep, extra = best
        return float(length), deep, (recess + extra) if extra > 1e-9 else None
    need = thick - (pocket - nut) + pitch
    return float(next((L for L in STOCK_MM if L + start >= need - 1e-9), STOCK_MM[-1])), pocket, None


def split(part, at, *, seam: str = "lap", screws=None, pitch=30 * mm, overlap=None, fastener: str = "nut_trap",
          extent=None, reason: str | None = None) -> Split:
    """Cut `part` (a printed part too large for the bed) along the planes `at` (`xyz(x=...)`, all on one axis, x or
    y, square to the part's print direction) into pieces, each its own printed part, joined by a `seam`: "lap" a
    half-lap `overlap` long (default 3 x the plate's thickness) with a row of `screws` every `pitch` (at least two,
    2·d from the ends) through the upper ply into nut traps (or `fastener="insert"`: heat-set inserts from the lapped
    face) in the lower, the stock length chosen so its tip stays inside the plate (`_fastening`); "pins" the same
    with a 3mm steel dowel pin's press bore between each pair of screws (they locate the pieces; the frame model does
    not count them); "dovetail" the lap with a dovetail key between each pair of screws, from the upper ply's end
    into a socket `[fits] clearance` wider in the next piece's upper half (the keys hold the pieces together across
    the seam). Even pieces keep their seams' lower
    plies, odd ones the upper and print upside down, so every tongue lies on the bed. Its size comes from the part's
    Boxes and Cylinders (`plate_extent`), else `extent=((x0, y0, z0), (x1, y1, z1))` in its own axes, mm."""
    from aicad.catalog import M3_FLAT, Bolt
    from aicad.core.xyz import PartPoint

    source = caller_source()
    if not isinstance(part, Part) or isinstance(part, Assembly):
        raise _bad(f"fdm.split cuts a printed part (BasePlate()), got {value_text(part)}", source)
    if seam not in SEAMS:
        raise _bad(f"fdm.split seam is 'lap', 'dovetail' or 'pins', got {value_text(seam)}", source)
    if fastener not in FASTENERS:
        raise _bad(f"fdm.split fastener is 'nut_trap' or 'insert', got {value_text(fastener)}", source)
    screw = M3_FLAT if screws is None else screws
    if not isinstance(screw, Bolt):
        raise _bad(f"fdm.split screws is a screw like M3_FLAT (a flat head lies flush), got {value_text(screws)}",
                   source)
    pitch = require(pitch, "length", "fdm.split pitch", source).value
    cuts = [at] if isinstance(at, PartPoint) else list(at)
    axes, values = set(), []
    for c in cuts:
        given = {k: v for k, v in (("x", c.x), ("y", c.y), ("z", c.z)) if v is not None} if isinstance(c, PartPoint) \
            else {}
        if len(given) != 1 or "z" in given:
            raise _bad(f"fdm.split at takes planes as xyz(x=...) or xyz(y=...) (one coordinate, square to the plate), "
                       f"got {value_text(c)}", source)
        (axis, value), = given.items()
        axes.add(axis)
        values.append(float(value))  # an xyz holds mm
    if len(axes) != 1:
        raise _bad("fdm.split cuts along one axis per call (xyz(x=...)s or xyz(y=...)s): split a piece again for the "
                   "other", source)
    axis = 0 if axes == {"x"} else 1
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
    values.sort()
    if not all(lo[axis] < v < hi[axis] for v in values):
        raise _bad(f"fdm.split at {'xy'[axis]}={', '.join(f'{v:g}' for v in values)}mm: each plane must cut the part, "
                   f"which runs {lo[axis]:g} to {hi[axis]:g}mm along {'xy'[axis]}", source)
    thick = hi[2] - lo[2]
    o = 3 * thick if overlap is None else require(overlap, "length", "fdm.split overlap", source).value
    d = screw.d.value
    a0, a1 = lo[1 - axis], hi[1 - axis]
    room = (a1 - a0) - 4 * d
    count = max(2, int(room // pitch) + 1)
    step = room / (count - 1)
    positions = tuple(a0 + 2 * d + step * i for i in range(count))
    insert = _insert_for(screw, thick / 2, source) if fastener == "insert" else None
    length, pocket, recess = _fastening(screw, thick, fastener, insert)
    seams = tuple(Seam(k, axis, v, lo[2], hi[2], o, seam, positions, screw, fastener, length, pocket, insert, recess)
                  for k, v in enumerate(values))
    big = 2 * max(h - l for l, h in zip(lo, hi)) + 100
    object.__setattr__(part, "_consumed_by", "fdm.split")  # its pieces are assigned; it is not
    pieces = {}
    for i in range(len(values) + 1):
        pieces[str(i)] = _piece(part, i, seams, big, source)
    return Split("fdm.split", reason, pieces, source, {"at": values, "seam": seam, "pitch": pitch}, seams=seams)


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


def _piece(part: Part, i: int, seams: tuple, big: float, source) -> Part:
    """Piece `i`: `part`'s class made again, cut to its slab between seams i-1 and i, its laps and seam holes."""
    from aicad import hole
    from aicad.core.datums import Datum
    from aicad.core.features import Extrude, Holes
    from aicad.core.sketch import Sketch
    from aicad.core.xyz import xyz
    from aicad.profile import active_profile

    base = type(part)
    lower = i % 2 == 0  # even pieces keep the lower plies, odd the upper (and print upside down)
    mine = [(s, -1) for s in seams if s.index == i - 1] + [(s, +1) for s in seams if s.index == i]

    def build(self):
        base.build(self)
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
                seat = "countersink" if s.screw.head == "flat" else "counterbore"
                sunk = None if s.recess is None else s.recess * mm
                setattr(self, f"seam_screws_{k}", Holes(hole.clearance(s.screw, seat=seat, recess=sunk), at=points)
                        .through(face))

    attrs = {"build": build, "__doc__": f"{base.__name__}, piece {i} of an fdm.split", "__module__": base.__module__,
             "_split": (i, tuple(s for s, _ in mine)),
             # the same as public plain data, so the build cache keys a piece by its seams (class state): two splits
             # of one template make pieces of one class name, from the template's module, whatever their seams
             "fdm_split": (i, tuple(s for s, _ in mine))}
    if not lower:
        attrs["print_direction"] = (0, 0, -1)
    cls = type(f"{base.__name__}Piece{i}", (base,), attrs)
    piece = cls(**part.params())
    if part.__dict__.get("_placement") is not None:  # where the template was placed, the piece is
        object.__setattr__(piece, "_placement", part.__dict__["_placement"])
        object.__setattr__(piece, "_placed_by", part.__dict__.get("_placed_by"))
    return piece


def seam_checks(part) -> list:
    """The `screw_fits` of each seam of each `fdm.split` an Assembly's build() assigned (`kernel.measure` appends them
    to its own checks(), as a Holes' spec checks are): the upper ply's screws into the lower ply's nuts or inserts,
    sourced at the split's line."""
    from aicad.checks import ScrewFits
    from aicad.core.units import mm as _mm

    out = []
    for name, value in list(vars(part).items()):
        if not isinstance(value, Split):
            continue
        pieces = value.pieces
        for s in value.seams:
            lower, upper = (pieces[s.index], pieces[s.index + 1]) if s.index % 2 == 0 else \
                (pieces[s.index + 1], pieces[s.index])
            through = getattr(upper, f"seam_screws_{s.index}")
            into = getattr(lower, f"seam_nuts_{s.index}")
            out.append(ScrewFits(s.screw, s.length * _mm, through, into, name=f"{name} seam {s.index}: screw_fits",
                                 source=value.source))
    return out


def fdm_text() -> str:
    """`aicad help fdm` (MCP aicad://reference/fdm): print direction, splitting a part larger than the bed and its
    seams, and the across-layer rule."""
    return "\n".join([
        "FDM printing in aicad: the print direction, splitting a part larger than the bed, and the across-layer rule.",
        "",
        "Print direction",
        "  [fdm] print_direction (the profile) or a part's own print_direction = (0, 0, 1) says which way its layers",
        "  stack; max_overhang, the bed-face lints and holds() read it. A part printed upside down: (0, 0, -1).",
        "",
        "The across-layer rule",
        "  A printed part is weak across its layers: 0.3 to 0.55 of its in-plane strength in bond tests; aicad takes",
        "  0.5, or the datasheet's Z share when lower (0.3 for ABS/ASA printed without an enclosure). A tab or lug that",
        "  bends across its layers is the classic printed failure: orient the print so loads run in the layers.",
        "  holds() checks each member and tab along or across its part's print direction (aicad help structure).",
        "",
        "Splitting a part larger than the bed: fdm.split",
        "  self.base = fdm.split(BasePlate(), at=[xyz(x=0*mm)], seam=\"lap\", screws=M3_FLAT, pitch=30*mm)",
        "  cuts a flat printed part (exceeds-build-volume names it) along planes square to x or y (one axis per call:",
        "  split a piece again for the other) into pieces self.base_0, self.base_1, ... (self.base[i], .pieces,",
        "  .seams), each its own printed part, placed where the part was. Its size comes from its Boxes and Cylinders",
        "  placed with .at(); else give extent=((x0, y0, z0), (x1, y1, z1)) in its own axes, mm.",
        "  seam=\"lap\": a half-lap overlap= long (default 3 x the thickness) with one row of screws along its middle",
        "    (at least two, 2·d in from the ends, about pitch apart) through a countersink (a flat head, M3_FLAT, the",
        "    default) or a counterbore (a socket head: its seat prints as a bridge, the odd piece being upside down) in",
        "    the upper ply into nut traps from below. fastener=\"insert\": the catalog's heat-set insert for the screw,",
        "    set from the lapped face; its hole (the insert's depth + 1mm) and a [fdm] min_wall floor must fit in half",
        "    the plate (an M3's: a plate 15mm thick or more), else it is refused.",
        "  seam=\"pins\": the lap and a 3mm steel dowel pin's press bore between each pair of screws (they locate; the",
        "    frame model does not count them).",
        "  seam=\"dovetail\": the lap and a dovetail key between each pair of screws, standing 2·d out of the upper",
        "    ply's end into a socket in the next piece's upper half ([fits] clearance wider; 1:4 flanks, assumed),",
        "    printed, glued and screwed. The keys lengthen the odd pieces by 2·d: leave room on the bed.",
        "  Even pieces keep their seams' lower plies; odd pieces keep the upper plies and print upside down",
        "  (print_direction (0, 0, -1)), so every tongue lies on the bed. The kit chooses the screws' stock length:",
        "  the longest whose tip stays inside the plate, one pitch past its nut, the nut's pocket deepened and the",
        "  head sunk (hole.clearance recess=) to leave equal walls over the nut and under the seat (a 10mm plate: an",
        "  M3_FLAT x8, 1.72mm each); each seam's screw_fits is checked automatically ('<name> seam <k>: screw_fits').",
        "",
        "Seams carry load",
        "  holds() takes each seam as a joint: its screws' pull-out, head bearing and slip or shank bearing (aicad help",
        "  structure), the shoulders' bearing, and its lap's moment as the couple across its plies (the lever is the",
        "  plies' spacing, about half the thickness: a 10mm plate's lap turns 12N·m into about 2.4kN across three M3).",
        "  No seam test data exists: its capacity is the screws' and the bearing's only (labelled so). A seam is where",
        "  a split base's load path breaks: split it away from the belt loop's highest moment, or bridge it with ribs.",
    ])
