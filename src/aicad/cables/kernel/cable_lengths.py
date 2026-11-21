"""A cable's length and electrics measured: each span's length at its worst pose with its slack and bend, the
marks and clamps, its current, resistance, voltage drop and flex life. Split out of `cables.kernel.measured`, which
re-exports these names and runs the rules."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.analysis.kernel.backbone_reader import cable_reading
from aicad.cards._core import Source
from aicad.checks import FAIL, PASS, Input
from aicad.core.directions import direction_name
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.electrics import pull_ups
from aicad.errors import AicadError
from aicad.cables.kernel.shared import (  # noqa: F401
    _motions, _obstacles, _pipes, _span_text, _stop_motions, _store, _trimmed, _worst, seats, span_meets,
)
from aicad.kernel.evaluate import Built
from aicad.kernel.units import rel
from aicad.cables import rules as cr
from aicad.cables.catalogue import TERMINALS
from aicad.cables.path import AICAD_SAMPLING, FINE, STEP, SWING_BOUND, Way, _place, room
from aicad.traits import has
from aicad.cables.cable import CableError, end_sense, is_exit, joins, model_cables
from aicad.cables.catalogue import CABLES, PLAIN_END
from aicad.cables.kernel.solve import label
from aicad.cables.ok import chain_cables, override_of
from aicad.kernel.measure import circuits_for
from aicad.cables.kernel.posed import unit as _unit


ROOM_POSES = 32  # a span broken over many sampled poses: the room it needs is read at this many of them, spread


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def _source(value, given: str = "") -> str:
    """The title of the source `value` names (a `Sourced` value, a `Factor`, or a `Source` itself), else `given` (a
    plain value of your own: its `CableSpec`'s or `Terminal`'s `source=` text), else that it was given with none."""
    found = value if isinstance(value, Source) else getattr(value, "source", None)
    return getattr(found, "title", None) or given or "given, no source named"


def _kind(value) -> str:
    """A value's provenance for a record: "typical" for a typical or plain (your own, labelled given) value, else
    "datasheet"."""
    found = getattr(value, "source", None)
    return "typical" if found is None or getattr(value, "typical", False) or getattr(found, "kind", "") == "typical" \
        else "datasheet"


@dataclass
class Facts:
    """A cable as `cables_ok` reads it: `solved` at the built pose; each free span's `sampled` (None: no listed
    motion moves its ends apart: one length) and `moves` (its ends' `stop_moves`); `free` its worst free length
    (each span's worst, its bound in), nan when a span has no length at some pose (`unsolved`: it can't turn there,
    and a chord is never counted for it); `bound` the bounds summed; `rooms` each broken span's room, read once;
    `crossings` (crossings spec §5) its spans' humps at the poses read where they move relative to a cable they lie
    over (`kernel.crossings.Reads`; None: none)."""

    solved: object
    sampled: list
    free: float
    bound: float
    moves: list = field(default_factory=list)
    rooms: dict = field(default_factory=dict)
    crossings: object = None

    @property
    def unsolved(self) -> list:
        """`[(free span, its sample or None), ...]`: the spans with no length as built or at a sampled pose."""
        return [(fr, s) for fr, s in zip(self.solved.free, self.sampled)
                if fr.span is None or (s is not None and s.broken is not None)]


def pose_text(motions, keys, positions) -> str:
    """A sampled pose as `-o` overrides where each motion's place is a parameter's own value (`-o x_pos=150mm`,
    `aicad.cables.ok.override_of`), else as the motions' labels (`x.plate at 150mm`)."""
    out = []
    for k, p in zip(keys, positions):
        m = motions[k]
        name = override_of(m)
        value = round(p, 3) + 0.0
        out.append(f"-o {name}={value:g}{_unit(m)}" if name else m.label(value))
    return " ".join(out) if all(t.startswith("-o ") for t in out) else ", ".join(out)


def _broken(node, decl, f: Facts, free, s) -> tuple:
    """`(where, have, need)` for a span with no length (Facts.unsolved): as built, or else the sampled pose at which
    it needs the most room, `have` its ends' distance there and `need` the room `cable_path.room` gives (None: no
    distance along that line gives a span: a port must turn; reported at the first such pose). Read at up to
    `ROOM_POSES` of its broken poses (the sampler's, `Sampled.broken_at`: the grid was solved again),
    spread over them, and kept on `f`."""
    if free.index in f.rooms:
        return f.rooms[free.index]
    if free.span is None or s is None or not s.motions:
        out = ("as built", math.dist(free.way_a.point, free.way_b.point), room(free.way_a, free.way_b, free.radius))
        f.rooms[free.index] = out
        return out
    motions = decl.motions
    moves_a, moves_b = f.moves[free.index]
    grid = np.asarray(s.broken_at, dtype=float)
    if len(grid) > ROOM_POSES:
        grid = grid[np.unique(np.linspace(0, len(grid) - 1, ROOM_POSES).round().astype(int))]
    ats = [motions[k].at for k in s.motions]
    pa, da = _place(free.way_a, moves_a, s.motions, ats, grid)
    pb, db = _place(free.way_b, moves_b, s.motions, ats, grid)
    best = None
    for i in range(len(grid)):
        a, b = Way(tuple(pa[i]), tuple(da[i])), Way(tuple(pb[i]), tuple(db[i]))
        have, need = math.dist(a.point, b.point), room(a, b, free.radius)
        if need is None:
            best = (i, have, None)
            break
        if best is None or need - have > best[2] - best[1]:
            best = (i, have, need)
    i, have, need = best
    out = (f"at {pose_text(motions, s.motions, tuple(float(x) for x in grid[i]))}", have, need)
    f.rooms[free.index] = out
    return out


def _no_length(node, decl, f: Facts) -> str | None:
    """The spans that have no length, each with its pose (the turn line's), or None: a span that can't turn counts
    no chord (W1 spec §7: "never a chord")."""
    spans = [f"{_span_text(free)} can't turn at R{free.radius:g} {_broken(node, decl, f, free, s)[0]}"
             for free, s in f.unsolved]
    return "; ".join(spans) if spans else None


U_TURN = 0.5  # cos 60deg: a cable that runs at an end within 60deg of back along its chord turns back there


def _flipped_n(port) -> str:
    normal = getattr(port_origin(port).ref, "normal", None)
    return "its n reversed" if normal is None else f"n={direction_name(tuple(-c for c in normal))}"


def _u_turns(node, decl, f: Facts) -> str:
    """`"<sentence>; "` per end of the cable (a terminal or a junction) whose n sends it back the way it came as built
    (the W2 baseline cable probe's stuck point 3), each naming the n to give; or "". It comes first in the failing
    rule's message: a U-turn's only other sign is a turn or a length that fails."""
    cable, spans = decl.cable, f.solved.free
    name, out = rel(node, cable), []
    for free, i, port in ((spans[0], 0, cable.ends[0]), (spans[-1], 1, cable.ends[1])) if spans else ():
        stop = free.stop_a if i == 0 else free.stop_b
        if stop[0] != "port" or stop[1] is not port:
            continue
        chord = np.subtract(free.way_b.point, free.way_a.point)
        size = float(np.linalg.norm(chord))
        run = (free.way_a if i == 0 else free.way_b).direction
        if size < 1e-6 or float(np.dot(run, chord)) / size > -U_TURN:
            continue
        n = _flipped_n(port)
        if i == 0:
            out.append(f"{name} leaves {free.a} along its n, away from {free.b}, and turns back: point n toward "
                       f"{free.b} ({n})")
        elif end_sense(cable) > 0:
            out.append(f"{name} arrives at {free.b} along its n, back toward {free.a}, and turns back: a junction's n "
                       f"is the way the run goes on ({n})")
        else:
            out.append(f"{name} arrives at {free.b} from behind it and turns back: a terminal's n points out toward "
                       f"its cable ({n})")
    return "".join(s + "; " for s in out)


def end_terms(cable) -> list:
    """Each end's `(name, allowance mm, provenance, source, terminal or None)` (W1 spec §1, Decision 17): a part's
    own exit 0 (its lead starts there), a `Terminal`'s allowance (W3, Decision 10: `Cable.terminal_at`, the port's own
    or, at a `Socket` port, the one it is crimped with), any other end (no terminal, a panel `Connector`) 10mm
    typical."""
    from aicad.catalog import Connector

    out = []
    for i, port in enumerate(cable.ends):
        hw = port.hardware
        term, why = cable.terminal_choice(i)
        if is_exit(port):  # none taken: a rule (Decision 17), not a measure
            out.append((f"{port_origin(port).owner.name}'s exit", 0.0, "derived", "its lead starts there", None))
        elif term is not None:
            source = _source(term.allowance, term.source)
            out.append((term.name, term.allowance.value, _kind(term.allowance),
                        f"{source}; at {hw.name}: {why}" if why else source, term))
        elif why:  # a socket with no terminal found: a plain end, saying why
            out.append((f"{hw.name} ({why}: a plain end)", PLAIN_END.value, "typical", PLAIN_END.source.title, None))
        else:
            what = (f"{hw.name} (a panel connector)" if isinstance(hw, Connector) else "a plain end" if hw is None
                    else f"{getattr(hw, 'name', type(hw).__name__)} (not a terminal: a plain end)")
            out.append((what, PLAIN_END.value, "typical", PLAIN_END.source.title, None))
    return out


def _joined(cable) -> tuple:
    """`cable` and every cable in the model joined to it through junctions (ports two cables end at; never a `Socket`
    port, W3 Decision 9), in turn."""
    others = model_cables(cable)
    group, todo = {id(cable): cable}, [cable]
    while todo:
        c = todo.pop()
        for other in others:
            if id(other) not in group and any(joins(p, q) for p in c.ends for q in other.ends):
                group[id(other)] = other
                todo.append(other)
    return tuple(group.values())


def _motors(cable) -> list:
    """The steppers at an end of `cable` or of a cable joined to it, once each, with their torque data."""
    found = {}
    for c in _joined(cable):
        for p in c.ends:
            part = port_origin(p).owner
            if has(part, "motor") and part.spec.torque is not None:
                found[id(part)] = part
    return list(found.values())


def cable_current(node: Built, cable) -> tuple:
    """`(amps, where from)` (Decision 20): `cable`'s own `current=` when given (a driver set below the winding's
    current lowers it; W3 Decision 12: the circuit's own figure beside it); else, on a power circuit (W3, Decision 8:
    `circuits_for` its model's root), the loads beyond it from its source; else the largest of the `current=` of each
    cable joined to it (in series through a junction) and the winding current of a motor at an end of any of them,
    named below `node`; `(None, "")` when none is known, `(None, the walk's reason)` on a power circuit whose loads
    have no figure. A signal circuit gives its input's pull-up (Decision 13): the amps= its input states (E7), else
    its controller's (`aicad.electrics.pull_ups`), else `(None, why)`. A circuit the walk refuses (two
    sources, a loop) raises its refusal (`bad-cable`) here, never at record time."""
    root = cable
    while root.owner is not None:
        root = root.owner
    walk = circuits_for(root)
    refused = walk.refused(cable)
    if refused is not None:
        raise CableError(f"{rel(node, cable)} is on a circuit aicad can't walk: {refused}", source=cable.source)
    circuit = walk.of(cable)
    if circuit is not None and circuit.kind == "signal":  # W3 Decision 13: the input's pull-up, fit-checked only
        found = walk.current(cable)
        if found.given:
            return found.amps.value, f"{rel(node, cable)}'s current="
        if found.amps is None:  # no pull-up stated or declared: fit-checked at no current
            return None, found.rule
        # the controller's pull-up's words, or the input's own (Power.signal("in", amps=), E7), naming its port
        return found.amps.value, next((r for r in pull_ups.rules() if r in found.rule), found.rule)
    if circuit is not None and circuit.kind == "power":
        found = walk.current(cable)
        own = circuit.currents[id(cable)]
        from_ = f"the circuit from {rel(node, circuit.source.owner)}.{circuit.source.name}"
        if found.given:
            figure = "no figure" if own.amps is None else f"{own.amps.value:g}A"
            return cable.current, f"{rel(node, cable)}'s current=; {from_}'s {figure}"
        if found.amps is not None:
            return found.amps.value, f"{from_}: {found.rule}"
        if cable.current is None:  # (Task 5's M1): the walk's reason, never W1's figure in its place
            return None, f"{from_}: {found.rule}"
    if cable.current is not None:
        return cable.current, f"{rel(node, cable)}'s current="
    best = (None, "")
    for c in _joined(cable):
        if c.current is not None and (best[0] is None or c.current > best[0]):
            best = (c.current, f"{rel(node, c)}'s current=")
    for motor in _motors(cable):
        amps = motor.spec.torque.current
        if amps is not None and (best[0] is None or amps > best[0]):
            best = (amps, f"{rel(node, motor)}'s winding")
    return best


def clamp_spans(cable, f: Facts) -> dict:
    """`{span index: the clamp port}`: the spans from a chain's bracket to its external clamp (Decision 24: the cut
    list's bracket-to-clamp term, no slack)."""
    out = {}
    for free in f.solved.free:
        stops = {free.stop_a[0]: free.stop_a[1], free.stop_b[0]: free.stop_b[1]}
        for chain, end, port in cable.clamps:
            if stops.get(end) is chain and stops.get("port") is port:
                out[free.index] = port
    return out


def slacked(cable, fr) -> bool:
    """Whether a free span takes the slack (W2 spec §6, FAA 11-146c and 11-118): a terminal span (one end a cable's
    end: a terminal, a junction, a part's exit) or a moving span (its ends move apart); a still span between two
    supports (clips, a chain's bracket, an external clamp) is cut taut."""
    ends = {id(p) for p in cable.ends}
    return fr.moving or any(s[0] == "port" and id(s[1]) in ends for s in (fr.stop_a, fr.stop_b))


def length_terms(cable, f: Facts) -> dict:
    """The cut length's terms (W1 spec §7): `free` (the free spans at their worst, the bound in, less the clamps'),
    `slack`, `taut` (W2 spec §6: the part of `free` on still spans between supports, which takes no slack), `chain`
    (its sections), `clamps` (bracket to clamp), `clips` (the straights through catalogue clips), `lanes` (W2 spec §5:
    `lane_bound`), `ends` (`end_terms`), `loop`, `exact`, `cut` (up to 10mm) and `band` (A-620's plus):
    exact = (free - taut)·(1 + slack) + taut + chain + clamps + clips + lanes + ends + loop."""
    clamped = clamp_spans(cable, f)
    clamps = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled) if fr.index in clamped)
    ends = end_terms(cable)
    clips = f.solved.held_length  # W2: straight through each catalogue clip, no slack
    lanes = lane_bound(cable, f)  # W2 spec §5: its place in each bundle, (D - d)/2 a span end at a shared clip
    taut = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)
               if fr.index not in clamped and not slacked(cable, fr))  # W2 spec §6: still spans between supports
    cut, exact = cr.cut(f.free - clamps - taut, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
                        cable.loop.value, clips + lanes, taut)
    return {"free": f.free - clamps, "slack": cable.slack, "taut": taut, "chain": f.solved.chain_length,
            "clamps": clamps, "clips": clips, "lanes": lanes, "ends": ends, "loop": cable.loop.value, "exact": exact,
            "cut": cut, "band": cr.band(cut)}


def lane_bound(cable, f: Facts) -> float:
    """mm: how much longer `cable` may run for lying off its bundles' axes (W2 spec §5): each cable is laid on the
    bundle's axis at a clip several cables share, and its real lane is up to (D - d)/2 off it, so each free span end
    at such a clip adds that (W1's bound premise: a span changes length no faster than its ends move), and a span the
    bundle shares adds (D - d)/2 per radian it turns (the outer lane round each arc: the final review's Important 1).
    Loose by design: A-620 is plus-only."""
    reads = f.crossings
    return sum(span_lanes(cable, fr, reads.most(fr.index, _turned(fr), "turns")
                          if reads is not None and fr.index in reads.spans else None) for fr in f.solved.free)


def _turned(fr) -> float:
    """rad: free span `fr`'s arcs' turn as drawn (a hump's ramps in: crossings spec §2), 0 when it can't turn."""
    if fr.span is None:
        return 0.0
    return sum(p.angle for p in fr.pieces if hasattr(p, "angle")) if fr.extra > 0 else sum(fr.span.turns)


def span_lanes(cable, fr, turns: float | None = None) -> float:
    """mm: free span `fr`'s part of `lane_bound` (`clip_rules.span_lane`): (D - d)/2 at each of its ends in a clip
    several cables share, and, on a span its bundle shares (`fr.rho` its D/2), (D - d)/2 x its arcs' turn as drawn
    (a hump's ramps in: crossings spec §2; `turns`, the most it turns at the poses its humps were read at)."""
    from aicad.cables.clip_rules import span_lane
    from aicad.cables.clips import clip_bundle, clip_cables

    d = cable.spec.od.value
    ends = []
    for stop in (fr.stop_a, fr.stop_b):
        owner = port_origin(stop[1]).owner if stop[0] == "port" else None
        if owner is not None and has(owner, "clip") and len(clip_cables(owner)) > 1:
            ends.append(clip_bundle(owner))
    D = 2 * fr.rho if fr.rho is not None else d
    return span_lane(d, ends, D, _turned(fr) if turns is None else turns)


def extreme_pose(decl, f: Facts, shortest: bool = False) -> str | None:
    """The pose at which the cable's changing spans are longest (or shortest), as `-o` overrides (`pose_text`): one
    pose when they share it, else each span's ("span 0 at ...; span 2 at ...": the cable's worst sums each span's
    worst, which may be at different poses); None when no listed motion moves a span's ends apart."""
    moving = [(fr, s) for fr, s in zip(f.solved.free, f.sampled)
              if s is not None and s.motions and not math.isnan(s.worst)]
    if not moving:
        return None
    poses = [(fr, pose_text(decl.motions, s.motions, s.shortest_at if shortest else s.worst_at)) for fr, s in moving]
    if len({p for _, p in poses}) == 1:
        return poses[0][1]
    return "; ".join(f"span {fr.index} at {p}" for fr, p in poses)


def _steps_text(decl, f: Facts) -> str:
    """How the changing spans were sampled: each motion's spacing (`Sampled.steps`: 1mm along a slide, a swing's in
    degrees, wider where the grid was widened past `MAX_POSES`)."""
    seen = {}
    for s in f.sampled:
        if s is None or not s.motions:
            continue
        for k, h in zip(s.motions, s.steps):
            seen.setdefault(f"{h:.3g}{_unit(decl.motions[k])}", None)
    return " and ".join(seen) or "1mm"


def given_length(cable):
    """The length `cable` comes in (Decision 32: its `length=`, else a stock lead's), or None (it is cut)."""
    return cable.length if cable.length is not None else cable.spec.stock


def marks(node: Built, cable, f: Facts, terms: dict) -> tuple[list, list]:
    """`(clamp marks, clip marks)`, each `[(where, mm from end a), ...]` along the cut cable, from one walk (W2 fix,
    T7 m3): end a's allowance, then each part in order: a free span at its worst with its slack (a terminal or moving
    span's; none on a still span between supports, a bracket-to-clamp span, or a cable that comes in its length: its
    excess is a coil to stow) and its lanes (`span_lanes`: (D - d)/2 at each of its ends in a clip it shares, the
    lane it may lie in there, and per radian of a shared span's turn, counted with the span so a clip after a shared
    span is marked past them), each chain
    section its length, each catalogue clip's straight. A strain relief (Decision 25): a bracket's own clamp at the
    bracket, an external one at its port, none where a clamp is removed; a clip at its middle, where the installer
    ties it (W2 spec §9). A service loop is at end b."""
    slack = 0.0 if given_length(cable) is not None else cable.slack
    clamped = clamp_spans(cable, f)
    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
    clamps, clips, run = [], [], terms["ends"][0][1]
    for part in f.solved.parts:
        if hasattr(part, "clip"):  # W2: straight through a catalogue clip
            clips.append((rel(node, part.clip), run + part.length / 2))
            run += part.length
        elif hasattr(part, "span"):  # a free span
            lanes = span_lanes(cable, part)
            if part.index in clamped:
                first = part.stop_a[0] == "port"  # the clamp before its bracket
                where = part.a if first else part.b
                clamps += [(where, run)] if first else []
                run += worst[part.index] + lanes
                clamps += [] if first else [(where, run)]
            else:
                run += worst[part.index] * (1 + (slack if slacked(cable, part) else 0.0)) + lanes
        else:  # a chain section
            relief = dict(zip(("fixed", "moving"), part.chain.clamps))
            leave = "moving" if part.enter == "fixed" else "fixed"
            for end, at in ((part.enter, run), (leave, run + part.length)):
                if relief[end] == "bracket":
                    clamps.append((f"{rel(node, part.chain)}.{end}", at))
            run += part.length
    return clamps, clips


def _end_words(name: str, allowance: float, provenance: str) -> str:
    said = {"datasheet": "sourced", "typical": "typical"}.get(provenance, "its lead starts there")
    return f"{name} {allowance:g} ({said})"


def _length(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    unsolved = _no_length(node, decl, f)
    if unsolved:  # no record: the cut list is never written from a chord
        return FAIL, (_u_turns(node, decl, f)
                      + f"{rel(node, cable)}: no length where {unsolved}: a span that can't turn has no length (aicad "
                      f"never counts its chord), so no cut: the turn line's fix first"), None, ()
    t = length_terms(cable, f)
    worst, shortest = extreme_pose(decl, f), extreme_pose(decl, f, shortest=True)
    slack = "typical" if cable.slack == cr.SLACK.value else "given"
    given = given_length(cable)  # a length it comes in: never cut
    times = "" if given is not None else f"; ×{1 + cable.slack:g}, {slack}"
    # W2 spec §6: where the slack stows, and the still spans cut taut
    stow = "" if given is not None else (
        f"; the slack on its terminal and moving spans{slack_places(node, cable, f) or ': none'}"
        + (f"; {_mm(t['taut'])} taut between supports" if t["taut"] else ""))
    from aicad.cables import path as cable_path

    fine = max((s.fine for s in f.sampled if s is not None), default=0.0)  # the step reached
    short = fine > FINE.value * (1 + 1e-9)
    refined = (f"refined where a span's word may change down to {fine:.3g}mm only, short of {FINE.value:g}mm: its "
               f"{cable_path.REFINE_MAX:,} refining solves ran out" if short else
               f"refined to {FINE.value:g}mm where a span's word may change")
    shy = f", refined only to {fine:.3g}mm where a span's word may change" if short else ""
    how = (f"at {worst} (sampled at {_steps_text(decl, f)}, its {_mm(f.bound)} bound included{shy}{times})" if worst
           else f"(one length: no listed motion moves its ends apart{times})")
    bands = [(s.chain, cr.in_chain_band(s.chain.spec.inner_h.value, spec.od.value)) for s in f.solved.sections]
    chains = "".join(f" + chain {_mm(s.length)} ({s.chain.links} links; ±{band:.0f}mm off its neutral line)"
                     for s, (_, band) in zip(f.solved.sections, bands))
    clamps = f" + clamps {_mm(t['clamps'])} (bracket to clamp)" if t["clamps"] else ""
    n_held = len(f.solved.held)
    clamps += (f" + clips {_mm(t['clips'])} (straight through {n_held} clip{'' if n_held == 1 else 's'})"
               if n_held else "")
    clamps += (f" + lanes {_mm(t['lanes'])} (its place in the bundles it shares a clip in, up to (D - d)/2 off "
               f"their axes at each, and per radian of a span they share)" if t["lanes"] else "")
    ends = "".join(f" + {_end_words(n, a, p)}" for n, a, p, _, _ in t["ends"])
    loop = f" + loop {_mm(t['loop'])} (given)" if t["loop"] else ""
    if given is None:
        head = f"cut {t['cut']:g}mm +{t['band']:g}/−0 (A-620)"
    else:  # its run as reaches reads it: the path at its worst, its ends and its loop, no slack
        what = "its length=" if cable.length is not None else "a stock lead of"
        run = f.free + t["chain"] + t["clips"] + t["lanes"] + sum(e[1] for e in t["ends"]) + t["loop"]
        head = f"not cut ({what} {_mm(given.value)}: the reaches line compares): its run {_mm(run)}"
    taut = f" ({_mm(t['taut'])} of it taut: no slack)" if t["taut"] and given is None else ""  # T4 I2: its terms add up
    message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])}{taut} {how}{chains}{clamps}{ends}{loop}{stow}"
    has = t["cut"] if given is None else given.value  # what it weighs: its cut, or the length it comes in
    grams = None if spec.g_per_m is None else spec.g_per_m.value * has / 1000
    row = _row(spec)  # the catalogue row's source, or your own CableSpec's
    at_clamps, at_clips = marks(node, cable, f, t)
    inputs = [Input("cable", cable.path, "declared", cable.source or ""),
              Input("spec", spec.name, *row),
              Input("cores", spec.cores, *row),
              Input("mm2", "" if spec.mm2 is None else spec.mm2.value, _kind(spec.mm2), _source(spec.mm2, spec.source)),
              Input("od", Quantity(spec.od.value, "length"), _kind(spec.od), _source(spec.od, spec.source)),
              Input("free", Quantity(t["free"], "length"), "derived",
                    "all the free spans at their worst, the bound in, the still ones between supports too; the taut "
                    "input is the part of it cut with no slack"),
              Input("worst", worst or "", "derived", "the longest pose sampled"),
              Input("shortest", shortest or "", "derived", "the shortest pose sampled"),
              Input("bound", Quantity(f.bound, "length"), "derived",
                    f"half a sampling step per motion ({AICAD_SAMPLING.title}: {STEP.value:g}mm along a slide, "
                    f"{SWING_BOUND.value:g}mm a swing's step; {refined})"),
              Input("slack", "" if given is not None else t["slack"], "typical" if slack == "typical" else "declared",
                    cr.SLACK_TYPICAL.title if slack == "typical" else "Cable(..., slack=)"),
              Input("taut", Quantity(t["taut"], "length"), "derived",
                    f"the still spans between supports, cut taut ({cr.FAA_SLACK.title})"),
              Input("chain", Quantity(t["chain"], "length"), "derived",
                    ", ".join(f"{s.chain.path}: {s.chain.links} links" for s in f.solved.sections)),
              Input("in_chain_band", ", ".join(f"±{band:.1f}mm" for _, band in bands), "derived",
                    "π·(hi − d)/2: not added (the installer sets it at the clamp marks)"),
              Input("clamps", Quantity(t["clamps"], "length"), "measured", "bracket to clamp"),
              Input("clips", Quantity(t["clips"], "length"), "derived",
                    "straight through each catalogue clip's width (W2 spec §4)"),
              Input("lanes", Quantity(t["lanes"], "length"), "derived",
                    "(D - d)/2 at each span end at a clip it shares, and per radian a span it shares turns: its place "
                    "in the bundle (W2 spec §5)"),
              *(Input(f"end {'ab'[i]}", Quantity(a, "length"), p, f"{n}: {src}")
                for i, (n, a, p, src, _) in enumerate(t["ends"])),
              *(Input(f"terminal {'ab'[i]}", "" if term is None else term.name, "declared", "")
                for i, (_, _, _, _, term) in enumerate(t["ends"])),
              *(Input(f"terminal {'ab'[i]} count", 0 if term is None else spec.cores if term.per_core else 1,
                      "datasheet", "" if term is None else "one on each conductor" if term.per_core else "one per end")
                for i, (_, _, _, _, term) in enumerate(t["ends"])),
              *(Input(f"terminal {'ab'[i]} pins", "" if term is None or term.pins is None else term.pins,
                      "datasheet" if TERMINALS.get(getattr(term, "name", None)) is term else "declared",
                      "" if term is None or term.pins is None else "its pins (Terminal pins=)")
                for i, (_, _, _, _, term) in enumerate(t["ends"])),
              *(Input(f"port {'ab'[i]}", f"{port.owner.path}.{port.name}", "declared", "")
                for i, port in enumerate(cable.ends)),
              Input("shielded", spec.shielded, *row),
              Input("colors", " ".join(spec.colors), row[0], _source(spec.stock, row[1]) if spec.colors else ""),
              Input("pins", " ".join(spec.pins), row[0], _source(spec.stock, row[1]) if spec.pins else ""),
              Input("loop", Quantity(t["loop"], "length"), "declared", "Cable(..., loop=)" if t["loop"] else ""),
              Input("cut", Quantity(t["cut"], "length"), "derived",
                    f"rounded up to {cr.ROUND.value:g}mm ({cr.ROUND.source.title})"),
              Input("given", "" if given is None else Quantity(given.value, "length"),
                    "declared" if cable.length is not None else _kind(given),
                    "" if given is None else "Cable(..., length=)" if cable.length is not None
                    else _source(given, spec.source)),
              Input("band", Quantity(t["band"], "length"), "datasheet", cr.A620.title),
              Input("marks", "; ".join(f"{w} {_mm(at)}" for w, at in at_clamps), "derived",
                    "each strain relief's distance from end a"),
              Input("clip marks", "; ".join(f"{w} {_mm(at)}" for w, at in at_clips), "derived",
                    "each clip's middle from end a, where the installer ties it (W2 spec §9), its lanes counted "
                    "with the spans they end"),
              Input("g_per_m", "" if spec.g_per_m is None else spec.g_per_m.value, _kind(spec.g_per_m),
                    "" if spec.g_per_m is None else _source(spec.g_per_m, spec.source)),
              Input("weight", "" if grams is None else Quantity(grams, "mass"), "derived",
                    "the cut times its g/m" if given is None else "its length times its g/m")]
    return PASS, message, None, tuple(inputs)


def slack_places(node, cable, f: Facts, broken: frozenset = frozenset()) -> str:
    """Where the slack stows (W2 spec §6): `": 12mm at tray.x_motor, 9mm on its span 0 (...) (its ends move apart)"`, a
    terminal span's at its cable end, a moving span's in it. A span in `broken` (it can't turn at a sampled pose: no
    length, so no slack figure; the slack line says it is not measured) is left out: `": none measured"` when it was
    the only one."""
    ends = {id(p) for p in cable.ends}
    out, skipped = [], False
    for fr, s in zip(f.solved.free, f.sampled):
        if not slacked(cable, fr):
            continue
        if fr.index in broken:  # T4 I1: never a figure from the poses that solve
            skipped = True
            continue
        extra = cable.slack * _worst(fr, s)
        if fr.moving:
            out.append(f"{_mm(extra)} on {_span_text(fr)} (its ends move apart)")
            continue
        stop = next(st for st in (fr.stop_b, fr.stop_a) if st[0] == "port" and id(st[1]) in ends)
        out.append(f"{_mm(extra)} at {label(node, stop[1])}")
    return (": " + ", ".join(out)) if out else ": none measured" if skipped else ""


def _row(spec) -> tuple:
    """`(provenance, source)` of a cable's row: a catalogue row's maker (a stock lead's drawing, else its bend factor's
    source: the row's), or your own `CableSpec`'s `source=` text, labelled given (Decision 38)."""
    if CABLES.get(spec.name) is spec:
        return "datasheet", _source(spec.stock if spec.stock is not None else spec.k_moving)
    return "typical", spec.source or "your own cable (no source given)"


def _slack(node, decl, f: Facts):
    lines, unmeasured = [], []
    broken = {fr.index for fr, _ in f.unsolved}
    for free, s in zip(f.solved.free, f.sampled):
        if free.index in broken:  # never a chord
            unmeasured.append(f"{_span_text(free)}: not measured (it can't turn "
                              f"{_broken(node, decl, f, free, s)[0]}: the turn line)")
            continue
        if s is None or not s.motions or math.isnan(s.worst):
            continue
        excess = s.worst - s.bound - s.shortest
        lines.append(f"{_span_text(free)}: {_mm(excess)} at its shortest "
                     f"({pose_text(decl.motions, s.motions, s.shortest_at)})")
    taken = "; ".join(lines) + ": a loop or a clip takes it up (drawn taut)" if lines else ""
    still = [(fr, s) for fr, s in zip(f.solved.free, f.sampled)
             if not slacked(decl.cable, fr) and fr.index not in broken]
    sag = max((cr.sag(_worst(fr, s), 0.0) for fr, s in still), default=0.0)  # cut taut: no extra length to sag
    given = given_length(decl.cable)
    placed = "" if given is not None else (
        f"slack {100 * decl.cable.slack:g}% on its terminal and moving spans"
        f"{slack_places(node, decl.cable, f, frozenset(broken)) or ': none'}"
        + (f"; {len(still)} still span{'' if len(still) == 1 else 's'} between supports taut, "
           f"{'its' if len(still) == 1 else 'each'} sag {round(sag, 2) + 0.0:g} of {cr.SAG_MAX.value:g}mm "
           f"({cr.FAA_SLACK.title})" if still else ""))
    if not lines and not unmeasured:
        taken = "no free span changes length with the listed motions"
    return PASS, "; ".join(x for x in (placed, taken, *unmeasured) if x), None, ()


def _signal(cable) -> bool:
    """Whether `cable` is on a signal circuit (W3 Decision 13), its walk not refused."""
    root = cable
    while root.owner is not None:
        root = root.owner
    walk = circuits_for(root)
    found = None if walk.refused(cable) is not None else walk.of(cable)
    return found is not None and found.kind == "signal"


# W3 Decision 7: a chain-mate is counted in the grouping over a signal's current, the 5mA pull-up the decision read
# (a smaller current heats nothing); a threshold of the ampacity rule, not a controller's figure
GROUPING_AMPS = 0.005


def _grouping(node, cable) -> tuple:
    """`(grouped, riding, unknown)`: Kollmorgen's 0.8 where another cable that carries current (a known current over
    `GROUPING_AMPS`, a signal's) rides a chain `cable` rides (W3 Decision 7), and how many do; `(1.0, 0, ())` alone.
    `unknown` names each chain-mate whose current is not known (none found, or its circuit refused): not counted, and
    the record says so (M3: never silently taken as unloaded). A signal cable with no pull-up given (O5 T3) is a
    signal's, as its 5mA read before: never counted, never unknown."""
    from aicad.electrics.ampacity import GROUPED_TWO

    riding, unknown = {}, {}
    for chain in cable.chains:
        for other in chain_cables(chain):
            if other is cable or id(other) in riding or id(other) in unknown:
                continue
            try:
                amps, _ = cable_current(node, other)
                why = ""
            except AicadError:  # its own rule reports its refused circuit
                amps, why = None, " (its circuit refused)"
            if amps is None and not why and _signal(other):  # a pull-up not given: a signal's, never rated
                continue
            if amps is None:
                unknown[id(other)] = f"{rel(node, other)}{why}"
            elif amps > GROUPING_AMPS + 1e-12:
                riding[id(other)] = other
    return (GROUPED_TWO if riding else 1.0), len(riding), tuple(unknown.values())


def _current(node, decl, f: Facts):
    """W3 (spec §4, Decisions 13 to 15): the cable's current (`cable_current`) held to every link it passes
    (`parts.links`): the conductor, each end's terminal and socket, a socket's conductors, a junction's mate. A link
    that does not fit fails (`cable-fit`); one over its rating passes with `cable-current`; the record lists each."""
    from aicad.electrics.links import links, verdict

    cable = decl.cable
    # temperature[cable]: cables_ok(ambient=), or an analysis's solved one where this run requests it (P4)
    room = getattr(decl, "ambient", 40)
    ambient, solved = cable_reading(cable, room)
    at = ""
    if solved is not None:  # the rating's text gives it to one decimal, rounded up (never cooler than solved)
        ambient = math.ceil(ambient * 10 - 1e-9) / 10
        at = f"; rated at {ambient:g}°C: {solved}"
    amps, origin = cable_current(node, cable)
    root = cable
    while root.owner is not None:
        root = root.owner
    circuit = circuits_for(root).of(cable)
    signal = circuit is not None and circuit.kind == "signal"

    def label(p):
        return f"{rel(node, p.owner)}.{p.name}"

    if amps is None:  # (I1): the fits are read whatever the current (Decision 15); the ratings are not
        found = links(cable, circuit, amps=None, ambient=ambient, label=label, known=False)
        fails, _ = verdict(found)
        inputs = [Input(f"{lk.kind}: {lk.name}", lk.field_text(), lk.provenance if lk.rating is not None else "derived",
                        lk.source or lk.basis) for lk in found if lk.kind != "conductor"]
        if signal:  # no pull-up stated or declared: one sentence, both ways to give it
            head = (f"{origin}: fit only, not rated; give it as Power.signal(\"in\", amps=) on the input's board or "
                    f"as Cable(..., current=){at}")
        else:
            head = (f"no current known ({origin or 'no motor at its ends or through a junction'}): its ratings not "
                    f"checked; give Cable(..., current=){at}")
        if fails:
            return FAIL, f"{head}; " + "; ".join(fails), "cable-fit", inputs
        rest = [lk.text() for lk in found if lk.kind != "conductor"]
        return PASS, head + "".join(f"; {r}" for r in rest), None, inputs
    grouped, riding, unknown = (1.0, 0, ()) if signal else _grouping(node, cable)
    found = links(cable, circuit, amps=amps, ambient=ambient, grouped=grouped, riding=riding, unknown=unknown,
                  label=label)
    fails, overs = verdict(found)
    # (M2): a rated link's provenance follows its source's kind (a maker's or a standard's: datasheet;
    # a public table, an assumed gauge: typical), never "datasheet" for every rating
    inputs = [Input(f"{lk.kind}: {lk.name}", lk.field_text(),
                    lk.provenance if lk.rating is not None else "derived", lk.source or lk.basis) for lk in found]
    head = (f"{amps:g}A ({origin})" if not signal else f"{origin}: fit only, not rated") + at
    rest = [lk.text() for lk in found if not lk.failed and lk.over is None]
    if fails:
        return FAIL, f"{head}: " + "; ".join(fails + [lk.over for lk in found if lk.over] + rest), "cable-fit", \
            inputs
    if overs:
        return PASS, (f"{head} " + "; ".join(overs) + ", or allow('cable-current', reason=...)"
                      + ("; " + "; ".join(rest) if rest else "")), "cable-current", inputs
    return PASS, f"{head}: " + "; ".join(rest), None, inputs


def _resistance(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if spec.mm2 is None:
        return PASS, f"{spec.name}'s core section is unpublished: not checked", None, ()
    given = given_length(cable)  # the length it comes in: its resistance doesn't depend on its path
    if given is None and f.unsolved:  # never a chord
        return PASS, (f"not checked: no length where {_no_length(node, decl, f)} (the turn line's fix first)"), None, ()
    cut = length_terms(cable, f)["cut"] if given is None else given.value  # its cut, or the length it comes in
    ohm = cr.loop_resistance(spec.mm2.value, cut)
    if ohm is None:
        return PASS, (f"{spec.mm2.value:g}mm²: aicad has IEC 60228 class 5 (and LAPP T11 below 0.5mm²) values for "
                      f"{', '.join(f'{k:g}' for k in cr.RESISTANCE)}mm² only: not checked"), None, ()
    motors = [m for m in _motors(cable) if m.spec.torque.resistance]
    share = "" if not motors else (f", {100 * ohm / motors[0].spec.torque.resistance:.0f}% of "
                                   f"{rel(node, motors[0])}'s {motors[0].spec.torque.resistance:g}Ω winding")
    drop, inputs = _drop(node, cable, ohm)
    return PASS, (f"{ohm:.3g}Ω out and back over {cut:g}mm of {spec.mm2.value:g}mm² ({cr.IEC_60228.title}, "
                  f"unchecked){share}{drop}"), None, inputs


def _drop(node, cable, ohm: float) -> tuple:
    """W3 Decision 16: `("; drop 0.21V at 5A, 0.2% of 100V", inputs)`, the loop's volt drop at the cable's current and
    its share of its circuit's volts (where the circuit has rail volts), an info with no threshold (none is sourced);
    `("", ())` with no current known. Volts in plain floats (no resistance dimension: Ω times A, kept as numbers)."""
    try:
        amps, _ = cable_current(node, cable)
    except AicadError:  # the current rule reports the refused circuit
        return "", ()
    if amps is None:
        return "", ()
    volts = ohm * amps
    root = cable
    while root.owner is not None:
        root = root.owner
    circuit = circuits_for(root).of(cable)
    rail = None if circuit is None or circuit.kind != "power" or circuit.volts is None else circuit.volts.value
    of = "" if rail is None else f", {100 * volts / rail:.2g}% of {rail:g}V"
    text = f"; drop {volts:.2g}V at {amps:g}A{of} (info: no threshold is sourced)"
    return text, (Input("drop", f"{volts:.3g}V at {amps:g}A{of}", "derived", "loop resistance x current"),)


def _life(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains and not any(fr.moving for fr in f.solved.free):
        return PASS, "flexes nowhere (no chain, no span across motions): no life to state", None, ()
    if not spec.flex_rated or not spec.life:
        return PASS, f"{spec.name}: no guaranteed life (not chain-rated, or none published)", None, ()
    ks = [(c.spec.r.value / spec.od.value, f"in {rel(node, c)} (R{c.spec.r.value:g})") for c in cable.chains]
    # W2: a free span's k is at its inner surface, its radius less half its cable (k·d + d/2,
    # `cable_rules.free_radius`), or less half its bundle's D on a span its clips' cables share (k·d + D/2: the cable
    # may lie on the bundle's inside; `Free.rho`)
    ks += [((fr.radius - (fr.rho if fr.rho is not None else spec.od.value / 2)) / spec.od.value,
            f"on {_span_text(fr)}") for fr in f.solved.free if fr.moving]
    k, where = min(ks)
    n = cr.life(spec.life, k)
    if n is None:
        return PASS, f"{spec.name} bends at {k:.3g}·d {where}, under its rated {spec.k_moving.value:g}·d: no life " \
                     f"given", None, ()
    return PASS, (f"{spec.name} bends at {k:.3g}·d {where}: {n / 1e6:g} million double strokes guaranteed "
                  f"({spec.life_source.title})"), None, ()
