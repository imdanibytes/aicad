"""`cables_ok`'s span rules measured (W2 spec §7, §8): `span` (each still span against the IET table for its smallest
member and its orientation, capped at FAA's 610mm, a stated `span=` instead; a bundle span over 305mm, a moving span
over 300mm or ending at a bare port, warnings) and `lead_in` (a cable's first clip at least NASA's 25, 51 or 76mm from
its terminal, at its nearest); a still span too long proposes clips, each checked before it is offered (its row and
mount by the clip rules' own verdict, the spans it makes, clear, as `cables_ok` reads them once pasted), as lines to
paste. A span two or more cables share (their bundle's, Decision 18) gets one proposal for the bundle, in each member's
via (T8 I1), or, where no one clip can be pasted, none (Decision 26: share one by hand). W2 fix E2: every proposal in a
`cables_ok` is made once for the node (`_plan`, every cable below it in tree order), its clip's body read against the
model's parts, clips and cables and against every clip and span offered before it (`kernel.clip_clear`, the reading
the clip rule `clear` makes once it is pasted), so pasting any of the printed fixes, or all of them, never makes two
things collide as built: a clip that would, or whose spans would, is moved along its span (up to a quarter of the
spacing), else withheld, saying why and naming a fix (W2 fix E3). A part another motion moves is `turns`' to sweep.

All lengths mm, in the checking node's frame."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.part import Port, _free, port_origin
from aicad.kernel import clip_clear as cc
from aicad.kernel.cable_common import _obstacles, _span_text, _stop_motions, _store, _worst, seats, span_meets
from aicad.kernel.units import _below, rel
from aicad.parts import clip_rules as clr
from aicad.parts.cable_path import Line, Way, span

BASES = ("adhesive_base", "screw_base", "tie_slot")  # Decision 25: the rows a proposal falls back to, a base


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def _label(fr) -> str:
    """A span's words opening a sentence, its names' capitals kept (T8 m5)."""
    text = _span_text(fr)
    return text[:1].upper() + text[1:]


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


def _warned(warns: list) -> tuple:
    """`(code, text)`: a check's warnings (`(code, line)`, in order), warning with the first one's code; a second
    cause's line marked "(also <code>)" so it is never dropped unsaid (T8 m8, as the clip rules' `_warned`: one allow()
    then covers both, and the line says so)."""
    first = warns[0][0]
    lines = [line if code == first else f"{line} (also {code}: allow('{first}', ...) covers it with this check)"
             for code, line in warns]
    return first, "; ".join(lines)


def _still(cable, fr, s, down) -> tuple:
    """`(length, members, d, vertical, deg, limit, words)`: a still span's worst length, the cables it carries
    (`_members`), its smallest member's d, its orientation, and its limit (`clip_rules.span_limit`; None past the
    table)."""
    length = _worst(fr, s)
    members = _members(cable, fr)
    d = min(c.spec.od.value for c in members)
    vertical, deg = _vertical(fr, down)
    limit, words = clr.span_limit(d, vertical, cable.span)
    return length, members, d, vertical, deg, limit, words


def _span(node, decl, f, facts_of):
    """`facts_of(cable)`: a cable below `node` solved and sampled over `decl`'s motions (`cable_checks.facts`: passed
    in, so this module never imports that one, T8 m10)."""
    cable = decl.cable
    down = getattr(decl, "down", (0.0, 0.0, -1.0))
    broken = {fr.index for fr, _ in f.unsolved}
    fails, warns, lines = [], [], []
    for fr, s in zip(f.solved.free, f.sampled):
        if fr.index in broken:
            lines.append(f"{_span_text(fr)}: not measured (it can't turn: the turn line)")
            continue
        if fr.moving:
            length = _worst(fr, s)
            if length > clr.MOVING_SPAN.value + 1e-9:
                warns.append(("cable-moving-span", f"{_span_text(fr)} moves, {_mm(length)} at its longest, "
                              f"over {clr.MOVING_SPAN.value:g}mm ({clr.ALLPCB.title}): a clip on the moving part, or a "
                              f"chain"))
            bare = [x for x in (fr.stop_a, fr.stop_b) if x[0] == "port" and _clip_of(x) is None
                    and not any(x[1] is p for p in cable.ends)]
            if bare:
                warns.append(("cable-unfixed", f"{_span_text(fr)} moves and ends at {bare[0][1].name}, a bare port "
                              f"that declares no fixing (igus fixes a cable within 10-30·d of where the bending stops: "
                              f"{clr.IGUS_FIX.title}): a catalogue clip there (Clip(...) in via)"))
            lines.append(f"{_span_text(fr)} moves ({_mm(length)} at its longest)")
            continue
        length, members, d, vertical, deg, limit, words = _still(cable, fr, s, down)
        if limit is None:
            fails.append(f"{_span_text(fr)} is {_mm(length)}, of a {d:g}mm cable: {words}")
            continue
        if length > limit + 1e-9:
            offer = _plan(node, decl, facts_of).texts[(id(cable), fr.index)]
            fails.append(f"{offer} {_label(fr)} is {_mm(length)}, over {limit:g}mm ({words}"
                         f"{'' if len(members) == 1 else ', its smallest member'}).")
            continue
        if len(members) > 1 and length > clr.BUNDLE_TIES.value + 1e-9:
            warns.append(("cable-bundle-ties", f"{_span_text(fr)} carries a bundle {_mm(length)} between supports, "
                          f"over {clr.BUNDLE_TIES.value:g}mm: tie it along its length ({clr.FAA_SPAN.title}, 11-158b)"))
        way = "vertical" if vertical else "horizontal"
        lines.append(f"{_span_text(fr)} {_mm(length)} of {limit:g}mm ({words}, {way} {deg:.0f}deg)")
    if fails:
        return FAIL, " ".join(fails), None, ()
    if warns:
        code, text = _warned(warns)
        return PASS, f"{text}, or allow('{code}', reason=...); " + "; ".join(lines), code, ()
    return PASS, "every still span within its spacing: " + "; ".join(lines), None, ()


@dataclass
class Plan:
    """A `cables_ok`'s proposals, made once for its node (W2 fix E2): each over-long still span's text, by `(id(cable),
    span index)`; the names offered (never two alike); what was offered so far (`kernel.clip_clear.Near`: each clip's
    body and the spans it makes), which every later proposal is read against; a shared span's text, by its clips; and
    `facts_of`."""

    texts: dict
    taken: set
    offered: list
    shared: dict
    facts_of: object


@dataclass(frozen=True)
class _Decl:
    cable: object
    down: tuple


def _plan(node, decl, facts_of) -> Plan:
    """Every over-long still span's proposal below `node` (W2 fix E2), for `decl`'s motions and gravity: each cable
    below it in tree order, each of its spans in order, each proposal read against the ones made before it (so the
    lines printed in one build never collide, whichever of them are pasted); a span its clips' cables share made once,
    the same text in every member's line (T8 I1)."""
    from aicad.parts.cable_checks import cables_below

    store = _store(node)
    key = ("span plan", tuple(id(m) for m in decl.motions), tuple(getattr(decl, "down", (0.0, 0.0, -1.0))))
    if key in store:
        return store[key]
    plan = Plan({}, set(), [], {}, facts_of)
    store[key] = plan
    down = getattr(decl, "down", (0.0, 0.0, -1.0))
    for cable in cables_below(node.part):
        f = facts_of(cable)
        broken = {fr.index for fr, _ in f.unsolved}
        for fr, s in zip(f.solved.free, f.sampled):
            if fr.index in broken or fr.moving:
                continue
            length, members, _, _, _, limit, _ = _still(cable, fr, s, down)
            if limit is None or length <= limit + 1e-9:
                continue
            ends = (_clip_of(fr.stop_a), _clip_of(fr.stop_b))
            both = frozenset(id(c) for c in ends) if len(members) > 1 else None
            if both is not None and both in plan.shared:
                text = plan.shared[both]
            else:
                text = propose(node, _Decl(cable, tuple(down)), f, fr, limit, members, plan)
                if both is not None:
                    plan.shared[both] = text
            plan.texts[(id(cable), fr.index)] = text
    return plan


def _lead_in(node, decl, f):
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
        s = f.sampled[fr.index]  # T8 m7: a terminal on a moving part comes nearest its first clip at some pose
        near = fr.length if s is None or math.isnan(s.shortest) else min(fr.length, s.shortest)
        when = " at its nearest" if near < fr.length - 1e-9 else ""
        if near < need - 1e-9:
            warns.append(f"its first clip {name} is {_mm(near)} from {end.name}{when}, under {need:g}mm for a "
                         f"{bundle:g}mm bundle ({clr.NASA_LEAD.title}, borrowed by aicad): move it further from the "
                         f"terminal, leaving its slack room (FAA 11-146c)")
        else:
            lines.append(f"{name} {_mm(near)} from {end.name}{when} (at least {need:g}mm)")
    if warns:
        return PASS, "; ".join(warns) + ", or allow('cable-lead-in', reason=...)", "cable-lead-in", ()
    return PASS, ("each first clip far enough from its terminal: " + "; ".join(lines) if lines else
                  "no clip next to a terminal"), None, ()


# --- proposals (W2 spec §8) -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Offer:
    """A proposed clip: its row and fix, its host and the assembly declaring it (`holder`), the face, point and run as
    its line prints them in the host's axes, its tie, its width along the cable, and its way in the node; its body as
    it would be placed (None: a printed tie slot) and the codes its rules will warn there (`clip_rules.warnings_of`)."""

    row: str
    fix: str | None
    host: object
    holder: object
    face: str
    at: tuple
    along: str
    width: float
    way: Way
    body: object = None
    warns: tuple = ()


@dataclass(frozen=True)
class View:
    """A span as its proposal reads it: its stops and ways in order, its pieces and length. A shared span's is read
    from the clip whose path comes first, so each member's line offers the very same clip (T8 I1)."""

    stop_a: tuple
    stop_b: tuple
    way_a: Way
    way_b: Way
    pieces: tuple
    length: float
    reversed: bool


@dataclass(frozen=True)
class Ask:
    """What a span's proposal is for: the cable whose rule asks, the span's members (one: the cable alone), the
    bundle's D, the motions moving its stops, gravity, whether it is vertical (a vertical span's lower piece hangs from
    the clip), the spacing between its clips, the clips its members already pass, nearest first, and the node's
    `Plan` (what was offered before it)."""

    cable: object
    members: tuple
    D: float
    motions: frozenset
    down: tuple
    vertical: bool
    spacing: float
    near: tuple
    plan: object = None


@dataclass(frozen=True)
class Lifted:
    """A hump's piece (crossings spec §2) as a proposal reads it: its length, and no straight a clip may sit on."""

    start: tuple
    end: tuple
    length: float


def _grounded(fr) -> tuple:
    """`fr`'s pieces with each of its humps' (a piece off the straights it was solved with) read as `Lifted`: a clip
    is never offered on a hump."""
    if not fr.extra or fr.span is None:
        return tuple(fr.pieces)
    straights = [p for p in fr.span.pieces if isinstance(p, Line)]

    def on(q, line) -> bool:
        t = np.asarray(line.tangent)
        v = np.subtract(q, line.start)
        return float(np.linalg.norm(v - np.dot(v, t) * t)) <= 1e-6

    return tuple(p if isinstance(p, Line) and any(on(p.start, s) and on(p.end, s) for s in straights)
                 else Lifted(p.start, p.end, p.length) for p in fr.pieces)


def _view(fr, members) -> View:
    """`fr` as its proposal reads it: as it runs for a single cable; a shared span from the clip whose path comes first
    (its pieces solved again that way at its radius, so every member reads the same span; a humped one, crossings spec
    §3, its members' own pieces turned that way: they are one path). A hump's pieces are `Lifted`."""
    if len(members) == 1:
        return View(fr.stop_a, fr.stop_b, fr.way_a, fr.way_b, _grounded(fr), fr.length, False)
    flip = _clip_of(fr.stop_b).path < _clip_of(fr.stop_a).path
    if flip:
        a = Way(fr.way_b.point, tuple(-c for c in fr.way_b.direction))
        b = Way(fr.way_a.point, tuple(-c for c in fr.way_a.direction))
        stops = (fr.stop_b, fr.stop_a)
    else:
        a, b, stops = fr.way_a, fr.way_b, (fr.stop_a, fr.stop_b)
    if fr.extra:
        from aicad.parts.cable_path import reversed_piece

        pieces = _grounded(fr)
        if flip:
            pieces = tuple(reversed_piece(p) if not isinstance(p, Lifted) else Lifted(p.end, p.start, p.length)
                           for p in reversed(pieces))
        return View(*stops, a, b, pieces, fr.length, flip)
    found = span(a, b, fr.radius)
    pieces = tuple(found.pieces) if found is not None else tuple(fr.pieces)
    return View(*stops, a, b, pieces, sum(p.length for p in pieces), flip)


def _at_length(pieces, s: float) -> tuple | None:
    """`(point, tangent, room)` at arc length `s` along `pieces`, on a straight only (a clip needs its width of
    straight: `room` the straight either side of it, the nearer end's), else None."""
    run = 0.0
    for p in pieces:
        if run + p.length >= s - 1e-9:
            if not isinstance(p, Line):
                return None
            u = (s - run) / p.length if p.length else 0.0
            point = np.asarray(p.start) + u * (np.asarray(p.end) - np.asarray(p.start))
            return point, np.asarray(p.tangent), min(s - run, run + p.length - s)
        run += p.length
    return None


def _places(pieces, s: float, slack: float) -> list:
    """Where to try a clip for arc length `s` (W2 spec §8): `s` itself, then every `clip_rules.STEP` mm either way up
    to `slack`, nearest first; each `(point, tangent, room)` on a straight (`_at_length`)."""
    step = clr.STEP.value
    steps = int(slack // step)
    out = []
    for t in sorted({s, *(s + k * step for k in range(-steps, steps + 1))}, key=lambda t: (abs(t - s), t)):
        at = _at_length(pieces, t)
        if at is not None and at[2] > 1e-6:
            out.append(at)
    return out


def _reachable(host, members) -> bool:
    """Whether one clip on `host` can be pasted for `members`: declared in its host's assembly, a part it holds by
    name, which is each member's own assembly or a direct child of it (so one export names it there)."""
    holder = host.owner
    if holder is None or getattr(holder, host.name, None) is not host:
        return False
    return all(holder is m.owner or holder.owner is m.owner for m in members)


def _hosts(node, ask) -> tuple:
    """`(reachable, others)`: the parts a proposed clip may sit on: every unit `cables_ok`'s clear reads that the span's
    own motions move (a still span's: the still frame), but chains, clips and belts (no cable or tool is among them);
    those one clip on can be pasted for its members (`_reachable`) and the rest."""
    from aicad.kits.mech.belt import Belt
    from aicad.parts.clips import is_clip
    from aicad.parts.frame import DragChain

    found = [u for u, how in _obstacles(node) if how == ask.motions and not is_clip(u.part)
             and not isinstance(u.part, (DragChain, Belt))]
    return [u for u in found if _reachable(u.part, ask.members)], [u for u in found if not
                                                                   _reachable(u.part, ask.members)]


def _face_under(u, point, tangent, reach: float):
    """`(distance, foot, n)`: the nearest planar face of unit `u` under `point` (the cable's axis), square to the run
    (its normal within `clip_rules.SQUARE` of across `tangent`), the cable over it no more than `reach` off; `("edge",)`
    when the nearest of `u` within reach is only an edge or a corner (over a slot's opening, its lips: E's re-review
    m5); None when there is none."""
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
        if abs(float(n @ tangent)) > clr.SQUARE.value or float((np.asarray(point) - foot) @ n) < -1e-6:
            continue
        return dist.Value(), foot, n
    if all(dist.SupportTypeShape1(i) != BRepExtrema_IsInFace for i in range(1, dist.NbSolution() + 1)):
        return ("edge",)
    return None


def _near(members, stops) -> tuple:
    """The clips the members pass, nearest the span first (by how many clips along each member's via from the span's
    own: the span's own clips first), each row once by its fixing (W2 spec §8: the row the nearest clip uses)."""
    own = {id(c) for c in (_clip_of(stops[0]), _clip_of(stops[1])) if c is not None}
    found = []
    for k, m in enumerate(members):
        clips = m.clips
        at = [i for i, c in enumerate(clips) if id(c) in own]
        for i, c in enumerate(clips):
            found.append((min((abs(i - j) for j in at), default=i), k, i, c))
    out, seen = [], set()
    for *_, c in sorted(found, key=lambda x: x[:3]):
        if (c.spec.name, c.fix) not in seen:
            seen.add((c.spec.name, c.fix))
            out.append(c)
    return tuple(out)


def _rows(ask, process: str, case) -> object:
    """The rows a proposal tries on a host of `process`, in order (W2 spec §8, Decision 25): the nearest clip's on a
    part of that process, the process's default (a `TIE_SLOT` printed, an `HT_MB4A` screwed elsewhere), then the
    smallest catalogue base whose window holds the bundle there (`clip_rules.rows_for`, which reads `case`):
    `(spec, fix)` each."""
    from aicad.parts.clip_data import CLIPS
    from aicad.process import process_of
    from aicad.profile import active_profile

    for clip in ask.near:
        if process_of(clip.host, active_profile()).value == process:
            yield clip.spec, clip.fix
    yield (CLIPS["TIE_SLOT"], None) if process in ("fdm", "sls") else (CLIPS["HT_MB4A"], "screw")
    found = [(r, None) for r in clr.rows_for(case, families=BASES, holding=True)]
    found += [(r, "screw") for r in clr.rows_for(case, families=("adhesive_base",), fix="screw", holding=True)]
    yield from sorted(found, key=lambda rf: clr._size(rf[0]))


def _why_not(spec, fix, case) -> str:
    """Why a row is not offered where `case` is: its mount's or its adhesive's first fault, or its window."""
    fix = fix if fix is not None and spec.family in clr.FIXED else clr.FIXED.get(spec.family)
    tie = clr.default_tie(spec)
    if spec.seat == "rests" and tie is None and not (spec.loop is not None and spec.bundle is not None):
        return f"{spec.name} takes no catalogue tie"
    plan = clr.mount_plan(spec, fix, tie, case.process, case.wall, slot=case.slot, allowance=case.allowance,
                          across_layers=case.across_layers, bundle=case.bundle, suggest=False)
    fault = clr.mount_fault(spec, fix, plan, case)
    if fault is not None:
        cause, facts = fault
        said = {"slot": "it is no T-slot it fits", "refused": facts.get("why", ""),
                "feature": f"its mount runs off the face ({facts.get('where')})",
                "engagement": "its screw engages under 1·d", "insert": "its insert is deeper than the wall",
                "footprint": f"its footprint runs off the face ({facts.get('where')})",
                "edge": "no edge it fits", "edge-short": "no edge it fits"}[cause]
        return f"{spec.name}: {said}"
    faults = clr.adhesive_faults(spec, fix, case)
    if faults:
        return f"{spec.name}: its adhesive ({', '.join(c for c, _ in faults)}: clip-adhesive)"
    return f"{spec.name}: its window doesn't hold the {case.bundle:g}mm bundle"


def _face_text(ln) -> str:
    """A face's outward normal (the host's axes) as a Clip line names it: "+z", else a vector exact enough that the
    pasted face is the same one (`kernel.clips.FACE_TOL`)."""
    for k, axis in enumerate("xyz"):
        if abs(abs(ln[k]) - 1) < 1e-9:
            return ("+" if ln[k] > 0 else "-") + axis
    return "(" + ", ".join(f"{round(float(c), 9) + 0.0:g}" for c in ln) + ")"


def _axis_name(v) -> str | None:
    """"x", "y" or "z" for a direction within about 2.5deg of that axis (either way), else None."""
    for name, axis in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        if abs(abs(float(np.dot(v, axis))) - 1) < 1e-3:
            return name
    return None


def _local_dir(host_built, v) -> np.ndarray:
    from OCP.gp import gp_Dir

    if host_built.placement is None:
        return np.asarray(v, dtype=float)
    d = gp_Dir(*v).Transformed(host_built.placement.Inverted())
    return np.asarray((d.X(), d.Y(), d.Z()))


def _world_dir(host_built, v) -> np.ndarray:
    from OCP.gp import gp_Dir

    if host_built.placement is None:
        return np.asarray(v, dtype=float)
    d = gp_Dir(*v).Transformed(host_built.placement)
    return np.asarray((d.X(), d.Y(), d.Z()))


def _seat(host_built, foot, n, tangent) -> tuple | None:
    """`(seat, face, at, along, u)`: where the pasted line puts a clip under `foot` (the node's frame) on the host's
    face of outward normal `n`: its point rounded as printed (0.1mm), the coordinate along the face's normal left out
    where the outermost face there is this one, read by `kernel.clips.seat_at` from the host's own body (as `seat_of`
    reads it once declared); its face, `at` and `along` as printed and the run in the host's axes; None when it lands
    on no such face."""
    from aicad.kernel.clips import seat_at

    shape = host_built.own.shape if host_built.own is not None else None
    if shape is None:
        return None
    ln = _local_dir(host_built, n)
    k = next((i for i in range(3) if abs(abs(ln[i]) - 1) < 1e-9), None)
    if k is not None:
        ln = np.asarray([0.0, 0.0, 0.0])
        ln[k] = 1.0 if _local_dir(host_built, n)[k] > 0 else -1.0
    local = np.asarray(host_built.to_local(tuple(foot)))
    lt = _local_dir(host_built, tangent)
    name = _axis_name(lt)
    if name is not None:
        u = np.asarray([1.0 if a == name else 0.0 for a in "xyz"])
    else:  # in the face's plane, printed exact enough that `Clip` takes it so (`parts.clips._along`)
        u = lt - float(lt @ ln) * ln
        u = np.round(u / (np.linalg.norm(u) or 1.0), 6)
    along = name or "(" + ", ".join(f"{float(c) + 0.0:g}" for c in u) + ")"
    u = u / (np.linalg.norm(u) or 1.0)
    p = tuple(round(float(c), 1) + 0.0 for c in local)
    height = float(np.dot(local, ln))
    seat = seat_at(shape, tuple(ln), p, tuple(u))  # the outermost face along its normal, as `at` leaving it out reads
    if seat is not None and abs(float(np.dot(seat.origin, ln)) - height) < 1e-6:
        at = tuple(None if i == k else c for i, c in enumerate(p))
    elif k is not None:  # another face lies further out: `at` gives the coordinate along the normal (`seat_of`)
        at = p
        seat = seat_at(shape, tuple(ln), p, tuple(u), given=float(np.dot(p, ln)))
    else:  # a face off the axes is read outermost (`kernel.clips._start`): none to offer here
        return None
    if seat is None or abs(float(np.dot(seat.origin, ln)) - height) > 0.1:
        return None
    return seat, _face_text(ln), at, along, u


def _case(node, ask, host_built, seat, width: float):
    """What a proposed clip meets where its line puts it (`clip_rules.Case`), as the clip rules read it once pasted
    (`kernel.clips.case_of`, `kernel.clip_checks._offer_case`): its host's process, its wall, a T-slot extrusion's slot,
    the printed-hole allowance, whether the face prints up, the bundle, the face's extent and where a footprint leaves
    it, the host's service temperature and material, the steady load (each member's g/m over its width and the spacing
    either side, at most) and whether the span below it hangs from it."""
    from aicad.kernel.clips import face_extent, footprint_off
    from aicad.kernel.connections import Graph, service_temp
    from aicad.parts.frame import Extrusion
    from aicad.process import material_of, print_direction_of, process_of
    from aicad.profile import active_profile

    profile = active_profile()
    host = host_built.part
    up = print_direction_of(host, profile).value
    norm = math.sqrt(sum(c * c for c in up)) or 1.0
    across, along = face_extent(seat)
    holder = node if host.owner is node.part else _below(node, host.owner)
    temp, _ = service_temp(Graph(holder), host.name, host, profile)
    material = material_of(host, profile, strict=False).value
    grams = sum(m.spec.g_per_m.value for m in ask.members if m.spec.g_per_m is not None) * (width + ask.spacing) / 1000
    return clr.Case(process_of(host, profile).value, seat.wall,
                    host.spec.slot.value if isinstance(host, Extrusion) else None, profile.hole_allowance.value,
                    abs(float(np.dot(seat.n, up))) / norm > clr.UPRIGHT.value, ask.D, edge=across, temp=temp,
                        load=grams, edge_along=along, off_face=lambda a, b: footprint_off(seat, a, b),
                    hangs=ask.vertical, material=material if material is not None else "unknown",
                    up=float(np.dot(seat.n, up)) / norm)


def _offer(node, ask, point, tangent, room: float, accept=None) -> tuple:
    """`(Offer, None, False)` for a clip under `point` on the run (`room` mm of straight either side), or `(None, why,
    beside)` (`beside`: what blocks it is a cable it doesn't hold, which lies along the run and so blocks every place:
    W2 fix E3): on the face its members can name (`_hosts`; one of the members' own assembly first, a face looking up, the nearest), the
    first row (`_rows`) whose axis reaches the cable within `clip_rules.REACH`, whose width fits the straight, which
    passes there by the clip rules' own verdict (`clip_rules.passes`: its fixing, tie and window, its mount and
    footprint on the face, the host's temperature, surface and the span it hangs: T8 I2, W2 fix D), whose body clears
    every part but its host, every clip, every cable but its members and everything offered before it
    (`kernel.clip_clear`, the clear rule's reading: W2 fix E2), and which `accept(offer)` passes (None, else why not:
    the spans it makes, read before the place is taken, W2 fix E3); of those, the first its rules warn nothing for,
    else the first, naming what it will warn (`clip_rules.warnings_of`, E's re-review m1). Where none is offered, the
    reason given is the face under the cable's (looking up) where one was tried, else the first host's (E2's re-review
    m4)."""
    from aicad.parts.clip_data import CLIPS

    process_of_part = _process_of()
    # W2 spec §8: the face within the axis height of the clip the rule picks (the nearest clip's row, else the
    # process's default) plus 2mm; a fallback base is tried only on such a face (a cable at a bundle's height gets
    # no single cable's clip: Decision 26)
    reach = max(clr.clip_axis(spec, ask.D) for spec in (CLIPS["HT_MB4A"], CLIPS["TIE_SLOT"], *(c.spec for c in
                                                                                             ask.near))) \
        + clr.REACH.value
    reachable, others = _hosts(node, ask)
    hits, edges = [], []
    for u in reachable:
        hit = _face_under(u, point, tangent, reach)
        if hit is not None and hit[0] == "edge":
            edges.append(u)
        elif hit is not None:
            hits.append((hit, u))
    if not hits:
        aside = next((u for u in others if (_face_under(u, point, tangent, reach) or ("edge",))[0] != "edge"), None)
        if aside is not None:
            holder = aside.part.owner
            cant = _and([m.name for m in ask.members if not (holder is m.owner or holder.owner is m.owner)] or
                        [ask.cable.name])
            return None, (f"the face under it is on {rel(node, aside.part)}, whose clip {cant}'s via can't name (a "
                          f"clip is declared in its host's assembly, and a via names one there or a sub-assembly "
                          f"down, exported): declare the clip in {type(holder).__name__}'s build() and export it "
                          f"(self.port(\"<name>\", self.<name>)) up to {cant}'s assembly, or move "
                          f"{rel(node, aside.part)} into it"), False
        if edges:  # E's re-review m5: over a slot's opening, its lips the nearest of the part
            return None, (f"the nearest of {rel(node, edges[0].part)} under it is an edge (a slot's lip, or a corner), "
                          f"no face straight under the cable within its clip's axis height and {clr.REACH.value:g}mm: "
                          f"put a clip on it by hand (a T-slot clip on its slot), or route it over a face"), False
        return None, (f"no face under it within its clip's axis height and {clr.REACH.value:g}mm: route it along a "
                      f"face, or give it a stand-off"), False

    def preferred(item):  # a part of its members' own assembly (no export), a face looking up (under it), the nearest
        (dist, _, n), u = item
        return (any(u.part.owner is not m.owner for m in ask.members), float(np.dot(n, ask.down)) > clr.UNDER.value,
                dist)

    whys = []
    for (dist, foot, n), u in sorted(hits, key=preferred):
        under = float(np.dot(n, ask.down)) < clr.UNDER.value  # a face looking up, under the cable
        host_built = _below(node, u.part)
        placed = _seat(host_built, foot, n, tangent)
        if placed is None:
            whys.append((under, f"no face of {rel(node, u.part)} under it as a Clip line puts it: declare a clip "
                                f"yourself on a face it can name", False))
            continue
        seat, face, at, along, lu = placed
        process = process_of_part(u.part)
        first, blocked, warned, spanned = None, None, None, None
        for spec, fix in _rows(ask, process, _case(node, ask, host_built, seat, 0.0)):
            tie = clr.default_tie(spec)
            if spec.family == "tie_slot" and tie is None:
                continue
            width = clr.clip_width(spec, tie)
            if clr.clip_axis(spec, ask.D) + clr.REACH.value < dist - 1e-9 or width / 2 > room + 1e-9:
                continue
            case = _case(node, ask, host_built, seat, width)
            if not clr.passes(spec, case, fix):
                first = first or _why_not(spec, fix, case)
                continue
            world = np.asarray(host_built.to_world(seat.origin))
            wn, wu = _world_dir(host_built, seat.n), _world_dir(host_built, lu)
            body, found = _body_meets(node, ask, spec, world, wu, wn, u.part)
            if found:
                blocked = blocked or (spec, found)
                continue
            way_u = wu if float(wu @ tangent) >= 0 else -wu
            way = Way(tuple(world + clr.clip_axis(spec, ask.D) * wn), tuple(way_u))
            fix = fix if fix is not None and spec.family in clr.FIXED else clr.FIXED.get(spec.family)
            offer = Offer(spec.name, fix, u.part, u.part.owner, face, at, along, width, way, body,
                          clr.warnings_of(spec, fix, case))
            why = accept(offer) if accept is not None else None
            if why is not None:  # W2 fix E3: its spans fail here; the next row, then the next place
                spanned = spanned or f"its {spec.name} on {rel(node, u.part)} makes spans that fail: {why}"
                continue
            if not offer.warns:
                return offer, None, False
            warned = warned or offer
        if warned is not None:
            return warned, None, False
        if blocked is not None:
            whys.append((under, _blocked_text(node, u.part, *blocked), blocked[1][0][0].pipe))
        elif spanned is not None:
            whys.append((under, spanned, False))
        elif first:
            whys.append((under, f"no row mounts on {rel(node, u.part)} there ({first}): pick another face, or declare "
                                f"a row from aicad help clips' Choosing a row that passes there", False))
        else:  # E's re-review m7: the line names a fix
            whys.append((under, f"no row's axis reaches the cable on {rel(node, u.part)} there within "
                                f"{clr.REACH.value:g}mm: bring the span within a clip's reach (route it along a face, "
                                f"give it a stand-off, or move its ends down), or declare a clip on it yourself",
                         False))
    return next(((None, why, beside) for up, why, beside in whys if up), (None, *whys[0][1:]))


def _body_meets(node, ask, spec, world, wu, wn, host) -> tuple:
    """`(body, hits)`: a clip of `spec` placed at `world` (x along `wu`, z along `wn`) on `host`, and what its body
    meets there (`kernel.clip_clear`): every part but `host`, every clip, every cable but the span's members, and every
    clip and span offered before it in this node's plan; `(None, [])` for a row with no body (a printed tie slot)."""
    local = cc.body_of(spec)
    if local is None:
        return None, []
    body = cc.placed(local, tuple(world), tuple(wu), tuple(wn))
    near = cc.neighbours(node, ask.motions, {id(host)}, {id(m) for m in ask.members}, ask.plan.facts_of,
                         ask.plan.offered)
    return body, cc.hits(body, near)


def _blocked_text(node, host, spec, found) -> str:
    """Why no row clears its neighbours where a proposal would put it: the first thing the first row's body meets, and
    the fix that works for it."""
    near, v = found[0]
    if near.pipe:
        fix = ("share one clip for both by hand (one Clip(...) on a face under them, sized for their bundle, then that "
               "one clip in each one's via), or route them further apart")
    else:
        fix = (f"route the cable further from {near.words}, or declare a clip by hand where one clears it (cables_ok's "
               f"clear on it says how far to move it)")
    size = f"{round(v, 1) + 0.0:g}mm³" if v >= 0.05 else "within its contact"
    return f"its {spec.name} on {rel(node, host)} would run into {near.words} ({size}): {fix}"


def _process_of():
    from aicad.process import process_of
    from aicad.profile import active_profile

    profile = active_profile()
    return lambda part: process_of(part, profile).value


def _adjacent(m, a, b):
    """The item of `m`'s via that the span between clips `a` and `b` leaves from (the one of them first in its via),
    or None when they are not next to each other in it."""
    via = m.via
    for x, y in zip(via, via[1:]):
        if {id(x), id(y)} == {id(a), id(b)}:
            return x
    return None


def propose(node, decl, f, fr, limit: float, members, plan) -> str:
    """The fix for a still span over `limit` (W2 spec §8): ⌈L ÷ limit⌉ − 1 clips evenly along its straight (each moved
    up to a quarter of the spacing to the nearest place one passes, the spans it makes read at each place before it is
    taken, so a place whose spans fail moves on: W2 fix E3), each on the face under it, its row the nearest
    clip's on that process, else the process's default, else the smallest base that holds it (`_rows`), each checked
    before it is offered (its row and mount by the clip rules' verdict, its body clear of its neighbours and of what
    `plan` offered before it, the spans it makes within the limit, turning and clear, as `cables_ok` reads them once
    pasted): "fix: add ..." ready to paste, or why none is offered. A span its clips' cables share gets one clip for
    their bundle, in each member's via (T8 I1), or none, saying to share one by hand (Decision 26), never one each; its
    members are the cables that run it, one clip after the other (a cable through both clips with another between them
    runs another span: E's re-review m4). What is offered joins `plan`'s."""
    cable = decl.cable
    a0, b0 = _clip_of(fr.stop_a), _clip_of(fr.stop_b)
    members = tuple(m for m in members if m is cable or _adjacent(m, a0, b0) is not None)
    shared = len(members) > 1
    view = _view(fr, members)
    places = clr.split_at(view.length, limit)
    spacing = view.length / (len(places) + 1)
    ask = Ask(cable, members, clr.bundle_d([m.spec.od.value for m in members]), _stop_motions(node, fr.stop_a),
              tuple(getattr(decl, "down", (0.0, 0.0, -1.0))), _vertical(fr, getattr(decl, "down", (0, 0, -1)))[0],
              spacing, _near(members, (view.stop_a, view.stop_b)), plan)
    offers = []
    for s_ in places:
        tried = _places(view.pieces, s_, spacing / 4)
        if not tried:
            why = f"no straight near {_mm(s_)} along it: route it straighter, or give span= with a reason"
            return _by_hand(fr, members, *_ends(view), why) if shared else f"No clip offered for {_span_text(fr)}: {why}."
        first, beside = None, None
        k, last = len(offers), len(offers) == len(places) - 1

        def accept(o, k=k, last=last):  # W2 fix E3 (E2's re-review I1): the spans it makes, before its place is taken
            return _check_offers(node, ask, view, fr, [*offers, o], limit, only=(k, k + 1) if last else (k,))[0]

        for point, tangent, room in tried:
            offer, why, by_cable = _offer(node, ask, point, tangent, room, accept)
            if offer is not None:
                break
            first = first or why
            beside = beside or (why if by_cable else None)
        if offer is None:  # W2 fix E3: a cable beside it blocks every place; else the nearest place's reason
            first = beside or first
            if shared:
                return _by_hand(fr, members, *_ends(view), f"at {_mm(s_)} along it: {first}")
            return f"No clip offered for {_span_text(fr)} at {_mm(s_)} along it: {first}."
        offers.append(offer)
    why, made, warns = _check_offers(node, ask, view, fr, offers, limit)
    if why:
        return _by_hand(fr, members, *_ends(view), why) if shared else f"No clip offered for {_span_text(fr)}: {why}."
    names = _names(cable, members, view, offers, plan.taken)
    _offered(plan, ask, fr, offers, names, made)
    text = " ".join(_fix_text(node, ask, view, k, o, names, warns) for k, o in enumerate(offers))
    if shared:  # E's re-review m2: every member's line prints it; pasted from each, the clip would be two
        text += " Every member's span line prints this fix: paste it once."
    return text


def _offered(plan, ask, fr, offers, names, made) -> None:
    """What a proposal offers joins `plan`'s (W2 fix E2), for every proposal after it to clear: each clip's body, and
    each member's spans as they would run once it is pasted."""
    from aicad.parts import cable_rules as cr

    who = _and([m.name for m in ask.members])
    holds = frozenset(id(m) for m in ask.members)
    for name, o in zip(names, offers):
        if o.body is not None:
            plan.offered.append(cc.Near(f"{name}, the clip {who}'s span line offers", o.body, cc._box(o.body),
                                        holds=holds))
    for m in ask.members:
        r = (fr.rho if fr.rho is not None else m.spec.od.value / 2) - cr.CONTACT.value
        for pieces in made:
            shape = cc.pipes(pieces, r)
            if shape is not None:
                plan.offered.append(cc.Near(f"{m.name}'s span to {_and(names)} once {who}'s span line is pasted",
                                            shape, cc._box(shape), pipe=True, cable=m))


def _ends(view) -> tuple:
    return _clip_of(view.stop_a), _clip_of(view.stop_b)


def _by_hand(fr, members, a, b, why: str) -> str:
    """Decision 26: no clip offered for a span a bundle shares, and how to share one by hand."""
    names = _and([m.name for m in members])
    return (f"No clip offered for {_span_text(fr)}, which {names} share: {why}: share a clip by hand: one Clip(...) on "
            f"a face under it, sized for the bundle, declared where each of them can name it, then that one clip in "
            f"each one's via between {a.name} and {b.name} (never one each).")


def _and(words) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _check_offers(node, ask, view, fr, offers, limit, only=None) -> tuple:
    """`(why, made, warns)`: why the offered clips fail once pasted (the spans they make over the limit or unable to
    turn, or not clear, as `cables_ok`'s clear reads each: its stops' own parts less their d/2, `span_meets`; or into
    a clip offered before them, `ask.plan`: W2 fix E2), each naming a fix, else None, the spans they make, and the
    warnings those spans will carry (a bundle's piece over FAA's 305mm warns cable-bundle-ties: E's re-review m1).
    `only`: the spans to read, by index from the span's first stop (a place being tried: W2 fix E3), else all."""
    from aicad.kernel.cables import held_ways
    from aicad.parts import cable_rules as cr

    ways = [view.way_a]
    for o in offers:
        entry, leave = held_ways(o.way, 1, o.width)
        ways += [entry, leave]
    ways.append(view.way_b)
    pairs = list(zip(ways[0::2], ways[1::2]))
    index = range(len(pairs)) if only is None else [k for k in only if k < len(pairs)]
    made = {}
    for k in index:
        found = span(*pairs[k], fr.radius)
        if found is None:
            return (f"a span it makes can't turn at R{fr.radius:g}: route the cable straighter there, or declare its "
                    f"clips by hand where the spans between them turn"), None, ()
        if found.length > limit + 1e-9:
            return (f"a span it makes is {_mm(found.length)}, still over {limit:g}mm: declare its clips by hand where "
                    f"the spans between them stay within {limit:g}mm"), None, ()
        made[k] = found.pieces
    stops = [{id(p) for p, _ in seats(node, view.stop_a[1])} if view.stop_a[0] == "port" else set()]
    stops += [{id(o.host)} for o in offers]  # a catalogue clip sits on its host (`parts.cable_checks.sits_on`)
    stops.append({id(p) for p, _ in seats(node, view.stop_b[1])} if view.stop_b[0] == "port" else set())
    units: dict = {}
    mine = {id(m) for m in ask.members}
    bodies = [n for n in ask.plan.offered if not n.pipe and not (n.holds & mine)]
    for m in ask.members:
        r = fr.rho if fr.rho is not None else m.spec.od.value / 2
        skip = {id(c) for c in (*m.chains, *m.clips)}
        for k, pieces in made.items():
            met, _ = span_meets(node, m, pieces, r, (stops[k], stops[k + 1]), ask.motions, skip, units)
            if met is not None:
                what = rel(node, met[0].part)
                return (f"its spans pass into {what}: route the cable further from {what}, or declare a clip by hand "
                        f"where its spans clear it (cables_ok's clear on the cable names what it meets)"), None, ()
            shape = cc.pipes(pieces, r - cr.CONTACT.value) if bodies else None
            if shape is not None:
                found = cc.hits(shape, bodies)
                if found:
                    return (f"its spans would pass into {found[0][0].words}: route the cable further from it, or "
                            f"declare a clip by hand where its spans clear it"), None, ()
    made = [made[k] for k in sorted(made)]
    warns = ()
    if len(ask.members) > 1 and any(sum(p.length for p in pieces) > clr.BUNDLE_TIES.value + 1e-9 for pieces in made):
        warns = ("cable-bundle-ties",)
    return None, made, warns


def _names(cable, members, view, offers, taken: set) -> list:
    """Each offered clip's name, free in the assembly declaring it and among every line this build prints (`taken`, the
    plan's): `<cable>_c<k>` for a cable's own
    span, `<clip a>_<clip b>_c<k>` for a span its members share (the same in each member's line)."""
    stem = f"{_clip_of(view.stop_a).name}_{_clip_of(view.stop_b).name}" if len(members) > 1 else cable.name
    out, k = [], 0
    for o in offers:
        while True:
            k += 1
            name = f"{stem}_c{k}"
            sentinel = object()
            if name not in taken and _free(o.holder, name, sentinel) and _free(o.holder, f"{name}_mount", sentinel):
                break
        taken.add(name)
        out.append(name)
    return out


def _expr(owner, x) -> str:
    """How `owner`'s build names `x` (a part or a port below it, as a via or an end holds it): `self.base.j`,
    `self.x_corner`, `self.x.beam_clip` (through each sub-assembly's export of it, A1), else its path below `owner`."""
    from aicad.core.part import export_target

    if isinstance(x, Port):
        holder = x.owner
        if holder is owner:
            return f"self.{x.name}"
        if holder.owner is owner:
            return f"self.{holder.name}.{x.name}"
        up = holder.owner
        port = next((p for p in up.ports.values() if p.via is x), None) if up is not None else None
    else:
        if x.owner is owner:
            return f"self.{x.name}"
        up = x.owner
        port = next((p for p in up.ports.values() if p.kind == "part" and export_target(p) is x), None) \
            if up is not None else None
    if port is not None:
        return _expr(owner, port)
    path, p = [], x.owner if isinstance(x, Port) else x
    while p is not None and p is not owner:
        path.append(p.name)
        p = p.owner
    return "self." + ".".join(reversed(path)) + (f".{x.name}" if isinstance(x, Port) else "")


def _item(m, stop):
    """What `m`'s build names a span's stop by: its end as given, its catalogue clip, the frame port in its via, or its
    chain."""
    kind, what = stop
    if kind != "port":
        return what
    if any(what is e for e in m.ends):
        return what
    clip = _clip_of(stop)
    if clip is not None:
        return clip
    return next((v for v in m.via if isinstance(v, Port) and port_origin(v) is port_origin(what)), what)


def _fix_text(node, ask, view, k: int, o: Offer, names: list, warns=()) -> str:
    """One offered clip as lines to paste (W2 spec §8): the Clip line, in the host's assembly's build (exported where a
    member is declared above it; a class placed more than once below the node gets it in each: E's re-review m3), and
    its name in each member's via after the stop it follows there; what it was checked for, and what its rules or the
    spans it makes will warn (`warns`: the spans', E's re-review m1)."""
    name = names[k]
    at = ", ".join(f"{a}={v:g}*mm" for a, v in zip("xyz", o.at) if v is not None)
    fix = f", fix=\"{o.fix}\"" if o.fix else ""
    face = f'"{o.face}"' if not o.face.startswith("(") else o.face
    along = f'"{o.along}"' if not o.along.startswith("(") else o.along
    line = (f"self.{name} = Clip(\"{o.row}\", on=self.{o.host.name}, face={face}, at=xyz({at}), along={along}"
            f"{fix})")
    exported = any(o.holder is not m.owner for m in ask.members)
    where = f", in {type(o.holder).__name__}'s build()" if o.holder is not ask.cable.owner or exported else ""
    placed = _placed(node.part, o.holder)
    if placed > 1:
        where += f" (every {type(o.holder).__name__} gets it: the class is placed {placed} times)"
    if exported:
        line += f" and self.port(\"{name}\", self.{name});"
    else:
        line += ","
    vias = []
    for m in ask.members:
        ref = f"self.{name}" if o.holder is m.owner else f"self.{o.holder.name}.{name}"
        reverse = len(ask.members) > 1 and _adjacent(m, *_ends(view)) is _clip_of(view.stop_b)
        if reverse:  # it runs from clip b: each clip goes in after b, in turn
            stop = _expr(m.owner, _clip_of(view.stop_b))
        elif k == 0:
            stop = _expr(m.owner, _item(m, view.stop_a))
        else:
            prev = names[k - 1]
            stop = f"self.{prev}" if o.holder is m.owner else f"self.{o.holder.name}.{prev}"
        vias.append(f"{ref} in {m.name}'s via after {stop}")
    host = rel(node, o.host)
    head = (f"fix: add one clip for the bundle {_and([m.name for m in ask.members])} share, on {host}'s {o.face} face"
            if len(ask.members) > 1 else f"fix: add a clip on {host}'s {o.face} face")
    said = "".join(f"; it will warn {code} there ({clr.WARNED_FIX[code] + ', or ' if code in clr.WARNED_FIX else ''}"
                   f"allow('{code}', reason=...))" for code in (*o.warns, *(w for w in warns if k == len(names) - 1)))
    return (f"{head}{where}: {line} then {' and '.join(vias)} (checked: its mount, the spans it makes, clear, its body "
            f"clear of its neighbours{said}).")


def _placed(top, part) -> int:
    """How many parts of `part`'s class `top` (the checking node's part) holds, `part` itself among them: only what is
    below the node, which its check cache key covers (a class placed again above it is out of the check's sight: fix
    E2's re-review Important 2)."""
    count, todo = 0, [top]
    while todo:
        p = todo.pop()
        count += type(p) is type(part)
        todo += list(p.children.values())
    return count
