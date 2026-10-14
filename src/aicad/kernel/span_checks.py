"""`cables_ok`'s span rules measured (W2 spec §7, §8): `span` (each still span against the IET table for its smallest
member and its orientation, capped at FAA's 610mm, a stated `span=` instead; a bundle span over 305mm, a moving span
over 300mm or ending at a bare port, warnings) and `lead_in` (a cable's first clip at least NASA's 25, 51 or 76mm from
its terminal); a still span too long proposes clips, each checked (its mount, the spans it makes, clear) before it is
offered, as lines to paste.

All lengths mm, in the checking node's frame."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.part import port_origin
from aicad.kernel.units import _below, rel
from aicad.parts import clip_rules as clr
from aicad.parts.cable_path import Line, Way, span


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def _clip_of(stop):
    """The catalogue clip a free span's stop is, or None."""
    from aicad.parts.clips import is_clip

    if stop[0] != "port":
        return None
    owner = port_origin(stop[1]).owner
    return owner if is_clip(owner) else None


def _members(cable, fr) -> list:
    """The cables a free span carries: the cables through both its clips where its ends are two clips two or more
    cables pass (`parts.cables.shared_bundle`), else the cable alone."""
    from aicad.parts.clips import clip_cables

    a, b = _clip_of(fr.stop_a), _clip_of(fr.stop_b)
    if a is not None and b is not None:
        through = {id(c) for c in clip_cables(b)}
        both = [c for c in clip_cables(a) if id(c) in through]
        if len(both) > 1:
            return both
    return [cable]


def _vertical(fr, down) -> tuple:
    """`(vertical, deg)`: whether a span's chord is steeper than 45deg to the plane square to gravity."""
    chord = np.asarray(fr.way_b.point) - np.asarray(fr.way_a.point)
    length = float(np.linalg.norm(chord)) or 1.0
    deg = math.degrees(math.asin(min(abs(float(chord @ np.asarray(down))) / length, 1.0)))
    return deg > clr.STEEP.value, deg


def _span(node, decl, f):
    from aicad.kernel.cable_checks import _span_text, _worst

    cable = decl.cable
    down = getattr(decl, "down", (0.0, 0.0, -1.0))
    broken = {fr.index for fr, _ in f.unsolved}
    fails, warns, lines = [], [], []
    for fr, s in zip(f.solved.free, f.sampled):
        if fr.index in broken:
            lines.append(f"{_span_text(fr)}: not measured (it can't turn: the turn line)")
            continue
        length = _worst(fr, s)
        if fr.moving:
            if length > clr.MOVING_SPAN.value + 1e-9:
                warns.append(("cable-moving-span", f"{_span_text(fr)} moves, {_mm(length)} at its longest, over "
                              f"{clr.MOVING_SPAN.value:g}mm ({clr.ALLPCB.title}): a clip on the moving part, or a chain"))
            bare = [x for x in (fr.stop_a, fr.stop_b) if x[0] == "port" and _clip_of(x) is None
                    and not any(x[1] is p for p in cable.ends)]
            if bare:
                warns.append(("cable-unfixed", f"{_span_text(fr)} moves and ends at {bare[0][1].name}, a bare port that "
                              f"declares no fixing (igus fixes a cable within 10-30·d of where the bending stops: "
                              f"{clr.IGUS_FIX.title}): a catalogue clip there (Clip(...) in via)"))
            lines.append(f"{_span_text(fr)} moves ({_mm(length)} at its longest)")
            continue
        members = _members(cable, fr)
        d = min(c.spec.od.value for c in members)
        vertical, deg = _vertical(fr, down)
        limit, words = clr.span_limit(d, vertical, cable.span)
        if limit is None:
            fails.append(f"{_span_text(fr)} is {_mm(length)}, of a {d:g}mm cable: {words}")
            continue
        if length > limit + 1e-9:
            offer = propose(node, decl, f, fr, limit, members)
            fails.append(f"{offer} {_span_text(fr).capitalize()} is {_mm(length)}, over {limit:g}mm ({words}"
                         f"{'' if len(members) == 1 else ', its smallest member'}).")
            continue
        if len(members) > 1 and length > clr.BUNDLE_TIES.value + 1e-9:
            warns.append(("cable-bundle-ties", f"{_span_text(fr)} carries a bundle {_mm(length)} between supports, over "
                          f"{clr.BUNDLE_TIES.value:g}mm: tie it along its length ({clr.FAA_SPAN.title}, 11-158b)"))
        lines.append(f"{_span_text(fr)} {_mm(length)} of {limit:g}mm ({words}, {'vertical' if vertical else 'horizontal'}"
                     f" {deg:.0f}deg)")
    if fails:
        return FAIL, " ".join(fails), None, ()
    if warns:
        code = warns[0][0]
        return PASS, ("; ".join(w for _, w in warns) + f", or allow('{code}', reason=...); " + "; ".join(lines)), code, ()
    return PASS, "every still span within its spacing: " + "; ".join(lines), None, ()


def _lead_in(node, decl, f):
    from aicad.kernel.cable_checks import _span_text
    from aicad.parts.cables import is_exit
    from aicad.parts.clips import clip_bundle

    cable = decl.cable
    lines, warns = [], []
    for end in cable.ends:
        if is_exit(end):
            continue
        fr = next((x for x in f.solved.free if any(st[0] == "port" and st[1] is end for st in (x.stop_a, x.stop_b))),
                  None)
        if fr is None:
            continue
        other = fr.stop_b if fr.stop_a[1] is end else fr.stop_a
        clip = _clip_of(other)
        if other[0] != "port" or any(other[1] is p for p in cable.ends):
            continue  # into a chain's bracket, or to the other end: no clip
        bundle = clip_bundle(clip) if clip is not None else cable.spec.od.value
        need = clr.lead_in(bundle)
        name = clip.name if clip is not None else other[1].name
        if fr.length < need - 1e-9:
            warns.append(f"its first clip {name} is {_mm(fr.length)} from {end.name}, under {need:g}mm for a "
                         f"{bundle:g}mm bundle ({clr.NASA_LEAD.title}, borrowed by aicad): move it further from the "
                         f"terminal, leaving its slack room (FAA 11-146c)")
        else:
            lines.append(f"{name} {_mm(fr.length)} from {end.name} (at least {need:g}mm)")
    if warns:
        return PASS, "; ".join(warns) + ", or allow('cable-lead-in', reason=...)", "cable-lead-in", ()
    return PASS, ("each first clip far enough from its terminal: " + "; ".join(lines) if lines else
                  "no clip next to a terminal"), None, ()


# --- proposals (W2 spec §8) -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Offer:
    """A proposed clip: its row, host, face, point and run in the host's axes, the fix, and its way in the node."""

    row: str
    fix: str | None
    host: object
    face: str
    at: tuple
    along: str
    way: Way


def _at_length(pieces, s: float) -> tuple | None:
    """`(point, tangent, piece)` at arc length `s` along `pieces`, on a straight only (a clip needs its width of
    straight), else None."""
    run = 0.0
    for p in pieces:
        if run + p.length >= s - 1e-9:
            if not isinstance(p, Line):
                return None
            u = (s - run) / p.length if p.length else 0.0
            point = np.asarray(p.start) + u * (np.asarray(p.end) - np.asarray(p.start))
            return point, np.asarray(p.tangent), p
        run += p.length
    return None


def _place_on_straight(pieces, s: float, half: float, slack: float):
    """The nearest place to arc length `s` within `slack` where a clip `2·half` wide lies on one straight piece."""
    run, best = 0.0, None
    for p in pieces:
        if isinstance(p, Line) and p.length >= 2 * half:
            lo, hi = run + half, run + p.length - half
            t = min(max(s, lo), hi)
            if abs(t - s) <= slack + 1e-9 and (best is None or abs(t - s) < abs(best - s)):
                best = t
        run += p.length
    return None if best is None else _at_length(pieces, best)


def _hosts(node, cable, motions):
    """Parts a proposed clip may sit on: every unit `cables_ok`'s clear reads that the span's own `motions` move (a
    still span's: the still frame), but chains and clips (no cable or tool is among them)."""
    from aicad.kernel.cable_checks import _obstacles
    from aicad.parts.clips import is_clip
    from aicad.parts.frame import DragChain

    return [u for u, how in _obstacles(node) if how == motions and not is_clip(u.part)
            and not isinstance(u.part, DragChain)]


def _face_under(node, u, point, tangent, reach: float):
    """`(distance, foot, n)`: the nearest planar face of unit `u` under `point` (the cable's axis), square to the run
    (its normal across `tangent`), the cable over it no more than `reach` off; None when there is none."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_IsInFace
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt

    from aicad.kernel.faces import is_planar, plane_normal

    dist = BRepExtrema_DistShapeShape(u.shape, BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())
    if not dist.IsDone() or dist.NbSolution() == 0 or dist.Value() > reach + 1e-6:
        return None
    for i in range(1, dist.NbSolution() + 1):
        if dist.SupportTypeShape1(i) != BRepExtrema_IsInFace:
            continue
        face = TopoDS.Face(dist.SupportOnShape1(i))
        if not is_planar(face):
            continue
        n = np.asarray(plane_normal(face))
        foot = dist.PointOnShape1(i)
        foot = np.asarray((foot.X(), foot.Y(), foot.Z()))
        if abs(float(n @ tangent)) > 0.05 or float((np.asarray(point) - foot) @ n) < -1e-6:
            continue
        return dist.Value(), foot, n
    return None


def _row_for(cable, process: str) -> tuple:
    """`(row, fix)`: the row the cable's nearest catalogue clip on a part of `process` uses, else the process's
    default: a TIE_SLOT printed, an HT_MB4A screwed into M3 elsewhere (W2 spec §8)."""
    from aicad.process import process_of
    from aicad.profile import active_profile

    for clip in cable.clips:
        if process_of(clip.host, active_profile()).value == process:
            return clip.spec.name, clip.fix
    return ("TIE_SLOT", None) if process in ("fdm", "sls") else ("HT_MB4A", "screw")


def _local_dir(host_built, v) -> np.ndarray:
    from OCP.gp import gp_Dir

    if host_built.placement is None:
        return np.asarray(v, dtype=float)
    d = gp_Dir(*v).Transformed(host_built.placement.Inverted())
    return np.asarray((d.X(), d.Y(), d.Z()))


def _axis_name(v) -> str | None:
    """"x", "y" or "z" for a direction within about 2.5deg of that axis (either way), else None."""
    for name, axis in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        if abs(abs(float(np.dot(v, axis))) - 1) < 1e-3:
            return name
    return None


def _vector_text(v) -> str:
    return "(" + ", ".join(f"{round(float(c), 3) + 0.0:g}" for c in v) + ")"


def _offer(node, cable, point, tangent, members, motions, down=(0.0, 0.0, -1.0)) -> tuple:
    """`(Offer, None)` for a clip under `point` on the run, or `(None, why)`."""
    from aicad.kernel.clips import _wall
    from aicad.parts.clip_data import CLIPS, TIES
    from aicad.parts.clip_rules import bundle_d, mount_plan
    from aicad.process import process_of
    from aicad.profile import active_profile

    D = bundle_d([c.spec.od.value for c in members])
    found = []
    for u in _hosts(node, cable, motions):
        from aicad.process import process_of as _p

        row, fix = _row_for(cable, _p(u.part, active_profile()).value)
        spec = CLIPS[row]
        tie = None if spec.seat == "bore" else next(t for t in sorted(TIES.values(), key=lambda t: -t.width.value)
                                                    if spec.tie_max is None or t.width.value <= spec.tie_max.value)
        reach = (spec.axis_fixed if spec.axis_fixed is not None else
                 (spec.height.value if spec.height is not None else 0.0) + D / 2) + 2.0
        hit = _face_under(node, u, point, tangent, reach)
        if hit is not None:
            found.append((hit, u, row, fix, spec, tie))
    if not found:
        return None, "no face under it within its clip's axis height and 2mm: route it along a face, or give it a stand-off"

    def preferred(item):  # a part of the cable's own assembly (no export), a face looking up (under it), the nearest
        (dist, _, n), u = item[0], item[1]
        return (u.part.owner is not cable.owner, float(np.dot(n, down)) > -0.7, dist)

    (dist, foot, n), u, row, fix, spec, tie = min(found, key=preferred)
    host_built = _below(node, u.part)
    process = process_of(u.part, active_profile()).value
    local_foot = np.asarray(host_built.to_local(tuple(foot)))
    ln = _local_dir(host_built, n)
    wall = _wall(host_built.own.shape, tuple(local_foot), tuple(ln))
    plan = mount_plan(spec, fix, tie, process, wall, allowance=active_profile().hole_allowance.value, bundle=D)
    if plan.refused:
        return None, f"no mount on {rel(node, u.part)} there: {plan.refused}"
    face = _axis_name(ln)
    face = (("+" if ln[["x", "y", "z"].index(face)] > 0 else "-") + face) if face else _vector_text(ln)
    along = _axis_name(_local_dir(host_built, tangent)) or _vector_text(_local_dir(host_built, tangent))
    axis = spec.axis_fixed if spec.axis_fixed is not None else (spec.height.value if spec.height is not None else 0) + D / 2
    way = Way(tuple(foot + axis * n), tuple(tangent))
    at = tuple(None if face.lstrip("+-") == k else round(float(c), 1) for k, c in zip("xyz", local_foot))
    return Offer(row, fix, u.part, face, at, along, way), None


def propose(node, decl, f, fr, limit: float, members) -> str:
    """The fix for a still span over `limit` (W2 spec §8): ⌈L ÷ limit⌉ − 1 clips evenly along its straight (each moved
    up to a quarter of the spacing onto a straight it fits), each on the face under it, its row the cable's nearest
    clip's on that process (else the process's default), each checked (its mount, the spans it makes within the limit
    and turning, those spans clear) before it is offered: "fix: add ..." ready to paste, or why none is offered."""
    from aicad.kernel.cable_checks import _span_text, _worst
    from aicad.parts.clip_data import CLIPS

    from aicad.kernel.cable_checks import _stop_motions

    cable = decl.cable
    motions = _stop_motions(node, fr.stop_a)  # a still span: its ends' (and so its hosts') motions
    length = _worst(fr, f.sampled[fr.index])
    places = clr.split_at(length, limit)
    width = max(CLIPS[_row_for(cable, "cnc")[0]].width.value, 5.0)
    spacing = length / (len(places) + 1)
    offers = []
    for s_ in places:
        at = _place_on_straight(fr.pieces, s_, width / 2, spacing / 4)
        if at is None:
            return (f"No clip offered for {_span_text(fr)}: no straight {_mm(width)} long near {_mm(s_)} along it: "
                    f"route it straighter, or give span= with a reason.")
        offer, why = _offer(node, cable, at[0], at[1], members, motions, getattr(decl, "down", (0.0, 0.0, -1.0)))
        if offer is None:
            return f"No clip offered for {_span_text(fr)} at {_mm(s_)} along it: {why}."
        offers.append(offer)
    why = _check_offers(node, decl, fr, offers, limit, motions)
    if why:
        return f"No clip offered for {_span_text(fr)}: {why}."
    return " ".join(_fix_text(node, decl, fr, k, o) for k, o in enumerate(offers, start=1))


def _check_offers(node, decl, fr, offers, limit, motions) -> str | None:
    """Why the offered clips fail (the spans they make over the limit or unable to turn, or not clear), or None."""
    from aicad.kernel.cables import held_ways
    from aicad.parts.clip_data import CLIPS

    cable = decl.cable
    ways = [fr.way_a]
    for o in offers:
        entry, leave = held_ways(o.way, 1, CLIPS[o.row].width.value if o.row != "TIE_SLOT" else 5.0)
        ways += [entry, leave]
    ways.append(fr.way_b)
    pieces = []
    for a, b in zip(ways[0::2], ways[1::2]):
        found = span(a, b, fr.radius)
        if found is None:
            return f"a span it makes can't turn at R{fr.radius:g}: move it"
        if found.length > limit + 1e-9:
            return f"a span it makes is {_mm(found.length)}, still over {limit:g}mm"
        pieces += list(found.pieces)
    blocked = _pieces_clear(node, cable, pieces, fr.rho if fr.rho is not None else cable.spec.od.value / 2, motions)
    return f"its spans pass into {blocked}" if blocked else None


def _pieces_clear(node, cable, pieces, r: float, motions) -> str | None:
    """The part the same `motions` move that `pieces` (at radius `r`) reach more than `CONTACT` into, or None."""
    from aicad.kernel.cable_checks import _obstacles, _pipes
    from aicad.kernel.measure import _EPS, _box_gap, _unit
    from aicad.parts import cable_rules as cr
    from aicad.parts.frame import DragChain

    swept = _pipes(cable, pieces, r - cr.CONTACT.value)
    if swept is None:
        return None
    units: dict = {}
    own = {id(c) for c in (*cable.chains, *cable.clips)}
    for u, how in _obstacles(node):
        if id(u.part) in own or isinstance(u.part, DragChain) or how != motions:
            continue
        other = _unit(units, u)
        if _box_gap(swept, other, None, None) > 0:
            continue
        value, _ = swept.distance(other)
        if value <= _EPS:
            return rel(node, u.part)
    return None


def _via_text(node, stop) -> str:
    """A span's stop as the cable's via names it: `self.x_corner` (a catalogue clip), `self.base.x_corner` (a frame
    port), `self.x.chain` (a chain's bracket)."""
    kind, what = stop
    if kind != "port":
        return f"self.{rel(node, what)}"
    clip = _clip_of(stop)
    if clip is not None:
        return f"self.{rel(node, clip)}"
    return f"self.{rel(node, what.owner)}.{what.name}"


def _fix_text(node, decl, fr, k: int, o: Offer) -> str:
    """One offered clip as a line to paste (W2 spec §8)."""
    cable = decl.cable
    name = f"{cable.name}_c{k}"
    at = ", ".join(f"{a}={v:g}*mm" for a, v in zip("xyz", o.at) if v is not None)
    fix = f", fix=\"{o.fix}\"" if o.fix else ""
    host = rel(node, o.host)
    after = _via_text(node, fr.stop_a) if k == 1 else f"self.{cable.name}_c{k - 1}"
    holder = o.host.owner
    where = "" if holder is cable.owner else (f" (declare it in {type(holder).__name__}'s build() and export it: "
                                              f"{host} is inside {rel(node, holder)})")
    face = f'"{o.face}"' if not o.face.startswith("(") else o.face
    along = f'"{o.along}"' if not o.along.startswith("(") else o.along
    return (f"fix: add a clip on {host}'s {o.face} face: self.{name} = Clip(\"{o.row}\", on=self.{o.host.name}, "
            f"face={face}, at=xyz({at}), along={along}{fix}), then self.{name} in {cable.name}'s via after "
            f"{after}{where} (checked: its mount, the spans it makes, clear).")
