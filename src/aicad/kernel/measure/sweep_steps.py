"""A sweep's samples, step by step (`sweep.sweep_samples`): a `Sample` (one pair at one step), a step's failure
(`fails`: where a sweep stops, #62), a bearing pair's ends forgiven (`bearing`) and a pass's closest reading
(`_closest_text`; `_entered`: a pair allowed into each other, R1)."""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from aicad.checks import RigidSweep, short_name
from aicad.core.units import mm
from aicad.kernel.measure.base import TOUCH_EPS
from aicad.kernel.measure.distance import pairs_between
from aicad.kernel.measure.sweep_bands import unit_within


@dataclass(frozen=True)
class Sample:
    """One pair at one step of a `RigidSweep`: its smallest distance (mm)
    and where (world, the midpoint of the closest points). `slack` is True
    when the pair touches but a shift of the sweep's `slack` along the line
    of their origins (or the pair's `slack_along`) parts them
    (`RigidSweep.slack`): not a clash. `limit` is the pair's `engaged`
    bound (mm; None: none): a sample beyond it is apart."""

    label: str
    a: str
    b: str
    distance: float
    location: tuple
    slack: bool = False
    limit: float | None = None
    # a touch's second reading, made only when the sweep would fail on it (`_second_reading`)
    recheck: Callable | None = field(default=None, compare=False, repr=False)

    @property
    def apart(self) -> bool:
        return self.limit is not None and self.distance > self.limit


BEAR = 1.0  # mm: a `bears` pair this close at its bearing pose bears there (a stop pad modelled clear of its rail)


def fails(decl: RigidSweep, groups: list, samples: list, values: dict, touching: dict, k: int) -> bool:
    """Whether step `k`'s `samples` hold a failure the check names (`_sweep_with_bands`): a pair beyond its engaged
    bound, or a touch no slack parts that a second reading confirms (OCCT-045), of a pair that bears by design
    (`RigidSweep.bears`) never; and no bearing pair is in a run of touches that started after the range's first step
    (it may run to the range's end, where it is forgiven, so the steps go on)."""
    bears = set()
    for i in decl.bears:
        if i >= len(groups):
            continue
        for x, y in pairs_between(*groups[i]):
            bears.add((x.part.path, y.part.path))
            touch, near = touching.get((id(x), id(y))), values.get((id(x), id(y)))

            def on(j):
                return bool((touch and touch[j]) or (near and near[j] <= BEAR))

            if on(k) and not all(on(j) for j in range(k)):
                return False
    clear = decl.clear.value
    for s in samples:
        if not isinstance(s, Sample) or (s.a, s.b) in bears:
            continue
        if s.apart:
            return True
        if s.distance <= clear and not s.slack:
            second = s.recheck() if s.recheck is not None else None
            if second is None or second <= clear:
                return True
    return False


def bearing(decl: RigidSweep, groups: list, steps: list, per_step: list, values: dict, touching: dict,
             full: bool = True) -> None:
    """`RigidSweep.bears`' pairs (a linkage's stop and its rail) read as they bear: where one touches (or is within
    `BEAR`) in the run of
    samples from the range's first step, or to its last (its bearing pose), those samples are dropped and their
    distances read as apart, so the continuous refine never bisects into the pose either (the interval next to the
    run included). A touch anywhere else stands. Not `full` (the steps stopped at a failure, `_fails`): the range's
    last step was never read, so no run reaches it."""
    n = len(steps)
    for i, (a, b) in enumerate(groups):
        if i not in decl.bears:
            continue
        for x, y in pairs_between(a, b):
            key = (id(x), id(y))
            touch, near = touching.get(key), values.get(key)
            if not touch and not near:
                continue

            def bears(k):  # touching, or a stop modelled a hair clear of what it bears on
                return bool((touch and touch[k]) or (near and near[k] <= BEAR))

            ends = set()
            k = 0
            while k < n and bears(k):
                ends.add(k)
                k += 1
            k = n - 1 if full else -1
            while k >= 0 and bears(k):
                ends.add(k)
                k -= 1
            for k in ends:
                per_step[k] = [s for s in per_step[k] if (s.a, s.b) != (x.part.path, y.part.path)]
                if near:
                    near[k] = math.inf
                if touch:
                    touch[k] = False


def reading(s: Sample, disputed: dict, trays: dict) -> float:
    """A passing sweep's reading of `s` (mm): its second reading where one was made (`disputed`: id -> (_, d)), else
    its distance, less its tray's lift where it rests on one by design (`trays`: (a, b) -> `Resting` or None; a drag
    chain swept lifted off its tray reads that much nearer than it is)."""
    if id(s) in disputed:
        return disputed[id(s)][1]
    rest = trays.get((s.a, s.b))
    return s.distance if rest is None else s.distance - rest.lift


def nearest(samples: list, disputed: dict, trays: dict) -> Sample | None:
    """The sample of least `reading`, the one reported (picked by its raw distance, a pair lifted off its tray would
    be passed over for a farther one), else None."""
    return min(samples, key=lambda s: reading(s, disputed, trays)) if samples else None


def _entered(decl: RigidSweep, s: Sample) -> tuple | None:
    """The `(cutter, part, depth)` of `decl.allow` (R1) a sample's pair is, else None."""
    return next(((c, p, depth) for c, p, depth in decl.allow if (unit_within(s.a, c) and unit_within(s.b, p))
                 or (unit_within(s.b, c) and unit_within(s.a, p))), None)


def _closest_text(decl: RigidSweep, near: Sample, d: float) -> str:
    """A pass's closest reading, `"a and b, 2mm at <label>"`; an allowed pair's (R1 `allow=`, measured with the part
    moved `depth` away: its margin to the allowed depth) says how deep the cutter enters, or how far it stays off
    (T11 (a): "closest y.spoil and z.cutter, 1mm" read as clearance with the cutter 1mm into the board)."""
    entered = _entered(decl, near)
    if entered is None:
        return f"{near.a} and {near.b}, {d * mm} at {near.label}"
    c, p, depth = entered
    into = depth - d
    if into > TOUCH_EPS:
        return (f"{near.a} and {near.b}: {short_name(c)} enters {short_name(p)} {into * mm} of its {depth * mm} "
                f"allowed, at {near.label}")
    return f"{near.a} and {near.b}, {max(-into, 0.0) * mm} at {near.label} (its {depth * mm} allowed into it unused)"
