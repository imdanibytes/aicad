"""The mechanism (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.1-2.2, E1): an
assembly and the motions it names, as coordinates, bodies and poses, behind one protocol.

Each motion a check takes (`mech.Slide`, `Swing`, `Follower`, `Linkage`, `Train`; a gear pair and a planetary as
`turns_ok` calls them) gives its `MotionKind` by `kinematics()`: its `coordinates()` (the degrees of freedom it adds,
each with a range and a unit), its `bodies()` (the units that move together, each on a coordinate or dependent on
it: a follower solved against its swing, a linkage's links, a train's driven members), `moves(values)` (a `Moved`:
every body at those values), `rates()`, `touching()`, and `sweep(...)`, the kernel's declaration for `turns`.

    mechanism = Mech(self, [slide])
    mechanism.coordinates               # (Coordinate('carriage', 0.0, 60.0, 0.0, 'mm', ...),)
    mechanism.moves((30.0,))            # == slide.to(30 * mm), a Moved
    for pose in mechanism.poses():      # each coordinate's samples, both ends
        pose.q, pose.label, pose.moved

The spec's `Mechanism` and `Pose` are `Mech` and `Posed` here: `flex.Mechanism` (a compliant mechanism) and
`aicad.Pose` (a placement) hold those names, and a public class name names one class (`tests/architecture`).

Pure Python: never imports OCP or `aicad.kernel` (as `core.motions`)."""
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Protocol, runtime_checkable

from aicad.core.motions import Moved, combine
from aicad.errors import AicadError


class MechanismError(AicadError):
    code = "bad-mechanism"


@dataclass(frozen=True)
class Coordinate:
    """One degree of freedom: `name` (the moving part's, or the linkage's), from `lo` to `hi` (mm or deg, `unit`),
    built at `at`. `default_steps`: the samples a sweep takes over it (both ends: one more). `sampled`: a gear's
    turn, sampled `default_steps` times over one `period` from where it is built, the period's end being its start
    (the kernel checks the samples only); otherwise a range, swept continuously."""

    name: str
    lo: float
    hi: float
    at: float
    unit: str  # "mm" | "deg"
    default_steps: int
    sampled: bool = False
    period: float | None = None

    def samples(self, steps: int | None = None, over: float | None = None) -> tuple:
        """Where a sweep samples it, in order: a range's `steps + 1` positions from `lo` to `hi` (`over`: from `at`,
        that far, negative the other way); a sampled one's `steps` positions over one period from `at` (`over`
        given: that far, its end included), as `mech.turns_ok`'s builders sample."""
        n = self.default_steps if steps is None else steps
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise MechanismError(f"steps: expected a whole number of steps, at least 1, got {n!r}")
        if self.sampled:
            span = (self.hi - self.lo) if over is None else over
            return tuple(self.at + k * span / n for k in range(n + 1 if over is not None else n))
        p0, p1 = (self.lo, self.hi) if over is None else (self.at, self.at + over)
        return tuple(p0 + k / n * (p1 - p0) for k in range(n + 1))


@dataclass(frozen=True)
class Body:
    """Units that move together: `units` (leaf parts), on coordinate `coordinate` (its index in the mechanism's;
    None: on none, a follower the kernel solves), `dependent` when its pose is a function of the coordinate rather
    than the coordinate itself (a driven gear, a linkage's coupler, a drag chain's loop at half its slide)."""

    units: tuple
    coordinate: int | None
    dependent: bool = False


@dataclass(frozen=True)
class Rate:
    """How fast a body moves per unit of its coordinate: `turn` degrees, and `shift` mm at its axis (a point at
    reach r from it moves at most shift + turn·r·pi/180). `about`: the axis (a port) a turn is about, when it is one
    fixed axis (a swing's); `plane`: `(origin, normal, frame)` when the body moves in a plane (a linkage's links),
    its turn about the normal and its frame's origin shifting in the plane."""

    turn: float = 0.0
    shift: float = 0.0
    about: object = None
    plane: tuple | None = None


@dataclass(frozen=True, eq=False)
class Posed:
    """The mechanism at coordinate values `q`: `label` says where, `moved` moves every body there."""

    q: tuple
    label: str
    moved: Moved


@runtime_checkable
class MotionKind(Protocol):
    """What a motion gives a `Mech` (`motion.kinematics()`). `motion` is the declaration it adapts; `word`
    names its kind in refusals ("slide", "swing", ...)."""

    motion: object
    word: str

    def kinematics(self) -> "MotionKind": ...
    def coordinates(self) -> tuple: ...
    def bodies(self) -> tuple: ...
    def moves(self, values: tuple) -> Moved: ...
    def label(self, values: tuple) -> str: ...
    def rates(self) -> tuple: ...  # one per body, a `Rate` or None (sampled only: no bound)
    def touching(self) -> tuple: ...  # unit pairs that touch by design, never swept
    def bearing(self) -> tuple: ...  # unit pairs swept but forgiven where they bear at a range end (a linkage's rides)
    def rides(self) -> tuple: ...  # units it touches by design: neither moving nor still
    def units(self, assembly) -> tuple: ...  # the units a sweep of `assembly` measures, by the kit's rule
    def check_args(self, given: dict, source) -> None: ...
    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None,
              source=None): ...


class Mech:
    """`Mech(assembly, motions, *, source=None)`: the motions (each `kinematics()`: a `mech` motion, or a
    `MotionKind` itself) of `assembly`. Read lazily: making one validates nothing, so a check's own refusals come
    first, in their order."""

    def __init__(self, assembly, motions, *, source=None):
        self.assembly, self.source = assembly, source
        self.kinds = tuple(m.kinematics() for m in motions)

    def __repr__(self) -> str:
        return f"Mech({', '.join(type(k.motion).__name__ for k in self.kinds)})"

    @cached_property
    def _offsets(self) -> tuple:
        out, n = [], 0
        for k in self.kinds:
            out.append(n)
            n += len(k.coordinates())
        return tuple(out)

    @cached_property
    def coordinates(self) -> tuple:
        return tuple(c for k in self.kinds for c in k.coordinates())

    @cached_property
    def bodies(self) -> tuple:
        """Every kind's bodies, their coordinates indexed in the mechanism's."""
        return tuple(b if b.coordinate is None else replace(b, coordinate=b.coordinate + off)
                     for k, off in zip(self.kinds, self._offsets) for b in k.bodies())

    @cached_property
    def touching(self) -> tuple:
        return tuple(p for k in self.kinds for p in k.touching())

    @cached_property
    def bearing(self) -> tuple:
        return tuple(p for k in self.kinds for p in k.bearing())

    @cached_property
    def still(self) -> tuple:
        """The units of the assembly in no body and ridden by no motion."""
        if not self.kinds:
            return ()
        skip = {id(u) for b in self.bodies for u in b.units} | {id(u) for k in self.kinds for u in k.rides()}
        return tuple(u for u in self.kinds[0].units(self.assembly) if id(u) not in skip)

    @property
    def built(self) -> tuple:
        """The coordinates where the assembly is built."""
        return tuple(c.at for c in self.coordinates)

    def _values(self, q) -> list:
        q = tuple(q)
        if len(q) != len(self.coordinates):
            raise MechanismError(f"moves: expected {len(self.coordinates)} coordinate values "
                                 f"({', '.join(c.name for c in self.coordinates)}), got {len(q)}")
        return [(k, q[off:off + len(k.coordinates())]) for k, off in zip(self.kinds, self._offsets)
                if k.coordinates()]  # a kind with none (a follower) is solved by the kernel

    def moves(self, q) -> Moved:
        """Every body at coordinate values `q`: one kind's own `moves`, several `combine`d (each unit by every
        kind that moves it, nested levels as `combine` composes them), labelled each in turn."""
        parts = [k.moves(v) for k, v in self._values(q)]
        if len(parts) == 1:
            return parts[0]
        joined = combine(parts)
        return Moved(", ".join(p.label for p in parts), joined.moves, joined.motions)

    def label(self, q) -> str:
        return ", ".join(k.label(v) for k, v in self._values(q))

    def poses(self, over=None, steps=None) -> tuple:
        """The sampler (spec §2.2): one coordinate's samples (`Coordinate.samples`: both ends of a range); several:
        each coordinate's line in turn, the others where they are built. `over` (one coordinate only): from where it
        is built, that far."""
        cs = self.coordinates
        if over is not None and len(cs) != 1:
            raise MechanismError(f"poses over: for one coordinate, got {len(cs)}")
        built, out = self.built, []
        for i, c in enumerate(cs):
            for v in c.samples(steps, over):
                q = (*built[:i], v, *built[i + 1:])
                moved = self.moves(q)
                out.append(Posed(q, moved.label, moved))
        return tuple(out)

    def sweep(self, *, steps=None, over=None, also=None, allow=None, name=None):
        """The kernel's declaration for `mech.turns_ok`: the first kind's own sweep, the others (a list's other
        slides, a swing's followers) given with it."""
        if not self.kinds:
            raise MechanismError("sweep: a mechanism of no motions")
        first, *others = self.kinds
        return first.sweep(self.assembly, others=tuple(others), steps=steps, over=over, also=also, allow=allow,
                           name=name, source=self.source)
