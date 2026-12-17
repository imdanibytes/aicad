"""The one `turns` builder (engine spec §2.2, E1 plan's amendment (c)): a motion kind's `RigidSweep` made from the
`aicad.mechanism` protocol alone, never from the motion's class.

    sweep = build(assembly, (kind, *followers), steps=None, over=None, also=None, allow=(), name=None, source=src)

- **Steps.** The kind's one coordinate from `stretch(over)`'s first value to its second, `steps` samples (its
  `default_steps`; both ends), each the kind's own `moves`; `between(t)` the same between them, for the kernel's
  bisection.
- **Pairs**, in the kind's `sections` order (the order names the first failure):
  - `links`: each of the kind's `groups()` (a linkage's links, its ground among them) against every later one;
  - `moving_still`: every unit of its coordinate's bodies against every still unit (`_units`, but the bodies', the
    followers', the groups', the `rides()` and the re-solved belts), a switch's actuator's set apart as `pressed`
    when the kind `presses` (W3);
  - `also`: `also=`'s pairs, each holding a moving part;
  - `chained`: the kind's own extra pairs (a slide's drag-chain loops);
  - `belts`: each belt or cable a moving holder re-solves (`_moving_belts`), against all but what it sits on
    (`_belt_pairs`);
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
built (`Mech.lines`), the rest where they are built. A step's label names every coordinate's value."""
import math

from aicad.checks import Composed, Planar, RigidSweep, Swept, short_name
from aicad.core.graph import bad_check_args as _bad
from aicad.kits.mech.checks import (
    _allowed_parts,
    _also,
    _as_axes,
    _belt_pairs,
    _held_by,
    _leaves,
    _moving_belts,
    _named,
    _set_apart,
    _steps,
    _units,
    own_axis,
)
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
    extra = _also(also, assembly, source, {*declared, *_leaves(declared), *moving, *lifted})
    rides = tuple(u for k in kinds for u in k.rides())
    groups = first.groups()
    touching = {(id(a), id(b)) for k in kinds for a, b in k.touching()}
    touching |= {(b, a) for a, b in touching}
    belts = _moving_belts(assembly, declared) if "belts" in sections else ()
    skip = {id(u) for u in (*_leaves(declared), *moving, *lifted, *rides, *(u for g in groups for u in g))}
    still = tuple(u for u in _units(assembly) if id(u) not in skip and u not in belts)

    def apart(pairs) -> list:
        return [(a, b) for a, b in pairs if (id(a), id(b)) not in touching]

    pairs, pressed = [], ()
    for section in sections:
        if section == "links":
            pairs += apart((a, b) for i, ga in enumerate(groups) for gb in groups[i + 1:] for a in ga for b in gb)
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
            pairs += _belt_pairs(assembly, belts, rides)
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


def _untied(mech, source) -> None:
    """Refuse a sweep over tied motions (`mech.tie`): a tied family is swept as one line of its free coordinate, which
    these builders, one line per motion, do not do yet."""
    if mech.tied:
        raise _bad(f"turns: {', '.join(t.text() for t in mech.tied)} (mech.tie): a tied family is not swept yet; "
                   f"sweep its motions untied", source)


def mixed(assembly, kinds, *, steps=None, also=None, name=None, source=None) -> Swept:
    """`turns_ok(self, [motion, ...])` of slides, swings and linkages together (the module docstring): `steps` the
    samples along each line (default each coordinate's own), `also=` pairs swept along every coordinate that moves
    them apart. Slides along one line moving one part are one axis (`checks._as_axes`), as in a list of slides."""
    axes = [a.kinematics() for a in _as_axes([k.motion for k in kinds if k.word == "slide"])]
    first = next((j for j, k in enumerate(kinds) if k.word == "slide"), None)
    kinds = tuple(x for j, k in enumerate(kinds) if k.word != "slide" or j == first
                  for x in (axes if k.word == "slide" else (k,)))
    for k in kinds:
        k.check_parts(assembly, (), source)
    mech = Mech(assembly, kinds, source=source)
    _untied(mech, source)
    none = (None,) * len(kinds)

    def on(u) -> tuple:
        return mech.where[id(u)][1] if id(u) in mech.where else none

    def rel(a, b) -> frozenset:
        return frozenset(i for i, (x, y) in enumerate(zip(on(a), on(b))) if x != y)

    declared = tuple(p for k in kinds for p in k.declared())
    belts = _moving_belts(assembly, declared)
    touching = [{p for a, b in k.touching() for p in ((id(a), id(b)), (id(b), id(a)))} for k in kinds]
    bearing = [{(id(a), id(b)) for a, b in k.bearing()} for k in kinds]  # each kind's: forgiven on its own lines only
    classes: dict = {}

    def add(key, pair) -> None:
        got = classes.setdefault(key, [])
        if not any(pair == p or pair[::-1] == p for p in got):
            got.append(pair)

    units = tuple(u for u in _units(assembly) if u not in belts)
    for j, a in enumerate(units):
        for b in units[j + 1:]:
            r = rel(a, b)
            riding = frozenset(i for i in r if (id(a), id(b)) in touching[i])
            if r and riding != r:
                first = a if on(a) != none else b
                add((r, riding), (first, b if first is a else a))
    moving = [u for u, got in mech.where.values() if got != none]
    extra = _also(also, assembly, source, {*declared, *_leaves(declared), *moving})
    for a, b in extra:
        if not rel(a, b):
            raise _bad(f"turns also: {short_name(a)} and {short_name(b)} move together with these motions, so the "
                       f"sweep would never move them apart", source)
        add((rel(a, b), frozenset()), (a, b))
    for belt, c in _belt_pairs(assembly, belts, tuple(u for k in kinds for u in k.rides())):
        held = _leaves(_held_by(belt))
        r = frozenset(i for i in range(len(kinds)) if on(c)[i] is not None or any(on(h)[i] is not None for h in held))
        if r:
            add((r, frozenset()), (belt, c))
    if not classes:
        raise _bad("turns: nothing to sweep: no two children move apart with these motions", source)
    label = name if name is not None else f"turns({', '.join(c.name for c in mech.coordinates)})"
    named = tuple(dict.fromkeys(p for k in kinds for p in own_axis(assembly, k.motion))) + _named(extra)
    sweeps, what = [], []
    for r, riding in sorted(classes, key=lambda key: (sorted(key[0]), sorted(key[1]))):
        pairs, pressed = _set_apart(tuple(classes[(r, riding)]))
        here = tuple(b for b in belts if any(b in p for p in (*pairs, *pressed)))
        for i in sorted(r - riding):
            c = mech.coordinates[i]
            n = c.default_steps if steps is None else _steps(steps, source)
            for fixed in mech.lines(i, MIX_LINES, r):
                sweeps.append(_line(mech, i, fixed, n, pairs, pressed, here, bearing[i], named, label, source))
                held = [mech.kinds[j].label((fixed[j],)) for j in sorted(r) if j != i]
                what.append(f"along {c.name}" + (f" with {', '.join(held)}" if held else ""))
    lead = (f"clear: each pair proved clear continuously along each coordinate that moves it, on lines of its other "
            f"coordinates at both ends, every 1/{MIX_LINES} of the range and where built; between those lines the "
            f"others are sampled, not proved ({len(sweeps)} lines) | ")
    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source, named=named, name=label).with_lead(lead)


def _riders(assembly, kind) -> tuple:
    """The other slides, swings and linkages `assembly` keeps (in its attributes, and lists of them) that ride on
    `kind`'s bodies, however deep (`Mech.parents`: the lamp's upper arm grounded on the lower's elbow block, the head's
    tilt on the upper's bracket), but those whose units it or an outer rider moves already (`carried=`: the head's
    tilt, which the upper arm carries)."""
    found = {}
    for value in vars(assembly).values():
        for m in value if isinstance(value, (list, tuple)) else (value,):
            k = m.kinematics() if hasattr(m, "kinematics") and callable(m.kinematics) else None
            if k is not None and k.word in ("slide", "swing", "linkage") and k.motion is not kind.motion:
                found.setdefault(id(m), k)
    if not found:
        return ()
    mech = Mech(assembly, (kind, *found.values()))

    def moved(k) -> set:
        return {id(u) for b in k.bodies() if b.coordinate is not None for u in b.units}

    own, out = moved(kind), []
    for i in sorted(range(1, len(mech.kinds)), key=lambda i: (mech.depth(i), i)):  # the outer riders first
        up = mech.parents[i]
        while up is not None and up[0] != 0:
            up = mech.parents[up[0]]
        if up is not None and not moved(mech.kinds[i]) <= own:  # a rider another carries already adds nothing
            out.append(mech.kinds[i])
            own |= moved(mech.kinds[i])
    return tuple(out)


def carried(assembly, kind, *, steps=None, also=None, name=None, source=None) -> RigidSweep | None:
    """`turns_ok(self, linkage)` (or a swing) alone when other motions ride on its bodies (`_riders`; FINDINGS item
    2 of the lamp after-probe: swept alone, the lower arm left the upper arm and its spring where built, a false
    clash): one line along its coordinate, every rider carried with its carrier at its own built coordinate
    (`Mech.moves`), each pair the swept motion moves apart, as `mixed` sweeps it along that coordinate: its links'
    pairs (`build`'s `groups()`, each link a body of it) and its moving and still ones among them. Its whole range,
    as `build`'s (a swing's or a linkage's `check_args` refuses `over=`); an `also=` pair it never moves apart
    refused, as `mixed` refuses it. None when nothing rides on it (its own `build` sweep)."""
    riders = _riders(assembly, kind)
    if not riders:
        return None
    kinds = (kind, *riders)
    for k in kinds:
        k.check_parts(assembly, (), source)
    mech = Mech(assembly, kinds, source=source)
    _untied(mech, source)
    none = (None,) * len(kinds)

    def on(u) -> tuple:
        return mech.where[id(u)][1] if id(u) in mech.where else none

    def moved_apart(a, b) -> bool:  # kind 0 puts them in different bodies (or moves one only)
        return on(a)[0] != on(b)[0]

    declared = tuple(p for k in kinds for p in k.declared())
    belts = _moving_belts(assembly, declared)
    touching = {p for a, b in kind.touching() for p in ((id(a), id(b)), (id(b), id(a)))}
    pairs = []
    units = tuple(u for u in _units(assembly) if u not in belts)
    for j, a in enumerate(units):
        for b in units[j + 1:]:
            if moved_apart(a, b) and (id(a), id(b)) not in touching:
                first = a if on(a) != none else b
                pairs.append((first, b if first is a else a))
    moving = [u for u, got in mech.where.values() if got != none]
    extra = _also(also, assembly, source, {*declared, *_leaves(declared), *moving})
    for a, b in extra:
        if not moved_apart(a, b):
            raise _bad(f"turns also: {short_name(a)} and {short_name(b)} move together with these motions, so the "
                       f"sweep would never move them apart", source)
        pairs.append((a, b))
    for belt, c in _belt_pairs(assembly, belts, tuple(u for k in kinds for u in k.rides())):
        if on(c)[0] is not None or any(on(h)[0] is not None for h in _leaves(_held_by(belt))):
            pairs.append((belt, c))
    if not pairs:
        raise _bad(kind.empty, source)
    pairs, pressed = _set_apart(tuple(pairs))
    here = tuple(b for b in belts if any(b in p for p in (*pairs, *pressed)))
    c = mech.coordinates[0]
    n = c.default_steps if steps is None else _steps(steps, source)
    named = tuple(dict.fromkeys(p for k in kinds for p in own_axis(assembly, k.motion))) + _named(extra)
    label = name if name is not None else f"turns({c.name})"
    bearing = {(id(a), id(b)) for a, b in kind.bearing()}
    return _line(mech, 0, mech.lines(0)[0], n, pairs, pressed, here, bearing, named, label, source)


def _line(mech, i, fixed, n, pairs, pressed, belts, bearing, named, label, source) -> RigidSweep:
    """One line of a mixed sweep: coordinate `i` over its range, the others at `fixed` (its own entry None), each step
    `mech.moves` there, bound by kind `i`'s rates where the kinds inside it put each unit (`Mech.before`). `bearing`:
    kind `i`'s own bearing pairs (a linkage's `rides`), forgiven at this line's ends only when the line is along the
    kind that declared them: along another coordinate their touch is a clash like any."""
    kind, c = mech.kinds[i], mech.coordinates[i]

    def q(t: float) -> tuple:
        return (*fixed[:i], c.lo + t * (c.hi - c.lo), *fixed[i + 1:])

    def at(t: float):
        moved = mech.moves(q(t))
        return moved.label, moved.moves

    ts = tuple(k / n for k in range(n + 1))
    span = c.hi - c.lo
    before = mech.before(q(0.0), i)
    rated = [(b, r) for b, (body, r) in enumerate(zip(kind.bodies(), kind.rates())) if body.coordinate is not None]

    def units(b) -> tuple:
        return tuple(u for u, got in mech.where.values() if got[i] == b)

    def inside(us) -> tuple:  # each unit's fixed motion inside the swept one, given when any has one
        moved = tuple(before.get(id(u)) for u in us)
        return (moved,) if any(m is not None for m in moved) else ()

    plane = next((r.plane for _, r in rated if r.plane is not None), None)
    about = next((r.about for _, r in rated if r.about is not None), None)
    # the units the other coordinates move, held still along this line: their rate is 0 (the kernel's `_pair_scale`),
    # so a pair of a moving unit and a held one is bound by the moving one's rate alone
    held = tuple(u for u, got in mech.where.values() if got[i] is None)
    if plane is not None:
        entries = tuple((units(b), math.radians(r.turn * span), r.shift * span, *inside(units(b))) for b, r in rated)
        entries += ((held, 0.0, 0.0),) if held else ()
        bound = {"stroke": 1.0, "planar": (*plane, entries) + (() if _layered(mech, q(0.0), plane) else (False,))}
    elif about is not None:
        us = tuple(u for b, _ in rated for u in units(b))
        moved = inside(us)
        bound = {"stroke": 0.0, "swing": (about, max(r.turn for _, r in rated) * span, us,
                                          *((moved or (None,)) + (held,) if held else moved))}
    else:
        bound = {"stroke": max(abs(r.shift * span) for _, r in rated), "straight": True}
    return RigidSweep(**bound, steps=tuple(at(t) for t in ts), between=at, ts=ts, rest_t=rest_t(c.at, c.lo, c.hi),
                      pairs=pairs, source=source,
                      belts=belts, named=named, pressed=pressed, name=label,
                      bears=tuple(k for k, (a, b) in enumerate(pairs) if (id(a), id(b)) in bearing), **kind.terms())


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
