"""Four-bar synthesis (mechanisms round two): design a planar four-bar from the positions it must reach, rather than
check one drawn by hand. Two or three precision positions, Burmester's construction for each (a moving pin's places,
seen from the link it turns on, lie on a circle: its centre is the other pin), searched over the regions a pin may
go, each candidate run through its whole motion and ranked by its least transmission angle, then by its clearance.

    found = mech.Linkage.synthesise(turns=[(0 * deg, 0 * deg), (86.6 * deg, 98.9 * deg)], input=A, output=B,
                                    pin=mech.Along(S_BACK, S_MID), centre=((230, 180), (400, 330)),
                                    avoid=[mech.Avoid("ground", F_BEND, F_TOP, 50 * mm, of="b1")])
    C, D = found.best.a1, found.best.b1          # the strut's pins: C on the input link, D on the output link
    print(found.text())                          # the ranking, and why the rest were dropped

**Two kinds.**
- **Function generation** (`turns=`, `input=`, `output=`): two links already pinned to the ground at `input` (a0)
  and `output` (b0), and the turns each must have together at each position (`(input turn, output turn)`, the first
  pair where the links are drawn: usually (0, 0)). A new link (the coupler) joins a pin `a1` on the input link to a
  pin `b1` on the output link. The folding chair is one: its rear legs turn on the front frame at `a`, its seat at
  `b`, and the strut must fold the seat along the back as the rear legs fold along the front legs.
- **Motion generation** (`poses=`, `pins=`, `centres=`): a body (the coupler) must stand at each of `poses` (its
  frame's (u, v, turn) in the ground's plane, the first where it is drawn); two cranks hold it, each from a ground
  pivot (`a0`, `b0`) to a pin on the body (`a1`, `b1`). The first crank is the input, the one the drive turns.

**The construction.** A moving pin `p`'s places at each position, seen from the link it must turn on (the ground,
or in function generation the input link, its turns undone), are two or three points; the pin it turns on is
equidistant from them. Two positions: on their perpendicular bisector, anywhere in its region (`centre=`, a box:
required). Three: their circumcentre, one point (`centre=` then only bounds it, or None). `pin=` is where `p` may go
in its own link's frame (the frame it is drawn in at the first position): a box `((u0, v0), (u1, v1))` or a line of
places `mech.Along(p, q)` (a pin on a rail's axis). Each is gridded (`grid` a side), and the best `keep` re-searched
twice on a grid a third as fine around them.

**Running each candidate.** The four-bar a0-a1-b1-b0 is driven by the input's turn from the first position's to the
last (through the middle one's), `steps` samples (Freudenstein's construction: the coupler's circle met with the
output's, on the branch it is drawn on). A candidate is dropped when:
- **it will not reach:** the coupler's circle misses the output's somewhere (a link too short), or the two pins
  line up (a toggle, `TOGGLE`);
- **the other branch:** it reaches a position only by changing branch (the circle's other intersection: a
  mechanism that must be taken apart to get there; Burmester's construction does not see it);
- **the wrong order** (motion generation): the input's turn to the positions not one way;
- **too close:** an `Avoid` closer than its `clear` anywhere along the motion.

**Ranking.** By the least transmission angle over the motion (the angle at `b1` between the coupler and the output
link, read as its distance from a toggle: 90deg is best, 0 a lock; Hartenberg and Denavit's 40deg is a common floor,
`least=` refuses below a floor of yours), then by the least clearance. Each `FourBar` says its links' lengths, its
Grashof class, the least transmission angle and where, the least clearance and from what, and where each position is
reached.

**Avoid.** `mech.Avoid(link, p, q, clear, of="pins")`: the segment p-q on `link` ("ground", "input", "output" or
"coupler"; drawn in that link's frame at the first position) kept `clear` from the candidate's `of`: "a1", "b1",
"pins" (both) or "coupler" (the bar a1-b1), at every sample. A chair's pins pass through the layers of other links,
so a pin is what keeps clear of a tube there, not the bar (`of="b1"`).

Not done: four and five positions (Burmester's curves and points), path generation (a coupler point's path, not its
poses), six-bars, and ranking by anything but the transmission angle and clearance (a mechanical advantage, a
link's length). The search is a grid, not an optimiser: it finds the best of what it tries, and says so. Pure:
numpy, never OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.linkage import LinkageError

GRID = 33  # places a side of a pin's region (a line of places: GRID * 3)
STEPS = 120  # samples of the motion from the first position to the last
KEEP = 8  # candidates returned (and re-searched finer around)
REFINE = 2  # finer searches around the best
TOGGLE = 1e-9  # mm²: the two circles' meeting height squared below this, a toggle
REACH = 0.05  # deg: a position reached within this of its turn
LINKS = ("ground", "input", "output", "coupler")
OF = ("a1", "b1", "pins", "coupler")
RANKED = 400  # candidates of a coarse run run again at `steps`, best first
COARSE = 20  # samples of the coarse run, at least
CAP = 40_000  # candidates run at once at most (motion generation's pairs are thinned to it)


def _bad(message: str, source) -> LinkageError:
    return LinkageError(message, source=source)


def _mm(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "length", what, source).value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    raise _bad(f"{what} is a length (or mm as a number), got {value_text(value)}", source)


def _deg(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "angle", what, source).value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    raise _bad(f"{what} is an angle (or degrees as a number), got {value_text(value)}", source)


def _pt(p, what: str, source) -> tuple:
    if not isinstance(p, (tuple, list)) or len(p) != 2:
        raise _bad(f"{what} is a point (u, v), got {value_text(p)}", source)
    return (_mm(p[0], what, source), _mm(p[1], what, source))


class Along:
    """`Along(p, q)`: a pin's places on the segment p-q (a rail's axis), not a box."""

    def __init__(self, p, q):
        source = caller_source()
        self.p, self.q = _pt(p, "Along p", source), _pt(q, "Along q", source)
        if math.dist(self.p, self.q) < 1e-9:
            raise _bad("Along(p, q) is a segment: p and q are the same point", source)

    def __repr__(self) -> str:
        return f"Along({self.p}, {self.q})"


class Avoid:
    """`Avoid(link, p, q, clear, *, of="pins")`: the module docstring's Avoid."""

    def __init__(self, link: str, p, q, clear, *, of: str = "pins"):
        source = caller_source()
        if link not in LINKS:
            raise _bad(f"Avoid link is one of {', '.join(LINKS)}, got {value_text(link)}", source)
        if of not in OF:
            raise _bad(f"Avoid of is one of {', '.join(OF)}, got {value_text(of)}", source)
        self.link, self.of = link, of
        self.p, self.q = _pt(p, "Avoid p", source), _pt(q, "Avoid q", source)
        self.clear = _mm(clear, "Avoid clear", source)
        if self.clear < 0:
            raise _bad(f"Avoid clear is a distance, zero or more, got {value_text(clear)}", source)

    def label(self) -> str:
        what = {"a1": "pin a1", "b1": "pin b1", "pins": "the pins", "coupler": "the coupler"}[self.of]
        return f"{what} from the {self.link}'s ({self.p[0]:.4g}, {self.p[1]:.4g})-({self.q[0]:.4g}, {self.q[1]:.4g})"


class _Region:
    """A pin's places: a box or a segment, gridded; `around` a point, a finer one inside it."""

    def __init__(self, value, what: str, source):
        self.what = what
        if isinstance(value, Along):
            self.kind, self.p, self.q = "segment", value.p, value.q
        elif isinstance(value, (tuple, list)) and len(value) == 2:
            a, b = _pt(value[0], what, source), _pt(value[1], what, source)
            self.kind = "box"
            self.p, self.q = (min(a[0], b[0]), min(a[1], b[1])), (max(a[0], b[0]), max(a[1], b[1]))
            if self.q[0] - self.p[0] < 1e-9 and self.q[1] - self.p[1] < 1e-9:
                raise _bad(f"{what} is a box ((u0, v0), (u1, v1)) with some size, got {value_text(value)}", source)
        else:
            raise _bad(f"{what} is a box ((u0, v0), (u1, v1)) or mech.Along(p, q), got {value_text(value)}", source)

    def grid(self, n: int, lo=None, hi=None) -> np.ndarray:
        if self.kind == "segment":
            a = 0.0 if lo is None else lo
            b = 1.0 if hi is None else hi
            t = np.linspace(a, b, 3 * n)
            p, q = np.array(self.p), np.array(self.q)
            return p + t[:, None] * (q - p)
        x0, y0 = (self.p if lo is None else lo)
        x1, y1 = (self.q if hi is None else hi)
        xs = np.linspace(x0, x1, n) if x1 > x0 else np.array([x0])
        ys = np.linspace(y0, y1, n) if y1 > y0 else np.array([y0])
        gx, gy = np.meshgrid(xs, ys)
        return np.column_stack([gx.ravel(), gy.ravel()])

    def spacing(self, n: int) -> float:
        if self.kind == "segment":
            return math.dist(self.p, self.q) / (3 * n - 1)
        return max(self.q[0] - self.p[0], self.q[1] - self.p[1]) / max(n - 1, 1)

    def around(self, point, step: float, n: int) -> np.ndarray:
        """A grid `step` either side of `point`, kept inside the region."""
        if self.kind == "segment":
            p, q = np.array(self.p), np.array(self.q)
            d = q - p
            t = float(np.dot(np.array(point) - p, d) / np.dot(d, d))
            dt = step / math.sqrt(float(np.dot(d, d)))
            return self.grid(n, max(0.0, t - dt), min(1.0, t + dt))
        lo = (max(self.p[0], point[0] - step), max(self.p[1], point[1] - step))
        hi = (min(self.q[0], point[0] + step), min(self.q[1], point[1] + step))
        return self.grid(n, lo, hi)

    def inside(self, pts: np.ndarray, pad: float = 1e-9) -> np.ndarray:
        if self.kind == "segment":
            p, q = np.array(self.p), np.array(self.q)
            d = q - p
            t = ((pts - p) @ d) / (d @ d)
            off = np.abs((pts - p) @ np.array([-d[1], d[0]])) / math.sqrt(d @ d)
            return (t >= -pad) & (t <= 1 + pad) & (off < 1e-6)
        return ((pts[:, 0] >= self.p[0] - pad) & (pts[:, 0] <= self.q[0] + pad)
                & (pts[:, 1] >= self.p[1] - pad) & (pts[:, 1] <= self.q[1] + pad))

    def bisector(self, mid: np.ndarray, n: np.ndarray, count: int) -> tuple:
        """`(index, points)`: for each line mid + s·n (n unit), `count` points on its stretch inside the box, or the
        one point where it crosses the segment."""
        if self.kind == "segment":
            p, q = np.array(self.p), np.array(self.q)
            d = q - p
            den = n[:, 0] * d[1] - n[:, 1] * d[0]
            ok = np.abs(den) > 1e-12
            den = np.where(ok, den, 1.0)
            w = p - mid
            s = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den  # along the line from mid
            t = (w[:, 0] * n[:, 1] - w[:, 1] * n[:, 0]) / den  # along the segment from p
            ok &= (t >= 0) & (t <= 1)
            idx = np.nonzero(ok)[0]
            return idx, mid[idx] + s[idx, None] * n[idx]
        lo = np.full(len(mid), -np.inf)
        hi = np.full(len(mid), np.inf)
        for k in (0, 1):
            a, b = self.p[k], self.q[k]
            with np.errstate(divide="ignore", invalid="ignore"):
                s0 = (a - mid[:, k]) / n[:, k]
                s1 = (b - mid[:, k]) / n[:, k]
            flat = np.abs(n[:, k]) < 1e-12
            inside = (mid[:, k] >= a) & (mid[:, k] <= b)
            s_lo = np.where(flat, np.where(inside, -np.inf, np.inf), np.minimum(s0, s1))
            s_hi = np.where(flat, np.where(inside, np.inf, -np.inf), np.maximum(s0, s1))
            lo, hi = np.maximum(lo, s_lo), np.minimum(hi, s_hi)
        ok = np.isfinite(lo) & np.isfinite(hi) & (hi >= lo)
        idx = np.nonzero(ok)[0]
        t = np.linspace(0.0, 1.0, count)
        s = lo[idx, None] + (hi[idx] - lo[idx])[:, None] * t[None, :]
        pts = mid[idx, None, :] + s[:, :, None] * n[idx, None, :]
        return np.repeat(idx, count), pts.reshape(-1, 2)


def _rot(phi, p):
    """Turns points `p` (..., 2) by `phi` (broadcast)."""
    c, s = np.cos(phi), np.sin(phi)
    return np.stack([c * p[..., 0] - s * p[..., 1], s * p[..., 0] + c * p[..., 1]], axis=-1)


def _seg_dist(p, a, b):
    """Distance from points p to segments a-b (broadcast, last axis 2)."""
    d = b - a
    dd = np.maximum(np.sum(d * d, axis=-1), 1e-300)
    t = np.clip(np.sum((p - a) * d, axis=-1) / dd, 0.0, 1.0)
    return np.linalg.norm(p - (a + t[..., None] * d), axis=-1)


def _seg_seg(a, b, c, d):
    """Distance between segments a-b and c-d (broadcast): 0 where they cross."""
    def cross(o, p, q):
        return (p[..., 0] - o[..., 0]) * (q[..., 1] - o[..., 1]) - (p[..., 1] - o[..., 1]) * (q[..., 0] - o[..., 0])

    hit = (np.sign(cross(a, b, c)) * np.sign(cross(a, b, d)) < 0) & (np.sign(cross(c, d, a)) * np.sign(cross(c, d, b)) < 0)
    best = np.minimum(np.minimum(_seg_dist(a, c, d), _seg_dist(b, c, d)),
                      np.minimum(_seg_dist(c, a, b), _seg_dist(d, a, b)))
    return np.where(hit, 0.0, best)


def _circumcentre(p0, p1, p2):
    """Each triple's circumcentre (n, 2), NaN where they are in line."""
    ax, ay = p0[:, 0], p0[:, 1]
    bx, by = p1[:, 0], p1[:, 1]
    cx, cy = p2[:, 0], p2[:, 1]
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    scale = np.maximum.reduce([np.abs(bx - ax), np.abs(by - ay), np.abs(cx - ax), np.abs(cy - ay), np.ones_like(ax)])
    bad = np.abs(d) < 1e-9 * scale ** 2
    d = np.where(bad, 1.0, d)
    ux = ((ax ** 2 + ay ** 2) * (by - cy) + (bx ** 2 + by ** 2) * (cy - ay) + (cx ** 2 + cy ** 2) * (ay - by)) / d
    uy = ((ax ** 2 + ay ** 2) * (cx - bx) + (bx ** 2 + by ** 2) * (ax - cx) + (cx ** 2 + cy ** 2) * (bx - ax)) / d
    out = np.column_stack([ux, uy])
    out[bad] = np.nan
    return out


def grashof(lengths) -> str:
    """A four-bar's Grashof class from its ground, input, coupler and output lengths."""
    g, a, c, b = lengths
    s, l = min(lengths), max(lengths)
    p_q = sum(lengths) - s - l
    if abs(s + l - p_q) < 1e-6 * l:
        return "change point (s + l = p + q: it can fold flat)"
    if s + l > p_q:
        return "non-Grashof (a triple rocker: no link turns fully)"
    if s == g:
        return "Grashof double crank (drag link)"
    if s == a:
        return "Grashof crank-rocker (the input turns fully)"
    if s == b:
        return "Grashof rocker-crank (the output turns fully)"
    return "Grashof double rocker (the coupler turns fully)"


@dataclass
class FourBar:
    """A synthesised four-bar: its pins `a0` (the input's ground pivot), `a1` (the input's moving pin), `b1` (the
    output's moving pin) and `b0` (the output's ground pivot), each where it stands at the first position (mm, the
    ground's plane; `a1` and `b1` are also each in its own link's frame there), its `lengths` (ground a0-b0, input
    a0-a1, coupler a1-b1, output b0-b1), its `grashof` class, its least `transmission` angle (deg) and the input turn
    it is at (`at`), its least `clearance` (mm, None without Avoids) and from what (`near`), and the input's turn at
    each position (`turns`, deg)."""

    a0: tuple
    a1: tuple
    b1: tuple
    b0: tuple
    transmission: float
    at: float
    clearance: float | None
    near: str | None
    turns: tuple
    output_turns: tuple
    lengths: tuple = field(default=())
    grashof: str = ""

    def text(self) -> str:
        g, a, c, b = self.lengths
        pins = ", ".join(f"{k} ({p[0]:.4g}, {p[1]:.4g})" for k, p in (("a0", self.a0), ("a1", self.a1),
                                                                         ("b1", self.b1), ("b0", self.b0)))
        clear = "" if self.clearance is None else f", {self.clearance:.3g}mm clear ({self.near})"
        return (f"{pins}: ground {g:.4g}, input {a:.4g}, coupler {c:.4g}, output {b:.4g}mm, {self.grashof}; the "
                f"transmission angle at least {self.transmission:.3g}deg (input at {self.at:.3g}deg){clear}")


@dataclass
class Synthesis:
    """What `synthesise` found: `found` (ranked, best first), `tried` (how many candidates were run) and `dropped`
    ({why: how many})."""

    kind: str
    found: list
    tried: int
    dropped: dict

    @property
    def best(self) -> FourBar:
        return self.found[0]

    def __iter__(self):
        return iter(self.found)

    def __len__(self) -> int:
        return len(self.found)

    def __getitem__(self, k):
        return self.found[k]

    def text(self) -> str:
        lines = [f"{self.kind}: {self.tried} candidates run, {len(self.found)} kept"]
        lines += [f"  {why}: {n} dropped" for why, n in self.dropped.items() if n]
        lines += [f"  {k + 1}. {f.text()}" for k, f in enumerate(self.found)]
        return "\n".join(lines)


class _Problem:
    """The positions, the regions and the rules of one synthesis."""

    def __init__(self, kind, source, avoid, steps, grid, keep, least):
        self.kind, self.source = kind, source
        self.avoid = tuple(avoid)
        if not all(isinstance(a, Avoid) for a in self.avoid):
            raise _bad("synthesise avoid is a list of mech.Avoid(link, p, q, clear, of=)", source)
        for name, v, lo in (("steps", steps, 8), ("grid", grid, 3), ("keep", keep, 1)):
            if not isinstance(v, int) or isinstance(v, bool) or v < lo:
                raise _bad(f"synthesise {name} is a whole number, at least {lo}, got {value_text(v)}", source)
        self.steps, self.grid, self.keep = steps, grid, keep
        self.least = None if least is None else _deg(least, "synthesise least", source)
        self.dropped = {"will not reach (a link too short, or a toggle)": 0, "the other branch": 0,
                        "the wrong order": 0, "too close": 0, "no centre in its region": 0}


def _run(prob: _Problem, a0, a1, b1, b0, marks, flip, steps: int) -> dict:
    """Runs n candidates (arrays (n, 2)) through the input turns `marks` ((n, P) rad, the precision positions' input
    turns from the first) and returns what each did. `flip`: the output turns at the marks to reach ((n, P), or
    None in motion generation, where b1's places `targets` are checked instead)."""
    n, P = marks.shape
    per = max(2, steps // max(P - 1, 1))
    pieces = [marks[:, :1]]
    idx = [0]
    for k in range(P - 1):
        t = np.linspace(0.0, 1.0, per + 1)[1:]
        pieces.append(marks[:, k:k + 1] + (marks[:, k + 1:k + 2] - marks[:, k:k + 1]) * t[None, :])
        idx.append(idx[-1] + per)
    theta = np.concatenate(pieces, axis=1)  # (n, S)
    r_in = a1 - a0
    P_ = a0[:, None, :] + _rot(theta, r_in[:, None, :])  # a1 at each step
    lc = np.linalg.norm(b1 - a1, axis=1)
    lo = np.linalg.norm(b1 - b0, axis=1)
    dv = P_ - b0[:, None, :]
    d = np.linalg.norm(dv, axis=-1)
    d_safe = np.maximum(d, 1e-12)
    e = dv / d_safe[..., None]
    perp = np.stack([-e[..., 1], e[..., 0]], axis=-1)
    along = (lo[:, None] ** 2 - lc[:, None] ** 2 + d ** 2) / (2 * d_safe)
    h2 = lo[:, None] ** 2 - along ** 2
    reach = np.all(h2 > TOGGLE * np.maximum(lo, 1.0)[:, None] ** 2, axis=1)
    e0 = (a1 - b0) / np.maximum(np.linalg.norm(a1 - b0, axis=1), 1e-12)[:, None]
    side = np.sign(np.sum((b1 - b0) * np.stack([-e0[:, 1], e0[:, 0]], axis=-1), axis=1))
    side = np.where(side == 0, 1.0, side)
    h = np.sqrt(np.maximum(h2, 0.0))
    Q = b0[:, None, :] + along[..., None] * e + (side[:, None] * h)[..., None] * perp  # b1 at each step
    # the transmission angle at b1, between the coupler (b1 -> a1) and the output (b1 -> b0), from a toggle
    u, w = P_ - Q, b0[:, None, :] - Q
    cosmu = np.sum(u * w, axis=-1) / np.maximum(np.linalg.norm(u, axis=-1) * np.linalg.norm(w, axis=-1), 1e-12)
    mu = np.degrees(np.arccos(np.clip(cosmu, -1.0, 1.0)))
    dist = np.minimum(mu, 180.0 - mu)
    worst = np.argmin(dist, axis=1)
    least = dist[np.arange(n), worst]
    # the output's turn about b0 at each step, from the first position
    ang0 = np.arctan2(b1[:, 1] - b0[:, 1], b1[:, 0] - b0[:, 0])
    ang = np.unwrap(np.arctan2(Q[..., 1] - b0[:, None, 1], Q[..., 0] - b0[:, None, 0]), axis=1) - ang0[:, None]
    phi = ang
    at_marks = phi[:, idx]
    if flip is not None:
        err = np.degrees(np.abs(np.angle(np.exp(1j * (at_marks - flip)))))
        branch = np.all(err < REACH, axis=1)
    else:
        branch = np.ones(n, bool)
    # the coupler's motion: from (a1, b1) at the first position to (P, Q)
    cturn = (np.arctan2(Q[..., 1] - P_[..., 1], Q[..., 0] - P_[..., 0])
             - np.arctan2(b1[:, 1] - a1[:, 1], b1[:, 0] - a1[:, 0])[:, None])
    clear = np.full(n, np.inf)
    near = np.full(n, -1)
    for k, av in enumerate(prob.avoid):
        p, q = np.array(av.p), np.array(av.q)
        if av.link == "ground":
            ps, qs = np.broadcast_to(p, P_.shape), np.broadcast_to(q, P_.shape)
        elif av.link == "input":
            ps = a0[:, None, :] + _rot(theta, (p - a0)[:, None, :])
            qs = a0[:, None, :] + _rot(theta, (q - a0)[:, None, :])
        elif av.link == "output":
            ps = b0[:, None, :] + _rot(phi, (p - b0)[:, None, :])
            qs = b0[:, None, :] + _rot(phi, (q - b0)[:, None, :])
        else:
            ps = P_ + _rot(cturn, (p - a1)[:, None, :])
            qs = P_ + _rot(cturn, (q - a1)[:, None, :])
        if av.of == "a1":
            dd = _seg_dist(P_, ps, qs)
        elif av.of == "b1":
            dd = _seg_dist(Q, ps, qs)
        elif av.of == "pins":
            dd = np.minimum(_seg_dist(P_, ps, qs), _seg_dist(Q, ps, qs))
        else:
            dd = _seg_seg(P_, Q, ps, qs)
        m = np.min(dd, axis=1)
        ok_k = m >= av.clear
        better = m < clear
        near = np.where(better, k, near)
        clear = np.minimum(clear, m)
        if k == 0:
            fail = ~ok_k
        else:
            fail = fail | ~ok_k
    if not prob.avoid:
        fail = np.zeros(n, bool)
    return {"reach": reach, "branch": branch, "least": least, "where": np.degrees(theta[np.arange(n), worst]),
            "clear": clear, "near": near, "fail": fail, "phi": np.degrees(at_marks), "Q": Q[:, idx]}


def _rank(prob: _Problem, cands: list) -> list:
    """Candidates `(a0, a1, b1, b0, marks, flip)` run, dropped by the rules and ranked best first: every one at a
    sixth of `steps` (`COARSE`), the best `RANKED` of those again at `steps`, which decides."""
    a0 = np.concatenate([c[0] for c in cands])
    a1 = np.concatenate([c[1] for c in cands])
    b1 = np.concatenate([c[2] for c in cands])
    b0 = np.concatenate([c[3] for c in cands])
    marks = np.concatenate([c[4] for c in cands])
    flip = None if cands[0][5] is None else np.concatenate([c[5] for c in cands])
    coarse = max(COARSE, prob.steps // 6)
    keep, scores = [], []
    for s in range(0, len(a0), CAP):
        sl = slice(s, s + CAP)
        r = _run(prob, a0[sl], a1[sl], b1[sl], b0[sl], marks[sl], None if flip is None else flip[sl], coarse)
        ok = _survivors(prob, r)
        keep.append(np.nonzero(ok)[0] + s)
        scores.append(r["least"][ok])
    keep, scores = np.concatenate(keep), np.concatenate(scores)
    top = keep[np.argsort(-scores, kind="stable")[:RANKED]]
    if not len(top):
        return []
    r = _run(prob, a0[top], a1[top], b1[top], b0[top], marks[top], None if flip is None else flip[top], prob.steps)
    ok = _survivors(prob, r)
    order = sorted(np.nonzero(ok)[0], key=lambda i: (-round(float(r["least"][i]), 6),
                                                    -(float(r["clear"][i]) if prob.avoid else 0.0)))
    return [_fourbar(prob, a0[top[i]], a1[top[i]], b1[top[i]], b0[top[i]], marks[top[i]], r, i) for i in order]


def _survivors(prob: _Problem, r: dict) -> np.ndarray:
    """Which candidates of a run keep to the rules; the rest counted under why they were dropped."""
    prob.dropped["will not reach (a link too short, or a toggle)"] += int(np.sum(~r["reach"]))
    ok = r["reach"]
    prob.dropped["the other branch"] += int(np.sum(ok & ~r["branch"]))
    ok = ok & r["branch"]
    prob.dropped["too close"] += int(np.sum(ok & r["fail"]))
    return ok & ~r["fail"]


def _fourbar(prob, a0, a1, b1, b0, marks, r, i) -> FourBar:
    t = lambda p: (float(p[0]) + 0.0, float(p[1]) + 0.0)  # noqa: E731
    lengths = (float(np.linalg.norm(b0 - a0)), float(np.linalg.norm(a1 - a0)), float(np.linalg.norm(b1 - a1)),
               float(np.linalg.norm(b1 - b0)))
    near = None if not prob.avoid or r["near"][i] < 0 else prob.avoid[int(r["near"][i])].label()
    return FourBar(t(a0), t(a1), t(b1), t(b0), float(r["least"][i]), float(r["where"][i]),
                   float(r["clear"][i]) if prob.avoid else None, near,
                   tuple(float(math.degrees(m)) for m in marks), tuple(float(p) for p in r["phi"][i]),
                   lengths, grashof(lengths))


def _distinct(found: list, keep: int, size: float) -> list:
    """The best `keep`, each at least a fiftieth of the mechanism's size from those before it (a grid's neighbours are
    one design)."""
    out = []
    for f in found:
        if all(math.dist(f.a1, g.a1) + math.dist(f.b1, g.b1) > size / 50 for g in out):
            out.append(f)
        if len(out) == keep:
            break
    return out


def _function(prob: _Problem, turns, input, output, pin, centre) -> Synthesis:
    src = prob.source
    if not isinstance(turns, (tuple, list)) or len(turns) not in (2, 3):
        raise _bad("synthesise turns is two or three (input turn, output turn) pairs, the first where the links are "
                   "drawn: [(0*deg, 0*deg), (80*deg, 95*deg)]", src)
    pairs = []
    for k, tp in enumerate(turns):
        if not isinstance(tp, (tuple, list)) or len(tp) != 2:
            raise _bad(f"synthesise turns[{k}] is (input turn, output turn), got {value_text(tp)}", src)
        pairs.append((math.radians(_deg(tp[0], "turns input", src)), math.radians(_deg(tp[1], "turns output", src))))
    th = np.array([p[0] for p in pairs])
    ph = np.array([p[1] for p in pairs])
    if not (np.all(np.diff(th) > 1e-9) or np.all(np.diff(th) < -1e-9)):
        raise _bad("synthesise turns: the input's turns run one way through the positions (each past the last), got "
                   + ", ".join(f"{math.degrees(t):g}deg" for t in th), src)
    a0, b0 = np.array(_pt(input, "synthesise input", src)), np.array(_pt(output, "synthesise output", src))
    region = _Region(pin, "synthesise pin", src)
    box = None if centre is None else _Region(centre, "synthesise centre", src)
    if box is not None and box.kind != "box" and len(pairs) == 3:
        raise _bad("synthesise centre with three positions is a box ((u0, v0), (u1, v1)) that bounds the input's pin "
                   "(their circumcentre: one point), not a line of places", src)
    if len(pairs) == 2 and box is None:
        raise _bad("synthesise with two positions needs centre=, a box where the input's pin may go: two positions "
                   "leave it anywhere on a line", src)
    th0, ph0 = th - th[0], ph - ph[0]
    size = max(1.0, float(np.linalg.norm(b0 - a0)), math.dist(region.p, region.q))

    def candidates(pts, cbox_pts=None):
        # b1's places seen from the input link (its turns undone)
        n = len(pts)
        seen = []
        for k in range(len(pairs)):
            world = b0 + _rot(ph0[k], pts - b0)
            seen.append(a0 + _rot(-th0[k], world - a0))
        if len(pairs) == 3:
            c = _circumcentre(*seen)
            ok = np.all(np.isfinite(c), axis=1)
            if box is not None:
                ok &= box.inside(np.nan_to_num(c, nan=1e300))
            prob.dropped["no centre in its region"] += int(np.sum(~ok))
            b1, a1 = pts[ok], c[ok]
        else:
            mid = (seen[0] + seen[1]) / 2
            dv = seen[1] - seen[0]
            ln = np.linalg.norm(dv, axis=1)
            moving = ln > 1e-9
            nrm = np.stack([-dv[:, 1], dv[:, 0]], axis=-1) / np.maximum(ln, 1e-12)[:, None]
            count = prob.grid if cbox_pts is None else max(3, prob.grid // 3)
            target = box if cbox_pts is None or box.kind == "segment" else cbox_pts
            ix, c = target.bisector(mid[moving], nrm[moving], count)
            src_idx = np.nonzero(moving)[0][ix] if len(ix) else np.array([], int)
            prob.dropped["no centre in its region"] += int(n - len(np.unique(src_idx)))
            b1, a1 = pts[src_idx], c
        m = len(b1)
        return (np.broadcast_to(a0, (m, 2)).copy(), a1, b1, np.broadcast_to(b0, (m, 2)).copy(),
                np.broadcast_to(th0, (m, len(pairs))).copy(), np.broadcast_to(ph0, (m, len(pairs))).copy())

    tried = 0
    pool = []
    first = candidates(region.grid(prob.grid))
    tried += len(first[0])
    if len(first[0]):
        pool = _rank(prob, [first])
    step = region.spacing(prob.grid)
    cstep = box.spacing(prob.grid) if box is not None and box.kind == "box" else None
    for _ in range(REFINE):
        best = _distinct(pool, prob.keep, size)
        if not best:
            break
        step, cstep = step / 3, (None if cstep is None else cstep / 3)
        cands = []
        for f in best:
            pts = region.around(f.b1, step, max(5, prob.grid // 3))
            sub = None
            if box is not None and box.kind == "box" and len(pairs) == 2:
                lo = (max(box.p[0], f.a1[0] - cstep), max(box.p[1], f.a1[1] - cstep))
                hi = (min(box.q[0], f.a1[0] + cstep), min(box.q[1], f.a1[1] + cstep))
                sub = _Region((lo, hi), "centre", src) if (hi[0] - lo[0]) + (hi[1] - lo[1]) > 1e-9 else None
            got = candidates(pts, sub)
            if len(got[0]):
                cands.append(got)
        if not cands:
            break
        tried += sum(len(c[0]) for c in cands)
        pool = sorted(pool + _rank(prob, cands), key=lambda f: (-round(f.transmission, 6),
                                                               -(f.clearance if f.clearance is not None else 0)))
    return _finish(prob, "function generation", pool, tried, size)


def _motion(prob: _Problem, poses, pins, centres) -> Synthesis:
    src = prob.source
    if not isinstance(poses, (tuple, list)) or len(poses) not in (2, 3):
        raise _bad("synthesise poses is two or three (u, v, turn) of the coupler's frame, the first where it is "
                   "drawn", src)
    ps = []
    for k, p in enumerate(poses):
        if not isinstance(p, (tuple, list)) or len(p) != 3:
            raise _bad(f"synthesise poses[{k}] is (u, v, turn), got {value_text(p)}", src)
        ps.append((_mm(p[0], "pose u", src), _mm(p[1], "pose v", src), math.radians(_deg(p[2], "pose turn", src))))
    if not isinstance(pins, (tuple, list)) or len(pins) != 2:
        raise _bad("synthesise pins is (where a1 may go, where b1 may go) on the coupler, in its own frame", src)
    regions = [_Region(r, f"synthesise pins[{k}]", src) for k, r in enumerate(pins)]
    if centres is None:
        centres = (None, None)
    if not isinstance(centres, (tuple, list)) or len(centres) != 2:
        raise _bad("synthesise centres is (where a0 may go, where b0 may go) on the ground: two boxes", src)
    boxes = [None if c is None else _Region(c, f"synthesise centres[{k}]", src) for k, c in enumerate(centres)]
    if any(b is not None and b.kind != "box" for b in boxes):
        raise _bad("synthesise centres are boxes ((u0, v0), (u1, v1)) where the ground pivots may go", src)
    if len(ps) == 2 and any(b is None for b in boxes):
        raise _bad("synthesise with two poses needs centres=, a box for each ground pivot: two positions leave each "
                   "anywhere on a line", src)
    size = max(1.0, max(math.dist(r.p, r.q) for r in regions), max(math.dist(ps[0][:2], p[:2]) for p in ps))

    def world(k, pts):
        u, v, t = ps[k]
        return _rot(t, pts) + np.array([u, v])

    def dyads(region: _Region, box, pts, count):
        """`(pins at the first pose in the ground, centres)` of the region's places with a centre in the box."""
        seen = [world(k, pts) for k in range(len(ps))]
        if len(ps) == 3:
            c = _circumcentre(*seen)
            ok = np.all(np.isfinite(c), axis=1)
            if box is not None:
                ok &= box.inside(np.nan_to_num(c, nan=1e300))
            prob.dropped["no centre in its region"] += int(np.sum(~ok))
            return seen[0][ok], c[ok]
        mid = (seen[0] + seen[1]) / 2
        dv = seen[1] - seen[0]
        ln = np.linalg.norm(dv, axis=1)
        moving = ln > 1e-9
        nrm = np.stack([-dv[:, 1], dv[:, 0]], axis=-1) / np.maximum(ln, 1e-12)[:, None]
        ix, c = box.bisector(mid[moving], nrm[moving], count)
        src_idx = np.nonzero(moving)[0][ix] if len(ix) else np.array([], int)
        prob.dropped["no centre in its region"] += int(len(pts) - len(np.unique(src_idx)))
        return seen[0][src_idx], c

    def turns_of(pin0, centre):
        """The crank's turn about its centre at each pose, from the first (n, P) rad, and whether it runs one way."""
        seen = [world(k, _from_first(pin0)) for k in range(len(ps))]
        ang = np.stack([np.arctan2(s[:, 1] - centre[:, 1], s[:, 0] - centre[:, 0]) for s in seen], axis=1)
        d = np.angle(np.exp(1j * np.diff(ang, axis=1)))
        marks = np.concatenate([np.zeros((len(centre), 1)), np.cumsum(d, axis=1)], axis=1)
        one_way = np.all(d > 1e-9, axis=1) | np.all(d < -1e-9, axis=1)
        return marks, one_way

    def _from_first(pts_world0):
        u, v, t = ps[0]
        return _rot(-t, pts_world0 - np.array([u, v]))

    def pairs(da, db):
        (pa, ca), (pb, cb) = da, db
        na, nb = len(pa), len(pb)
        if na == 0 or nb == 0:
            return None
        if na * nb > CAP:
            rng = np.random.default_rng(0)  # thinned the same way every run
            keep_a = rng.choice(na, size=min(na, int(math.sqrt(CAP))), replace=False)
            keep_b = rng.choice(nb, size=min(nb, int(math.sqrt(CAP))), replace=False)
            pa, ca, pb, cb = pa[keep_a], ca[keep_a], pb[keep_b], cb[keep_b]
            na, nb = len(pa), len(pb)
        ia, ib = np.repeat(np.arange(na), nb), np.tile(np.arange(nb), na)
        a0, a1, b1, b0 = ca[ia], pa[ia], pb[ib], cb[ib]
        marks, one_way = turns_of(a1, a0)
        prob.dropped["the wrong order"] += int(np.sum(~one_way))
        a0, a1, b1, b0, marks = a0[one_way], a1[one_way], b1[one_way], b0[one_way], marks[one_way]
        # the output's turn about b0 at each pose: b1's places about its centre
        seen = [world(k, _from_first(b1)) for k in range(len(ps))]
        ang = np.stack([np.arctan2(s[:, 1] - b0[:, 1], s[:, 0] - b0[:, 0]) for s in seen], axis=1)
        flip = np.concatenate([np.zeros((len(b0), 1)), np.cumsum(np.angle(np.exp(1j * np.diff(ang, axis=1))),
                                                                 axis=1)], axis=1)
        return (a0, a1, b1, b0, marks, flip)

    count = max(3, prob.grid // 2)
    da = dyads(regions[0], boxes[0], regions[0].grid(prob.grid), count)
    db = dyads(regions[1], boxes[1], regions[1].grid(prob.grid), count)
    got = pairs(da, db)
    tried = 0 if got is None else len(got[0])
    pool = _rank(prob, [got]) if got is not None and len(got[0]) else []
    steps = [r.spacing(prob.grid) for r in regions]
    for _ in range(REFINE):
        best = _distinct(pool, prob.keep, size)
        if not best:
            break
        steps = [s / 3 for s in steps]
        cands = []
        for f in best:
            pa = _from_first(np.array([f.a1]))[0]
            pb = _from_first(np.array([f.b1]))[0]
            g = max(5, prob.grid // 3)
            got = pairs(dyads(regions[0], boxes[0], regions[0].around(pa, steps[0], g), 5),
                        dyads(regions[1], boxes[1], regions[1].around(pb, steps[1], g), 5))
            if got is not None and len(got[0]):
                cands.append(got)
        if not cands:
            break
        tried += sum(len(c[0]) for c in cands)
        pool = sorted(pool + _rank(prob, cands), key=lambda f: (-round(f.transmission, 6),
                                                               -(f.clearance if f.clearance is not None else 0)))
    return _finish(prob, "motion generation", pool, tried, size)


def _finish(prob: _Problem, kind: str, pool: list, tried: int, size: float) -> Synthesis:
    found = _distinct(pool, prob.keep, size)
    if not found:
        why = "; ".join(f"{w}: {n}" for w, n in prob.dropped.items() if n) or "no candidate"
        raise _bad(f"synthesise ({kind}): no four-bar reaches every position on one branch within its regions "
                   f"({tried} tried; dropped {why}); widen pin= or centre=, relax an Avoid, or change a position",
                   prob.source)
    if prob.least is not None and found[0].transmission < prob.least:
        raise _bad(f"synthesise ({kind}): the best four-bar's transmission angle is {found[0].transmission:.3g}deg, "
                   f"under least={prob.least:g}deg ({found[0].text()}); widen pin= or centre=, or bring the positions "
                   f"closer", prob.source)
    return Synthesis(kind, found, tried, dict(prob.dropped))


def synthesise(*, turns=None, input=None, output=None, pin=None, centre=None, poses=None, pins=None, centres=None,
               avoid=(), least=None, steps: int = STEPS, grid: int = GRID, keep: int = KEEP) -> Synthesis:
    """A four-bar through two or three positions (the module docstring): function generation with `turns=`,
    `input=`, `output=`, `pin=` (where b1 may go, on the output link) and `centre=` (where a1 may go, on the input
    link); motion generation with `poses=`, `pins=` and `centres=`. Refused as `bad-linkage` at its line when nothing
    found reaches every position."""
    source = caller_source()
    prob = _Problem("", source, avoid, steps, grid, keep, least)
    if turns is not None:
        if poses is not None or pins is not None or centres is not None:
            raise _bad("synthesise takes turns= (function generation: input=, output=, pin=, centre=) or poses= "
                       "(motion generation: pins=, centres=), not both", source)
        if input is None or output is None or pin is None:
            raise _bad("synthesise turns= needs input= and output= (the two links' ground pivots) and pin= (where "
                       "the coupler's pin on the output link may go)", source)
        return _function(prob, turns, input, output, pin, centre)
    if poses is not None:
        if input is not None or output is not None or pin is not None or centre is not None:
            raise _bad("synthesise poses= (motion generation) takes pins= and centres=, not input=, output=, pin= "
                       "or centre=", source)
        if pins is None:
            raise _bad("synthesise poses= needs pins=, where each crank's pin may go on the coupler", source)
        return _motion(prob, poses, pins, centres)
    raise _bad("synthesise takes turns= (function generation) or poses= (motion generation)", source)
