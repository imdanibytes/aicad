"""What a motion keeps of its ties (one motion state, W2 spec §2.1), apart from `mech.tie` itself (`kits.mech.tie`,
which reads the motion classes): the motions a check has read and the build pose each motion's parts stand at (a
swing's or a slide's where it is made, a linkage's or a cam drive's where `place()` stood them; both refuse a later
tie that moves them), a tied motion's root, and `to()` of a whole tied family. The motion classes import this module;
it imports none of them.

Pure Python: never imports OCP or `aicad.kernel`."""
import contextlib
import weakref

from aicad.checks import Moved
from aicad.mechanism import Mech

TOL = 1e-9  # how far a tied motion's own value may lie past its root's range, through its ties
# the motions a check has read (`kinematics()`), and the build pose each motion's parts stand at (a swing's or a
# slide's `at` as made, a linkage's or a cam drive's where `place()` stood them): kept beside the motions, not on them,
# so a motion's own state (what a declaration records) is only what it declares
READ: "weakref.WeakSet" = weakref.WeakSet()
STOOD: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()
_PEEKING = [0]  # inside `peeking()`: `read` marks nothing


def read(motion) -> None:
    """Mark `motion` read by a check (its `kinematics()`): a tie made after it is refused. Not inside `peeking()`."""
    if not _PEEKING[0]:
        READ.add(motion)


@contextlib.contextmanager
def peeking():
    """A sweep looking over every motion of an assembly for those riding on its own (`sweep_build._riders`): the
    `kinematics()` it reads mark none read, so an unrelated motion may still be tied; it marks those it takes."""
    _PEEKING[0] += 1
    try:
        yield
    finally:
        _PEEKING[0] -= 1


def stood(motion) -> None:
    """Record that `motion`'s parts stand at its build pose `motion.at` (a swing or a slide as made, with its own `at`
    or range; a linkage or a cam drive when `place()` stands them): a tie moving it is refused. Nothing for a swing of
    range=None and no `at` (its tie gives it its build angle)."""
    if motion.at is not None:
        STOOD[motion] = motion.at


def root(motion) -> tuple:
    """`(root, ratio, phase)`: the free motion `motion` (a tieable one) is tied down from, and `motion`'s coordinate as
    `ratio * root's + phase` (itself, 1, 0 when untied)."""
    r, p = 1.0, 0.0
    while motion.tie is not None:
        t = motion.tie
        r, p = r * t.ratio, r * t.phase + p  # motion = r * driven + p, and driven = t.ratio * driver + t.phase
        motion = t.driver
    return motion, r, p


def family_to(motion, value: float, moved: Moved, error) -> Moved:
    """`motion.to(value)` with its tied family (`Mech`): every motion tied to it, up and down, at the pose `value`
    puts it in; `moved` (its own) unchanged when it has none. `error(message)`: its kit's refusal."""
    if motion.tie is None and not motion.ties:
        return moved
    top, r, p = root(motion)
    if top.lo is None:  # a swing of range=None tied to nothing: its family has no range to be posed over
        raise error(top.unranged(f"{motion.label(value)}, tied to it,"))
    q = (value - p) / r
    if not top.lo - TOL <= q <= top.hi + TOL:
        raise error(f"{motion.label(value)} puts {top.label(q)}, which it is tied to, outside its range {top.lo:g} "
                    f"to {top.hi:g}{top.tie_unit}")
    mech = Mech(None, (top,))
    got = mech.moves((q,))
    return Moved(moved.label, got.moves, tuple(k.motion for k in mech.kinds))
