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
the grid's (`checks._grid_turns`)."""
import math

from aicad.checks import RigidSweep
from aicad.core.graph import bad_check_args as _bad
from aicad.kits.mech.checks import (
    _allowed_parts,
    _also,
    _belt_pairs,
    _leaves,
    _moving_belts,
    _named,
    _set_apart,
    _steps,
    _units,
    own_axis,
)


def build(assembly, kinds, *, steps=None, over=None, also=None, allow=(), name=None, source=None) -> RigidSweep:
    """`kinds[0]`'s sweep of `assembly` (its others: the followers it carries), as the module docstring says."""
    first, followers = kinds[0], tuple(kinds[1:])
    if followers and "followers" not in first.sections:  # they would be left out of still and never swept
        raise ValueError(f"turns: {type(first).__name__} takes no followers")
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
            raise ValueError(f"turns: unknown sweep section {section!r} of {type(first).__name__}")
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
    out = {"steps": tuple(at(t) for t in ts), "between": at, "ts": ts}
    plane = next((r.plane for r in rates if r.plane is not None), None)
    about = next((r.about for r in rates if r.about is not None), None)
    if plane is not None:
        bound = tuple((b.units, math.radians(r.turn * span), r.shift * span) for b, r in zip(bodies, rates))
        return {**out, "stroke": 1.0, "planar": (*plane, bound)}
    if about is not None:
        return {**out, "stroke": 0.0, "swing": (about, max(r.turn for r in rates) * span,
                                                tuple(u for b in bodies for u in b.units))}
    return {**out, "stroke": max(abs(r.shift * span) for r in rates), "straight": True}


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
