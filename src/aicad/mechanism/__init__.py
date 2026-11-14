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

**Nesting** (amendment (e)): a motion rides the body of another that holds its base or every unit it moves
(`parents`: the lamp's upper linkage grounded on the elbow block its lower one moves; a swing whose part a slide
carries), and a pose moves each unit by the innermost motion first, then each that carries it (`where`, `moves`).
`poses(lines=4)` samples each coordinate's line on a grid of the others' values, as a mixed `turns_ok` sweeps them.

The spec's `Mechanism` and `Pose` are `Mech` and `Posed` here: `flex.Mechanism` (a compliant mechanism) and
`aicad.Pose` (a placement) hold those names, and a public class name names one class (`tests/architecture`).

Pure Python: never imports OCP or `aicad.kernel` (as `core.motions`)."""
import math
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Protocol, runtime_checkable

from aicad.core.motions import Composed, Moved, combine
from aicad.errors import AicadError


class MechanismError(AicadError):
    code = "bad-mechanism"


def _composed(motions):
    """Motions in order as one: each `Composed` flattened, one alone as itself."""
    flat = tuple(x for m in motions for x in (m.motions if isinstance(m, Composed) else (m,)))
    return flat[0] if len(flat) == 1 else Composed(flat)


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
    names its kind in refusals ("slide", "swing", ...). `posed`: a consumer may walk its poses itself (`cables_ok`'s
    by=, `render --animate`): a slide, a swing, a linkage, a spin; not a follower (the kernel solves it against its
    swing), a train (the kernel signs its belts) or a gear pair's sampled period."""

    motion: object
    word: str
    posed: bool  # its `moves` at any coordinate values are its bodies' rigid poses, read with no kernel solve (E2)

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
    def leaves(self, parts) -> tuple: ...  # `parts` as such units (a sub-assembly: its own parts)
    def base(self) -> tuple: ...  # the units it moves relative to (a linkage's ground, a slide's rails), or ()
    def anchored(self) -> tuple: ...  # units that stay with its base (a linkage's parts carried on its ground)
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

    @cached_property
    def parents(self) -> tuple:
        """Per kind, `(j, b)`: the body `b` of kind `j` it rides on (spec §2.1 "Nesting"), else None. A kind rides on
        the smallest body of another that holds its base (a linkage grounded on another's link, a slide whose rails
        an arm carries) or every unit it moves (a swing whose part a slide carries). Slides on slides are left to
        `combine` (their shifts sum); a ride that would close a loop is none."""
        sets = [[frozenset(id(u) for u in b.units) if b.coordinate is not None else frozenset() for b in k.bodies()]
                for k in self.kinds]
        out = [None] * len(self.kinds)
        for i, k in enumerate(self.kinds):
            base = frozenset(id(u) for u in k.base())
            own = frozenset(id(u) for b in k.bodies() if b.coordinate is not None for u in b.units)
            found = [(len(units), j, b) for j, other in enumerate(self.kinds) if j != i
                     and not (k.word == other.word == "slide") for b, units in enumerate(sets[j])
                     if units and ((base and base <= units) or (own and own <= units))]
            for _, j, b in sorted(found):
                up = j
                while up is not None and up != i:
                    up = out[up][0] if out[up] is not None else None
                if up is None:  # no loop back to i
                    out[i] = (j, b)
                    break
        return tuple(out)

    @cached_property
    def _depth(self) -> tuple:
        def depth(i):
            return 0 if self.parents[i] is None else 1 + depth(self.parents[i][0])

        return tuple(depth(i) for i in range(len(self.kinds)))

    @cached_property
    def where(self) -> dict:
        """`{id(unit): (unit, bodies)}`: for each unit some kind moves, the body of each kind that moves it (None:
        none), a kind's riders (its units, its anchored ones) in the body it rides on, and that one's in the body it
        rides on in turn."""
        out = {}
        for i, k in enumerate(self.kinds):
            for b, body in enumerate(k.bodies()):
                if body.coordinate is None:
                    continue
                for u in body.units:
                    got = out.setdefault(id(u), (u, [None] * len(self.kinds)))[1]
                    got[i] = b if got[i] is None else got[i]
        for i in sorted(range(len(self.kinds)), key=lambda i: -self._depth[i]):  # the innermost first
            if self.parents[i] is None:
                continue
            j, bj = self.parents[i]
            holders = [(j, bj)] + self._holders(j, bj, i)
            riders = [u for u, got in out.values() if got[i] is not None] + list(self.kinds[i].anchored())
            for u in riders:
                got = out.setdefault(id(u), (u, [None] * len(self.kinds)))[1]
                for m, bm in holders:
                    got[m] = bm if got[m] is None else got[m]
        return {key: (u, tuple(got)) for key, (u, got) in out.items()}

    def _holders(self, j: int, bj: int, i: int) -> list:
        """`[(m, bm)]`: per kind `m` other than `i` and `j`, its smallest body holding every unit of body `bj` of
        kind `j` (a slide stack's outer carriage holding the inner one a swing rides on: slides on slides have no
        `parents`, so a rider of the inner one inherits the outer's body here). Containment is transitive, so every
        kind that carries the parent body, however deep, is found directly."""
        parent = frozenset(id(u) for u in self.kinds[j].bodies()[bj].units)
        out = []
        for m, k in enumerate(self.kinds):
            if m in (i, j) or not parent:
                continue
            held = [(len(b.units), bm) for bm, b in enumerate(k.bodies())
                    if b.coordinate is not None and parent <= frozenset(id(u) for u in b.units)]
            if held:
                out.append((m, min(held)[1]))
        return out

    def _bodies_at(self, q) -> list:
        """Per kind, `{id(leaf): motion}` of its own moves at `q` (a sub-assembly's motion on each of its leaves, a
        leaf's own first), or None for a kind with no coordinate."""
        values = dict((id(k), v) for k, v in self._values(q))
        return [self._own(k, values[id(k)]) if id(k) in values else None for k in self.kinds]

    def _own(self, k, values) -> dict:
        """`{id(leaf): motion}`: kind `k`'s own moves at its coordinate `values`."""
        return self._by_leaf(k, k.moves(values))

    def _by_leaf(self, k, moved) -> dict:
        """`{id(leaf): motion}` of `moved` (kind `k`'s): a sub-assembly's motion on each of its leaves, a leaf's own
        first."""
        got, size = {}, {}
        for unit, motion in moved.moves:
            leaves = self._leaves.get(id(unit))
            if leaves is None:
                leaves = self._leaves[id(unit)] = k.leaves((unit,))
            for leaf in leaves:
                if len(leaves) < size.get(id(leaf), math.inf):
                    got[id(leaf)], size[id(leaf)] = motion, len(leaves)
        return got

    @cached_property
    def _kind_bodies(self) -> tuple:
        return tuple(k.bodies() for k in self.kinds)

    def body_of(self, i: int, part) -> int | None:
        """The body of kind `i` that moves `part` (E2): a unit, a part inside one, or an assembly holding units it
        moves (its first such unit's), with what rides on it (`where`); None when kind `i` does not move it."""
        node = part
        while node is not None:  # the part, or a unit above it
            got = self.where.get(id(node))
            if got is not None and got[1][i] is not None:
                return got[1][i]
            node = node.owner
        for unit in self.kinds[i].leaves((part,)):  # an assembly: its units
            got = self.where.get(id(unit))
            if got is not None and got[1][i] is not None:
                return got[1][i]
        return None

    def rider_of(self, i: int, part) -> int | None:
        """`body_of`, only where `part` rides on that body (a kind riding on it moves it, or is grounded with it)
        and is in no body of kind `i`'s own: a slide's drag chain, its own half-speed body, is not a rider."""
        b = self.body_of(i, part)
        if b is None:
            return None
        own = {id(u) for body in self._kind_bodies[i] for u in body.units}
        node = part
        while node is not None:
            if id(node) in own:
                return None
            node = node.owner
        return None if any(id(u) in own for u in self.kinds[i].leaves((part,))) else b

    def carriers(self, part) -> tuple:
        """`((kind index, body index), ...)`: every kind that moves `part` (`body_of`), the innermost first (a
        linkage grounded on another's link before that one: the order `moves` composes a unit's motions in)."""
        found = [(i, b) for i in range(len(self.kinds)) for b in (self.body_of(i, part),) if b is not None]
        return tuple(sorted(found, key=lambda ib: (-self._depth[ib[0]], ib[0])))

    def depth(self, i: int) -> int:
        """How many kinds kind `i` rides on (`parents`): 0 for one on the still body."""
        return self._depth[i]

    def motion_at(self, i: int, b: int, values):
        """Body `b` of kind `i` at that kind's coordinate `values`: its own motion from where it is built (every unit
        of a body moves alike: its first unit's), in the assembly's terms (a `Shift`, a `Rotate`, a `Planar`)."""
        body = self._kind_bodies[i][b]
        own = self._own(self.kinds[i], tuple(values))
        return own[id(body.units[0])]

    @cached_property
    def _leaves(self) -> dict:
        """`{id(unit): its leaves}`, as each kind's moves key them (read once: the same at every pose)."""
        return {}

    @cached_property
    def _firsts(self) -> tuple:
        """Per kind, each body's first unit's id (a rider moves as it does), or None (no coordinate)."""
        return tuple(tuple(id(b.units[0]) if b.coordinate is not None and b.units else None for b in k.bodies())
                     for k in self.kinds)

    def _chains(self, q, own=None) -> dict:
        """`{id(unit): (unit, ((kind index, motion), ...))}`: each moved unit's motions at `q` (or each kind's own
        moves `own`, `_by_leaf`'s), the innermost kind's first (its own turn within what carries it), then each that
        carries it outward (`where`)."""
        own = self._bodies_at(q) if own is None else own
        order = sorted(range(len(self.kinds)), key=lambda i: -self._depth[i])
        out = {}
        for key, (u, bodies) in self.where.items():
            chain = []
            for i in order:
                if bodies[i] is None or own[i] is None:
                    continue
                motion = own[i].get(key)
                if motion is None:  # a rider: the body's motion (every unit of a body moves alike)
                    motion = own[i][self._firsts[i][bodies[i]]]
                chain.append((i, motion))
            if chain:
                out[key] = (u, tuple(chain))
        return out

    def moves(self, q) -> Moved:
        """Every body at coordinate values `q`: one kind's own `moves`, several `combine`d (each unit by every
        kind that moves it, nested levels as `combine` composes them), labelled each in turn. When a kind rides on
        another's body (`parents`), each unit's motions compose from the innermost out (`_chains`): the outer moves
        the inner rigidly, the inner turns within it."""
        parts = [k.moves(v) for k, v in self._values(q)]
        if len(parts) == 1:
            return parts[0]
        label = ", ".join(p.label for p in parts)
        if not any(p is not None for p in self.parents):
            joined = combine(parts)
            return Moved(label, joined.moves, joined.motions)
        moves = tuple((u, _composed(m for _, m in chain)) for u, chain in self._chains(q).values())
        return Moved(label, moves, tuple(dict.fromkeys(m for p in parts for m in p.motions)))

    def before(self, q, i: int) -> dict:
        """`{id(unit): motion}`: each unit kind `i` moves (with what rides it), the motions of the kinds inside it
        at `q` (applied before its own: where its turn starts from), for those it has any."""
        out = {}
        for key, (_, chain) in self._chains(q).items():
            kinds = [k for k, _ in chain]
            if i in kinds and kinds.index(i) > 0:
                out[key] = _composed(m for _, m in chain[:kinds.index(i)])
        return out

    def values(self, i: int, lines: int) -> tuple:
        """Coordinate `i`'s values on a grid of `lines` intervals over its range, both ends, and where it is built."""
        c = self.coordinates[i]
        return tuple(sorted({*(c.lo + k / lines * (c.hi - c.lo) for k in range(lines + 1)), c.at}))

    def label(self, q) -> str:
        return ", ".join(k.label(v) for k, v in self._values(q))

    def lines(self, along: int, lines=None, among=None) -> tuple:
        """The fixed values of the other coordinates for each line along coordinate `along`: each of `among` (indices,
        default all) on its grid of `lines` intervals (`values`), the rest where they are built; `lines` None: all
        where they are built (one line)."""
        among = range(len(self.coordinates)) if among is None else among
        grids = [(self.values(j, lines) if lines is not None and j in among and j != along else (c.at,))
                 for j, c in enumerate(self.coordinates)]
        out = [()]
        for j, grid in enumerate(grids):
            out = [(*q, v) for q in out for v in ((None,) if j == along else grid)]
        return tuple(out)

    def poses(self, over=None, steps=None, lines=None) -> tuple:
        """The sampler (spec §2.2): one coordinate's samples (`Coordinate.samples`: both ends of a range); several:
        each coordinate's line in turn, the others where they are built, or (`lines`: a number of intervals) on a
        grid of the others' values (`values`: both ends, `lines` intervals, and where each is built). `over` (one
        coordinate only): from where it is built, that far."""
        cs = self.coordinates
        if over is not None and len(cs) != 1:
            raise MechanismError(f"poses over: for one coordinate, got {len(cs)}")
        out = []
        for i, c in enumerate(cs):
            for fixed in self.lines(i, lines):
                for v in c.samples(steps, over):
                    q = (*fixed[:i], v, *fixed[i + 1:])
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


def together(moveds) -> Moved:
    """Several positions as one (`reach(at=[...])`, `any_of`; E2), each a motion's (`slide.to(70*mm)`,
    `linkage.to(30*deg)`): where one rides on another's body (`Mech.parents`: the lamp's upper arm grounded on the
    lower's elbow block), as the mechanism's pose composes them (`Mech.moves`: what rides is carried, the innermost
    motion first), in whatever order they are listed; else `combine`d as listed. The label and motions in the
    list's order."""
    moveds = list(moveds)
    if len(moveds) == 1:
        return moveds[0]
    listed = combine(moveds)
    motions = [m.motions[0] for m in moveds if len(m.motions) == 1 and hasattr(m.motions[0], "kinematics")]
    if len(motions) != len(moveds) or len({id(m) for m in motions}) != len(motions):
        return listed  # a hand-made position, or one motion twice
    mech = Mech(None, motions)
    if all(p is None for p in mech.parents):
        return listed
    own = [mech._by_leaf(k, moved) for k, moved in zip(mech.kinds, moveds)]
    moves = tuple((u, _composed(m for _, m in chain)) for u, chain in mech._chains(None, own).values())
    return Moved(listed.label, moves, listed.motions)
