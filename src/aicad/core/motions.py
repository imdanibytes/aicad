"""Motions (D1, G2a, G2b): how a unit moves for a sweep or a reach. A `Shift` is a straight line (`Roll` along a
`mech.Slide`), a `Spin` a turn in the unit's own frame, a `Rotate` a turn about a port's axis (`mech.Swing`), a `Planar` a
turn in a linkage's plane, `Composed` motions in order; a `Moved` is a set of parts at another position and `combine`
joins several into one. `aicad.checks` re-exports them.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Spin:
    """A unit's motion in its own frame (G2a): turned `turn` degrees about its own z axis through its own origin
    (right-handed), then shifted `shift` (mm) along its own x, y and z: a gear or a worm turning on its axis, a
    rack sliding along its pitch line, wherever the assembly placed it. `carrier`, a direct child:
    the motion is in that unit's frame instead, so a part carried by a train member (a carriage on a rack) moves
    as the member does."""

    turn: float = 0.0
    shift: tuple = (0.0, 0.0, 0.0)
    carrier: object = None


@dataclass(frozen=True)
class Shift:
    """A straight-line motion (D1): a unit moved `vector` (mm) in the checking assembly's own axes, wherever it was
    placed: a carriage along its rods (`mech.Slide`), a part moved out of a tool's way (`reach(..., at=)`). `frame`
    (A1): the assembly whose axes `vector` is in instead, a `mech` motion's own (its part's assembly); the kernel
    applies that assembly's placement. Not compared: a shift equals another of the same vector."""

    vector: tuple = (0.0, 0.0, 0.0)
    frame: object = field(default=None, compare=False)


@dataclass(frozen=True)
class Roll(Shift):
    """A drag chain's motion on its slide (`mech.Slide.half`): `vector` its bend's, half the slide's
    travel (a fixed end at mid-stroke: igus), so a reader that moves the chain rigidly moves its bend right; the
    kernel's sweeps and `reach(at=)` re-solve the whole chain instead, its moving end moved twice `vector` along its
    runs (its re-solver, `aicad.flexible`). Never summed with a `Shift` (`sum_shifts`)."""


@dataclass(frozen=True)
class Rotate:
    """A rotation (G2b, `mech.Swing`): its unit turned `degrees` about the axis of `about` (a frame or datum port of
    a direct child: through its origin, along its n, right-handed), resolved by the kernel on the placed model."""

    about: object = None
    degrees: float = 0.0


@dataclass(frozen=True)
class Planar:
    """A link's motion in its plane (the folding chair, `mech.Linkage`): its unit turned `turn` degrees about the
    axis through `origin` along `normal` (right-handed), then shifted `shift` (mm), all in the axes of `frame` (the
    linkage's assembly; the kernel applies its placement, as a `Shift`'s)."""

    turn: float = 0.0
    shift: tuple = (0.0, 0.0, 0.0)
    origin: tuple = (0.0, 0.0, 0.0)
    normal: tuple = (0.0, 0.0, 1.0)
    frame: object = field(default=None, compare=False)


@dataclass(frozen=True)
class Composed:
    """Motions applied in order (G2b, `reach(at=[...])`: a unit moved by two positions)."""

    motions: tuple = ()


def combine(moveds) -> "Moved":
    """Several `Moved`s as one (G2b): each unit moved by every one that moves it, its turns (a `Rotate`, a `Spin`)
    first, in list order, then its `Shift`s summed: a swing's angle is about its axis as built, and the axis' owner
    rides the same slide, so the list's order never matters (a shift listed first moved the unit off
    the axis it then turned about). The labels joined by " and ", the `mech` motions each came from kept (A1 final
    `Moved.motions`). A unit inside a sub-assembly another of them moves (an axis' carriage on a gantry: R1
    as `mech`'s grid since b78c6d0f) takes that sub-assembly's motion too, with its own: the kernel gives a
    unit's own motion precedence over its sub-assembly's, so the gantry's alone was dropped. When a sub-assembly above
    it turns (a slide inside a swinging arm), each level's motion is applied in turn, its own first: its
    slide's shift is along the arm as built, then the arm turns it (applied after the arm's turn, it moved along the
    slide's direction as built, the arm's turn left out of it)."""
    order, own, seq = [], {}, 0
    for moved in moveds:
        for unit, motion in moved.moves:
            if id(unit) not in own:
                order.append(unit)
                own[id(unit)] = []
            for m in motion.motions if isinstance(motion, Composed) else (motion,):
                own[id(unit)].append((seq, m))
                seq += 1

    def split(level) -> tuple:
        ms = [m for _, m in sorted(level, key=lambda x: x[0])]  # in list order
        return [m for m in ms if not isinstance(m, Shift)], [m for m in ms if isinstance(m, Shift)]

    def motion(unit):
        levels, holder = [list(own[id(unit)])], getattr(unit, "owner", None)
        while holder is not None:  # each sub-assembly above it that one of them moves
            levels.append(list(own.get(id(holder), [])))
            holder = getattr(holder, "owner", None)
        if any(split(level)[0] for level in levels[1:]):  # a turning sub-assembly above: level by level
            parts = tuple(m for level in levels for turns, shifts in (split(level),)
                          for m in (*turns, *sum_shifts(shifts)))
        else:
            turns, shifts = split([m for level in levels for m in level])
            parts = (*turns, *sum_shifts(shifts))
        return parts[0] if len(parts) == 1 else Composed(parts)

    return Moved(" and ".join(m.label for m in moveds), tuple((u, motion(u)) for u in order),
                 tuple(dict.fromkeys(m for moved in moveds for m in moved.motions)))


def sum_shifts(shifts) -> tuple:
    """`Shift`s summed per frame, one each, in the order their frames first come (A1: shifts sum only within one
    frame; two sub-assemblies' axes may differ, so theirs stay apart, composed). `combine`'s and `mech`'s grid's."""
    frames = {}
    for sh in shifts:
        key = (id(sh.frame), type(sh))  # a chain's Roll is re-solved, never summed into a rigid Shift
        had = frames.get(key)
        frames[key] = sh if had is None else type(sh)(tuple(a + b for a, b in zip(had.vector, sh.vector)),
                                                      frame=sh.frame)
    return tuple(frames.values())


class Settles:
    """A motion whose parts settle back once a part holding them off is taken off (GitHub #73: a cam's followers
    drop onto their seats with its shaft out, their springs pushing them there). `settled(off)`: the moves that seat
    them, `((part, motion), ...)` as a `Moved`'s, with `off(part)` telling whether a part is off; `()` while nothing
    has let them go. A build order reads them under each state it tries (`kernel.settle`), from the motions its
    assembly holds as attributes."""

    def settled(self, off) -> tuple:
        return ()


@dataclass(frozen=True, eq=False)
class Moved:
    """Parts at another position (D1, `reach(..., at=)`): `moves` `((unit, motion), ...)`, each motion a `Shift`, a
    `Spin`, a `Rotate`, a `Planar` (`mech.Linkage`) or a `Composed` (G2b), as a sweep's step's; `label` says where (`"carriage at 70mm"`).
    `mech.Slide.to(position)` and `mech.Swing.to(angle)` make one. `motions`: the `mech` motions it
    comes from (`combine`: each one's), which the kernel holds to the export rule as `turns` does; the parts a
    hand-made one moves are named, each a direct child or exported up to one."""

    label: str
    moves: tuple
    motions: tuple = ()
