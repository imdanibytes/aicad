"""`mech.poses_ok` and `mech.grid_ok`'s measurer (W2 spec §2.5 "Spaces"): each pose of `Poses.sweep` read whole, as a
sweep's steps are (`kernel.measure.sweep_samples`: the units moved rigidly, never rebuilt; held bodies re-solved at
each pose; followers solved on their swings), and never between poses. A pose fails on a pair that touches or overlaps
there (a touch read again where OCCT's classifier made it, OCCT-045, as the sweep does), and the check passes when every
pose is clear, naming the closest pair and its pose.

Forms (check levels): fast prunes as the sweep does (a pair whose moved boxes stay past the margin at a pose is not
read there; one its meshes prove past it is bounded, and read by OCCT only if it may be the closest); heavy reads every
pair at every pose by OCCT. Both fail only on an exact touch."""
from aicad.checks import FAIL, PASS
from aicad.core.units import mm
from aicad.kernel.measure import _result, sweep_samples
from aicad.levels import Level, parse

SHOWN = 5  # failing poses named in a failure's message


def _touch(s, clear: float) -> bool:
    if s.distance > clear or s.slack:
        return False
    second = s.recheck() if s.recheck is not None else None
    return second is None or second <= clear


def run_poses(node, decl, call):
    """Every pose of `decl.sweep`, read at the call's form."""
    sweep = decl.sweep
    heavy = parse(call.level) >= Level.HEAVY
    skipped: list = []
    samples = sweep_samples(node, sweep, skipped, prune=not heavy, travels={})
    clear = sweep.clear.value
    labels = [label for label, _ in sweep.steps]
    failing: dict = {}
    for s in samples:
        if s.label not in failing and _touch(s, clear):
            failing[s.label] = s
    n, what = len(labels), decl.what
    plural = what + ("s" if n != 1 else "")
    form = "every pair read exactly" if heavy else "pairs past the margin skipped, the nearest read exactly"
    expected = f"all {n} {plural} clear (> {sweep.clear})"
    if failing:
        bad = [failing[label] for label in labels if label in failing]
        first = bad[0]
        named = "; ".join(f"{s.label}: {s.a} and {s.b} touch or overlap" for s in bad[:SHOWN])
        more = f"; and {len(bad) - SHOWN} more" if len(bad) > SHOWN else ""
        return _result(node, decl, FAIL, f"{n - len(bad)} of {n} {plural} clear; {named}{more}: {sweep.fix or 'move them apart'}",
                       first.distance * mm, expected, code=sweep.code or None, location=first.location)
    near = min((s for s in samples if s.distance > clear), key=lambda s: s.distance, default=None)
    if near is None:
        return _result(node, decl, PASS, f"all {n} {plural} clear ({form}): every pair's moved boxes more than the "
                       f"margin apart at every {what}", None, expected)
    closest = (near.a, near.b, near.distance * mm, near.label)
    return _result(node, decl, PASS, f"all {n} {plural} clear ({form}); closest {near.a} and {near.b}, "
                   f"{near.distance * mm} at {near.label}", near.distance * mm, expected, location=near.location,
                   closest=closest)
