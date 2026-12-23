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
- **Nothing is stepped over.** A step ends where a stage does, so a door open for two minutes in a day is seen.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from aicad.analysis import scheduler
from aicad.analysis.coupling import FacetVector, shifted
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import TimeStep

START = 1e-3  # of a stage: the first step, before anything says how fast it changes
SAFE, GROW, SHRINK = 0.9, 4.0, 0.2  # the next step aims under its error, and changes by no more than this at once
SMALLEST = 1e-9  # of a stage: a step this short has met something that is not a change with time
STEPS = 5000


@dataclass(frozen=True)
class Stage:
    """`plan` on `backbone` until `until` (s)."""

    until: float
    plan: scheduler.Schedule
    backbone: object


@dataclass(frozen=True)
class TimeHistory:
    """What happened: `times` (s) and every facet at each (`states`: facet -> `FacetValue`), the start first."""

    times: tuple
    states: tuple

    def of(self, facet: str, key) -> np.ndarray:
        """`facet` of `key` at each time."""
        return np.array([s[facet].values[key] for s in self.states])

    def at(self, facet: str, key, time: float) -> float:
        """`facet` of `key` (a number) at `time`, on the straight line between the two steps round it."""
        return float(np.interp(time, self.times, self.of(facet, key)))


def remembered(plan) -> tuple:
    """The facets `plan`'s chosen writers remember."""
    return tuple(sorted(f for p in plan.order for f in getattr(p, "remembers", ()) if plan.writers.get(f, p) is p))


def march(stages, start: Mapping | None = None) -> TimeHistory:
    """The `stages` one after another from `start` (facet -> `FacetValue` of what is remembered; None: the first
    stage's settled state)."""
    state = dict(scheduler.run(stages[0].plan, stages[0].backbone) if start is None else start)
    now, times, states, last = 0.0, [0.0], [state], {}
    for stage in stages:
        span = stage.until - now
        if not span > 0:
            raise AnalysisError(f"a stage ends at {stage.until:g}s, not after the one before it ({now:g}s)")
        kept = remembered(stage.plan)
        missing = [f for f in kept if f not in state]
        if missing:
            raise AnalysisError(f"nothing says what {', '.join(missing)} is at the start")
        ahead = START * span
        while now < stage.until:
            left = stage.until - now
            lasting = left if ahead > 0.999 * left else min(ahead, left / 2) if ahead > left / 2 else ahead
            got, error = _step(stage, state, kept, now, lasting, last)
            ahead = lasting * min(GROW, max(SHRINK, SAFE / math.sqrt(error) if error > 0 else GROW))
            if error > 1.0:
                if ahead < SMALLEST * span:
                    raise AnalysisError(f"at {now:g}s something changes in no time at all, however short the step",
                                        code="analysis-unconverged")
                continue
            now = stage.until if lasting == left else now + lasting
            state = got
            times.append(now)
            states.append(state)
            if len(times) > STEPS:
                raise AnalysisError(f"{STEPS} steps had only come to {now:g}s of {stages[-1].until:g}s",
                                    code="analysis-unconverged")
    return TimeHistory(tuple(times), tuple(states))


def _step(stage: Stage, state: Mapping, kept: tuple, at: float, lasting: float, last: dict) -> tuple:
    """`(every facet after the step, its error in tols)`."""
    def over(start: Mapping, at: float, lasting: float) -> dict:
        return scheduler.run(stage.plan, stage.backbone, now=TimeStep(at, lasting, {f: start[f] for f in kept}), last=last)
    whole = over(state, at, lasting)
    half = over(over(state, at, lasting / 2), at + lasting / 2, lasting / 2)
    one, two = FacetVector({f: whole[f] for f in kept}), FacetVector({f: half[f] for f in kept})
    if one.named != two.named:
        raise AnalysisError(f"at {at:g}s what the model remembers comes or goes", code="analysis-unconverged")
    if not kept:
        return half, 0.0
    better = shifted({f: half[f] for f in kept}, two, 2 * two.vector - one.vector)
    return {**half, **better}, float(np.abs(two.vector - one.vector).max(initial=0.0))
