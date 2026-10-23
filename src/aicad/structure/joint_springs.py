"""R2 (spec §2): joints that bend. Each screw group E1 recognises gets a rotational stiffness band; rigid and pinned
remain only as outer bounds.

- **Face to face** (plate on plate, a plate on a block, an extrusion's end face: E1's spread patterns): rigid below
  decompression, M_dec ≈ ΣF_p·b/6 for a contact b wide; above it Σk·z² with k 10–25kN/mm a screw (Macillo, an
  unverified extrapolation at zero preload), z each screw's distance from the contact's compression edge (an
  unpreloaded joint in contact pivots there). The preload comes from a stated torque, F = T/(K·d), K 0.2–0.3; with
  none the band runs from closed (its stiff end) to zero preload (its soft end), and a closure break-even says what
  preload would keep it closed. `slips` compares the shear with μ·n·F_p.
- **T-slot hardware** (R1's `Bracket` and its kin), from the research's joint table, test-anchored on one row only
  (Güler & Karagülle, a Bosch 45-series bracket 7–11 kN·m/rad, scaled by size³): a bracket's row is its own series
  (its leg's size); two on opposite faces 2x (1.5–2.5x); out of plane or in the member's torsion 0.25x (pinned to 1x,
  a placeholder), and a single bracket in a member's torsion turns about its own leg's screw, a friction pivot: with
  no torque its row has no basis (`pivot`); end taps rigid below M_dec then a band; a joining plate Σk_s·r² a leg; a
  diagonal brace k_b·a²/2; a rail on T-nuts bounded.
- **Unclassified** (a stubby part's group, the router's machined foot angles): "bounded, not modelled", rigid at
  its stiff end and at its soft end EN 1993-1-8's nominally pinned limit, S·L/(E·I) = 0.5 over the member it joins
  (typical), about the rows E1's pinned bound frees; pinned only in the outer bound. The EC3 component method with
  the aluminium lip coefficient is calibrated on T-stubs, and no test anchors a machined angle: it is not used.

Units N, mm, N·mm/rad. Pure."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.structure.data import Factor, preload
from aicad.structure.springs import Band, middle

NOTE = "docs/superpowers/research/research_notes/Router stiffness and machining rules/joint_rotational_stiffness.md"
MACILLO = Source("Macillo 2013 thesis, Tables 3.4 and 3.8 (R2 research)", "a screw in aluminium 8.6 to 12.7 kN/mm a "
                 "two-ended specimen, about 10 to 25 kN/mm an engagement; a T-nut 32 to 37 kN/mm before slip",
                 "public", url="https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf",
                 note="unverified extrapolation: a screw's spring at zero preload (the research's fact-check)")
DECOMPRESSION = Source("R2 research: joint rotational stiffness", "a preloaded face-to-face joint is near-rigid below "
                       "M_dec ≈ ΣF_p·b/6 (a solid b-wide contact); above it S ≈ Σk·z²", "typical", url=NOTE,
                       note="derived")
GULER = Source("Güler & Karagülle, LAJSS 13 (2016) 1499-1514, Table 8 (R2 research)", "a Bosch 45-series L-frame's "
               "bracket 7 to 11 kN·m/rad, fitted to its natural frequencies", "public", url=NOTE,
               note="one test; the other series scaled by size³ (derived)")
JOINT_TABLE = Source("R2 research: joint rotational stiffness, the joint table", "rows for brackets, end taps, "
                     "joining plates and braces", "typical", url=NOTE, note="derived and unverified rows, as labelled")
EC3_PINNED = Source("EN 1993-1-8 §5.2.2.5, joint classification by stiffness (R2 research, via IDEA StatiCa)",
                    "a joint is nominally pinned when S·L/(E·I) ≤ 0.5 of the member it connects (rigid at ≥ 8 braced, "
                    "25 unbraced)", "typical",
                    url="https://www.ideastatica.com/support-center/support-center-knowledge-base/joint-classification-en",
                    note="taken as an unclassified joint's soft end (R2 fix C, the controller's decision): the "
                         "softest a joint can be and still not be read as pinned; no test anchors such a joint")
PINNED_LIMIT = Factor(0.5, EC3_PINNED)  # S·L/(E·I) at EC3's nominally pinned boundary
SLIP_MU = Factor(0.2, Source("R2 research: joint rotational stiffness", "μ ≈ 0.2 in its worked slip example",
                             "typical", url=NOTE, note="placeholder: no sourced friction coefficient for bare or "
                                                       "anodised 6061 faying faces; `slips` warns until one is fetched"))
K_SCREW = (10e3, 25e3)  # N/mm a screw after decompression: the soft and stiff end (MACILLO)
NUT_FACTOR = (0.3, 0.2)  # K in F = T/(K·d): the soft (less preload) and stiff end (structure.data.PRELOAD)

# a bracket's in-plane row by its series (its leg's size, mm): (central, soft, stiff) N·mm/rad, kind (JOINT_TABLE)
BRACKET_ROWS = {20: (0.7e6, 0.4e6, 1.8e6, "derived"), 30: (2.5e6, 1.5e6, 6e6, "derived"),
                40: (5.5e6, 3.5e6, 14e6, "derived"), 45: (8e6, 5e6, 20e6, "derived")}
TWO_BRACKETS = (2.0, 1.5, 2.5)  # x a single bracket: central, soft, stiff
OUT_OF_PLANE = (0.25, 0.0, 1.0)  # x in-plane: central, soft (pinned), stiff; a placeholder
END_TAP = {20: (1.5e6, 0.5e6, 5e6), 40: (10e6, 3e6, 30e6), 45: (10e6, 3e6, 30e6)}  # after M_dec; unverified
T_NUT_SLIP = (20e3, 10e3, 35e3)  # N/mm a T-nut below slip, a joining plate's: central, soft, stiff; unverified at M5


@dataclass(frozen=True)
class FaceToFace:
    """A face-to-face joint's reading: `band` its bending about its two in-plane rows (u, v: dofs 4 and 5 of its
    frame; along and about its screws rigid), `m_dec` (u, v) its decompression moments (N·mm, None with no preload),
    `slip` its friction capacity μ·n·F_p (N, None with no preload), `preload` a screw's (N, its band's soft end, or
    None), `n` its screws, `width` (u, v) its contact's extent, `model` in words."""

    band: Band
    m_dec: tuple | None
    slip: float | None
    preload: float | None
    n: int
    width: tuple
    model: str

    def closure(self, moment_u: float, moment_v: float) -> float:
        """The preload a screw needs (N) to keep the joint closed under these moments: 6M/(n·b) for each row, summed
        at the corner (Navier: a uniformly preloaded b_u x b_v contact opens first at a corner, n·F_p = 6|M_u|/b_v +
        6|M_v|/b_u; R2 fix C, T4 I2: the larger row alone understated it by up to 2x)."""
        return (6 * abs(moment_u) / (self.n * self.width[1]) if self.width[1] > 0 else 0.0) + \
            (6 * abs(moment_v) / (self.n * self.width[0]) if self.width[0] > 0 else 0.0)

    def opening(self, moment_u: float, moment_v: float) -> float | None:
        """A torqued joint's decompression interaction under these moments, |M_u|/M_dec,u + |M_v|/M_dec,v (over 1:
        a corner opens, `decompresses`), the same corner sum as `closure` (closure / F_p); None with no preload."""
        if self.m_dec is None:
            return None
        return sum(abs(m) / dec if dec > 0 else (math.inf if m else 0.0)
                   for m, dec in zip((moment_u, moment_v), self.m_dec))


def _edge_sum(coords: list, lo: float, hi: float) -> float:
    """Σz² of the screws' `coords` about the contact's compression edge: the smaller of the sums about its two edges
    (the edge a moment's sign presses: the softer reading, both signs being read)."""
    return min(sum((c - lo) ** 2 for c in coords), sum((hi - c) ** 2 for c in coords))


def face_to_face(points: list, edge: tuple, d: float, torque_nm: float | None = None) -> FaceToFace:
    """A face-to-face joint of screws at `points` ((u, v) from their centroid, mm) through a contact `edge` (u_min,
    u_max, v_min, v_max from the centroid), each of diameter `d` (mm), tightened to `torque_nm` (N·m) or not stated.
    Rows: its frame's (n the screws' axis, u, v); bending about u (dof 4) levers along v, about v (dof 5) along u."""
    n = len(points)
    us, vs = [p[0] for p in points], [p[1] for p in points]
    u_lo, u_hi, v_lo, v_hi = edge
    width = (u_hi - u_lo, v_hi - v_lo)
    about_u = [k * _edge_sum(vs, v_lo, v_hi) for k in K_SCREW]  # soft, stiff (N·mm/rad)
    about_v = [k * _edge_sum(us, u_lo, u_hi) for k in K_SCREW]
    inf = math.inf
    if torque_nm is None:
        stiff = (inf, inf, inf, inf, inf, inf)  # closed: rigid
        soft = (inf, inf, inf, inf, about_u[0], about_v[0])  # zero preload: Σk·z², k at its soft end
        fp = None
        words = (f"{n} M{d:g} face to face, no torque stated: closed (rigid) to zero preload, Σk·z² about its "
                 f"compression edge, k {K_SCREW[0] / 1000:g} to {K_SCREW[1] / 1000:g}kN/mm (Macillo, unverified)")
        m_dec, slip = None, None
    else:
        fp = preload(torque_nm, d, NUT_FACTOR[0])  # the soft end's: K 0.3, less preload
        stiff = soft = (inf,) * 6  # rigid below decompression, checked after the solve
        m_dec = (n * fp * width[1] / 6, n * fp * width[0] / 6)
        slip = SLIP_MU.value * n * fp
        words = (f"{n} M{d:g} face to face at {torque_nm:g}N·m: F_p {fp:.3g}N a screw (T/(K·d), K 0.3), rigid below "
                 f"decompression ({m_dec[0] / 1000:.3g} and {m_dec[1] / 1000:.3g}N·m, ΣF_p·b/6)")
    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
    kind = "unverified" if torque_nm is None else "derived"
    return FaceToFace(Band(stiff, centre, soft, kind, words, (MACILLO, DECOMPRESSION)), m_dec, slip, fp, n, width,
                      words)


def member_turn(beams: list, nodes: list, rows) -> tuple:
    """A member's own rotational stiffness about each of `rows` (unit vectors; N·mm/rad): its `beams` (`frame.Beam`s
    on `nodes`) in series, each one's compliance about a row r its l/(G·J)·(r·x)² + l/(E·Iy)·(r·y)² + l/(E·Iz)·(r·z)²
    in its own axes (E·I/L square to a uniform member, G·J/L about its axis); `math.inf` with no beams. A member of
    several chains sums them all, which reads it softer (the soft side)."""
    from aicad.structure.frame import _axes

    out = []
    for r in rows:
        c = 0.0
        for b in beams:
            length, axes = _axes(nodes[b.i], nodes[b.j], b.y)
            x, y, z = (sum(a * q for a, q in zip(ax, r)) for ax in axes)
            c += length * (x * x / (b.G * b.J) + y * y / (b.E * b.Iy) + z * z / (b.E * b.Iz))
        out.append(math.inf if c <= 0 else 1.0 / c)
    return tuple(out)


def bounded(words: str, held: tuple, turn: tuple, member: str, loop: dict | None = None) -> Band:
    """An unclassified joint, "bounded, not modelled": rigid at its stiff end; at its soft end, about each row E1's
    pinned bound frees (a row of screws free about its line, one screw every way: `held` is what it still holds),
    EN 1993-1-8's nominally pinned limit S·L/(E·I) = 0.5 over `member` (the member it joins), `turn` that member's
    own rotational stiffness about the joint's rows (n, u, v; `member_turn`), labelled typical; its centre the middle
    of its compliance. Never rigid at its soft end, never pinned inside the band (R2 fix C, T4 I3): pinned only in the
    outer pinned bound, where it may be a mechanism; a straddle it decides says "stiffen it or test it". Where `turn`
    cannot scale a freed row (no member joined, a `turn` of 0; a member with no beams, `member_turn`'s inf), the
    softest of the `loop`'s members (each name's `member_turn`) that can scales it, said so, as R2 fix C took the
    loop's softest member for a joint between two blocks (R2 fix C3); only where none on the loop can is it pinned at
    its soft end, E1's pinned bound, the soft side, and says why (R2 fix C2). EN 1993-1-8 classifies bending only: one
    screw frees every way, so one row is the member's torsion (G·J/L), and that reading is aicad's extension, said
    so."""
    inf = math.inf
    stiff = (inf,) * 6
    freed = [d for d in range(3, 6) if d not in held]
    over, why = {}, "no member joined" if all(k <= 0 for k in turn) else f"{member} has no beams"
    for d in freed:
        if not 0 < turn[d - 3] < inf:
            able = [(k[d - 3], x) for x, k in (loop or {}).items() if 0 < k[d - 3] < inf]
            if able:
                over[d] = min(able)
    unscaled = [d for d in freed if not 0 < turn[d - 3] < inf and d not in over]
    soft = tuple(inf if d in held else 0.0 if d in unscaled else PINNED_LIMIT.value * (
        over[d][0] if d in over else turn[d - 3]) for d in range(6))
    centre = tuple(middle(inf, k) for k in soft)
    at = ", ".join(f"{soft[d] / 1e6:.3g}" for d in freed)
    if not freed:
        limit = "rigid (E1 holds it every way even pinned)"
    elif unscaled:
        why = ("no member on the loop" if all(turn[d - 3] <= 0 for d in unscaled) else f"{member} has no beams")
        limit = f"rigid to pinned: {why} to take EN 1993-1-8's limit over, so pinned at its soft end (E1's bound)"
    else:
        torsion = (" (EN 1993-1-8 classifies bending only: one screw frees the member's own torsion too, G·J/L, and "
                   "the limit there is aicad's extension)") if len(freed) == 3 else ""
        names = sorted({x for _, x in over.values()})
        who = (f"{', '.join(names)}, the loop's softest member{'s' if len(names) > 1 else ''} ({why})" if over else
               member)
        limit = (f"rigid to EN 1993-1-8's nominally pinned limit, S·L/(E·I) = {PINNED_LIMIT.value:g} over {who} "
                 f"({at} kN·m/rad, typical){torsion}")
    return Band(stiff, centre, soft, "bounded", f"{words} (bounded, not modelled: {limit}; pinned only in the outer "
                                                f"bound)", (EC3_PINNED,) if freed else ())


def series_of(size: float, series: int | None = None) -> int:
    """A bracket's series from its leg (mm): the nearest of the table's 20, 30, 40 and 45. R3: a spec that states its
    `series` (a long-leg bracket, a hobby 2028's 20 on its 28mm leg) is read by that, the nearest row to it."""
    return min(BRACKET_ROWS, key=lambda s: abs(s - (size if series is None else series)))


def bracket(size: float, count: int = 1, *, in_torsion: bool = False, series: int | None = None,
            given: tuple = ()) -> Band:
    """A T-slot corner's rotational band (N·mm/rad) from `count` brackets of a `size` leg (mm, its series), in plane
    (dof 4: about the corner's axis), out of plane (dof 5) and in the member's torsion (dof 3): both the out-of-plane
    placeholder, 0.25x in plane, pinned to 1x (spec §2's row; the research: torsion at a bracket has no data, use the
    out-of-plane value). `in_torsion` names a single bracket in its member's torsion as a friction pivot about its
    leg's screw, no basis with no torque (its words only: its soft end is pinned there as every bracket's is).

    R3 (spec §5): `given` each of the corner's brackets' stated in-plane stiffness (N·mm/rad, `Bracket(stiffness=)`,
    a coupon's) or None, one a bracket (empty: none given). A given one replaces the table's row for that bracket,
    its share of the corner's row (the row over `count`): the corner's in plane is the brackets' sum, in parallel, at
    every end. Its out of plane and torsion stay the placeholder's 0.25x of it, pinned to 1x (a coupon loads its
    plane only). Its kind is its weakest row's (`springs.KINDS`): every bracket given, its in-plane row is given but its
    out of plane and torsion stay the placeholder (R3 Task 8 review: kind `placeholder`, those rows calibratable by a
    dial, `kernel.tip_calibrate`); some given, the table's."""
    series = series_of(size, series)
    c, lo, hi, kind = BRACKET_ROWS[series]
    if count >= 2:
        c, lo, hi = c * TWO_BRACKETS[0], lo * TWO_BRACKETS[1], hi * TWO_BRACKETS[2]
    stated = [k for k in given if k is not None]
    if stated:  # R3: each given bracket its own figure, every other its share of the table's corner row
        rest = count - len(stated)
        c, lo, hi = (sum(stated) + rest * v / count for v in (c, lo, hi))
    inf = math.inf
    out_c, out_lo, out_hi = (OUT_OF_PLANE[0] * c, OUT_OF_PLANE[1] * lo, OUT_OF_PLANE[2] * hi)
    twist = (out_hi, out_c, out_lo)  # the member's torsion: the out-of-plane placeholder (spec §2's row, research)
    stiff = (inf, inf, inf, twist[0], hi, out_hi)
    centre = (inf, inf, inf, twist[1], c, out_c)
    soft = (inf, inf, inf, twist[2], lo, out_lo)
    plural = 's' if count > 1 else ''
    if stated and len(stated) == count:
        words = (f"{count} {series}-series bracket{plural}: {c / 1e6:.3g} kN·m/rad in plane, given (Bracket(stiffness=), "
                 f"a coupon's), out of plane and in torsion 0.25x it (placeholder: pinned at the soft end)")
    elif stated:
        words = (f"{count} {series}-series brackets: {c / 1e6:.3g} kN·m/rad in plane ({lo / 1e6:.3g} to "
                 f"{hi / 1e6:.3g}; {len(stated)} given (Bracket(stiffness=), a coupon's), the rest Güler & Karagülle's "
                 f"45-series scaled by size³, derived), out of plane 0.25x (placeholder)")
    else:
        words = (f"{count} {series}-series bracket{plural}: {c / 1e6:.3g} kN·m/rad in plane ({lo / 1e6:.3g} to "
                 f"{hi / 1e6:.3g}; Güler & Karagülle's 45-series scaled by size³, derived), out of plane 0.25x "
                 f"(placeholder)")
    if in_torsion and count == 1:
        words += ("; in its member's torsion a friction pivot about its leg's screw: 0.25x in plane (placeholder), "
                  "pinned at the soft end")
    every = bool(stated) and len(stated) == count
    kind = "placeholder" if every or count == 1 else kind  # every one given: its out-of-plane rows' placeholder
    # a given figure is the user's (as `springs.nose`'s): no source of aicad's for it
    return Band(stiff, centre, soft, kind, words, () if every else (GULER, JOINT_TABLE))


def joining_plate(radii: list) -> float:
    """A joining plate's leg (N·mm/rad, its central figure): Σk_s·r² over its T-nuts at `radii` (mm) from the leg's
    centre, k_s 20kN/mm (T_NUT_SLIP), valid below slip; the plate's two legs in series."""
    return T_NUT_SLIP[0] * sum(r * r for r in radii)


def brace(k_axial: float, a: float) -> float:
    """A diagonal brace across a corner at `a` mm (N·mm/rad): k_b·a²/2, its end connections in series in k_b."""
    return k_axial * a * a / 2
