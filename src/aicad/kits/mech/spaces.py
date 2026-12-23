"""Spaces (one motion state, W2 spec §2.5; #30, #82): checks over a family of poses or configurations, each read
whole, never swept between.

- `mech.poses_ok(self, motions, at=[{motion: value, ...}, ...], names=None)`: named poses of several motions, each a
  static clash check of every pair the motions move apart.
- `mech.grid_ok(self, [a, b, ...], lines=n)`: a grid over several free coordinates (each at `n` intervals of its
  range, both ends, and where it is built), each grid point a static pose check as `poses_ok`'s (#30: an arm's
  shoulder at +90deg with its elbow at -90deg).
- `mech.Space(params={name: values, ...}, where=callable)`: a discrete product of params with a filter (every key code
  a keyway takes under its MACS), and `mech.every_ok(name, space, test, expect=...)`: an analytic `test(config)` run
  over every configuration of it, counted against what is expected, with the closest failing margin and its
  configuration (#82); with `heavy=`, each configuration's geometry built and read for overlaps at the heavy level.

**Poses and the sweep.** A pose's pairs are exactly those `mech.turns_ok(self, motions)` sweeps (its declaration is
made and read for them: the pairs of every line of a mixed list, the held bodies it re-solves, the followers it solves
on their swings), and each pose is one of the mechanism's states (`aicad.mechanism.Mech`: free coordinates, every tie
honoured: a pose may name a tied motion's value, read back through its tie to its root's). What differs is between
the poses: `turns_ok` proves every interval of every line (each pair bisected until proved apart), `poses_ok` and
`grid_ok` read the poses they name and nothing between them. A grid is the cheap look at a whole space of several
coordinates (a 2-joint arm at 5 lines is 36 poses, each one static read), where a mixed `turns_ok` sweeps each
coordinate continuously on lines of the others (proved along each line, sampled across them) and costs a sweep per
line; a clash the grid finds is real, and its pass says what it read.

**Levels** (check levels spec §3). `Poses` has a fast and a heavy form: fast reads each pose as the sweep's samples
are read (a pair whose moved boxes are past the margin skipped, one whose meshes prove it past it bounded, only a touch
and the candidates for the closest reading read by OCCT: `kernel.measure.sweep_samples(prune=True)`); heavy reads
every pair at every pose by OCCT's extrema, none skipped or bounded. Both fail only on a touch read exactly, so a
lighter form may miss nothing a heavy one finds here that a touch at a pose would show, and never invents one.
`Every` is fast alone (analytic); `EveryHeavy` (`heavy=` given) adds the heavy form, which also builds geometry.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import heapq
import itertools
import math
import weakref
from dataclasses import dataclass, field

from aicad.checks import Declaration, Measured, RigidSweep, Swept, declares
from aicad.core.graph import bad_check_args as _bad
from aicad.core.units import Quantity, is_number, value_text
from aicad.errors import caller_source
from aicad.kits.mech.checks import motion_of, turns_ok
from aicad.mechanism import Mech, MechanismError
from aicad.run_context import checking_part as _CHECKING

GRID_LINES = 4  # grid_ok's default: each coordinate at 4 intervals of its range, both ends, and where it is built
GRID_POSES = 4096  # a grid of more poses is refused: give fewer lines (or poses_ok for the ones that matter)
HEAVY_K = 3  # every_ok's heavy form: the closest failing configurations it builds (and as many passing ones)
EXPECTS = ("one", "all", "none")
TOL = 1e-9  # a margin this close to its bound counts as on it (a design point read in floats)


# ---- poses ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Poses(Declaration):
    """`mech.poses_ok` and `mech.grid_ok`'s declaration: `sweeps`, one `RigidSweep` for each set of terms among
    `turns_ok`'s lines (its clear, slack, code and fixes: a line read with its own), whose steps are the poses (no
    `between`: read at its steps alone, never bisected), their pairs every pair the motions move apart (the union of
    `turns_ok`'s lines', each once), their held bodies and followers theirs; `bears` the pairs that bear by design at
    a range end (`mech.Linkage(rides=)`, `RigidSweep.bears`), each `(sweep index, pair index, poses)`: the indices of
    the poses at which the motion it bears for stands at an end of its range, where the pair is forgiven touching or
    within `sweep_steps.BEAR` (as `turns_ok` forgives it there); `what` the words for the family ("pose", "grid
    point"). Measured by `aicad.kits.mech.kernel.poses_measured`."""

    measured_by = Measured("aicad.kits.mech.kernel.poses_measured:run_poses")
    levels = ("fast", "heavy")

    sweeps: tuple = ()
    bears: tuple = ()
    what: str = "pose"
    title: str = "poses"

    def default_name(self) -> str:
        return self.title


def _motions(motions, source) -> tuple:
    """`motions` (a motion, a motion port, or a list of them) as a tuple of motions."""
    listed = tuple(motions) if isinstance(motions, (list, tuple)) else (motions,)
    if not listed:
        raise _bad("poses: give the motions the poses move (mech.poses_ok(self, [self.shoulder, self.elbow], at=...))",
                   source)
    return tuple(motion_of(m, "poses", source) for m in listed)


# How a pose family reads each field of the `RigidSweep`s `turns_ok` declares (`_pairs_of`): every field is one of
# these, so a field added to `RigidSweep` must be placed here (tests/mech/test_spaces.py holds it to that).
CARRIED = ("pairs", "belts", "followers", "clear", "slack", "code", "fix", "apart_code", "apart_fix", "fix_for",
           "named", "allow", "bears")  # read at every pose as the sweep reads them (`bears` at its range ends)
TERMS = ("clear", "slack", "code", "fix", "apart_code", "apart_fix", "fix_for", "allow")  # a line's own: one sweep each
POSED = ("steps", "between", "ts", "stroke", "swing", "grid", "planar", "turning", "straight", "rest_t", "slide",
         "bent", "tied")  # how the sweep moves between its samples and words for it: the poses make their own steps
# a limit switch's actuator against what presses it: pressed by design at a pose, `trips_ok`'s; a linkage's pins and a
# slide's screw in its nut: held as built and over the travel, `turns_ok`'s
LEFT = ("pressed", "joints")
REFUSED = ("engaged", "slack_along", "belt_links", "resolve")  # a gear mesh's bounds, a belt's run direction: refused
DECLARATION = ("name", "source", "function", "runs_at")  # the check's own


def _pairs_of(self, motions, allow, source) -> tuple:
    """The sweep `mech.turns_ok(self, motions, allow=allow)` declares, read for its pairs: one `RigidSweep` for each
    set of its lines' terms (`TERMS`: clear, slack, code, fixes, allows), holding every pair of those lines (each pair
    once, in the first line that has it), their held bodies and followers, the parts named; and the bearing pairs,
    `(sweep index, pair index, kind index)`. A limit switch's actuator against what presses it (`RigidSweep.pressed`)
    is left out: pressed by design at a pose, it is `mech.trips_ok`'s. A field the poses cannot read (`REFUSED`: a
    gear's engaged bound, a belt's run direction) is refused, never dropped."""
    decl = turns_ok.__wrapped__(self, list(motions) if len(motions) > 1 else motions[0], allow=allow)
    sweeps = list(decl.sweeps) if isinstance(decl, Swept) else [decl]
    groups: dict = {}  # terms -> (pairs, belts, followers, bears as (pair index, a, b))
    seen = set()
    for s in sweeps:
        for f in REFUSED:
            got = getattr(s, f)
            if got and (not isinstance(got, tuple) or any(v is not None for v in got)):
                raise _bad(f"poses: {s.label} has a {f.replace('_', ' ')} (a gear's mesh or a belt's run), which a "
                           f"pose read whole cannot honour: sweep it with mech.turns_ok", source)
        terms = tuple((f, getattr(s, f)) for f in TERMS)
        pairs, belts, followers, bears = groups.setdefault(terms, ([], [], [], []))
        for k, (a, b) in enumerate(s.pairs):  # a switch's pressed pairs (`RigidSweep.pressed`) left to its trips_ok
            key = frozenset((id(a), id(b)))
            if key not in seen:
                seen.add(key)
                if k in s.bears:
                    bears.append((len(pairs), a, b))
                pairs.append((a, b))
        belts += [b for b in s.belts if b not in belts]
        followers += [f for f in s.followers if f not in followers]
    named = tuple(dict.fromkeys((*decl.named, *(p for s in sweeps for p in s.named))))
    out, bearing = [], []
    for g, (terms, (pairs, belts, followers, bears)) in enumerate(groups.items()):
        out.append(RigidSweep(**dict(terms), pairs=tuple(pairs), belts=tuple(belts), followers=tuple(followers),
                              named=named, source=source, name=decl.label))
        bearing += [(g, i, a, b) for i, a, b in bears]
    return tuple(out), tuple(bearing)


def _mech(self, motions, source) -> Mech:
    """The mechanism of `motions` (followers left to the sweep, which solves them on their swings at each pose)."""
    posed = tuple(m for m in motions if m.kinematics().word != "follower")
    if not posed:
        raise _bad("poses: a follower is solved on its swing: give the swing too", source)
    for m in posed:
        k = m.kinematics()
        if not k.posed:
            raise _bad(f"poses: a {k.word} has no pose of its own to stand at (poses take slides, swings, linkages "
                       f"and cam drives; a {k.word} is proved by mech.turns_ok alone)", source)
    return Mech(self, posed, source=source)


def _free_values(mech: Mech, pose, k: int, source) -> tuple:
    """Free values `q` for `pose` (`{motion: value}`): each motion's value read back through its tie to its free
    coordinate (`value = ratio * q + phase`), every free coordinate not named where it is built. Refused: a motion not
    among the mechanism's, a value of the wrong unit, two values of one free coordinate that disagree, a value past its
    range."""
    if not isinstance(pose, dict):
        raise _bad(f"poses at=: each pose is a dict of motion to value ({{self.shoulder: 90*deg}}), got "
                   f"{value_text(pose)} (pose {k + 1})", source)
    q = list(mech.built)
    given = {}
    for motion, value in pose.items():
        i = next((i for i, kind in enumerate(mech.kinds) if kind.motion is motion), None)
        if i is None or not mech.kinds[i].coordinates():
            raise _bad(f"poses at=: pose {k + 1} names {value_text(motion)}, which is no motion of these (or of their "
                       f"ties): give the motions it names in poses_ok's list", source)
        c = mech.kinds[i].coordinates()[0]
        dim = "angle" if c.unit == "deg" else "length"
        if not isinstance(value, Quantity) or value.dim != dim:
            raise _bad(f"poses at=: pose {k + 1} gives {c.name} {value_text(value)}, expected {'an' if dim == 'angle' else 'a'} "
                       f"{dim} (its coordinate is in {c.unit})", source)
        (f, r, p), = mech._map[i]
        v = value.value if r is None else (value.value - p) / r
        lo, hi = mech.coordinates[f].lo, mech.coordinates[f].hi
        if not lo - 1e-9 <= v <= hi + 1e-9:
            raise _bad(f"poses at=: pose {k + 1} puts {mech.coordinates[f].name} at {v:g}{mech.coordinates[f].unit}, "
                       f"outside its range {lo:g} to {hi:g}{mech.coordinates[f].unit}", source)
        if f in given and abs(given[f] - v) > 1e-9:
            raise _bad(f"poses at=: pose {k + 1} puts {mech.coordinates[f].name} at {given[f]:g} and at {v:g} (two "
                       f"motions of one tied family that disagree)", source)
        given[f] = q[f] = v
    return tuple(q)


def _labelled(mech: Mech, qs, names) -> tuple:
    """Each pose's label (its name, then where its free coordinates stand), each unique."""
    out, seen = [], set()
    for k, q in enumerate(qs):
        where = mech.label(q)
        label = f"{names[k]} ({where})" if names is not None else where
        if label in seen:
            label = f"{label} #{k + 1}"
        seen.add(label)
        out.append(label)
    return tuple(out)


def _bearer(mech: Mech, a, b) -> int | None:
    """The free coordinate of the motion a bearing pair `(a, b)` bears for (its kind's `bearing()`: a linkage's
    `rides=`), None when no kind of the mechanism declares it."""
    for i, kind in enumerate(mech.kinds):
        if any(x is a and y is b for x, y in kind.bearing()):
            return mech.free_of(i)
    return None


def _ends(mech: Mech, f: int, qs) -> tuple:
    """The indices of the poses `qs` at which free coordinate `f` stands at an end of its range."""
    c = mech.coordinates[f]
    tol = TOL * max(1.0, abs(c.hi - c.lo))
    return tuple(k for k, q in enumerate(qs) if abs(q[f] - c.lo) <= tol or abs(q[f] - c.hi) <= tol)


def _poses(self, motions, qs, names, what: str, title: str, allow, source) -> Poses:
    mech = _mech(self, motions, source)
    bases, bearing = _pairs_of(self, motions, allow, source)
    labels = _labelled(mech, qs, names)
    steps = tuple((label, mech.moves(q).moves) for label, q in zip(labels, qs))
    bears = []
    for g, i, a, b in bearing:
        f = _bearer(mech, a, b)
        ends = () if f is None else _ends(mech, f, qs)
        if ends:
            bears.append((g, i, ends))
    sweeps = tuple(dataclasses.replace(base, steps=steps, name=title) for base in bases)
    return Poses(sweeps=sweeps, bears=tuple(bears), what=what, title=title, source=source)


def _checking(self, what: str, source) -> None:
    if _CHECKING.get() is not self:
        raise _bad(f"{what}(self, ...) reads the checking assembly's own motions: yield mech.{what}(self, motions, ...) "
                   f"in its checks()", source)


@declares
def poses_ok(self, motions, at, names=None, *, allow=None, name: str | None = None) -> Poses:
    """Named poses of `motions` (a motion or a list: slides, swings, linkages, cam drives, the followers of a swing;
    tied motions as their whole family), each a static clash check of every pair the motions move apart (the pairs
    `mech.turns_ok(self, motions)` sweeps). `at`: a list of poses, each a dict of motion to value (`{self.shoulder:
    90*deg, self.elbow: -90*deg}`; a tied motion's value read back through its tie; a free coordinate not named stands
    where it is built); `names`: a name for each. Passes when every pose is clear, saying how many and the closest pair
    with its pose; fails naming each failing pose's first touching pair. Fast: each pose read as a sweep's samples are
    (boxes and meshes first, OCCT for a touch and the closest); heavy: every pair at every pose by OCCT.

    Read as `turns_ok` reads the same pairs: each line's own clear, slack and fix; `allow=` as `turns_ok`'s (R1: a
    cutter's pair with the part it may enter, slides only); and a linkage's `rides=` pairs forgiven where they bear,
    at a pose where the linkage stands at an end of its range (touching, or within 1mm), never elsewhere."""
    source = caller_source()
    _checking(self, "poses_ok", source)
    listed = _motions(motions, source)
    if not isinstance(at, (list, tuple)) or not at:
        raise _bad(f"poses_ok at=: a list of poses, each a dict of motion to value ([{{self.shoulder: 90*deg}}]), got "
                   f"{value_text(at)}", source)
    if names is not None and (not isinstance(names, (list, tuple)) or len(names) != len(at)
                              or not all(isinstance(n, str) and n for n in names)):
        raise _bad(f"poses_ok names=: a name for each of the {len(at)} poses, got {value_text(names)}", source)
    try:
        mech = _mech(self, listed, source)
        qs = [_free_values(mech, pose, k, source) for k, pose in enumerate(at)]
    except MechanismError as err:
        raise _bad(f"poses_ok: {err}", source) from None
    title = name if name is not None else f"poses({', '.join(c.name for c in mech.coordinates)})"
    return _poses(self, listed, qs, names, "pose", title, allow, source)


@declares
def grid_ok(self, motions, lines: int = GRID_LINES, *, allow=None, name: str | None = None) -> Poses:
    """A grid over the free coordinates of `motions` (a list, as `poses_ok` takes), each at `lines` intervals of its
    range, both ends, and where it is built (`Mech.grid_values`), every grid point a static pose check as `poses_ok`'s
    (#30: a serial arm's shoulder up with its elbow down, where its links meet). The cheap look at a space: it reads
    the grid's points only. `mech.turns_ok(self, [a, b])` instead sweeps each coordinate continuously on lines of the
    others (proved along each line, sampled across them), a sweep per line: run it at heavy for the proof. `allow=`
    and the bearing pairs as `poses_ok`'s."""
    source = caller_source()
    _checking(self, "grid_ok", source)
    listed = _motions(motions, source)
    if isinstance(lines, bool) or not isinstance(lines, int) or lines < 1:
        raise _bad(f"grid_ok lines=: a whole number of intervals, at least 1, got {value_text(lines)}", source)
    mech = _mech(self, listed, source)
    grids = [mech.grid_values(f, lines) for f in range(len(mech.coordinates))]
    total = math.prod(len(g) for g in grids)
    if total > GRID_POSES:
        raise _bad(f"grid_ok: {total} grid points over {len(grids)} coordinates at lines={lines}, more than "
                   f"{GRID_POSES}: give fewer lines, or poses_ok the poses that matter", source)
    qs = list(itertools.product(*grids))
    title = name if name is not None else f"grid({', '.join(c.name for c in mech.coordinates)})"
    return _poses(self, listed, qs, None, "grid point", title, allow, source)


# ---- spaces of configurations ----------------------------------------------------------------------------------------


class Space:
    """`mech.Space(params={name: values, ...}, where=None)`: every configuration of a product of params, each a dict
    `{name: value}` in the params' order, those `where(config)` keeps (`where=None`: all). `len(space)` counts them;
    iterating yields them. Values are any hashable (`range(8)`, a list of lengths). A value of the build (a key's
    cuts), not a part: it never measures anything itself.

        KEYS = mech.Space(params={f"cut_{i + 1}": range(8) for i in range(6)},
                          where=lambda c: all(abs(a - b) <= MACS for a, b in pairwise(c.values())))"""

    def __init__(self, params, where=None):
        source = caller_source()
        if not isinstance(params, dict) or not params:
            raise _bad(f"Space params=: a dict of name to values ({{'cut_1': range(8), ...}}), got "
                       f"{value_text(params)}", source)
        values = {}
        for key, vs in params.items():
            if not isinstance(key, str) or not key:
                raise _bad(f"Space params=: each name a string, got {value_text(key)}", source)
            try:
                got = tuple(vs)
            except TypeError:
                raise _bad(f"Space params=: {key}'s values must be iterable (range(8), a list), got "
                           f"{value_text(vs)}", source) from None
            if not got:
                raise _bad(f"Space params=: {key} has no values", source)
            values[key] = got
        if where is not None and not callable(where):
            raise _bad(f"Space where=: a function of a configuration (a dict) to True or False, got "
                       f"{value_text(where)}", source)
        self.params, self.where = values, where

    def __repr__(self) -> str:
        sizes = " x ".join(f"{k}[{len(v)}]" for k, v in self.params.items())
        return f"Space({sizes}{', filtered' if self.where is not None else ''})"

    def __iter__(self):
        names, where = tuple(self.params), self.where
        for combo in itertools.product(*self.params.values()):
            config = dict(zip(names, combo))
            if where is None or where(config):
                yield config

    def __len__(self) -> int:
        """How many configurations it holds, counted once (kept beside it, not on it: its state is its value, which
        the check cache keys)."""
        got = _COUNTS.get(self)
        if got is None:
            got = _COUNTS[self] = sum(1 for _ in self)
        return got


    def scan(self, test, k: int | None = None) -> "SpaceScan":
        """`test` read over every configuration (`spaces.scan`, as `mech.every_ok` reads it): how many pass, the `k`
        (3) passing of least margin and the `k` failing of greatest, each `(margin, index, config)`, nearest the
        boundary first; a check that reads where the boundary lies (a tolerance budget against the nearest wrong
        key's margin) reads it here. Read once per test (kept beside the space, as `len`)."""
        k = HEAVY_K if k is None else k
        memo = _SCANS.setdefault(self, {})
        if (test, k) not in memo:
            memo[(test, k)] = scan(self, test, k)
        return memo[(test, k)]


_COUNTS: "weakref.WeakKeyDictionary[Space, int]" = weakref.WeakKeyDictionary()
_SCANS: "weakref.WeakKeyDictionary[Space, dict]" = weakref.WeakKeyDictionary()


def config_text(config: dict) -> str:
    """`cut_1=2, cut_2=6, ...`: a configuration as a failure names it."""
    return ", ".join(f"{k}={value_text(v) if isinstance(v, Quantity) else v}" for k, v in config.items())


@dataclass(frozen=True)
class SpaceScan:
    """An analytic test read over a whole space (`scan`): `total` configurations, `passing` of them; `least` the
    passing ones of least margin and `closest` the failing ones of greatest margin (nearest 0), each `(margin, index,
    config)`, at most `k` each, nearest the boundary first. A bool test has no margins: `least` and `closest` are then
    its first `k` passing and failing configurations, their margins None."""

    total: int
    passing: int
    least: tuple
    closest: tuple
    margins: bool = True
    dim: str | None = None  # the dimension of the Quantities the test returned (None: plain numbers, or a bool test)


def _margin(got, config) -> tuple:
    """`(margin, dim)`: a test's answer as a float (or a bool) and its Quantity's dimension (None for a number)."""
    if isinstance(got, bool):
        return got, None
    dim = None
    if isinstance(got, Quantity):
        got, dim = got.value, got.dim
    if isinstance(got, (int, float)) and math.isfinite(got):
        return float(got), dim
    raise _bad(f"every_ok test: returns a margin (a number or a Quantity, at or over 0 passes) or a bool, got "
               f"{value_text(got)} at {config_text(config)}", None)


def scan(space: Space, test, k: int = HEAVY_K) -> SpaceScan:
    """`test` over every configuration of `space`: how many pass (a margin at or over 0, or True), the `k` passing of
    least margin and the `k` failing of greatest (for a bool test, the first `k` of each). A test that mixes margins
    and bools is refused."""
    total = passing = 0
    least: list = []  # (-margin, -index, config), a min-heap: its root the greatest margin kept, the k least kept
    closest: list = []  # (margin, -index, config), a min-heap: its root the least margin kept, the k greatest kept
    kind = None
    dim = ...  # the first margin's dimension, every other's held to it
    for i, config in enumerate(space):
        total += 1
        m, d = _margin(test(config), config)
        here = isinstance(m, bool)
        if kind is None:
            kind = here
        elif kind != here:
            raise _bad(f"every_ok test: returns a bool for some configurations and a margin for others (at "
                       f"{config_text(config)}): return one kind", None)
        if not here:
            if dim is ...:
                dim = d
            elif d != dim:
                raise _bad(f"every_ok test: returns {dim or 'a plain number'} margins and {d or 'a plain number'} "
                           f"ones (at {config_text(config)}): return one kind", None)
        ok = m if here else m >= 0
        passing += ok
        if here:
            got = least if ok else closest
            if len(got) < k:
                got.append((None, i, config))
            continue
        if ok:
            if len(least) < k:
                heapq.heappush(least, (-m, -i, config))
            elif -m > least[0][0]:
                heapq.heapreplace(least, (-m, -i, config))
        elif len(closest) < k:
            heapq.heappush(closest, (m, -i, config))
        elif m > closest[0][0]:
            heapq.heapreplace(closest, (m, -i, config))
    if kind:
        return SpaceScan(total, passing, tuple(least), tuple(closest), margins=False)
    lows = tuple((-a, -b, c) for a, b, c in sorted(least, key=lambda e: (-e[0], -e[1])))
    highs = tuple((a, -b, c) for a, b, c in sorted(closest, key=lambda e: (-e[0], -e[1])))
    return SpaceScan(total, passing, lows, highs, margins=kind is not None, dim=None if dim is ... else dim)


@dataclass(frozen=True, eq=False)
class Every(Declaration):
    """`mech.every_ok`'s declaration (no `heavy=`): `test` read over every configuration of `space` (`scan`), the
    count passing held to `expect` ("one", "all", "none" or a count), every failing margin at or under `-margin` and
    every passing one at or over `clear`; `what` names a configuration ("key"), `unit` its margins' ("mm", or ""),
    `dim` the dimension `margin` and `clear` were given in (held to the test's Quantities). Measured by
    `aicad.kits.mech.kernel.every_measured`: analytic, so fast alone."""

    measured_by = Measured("aicad.kits.mech.kernel.every_measured:run_every")

    space: Space | None = field(default=None, compare=False)
    test: object = field(default=None, compare=False)
    expect: object = "one"
    margin: float = 0.0  # a failing configuration's margin at or under -margin
    clear: float = 0.0  # a passing configuration's margin at or over clear
    unit: str = ""
    dim: str | None = None  # the dimension margin= and clear= were given in (None: plain numbers, or both 0)
    what: str = "configuration"
    k: int = HEAVY_K
    heavy: object = field(default=None, compare=False)

    def default_name(self) -> str:
        return f"every {self.what}"


@dataclass(frozen=True, eq=False)
class EveryHeavy(Every):
    """`mech.every_ok(heavy=)`'s declaration: `Every`'s fast form, and a heavy one that also builds the `k` passing
    configurations of least margin and the `k` failing ones of greatest (`heavy(config)`, a part) and reads each for
    overlapping parts (the `parts-overlap` lint's reading, its allows and relations honoured): a passing configuration
    must build clear and a failing one must not, else the analytic test and the geometry disagree, a failure naming
    the configuration."""

    levels = ("fast", "heavy")


def _plural(what: str, n: int) -> str:
    return what if n == 1 else (what[:-1] + "ies" if what.endswith("y") and what[-2:-1] not in "aeiou" else
                                what + ("es" if what.endswith(("s", "x", "ch", "sh")) else "s"))


@declares
def every_ok(name: str, space: Space, test, *, expect="one", margin=0, clear=0, heavy=None, k: int = HEAVY_K,
             what: str = "configuration") -> Every:
    """Every configuration of `space` (a `mech.Space`) read by `test(config)`: a margin (a number or a Quantity, in
    the test's own unit, at or over 0 passes) or a bool. Passes when the count passing matches `expect` ("one",
    "all", "none" or a whole number), every failing configuration fails by at least `margin` (its margin at or under
    `-margin`: a wrong key blocked by at least that much) and every passing one passes by at least `clear` (its
    margin at or over it, default 0: the true key's pins clear of their holes' edges by the tolerance stack); both in
    the test's own unit (a length where it returns lengths; a plain number where it returns numbers: a mismatch
    fails, naming it); reports the count, the passing configurations of least margin and the failing one of greatest
    (its margin and configuration), `what` naming a configuration ("key"). Fast alone: analytic.

    `heavy=`: a function of a configuration to a part (an assembly) building its geometry in the state the test
    judges (a lock's plug with its fence pushed home): at the heavy level the `k` passing configurations of least
    margin and the `k` failing ones of greatest are built and read for overlapping parts, a passing one required
    clear and a failing one required to overlap; a disagreement fails, naming the configuration.

        yield mech.every_ok("only the true key opens", KEYS, lambda c: (FIT - off(c)) * mm, expect="one",
                            margin=0.1 * mm, clear=STACK * mm, what="key",
                            heavy=lambda c: PlugAssembly(forced=True, **cuts(c)))"""
    source = caller_source()
    if not isinstance(name, str) or not name:
        raise _bad(f"every_ok: its first argument is the check's name, got {value_text(name)}", source)
    if not isinstance(space, Space):
        raise _bad(f"every_ok: a mech.Space of configurations (mech.Space(params={{...}}, where=...)), got "
                   f"{value_text(space)}", source)
    if not callable(test):
        raise _bad(f"every_ok: test is a function of a configuration to a margin or a bool, got {value_text(test)}",
                   source)
    if not (expect in EXPECTS or (isinstance(expect, int) and not isinstance(expect, bool) and expect >= 0)):
        raise _bad(f"every_ok expect=: one of {', '.join(EXPECTS)} or a whole number of configurations, got "
                   f"{value_text(expect)}", source)
    bands = {}
    for word, value, what_for in (("margin", margin, "how far past 0 every failing margin must be"),
                                  ("clear", clear, "how far past 0 every passing margin must be")):
        dim = None
        if isinstance(value, Quantity):
            if value.dim not in ("length", "angle"):
                raise _bad(f"every_ok {word}=: a length, an angle or a number, in the test's unit, got "
                           f"{value_text(value)}", source)
            value, dim = value.value, value.dim
        if not is_number(value) or value < 0:
            raise _bad(f"every_ok {word}=: {what_for} (0 or more), got {value_text(value)}", source)
        bands[word] = (float(value), dim)
    dims = {d for v, d in bands.values() if d is not None}
    if len(dims) > 1:
        raise _bad(f"every_ok: margin= and clear= in one unit, the test's (got a {' and an '.join(sorted(dims))})",
                   source)
    dim = next(iter(dims), None)
    unit = {"length": "mm", "angle": "deg"}.get(dim, "")
    if heavy is not None and not callable(heavy):
        raise _bad(f"every_ok heavy=: a function of a configuration to the part it builds, got {value_text(heavy)}",
                   source)
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise _bad(f"every_ok k=: how many configurations of each verdict the heavy form builds (1 or more), got "
                   f"{value_text(k)}", source)
    if not isinstance(what, str) or not what:
        raise _bad(f"every_ok what=: the word for a configuration (\"key\"), got {value_text(what)}", source)
    kind = Every if heavy is None else EveryHeavy
    return kind(space=space, test=test, expect=expect, margin=bands["margin"][0], clear=bands["clear"][0], unit=unit,
                dim=dim, what=what, k=k, heavy=heavy, name=name, source=source)
