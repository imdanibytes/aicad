"""What a motion keeps of its ties (one motion state, W2 spec §2.1), apart from `mech.tie` itself (`kits.mech.tie`,
which reads the motion classes): the motions a check has read and the build pose each `place()` stood its parts at
(both refuse a later tie), a tied motion's root, and `to()` of a whole tied family. The motion classes import this
module; it imports none of them.

Pure Python: never imports OCP or `aicad.kernel`."""
import weakref

from aicad.checks import Moved
from aicad.mechanism import Mech

TOL = 1e-9  # how far a tied motion's own value may lie past its root's range, through its ties
# the motions a check has read (`kinematics()`), and the build pose each linkage or cam drive `place()`d its parts at:
# kept beside the motions, not on them, so a motion's own state (what a declaration records) is only what it declares
READ: "weakref.WeakSet" = weakref.WeakSet()
STOOD: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def read(motion) -> None:
    """Mark `motion` read by a check (its `kinematics()`): a tie made after it is refused."""
    READ.add(motion)


def stood(motion) -> None:
    """Record that `motion.place()` stood its parts at its build pose `motion.at`: a tie moving it is refused."""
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
    q = (value - p) / r
    if not top.lo - TOL <= q <= top.hi + TOL:
        raise error(f"{motion.label(value)} puts {top.label(q)}, which it is tied to, outside its range {top.lo:g} "
                    f"to {top.hi:g}{top.tie_unit}")
    mech = Mech(None, (top,))
    got = mech.moves((q,))
    return Moved(moved.label, got.moves, tuple(k.motion for k in mech.kinds))
