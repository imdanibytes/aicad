"""The mechanism: an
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

**Ties** (W2, `mech.tie`): a motion tied to another moves with it, `ratio * driver + phase`. A mechanism closes over
ties (every motion tied to a given one, up to its root and down every tie, joins `kinds` once), and its `coordinates`
are the free ones only, each root's: `values(q)` gives every kind its own value at free values `q` (a tie of a tie
composed), and `moves`, `poses`, `label` (the free coordinates named; `ties_text` the tied) read through it.
`free_of(i)` and `family(f)` say which free coordinate moves a kind, and which kinds move along one.

The spec's `Mechanism` and `Pose` are `Mech` and `Posed` here: `flex.Mechanism` (a compliant mechanism) and
`aicad.Pose` (a placement) hold those names, and a public class name names one class (`tests/architecture`).

Pure Python: never imports OCP or `aicad.kernel` (as `core.motions`)."""
import math
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Protocol, runtime_checkable

from aicad.core.declaration import short_name
from aicad.core.graph import bad_check_args
from aicad.core.motions import Composed, Moved, combine
from aicad.core.part import Port, export_target
from aicad.core.units import Quantity, value_text
from aicad.errors import AicadError


class MechanismError(AicadError):
    code = "bad-mechanism"


def _composed(motions):
    """Motions in order as one: each `Composed` flattened, one alone as itself."""
    flat = tuple(x for m in motions for x in (m.motions if isinstance(m, Composed) else (m,)))
    return flat[0] if len(flat) == 1 else Composed(flat)


def _closed(kinds) -> tuple:
    """`kinds`, then every motion tied to one of them (W2 spec §2.2): up to its root (`.tie`) and down every `.ties`,
    each once by identity of its motion, in the order found."""
    out, seen, k = list(kinds), {id(k.motion) for k in kinds}, 0
    while k < len(out):
        t = out[k].tie
        for m in ((t.driver,) if t is not None else ()) + tuple(x.driven for x in out[k].ties):
            if id(m) not in seen:
                seen.add(id(m))
                out.append(m.kinematics())
        k += 1
    return tuple(out)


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


def motion_of(value, what: str, source):
    """A motion as a check takes it (A1 spec §2): a motion port (`self.x.travel`) as the motion it exports
    (`core.part.export_target`); a part port is refused (a motion was wanted); anything else as it is."""
    if isinstance(value, Port) and value.kind == "motion":
        return export_target(value)
    if isinstance(value, Port) and value.kind == "part":
        raise bad_check_args(f"{what}: {value} is a part port; give a motion: the sub-assembly's motion port "
                             f"(self.port(\"travel\", slide) in its build(), then "
                             f"self.{short_name(value.owner)}.travel)", source)
    return value


class LinearMotion:
    """A motion along a straight line (`mech.Slide`), as a check that poses it itself reads it (`stiffness_ok`'s `by=`):
    `part` moves along `vector`, a direction in the axes of the assembly holding it, from `lo` to `hi` (mm), built at
    `at`."""

    part: object
    vector: tuple
    lo: float
    hi: float
    at: float

    def carries(self, part, top) -> bool:
        """Whether it moves `part`, found below the assembly `top`."""
        raise NotImplementedError(f"{type(self).__name__} says not what it carries")  # builtin-ok: a kit's bug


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
    @property
    def tie(self): ...  # W2: the tie its motion follows (`mech.tie`), else None
    @property
    def ties(self) -> tuple: ...  # W2: the ties its motion drives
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
    def joints(self) -> tuple: ...  # what joins its bodies, `(reading, motion)` each (`RigidSweep.joints`)
    def check_args(self, given: dict, source) -> None: ...
    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None,
              source=None): ...


class Mech:
    """`Mech(assembly, motions, *, source=None)`: the motions (each `kinematics()`: a `mech` motion, or a
    `MotionKind` itself) of `assembly`. Read lazily: making one validates nothing, so a check's own refusals come
    first, in their order."""

    def __init__(self, assembly, motions, *, source=None):
        self.assembly, self.source = assembly, source
        given = tuple(m.kinematics() for m in motions)
        self.given = len(given)  # the kinds named (`kinds[:given]`); the rest joined through their ties
        self.kinds = _closed(given)

    def __repr__(self) -> str:
        return f"Mech({', '.join(type(k.motion).__name__ for k in self.kinds)})"

    @cached_property
    def _map(self) -> tuple:
        """Per kind, per coordinate of its own, `(f, ratio, phase)`: its value is `ratio * q[f] + phase` at free values
        `q` (W2 spec §2.2); an untied kind's own coordinates are free, `(f, None, None)`, each read as it is. A tie
        of a tie composes (`ratio * (r * q + p) + phase`)."""
        out, n = [None] * len(self.kinds), 0
        index = {}
        for i, k in enumerate(self.kinds):
            index.setdefault(id(k.motion), i)

        def of(i):
            if out[i] is not None:
                return out[i]
            k = self.kinds[i]
            t = k.tie
            if t is None:
                return None
            (f, r, p), = of(index[id(t.driver)])
            r, p = (1.0, 0.0) if r is None else (r, p)
            out[i] = ((f, r * t.ratio, p * t.ratio + t.phase),)
            return out[i]

        for i, k in enumerate(self.kinds):  # the free ones first, numbered in the kinds' order
            if k.tie is None:
                out[i] = tuple((n + j, None, None) for j in range(len(k.coordinates())))
                n += len(out[i])
        for i in range(len(self.kinds)):
            of(i)
        return tuple(out)

    @cached_property
    def coordinates(self) -> tuple:
        """The free coordinates: each untied kind's own (a tied kind's moves along its root's, W2 spec §2.2)."""
        return tuple(c for k in self.kinds if k.tie is None for c in k.coordinates())

    @cached_property
    def tied(self) -> tuple:
        """The ties among the kinds (each tied kind's, in the kinds' order): () for a mechanism of free motions."""
        return tuple(t for k in self.kinds for t in (k.tie,) if t is not None)

    def ties_text(self) -> str:
        """`with intake cams at 0.5x + -20deg`: the tied motions as they follow their drivers ('' when none)."""
        return "with " + ", ".join(t.text() for t in self.tied) if self.tied else ""

    def free_of(self, i: int) -> int | None:
        """The free coordinate kind `i` moves along (its own, or its root's through its ties); None for a kind with no
        coordinate (a follower, solved by the kernel)."""
        got = self._map[i]
        return got[0][0] if got else None

    def root_of(self, f: int) -> int:
        """The kind whose own coordinate is free coordinate `f` (the root of its family)."""
        return next(i for i, got in enumerate(self._map) if any(g[0] == f and g[1] is None for g in got))

    def ratio(self, i: int) -> float:
        """Kind `i`'s own coordinate per unit of the free coordinate it moves along (its ties' ratios composed; 1 for
        a free one): how much faster than the free coordinate its bodies' rates run."""
        got = self._map[i]
        return 1.0 if not got or got[0][1] is None else got[0][1]

    def family(self, f: int) -> tuple:
        """The kind indices moved along free coordinate `f`: its own kind and every kind tied down from it."""
        return tuple(i for i, got in enumerate(self._map) if any(g[0] == f for g in got))

    def values(self, q) -> tuple:
        """Each kind's own coordinate values at free values `q` (a tuple per kind: () for a kind with none)."""
        q = tuple(q)
        if len(q) != len(self.coordinates):
            raise MechanismError(f"moves: expected {len(self.coordinates)} coordinate values "
                                 f"({', '.join(c.name for c in self.coordinates)}), got {len(q)}")
        return tuple(tuple(q[f] if r is None else r * q[f] + p for f, r, p in got) for got in self._map)

    def standing(self, pose, what: str, source) -> tuple:
        """The free values where `pose` (`{motion: value}`) stands the mechanism: each motion's value read back
        through its tie to its free coordinate (`value = ratio * q + phase`), every free coordinate not named where it
        is built. Refused, `what` naming the pose: a motion not among the mechanism's, a value of the wrong unit, two
        values of one free coordinate that disagree, a value past its range."""
        if not isinstance(pose, dict):
            raise bad_check_args(f"{what} is {value_text(pose)}, expected a dict of motion to value "
                                 "({self.shoulder: 90*deg})", source)
        q, given = list(self.built), {}
        for motion, value in pose.items():
            i = next((i for i, kind in enumerate(self.kinds) if kind.motion is motion), None)
            if i is None or not self.kinds[i].coordinates():
                raise bad_check_args(f"{what} names {value_text(motion)}, which is no motion of these (or of their "
                                     "ties) with a value of its own: give the motions it names in the list", source)
            c = self.kinds[i].coordinates()[0]
            dim = "angle" if c.unit == "deg" else "length"
            if not isinstance(value, Quantity) or value.dim != dim:
                raise bad_check_args(f"{what} gives {c.name} {value_text(value)}, expected "
                                     f"{'an' if dim == 'angle' else 'a'} {dim} (its coordinate is in {c.unit})", source)
            (f, r, p), = self._map[i]
            v, free = value.value if r is None else (value.value - p) / r, self.coordinates[f]
            if not free.lo - 1e-9 <= v <= free.hi + 1e-9:
                raise bad_check_args(f"{what} puts {free.name} at {v:g}{free.unit}, outside its range {free.lo:g} to "
                                     f"{free.hi:g}{free.unit}", source)
            if f in given and abs(given[f] - v) > 1e-9:
                raise bad_check_args(f"{what} puts {free.name} at {given[f]:g} and at {v:g} (two motions of one tied "
                                     "family that disagree)", source)
            given[f] = q[f] = v
        return tuple(q)

    @cached_property
    def bodies(self) -> tuple:
        """Every kind's bodies, their coordinates indexed in the mechanism's."""
        return tuple(b if b.coordinate is None else replace(b, coordinate=got[b.coordinate][0],
                                                           dependent=b.dependent or got[b.coordinate][1] is not None)
                     for k, got in zip(self.kinds, self._map) for b in k.bodies())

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
        """The free coordinates where the assembly is built (a tied kind's own is its tie's of its root's)."""
        return tuple(c.at for c in self.coordinates)

    def _values(self, q) -> list:
        """`[(kind, its own values)]` at free values `q`, for each kind with a coordinate (a kind with none, a
        follower, is solved by the kernel)."""
        return [(k, v) for k, v in zip(self.kinds, self.values(q)) if v]

    def _free(self, kind) -> bool:
        """Whether `kind` (one of `kinds`) names a free coordinate: untied, with one."""
        return kind.tie is None and bool(kind.coordinates())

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
        return [self._own(k, v) if v else None for k, v in zip(self.kinds, self.values(q))]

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
        values = self._values(q)
        parts = [k.moves(v) for k, v in values]
        if len(parts) == 1:
            return parts[0]
        label = ", ".join(p.label for (k, _), p in zip(values, parts) if self._free(k))  # the free coordinates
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

    def grid_values(self, i: int, lines: int) -> tuple:
        """Free coordinate `i`'s values on a grid of `lines` intervals over its range, both ends, and where it is
        built."""
        c = self.coordinates[i]
        return tuple(sorted({*(c.lo + k / lines * (c.hi - c.lo) for k in range(lines + 1)), c.at}))

    def label(self, q) -> str:
        """Where the free coordinates are at `q` (the tied ones follow: `ties_text`)."""
        return ", ".join(k.label(v) for k, v in self._values(q) if self._free(k))

    def lines(self, along: int, lines=None, among=None) -> tuple:
        """The fixed values of the other free coordinates for each line along free coordinate `along`: each of `among`
        (indices, default all) on its grid of `lines` intervals (`grid_values`), the rest where they are built;
        `lines` None: all where they are built (one line)."""
        among = range(len(self.coordinates)) if among is None else among
        grids = [(self.grid_values(j, lines) if lines is not None and j in among and j != along else (c.at,))
                 for j, c in enumerate(self.coordinates)]
        out = [()]
        for j, grid in enumerate(grids):
            out = [(*q, v) for q in out for v in ((None,) if j == along else grid)]
        return tuple(out)

    def poses(self, over=None, steps=None, lines=None) -> tuple:
        """The sampler (spec §2.2): one coordinate's samples (`Coordinate.samples`: both ends of a range); several:
        each free coordinate's line in turn, the others where they are built, or (`lines`: a number of intervals) on
        a grid of the others' values (`grid_values`: both ends, `lines` intervals, and where each is built). `over` (one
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
        """The kernel's declaration for `mech.turns_ok`: the first kind's own sweep, the others named (a list's other
        slides, a swing's followers) given with it; a kind tied to others sweeps its whole family (each kind's
        `sweep` reads its ties: W2 spec §2.3)."""
        if not self.kinds:
            raise MechanismError("sweep: a mechanism of no motions")
        first, *others = self.kinds[:self.given]
        made = first.sweep(self.assembly, others=tuple(others), steps=steps, over=over, also=also, allow=allow,
                           name=name, source=self.source)
        joints = tuple(j for k in self.kinds for j in k.joints())
        return made.joined(joints) if joints else made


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


def position(at, what: str, source) -> Moved:
    """The position an `at=` names (`reach`, `gap`): a `Moved` (`slide.to(70 * mm)`), a mechanism's pose
    (`Mech.poses()`) or a list of `Moved`s together; anything else is refused, `what` naming the call."""
    if isinstance(at, Posed):
        return at.moved
    listed = list(at) if isinstance(at, (list, tuple)) else [at]
    if not listed or not all(isinstance(m, Moved) for m in listed):
        raise bad_check_args(f"{what} takes a position, slide.to(70*mm) (a Moved), or a list of them together, "
                             f"[x.to(105*mm), y.to(0*mm)], got {value_text(at)}", source)
    return together(listed)


def motion_named(root_part, path: str, *, what: str, code: str):
    """The motion a dotted path from the root names (`fold`, `x.travel`): a motion port's export (`render --animate`,
    `measure --clearances`). `what` the request a refusal names (`animate`, `clearances`), with `code`."""
    part, names = root_part, [p for p in path.split(".") if p]
    if not names:
        raise AicadError(f"{what} names a motion port (fold, x.travel)", code=code)
    for i, name in enumerate(names):
        last = i == len(names) - 1
        port = part.ports.get(name) if hasattr(part, "ports") else None
        if last:
            if isinstance(port, Port) and port.kind == "motion":
                return export_target(port)
            have = sorted(n for n, p in getattr(part, "ports", {}).items() if p.kind == "motion")
            raise AicadError(f"{what} {path}: {part.path} has no motion port {name!r}"
                             + (f"; it has {', '.join(have)}" if have else
                                "; export one, self.port(\"fold\", linkage), in its build()"), code=code)
        child = getattr(part, "children", {}).get(name) if hasattr(part, "children") else None
        if child is None:
            raise AicadError(f"{what} {path}: {part.path} has no child {name!r}", code=code)
        part = child
