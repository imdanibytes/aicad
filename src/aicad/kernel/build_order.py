"""The build order (F1 spec §5, the feasibility study §1, its `greedy.py` ported): the order an assembly's direct
children go on, planned by greedy disassembly read backwards and verified.

- **The plan** (`plan_greedy`, pure, the step passed in): from the assembly as modelled, any child whose step passes
  comes off, one at a time, until none remain. Removability is monotone (taking a part off only unblocks a tool or a
  way out: R2 §7, Whitney's subset rule), so a part that passed is not tested again until it is picked (memo), and
  its step is run again at the pick only when what is off changed since it passed (a pick that fails then is dropped,
  never trusted: the monotonicity guard); a part that failed is tested again only once one of the parts its failure
  named is off (lazy: the directional blocking graph). Each round tests the parts in tie-break order and takes the
  first that comes off, which is the least of those that would: the parts after it are not tested that round (a
  support that comes off early would be swept for nothing: the router's rails slid 500mm along their bed in the first
  round and came off last). Before the plan says nothing comes off, every part still on is tested again, so a lazy
  skip never makes a stuck verdict.
- **The step** (`try_off`) is `kernel.states.verify`'s loop body for one child with the parts already off given: its
  own fastening screws reached (each with its own tool, at one of the positions at least), a straight way out (F1:
  a part riding a guide only along it, swept until clear of the guide's end), the units held to it by `joint()`
  alone coming with it. A sub-assembly is one mover (spec §5: built on the bench by its own order, then fitted as
  one unit), until it must be opened (**Opening**). Cables and belts are fitted last, so off first, and left out of
  every sweep (Decision 23). Where no straight way is clear, once two-leg ways are tried, a part in the way that
  rests on a coil spring's end may be held pressed into it, to the spring's shortest working length (GitHub #73,
  `kernel.press`): a valve's collets go in with its retainer held down its spring by a spring compressor, the
  step's note says so.
- **Opening** (GitHub #48: a machine grouped by function, not by the order it goes together). Where no order frees
  every child with each sub-assembly whole (two-leg ways and glue-ups tried), the plan opens, automatically and only
  then, each stuck sub-assembly with two parts or more that is in another stuck part's way: its parts become steps
  of this order, interleaved with their siblings' (an engine's block opened, its main caps go on after the crank),
  and what remains of it stays a candidate too, taken off as one ahead of its own parts (tie-break), so its
  pre-assembly holds where it can ("the rest of block (...): put together on the bench first"). Two stuck parts
  each in the other's way (what remains of an opened sub-assembly too) are tried as a locked pair: it comes off as
  one only where no part of it comes off alone, and an order puts it together alone (`_bench_order`): a piston and
  its rod, pinned, go down the bore together, while a pin headed at both ends through a plate is still no order.
  Rounds repeat (`OPEN_ROUNDS`), nested sub-assemblies opened in turn, until an order is found or none is left to
  open or pair. Steps name an opened part by its path (`block.cap`), the plan's `opened` says each opening in words
  ("block opened: block.cap goes on after crank"), the check's message heads with them, and the order is verified
  by `states.verify` with those parts named (`named=False`). An order found with every sub-assembly whole is never
  opened: it and its record are as before. Each re-plan reuses the steps already taken (`_seen`).
- **Ties** (`_tie`): the agent's `order=` first (the latest-listed part still on comes off next, as the order is a
  build order read backwards), then a part others stand on comes off last (support-first, Decision 22: one
  that holds them up, `_holds_up`, not one that only hangs from them), then the smallest by volume, then by name.
- **Verified**: the order found is verified once more by `states.verify(without=order)`, and only then does the
  check pass. Each printed step is tagged `verified` (Principle 4).
- **The record** (`Plan`, `Step`): the check's message is the order in words, one line per step; its `measured`
  holds the plan as plain data (`orders_of` reads it back), so the check cache stores and replays it whole.
- **`at=`**: the positions each step is verified in, as `reach` takes them; by default the union of the positions
  the assembly's own `reach` declarations name (`default_at`, Decision 3), and their `empty=` holes are no step's
  fastening screws (a clamp grid). The check cache keys it on its subtree, those `reach` declarations and its step
  notes (`aicad.check_cache`).

It does not check (the record says so): straight moves only, rigid parts, no flexing covers, what remains not checked
as held up."""
import math
import time
from dataclasses import dataclass, field, replace

from aicad.checks import FAIL, PASS, CheckResult, Reach
from aicad.kernel import states as S
from aicad.kernel.access import _cables, _name as _unit_name, _reach
from aicad.kernel.boxes import bnd_meeting
from aicad.kernel.connections import graph
from aicad.kernel.measure import _BandBroken, _result
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.press import pressed
from aicad.kernel.related import screwed
from aicad.kernel.relation_ways import among, free_ways, joins as relation_joins, longest, slides_of, touch_of
from aicad.core.relations import KINDS, end_part
from aicad.kernel.units import rel, units as _units_of, view
from aicad.traits import has

DEFERRED_TEXT = "run by `aicad export --format fab` or `aicad build --only build_order`"


# --- the plan, pure ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Try:
    """One step's outcome: `ok`; `gone` every key off with it (its own, its companions'); `why` its words (a way
    out, or what blocks it); `blockers` the children in its way (by name, for the lazy re-test); `data` the step's own
    record (the kernel's `_Off`)."""

    ok: bool
    gone: frozenset
    why: str
    blockers: tuple = ()
    data: object = field(default=None, compare=False)
    final: bool = True  # False: may pass with the same parts off once another step has run (a rider not yet freed)


@dataclass
class Greedy:
    """`plan_greedy`'s outcome: `off` the disassembly, `(child, Try, companions)` each, first off first; `stuck`
    `{child: Try}` for the children none of which comes off (None when every one did); `broken` `(index, child,
    previous, Try)` where `order=` cannot be kept (its 0-based index in `order`); `calls` the steps run, `reruns` of
    them a pick run again because what was off had changed since it passed, `breaks` the picks that failed then."""

    off: list
    stuck: dict | None = None
    broken: tuple | None = None
    calls: int = 0
    reruns: int = 0
    breaks: int = 0


def plan_greedy(kids, step, tie, order=(), keys=None, start=frozenset(), memo: bool = True,
                lazy: bool = True, before=None) -> Greedy:
    """Greedy disassembly of `kids` (names): `step(kid, left) -> Try` takes `kid` off with `left` (keys) off already;
    `tie(kid, remaining) -> sortable` the tie-break among those that come off (the least first; `remaining` the
    children still on); `order` children in the order they go on (the latest-listed still on comes off first);
    `keys` each child's own keys (default: its name); `start` the keys off before any (cables); `before` `{kid:
    kids}` tested ahead of it each time it is (a rider's host: its step may free the rider). Each round tests the
    children in tie-break order and takes the first that comes off: the least of those that do, the rest not
    stepped. See the module's docstring for memo, lazy and the monotonicity guard."""
    before = before or {}
    keys = {k: frozenset([k]) for k in kids} if keys is None else {k: frozenset(keys[k]) for k in kids}
    cand = sorted(kids)
    listed = [k for k in order if k in keys]
    left = frozenset(start)
    out = Greedy([])
    passed: dict = {}  # child -> (left when it passed, Try)
    failed: dict = {}  # child -> its last failing Try
    fresh: set = set()  # tested with this `left`

    def run(k) -> Try:
        r = step(k, left)
        out.calls += 1
        if r.final:
            fresh.add(k)
        if r.ok:
            passed[k] = (left, r)
            failed.pop(k, None)
        else:
            passed.pop(k, None)
            failed[k] = r
        return r

    def test(k, force=False) -> Try:
        if memo and k in passed:
            return passed[k][1]
        if not force and lazy and k in failed:
            blk = failed[k].blockers
            if blk and not any(keys.get(b, frozenset([b])) & left for b in blk):
                return failed[k]  # its blockers all still on: not run again
        if k in fresh and k in failed:
            return failed[k]
        return run(k)

    while cand:
        remaining = frozenset(cand)
        nxt = next((k for k in reversed(listed) if k in remaining), None)
        allowed = [k for k in cand if k not in listed or k == nxt]

        def scan(force: bool):
            """The first in tie-break order that comes off, each tested in turn (those after it not at all: the pick
            is the least that comes off), `before`'s parts tested ahead of it; scanned again while a step's side
            effect (a rider freed) changes the order."""
            while True:
                ranked = sorted(allowed, key=lambda k: (k != nxt, tie(k, remaining), k))
                found = None
                for k in ranked:
                    for h in before.get(k, ()):
                        if h in remaining and h in allowed:
                            test(h, force)
                    if test(k, force).ok:
                        found = k
                        break
                if sorted(allowed, key=lambda k: (k != nxt, tie(k, remaining), k)) == ranked:
                    return found

        pick = scan(False)
        if pick is None:  # before saying none comes off: every one on run again with what is off now (lazy is a guess)
            pick = scan(True)
        if pick is None:
            others = [k for k in cand if k not in allowed and test(k, force=True).ok]
            if others and nxt is not None:
                i = listed.index(nxt)
                out.broken = (i, nxt, listed[i - 1] if i > 0 else None, failed.get(nxt) or test(nxt, force=True))
            else:
                out.stuck = {k: failed.get(k) or test(k, force=True) for k in cand}
            return out
        when, r = passed[pick]
        if when != left:  # what is off changed since it passed: its step as taken now (its companions now)
            out.reruns += 1
            r = run(pick)
            if not r.ok:  # monotonicity broken: it passed earlier and not now; tested again, never trusted
                out.breaks += 1
                continue
        left = left | r.gone
        comps = sorted(k for k in cand if k != pick and keys[k] <= left)
        out.off.append((pick, r, comps))
        for k in [pick, *comps]:
            cand.remove(k)
            passed.pop(k, None)
            failed.pop(k, None)
        fresh.clear()
    return out


# --- the record ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Step:
    """One build step: `part` the child fitted (its name), `pose` the position it is verified in ("as placed", or
    the `at=` position's label), `screws` its fastening screws by joint, `("<through part>|<into part>|<screw>",
    count)` each (the pack's BOM ids are matched by joint: `kernel.fab_screws.screw_rows`), `tool` the tools in words,
    `fitted` the children already on, `notes` its `step_note`s, `companions` the children that come with it
    (`joint()` alone), `way` the way it goes on (in the assembly's axes), `words` its line's words, `screws_at` the
    positions its screws are driven in (each in one: "as placed", or an `at=` position's label). X1: `direction` the
    unit vector it comes off along (`-way`, in the assembly's axes; None: no body to sweep, or already off with an
    earlier part) and `travel` how far it was swept clear (mm; 0.0 with no direction), from the `_Off` it was
    verified with (an exploded view moves it by them); `supports` the steps fitted before it (their parts' names, in
    fitting order) it rests on as it comes off (`_supports`: a screw either way, a rod in its bore, a slide, a
    `joint()`, or a contact behind it along its way off), then the guide it slides along (a carriage's rail, whose
    contacts are beside it), then those going its way whose sweep reaches it
    (`_in_the_way`: it stays ahead of them); `()`: none, it stands as a base does; None: a record from before them), `extent` its size along its way off (mm, its and its companions' bounding box; None: no direction,
    or an older record), and `passes` the steps fitted before it whose boxes its swept box meets, each `(part, the
    distance along its way off that clears that part's box as placed, mm)` (`_passes`; None: an older record), so an
    exploded view never leaves it through or around one. `how` how it goes on, in a few words ("screwed into body",
    "slid onto rail_y", "nailed to floor", a `step_note`'s `how=`; "": nothing more than its way and screws), `_how`."""

    part: str
    pose: str
    screws: tuple
    tool: str
    fitted: tuple
    notes: tuple
    companions: tuple
    way: str
    words: str = ""
    screws_at: tuple = ()
    direction: tuple | None = None
    travel: float = 0.0
    supports: tuple | None = None
    extent: float | None = None
    passes: tuple | None = None
    how: str = ""

    def plain(self) -> tuple:
        return (self.part, self.pose, tuple(tuple(s) for s in self.screws), self.tool, tuple(self.fitted),
                tuple(self.notes), tuple(self.companions), self.way, self.words, tuple(self.screws_at),
                None if self.direction is None else tuple(self.direction), self.travel,
                None if self.supports is None else tuple(self.supports), self.extent,
                None if self.passes is None else tuple((n, float(c)) for n, c in self.passes), self.how)


@dataclass(frozen=True)
class Plan:
    """A build order: `node` the assembly's path, `steps` in the order they go on, `verified` (the whole order
    verified by `states.verify`), `default` (the pack's, on an assembly that declares no build_order), `seconds` and `calls`
    (the steps run) of the plan, `last` the children fitted last (cables, belts), `opened` the sub-assemblies it
    opened, each in words ("block opened: block.cap goes on after crank"; `plan_order`), `base` the child its exploded
    views keep still (`build_order(base=)`; None: step 1)."""

    node: str
    steps: tuple
    verified: bool
    default: bool
    seconds: float | None
    calls: int
    last: tuple = ()
    opened: tuple = ()
    base: str | None = None  # `build_order(base=)`: the child an exploded view keeps still


TAG = "build_order"  # the head of the plan's `measured` record


def _plain_plan(plan: Plan) -> tuple:
    out = (TAG, plan.node, plan.verified, plan.default, plan.calls, tuple(plan.last),
           tuple(s.plain() for s in plan.steps))
    if plan.base is not None:
        return out + (tuple(plan.opened), plan.base)
    return out + (tuple(plan.opened),) if plan.opened else out  # a plan that opened none keeps its record as it was


def orders_of(result) -> list:
    """The build orders a build ran (a `BuildResult` or its checks), each a `Plan`, read back from the passing
    `build_order` checks' records (`measured`), in check order; a replayed one too (a step's older record, from
    before a field was added, reads with that field's default: `_step_of`)."""
    checks = getattr(result, "checks", result)
    out = []
    for c in checks:
        m = c.measured
        if not c.passed or not isinstance(m, (tuple, list)) or not m or m[0] != TAG:
            continue
        _, node, verified, default, calls, last, steps, *more = m
        out.append(Plan(node, tuple(_step_of(s) for s in steps), bool(verified), bool(default), c.seconds, int(calls),
                        tuple(last), tuple(more[0]) if more else (), more[1] if len(more) > 1 else None))
    return out


def _step_of(s) -> Step:
    """A step's plain record (`Step.plain`) read back; an older one's missing fields take their defaults."""
    d = s[10] if len(s) > 10 else None
    e = s[13] if len(s) > 13 else None
    return Step(*s[:8], words=s[8], screws_at=tuple(s[9]), direction=None if d is None else tuple(d),
                travel=float(s[11]) if len(s) > 11 else 0.0,
                supports=tuple(s[12]) if len(s) > 12 and s[12] is not None else None,
                extent=None if e is None else float(e),
                passes=tuple((n, float(c)) for n, c in s[14]) if len(s) > 14 and s[14] is not None else None,
                how=s[15] if len(s) > 15 else "")


# --- the step ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Off:
    """The kernel's record of one child taken off: its fastening `screws` (`kernel.connections.ScrewConnection`), the
    world `direction` it left along (None: no body), how far (`travel`), the guide it slid along, the position it was
    taken off in (None: as placed), the positions its screws were reached in (each in one at least: `screws_at`)."""

    screws: tuple
    direction: tuple | None
    travel: float
    along: str
    at: object
    screws_at: tuple = ()
    lift: tuple | None = None  # a compound way: `(world d1, mm)` lifted first, then along `direction`
    press: object = None  # GitHub #73: a `press.Press`, a part held pressed into its spring while this one goes on


class _Ctx:
    """One build order's reading of `node`: the flat view, its graph, the positions, the cables' and belts' keys."""

    def __init__(self, node, profile, decl: Reach, declared=None):
        self.node, self.profile, self.decl = node, profile, decl
        self.flat = view(node)
        self.g = graph(self.flat)
        self.positions = S._positions(decl)
        self.cables = _cables(node, decl) | S._belts(node)
        self.compound = False  # two-leg ways out tried (`states._two_legs`): only once no straight order is found
        self.walks: dict = {}  # GitHub #69: every sweep's pair walks, kept for the steps and re-plans after (`_sweep`)
        self.tools = {}  # each step's screws driven with the tool the model's reach() gives their holes
        for d in _reaches(node, declared):
            if d.tool is not None or d.room is not None:
                for t in d.targets:
                    if getattr(t, "path", None) is not None:
                        self.tools.setdefault(t.path, (d.tool, d.room))


def _where(at) -> str:
    return "" if at is None else f" at {at.label}"


def try_off(ctx: _Ctx, part, left: frozenset, movers: frozenset | None = None, name: str | None = None) -> Try:
    """`part` (a direct child) taken off with the units in `left` off already: `states.verify`'s step for one part,
    its fixes not searched (`fixes=False`): a failure names what blocks it (`blockers`: the units' keys). `movers`
    and `name` given (`plan_order`'s, for a part of an opened sub-assembly or what remains of one): the units that
    move and the step's name, `part` unread."""
    node, decl, g = ctx.node, ctx.decl, ctx.g
    name = S.mover_name(node, part) if name is None else name
    movers = S._keys(node, part, decl) if movers is None else movers
    if movers and movers <= left:
        return Try(True, movers, "already off (it came off with an earlier part)", (), _Off((), None, 0.0, "", None))
    comps = S._companions(node, g, movers, left)
    gone = movers | comps
    screws = [s for s in S._holding(g, gone, left) if not S._empty(s, decl)]
    if screws:
        heads, count = S._screw_heads(node, ctx.flat, screws, ctx.tools, ctx.profile)
        blocked, broke, used = None, None, []
        for at in ctx.positions:  # each position measures only the screws none before it reached
            one = _reach(node, replace(decl, at=at, tool=None, room=None), ctx.profile, brief=True,
                         left=left | ctx.cables, heads=heads, only=None if blocked is None else set(blocked))
            if one.blocked is None:  # a belt cannot run there: it measures nothing
                broke = broke or one.result
                continue
            was = count if blocked is None else len(blocked)
            blocked = dict(one.keys) if blocked is None else {k: v for k, v in blocked.items() if k in one.keys}
            if len(blocked) < was:  # it reached a screw none before it did: the step drives it there
                used.append(at)
            if not blocked:
                break
        if blocked is None and broke is not None:
            return Try(False, gone, f"{name}: its own screws could not be measured in any position ({broke.message})")
        if blocked:
            label, key = next(iter(blocked.items()))
            more = f" ({len(blocked) - 1} more)" if len(blocked) > 1 else ""
            if key is None:
                return Try(False, gone, f"{name}: its screw {label} is blocked by the desk under the feet{more}")
            if key in gone:  # a rider over its host's screws: it goes on after them (`plan_order` frees it)
                return Try(False, gone, f"{name}: its screw {label} is blocked by {key}, which comes off with it{more}",
                           (key,))
            keys = tuple(dict.fromkeys(k for k in blocked.values() if k is not None and k not in gone))
            return Try(False, gone, f"{name}: its screw {label} is blocked by {key}{more}", keys)
    else:
        used = []
    tried, clear, broke, lift, press = [], None, None, None, None
    for at in ctx.positions:
        try:
            _, bodies = S._scene_bodies(node, decl, at, left)
        except _BandBroken as err:
            broke = broke or err
            continue
        mine = [b for b in bodies if b.key in gone]
        others = [b for b in bodies if b.key not in gone]
        if not mine:  # nothing of it has a body: nothing to sweep
            clear = (None, 0.0, "", at)
            break
        remaining = [k for k in g.kids if k not in gone and k not in left]
        ride = S.guides(node, g, gone, left)
        plans = []
        for d in S._candidates(node, g, gone, remaining, screws, None, guided=ride):
            along = {gd.guide for gd in ride if abs(S._dot(gd.axis, d)) >= S.PARALLEL}
            length = S._slide_length(mine, others, ride, d)
            free = {gd.guide for gd in ride if abs(S._dot(gd.axis, d)) >= S.PARALLEL and gd.through}
            plans.append((d, length, [b for b in others if b.key not in free], S._names(along)))
        if ride:  # the ways its relations leave it free first, then the nearer clear end: the shorter slide
            frees = free_ways(g, gone, remaining)
            plans.sort(key=lambda p: (not among(p[0], frees), p[1]))
        here = []
        for d, length, past, along in plans:
            hit = S._sweep(mine, past, d, length, ctx.walks)
            if hit is None:
                clear = (d, length, along, at)
                break
            here.append((d, hit))
        tried += [(d, hit, at) for d, hit in here]
        if clear is None and ctx.compound and not ride:
            two = S._two_legs(mine, others, here, [p[0] for p in plans])
            if two is not None:
                d1, h, d, length = two
                clear, lift = (d, length, "", at), (d1, h)
        if clear is None and ctx.compound and not ride:
            got = pressed(mine, others, here, plans)
            if got is not None:
                press, d, length, lift = got
                clear = (d, length, "", at)
        if clear is not None:
            break
    if clear is None and not tried and broke is not None:
        return Try(False, gone, f"{name}: its way out could not be measured in any position ({broke.message})")
    if clear is None:
        seen, said, keys = set(), [], []
        for d, (w, _, o), at in tried:
            text = f"{S._local_way(node, d)}{_where(at)}"
            if text in seen:
                continue
            seen.add(text)
            past = "the desk under the feet" if o.unit is S.DESK else _unit_name(o.unit)
            said.append(f"{text} past {past} after {w:.1f}mm")
            if o.key is not None and o.key not in keys:
                keys.append(o.key)
        return Try(False, gone, f"{name}: no straight way out: it comes off " + "; ".join(said), tuple(keys))
    d, length, along, at = clear
    way = "no body to sweep" if d is None else f"along {S._local_way(node, d)}"
    if lift is not None:
        way = f"lifted {lift[1]:.1f}mm along {S._local_way(node, lift[0])}, then {way}"
    if press is not None:
        way = (f"{way}, with {press.key} held {press.mm:.1f}mm along {S._local_way(node, press.along)} into "
               f"{press.spring} (a spring compressor)")
    return Try(True, gone, way, (), _Off(tuple(screws), d, length, along, at, tuple(used), lift, press))


# --- the declaration's reading -------------------------------------------------------------------------------------


def _reaches(node, declared=None) -> list:
    """The `reach` declarations of `node`'s checks() (`declared`: as `kernel.measure` declared them)."""
    if declared is None:
        from aicad.checks import _CHECKING
        from aicad.kernel.measure import _declare

        token = _CHECKING.set(node.part)
        try:
            declared, _ = _declare(node, lambda err: (str(err), None, None))
        finally:
            _CHECKING.reset(token)
    return [d for d in declared if isinstance(d, Reach)]


def default_at(node, declared=None) -> object | None:
    """Decision 3: the union of the positions `node`'s own `reach` declarations name (`any_of` merged, each once by
    its label): None when none names one, the one `Moved` alone, else `any_of` of them. As placed is not among them
    where any is named (a `Moved` stands for every other position)."""
    from aicad.access import AnyOf

    found = {}
    for d in _reaches(node, declared):
        for m in S._positions(d):
            if m is not None:
                found.setdefault(m.label, m)
    if not found:
        return None
    if len(found) == 1:
        return next(iter(found.values()))
    return AnyOf(tuple(found.values()))


def _empties(node, declared=None) -> tuple:
    """The Holes `node`'s `reach(empty=)` declarations leave empty (a clamp grid): no step's fastening screws."""
    out = []
    for d in _reaches(node, declared):
        for h in d.empty:
            if not any(h is x for x in out):
                out.append(h)
    return tuple(out)


def _notes(node) -> dict:
    """Each child's `step_note` texts, by its name."""
    from aicad.fab.declare import StepNote
    from aicad.kernel.measure import records_of

    out: dict = {}
    for r in records_of(node):
        if isinstance(r, StepNote):
            out.setdefault(r.part.name, []).append(r.text)
    return out


def _hows(node) -> dict:
    """Each child's `step_note(..., how=)` words, by its name (the first given)."""
    from aicad.fab.declare import StepNote
    from aicad.kernel.measure import records_of

    out: dict = {}
    for r in records_of(node):
        if isinstance(r, StepNote) and r.how:
            out.setdefault(r.part.name, r.how)
    return out


GUIDE_VERBS = {"thread": ("screwed into", "screwed onto"), "screw": ("screwed into", "screwed onto"),
               "rail": ("slid into", "slid onto"), "rod": ("slid along", "slid along"),
               "mesh": ("turned into mesh with", "turned into mesh with")}
# a guide's kind (`states.MoverGuide`) -> how a part goes on along it: (the part the male one, the part the female one)


def _male(node, unit, other, kind) -> bool:
    """Whether `unit` (a placed child of `node`) is the male one of its guide pair with `other`: the threaded end of
    a thread relation with a modelled thread (`related.screwed`: a part may carry threads of both kinds, as the
    valve's body does), a ball screw in its nut, a rail drawn into its carriage."""
    from aicad.traits import capable

    if kind == "thread":
        pair = screwed(node, unit, other)
        return pair is not None and pair[1] is unit
    track = {"screw": "screw-track", "rail": "rail-track"}.get(kind)
    return track is not None and capable(unit.part, track)


GUIDE_NOTES = {  # what a bought guide's runner needs on the way on (its maker's handling notes)
    "rail": "a carriage ships on a dummy rail (the strip that keeps its balls in): butt the dummy rail's end to the "
            "rail's and slide the carriage across, never off the dummy rail loose",
    "screw": "a ball nut ships on its screw or a sleeve: run it on from that, never loose (its balls fall out); bought "
             "with its screw, the two go on as one unit, the nut's flange screwed on once the screw is in place"}
GUIDE_RUNNER = {"rail": "rail-runner", "screw": "screw-runner"}  # the capability of the part a `GUIDE_NOTES` note is for
JOIN_VERBS = ("nailed", "tied", "glued", "welded")  # `aicad.kits.joined_pairs`' verbs, in the order a step says them


def _joins(node) -> dict:
    """`{(part, onto): verb}` of the children `node`'s kit calls join (`aicad.kits.joined_pairs`), both ways round,
    by their direct children's names (a member exported up from a sub-assembly is its sub-assembly's)."""
    from aicad.kits import joined_pairs

    out: dict = {}
    for a, b, verb in joined_pairs(node.part):
        x, y = a.split(".")[0], b.split(".")[0]
        if x != y:
            out.setdefault((x, y), verb)
            out.setdefault((y, x), verb)
    return out


def _how(ctx, k, gone, done, kinds, joins, said, screwed=False) -> str:
    """`Step.how`: how part `k` (its units `gone`) goes on, with the steps `done` (`(part, units, ...)`) fitted:
    `said` (its `step_note`'s `how=`) first, else the kit joints onto fitted parts ("nailed to floor"), else the
    joined relations onto fitted parts (W1: "pressed into hub", "glued to base": `_join_verb`), else the guides it
    rides (`kinds`: `(its unit, guide unit, kind)`; "screwed onto body", "slid onto rails[0]": the verb by which of the
    pair is the male one, `_male`; a placed bolt "put through" the parts whose clearance holes it slides in), else, held by no screw (`screwed` False), a bore of a fitted part it touches
    ("fitted to hub (a rod in its bore)": `relation_ways.touch_of`, a close or press bore: aicad doesn't tell which of the
    two is the rod); "": nothing said past its way and screws."""
    if said:
        return said
    before = [d[0] for d in done]
    by: dict = {}
    for p in before:
        verb = joins.get((k, p))
        if verb is not None:
            by.setdefault(verb, []).append(p)
    if by:
        return ", ".join(f"{v} to {', '.join(by[v])}" for v in JOIN_VERBS if v in by)
    owner = {u: d[0] for d in done for u in d[1]}
    g = ctx.g
    mine = [u for u in gone if u in g.kids]
    for p, units, *_ in done:  # W1: a joined relation onto a fitted part ("pressed into hub"), its verb by its kind
        for a in sorted(mine):
            for b in sorted(units):
                if b in gone or b not in g.kids:
                    continue
                for r, flipped in relation_joins(g, a, b):
                    return f"{_join_verb(r, flipped)} {p}"
    from aicad.core.part_fields import optional

    through = [owner[unit] for mover, unit, kind in kinds if kind == "rod" and unit in owner and mover in g.kids
               and optional(g.kids[mover].part, "hardware_kind") == "fastener"]
    if through:  # a placed bolt in its clearance holes is put through them, not slid along a guide
        return f"put through {', '.join(dict.fromkeys(through))}"
    for mover, unit, kind in kinds:
        if unit in owner:
            male = mover in g.kids and unit in g.kids and _male(g.node, g.kids[mover], g.kids[unit], kind)
            return f"{GUIDE_VERBS[kind][0 if male else 1]} {owner[unit]}"
    if screwed:  # its screws say how it is held
        return ""
    for p, units, *_ in done:
        if any(touch_of(g, a, b) is not None for a in mine for b in units if b in g.kids and b not in gone):
            return f"fitted to {p} (a rod in its bore)"
    return ""


def _join_verb(r, flipped: bool) -> str:
    """How the step's part goes on by the joined relation `r` (`kernel.related.Related`; `flipped` True where the
    step's part holds its end b): its kind's verbs (`RelationKind.verbs`), the first where the step's part is the one
    that goes in: a thread's threaded end, a press fit's shaft (its round the larger, else end a), else end a."""
    kind = KINDS.get(r.kind)
    verbs = kind.verbs if kind is not None else ("joined to", "joined to")
    if r.thread is not None:
        inner_a = end_part(r.thread.threaded) is r.a
    elif r.rounds:
        c = longest(r.rounds)
        inner_a = c.ra >= c.rb
    else:
        inner_a = True
    return verbs[0 if inner_a != flipped else 1]


def bought(piece) -> bool:
    """Whether `piece` (a child's part) is a step of a build order: every part but a cutter whose class says `bought =
    False` (a weld cope's envelope, `core.boolean`)."""
    return bool(getattr(piece, "bought", True))


def _is_last(part) -> bool:
    """A child fitted last, so off first, and left out of every sweep: a cable, a sheath, a belt (Decision 23)."""
    from aicad.cables.kernel.solve import is_wiring

    return is_wiring(part) or has(part, "belt")


def _volume(node, keys) -> float:
    """The volume of the units `keys` stand for (mm³)."""
    from aicad.kernel.faces import volume_props

    total = 0.0
    for k, u in _units_of(node).items():
        if k in keys and u.solids():
            try:
                total += volume_props(u.shape).Mass()
            except OCCT_ERRORS:  # unread: weighs nothing in the tie-break, which name still settles
                pass
    return total


def _stands_on(node, g, keys: dict) -> set:
    """`(stander, support)` pairs of children: a contact between a unit of each whose normal, in `node`'s axes,
    points up into the stander (Decision 22, as `states.supports` reads it, between children rather than units)."""
    place = node.placement
    back = None if place is None else place.Inverted()
    owner = {u: k for k, us in keys.items() for u in us if u in g.kids}
    units = sorted(owner)
    out = set()
    for i, j in bnd_meeting([g.boxes[u] for u in units]):  # M6c: the pairs not IsOut, in the double loop's order
        a, b = units[i], units[j]
        if owner[a] == owner[b]:
            continue
        for c in g.link(a, b).contacts:
            z = S._turn(c.normal, back)[2]  # out of c.a into c.b
            if z > S.UP:
                out.add((owner[c.b], owner[c.a]))
            elif z < -S.UP:
                out.add((owner[c.a], owner[c.b]))
    return out


def _screwed(g, keys: dict, decl) -> dict:
    """Each child's screw partners: the children a graph screw joins it to (either end; a clamp grid's empty holes
    are no joint)."""
    owner = {u: k for k, us in keys.items() for u in us}
    out: dict = {k: set() for k in keys}
    for s in g.all_screws:
        a, b = owner.get(s.a), owner.get(s.b)
        if a is None or b is None or a == b or S._empty(s, decl):
            continue
        out[a].add(b)
        out[b].add(a)
    return out


def _bottoms(node, g, keys: dict) -> dict:
    """Each child's lowest point along `node`'s z (its units' boxes' corners, in mm)."""
    place = node.placement
    up = S._turn((0.0, 0.0, 1.0), place)
    out: dict = {}
    for k, us in keys.items():
        for u in us:
            if u not in g.boxes:
                continue
            a, b = g.boxes[u].CornerMin(), g.boxes[u].CornerMax()
            low = min(x * up[0] + y * up[1] + z * up[2] for x in (a.X(), b.X()) for y in (a.Y(), b.Y())
                      for z in (a.Z(), b.Z()))
            out[k] = min(out.get(k, low), low)
    return out


GROUND = 1.0  # mm: a child whose bottom is this close to the lowest child's stands on the ground


def _holds_up(stands: set, screwed: dict, bottoms: dict | None = None) -> set:
    """`(stander, support)` pairs of `stands` (`_stands_on`) where the support holds the stander up: it stands on a
    child other than the stander, or is screwed to one, or is ground (it stands on nothing and its bottom is the
    assembly's lowest, `bottoms`: a base, a foot; with no `bottoms`, it stands on nothing and no screw joins it to
    anything). A part that only hangs from the stander (a bracket under a plate, screwed to it alone, clear of the
    ground: X's mast and riser under its plate; a washer pushed up into the valve's socket) is fitted after it, not
    before."""
    under: dict = {}
    for a, b in stands:
        under.setdefault(a, set()).add(b)
    bottoms = bottoms or {}
    floor = min(bottoms.values(), default=None)
    out = set()
    for s, t in stands:
        mine, partners = under.get(t, set()), screwed.get(t, set())
        low = floor is not None and t in bottoms and bottoms[t] <= floor + GROUND
        if mine - {s} or partners - {s} or (not mine and (low or (floor is None and not partners))):
            out.add((s, t))
    return out


def _riders(node, g, keys: dict, left: frozenset, only=None) -> dict:
    """The children held to another by `joint()` alone (`states._companions`: the knob on the lid), each to the one it
    rides: never a step of its own, it goes on with that one ("with top"). A part riding a guide (a carriage jointed
    to its rail) is a step of its own: it slides on. `only`: the hosts read (an opened sub-assembly's new parts)."""
    out: dict = {}
    for j in sorted(keys if only is None else only):
        if j in out:
            continue
        comps = S._companions(node, g, keys[j], left)
        for k in sorted(keys):
            if k == j or k in out or not keys[k] or not keys[k] <= comps:
                continue
            if any(gd.guide in keys[j] for gd in S.guides(node, g, keys[k], left)):
                continue
            out[k] = j
    return out


def _declared_riders(cand: dict, riders: dict) -> dict:
    """Each child that rides on another (`Assembly.ride`: an O-ring on its piston), to the child it rides: it goes on
    with that one, never a step of its own (as a part held by `joint()` alone, `_riders`). One already riding by
    `joint()` keeps that host."""
    from aicad.core.part import riders_on

    by_id = {id(p): k for k, p in cand.items() if not isinstance(p, tuple)}
    out: dict = {}
    for j, p in sorted(cand.items()):
        if isinstance(p, tuple):
            continue
        for r in riders_on((p,)):
            k = by_id.get(id(r))
            if k is not None and k != j and k not in riders and k not in out:
                out[k] = j
    return out


def _tool_word(screw) -> str:
    from aicad.access import DriverTool, SocketTool, _key, _socket, tool_for

    tool = tool_for(screw)
    if isinstance(tool, DriverTool):
        return "screwdriver"
    if isinstance(tool, SocketTool):  # #49: a hex head's
        sock = _socket(tool, screw)
        return f"{sock.s.value:g}mm socket"
    return f"{_key(tool, screw).s.value:g}mm hex key"


def _screws_text(node, name: str, screws) -> tuple[str, tuple, str]:
    """`(words, by joint, tools)`: "lid: its 2 M3 (2.5mm hex key) into base.post_taps"."""
    from aicad.hole.checks import size_name
    from aicad.kernel.fab_screws import _screw_of

    if not screws:
        return f"{name}: no screw holds it", (), ""
    sizes: dict = {}
    joints: dict = {}
    for s in screws:
        size = size_name(s.screw)
        one = sizes.setdefault((size, _tool_word(s.screw)), [0, []])
        one[0] += 1
        into = S._short(node, s.into.path)
        if into not in one[1]:
            one[1].append(into)
        key = f"{s.through.owner.path}|{s.into.owner.path}|{_screw_of(s).name}"
        joints[key] = joints.get(key, 0) + 1
    said = ", ".join(f"{n} {size} ({tool}) into {', '.join(intos)}" for (size, tool), (n, intos) in sizes.items())
    tools = ", ".join(dict.fromkeys(tool for _, tool in sizes))
    return f"{name}: its {said}", tuple(sorted(joints.items())), tools


# --- the check -----------------------------------------------------------------------------------------------------


def _decl(node, decl, declared=None) -> Reach:
    at = decl.at if decl.at is not None else default_at(node, declared)
    return Reach(targets=(), at=at, desk=False, empty=_empties(node, declared), name=decl.label, source=decl.source)


GLUE_UP = "glue-up "  # a glue-up's kid name's head
GLUE_UP_MOST = 4  # the most parts a glue-up taken off as one holds
GLUE_UPS = 64  # the most glue-ups tried (each is swept as a part is): the smallest first


def _made_up(assembly, members) -> str:
    """How a glue-up's parts were joined for good: "wound and cured as one" when each pair of them is plies wound on
    a part (`aicad.kits.composite.wound`), else "glued up on the bench"."""
    from aicad.kits import permanent_pairs
    from aicad.kits.composite.joints import joints_of

    wound = {frozenset((a.name, b.name)) for a, b in joints_of(assembly)}
    pairs = [frozenset(p) for p in permanent_pairs(assembly) if set(p) <= set(members)]
    return "wound and cured as one" if pairs and all(p in wound for p in pairs) else "glued up on the bench"


def glue_ups(assembly, names: list) -> list:
    """The glue-ups a build order may take off as one, when no part alone frees the rest: each connected set of 2 to
    `GLUE_UP_MOST` of `names` (children still on) joined by permanent kit joints (`aicad.kits.permanent_pairs`: glued
    wood joints, welds), smallest first. A woodworker glues a table's end frames up on the bench, then joins them with
    the long rails: no rail or leg of a mortised frame comes off alone."""
    from aicad.kits import permanent_pairs

    near: dict = {}
    on = set(names)
    for a, b in permanent_pairs(assembly):
        if a in on and b in on:
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    found, frontier = set(), {frozenset([n]) for n in near}
    for _ in range(GLUE_UP_MOST - 1):
        frontier = {g | {m} for g in frontier for n in g for m in near[n] if m not in g}
        found |= frontier
    order = {n: i for i, n in enumerate(names)}
    ranked = sorted(found, key=lambda g: (len(g), sorted(g)))[:GLUE_UPS]
    return [tuple(sorted(g, key=order.get)) for g in ranked]


def _bench(node, members) -> str:
    """A glue-up's bench order in words: each of `members` joined to those before it, from the one with the most
    joints in the group, by its kit joints' verbs ("leg_1 and leg_2 glued to apron_e")."""
    from aicad.kits import permanent_pairs

    near: dict = {m: [] for m in members}
    for a, b in permanent_pairs(node.part):
        if a in near and b in near and a != b:
            near[a].append(b)
            near[b].append(a)
    first = max(members, key=lambda m: (len(near[m]), -members.index(m)))
    done, said = [first], []
    while len(done) < len(members):
        nxt = [m for m in members if m not in done and any(n in done for n in near[m])]
        if not nxt:  # not one connected group (it is: `glue_ups`); the rest as listed
            nxt = [m for m in members if m not in done]
        onto = sorted({n for m in nxt for n in near[m] if n in done}, key=members.index)
        said.append(f"{' and '.join(nxt)} to {' and '.join(onto) or 'it'}")
        done += nxt
    return ", then ".join(said)


def weldment(node) -> bool:
    """Whether `node`'s direct children (two or more) are one weldment: every one welded to the rest
    (`aicad.kits.weld.joints_of`, one connected set)."""
    from aicad.kits import weld

    kids = [k for k, c in node.children.items() if bought(c.part)]
    if len(kids) < 2:
        return False
    near: dict = {k: set() for k in kids}
    for _, _, branch, onto, _ in weld.joints_of(node.part):
        for o in onto:
            if branch.name in near and o.name in near:
                near[branch.name].add(o.name)
                near[o.name].add(branch.name)
    seen, todo = {kids[0]}, [kids[0]]
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return len(seen) == len(kids)


OPEN_ROUNDS = 8  # the most rounds of opening sub-assemblies, or joining parts that lock each other, a stuck order tries
LOCKS = 64  # the most locked pairs one round tries (each is swept as a part is): the smallest first
TOGETHER = " + "  # a locked pair's kid name joins its two members' names


def plan_order(node, decl, profile, declared=None) -> tuple:
    """`(Plan, failure)`: `decl`'s (a `BuildOrder`) build order of `node`'s direct children, planned and verified
    (the module's docstring); `failure` None, or `(code, message)`. Where no order frees every child with each
    sub-assembly whole, it opens the ones that block and joins the parts that lock each other (the module's
    docstring, **Opening**)."""
    started = time.perf_counter()
    ctx = _Ctx(node, profile, _decl(node, decl, declared), declared)
    kids = {k: c for k, c in node.children.items() if bought(c.part)}  # a weld cope's cutter: no step
    last = sorted(k for k, c in kids.items() if _is_last(c.part))
    cand = {k: c.part for k, c in kids.items() if k not in last}
    built = {k: kids[k] for k in cand}  # each part's placed node (an opened sub-assembly's parts too)
    keys = {k: S._keys(node, p, ctx.decl) for k, p in cand.items()}
    vols = {k: _volume(node, keys[k]) for k in cand}
    order = [p.name for p in decl.order if p.name in cand]
    composite: dict = {}  # what remains of an opened sub-assembly, or a locked pair: its name -> its members' names
    opened: dict = {}  # each sub-assembly opened -> its parts' names
    groups = {}  # a glue-up's kid name -> its members' names, when no part alone frees the rest (`glue_ups`)
    raw: dict = {}  # each part's last failing step's blockers, as units' keys (`_to_open` and `_locks` read them)
    locks: set = set()  # the locked pairs among `composite`
    benches: dict = {}  # each locked pair taken off: its parts in the order they go together on the bench
    seen: dict = {}  # `(movers, left) -> (Try, compound)`: every step taken, for the re-plans to reuse (`_seen`)

    def atomic() -> list:  # the parts a unit belongs to: neither a composite nor a glue-up
        return [k for k in cand if k not in composite and k not in groups]

    def owners() -> dict:
        return {u: k for k in atomic() for u in keys[k]}

    owner = owners()
    under: dict = {}  # each stander's supports, read once: `tie` runs for every part left at every step

    def standing():
        under.clear()
        ks = {k: keys[k] for k in atomic()}
        for s, t in _holds_up(_stands_on(node, ctx.g, ks), _screwed(ctx.g, ks, ctx.decl), _bottoms(node, ctx.g, ks)):
            under.setdefault(t, []).append(s)
        for k in composite:  # a composite stands under what stands under one of its parts, but its own
            mine = set(_atoms(composite, k))
            under[k] = sorted({s for m in mine for s in under.get(m, ()) if s not in mine})

    standing()
    freed: set = set()  # riders over their host's screws: steps of their own, after the host

    def alone(k, left) -> Try:
        return _seen(seen, ctx, cand[k], left, keys[k] - left if k in composite else keys[k],
                     k if k in composite else None)

    def step(k, left):
        if k in riders and k not in freed:
            return Try(False, frozenset(), f"{k} goes on with {riders[k]} (joint() alone)", (), final=False)
        if k in locks:  # a locked pair: only where no part of it comes off alone, and it goes together on the bench
            if any(keys[m] <= left for m in composite[k]):
                return Try(False, frozenset(), f"{k}: one of them is off already: no lock", ())
            for a in _atoms(composite, k):
                if not keys[a] <= left and alone(a, left).ok:
                    return Try(False, frozenset(), f"{k}: {a} comes off alone: no lock", (a,))
        r = alone(k, left)
        if not r.ok:
            raw[k] = r.blockers
        elif k in locks:
            bench = _bench_order(ctx, seen, k, left, cand, keys, vols, composite)
            if bench is None:
                return Try(False, r.gone, f"{k}: locked, and no order puts it together on the bench alone", ())
            benches[k] = bench
        blk = tuple(dict.fromkeys(owner[b] for b in r.blockers if b in owner and owner[b] != k))
        for b in blk:
            if not r.ok and riders.get(b) == k:
                freed.add(b)
        return replace(r, blockers=blk)

    def tie(k, remaining):
        if k.startswith(GLUE_UP):  # a glue-up only after every part alone
            return (True, math.inf, vols[k])
        support = any(s in remaining and s != k and (s not in riders or s in freed) for s in under.get(k, ()))
        return (support, -1.0 if k in composite else vols[k], 0.0)  # what stays together first: its pre-assembly

    start = ctx.cables | frozenset(u for k in last for u in S._keys(node, kids[k].part, ctx.decl))
    riders = _riders(node, ctx.g, keys, start)
    riders.update(_declared_riders(cand, riders))

    def plan():
        return plan_greedy(sorted(cand), step, tie, order, keys, start, before={k: (h,) for k, h in riders.items()})

    found = plan()
    if found.stuck is not None:  # no straight order: ways out in two legs too (lifted, then slid)
        ctx.compound = True
        freed.clear()
        again = plan()
        if again.stuck is None or len(again.stuck) < len(found.stuck):
            found = again
    if found.stuck is not None:
        for members in glue_ups(node.part, sorted(found.stuck)):
            name = GLUE_UP + " + ".join(members)
            groups[name] = members
            cand[name] = tuple(cand[m] for m in members)
            keys[name] = frozenset().union(*(keys[m] for m in members))
            vols[name] = sum(vols[m] for m in members)
        if groups:
            freed.clear()
            again = plan()
            if again.stuck is None or len(again.stuck) < len(found.stuck):
                found = again
    for _ in range(OPEN_ROUNDS):  # no order with each sub-assembly whole: open the ones that block, or join locks
        if found.stuck is None or found.broken is not None:
            break
        opens = _to_open(found.stuck, raw, keys, built, composite, opened, groups)
        pairs = _locks(found.stuck, raw, keys, vols, composite)  # by name: an opened one's are what remains of it
        if not opens and not pairs:
            break
        new = []
        for k in opens:
            members = []
            for c in built[k].children.values():
                if not bought(c.part):
                    continue
                name, ks = rel(node, c.part), S._keys(node, c.part, ctx.decl, named=False)
                if not ks or ks <= start:  # a cable or belt below it: fitted last already
                    continue
                if _is_last(c.part):
                    start |= ks
                    last.append(name)
                    continue
                cand[name], built[name], keys[name], vols[name] = c.part, c, ks, _volume(node, ks)
                members.append(name)
            opened[k] = members
            composite[k] = tuple(members)
            cand[k] = None
            keys[k] = frozenset().union(*(keys[m] for m in members))  # its own path's key is no unit
            new += members
        for a, b in pairs:
            name = f"{a}{TOGETHER}{b}"
            composite[name] = (a, b)
            locks.add(name)
            cand[name], keys[name], vols[name] = None, keys[a] | keys[b], vols[a] + vols[b]
        owner = owners()
        standing()
        if new:  # the opened parts' riders: joint() alone, or Assembly.ride
            riders.update(_riders(node, ctx.g, {k: keys[k] for k in atomic()}, start, only=new))
            riders.update(_declared_riders({k: cand[k] for k in new}, riders))
        freed.clear()
        found = plan()
    seconds = time.perf_counter() - started
    glued = {}  # each glue-up taken off: its lead part -> its members
    together = {}  # each step of an opened sub-assembly's rest or a locked pair: its lead part -> its note
    movers = []  # in the order taken off, a step of more than one part as the tuple of theirs
    for i, (k, r, comps) in enumerate(found.off):  # the riders that came with it (joint() alone); a glue-up's members
        comps = [c for c in comps if c not in groups and c not in composite]
        if k in groups:
            movers.append(cand[k])
            glued[groups[k][0]] = groups[k]
            k, comps = groups[k][0], [*groups[k][1:], *(c for c in comps if c not in groups[k])]
        elif k in composite:
            atoms = set(_atoms(composite, k))
            mine = [c for c in comps if c in atoms]
            lead = max(mine, key=lambda m: vols[m])  # the largest, the first by name of equals
            if len(mine) > 1:
                together[lead] = _together_note(composite, opened, k, mine, benches.get(k))
            movers.append(tuple(p for m in mine for p in (cand[m] if isinstance(cand[m], tuple) else (cand[m],)))
                          if len(mine) > 1 else cand[lead])
            k, comps = lead, [c for c in comps if c != lead]
        else:
            movers.append(cand[k])
        found.off[i] = (k, r, sorted({*comps, *(j for j in riders if j not in freed and j in keys and
                                                j not in composite and keys[j] <= r.gone)} - {k}))
    if found.stuck is not None:
        found.stuck = {k: v for k, v in found.stuck.items() if k not in groups and k not in composite}
    plan_ = _plan(node, decl, ctx, found, tuple(sorted(last)), seconds)
    if glued or together:
        plan_ = replace(plan_, steps=tuple(
            replace(st, notes=(*st.notes, f"{_made_up(node.part, glued[st.part])} first ({_bench(node, glued[st.part])}), "
                                          f"then fitted as one: no part of it comes off alone"))
            if st.part in glued else replace(st, notes=(*st.notes, together[st.part])) if st.part in together else st
            for st in plan_.steps))
    if opened:
        plan_ = replace(plan_, opened=_opened_words(plan_.steps, opened, composite))
    if found.broken is not None:
        i, part, previous, r = found.broken
        after = f" after {previous}" if previous is not None else " first"
        if part in riders and part not in freed:  # held by joint() alone: it has no step of its own to list
            fix = (f"fix: leave {part} out of order=: it goes on with {riders[part]} (joint() alone), in "
                   f"{riders[part]}'s step")
        else:
            # what blocks a part taken off must come off before it: it goes on after the part, so the part is listed
            # before it
            before = f"before {', '.join(r.blockers)}" if r.blockers else "earlier"
            fix = (f"fix: list {part} {before} in order= (it goes on before what blocks it), or leave it out of "
                   f"order= (build_order(self, order=[...]))")
        # numbered by order='s entries, not by build step: the parts order= leaves out take steps of their own
        return plan_, ("build-order-broken", f"{decl.label}: order= entry {i + 1}, {part}{after}: {r.why}; {fix}")
    if found.stuck is not None:
        return plan_, ("no-build-order", _stuck_text(node, decl, ctx, found, profile, sorted(opened)))
    verdict = S.verify(node, replace(ctx.decl, without=tuple(movers)), profile, fixes=False, tools=ctx.tools,
                       compound=ctx.compound, named=not opened, walks=ctx.walks)
    if not verdict.ok:
        return replace(plan_, verified=False), ("no-build-order", f"{decl.label}: the order found does not verify "
                                                f"({verdict.result.message}); fix: give build_order(self, order=[...])"
                                                f" the order the parts go on, or at= the positions they go on in")
    return replace(plan_, verified=True, seconds=time.perf_counter() - started), None


def _seen(seen: dict, ctx, part, left: frozenset, movers: frozenset, name) -> Try:
    """`try_off`, each `(movers, left)` stepped once for every plan of one build order: its re-plans (two-leg ways,
    glue-ups, opened sub-assemblies) repeat the steps the first took. A step that passed passes again (a two-leg way
    is tried only where no straight one is found); one that failed straight is stepped again once two-leg ways are
    tried (`ctx.compound`)."""
    hit = seen.get((movers, left))
    if hit is not None and (hit[0].ok or hit[1] >= ctx.compound):
        return hit[0]
    r = try_off(ctx, part, left, movers, name)
    seen[(movers, left)] = (r, ctx.compound)
    return r


def _atoms(composite: dict, k) -> list:
    """The parts (each a unit's owner) a composite stands for, its nested composites' too; a part itself alone."""
    if k not in composite:
        return [k]
    return [a for m in composite[k] for a in _atoms(composite, m)]


def _to_open(stuck: dict, raw: dict, keys: dict, built: dict, composite: dict, opened: dict, groups: dict) -> list:
    """The sub-assemblies a stuck order opens next: each stuck one, not opened yet, with two parts or more, a unit of
    which is in another stuck part's way. Its parts then go on in the parent's steps."""
    out = []
    for k in sorted(stuck):
        if k in composite or k in groups or k in opened or k not in built or built[k].part.kind != "assembly":
            continue
        if sum(bought(c.part) for c in built[k].children.values()) < 2:
            continue
        if any(o != k and set(raw.get(o, ())) & keys[k] for o in stuck):
            out.append(k)
    return out


def _locks(stuck: dict, raw: dict, keys: dict, vols: dict, composite: dict) -> list:
    """Pairs of stuck parts (or what remains of opened sub-assemblies, or locked pairs) each in the other's way, with
    no unit in common and not tried yet, smallest first (`LOCKS` of them): a piston and its rod, pinned together, go
    down the bore as one."""
    have = {keys[k] for k in composite}
    holders: dict = {}
    for k in stuck:
        for u in keys[k]:
            holders.setdefault(u, []).append(k)
    found = set()
    for a in sorted(stuck):
        for u in raw.get(a, ()):
            for b in holders.get(u, ()):
                if b == a or not keys[a].isdisjoint(keys[b]) or not set(raw.get(b, ())) & keys[a]:
                    continue
                if keys[a] | keys[b] in have:
                    continue
                found.add(tuple(sorted((a, b))))
    return sorted(found, key=lambda p: (vols[p[0]] + vols[p[1]], p))[:LOCKS]


def _together_note(composite: dict, opened: dict, k, mine: list, bench=None) -> str:
    """A step's note where what remains of an opened sub-assembly, or a locked pair, went on as one (`bench`: a
    locked pair's parts in the order they go together)."""
    if k in opened:
        return (f"the rest of {k} ({', '.join(mine)}): put together on the bench first, by {k}'s own build order, "
                f"then fitted as one")
    a, b = composite[k]
    return (f"{a} and {b} lock each other here (neither comes off alone): put together on the bench first "
            f"({', then '.join(bench or mine)}), then fitted as one")


def _bench_order(ctx, seen: dict, k, left: frozenset, cand: dict, keys: dict, vols: dict, composite: dict):
    """A locked pair's parts (those still on, with `left` off) in an order they go together alone, every other unit
    away (greedy disassembly, as the plan's, smallest off first), else None: no bench order, so no lock."""
    atoms = [a for a in _atoms(composite, k) if not keys[a] <= left]
    mine = frozenset().union(*(keys[a] - left for a in atoms))
    rest = frozenset(ctx.g.kids) - mine | left
    found = plan_greedy(sorted(atoms), lambda a, off: _seen(seen, ctx, cand[a], off, keys[a] - left, None),
                        lambda a, remaining: (vols[a],), (), {a: keys[a] - left for a in atoms}, rest)
    if found.stuck is not None:
        return None
    return [n for a, _, comps in reversed(found.off) for n in (a, *comps)]


def _opened_words(steps: tuple, opened: dict, composite: dict) -> tuple:
    """`Plan.opened`: each opened sub-assembly whose parts went on in more than one step, in words: the first of its
    parts fitted after a part not its own that went on after its first ("block opened: block.cap goes on after
    shaft"), else "block opened: in 2 steps" (its parts' steps one after another). One whose parts all went on in one
    step was opened for nothing: not said."""
    out = []
    for a in sorted(opened):
        mine = set(_atoms(composite, a))
        said, begun, other, count = None, False, None, 0
        for st in steps:
            ours = [n for n in (st.part, *st.companions) if n in mine]
            if ours:
                count += 1
                if said is None and begun and other is not None:
                    said = f"{a} opened: {ours[0]} goes on after {other}"
                begun = True
            elif begun:
                other = st.part
        if count > 1:
            out.append(said or f"{a} opened: in {count} steps")
    return tuple(out)


def _plan(node, decl, ctx, found: Greedy, last, seconds) -> Plan:
    notes, hows, joins = _notes(node), _hows(node), _joins(node)
    steps, fitted = [], []
    done = []  # (part, its units) of the steps fitted so far
    boxes = _Boxes(ctx)
    for k, r, comps in reversed(found.off):
        o = r.data
        words, joints, tools = _screws_text(node, k, o.screws if o is not None else ())
        way = "no body to sweep" if o is None or o.direction is None else S._local_way(node, tuple(-c for c in o.direction))
        pose = "as placed" if o is None or o.at is None else o.at.label
        at = () if o is None else tuple("as placed" if m is None else m.label for m in o.screws_at)
        off, travel = _off_way(node, o)
        u = None if off is None else o.direction  # the world way off
        ridden = [] if u is None else S.guides(node, ctx.g, r.gone, frozenset())
        rides = frozenset(gd.guide for gd in ridden)
        how = _how(ctx, k, r.gone, done, [(gd.mover, gd.guide, gd.kind) for gd in ridden], joins, hows.get(k, ""),
                   bool(joints))
        on = {u for d in done for u in d[1]}
        said = list(notes.get(k, ()))
        for kind in dict.fromkeys(gd.kind for gd in ridden if gd.guide in on and gd.kind in GUIDE_NOTES
                                  and S.capable(ctx.g.kids[gd.mover].part, GUIDE_RUNNER[gd.kind])):
            said.append(GUIDE_NOTES[kind])
        if o is not None and o.press is not None:  # GitHub #73: held pressed while it goes on, let back after
            p = o.press
            said.append(f"press {p.key} {p.mm:.1f}mm along {S._local_way(node, p.along)} into {p.spring} with a "
                        f"spring compressor first, and let it back once {k} is in")
        if o is not None and o.lift is not None:  # on: the second leg's way, then the first's back
            down = S._local_way(node, tuple(-c for c in o.lift[0]))
            two = f"in two moves: along {way}, then {o.lift[1]:.1f}mm along {down}"
            how = f"{how}, {two}" if how else two
        ups = _supports(ctx, r.gone, done, u)
        if u is not None:  # then the guide it slides along, and the parts it stands in the way of
            ups += tuple(k2 for k2, units, *_ in done if units & rides and k2 not in ups)
            ups += tuple(k2 for k2 in _in_the_way(boxes, r.gone, done, u) if k2 not in ups)
        ext = None if u is None else _extent(boxes, r.gone, u)
        by = () if u is None else _passes(boxes, r.gone, [d for d in done if not d[1] & rides], u, travel)
        steps.append(Step(k, pose, joints, tools, tuple(fitted), tuple(said), tuple(comps), way, words,
                          at, off, travel, ups, ext, by, how))
        fitted += [k, *comps]
        done.append((k, r.gone, u, o.travel if u is not None else 0.0))
    steps = _held(ctx, boxes, steps, done)
    if steps and weldment(node):  # the order to tack it: one unit from here up
        steps = [replace(st, how=st.how.replace("welded to", "tacked to")) for st in steps]
        steps[0] = replace(steps[0], notes=(*steps[0].notes, "a weldment: the order to tack its parts, each to those "
                                            "before it in a jig, then weld it out; it goes on as one unit above"))
    base = getattr(decl, "base", None)
    return Plan(node.part.path, tuple(steps), False, bool(getattr(decl, "default", False)), seconds, found.calls,
                tuple(last), base=None if base is None else base.name)


HELD = 1.0  # mm: a part resting on nothing fitted with its bottom this far over the lowest is held up while it waits


def _held(ctx, boxes, steps, done) -> list:
    """`steps` with a note on each that rests on nothing fitted (`supports` `()`, past the first) and is clear of the
    ground (its bottom over the lowest part's by `HELD`): the later step that joins it holds it up (a ridge board on
    its gable posts' tops, propped until the rafters are nailed to it), or nothing does."""
    up = S._turn((0.0, 0.0, 1.0), ctx.node.placement)
    lows = [(_span(b, up)[0] if (b := boxes(units)) is not None else None) for _, units, *_ in done]
    known = [x for x in lows if x is not None]
    if not known:
        return steps
    ground = min(known)
    out = list(steps)
    for i, st in enumerate(steps):
        if i == 0 or st.supports != () or st.direction is None or lows[i] is None or lows[i] - ground <= HELD:
            continue
        later = next((s2.part for s2 in steps[i + 1:] if s2.supports and st.part in s2.supports), None)
        said = (f"nothing fitted holds it up yet: hold or prop it until {later} is on (it joins it)"
                if later is not None else "nothing fitted under it or joined to it holds it up (no screw or joint is "
                "modelled for it): fix it in place, or prop it")
        out[i] = replace(st, notes=(*st.notes, said))
    return out


def _off_way(node, o) -> tuple:
    """X1: `(direction, travel)` of a step verified with `o` (an `_Off`, or None): the world way off turned into
    `node`'s axes, made a unit vector (rigid placements keep it one; rounding off) of plain floats (a sweep's way may
    be numpy's, which the check cache cannot store), and its sweep's length; `(None, 0.0)` with no body to sweep or
    already off."""
    if o is None or o.direction is None:
        return None, 0.0
    v = S._local(node, o.direction)
    n = math.sqrt(sum(c * c for c in v))
    return tuple(float(c / n) + 0.0 for c in v), float(o.travel)


def _supports(ctx, gone, done, way) -> tuple:
    """X1: the parts of the steps in `done` (`(part, units, way, travel)`, fitted before this one) that one of `gone`
    (this step's units: its part's and its companions') rests on as it leaves along the world `way`, in `ctx.g`, in
    fitting order: a screw either way (a clamp grid's empty holes not counted), a touch (a rod in its bore), a slide,
    a `joint()`, or a contact whose normal points into the mover along `way` (the part is behind it) or up (it stands
    on the part, as `_stands_on` reads up: the node's +z): a plate abutting it edge to edge is neither. `way` None (no
    body to sweep): every contact counts. The planning's own `_stands_on` has measured every overlapping pair already:
    the graph keeps each link."""
    g = ctx.g
    up = S._turn((0.0, 0.0, 1.0), ctx.node.placement)
    mine = [u for u in gone if u in g.kids]
    out = []
    for k, units, *_ in done:
        for b in units:
            if b in gone or b not in g.kids:
                continue
            if any(_rests(g, a, b, ctx.decl, way, up) for a in mine):
                out.append(k)
                break
    return tuple(out)


def _rests(g, a, b, decl, way, up) -> bool:
    """Whether unit `a` (the mover's) rests on unit `b` leaving along `way`, `up` the node's +z (`_supports`)."""
    link = g.link(a, b)
    if (touch_of(g, a, b) or link.jointed or slides_of(g, a, b) or g.joined(a, b) or relation_joins(g, a, b)
            or any(not S._empty(s, decl) for s in link.screws)):
        return True
    for c in link.contacts:  # the normal is out of c.a into c.b: into the mover when b is c.a
        into = c.normal if c.b == a else tuple(-x for x in c.normal)
        if way is None or S._dot(into, way) > S.UP or S._dot(into, up) > S.UP:
            return True
    return False


class _Boxes:
    """X1: each unit's world bounding box, `(lo, hi)` corners as plain floats, read once (None: no solid)."""

    def __init__(self, ctx):
        self.kids, self._got = ctx.flat.children, {}

    def __call__(self, units) -> tuple | None:
        lo, hi = None, None
        for k in units:
            if k not in self._got:
                self._got[k] = self._read(k)
            one = self._got[k]
            if one is None:
                continue
            lo = one[0] if lo is None else tuple(min(x, y) for x, y in zip(lo, one[0]))
            hi = one[1] if hi is None else tuple(max(x, y) for x, y in zip(hi, one[1]))
        return None if lo is None else (lo, hi)

    def _read(self, k):
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib

        u = self.kids.get(k)
        if u is None or not u.solids():
            return None
        box = Bnd_Box()
        BRepBndLib.Add_s(u.shape, box, False)
        if box.IsVoid():
            return None
        a, b = box.CornerMin(), box.CornerMax()
        return (float(a.X()), float(a.Y()), float(a.Z())), (float(b.X()), float(b.Y()), float(b.Z()))


def _span(box, way) -> tuple:
    """`box`'s `(least, most)` along the unit vector `way` (its corners projected)."""
    (a, b) = box
    ends = [sum(c * w for c, w in zip((x, y, z), way)) for x in (a[0], b[0]) for y in (a[1], b[1])
            for z in (a[2], b[2])]
    return min(ends), max(ends)


def _extent(boxes, gone, way) -> float:
    """X1: the size (mm) of the units `gone` along the world `way`: their bounding box's width that way."""
    box = boxes(gone)
    if box is None:
        return 0.0
    lo, hi = _span(box, way)
    return float(hi - lo)


PASS_SLACK = 0.01  # mm: boxes that only touch (a part on what it stands on) are not passed through
PASS_COVER = 0.5  # of a part's outline across the way off: the share a mover's outline must cover to pass over it


def _in_the_way(boxes, gone, done, way) -> tuple:
    """X1: the steps in `done` going the same world `way` whose box, swept their own travel that way, meets the box of
    `gone` (by more than `PASS_SLACK` every way): this part stands in their way (it came off before them), so an
    exploded view keeps it ahead of them, a support it rides (`Step.supports`): a bearing block at the end of a screw
    stays beyond the nut that slides off along it, a carriage beyond the one behind it on its rail."""
    mine = boxes(gone)
    if mine is None:
        return ()
    out = []
    for k, units, w, t in done:
        if w is None or S._dot(w, way) < S.PARALLEL:
            continue
        theirs = boxes(units - gone)
        if theirs is None:
            continue
        lo = tuple(min(a, a + t * c) for a, c in zip(theirs[0], w))
        hi = tuple(max(b, b + t * c) for b, c in zip(theirs[1], w))
        if all(min(h, mh) - max(l_, ml) > PASS_SLACK for l_, h, ml, mh in zip(lo, hi, mine[0], mine[1])):
            out.append(k)
    return tuple(out)


def _covers(mine, theirs, across) -> bool:
    """Whether box `mine` covers at least `PASS_COVER` of box `theirs` seen along the way off (axes `across`)."""
    whole, shared = 1.0, 1.0
    for i in across:
        whole *= max(theirs[1][i] - theirs[0][i], PASS_SLACK)
        shared *= max(min(mine[1][i], theirs[1][i]) - max(mine[0][i], theirs[0][i]), 0.0)
    return shared >= PASS_COVER * whole


def _passes(boxes, gone, done, way, travel) -> tuple:
    """X1: `(part, clear)` for each step in `done` whose units' box the box of `gone` meets when swept `travel` along
    the world `way` (overlapping by more than `PASS_SLACK` every way) and covers across `way` (its outline over at
    least `PASS_COVER` of that box's, on the two axes least along `way`), `clear` the distance along `way` that takes
    the mover's box past that box as placed (mm): a cover over a board, both on the base, passes the board; a lead
    screw down the middle of its bed's box does not pass the bed (it covers little of it: it slides out along the
    bed's channel, not through it). `done`
    leaves out the guide the part slides along (`_plan`): a carriage is shown moved along its rail by its own length
    and a gap (`explode.shown`), not slid past the rail's end."""
    mine = boxes(gone)
    if mine is None:
        return ()
    lo = tuple(min(a, a + travel * w) for a, w in zip(mine[0], way))
    hi = tuple(max(b, b + travel * w) for b, w in zip(mine[1], way))
    start = _span(mine, way)[0]
    across = sorted(range(3), key=lambda i: abs(way[i]))[:2]
    out = []
    for k, units, *_ in done:
        theirs = boxes(units - gone)
        if theirs is None:
            continue
        if (all(min(h, th) - max(l_, tl) > PASS_SLACK for l_, h, tl, th in zip(lo, hi, theirs[0], theirs[1]))
                and _covers(mine, theirs, across)):
            out.append((k, float(_span(theirs, way)[1] - start)))
    return tuple(out)


def _stuck_text(node, decl, ctx, found: Greedy, profile, opened=()) -> str:
    """`no-build-order`'s words: each part no order frees and what blocks it, with a proposal where `states.propose`
    finds one, and `at=` where every failure is a tool blocked as placed."""
    left = frozenset(ctx.cables)
    for _, r, _ in found.off:
        left |= r.gone
    whys = [r.why for r in found.stuck.values()]
    said = "; ".join(whys)
    off = ", ".join(k for k, _, _ in found.off) or "none"
    fix = ""
    try:
        offer = S.propose(node, ctx.decl, profile, left)
    except Exception:  # builtin-ok: a proposal is a courtesy; the failure stands without it
        offer = None
    if offer:
        fix = f"; a state that frees them: {offer}"
    elif ctx.decl.at is None and all("blocked by" in w and "no straight way" not in w for w in whys):
        fix = ("; fix: build_order(self, at=...) the positions the parts go on in (reach's at=, any_of([...])), so a "
               "tool reaches past what moves")
    else:
        fix = "; fix: open a straight way out for one of them, or move what blocks it"
    seals = sorted(k for k in found.stuck if k in node.children and S.has(node.children[k].part, "seal"))
    if seals:  # an O-ring squeezed in its groove: it goes on with its grooved part
        fix += (f"; a seal ({', '.join(seals)}) goes on with the part whose groove holds it: ride it on that part in "
                f"build() (self.ride(self.{seals[0]}, on=self.piston))")
    tried = f" (with {', '.join(opened)} opened)" if opened else ""
    return (f"{decl.label}: no order frees {', '.join(sorted(found.stuck))}{tried} (taken off first: {off}): "
            f"{said}{fix}; checked: {S.LIMITS}")


def _text(decl, plan: Plan) -> str:
    head = (f"{decl.label}: {len(plan.steps)} step{'s' if len(plan.steps) != 1 else ''}, the order verified "
            f"({S.LIMITS})")
    if plan.default:
        head += "; default: no build_order declared"
    lines = [head]
    lines += [f"    {o}" for o in plan.opened]
    for i, s in enumerate(plan.steps, 1):
        bits = [s.words, f"along {s.way}" if s.way != "no body to sweep" else s.way]
        if s.how:
            bits.insert(0, s.how)
        if s.pose != "as placed":
            bits.append(f"at {s.pose}")
        if s.screws_at and s.screws_at != (s.pose,):  # not all where it goes on: where each screw is driven
            bits.append(f"its screws driven at {' and '.join(s.screws_at)}")
        bits.append(f"fitted: {', '.join(s.fitted) or 'none'}")
        if s.companions:
            bits.append(f"with {', '.join(s.companions)}")
        lines.append(f"{i:>2}  {s.part}  ({'; '.join(bits)}) — verified")
        lines += [f"    note: {n}" for n in s.notes]
    if plan.last:
        lines.append(f"    then fitted last (cables, belts): {', '.join(plan.last)}")
    return "\n".join(lines)


def measure_build_order(node, decl, profile, declared=None) -> CheckResult:
    """`decl`'s (a `BuildOrder`) check: passes with the verified order in words (and as data in `measured`), else
    `no-build-order` or `build-order-broken`."""
    plan, failure = plan_order(node, decl, profile, declared)
    if failure is not None:
        code, message = failure
        return _result(node, decl, FAIL, message, code=code)
    return _result(node, decl, PASS, _text(decl, plan), _plain_plan(plan))


__all__ = ["DEFERRED_TEXT", "Greedy", "Plan", "Step", "Try", "default_at", "measure_build_order", "orders_of",
           "plan_greedy", "plan_order", "try_off"]


def run_build_order(node, decl, call) -> CheckResult:
    """`build_order`'s measurer (`aicad.checks.Measured`)."""
    return measure_build_order(node, decl, call.profile, call.declared)
