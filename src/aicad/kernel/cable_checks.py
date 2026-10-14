"""`cables_ok`'s rules measured (W1 spec §6, §7): each cable solved at the built pose (`kernel.cables`), each free
span whose ends the `by=` motions move apart sampled over their ranges with its bound (`parts.cable_path.sample`),
each chain's cables laid out by igus' rules (`parts.cable_rules.layout`). Each rule's message names its source and
the fix.

All lengths mm."""
import math
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np

from aicad.cards._core import Source
from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.kernel.cables import cable_plan, solve_cable
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import rel
from aicad.parts import cable_rules as cr
from aicad.parts.cable_data import KABELSCHLEPP_10D, TERMINALS
from aicad.parts.cable_checks import chain_cables
from aicad.parts.cable_path import AICAD_SAMPLING, FINE, STEP, SWING_BOUND, Motion, Way, _place, room, sample

# one run's solved and sampled cables: (id(node), id(cable), the motions' ids) -> Facts (`run_checks` sets it)
_FACTS: ContextVar[dict | None] = ContextVar("aicad_cable_facts", default=None)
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
    and a chord is never counted for it); `bound` the bounds summed; `rooms` each broken span's room, read once."""

    solved: object
    sampled: list
    free: float
    bound: float
    moves: list = field(default_factory=list)
    rooms: dict = field(default_factory=dict)

    @property
    def unsolved(self) -> list:
        """`[(free span, its sample or None), ...]`: the spans with no length as built or at a sampled pose."""
        return [(fr, s) for fr, s in zip(self.solved.free, self.sampled)
                if fr.span is None or (s is not None and s.broken is not None)]


def _moved_by(motion, part) -> bool:
    """Whether `motion` moves `part`: it, or an assembly holding it, is among the motion's moving parts."""
    p = part
    while p is not None:
        if any(p is x for x in motion.moving):
            return True
        p = p.owner
    return False


def _move(node: Built, motion):
    """How `motion` moves a waypoint, in the world: a slide's ("shift", the world vector of 1mm along it), a swing's
    ("turn", its axis' origin, its axis), per degree."""
    from aicad.kernel.measure import _motion_trsf
    from aicad.kits.mech.swing import Swing

    if isinstance(motion, Swing):
        frame = port_frame(node, motion.about)
        return "turn", tuple(frame.origin), tuple(frame.n)
    v = _motion_trsf(node, motion.shift(motion.at + 1.0)).TranslationPart()
    return "shift", (v.X(), v.Y(), v.Z())


def stop_moves(node: Built, stop, motions) -> dict:
    """The motions (by index into `motions`) that move a free span's end `stop` (("port", port), ("fixed", chain) or
    ("moving", chain)), and how: a chain's fixed bracket moves as the chain does, its moving one with its slide too."""
    kind, what = stop
    out = {}
    for k, m in enumerate(motions):
        if kind == "port":
            moved = _moved_by(m, port_origin(what).owner)
        else:
            moved = _moved_by(m, what) or (kind == "moving" and any(what is c for c in getattr(m, "chains", ())))
        if moved:
            out[k] = _move(node, m)
    return out


def facts(node: Built, cable, motions) -> Facts:
    """`cable` solved as built and each of its free spans sampled over `motions` (W1 spec §4), once per run."""
    from aicad.kits.mech.swing import Swing

    store = _FACTS.get()
    key = (id(node), id(cable), tuple(id(m) for m in motions))
    if store is not None and key in store:
        return store[key]
    solved = solve_cable(node, cable, None, cable_plan(node, cable))
    ranges = [Motion(m.lo, m.hi, m.at, turn=isinstance(m, Swing)) for m in motions]
    sampled, free, bound, moves = [], 0.0, 0.0, []
    for f in solved.free:
        moves_a, moves_b = stop_moves(node, f.stop_a, motions), stop_moves(node, f.stop_b, motions)
        moves.append((moves_a, moves_b))
        if moves_a == moves_b:  # moved together, or not at all: one length
            sampled.append(None)
            free += f.length if f.span is not None else math.nan  # a span that can't turn has none: never its chord
            continue
        s = sample(f.way_a, f.way_b, f.radius, moves_a, moves_b, ranges)
        sampled.append(s)
        free += s.worst if f.span is not None and s.broken is None else math.nan
        bound += s.bound
    out = Facts(solved, sampled, free, bound, moves)
    if store is not None:
        store[key] = out
    return out


def pose_text(motions, keys, positions) -> str:
    """A sampled pose as `-o` overrides where each motion's place is a parameter's own value (`-o x_pos=150mm`,
    `aicad.parts.cable_checks.override_of`), else as the motions' labels (`x.plate at 150mm`)."""
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cable_checks import override_of

    out = []
    for k, p in zip(keys, positions):
        m = motions[k]
        name = override_of(m)
        value = round(p, 3) + 0.0
        out.append(f"-o {name}={value:g}{'deg' if isinstance(m, Swing) else 'mm'}" if name else m.label(value))
    return " ".join(out) if all(t.startswith("-o ") for t in out) else ", ".join(out)


# --- chains -----------------------------------------------------------------------------------------------------------

def chain_layout(chain) -> "cr.Layout":
    """`chain`'s cables laid across its width (`cable_rules.layout`), each named by its path."""
    s = chain.spec
    sep = chain.separator_t()
    return cr.layout(_items(chain), s.inner_w.value, s.inner_h.value, None if sep is None else sep.value)


def _items(chain) -> list:
    """`chain`'s cables as `cable_rules.layout` takes them, each named by its path."""
    return [(c.path, c.spec.od.value, None if c.spec.g_per_m is None else c.spec.g_per_m.value, c.path)
            for c in chain_cables(chain)]


def _holds(spec, items, separator: float | None) -> bool:
    """Whether chain `spec` holds `items` in one row (`cable_rules.layout` in it): every slot within its inner height,
    the slots and separators within its inner width (`separator` thick, else its spec's; one of unknown thickness
    `cable_rules.SEPARATOR_FLOOR`, aicad's own: fix batch 2, any width over the slots held one)."""
    lay = cr.layout(items, spec.inner_w.value, spec.inner_h.value)
    slots, bi = sum(lay.slots), spec.inner_w.value
    if not lay.slots:
        return True
    if max(lay.slots) > spec.inner_h.value + 1e-9 or slots > bi + 1e-9:
        return False
    t = separator if separator is not None else (cr.SEPARATOR_FLOOR.value if spec.separator is None
                                                 else spec.separator.value)
    return slots + lay.count * t <= bi + 1e-9


def _passing_chain(chain, need_r: float | None = None, also=None) -> str:
    """The smallest catalogue chain (by R, then inner width) that bends at `need_r` or more (default: the larger of
    `chain`'s R and its stiffest cable's k_moving·d) and holds its cables (`_holds`, a separator `chain`'s given
    thickness) (Decision 22: bend, slot, width and stack name it the same way); `also(spec, items, separator)` a rule
    it must pass too (fill's, narrow's: fix batch 4)."""
    from aicad.parts.frame_data import CHAINS

    items = _items(chain)
    stiff = max((c.spec.radius(True) for c in chain_cables(chain)), default=0.0)
    r = max(chain.spec.r.value, stiff) if need_r is None else need_r
    given = chain.separator.value if chain.separator.value > 0 else None
    found = sorted((c for c in CHAINS.values() if c.r.value >= r - 1e-9 and _holds(c, items, given)
                    and (also is None or also(c, items, given))), key=lambda c: (c.r.value, c.inner_w.value))
    return found[0].name if found else NO_CHAIN


def _compartments(spec, items, separator: float | None) -> list | None:
    """Each compartment's fill of chain `spec` with `items` laid in it (`cable_rules.layout`): split at the
    separators, each with its share of the spare width (a separator `separator` thick, else its spec's, else
    unknown: none counted); None when the slots and known separators overflow its width."""
    lay = cr.layout(items, spec.inner_w.value, spec.inner_h.value)
    known = separator if separator is not None else None if spec.separator is None else spec.separator.value
    walls = lay.count * (0.0 if known is None else known)
    bi, hi = spec.inner_w.value, spec.inner_h.value
    if sum(lay.slots) + walls > bi + 1e-9 or not lay.ods:
        return None
    spare = max(bi - sum(lay.slots) - walls, 0.0) / len(lay.ods)
    out, start = [], 0
    for i in range(len(lay.ods)):
        if i == len(lay.ods) - 1 or lay.separators[i]:
            group = lay.ods[start:i + 1]
            width = sum(lay.slots[start:i + 1]) + spare * len(group)
            out.append(sum(math.pi * d * d / 4 for d in group) / (width * hi))
            start = i + 1
    return out


def _fills(spec, items, separator) -> bool:
    """Whether every compartment of `spec` with `items` is at most `cable_rules.FILL_MAX` full."""
    found = _compartments(spec, items, separator)
    return found is not None and max(found) <= cr.FILL_MAX.value + 1e-9


def _steady(spec, items, separator) -> bool:
    """Whether `spec` is not narrow and tall (Kabelschlepp: Bi < 2·hi with R over 3x the link's height)."""
    return not (spec.inner_w.value < cr.NARROW.value * spec.inner_h.value
                and spec.r.value > cr.NARROW_R.value * spec.outer_h.value)


NO_CHAIN = "none in the catalogue: a chain of your own (DragChain(spec=ChainSpec(...)))"  # `_passing_chain`'s miss


def _names(chain) -> dict:
    """Each cable's spec name by its path, for a layout's line."""
    return {c.path: c.spec.name for c in chain_cables(chain)}


def _layout_text(chain, lay) -> str:
    return lay.text(_names(chain))


# --- the per-cable rules ----------------------------------------------------------------------------------------------

def _span_text(free) -> str:
    return f"its span {free.index} ({free.a} to {free.b})"


def _bend(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains:
        return PASS, "rides no chain: its free spans' turns are the turn rule's", None, ()
    lines, failed = [], []
    for chain in cable.chains:
        s = chain.spec
        need = spec.radius(True)
        inner = s.r.value - (s.inner_h.value - spec.od.value) / 2
        line = (f"{rel(node, chain)} bends at R{s.r.value:g} ({s.name}): {spec.name} needs R{need:g} "
                f"({spec.k_moving.value:g}·{spec.od.value:g}mm, {spec.k_moving.source.title}); its inner wall at "
                f"R{inner:g} (R − (hi − d)/2)")
        if s.r.value < need - 1e-9:
            stiff = max(chain_cables(chain), key=lambda c: c.spec.radius(True))
            lay = chain_layout(chain)
            r = stiff.spec.radius(True)
            what = (f"bends at R{r:g} or more (its stiffest cable, {stiff.spec.name}) and holds its cables' "
                    f"{_mm(sum(lay.slots))} of slots" + (" and their separators" if lay.count else ""))
            found = _passing_chain(chain, r)
            if found == NO_CHAIN:  # fix batch 3 (Task 11 review minor 9): no smallest one to name
                failed.append(f"{line}: too tight ({cr.IGUS_RADIUS.title}): no catalogue chain {what}: a chain of "
                              f"your own (DragChain(spec=ChainSpec(...)))")
            else:
                failed.append(f"{line}: too tight ({cr.IGUS_RADIUS.title}): {found}, the smallest catalogue chain "
                              f"that {what}")
        else:
            lines.append(line)
    if failed:
        return FAIL, "; ".join(failed), None, ()
    return PASS, "; ".join(lines), None, ()


def _movable(free):
    """The end of a span to move (Decision 10): a clip, a junction or a plain port, never a chain's bracket or a
    part's own cable exit; `(label, other's label)`, or None when neither end may move (a part's exit straight into a
    bracket, or bracket to bracket)."""
    from aicad.parts.cables import is_exit

    def ok(stop):
        return stop[0] == "port" and not is_exit(stop[1])

    if ok(free.stop_a):
        return free.a, free.b
    return (free.b, free.a) if ok(free.stop_b) else None


def _broken(node, decl, f: Facts, free, s) -> tuple:
    """`(where, have, need)` for a span with no length (Facts.unsolved): as built, or else the sampled pose at which
    it needs the most room, `have` its ends' distance there and `need` the room `cable_path.room` gives (None: no
    distance along that line gives a span: a port must turn; reported at the first such pose). Read at up to
    `ROOM_POSES` of its broken poses (the sampler's, `Sampled.broken_at`: fix batch 2, the grid was solved again),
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


def _turn(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    for free, s in f.unsolved:
        k = spec.k_moving if free.moving else spec.k_fixed
        where, have, need = _broken(node, decl, f, free, s)
        ends = _movable(free)
        if ends is None:  # a part's exit straight into a chain's bracket, or bracket to bracket: nothing to move
            fix = ("neither end is one to move (a part's own exit, a chain's bracket): add a clip between them (a port "
                   "in via=), or turn the part")
        else:
            move, other = ends
            fix = (f"a turn this sharp needs {_mm(need)}: move {move} {_mm(need - have)} further from {other}, or "
                   f"turn its port toward it" if need is not None else
                   f"no distance along that line gives one: turn {move}'s port (its n) toward {other}")
        message = (f"{_span_text(free)} can't turn at R{free.radius:g} "
                   f"({'k_moving' if free.moving else 'k_fixed'} {k.value:g}·{spec.od.value:g}mm, {k.source.title}) "
                   f"+ D/2 {round(free.radius - k.value * spec.od.value, 6) + 0.0:g}mm ({cr.AICAD_INNER.title}) "
                   f"{where}: "
                   f"{_mm(have)} between them, {fix}")
        if spec.stock is not None and k.source is KABELSCHLEPP_10D:  # a stock lead's 10·d is aicad's choice: a
            # warning; its length and reach fail (fix batch 4, m3: only where the k is aicad's, not your datasheet's)
            return PASS, (message + f" (its {k.value:g}·d is aicad's choice, so this is a warning, cable-turn; but a "
                          "span that can't turn has no length, so its reaches and length lines fail until it turns)"), \
                "cable-turn", ()
        return FAIL, message, None, ()
    radii = sorted({(fr.radius, fr.moving) for fr in f.solved.free})
    words = ", ".join(f"R{r:g} ({'k_moving: its ends move apart' if m else 'k_fixed'})" for r, m in radii)
    return PASS, (f"every free span turns at its radius as built and at every sampled pose: {words} (k·d + D/2: "
                  f"{cr.AICAD_INNER.title}, as {cr.NEXANS_INNER.title} measures it)"), None, ()


def _rated(node, decl, f: Facts):
    from aicad.parts.cable_data import CABLES

    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains and not any(fr.moving for fr in f.solved.free):
        return PASS, "flexes nowhere (no chain, no span across motions): any cable serves", None, ()
    if spec.flex_rated:
        return PASS, f"{spec.name} is rated for a moving chain ({spec.k_moving.source.title})", None, ()
    radius = min((c.spec.r.value for c in cable.chains), default=None)
    fits = sorted((c for c in CABLES.values() if c.flex_rated and c.cores >= spec.cores
                   and (spec.mm2 is None or (c.mm2 is not None and c.mm2.value >= spec.mm2.value - 1e-9))
                   and (c.shielded or not spec.shielded)
                   and (radius is None or c.radius(True) <= radius + 1e-9)), key=lambda c: c.od.value)
    use = fits[0].name if fits else "a chain-rated cable (none in the catalogue bends that tight: a larger chain)"
    k = spec.k_moving  # fix batch 4 (m3): its own k where your datasheet gives one, 10·d (aicad's choice) where not
    whose = ", aicad's choice" if k.source is KABELSCHLEPP_10D else ""
    laid = f"{k.value:g}·d ({k.source.title}{whose})"
    return PASS, (f"{spec.name} is not rated for a moving chain or span (igus' failure modes: strands fatigue, cores "
                  f"corkscrew, the jacket wears; Kabelschlepp p.2.08): laid at {laid}, its life refused: {use}, or "
                  f"allow('cable-unrated', reason=...)"), "cable-unrated", ()


# --- seated and clear: the cable as built against what doesn't move (W1 fix batch 3) ---------------------------------

def _store(node: Built) -> dict:
    """This run's cache for `node`'s seated and clear readings (in `_FACTS` when a run set it, else fresh)."""
    store = _FACTS.get()
    if store is None:
        return {}
    return store.setdefault(("seat", id(node)), {})


def _motions(node: Built, part) -> frozenset:
    """The ids of the motions below `node` that move `part` (`parts.cables.motions_of`), cached per run."""
    from aicad.parts.cables import motions_of

    cache = _store(node).setdefault("motions", {})
    if id(part) not in cache:
        cache[id(part)] = motions_of(part, node.part)
    return cache[id(part)][0]


def _stop_motions(node: Built, stop) -> frozenset:
    """The motions that move a free span's end `stop` (("port", port) or ("fixed" | "moving", chain)): a chain's moving
    bracket goes with its slide's roll too."""
    from aicad.parts.cables import motions_of

    kind, what = stop
    if kind == "port":
        return _motions(node, port_origin(what).owner)
    moving, rolling = motions_of(what, node.part)
    return moving | rolling if kind == "moving" else moving


def seats(node: Built, port) -> list:
    """`[(part, its placed node), ...]`: what a stop `port` may sit on (seated), those with a body: the parts it sits
    on (`parts.cable_checks.sits_on`, the rule turns leaves them out of the stop's own spans by too, W1 fix batch 6:
    its own part and the parts jointed to it that the same motions move, a board on its tray; Decision 18 puts a
    board's terminals on its tray's ports)."""
    from aicad.kernel.units import _below
    from aicad.parts.cable_checks import sits_on

    out = sits_on(port, node.part, lambda p: _motions(node, p))
    return [(p, b) for p in out for b in (node if p is node.part else _below(node, p),) if b is not None and b.solids()]


def _gap(node: Built, b: Built, point) -> float:
    """The distance from `point` (world) to `b`'s placed bodies, 0 inside them, cached per run."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN

    from aicad.kernel.faces import solids_of

    cache = _store(node).setdefault("gaps", {})
    key = (id(b), tuple(round(c, 9) for c in point))
    if key not in cache:
        shape = cache.setdefault(("shape", id(b)), b.shape)
        found = BRepExtrema_DistShapeShape(shape, BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())
        # W1 fix batch 5 (its fuzz run): a point inside a placed body read its distance to the nearest face, not 0
        # (InnerSolution is never set for a compound of solids against a vertex: OCCT-052)
        inside = found.InnerSolution() or any(
            BRepClass3d_SolidClassifier(solid, gp_Pnt(*point), 1e-7).State() == TopAbs_IN for solid in solids_of(shape))
        cache[key] = 0.0 if inside else found.Value()
    return cache[key]


def _stop_kind(cable, port) -> str:
    """"clip" (a clip, or a chain's external clamp), "exit" (a part's own lead), "junction" (an end another cable
    shares) or "end"."""
    from aicad.parts.cables import _same, is_exit, model_cables

    if not any(port is p for p in cable.ends):
        return "clip"
    if is_exit(port):
        return "exit"
    return "junction" if any(_same(port, q) for c in model_cables(cable) if c is not cable for q in c.ends) else "end"


def _reach(cable, port) -> tuple:
    """`(mm, words)`: how far off its part a stop's point may lie. A clip's is the cable's centre: d/2 on the face and
    `cable_rules.SEAT_CLIP` (aicad's own) more. An end's is its allowance (`end_terms`: the cable runs that far on into
    its terminal, which sits on the part, so its port lies at most that far off it), an exit's none."""
    r = cable.spec.od.value / 2
    if _stop_kind(cable, port) == "clip":
        return r + cr.SEAT_CLIP.value, (f"a clip, d/2 {_mm(r)} and up to {cr.SEAT_CLIP.value:g}mm more "
                                        f"({cr.AICAD_SEAT.title})")
    name, allowance, _, source, term = end_terms(cable)[0 if port is cable.ends[0] else 1]
    if allowance <= 0:
        return 0.0, "its own exit"
    return allowance, f"within {term.name if term is not None else name}'s {_mm(allowance)} allowance ({source})"


SEAT_EPS = 1e-6  # mm: a stop's distance this far over its reach is within it (the measure's own noise)


def contact_fix(name: str, solved, location, other: str) -> str:
    """What to do with the cable `name` (solved at the failing pose: `solved`) where it meets `other` at `location`
    (world): route its free span nearest the contact with a clip, or move the stop of that span nearest there that may
    move (`_movable`'s: a clip, a junction or a plain port, never a bracket or a part's own exit). W1 fix batch 4 (the
    after-probe's smaller frictions: turns and clear said where a cable touched, not what to do with it)."""
    from aicad.kernel.measure import _span_points

    spans = [fr for fr in solved.free if fr.pieces] if solved is not None else []
    if location is None or not spans:
        return f"{name} is a cable: add a clip (a port in via=) to route it round {other}"
    here = np.asarray(location, dtype=float)
    fr = min(spans, key=lambda s: float(np.min(np.linalg.norm(_span_points(s, 64) - here, axis=1))))
    move = _nearest_stop(fr, location)
    return (f"{name} is a cable: add a clip (a port in via=) to route {_span_text(fr)} round {other}"
            + (f", or move {move}, the stop of it nearest where they meet" if move is not None else ""))


def _nearest_stop(fr, location) -> str | None:
    """The label of `fr`'s stop nearest `location` (world) that may move (a clip, a junction or a plain port, never a
    chain's bracket or a part's own exit), or None."""
    from aicad.parts.cables import is_exit

    if location is None:
        return None
    stops = sorted(((math.dist(w.point, location), name, stop) for name, stop, w in
                    ((fr.a, fr.stop_a, fr.way_a), (fr.b, fr.stop_b, fr.way_b))), key=lambda s: s[0])
    return next((name for _, name, stop in stops if stop[0] == "port" and not is_exit(stop[1])), None)


def _seated(node, decl, f: Facts):
    from aicad.kernel.cables import label

    cable = decl.cable
    r = cable.spec.od.value / 2
    points = {}
    for fr in f.solved.free:  # each stop's point as the path passes it (an external clamp at the cable's slot)
        for stop, way in ((fr.stop_a, fr.way_a), (fr.stop_b, fr.way_b)):
            if stop[0] == "port":
                points.setdefault(id(stop[1]), (stop[1], way.point))
    from aicad.parts.clips import is_clip

    lines, bad = [], []
    for port in cable.stops:
        port, point = points.get(id(port), (port, None))
        if point is None:
            continue
        if is_clip(port_origin(port).owner):  # W2 spec §4: a catalogue clip sits on its host by construction
            clip_ = port_origin(port).owner
            lines.append(f"{label(node, port)} in {clip_.spec.name} on {rel(node, clip_.host)} (a catalogue clip: "
                         f"on its face by construction, the cable at its axis)")
            continue
        on = seats(node, port)
        own = port_origin(port).owner
        if not on:
            bad.append(f"{label(node, port)}'s part {rel(node, own)} has no body to sit on: put the port on a part")
            continue
        found = sorted(((_gap(node, b, point), p) for p, b in on), key=lambda g: g[0])
        gap, part = found[0]
        reach, words = _reach(cable, port)
        kind = _stop_kind(cable, port)
        where = rel(node, part) + ("" if part is own else f", jointed to {rel(node, own)}")
        if gap <= reach + SEAT_EPS:
            lines.append(f"{label(node, port)} on {where} (its own exit)" if kind == "exit" else
                         f"{label(node, port)} {_mm(gap)} off {where}: {words}")
            continue
        names = rel(node, own) + "".join(f" (and {rel(node, p)}, jointed to it, {_mm(g)})" for g, p in found
                                         if p is not own)
        own_gap = next((g for g, p in found if p is own), None)
        if own_gap is None:  # fix batch 4 (m4): its own part has no body (`seats` leaves it out), a jointed one does
            if kind == "clip":
                what, where = f"clip {label(node, port)}", f"on the face the cable lies on (d/2 = {_mm(r)} off it)"
            else:
                name, _, _, _, term = end_terms(cable)[0 if port is cable.ends[0] else 1]
                what = (f"{'junction' if kind == 'junction' else 'end'} {label(node, port)} "
                        f"({term.name if term is not None else name})")
                where = f"within its {_mm(reach)} allowance of it"
            bad.append(f"{what}'s part {rel(node, own)} has no body to sit on, and {rel(node, part)}, jointed to it, "
                       f"is {_mm(gap)} off: put the port on a part with a body, {where}")
            continue
        if kind == "clip":
            bad.append(f"clip {label(node, port)} is {_mm(own_gap)} off {names}: put its port on the face the cable "
                       f"lies on (d/2 = {_mm(r)} off it, within {cr.SEAT_CLIP.value:g}mm more: aicad's own)")
        elif kind == "exit":
            bad.append(f"{label(node, port)} is {_mm(own_gap)} off {names}, its own exit: report the layout (aicad "
                       f"build --debug)")
        else:
            name, _, _, source, term = end_terms(cable)[0 if port is cable.ends[0] else 1]
            bad.append(f"{'junction' if kind == 'junction' else 'end'} {label(node, port)} "
                       f"({term.name if term is not None else name}) is {_mm(own_gap)} off {names}: a terminal sits "
                       f"on its part, its port where the cable enters it, so within its {_mm(reach)} allowance of it "
                       f"({source}): put the port on the face the terminal sits on, or on a part jointed to it")
    if bad:
        return FAIL, "; ".join(bad), None, ()
    return PASS, f"every stop sits on its part: {'; '.join(lines)}", None, ()


def _trimmed(pieces, t0: float, t1: float) -> list:
    """`pieces` (a span's, in order) less their first `t0` and last `t1` mm (a stop's own contact, `_clear`)."""
    from aicad.parts.cable_path import Arc, Line

    total = sum(p.length for p in pieces)
    lo, hi = t0, total - t1
    out, at = [], 0.0
    for p in pieces:
        a, b = max(lo - at, 0.0), min(hi - at, p.length)
        at += p.length
        if b - a <= 0:
            continue
        if isinstance(p, Line):
            t = np.asarray(p.tangent)
            out.append(Line(tuple(float(c) for c in np.asarray(p.start) + a * t),
                            tuple(float(c) for c in np.asarray(p.start) + b * t)))
            continue
        side = (np.asarray(p.centre) - np.asarray(p.start)) / p.radius
        t = np.asarray(p.tangent)

        def at_angle(x):
            return np.asarray(p.centre) - p.radius * math.cos(x) * side + p.radius * math.sin(x) * t

        a0, a1 = a / p.radius, b / p.radius
        tangent = math.sin(a0) * side + math.cos(a0) * t
        out.append(Arc(*(tuple(float(c) for c in at_angle(x)) for x in (a0, (a0 + a1) / 2, a1)), p.centre, a1 - a0,
                       p.radius, tuple(float(c) for c in tangent / np.linalg.norm(tangent))))
    return out


def _pipes(cable, pieces, r: float):
    """A `kernel.measure._Pieces` of `pieces` swept at radius `r` (None when every piece is under the drawing floor)."""
    from aicad.kernel.cables import DRAW_TOL, _pipe
    from aicad.kernel.measure import _compound, _Pieces
    from aicad.kernel.tagged import TaggedShape
    from aicad.parts.cable_path import PIECE_TOL
    from aicad.refs.tags import TagTable

    kept = [p for p in pieces if p.length >= max(DRAW_TOL, PIECE_TOL)]
    if not kept:
        return None
    pipes = [_pipe(p, r) for p in kept]
    keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), r) for p in kept]
    return _Pieces(Built(cable, TaggedShape(_compound(pipes), TagTable({}))),
                   [Built(cable, TaggedShape(p, TagTable({}))) for p in pipes], keys)


def _obstacles(node: Built) -> list:
    """`[(unit, the ids of the motions that move it, or None: it bends), ...]`: every part below `node` a still
    span may meet, as a check measures it (a pattern by its instances; a drag chain its closed envelope); no cable
    and no `Tool`. A drag chain a slide rolls, and a belt whose holders move apart, bend: `turns` sweeps them."""
    from aicad.kernel.measure import _units
    from aicad.kernel.units import units
    from aicad.kits.mech.belt import Belt
    from aicad.parts.cables import Cable, motions_of
    from aicad.parts.frame import DragChain

    store = _store(node)
    if "obstacles" not in store:
        out = []
        for b in units(node).values():
            if isinstance(b.part, Cable) or b.part.kind == "tool":
                continue
            for u in _units(b):
                part = u.part
                if isinstance(part, DragChain):
                    moving, rolling = motions_of(part, node.part)
                    moved = None if rolling else moving
                elif isinstance(part, Belt):
                    held = {_motions(node, p) for p in (*part.wrap_parts, *part.clamp_owners)}
                    moved = next(iter(held)) if len(held) == 1 else None
                else:
                    moved = _motions(node, part)
                if u.solids():
                    out.append((u, moved))
        store["obstacles"] = out
    return store["obstacles"]


CLEAR_POSES = 1000  # a span whose ends move apart: at most this many of its sampled poses read against its stops'
# parts (spread evenly over its grid, each motion's ends kept, its worst and shortest poses too)


def _clear_grid(decl, s) -> tuple:
    """`(poses, whole)`: the poses `s` (a `Sampled`) was sampled at, (N, len(s.motions)), at most `CLEAR_POSES` of its
    grid spread evenly (each motion's ends kept; past its corners alone, ten motions or more, that many of its corners
    spread evenly), and its worst and shortest; `whole` whether that is its whole grid."""
    axes = []
    for k, h in zip(s.motions, s.steps):
        m = decl.motions[k]
        axes.append([m.lo, m.hi, int(round((m.hi - m.lo) / h)) + 1 if h > 0 else 1])
    whole = math.prod(n for _, _, n in axes) <= CLEAR_POSES
    while math.prod(n for _, _, n in axes) > CLEAR_POSES and any(n > 2 for _, _, n in axes):  # the longest first
        widest = max(axes, key=lambda a: a[2])
        widest[2] = max(2, widest[2] // 2 + 1)
    grid = np.stack(np.meshgrid(*(np.linspace(lo, hi, n) for lo, hi, n in axes), indexing="ij"), axis=-1)
    grid = grid.reshape(-1, len(axes))
    if len(grid) > CLEAR_POSES:  # fix batch 5 (re-review minor 2): ten motions or more have over 1,000 corners alone
        grid = grid[np.unique(np.linspace(0, len(grid) - 1, CLEAR_POSES).round().astype(int))]
    extra = [p for p in dict.fromkeys(q for q in (s.worst_at, s.shortest_at) if q)  # a refined pose is off the grid
             if not np.any(np.all(np.abs(grid - np.asarray(p)) <= 1e-9, axis=1))]
    return np.concatenate([grid, np.asarray(extra, dtype=float).reshape(-1, len(axes))]), whole


def _moved_trsf(moves: dict, keys, ats, pose):
    """The transform `moves` (`stop_moves`' dict) gives at `pose` (a position per motion of `keys`, built at `ats`):
    its turns first, then its shifts, as `cable_path._place` moves a waypoint; None when nothing moves."""
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

    turn, shift, moved = gp_Trsf(), np.zeros(3), False
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "turn" and pose[j] != ats[j]:
            t = gp_Trsf()
            t.SetRotation(gp_Ax1(gp_Pnt(*move[1]), gp_Dir(*move[2])), math.radians(pose[j] - ats[j]))
            turn, moved = t.Multiplied(turn), True
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "shift" and pose[j] != ats[j]:
            shift, moved = shift + (pose[j] - ats[j]) * np.asarray(move[1], dtype=float), True
    if not moved:
        return None
    out = gp_Trsf()
    out.SetTranslation(gp_Vec(*shift))
    return out.Multiplied(turn)


def _piece_box(piece, rho: float) -> tuple:
    """`(lo, hi)`: a box holding `piece`'s pipe at radius `rho`: its start, middle and end, an arc's sag between them
    (R(1 − cos(θ/4))) and `rho` around."""
    pts = np.asarray([piece.start, getattr(piece, "mid", piece.start), piece.end], dtype=float)
    sag = piece.radius * (1 - math.cos(piece.angle / 4)) if hasattr(piece, "angle") else 0.0
    return pts.min(axis=0) - rho - sag, pts.max(axis=0) + rho + sag


def _flexing(node, decl, f: Facts, fr, s, sat, units) -> tuple:
    """A span whose ends move apart (W1 fix batch 4, final review I1: `turns` leaves a span's own stops' parts out of
    its sweep, so such a span was read against them as built only) against the parts its stops sit on, at its sampled
    poses
    (`_clear_grid`), each such part where its stop's motions put it, the span less its first and last d/2 where a
    stop sits on that part: `(met, poses, whole)`, met `(unit, at, pose, transform, span)` at the first that reaches
    more than `CONTACT` into one (None: none), the poses read and whether they are its whole grid. A span its clips'
    cables share is read as their bundle, D/2 round (W2 spec §5, `Free.rho`), as `_clear` reads it as built."""
    from aicad.kernel.measure import _EPS, _box_gap, _unit
    from aicad.parts.cable_path import spans

    cable = decl.cable
    r = fr.rho if fr.rho is not None else cable.spec.od.value / 2
    moves = f.moves[fr.index]
    seated = [(u, [id(u.part) in x for x in sat]) for u, _ in _obstacles(node) if any(id(u.part) in x for x in sat)]
    if not seated:
        return None, 0, True
    grid, whole = _clear_grid(decl, s)
    ats = [decl.motions[k].at for k in s.motions]
    pa, da = _place(fr.way_a, moves[0], s.motions, ats, grid)
    pb, db = _place(fr.way_b, moves[1], s.motions, ats, grid)
    solved = spans([(Way(tuple(pa[i]), tuple(da[i])), Way(tuple(pb[i]), tuple(db[i])), fr.radius)
                    for i in range(len(grid))])
    rho = r - cr.CONTACT.value
    for i, found in enumerate(solved):
        if found is None:  # can't turn here: the turn line's (the sampler read it)
            continue
        made = {}
        for u, at in seated:
            trsf = _moved_trsf(moves[0] if at[0] else moves[1], s.motions, ats, grid[i])
            other = _unit(units, u)
            box = other.box_at(trsf)
            if box.IsVoid():
                continue
            corner_lo, corner_hi = box.CornerMin(), box.CornerMax()
            lo_b, hi_b = (corner_lo.X(), corner_lo.Y(), corner_lo.Z()), (corner_hi.X(), corner_hi.Y(), corner_hi.Z())
            key = tuple(at)
            if key not in made:
                made[key] = _trimmed(found.pieces, r if at[0] else 0.0, r if at[1] else 0.0)
            near = [p for p in made[key] if all(a <= hb and b >= la for a, b, la, hb in
                                                zip(*_piece_box(p, rho), lo_b, hi_b))]
            if not near:  # every piece's box clear of the part's
                continue
            pieces = _pipes(cable, near, rho)
            if pieces is None or _box_gap(pieces, other, None, trsf) > 0:
                continue
            value, _ = pieces.distance(other, None, trsf)
            if value <= _EPS:
                return (u, at, tuple(float(x) for x in grid[i]), trsf, found), len(grid), whole
    return None, len(grid), whole


def _clear(node, decl, f: Facts):
    """Each free span as built against every part that never moves apart from it (the same motions move both: a
    still span and the frame) and the parts its own stops sit on (`seats`; `turns` leaves those out of this span's
    sweep, and sweeps it against another stop's part that moves apart from it: W1 fix batch 6), its chains and every
    cable left out: no deeper into one than `cable_rules.CONTACT`. A stop's own contact is its own: the span is
    read less its first and last d/2 where a stop sits on that part. Pruned by the pieces' boxes (`_box_gap`), then
    measured piece by piece (`_Pieces`) at the radius less CONTACT, so a cable lying on a face (exactly d/2 off it)
    is clear of it. A span whose ends move apart is read against its stops' parts at its sampled poses too
    (`_flexing`, W1 fix batch 4)."""
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel.cables import label
    from aicad.kernel.measure import _EPS, _box_gap, _common, _unit, _volume

    cable = decl.cable
    units: dict = {}
    obstacles = _obstacles(node)
    own_chains = {id(c) for c in (*cable.chains, *cable.clips)}  # W2: nor its clips (their fit is cables_ok's)
    skipped, met, pairs, flexed = [], None, 0, []
    for fr in f.solved.free:
        if fr.span is None:  # drawn as its chord: the turn line's
            skipped.append(fr.index)
            continue
        ends = (fr.stop_a, fr.stop_b)
        moved = [_stop_motions(node, s) for s in ends]
        rigid = moved[0] if moved[0] == moved[1] else None
        sat = [{id(p) for p, _ in seats(node, s[1])} if s[0] == "port" else set() for s in ends]
        made = {}
        r = fr.rho if fr.rho is not None else cable.spec.od.value / 2  # W2: a shared span read as its bundle
        for u, how in obstacles:
            part = u.part
            if id(part) in own_chains:
                continue
            at = [id(part) in s for s in sat]
            if not any(at) and (rigid is None or how != rigid):
                continue  # they move apart: turns sweeps them
            key = tuple(at)
            if key not in made:
                made[key] = _pipes(cable, _trimmed(fr.pieces, r if at[0] else 0.0, r if at[1] else 0.0),
                                   r - cr.CONTACT.value)
            pieces = made[key]
            if pieces is None:
                continue
            other = _unit(units, u)
            if _box_gap(pieces, other, None, None) > 0:
                continue
            pairs += 1
            value, _ = pieces.distance(other)
            if value > _EPS:
                continue
            met = (fr, u, at, None, None, fr.pieces)
            break
        if met is not None:
            break
        s = f.sampled[fr.index]
        if rigid is None and s is not None and s.motions and s.broken is None:
            found, poses, whole = _flexing(node, decl, f, fr, s, sat, units)
            flexed.append((fr.index, poses, whole))
            if found is not None:
                u, at, pose, trsf, solved = found
                met = (fr, u, at, pose_text(decl.motions, s.motions, pose), trsf, solved.pieces)
                break
    if met is not None:
        fr, u, at, pose, trsf, drawn = met
        full = _pipes(cable, _trimmed(drawn, r if at[0] else 0.0, r if at[1] else 0.0), r)
        part = u.shape if trsf is None else u.shape.Moved(TopLoc_Location(trsf))
        volume, centre = _common(full.shape, part) if full is not None else (0.0, None)
        into = f"{_volume(volume)} into it" if volume > _EPS else f"more than {cr.CONTACT.value:g}mm into it"
        stops = [label(node, s[1]) for s, a in zip((fr.stop_a, fr.stop_b), at) if a]
        name = rel(node, u.part)
        if stops and pose is not None:  # a span whose ends move apart, at a sampled pose
            whose = (f", the part {' and '.join(stops)} {'sit' if len(stops) > 1 else 'sits'} on, away from "
                     f"{'those stops' if len(stops) > 1 else 'that stop'}, at {pose} (its ends move apart, so it is "
                     f"read against its stops' parts at each sampled pose: turns leaves them out of its sweep)")
            from aicad.kits.mech.swing import Swing

            kinds = " or ".join(sorted({"Swing" if isinstance(decl.motions[k], Swing) else "Slide"  # fix batch 5
                                        for k in f.sampled[fr.index].motions}))
            fix = (f"add a clip (a port in via=) to route round it, turn the port of {' and '.join(stops)} (its n) "
                   f"away from that part, or keep the motion off that side ({kinds} range=)")
        elif stops:
            whose = (f", the part {' and '.join(stops)} {'sit' if len(stops) > 1 else 'sits'} on, away from "
                     f"{'those stops' if len(stops) > 1 else 'that stop'} (turns leaves a span's own stops' parts "
                     f"out of its sweep)")
            half = "d/2" if r <= cable.spec.od.value / 2 + 1e-9 else "its bundle's D/2"  # W2: a shared span
            fix = (f"add a clip (a port in via=) to route round it, or, where it lies along that face, put the stop's "
                   f"port {half} ({_mm(r)}) off it")
        else:
            whose = " (as built: they never move apart, so turns never sweeps them together)"
            move = _nearest_stop(fr, centre)  # fix batch 4 (the after-probe's smaller frictions)
            fix = "add a clip (a port in via=) to route round it" + (
                f", or move {move}, the stop of it nearest the overlap" if move is not None else "")
        return FAIL, (f"{_span_text(fr)} passes into {name}{whose}: {into}, deeper than the {cr.CONTACT.value:g}mm a "
                      f"cable lying on a part may reach ({cr.AICAD_CONTACT.title}): {fix}"), None, (), centre
    not_read = (f"; span{'s' if len(skipped) > 1 else ''} {', '.join(map(str, skipped))} can't turn (the turn line): "
                f"not read" if skipped else "")
    flexing = "".join(f"; span {i}, whose ends move apart, also against its stops' parts at {n} sampled poses"
                      f"{'' if whole else f' (its grid thinned to about {CLEAR_POSES:,})'}" for i, n, whole in flexed
                      if n)
    return PASS, (f"each free span is clear, as built, of the parts that never move apart from it, and of the parts "
                  f"its stops sit on away from those stops: none reaches more than {cr.CONTACT.value:g}mm into one "
                  f"({cr.AICAD_CONTACT.title}: lying on a face is no more; {pairs} pair{'' if pairs == 1 else 's'} "
                  f"near enough to measure, the rest apart by their boxes){flexing}{not_read}; turns sweeps the parts "
                  f"that move apart from it"), None, ()


# --- the ends: terminals, allowances, currents ------------------------------------------------------------------------

def end_terms(cable) -> list:
    """Each end's `(name, allowance mm, provenance, source, terminal or None)` (W1 spec §1, Decision 17): a part's
    own exit 0 (its lead starts there), a `Terminal`'s allowance, any other end (no terminal, a panel `Connector`)
    10mm typical."""
    from aicad.catalog import Connector
    from aicad.parts.cable_data import PLAIN_END, Terminal
    from aicad.parts.cables import is_exit

    out = []
    for port in cable.ends:
        hw = port.hardware
        if is_exit(port):  # none taken: a rule (Decision 17), not a measure
            out.append((f"{port_origin(port).owner.name}'s exit", 0.0, "derived", "its lead starts there", None))
        elif isinstance(hw, Terminal):
            out.append((hw.name, hw.allowance.value, _kind(hw.allowance), _source(hw.allowance, hw.source), hw))
        else:
            what = (f"{hw.name} (a panel connector)" if isinstance(hw, Connector) else "a plain end" if hw is None
                    else f"{getattr(hw, 'name', type(hw).__name__)} (not a terminal: a plain end)")
            out.append((what, PLAIN_END.value, "typical", PLAIN_END.source.title, None))
    return out


def _joined(cable) -> tuple:
    """`cable` and every cable in the model joined to it through junctions (ports two cables end at), in turn."""
    from aicad.parts.cables import _same, model_cables

    others = model_cables(cable)
    group, todo = {id(cable): cable}, [cable]
    while todo:
        c = todo.pop()
        for other in others:
            if id(other) not in group and any(_same(p, q) for p in c.ends for q in other.ends):
                group[id(other)] = other
                todo.append(other)
    return tuple(group.values())


def _motors(cable) -> list:
    """The steppers at an end of `cable` or of a cable joined to it, once each, with their torque data."""
    from aicad.parts.motors import Nema

    found = {}
    for c in _joined(cable):
        for p in c.ends:
            part = port_origin(p).owner
            if isinstance(part, Nema) and part.spec.torque is not None:
                found[id(part)] = part
    return list(found.values())


def cable_current(node: Built, cable) -> tuple:
    """`(amps, where from)` (Decision 20): `cable`'s own `current=` when given (a driver set below the winding's
    current lowers it); else the largest of the `current=` of each cable joined to it (in series through a junction)
    and the winding current of a motor at an end of any of them, named below `node`; `(None, "")` when none is
    known."""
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


# --- what the cut length is made of -----------------------------------------------------------------------------------

def _worst(free, s) -> float:
    """A free span's worst length: its sample's (the bound in), else its one length."""
    return free.length if s is None or math.isnan(s.worst) else s.worst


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
    at such a clip adds that (W1's bound premise: a span changes length no faster than its ends move). Loose by
    design: A-620 is plus-only."""
    from aicad.parts.clips import clip_bundle, clip_cables, is_clip

    d = cable.spec.od.value
    out = 0.0
    for fr in f.solved.free:
        for stop in (fr.stop_a, fr.stop_b):
            owner = port_origin(stop[1]).owner if stop[0] == "port" else None
            if owner is not None and is_clip(owner) and len(clip_cables(owner)) > 1:
                out += max(clip_bundle(owner) - d, 0.0) / 2
    return out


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
    from aicad.kits.mech.swing import Swing

    seen = {}
    for s in f.sampled:
        if s is None or not s.motions:
            continue
        for k, h in zip(s.motions, s.steps):
            seen.setdefault(f"{h:.3g}{'deg' if isinstance(decl.motions[k], Swing) else 'mm'}", None)
    return " and ".join(seen) or "1mm"


def given_length(cable):
    """The length `cable` comes in (Decision 32: its `length=`, else a stock lead's), or None (it is cut)."""
    return cable.length if cable.length is not None else cable.spec.stock


def clamp_marks(node: Built, cable, f: Facts, terms: dict) -> list:
    """Each strain relief's distance from end a along the cut cable (Decision 25): `[(where, mm), ...]`, the free
    spans at their worst with slack (a bracket-to-clamp span without; none on a cable that comes in its length: its
    excess is a coil to stow), each chain section its length; a bracket's own clamp at the bracket, an external one at
    its port, none where a clamp is removed. A service loop is at end b."""
    slack = 0.0 if given_length(cable) is not None else cable.slack
    clamped = clamp_spans(cable, f)
    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
    out, run = [], terms["ends"][0][1]
    for part in f.solved.parts:
        if hasattr(part, "clip"):  # W2: straight through a catalogue clip
            run += part.length
            continue
        if hasattr(part, "span"):  # a free span
            if part.index in clamped:
                first = part.stop_a[0] == "port"  # the clamp before its bracket
                where = part.a if first else part.b
                out += [(where, run)] if first else []
                run += worst[part.index]
                out += [] if first else [(where, run)]
            else:
                run += worst[part.index] * (1 + (slack if slacked(cable, part) else 0.0))
            continue
        relief = dict(zip(("fixed", "moving"), part.chain.clamps))
        leave = "moving" if part.enter == "fixed" else "fixed"
        for end, at in ((part.enter, run), (leave, run + part.length)):
            if relief[end] == "bracket":
                out.append((f"{rel(node, part.chain)}.{end}", at))
        run += part.length
    return out


def clip_marks(node: Built, cable, f: Facts, terms: dict) -> list:
    """Each catalogue clip's middle's distance from end a along the cut cable (W2 spec §9, as `clamp_marks`): the free
    spans at their worst with their slack (a terminal or moving span's), the chain sections and the clips' straights;
    `[(clip, mm), ...]` in order."""
    slack = 0.0 if given_length(cable) is not None else cable.slack
    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
    out, run = [], terms["ends"][0][1]
    for part in f.solved.parts:
        if hasattr(part, "clip"):
            out.append((rel(node, part.clip), run + part.length / 2))
            run += part.length
        elif hasattr(part, "span"):
            run += worst[part.index] * (1 + (slack if slacked(cable, part) else 0.0))
        else:
            run += part.length
    return out


def _have(cable) -> tuple:
    """`(mm, words)`: the length a stock lead or a cable given `length=` has to reach with, its tolerance off."""
    spec = cable.spec
    if cable.length is not None:
        return cable.length.value, f"its length= {_mm(cable.length.value)}"
    if spec.tolerance is None:
        return spec.stock.value, (f"{spec.name}'s {_mm(spec.stock.value)} (no tolerance published: none taken off; "
                                  f"{_source(spec.stock, spec.source)})")
    return spec.stock.value - spec.tolerance.value, (f"{spec.name}'s {_mm(spec.stock.value)} less its "
                                                     f"{_mm(spec.tolerance.value)} tolerance "
                                                     f"({_source(spec.stock, spec.source)})")


# --- the per-cable rules, continued (Task 6) --------------------------------------------------------------------------

def _reaches(node, decl, f: Facts):
    from aicad.parts.cables import is_exit

    cable, spec = decl.cable, decl.cable.spec
    if cable.length is None and spec.stock is None:
        exits = [port_origin(p).owner for p in cable.ends if is_exit(p)]
        lead = getattr(exits[0].spec, "lead", "") if exits else ""
        if lead:
            return PASS, (f"{rel(node, cable)} starts at {rel(node, exits[0])}'s exit, where its {lead} leaves: as if "
                          f"the lead were cut off; to keep it, end the lead at a junction (Cable(\"{lead}\", "
                          f"ends=(motor.lead, junction))) and run this cable from there"), None, ()
        return PASS, f"{rel(node, cable)} is cut to length (its length line): no fixed length to reach", None, ()
    unsolved = _no_length(node, decl, f)
    if unsolved:  # never a chord: no need to compare
        return FAIL, (f"{rel(node, cable)} has no path to measure where {unsolved}: a span that can't turn has no "
                      f"length (aicad never counts its chord), so its reach is not checked: the turn line's fix "
                      f"first"), None, ()
    ends = end_terms(cable)
    loop = cable.loop.value
    need = f.free + f.solved.chain_length + f.solved.held_length + lane_bound(cable, f) + sum(e[1] for e in ends) + loop
    have, words = _have(cable)
    pose = extreme_pose(decl, f)
    where = f"at {pose}" if pose else "as built (no listed motion moves its ends apart)"
    if need > have + 1e-9:
        if cable.length is not None:  # a length you chose: the one to give
            fix = f"give length= at least {cr.round_up(need):g}mm, or leave length= out to cut it to its length line"
        else:
            near = next((port_origin(p).owner for p in cable.ends if is_exit(p)), port_origin(cable.ends[0]).owner)
            fix = f"a junction nearer {rel(node, near)} and an extension Cable from it"
        looped = f" and its {_mm(loop)} loop" if loop else ""
        return FAIL, (f"{rel(node, cable)} is too short {where}: {_mm(need)} needed (its path at its worst, the "
                      f"sampling bound in, its ends' {_mm(sum(e[1] for e in ends))}{looped}), {words}: {fix}"), None, ()
    return PASS, (f"{rel(node, cable)} reaches {where}: {_mm(need)} needed of {words}; {_mm(have - need)} over: a coil "
                  f"to stow"), None, ()


def _strain(node, decl, f: Facts):
    cable, d = decl.cable, decl.cable.spec.od.value
    if not cable.chains:
        return PASS, "rides no chain: no strain relief to check", None, ()
    clamped = {id(port): i for i, port in clamp_spans(cable, f).items()}
    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
    broken = {fr.index for fr, _ in f.unsolved}
    lines, warns = [], []
    for chain in cable.chains:
        name = rel(node, chain)
        for end, clamp in zip(("fixed", "moving"), chain.clamps):
            if clamp is None and end == "moving":
                return FAIL, (f"{name}'s moving end has no strain relief (clamps=(..., None)): igus fixes a cable at "
                              f"least at the moving end ({cr.IGUS_STRAIN.title}, {cr.IGUS_STRAIN.where.split(':')[0]}):"
                              f" keep its bracket's clamp (the default) or give an external clamp's port"), None, ()
            if clamp is None:
                warns.append(f"{name}'s fixed end has no strain relief (clamps=(None, ...)): igus and Kabelschlepp "
                             f"clamp both ends ({cr.IGUS_STRAIN.title}): keep its bracket's clamp")
                continue
            if clamp == "bracket":
                lines.append(f"{name}.{end} at its bracket's own clamp")
                continue
            if clamped[id(clamp)] in broken:  # never a chord
                return FAIL, (f"{name}.{end}'s clamp {rel(node, clamp.owner)}.{clamp.name}: its span from the bracket "
                              f"can't turn ({_no_length(node, decl, f)}), so its distance is not measured: the turn "
                              f"line's fix first"), None, ()
            run = worst[clamped[id(clamp)]]
            limit = cr.CLAMP_MAX.value * d
            if run > limit + 1e-9:
                warns.append(f"{name}.{end}'s clamp {rel(node, clamp.owner)}.{clamp.name} is {_mm(run)} from the "
                             f"bracket, over 30·d ({_mm(limit)}, {cr.IGUS_STRAIN.title}): move it nearer")
                continue
            lines.append(f"{name}.{end} at {rel(node, clamp.owner)}.{clamp.name}, {_mm(run)} from the bracket "
                         f"(within 30·d, {_mm(limit)})")
    if warns:
        return PASS, "; ".join(warns) + ", or allow('cable-clamp', reason=...)", "cable-clamp", ()
    return PASS, "clamped " + "; ".join(lines) + f" ({cr.IGUS_STRAIN.title})", None, ()


def _end_words(name: str, allowance: float, provenance: str) -> str:
    said = {"datasheet": "sourced", "typical": "typical"}.get(provenance, "its lead starts there")
    return f"{name} {allowance:g} ({said})"


def _length(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    unsolved = _no_length(node, decl, f)
    if unsolved:  # no record: the cut list is never written from a chord
        return FAIL, (f"{rel(node, cable)}: no length where {unsolved}: a span that can't turn has no length (aicad "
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
    from aicad.parts import cable_path

    fine = max((s.fine for s in f.sampled if s is not None), default=0.0)  # fix batch 5: the step reached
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
               f"their axes at each)" if t["lanes"] else "")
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
    inputs = [Input("cable", cable.path, "declared", cable.source or ""),
              Input("spec", spec.name, *row),
              Input("cores", spec.cores, *row),
              Input("mm2", "" if spec.mm2 is None else spec.mm2.value, _kind(spec.mm2), _source(spec.mm2, spec.source)),
              Input("od", Quantity(spec.od.value, "length"), _kind(spec.od), _source(spec.od, spec.source)),
              Input("free", Quantity(t["free"], "length"), "derived",
                    "the free spans at their worst, the bound in; the taut input part of it, cut with no slack"),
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
                    "(D - d)/2 at each span end at a clip it shares: its place in the bundle (W2 spec §5)"),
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
              Input("marks", "; ".join(f"{w} {_mm(at)}" for w, at in clamp_marks(node, cable, f, t)), "derived",
                    "each strain relief's distance from end a"),
              Input("clip marks", "; ".join(f"{w} {_mm(at)}" for w, at in clip_marks(node, cable, f, t)), "derived",
                    "each clip's middle from end a, where the installer ties it (W2 spec §9)"),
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
    from aicad.kernel.cables import label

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
    from aicad.parts.cable_data import CABLES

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


def _current(node, decl, f: Facts):
    from aicad.parts.cable_data import TERMINALS

    cable = decl.cable
    amps, origin = cable_current(node, cable)
    if amps is None:
        return PASS, ("no current known (no motor at its ends or through a junction): not checked; give "
                      "Cable(..., current=)"), None, ()
    lines, over = [], []
    for name, _, _, _, term in end_terms(cable):
        if term is None:
            lines.append(f"{name}: no terminal, not checked")
            continue
        if term.rating is None:
            lines.append(f"{term.name}: no rating published, not checked")
            continue
        rated = f"rated {term.rating:g}A ({_source(term.rating_source, term.source)})"
        if amps > term.rating + 1e-9:
            fits = sorted((t for t in TERMINALS.values() if t.rating is not None and t.rating >= amps - 1e-9
                           and (t.pins is None or t.pins >= cable.spec.cores)), key=lambda t: t.rating)
            use = f"{fits[0].name} ({fits[0].rating:g}A)" if fits else "a terminal rated for it"
            over.append(f"on {term.name}, {rated}: {use}")
        else:
            lines.append(f"{term.name} {rated}")
    if over:
        return PASS, (f"{amps:g}A ({origin}) " + "; ".join(over) + ", or allow('cable-current', reason=...)"), \
            "cable-current", ()
    return PASS, f"{amps:g}A ({origin}): " + "; ".join(lines), None, ()


def _resistance(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if spec.mm2 is None:
        return PASS, f"{spec.name}'s core section is unpublished: not checked", None, ()
    given = given_length(cable)  # the length it comes in: its resistance doesn't depend on its path (fix batch 2)
    if given is None and f.unsolved:  # never a chord
        return PASS, (f"not checked: no length where {_no_length(node, decl, f)} (the turn line's fix first)"), None, ()
    cut = length_terms(cable, f)["cut"] if given is None else given.value  # its cut, or the length it comes in
    ohm = cr.loop_resistance(spec.mm2.value, cut)
    if ohm is None:
        return PASS, (f"{spec.mm2.value:g}mm²: aicad has IEC 60228's class 5 values for 0.5, 0.75 and 1.5mm² only: "
                      f"not checked"), None, ()
    motors = [m for m in _motors(cable) if m.spec.torque.resistance]
    share = "" if not motors else (f", {100 * ohm / motors[0].spec.torque.resistance:.0f}% of "
                                   f"{rel(node, motors[0])}'s {motors[0].spec.torque.resistance:g}Ω winding")
    return PASS, (f"{ohm:.3g}Ω out and back over {cut:g}mm of {spec.mm2.value:g}mm² ({cr.IEC_60228.title}, "
                  f"unchecked){share}"), None, ()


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


from aicad.kernel.span_checks import _lead_in, _span  # noqa: E402 (W2: the span rules, which read this module's)

CABLE_RULES = {"bend": _bend, "turn": _turn, "seated": _seated, "clear": _clear, "rated": _rated, "reaches": _reaches,
               "strain": _strain, "length": _length, "slack": _slack, "current": _current, "resistance": _resistance,
               "life": _life, "span": _span, "lead_in": _lead_in}


def measure_cable_rule(node: Built, decl):
    """`decl` (a `CableRule`) on its cable, solved and sampled once per run (`facts`)."""
    from aicad.kernel.measure import _result

    f = facts(node, decl.cable, decl.motions)
    status, message, warns, inputs, *where = CABLE_RULES[decl.rule](node, decl, f)
    return _result(node, decl, status, message, warns=warns, inputs=inputs, location=where[0] if where else None)


# --- the per-chain rules ----------------------------------------------------------------------------------------------

def slot_places(node: Built, chain, lay) -> str:
    """Each cable's slot (W2 spec §6): its offset across the chain from its middle and where it leaves each bracket,
    in `node`'s axes (`CF10_4X05C +11mm, leaving x.chain.fixed at (-26.5, 216.5, 299) and x.chain.moving at (...):
    x.chain.slot("z_cable")`); "" when a bracket can't be read."""
    from aicad.kernel.cables import clamp_way
    from aicad.parts.cables import model_cables

    by_path = {c.path: c for c in model_cables(chain)}
    out = []
    try:
        for name, offset in zip(lay.names, lay.offsets):
            cable = by_path.get(name)
            if cable is None:
                continue
            ends = [", ".join(f"{round(c, 1) + 0.0:g}" for c in clamp_way(node, chain, chain.ports[end], offset).point)
                    for end in ("fixed", "moving")]
            out.append(f"{cable.spec.name} {offset:+.3g}mm, leaving {rel(node, chain)}.fixed at ({ends[0]}) and "
                       f".moving at ({ends[1]}): {rel(node, chain)}.slot(\"{cable.name}\")")
    except AicadError:
        return ""
    return "; ".join(out)


def measure_chain_rule(node: Built, decl):
    """`decl` (a `ChainRule`) on its chain and every cable in the model riding it (Decision 19)."""
    from aicad.kernel.measure import _result

    chain, s = decl.chain, decl.chain.spec
    lay = chain_layout(chain)
    text = _layout_text(chain, lay)
    hi, bi, slots = s.inner_h.value, s.inner_w.value, sum(lay.slots)
    name = rel(node, chain)
    warns, inputs = None, ()
    if decl.rule == "slot":
        names = _names(chain)
        over = [(names.get(n, n), sl) for n, sl in zip(lay.names, lay.slots) if sl > hi + 1e-9]
        if over:
            n, sl = over[0]
            status = FAIL
            message = (f"{n}'s slot is {_mm(sl)} (d + max(0.1·d, 1mm), {cr.IGUS_FILL.title}), over {name}'s {_mm(hi)} "
                       f"inner height: a taller chain ({_passing_chain(chain)})")
        else:
            status = PASS
            message = (f"each slot fits the {_mm(hi)} inner height: " + ", ".join(
                f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)) + f" ({cr.IGUS_FILL.title})")
    elif decl.rule == "width":
        sep = chain.separator_t()
        if slots > bi + 1e-9:
            status = FAIL
            message = f"{text}: {_mm(slots)} of slots in {_mm(bi)}: a wider chain ({_passing_chain(chain)})"
        elif sep is not None and slots + lay.count * sep.value > bi + 1e-9:
            status = FAIL
            wider = _passing_chain(chain)
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} of "
                       f"{_mm(sep.value)} in {_mm(bi)}: a wider chain ({wider})")
        elif sep is not None or not lay.count:
            status = PASS
            message = (f"{text}: {_mm(lay.used)} of {_mm(bi)}" + ("" if lay.count else ", no separator needed")
                       + f" ({cr.KABEL_FILL.title})")
        elif bi - slots <= 1e-9:  # no width left: no separator fits, whatever its thickness
            status = FAIL
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} in "
                       f"{_mm(bi)}: no width left for a separator (its thickness is unpublished, and any is over the "
                       f"0mm left): a wider chain ({_passing_chain(chain)})")
        elif (bi - slots) / lay.count < cr.SEPARATOR_FLOOR.value - 1e-9:  # fix batch 2 (rules re-review M2)
            status = FAIL
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} in "
                       f"{_mm(bi)}: {_mm((bi - slots) / lay.count)} for each separator, under "
                       f"{_mm(cr.SEPARATOR_FLOOR.value)}, the thinnest aicad takes one to be (aicad's own floor: igus "
                       f"publishes no separator thickness for series 08), so the slots overflow (the floor is an "
                       f"assumption that cuts one way: it can only fail a layout, never pass one): a wider chain "
                       f"({_passing_chain(chain)}), or DragChain(..., separator=) if yours is thinner")
        else:
            bound = (bi - slots) / lay.count
            status, warns = PASS, "chain-separator"
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} in "
                       f"{_mm(bi)}: passes for a separator up to {_mm(bound)}; its thickness is unpublished: give "
                       f"DragChain(..., separator=), or allow('chain-separator', reason=...)")
    elif decl.rule == "stack":
        if slots > bi + 1e-9:
            status = FAIL
            message = (f"{name}'s cables need a second row ({_mm(slots)} of slots in {_mm(bi)}): stacked cables need "
                       f"a shelf above 0.5 m/s and 10,000 strokes a year ({cr.IGUS_SHELF.title}), and aicad lays none: "
                       f"a wider chain ({_passing_chain(chain)})")
        else:
            status = PASS
            message = f"one row, the heaviest at the walls: {text} ({cr.IGUS_SEPARATE.title})"
            places = slot_places(node, chain, lay)
            if places:  # W2 spec §6: each slot's place, readable before any span fails on it
                message += f"; slots: {places}"
        names, sep = _names(chain), chain.separator_t()
        inputs = (Input("chain", chain.path, "declared", s.name),  # the cut list's chains block reads this record
                  Input("layout", text, "derived", cr.IGUS_SEPARATE.title),
                  Input("slots", ", ".join(f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)),
                        "derived", cr.IGUS_FILL.title),
                  Input("separator", "unpublished" if sep is None else _mm(sep.value),
                        "refused" if sep is None else "declared" if chain.separator.value > 0 else _kind(sep),
                        "igus publishes no separator thickness for series 08: width gives its bound" if sep is None
                        else "DragChain(..., separator=)" if chain.separator.value > 0 else _source(sep)),
                  Input("fill", f"{100 * cr.fill(lay.ods, bi, hi):.0f}%", "derived", cr.KABEL_FILL.title))
    elif decl.rule == "fill":
        share = cr.fill(lay.ods, bi, hi)
        sep = chain.separator_t()
        compartments = _compartments(s, _items(chain), None if sep is None else sep.value)
        status = PASS
        message = f"{100 * share:.0f}% of {name}'s {bi:g} x {hi:g}mm section"
        if compartments is None:  # no compartment to read: the width line fails
            message += f"; its slots overflow its {_mm(bi)} width (the width line): no compartment read"
        elif max(compartments) > cr.FILL_MAX.value + 1e-9:
            warns = "chain-fill"
            message += (f"; a compartment is {100 * max(compartments):.0f}% full, over {100 * cr.FILL_MAX.value:.0f}% "
                        f"({cr.KABEL_FILL.title}): a wider chain ({_passing_chain(chain, also=_fills)}), or "
                        f"allow('chain-fill', reason=...)")
        else:
            message += f"; each compartment under 60% ({cr.KABEL_FILL.title})"
    elif decl.rule == "narrow":
        status = PASS
        if bi < cr.NARROW.value * hi:
            message = f"{_mm(bi)} wide, under 2·hi ({_mm(2 * hi)}): Kabelschlepp says it 'may become unstable'"
            if s.r.value > cr.NARROW_R.value * s.outer_h.value:
                warns = "chain-narrow"
                message += (f", and its R{s.r.value:g} is over 3x its link's {_mm(s.outer_h.value)}: a wider chain "
                            f"({_passing_chain(chain, also=_steady)}), or allow('chain-narrow', reason=...)")
            else:
                message += f" (its R{s.r.value:g} under 3x its link's height: info)"
        else:
            message = f"{_mm(bi)} wide, at least 2·hi"
    else:  # mass
        cables = chain_cables(chain)
        per_m = sum(c.spec.g_per_m.value for c in cables if c.spec.g_per_m is not None) / 1000
        unknown = [c.spec.name for c in cables if c.spec.g_per_m is None]
        status = PASS
        unweighed = f" (no weight published for {', '.join(unknown)}: no mass in mass())" if unknown else ""
        twice = ("mass() counts them twice" if len(unknown) < len(cables)
                 else "none weighs anything in mass(), so nothing is counted twice")
        message = (f"its cables weigh {per_m:.2g}kg/m{unweighed}"
                   f" against the {cr.FILL_TYPICAL.value:g}kg/m fill its body counts ({cr.CHAIN_FILL_TYPICAL.title}: "
                   f"R1's envelope): {twice}")
    return _result(node, decl, status, message, warns=warns, inputs=inputs)
