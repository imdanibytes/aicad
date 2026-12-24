"""The turning rules the turning lints read (`aicad.kits.machining.kernel.turn_lints`), each on its source: the round bar a turned
part is cut from and what it takes over the part. Every number is typical: a stockist's own list replaces it.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards import Source

ROUND_BAR = Source("round bar diameters a stockist carries (EN 10060 hot-rolled, EN 10278 bright drawn)",
                   "6, 8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, "
                   "100, 110, 120, 130, 140 and 150mm", "typical",
                   note="the common sizes both standards list; each stockist carries its own, often more")
AICAD_TURN_ALLOWANCE = Source("aicad's turning allowance", "the bar 2mm over the part's diameter (1mm a side to clean "
                              "up the bar's skin) and 5mm over its length (both ends faced and the part parted off)",
                              "typical", note="a design choice: no source gives a single figure; a bright bar turned "
                                              "only on its ends needs none on its diameter")

BAR_SIZES = (6, 8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 28, 30, 32, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, 100, 110,
             120, 130, 140, 150)  # mm, `ROUND_BAR`
DIAMETER_ALLOWANCE = 2.0  # mm over the part's diameter, `AICAD_TURN_ALLOWANCE`
LENGTH_ALLOWANCE = 5.0  # mm over its length, `AICAD_TURN_ALLOWANCE`

STEADY = Source("CADEM, long slender parts on a lathe", "by length over diameter: held in the chuck alone to 3 (5 at a "
                "reduced cut), with a tailstock to 6 (10), with a steady rest to 12 (20)", "public",
                url="https://cadem.com/?p=2146")
SLENDER = (10.0, 20.0)  # length over diameter: past the first it needs a steady rest, past the second none is enough

HUBS_TURNING = Source("Hubs, CNC turning service, maximum part size", "431mm in diameter, 990mm long", "public",
                      url="https://www.hubs.com/cnc-machining/cnc-turning/")  # `[turn] swing` and `length`


def bar_for(diameter: float) -> float | None:
    """The smallest bar (mm) at least `diameter` plus `DIAMETER_ALLOWANCE`, or None past the list (`BAR_SIZES`)."""
    need = diameter + DIAMETER_ALLOWANCE
    return next((float(d) for d in BAR_SIZES if d >= need - 1e-3), None)  # a micron under: a box's gap
