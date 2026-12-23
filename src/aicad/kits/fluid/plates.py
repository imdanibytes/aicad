"""A flat wall under pressure as a plate clamped at its edge, by its own shape: a round one, or a rectangle. Pure
Python: never imports OCP or aicad.kernel."""
from aicad.cards._core import Source

ROARK_PLATES = Source("Roark's Formulas for Stress and Strain", "a plate clamped all round under a uniform pressure: a "
                      "round one's edge 0.75 p (a/t)², a its radius; a rectangle's long edges' middles β p (b/t)², b "
                      "its short side, β by a/b (table 11.4, case 8a)", "public",
                      url="https://engineersedge.com/calculators/all_edges_fixed_uniform_loading_15110.htm")
ROUND = 0.75
CLAMPED = ((1.0, 0.3078), (1.2, 0.3834), (1.4, 0.4356), (1.6, 0.4680), (1.8, 0.4872), (2.0, 0.4974))  # a/b, β
LONG = 0.5  # β of a long plate, past the table's last a/b


def round_stress(p: float, t: float, radius: float) -> float:
    """The bending stress (MPa) at a clamped round plate's edge."""
    return ROUND * p * (radius / t) ** 2


def rectangle_stress(p: float, t: float, short: float, long: float) -> float:
    """The bending stress (MPa) at the middle of a clamped rectangle's long edges."""
    ratio = max(long, short) / min(long, short)
    beta = LONG
    for (r0, b0), (r1, b1) in zip(CLAMPED, CLAMPED[1:]):
        if ratio <= r1:
            beta = b0 + (b1 - b0) * (ratio - r0) / (r1 - r0)
            break
    return beta * p * (min(long, short) / t) ** 2
