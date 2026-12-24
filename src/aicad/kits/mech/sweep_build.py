"""The one `turns` builder (engine spec §2.2, E1 plan's amendment (c)): a motion kind's `RigidSweep` made from the
`aicad.mechanism` protocol alone, never from the motion's class.

    sweep = build(assembly, (kind, *followers), steps=None, over=None, also=None, allow=(), name=None, source=src)

- **Steps.** The kind's one coordinate from `stretch(over)`'s first value to its second, `steps` samples (its
  `default_steps`; both ends), each the kind's own `moves`; `between(t)` the same between them, for the kernel's
  bisection.
- **Pairs**, in the kind's `sections` order (the order names the first failure):
  - `links`: each of the kind's `groups()` (a linkage's links, its ground among them) against every later one;
  - `moving_still`: every unit of its coordinate's bodies against every still unit (`sweep_units`, but the bodies', the
    followers', the groups', the `rides()` and the re-solved belts), a switch's actuator's set apart as `pressed`
    when the kind `presses` (W3);
  - `also`: `also=`'s pairs, each holding a moving part;
  - `chained`: the kind's own extra pairs (a slide's drag-chain loops);
  - `belts` (every kind places it: W2 §2.4): each held body a moving holder carries (a belt on a turning sprocket,
    a cable, a `SpringBetween` member: `_moving_belts`), re-solved at each pose and swept against all but what it
    sits on (`_belt_pairs`) and what the kind touches by design (a held body listed as a pin's bolt);
  - `followers`: each follower's units against the still, ridden and moving units;
  never a `touching()` pair. `bearing()` pairs are swept, their indices `bears`.
- **The bound** from the bodies' `rates()`: a `plane` (a linkage's) gives `planar` (each body's turn in rad and its
  frame's shift over the stretch); a turn `about` an axis (a swing's) gives `swing`; else the most any body shifts,
  `stroke`, every motion a translation affine in t (`straight`).
- **Fields**: the kind's `terms()` (fix, apart_fix, the slide it moves along), its belts, `named` (its own axis,
  `also=`'s parts when the kind `names_also`, `allow=`'s) and `allow`.

Gear meshes, planetaries and a belt train's sign deferral stay kind-owned sweeps (amendment (d)); a list of slides is
the grid's (`checks._grid_turns`).

**A mixed list** (amendment (e): `turns_ok(self, [lower, upper])`, any mix of slides, swings and linkages, nested or
not) is `mixed`'s: one `Swept`, each pair along every coordinate that moves its two units apart (`Mech.where`: a
different body of that coordinate's motion, or one moved and one not), but those whose motion has it touch by design
(a carriage and its rail, a pin's bolt and its link: on lines of those, never along them), continuously as one kind's
own sweep is, on lines of the pair's other coordinates at `MIX_LINES` intervals of each (both ends) and where each is
built (`Mech.lines`), the rest where they are built. A step's label names every coordinate's value.

**A tied family** (W2 spec §2.3, `mech.tie`): any motion of it named, alone or in a list (`tied`), sweeps the whole
family, each family closed and ordered root first (`_canonical`), so `turns_ok(self, intake)` is `turns_ok(self,
cycle)`. One free coordinate is one line (`_along`, as `carried`'s, the riders of any of its kinds carried, a
follower of its swing given with it solved on it at each step): every pair any kind of
the family moves apart, but those a kind of it touches by design, swept continuously, each body bound at its kind's
rate times its composed tie ratio (`_family_bound`): `planar` when every body turns in one plane (the engine's crank and
both cams), else `RigidSweep.turning`, each body about its own axis (a cam square to the crank, a slide tied to a
turn). Several free coordinates are `mixed`'s lines, each moving its whole family. A unit two kinds of one family move
is refused (`_one_mover`). The pass names the ties once (`RigidSweep.tied`, `Mech.ties_text`)."""
import math

from aicad import flexible
from aicad.checks import Composed, Planar, RigidSweep, Swept, short_name
from aicad.core.graph import bad_check_args as _bad
from aicad.kits.mech.checks import (
    _allowed_parts, _also, _as_axes, _belt_pairs, _moving_belts, _named, _set_apart, _steps, _together)
from aicad.mechanism.moving import leaf_parts, own_axis, sweep_units
from aicad.core.vec import dot
from aicad.kits.mech.tie_state import peeking, read, root
from aicad.mechanism import Mech

MIX_LINES = 4  # a mixed list's lines: each other coordinate of a pair at 4 intervals of its range and where it is built


def build(assembly, kinds, *, steps=None, over=None, also=None, allow=(), name=None, source=None) -> RigidSweep:
    """`kinds[0]`'s sweep of `assembly` (its others: the followers it carries), as the module docstring says."""
    first, followers = kinds[0], tuple(kinds[1:])
    if followers and "followers" not in first.sections:  # they would be left out of still and never swept
        raise _bad(f"turns: {type(first).__name__} takes no followers", source)
    first.check_parts(assembly, followers, source)
    p0, p1 = first.stretch(over, source)
    [coordinate] = first.coordinates()
    n = coordinate.default_steps if steps is None else _steps(steps, source)
    sections = first.sections
    bodies = tuple(b for b in first.bodies() if b.coordinate is not None)
    moving = tuple(u for b in bodies for u in b.units)
    lifted = tuple(u for k in followers for b in k.bodies() for u in b.units)
    declared = tuple(p for k in kinds for p in k.declared())
    extra = _also(also, assembly, source, {*declared, *leaf_parts(declared), *moving, *lifted})
    rides = tuple(u for k in kinds for u in k.rides())
    groups = first.groups()
    touching = {(id(a), id(b)) for k in kinds for a, b in k.touching()}
    touching |= {(b, a) for a, b in touching}
    if "belts" not in sections:  # a kind whose held bodies' pairs would be left out, with the clashes they guard
        raise _bad(f"turns: {type(first).__name__}'s sweep sections place no 'belts' (its held bodies' pairs)", source)
    belts = _moving_belts(assembly, declared)
    skip = {id(u) for u in (*leaf_parts(declared), *moving, *lifted, *rides, *(u for g in groups for u in g))}
    still = tuple(u for u in sweep_units(assembly) if id(u) not in skip and u not in belts)

    def apart(pairs) -> list:
        return [(a, b) for a, b in pairs if (id(a), id(b)) not in touching]

    pairs, pressed = [], ()
    for section in sections:
        if section == "links":  # a held body carried with a link (a pin's bolt) is swept re-solved, in `belts`
            pairs += apart((a, b) for i, ga in enumerate(groups) for gb in groups[i + 1:] for a in ga for b in gb
                           if a not in belts and b not in belts)
        elif section == "moving_still":
            ms = tuple(apart((m, s) for m in moving for s in still))
            if first.presses:
                ms, pressed = _set_apart(ms)
            pairs += ms
        elif section == "also":
            pairs += extra
        elif section == "chained":
            pairs += first.chained()
        elif section == "belts":
            pairs += apart(_belt_pairs(assembly, belts, kind_rides(kinds)))
        elif section == "followers":
            pairs += [(m, s) for k in followers for b in k.bodies() for m in b.units
                      for s in (*still, *rides, *moving) if (id(m), id(s)) not in touching]
        else:  # a misspelt section would drop its pairs, and the clashes they guard, without a word
            raise _bad(f"turns: unknown sweep section {section!r} of {type(first).__name__}", source)
    if not pairs and not pressed:
        raise _bad(first.empty, source)
    bearing = {(id(a), id(b)) for a, b in first.bearing()}
    named = own_axis(assembly, first.motion) + (_named(extra) if first.names_also else ()) + _allowed_parts(allow)
    return RigidSweep(**stroke(first, bodies, p0, p1, n), pairs=tuple(pairs), source=source, belts=belts,
                      followers=tuple(k.motion for k in followers), named=named, pressed=pressed, allow=allow,
                      bears=tuple(i for i, (a, b) in enumerate(pairs) if (id(a), id(b)) in bearing),
                      name=name if name is not None else f"turns({coordinate.name})", **first.terms())


def kind_rides(kinds) -> tuple:
    """Each kind's `(moved, ridden)` for `_belt_pairs`: the units it moves (its bodies' and what it declares) and its
    `rides()`, kept per kind (a ride is never swept against its own kind's moving parts, and only those)."""
    return tuple(((*(u for b in k.bodies() for u in b.units), *k.declared()), k.rides()) for k in kinds)


def stroke(kind, bodies, p0: float, p1: float, n: int) -> dict:
    """The steps, `between`, `ts` and bound of `kind` from coordinate value `p0` to `p1` in `n` steps: the kernel's
    continuous sweep. The bound is the bodies' `rates()` over the stretch (the module docstring)."""

    def at(t: float):
        moved = kind.moves((p0 + t * (p1 - p0),))
        return moved.label, moved.moves

    ts = tuple(k / n for k in range(n + 1))
    span = p1 - p0
    rates = [r for b, r in zip(kind.bodies(), kind.rates()) if b.coordinate is not None]  # paired as `bodies`
    [c] = kind.coordinates()
    out = {"steps": tuple(at(t) for t in ts), "between": at, "ts": ts, "rest_t": rest_t(c.at, p0, p1)}
    plane = next((r.plane for r in rates if r.plane is not None), None)
    about = next((r.about for r in rates if r.about is not None), None)
    if plane is not None:
        bound = tuple((b.units, math.radians(r.turn * span), r.shift * span) for b, r in zip(bodies, rates))
        return {**out, "stroke": 1.0, "planar": (*plane, bound)}
    if about is not None:
        return {**out, "stroke": 0.0, "swing": (about, max(r.turn for r in rates) * span,
                                                tuple(u for b in bodies for u in b.units))}
    return {**out, "stroke": max(abs(r.shift * span) for r in rates), "straight": True}


def rest_t(at: float, p0: float, p1: float) -> float | None:
    """The t in [0, 1] of the built coordinate `at` on a sweep from `p0` to `p1` (`RigidSweep.rest_t`, the pose check
    levels' fast form reads besides the ends), None when it lies off the sweep."""
    if p1 == p0:
        return None
    t = (at - p0) / (p1 - p0)
    return round(t, 12) if -1e-9 <= t <= 1 + 1e-9 else None


def linkage_sweep(assembly, linkage, pairs, lo: float, hi: float, steps, source, name: str, bears=()) -> RigidSweep:
    """`pairs` kept apart as `linkage` moves from drive `lo` to `hi` (deg, within its range), continuous: `steps`
    samples (default `LINKAGE_STEPS`), the kernel bisecting between them by each link's rate (`Linkage.rates`, read
    over the whole range, scaled to this stretch of it: `stroke`). `bears`: the indices of pairs that touch at a range
    end (`RigidSweep.bears`). `mech.catches_ok` sweeps a catch's pairs clear of where it seats with it."""
    kind = linkage.kinematics()
    [coordinate] = kind.coordinates()
    n = coordinate.default_steps if steps is None else _steps(steps, source)
    bodies = tuple(b for b in kind.bodies() if b.coordinate is not None)
    return RigidSweep(**stroke(kind, bodies, lo, hi, n), pairs=tuple(pairs), source=source,
                      named=own_axis(assembly, linkage), bears=bears, name=name, **kind.terms())


def is_tied(kinds) -> bool:
    """Whether any of `kinds` follows a tie or drives one (`mech.tie`): its sweep is then its whole family's (`tied`)."""
    return any(k.tie is not None or k.ties for k in kinds)


def _canonical(kinds) -> tuple:
    """`kinds` closed over their ties (`Mech`), each family as its root, then every motion tied down from it in its
    ties' order, the families in the order their first member is given: a family named by any of its members, or by
    all of them in any order, is one sweep (`turns_ok(self, intake)` is `turns_ok(self, cycle)`)."""
    closed = Mech(None, kinds).kinds
    by = {id(k.motion): k for k in closed}
    out, seen = [], set()

    def down(k) -> None:
        if id(k.motion) in seen:
            return
        seen.add(id(k.motion))
        out.append(k)
        for t in k.ties:
            down(by[id(t.driven)])

    for k in closed:
        top = k
        while top.tie is not None:
            top = by[id(top.tie.driver)]
        down(top)
    return tuple(out)


def tied(assembly, kinds, *, steps=None, over=None, also=None, allow=None, name=None, source=None):
    """`turns_ok` of motions tied together (W2 spec §2.3; any named, alone or in a list): their families closed and
    ordered (`_canonical`). One free coordinate is one continuous line moving every kind of the family, each body at
    its own rate times its composed tie ratio, with the riders of any of its kinds carried and its swings' followers
    solved on them (`_along`); several are `mixed`'s lines, each along a free coordinate moving its whole family. Its
    range is the free coordinate's whole range."""
    if over is not None:
        raise _bad("turns over: a tied family sweeps its free coordinate's whole range (its root's range=); give "
                   "the root a shorter range, mech.turns_ok(self, motion)", source)
    if allow is not None:
        raise _bad("turns allow= is for a box of untied slides (a cutter entering a spoilboard as the axes move), "
                   "not a tied family", source)
    followers = tuple(k for k in kinds if k.word == "follower")
    kinds = _canonical(tuple(k for k in kinds if k.word != "follower"))
    loose = next((k for k in kinds if not k.coordinates()), None)
    if loose is not None:
        raise _bad(f"turns: a {loose.word} has no coordinate of its own to be tied by: a tied family takes slides, "
                   f"swings, linkages and cam drives (and the followers of its swings)", source)
    mech = Mech(assembly, kinds, source=source)
    for f in followers:
        if not any(k.word == "swing" and k.motion.part is f.motion.rides_on for k in mech.kinds):
            raise _bad(f"turns: the follower {short_name(f.motion.part)} rides on {short_name(f.motion.rides_on)}, "
                       f"which no swing of this tied family turns: give it with the swing it rides on", source)
    if len(mech.coordinates) == 1:
        family = mech.kinds
        riders = _riders(assembly, family) if any(k.word in ("swing", "linkage") for k in family) else ()
        return _along(assembly, family, riders, followers, steps=steps, also=also, name=name, source=source)
    if followers:  # a follower is solved at each step of one line on its swing; a mixed sweep's lines are several
        raise _bad(f"turns: the follower {short_name(followers[0].motion.part)} rides on a swing of a tied family "
                   f"swept with another free coordinate: a follower is solved on its swing along one line only; "
                   f"sweep its family alone, mech.turns_ok(self, [swing, follower])", source)
    return mixed(assembly, kinds, steps=steps, also=also, name=name, source=source)


def _tied(motion) -> bool:
    """Whether `motion` follows a tie or drives one (`mech.tie`)."""
    return motion.tie is not None or bool(motion.ties)


def _family_steps(mech, f: int) -> int:
    """The samples along free coordinate `f`: the most any kind of its family takes over its own (a crank's 24 and a
    cam's 24; one kind: its own)."""
    return max(mech.kinds[i].coordinates()[0].default_steps for i in mech.family(f))


def _one_mover(mech, family, source) -> None:
    """Refuse a family two of whose kinds move one unit (a motion riding on a body of another it is tied to, two
    drives turning one shaft): its points' speed is then two turns composed about a moving axis, which no body's
    rate here bounds."""
    if len(family) < 2:
        return
    for u, got in mech.where.values():
        by = [i for i in family if got[i] is not None]
        if len(by) > 1:
            a, b = (mech.kinds[i].coordinates()[0].name for i in by[:2])
            raise _bad(f"turns: {short_name(u)} is moved both by {a} and by {b}, which are tied together: a part one "
                       f"motion of a tied family carries and another moves is not swept yet (tie motions that ride on "
                       f"no body of each other)", source)


def mixed(assembly, kinds, *, steps=None, also=None, name=None, source=None) -> Swept:
    """`turns_ok(self, [motion, ...])` of slides, swings, linkages and cam drives together (the module docstring):
    `steps` the samples along each line (default each coordinate's own), `also=` pairs swept along every coordinate
    that moves them apart. Slides along one line moving one part are one axis (`checks._as_axes`), as in a list of
    slides; a tied slide is never one axis with another (each is its family's), and is refused along one line with an
    untied slide moving its part. Tied motions (W2): each free coordinate moves its whole family (`Mech.family`), a
    pair moved apart along it when any kind of the family moves its two units apart, touching where any kind of the
    family says so."""
    slides = [k.motion for k in kinds if k.word == "slide"]
    for s_ in slides:
        other = next((o for o in slides if o is not s_ and _together(o, s_) and root(o)[0] is not root(s_)[0]),
                     None) if _tied(s_) else None
        if other is not None:  # one axis is one coordinate: a tied slide is moved by its family's
            raise _bad(f"turns: {short_name(s_.part)}'s slide is tied (mech.tie) and moves its part along one line "
                       f"with {short_name(other.part)}'s, which is not of its family: one part moved by two "
                       f"coordinates; tie the other to it too (mech.tie(other, to=slide)), or give one of them",
                       source)
    free = [k for k in kinds if k.word == "slide" and not _tied(k.motion)]
    axes = [a.kinematics() for a in _as_axes([k.motion for k in free])]
    first = free[0] if free else None
    kinds = tuple(x for k in kinds if k.word != "slide" or _tied(k.motion) or k is first
                  for x in (axes if k is first else (k,)))
    for k in kinds:
        k.check_parts(assembly, (), source)
    mech = Mech(assembly, kinds, source=source)
    fams = [mech.family(f) for f in range(len(mech.coordinates))]  # untied: kind f alone, the coordinate's own
    for fam in fams:
        _one_mover(mech, fam, source)
    none = (None,) * len(mech.kinds)

    def on(u) -> tuple:
        return mech.where[id(u)][1] if id(u) in mech.where else none

    def rel(a, b) -> frozenset:
        apart = {i for i, (x, y) in enumerate(zip(on(a), on(b))) if x != y}
        return frozenset(f for f, fam in enumerate(fams) if apart.intersection(fam))

    declared = tuple(p for k in mech.kinds for p in k.declared())
    belts = _moving_belts(assembly, declared)
    touching = [{p for i in fam for a, b in mech.kinds[i].touching() for p in ((id(a), id(b)), (id(b), id(a)))}
                for fam in fams]
    # each coordinate's: forgiven on its own lines only
    bearing = [{(id(a), id(b)) for i in fam for a, b in mech.kinds[i].bearing()} for fam in fams]
    classes: dict = {}

    def add(key, pair) -> None:
        got = classes.setdefault(key, [])
        if not any(pair == p or pair[::-1] == p for p in got):
            got.append(pair)

    units = tuple(u for u in sweep_units(assembly) if u not in belts)
    for j, a in enumerate(units):
        for b in units[j + 1:]:
            r = rel(a, b)
            riding = frozenset(f for f in r if (id(a), id(b)) in touching[f])
            if r and riding != r:
                first = a if on(a) != none else b
                add((r, riding), (first, b if first is a else a))
    moving = [u for u, got in mech.where.values() if got != none]
    extra = _also(also, assembly, source, {*declared, *leaf_parts(declared), *moving})
    for a, b in extra:
        if not rel(a, b):
            raise _bad(f"turns also: {short_name(a)} and {short_name(b)} move together with these motions, so the "
                       f"sweep would never move them apart", source)
        add((rel(a, b), frozenset()), (a, b))
    for belt, c in _belt_pairs(assembly, belts, kind_rides(mech.kinds)):
        if all((id(belt), id(c)) in t for t in touching):  # touching by design along every coordinate (a pin's bolt)
            continue
        held = leaf_parts(flexible.holders(belt))
        r = frozenset(f for f, fam in enumerate(fams)
                      if any(on(c)[i] is not None or any(on(h)[i] is not None for h in held) for i in fam))
        if r:
            add((r, frozenset()), (belt, c))
    if not classes:
        raise _bad("turns: nothing to sweep: no two children move apart with these motions", source)
    label = name if name is not None else f"turns({', '.join(c.name for c in mech.coordinates)})"
    named = tuple(dict.fromkeys(p for k in mech.kinds for p in own_axis(assembly, k.motion))) + _named(extra)
    sweeps, what = [], []
    for r, riding in sorted(classes, key=lambda key: (sorted(key[0]), sorted(key[1]))):
        pairs, pressed = _set_apart(tuple(classes[(r, riding)]))
        here = tuple(b for b in belts if any(b in p for p in (*pairs, *pressed)))
        for f in sorted(r - riding):
            c = mech.coordinates[f]
            n = _family_steps(mech, f) if steps is None else _steps(steps, source)
            for fixed in mech.lines(f, MIX_LINES, r):
                sweeps.append(_line(mech, f, fixed, n, pairs, pressed, here, bearing[f], named, label, source))
                held = [mech.kinds[mech.root_of(j)].label((fixed[j],)) for j in sorted(r) if j != f]
                what.append(f"along {c.name}" + (f" with {', '.join(held)}" if held else ""))
    ties = f"; {mech.ties_text()}" if mech.tied else ""
    lead = (f"clear: each pair proved clear continuously along each coordinate that moves it, on lines of its other "
            f"coordinates at both ends, every 1/{MIX_LINES} of the range and where built; between those lines the "
            f"others are sampled, not proved ({len(sweeps)} lines{ties}) | ")
    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source, named=named, name=label).with_lead(lead)


def _riders(assembly, family) -> tuple:
    """The other slides, swings and linkages `assembly` keeps (in its attributes, and lists of them) that ride on the
    bodies of `family` (a kind and the kinds tied to it, the first the root: a rider of any of them), however deep
    (`Mech.parents`: the lamp's upper arm grounded on the lower's elbow block, the head's tilt on the upper's bracket),
    but those whose units it or an outer rider moves already (`carried=`: the head's tilt, which the upper arm
    carries). Only the riders it takes are marked read (`tie_state.peeking`); a swing of range=None tied to nothing is
    passed over, refused where it is used."""
    mine = {id(k.motion) for k in family}
    found = {}
    with peeking():  # an unrelated motion read here stays free to be tied (`tie_state.read`): only a rider is read
        for value in vars(assembly).values():
            for m in value if isinstance(value, (list, tuple)) else (value,):
                if not (hasattr(m, "kinematics") and callable(m.kinematics)) or (hasattr(m, "lo") and m.lo is None):
                    continue  # not a motion, or a swing of range=None tied to nothing (refused where it is used)
                k = m.kinematics()
                if k is not None and k.word in ("slide", "swing", "linkage") and id(k.motion) not in mine:
                    found.setdefault(id(m), k)
        if not found:
            return ()
        mech = Mech(assembly, (*family, *found.values()))
    inner = {i for i, k in enumerate(mech.kinds) if id(k.motion) in mine}

    def moved(k) -> set:
        return {id(u) for b in k.bodies() if b.coordinate is not None for u in b.units}

    own, out = set().union(*(moved(k) for k in family)), []
    for i in sorted((i for i in range(len(mech.kinds)) if i not in inner), key=lambda i: (mech.depth(i), i)):
        up = mech.parents[i]  # the outer riders first
        while up is not None and up[0] not in inner:
            up = mech.parents[up[0]]
        if up is not None and not moved(mech.kinds[i]) <= own:  # a rider another carries already adds nothing
            out.append(mech.kinds[i])
            own |= moved(mech.kinds[i])
    for k in out:  # swept with the family: a tie made after this is refused
        read(k.motion)
    return tuple(out)


def carried(assembly, kind, *, steps=None, also=None, name=None, source=None) -> RigidSweep | None:
    """`turns_ok(self, linkage)` (or a swing) alone when other motions ride on its bodies (`_riders`; FINDINGS item
    2 of the lamp after-probe: swept alone, the lower arm left the upper arm and its spring where built, a false
    clash): one line along its coordinate, every rider carried with its carrier at its own built coordinate
    (`Mech.moves`), each pair the swept motion moves apart, as `mixed` sweeps it along that coordinate (`_along`).
    None when nothing rides on it (its own `build` sweep)."""
    riders = _riders(assembly, (kind,))
    if not riders:
        return None
    return _along(assembly, (kind,), riders, steps=steps, also=also, name=name, source=source)


def _along(assembly, family, riders, followers=(), *, steps=None, also=None, name=None, source=None) -> RigidSweep:
    """One line along the free coordinate of `family` (a kind alone, or a root and every kind tied down from it, the
    root first), the `riders` carried at their own built coordinates: its links' pairs (each body of each kind of the
    family) and its moving and still ones among them, every pair a kind of the family moves apart but those it touches
    by design, as `mixed` sweeps it along that coordinate. Its whole range, as `build`'s (a swing's or a linkage's
    `check_args` refuses `over=`); an `also=` pair it never moves apart refused, as `mixed` refuses it. The held
    bodies a moving holder carries (belts, cables, `SpringBetween` members: `_moving_belts`) are re-solved at each pose
    and swept against all but what they sit on, as `build`'s. `followers`: the followers of the family's swings, each
    solved at each step on the part it rides on (`RigidSweep.followers`) and swept against every other unit but that
    part, as `build`'s `followers`."""
    kinds = (*family, *riders)
    for k in kinds:
        k.check_parts(assembly, (), source)
    for f in followers:
        [swing] = (k for k in family if k.word == "swing" and k.motion.part is f.motion.rides_on)
        swing.check_parts(assembly, (f,), source)
    lifted = tuple(u for f in followers for b in f.bodies() for u in b.units)
    mech = Mech(assembly, kinds, source=source)
    fam = mech.family(0)
    _one_mover(mech, fam, source)
    none = (None,) * len(mech.kinds)

    def on(u) -> tuple:
        return mech.where[id(u)][1] if id(u) in mech.where else none

    def moved_apart(a, b) -> bool:  # a kind of the family puts them in different bodies (or moves one only)
        return any(on(a)[i] != on(b)[i] for i in fam)

    declared = tuple(p for k in (*mech.kinds, *followers) for p in k.declared())
    belts = _moving_belts(assembly, declared)
    touching = {p for k in (*(mech.kinds[i] for i in fam), *followers) for a, b in k.touching()
                for p in ((id(a), id(b)), (id(b), id(a)))}
    pairs = []
    units = tuple(u for u in sweep_units(assembly) if u not in belts and u not in lifted)
    for j, a in enumerate(units):
        for b in units[j + 1:]:
            if moved_apart(a, b) and (id(a), id(b)) not in touching:
                first = a if on(a) != none else b
                pairs.append((first, b if first is a else a))
    pairs += [(m, s) for m in lifted for s in units if (id(m), id(s)) not in touching]
    moving = [u for u, got in mech.where.values() if got != none]
    extra = _also(also, assembly, source, {*declared, *leaf_parts(declared), *moving, *lifted})
    for a, b in extra:
        if not moved_apart(a, b):
            raise _bad(f"turns also: {short_name(a)} and {short_name(b)} move together with these motions, so the "
                       f"sweep would never move them apart", source)
        pairs.append((a, b))
    for belt, c in _belt_pairs(assembly, belts, kind_rides((*mech.kinds, *followers))):
        if (id(belt), id(c)) in touching:  # touching by design (a held body listed as a pin's bolt)
            continue
        if any(on(c)[i] is not None or any(on(h)[i] is not None for h in leaf_parts(flexible.holders(belt))) for i in fam):
            pairs.append((belt, c))
    if not pairs:
        raise _bad(family[0].empty, source)
    pairs, pressed = _set_apart(tuple(pairs))
    here = tuple(b for b in belts if any(b in p for p in (*pairs, *pressed)))
    c = mech.coordinates[0]
    n = _family_steps(mech, 0) if steps is None else _steps(steps, source)
    named = tuple(dict.fromkeys(p for k in mech.kinds for p in own_axis(assembly, k.motion))) + _named(extra)
    label = name if name is not None else f"turns({c.name})"
    bearing = {(id(a), id(b)) for i in fam for a, b in mech.kinds[i].bearing()}
    return _line(mech, 0, mech.lines(0)[0], n, pairs, pressed, here, bearing, named, label, source,
                 tied=mech.ties_text(), followers=tuple(f.motion for f in followers))


def _line(mech, f, fixed, n, pairs, pressed, belts, bearing, named, label, source, tied="",
          followers=()) -> RigidSweep:
    """One line of a mixed sweep: free coordinate `f` over its range, the others at `fixed` (its own entry None), each
    step `mech.moves` there, bound by the rates of the kinds moving along it (its family: `Mech.family`) where the
    kinds inside each put each unit (`Mech.before`). `bearing`: its kinds' own bearing pairs (a linkage's `rides`),
    forgiven at this line's ends only when the line is along a kind that declared them: along another coordinate
    their touch is a clash like any. `tied`: its family's ties, named once in its pass. `followers`: the
    `mech.Follower`s solved at each step on what they ride on (a tied line's: `_along`)."""
    family, c = mech.family(f), mech.coordinates[f]

    def q(t: float) -> tuple:
        return (*fixed[:f], c.lo + t * (c.hi - c.lo), *fixed[f + 1:])

    def at(t: float):
        moved = mech.moves(q(t))
        return moved.label, moved.moves

    ts = tuple(k / n for k in range(n + 1))
    span = c.hi - c.lo

    def units(i, b) -> tuple:
        return tuple(u for u, got in mech.where.values() if got[i] == b)

    def inside(us, before) -> tuple:  # each unit's fixed motion inside the swept one, given when any has one
        moved = tuple(before.get(id(u)) for u in us)
        return (moved,) if any(m is not None for m in moved) else ()

    # the units the other coordinates move, held still along this line: their rate is 0 (the kernel's `_pair_scale`),
    # so a pair of a moving unit and a held one is bound by the moving one's rate alone
    held = tuple(u for u, got in mech.where.values() if all(got[i] is None for i in family))
    if len(family) == 1:
        [i] = family
        kind = mech.kinds[i]
        terms = kind.terms()
        before = mech.before(q(0.0), i)
        rated = [(b, r) for b, (body, r) in enumerate(zip(kind.bodies(), kind.rates())) if body.coordinate is not None]
        plane = next((r.plane for _, r in rated if r.plane is not None), None)
        about = next((r.about for _, r in rated if r.about is not None), None)
        if plane is not None:
            entries = tuple((units(i, b), math.radians(r.turn * span), r.shift * span, *inside(units(i, b), before))
                            for b, r in rated)
            entries += ((held, 0.0, 0.0),) if held else ()
            bound = {"stroke": 1.0, "planar": (*plane, entries) + (() if _layered(mech, q(0.0), plane) else (False,))}
        elif about is not None:
            us = tuple(u for b, _ in rated for u in units(i, b))
            moved = inside(us, before)
            bound = {"stroke": 0.0, "swing": (about, max(r.turn for _, r in rated) * span, us,
                                              *((moved or (None,)) + (held,) if held else moved))}
        else:
            bound = {"stroke": max(abs(r.shift * span) for _, r in rated), "straight": True}
    else:
        bound = _family_bound(mech, family, q(0.0), span, units, inside, held)
        terms = dict(mech.kinds[mech.root_of(f)].terms())
        fix = next((mech.kinds[i].tied_fix for i in family if mech.kinds[i].tied_fix), None)
        if fix is not None:  # a cam drive's in the family: valves and pistons over the cycle
            terms["fix"] = fix
    return RigidSweep(**bound, steps=tuple(at(t) for t in ts), between=at, ts=ts, rest_t=rest_t(c.at, c.lo, c.hi),
                      pairs=pairs, source=source,
                      belts=belts, named=named, pressed=pressed, name=label, tied=tied, followers=followers,
                      bears=tuple(k for k, (a, b) in enumerate(pairs) if (id(a), id(b)) in bearing), **terms)


def _family_bound(mech, family, q0, span: float, units, inside, held) -> dict:
    """The bisection bound of a line moving a tied family (W2 spec §2.3): every rated body of every kind of `family`,
    its `Rate` times its kind's composed tie ratio (`Mech.ratio`: a tied kind's coordinate moves ratio x the free one).
    Every body turning in one plane (one normal, one frame: the engine's crank and its cams along it) is `planar`, each
    body's turn about its own parallel axis read about the first's with its offset added to its shift (a point r from
    the first axis is at most r + offset from its own, so w·r + s + w·offset bounds it): the layered proof and its
    speed kept. Only translations (slides tied to slides) are `straight`. Anything else is `turning`: each body about
    its own axis (its `Rate.about`, or its plane's normal through its origin)."""
    entries = []  # (units, Rate, |ratio|, inside)
    for i in family:
        kind, k = mech.kinds[i], abs(mech.ratio(i))
        before = mech.before(q0, i)
        for b, (body, r) in enumerate(zip(kind.bodies(), kind.rates())):
            us = units(i, b) if body.coordinate is not None and r is not None else ()
            if us:
                entries.append((us, r, k, inside(us, before)))
    planes = [r.plane for _, r, _, _ in entries]
    if all(p is not None for p in planes) and all(r.about is None for _, r, _, _ in entries):
        o, n, frame = planes[0]
        if all(p[2] is frame and abs(abs(dot(p[1], n)) - 1.0) < 1e-9 for p in planes):
            out = []
            for us, r, k, moved in entries:
                rel = tuple(a - b for a, b in zip(r.plane[0], o))
                along = dot(rel, n)
                off = math.sqrt(max(dot(rel, rel) - along * along, 0.0))  # its axis from the first's
                out.append((us, math.radians(r.turn * k * span), (r.shift * k + math.radians(r.turn * k) * off) * span,
                            *moved))
            out += [(held, 0.0, 0.0)] if held else []
            plane = (o, n, frame)
            return {"stroke": 1.0, "planar": (*plane, tuple(out)) + (() if _layered(mech, q0, plane) else (False,))}
    if all(r.turn == 0.0 and r.about is None and r.plane is None for _, r, _, _ in entries):
        return {"stroke": max(abs(r.shift * k * span) for _, r, k, _ in entries), "straight": True}
    out = tuple((us, None if r.turn == 0.0 else (r.about if r.about is not None else r.plane),
                 math.radians(abs(r.turn * k * span)), abs(r.shift * k * span), moved[0] if moved else None)
                for us, r, k, moved in entries)
    out += ((held, None, 0.0, 0.0, None),) if held else ()
    return {"stroke": 1.0, "turning": out}


def _layered(mech, q, plane) -> bool:
    """Whether every motion at `q` is a turn in `plane` (its normal, its frame): no unit then leaves its place along
    the normal, so a pair side by side along it never meets (`RigidSweep.planar`'s layers)."""
    _, n, frame = plane

    def flat(m) -> bool:
        if isinstance(m, Composed):
            return all(flat(x) for x in m.motions)
        return (isinstance(m, Planar) and m.frame is frame
                and abs(abs(sum(a * b for a, b in zip(m.normal, n))) - 1) < 1e-9)

    return all(flat(m) for _, m in mech.moves(q).moves)
