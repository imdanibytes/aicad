"""`mech.poses_ok` and `mech.grid_ok`'s measurer (W2 spec §2.5 "Spaces"): each pose of `Poses.sweep` read whole, as a
sweep's steps are (`kernel.measure.sweep_samples`: the units moved rigidly, never rebuilt; held bodies re-solved at
each pose; followers solved on their swings), and never between poses. A pose fails on a pair that touches or overlaps
there (a touch read again where OCCT's classifier made it, OCCT-045, as the sweep does), and the check passes when every
pose is clear, naming the closest pair and its pose.

Forms (check levels): fast prunes as the sweep does (a pair whose moved boxes stay past the margin at a pose is not
read there; one its meshes prove past it is bounded, and read by OCCT only if it may be the closest); heavy reads every
pair at every pose by OCCT. Both fail only on an exact touch.

A linkage's `rides=` pair (`Poses.bears`) is forgiven at a pose where the linkage stands at an end of its range,
touching or within `BEAR` (dropped from the failures and from the closest, as `turns_ok` drops it at its range's end);
anywhere else it is read as any pair."""
from aicad.checks import FAIL, PASS
from aicad.core.units import mm
from aicad.kernel.measure import check_result, sweep_samples
from aicad.kernel.measure.base import unit_of
from aicad.kernel.measure.distance import pairs_between
from aicad.kernel.measure.sweep_steps import BEAR
from aicad.levels import Level, parse

SHOWN = 5  # failing poses named in a failure's message


def _touch(s, clear: float) -> bool:
    if s.distance > clear or s.slack:
        return False
    second = s.recheck() if s.recheck is not None else None
    return second is None or second <= clear


def _forgiven(node, decl) -> set:
    """`(sweep index, step label, a path, b path)` of each bearing pair (`Poses.bears`: a linkage's `rides=`) at each
    pose where its linkage stands at a range end: read as `turns_ok` reads it at its range's end."""
    out = set()
    for g, i, ends in decl.bears:
        sweep = decl.sweeps[g]
        a, b = sweep.pairs[i]
        for x, y in pairs_between(unit_of(node, a, sweep), unit_of(node, b, sweep)):
            for k in ends:
                label = sweep.steps[k][0]
                out |= {(g, label, x.part.path, y.part.path), (g, label, y.part.path, x.part.path)}
    return out


def run_poses(node, decl, call):
    """Every pose of `decl.sweeps`, read at the call's form."""
    heavy = parse(call.level) >= Level.HEAVY
    forgiven = _forgiven(node, decl)
    samples = []  # (sweep index, Sample)
    for g, sweep in enumerate(decl.sweeps):
        got = sweep_samples(node, sweep, [], prune=not heavy, travels={})
        samples += [(g, s) for s in got if not ((g, s.label, s.a, s.b) in forgiven and (s.distance <= BEAR or
                                                                                         _touch(s, sweep.clear.value)))]
    labels = [label for label, _ in decl.sweeps[0].steps]
    failing: dict = {}
    for g, s in samples:
        if s.label not in failing and _touch(s, decl.sweeps[g].clear.value):
            failing[s.label] = (g, s)
    n, what = len(labels), decl.what
    plural = what + ("s" if n != 1 else "")
    form = "every pair read exactly" if heavy else "pairs past the margin skipped, the nearest read exactly"
    clears = sorted({sw.clear for sw in decl.sweeps}, key=lambda q: q.value)
    expected = f"all {n} {plural} clear (> {' or '.join(str(c) for c in clears)})"
    if failing:
        bad = [failing[label] for label in labels if label in failing]
        g, first = bad[0]
        named = "; ".join(f"{s.label}: {s.a} and {s.b} touch or overlap" for _, s in bad[:SHOWN])
        more = f"; and {len(bad) - SHOWN} more" if len(bad) > SHOWN else ""
        sweep = decl.sweeps[g]
        return check_result(node, decl, FAIL, f"{n - len(bad)} of {n} {plural} clear; {named}{more}: {sweep.fix or 'move them apart'}",
                       first.distance * mm, expected, code=sweep.code or None, location=first.location)
    near = min((s for g, s in samples if s.distance > decl.sweeps[g].clear.value), key=lambda s: s.distance,
               default=None)
    if near is None:
        return check_result(node, decl, PASS, f"all {n} {plural} clear ({form}): every pair's moved boxes more than the "
                       f"margin apart at every {what}", None, expected)
    closest = (near.a, near.b, near.distance * mm, near.label)
    return check_result(node, decl, PASS, f"all {n} {plural} clear ({form}); closest {near.a} and {near.b}, "
                   f"{near.distance * mm} at {near.label}", near.distance * mm, expected, location=near.location,
                   closest=closest)
