"""The wood kit's checks (`aicad.kits.wood.checks`, `wood.movement`), measured on the placed bodies of the checking
assembly's children, each part a board whose grain runs along its `grain` axis (else its longest; `aicad.wood_rules`).

**A glued joint** (`run_joint`): the joint's region (its meeting's overlap or contact, in its `a`'s axes) is read
along each of its three axes: an axis along which one part moves with the seasons (across its grain: its width's or
its thickness's coefficient) and the other does not (along its grain, or an engineered sheet) is glued across the
grain. The widest such extent over `CROSS_GRAIN_WIDTH` (100mm) fails: the wood splits or the glue line lets go
(`aicad.wood_rules.CROSS_GRAIN`); the message gives how far the moving part moves over it in a year. A mortise and
tenon's rail must have its grain along the tenon (the axis its rail leaves the leg by), else it is a short-grain
tenon and fails; a tenon shorter than 5 times its thickness passes with the warning `wood-tenon` (its length read
from the rail as built where `wood.tenons_meet` cut its end). Its tenon, as built, is read against every other tenon
in the same leg (`WoodJoint.others`): sharing volume, or closer than `wood_rules.TENON_GAP` (0.5mm), fails, naming
`wood.tenons_meet` as the fix. A dovetail's check names its layout (its tails, slope and pins), as the kit cut it.

**Movement** (`run_movement`): the board's width axis (across its grain, the wider) must lie along one of the
assembly's axes. Its fixed line is the middle of its width (or `fixed_at`'s middle). Every holder is grown into a
zone by the most the board moves; the board's material in that zone is cut into slices along the width (at most
`SLICE` wide, split at the fixed line), and each slice is moved out by its swell and in by its shrink at its far
edge (the Wood Handbook's ΔD = D·C·ΔMC, `aicad.wood_rules.Season.strains`); a part carried with the board (a button)
moves whole, by its middle's. A moved piece that shares more volume with the holder than it did at rest is blocked:
the check fails, naming the holder, which way, how far it must move and how far it can (found by halving). A carried
part that reaches into a holder at rest (a button's tongue in its groove) must keep `bite` in it, along the width, at
the driest."""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.gp import gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad import wood_rules as rules
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.boolean import _bounds, _make_box, meeting_result
from aicad.kernel.faces import faces_of, volume
from aicad.kernel.nondestructive import nd_common
from aicad.kernel.wood_lints import describe

SLICE = 25.0  # mm: the widest slice of the board moved as one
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
    op = BRepAlgoAPI_Common(a, b)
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
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(problems)}", measured, expected)
    return _result(node, decl, PASS, f"{decl.label}: {'; '.join(notes)}", measured, expected, warns=warns)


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


def _slices(lo: float, hi: float, fixed: float) -> list:
    """The board's span `[lo, hi]` along its width cut into slices at most `SLICE` wide, split at `fixed`."""
    cuts = [lo, hi] + ([fixed] if lo < fixed < hi else [])
    cuts.sort()
    out = []
    for a, b in zip(cuts, cuts[1:]):
        n = max(1, math.ceil((b - a) / SLICE - 1e-9))
        out += [(a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]
    return out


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
    w = _world_axis(board.placement, d["width_axis"])
    k = max(range(3), key=lambda i: abs(w[i]))
    if abs(abs(w[k]) - 1) > 1e-6:
        return _result(node, decl, FAIL, f"{decl.label}: {name}'s width (its {_AXES[d['width_axis']]}) does not lie "
                                         f"along an axis of {node.part.name}: wood.movement moves a board along one")
    season = rules.season(profile)
    shrink, swell = season.strains(rules.coefficient(sp, d["sawn"], "width"))
    blo, bhi = _bounds(board.body.shape)
    if decl.fixed_at is not None:
        flo, fhi = _bounds(_child(node, decl.fixed_at, decl).body.shape)
        fixed = (flo[k] + fhi[k]) / 2
    else:
        fixed = (blo[k] + bhi[k]) / 2
    reach = max(shrink, swell) * max(bhi[k] - fixed, fixed - blo[k]) + 1.0
    holders = [hb for p in decl.held_by for hb in _bodies(_child(node, p, decl))]
    carried = [cb for p in decl.moves_with for cb in _bodies(_child(node, p, decl))]
    blocked, bites = [], []
    for hname, h in holders:
        hlo, hhi = _bounds(h.body.shape)
        zlo, zhi = [v - reach for v in hlo], [v + reach for v in hhi]
        pieces = []  # (label, piece shape, s) for the board's slices in the zone, and each carried part near it
        clipped = BRepAlgoAPI_Common(board.body.shape, _make_box(zlo, zhi))
        part_in = clipped.Shape() if clipped.IsDone() and faces_of(clipped.Shape()) else None
        if part_in is not None:
            plo, phi = _bounds(part_in)
            for a, b in _slices(plo[k], phi[k], fixed):
                lo, hi = list(zlo), list(zhi)
                lo[k], hi[k] = a, b
                cut = BRepAlgoAPI_Common(part_in, _make_box(lo, hi))
                if not cut.IsDone() or not faces_of(cut.Shape()):
                    continue
                s = (b - fixed) if abs(b - fixed) >= abs(a - fixed) else (a - fixed)
                pieces.append((name, cut.Shape(), s))
        for cname, c in carried:
            clo, chi = _bounds(c.body.shape)
            if any(chi[i] < zlo[i] or clo[i] > zhi[i] for i in range(3)):
                continue
            s = (clo[k] + chi[k]) / 2 - fixed
            pieces.append((cname, c.body.shape, s))
            inside = [min(chi[i], hhi[i]) - max(clo[i], hlo[i]) for i in range(3)]
            if all(v > 1e-6 for v in inside):  # it reaches into the holder at rest: keep bite at the driest
                out = -math.copysign(shrink * abs(s), s)
                left = min(chi[k] + out, hhi[k]) - max(clo[k] + out, hlo[k])
                bites.append((cname, hname, left))
        for label, piece, s in pieces:
            base = _common_volume(piece, h.body.shape)
            for way, by in (("swells", math.copysign(swell * abs(s), s)), ("shrinks", -math.copysign(shrink * abs(s), s))):
                if abs(by) < 1e-4:
                    continue
                if _blocked(piece, h.body.shape, k, by, base):
                    free = _free(piece, h.body.shape, k, by, base)
                    blocked.append((abs(by) - free, label, hname, way, abs(by), free, s))
    total = (shrink + swell) * (bhi[k] - blo[k])
    head = (f"{name} ({sp.title}, {d['sawn']}sawn, {bhi[k] - blo[k]:.0f}mm across its grain along {_AXES[k]}, fixed "
            f"{'at its middle' if decl.fixed_at is None else 'at ' + decl.fixed_at.name}) moves {total:.2g}mm over the "
            f"year ({season.text()}): in {shrink * max(bhi[k] - fixed, fixed - blo[k]):.2g}mm and out "
            f"{swell * max(bhi[k] - fixed, fixed - blo[k]):.2g}mm at its far edge")
    problems, seen = [], {}
    for short, label, hname, way, need, free, s in sorted(blocked, key=lambda x: -x[0]):
        key = (hname, way, round(need, 1), round(free, 1))
        seen.setdefault(key, []).append((label, s))
    for (hname, way, need, free), who in list(seen.items())[:6]:
        labels = _names([label for label, _ in who])
        far = max(abs(s) for _, s in who)
        carried_text = "" if labels == name else f" (carried with {name})"
        problems.append(f"{labels}{carried_text} runs into {hname} as {name} {way} {need:.2g}mm at {far:.0f}mm from its "
                        f"fixed line: it has {free:.2g}mm; give it {need - free + 0.5:.2g}mm more room (a longer slot "
                        f"or groove, a wider gap)")
    if len(seen) > 6:
        problems.append(f"and {len(seen) - 6} more")
    short_bites: dict = {}
    for cname, hname, left in bites:
        if left < decl.bite - 1e-6:
            short_bites.setdefault((hname, round(max(left, 0.0), 1)), []).append(cname)
    for (hname, left), names in short_bites.items():
        problems.append(f"{_names(names)} keep{'s' if len(names) == 1 else ''} {left:.2g}mm in {hname} when {name} has "
                        f"shrunk to the driest: under {decl.bite:.2g}mm ({rules.BITE.title}); reach further in (a "
                        f"deeper groove, a longer tongue)")
    least_bite = min((left for _, _, left in bites), default=None)
    measured = None if not blocked else f"{max(b[0] for b in blocked):.2g}mm short"
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: {head}; {'; '.join(problems)}", measured, "0mm short")
    kept = "" if least_bite is None else f"; the carried parts keep {least_bite:.2g}mm or more in their holders at the driest"
    return _result(node, decl, PASS, f"{decl.label}: {head}; every holder ({len(holders)}) lets it move{kept}",
                   f"{total:.2g}mm", None)
