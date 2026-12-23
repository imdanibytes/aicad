"""The sewn kit (the folding chair's canvas): fabric panels cut from a roll and sewn, their edges hemmed or sewn into a
sleeve round a rail; the sewn lints (`aicad.kits.sewn.kernel.sewn_lints`) and the fab pack's `sewn.md` and 1:1 cut patterns
(`aicad.kits.sewn.kernel.fab_sewn`) read them.

    from aicad.kits import sewn, weld

    class Seat(Assembly):
        def build(self):
            self.front = weld.tube(...)
            self.back = weld.tube(...)
            self.canvas = sewn.panel(370 * mm, 400 * mm).at(85 * mm, 10.5 * mm, 0 * mm)
            sewn.sleeve(self.canvas, round=self.back)   # its end at own x 0, over the back rail
            sewn.sleeve(self.canvas, round=self.front)  # its end at own x 370

**A panel** (`sewn.panel(length, width, thickness=, hem=, allowance=)`, a `Panel`: `process = "sewn"`, polyester
canvas unless `material=` says otherwise) is the finished panel in its own axes: a cloth `thickness` thick, its
underside on its own y = 0 and its top at y = thickness, `length` along its own +x from 0 and `width` along its own z,
centred on 0. An edge not sleeved is hemmed: a double-fold hem `hem` deep, which takes twice that of cloth (the raw
edge folded under, then again); its two long sides (along x) always are.

**A sleeve** (`sewn.sleeve(panel, round=tube)`) sews one end of the panel into a sleeve round a tube placed by
`weld.tube`: the tube's axis must run along the panel's own z at that end (own x 0 or `length`) and under it, its
inside clear of the tube by at least `GAP_LEAST` (the panel's underside lies at the tube's radius plus that gap above
its axis: place the panel so). The cloth runs over the tube's top, wraps 270deg round it (its inside the tube's radius
plus the gap) and comes back up its inside face to just under the panel (`SLIT` short of it: the stitched joint is not
modelled as one solid), where its edge, `allowance` turned under, is stitched to the panel. Call it after the panel is
placed and before anything reads it (a panel records once).

**What is read** (`pattern`, pure): the cut piece, flat, along its own u (the panel's length, the roll's way when it
fits across the roll) and v (its width): the finished length plus each end's cloth (a sleeve's turned-under allowance,
its wrap round the tube at its mid-thickness and its return leg; a hem's twice its depth), and the finished width plus
twice each side hem's. The pattern's lines (mm, from the cut piece's corner): the cut line (its outline, which the
seam allowances and hems are inside), each fold line (a hem's two folds, a sleeve's turn-under) and each sewing line
(a hem's stitch 2mm inside its inner fold; where a sleeve's folded edge is laid on the panel and stitched).

Typical figures (assumed: no maker's sheet read): a 12oz/yd² cotton or polyester duck is about 407 g/m² and 1mm thick
(so a density of about 0.40 g/cm³, aicad's `polyester_canvas`); canvas rolls come 54 to 60in wide (`ROLL_WIDTH`, 60in:
`[sewn] roll_width`); a home or upholstery sewing pattern's seam allowance is 1/2 to 5/8in (12 to 16mm) and a hem's
double fold 1/2in each.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.core.features import Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, SignedLength, is_quantity, mm, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits import check_call

__all__ = ["GAP_LEAST", "ROLL_WIDTH", "SLIT", "STITCH", "Panel", "panel", "pattern", "sleeve"]

ROLL_WIDTH = 1524.0  # mm: a 60in canvas roll (54 to 60in are sold; typical)
GAP_LEAST = 0.25  # mm: a sleeve's inside clear of its tube by at least this (it slides on)
SLIT = 0.5  # mm: a sleeve's return leg stops this short of the panel's underside (the stitched joint, not modelled)
STITCH = 2.0  # mm: a hem's stitch inside its inner fold
ALONG = 1e-6  # 1 - |cos| between a tube's axis and the panel's own z, under which it runs along it
AT_END = 0.05  # mm: a tube's axis this near a panel's end is at it


class Panel(Part):
    """A sewn fabric panel, the finished panel in its own axes (`aicad.kits.sewn`): `length` along +x from 0, `width`
    along z centred on 0, the cloth `thickness` thick on y 0 to `thickness`; each end (x 0, x `length`) hemmed `hem`
    deep or, by `sewn.sleeve`, sewn into a sleeve round a tube (`sleeves`: `(end, inner radius mm, tube name)` each,
    end 0 or 1); its long sides hemmed `hem` deep; a sleeve's edge turned `allowance` under where it is stitched."""

    process = "sewn"
    material = "polyester_canvas"
    length: Length = 400 * mm
    width: Length = 400 * mm
    thickness: Length = 1 * mm
    hem: SignedLength = 12 * mm
    allowance: Length = 12 * mm
    sleeves: tuple = ()

    def build(self):
        problem = _problem(self)
        if problem is not None:
            raise ModelError(f"sewn.panel: {problem}", path=self.path, code="bad-feature-args",
                             source=self._call_source)
        t, length = self.thickness.value, self.length.value
        ends = {end: ri for end, ri, _ in self.sleeves}
        path = Sketch.path(start=(0 * mm, t * mm)).line_to((length * mm, t * mm))
        if 1 in ends:  # over the tube's top, 270deg clockwise round it, up its inside face, back down and round
            path = _wrap(path, length, ends[1], t, -1)
        else:
            path = path.line_to((length * mm, 0 * mm))
        path = path.line_to((0 * mm, 0 * mm))
        if 0 in ends:
            path = _wrap(path, 0.0, ends[0], t, 1)
        self.cloth = Extrude(path.close().at(0 * mm, 0 * mm, -self.width / 2), self.width)


def _wrap(path, cx: float, ri: float, t: float, side: int):
    """`path` on round a sleeve whose tube's axis is at (`cx`, -`ri`): at the right end (`side` -1, the return leg
    inside, toward -x) from the top's tangent point; at the left end (`side` 1) from the underside's."""
    cy, ro = -ri, ri + t
    p = lambda x, y: (x * mm, y * mm)
    c = p(cx, cy)
    if side < 0:
        return (path.arc_to(p(cx - ro, cy), center=c, ccw=False).line_to(p(cx - ro, -SLIT))
                .line_to(p(cx - ri, -SLIT)).line_to(p(cx - ri, cy)).arc_to(p(cx, 0.0), center=c, ccw=True))
    return (path.arc_to(p(cx + ri, cy), center=c, ccw=True).line_to(p(cx + ri, -SLIT)).line_to(p(cx + ro, -SLIT))
            .line_to(p(cx + ro, cy)).arc_to(p(cx, t), center=c, ccw=False))


def _problem(panel) -> str | None:
    """Why a panel's sizes can't be sewn, or None."""
    for name in ("length", "width", "thickness"):
        q = getattr(panel, name)
        if not (is_quantity(q, "length") and q.value > 0):
            return f"{name}= is a length over 0, got {value_text(q)}"
    for name in ("hem", "allowance"):
        q = getattr(panel, name)
        if not (is_quantity(q, "length") and q.value >= 0):
            return f"{name}= is a length of 0 or more, got {value_text(q)}"
    # what lies on the panel's underside at each end: a sleeve's return leg, else the hem
    legs = {end: ri + panel.thickness.value for end, ri, _ in panel.sleeves}
    reach = sum(legs.get(end, panel.hem.value) for end in (0, 1))
    if reach >= panel.length.value - 1e-6:
        what = "sleeves' return legs" if len(legs) == 2 else "sleeve's return leg and end hem" if legs else "end hems"
        return (f"its {what} ({reach:.3g}mm in from its ends) meet across its {panel.length.value:.4g}mm "
                f"length: lengthen the panel, or give it " + ("smaller tubes" if len(legs) == 2 else "a smaller hem"))
    if 2 * panel.hem.value >= panel.width.value:
        return f"its side hems ({panel.hem.value:g}mm each) meet across its {panel.width.value:g}mm width"
    return None


def panel(length, width, *, thickness=1 * mm, hem=12 * mm, allowance=12 * mm, material=None) -> Panel:
    """A sewn `Panel`, `length` x `width` finished, `thickness` thick (the cloth's), hemmed `hem` deep, a sleeve's edge
    turned `allowance` under; `material` a material name (polyester canvas by default). Place it with `.at(...)` and
    sleeve its ends with `sewn.sleeve`."""
    part = Panel(length=length, width=width, thickness=thickness, hem=hem, allowance=allowance)
    if material is not None:
        if not isinstance(material, str):
            raise ModelError(f"sewn.panel material= is a material name like \"polyester_canvas\", got "
                             f"{value_text(material)}", code="bad-feature-args", source=caller_source())
        object.__setattr__(part, "material", material)
    return part


def sleeve(panel: Panel, *, round: Part, reason: str | None = None) -> Panel:
    """Sew `panel`'s end into a sleeve round the tube `round` (the module's docstring): the tube's axis along the
    panel's own z at one of its ends, its radius plus a gap of at least `GAP_LEAST` under the panel's underside.
    Returns the panel. Refused (`bad-feature-args`): a panel not made by `sewn.panel`, one already recorded, a tube
    not placed by `weld.tube`, a tube whose axis does not run along the panel's end, under it, clear of it and over
    its whole width, or an end sleeved twice."""
    from aicad.kits import _frame_of
    from aicad.kits.weld import Tube, _legs

    source = caller_source()
    check_call("sewn.sleeve", panel, round, reason, source)
    if not isinstance(panel, Panel) or isinstance(panel, PartPattern):
        raise ModelError(f"sewn.sleeve sews a sewn.panel's end round a tube, got {value_text(panel)}",
                         code="bad-feature-args", source=source)
    if panel.__dict__.get("_recorded"):
        raise ModelError(f"sewn.sleeve: {panel.name} is already recorded; sleeve it right after placing it, before "
                         f"anything reads it", code="bad-feature-args", source=source)
    if not isinstance(round, Tube) or "_weld_line" not in round.__dict__:
        raise ModelError(f"sewn.sleeve: {getattr(round, 'name', None) or value_text(round)} is not a tube placed by "
                         f"weld.tube; a sleeve reads where the tube runs", code="bad-feature-args", source=source)
    o, u, v, n = _frame_of(panel.__dict__.get("_placement"))

    def own(p):  # a point of the assembly in the panel's own axes
        d = tuple(a - b for a, b in zip(p, o))
        return tuple(sum(x * y for x, y in zip(d, axis)) for axis in (u, v, n))

    length, half = panel.length.value, panel.width.value / 2
    r = round.od.value / 2
    best = None
    for a, b in _legs(round):
        pa, pb = own(a), own(b)
        d = tuple(q - p for p, q in zip(pa, pb))
        size = math.sqrt(sum(c * c for c in d))
        if size < 1e-9 or 1 - abs(d[2]) / size > ALONG:
            continue
        k = -pa[2] / d[2]
        cx, cy = pa[0] + k * d[0], pa[1] + k * d[1]
        end = 0 if abs(cx) < AT_END else 1 if abs(cx - length) < AT_END else None
        gap = min(abs(cx), abs(cx - length))
        if best is None or gap < best[0]:
            best = (gap, end, cx, cy, sorted((pa[2], pb[2])))
    if best is None:
        raise ModelError(f"sewn.sleeve: {round.name}'s axis does not run along {panel.name}'s own z (its width): a "
                         f"sleeve wraps a tube along the panel's end; turn the panel so its own z lies along the tube",
                         code="bad-feature-args", source=source)
    gap, end, cx, cy, (z0, z1) = best
    if end is None:
        raise ModelError(f"sewn.sleeve: {round.name}'s axis is {gap:.3g}mm from {panel.name}'s nearest end (own x 0 "
                         f"or {length:g}mm, at {cx:.4g}mm): place the panel so its end lies over the tube's axis",
                         code="bad-feature-args", source=source)
    clear = -cy - r
    if clear < GAP_LEAST - 1e-9:
        where = f"{-clear:.3g}mm into its outside" if clear < 0 else f"only {clear:.3g}mm clear of it"
        raise ModelError(f"sewn.sleeve: {panel.name}'s underside is {-cy:.3g}mm over {round.name}'s axis, {where}: "
                         f"place the underside at least {r + GAP_LEAST:.4g}mm over the axis (the tube's radius "
                         f"{r:.4g}mm plus a {GAP_LEAST:g}mm gap, so the sleeve slides on)",
                         code="bad-feature-args", source=source)
    if clear > r:
        raise ModelError(f"sewn.sleeve: {panel.name}'s underside is {-cy:.3g}mm over {round.name}'s axis, its sleeve "
                         f"{clear:.3g}mm clear of the tube (more than its radius): bring the panel down to the tube",
                         code="bad-feature-args", source=source)
    if z0 > -half + 1e-6 or z1 < half - 1e-6:
        raise ModelError(f"sewn.sleeve: {round.name} runs {z0:.4g} to {z1:.4g}mm across {panel.name}, which is "
                         f"{2 * half:g}mm wide (-{half:g} to {half:g}): the sleeve would run off the tube's end; "
                         f"narrow the panel", code="bad-feature-args", source=source)
    if any(e == end for e, _, _ in panel.sleeves):
        raise ModelError(f"sewn.sleeve: {panel.name}'s end at own x {0 if end == 0 else length:g} is sleeved already",
                         code="bad-feature-args", source=source)
    panel.sleeves = (*panel.sleeves, (end, -cy, round.name))
    return panel


def _wrap_length(ri: float, t: float) -> float:
    """The cloth a sleeve takes past the panel's end, along its mid-thickness: the 270deg wrap and the return leg."""
    return 1.5 * math.pi * (ri + t / 2) + (ri - SLIT)


def pattern(panel: Panel) -> dict:
    """The cut piece of `panel` (the module's docstring), mm: `finished` (length, width), `cut` (length, width),
    `area` (mm², the cut piece's), `ends` (each end's `(kind, depth of cloth, tube name or None, inner radius or
    None)`, kind "sleeve" or "hem"), `hem`, `cut_lines`, `fold_lines` and `sew_lines` (`((u0, v0), (u1, v1))` each,
    from the cut piece's corner, u along its length)."""
    length, width, t = panel.length.value, panel.width.value, panel.thickness.value
    h, a = panel.hem.value, panel.allowance.value
    sleeves = {end: (ri, name) for end, ri, name in panel.sleeves}
    ends = []
    for end in (0, 1):
        if end in sleeves:
            ri, name = sleeves[end]
            ends.append(("sleeve", a + _wrap_length(ri, t), name, ri))
        else:
            ends.append(("hem", 2 * h, None, None))
    cut_l, cut_w = length + ends[0][1] + ends[1][1], width + 4 * h
    folds, sews = [], []

    def across(u):  # a line across the piece at u
        return ((u, 0.0), (u, cut_w))

    for end, (kind, depth, _, ri) in enumerate(ends):
        at = (lambda x: x) if end == 0 else (lambda x: cut_l - x)
        if kind == "sleeve":
            folds.append(across(at(a)))  # the edge turned under
            sews.append(across(at(depth + ri + t / 2)))  # where the folded edge lies on the panel, stitched
        elif h > 0:
            folds += [across(at(h)), across(at(2 * h))]
            sews.append(across(at(3 * h - min(STITCH, h / 2))))
    if h > 0:
        for v in (h, 2 * h, cut_w - h, cut_w - 2 * h):
            folds.append(((0.0, v), (cut_l, v)))
        for v in (3 * h - min(STITCH, h / 2), cut_w - 3 * h + min(STITCH, h / 2)):
            sews.append(((0.0, v), (cut_l, v)))
    corners = ((0.0, 0.0), (cut_l, 0.0), (cut_l, cut_w), (0.0, cut_w))
    cuts = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    return {"finished": (length, width), "cut": (cut_l, cut_w), "area": cut_l * cut_w, "ends": ends, "hem": h,
            "cut_lines": cuts, "fold_lines": folds, "sew_lines": sews}


def roll_length(cut: tuple, roll: float) -> float | None:
    """The length of a `roll`-wide roll a cut piece `cut` (length, width) takes, laid the way that takes least (its
    longer side along the roll when the shorter fits across it); None when neither side fits across."""
    lo, hi = sorted(cut)
    if hi <= roll + 1e-9:
        return lo
    if lo <= roll + 1e-9:
        return hi
    return None

from aicad.kits.sewn.sewn_process import PROCESSES  # noqa: E402 (its processes, declared beside it)
from aicad.kits.sewn.sewn_settings import SETTINGS  # noqa: E402 (its settings, declared beside it)
from aicad.kits.sewn import sewn_materials  # noqa: E402 (its materials, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/sewn.kit`
KIT = register(Kit(
    name="sewn", module=__name__, requires=("weld",),
    summary="sewn textiles: fabric panels cut from a roll, hemmed or sewn into a sleeve round a rail",
    processes=PROCESSES, settings=SETTINGS, materials=sewn_materials.MATERIALS))
