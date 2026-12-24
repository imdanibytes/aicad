"""Behaviour that changes with time: a schedule solved step by step (`march`).

A situation in time is a list of `Stage`s, each a schedule on a backbone in which nothing outside changes, up to its
`until`. What the model remembers from one moment to the next (a temperature, a charge, a level) is what its plugins
say they `remember`: names of facets they write, which they solve over `FacetView.now` (the step, and what they were
at its start). Everything else answers at once, at each step's end, coupled to the rest as in a settled solve.

- **Implicit.** A step's end is solved with its own end in it (backward Euler), so a thin fin beside a heavy block
  needs no tiny steps, and a loop between them settles within the step.
- **The step picks itself.** Each step is taken whole and again as two halves. How far they differ, in each facet's
  `tol`, is the step's error: over 1 it is taken again shorter, and the two answers together give one that is a whole
  order better, which is kept.
- **Nothing is stepped over.** A step ends where a stage does, so a door open for two minutes in a day is seen, and at
  each of the `stops`: the moments another march found worth a step, whose values this one reads.
- **What jumps is found.** A thermostat's on or off (`plugin.switches`) holds over a step, and the step in which it changes
  is halved until the moment is known to `SWITCH` of the whole time.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import itertools
import math
from bisect import bisect_right
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from functools import partial

import numpy as np

from aicad.analysis import scheduler
from aicad.analysis.coupling import FacetVector, shifted
from aicad.analysis.facets import AnalysisError, facet_named
from aicad.analysis.plugin import LEVEL, FacetCourse, TimeStep, read_name, remembers, switches

START = 1e-3  # of a stage: the first step, before anything says how fast it changes
SAFE, GROW, SHRINK = 0.9, 4.0, 0.2  # the next step aims under its error, and changes by no more than this at once
SMALLEST = 1e-9  # of a stage: a step this short has met something that is not a change with time
STEPS = 5000
PLAY = 0.01  # of how far a value goes in the whole time (assumed): what its most may differ by and nobody need ask why
SWITCH = 1e-5  # of the whole time: how closely the moment something switches is found


@dataclass(frozen=True)
class Stage:
    """`plan` on `backbone`, with what is `given` in it (as `scheduler.run` takes it), until `until` (s)."""

    until: float
    plan: scheduler.Schedule
    backbone: object
    given: Mapping = field(default_factory=dict)


@dataclass(frozen=True)
class TimeHistory:
    """What happened: `times` (s) and every facet at each (`states`: facet -> `FacetValue`), the start first."""

    times: tuple
    states: tuple

    def course(self, facet: str) -> FacetCourse:
        return FacetCourse(facet, self.times, tuple(s[facet] for s in self.states))

    def state_at(self, time: float) -> dict:
        """Every facet at `time`."""
        i = min(bisect_right(self.times, time), len(self.times) - 1)
        if self.times[i - 1] == time or self.times[i] == time:
            return self.states[i if self.times[i] == time else i - 1]
        near = slice(max(i - 1, 0), i + 1)
        return {f: FacetCourse(f, self.times[near], tuple(s[f] for s in self.states[near])).at(time) for f in self.states[-1]}

    def of(self, facet: str, key) -> np.ndarray:
        """`facet` of `key` at each time."""
        return np.array([s[facet].values[key] for s in self.states])

    def at(self, facet: str, key, time: float) -> float:
        """`facet` of `key` (a number) at `time`, on the straight line between the two steps round it."""
        return float(np.interp(time, self.times, self.of(facet, key)))


def remembered(plan) -> tuple:
    """The facets `plan`'s chosen writers remember."""
    return tuple(sorted(f for p in plan.order for f in remembers(p) if p in plan.writers.get(f, (p,))))


def switched(plan) -> tuple:
    """Those of them that jump (`plugin.switches`)."""
    return tuple(sorted(f for p in plan.order for f in switches(p) if p in plan.writers.get(f, (p,))))


def _known(state: Mapping) -> dict:
    """`state` with the figures its writers name (`FacetValue.figures`) as they are thought to be: what they may be instead
    is one figure from start to finish, so it is the whole history's band."""
    return {f: scheduler.bare(v) if v.figures else v for f, v in state.items()}


def march(stages, start: Mapping | Callable | None = None, stops=()) -> TimeHistory:
    """The `stages` one after another from `start` (facet -> `FacetValue` of what is remembered; or what gives it with the
    banded values at some `BandEnds`, None for as they are; None: the first stage's settled state), with a step ending at each
    of the `stops` (s). Each value's band is as wide as its whole
    history swings where a banded value, or a figure a writer names (`FacetValue.figures`), is at each place of its band from
    start to finish (`scheduler.round_swings`): what is not known is one figure, not another one every step.

    Two histories that switch at different moments are out of step, and what heats a thing faster cools it faster too, so at
    one moment a value may well lie outside those at both ends of a band. What is between the places of such a band is
    judged by the least and the most of each whole history (`_reach`), which are what a limit reads. These jump too, where one
    history switches once more than the next or a stage ends before it switches and not after: a jump there is no doubt, and is
    allowed for (`_order`). Nor is a change under `PLAY` of how far the value goes in the time, which is no more than where in
    its round it was caught."""
    def begun(ends) -> Mapping:
        if start is None:
            return _known(scheduler.run(stages[0].plan, stages[0].backbone, given=stages[0].given, bands=False, ends=ends))
        return _known(start(ends) if callable(start) else start)

    alone = _marched(stages, begun(None), stops)
    members = {p.name: p for stage in stages for p in stage.plan.order}.values()
    read = {read_name(r) for p in members for r in p.reads} | {f for p in members for f in remembers(p)}
    banded: dict = {}
    for state in alone.states:
        for f in read & set(state):
            if not state[f].figures:
                banded.setdefault(f, {}).update(dict.fromkeys(state[f].bands))
    swings = scheduler.round_swings(members, {f: tuple(keys) for f, keys in sorted(banded.items()) if keys})
    jumps = any(switched(stage.plan) for stage in stages)
    figures = sorted({name for state in alone.states for v in state.values() for name in v.figures})
    crossing = (jumps,) * len(swings) + (True,) * len(figures)
    swings += [scheduler.tried(scheduler.FIGURE, name) for name in figures]
    if not swings:
        return alone

    def through(ends) -> TimeHistory:
        return _marched(stages, begun(ends), stops, ends)

    swung = [[scheduler.at_end(through, ends) for ends in swing] for swing in swings]
    together = [scheduler.at_end(through, ends) for ends in scheduler.corners(swings)]
    times = sorted({*alone.times, *(t for h in itertools.chain(*swung, together) if not isinstance(h, str) for t in h.times)})
    own = {f for f in banded if banded[f]}
    states = []
    for t in times:
        here = {f: scheduler.bare(v) if f in own else v for f, v in alone.state_at(t).items()}
        then = [[h if isinstance(h, str) else h.state_at(t) for h in tried] for tried in (*swung, together)]
        states.append(scheduler.widened(here, then[:-1], then[-1], tuple(None if cross else scheduler.hidden for cross in crossing)))
    if any(crossing):
        jumping = {f for stage in stages for f in switched(stage.plan)}  # one thing or another, whatever is between
        order = [tuple(_order(h, stages, jumping) for h in (*tried[:len(tried) // 2], alone, *tried[len(tried) // 2:]))
                 for tried in swung]
        low, high = reached = [_reach(alone, end, own) for end in (0, 1)]
        play = {(f, k): PLAY * np.subtract(facet_named(f).form.flat(top), facet_named(f).form.flat(low[f].values[k]))
                for f, v in high.items() for k, top in v.values.items()}
        least, most = (scheduler.widened(
            reached[end], [[h if isinstance(h, str) else _reach(h, end) for h in tried] for tried in swung],
            [h if isinstance(h, str) else _reach(h, end) for h in together],
            tuple(partial(scheduler.hidden, alike=alike, end=end) for alike in order), play) for end in (0, 1))
        states = _reaching(states, least, most, jumping)
    return TimeHistory(tuple(times), tuple({f: replace(v, figures=()) for f, v in s.items()} for s in states))  # counted


def _order(history, stages, jumping) -> tuple | None:
    """In what order things switch in `history` and its stages end: what two histories in step have alike."""
    if isinstance(history, str):
        return None
    out, ends = [], {stage.until for stage in stages}
    for time, was, now in zip(history.times[1:], history.states, history.states[1:]):
        out += [(f, tuple(sorted(now[f].values.items()))) for f in sorted(jumping & set(now)) if now[f].values != was[f].values]
        out += [None] * (time in ends)
    return tuple(out)


def _reach(history: TimeHistory, end: int, own=()) -> dict:
    """Every facet with each number of each entity the least (`end` 0) or the most (1) it comes to in the whole `history`,
    its band's end where it has one; of those `own`, the value's (`scheduler.bare`)."""
    out = {}
    for f, last in history.states[-1].items():
        form, shape, found, doubts = facet_named(f).form, {}, {}, {}
        for state in history.states:
            v = state[f]
            doubts, shape = {**v.doubts, **doubts}, {**shape, **v.values}
            for k, x in v.values.items():
                x = np.asarray(form.flat(v.bands[k][end] if k in v.bands and f not in own else x), float)
                found[k] = x if k not in found else (np.minimum, np.maximum)[end](found[k], x)
        out[f] = replace(last, values={k: form.like(shape[k], x) for k, x in found.items()}, bands={}, doubts=doubts)
    return out


def _reaching(states: list, least: dict, most: dict, jumping) -> list:
    """`states` with each entity's band out to what it comes to in the whole time (`least`, `most`: `_reach`, widened) at the
    moment it comes nearest to it (`LEVEL`: at each of those alike but for rounding); doubted all through where those are,
    but for what is `jumping`."""
    out = []
    for f in least:
        flat, like = facet_named(f).form.flat, facet_named(f).form.like
        doubts = {} if f in jumping else {**least[f].doubts, **most[f].doubts}
        bands = [dict(s[f].bands) for s in states]
        for k in least[f].values:
            at = [b for b in bands if k in b]
            if not at:
                continue
            ends = []
            for end, far in enumerate((least[f], most[f])):
                edge = np.asarray(flat(far.bands[k][end] if k in far.bands else far.values[k]), float)
                rows = np.array([flat(b[k][end]) for b in at], float)
                off = np.abs(rows - edge)
                ends.append(np.where(off <= off.min(axis=0) + LEVEL * np.abs(rows).max(axis=0), edge, rows))
            for b, low, high in zip(at, *ends):
                b[k] = (like(b[k][0], low), like(b[k][1], high))
        out.append([replace(s[f], bands=b, doubts={**{k: why for k, why in doubts.items() if k in s[f].values}, **s[f].doubts})
                    for s, b in zip(states, bands)])
    return [dict(zip(least, each)) for each in zip(*out)]


def _marched(stages, start: Mapping, stops, ends=None) -> TimeHistory:
    """One history, every banded value at `ends` of its band all through."""
    state, stops = {f: v if ends is None else ends.of(f, v) for f, v in start.items()}, sorted(set(stops))
    now, times, states, last = 0.0, [0.0], [state], {}
    short = SWITCH * stages[-1].until
    for stage in stages:
        span = stage.until - now
        if not span > 0:
            raise AnalysisError(f"a stage ends at {stage.until:g}s, not after the one before it ({now:g}s)")
        kept, jump = remembered(stage.plan), switched(stage.plan)
        missing = [f for f in kept if f not in state]
        if missing:
            raise AnalysisError(f"nothing says what {', '.join(missing)} is at the start")
        ahead, wall = START * span, None  # `wall`: a time by which something has switched
        while now < stage.until:
            k = bisect_right(stops, now)
            to = min(stage.until, stops[k]) if k < len(stops) else stage.until
            if wall is not None:
                to = min(to, wall if wall - now <= short else (now + wall) / 2)
            left = to - now
            lasting = left if ahead > 0.999 * left else min(ahead, left / 2) if ahead > left / 2 else ahead
            got, error = _step(stage, state, kept, jump, now, lasting, last, ends)
            if any(got[f].values != state[f].values for f in jump) and lasting > short:
                wall = now + lasting
                continue
            ahead = lasting * min(GROW, max(SHRINK, SAFE / math.sqrt(error) if error > 0 else GROW))
            if error > 1.0:
                if ahead < SMALLEST * span:
                    raise AnalysisError(f"at {now:g}s something changes in no time at all, however short the step",
                                        code="analysis-unconverged")
                continue
            now = to if lasting == left else now + lasting
            if any(got[f].values != state[f].values for f in jump):
                ahead, wall = START * span, None
            elif wall is not None and now >= wall:  # it came to the edge of switching, and not over it
                wall = None
            state = got
            times.append(now)
            states.append(state)
            if len(times) > STEPS:
                raise AnalysisError(f"{STEPS} steps had only come to {now:g}s of {stages[-1].until:g}s",
                                    code="analysis-unconverged")
    return TimeHistory(tuple(times), tuple(states))


def _step(stage: Stage, state: Mapping, kept: tuple, jump: tuple, at: float, lasting: float, last: dict, ends) -> tuple:
    """`(every facet after the step, its error in tols)`."""
    held = {f: state[f] for f in jump}

    def over(start: Mapping, at: float, lasting: float) -> dict:
        got = scheduler.run(stage.plan, stage.backbone, given=stage.given, last=last, bands=False, ends=ends, held=held,
                            now=TimeStep(at, lasting, {f: start[f] for f in kept} | held))
        return got if ends is None else {f: ends.of(f, v) for f, v in got.items()}
    smooth = [f for f in kept if f not in jump]
    whole = over(state, at, lasting)
    if not smooth:  # it answers at once: nothing to step through
        return whole, 0.0
    half = over(over(state, at, lasting / 2), at + lasting / 2, lasting / 2)
    one, two = FacetVector({f: whole[f] for f in smooth}), FacetVector({f: half[f] for f in smooth})
    if one.named != two.named:
        raise AnalysisError(f"at {at:g}s what the model remembers comes or goes", code="analysis-unconverged")
    better = shifted({f: half[f] for f in smooth}, two, 2 * two.vector - one.vector)
    return {**half, **better}, float(np.abs(two.vector - one.vector).max(initial=0.0))
