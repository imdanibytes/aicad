"""Section properties (E1 spec §3): a slice's region as a frame member reads it. Its area, centroid and second
moments come from the kernel's exact face integration (`aicad.structure.kernel.sections_solved`); here are the principal axes, the
torsion constant by the slice's class (Roark's rectangle for a solid, Σbt³/3 for a thin open wall, Bredt for a
closed cell, πd⁴/32 for a round), the walls-plus-infill effective section (spec §1: E·I_eff = E·(I − (1 − φ)·I_core),
the core the region inside the walls) and several regions of one station taken as one (a member a hole splits for a
moment). mm, mm², mm⁴. Pure: never imports OCP."""
import functools
import math
from dataclasses import dataclass, replace

import numpy as np

from aicad.core.vec import calipers, hull
from aicad.structure.data import KT_HOLE, hole_kt

# THIN, CONVEX: numeric tolerances (design choice: classification thresholds, not sourced engineering data)
THIN = 30.0  # a single loop, not convex, with perimeter²/area over this is a thin open wall (a 4:1 rectangle is 25)
CONVEX = 0.95  # a single loop filling this share of its convex hull is convex: Roark's rectangle at any aspect


def roark_rectangle(a: float, b: float) -> float:
    """J of a solid a x b rectangle (Roark: ab³/3 − 0.21b⁴ + 0.0175b⁸/a⁴, a the long side; a square's 0.1406a⁴)."""
    a, b = max(a, b), min(a, b)
    return a * b ** 3 / 3 - 0.21 * b ** 4 + 0.0175 * b ** 8 / a ** 4


def rectangle_shear(a: float, b: float) -> float:
    """The greatest torsional shear in a solid a x b rectangle per unit torque, at its long sides' middles (Roark's
    Formulas for Stress and Strain, table 10.1 case 4: 3/(ab²) times a series in b/a, a the long side)."""
    a, b = max(a, b), min(a, b)
    r = b / a
    return 3 / (a * b * b) * (1 + 0.6095 * r + 0.8865 * r ** 2 - 1.8023 * r ** 3 + 0.91 * r ** 4)


def open_thin(perimeter: float, area: float) -> float:
    """J of a thin open wall: Σbt³/3, with the median length U = P/2 and t = A/U (one mean wall: 11% to 39% low on an
    angle or a slotted tube, where the wall varies; `open_wall` reads it round the loop)."""
    u = perimeter / 2
    return u * (area / u) ** 3 / 3


def walls(starts, ends) -> tuple[np.ndarray, np.ndarray]:
    """A single loop's wall read round it, from its pieces (2D `starts` and `ends`, arrays n x 2, in order round the
    loop either way): each piece's length and the wall's thickness at its middle p, the diameter of the largest circle
    inside the loop touching it there. About p + rn (n inward) a circle of radius r holds q when r exceeds
    |q − p|²/2n·(q − p), so r is the least of that over every piece, each taken exactly (at its ends and where it is
    least along it: b·s² + 2a·s + 2ga − bc = 0 with a = n·d₀, b = n·e, c = |d₀|², g = d₀·e): a far face read at its
    points, not its pieces, reads the wall up to (t² + δ²)/t, δ half a piece."""
    p0, p1 = np.asarray(starts, float), np.asarray(ends, float)
    chord = p1 - p0
    ds = np.linalg.norm(chord, axis=1)
    turning = np.sign(np.sum(p0[:, 0] * p1[:, 1] - p1[:, 0] * p0[:, 1]))  # +: counter-clockwise, inward on the left
    ns = turning * np.c_[-chord[:, 1], chord[:, 0]] / ds[:, None]
    es = chord / ds[:, None]
    mids = (p0 + p1) / 2
    r = np.empty(len(mids))
    for i in range(0, len(mids), 128):
        d0 = p0[None, :, :] - mids[i:i + 128, None, :]  # each point (rows) to each piece's start (columns)
        n = ns[i:i + 128, None, :]
        a, b = (d0 * n).sum(axis=2), (es[None, :, :] * n).sum(axis=2)
        c, g = (d0 * d0).sum(axis=2), (d0 * es[None, :, :]).sum(axis=2)
        # the discriminant: c ≥ g² in exact arithmetic (Cauchy-Schwarz, e a unit vector), but rounding can take c − g²
        # a hair under 0 (a RuntimeWarning and a NaN, masked below), so clamped
        root = np.sqrt(np.maximum((a - b * g) ** 2 + b * b * (c - g * g), 0.0))
        q = -(a + np.where(a < 0, -root, root))
        with np.errstate(divide="ignore", invalid="ignore"):
            candidates = [np.zeros_like(a), np.broadcast_to(ds, a.shape), q / b, (2 * g * a - b * c) / q]
            best = np.full(a.shape, np.inf)
            for s in candidates:
                s = np.where(np.isfinite(s), np.clip(s, 0.0, ds), 0.0)
                ahead, dd = a + b * s, c + 2 * g * s + s * s
                best = np.minimum(best, np.where(ahead > 1e-9 * np.sqrt(dd), dd / (2 * ahead), np.inf))
        rows = np.arange(len(best))
        best[rows, i + rows] = np.inf  # not its own piece (through p, where n·d is round-off)
        r[i:i + 128] = best.min(axis=1)
    return ds, 2 * r


def open_wall(ds, t) -> float:
    """J of a thin open wall read round its loop: ½∮t³/3 ds, `ds` the length each point stands for and `t` the wall's
    thickness there (`walls`: the inscribed circle's diameter; the loop walks each face of the wall, so twice). A
    b x t strip gives bt³/3 − t⁴/6: within t/2 of its ends' corners the circle shrinks, its end correction (Roark's
    −0.21t⁴). Against Prandtl FD it lands +0.4% to −10% (the Task 2 review's angles and slotted tubes; a tee, a
    channel and a Z −4% to −8%): a junction's extra stiffness is not counted, so it errs safe."""
    ds, t = np.asarray(ds, float), np.asarray(t, float)
    return float(0.5 * np.sum(ds * t ** 3) / 3)


def wall_circuit(loops) -> float:
    """A closed region's ∮ds/t (Bredt) from its loops, each as pieces (`starts`, `ends`: arrays n x 2 or n x 3, in any
    order): the wall's thickness at each piece's middle the distance to the nearest other loop's piece, each piece
    taken exactly (a far loop read at its points reads the wall up to √(t² + δ²), δ half a piece: Bredt's J 4-6% high
    on a 300 x 40 x 0.8 tube); half of each loop's Σds/t summed (outline and hole together walk the wall twice)."""
    pieces = [(np.asarray(a, float), np.asarray(b, float)) for a, b in loops]
    total = 0.0
    for i, (p0, p1) in enumerate(pieces):
        a = np.vstack([q0 for k, (q0, _) in enumerate(pieces) if k != i])
        chord = np.vstack([q1 for k, (_, q1) in enumerate(pieces) if k != i]) - a
        sq = np.maximum((chord * chord).sum(axis=1), 1e-300)
        mids, ds = (p0 + p1) / 2, np.linalg.norm(p1 - p0, axis=1)
        t = np.empty(len(mids))
        for j in range(0, len(mids), 256):
            d = mids[j:j + 256, None, :] - a[None, :, :]
            s = np.clip((d * chord[None, :, :]).sum(axis=2) / sq, 0.0, 1.0)
            t[j:j + 256] = np.sqrt(((d - s[:, :, None] * chord[None, :, :]) ** 2).sum(axis=2).min(axis=1))
        total += 0.5 * float(np.sum(ds / np.maximum(t, 1e-9)))
    return total


def bredt(area: float, enclosed: float, median: float, circuit: float | None = None) -> float:
    """J of a thin closed cell (Bredt): 4·A_m²/∮ds/t. `circuit` the wall's ∮ds/t read round it (a varying wall: its
    thin parts govern); without it a uniform wall t = A/L_m: 4·A_m²·A/L_m² (the mean wall overestimates J where the
    wall varies: +21% on a 20mm square round an 18mm bore)."""
    if circuit is not None and circuit > 0:
        return 4 * enclosed ** 2 / circuit
    return 4 * enclosed ** 2 * area / median ** 2


def round_j(d_out: float, d_in: float = 0.0) -> float:
    """J of a round bar or tube: π(D⁴ − d⁴)/32 (exact: only for a circle is J the polar moment)."""
    return math.pi * (d_out ** 4 - d_in ** 4) / 32


def hull_area(points) -> float:
    """The area of the convex hull of 2D `points`."""
    h = hull(points)
    if len(h) < 3:
        return 0.0
    return 0.5 * abs(sum(h[i][0] * h[i - 1][1] - h[i - 1][0] * h[i][1] for i in range(len(h))))


def least_width(points) -> float:
    """The least width of 2D `points` over every direction (`calipers`); 0 for fewer than 3 points not in a line."""
    return min((across for across, _ in calipers(points)), default=0.0)


def _basis(n) -> tuple[np.ndarray, np.ndarray]:
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    return a, np.cross(n, a)


def principal(S, n) -> tuple[float, float, tuple, tuple]:
    """`(i1, i2, e1, e2)` of a planar region with S = ∫ r rᵀ dA about its centroid and unit normal `n`: i1 ≥ i2 its
    principal second moments, i1 about the axis e1 (bending about e1 strains along e2, the deeper direction)."""
    S = np.asarray(S, float)
    a, b = _basis(n)
    M = np.array([[a @ S @ a, a @ S @ b], [b @ S @ a, b @ S @ b]])
    w, V = np.linalg.eigh(M)
    deep = V[:, 1][0] * a + V[:, 1][1] * b  # the direction the region spreads most along
    shallow = V[:, 0][0] * a + V[:, 0][1] * b
    return float(w[1]), float(w[0]), tuple(shallow), tuple(deep)


def about(S, n, axis) -> float:
    """The second moment of a region about the in-plane `axis` (unit): ∫ (r·(n×axis))² dA."""
    w = np.cross(np.asarray(n, float), np.asarray(axis, float))
    return float(w @ np.asarray(S, float) @ w)


@dataclass(frozen=True)
class HoleRim:
    """A hole's edge in a section: its boundary `points` (p, q), the way the hole runs (`axis`, in the section's
    plane), and the stress concentration there: `kt` for a stress even along the hole, `bent` for one that changes
    sign along it (a sheet bent out of its plane)."""

    points: tuple
    axis: tuple = (0.0, 0.0)
    kt: float = KT_HOLE.value
    bent: float = KT_HOLE.value

    def stress(self, even: float, gradient) -> tuple[float, float]:
        """`(the largest stress at its points, its Kt)`: `even` the section's mean stress and `gradient` its rate along
        p and q."""
        found = [(0.0, 0.0)]
        for p, q in self.points:
            whole = even + gradient[0] * p + gradient[1] * q
            bending = (gradient[0] * self.axis[0] + gradient[1] * self.axis[1]) * (p * self.axis[0] + q * self.axis[1])
            found.append((self.kt * abs(whole - bending) + self.bent * abs(bending), abs(whole)))
        raised, plain = max(found)
        return raised, raised / plain if plain else 1.0


@dataclass(frozen=True)
class StationSection:
    """One station's region as a member reads it (mm): its `area`, `centre`, `normal` (the slicing axis), principal
    `i1` ≥ `i2` about `e1` and `e2` (unit, in its plane), torsion constant `j` and the `kind` that chose it ("solid",
    "open", "closed", "round", "composite"); the effective (walls and infill) `area_eff`, `i1_eff`, `i2_eff`; its
    boundary as points (p, q) along e1 and e2 from the centre (`edge`); `holes`, the loops inside it (a hole through
    the member: Kt); `S` and `S_eff` (∫ r rᵀ dA, 3x3); `core`, how the walls-and-infill core was found ("" none
    asked; "offset" OCCT's 2D offset; "loops" its outline offset in less its holes offset out (OCCT-048); "annulus"
    a round's, exact; "erosion" the face less each wall's strip, by booleans, where neither offset is taken (never the
    equivalent rectangle's, as "rectangle" was)); `cite`, a catalog
    section's sources as text (R1: the section's, its J's). R3 (spec §2): `j_source`, how its J was found in words (the
    kernel's warping solve with its mesh, an exact rule, or the class rule and why the solve failed; "" where no slice
    chose it); `cw` its warping constant (mm⁶) and `shear_centre` (a point, world, like `centre`), both the solve's,
    None where nothing solved it. `twist` (mm): its greatest torsional shear is T·twist/J, exact where its J is by a
    formula (a round's outer radius, a rectangle's by `rectangle_shear`); 0 where none is known (`shear_arm`)."""

    area: float
    centre: tuple
    normal: tuple
    i1: float
    i2: float
    e1: tuple
    e2: tuple
    j: float
    kind: str
    area_eff: float
    i1_eff: float
    i2_eff: float
    edge: tuple
    holes: int
    S: tuple
    S_eff: tuple
    rims: tuple = ()  # the edges of the holes in it (`HoleRim`)
    core: str = ""
    cite: tuple = ()  # R1: a catalog section's (how its section is known, how its J is), as its record names them
    j_source: str = ""
    cw: float | None = None
    shear_centre: tuple | None = None
    twist: float = 0.0

    def extent(self, direction) -> float:
        """The region's width along the in-plane `direction` (unit): its depth for a bending that strains along it."""
        d = np.asarray(direction, float)
        e1, e2 = np.asarray(self.e1), np.asarray(self.e2)
        values = [p * (e1 @ d) + q * (e2 @ d) for p, q in self.edge]
        return max(values) - min(values)

    @functools.cached_property
    def thinnest(self) -> float:
        """Its least width over every in-plane direction (its outline's convex hull's). Not its width along e1 or e2:
        a square's principal axes are any (fuzz B7: turned 45deg it read t x√2)."""
        return least_width(self.edge) if len(self.edge) >= 3 else min(self.extent(self.e1), self.extent(self.e2))

    @property
    def shear_arm(self) -> float:
        """The length c its torsional shear T·c/J is read at: `twist` where a formula gives it, else its least width
        (a thin wall's T·t/J with t the whole outline's: high on any other section, so it errs safe)."""
        return self.twist or self.thinnest

    @functools.cached_property
    def deepest(self) -> float:
        """Its depth for a bending not known (L/d's d): its larger extent along its principal axes; for a section
        whose two are equal (a square: its principal axes any), its largest width any way, its outline's diagonal
        (fuzz B9: read along world-set axes, a 60mm 3030's L/d came and went with its pose)."""
        if self.i1 - self.i2 > 1e-6 * max(self.i1, 1e-300) or len(self.edge) < 2:
            return self.depth
        pts = np.asarray(hull(self.edge), float)
        return float(np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=2).max())

    @property
    def depth(self) -> float:
        """Its largest extent across (the Saint-Venant zone's length, the L/d test's d when bending is unknown)."""
        return max(self.extent(self.e1), self.extent(self.e2))

    def box(self, a, b) -> tuple[float, float, float, float]:
        """Its bounds along the in-plane directions `a` and `b`, from the slicing plane's origin (`overlaps`)."""
        c = np.asarray(self.centre)
        pts = [c + p * np.asarray(self.e1) + q * np.asarray(self.e2) for p, q in self.edge]
        pa, pb = [x @ np.asarray(a) for x in pts], [x @ np.asarray(b) for x in pts]
        return min(pa), max(pa), min(pb), max(pb)


def overlaps(s: StationSection, t: StationSection, axis) -> bool:
    """Whether two regions of neighbouring stations overlap seen along `axis` (their in-plane boxes share more than
    0.01mm both ways): a member runs from one to the other."""
    a, b = _basis(axis)
    a0, a1, b0, b1 = s.box(a, b)
    c0, c1, d0, d1 = t.box(a, b)
    return min(a1, c1) - max(a0, c0) > 0.01 and min(b1, d1) - max(b0, d0) > 0.01


def effective(S, area: float, core: list, phi: float, centre) -> tuple[float, np.ndarray]:
    """`(area_eff, S_eff)`: the walls carry full stiffness, the core under them φ of it (spec §1, the shell-plus-core
    estimate): A − (1 − φ)·A_core, S − (1 − φ)·S_core. `core` is the core's loops as `(area, centre, S, sign)`, sign +1
    an outline and -1 a hole in one (each S about its own centre: moved to `centre` here); [] when the walls fill the
    section (no core). S_eff stays about the geometric `centre`, not the modulus-weighted one: measured on an L
    20x20x6 (walls 0.8, φ 0) the effective centroid lies 0.47mm off and i2_eff is 1% high."""
    if not core or phi >= 1.0:
        return area, np.asarray(S, float)
    core_area, core_S = 0.0, np.zeros((3, 3))
    for a, c, s, sign in core:
        d = np.asarray(c, float) - np.asarray(centre, float)
        core_area += sign * a
        core_S += sign * (np.asarray(s, float) + a * np.outer(d, d))
    return area - (1 - phi) * core_area, np.asarray(S, float) - (1 - phi) * core_S


def torsion(kind: str, area: float, perimeter: float, i2: float, *, outer: tuple | None = None,
            enclosed: float = 0.0, median: float = 0.0, round_d: tuple | None = None, circuit: float | None = None,
            holes_j: float = 0.0, outer_j: float | None = None, wall: tuple | None = None) -> float:
    """J by the slice's class (spec §3): "round" πd⁴/32 (`round_d` = (D, d), concentric); "solid" Roark's rectangle
    of the equivalent rectangle (the region's area and smaller I); "open" Σbt³/3 (`wall` = (ds, t) read round its
    loop, else one mean wall); "closed" Bredt's (with the wall's ∮ds/t, `circuit`, when read) between two bounds that
    hold for any section with holes, wherever they stand. At most the solid J of its outline (`outer_j`, else Roark's
    of `outer` = (area, smaller I)) less its holes' own (`holes_j`): J is the greatest a stress function that is
    constant over each hole reaches, and each hole's own function can be added to it in the solid (a thick wall round
    a small hole is near solid; no parallel-axis term, which only a polar moment has). At least its walls' slit open."""
    def rect(a, i_small):
        h = math.sqrt(12 * i_small / a)
        return roark_rectangle(a / h, h)

    if kind == "round":
        return round_j(*round_d)
    if kind == "open":
        return open_wall(*wall) if wall is not None else open_thin(perimeter, area)
    if kind == "solid":
        return rect(area, i2)
    cap = (outer_j if outer_j is not None else rect(*outer)) - holes_j
    return max(min(bredt(area, enclosed, median, circuit), cap), open_thin(2 * median, area))


def make(area: float, centre, normal, S, kind: str, j: float, area_eff: float, S_eff, edge_points, holes: int,
         rims=()) -> StationSection:
    """A `StationSection` from a region's integrals: principal axes from `S`, the effective moments about the same axes from
    `S_eff`, the boundary points (3D) as (p, q) from the centre, those on a hole's edge too (`rims`: `HoleRim`s in 3D)."""
    i1, i2, e1, e2 = principal(S, normal)
    c = np.asarray(centre, float)

    def pq(points):
        return tuple((float((np.asarray(p) - c) @ np.asarray(e1)), float((np.asarray(p) - c) @ np.asarray(e2)))
                     for p in points)

    return StationSection(float(area), tuple(float(x) for x in c), tuple(float(x) for x in normal), i1, i2, e1, e2, float(j),
                   kind, float(area_eff), about(S_eff, normal, e1), about(S_eff, normal, e2), pq(edge_points), holes,
                   tuple(map(tuple, np.asarray(S, float))), tuple(map(tuple, np.asarray(S_eff, float))),
                   tuple(replace(r, points=pq(r.points), axis=tuple(float(np.asarray(r.axis) @ np.asarray(e))
                                                                    for e in (e1, e2))) for r in rims))


def facing(piece, others) -> np.ndarray:
    """The boundary points of `piece` (n x 3) that face the `others` across the gap between them, however wide: each
    the nearest to some point of theirs."""
    d = np.linalg.norm(np.asarray(others)[:, None, :] - np.asarray(piece)[None, :, :], axis=2)
    return np.asarray(piece)[np.unique(d.argmin(axis=1))]


def _rims(pieces: list, normal) -> list:
    """The `HoleRim` between each two neighbours of `pieces` (each its boundary's points, n x 3), a hole's two sides:
    the hole as wide as the gap, in a strip as wide as the two and it, as thick as the sides are along it."""
    gaps = {(i, j): np.linalg.norm(pieces[i][:, None] - pieces[j][None], axis=2)
            for i in range(len(pieces)) for j in range(i + 1, len(pieces))}

    def apart(i, j) -> float:
        return float(gaps[min(i, j), max(i, j)].min())

    out = []
    for (i, j), d in gaps.items():
        if any(max(apart(i, k), apart(j, k)) < apart(i, j) for k in range(len(pieces)) if k not in (i, j)):
            continue  # another piece between them
        a, b = np.unravel_index(int(d.argmin()), d.shape)
        u = pieces[j][b] - pieces[i][a]
        u = u / np.linalg.norm(u)
        axis = np.cross(np.asarray(normal, float), u)
        rim = np.vstack([facing(pieces[i], pieces[j]), facing(pieces[j], pieces[i])])
        across, along = np.vstack([pieces[i], pieces[j]]) @ u, rim @ axis
        kt, bent = hole_kt(float(d.min()), float(np.ptp(across)), max(float(np.ptp(along)), 1e-6))
        out.append(HoleRim(tuple(map(tuple, rim)), tuple(axis), kt, bent))
    return out


def composite(sections: list, normal) -> StationSection:
    """The regions a hole splits one station into, as one section: areas summed, S about their joint centroid, J summed
    (conservative: each piece twists alone, so each takes its J's share of the torque and `shear_arm` is the largest);
    the boundary points of each piece that face another are the hole's edge (`rims`). One section is itself."""
    if len(sections) == 1:
        return sections[0]
    A = sum(s.area for s in sections)
    c = sum(s.area * np.asarray(s.centre) for s in sections) / A
    A_eff = sum(s.area_eff for s in sections)
    S, S_eff = np.zeros((3, 3)), np.zeros((3, 3))
    for s in sections:
        d = np.asarray(s.centre) - c
        S += np.asarray(s.S) + s.area * np.outer(d, d)
        S_eff += np.asarray(s.S_eff) + s.area_eff * np.outer(d, d)
    def world(s, pts):
        return [np.asarray(s.centre) + p * np.asarray(s.e1) + q * np.asarray(s.e2) for p, q in pts]

    pieces = [np.array(world(s, s.edge)) for s in sections]
    holes = [replace(r, points=tuple(map(tuple, world(s, r.points))),
                     axis=tuple(r.axis[0] * np.asarray(s.e1) + r.axis[1] * np.asarray(s.e2)))
             for s in sections for r in s.rims]
    made = make(A, c, normal, S, "composite", sum(s.j for s in sections), A_eff, S_eff,
                [p for piece in pieces for p in piece], sum(s.holes for s in sections) + len(sections) - 1,
                _rims(pieces, normal) + holes)
    return replace(made, j_source="the sum of its pieces' J (each twisting alone)",
                   twist=max(s.shear_arm for s in sections))
