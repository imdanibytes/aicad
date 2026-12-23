"""The stack-up solver (`aicad.kits.gdt`): how far a dimension across an assembly can move while every part is within
its tolerances. Pure: numpy and scipy, no geometry kernel.

**The model.** Every toleranced or mated surface is a `ZoneSurface`: a plane or a cylinder, with the points its zone is read
at (a plane's outline, a cylinder's two axis ends). What its manufacture and its part's place do to it is a small rigid
displacement (three of translation, three of rotation), to first order. A tolerance, a datum system and a mate are then
each a few linear conditions on those displacements, and nothing else is needed:

- a **zone** (`Zone`): the surface's points stay within ±t/2 of the datum system's frame along the normal (a plane), or
  inside a circle of diameter t (an axis). An orientation zone may slide as a whole; a form zone never moves a mate, so
  it is not here;
- a **datum system**: its frame follows its datum surfaces in their order, each fixing only what those before it left
  free (ISO 5459), by the same rows the zones read;
- a **size** (`ZoneSurface.size`): a diameter's deviations, a variable in its limits. A zone at maximum material grows with
  it (ISO 2692);
- a **mate** (`Mate`): `seat`, two planes pressed together; `fixed`, two axes made one (a press fit); `play`, a shaft
  loose in its hole by the difference of their actual sizes. The mates hold in the order they are given, as datums do:
  the first holds its parts in every way it can, a later one only in the ways still free. A cap whose flange is seated
  is square to the wall whatever its spigot says; a shaft carried in two bores meets a thrust face only along its axis.
  Without an order, two contacts that hold one part the same way would leave out every pair of parts that doesn't
  happen to agree, and the answer would be too small.

The largest and the smallest value of the wanted dimension over all of that is a linear programme: one for each, exact
for the first-order model, whatever the loops, however many mates hold one part. So it takes no order of assembly and
no chain picked by hand. The circles are the one part that is not linear: they are cut by tangent lines added where the
answer leaves them, until it is inside (`ROUND`).

**What each tolerance gives.** By linear duality the answer is exactly the sum, over the conditions, of each one's width
times its multiplier. So `Extreme.shares` is no estimate: the shares add up to the distance from the nominal.

**What is missing.** A surface nothing locates makes the programme unbounded, and one mated twice with no play makes it
infeasible. Both are facts about the design: `Loose` and `Jammed` name the surfaces or mates. A seat left to hold one
way only is taken at the middle of its faces, where two faces out of parallel touch at an edge: the answer can be short
by half the tilt their tolerances allow over the face."""
import itertools
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

MICRON = 1000.0  # the programme is solved in µm, so its solver's own tolerances (1e-7) are far below any answer's
ROUND = 1e-6  # mm: how far outside its circle an axis may be left
SIDES = 16  # the tangents each circle starts with
SIGNIFICANT = 1e-9  # a share's zero, mm
MIDDLE = "clearance at the middle size of "  # what a size leaves loose whatever it varies by
LEANS = 1e-6  # a multiplier's zero: the wanted dimension's own is 1
AIMED = 0.002  # an axis's furthest direction is found when turning on gains less than this share of it
FAR = 100.0  # mm: a displacement no tolerance gives: a surface that reaches it is held by nothing


class Loose(Exception):
    """Nothing bounds the dimension: `surfaces`, those free to move in the answer."""

    def __init__(self, surfaces):
        super().__init__(", ".join(surfaces))
        self.surfaces = tuple(surfaces)


class Jammed(Exception):
    """No position satisfies every mate at once: `mates`, a smallest set that cannot all hold."""

    def __init__(self, mates):
        super().__init__(", ".join(mates))
        self.mates = tuple(mates)


@dataclass(frozen=True, eq=False)
class ZoneSurface:
    """A plane (`axis` its outward normal) or a cylinder (`axis` along it, `radius` its nominal radius): the world
    `points` it is read at, and `size`, its diameter's `(upper, lower)` deviations (None: no size). `inner` is true of a
    hole. `part` is whose it is: the mates hold parts, and the zones of one part and one datum system share its frame."""

    name: str
    kind: str
    points: tuple
    axis: tuple
    radius: float = 0.0
    size: tuple | None = None
    inner: bool = False
    part: str = ""


@dataclass(frozen=True, eq=False)
class Zone:
    """A tolerance: `on` a surface, of width `t` (a diameter for an axis), from the datum surfaces `to` in their order.
    `slides`: an orientation, whose zone may move as a whole. `mmc`: `t` holds at maximum material and grows with the
    size's departure from it. `shift` moves a plane's zone out along its normal (a bought width of 0/-0.12). Each of
    `to` is a tuple of surfaces, one datum: two make a common datum (A-B, a shaft's two seats)."""

    name: str
    on: ZoneSurface
    t: float
    to: tuple = ()
    slides: bool = False
    mmc: bool = False
    shift: float = 0.0


@dataclass(frozen=True, eq=False)
class Mate:
    """How surface `a` sits on `b`: `"seat"` (planes together), `"fixed"` (axes together) or `"play"` (a shaft in a
    hole, loose by their sizes). `points`: where they touch, `a`'s own when none are given."""

    name: str
    kind: str
    a: ZoneSurface
    b: ZoneSurface
    points: tuple = ()


@dataclass(frozen=True, eq=False)
class Wanted:
    """The dimension: the displacement of `b` less that of `a` along `along` at one of `points`; the largest over the
    points is the largest wanted value, the least the smallest."""

    a: ZoneSurface
    b: ZoneSurface
    along: tuple
    points: tuple


@dataclass(frozen=True)
class Extreme:
    """One end of a stack-up: the `change` from nominal (mm), the `shares` that sum to it (name -> mm), the `moves`,
    each surface's displacement there (its name -> three of translation, three of rotation about the origin), and the
    `sizes`, each diameter's deviation."""

    change: float
    shares: dict = field(default_factory=dict)
    moves: dict = field(default_factory=dict)
    sizes: dict = field(default_factory=dict)


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _across(axis) -> tuple:
    """Two directions square to `axis` and to each other."""
    n = _unit(axis)
    u = _unit(np.cross(n, np.eye(3)[int(np.argmin(np.abs(n)))]))
    return u, np.cross(n, u)


class Conditions:
    """The conditions of one set of zones and mates; `extreme(wanted, sign)` solves an end."""

    def __init__(self, zones, mates, wanted=()):
        self.zones, self.mates = tuple(zones), tuple(mates)
        self.surfaces: list = []
        for s in [*(s for z in self.zones for s in (z.on, *(d for c in z.to for d in c))),
                  *(s for m in self.mates for s in (m.a, m.b)), *(s for w in wanted for s in (w.a, w.b))]:
            if not any(s is k for k in self.surfaces):
                self.surfaces.append(s)
        every = np.array([p for s in self.surfaces for p in s.points], float)
        self.middle = every.mean(axis=0)
        # a rotation is kept as the movement it makes this far off, so every unknown is a length
        self.reach = max(1.0, float(np.abs(every - self.middle).max()))
        self.at = {id(s): 6 * i for i, s in enumerate(self.surfaces)}
        n = 6 * len(self.surfaces)
        self.frames: dict = {}  # a datum system's surfaces -> its frame's first column
        for z in self.zones:
            key = self._system(z)
            if key not in self.frames:
                self.frames[key] = n
                n += 6
        self.sized = {}
        for s in self.surfaces:
            if s.size is not None:
                self.sized[id(s)] = n
                n += 1
        self.slide = {}
        for z in self.zones:
            if z.slides:
                self.slide[id(z)] = n
                n += 1 if z.on.kind == "plane" else 2
        self.n = n
        self.equal: list = []  # (row, owner)
        self.under: list = []  # (row, {owner: width})
        self.circles: list = []  # (two rows, radius row, {owner: width})
        self._zones()
        self._mates()

    @staticmethod
    def _system(z: Zone) -> tuple:
        return (z.on.part, *(tuple(id(d) for d in common) for common in z.to))

    # --- rows ------------------------------------------------------------------------------------------

    def _reads(self, col: int, point, along) -> np.ndarray:
        """The row reading the displacement at `point` along `along` of the six unknowns from `col`."""
        row, arm, d = np.zeros(self.n), np.asarray(point, float) - self.middle, np.asarray(along, float)
        row[col:col + 3] = d
        row[col + 3:col + 6] = np.cross(arm, d) / self.reach
        return row

    def _own(self, s: ZoneSurface, col: int, points=None) -> np.ndarray:
        """What a surface's shape shows of a displacement: a plane its normal movement at each point, a cylinder its
        axis's sideways movement at each."""
        ways = [_unit(s.axis)] if s.kind == "plane" else _across(s.axis)
        return np.array([self._reads(col, p, w) for p in (points or s.points) for w in ways])

    # --- conditions ------------------------------------------------------------------------------------

    def _datums(self, to: tuple, frame: int) -> None:
        """The frame follows its datums in order: each fixes, by least squares over its own points, only the movements
        those before it left free."""
        free = np.eye(6)
        for common in to:
            own = np.vstack([self._own(d, self.at[id(d)]) for d in common])
            follows = np.vstack([self._own(d, frame) for d in common])
            mine = follows[:, frame:frame + 6]
            seen = mine @ free
            u, w, vt = np.linalg.svd(seen, full_matrices=True)
            rank = int((w > 1e-6 * max(1.0, w.max(initial=0.0))).sum())
            if not rank:
                continue
            for k in range(rank):
                self.equal.append((u[:, k] @ (own - follows), f"datum {common[0].name}"))
            free = free @ vt[rank:].T
            if not free.shape[1]:
                return

    def _bound(self, rows, half: dict, grows=None) -> None:
        """Each row within plus or minus the sum of `half`'s widths; `grows`, a row that widens it."""
        for row in rows:
            for sign in (1.0, -1.0):
                self.under.append((sign * row - (0 if grows is None else grows), dict(half)))

    def _zones(self) -> None:
        for key, frame in self.frames.items():
            zone = next(z for z in self.zones if self._system(z) == key)
            self._datums(zone.to, frame)
        for z in self.zones:
            frame = self.frames[self._system(z)]
            rows = self._own(z.on, self.at[id(z.on)]) - self._own(z.on, frame)
            half, grows = {z.name: z.t / 2}, None
            if z.mmc and z.on.size is not None:
                # a hole at maximum material is at its smallest, a shaft at its largest
                grows = np.zeros(self.n)
                grows[self.sized[id(z.on)]] = 0.5 if z.on.inner else -0.5
                most = z.on.size[1] if z.on.inner else z.on.size[0]
                half[f"{z.name} at maximum material"] = -most / 2 if z.on.inner else most / 2
            if z.on.kind == "plane":
                if z.slides:
                    rows[:, self.slide[id(z)]] -= 1.0
                for row in rows:
                    for sign in (1.0, -1.0):
                        self.under.append((sign * row, {z.name: z.t / 2 + sign * z.shift}))
                continue
            for i in range(0, len(rows), 2):
                pair = rows[i:i + 2].copy()
                if z.slides:
                    pair[0, self.slide[id(z)]] -= 1.0
                    pair[1, self.slide[id(z)] + 1] -= 1.0
                self.circles.append((pair, grows, half))

    def _mates(self) -> None:
        parts = {name: 6 * i for i, name in enumerate(dict.fromkeys(s.part for m in self.mates for s in (m.a, m.b)))}
        free = np.eye(6 * len(parts))  # the movements of the parts that the mates so far leave free
        for m in self.mates:
            points = m.points or m.a.points
            rows = self._own(m.a, self.at[id(m.a)], points) - self._own(m.a, self.at[id(m.b)], points)
            shape = self._own(m.a, 0, points)[:, :6]
            held = np.zeros((len(rows), len(free)))
            held[:, parts[m.a.part]:][:, :6] += shape
            held[:, parts[m.b.part]:][:, :6] -= shape
            u, w, vt = np.linalg.svd(held @ free, full_matrices=True)
            rank = int((w > 1e-6 * max(1.0, w.max(initial=0.0))).sum())
            free = free @ vt[rank:].T
            if m.kind != "play":
                self.equal += [(u[:, k] @ rows, m.name) for k in range(rank)]
                continue
            loose = np.zeros(self.n)
            for s in (m.a, m.b):
                if s.size is not None:
                    loose[self.sized[id(s)]] += 0.5 if s.inner else -0.5
            gap = (m.b.radius - m.a.radius) if m.b.inner else (m.a.radius - m.b.radius)
            for i in range(0, len(rows), 2):
                self.circles.append((rows[i:i + 2], loose, {m.name: gap}))

    # --- solving ---------------------------------------------------------------------------------------

    def _limits(self) -> list:
        box = [(-FAR * MICRON, FAR * MICRON)] * self.n
        for s in self.surfaces:
            if s.size is not None:
                box[self.sized[id(s)]] = (s.size[1] * MICRON, s.size[0] * MICRON)
        return box

    def _solve(self, cost, cuts):
        """`(the conditions, their widths by owner, the answer in mm)` of the least `cost` over them all."""
        under = [*self.under, *(cut[:2] for cut in cuts)]
        a_ub = csr_matrix(np.array([r for r, _ in under])) if under else None
        b_ub = [MICRON * sum(w.values()) for _, w in under] if under else None
        a_eq = csr_matrix(np.array([r for r, _ in self.equal])) if self.equal else None
        got = linprog(cost, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=np.zeros(len(self.equal)) if self.equal else None,
                      bounds=self._limits(), method="highs")
        if got.status not in (0, 2):
            raise ArithmeticError(f"the stack-up's linear programme failed: {got.message}")
        if got.success:
            got.x, got.fun = got.x / MICRON, got.fun / MICRON
        return under, got

    def _tangent(self, i: int, angle: float) -> tuple:
        pair, grows, half = self.circles[i]
        row = math.cos(angle) * pair[0] + math.sin(angle) * pair[1]
        return (row if grows is None else row - grows), half, i

    def _cuts(self) -> list:
        return [self._tangent(i, 2 * math.pi * k / SIDES) for i in range(len(self.circles)) for k in range(SIDES)]

    def extreme(self, wanted: Wanted, sign: int) -> Extreme:
        """The largest (`sign` 1) or smallest (-1) change of `wanted` from nominal."""
        cuts, best = self._cuts(), None
        starts = []
        for p in wanted.points:
            row = (self._reads(self.at[id(wanted.b)], p, wanted.along)
                   - self._reads(self.at[id(wanted.a)], p, wanted.along))
            under, got = self._solve(-sign * row, cuts)
            if got.status == 2:
                raise Jammed(self._jam())
            starts.append((-got.fun, row, under, got))
        for reach, row, under, got in sorted(starts, key=lambda s: -s[0]):
            if best is not None and reach <= sign * best.change:
                break  # with every circle a wider polygon this point goes no further than the best has
            found = self._tightened(row, sign, cuts, under, got)
            if best is None or sign * found.change > sign * best.change:
                best = found
        return best

    def _tightened(self, row, sign: int, cuts: list, under, got) -> Extreme:
        """One end at one point from its first answer: a tangent added to `cuts` (every point's) at each circle the
        answer leans on and leaves, until it leaves none. A circle it doesn't lean on takes no part in the answer, so
        its corner is no error; were it to, the answer would be on the wide side."""
        while True:
            leans = {i for (_, _, i), dual in zip(cuts, got.ineqlin.marginals[len(self.under):]) if dual < -LEANS}
            left = []
            for i in leans:
                pair, grows, half = self.circles[i]
                x, y = pair @ got.x
                if math.hypot(x, y) - (0 if grows is None else grows @ got.x) - sum(half.values()) > ROUND:
                    left.append(self._tangent(i, math.atan2(y, x)))
            if not left:
                return self._answer(got, under, sign)
            cuts += left
            under, got = self._solve(-sign * row, cuts)

    def _answer(self, got, under, sign: int) -> Extreme:
        shares: dict = {}

        def give(name, amount):
            if abs(amount) > SIGNIFICANT:
                shares[name] = shares.get(name, 0.0) + float(amount)

        for (_, widths), dual in zip(under, got.ineqlin.marginals if under else ()):
            for name, w in widths.items():
                give(name, -sign * dual * w)
        lower, upper = got.lower.marginals, got.upper.marginals
        for s in self.surfaces:
            if s.size is not None:
                i = self.sized[id(s)]
                middle = sum(s.size) / 2
                give(f"size of {s.name}", -sign * (upper[i] * (s.size[0] - middle) + lower[i] * (s.size[1] - middle)))
                give(MIDDLE + s.name, -sign * (upper[i] + lower[i]) * middle)
        fixed = 6 * len(self.surfaces)
        if np.abs(np.r_[lower[:fixed], upper[:fixed]]).max(initial=0.0) > LEANS:
            raise Loose(self._free(got.x))
        moves = {}
        for s in self.surfaces:
            t, r = got.x[self.at[id(s)]:][:3], got.x[self.at[id(s)]:][3:6] / self.reach
            moves[s.name] = (*(t - np.cross(r, self.middle)), *r)
        return Extreme(float(-sign * got.fun), shares, moves,
                       {s.name: float(got.x[self.sized[id(s)]]) for s in self.surfaces if s.size is not None})

    def _free(self, x) -> list:
        """The surfaces whose own shape moved further than any tolerance lets it in an unbounded answer."""
        far = [s.name for s in self.surfaces if np.abs(self._own(s, self.at[id(s)]) @ x).max() > FAR / 10]
        return far or [s.name for s in self.surfaces]

    def _jam(self) -> list:
        """A smallest set of mates that cannot all hold: each dropped in turn, and left out where the rest still jam."""
        kept = list(self.mates)
        for m in list(self.mates):
            rest = [k for k in kept if k is not m]
            trial = Conditions(self.zones, rest, [Wanted(s, s, s.axis, s.points[:1]) for s in self.surfaces])
            if trial._solve(np.zeros(trial.n), trial._cuts())[1].status == 2:
                kept = rest
        return [m.name for m in kept]


@dataclass(frozen=True)
class Stacked:
    """A stack-up's answer, as changes from nominal (mm): `least` and `most` with every tolerance at its worst together,
    `likely` the root-sum-square range about its own middle, and `shares`, each tolerance's `(name, at least, at most)`, the widest first."""

    least: Extreme
    most: Extreme
    likely: tuple
    shares: tuple


def stacked(zones, mates, wanted: Wanted) -> Stacked:
    """The stack-up of `wanted`. The `likely` range takes each tolerance's half-width as three standard deviations of a
    centred normal spread, independent of the rest, so 99.73% of assemblies fall in it if the shop holds that. What the
    mates leave loose at their sizes' middle is taken up by a hand or gravity, not chance, so it is added whole."""
    stack = Conditions(zones, mates, [wanted])
    least, most = stack.extreme(wanted, -1), stack.extreme(wanted, 1)
    names = [*most.shares, *(n for n in least.shares if n not in most.shares)]
    shares = tuple(sorted(((n, least.shares.get(n, 0.0), most.shares.get(n, 0.0)) for n in names),
                          key=lambda s: (-round((s[2] - s[1]) / ROUND), s[0])))  # equal ones by name, on every machine
    loose = {m.name for m in stack.mates if m.kind == "play"} | {n for n in names if n.startswith(MIDDLE)}
    middle = sum((lo + hi) / 2 for _, lo, hi in shares)
    spread = math.sqrt(sum(((hi - lo) / 2) ** 2 for n, lo, hi in shares if n not in loose))
    whole = sum(abs(hi - lo) / 2 for n, lo, hi in shares if n in loose)
    return Stacked(least, most, (middle - spread - whole, middle + spread + whole), shares)


def aimed(zones, mates, wanted: Wanted) -> Wanted:
    """`wanted` turned about its first surface's axis to where the two axes can lie furthest apart: from each of two
    directions, the way the answer moved is asked again until it grows no more (`AIMED`)."""
    stack, axis = Conditions(zones, mates, [wanted]), _unit(wanted.a.axis)
    best, far = wanted, -math.inf
    for along in _across(axis):
        reach = -math.inf
        while True:
            one = Wanted(wanted.a, wanted.b, tuple(along), wanted.points)
            got = stack.extreme(one, 1)
            if got.change <= reach * (1 + AIMED) + ROUND:
                break
            reach = got.change
            if reach > far * (1 + SIGNIFICANT):
                best, far = one, reach
            ways = [_moved(got.moves[wanted.b.name], p) - _moved(got.moves[wanted.a.name], p) for p in wanted.points]
            way = max((w - (w @ axis) * axis for w in ways), key=np.linalg.norm)
            if np.linalg.norm(way) < ROUND:
                break
            along = way / np.linalg.norm(way)
    return best


def _moved(move: tuple, point) -> np.ndarray:
    return np.array(move[:3]) + np.cross(move[3:], point)


def packs(thicknesses, most: int = 3) -> list:
    """Every thickness `most` or fewer shims of the stock `thicknesses` make (mm), none of them included."""
    return sorted({round(sum(some), 6) for k in range(most + 1)
                   for some in itertools.combinations_with_replacement(thicknesses, k)})


def unfilled(low: float, high: float, at_least: float, at_most: float, made: list) -> list:
    """The rooms from `low` to `high` that no pack in `made` leaves `at_least` to `at_most` of: `[(from, to)]`."""
    out, reached = [], low
    for t in made:
        if t + at_least > reached + SIGNIFICANT and reached < high:
            out.append((reached, min(high, t + at_least)))
        reached = max(reached, t + at_most)
    return out if reached >= high - SIGNIFICANT else [*out, (reached, high)]
