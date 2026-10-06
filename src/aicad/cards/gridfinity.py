"""The `gridfinity` card: Gridfinity, Zack Freedman's modular storage grid (a community standard: his original models,
as the community's drawings dimension them). Two spec constructors, each its own spec:

- `bin(units_x, units_y, units_z, lip=True)`: a bin `units_x` x `units_y` grid units of 42mm, less 0.5mm overall,
  `units_z` height units of 7mm from the bottom of its feet to the top of its wall, the 4.4mm stacking lip above
  (`lip=False`: a bin with none); one foot per unit with the standard's stepped, rounded profile;
- `baseplate(units_x, units_y, pad=None)`: a baseplate exactly `units_x` x `units_y` units of 42mm, one socket per
  unit that takes a bin's foot: the foot's profile 0.25mm larger, 4.65mm deep, then straight down 0.35mm more, so a
  foot bottoms 5mm below the top (a floor, if any, at least that deep). `pad` casts solid padding into the plate's
  edges to fit a drawer, as gridfinity-rebuilt's and Gridfinity Extended's generators do: one length all round, or
  `(left, right, front, back)` (left along -u, front along -v). The plate is then the units plus the padding, and
  `unit_centres()`, `magnet_points()` and `outline()` place the grid in it.

    from aicad.cards import gridfinity
    spec = gridfinity.bin(2, 1, 3, lip=False)
    profile = spec.foot_profile()
    self.levels = Datum.offsets(self.origin, [h for h, _ in profile])
    self.body = Extrude(spec.outline().on(self.levels[-1]), spec.total - spec.foot_h)
    for k, c in enumerate(spec.unit_centres()):
        setattr(self, f"foot_{k}", Loft([s.on(self.levels[i], offset=c) for i, (_, s) in enumerate(profile)],
                                        ruled=True))
    self.follows(spec, footprint=self.foot_0.start)

A bin with a stacking lip (the default) cuts it with `spec.lip_profile()`, a ruled `Loft(..., cut=True)` round the
top of its wall. `footprint` is the face the part stands on: a foot's bottom for a bin (every foot's bottom lies in
its plane), the underside for a baseplate. It is the only role: there is no `feet` role (the M2e plan's), because a
bin of several units has one ruled loft per unit (a `Loft` takes no `.at_each()`), so no one feature binds every
foot; the feet, like a baseplate's sockets, are probed in the part's whole body instead.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/gridfinity.md`. Gridfinity has no standards body: its values come from the
community's dimensioned drawings of Zack Freedman's original models (Stu142's Gridfinity Documentation, willtree8's
Design Reference) and the reference generator (gridfinity-rebuilt-openscad), where Decision 4 settles their
differences.

How the rules measure: the outline is the whole body seen square to the footprint (`Measure.silhouette`), the height its
span along the footprint's normal (`Measure.body_span`): the wall's units of 7mm, and a stacking lip, if any, from
gridfinity-rebuilt's filleted 3.55mm to the sharp profile's 4.4mm above them, the lip itself probed in the body (its
foot and its upright, never its top, which the fillet changes), so a body drawn to the lip's height with no lip fails.
The feet and the sockets are probed in the body (`Measure.in_body`), unit by unit on the 42mm grid in the footprint's
own axes (`Measure.extent_axes`): at three levels of the profile, material must be just inside each foot's profile
and none just outside it (for a socket, the other way round), on its four sides and its four rounded corners, so a
foot of the wrong size, a square corner or one foot under several units each fail (a socket's seat is probed on its
sides too). A padded baseplate's grid lies where its stated padding puts it, read either way round (a plate turned half
a turn; a quarter turn too when it is square), since nothing in the outline tells its left from its right. A corner's
radius passes within about 0.34mm of the profile's (a probe 0.1mm off the arc, along each axis, is 0.1 / (1 -
1/sqrt(2)) of radius).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import plain, range_text, rounded_rect, whole_count
from aicad.cards._geometry import add, as_point, cross, dot, mm_text, point_text, scale, xyz
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm

register_card(Card(
    name="gridfinity",
    title="Gridfinity bins and baseplates (Zack Freedman's 42mm storage grid)",
    summary="The 42mm grid and 7mm height units: a bin 0.5mm under its units each way, units x 7mm from the bottom "
            "of its feet to the top of its wall and a 4.4mm stacking lip above; the foot's profile (0.8mm at 45deg, "
            "1.8mm upright, 2.15mm at 45deg) and corner radii; the baseplate's sockets, padded to fit a drawer if need "
            "be; magnets 6 x 2mm, optional.",
    keywords=("Gridfinity", "gridfinity bin", "gridfinity baseplate", "baseplate", "42mm grid", "stacking lip"),
    specs=("bin", "baseplate"),
    module="aicad.cards.gridfinity",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a baseplate may be any plate)
WEAK_KEYWORDS = ("baseplate", "42mm grid", "stacking lip")

# --- sources (docs/superpowers/research/cards/gridfinity.md, read 2026-10-06) --------------------------------------

_STU = "https://github.com/Stu142/Gridfinity-Documentation"
_STU_TITLE = "Stu142, Gridfinity Documentation (the specification of Zack Freedman's original models, 2023-11-10)"
STU_README = Source(_STU_TITLE, "Bins/Containers: 6 x 2mm magnets, M3 screws", "maker", url=_STU)
STU_BIN_WIDTH = Source(_STU_TITLE, "drawing Bin Total Width: units x 42 - 0.5", "maker", url=_STU)
STU_BIN_HEIGHT = Source(_STU_TITLE, "drawing Bin Total Height: 7 x units + 4.4 stacking lip", "maker", url=_STU)
STU_FOOT = Source(_STU_TITLE, "drawings Bin Bottom Profile and Bin Profile Width", "maker", url=_STU)
STU_BIN_RADIUS = Source(_STU_TITLE, "drawing Bin Radius: corners, magnet and M3 holes", "maker", url=_STU)
STU_LIP = Source(_STU_TITLE, "drawing Bin Sharp Stacking Lip Profile", "maker", url=_STU)
STU_PLATE_PROFILE = Source(_STU_TITLE, "drawing Baseplate Profile", "maker", url=_STU)
STU_PLATE_WIDTH = Source(_STU_TITLE, "drawing Baseplate Total Width: units x 42", "maker", url=_STU)
STU_PLATE_RADIUS = Source(_STU_TITLE, "drawing Baseplate Radius: corners, magnet and screw holes", "maker", url=_STU)
WILLTREE8 = Source("willtree8, Gridfinity Design Reference v5 (gridfinity.xyz's specification)", "Profiles; Height "
                   "Units; Enlarged Stacking Lip; Enlarged Baseplate", "maker",
                   url="https://gridfinity.xyz/assets/img/spec_draft_willtree8.jpg")
GRID_PLAY = Source("the 0.25mm offset between a foot and its socket", "willtree8's Enlarged Baseplate and Enlarged "
                   "Stacking Lip; Stu142's 41.5mm bin in a 42mm socket", "typical",
                   note="a bin within this of its size keeps more than half the play each side; the same "
                        "modelling tolerance holds a bin's height")
_REBUILT = "https://github.com/kennetek/gridfinity-rebuilt-openscad"
REBUILT_PLATE = Source("gridfinity-rebuilt-openscad", "src/core/gridfinity-baseplate.scad: BASEPLATE_HEIGHT = 5, the "
                       "socket's profile plus its clearance height, 'as required by spec'", "maker", url=_REBUILT,
                       note="willtree8's '~5mm' and the unofficial specification's 5mm baseplate agree")
REBUILT_PAD = Source("gridfinity-rebuilt-openscad", "gridfinity-rebuilt-baseplate.scad: Fit to Drawer, distancex/"
                     "distancey and fitx/fity; gridfinityBaseplate's min_size_mm, 'extra space is filled with solid "
                     "material', its padding split between the sides by fit_offset", "maker", url=_REBUILT,
                     note="Gridfinity Extended (ostat/gridfinity_extended_openscad, gridfinity_baseplate.scad) does "
                          "the same with outer_Width/outer_Depth and position_grid_in_outer near, center or far")
REBUILT_LIP = Source("gridfinity-rebuilt-openscad", "src/core/wall.scad: stacking_lip_height(), the lip's top "
                     "filleted 0.6mm (standard.scad: STACKING_LIP_FILLET_RADIUS)", "maker", url=_REBUILT,
                     note="the sharp lip's 45deg tip filleted 0.6mm stands 3.55mm above the wall")

def _sum(*lengths: Quantity) -> Quantity:
    """The lengths added, rounded to 1e-9mm (0.7 + 1.9 is 2.6, not 2.5999999999999996)."""
    return Quantity(round(sum(q.value for q in lengths), 9) + 0.0, "length")


# --- values, one per line ----------------------------------------------------------------------------------------

GRID = sourced(42 * mm, STU_BIN_WIDTH)            # the grid's pitch; willtree8 42x42mm; gridfinity-rebuilt 42
GAP = sourced(0.5 * mm, STU_BIN_WIDTH)            # a bin is units x 42 less this overall; willtree8 "0.5mm tolerance"
HEIGHT_UNIT = sourced(7 * mm, STU_BIN_HEIGHT)     # one height unit; willtree8 1u = 7mm
LIP_H = sourced(4.4 * mm, STU_BIN_HEIGHT)         # the sharp stacking lip above the units; willtree8 "+~4.4"
LIP_MIN = sourced(3.55 * mm, REBUILT_LIP)         # the lowest a lip stands: gridfinity-rebuilt's, its tip filleted
FOOT_LOW = sourced(0.8 * mm, STU_FOOT)            # the foot from its bottom: 0.8mm at 45deg...
FOOT_MID = sourced(1.8 * mm, STU_FOOT)            # ...1.8mm upright...
FOOT_TOP = sourced(2.15 * mm, STU_FOOT)           # ...2.15mm at 45deg, out to the bin's outline
FOOT_H = sourced(_sum(FOOT_LOW, FOOT_MID, FOOT_TOP), STU_FOOT)    # 4.75mm; willtree8 4.75mm
FOOT_INSET = sourced(_sum(FOOT_LOW, FOOT_TOP), STU_FOOT)           # 2.95mm: a 35.6mm bottom on a 41.5mm unit
CORNER = sourced(3.75 * mm, STU_BIN_RADIUS)       # the outline's corners (the foot's top); willtree8 7.5 across
CORNER_MID = sourced(1.6 * mm, STU_BIN_RADIUS)    # the foot's upright's corners
CORNER_LOW = sourced(0.8 * mm, STU_BIN_RADIUS)    # the foot's bottom's corners
LIP_TOP = sourced(1.9 * mm, STU_LIP)              # the lip from its sharp top edge: 1.9mm at 45deg...
LIP_MID = sourced(1.8 * mm, STU_LIP)              # ...1.8mm upright...
LIP_LOW = sourced(0.7 * mm, STU_LIP)              # ...0.7mm at 45deg, 2.6mm inside the outline
LIP_INSET = sourced(_sum(LIP_TOP, LIP_LOW), STU_LIP)   # 2.6mm
MAGNET_HOLE = sourced(6.5 * mm, STU_BIN_RADIUS)   # the magnet's pocket; willtree8 6.5; gridfinity-rebuilt 6.5
MAGNET_DEPTH = sourced(2.4 * mm, STU_BIN_RADIUS)  # its depth; gridfinity-rebuilt 2 + two 0.2mm layers
MAGNET_SQUARE = sourced(26 * mm, STU_BIN_RADIUS)  # the pockets' square per unit; willtree8 4.8 in from the bottom
MAGNET_D = sourced(6 * mm, STU_README)            # the magnets, 6mm across...
MAGNET_T = sourced(2 * mm, STU_README)            # ...and 2mm thick
SCREW_HOLE = sourced(3 * mm, STU_BIN_RADIUS)      # a bin's M3 hole, in the magnet's place, 6mm deep
PLATE_CORNER = sourced(4 * mm, STU_PLATE_RADIUS)  # the baseplate's outline and its sockets' top; willtree8 8.0 across
SOCKET_TOP = sourced(2.15 * mm, STU_PLATE_PROFILE)  # the socket from the top: 2.15mm at 45deg...
SOCKET_MID = sourced(1.8 * mm, STU_PLATE_PROFILE)   # ...1.8mm upright...
SOCKET_LOW = sourced(0.7 * mm, STU_PLATE_PROFILE)   # ...0.7mm at 45deg
SOCKET_H = sourced(_sum(SOCKET_TOP, SOCKET_MID, SOCKET_LOW), STU_PLATE_PROFILE)  # 4.65mm, the profile
SEAT = sourced(0.35 * mm, REBUILT_PLATE)          # straight down below the profile: the 4.75mm foot, 0.25mm in, seats
SOCKET_DEPTH = sourced(_sum(SOCKET_H, SEAT), REBUILT_PLATE)  # 5mm: where a foot's bottom lies; willtree8 "~5mm"
SOCKET_INSET = sourced(_sum(SOCKET_TOP, SOCKET_LOW), STU_PLATE_PROFILE)       # 2.85mm: its bottom 36.3mm
SOCKET_CORNER_MID = sourced(1.85 * mm, STU_PLATE_RADIUS)  # the socket's upright's corners
SOCKET_CORNER_LOW = sourced(1.15 * mm, STU_PLATE_RADIUS)  # its bottom's corners
PLATE_SCREW_HOLE = sourced(3.5 * mm, STU_PLATE_RADIUS)    # a baseplate's screw hole
GRID_TOL = sourced(0.1 * mm, GRID_PLAY, typical=True)     # an outline, and each probe of a profile, within this

_LEVELS = (0.5, 0.5, 0.5)  # where in each of the profile's three segments its sides are probed (the middle)
_CORNER_SEGMENTS = (0, 2)  # the segments whose corners are probed: the bottom and the top 45deg steps
_FLOOR_PROBE = 9.0  # mm from a socket's middle where its floor is probed: clear of a centre hole and the magnets
_EXTEND = 0.5  # mm a socket's cut runs past the plate's faces, so its edges never lie on them


# --- the profiles ------------------------------------------------------------------------------------------------

def _foot_inset(h: float) -> float:
    """How far (mm) inside a bin unit's outline its foot's profile lies, `h` above the foot's bottom."""
    low, mid = FOOT_LOW.value, FOOT_MID.value
    if h <= low:
        return FOOT_INSET.value - h
    if h <= low + mid:
        return FOOT_TOP.value
    return FOOT_TOP.value - (h - low - mid)


def _socket_inset(d: float) -> float:
    """How far (mm) inside a baseplate unit's edge its socket's wall lies, `d` below the plate's top: the profile (its
    top 45deg step carried on above the top), then straight down (the seat, and on past an open underside)."""
    top, mid = SOCKET_TOP.value, SOCKET_MID.value
    if d <= top:
        return d
    if d <= top + mid:
        return top
    return top + (min(d, SOCKET_H.value) - top - mid)


# --- text from the values ----------------------------------------------------------------------------------------

# `range_text` (aicad.cards._core), `point_text` (aicad.cards._geometry)


# --- the frame a rule measures in --------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Frame:
    """The part's own frame: `up` from the footprint into the part, `u` along `units_x` and `v` along `units_y` (unit
    world vectors), `mid` the body's middle along `u` and `v`, `base` the footprint's position along `up`, `lo` and
    `hi` the body's lowest and highest along `up`, `sizes` its extents along `u` and `v`."""

    up: tuple
    u: tuple
    v: tuple
    mid: tuple[float, float]
    base: float
    lo: float
    hi: float
    sizes: tuple[float, float]

    def point(self, x: float, y: float, h: float) -> tuple[Quantity, Quantity, Quantity]:
        """The world point `x` along u and `y` along v from the middle, `h` above the footprint."""
        return as_point(add(add(scale(self.u, self.mid[0] + x), scale(self.v, self.mid[1] + y)),
                            scale(self.up, self.base + h)))

    def turned(self, quarters: int) -> "_Frame":
        """The same frame turned `quarters` quarter turns about `up` (u to v), its middle kept: a plate as it may
        lie."""
        u, v, mid, sizes = self.u, self.v, self.mid, self.sizes
        for _ in range(quarters % 4):
            # (u, v) -> (v, -u): a quarter turn, still right-handed; the middle's coordinates follow
            u, v, mid, sizes = v, scale(u, -1.0), (mid[1], -mid[0]), (sizes[1], sizes[0])
        return _Frame(self.up, u, v, mid, self.base, self.lo, self.hi, sizes)


def _frame(m, spec) -> _Frame:
    up = scale(m.normal("footprint"), -1.0)
    a, b = m.extent_axes("footprint")
    lo, hi = (q.value for q in m.body_span("footprint", up))
    (a0, a1), (b0, b1) = ((q.value for q in m.body_span("footprint", d)) for d in (a, b))
    sa, sb = a1 - a0, b1 - b0
    w, d = spec.width.value, spec.depth.value
    if abs(sa - d) + abs(sb - w) < abs(sa - w) + abs(sb - d):  # units_x lies along b
        a, b, (a0, a1), (b0, b1), sa, sb = b, a, (b0, b1), (a0, a1), sb, sa
    if spec._shift() != (0.0, 0.0) and dot(cross(up, a), b) < 0:
        # a padded plate's grid is off its middle: read it right-handed (u, v, up), as drawn, so only a turn about up
        # is left open (an unpadded grid is symmetric, its frame left as found)
        b, (b0, b1) = scale(b, -1.0), (-b1, -b0)
    base = dot(xyz(m.center("footprint")), up)
    return _Frame(up, a, b, ((a0 + a1) / 2, (b0 + b1) / 2), base, lo, hi, (sa, sb))


def _units(spec, shift: tuple[float, float] | None = None):
    """`((i, j), (x, y))` for each unit: its place on the grid (from 1) and its middle about the part's (mm), the grid
    moved `shift` from the part's middle (by default where the spec's padding puts it)."""
    g = spec.grid.value
    sx, sy = spec._shift() if shift is None else shift
    for i in range(spec.units_x):
        for j in range(spec.units_y):
            yield (i + 1, j + 1), ((i - (spec.units_x - 1) / 2) * g + sx, (j - (spec.units_y - 1) / 2) * g + sy)


def _probe(m, frame: _Frame, spec, half: float, inset_at, levels, solid_inside: bool, what: str,
           shift: tuple[float, float] | None = None, only: tuple[int, int] | None = None) -> str | None:
    """Probe each unit's profile in the body: `inset_at(level)` is the profile's inset from the unit's half-size
    `half` at each of `levels` (heights above the footprint, given as `(height, segment)`); just inside the profile
    the body is solid when `solid_inside` (a foot) or empty (a socket), just outside it the other way round, on the
    four sides and, at the corner segments, round the four corners; every unit, or `only` that one. The first fault,
    as text, or None."""
    tol = spec.grid_tol.value
    corner = spec.corner.value
    for (i, j), (x, y) in _units(spec, shift):
        if only is not None and (i, j) != only:
            continue
        for h, segment, depth in levels:
            s = half - inset_at(depth)
            r = corner - inset_at(depth)
            e = s - r * (1 - math.sqrt(0.5))  # the rounded corner's furthest point along each axis, on a diagonal
            probes = [((x + sx * (s - tol), y), (x + sx * (s + tol), y), f"{'+-'[sx < 0]}u side")
                      for sx in (1, -1)]
            probes += [((x, y + sy * (s - tol)), (x, y + sy * (s + tol)), f"{'+-'[sy < 0]}v side") for sy in (1, -1)]
            if segment in _CORNER_SEGMENTS:
                probes += [((x + sx * (e - tol), y + sy * (e - tol)), (x + sx * (e + tol), y + sy * (e + tol)),
                            f"({'+-'[sx < 0]}u, {'+-'[sy < 0]}v) corner") for sx in (1, -1) for sy in (1, -1)]
            for inner, outer, where in probes:
                at = (f"unit ({i}, {j}) at {point_text(xyz(frame.point(x, y, 0.0)))}, its {where} {mm_text(depth)} "
                      f"{what}")
                if m.in_body("footprint", frame.point(*inner, h)) != solid_inside:
                    hint = f" (a corner rounder than the profile's R{r:g})" if "corner" in where else ""
                    return (f"{at}: {'no material' if solid_inside else 'material'} just inside the profile, "
                            f"{mm_text(s if 'corner' not in where else e)} from the unit's middle{hint}")
                if m.in_body("footprint", frame.point(*outer, h)) == solid_inside:
                    hint = f" (a corner sharper than the profile's R{r:g})" if "corner" in where else ""
                    return (f"{at}: {'material' if solid_inside else 'no material'} just outside the profile, "
                            f"{mm_text(s if 'corner' not in where else e)} from the unit's middle{hint}")
    return None


# --- rules: a bin ------------------------------------------------------------------------------------------------

def _outline(m, spec):
    a, b = (q.value for q in m.silhouette("footprint"))
    big, small = sorted((spec.width.value, spec.depth.value), reverse=True)
    tol = spec.grid_tol.value
    ok = abs(a - big) <= tol + 1e-9 and abs(b - small) <= tol + 1e-9
    return ok, (a, b), big, small


@rule("grid", f"the bin, seen square to its footprint, is its units of {GRID} less {GAP} each way, within {GRID_TOL}",
      source=STU_BIN_WIDTH, needs=("footprint",))
def grid_bin(m, spec):
    ok, (a, b), big, small = _outline(m, spec)
    want = (f"{mm_text(big)} x {mm_text(small)} ({spec.units_x} x {spec.units_y} units of {spec.grid}, less "
            f"{spec.gap}), within {spec.grid_tol}")
    measured = f"{mm_text(a)} x {mm_text(b)}"
    if not ok:
        g = spec.grid.value
        units = sorted((spec.units_x, spec.units_y), reverse=True)
        if abs(a - units[0] * g) <= 1e-6 and abs(b - units[1] * g) <= 1e-6:
            measured += f": the grid's full {mm_text(units[0] * g)} x {mm_text(units[1] * g)}, with no gap"
    return Outcome(ok, measured, want)


@rule("feet", f"one foot under each unit on the {GRID} grid, its profile from a bottom {FOOT_INSET} inside the "
      f"outline: {FOOT_LOW} at 45deg, {FOOT_MID} upright and {FOOT_TOP} at 45deg ({FOOT_H} tall), its corners rounded "
      f"{CORNER_LOW} at the bottom, {CORNER_MID} on the upright and {CORNER} at the top, within {GRID_TOL}",
      source=STU_FOOT, needs=("footprint",))
def feet(m, spec):
    bottom = spec.grid.value - spec.gap.value - 2 * spec.foot_inset.value
    want = (f"{spec.units_x * spec.units_y} feet, each {mm_text(bottom)} "
            f"square at the bottom with R{spec.corner_low.value:g} corners to "
            f"{mm_text(spec.grid.value - spec.gap.value)} with R{spec.corner.value:g} {spec.foot_h} up, on the "
            f"{spec.grid} grid")
    frame = _frame(m, spec)
    if frame.lo < frame.base - 1e-3:
        below = mm_text(frame.base - frame.lo)
        return Outcome(False, f"the footprint is not the bin's bottom: the body reaches {below} below it (bind a "
                       "foot's bottom)", want)
    low, mid, top = spec.foot_low.value, spec.foot_mid.value, spec.foot_top.value
    levels = [(t * seg + start, k, t * seg + start) for k, (start, seg, t) in
              enumerate(((0.0, low, _LEVELS[0]), (low, mid, _LEVELS[1]), (low + mid, top, _LEVELS[2])))]
    fault = _probe(m, frame, spec, (spec.grid.value - spec.gap.value) / 2, _foot_inset, levels, True,
                   "up the foot")
    if fault:
        return Outcome(False, fault, want)
    n = spec.units_x * spec.units_y
    return Outcome(True, f"{n} {'foot' if n == 1 else 'feet'}, each on its profile", want)


def _lip_fault(m, spec) -> str | None:
    """Where the body shows no stacking lip, as text, or None: probed (`Measure.in_body`) on each side of the outline,
    at the middle of the lip's 45deg foot (material just outside its face) and of its upright (material just outside
    its face, none just inside: the lip's opening). Each side is probed at two stations a quarter of a unit in from
    the first unit's boundaries, never on a unit boundary, where a divider goes; a side fails only when both stations
    miss. The lip's filleted top (gridfinity-rebuilt's) is never probed, so both styles pass; a body solid above the
    wall, or straight walls to the top, thick or thin, fail."""
    frame = _frame(m, spec)
    if frame.lo < frame.base - 1e-3:  # the footprint is not the bin's bottom: `feet` names that
        return None
    tol, wall, g = spec.grid_tol.value, spec.height.value, spec.grid.value
    low, mid, top = spec.lip_low.value, spec.lip_mid.value, spec.lip_top.value
    half_w, half_d = spec.width.value / 2, spec.depth.value / 2
    # along u and along v: the first unit's middle, less and more a quarter of a unit
    along_u = [-(spec.units_x - 1) / 2 * g + k * g / 4 for k in (-1, 1)]
    along_v = [-(spec.units_y - 1) / 2 * g + k * g / 4 for k in (-1, 1)]
    probes = (  # (above the wall, inside the outline, material there?, what)
        (low / 2, spec.lip_inset.value - low / 2 - tol, True, "where the lip's foot stands"),
        (low + mid / 2, top - tol, True, "where the lip's upright stands"),
        (low + mid / 2, top + tol, False, "in the lip's opening"),
    )
    for h, inset, solid, what in probes:
        for (su, sv), side in (((1, 0), "+u"), ((-1, 0), "-u"), ((0, 1), "+v"), ((0, -1), "-v")):
            stations = ([(su * (half_w - inset), y) for y in along_v] if su else
                        [(x, sv * (half_d - inset)) for x in along_u])
            if all(m.in_body("footprint", frame.point(x, y, wall + h)) != solid for x, y in stations):
                return (f"{'no material' if solid else 'material'} {mm_text(inset)} inside the outline, "
                        f"{mm_text(h)} above the wall, {what}, on its {side} side")
    return None


@rule("height", f"the bin stands its units of {HEIGHT_UNIT} from the bottom of its feet to the top of its wall, and "
      f"a stacking lip, if any, {range_text(LIP_MIN, LIP_H)} above that (filleted to sharp), within {GRID_TOL}: its "
      f"{LIP_LOW} foot at 45deg up from {LIP_INSET} inside the outline, then {LIP_MID} upright {LIP_TOP} inside it",
      source=STU_BIN_HEIGHT, needs=("footprint",))
def height_rule(m, spec):
    """The body's height along the footprint's normal: the wall's units of 7mm (which every source agrees on), and the
    lip on top of them, from gridfinity-rebuilt's filleted lip (`lip_min`) to the sharp one (`lip_h`). A bin with a lip
    then shows it in its body (`_lip_fault`): a body drawn to `total` with no lip cut has the lip's height but no
    lip."""
    up = scale(m.normal("footprint"), -1.0)
    lo, hi = (q.value for q in m.body_span("footprint", up))
    tall, tol = hi - lo, spec.grid_tol.value
    wall, lips = spec.height.value, (spec.lip_min.value, spec.lip_h.value)

    def fits(t: float, lip: bool) -> bool:
        lo_t, hi_t = (wall + lips[0], wall + lips[1]) if lip else (wall, wall)
        return lo_t - tol - 1e-9 <= t <= hi_t + tol + 1e-9

    if spec.lip:
        want = (f"{mm_text(wall + lips[0])} to {mm_text(wall + lips[1])} ({spec.units_z} x {spec.height_unit} and a "
                f"{range_text(spec.lip_min, spec.lip_h)} lip), within {spec.grid_tol}")
    else:
        want = f"{mm_text(wall)} ({spec.units_z} x {spec.height_unit}, no lip), within {spec.grid_tol}"
    ok = fits(tall, spec.lip)
    measured = Quantity(round(tall, 6) + 0.0, "length")
    if ok and spec.lip:
        fault = _lip_fault(m, spec)
        if fault is not None:
            return Outcome(False, f"{measured}, but no stacking lip: {fault} (cut spec.lip_profile())", want)
    if not ok:
        if fits(tall, not spec.lip):
            measured = f"{measured}: {'no' if spec.lip else 'a'} stacking lip (follow bin(..., lip={not spec.lip}))"
        elif fits(tall - spec.foot_h.value, spec.lip):
            measured = f"{measured}: the feet added under {spec.units_z} units (the units count from the feet's bottom)"
    return Outcome(ok, measured, want)


# --- rules: a baseplate ------------------------------------------------------------------------------------------

@rule("grid", f"the baseplate, seen square to its footprint, is its units of {GRID} each way, with no gap, plus its "
      f"padding, if any (pad=, solid in its edges), within {GRID_TOL}", source=STU_PLATE_WIDTH, needs=("footprint",))
def grid_plate(m, spec):
    ok, (a, b), big, small = _outline(m, spec)
    padded = f" and the padding, {spec.padding_text}" if spec.padded else ""
    want = (f"{mm_text(big)} x {mm_text(small)} ({spec.units_x} x {spec.units_y} units of {spec.grid}{padded}), within "
            f"{spec.grid_tol}")
    measured = f"{mm_text(a)} x {mm_text(b)}"
    tol = spec.grid_tol.value
    if not ok and not spec.padded and a >= big - tol and b >= small - tol and (a > big + tol or b > small + tol):
        measured += (f": {mm_text(a - big)} x {mm_text(b - small)} over the units: padded? state it, "
                     f"baseplate({spec.units_x}, {spec.units_y}, pad=(left, right, front, back))")
    return Outcome(ok, measured, want)


@rule("sockets", f"one socket in each unit on the {GRID} grid, the grid where its padding places it, if any, its wall "
      f"from the top: {SOCKET_TOP} at 45deg, "
      f"{SOCKET_MID} upright and {SOCKET_LOW} at 45deg ({SOCKET_H}), then straight down {SEAT} more, so a foot "
      f"bottoms {SOCKET_DEPTH} down; its corners rounded {PLATE_CORNER} at the top, {SOCKET_CORNER_MID} on the "
      f"upright and {SOCKET_CORNER_LOW} at the bottom, within {GRID_TOL}; a floor, if any, at least {SOCKET_DEPTH} "
      "down", source=STU_PLATE_PROFILE, needs=("footprint",))
def sockets(m, spec):
    """The plate at least `socket_depth` thick; each socket's profile probed at the middle of its three segments and
    of the seat below them; a floor, if any, no higher than `socket_depth` below the top (a floor at the profile's
    `socket_h` holds the bins up by the seat), probed at each unit."""
    need = spec.socket_depth.value
    want = (f"{spec.units_x * spec.units_y} sockets, each from {mm_text(spec.grid.value)} with R{spec.corner.value:g} "
            f"corners at the top to {mm_text(spec.grid.value - 2 * spec.socket_inset.value)} with "
            f"R{spec.corner_low.value:g} {spec.socket_h} down, straight on to {spec.socket_depth}, on the "
            f"{spec.grid} grid")
    frame = _frame(m, spec)
    tol = spec.grid_tol.value
    if frame.lo < frame.base - 1e-3:
        return Outcome(False, f"the footprint is not the baseplate's bottom: the body reaches "
                       f"{mm_text(frame.base - frame.lo)} below it (bind its underside)", want)
    tall = frame.hi - frame.base
    if tall < need - tol - 1e-9:
        return Outcome(False, f"{mm_text(tall)} thick: thinner than a foot's {spec.socket_depth} down (the "
                       f"{spec.socket_h} profile and the {spec.seat} seat): the feet stand out below it", want)
    top, mid, low, seat = (spec.socket_top.value, spec.socket_mid.value, spec.socket_low.value, spec.seat.value)
    segments = ((0.0, top), (top, mid), (top + mid, low), (top + mid + low, seat))
    levels = [(tall - d, k, d) for k, d in enumerate(start + length * _LEVELS[min(k, 2)]
                                                     for k, (start, length) in enumerate(segments))]

    def check(f: _Frame, shift=None, every: bool = False) -> tuple[list[str], int]:
        """The faults of the sockets read in frame `f` (the grid moved `shift`), the first only unless `every` (then
        each unit's first), and how many have a floor."""
        faults, floored = [], 0
        for (i, j), (x, y) in _units(spec, shift):  # the floor first: one too high is the cause, whatever the seats
            if tall > need + tol and m.in_body("footprint", f.point(x, y + _FLOOR_PROBE, tall - need + tol)):
                centre = point_text(xyz(f.point(x, y, 0.0)))
                faults.append(f"unit ({i}, {j}) at {centre}: its floor stands above {spec.socket_depth} down, holding "
                              f"the bins up (a floor at the profile's {spec.socket_h} leaves no seat)")
                if not every:
                    return faults, 0
            floored += m.in_body("footprint", f.point(x, y + _FLOOR_PROBE, tall - need - tol))
        if faults:
            return faults, floored
        units = [unit for unit, _ in _units(spec, shift)] if every else [None]
        for unit in units:
            fault = _probe(m, f, spec, spec.grid.value / 2, _socket_inset, levels, False, "down the socket", shift,
                           only=unit)
            faults += [fault] if fault else []
        return faults, floored

    # a padded grid lies where the padding puts it, but no outline tells the plate's left from its right: read it
    # each way the plate may lie (half a turn; a quarter turn too when the plate is square), and when none holds,
    # name the fault of the way that comes nearest (the fewest units at fault)
    frames = [frame]
    if spec.padded:
        frames.append(frame.turned(2))
        if abs(frame.sizes[0] - frame.sizes[1]) <= tol:
            frames += [frame.turned(1), frame.turned(3)]
    results = [check(f) for f in frames]
    passed = [r for r in results if not r[0]]
    if not passed:
        if not spec.padded:
            return Outcome(False, results[0][0][0], want)
        if not check(frame, (0.0, 0.0))[0]:
            return Outcome(False, f"the sockets are centred on the plate, not on the grid its padding places "
                           f"({spec.padding_text}): draw them at spec.unit_centres()", want)
        nearest = min((check(f, every=True)[0] for f in frames), key=len)
        return Outcome(False, nearest[0], want)
    floored = passed[0][1]
    n = spec.units_x * spec.units_y
    if floored == n:
        return Outcome(True, f"{n} sockets, each on its profile, on a floor {mm_text(tall - need)} thick", want)
    return Outcome(True, f"{n} sockets, each on its profile, open below {spec.socket_depth}", want)


# --- conventions -------------------------------------------------------------------------------------------------

STACKING_LIP = Convention("stacking-lip", "A bin that stacks has the stacking lip on top: from a sharp top edge on the "
                          f"wall's outside face, inward and down {LIP_TOP} at 45deg, {LIP_MID} upright and {LIP_LOW} "
                          f"at 45deg ({LIP_H} tall, {LIP_INSET} in), so the next bin's feet seat in it; its thin "
                          "top is checked on its own (min_wall(t, on=the lip)), not by lowering the project's "
                          "min_wall.",
                          STU_LIP)
MAGNETS = Convention("magnets", f"Magnets are optional: {MAGNET_D} x {MAGNET_T} discs in pockets {MAGNET_HOLE} across "
                     f"and {MAGNET_DEPTH} deep, in each unit's four corners on a {MAGNET_SQUARE} square "
                     f"(spec.magnet_points()); a bin's M3 holes, {SCREW_HOLE} across, go in the same places.",
                     STU_BIN_RADIUS)
PRINT = Convention("print", "A bin prints on its feet and a baseplate on its underside, with no supports: the "
                   "profiles' 45deg steps are within the overhang limit.", WILLTREE8)
PLATE_MAGNETS = Convention("magnets", f"Magnets are optional: {MAGNET_D} x {MAGNET_T} discs in pockets {MAGNET_HOLE} "
                           f"across and {MAGNET_DEPTH} deep in the floor under each socket, on a {MAGNET_SQUARE} "
                           f"square (spec.magnet_points()), with screw holes {PLATE_SCREW_HOLE} across if the plate "
                           "is screwed down.", STU_PLATE_RADIUS)


# --- the specs ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Grid(Spec):
    """What a bin and a baseplate share: `units_x` x `units_y` units of `grid`, the outline `width` x `depth` with
    `corner` corners, the magnets' pockets."""

    card: ClassVar[str] = "gridfinity"
    roles: ClassVar[tuple[Role, ...]] = ()

    units_x: int
    units_y: int
    grid: Sourced
    width: Sourced
    depth: Sourced
    corner: Sourced
    grid_tol: Sourced
    magnet_hole: Sourced
    magnet_depth: Sourced
    magnet_square: Sourced

    def _shift(self) -> tuple[float, float]:
        """Where the grid's middle lies from the part's (mm): (0, 0) but on a padded baseplate."""
        return 0.0, 0.0

    def outline(self) -> Sketch:
        """The outline, `width` along u and `depth` along v about the middle, its corners rounded `corner`."""
        return rounded_rect(plain(self.width), plain(self.depth), plain(self.corner))

    def unit_centres(self) -> list[tuple[Quantity, Quantity]]:
        """Each unit's middle about the part's, `units_x` along u: where each foot or socket goes (`offset=`)."""
        # on a padded baseplate the grid lies off the plate's middle, where the padding puts it
        return [(x * mm, y * mm) for _, (x, y) in _units(self)]

    def magnet_points(self) -> list[tuple[Quantity, Quantity]]:
        """The magnets' pockets, four in each unit's corners on a `magnet_square` square, for `Holes(at=)`."""
        h = self.magnet_square.value / 2
        return [(cx + sx * h * mm, cy + sy * h * mm) for cx, cy in self.unit_centres()
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


@dataclass(frozen=True)
class GridfinityBin(_Grid):
    """A Gridfinity bin: `units_x` x `units_y` x `units_z`, its outline `width` x `depth` (the units less `gap`),
    `height` from the bottom of its feet to the top of its wall, `total` with the sharp lip (`lip_h`; a filleted one
    stands at least `lip_min`) when `lip`;
    one foot per unit, `foot_low` at 45deg, `foot_mid` upright, `foot_top` at 45deg (`foot_h`), its corners `corner_low`
    to `corner`. `foot_profile()` gives a foot's sections for a ruled `Loft`."""

    roles: ClassVar[tuple[Role, ...]] = (
        Role("footprint", "face", "the face the bin stands on: a foot's bottom (every foot's bottom lies in its "
             "plane)"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (grid_bin, feet, height_rule)
    conventions: ClassVar[tuple[Convention, ...]] = (STACKING_LIP, MAGNETS, PRINT)

    units_z: int
    lip: bool
    gap: Sourced
    height_unit: Sourced
    height: Sourced
    lip_h: Sourced
    total: Sourced
    lip_min: Sourced
    foot_low: Sourced
    foot_mid: Sourced
    foot_top: Sourced
    foot_h: Sourced
    foot_inset: Sourced
    corner_mid: Sourced
    corner_low: Sourced
    lip_top: Sourced
    lip_mid: Sourced
    lip_low: Sourced
    lip_inset: Sourced

    def foot_profile(self) -> list[tuple[Quantity, Sketch]]:
        """One foot, bottom up: `(height above its bottom, its rounded section about the unit's middle)` where the
        profile turns, for a ruled `Loft` on `Datum.offsets` levels (`offset=` each of `unit_centres()`); its top is
        the outline's unit, `grid` less `gap` with `corner` corners."""
        size, out = self.grid.value - self.gap.value, []
        for h in (0.0, self.foot_low.value, self.foot_low.value + self.foot_mid.value, self.foot_h.value):
            inset = _foot_inset(h)
            out.append((Quantity(round(h, 9), "length"), rounded_rect((size - 2 * inset) * mm, (size - 2 * inset) * mm,
                                                                    (self.corner.value - inset) * mm)))
        return out

    def lip_profile(self) -> list[tuple[Quantity, Sketch]]:
        """The stacking lip's inside, bottom up: `(height above the feet's bottom, its rounded section about the
        bin's middle)`, for a ruled `Loft(..., cut=True)` on `Datum.offsets` levels, cut from a body `total` tall: from
        `lip_inset` inside the outline at the top of the wall (`height`), `lip_low` at 45deg, `lip_mid` upright,
        `lip_top` at 45deg to the outline at the top, the cut carried a little past it. The pocket under it is at
        least `lip_inset` inside the outline, so the lip's foot meets the wall."""
        top, mid, low = self.lip_top.value, self.lip_mid.value, self.lip_low.value
        w, d, base = self.width.value, self.depth.value, self.height.value
        out = []
        for h, inset in ((0.0, top + low), (low, top), (low + mid, top), (low + mid + top + _EXTEND, -_EXTEND)):
            out.append((Quantity(round(base + h, 9), "length"),
                        rounded_rect((w - 2 * inset) * mm, (d - 2 * inset) * mm, (self.corner.value - inset) * mm)))
        return out


@dataclass(frozen=True)
class GridfinityBaseplate(_Grid):
    """A Gridfinity baseplate: `units_x` x `units_y` units of `grid` exactly, plus solid padding `pad_left` (along -u),
    `pad_right`, `pad_front` (along -v) and `pad_back` in its edges (`width` x `depth` in all), `corner` corners; one
    socket per unit, from the top `socket_top` at 45deg, `socket_mid` upright and `socket_low` at 45deg (`socket_h`
    deep), then straight down the `seat` to `socket_depth`, where a foot's bottom lies; its corners `corner` to
    `corner_low`. `socket_profile()` gives a socket's sections for a ruled `Loft` cut."""

    roles: ClassVar[tuple[Role, ...]] = (
        Role("footprint", "face", "the baseplate's underside, the face it lies on"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (grid_plate, sockets)
    conventions: ClassVar[tuple[Convention, ...]] = (PLATE_MAGNETS, PRINT)

    socket_top: Sourced
    socket_mid: Sourced
    socket_low: Sourced
    socket_h: Sourced
    seat: Sourced
    socket_depth: Sourced
    socket_inset: Sourced
    corner_mid: Sourced
    corner_low: Sourced
    screw_hole: Sourced
    pad_left: Sourced
    pad_right: Sourced
    pad_front: Sourced
    pad_back: Sourced

    @property
    def padded(self) -> bool:
        """Whether the plate has any padding."""
        return any(p.value > 0 for p in (self.pad_left, self.pad_right, self.pad_front, self.pad_back))

    @property
    def padding_text(self) -> str:
        """The padding in words, for a rule's expected value."""
        return (f"left {self.pad_left}, right {self.pad_right}, front {self.pad_front}, back {self.pad_back}")

    def _shift(self) -> tuple[float, float]:
        """The grid's middle from the plate's (mm): half the left padding less the right, the front less the back."""
        return ((self.pad_left.value - self.pad_right.value) / 2, (self.pad_front.value - self.pad_back.value) / 2)

    def socket_profile(self, floor: Quantity = 0 * mm) -> list[tuple[Quantity, Sketch]]:
        """One socket's cut, bottom up: `(height above the plate's underside, its rounded section about the unit's
        middle)`, for a ruled `Loft(..., cut=True)` on `Datum.offsets` levels (`offset=` each of `unit_centres()`),
        the plate `floor` + `socket_depth` thick: the profile, `socket_h` deep, then straight down the `seat` to the
        floor. The cut runs a little past the plate's top (and past its underside when there is no floor), so no edge
        of it lies on the plate's faces."""
        f = plain(floor).value
        top, mid, profile, need = (self.socket_top.value, self.socket_mid.value, self.socket_h.value,
                                   self.socket_depth.value)
        depths = [need + (_EXTEND if f <= 0 else 0.0)]  # the seat's bottom: on the floor, or past an open underside
        depths += [profile, top + mid, top, -_EXTEND]  # where the wall turns, and past the top
        out = []
        for d in depths:
            inset = _socket_inset(d)
            size = self.grid.value - 2 * inset
            out.append((Quantity(round(f + need - d, 9), "length"),
                        rounded_rect(size * mm, size * mm, (self.corner.value - inset) * mm)))
        return out


# --- the spec constructors ---------------------------------------------------------------------------------------

def _common(units_x: int, units_y: int) -> dict:
    return dict(units_x=units_x, units_y=units_y, grid=GRID, grid_tol=GRID_TOL, magnet_hole=MAGNET_HOLE,
                magnet_depth=MAGNET_DEPTH, magnet_square=MAGNET_SQUARE)


def bin(units_x: int = 1, units_y: int = 1, units_z: int = 3, lip: bool = True) -> GridfinityBin:  # noqa: A001
    """A Gridfinity bin of `units_x` x `units_y` grid units (42mm) and `units_z` height units (7mm), with a stacking
    lip unless `lip=False`.

    Its outline is the units less 0.5mm; its height from the bottom of its feet to the top of its wall, the lip
    above."""
    ux, uy, uz = whole_count(units_x), whole_count(units_y), whole_count(units_z)
    if None in (ux, uy, uz) or not isinstance(lip, bool):
        raise CardError(f"gridfinity.bin({units_x!r}, {units_y!r}, {units_z!r}, lip={lip!r}): a bin is whole grid "
                        "units each way and whole height units, each at least 1, e.g. bin(2, 1, 3); lip is True or "
                        "False", code="unknown-spec")
    width = sourced(ux * GRID - GAP, STU_BIN_WIDTH)
    depth = sourced(uy * GRID - GAP, STU_BIN_WIDTH)
    tall = sourced(uz * HEIGHT_UNIT, STU_BIN_HEIGHT)
    total = sourced(_sum(tall, LIP_H), STU_BIN_HEIGHT) if lip else tall
    return GridfinityBin(f"bin {ux} x {uy} x {uz}u" + ("" if lip else ", no lip"), **_common(ux, uy), width=width,
                         depth=depth, corner=CORNER, units_z=uz, lip=lip, gap=GAP, height_unit=HEIGHT_UNIT,
                         height=tall, lip_h=LIP_H, total=total, lip_min=LIP_MIN, foot_low=FOOT_LOW,
                         foot_mid=FOOT_MID, foot_top=FOOT_TOP, foot_h=FOOT_H, foot_inset=FOOT_INSET,
                         corner_mid=CORNER_MID, corner_low=CORNER_LOW, lip_top=LIP_TOP, lip_mid=LIP_MID,
                         lip_low=LIP_LOW, lip_inset=LIP_INSET)


def _pads(pad) -> tuple[float, float, float, float] | None:
    """`pad` as four lengths in mm, (left, right, front, back): one length all round, or four; else None."""
    items = tuple(pad) if isinstance(pad, (tuple, list)) else (pad,) * 4
    if len(items) != 4 or not all(isinstance(p, Quantity) and p.dim == "length" and p.value >= 0 for p in items):
        return None
    return tuple(round(p.value, 9) + 0.0 for p in items)


def _mm(x: float) -> str:
    return f"{x:g}"


def baseplate(units_x: int = 1, units_y: int = 1, pad: tuple | Quantity | None = None) -> GridfinityBaseplate:
    """A Gridfinity baseplate of `units_x` x `units_y` grid units (42mm, no gap), one socket per unit, with `pad` of
    solid padding in its edges to fit a drawer: one length all round, or (left, right, front, back)."""
    ux, uy, pads = whole_count(units_x), whole_count(units_y), _pads(0 * mm if pad is None else pad)
    if None in (ux, uy) or pads is None:
        raise CardError(f"gridfinity.baseplate({units_x!r}, {units_y!r}, pad={pad!r}): a baseplate is whole grid units "
                        "each way, each at least 1, e.g. baseplate(3, 2); its padding a length of at least 0 all round "
                        "(pad=5 * mm) or pad=(left, right, front, back), four lengths", code="unknown-spec")
    label = f"baseplate {ux} x {uy}"
    if any(pads):
        label += (f", padding {_mm(pads[0])}mm" if len(set(pads)) == 1 else
                  f", padding {', '.join(map(_mm, pads))}mm (left, right, front, back)")
    left, right, front, back = (sourced(p * mm, REBUILT_PAD) for p in pads)
    width = sourced(_sum(ux * GRID, left, right), STU_PLATE_WIDTH if not any(pads) else REBUILT_PAD)
    depth = sourced(_sum(uy * GRID, front, back), STU_PLATE_WIDTH if not any(pads) else REBUILT_PAD)
    return GridfinityBaseplate(label, **_common(ux, uy), width=width, depth=depth, corner=PLATE_CORNER,
                               pad_left=left, pad_right=right, pad_front=front, pad_back=back, socket_top=SOCKET_TOP,
                               socket_mid=SOCKET_MID, socket_low=SOCKET_LOW, socket_h=SOCKET_H, seat=SEAT,
                               socket_depth=SOCKET_DEPTH,
                               socket_inset=SOCKET_INSET, corner_mid=SOCKET_CORNER_MID,
                               corner_low=SOCKET_CORNER_LOW, screw_hole=PLATE_SCREW_HOLE)


EXAMPLES = (bin(1, 1, 3), bin(2, 1, 6), bin(2, 2, 3, lip=False), baseplate(1, 1), baseplate(3, 2),
            baseplate(4, 3, pad=(10 * mm, 10 * mm, 4 * mm, 0 * mm)))
