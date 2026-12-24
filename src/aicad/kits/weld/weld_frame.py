"""A welded frame's stiffness and strength (the bicycle's finding 4): the weld kit's tubes read as a space frame
(`aicad.kits.weld.space_frame`) and loaded, `weld.frame_checks(self, holds=, cases=)`.

**The model** (`tube_frame`). Each tube of the assembly's weld joints is a run of round beams along its centreline,
its straight legs and a chord across each bend, split at every point a joint, a load or a hold reaches it; its
section is round (`od` x `wall`; an oval end is read as round; a butted tube's wall stretch by stretch, split where
its butts, tapers and middle meet, each taper at its thinner end: so a welded end reads its butt's wall) and its
metal its material's (`aicad.structure.data`). A `weld.tab`'s plate is no member (a load or hold `on=` it is
refused).
A cope welds the branch's end, rigidly, to the nearest point of each run's centreline (an arm where the branch ends
off the run's axis, as a seat stay does beside the seat tube); a slot or a socket welds the tube's end to the part it
is welded to, which is taken as rigid (a dropout plate, a fork crown): one node at the part's origin. The welds are
rigid: no joint flexes and no tube wall ovalises where another meets it, so the frame reads stiffer than a real one.
A branch's stresses are read at its weld's toe, where it leaves the run's outside: sqrt(R² - e²) in from its end,
R the run's radius and e how far its end lies off the run's axis (a square tee's; a slanted branch's toe lies further
in on one side, its heel nearer); a run's at the node.

**Loads and holds**: `weld.FrameLoad(at=(x, y, z), force=(fx, fy, fz), moment=None, on=None)` and `weld.Hold(at=, fix="xyz",
on=None)`, points in the assembly's axes; on the tube whose centreline passes nearest within its radius (or `on=` a
tube or a welded part), joined to it by a rigid arm when off its axis. `weld.pedalling(bb=, axle=)` is ISO 4210-6's
pedalling load as two cases, the left and the right pedal.

**The checks**, one a case and one a fatigue pair:
- `frame <case>: tubes within yield`: each tube's largest von Mises stress (axial, bending and torsion at its
  outside, at its ends, where a frame loaded at its nodes has its peaks) against its metal's yield; the note lists
  every tube's.
- `frame fatigue <case> to <case>`: `weld.Cycles((a, b), count)` reads each tube end's stress range between the
  states `a` and `b` (one case: from unloaded), against the allowable range at `count` cycles: at a welded end the
  lesser of the weld's (`FAT` class 71, EN 1993-1-9 and IIW, slope 3: FAT (2e6 / N)^(1/3)) and the parent tube's
  (Shigley's S-N line for 4130, fully reversed); elsewhere the tube's. Nominal stresses: the hot-spot stress at a
  tube-to-tube toe is higher (no joint's concentration factor is read), and 4130's heat-affected zone is softer.
- `weld.Stiffness(case, at=, along=(0, 1, 0), per=None, floor=None, on=None)`: the load per mm the point moves along `along`
  (`per` the force, default the case's first load's): information, or against `floor`.
- `weld.Weight(factor=1.0)` in a case: the tubes' own weight (section x length x density), times a partial factor.
- `buckling=weld.Buckling(curve="a", gamma_m1=1.0, k=1.0)`, `frame <case>: tubes don't buckle`: each tube's
  compression against EN 1993-1-1 6.3.1's chi A f_y / gamma_M1 over the length between the points it is held at
  (its welds and holds, those within one OD one point; a free end twice its length); no beam-column interaction.
- `weld.Deflection(case, at=, along=(0, 0, -1), limit=None)`: how far a point moves, against `limit` (a length).
- `weld.Frequency(case, floor=None)`: the first vertical frequency by Rayleigh's quotient on the case's static
  shape, its downward loads its weights; against `floor` (Hz).
(The truss bridge's: `examples/bridge`.)

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import itertools
import math

from aicad.cards import Source, sourced
from aicad.core.declaration import moved as _moved_to
from aicad.core.part import Assembly, Part
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot
from aicad.core.graph import bad_check_args as _err
from aicad.core.vec import sub as _sub
from aicad.core.part_fields import optional
from aicad import materials as registry
from aicad.materials import density

MERGE = 0.5  # mm: points along a tube this near are one node (numeric tolerance, not engineering data)
REACH = 1.0  # mm past a tube's outside a load or hold without on= may lie and still be on it

ISO_4210_6 = Source("ISO 4210-6:2014 Cycles, test methods for frame and fork", "4.3 the pedalling test: 1100N "
                    "(racing bicycles; 1000N city, trekking and young adult, 1200N mountain) down on each pedal in "
                    "turn, the dummy cranks 175mm long at 45deg forward and down, the pedal 150mm out from the "
                    "frame's mid-plane, the rear dropouts on a dummy axle and the front on a roller, 100,000 cycles; "
                    "4.5 the vertical test: 1200N on the seat post, 50,000 cycles", "standard",
                    note="from memory, unread (the standard is sold; no open copy fetched): check the forces, the "
                         "crank angle and the counts against it before trusting a margin")
CHAIN = Source("a pedalling crank's torque taken by its chain", "T = F x (the pedal's lever about the spindle) / r "
               "(the chainring's pitch radius), the chain's top run along the tangent over the ring and the rear "
               "cog", "typical",
               note="assumed: the test's dummy crank set held by a chain to the rear axle, a 50T ring (r 101mm) and a "
                    "17T cog (r 34.7mm, 12.7mm pitch), the chainline 43.5mm out on the right (a road double's)")
EN_1993_1_9 = Source("EN 1993-1-9:2005 Fatigue (and the IIW Recommendations, Hobbacher 2016)", "a fillet-welded "
                     "load-carrying joint, the crack at the toe: detail category 71 (delta sigma_C 71MPa at 2e6 "
                     "cycles), slope m 3: delta sigma_R = delta sigma_C (2e6 / N)^(1/3); gamma_Mf 1.0", "standard",
                     note="from memory, unread: the class for a thin tube-to-tube TIG weld is a choice (EN 1993-1-9 "
                          "Table 8.7's lattice joints run 45 to 90 by the walls); nominal stresses, no hot-spot factor")
SHIGLEY_SN = Source("Shigley's Mechanical Engineering Design, chapter 6", "S_e' = 0.5 S_ut; the S-N line from f S_ut "
                    "at 1e3 cycles (f 0.9) to S_e at 1e6; the surface factor k_a = 4.51 S_ut^-0.265 (machined or "
                    "cold drawn)", "typical",
                    note="from memory, unread; fully reversed, no size or mean-stress factor (the welds govern)")
POISSON = Source("steel's Poisson's ratio", "0.29", "typical", note="assumed: a handbook value; G = E / (2 (1 + nu))")
# the metals whose parent S-N line is Shigley's steel line (SHIGLEY_SN), each read at its own `ultimate_strength`
# (`aicad.materials`: 4130's 670MPa, S355's 490MPa)
TENSILE = ("steel_4130", "steel_s355")
FAT = sourced(Quantity(71.0, "stress"), EN_1993_1_9)
NU = 0.29
GRAVITY = 9.80665  # m/s^2: standard gravity (CGPM 1901)
NOISE_N = 1e-3  # N: an axial force this small is the solve's rounding, not compression


@dataclasses.dataclass(frozen=True)
class FrameLoad:
    """A force (N, three quantities) and a moment (N·m, three, or None) at point `at` of the assembly, on the tube
    nearest it or `on` a tube or welded part."""

    at: tuple
    force: tuple
    moment: tuple | None = None
    on: object = None
    source: str | None = dataclasses.field(default=None, compare=False)


@dataclasses.dataclass(frozen=True)
class Hold:
    """A support at point `at`: `fix` the held dofs ("xyz" the translations, or names x y z rx ry rz), on the tube
    nearest it or `on` a tube or welded part."""

    at: tuple
    fix: object = "xyz"
    on: object = None
    source: str | None = dataclasses.field(default=None, compare=False)


@dataclasses.dataclass(frozen=True)
class Cycles:
    """A fatigue load: `count` cycles between the states of `cases` (two case names), or from unloaded to one."""

    cases: tuple
    count: int


@dataclasses.dataclass(frozen=True)
class Stiffness:
    """The stiffness at `at` along `along` under `case`: `per` (a force; default the case's first `FrameLoad`'s)
    over the point's movement; `floor` (N/mm, a force per length) to check it against, or None for information; `on` the tube
    or welded part the point moves with (default the tube nearest it, within its radius)."""

    case: str
    at: tuple
    along: tuple = (0.0, 1.0, 0.0)
    per: object = None
    floor: object = None
    on: object = None


@dataclasses.dataclass(frozen=True)
class Weight:
    """The tubes' own weight in a case, `factor` times it (a partial factor: 1.35 for a bridge's permanent load),
    straight down (the assembly's -z): each tube stretch's mass (its section, length and material's density) halved
    onto its two nodes. The beads, the copes' cut ends and any part that is not a tube are left out (give those as
    `Load`s)."""

    factor: float = 1.0


@dataclasses.dataclass(frozen=True)
class Buckling:
    """Each tube in compression against EN 1993-1-1 6.3.1's flexural buckling resistance chi A f_y / `gamma_m1`,
    on buckling `curve` (Table 6.2: "a" a hot finished hollow section, "c" a cold formed or welded one), over the
    length between the points other tubes or holds hold it at times `k` (1: pinned at both, the safe reading of a
    lattice's welded nodes; EN 1993-1-1 BB.1.3 allows 0.9 for a hollow chord and 0.75 for its braces)."""

    curve: str = "a"
    gamma_m1: float = 1.0
    k: float = 1.0


@dataclasses.dataclass(frozen=True)
class Deflection:
    """How far point `at` moves along `along` under `case`: information, or against `limit` (a length: a span over
    360)."""

    case: str
    at: tuple
    along: tuple = (0.0, 0.0, -1.0)
    limit: object = None
    on: object = None


@dataclasses.dataclass(frozen=True)
class Frequency:
    """The frame's first vertical frequency by Rayleigh's quotient on its static shape under `case`, whose loads (all
    downward: weights, its `Weight` and the masses it carries as `Load`s) are its masses: f = sqrt(g sum(W u) /
    sum(W u^2)) / 2 pi. Information, or against `floor` (Hz: EN 1990 A2.4.3.2 asks a footbridge under 5Hz for a
    comfort check)."""

    case: str
    floor: object = None


def _pt(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise _err(f"{what} is a point (x, y, z) of lengths, like (0*mm, 0*mm, 0*mm), got {value_text(p)}", source)
    return tuple(require(c, "length", what, source).value for c in p)


def _vec(v, dim: str, what: str, source) -> tuple:
    if not (isinstance(v, (tuple, list)) and len(v) == 3):
        raise _err(f"{what} is three {dim}s (x, y, z), got {value_text(v)}", source)
    return tuple(require(c, dim, what, source).value for c in v)


# --- the model ------------------------------------------------------------------------------------------------------

def _on_segment(seg, p) -> tuple[float, tuple, float]:
    """`(t, q, gap)`: the point q of segment `seg` nearest `p`, its parameter t (0 to 1) and how far p lies."""
    a, b = seg
    d = _sub(b, a)
    n = _dot(d, d)
    t = 0.0 if n < 1e-18 else max(0.0, min(1.0, _dot(_sub(p, a), d) / n))
    q = tuple(x + t * c for x, c in zip(a, d))
    return t, q, math.dist(p, q)


class _Run:
    """One tube's polyline (its legs, a chord across each bend) and the stations on it."""

    def __init__(self, part, legs):
        self.part = part
        pts = [legs[0][0]]
        for a, b in legs:
            if math.dist(pts[-1], a) > 1e-9:
                pts.append(a)
            pts.append(b)
        self.points = pts
        self.segments = list(itertools.pairwise(pts))
        self.stations = {}  # arc position -> point
        for p in pts:
            self.station(p)
        if optional(part, "butt"):  # a butted tube: a station where each butt, taper and the middle meet
            from aicad.kits.weld import butt_stations

            for at, _ in butt_stations(part):
                self.station(self.point_at(at))

    def point_at(self, s: float) -> tuple:
        """The polyline's point `s` mm along it from its start (clamped to its ends)."""
        s0 = 0.0
        for a, b in self.segments:
            length = math.dist(a, b)
            if s <= s0 + length or (a, b) == self.segments[-1]:
                t = 0.0 if length < 1e-12 else max(0.0, min(1.0, (s - s0) / length))
                return tuple(x + t * (y - x) for x, y in zip(a, b))
            s0 += length
        return self.points[-1]

    def wall(self, s0: float, s1: float) -> float:
        """The tube's wall (mm) between arc positions `s0` and `s1`: its one wall, or a butted tube's least there
        (`weld.wall_at` at both ends and at any butt station within MERGE of the stretch: the wall runs linearly
        between the butt stations, each a station of the run unless it merged into one nearby)."""
        if not optional(self.part, "butt"):
            return self.part.wall.value
        from aicad.kits.weld import butt_stations, wall_at

        lo, hi = min(s0, s1) - MERGE, max(s0, s1) + MERGE
        inside = [w for s, w in butt_stations(self.part) if lo < s < hi]
        return min([wall_at(self.part, s0), wall_at(self.part, s1)] + inside)

    def nearest(self, p) -> tuple[float, tuple, float]:
        """`(s, q, gap)`: the polyline's point q nearest p, its arc position s and the distance."""
        best, s0 = None, 0.0
        for seg in self.segments:
            t, q, gap = _on_segment(seg, p)
            length = math.dist(*seg)
            if best is None or gap < best[2] - 1e-12:
                best = (s0 + t * length, q, gap)
            s0 += length
        return best

    def station(self, p) -> tuple:
        """Put a station at the polyline's point nearest `p`; returns that point."""
        s, q, _ = self.nearest(p)
        for s1 in self.stations:
            if abs(s1 - s) < MERGE:
                return self.stations[s1]
        self.stations[s] = q
        return q


@dataclasses.dataclass
class TubeFrame:
    """The weld kit's frame as a `SpaceFrame`: `model`, each tube's `nodes` (point -> node, by its stations), each
    welded part's rigid `body` node, and each member's tube `part` and each end's weld toe: None (no weld there)
    or how far in from the node it is read (`toe`)."""

    model: object
    runs: dict
    nodes: dict
    bodies: dict
    member_parts: list
    toes: list
    attach: dict
    welded: dict = dataclasses.field(default_factory=dict)  # a tube's key -> [(point, toe)]: where it is welded


def _material(part, source):
    from aicad.process import material_of, service_temp_of
    from aicad.profile import active_profile
    from aicad.structure.data import metals

    name = material_of(part, active_profile(), strict=False).value
    every = metals()
    metal = every.get(name) if isinstance(name, str) else None
    if metal is None:
        raise _err(f"weld.frame_checks: {part.path or part.name}'s material {value_text(name)} has no stiffness or "
                   f"strength data (metals: {', '.join(every)}): give the tube or the project one of them", source)
    temp = service_temp_of(part, active_profile()).value
    if metal.at(temp).melted:
        raise _err(f"weld.frame_checks: {part.path or part.name} runs at {temp:g}°C, over the {metal.heat.gone} aicad's "
                   f"figures for {name} hold to: a metal for that heat, or its max_service_temp in project.toml's "
                   f"[materials.{name}]", source)
    e = metal.e.value
    g = metal.g.value if metal.g is not None else e / (2 * (1 + NU))
    return name, metal, e, g


def _origin(part):
    """A part's origin in its assembly's axes when it is placed at a point (`.at(x, y, z)`), else None."""
    p = part.__dict__.get("_placement")
    if p is None or p.ref is not None or p.point is not None or p.poses is not None or p.targets is not None:
        return None
    return (p.offset[0], p.offset[1], p.lift)


def tube_frame(assembly: Assembly, points=(), source=None) -> TubeFrame:
    """`assembly`'s weld joints as a `TubeFrame`, with stations at `points` ((point, on) pairs: a load's or hold's,
    on a tube, a welded part or None for the nearest tube)."""
    from aicad.kits import weld
    from aicad.kits.weld.space_frame import SpaceFrame

    joints = weld.joints_of(assembly)
    if not joints:
        raise _err(f"weld.frame_checks: {assembly.path} made no weld joint (weld.cope, weld.slot, weld.socket) in its "
                   f"build()", source)
    runs, rigid = {}, {}
    for _, kind, branch, onto, _ in joints:
        for p in (branch, *onto):
            if isinstance(p, weld.Tube) and "_weld_line" in p.__dict__:
                runs.setdefault(id(p), _Run(p, weld._legs(p)))
            elif kind in ("slot", "socket") and p is not branch:
                rigid.setdefault(id(p), p)
    welds = []  # (the tube's key, its point, the other's key (a tube's or a rigid part's), its point or None)
    for name, kind, branch, onto, _ in joints:
        if kind == "tab":  # a plate tab on a tube's side (a lug, a stop) is no member of the frame
            continue
        br = runs[id(branch)]
        a, b = br.points[0], br.points[-1]
        if kind == "cope":
            first = runs[id(onto[0])]
            end = a if first.nearest(a)[2] <= first.nearest(b)[2] else b
            p = br.station(end)
            for run in onto:
                welds.append((id(branch), p, id(run), runs[id(run)].station(end)))
        else:
            part = onto[0]
            at = _origin(part)
            if at is None:
                used = [w[1] for w in welds if w[0] == id(branch)]
                free = [p for p in (a, b) if all(math.dist(p, u) > MERGE for u in used)]
                if len(free) != 1:
                    raise _err(f"weld.frame_checks: can't tell which end of {branch.name} is welded to {part.name} "
                               f"(it is not placed at a point): place {part.name} with .at(x, y, z)", source)
                end = free[0]
            else:
                end = min((a, b), key=lambda p: math.dist(p, at))
            welds.append((id(branch), br.station(end), id(part), None))
    attach = {}
    for i, (p, on) in enumerate(points):
        attach[i] = _attach(runs, rigid, p, on, source)
    sf = SpaceFrame()
    nodes, bodies, member_parts, toes = {}, {}, [], []
    weld_points = {}  # a tube's key -> [(point, the toe's distance in from it)]
    for bkey, p, okey, q in welds:
        # a branch's toe: where it leaves the run's outside, sqrt(R² - e²) along it from its end, e its end's
        # offset from the run's axis (a seat stay beside the seat tube: less than the run's radius)
        toe = 0.0 if q is None else math.sqrt(max((runs[okey].part.od.value / 2) ** 2 - math.dist(p, q) ** 2, 0.0))
        weld_points.setdefault(bkey, []).append((p, toe))
        if q is not None:
            weld_points.setdefault(okey, []).append((q, 0.0))
    for key, run in runs.items():
        _, metal, e, g = _material(run.part, source)
        order = sorted(run.stations)
        ids = [sf.node(run.stations[s]) for s in order]
        nodes[key] = {run.stations[s]: n for s, n in zip(order, ids)}
        wp = weld_points.get(key, [])
        for s0, s1, n0, n1 in zip(order[:-1], order[1:], ids[:-1], ids[1:]):
            p0, p1 = run.stations[s0], run.stations[s1]
            axis = _sub(p1, p0)
            y = _cross((0.0, 0.0, 1.0), axis)
            if math.sqrt(_dot(y, y)) < 1e-6 * math.sqrt(_dot(axis, axis)):
                y = (0.0, 1.0, 0.0)
            sf.tube(n0, n1, od=run.part.od.value, wall=run.wall(s0, s1), e=e, g=g, name=run.part.name, y=y,
                    tag=(run.part, metal))
            member_parts.append(run.part)
            toes.append(tuple(max((d for w, d in wp if math.dist(p, w) < MERGE), default=None) for p in (p0, p1)))
    for key, part in rigid.items():
        at = _origin(part)
        if at is None:
            at = next(p for _, p, okey, _ in welds if okey == key)
        bodies[key] = sf.node(at)
    # the welds, rigid, joined once: a loop of welds at one point (a down tube onto the shell and the seat tube, the
    # seat tube onto the shell) would tie the same motion twice
    parent = list(range(len(sf.frame.nodes)))

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for bkey, p, okey, q in welds:
        i = nodes[bkey][p]
        j = nodes[okey][q] if q is not None else bodies[okey]
        if find(i) != find(j):
            parent[find(i)] = find(j)
            sf.arm(j, i, tag="weld")
    return TubeFrame(sf, runs, nodes, bodies, member_parts, toes, attach, weld_points)


def _attach(runs, rigid, p, on, source):
    """Where a load's or a hold's point `p` goes: ("run", key, station point) or ("body", key)."""
    if on is not None:
        if not isinstance(on, Part):
            raise _err(f"weld.frame_checks on= is a tube or a part welded in the frame, got {value_text(on)}", source)
        if id(on) in runs:
            return ("run", id(on), runs[id(on)].station(p))
        if id(on) in rigid:
            return ("body", id(on))
        raise _err(f"weld.frame_checks: {on.name} is not welded in this frame's joints: name one of its tubes or "
                   f"welded parts", source)
    best = None
    for key, run in runs.items():
        _, _, gap = run.nearest(p)
        if gap <= run.part.od.value / 2 + REACH and (best is None or gap < best[0]):
            best = (gap, key)
    if best is None:
        raise _err(f"weld.frame_checks: no tube's centreline passes within its radius of ({', '.join(f'{c:g}' for c in p)})"
                   f"mm: give on= the tube or welded part it is on (a dropout for its axle)", source)
    return ("run", best[1], runs[best[1]].station(p))


# --- the loads ------------------------------------------------------------------------------------------------------

def pedalling(bb, axle, *, force=None, crank=175 * mm, angle=45 * deg, tread=150 * mm, ring=101 * mm,
              cog=34.7 * mm, chainline=43.5 * mm) -> dict:
    """ISO 4210-6's pedalling test (4.3, from memory, unread) as two cases, `{"pedal left": [...], "pedal right":
    [...]}`, each its pedal's force and the chain's pull, resolved at the bottom bracket's middle `bb` (a point in
    the assembly's axes). The frame's own axes: x forward, z up, y to the left; the crank `crank` long at `angle`
    forward and down, the pedal `tread` out from the mid-plane; `force` (default 1100N, a racing bicycle's) straight
    down on it. The crank's torque goes to the chain (`CHAIN`): a ring of pitch radius `ring` on the right,
    `chainline` out, its top run the tangent over the ring and the rear cog (pitch radius `cog`, on the rear `axle`),
    so the spindle takes no torque."""
    from aicad.core.units import N

    source = caller_source()
    f = 1100.0 if force is None else require(force, "force", "weld.pedalling force", source).value
    c = require(crank, "length", "weld.pedalling crank", source).value
    a = math.radians(require(angle, "angle", "weld.pedalling angle", source).value)
    q = require(tread, "length", "weld.pedalling tread", source).value
    r = require(ring, "length", "weld.pedalling ring", source).value
    r2 = require(cog, "length", "weld.pedalling cog", source).value
    cl = require(chainline, "length", "weld.pedalling chainline", source).value
    b, ax = _pt(bb, "weld.pedalling bb", source), _pt(axle, "weld.pedalling axle", source)
    if not (f > 0 and c > 0 and r > 0 and r2 > 0):
        raise _err("weld.pedalling force, crank, ring and cog are more than 0", source)
    # the top run: the tangent over both sprockets, its normal n (upward) with n . (cog - ring) = r - r2
    span = (ax[0] - b[0], ax[2] - b[2])
    length = math.hypot(*span)
    if not length > abs(r - r2):
        raise _err("weld.pedalling axle is too near the bottom bracket for the ring and the cog", source)
    u = (span[0] / length, span[1] / length)
    v = (-u[1], u[0]) if u[0] >= 0 else (u[1], -u[0])  # square to the centre line, upward (z > 0)
    sb = (r - r2) / length
    cb = math.sqrt(1 - sb * sb)
    n2 = (v[0] * cb + u[0] * sb, v[1] * cb + u[1] * sb)
    top = (r * n2[0], -cl, r * n2[1])  # the chain's top run leaves the ring here
    rear = (span[0] + r2 * n2[0], -cl, span[1] + r2 * n2[1])  # and meets the cog here
    out = {}
    for name, side in (("pedal left", 1.0), ("pedal right", -1.0)):
        pedal = (c * math.cos(a), side * q, -c * math.sin(a))
        fp = (0.0, 0.0, -f)
        d = _sub(rear, top)
        n = math.sqrt(_dot(d, d))
        d = tuple(x / n for x in d)
        # the pedal's torque about the spindle (y) taken by the chain's pull T along d at `top`
        torque = _cross(pedal, fp)[1]
        arm = _cross(top, d)[1]
        tension = -torque / arm
        fc = tuple(tension * x for x in d)
        at = tuple(x * mm for x in b)
        out[name] = [FrameLoad(at, tuple(x * N for x in fp), tuple(Quantity(x / 1000, "torque") for x in _cross(pedal, fp)),
                          None, source),
                     FrameLoad(at, tuple(x * N for x in fc), tuple(Quantity(x / 1000, "torque") for x in _cross(top, fc)),
                          None, source)]
    return out


# --- the checks -----------------------------------------------------------------------------------------------------

def _allowable(metal_name: str, count: int, welded: bool) -> tuple[float | None, float | None]:
    """`(parent, weld)`: the allowable stress ranges (MPa) at `count` cycles: the parent's by Shigley's S-N line
    (fully reversed: twice the amplitude; None without a tensile strength), the weld's FAT class's (None at an end
    with no weld)."""
    parent = None
    rm = registry.value(metal_name, "ultimate_strength") if metal_name in TENSILE else None
    if rm is not None:
        sut = rm.number
        se = 4.51 * sut ** -0.265 * 0.5 * sut
        fs = 0.9 * sut
        b = -math.log10(fs / se) / 3
        a = fs ** 2 / se
        n = min(max(count, 1e3), 1e6)
        parent = 2 * a * n ** b
    weld = FAT.value * (2e6 / count) ** (1 / 3) if welded else None
    return parent, weld


def _n(x: float) -> str:
    return f"{x:.3g}"


def frame_checks(assembly: Assembly, *, holds, cases: dict, fatigue=(), stiffness=(), buckling=None, deflection=(),
                 frequency=(), runs_at: str | None = None) -> tuple:
    """The frame's checks (in `checks()`: `yield from weld.frame_checks(self, holds=[...], cases={...})`): the
    tubes against yield under each case, each `Cycles` against the allowable stress range, each `Stiffness`; with
    `buckling=weld.Buckling(...)` each case's tubes in compression against their buckling resistance; each
    `Deflection` and each `Frequency`. `holds` a list of `weld.Hold`, `cases` name -> a list of `weld.FrameLoad` (and
    at most one `weld.Weight`, the tubes' own). Refused (`bad-check-args`): no weld joints, a load or hold no tube
    reaches, a frame the holds leave free to move, a tube with no metal's data."""
    from aicad.checks import check_of
    from aicad.structure.frame import Unsolved

    source = caller_source()
    if not isinstance(assembly, Assembly):
        raise _err(f"weld.frame_checks takes the assembly whose build() made the joints (self), got "
                   f"{value_text(assembly)}", source)
    holds = list(holds)
    if not holds or not all(isinstance(h, Hold) for h in holds):
        raise _err("weld.frame_checks holds= is a list of weld.Hold(at=(x, y, z), fix=\"xyz\") (where the frame is "
                   "held: a dropout's axle, the head tube)", source)
    if not isinstance(cases, dict) or not cases or not all(
            isinstance(v, (list, tuple)) and v and all(isinstance(x, (FrameLoad, Weight)) for x in v)
            and sum(isinstance(x, Weight) for x in v) <= 1 for v in cases.values()):
        raise _err("weld.frame_checks cases= is a dict of names to lists of weld.FrameLoad, and at most one weld.Weight "
                   "(weld.pedalling(...) makes two)", source)
    if buckling is not None and not (isinstance(buckling, Buckling) and buckling.curve in _curves()
                                     and buckling.gamma_m1 > 0 and buckling.k > 0):
        raise _err(f"weld.frame_checks buckling= is a weld.Buckling(curve=, gamma_m1=, k=), its curve one of "
                   f"{', '.join(_curves())}, got {value_text(buckling)}", source)
    deflection, frequency = list(deflection), list(frequency)
    for d in deflection:
        if not (isinstance(d, Deflection) and d.case in cases):
            raise _err(f"weld.frame_checks deflection= takes weld.Deflection(case, at=, along=, limit=) of the cases "
                       f"given ({', '.join(cases)}), got {value_text(d)}", source)
    for fr in frequency:
        if not (isinstance(fr, Frequency) and fr.case in cases):
            raise _err(f"weld.frame_checks frequency= takes weld.Frequency(case, floor=) of the cases given "
                       f"({', '.join(cases)}), got {value_text(fr)}", source)
    for c in fatigue:
        if not (isinstance(c, Cycles) and isinstance(c.cases, tuple) and 1 <= len(c.cases) <= 2
                and all(k in cases for k in c.cases) and isinstance(c.count, int) and c.count >= 1):
            raise _err(f"weld.frame_checks fatigue= takes weld.Cycles((case, case), count) of the cases given "
                       f"({', '.join(cases)}), got {value_text(c)}", source)
    for s in stiffness:
        if not (isinstance(s, Stiffness) and s.case in cases):
            raise _err(f"weld.frame_checks stiffness= takes weld.Stiffness(case, at=, along=) of the cases given "
                       f"({', '.join(cases)}), got {value_text(s)}", source)
        if s.per is None and not any(isinstance(x, FrameLoad) for x in cases[s.case]):
            raise _err(f"weld.Stiffness({s.case!r}, ...) divides a force by the movement, by default its case's first "
                       f"weld.FrameLoad, and {s.case!r} has none (its own weight alone): give per= (per=1000*N)",
                       source)
    points = [(_pt(h.at, "weld.Hold at", source), h.on) for h in holds]
    loads = [(name, ld) for name, v in cases.items() for ld in v if isinstance(ld, FrameLoad)]
    points += [(_pt(ld.at, "weld.FrameLoad at", source), ld.on) for _, ld in loads]
    points += [(_pt(s.at, "weld.Stiffness at", source), s.on) for s in stiffness]
    points += [(_pt(d.at, "weld.Deflection at", source), d.on) for d in deflection]
    tf = tube_frame(assembly, points, source)
    sf = tf.model
    extra = {}

    def node_for(i):
        """The node point i is at: its station's (an arm to a node of its own when off the tube's axis)."""
        p = points[i][0]
        where = tf.attach[i]
        base = tf.nodes[where[1]][where[2]] if where[0] == "run" else tf.bodies[where[1]]
        if math.dist(sf.frame.nodes[base], p) < MERGE:
            return base
        key = (base, p)
        if key not in extra:
            extra[key] = sf.node(p)
            sf.arm(base, extra[key], tag="arm")
        return extra[key]

    held = {}
    for k, h in enumerate(holds):
        from aicad.kits.weld.space_frame import dofs_of

        try:
            dofs = dofs_of(h.fix)
        except ValueError as e:
            raise _err(f"weld.Hold fix= {e}", h.source or source) from None
        n = node_for(k)
        held[n] = tuple(sorted(set(held.get(n, ())) | set(dofs)))
    # every point's node before any solve: an off-axis point adds a node and an arm
    load_nodes = [node_for(len(holds) + j) for j in range(len(loads))]
    stiff_nodes = [node_for(len(holds) + len(loads) + j) for j in range(len(stiffness))]
    sag_nodes = [node_for(len(holds) + len(loads) + len(stiffness) + j) for j in range(len(deflection))]
    solved, per_case = {}, {}
    k = 0
    for name, v in cases.items():
        f = {}
        for w in (x for x in v if isinstance(x, Weight)):
            for n, fz in _own_weight(tf, w.factor, source).items():
                f[n] = tuple(a + b for a, b in zip(f.get(n, (0.0,) * 6), (0.0, 0.0, -fz, 0.0, 0.0, 0.0)))
        for ld in (x for x in v if isinstance(x, FrameLoad)):
            n = load_nodes[k]
            k += 1
            force = _vec(ld.force, "force", "weld.FrameLoad force", ld.source or source)
            moment = (0.0, 0.0, 0.0) if ld.moment is None else tuple(
                x * 1000 for x in _vec(ld.moment, "torque", "weld.FrameLoad moment", ld.source or source))
            f[n] = tuple(a + b for a, b in zip(f.get(n, (0.0,) * 6), force + moment))
        try:
            solved[name] = sf.solve(held, f)
        except Unsolved:
            raise _err(f"weld.frame_checks: the holds leave the frame free to move under {name!r}: hold more dofs "
                       f"(a dropout's axle in x, y and z, the head tube in y and z)", source) from None
        per_case[name] = [x for x in v if isinstance(x, FrameLoad)]
    out = []
    members = range(len(sf.members))
    for name, sol in solved.items():
        peak = {}
        for m in members:
            part = tf.member_parts[m]
            vm = max(sol.von_mises(m, end, tf.toes[m][end] or 0.0) for end in (0, 1))
            if vm > peak.get(part.name, (0.0,))[0]:
                peak[part.name] = (vm, sf.members[m].tag[1].yield_.value)
        worst = max(peak.items(), key=lambda kv: kv[1][0] / kv[1][1])
        listed = ", ".join(f"{t} {_n(s)}" for t, (s, _) in sorted(peak.items(), key=lambda kv: -kv[1][0]))
        y = worst[1][1]
        out.append(check_of(f"frame {name}: tubes within yield", worst[1][0] <= y, Quantity(worst[1][0], "stress"),
                            f"<= {y:g}MPa (yield)",
                            f"{worst[0]} yields: {_n(worst[1][0])}MPa against {y:g}MPa; a larger or thicker tube",
                            f"the most stressed tube {worst[0]} at {_n(worst[1][0])}MPa of {y:g}MPa; each tube's "
                            f"largest von Mises stress, MPa: {listed}"))
    for cyc in fatigue:
        a = solved[cyc.cases[0]]
        b = solved[cyc.cases[1]] if len(cyc.cases) == 2 else None
        worst, rows = None, {}
        for m in members:
            metal_name = sf.members[m].tag[1].name
            for end in (0, 1):
                toe = tf.toes[m][end]
                rng = stress_range_of(a, b, m, end, toe or 0.0)
                parent, wld = _allowable(metal_name, cyc.count, toe is not None)
                allow = min(x for x in (parent, wld) if x is not None) if (parent or wld) else None
                if allow is None:
                    raise _err(f"weld.frame_checks: {tf.member_parts[m].name}'s metal {metal_name} has no fatigue "
                               f"data (tensile strength: {', '.join(TENSILE)})", source)
                ratio = rng / allow
                part = tf.member_parts[m].name
                if ratio > rows.get(part, (0.0,))[0]:
                    rows[part] = (ratio, rng, allow, "welded" if wld is not None else "parent")
                if worst is None or ratio > worst[0]:
                    worst = (ratio, rng, allow, part, wld is not None, metal_name)
        between = " to ".join(cyc.cases) if b is not None else f"0 to {cyc.cases[0]}"
        parent, wld = _allowable(worst[5], cyc.count, True)  # the worst tube's own metal
        listed = ", ".join(f"{t} {_n(r[1])} of {_n(r[2])}" for t, r in sorted(rows.items(), key=lambda kv: -kv[1][0]))
        out.append(check_of(
            f"frame fatigue {between}, {cyc.count:,} cycles", worst[0] <= 1.0, Quantity(worst[1], "stress"),
            f"<= {_n(worst[2])}MPa ({'the weld' if worst[4] else 'the tube'})",
            f"{worst[3]}'s stress range {_n(worst[1])}MPa is over its {_n(worst[2])}MPa at {cyc.count:,} cycles: a "
            f"larger or thicker tube, or a gusset at the joint",
            f"the worst {worst[3]}, {_n(worst[1])}MPa of {_n(worst[2])}MPa ({'welded end' if worst[4] else 'tube'}); "
            f"allowable at {cyc.count:,} cycles ({worst[5]}): a weld {_n(wld)}MPa (FAT {FAT.value:g}, {EN_1993_1_9}), the tube "
            + (f"{_n(parent)}MPa ({SHIGLEY_SN})" if parent is not None else "unread")
            + f"; each tube's worst range of its allowable, MPa: {listed}"))
    if buckling is not None:
        out += _buckling_checks(tf, solved, holds, buckling, source)
    for d, n in zip(deflection, sag_nodes):
        out.append(_deflection_check(d, solved[d.case], n, source))
    for fr in frequency:
        out.append(_frequency_check(fr, solved[fr.case], source))
    for st, n in zip(stiffness, stiff_nodes):
        sol = solved[st.case]
        p = _pt(st.at, "weld.Stiffness at", source)
        along = tuple(float(c) for c in st.along)
        size = math.sqrt(_dot(along, along))
        if not size > 0:
            raise _err("weld.Stiffness along= is a direction (x, y, z)", source)
        along = tuple(c / size for c in along)
        moved = abs(_dot(tuple(sol.u[n][:3]), along))
        if st.per is None:
            per = math.sqrt(sum(c * c for c in _vec(per_case[st.case][0].force, "force", "weld.FrameLoad force", source)))
        else:
            per = require(st.per, "force", "weld.Stiffness per", source).value
        k_n = per / moved if moved > 0 else math.inf
        where = ", ".join(f"{c:g}" for c in p)
        measured = Quantity(k_n, "stiffness")
        note = (f"{_n(per)}N moves ({where})mm {moved:.3g}mm along ({', '.join(f'{c:g}' for c in along)}): "
                f"{_n(k_n)}N/mm (rigid welds: a real frame is softer)")
        if st.floor is None:
            out.append(check_of(f"frame {st.case}: stiffness at ({where})", True, measured, "information", None,
                                note))
        else:
            fl = require(st.floor, "stiffness", "weld.Stiffness floor (a force per length, like 50*N/mm)",
                         source).value
            out.append(check_of(f"frame {st.case}: stiffness at ({where})", k_n >= fl, measured, f">= {st.floor}",
                                f"{_n(k_n)}N/mm is under {st.floor}: larger tubes where the frame bends", note))
    return _moved_to(tuple(out), runs_at)


def stress_range_of(a, b, m, end, offset):
    from aicad.kits.weld.space_frame import stress_range

    return stress_range(a, b, m, end, offset)


def _curves() -> tuple:
    from aicad.kits.mech.stands import CURVES

    return tuple(CURVES)


def _own_weight(tf: TubeFrame, factor: float, source) -> dict:
    """node -> its share (N, down) of the tubes' own weight times `factor`: each stretch's mass halved onto its two
    nodes."""
    from aicad.process import material_of
    from aicad.profile import active_profile

    out: dict = {}
    sf = tf.model
    for m, part in enumerate(tf.member_parts):
        name = material_of(part, active_profile(), strict=False).value
        rho = density(name)
        if rho is None:
            raise _err(f"weld.Weight: {part.name}'s material {value_text(name)} has no density", source)
        mem = sf.members[m]
        length = math.dist(sf.frame.nodes[mem.i], sf.frame.nodes[mem.j])
        weight = mem.section.area * length * rho * 1e-6 * GRAVITY * factor  # g/cm^3 = 1e-6 kg/mm^3
        for n in (mem.i, mem.j):
            out[n] = out.get(n, 0.0) + weight / 2
    return out


def _buckling_checks(tf: TubeFrame, solved: dict, holds, spec: Buckling, source) -> list:
    """Per case, each tube's compression against its buckling resistance (`Buckling`): a tube is held where it is
    welded (each joint's point on it, those within one OD of each other one hold: a gap K-joint's two braces) and
    where a hold is; between two holds it buckles over their distance times `k`, past its last hold (a free end)
    twice that."""
    from aicad.checks import check_of
    from aicad.kits.mech.stands import EN_1993_1_1
    from aicad.kits.mech.stands import buckling as resistance

    sf = tf.model
    stretches = []  # (part, [member indices], length between holds, its section's member)
    by_part: dict = {}
    for m, part in enumerate(tf.member_parts):
        by_part.setdefault(id(part), []).append(m)
    held_at = [tf.attach[i] for i in range(len(holds))]
    for key, run in tf.runs.items():
        ms = by_part.get(key, [])
        if not ms:
            continue
        marks = sorted(run.nearest(p)[0] for p, _ in tf.welded.get(key, []))
        marks += sorted(run.nearest(where[2])[0] for where in held_at if where[0] == "run" and where[1] == key)
        marks.sort()
        od = run.part.od.value
        clusters = []
        for s0 in marks:
            if clusters and s0 - clusters[-1][-1] <= od:
                clusters[-1].append(s0)
            else:
                clusters.append([s0])
        cuts = [(c[0], c[-1]) for c in clusters]
        total = run.nearest(run.points[-1])[0]
        spans = []  # (from, to, buckling length)
        edge = [0.0] + [x for c in cuts for x in c] + [total]
        for i in range(0, len(edge), 2):
            a, b = edge[i], edge[i + 1]
            if b - a <= 1e-6:
                continue
            free = (i == 0 and cuts and a < cuts[0][0]) or (i == len(edge) - 2 and cuts and b > cuts[-1][1])
            spans.append((a, b, (b - a) * spec.k * (2.0 if free or not cuts else 1.0)))
        for m in ms:
            mem = sf.members[m]
            s_i = run.nearest(sf.frame.nodes[mem.i])[0]
            s_j = run.nearest(sf.frame.nodes[mem.j])[0]
            mid = (s_i + s_j) / 2
            span = next((sp for sp in spans if sp[0] - 1e-6 <= mid <= sp[1] + 1e-6), None)
            if span is not None:
                stretches.append((run.part, m, span[2]))
    out = []
    for name, sol in solved.items():
        worst, rows = None, {}
        for part, m, length in stretches:
            n = float(min(sol.forces(m, 0)[0], sol.forces(m, 1)[0]))  # tension +
            if n >= -NOISE_N:
                continue
            mem = sf.members[m]
            metal = mem.tag[1]
            nb, _, lam, chi = resistance(mem.section.area, mem.section.inertia, length, metal.yield_.value,
                                            mem.e, spec.curve, spec.gamma_m1)
            ratio = -n / nb
            if ratio > rows.get(part.name, (0.0,))[0]:
                rows[part.name] = (ratio, -n, nb, length, lam, chi)
            if worst is None or ratio > worst[0]:
                worst = (ratio, -n, nb, length, lam, chi, part.name)
        if worst is None:
            out.append(check_of(f"frame {name}: tubes don't buckle", True, Quantity(0.0, "force"), "information",
                                None, "no tube is in compression"))
            continue
        listed = ", ".join(f"{t} {_n(r[1] / 1000)} of {_n(r[2] / 1000)}kN" for t, r in
                           sorted(rows.items(), key=lambda kv: -kv[1][0]))
        how = (f"curve {spec.curve}, gamma_M1 {spec.gamma_m1:g}, buckling length {spec.k:g} x between holds "
               f"({EN_1993_1_1.title.split(',')[0]} 6.3.1, from memory)")
        out.append(check_of(
            f"frame {name}: tubes don't buckle", worst[0] <= 1.0, Quantity(worst[1], "force"),
            f"<= {_n(worst[2] / 1000)}kN (N_b,Rd)",
            f"{worst[6]} buckles: {_n(worst[1] / 1000)}kN in compression over {worst[3]:.0f}mm against its "
            f"{_n(worst[2] / 1000)}kN: a larger tube, or hold it between",
            f"the most loaded strut {worst[6]}, {_n(worst[1] / 1000)}kN of {_n(worst[2] / 1000)}kN ({worst[0]:.0%}) "
            f"over {worst[3]:.0f}mm, slenderness {worst[4]:.2f}, chi {worst[5]:.2f}; {how}; each tube in "
            f"compression, kN: {listed}"))
    return out


def _deflection_check(d: Deflection, sol, n: int, source):
    from aicad.checks import check_of

    along = tuple(float(c) for c in d.along)
    size = math.sqrt(_dot(along, along))
    if not size > 0:
        raise _err("weld.Deflection along= is a direction (x, y, z)", source)
    along = tuple(c / size for c in along)
    moved = _dot(tuple(float(c) for c in sol.u[n][:3]), along)
    p = _pt(d.at, "weld.Deflection at", source)
    where = ", ".join(f"{c:g}" for c in p)
    note = f"({where})mm moves {moved:.3g}mm along ({', '.join(f'{c:g}' for c in along)}) (rigid welds)"
    if d.limit is None:
        return check_of(f"frame {d.case}: deflection at ({where})", True, Quantity(moved, "length"), "information",
                        None, note)
    lim = require(d.limit, "length", "weld.Deflection limit", source).value
    return check_of(f"frame {d.case}: deflection at ({where})", abs(moved) <= lim, Quantity(abs(moved), "length"),
                    f"<= {lim:.3g}mm", f"{abs(moved):.3g}mm is over {lim:.3g}mm: a deeper or stiffer frame", note)


def _frequency_check(fr: Frequency, sol, source):
    from aicad.checks import check_of

    num = den = 0.0
    for n, f in sol.loads.items():
        w = -float(f[2])  # its weight: the load's downward part
        uz = -float(sol.u[n][2])
        num += w * uz
        den += w * uz * uz
    if not (num > 0 and den > 0):
        raise _err(f"weld.Frequency: {fr.case!r} moves its loads no way down: its loads are the weights", source)
    hz = math.sqrt(GRAVITY * 1000 * num / den) / (2 * math.pi)  # g in mm/s^2
    note = (f"Rayleigh's quotient on the static shape under {fr.case!r} ({len(sol.loads)} loaded nodes): an "
            f"estimate of the first vertical mode, a little high (rigid welds, no deck stiffness)")
    if fr.floor is None:
        return check_of(f"frame {fr.case}: first vertical frequency", True, Quantity(hz, "frequency"), "information",
                        None, note)
    floor = require(fr.floor, "frequency", "weld.Frequency floor", source).value
    return check_of(f"frame {fr.case}: first vertical frequency", hz >= floor, Quantity(hz, "frequency"),
                    f">= {floor:g}Hz", f"{hz:.3g}Hz is under {floor:g}Hz: a deeper or stiffer frame, or a comfort "
                    f"check (EN 1990 A2.4.3.2)", note)


def frames_text() -> str:
    """`aicad help weld_frames`."""
    return "\n".join((
        "Welded tube frames: weld.frame_checks",
        "",
        "  A frame of round tubes welded rigidly, a space frame of Timoshenko beams on the solver holds_ok uses: each",
        "  tube's stresses read at its ends, a branch's at its weld's toe (the run's radius in).",
        "  weld.frame_checks(self, holds=[weld.Hold(...)], cases={name: [weld.FrameLoad(...)]},",
        "  fatigue=[weld.Cycles((a, b), n)], stiffness=[weld.Stiffness(case, at=)]): each case's tubes against yield,",
        "  each stress range against a fillet weld's FAT 71 (EN 1993-1-9, slope 3) at a welded end and the tube's S-N",
        "  line elsewhere, a point's stiffness; weld.pedalling(bb, axle) is ISO 4210-6's pedalling test (the bicycle).",
        "  Nominal stresses: no joint's flexibility or hot-spot factor."))
