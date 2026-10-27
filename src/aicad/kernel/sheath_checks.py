"""`cables_ok`'s sheath and apart rules measured (sheaths spec §2 to §4): each sheath laid as built on its members'
solved pieces (`kernel.sheaths.lay`) and read at its bundle's D/2 against the parts that never move apart from it and
its clips' parts (`clear`, the core a cable's `clear` reads, `cable_common.span_meets`); every cable's drawn pieces
and every sheath against each other (`apart`), less the fan-out at a stop two of them share; and, where a bundle fails
for its size, the split that passes (`split_text`).

All lengths mm, in the checking node's frame."""
import itertools
import math
from dataclasses import dataclass, replace

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.kernel.cable_common import (
    _motions,
    _pipes,
    _stop_motions,
    _store,
    _trimmed,
    seats,
    span_meets,
)
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import rel
from aicad.parts import cable_rules as cr
from aicad.parts import clip_rules as clr

SPLIT_MAX = 12  # cables: a bundle of more is not split by trying every two-way split (2^11 of them)


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


# --- what is drawn ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Seg:
    """One drawn run of pieces (sheaths spec §3): its `owner` (a cable or a sheath), `tag`, `pieces` in order, `r`
    (its pipe's radius), `ends` (the gather at its first and its last piece's end, or None) and `members` (the ids of
    the cables it holds: a cable itself)."""

    owner: object
    tag: str
    pieces: tuple
    r: float
    ends: tuple
    members: frozenset


def _solved(node: Built, cable):
    """`cable` solved as built in `node`'s frame, once a run."""
    from aicad.kernel.cables import cable_plan, solve_cable

    cache = _store(node).setdefault("sheath_solved", {})
    if id(cable) not in cache:
        cache[id(cable)] = solve_cable(node, cable, None, cable_plan(node, cable))
    return cache[id(cable)]


def gather_key(port):
    """A stop's gather (sheaths spec §3): ("clip", id) for a catalogue clip's `cable` port; ("device", id) of the part
    for a `Socket` port or an electrical one (`power=`: a device's blocks, headers and jacks: the wires landing on it
    gather at it, a few mm apart); else ("port", id) of the port it forwards."""
    from aicad.parts.cables import is_socket
    from aicad.parts.clips import is_clip

    if is_clip(port.owner):
        return ("clip", id(port.owner))
    origin = port_origin(port)
    if is_socket(origin) or origin.power is not None:
        return ("device", id(origin.owner))
    return ("port", id(origin))


def _touching(cables) -> dict:
    """gather key -> the cables that touch it (an end there, or it in their via), in order."""
    from aicad.parts.cables import stop_port

    out: dict = {}
    for c in cables:
        keys = {gather_key(p) for p in c.ends} | {gather_key(stop_port(v)) for v in c.via if not _is_chain(v)}
        for k in keys:
            out.setdefault(k, []).append(c)
    return out


def _is_chain(item) -> bool:
    from aicad.parts.frame import DragChain

    return isinstance(item, DragChain)


def gathers(cables) -> dict:
    """gather key -> D, the bundle of every cable meeting there, for each stop two or more of `cables` share."""
    return {k: clr.bundle_d([c.spec.od.value for c in cs]) for k, cs in _touching(cables).items() if len(cs) >= 2}


def wiring(node: Built, cables) -> tuple:
    """`(segs, laid, gathers)` below `node`, once a run: every cable's drawn runs (less what a sheath holds), every
    laid sheath's, each sheath as laid, and the gathers."""
    from aicad.kernel.sheaths import lay, skipped
    from aicad.kernel.units import _below
    from aicad.parts.cables import model_cables
    from aicad.parts.sheaths import sheaths_of

    store = _store(node).setdefault("wiring", {})  # per machine's cables: two `cables_ok` on a node, their own
    key = tuple(id(c) for c in cables)
    if key in store:
        return store[key]
    solved = {id(c): _solved(node, c) for c in cables}
    assemblies = {id(c.owner): c.owner for c in cables}.values()
    laid = [lay(s, solved, node) for a in assemblies for s in sheaths_of(a)]
    skip = skipped(laid)
    found = gathers(model_cables(cables[0])) if cables else {}

    def key_of(stop):
        kind, what = stop
        if kind != "port":
            return None
        k = gather_key(what)
        return k if k in found else None

    segs = []
    for c in cables:
        s, r, drop = solved[id(c)], c.spec.od.value / 2, skip.get(id(c), set())
        j = k = 0
        for part in s.parts:
            name = type(part).__name__
            if name == "Free":
                tag = f"span{part.index}"
                ends = (key_of(part.stop_a), key_of(part.stop_b))
            elif name == "Held":
                tag, k = f"clip{k}", k + 1
                g = gather_key(part.port)
                ends = (g if g in found else None,) * 2
            else:
                tag, j = f"chain{j}", j + 1
                ends = (None, None)
            if tag not in drop:
                segs.append(Seg(c, tag, tuple(part.pieces), r, ends, frozenset({id(c)})))
    for item in laid:
        if item.pieces is None:
            continue
        sheath = item.sheath
        ks = [gather_key(clip.ports["cable"]) for clip in sheath.clips]
        if sheath.span:  # its pieces run from the clip nearer their start
            holder = _below(node, sheath.owner) if sheath.owner is not node.part else node
            seat = [port_frame(holder, clip.ports["cable"]).origin for clip in sheath.clips] if holder else None
            if seat and math.dist(seat[1], item.pieces[0].start) < math.dist(seat[0], item.pieces[0].start):
                ks = ks[::-1]
        ends = (ks[0] if ks[0] in found else None, ks[-1] if ks[-1] in found else None)
        segs.append(Seg(sheath, "span" if sheath.span else "clip", item.pieces, sheath.bundle / 2, ends,
                        frozenset(id(m) for m in item.members)))
    store[key] = (segs, laid, found)
    return store[key]


# --- apart ------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Meet:
    """Two drawn runs that reach into each other: `a`, `b` (`Seg`s), `at` (a point near it), `mates` (their owners
    share a stop: bundle mates drawn through each other as they gather into it)."""

    a: Seg
    b: Seg
    at: tuple
    mates: bool = False


def _box(pieces, r: float) -> tuple:
    boxes = [_piece_box(p, r) for p in pieces]
    return np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)


def _piece_box(piece, rho: float) -> tuple:
    """`(lo, hi)`: a box holding `piece`'s pipe at `rho` (`kernel.cable_checks._piece_box`'s reading: its ends, middle,
    an arc's sag)."""
    pts = np.asarray([piece.start, getattr(piece, "mid", piece.start), piece.end], dtype=float)
    sag = piece.radius * (1 - math.cos(piece.angle / 4)) if hasattr(piece, "angle") else 0.0
    return pts.min(axis=0) - rho - sag, pts.max(axis=0) + rho + sag


def _apart_boxes(x, y) -> bool:
    return bool(np.any(x[1] < y[0]) or np.any(y[1] < x[0]))


def _touch(cable_or_sheath, touching) -> set:
    """The gather keys a drawn run's owner touches (a sheath: its members')."""
    from aicad.parts.sheaths import is_sheath

    owners = cable_or_sheath.members if is_sheath(cable_or_sheath) else (cable_or_sheath,)
    return {k for k, cs in touching.items() if any(o is c for o in owners for c in cs)}


def cable_meets(node: Built, cables) -> tuple:
    """`(meets, pairs, fanned)`: every two drawn runs below `node` that hold no cable in common and reach more than
    `CONTACT` into each other, as built; how many pairs were near enough by their boxes to measure; the gathers read
    less their fan-out. Each run is read less its first or last D at a gather both runs' owners touch (the fan-out:
    a wire leaving its lane in the tie or block, which the axis does not draw). Once a run."""
    from aicad.parts.cables import model_cables

    store = _store(node).setdefault("cable_meets", {})  # per machine's cables: two `cables_ok` on a node, their own
    key = tuple(id(c) for c in cables)
    if key in store:
        return store[key]
    segs, _, found = wiring(node, cables)
    touching = {k: v for k, v in _touching(model_cables(cables[0]) if cables else ()).items() if k in found}
    touched = {id(s.owner): _touch(s.owner, touching) for s in segs}
    boxes = [_box(s.pieces, s.r) if s.pieces else None for s in segs]
    meets, pairs, fanned, made = [], 0, set(), {}
    for i, j in itertools.combinations(range(len(segs)), 2):
        a, b = segs[i], segs[j]
        if a.members & b.members or boxes[i] is None or boxes[j] is None or _apart_boxes(boxes[i], boxes[j]):
            continue
        shared = touched[id(a.owner)] & touched[id(b.owner)]
        pa, pb = (_fanned(s, shared, found, made) for s in (a, b))
        fanned |= {g for s in (a, b) for g in s.ends if g in shared}
        if pa is None or pb is None:
            continue
        pairs += 1
        value, points = pa.distance(pb)
        if value <= 1e-6:
            at = tuple(float(c) for c in points[0][0]) if points else tuple(float(c) for c in a.pieces[0].start)
            meets.append(Meet(a, b, at, bool(shared)))
    store[key] = (meets, pairs, fanned)
    return store[key]


def _fanned(seg: Seg, shared: set, found: dict, made: dict):
    """`seg`'s pieces less its fan-out at the gathers in `shared`, swept at its radius less CONTACT (a `_Pieces`), or
    None when nothing is left; made once per (run, trim)."""
    t0 = found[seg.ends[0]] if seg.ends[0] in shared else 0.0
    t1 = found[seg.ends[1]] if seg.ends[1] in shared else 0.0
    if seg.tag.startswith("clip") and (t0 or t1):  # a straight in a clip they share: inside its fan-out
        return None
    key = (id(seg.owner), seg.tag, t0, t1)
    if key not in made:
        pieces = _trimmed(list(seg.pieces), t0, t1) if (t0 or t1) else list(seg.pieces)
        made[key] = _pipes(seg.owner, pieces, seg.r - cr.CONTACT.value) if pieces else None
    return made[key]


def _seg_name(node: Built, seg: Seg) -> str:
    from aicad.parts.sheaths import is_sheath

    name = rel(node, seg.owner)
    if is_sheath(seg.owner):
        return f"the sheath {name}"
    kind = {"span": "span", "clip": "straight through clip", "chain": "section in chain"}
    word = next(w for t, w in kind.items() if seg.tag.startswith(t))
    return f"{name}'s {word} {seg.tag[len(next(t for t in kind if seg.tag.startswith(t))):]}"


def _apart(node, decl, f):
    """`apart` (sheaths spec §3): `decl.cable`'s drawn runs, and every sheath it is in, against every other cable's and
    sheath's that holds none of the same cables."""
    from aicad.kernel.cable_checks import _cables_below

    cable = decl.cable
    cables = _cables_below(node, decl)
    meets, pairs, fanned = cable_meets(node, cables)
    mine = [m for m in meets if id(cable) in m.a.members or id(cable) in m.b.members]
    _, laid, found = wiring(node, cables)
    sheathed = [item.sheath for item in laid if item.pieces is not None and any(m is cable for m in item.members)]
    hard = [m for m in mine if not m.mates]
    if hard:
        status, text, where = FAIL, *_meet_text(node, hard)
        return status, text + (": pass them through one clip there (Clip(...) in both via=: a sheath then holds them "
                               "at their bundle's D), route one round the other with a clip of its own, or "
                               f"{_over_fix(cable, hard[0])}"), None, (), where
    warn = ""
    if mine:  # bundle mates gathering into a stop they share: drawn through each other off its fan-out
        text, where = _meet_text(node, mine)
        warn = (f"; but {text}: they run together there before the stop they share (a clip or a socket), and are "
                f"drawn through each other as they gather: tie them sooner, a clip where they meet in both via= (a "
                f"sheath then holds them), or allow('cable-apart', reason=...)")
    held = f"; {', '.join(rel(node, s) for s in sheathed)} hold{'s' if len(sheathed) == 1 else ''} it where it runs " \
           f"with others" if sheathed else ""
    fan = ""
    if fanned:
        ds = sorted({found[g] for g in fanned})
        fan = (f"; each read less its fan-out at the {len(fanned)} stop{'s' if len(fanned) != 1 else ''} two of them "
               f"share (its first or last D there, {', '.join(_mm(d) for d in ds)}: a wire leaves its place in the "
               f"tie or block there, which its axis does not draw)")
    if warn:
        return PASS, (f"its body is apart from every cable it shares no stop with{held}{fan}{warn}"), "cable-apart", ()
    return PASS, (f"its body is apart from every other cable's and sheath's: none reaches more "
                  f"than {cr.CONTACT.value:g}mm into another ({cr.AICAD_CONTACT.title}; {pairs} pair"
                  f"{'' if pairs == 1 else 's'} near enough to measure, the rest apart by their boxes){held}{fan}"), \
        None, ()


def _over_fix(cable, meet) -> str:
    """Crossings spec §4: the declaration that lays `cable` over the other cable of `meet` (a sheath's first member
    where a sheath is the other: its body is what it lies over)."""
    from aicad.parts.sheaths import is_sheath

    other = meet.b if id(cable) in meet.a.members else meet.a
    b = other.owner.members[0] if is_sheath(other.owner) else other.owner
    return f"let one lie over the other where they cross (over=[{_via_name(cable, b)}] on {cable.name}'s Cable)"


def _meet_text(node: Built, meets) -> tuple:
    """`(text, where)`: the first of `meets` in words, how deep, near where, and how many more."""
    from aicad.kernel.measure import _EPS, _common, _volume

    m = meets[0]
    full = [_pipes(s.owner, list(s.pieces), s.r) for s in (m.a, m.b)]
    volume, centre = _common(full[0].shape, full[1].shape) if None not in full else (0.0, None)
    into = f"{_volume(volume)} into each other" if volume > _EPS else f"more than {cr.CONTACT.value:g}mm into each other"
    where = centre if centre is not None else m.at
    at = ", ".join(f"{round(c, 1) + 0.0:g}" for c in where)
    more = f" (and {len(meets) - 1} more such pair{'s' if len(meets) > 2 else ''})" if len(meets) > 1 else ""
    return (f"{_seg_name(node, m.a)} and {_seg_name(node, m.b)} reach {into} near ({at}){more}, deeper than the "
            f"{cr.CONTACT.value:g}mm two cables lying side by side may ({cr.AICAD_CONTACT.title})"), where


# --- a sheath's own rules ---------------------------------------------------------------------------------------------

def _laid(node: Built, decl):
    from aicad.kernel.cable_checks import _cables_below

    _, laid, _ = wiring(node, _cables_below(node, decl))
    return next((item for item in laid if item.sheath is decl.sheath), None)


def sheath_meets(node: Built, decl, pieces, r: float, units: dict):
    """`(met, pairs, flexed)`: the first part a sheath's `pieces` at `r` (less CONTACT) reach into, as `clear` reads a
    cable's span: met `(unit, at, pose, trsf, pieces)` or None; how many pairs were measured; the poses read where its
    clips move apart."""
    from aicad.kernel.cable_checks import _flexing, facts

    sheath = decl.sheath
    first = sheath.members[0]
    skip = {id(c) for c in sheath.clips} | {id(ch) for m in sheath.members for ch in m.chains}
    ports = [clip.ports["cable"] for clip in sheath.clips]
    if not sheath.span:  # the clip's straight, in the clip on its host: it moves as the clip does
        found, n = span_meets(node, first, list(pieces), r, [set(), set()], _motions(node, sheath.clips[0]), skip,
                              units)
        return ((found[0], found[1], None, None, pieces) if found else None), n, 0
    stops = [("port", p) for p in ports]
    moved = [_stop_motions(node, s) for s in stops]
    rigid = moved[0] if moved[0] == moved[1] else None
    sat = [{id(p) for p, _ in seats(node, p)} for p in ports]
    found, n = span_meets(node, first, list(pieces), r, sat, rigid, skip, units)
    if found is not None:
        return (found[0], found[1], None, None, pieces), n, 0
    if rigid is not None:
        return None, n, 0
    f = facts(node, first, decl.motions)
    fr = next((x for x in f.solved.free if {id(s[1]) for s in (x.stop_a, x.stop_b) if s[0] == "port"}
               == {id(p) for p in ports}), None)
    s = None if fr is None else f.sampled[fr.index]
    if fr is None or s is None or not s.motions or s.broken is not None:
        return None, n, 0
    held = _Rule(first, decl.motions)
    got, poses, _ = _flexing(node, held, f, replace(fr, rho=r), s, sat, units)
    if got is not None:
        u, at, pose, trsf, solved = got
        return (u, at, pose, trsf, solved.pieces), n, poses
    return None, n, poses


@dataclass(frozen=True)
class _Rule:
    """What `_flexing` reads of a cable rule: its cable and motions."""

    cable: object
    motions: tuple


def _clear(node, decl):
    """`clear` (sheaths spec §2): the sheath's pieces at its bundle's D/2 against every part that never moves apart from
    it and its clips' parts, as built and, where its clips move apart, at the sampled poses; its clips, its members'
    chains and every cable left out."""
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel.measure import _EPS, _common, _volume

    sheath = decl.sheath
    item = _laid(node, decl)
    name = rel(node, sheath)
    names = " + ".join(f"{m.spec.od.value:g}" for m in sheath.members)
    D = sheath.bundle
    inputs = (Input("bundle", Quantity(D, "length"), "derived", clr.GLENAIR.title),)
    if item is None or item.pieces is None:
        why = (f"its members are solved apart there ({', '.join(item.apart)} off {sheath.members[0].path}'s path)"
               if item is not None and item.apart else "it holds fewer than two solved cables")
        return PASS, f"{name} is not laid: {why}, so each member draws its own body there (apart reads them)", None, \
            inputs
    units: dict = {}
    met, pairs, poses = sheath_meets(node, decl, item.pieces, D / 2, units)
    what = f"its {_mm(D)} bundle ({names}mm, {clr.GLENAIR.title})"
    if met is not None:
        u, _, pose, trsf, drawn = met
        full = _pipes(sheath.members[0], list(drawn), D / 2)
        part = u.shape if trsf is None else u.shape.Moved(TopLoc_Location(trsf))
        volume, centre = _common(full.shape, part) if full is not None else (0.0, None)
        into = f"{_volume(volume)} into it" if volume > _EPS else f"more than {cr.CONTACT.value:g}mm into it"
        when = f" at {_pose(decl, pose)}" if pose is not None else " as built"
        smaller = _relaid(node, sheath, item.pieces)
        split = "" if smaller is None else split_text(
            node, decl, lambda d: sheath_meets(node, decl, smaller(d), d / 2, {})[0] is None,
            "the bundle left clears it, and the moved one is read once declared")
        return FAIL, (f"{name}: {what} passes into {rel(node, u.part)}{when}: {into}, deeper than the "
                      f"{cr.CONTACT.value:g}mm a cable lying on a part may reach ({cr.AICAD_CONTACT.title}): move its "
                      f"clips (or add one) to route the bundle round it{split}"), None, inputs, centre
    flex = f", and against its clips' parts at {poses} sampled poses (its clips move apart)" if poses else ""
    return PASS, (f"{name}: {what} is clear, as built, of every part that never moves apart from it"
                  f"{' and of its clips’ parts away from them' if sheath.span else ''}{flex}: none reaches more than "
                  f"{cr.CONTACT.value:g}mm into one ({pairs} pair{'' if pairs == 1 else 's'} near enough to measure); "
                  f"turns sweeps its members at the bundle's D/2 against the parts that move apart from it"), None, \
        inputs


def _relaid(node: Built, sheath, pieces):
    """`smaller(d)`: the sheath's pieces as a bundle of `d` would lie in its clips (a clip it rests on lowers its axis
    by (D - d)/2 along the clip's face normal; one that holds it in its opening keeps it), or None when its clips
    would move it apart (their normals differ, or one rests and one holds)."""
    import numpy as np

    from aicad.kernel.cables import clip_lift
    from aicad.parts.cable_path import moved_piece

    rests = {c.spec.axis_fixed is None for c in sheath.clips}
    if len(rests) > 1:
        return None
    zs = [np.asarray(clip_lift(node, c)[1], dtype=float) for c in sheath.clips]
    if len(zs) == 2 and np.linalg.norm(zs[0] - zs[1]) > 1e-6:
        return None
    rest, z, D = rests.pop(), zs[0], sheath.bundle

    def smaller(d):
        if not rest:
            return pieces
        shift = -(D - d) / 2 * z
        return tuple(moved_piece(p, lambda q: tuple(float(c) for c in np.asarray(q) + shift)) for p in pieces)

    return smaller


def _pose(decl, pose) -> str:
    return pose if isinstance(pose, str) else ", ".join(f"{p:g}" for p in pose)


def _members(node, decl):
    """`members` (sheaths spec §2): who the sheath holds and its D; any cable through its clip it does not (declared
    in another assembly: drawn whole, apart reads it)."""
    from aicad.parts.clips import clip_cables

    sheath = decl.sheath
    names = ", ".join(f"{m.name} ({m.spec.od.value:g}mm)" for m in sheath.members)
    outside = [c for clip in sheath.clips for c in clip_cables(clip) if not any(c is m for m in sheath.members)]
    if sheath.span:
        outside = []  # a span's: only cables straight between its clips are in it
    text = f"holds {names}: a {_mm(sheath.bundle)} bundle ({clr.GLENAIR.title})"
    if outside:
        text += (f"; {', '.join(rel(node, c) for c in outside)} pass{'es' if len(outside) == 1 else ''} its clip too, "
                 f"declared in another assembly, so drawn whole (apart reads it): declare every cable through "
                 f"{sheath.clips[0].name} in one assembly")
    return PASS, text, None, (Input("bundle", Quantity(sheath.bundle, "length"), "derived", clr.GLENAIR.title),)


SHEATH_RULES = {"clear": _clear, "members": _members}


def measure_sheath_rule(node: Built, decl):
    """`decl` (a `SheathRule`) on its sheath, as built below `node`."""
    from aicad.kernel.measure import _result

    status, message, warns, inputs, *where = SHEATH_RULES[decl.rule](node, decl)
    return _result(node, decl, status, message, warns=warns, inputs=inputs, location=where[0] if where else None)


# --- splitting a bundle -----------------------------------------------------------------------------------------------

def splits(cables, passes) -> list:
    """Every two-way split of `cables` (`(stay, move)`, `stay` holding the first) whose two bundles both pass
    (`passes(D)`), the most even by D first, then the fewest moved (sheaths spec §4); none past `SPLIT_MAX` cables."""
    cables = list(cables)
    if not 2 <= len(cables) <= SPLIT_MAX:
        return []
    out = []
    for mask in range(1, 2 ** (len(cables) - 1)):
        move = [c for i, c in enumerate(cables[1:]) if mask >> i & 1]
        stay = [cables[0], *(c for i, c in enumerate(cables[1:]) if not mask >> i & 1)]
        ds = [clr.bundle_d([c.spec.od.value for c in g]) for g in (stay, move)]
        if passes(ds[0]) and passes(ds[1]):
            out.append((max(ds), len(move), tuple(stay), tuple(move)))
    return [(stay, move) for _, _, stay, move in sorted(out, key=lambda t: t[:2])]


def split_text(node: Built, decl, passes, note: str = "each bundle passing alone") -> str:
    """"; or split the bundle in two: ...": the best two-way split of the sheath's (or the clip's) cables that passes
    (`passes(D)` for each group's D), and the code to paste: a clip of the same row beside each clip, across the run,
    and each moved cable's via= with it in place; "" when none passes."""
    sheath = getattr(decl, "sheath", None)
    clips = sheath.clips if sheath is not None else (decl.clip,)
    cables = sheath.members if sheath is not None else decl.cables
    found = splits(cables, passes)
    if not found:
        return (f"; no two-way split of its {len(cables)} cables passes either" if 2 <= len(cables) <= SPLIT_MAX
                else "")
    stay, move = found[0]
    ds = [clr.bundle_d([c.spec.od.value for c in g]) for g in (stay, move)]
    lines = []
    for clip in clips:  # in the clip's own assembly's build(), exported where a cable above names it through a port
        line, owner = beside(clip), clip.owner
        if any(c.owner is not owner for c in move):
            line = f'in {type(owner).__name__}\'s build(): {line}; self.port("{clip.name}_2", self.{clip.name}_2)'
        lines.append(line)
    vias = []
    for c in move:
        new = {id(clip): f"{_via_name(c, clip)}_2" for clip in clips}
        items = [new.get(id(v), _via_name(c, v)) for v in c.via]
        vias.append(f"self.{c.name} = Cable(..., via=[{', '.join(items)}])")
    return (f"; or split the bundle in two: {', '.join(c.name for c in stay)} ({_mm(ds[0])}) stay, "
            f"{', '.join(c.name for c in move)} ({_mm(ds[1])}) move to a clip of their own beside "
            f"{' and '.join(c.name for c in clips)}, {note}: " + "; ".join(lines + vias))


def _via_name(cable, item) -> str:
    """`self.<path>`: a via item (a part, or a port by its owner's path and its name) as `cable`'s assembly names it."""
    from aicad.core.part import Port

    owner = cable.owner.path
    path = str(item) if isinstance(item, Port) else item.path
    return f"self.{path[len(owner) + 1:] if path.startswith(owner + '.') else path}"


def beside(clip) -> str:
    """`self.<clip>_2 = Clip(...)`: a clip of `clip`'s row on its host's face, its footprint plus 2mm across the run
    from it (in the host's axes, the face's normal x the run)."""
    from aicad.core.directions import direction_name
    from aicad.core.xyz import PartPoint

    s = clip.spec
    n, a = np.asarray(clip.face, dtype=float), np.asarray(clip.along, dtype=float)
    across = np.cross(n, a)
    across = across / (np.linalg.norm(across) or 1.0)
    wide = (s.footprint[1].value if s.footprint is not None else clip.width) + 2.0
    at = clip.at
    k = next((i for i in range(3) if abs(abs(across[i]) - 1) < 1e-9), None)
    if isinstance(at, PartPoint) and k is not None:
        coords = [at.x, at.y, at.z]
        coords[k] = (coords[k] or 0.0) + wide * across[k]
        place = "xyz(" + ", ".join(f"{ax}={round(v, 1) + 0.0:g}*mm" for ax, v in zip("xyz", coords) if v is not None) \
            + ")"
    else:
        place = f"<{clip.name}'s at, {wide:g}mm along {direction_name(tuple(across))}>"
    along = next((ax for i, ax in enumerate("xyz") if abs(abs(a[i]) - 1) < 1e-9), None)
    along = f'"{along}"' if along else str(tuple(round(float(c), 6) for c in a))
    fix = f', fix="{clip.fix}"' if getattr(clip, "fix", None) and clip.fix != "adhesive" else ""
    return (f'self.{clip.name}_2 = Clip("{s.name}", on=self.{clip.host.name}, face="{direction_name(clip.face)}", '
            f"at={place}, along={along}{fix})")


def run_sheath_rule(node, decl, call):
    """`cables_ok`'s sheath rules' measurer (`aicad.checks.Measured`)."""
    return measure_sheath_rule(node, decl)
