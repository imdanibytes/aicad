"""The wood kit's checks (`aicad.kits.wood.checks`, `wood.movement_ok`), measured on the placed bodies of the checking
assembly's children, each part a board whose grain runs along its `grain` axis (else its longest; `aicad.processes.wood.wood_rules`).

**A glued joint** (`run_joint`): the joint's region (its meeting's overlap or contact, in its `a`'s axes) is read
along each of its three axes: an axis along which one part moves with the seasons (across its grain: its width's or
its thickness's coefficient) and the other does not (along its grain, or an engineered sheet) is glued across the
grain. The widest such extent over `CROSS_GRAIN_WIDTH` (100mm) fails: the wood splits or the glue line lets go
(`aicad.processes.wood.wood_rules.CROSS_GRAIN`); the message gives how far the moving part moves over it in a year. A mortise and
tenon's rail must have its grain along the tenon (the axis its rail leaves the leg by), else it is a short-grain
tenon and fails; a tenon shorter than 5 times its thickness passes with the warning `wood-tenon` (its length read
from the rail as built where `wood.tenons_meet` cut its end). Its tenon, as built, is read against every other tenon
in the same leg (`WoodJoint.others`): sharing volume, or closer than `wood_rules.TENON_GAP` (0.5mm), fails, naming
`wood.tenons_meet` as the fix. A dovetail's check names its layout (its tails, slope and pins), as the kit cut it.

**A glued tenon's width** (round two): a mortise and tenon also reports how far its tenon moves across its glued width
(the widest extent of the region along which the rail moves and the leg does not) over the year, and warns
`wood-tenon-width` over `GLUE_MOVE` (1mm, `aicad.processes.wood.wood_rules.GLUE_MOVEMENT`).

**Movement** (`run_movement`): the board's width axis (across its grain, the wider) must lie along one of the
assembly's axes; its thickness is moved too when it lies along another (else the message says it was not). Each part
moves, along each assembly axis and in each season (the dampest, the driest), by a `_Line`: `off + e (x - f)` at `x`
in its own span, `e` its strain across its grain that way (the Wood Handbook's ΔD = D·C·ΔMC,
`aicad.processes.wood.wood_rules.Season.strains`), `f` its fixed line:

- the board: across its width about the middle of its width (or `fixed_at`'s middle); in its thickness from the face
  it rests on (a holder beyond that face meeting it: a top on its aprons), lifted or dropped with what it rests on
  (the most), else about its middle; along its grain not at all;
- each holder that is solid wood (`process = "wood"`, a species that moves): across its own grain about the middle
  of its glued wood kit joints' regions (`_glued_boxes`: an apron's tenons), else of the other holders within it (a
  breadboard's pegs), else its middle; a holder within the board's thickness (a breadboard on its tongue) rides on
  the board there, at its fixed line;
- each carried part: with the board where it meets it (its middle, held to the board's span: a button screwed under
  a top moves with the top's underside), and about that place itself when it is solid wood.

Every holder is grown into a zone by the most anything moves; the board's material in that zone is cut into slices,
each moved by its movement relative to the holder's: across the width at most `SLICE` wide, split at the fixed line,
each by its end that moves further (round one's rule); in the thickness and along the grain at most `FINE` wide, cut
at the holder's flat walls square to the axis, each slice's faces toward +axis by its upper end's and those toward
-axis by its lower end's (exact at a wall, within `FINE` times the strain elsewhere). A carried part moves whole
across the width, by its middle's; in the other axes its part in the zone is sliced as the board's. A moved piece that
shares more volume with the holder than it did at rest is blocked: the check fails, naming the holder, the axis, which
way, how far it must move and how far it can (found by halving). A carried part that reaches into a holder at rest (a
button's tongue in its groove) must keep `bite` in it along each axis it enters by (it crosses one face of the
holder's box), in both seasons."""
import math
from dataclasses import dataclass

from OCP.gp import gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.processes.wood import wood_rules as rules
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.boolean import _bounds, _make_box, meeting_result
from aicad.kernel.faces import faces_of, volume
from aicad.kernel.nondestructive import nd_common
from aicad.processes.wood.kernel.wood_lints import describe

SLICE = 25.0  # mm: the widest slice of the board moved as one across its width
FINE = 2.0  # mm: the widest slice moved as one in the thickness and along the grain
TOL = 1e-3  # mm³: a moved piece sharing this much more with a holder than at rest is blocked
_AXES = "xyz"


def _rotate(placement, v) -> tuple:
    if placement is None:
        return tuple(float(c) for c in v)
    out = gp_Vec(*v).Transformed(placement)
    return (out.X(), out.Y(), out.Z())


def _unit(i: int) -> tuple:
    return tuple(1.0 if j == i else 0.0 for j in range(3))


def _world_axis(placement, i: int) -> tuple:
    return _rotate(placement, _unit(i))


def _board(built, profile) -> dict:
    """`describe` of a built part, as modelled (its `local_body`)."""
    return describe(built.part, built.local_body.shape, profile)


def _coeff_along(d: dict, axis: int) -> float:
    """A described board's coefficient along its own `axis`."""
    sp = d["species"]
    if sp is None:
        return 0.0
    return rules.across_coefficient(sp, d["sawn"], d["grain"], d["extents"], axis)


def _common_volume(a, b) -> float:
    op = nd_common(a, b)  # a holder's or a carried part's body is shared by its pattern's instances
    if not op.IsDone():
        return 0.0
    shape = op.Shape()
    return volume(shape) if faces_of(shape) else 0.0


def run_joint(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result
    from aicad.profile import active_profile

    profile = active_profile()
    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    result = meeting_result(node, decl.meeting)
    if result is None:
        return _result(node, decl, FAIL, f"{decl.label}: its meeting was not evaluated")
    da, db = _board(a, profile), _board(b, profile)
    season = rules.season(profile)
    lo, hi = result.box
    ext = [h - l for l, h in zip(lo, hi)]
    rel = result.b_relative  # b's placement in a's frame
    inv = rel.Inverted()
    problems, notes, worst = [], [], (0.0, None)
    for i in range(3):
        ca = _coeff_along(da, i)
        vb = _rotate(inv, _unit(i))  # a's axis i in b's own axes
        j = max(range(3), key=lambda k: abs(vb[k]))
        cb = _coeff_along(db, j)
        if (ca > 0) == (cb > 0) or ext[i] <= 1e-6:
            continue
        mover, c = (decl.a.name, ca) if ca > 0 else (decl.b.name, cb)
        moves = ext[i] * c * season.swing
        if ext[i] > worst[0]:
            worst = (ext[i], (mover, moves))
    if worst[1] is not None:
        width, (mover, moves) = worst
        text = (f"glued {width:.0f}mm across {mover}'s grain (along the other's), where {mover} moves {moves:.2g}mm "
                f"over the year ({season.text()})")
        if width > rules.CROSS_GRAIN_WIDTH + 1e-6:
            problems.append(f"{text}: over {rules.CROSS_GRAIN_WIDTH:.0f}mm ({rules.CROSS_GRAIN.title.split(' (')[0]}: "
                            f"a rigid fixing at most 50mm either side of its middle) the wood splits or the glue "
                            f"line lets go; float it (a groove, unglued; buttons; elongated holes), or split it "
                            f"into narrower joints (twin tenons)")
        else:
            notes.append(text)
    else:
        notes.append("long grain to long grain (no glue line across the grain)")
    warns, measured, expected = None, None, None
    if decl.kind == "wood.dovetail":
        notes.append(_dovetail_text(result.info, decl))
    if decl.kind == "wood.mortise_tenon":
        info = result.info
        ins = _AXES.index(info.b_rest[0][1]) if info.b_rest else None
        if ins is not None:
            vb = _rotate(inv, _unit(ins))
            j = max(range(3), key=lambda k: abs(vb[k]))
            others = [k for k in range(3) if k != ins]
            t = min(ext[k] for k in others)
            length = ext[ins]
            tenon = _tenon(b, rel, (lo, hi)) if decl.cut_back or decl.others else None
            cut = decl.cut_back and tenon is not None
            if cut:  # wood.tenons_meet cut its end: read it as cut, at its longest
                t_lo, t_hi = _bounds(tenon)
                length = t_hi[ins] - t_lo[ins]
            clashes, clear = _tenons_meeting(node, decl, tenon, a)
            problems += clashes
            measured, expected = f"{length:.3g}mm", f">= {rules.TENON_LENGTH * t:.3g}mm"
            if j != db["grain"]:
                problems.append(f"{decl.b.name}'s grain runs along its {_AXES[db['grain']]}, across its tenon (which "
                                f"leaves along its {_AXES[j]}): a short-grain tenon snaps along the grain; turn "
                                f"{decl.b.name}'s grain along its length (grain = \"{_AXES[j]}\")")
            notes.append(f"its tenon {t:.3g} x {max(ext[k] for k in others):.3g}mm, {length:.3g}mm long"
                         + (" at its longest, its end cut where it meets another (wood.tenons_meet)" if cut else ""))
            extra = decl.args.get("extra")
            routed = "routed (round ends, the tenon's edges rounded to match), " if decl.args.get("routed") else ""
            if extra is not None and extra.value > 0:
                notes.append(f"its mortise {routed}{extra.value:g}mm deeper ({ext[ins] + extra.value:.3g}mm)")
            elif routed:
                notes.append(f"its mortise {routed[:-2]}")
            notes += clear
            if length < rules.TENON_LENGTH * t - 1e-6:
                warns = "wood-tenon"
                notes.append(f"shorter than {rules.TENON_LENGTH:g} times its thickness ({rules.TENON_LENGTH * t:.3g}mm; "
                             f"{rules.TENONS.title.split(' (')[0]}): a short tenon levers out of its mortise; lengthen "
                             f"it, or allow('wood-tenon', reason=...)")
    if decl.kind == "wood.mortise_tenon":  # round two: the tenon's own movement across its glue line
        warns = _tenon_width(decl, da, db, ext, inv, season, notes, warns)
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)}", measured, expected)
    return _result(node, decl, PASS, f"{decl.label}: {'; '.join(notes)}", measured, expected, warns=warns)


def _tenon_width(decl, da: dict, db: dict, ext: list, inv, season, notes: list, warns: str | None) -> str | None:
    """A glued mortise and tenon's tenon (on `decl.b`) moving across its glued width: its widest extent of the region
    (`ext`, in `decl.a`'s axes; `inv` takes them to `b`'s) along which `b` moves with the seasons and `a` does not
    (along `a`'s grain), and how far `b` moves over it in a year, added to `notes`; over `rules.GLUE_MOVE` (1mm,
    `rules.GLUE_MOVEMENT`) it warns `wood-tenon-width` (a second warning after `wood-tenon` is said, and allowed
    with it). Returns the check's warning code."""
    best = None
    for i in range(3):
        vb = _rotate(inv, _unit(i))
        j = max(range(3), key=lambda k: abs(vb[k]))
        cb = _coeff_along(db, j)
        if _coeff_along(da, i) == 0 and cb > 0 and ext[i] > 1e-6 and (best is None or ext[i] > best[0]):
            best = (ext[i], ext[i] * cb * season.swing)
    if best is None:
        return warns
    width, moves = best
    text = (f"its tenon moves {moves:.2g}mm across its {width:.3g}mm glued width over the year (under "
            f"{rules.GLUE_MOVE:g}mm)")
    if moves <= rules.GLUE_MOVE + 1e-9:
        notes.append(text)
        return warns
    text = (f"its tenon moves {moves:.2g}mm across its {width:.3g}mm glued width over the year: over "
            f"{rules.GLUE_MOVE:g}mm ({rules.GLUE_MOVEMENT.title}, typical) the glue line shears or the cheek splits; "
            f"split it into twin tenons (each under {width * rules.GLUE_MOVE / moves:.3g}mm wide), or "
            f"allow('wood-tenon-width', reason=...)")
    if warns is None:
        notes.append(text)
        return "wood-tenon-width"
    notes.append(f"{text} (also wood-tenon-width: allow('{warns}', ...) covers it with this check)")
    return warns


def _dovetail_text(info, decl) -> str:
    """How a dovetail was laid out: its tails, slope and pins (and lap), as the kit cut it."""
    from aicad.kits.wood import _dovetail_layout

    args = decl.args
    run = float(str(args.get("slope", "1:8")).split(":")[1])
    lap = args.get("lap")
    t = _dovetail_layout(info, decl.a, decl.b.name, args.get("count"), run, bool(args.get("half_blind")),
                         None if lap is None else lap.value)
    if isinstance(t, str):  # the rule refused it already; nothing was cut
        return t
    kind = f"half-blind, a {t.lap:.3g}mm lap" if t.lap > 0 else "through"
    return (f"{t.n} tails at 1:{t.run:g} ({kind}), each {t.tail:.3g}mm at its widest, its pins {t.pin:.3g}mm at their "
            f"narrow end")


def _tenon(built, rel, box):
    """A rail's tenon as built (after every cut of the assembly), in its leg's axes: the rail's body moved by `rel`
    (its place in the leg's axes), within the meeting's box; None when nothing is there."""
    shape = built.local_body.shape.Moved(TopLoc_Location(rel))
    op = nd_common(shape, _make_box(*box))  # its shapes are shared by the part's instances: left as they were
    if not op.IsDone():
        return None
    out = op.Shape()
    return out if faces_of(out) and volume(out) > TOL else None


def _tenons_meeting(node, decl, tenon, leg) -> tuple[list[str], list[str]]:
    """`(problems, notes)`: each other tenon in the same leg (`decl.others`) this one collides with, or comes within
    `wood_rules.TENON_GAP` of (two tenons in one leg cannot both seat), and how far it passes each other."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    from aicad.kernel.boolean import meeting_result
    from aicad.kernel.measure import _child

    if tenon is None:
        return [], []
    out, notes = [], []
    for name, rail, meeting in decl.others:
        res = meeting_result(node, meeting)
        if res is None:
            continue
        other = _tenon(_child(node, rail, decl), res.b_relative, res.box)
        if other is None:
            continue
        common = _common_volume(tenon, other)
        fix = (f"mitre or shorten them where they meet: self.<name> = wood.tenons_meet(self.{name}, self.{decl.call}, "
               f"how=\"mitre\") (or how=\"shorten\")")
        if common > TOL:
            out.append(f"its tenon and {name}'s ({rail.name}'s) collide in {leg.part.name} ({common:.3g}mm³ shared): "
                       f"two tenons in one leg cannot both seat; {fix}")
            continue
        dist = BRepExtrema_DistShapeShape(tenon, other)
        apart = dist.Value() if dist.IsDone() else math.inf
        if apart < rules.TENON_GAP - 1e-9:
            out.append(f"its tenon comes within {apart:.2g}mm of {name}'s ({rail.name}'s) in {leg.part.name}, under "
                       f"{rules.TENON_GAP:g}mm ({rules.TENONS_MEET.title}): the glue and the chips between them stop "
                       f"one seating; {fix}")
        else:
            notes.append(f"clear of {name}'s tenon by {apart:.2g}mm")
    return out, notes


# --- movement ------------------------------------------------------------------------------------------------------

SEASONS = (("swells", 1), ("shrinks", -1))  # the dampest season's way, then the driest's


@dataclass(frozen=True)
class _Line:
    """How far a part moves along one assembly axis in one season: `off + e (x - f)` mm at `x`, `x` held to `[lo,
    hi]` (the part's own span: a holder's material, and so what it moves, is only there)."""

    off: float = 0.0
    e: float = 0.0
    f: float = 0.0
    lo: float = -math.inf
    hi: float = math.inf

    def at(self, x: float) -> float:
        return self.off + self.e * (min(max(x, self.lo), self.hi) - self.f)

    @property
    def still(self) -> bool:
        return abs(self.off) < 1e-9 and abs(self.e) < 1e-12


def _bodies(built) -> list:
    """`(name, built)` of every body in `built` (a pattern group's instances)."""
    if built.body is not None:
        return [(built.part.name, built)]
    out = []
    for name, child in built.children.items():
        out += [(n if n != child.part.name else name, b) for n, b in _bodies(child)]
    return out


def _moved(shape, axis: int, by: float):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(*[by if i == axis else 0.0 for i in range(3)]))
    return shape.Moved(TopLoc_Location(t))


def _apart(alo, ahi, blo, bhi, axis: int = -1, by: float = 0.0) -> bool:
    """Whether box `a` moved `by` along `axis` is clear of box `b` (touching counts as clear)."""
    return any(ahi[i] + (by if i == axis else 0.0) < blo[i] + 1e-7 or alo[i] + (by if i == axis else 0.0) >
               bhi[i] - 1e-7 for i in range(3))


def _blocked(piece, holder, axis: int, by: float, base: float) -> bool:
    return _common_volume(_moved(piece, axis, by), holder) > base + TOL


def _free(piece, holder, axis: int, by: float, base: float) -> float:
    """How far (mm, toward `by`'s sign, under |by|) `piece` moves before it runs into `holder`: halving."""
    lo, hi = 0.0, abs(by)
    sign = 1.0 if by > 0 else -1.0
    for _ in range(10):
        mid = (lo + hi) / 2
        if _blocked(piece, holder, axis, sign * mid, base):
            hi = mid
        else:
            lo = mid
    return lo


def _slices(lo: float, hi: float, fixed: float | None, widest: float = SLICE) -> list:
    """The span `[lo, hi]` cut into slices at most `widest` wide, split at `fixed` (None: not split)."""
    cuts = [lo, hi] + ([fixed] if fixed is not None and lo < fixed < hi else [])
    cuts.sort()
    out = []
    for a, b in zip(cuts, cuts[1:]):
        n = max(1, math.ceil((b - a) / widest - 1e-9))
        out += [(a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]
    return out


def _flats(shape, axis: int, lo: float, hi: float) -> list:
    """The places along `axis` strictly inside `(lo, hi)` of `shape`'s flat faces square to it (a groove's walls)."""
    out = set()
    for face in faces_of(shape):
        flo, fhi = _bounds(face)
        if fhi[axis] - flo[axis] < 1e-6 and lo + 1e-6 < flo[axis] < hi - 1e-6:
            out.add(round(flo[axis], 6))
    return sorted(out)


def _fine(lo: float, hi: float, cuts: list) -> list:
    """`[lo, hi]` cut at each of `cuts` (a holder's walls), then into slices at most `FINE` wide."""
    edges = [lo, *cuts, hi]
    out = []
    for a, b in zip(edges, edges[1:]):
        out += _slices(a, b, None, FINE)
    return out


def _ends(r_lo: float, r_hi: float) -> list:
    """The moves to test a thin slice by, from its relative movement at its two ends: its faces toward +axis move as
    its upper end does, those toward -axis as its lower end does (each only toward the face's side)."""
    return [m for m in (r_hi if r_hi > 0 else 0.0, r_lo if r_lo < 0 else 0.0) if m != 0.0]


def _names(labels: list) -> str:
    """`buttons_n[0-4]` for a run of one pattern's instances, else the labels joined; each name once."""
    labels = list(dict.fromkeys(labels))
    if len(labels) > 1 and all("[" in n for n in labels):
        bases = {n.split("[")[0] for n in labels}
        if len(bases) == 1:
            idx = sorted(int(n.split("[")[1].rstrip("]")) for n in labels)
            run = idx == list(range(idx[0], idx[-1] + 1))
            inner = f"{idx[0]}-{idx[-1]}" if run else ",".join(map(str, idx))
            return f"{bases.pop()}[{inner}]"
    return ", ".join(labels)


def _aligned(placement, own: int) -> int | None:
    """The assembly axis a part's own axis `own` lies along, or None when it lies along none."""
    w = _world_axis(placement, own)
    k = max(range(3), key=lambda i: abs(w[i]))
    return k if abs(abs(w[k]) - 1) <= 1e-6 else None


def _solid(built, profile) -> dict | None:
    """`describe` of a part that moves with the seasons (`process = "wood"`, a species with movement data), or None
    (a bought dowel, steel, an engineered sheet: it holds its size)."""
    from aicad.process import process_of

    if process_of(built.part, profile, strict=False).value != "wood":
        return None
    d = _board(built, profile)
    return None if d["species"] is None or d["species"].stable else d


def _glued_boxes(node, decl) -> dict:
    """`{id(part): [(lo, hi) in the assembly's axes]}`: the region of each glued wood kit joint the checking assembly
    made (`aicad.kits.wood.joints_of`: a tenon in its mortise), under each of its two parts."""
    from OCP.gp import gp_Pnt

    from aicad.kernel.measure import _child
    from aicad.kits.wood import joints_of

    out: dict = {}
    for _, _, a, b, meeting in joints_of(node.part):
        result = meeting_result(node, meeting)
        if result is None:
            continue
        place = _child(node, a, decl).placement
        lo, hi = result.box
        pts = [gp_Pnt(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        if place is not None:
            pts = [p.Transformed(place) for p in pts]
        xyz = [(p.X(), p.Y(), p.Z()) for p in pts]
        box = ([min(p[i] for p in xyz) for i in range(3)], [max(p[i] for p in xyz) for i in range(3)])
        for part in (a, b):
            out.setdefault(id(part), []).append(box)
    return out


def _fixed_line(h, box, a: int, glued: dict, pins: list) -> tuple[float, str]:
    """A holder's (or carried part's) fixed line along assembly axis `a` and what fixes it: the middle of its glued
    joints' regions (an apron: its tenons'), else of the pins through it (`pins`: the other holders' boxes within
    its own along `a` and meeting it, a breadboard's pegs), else its own middle."""
    lo, hi = box
    regions = glued.get(id(h.part)) or []
    if regions:
        return sum((r[0][a] + r[1][a]) / 2 for r in regions) / len(regions), "its glued joints"
    inside = [p for p in pins if p[0][a] >= lo[a] - 1e-6 and p[1][a] <= hi[a] + 1e-6
              and all(min(p[1][i], hi[i]) - max(p[0][i], lo[i]) > 1e-6 for i in range(3))]
    if inside:
        return sum((p[0][a] + p[1][a]) / 2 for p in inside) / len(inside), "its pins"
    return (lo[a] + hi[a]) / 2, "its middle"


def _own_lines(d: dict | None, placement, box, fixed: list, season) -> list:
    """`[axis][way]` `_Line`s (offset 0) of a part described as `d` (None: it holds its size) placed by `placement`,
    each about `fixed[axis]`, held to its own `box`."""
    out = []
    for a in range(3):
        row = {}
        e_shrink = e_swell = 0.0
        if d is not None:
            own = [_rotate(placement, _unit(j)) for j in range(3)]
            j = max(range(3), key=lambda j: abs(own[j][a]))
            e_shrink, e_swell = season.strains(_coeff_along(d, j))
        for way, sign in SEASONS:
            row[way] = _Line(0.0, e_swell if sign > 0 else -e_shrink, fixed[a], box[0][a], box[1][a])
        out.append(row)
    return out


def _shifted(line: _Line, off: float) -> _Line:
    return _Line(line.off + off, line.e, line.f, line.lo, line.hi)


def run_movement(node, decl, call) -> CheckResult:
    from aicad.kernel.measure import _child, _result
    from aicad.profile import active_profile

    profile = active_profile()
    board = _child(node, decl.board, decl)
    d = _board(board, profile)
    name = decl.board.name
    sp = d["species"]
    if sp is None or sp.stable:
        what = "an engineered sheet" if sp is not None else f"{d['material']}, a material with no movement data"
        return _result(node, decl, PASS, f"{decl.label}: {name} is {what}: it does not move with the seasons")
    k = _aligned(board.placement, d["width_axis"])
    if k is None:
        return _result(node, decl, FAIL, f"{decl.label}: {name}'s width (its {_AXES[d['width_axis']]}) does not lie "
                                         f"along an axis of {node.part.name}: wood.movement_ok moves a board along one")
    kt = _aligned(board.placement, d["thickness_axis"])
    kg = None if kt is None else 3 - k - kt
    axes = [k] if kt is None else [k, kt, kg]
    season = rules.season(profile)
    shrink, swell = season.strains(rules.coefficient(sp, d["sawn"], "width"))
    t_shrink, t_swell = season.strains(rules.coefficient(sp, d["sawn"], "thickness"))
    blo, bhi = _bounds(board.body.shape)
    if decl.fixed_at is not None:
        flo, fhi = _bounds(_child(node, decl.fixed_at, decl).body.shape)
        fixed = (flo[k] + fhi[k]) / 2
    else:
        fixed = (blo[k] + bhi[k]) / 2
    holders = [hb for p in decl.held_by for hb in _bodies(_child(node, p, decl))]
    carried = [cb for p in decl.moves_with for cb in _bodies(_child(node, p, decl))]
    boxes = {id(h): _bounds(h.body.shape) for _, h in holders + carried}
    glued = _glued_boxes(node, decl)

    # in its thickness the board is fixed at the face it rests on (a holder beyond that face meeting it), else its
    # middle; a holder level with it (within its thickness: a breadboard on its tongue) is carried there with it
    bearing = {-1: [], 1: []}
    if kt is not None:
        for hname, h in holders:
            hlo, hhi = boxes[id(h)]
            meets = all(min(hhi[i], bhi[i]) - max(hlo[i], blo[i]) > 1e-6 for i in range(3) if i != kt)
            if meets and abs(hhi[kt] - blo[kt]) <= 1e-3 and hlo[kt] < blo[kt]:
                bearing[-1].append((hname, h))
            elif meets and abs(hlo[kt] - bhi[kt]) <= 1e-3 and hhi[kt] > bhi[kt]:
                bearing[1].append((hname, h))
    rests = -1 if bearing[-1] and not bearing[1] else 1 if bearing[1] and not bearing[-1] else 0
    fixed_t = None if kt is None else (blo[kt] if rests < 0 else bhi[kt] if rests > 0 else (blo[kt] + bhi[kt]) / 2)

    # each holder's own movement (solid wood: across its grain, about its own fixed line)
    hlines, moving = {}, {}
    for hname, h in holders:
        hd = _solid(h, profile)
        others = [boxes[id(o)] for _, o in holders if o is not h]
        fixes = [_fixed_line(h, boxes[id(h)], a, glued, others) for a in range(3)]
        hlines[id(h)] = _own_lines(hd, h.placement, boxes[id(h)], [f for f, _ in fixes], season)
        if hd is not None:
            moving[hname] = fixes[k if kg is None else kg][1]

    # the board's own lines: across its width about its fixed line, in its thickness about its fixed face, lifted
    # or dropped with what it rests on
    blines = [{way: _Line() for way, _ in SEASONS} for _ in range(3)]
    for way, sign in SEASONS:
        blines[k][way] = _Line(0.0, swell if sign > 0 else -shrink, fixed, blo[k], bhi[k])
        if kt is not None:
            face = blo[kt] if rests < 0 else bhi[kt]
            lifts = [hlines[id(h)][kt][way].at(face) for _, h in bearing[rests]] if rests else [0.0]
            lift = max(lifts) if rests < 0 else min(lifts)
            blines[kt][way] = _Line(lift, t_swell if sign > 0 else -t_shrink, fixed_t, blo[kt], bhi[kt])
    if kt is not None:  # a holder within its thickness rides on it there, at its own fixed line
        for _, h in holders:
            hlo, hhi = boxes[id(h)]
            if hlo[kt] >= blo[kt] - 1e-6 and hhi[kt] <= bhi[kt] + 1e-6:
                row = hlines[id(h)][kt]
                for way, _ in SEASONS:
                    row[way] = _shifted(row[way], blines[kt][way].at(row[way].f))

    # each carried part: moved with the board where it meets it (its middle, held to the board), and moving about
    # that place itself when it is solid wood
    clines = {}
    for cname, c in carried:
        cd = _solid(c, profile)
        clo, chi = boxes[id(c)]
        at = [min(max((clo[a] + chi[a]) / 2, blo[a]), bhi[a]) for a in range(3)]
        own = _own_lines(cd, c.placement, boxes[id(c)], [min(max(at[a], clo[a]), chi[a]) for a in range(3)], season)
        clines[id(c)] = [{way: _shifted(own[a][way], blines[a][way].at(at[a])) for way, _ in SEASONS}
                         for a in range(3)]

    def span_moves(lines, lo, hi) -> float:
        return max(abs(lines[a][way].at(x)) for a in range(3) for way, _ in SEASONS for x in (lo[a], hi[a]))

    reach = 1.0 + span_moves(blines, blo, bhi) + max([span_moves(hlines[id(h)], *boxes[id(h)]) for _, h in holders],
                                                     default=0.0)
    blocked, bites = [], []
    for hname, h in holders:
        hlo, hhi = boxes[id(h)]
        hl = hlines[id(h)]
        zlo, zhi = [v - reach for v in hlo], [v + reach for v in hhi]
        pieces = []  # (label, piece shape, axis, {way: [moves]}, far): the board's slices in the zone, the carried parts
        clipped = nd_common(board.body.shape, _make_box(zlo, zhi))
        part_in = clipped.Shape() if clipped.IsDone() and faces_of(clipped.Shape()) else None
        for a in axes:
            if all(blines[a][w].still and hl[a][w].still for w, _ in SEASONS) or part_in is None:
                continue
            plo, phi = _bounds(part_in)
            if a == k:  # across its width, each slice as far as its end that moves further (as round one)
                spans = _slices(plo[k], phi[k], fixed)
            else:  # in its thickness and along its grain, thin slices cut at the holder's walls (`_ends`)
                spans = _fine(plo[a], phi[a], _flats(h.body.shape, a, plo[a], phi[a]))
            for lo_a, hi_a in spans:
                lo, hi = list(zlo), list(zhi)
                lo[a], hi[a] = lo_a, hi_a
                cut = nd_common(part_in, _make_box(lo, hi))  # part_in shares its untouched faces with the body
                if not cut.IsDone() or not faces_of(cut.Shape()):
                    continue
                ends = {}
                for w, _ in SEASONS:
                    r = [blines[a][w].at(x) - hl[a][w].at(x) for x in (lo_a, hi_a)]
                    ends[w] = [max(r, key=abs)] if a == k else _ends(*r)
                far = max(abs(hi_a - fixed), abs(lo_a - fixed)) if a == k else None
                pieces.append((name, cut.Shape(), a, ends, far))
        for cname, c in carried:
            clo, chi = boxes[id(c)]
            if _apart(clo, chi, zlo, zhi):
                continue
            cl = clines[id(c)]
            for a in axes:
                if all(cl[a][w].still and hl[a][w].still for w, _ in SEASONS):
                    continue
                if a == k:  # whole, by its middle's movement (as round one)
                    mid = (clo[k] + chi[k]) / 2
                    ends = {w: [cl[k][w].at(mid) - hl[k][w].at(mid)] for w, _ in SEASONS}
                    pieces.append((cname, c.body.shape, k, ends, abs(mid - fixed)))
                    continue
                near = nd_common(c.body.shape, _make_box(zlo, zhi))
                if not near.IsDone() or not faces_of(near.Shape()):
                    continue
                c_in = near.Shape()
                ilo, ihi = _bounds(c_in)
                for lo_a, hi_a in _fine(ilo[a], ihi[a], _flats(h.body.shape, a, ilo[a], ihi[a])):
                    lo, hi = list(zlo), list(zhi)
                    lo[a], hi[a] = lo_a, hi_a
                    cut = nd_common(c_in, _make_box(lo, hi))
                    if not cut.IsDone() or not faces_of(cut.Shape()):
                        continue
                    ends = {w: _ends(*[cl[a][w].at(x) - hl[a][w].at(x) for x in (lo_a, hi_a)]) for w, _ in SEASONS}
                    pieces.append((cname, cut.Shape(), a, ends, None))
            inside = [min(chi[i], hhi[i]) - max(clo[i], hlo[i]) for i in range(3)]
            if all(v > 1e-6 for v in inside):  # it reaches into the holder at rest: keep bite where it enters
                for a in axes:
                    if (clo[a] < hlo[a] - 1e-6) == (chi[a] > hhi[a] + 1e-6):
                        continue  # not entering along this axis (or passing right through)
                    for w, _ in SEASONS:
                        left = (min(chi[a] + cl[a][w].at(chi[a]), hhi[a] + hl[a][w].at(hhi[a]))
                                - max(clo[a] + cl[a][w].at(clo[a]), hlo[a] + hl[a][w].at(hlo[a])))
                        bites.append((cname, hname, left, w))
        for label, piece, a, ends, far in pieces:
            plo, phi = _bounds(piece)
            base = None
            for w, _ in SEASONS:
                for by in ends[w]:
                    if abs(by) < 1e-4 or _apart(plo, phi, hlo, hhi, a, by):
                        continue
                    if base is None:
                        base = 0.0 if _apart(plo, phi, hlo, hhi) else _common_volume(piece, h.body.shape)
                    if _blocked(piece, h.body.shape, a, by, base):
                        free = _free(piece, h.body.shape, a, by, base)
                        blocked.append((abs(by) - free, label, hname, w, abs(by), free, a, far))
    total = (shrink + swell) * (bhi[k] - blo[k])
    head = (f"{name} ({sp.title}, {d['sawn'] + 'sawn' if isinstance(d['sawn'], str) else rules.sawn_text(d['sawn'])}, {bhi[k] - blo[k]:.0f}mm across its grain along {_AXES[k]}, fixed "
            f"{'at its middle' if decl.fixed_at is None else 'at ' + decl.fixed_at.name}) moves {total:.2g}mm over the "
            f"year ({season.text()}): in {shrink * max(bhi[k] - fixed, fixed - blo[k]):.2g}mm and out "
            f"{swell * max(bhi[k] - fixed, fixed - blo[k]):.2g}mm at its far edge")
    if kt is not None:
        thick = bhi[kt] - blo[kt]
        on = (f"from the face it rests on ({_names([n for n, _ in bearing[rests]])})" if rests else "about its middle")
        head += (f"; {thick:.3g}mm thick along {_AXES[kt]}, it moves {(t_shrink + t_swell) * thick:.2g}mm in its "
                 f"thickness, {on}")
    else:
        head += f"; its thickness does not lie along an axis of {node.part.name}: only its width is moved"
    if moving:
        by_why: dict = {}
        for hname, why in moving.items():
            by_why.setdefault(why, []).append(hname)
        head += ("; its solid-wood holders move too, each across its grain about " +
                 "; ".join(f"{why} ({_names(names)})" for why, names in by_why.items()))
    problems, seen = [], {}
    for short, label, hname, way, need, free, a, far in sorted(blocked, key=lambda x: -x[0]):
        key = (hname, way, a, round(need, 1), round(free, 1))
        seen.setdefault(key, [need, free, []])[2].append((label, far))  # the first (shortest of room) said
    for (hname, way, a, _, _), (need, free, who) in list(seen.items())[:6]:
        labels = _names([label for label, _ in who])
        carried_text = "" if labels == name else f" (carried with {name})"
        if a == k:
            far = max(f for _, f in who)
            where = f"as {name} {way} {need:.2g}mm at {far:.0f}mm from its fixed line"
        else:
            along = f"in {name}'s thickness" if a == kt else f"along {name}'s grain"
            where = f"along {_AXES[a]} ({along}) as they {way[:-1]}: {need:.2g}mm between them"
        problems.append(f"{labels}{carried_text} runs into {hname} {where}: it has {free:.2g}mm; give it "
                        f"{need - free + 0.5:.2g}mm more room (a longer slot or groove, a wider gap)")
    if len(seen) > 6:
        problems.append(f"and {len(seen) - 6} more")
    short_bites: dict = {}
    for cname, hname, left, way in bites:
        if left < decl.bite - 1e-6:
            short_bites.setdefault((hname, round(max(left, 0.0), 1), way), []).append(cname)
    for (hname, left, way), names in short_bites.items():
        when = "has shrunk to the driest" if way == "shrinks" else "has swollen to the dampest"
        problems.append(f"{_names(names)} keep{'s' if len(names) == 1 else ''} {left:.2g}mm in {hname} when {name} "
                        f"{when}: under {decl.bite:.2g}mm ({rules.BITE.title}); reach further in (a deeper groove, a "
                        f"longer tongue)")
    least_bite = min((left for _, _, left, _ in bites), default=None)
    measured = None if not blocked else f"{max(b[0] for b in blocked):.2g}mm short"
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {head}; {'; '.join(problems)}", measured, "0mm short")
    kept = "" if least_bite is None else f"; the carried parts keep {least_bite:.2g}mm or more in their holders"
    return _result(node, decl, PASS, f"{decl.label}: {head}; every holder ({len(holders)}) lets it move{kept}",
                   f"{total:.2g}mm", None)
