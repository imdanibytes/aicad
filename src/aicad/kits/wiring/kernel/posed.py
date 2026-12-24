"""E2 (engine spec §2.2): how `cables_ok`'s `by=` motions move a waypoint, read from the mechanism (`aicad.mechanism.
Mech`) and never from the motions' kinds: each motion one coordinate, each waypoint on the body of each kind that moves
it (`Mech.body_of`), that body's own motion at a coordinate value its pose (`Mech.motion_at`).

A body that turns about one fixed axis a degree a degree (a swing's) is a `("turn", origin, axis)`, and one that
shifts a millimetre a millimetre with no turn (a slide's) a `("shift", world vector)`: the sampler's closed forms
(`cables.path`), as W1 laid them, taken only when no kind moving the waypoint is nested (`Mech.depth`: a slide riding
a swinging arm shifts along the arm as it is turned, not along its built world vector). Any other (a linkage's links,
turning and shifting in their plane; anything another kind carries) is a `("pose", PoseTable, rank)`: its world transform tabulated over its coordinate (`PoseTable`),
`rank` its order (the innermost kind first, `Mech.carriers`: the lamp's upper arm turns its head within the elbow
block before the lower arm carries the block). A waypoint moved by any such pose has every one of its moves as poses,
so they compose in that order.

All lengths mm, angles deg."""
import numpy as np

from aicad.kits.wiring.kernel.shared import _store
from aicad.kits.wiring.path import PoseTable
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.measure import _motion_trsf
from aicad.mechanism import Mech


def mechanism(node: Built, motions):
    """The `Mech` of `motions` (by=) in `node`'s assembly: one per run and motions."""
    cache = _store(node).setdefault("mechanisms", {})
    key = tuple(id(m) for m in motions)
    got = cache.get(key)
    if got is None or any(a is not b for a, b in zip(got[0], motions)):
        got = cache[key] = (tuple(motions), Mech(node.part, motions))
    return got[1]


def unit(motion) -> str:
    """The unit of `motion`'s coordinate ("mm" along a slide, "deg" of a swing's or a linkage's drive)."""
    return motion.kinematics().coordinates()[0].unit


def _table(node: Built, mech, k: int, b: int) -> PoseTable:
    """Body `b` of motion `k`'s world transform over its coordinate (one per run)."""
    cache = _store(node).setdefault("pose tables", {})
    key = (id(node), id(mech.kinds[k].motion), b)
    got = cache.get(key)
    if got is None:
        c = mech.coordinates[k]

        def world(v: float) -> np.ndarray:
            t = _motion_trsf(node, mech.motion_at(k, b, (v,)))
            return np.array([[t.Value(i, j) for j in range(1, 5)] for i in range(1, 4)], dtype=float)

        got = cache[key] = PoseTable(key, world, c.lo, c.hi, c.at)
    return got


def moves(node: Built, mech, bodies: dict) -> dict:
    """`{k: move}` for a waypoint that motion `k` moves as its body `bodies[k]` (`stop_moves`): a turn or a shift where
    each is one (see the module), else every one of them a pose, ranked."""
    if any(mech.depth(k) > 0 for k in bodies):  # a nested one: its turn or shift is within its carrier's pose
        return _poses(node, mech, bodies)
    fast, cache = {}, _store(node).setdefault("fast moves", {})
    for k, b in bodies.items():
        key = (id(mech.kinds[k].motion), b)
        if key in cache:
            if cache[key][0] is mech.kinds[k].motion and cache[key][1] is not None:
                fast[k] = cache[key][1]
            continue
        before = len(fast)
        rate = mech.kinds[k].rates()[b]
        if rate is not None and rate.plane is None and rate.about is not None and rate.turn == 1.0 \
                and rate.shift == 0.0:
            frame = port_frame(node, rate.about)
            fast[k] = ("turn", tuple(frame.origin), tuple(frame.n))
        elif rate is not None and rate.plane is None and rate.about is None and rate.turn == 0.0 \
                and rate.shift == 1.0:
            v = _motion_trsf(node, mech.motion_at(k, b, (mech.coordinates[k].at + 1.0,))).TranslationPart()
            fast[k] = ("shift", (v.X(), v.Y(), v.Z()))
        cache[key] = (mech.kinds[k].motion, fast[k] if len(fast) > before else None)
    if len(fast) == len(bodies):
        return fast
    return _poses(node, mech, bodies)


def _poses(node: Built, mech, bodies: dict) -> dict:
    """Every move of a waypoint a pose, ranked the innermost first."""
    return {k: ("pose", _table(node, mech, k, b), (-mech.depth(k), k)) for k, b in bodies.items()}
