"""R2 (spec §3): members the beam can't read, banded.

- **Plates.** A plate (a section at least `PLATE_RATIO` times wider than it is deep, shorter than `BEAM_ASPECT` of its
  width along its member) is banded around its member's bending compliance (its E·I terms only; the axial, torsion
  and shear terms are the member's own). Its soft end x2 in its plane (corner points: 0.025507·q·a⁴/D at ν 0.3, three
  independent solves; 1.78x aicad's E·I member, and Li et al.'s point load 0.039142·P·a²/D 1.71x) and x3 out of it
  (point ties: the router base's plate FE 1.47x the x2 end); its stiff end x0.28 (support along all four edges:
  Batista's 0.00406235, 0.284x the member). A plate supported along two opposite edges, or edge-supported at an aspect
  of 3 or more, is a beam (Batista's strip, 0.01309368 against 0.01302) and not banded. Orientation (spec §3): read
  across its short span, a corner-supported plate is far softer than its member (16x at a x 2a, the feasibility
  study's Ritz), so once that factor passes x2 the member is "bounded", its soft end the Ritz's factor at its aspect.
- **Extrusion torsion.** A catalogue section's It is the maker's where one is published; Misumi's labelled typical
  0.1·I is a band of 0.10–0.15·I (item's 20 x 20 0.097, item's and Bosch's 40 x 40s 0.13–0.15): its soft end does
  not bracket item's 20 x 20 (3% under it). R3 (spec §2): Misumi's six profiles carry the warping solve on their
  traced outlines (`aicad.parts.frame_data.SOLVED`). A single-module profile's (2020, 3030) is banded by the fixture's
  error, ±`IT_FIXTURE` (item's 20 x 20 and 40 x 40 solved −5.2% and −6.8% under their published It: the kernel's,
  tests/kernel/test_r3_sections.py); a multi-module profile's (2040, 2080, 4040, 3060) runs from the solve at its
  stiff end to the typical 0.10·I at its soft end: its closed joint cells, which set its J (0.43 to 0.88·I), no
  fixture tests.
- **Warping** (R3 spec §2, the feasibility study's A4). An open thin-walled member (`thin_walled`: C_w/(J·d²) at least
  `OPEN_RATIO`) whose ends are both joined to the loop by spread patterns takes Vlasov's factor on its torsion at its
  stiff end (`vlasov`: its twist with both ends' warping held over St Venant's, the torque entering at mid-span or at
  an end) and St Venant's alone at its soft end: restrained warping only stiffens, and a hobby joint seldom stops a
  section warping, so it is never assumed at the centre's full value.

Pure."""
from dataclasses import dataclass

import math

from aicad.cards._core import Source
from aicad.structure.data import PLATE_RATIO  # a section wider than this times its depth is a plate (E1's)

BATISTA = Source("Batista, arXiv:1001.3016, Tables 2a and 4a", "a uniformly loaded square plate: simply supported on "
                 "all four edges 0.00406235·q·a⁴/D; on two opposite edges (ν 0.3) 0.01309368", "public",
                 url="https://arxiv.org/abs/1001.3016")
CORNERS = Source("R2 feasibility study (plate coefficients)", "a square plate on its four corners, uniform load: "
                 "0.025507·q·a⁴/D at ν 0.3", "typical",
                 note="three independent solves (a BFS plate FE, the research's Ritz, a Gorman-style series); T&W-K "
                      "Table 48 at ν 0.25 reproduced (0.0257); not the book's ν 0.3 line, 0.0249 (Marcus 1932)")
LI_POINT = Source("Li et al., Sci. Rep. 5:17054 (2015), Table 1", "a corner-supported square plate under a central "
                  "point load: 0.039142·P·a²/D", "public", url="https://www.nature.com/articles/srep17054")
BASE_FE = Source("R2 feasibility study (the base)", "the router base's plate FE under point ties: 1.47x the corner "
                 "rule's x2 end out of its plane", "typical", note="derived; a plate FE, not a test")
SHORT_SIDE = Source("R2 feasibility study's Ritz, a corner-supported plate under a uniform load (R2 fix C)",
                    "against aicad's E·I member spanning its short side, at aspects 1 to 5", "typical",
                    url="docs/superpowers/research/research_notes/Router stiffness and machining rules/r2_feasibility/"
                        "probes/plate_coefficients_checker/rect_short_side_ritz.out.txt",
                    note="derived: the research's Legendre Ritz (joints_plates_torsion_plate_ritz.py), N 22 and 30 "
                         "agreeing to 4 digits; its 1.5 and 2.0 rows are rect_corners_ritz.py's; past 5 x r⁴, the "
                         "trend of the long span's strip. assumed: its in-plane use (the strong axis' soft end), an "
                         "extrapolation: the research's §2.2 checked an out-of-plane coefficient against the in-plane "
                         "band by FE only for the near-square base (R2 fix C2)")
TYPICAL_IT = Source("item and Bosch Rexroth profile data (R1 research)", "It/I: item's 20 x 20 0.097, item's and "
                    "Bosch's 40 x 40s 0.13 to 0.15", "typical",
                    note="Misumi publishes no It; the band's 0.10 soft end is 3% over item's 20 x 20 (T5 m6)")
IT_FIXTURES = Source("R3 research: item's profiles traced and solved against their published It",
                     "item Profile 5 20x20 (0.0.611.45, It 0.07cm⁴): the kernel's solve 5.2% under (the research's "
                     "5.3%); item Profile 8 40x40 (0.0.026.03, It 1.88cm⁴): 6.8% under (the research's 6.9%)",
                     "typical",
                     url="docs/superpowers/research/research_notes/Router stiffness R3/extrusion_outlines.md",
                     note="derived: the 20x20's outline a third-party item-compatible model checked against item's "
                          "groove table, the 40x40's a family fit to its area; neither has a closed joint cell "
                          "(tests/kernel/test_r3_sections.py solves both)")
VLASOV = Source("R3 feasibility study (the solver), A4: restrained warping", "the twist of a member whose two ends' "
                "warping is held over St Venant's: 1 − tanh(kL/4)/(kL/4) for a torque at mid-span, "
                "1 − tanh(kL/2)/(kL/2) for one at an end, k = √(GJ/(E·C_w)); the router's X bed U x0.372 at 500mm, "
                "mid-span", "typical",
                url="docs/superpowers/research/research_notes/Router stiffness R3/r3_feasibility_solver.md",
                note="derived: Vlasov's thin-walled beam theory; open thin-walled sections only (an angle's or a "
                     "tee's C_w is a thickness effect, ≈ 0 in thin-wall theory; a solid's is not 1-D theory's)")

NU = 0.3
SS4 = 0.00406235  # Batista, all four edges simply supported
SS2 = 0.01309368  # Batista, two opposite edges
CORNER = 0.025507  # corners, uniform load (CORNERS)
CORNER_POINT = 0.039142  # corners, a central point load (LI_POINT)
STRIP_UNIFORM = 5 / 384  # a simply supported strip's δ under a uniform load: 5qL⁴/384EI
STRIP_POINT = 1 / 48  # under a central point load: PL³/48EI
BEAM_ASPECT = 3.0  # a plate this many times longer than wide is a beam (Batista's strip)
OUT_OF_PLANE_SOFT = 3.0  # point ties out of plane (BASE_FE)
IT_BAND = (0.10, 0.15)  # x I, a typical It's band (TYPICAL_IT)
IT_FIXTURE = 0.07  # ± a single-module traced solve's It (IT_FIXTURES: the kernel's −5.2% and −6.8%)
# R3: an open thin-walled section's C_w/(J·d²) (d its largest extent) is at least this. The study's table (A2, A4)
# splits there: solids 0.001 to 0.019 (a 40 x 10 rectangle 0.019), a closed tube 2e-4, a tee 0.047 and an angle 0.078
# (thin-wall theory's C_w ≈ 0: the solve's is their thickness's) under it; the drawn 40 x 40 T-slot 0.14, the X bed
# U 0.20, a channel 3.0 and a slit tube 14 over it. Misumi's single-module profiles read 0.25 (2020) and 0.23 (3030),
# its multi-module ones (closed joint cells) 0.012 to 0.081; the router's sliced members 0.008 to 0.031 but for its
# three U beds, 0.21 to 0.25
OPEN_RATIO = 0.1
# (width/length, x an E·I member spanning the short side): a corner-supported plate read across its short span
SHORT_SIDE_FACTORS = ((1.0, 1.783), (1.05, 1.976), (1.1, 2.201), (1.2, 2.761), (1.3, 3.49), (1.5, 5.579),
                      (1.75, 9.726), (2.0, 16.16), (2.5, 38.76), (3.0, 80.15), (4.0, 253.7), (5.0, 620.9))


def versus_member(coefficient: float, strip: float) -> float:
    """A plate coefficient against aicad's E·I member of the same span: coefficient / strip x (1 − ν²) (D is
    E·t³/12(1 − ν²), the member's I is t³/12 a unit width)."""
    return coefficient / strip * (1 - NU ** 2)


SOFT_IN_PLANE = 2.0  # x the member's bending compliance: corner points (1.78 uniform, 1.71 point: rounded up)
STIFF = round(versus_member(SS4, STRIP_UNIFORM), 3)  # 0.284: support along all four edges


@dataclass(frozen=True)
class MemberBand:
    """A member's band: factors on its bending compliance about its section's strong (in-plane) and weak (out of
    plane) axes, and on its torsion compliance, each `(stiff, soft)`; `kind` and `model` its words."""

    strong: tuple = (1.0, 1.0)
    weak: tuple = (1.0, 1.0)
    torsion: tuple = (1.0, 1.0)
    kind: str = "derived"
    model: str = ""
    short: str = ""  # R3: its words in a ranking line (a torsion band's; a plate's are its factors)

    def factor(self, which: str, end: str) -> float:
        """The compliance factor of `which` ("strong", "weak", "torsion") at `end` ("stiff", "centre", "soft"): the
        centre the middle of the two ends' compliance."""
        lo, hi = getattr(self, which)
        return {"stiff": lo, "soft": hi, "centre": (lo + hi) / 2}[end]


def short_side(across: float) -> float:
    """A corner-supported plate `across` (its width over the length its member reads, ≥ 1) times as wide as it is
    long, against aicad's E·I member spanning that short side (`SHORT_SIDE_FACTORS`, log-log between rows; past the
    last x r⁴)."""
    rows = SHORT_SIDE_FACTORS
    if across <= rows[0][0]:
        return rows[0][1]
    if across >= rows[-1][0]:
        return rows[-1][1] * (across / rows[-1][0]) ** 4
    for (r0, f0), (r1, f1) in zip(rows, rows[1:]):
        if across <= r1:
            return math.exp(math.log(f0) + (math.log(f1) - math.log(f0)) * math.log(across / r0) / math.log(r1 / r0))
    return rows[-1][1]


def plate(width: float, depth: float, length: float) -> MemberBand | None:
    """A member of a `width` x `depth` section, `length` long, as a plate (`MemberBand`), or None when it reads as a
    beam (narrow, or a strip `BEAM_ASPECT` times longer than wide). A member read across the plate's short span
    (wider than it is long) whose corner factor there passes the band's x2 is "bounded" (spec §3): its soft ends
    the Ritz's `short_side` factor in plane and x1.5 it out of plane (the band's own 3/2), its stiff end the same."""
    if depth <= 0 or width < PLATE_RATIO * depth or length >= BEAM_ASPECT * width:
        return None
    across = width / length if length > 0 else math.inf
    factor = short_side(across) if math.isfinite(across) else math.inf
    if factor > SOFT_IN_PLANE:  # R2 fix C, T5 I2
        out = factor * OUT_OF_PLANE_SOFT / SOFT_IN_PLANE
        return MemberBand((STIFF, factor), (STIFF, out), (1.0, 1.0), "bounded",
                          f"a {width:.0f} x {length:.0f} x {depth:.3g}mm plate read across its short span (it is "
                          f"{across:.3g}x as wide as it is long): bounded, its bending x{STIFF:g} (four edges, "
                          f"Batista) to x{factor:.3g} in plane (assumed: the out-of-plane coefficient extrapolated) "
                          f"and x{out:.3g} out of it (corners at its aspect: the "
                          f"feasibility study's Ritz, derived), not the plate band's x{SOFT_IN_PLANE:g}")
    return MemberBand((STIFF, SOFT_IN_PLANE), (STIFF, OUT_OF_PLANE_SOFT), (1.0, 1.0), "derived",
                      f"a {width:.0f} x {length:.0f} x {depth:.3g}mm plate: its bending banded x{STIFF:g} (four edges, "
                      f"Batista) to x{SOFT_IN_PLANE:g} in plane and x{OUT_OF_PLANE_SOFT:g} out of it (corners and "
                      f"point ties, derived)")


def torsion(j: float, i_min: float, typical: bool = False, solved: str = "") -> MemberBand:
    """A catalogue extrusion's torsion, its compliance factors against the J it carries: one value where the maker
    gives its It; a typical 0.1·I a band of 0.10–0.15·I; R3, `solved` "single" (a single-module profile's warping
    solve on its traced outline) ±`IT_FIXTURE`, "cells" (a multi-module one's, its joint cells closed) from the solve
    at the stiff end to 0.10·I at the soft end."""
    if solved == "single" and j > 0:
        # the fixture's error is solve/published − 1 (item's 40x40 0.932): the compliance factor on the solved J
        # runs 1 ∓ IT_FIXTURE, its stiff end the published It at 0.93 of the solve's compliance
        return MemberBand(torsion=(1 - IT_FIXTURE, 1 + IT_FIXTURE), kind="derived",
                          model=f"It by the warping solve on Misumi's traced outline (derived), ±{IT_FIXTURE:.0%} "
                                f"(item's two profiles solved 5.2% and 6.8% under their published It)",
                          short=f"It solved ±{IT_FIXTURE:.0%}")
    if solved == "cells" and j > 0 and i_min > 0:
        soft = max(1.0, j / (IT_BAND[0] * i_min))
        return MemberBand(torsion=(1.0, soft), kind="typical",
                          model=f"It from the warping solve on Misumi's traced outline at the stiff end (derived; its "
                                f"closed joint cells set it, and no fixture tests them) to {IT_BAND[0]:g}·I at the "
                                f"soft end (typical, x{soft:.3g})",
                          short=f"It solved to {IT_BAND[0]:g}·I")
    if not typical or j <= 0 or i_min <= 0:  # T5 m6: no I, no band to read against it (the member's own J)
        return MemberBand(model="its maker's It")
    stiff, soft = j / (IT_BAND[1] * i_min), j / (IT_BAND[0] * i_min)
    return MemberBand(torsion=(stiff, soft), kind="typical",
                      model=f"It {IT_BAND[0]:g} to {IT_BAND[1]:g}·I (item and Bosch's ratios; Misumi publishes none), "
                            f"no warping credit", short=f"It {IT_BAND[0]:.2f} to {IT_BAND[1]:.2f}·I")


def thin_walled(j: float, cw: float, depth: float) -> bool:
    """R3: whether a section is open and thin-walled, Vlasov's: C_w/(J·d²) at least `OPEN_RATIO`, `depth` d its
    largest extent (mm, mm⁴, mm⁶)."""
    return j > 0 and depth > 0 and cw > 0 and cw / (j * depth ** 2) >= OPEN_RATIO


def vlasov(j: float, cw: float, e: float, g: float, length: float, form: str) -> float:
    """Vlasov's factor (`VLASOV`): a member's twist with both ends' warping held over St Venant's, for a torque entering
    at "mid-span" (1 − tanh(x)/x, x = kL/4) or at an "end" (x = kL/2), k = √(GJ/(E·C_w)); in (0, 1], rising with the
    length. 1 where it has no warping constant."""
    if cw <= 0 or j <= 0 or length <= 0:
        return 1.0
    k = math.sqrt(g * j / (e * cw))
    x = k * length / (4 if form == "mid-span" else 2)
    if x < 1e-4:  # tanh(x)/x's cancellation: its series, x²/3 − 2x⁴/15
        return x * x / 3 - 2 * x ** 4 / 15
    return 1 - math.tanh(x) / x


def warping_band(j: float, cw: float, e: float, g: float, length: float, form: str) -> MemberBand:
    """R3 (spec §2): an open thin-walled member's warping band, both its ends joined by spread patterns: its torsion
    compliance x`vlasov` at its stiff end, St Venant's alone (x1) at its soft end; `form` where the torque enters."""
    f = vlasov(j, cw, e, g, length, form)
    x = math.sqrt(g * j / (e * cw)) * length if cw > 0 and j > 0 else 0.0
    return MemberBand(torsion=(f, 1.0), kind="derived",
                      model=f"open thin-walled (C_w {cw:.3g}mm⁶ on J {j:.3g}mm⁴): its twist x{f:.3g} at the stiff end "
                            f"(Vlasov's, both ends' warping held by their spread joints, the torque entering "
                            f"{'at mid-span' if form == 'mid-span' else 'at an end'}, kL {x:.3g}; derived) to St "
                            f"Venant's alone at the soft end",
                      short=f"warping x{f:.3g} to x1")


def with_warping(band: MemberBand | None, warp: MemberBand) -> MemberBand:
    """A member's band with its warping band's stiff-end factor on its torsion's (`band` None: the warping band)."""
    if band is None:
        return warp
    lo, hi = band.torsion
    return MemberBand(band.strong, band.weak, (lo * warp.torsion[0], hi), band.kind, f"{band.model}; {warp.model}",
                      f"{band.short}, {warp.short}" if band.short else warp.short)
