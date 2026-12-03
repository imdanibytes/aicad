"""Mortise and tenon joints in the wood kit (`wood.mortise_tenon`, `wood.tenons_meet`): tenons routed,
drawbored or wedged, their pegs and wedges, and where two tenons meet in one mortise. Split out of
`aicad.kits.wood`, which re-exports these names."""
import math
import dataclasses

from aicad.cards._core import Source
from aicad.core.boolean import Cut, Meeting, RegionInfo
from aicad.core.features import Box, Cylinder
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Length, Quantity, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of
from aicad.core.vec import cross as _cross
from .wood_common import _AXES, _EPS, _axis, _clearance, _dedupe, _grain, _p, _q, _sign, _square
from aicad.kits.wood import wood_rules as rules


def _u(axis: int, sign: float = 1.0) -> tuple:
    """The unit vector along `axis`, signed."""
    return tuple(float(sign) if i == axis else 0.0 for i in range(3))


@dataclasses.dataclass(frozen=True)
class _Tenon:
    """A tenon in its leg: the meeting's box, in the leg's own axes (mm): `ins` the axis the rail leaves the leg by
    (`sgn` its side), `tk` across the tenon's thickness, `wd` across its width."""

    ins: int
    sgn: float
    tk: int
    wd: int
    lo: tuple
    hi: tuple

    @property
    def entry(self) -> float:
        """The leg's face the tenon enters by (the rail's shoulder)."""
        return self.hi[self.ins] if self.sgn > 0 else self.lo[self.ins]

    @property
    def end(self) -> float:
        """The tenon's end (the leg's far face, through)."""
        return self.lo[self.ins] if self.sgn > 0 else self.hi[self.ins]

    @property
    def t(self) -> float:
        return self.hi[self.tk] - self.lo[self.tk]

    @property
    def w(self) -> float:
        return self.hi[self.wd] - self.lo[self.wd]

    @property
    def length(self) -> float:
        return self.hi[self.ins] - self.lo[self.ins]

    def mid(self, axis: int) -> float:
        return (self.lo[axis] + self.hi[axis]) / 2

    def into(self, depth: float) -> float:
        """The coordinate along `ins` `depth` into the leg from its face."""
        return self.entry - self.sgn * depth


def _tenon_of(info: RegionInfo, box) -> _Tenon:
    ins = _axis(info.b_rest[0])
    others = [i for i in range(3) if i != ins]
    tk = min(others, key=lambda i: (info.extents[i], i))
    wd = others[0] if others[1] == tk else others[1]
    return _Tenon(ins, _sign(info.b_rest[0]), tk, wd, tuple(box[0]), tuple(box[1]))


@dataclasses.dataclass(frozen=True)
class _Drawbore:
    """A drawbore: the peg's diameter `d` and the tenon's hole's `offset` toward the shoulder (mm)."""

    d: float
    offset: float

    def at(self, length: float) -> float:
        """The leg's hole's centre, from the leg's face (`wood_rules.DRAWBORE_AT`)."""
        return max((rules.DRAWBORE_EDGE + 0.5) * self.d, rules.DRAWBORE_AT * length)


def _tenon_rule(leg: Part, b: str, through: bool, extra: float, drawbore: "_Drawbore | None", wedged: bool):
    a = leg.name

    def rule(info: RegionInfo) -> str | None:
        refused = _square(a, b, info)
        if refused:
            return refused
        if info.kind == "contact":
            return (f"{b} only touches {a}: a mortise and tenon needs {b}'s tenon to reach into {a}; model the tenon on "
                    f"{b}'s end (an Extrude from its end face, about a third of its {_q(info.b_thickness)} thickness "
                    f"and 5 times that long), reaching into {a}")
        if len(info.b_rest) != 1:
            where = ", ".join(info.b_rest) or "no face"
            return (f"{b} does not end in {a} (it runs on past the overlap at {where}): a tenon is on the end of {b}; "
                    f"move {b} so only its tenon reaches into {a}")
        ins = _axis(info.b_rest[0])
        others = [i for i in range(3) if i != ins]
        if all(abs(info.extents[i] - info.b_extents[i]) <= 1e-3 for i in others):
            return (f"{b}'s whole end sits in {a} (its {_q(info.extents[others[0]])} x {_q(info.extents[others[1]])} "
                    f"section, no shoulders): that is a housing, not a tenon; model a tenon narrower than {b} on its "
                    f"end, about a third of its {_q(info.b_thickness)} thickness")
        t = min(info.extents[i] for i in others)
        lo, hi = rules.TENON_THICKNESS
        if not lo * info.b_thickness - _EPS <= t <= hi * info.b_thickness + _EPS:
            return (f"{b}'s tenon is {_q(t)} thick in its {_q(info.b_thickness)} thickness ({t / info.b_thickness:.2f} "
                    f"of it): a tenon is a quarter to a half of its rail (a third typical: "
                    f"{_q(info.b_thickness / 3)}), or the mortise's walls or the tenon break")
        length, across = info.extents[ins], info.a_extents[ins]
        if length >= across - _EPS:
            if not through:
                return (f"{b}'s tenon goes through {a} ({_q(length)}): pass through=True for a through tenon, or "
                        f"shorten it to at most {_q(across - 6 - extra)} ({a}'s {_q(across)} less 6mm, less the "
                        f"mortise's {_q(extra)} past the tenon)")
        elif through:
            return (f"through=True, but {b}'s tenon stops {_q(across - length)} short of {a}'s far face: lengthen it "
                    f"to {_q(across)}, or leave through out")
        elif length + extra > across - 6 + _EPS:
            return (f"{b}'s tenon reaches {_q(length)} into {a}'s {_q(across)}, and its mortise {_q(extra)} further "
                    f"({_q(length + extra)} deep), leaving under 6mm at the mortise's bottom: shorten the tenon to at "
                    f"most {_q(across - 6 - extra)}, or make it a through tenon (through=True)")
        tenon = _tenon_of(info, ((0.0, 0.0, 0.0), info.extents))
        if wedged:
            grain = _grain(leg, info.a_extents)
            if grain != tenon.wd:
                return (f"the wedges spread {b}'s tenon across its {_q(tenon.w)} width (along {a}'s {_AXES[tenon.wd]}),"
                        f" across {a}'s grain (along its {_AXES[grain]}): they would split {a}; turn the tenon so its "
                        f"width runs along {a}'s grain, or leave wedged out")
        if drawbore is not None:
            return _drawbore_refusal(a, b, tenon, drawbore)
        return None
    return rule


def _drawbore_refusal(a: str, b: str, tenon: _Tenon, bore: _Drawbore) -> str | None:

    d, off = bore.d, bore.offset
    lo, hi = rules.DRAWBORE_OFFSETS
    if not lo - _EPS <= off <= hi + _EPS:
        return (f"a drawbore offset of {_q(off)}: {_q(lo)} to {_q(hi)} (typical 1.5mm); less pulls nothing tight, more "
                f"splits the tenon or breaks the peg")
    if d > rules.DRAWBORE_PEG_MAX * tenon.w + _EPS:
        return (f"a {_q(d)} peg in {b}'s {_q(tenon.w)}-wide tenon: at most a third of its width "
                f"({_q(tenon.w / 3)}), or the peg's hole weakens the tenon; use a thinner peg")
    at = bore.at(tenon.length)
    edge = rules.DRAWBORE_EDGE * d
    if at - d / 2 < edge - _EPS:
        return (f"the peg's hole lies {_q(at - d / 2)} from {a}'s face, under its {_q(d)} diameter: the cheek splits "
                f"out; use a thinner peg")
    if at - off - d / 2 < -_EPS:
        return (f"the tenon's hole, {_q(off)} toward the shoulder, breaks through {b}'s shoulder: use a thicker peg "
                f"or a smaller offset")
    left = tenon.length - (at - off) - d / 2
    if left < edge - _EPS:
        return (f"the tenon's hole lies {_q(max(left, 0.0))} from {b}'s tenon's end, under the peg's {_q(d)} "
                f"diameter: the end grain shears out when the peg is driven; lengthen the tenon to at least "
                f"{_q(tenon.length + edge - left)}, or use a thinner peg")
    return None


def _mortise_solids(tenon: _Tenon, leg_box, extra: float, gap: float, routed: bool, wedged: bool) -> list:
    """The mortise in the leg: the tenon's box run `extra` deeper and grown by `gap` on every face; with `routed`,
    its ends round (radius half its thickness); with `wedged`, its ends flared on the far face
    (`wood_rules.WEDGE_FLARE`)."""
    lo, hi = list(tenon.lo), list(tenon.hi)
    if tenon.sgn > 0:
        lo[tenon.ins] -= extra
    else:
        hi[tenon.ins] += extra
    lo, hi = [v - gap for v in lo], [v + gap for v in hi]
    out = []
    if routed:
        r = (hi[tenon.tk] - lo[tenon.tk]) / 2
        a, b = lo[tenon.wd] + r, hi[tenon.wd] - r
        if b - a > _EPS:
            box_lo, box_hi = list(lo), list(hi)
            box_lo[tenon.wd], box_hi[tenon.wd] = a, b
            out.append(("box", tuple(box_lo), tuple(box_hi)))
        for c in (a, b) if b - a > _EPS else ((a + b) / 2,):
            base = _p({tenon.ins: lo[tenon.ins], tenon.wd: c, tenon.tk: (lo[tenon.tk] + hi[tenon.tk]) / 2})
            out.append(("cylinder", base, _u(tenon.ins), r, hi[tenon.ins] - lo[tenon.ins]))
    else:
        out.append(("box", tuple(lo), tuple(hi)))
    if wedged:
        slope, share = rules.WEDGE_FLARE
        depth = (leg_box[1][tenon.ins] - leg_box[0][tenon.ins]) * share
        flare = depth / slope
        far, s = tenon.end, tenon.sgn  # into the leg from its far face is +s
        for side, edge in ((-1.0, lo[tenon.wd]), (1.0, hi[tenon.wd])):
            pts = [(far - s, edge - side * 0.5), (far - s, edge + side * (flare + 1 / slope)),
                   (far + s * depth, edge), (far + s * depth, edge - side * 0.5)]
            out.append(("prism", [_p({tenon.ins: x, tenon.wd: y, tenon.tk: lo[tenon.tk]}) for x, y in pts],
                        _u(tenon.tk, hi[tenon.tk] - lo[tenon.tk])))
    return out


def _rounding_solids(tenon: _Tenon) -> list:
    """What a routed tenon loses: each edge across its width rounded to a half circle (radius half its thickness),
    from 1mm past its end to its shoulder: a strip less the round in it."""
    r = tenon.t / 2
    a, b = sorted((tenon.end - tenon.sgn, tenon.entry))
    out = []
    for side, edge in ((-1.0, tenon.lo[tenon.wd]), (1.0, tenon.hi[tenon.wd])):
        c = edge - side * r
        w0, w1 = sorted((edge + side, c))
        strip = ("box", _p({tenon.ins: a, tenon.wd: w0, tenon.tk: tenon.lo[tenon.tk] - 1}),
                 _p({tenon.ins: b, tenon.wd: w1, tenon.tk: tenon.hi[tenon.tk] + 1}))
        round_ = ("cylinder", _p({tenon.ins: a, tenon.wd: c, tenon.tk: tenon.mid(tenon.tk)}), _u(tenon.ins), r, b - a)
        out.append(("minus", strip, [round_]))
    return out


def _bore_solids(tenon: _Tenon, leg_box, bore: _Drawbore, rail: bool) -> list:
    """A drawbore's hole, across the tenon's cheeks: through the leg (`rail` False), or through the tenon, offset
    toward its shoulder (`rail` True)."""
    at = bore.at(tenon.length) - (bore.offset if rail else 0.0)
    lo, hi = (tenon.lo, tenon.hi) if rail else leg_box
    base = _p({tenon.ins: tenon.into(at), tenon.wd: tenon.mid(tenon.wd), tenon.tk: lo[tenon.tk] - 1})
    return [("cylinder", base, _u(tenon.tk), bore.d / 2, hi[tenon.tk] - lo[tenon.tk] + 2)]


def _peg_frame(tenon: _Tenon, leg_box, bore: _Drawbore) -> tuple:
    """Where the drawbore's peg goes: on the leg's face across the cheeks, on the leg's hole's axis; `n` into the
    leg (the peg's +z), `u` along the tenon."""
    o = _p({tenon.ins: tenon.into(bore.at(tenon.length)), tenon.wd: tenon.mid(tenon.wd),
            tenon.tk: leg_box[0][tenon.tk]})
    n, u = _u(tenon.tk), _u(tenon.ins)
    return o, u, _cross(n, u), n


def _peg_trim(tenon: _Tenon, leg_box, bore: _Drawbore, length: float) -> "list | str":
    """What the peg's blank loses: past the leg's far face across the cheeks (the peg cut flush)."""
    across = leg_box[1][tenon.tk] - leg_box[0][tenon.tk]
    if across > length + _EPS:
        return (f"the leg is {_q(across)} across the peg, longer than the peg's {_q(length)} blank: drawbore a "
                f"thinner leg")
    x, y = tenon.into(bore.at(tenon.length)), tenon.mid(tenon.wd)
    r = bore.d / 2 + 1
    start = leg_box[0][tenon.tk]
    return [("box", _p({tenon.ins: x - r, tenon.wd: y - r, tenon.tk: leg_box[1][tenon.tk]}),
             _p({tenon.ins: x + r, tenon.wd: y + r, tenon.tk: start + length + 1}))]


def _kerfs(tenon: _Tenon) -> list:
    """The wedges' kerfs' middles across the tenon's width (`wood_rules.WEDGE_KERF_AT`)."""
    inset = rules.WEDGE_KERF_AT * tenon.w
    return [tenon.lo[tenon.wd] + inset, tenon.hi[tenon.wd] - inset]


def _wedge_sizes(tenon: _Tenon, leg_box) -> tuple[float, float]:
    """`(length, head)`: a wedge as long as its kerf is deep, its head the kerf and the flare it spreads."""
    slope, share = rules.WEDGE_FLARE
    flare = (leg_box[1][tenon.ins] - leg_box[0][tenon.ins]) * share / slope
    return rules.WEDGE_KERF_DEPTH * tenon.length, rules.WEDGE_KERF + flare


def _kerf_solids(tenon: _Tenon) -> list:
    """The saw kerfs in the tenon's end: each `WEDGE_KERF` wide, across its thickness, two thirds of its length."""
    deep = rules.WEDGE_KERF_DEPTH * tenon.length
    a, b = sorted((tenon.end - tenon.sgn, tenon.end + tenon.sgn * deep))
    half = rules.WEDGE_KERF / 2
    return [("box", _p({tenon.ins: a, tenon.wd: c - half, tenon.tk: tenon.lo[tenon.tk] - 1}),
             _p({tenon.ins: b, tenon.wd: c + half, tenon.tk: tenon.hi[tenon.tk] + 1})) for c in _kerfs(tenon)]


def _wedge_frame(tenon: _Tenon, i: int) -> tuple:
    """Where wedge `i` goes: its head on the leg's far face, in its kerf; `u` into the tenon (its length), `v` across
    the kerf (the way it spreads), `n` across the tenon's thickness, from its cheek."""
    u, v = _u(tenon.ins, tenon.sgn), _u(tenon.wd)
    n = _cross(u, v)
    start = tenon.lo[tenon.tk] if n[tenon.tk] > 0 else tenon.hi[tenon.tk]
    return _p({tenon.ins: tenon.end, tenon.wd: _kerfs(tenon)[i], tenon.tk: start}), u, v, n


def _wedge_trim(tenon: _Tenon, leg_box, i: int, blank: float) -> "list | str":
    """What wedge `i`'s blank loses: all but the wedge (a triangle in the kerf's plane, its head on the far face,
    through the tenon's thickness)."""
    (o, u, v, n), (length, head) = _wedge_frame(tenon, i), _wedge_sizes(tenon, leg_box)
    if max(length, head, tenon.t) > blank - _EPS:
        return (f"a wedge {_q(length)} long, its head {_q(head)}, {_q(tenon.t)} thick, is past its {_q(blank)} "
                f"blank: wedge a smaller tenon")
    corners = [tuple(o[k] + x * u[k] + y * v[k] + z * n[k] for k in range(3))
               for x in (0.0, blank) for y in (-blank / 2, blank / 2) for z in (0.0, blank)]
    lo = tuple(min(c[k] for c in corners) for k in range(3))
    hi = tuple(max(c[k] for c in corners) for k in range(3))
    c = _kerfs(tenon)[i]
    pts = [_p({tenon.ins: tenon.end, tenon.wd: c - head / 2, tenon.tk: tenon.lo[tenon.tk]}),
           _p({tenon.ins: tenon.end, tenon.wd: c + head / 2, tenon.tk: tenon.lo[tenon.tk]}),
           _p({tenon.ins: tenon.end + tenon.sgn * length, tenon.wd: c, tenon.tk: tenon.lo[tenon.tk]})]
    return [("minus", ("box", lo, hi), [("prism", pts, _u(tenon.tk, tenon.t))])]


class Peg(Part):
    """A drawbore's peg: a hardwood dowel, its grain along it (z), bought by the metre and cut to the leg's thickness
    (`wood.mortise_tenon(..., drawbore=)` places it, its blank `length` long, and cuts it flush with the leg)."""

    process = "none"
    grain = "z"
    diameter: Length = 10 * mm
    length: Length = 400 * mm  # the blank, before the kit cuts it to the leg
    bought_source = Source("a hardwood dowel", "a riven or turned hardwood dowel rod (oak, ash), sold by the metre",
                           "typical", note="cut to the leg's thickness, its leading end tapered to start it in the "
                                           "offset hole")

    def build(self):
        self.dowel = Cylinder(self.diameter / 2, self.length)


class Wedge(Part):
    """A wedge driven into a kerf in a through tenon's end (`wood.mortise_tenon(..., wedged=True)` places it in a
    `blank`-sized block and cuts the wedge from it). Shop-made from an offcut of the joint's wood, its grain along
    its length (x, the way it is driven)."""

    process = "wood"
    grain = "x"
    blank: Length = 300 * mm

    def build(self):
        self.stock = Box(self.blank, self.blank, self.blank).at(self.blank / 2, 0 * mm, 0 * mm)


def _drawbore_of(drawbore, source: str | None) -> "_Drawbore | None":

    if drawbore is None:
        return None
    if isinstance(drawbore, (tuple, list)) and len(drawbore) == 2:
        d, off = drawbore
    else:
        d, off = drawbore, rules.DRAWBORE_OFFSET * mm
    dv = to_mm(d, "wood.mortise_tenon drawbore diameter", source)
    ov = to_mm(off, "wood.mortise_tenon drawbore offset", source)
    if not dv > 0:
        raise ModelError(f"wood.mortise_tenon() drawbore={value_text(drawbore)}: a peg's diameter is more than 0mm "
                         f"(drawbore=10*mm, or the diameter and the offset: (10*mm, 1.5*mm))",
                         code="bad-feature-args", source=source)
    return _Drawbore(dv, ov)


def mortise_tenon(a: Part, b: Part, *, clearance: Quantity = 0 * mm, through: bool = False, glued: bool = True,
                  extra: Quantity | None = None, routed: bool = False, drawbore=None, wedged: bool = False,
                  reason: str | None = None) -> KitJoint:
    """A mortise and tenon: `b` (a rail, an apron) carries its tenon,
    modelled on its own end, reaching into `a` (a leg, a stile); the
    mortise is cut in `a` from the overlap, grown by `clearance` on every
    face (0: the tenon's exact size, glued).

    Model the tenon on the rail: an `Extrude` of `Sketch.rect(width,
    thickness)` from its end face, about a third of its thickness (a
    quarter to a half), 5 times its thickness long or more, leaving
    shoulders round it; size the rail so its shoulders sit on the leg's
    face. Two rails meeting in one leg: offset their tenons so they pass
    (each centred in its own rail, the rails set back from the leg's
    faces), or mitre or shorten them where they meet (`wood.tenons_meet`).

    `extra`: the mortise runs this much deeper than a blind tenon, for the
    glue and the chips (default `wood_rules.MORTISE_EXTRA`, 2mm, typical);
    0 on a through tenon. The 6mm left at the mortise's bottom is read
    under the mortise. `routed=True`: the mortise's ends are round (a
    router's or a hollow-chisel mortiser's, radius half the tenon's
    thickness), and the tenon's edges are rounded to match (the rail is cut
    by what the round leaves); the default is a mortise squared by chisel.

    `drawbore=`: the peg's diameter (`10*mm`), or its diameter and offset
    (`(10*mm, 1.5*mm)`; default 1.5mm, typical 1 to 3mm): a hole across the
    mortise's cheeks through the leg, a third of the tenon's length from the
    leg's face (at least 1.5 diameters), and one through the tenon offset
    toward its shoulder, so the driven peg pulls the shoulder tight. The
    holes are cuts of their own (`<name>_<leg>_bore`, `<name>_<rail>_bore`),
    so a drawing reads each a round. The kit places the peg (`<name>_peg`, a
    `wood.Peg`, cut flush with the leg); it overlaps the tenon by the offset
    by design (not a `parts-overlap`).

    `wedged=True` (with `through=True`): two saw kerfs across the tenon's
    end, a quarter of its width in from each edge and two thirds of its
    length deep, each with a `wood.Wedge` driven in (`<name>_wedge_0`,
    `_1`; each overlaps its kerf by the spread, by design), and the
    mortise's ends flared on the far face 1:8 over a third of its depth
    (`wood_rules.WEDGE_FLARE`), so the spread tenon cannot pull out.

    When: a table's apron into its legs, a frame's rails into its stiles,
    a chair: the strongest joint of a rail to a post (long grain glued to
    long grain on the tenon's cheeks). `through=True`: the tenon comes
    out of the leg's far face (wedged, or shown). `glued=False`: a dry or
    pegged joint (`wood.checks` reads no glue line).

    Refused (`bad-joinery`): boards not square to each other; a rail
    that only touches (no tenon modelled); a rail that runs on past the
    leg; a rail's whole end in the leg (no shoulders: a housing); a tenon
    thinner than a quarter or thicker than half its rail; a tenon that
    goes through without `through=True` (or stops short with it), or a
    mortise that leaves under 6mm at its bottom; a peg over a third of the
    tenon's width, a hole nearer the tenon's end or the leg's face than the
    peg's diameter, an offset outside 0.5 to 3mm; wedges that would spread
    the tenon across the leg's grain (they split it). Refused
    (`bad-feature-args`): `wedged` without `through`, or with `routed` (a
    wedged mortise's ends are chopped and flared by chisel); `extra` on a
    through tenon, or negative.

    `wood.checks(self)` checks each one: the tenon's grain runs along it
    (else it snaps across), its glue line across the grain, its length
    (under 5 times its thickness warns `wood-tenon`), and that it does not
    meet another tenon in the same leg (`wood.tenons_meet`)."""
    source = caller_source()
    check_call("wood.mortise_tenon", a, b, reason, source)
    gap = _clearance(clearance, "wood.mortise_tenon", source)
    for name, value in (("through", through), ("glued", glued), ("routed", routed), ("wedged", wedged)):
        if not isinstance(value, bool):
            raise ModelError(f"wood.mortise_tenon() {name}={value_text(value)}: True or False", code="bad-feature-args",
                             source=source)
    if extra is None:
        deeper = 0.0 if through else rules.MORTISE_EXTRA
    else:
        deeper = to_mm(extra, "wood.mortise_tenon extra", source)
        if deeper < 0 or (through and deeper > 0):
            why = "is negative" if deeper < 0 else "on a through tenon: its mortise goes through the leg"
            raise ModelError(f"wood.mortise_tenon() extra={value_text(extra)} {why}: extra is how much deeper a blind "
                             f"mortise runs than its tenon, 0mm or more (typical 2mm)", code="bad-feature-args",
                             source=source)
    if wedged and (not through or routed):
        why = ("needs through=True: the wedges are driven into the tenon's end on the leg's far face" if not through
               else "and routed=True: a wedged mortise's ends are chopped and flared by chisel; leave routed out")
        raise ModelError(f"wood.mortise_tenon() wedged=True {why}", code="bad-feature-args", source=source)
    bore = _drawbore_of(drawbore, source)
    m = Meeting(a, b, rule=_tenon_rule(a, b.name, through, deeper, bore, wedged))
    key = (f"extra={deeper:g}, clearance={gap:g}, routed={routed}, wedged={wedged}, "
           f"drawbore={None if bore is None else (bore.d, bore.offset)}")

    def tenon(g) -> _Tenon:
        return _tenon_of(g.info, g.box)

    plain = deeper == 0 and not routed and not wedged
    if plain:
        leg_cut = Cut(a, by=m, clearance=gap * mm)  # the overlap itself, grown, as before round two
    else:
        leg_cut = Cut(a, by=m.made(lambda g: _mortise_solids(tenon(g), g.a_box, deeper, gap, routed, wedged),
                                   "mortise", key))
    rail = []
    if routed:
        rail.append(m.made(lambda g: _rounding_solids(tenon(g)), "rounded", key))
    if wedged:
        rail.append(m.made(lambda g: _kerf_solids(tenon(g)), "kerfs", key))
    nodes = {"meeting": m, role_of(a): leg_cut}
    related: list = []  # W1: its peg and wedges in the tenon, by design (`KitJoint.relations`)
    if rail:
        nodes[role_of(b)] = Cut(b, by=rail)
    if bore is not None:  # the peg's holes, cuts of their own: a drawing reads each a round, the mortise its slot
        nodes[f"{role_of(a)}_bore"] = Cut(a, by=m.made(lambda g: _bore_solids(tenon(g), g.a_box, bore, False),
                                                       "peg_hole", key))
        nodes[f"{role_of(b)}_bore"] = Cut(b, by=m.made(lambda g: _bore_solids(tenon(g), g.a_box, bore, True),
                                                       "peg_hole", key))
        peg = Peg(diameter=bore.d * mm, designation=f"hardwood dowel {bore.d:g}mm, cut to the leg").on(
            m.frame_at(lambda g: _peg_frame(tenon(g), g.a_box, bore), "peg", key))
        peg.record()
        related.append(("peg", b, "drawbored"))  # it pulls the tenon's offset hole to its own: by design
        nodes["peg"] = peg
        nodes["peg_cut"] = lambda: Cut(peg, by=m.made(
            lambda g: _peg_trim(tenon(g), g.a_box, bore, peg.length.value), "peg_trim", key))
    if wedged:
        for i in range(2):
            wedge = Wedge().on(m.frame_at(lambda g, i=i: _wedge_frame(tenon(g), i), f"wedge_{i}", key))
            wedge.record()
            related.append((f"wedge_{i}", b, "wedged"))  # driven into its kerf, it spreads the tenon
            nodes[f"wedge_{i}"] = wedge
            nodes[f"wedge_{i}_cut"] = (lambda w=wedge, i=i: Cut(w, by=m.made(
                lambda g: _wedge_trim(tenon(g), g.a_box, i, w.blank.value), f"wedge_{i}_trim", key)))
    return KitJoint("wood.mortise_tenon", reason, nodes, source,
                    {"a": a.name, "b": b.name, "clearance": gap * mm, "through": through, "glued": glued,
                     "extra": deeper * mm, "routed": routed, "wedged": wedged,
                     "drawbore": None if bore is None else (bore.d * mm, bore.offset * mm)}, relations=tuple(related))


def _apart(lo1, hi1, lo2, hi2) -> float:
    """How far apart two boxes are along the axis that parts them most (negative: they overlap on every axis)."""
    return max(max(lo1[i], lo2[i]) - min(hi1[i], hi2[i]) for i in range(3))


def _clip(poly: list, keep) -> list:
    """`poly` (2D points) clipped to the side where `keep(point)` (a linear function) is 0 or less."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = keep(p), keep(q)
        if fp <= 0:
            out.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            s = fp / (fp - fq)
            out.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
    return out


def _meet_solids(mine, other, how: str, gap: float, second: bool, names: tuple) -> "list | str":
    """What one tenon loses where it meets the other in their leg (`mine`, `other`: the two meetings'
    `RegionGeometry`, in the leg's axes): `how="mitre"`, the part of it past the plane that bisects their two
    directions, less half the gap; `"shorten"`, the second tenon's end, back to `gap` clear of the first."""
    me, it = _tenon_of(mine.info, mine.box), _tenon_of(other.info, other.box)
    (lo1, hi1), (lo2, hi2) = mine.box, other.box
    apart = _apart(lo1, hi1, lo2, hi2)
    near = max(gap, rules.TENON_GAP)
    if apart >= near - _EPS:
        return (f"{names[0]}'s and {names[1]}'s tenons do not meet ({_q(apart)} apart, {_q(near)} or more): "
                f"leave wood.tenons_meet out")
    # my tenon's box, run on 1mm into the leg's air past every face but the one its rail enters by
    lo, hi = [v - 1.0 for v in lo1], [v + 1.0 for v in hi1]
    if me.sgn > 0:
        hi[me.ins] = me.entry
    else:
        lo[me.ins] = me.entry
    if me.ins == it.ins and me.sgn == it.sgn:
        return (f"{names[0]}'s and {names[1]}'s tenons enter their leg from the same face: they lie "
                f"side by side, not end to end, so neither mitring nor shortening parts them; move one rail")
    if how == "shorten":
        if not second:
            return []
        i = me.ins
        plane = hi2[i] + gap if me.sgn > 0 else lo2[i] - gap
        left = (me.entry - plane) * me.sgn
        if left <= _EPS:
            return (f"shortened to clear {names[0]}'s tenon by {_q(gap)}, {names[1]}'s tenon would be gone: mitre "
                    f"them (how=\"mitre\"), or move one rail")
        if me.sgn > 0:
            hi[i] = plane
        else:
            lo[i] = plane
        if hi[i] - lo[i] <= _EPS:
            return []
        return [("box", tuple(lo), tuple(hi))]
    d1, d2 = _u(me.ins, me.sgn), _u(it.ins, it.sgn)
    n = [a - b for a, b in zip(d1, d2)]
    size = math.sqrt(sum(c * c for c in n))
    n = [c / size for c in n]
    c = [(max(lo1[k], lo2[k]) + min(hi1[k], hi2[k])) / 2 for k in range(3)]
    p = me.ins
    q = it.ins if it.ins != me.ins else next(k for k in range(3) if k != me.ins)
    r = 3 - p - q

    def keep(pt):  # 0 or less: a point my tenon loses
        return n[p] * (pt[0] - c[p]) + n[q] * (pt[1] - c[q]) - gap / 2

    rect = [(lo[p], lo[q]), (hi[p], lo[q]), (hi[p], hi[q]), (lo[p], hi[q])]
    poly = _dedupe(_clip(rect, keep))
    if len(poly) < 3:
        return []
    if all(keep(v) <= _EPS for v in rect):
        return (f"mitred at the bisector, {names[1] if second else names[0]}'s tenon would be cut away whole: shorten "
                f"the other instead (how=\"shorten\"), or move one rail")
    pts = [_p({p: x, q: y, r: lo[r]}) for x, y in poly]
    return [("prism", pts, _u(r, hi[r] - lo[r]))]


def tenons_meet(j1: KitJoint, j2: KitJoint, *, how: str = "mitre", gap: Quantity | None = None,
                reason: str | None = None) -> KitJoint:
    """Two mortise and tenon joints into the same leg whose tenons collide (two aprons into a corner leg, their
    tenons long enough to meet): `how="mitre"` cuts both tenons' ends at the plane that bisects their two directions,
    each short of it by half of `gap`; `how="shorten"` cuts back the second's end (`j2`'s) to `gap` clear of the
    first (default `gap` 1mm, typical: `wood_rules.TENONS_MEET_GAP`). The leg's mortises stay as cut.

    Assigned (`self.tm = wood.tenons_meet(self.mt_0s, self.mt_0w)`, after both joints), it registers `tm_<rail>`
    for each rail it cuts. `wood.checks(self)` reads each tenon's length as cut (a shortened tenon under 5 times its
    thickness warns `wood-tenon`) and fails tenons in one leg that still collide or come within 0.5mm.

    Refused (`bad-joinery`, at this call): tenons that do not meet; tenons from the same face (side by side); a cut
    that would take a whole tenon. Refused (`bad-feature-args`): joints that are not `wood.mortise_tenon`, not yet
    assigned, or not into the same leg; `how` not "mitre" or "shorten"; a negative gap."""
    source = caller_source()
    for j in (j1, j2):
        if not isinstance(j, KitJoint) or j.call != "wood.mortise_tenon" or j.kit is None:
            raise ModelError(f"wood.tenons_meet() takes two assigned wood.mortise_tenon joints (self.mt_0s, "
                             f"self.mt_0w), got {value_text(j)}", code="bad-feature-args", source=source)
    if j1 is j2 or j1.args["a"] != j2.args["a"] or j1.args["b"] == j2.args["b"]:
        raise ModelError(f"wood.tenons_meet({j1.kit.name}, {j2.kit.name}): two joints of different rails into the "
                         f"same leg ({j1.args['a']}'s and {j2.args['a']}'s)", code="bad-feature-args", source=source)
    if how not in ("mitre", "shorten"):
        raise ModelError(f"wood.tenons_meet() how={value_text(how)}: \"mitre\" (both ends at the bisector) or "
                         f"\"shorten\" (the second cut back)", code="bad-feature-args", source=source)
    space = rules.TENONS_MEET_GAP if gap is None else to_mm(gap, "wood.tenons_meet gap", source)
    if space < 0:
        raise ModelError(f"wood.tenons_meet() gap={value_text(gap)} is negative: the space left between the tenons, "
                         f"0mm or more", code="bad-feature-args", source=source)
    from aicad.core.part import _recording

    here = _recording.get()
    r1, r2 = (getattr(here, j.args["b"], None) if here is not None else None for j in (j1, j2))
    check_call("wood.tenons_meet", r1, r2, reason, source)
    m1, m2 = j1.nodes["meeting"], j2.nodes["meeting"]
    names = (r1.name, r2.name)
    key = f"how={how}, gap={space:g}, first={j1.kit.name}, second={j2.kit.name}"
    nodes = {}
    if how == "mitre":
        nodes[role_of(r1)] = Cut(r1, by=m1.made(lambda g: _meet_solids(g, g.also[0], how, space, False, names),
                                                "met", key, also=[m2]))
    nodes[role_of(r2)] = Cut(r2, by=m2.made(lambda g: _meet_solids(g, g.also[0], how, space, True, names),
                                            "met", key, also=[m1]))
    return KitJoint("wood.tenons_meet", reason, nodes, source,
                    {"leg": j1.args["a"], "first": j1.kit.name, "second": j2.kit.name, "how": how, "gap": space * mm})
