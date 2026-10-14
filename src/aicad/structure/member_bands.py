"""R2 (spec §3): members the beam can't read, banded.

- **Plates.** A plate (a section at least `PLATE_RATIO` times wider than it is deep, shorter than `BEAM_ASPECT` of its
  width along its member) is banded around its member's bending compliance (its E·I terms only; the axial, torsion
  and shear terms are the member's own). Its soft end x2 in its plane (corner points: 0.025507·q·a⁴/D at ν 0.3, three
  independent solves; 1.78x aicad's E·I member, and Li et al.'s point load 0.039142·P·a²/D 1.71x) and x3 out of it
  (point ties: the router base's plate FE 1.47x the x2 end); its stiff end x0.28 (support along all four edges:
  Batista's 0.00406235, 0.284x the member). A plate supported along two opposite edges, or edge-supported at an aspect
  of 3 or more, is a beam (Batista's strip, 0.01309368 against 0.01302) and not banded.
- **Extrusion torsion.** A catalogue section's It is the maker's where one is published; Misumi's labelled typical
  0.1·I is a band of 0.10–0.15·I (item's 20 x 20 0.097, item's and Bosch's 40 x 40s 0.13–0.15). No warping credit.

Pure."""
from dataclasses import dataclass

from aicad.cards._core import Source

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
TYPICAL_IT = Source("item and Bosch Rexroth profile data (R1 research)", "It/I: item's 20 x 20 0.097, item's and "
                    "Bosch's 40 x 40s 0.13 to 0.15", "typical", note="Misumi publishes no It")

NU = 0.3
SS4 = 0.00406235  # Batista, all four edges simply supported
SS2 = 0.01309368  # Batista, two opposite edges
CORNER = 0.025507  # corners, uniform load (CORNERS)
CORNER_POINT = 0.039142  # corners, a central point load (LI_POINT)
STRIP_UNIFORM = 5 / 384  # a simply supported strip's δ under a uniform load: 5qL⁴/384EI
STRIP_POINT = 1 / 48  # under a central point load: PL³/48EI
PLATE_RATIO = 5.0  # a section wider than this times its depth is a plate (E1's `structure.data.PLATE_RATIO`)
BEAM_ASPECT = 3.0  # a plate this many times longer than wide is a beam (Batista's strip)
OUT_OF_PLANE_SOFT = 3.0  # point ties out of plane (BASE_FE)
IT_BAND = (0.10, 0.15)  # x I, a typical It's band (TYPICAL_IT)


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

    def factor(self, which: str, end: str) -> float:
        """The compliance factor of `which` ("strong", "weak", "torsion") at `end` ("stiff", "centre", "soft"): the
        centre the middle of the two ends' compliance."""
        lo, hi = getattr(self, which)
        return {"stiff": lo, "soft": hi, "centre": (lo + hi) / 2}[end]


def plate(width: float, depth: float, length: float) -> MemberBand | None:
    """A member of a `width` x `depth` section, `length` long, as a plate (`MemberBand`), or None when it reads as a
    beam (narrow, or a strip `BEAM_ASPECT` times longer than wide)."""
    if depth <= 0 or width < PLATE_RATIO * depth or length >= BEAM_ASPECT * width:
        return None
    return MemberBand((STIFF, SOFT_IN_PLANE), (STIFF, OUT_OF_PLANE_SOFT), (1.0, 1.0), "derived",
                      f"a {width:.0f} x {length:.0f} x {depth:.3g}mm plate: its bending banded x{STIFF:g} (four edges, "
                      f"Batista) to x{SOFT_IN_PLANE:g} in plane and x{OUT_OF_PLANE_SOFT:g} out of it (corners and "
                      f"point ties, derived)")


def torsion(j: float, i_min: float, typical: bool) -> MemberBand:
    """A catalogue extrusion's torsion: one value where the maker gives its It; a typical 0.1·I a band of 0.10–0.15·I
    (its compliance factors against the J it carries)."""
    if not typical or j <= 0:
        return MemberBand(model="its maker's It")
    stiff, soft = j / (IT_BAND[1] * i_min), j / (IT_BAND[0] * i_min)
    return MemberBand(torsion=(stiff, soft), kind="typical",
                      model=f"It {IT_BAND[0]:g} to {IT_BAND[1]:g}·I (item and Bosch's ratios; Misumi publishes none), "
                            f"no warping credit")
