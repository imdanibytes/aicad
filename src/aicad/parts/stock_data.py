"""How a part bought cut to length is ordered (hardware-fits-buying spec §6): the maker's longest piece, its cut
tolerance and what the order names besides the length. A `RailSpec` and a `BallScrewSpec` carry one as `cut`; the fab
pack's cut list (`kernel.fab_cuts`) writes each rail's and ball screw's order from it, and a length past the longest
piece is a `fab-stock-length` finding.

Sources, read 2026-10-28:
- HIWIN's rail tables give the longest rail in one piece and E's tolerance (+0.5 to -1mm at each end); they give no
  tolerance on the length itself, so a rail's is E's at both ends, +1 to -2mm (derived, the maker's own numbers).
- THK's "Estimating the shaft length" (Table 16) gives a rolled screw's longest shaft by its diameter and accuracy
  grade; an SFU is sold as C7. No ball-screw maker read publishes a cut-and-machined length tolerance: ±1mm is the
  dealers' (typical).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, mm
from aicad.errors import AicadError

_HIWIN_MGN = "https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf"
_HIWIN_HG = "https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf"
HIWIN_MGN_CUT = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "table 3.81: max. rail length in one piece MGN9 "
                       "1200, MGN12 2000, MGN15 2000mm; note 1: E's tolerance +0.5 to -1mm (0 to -0.3 for joined "
                       "rails)", "maker", url=_HIWIN_MGN,
                       note="read 2026-10-28; HIWIN states no tolerance on the rail's length, only E's at each end: "
                            "the length's, +1 to -2mm, is E's twice")
HIWIN_HG_CUT = Source("HIWIN HG/QH catalog (GW-11-6-EN-2302-K)", "table 3.9: max. rail length HGR15 and HGR20 4000mm "
                      "(HGR20 5600 on request); note 1: E's tolerance +0.5 to -1mm", "maker", url=_HIWIN_HG,
                      note="read 2026-10-28; no tolerance on the length itself: E's at each end, +1 to -2mm")
THK_ROLLED_MAX = Source("THK, Estimating the shaft length (ball screw selection)", "Table 16: rolled shafts' maximum "
                        "manufacturing length, C7: 10 to 12mm 500, 16 to 18mm 1500, 20mm 2000 (C8: 1000, 1800, "
                        "2200)", "maker", url="https://www.thk.com/eu/en/products/ball_screw/selection/0003/",
                        note="read 2026-10-28; THK's own rolled shafts: an unbranded SFU1204 is listed longer (to "
                             "1500mm) by dealers, unverified against any maker's grade")
SCREW_CUT_TYPICAL = Source("a ball screw cut and end-machined to order", "±1mm on its overall length", "typical",
                           url="https://www.tuli-shop.com/blog/diy-cnc-linear-guide-ball-screw-tbi-motion.html",
                           note="no maker read (TBI's catalogue as reached, THK's selection pages, Steinmeyer's "
                                "stock lengths) publishes a cut-and-machined length tolerance; a TBI dealer's guide "
                                "plans for 'max. 0.5-1 mm': the larger is taken")


@dataclass(frozen=True)
class CutStock:
    """What a part bought cut to length is cut from and how it is ordered: `maker`, its `longest` piece (a `Sourced`
    length), the cut length's tolerance `minus` and `plus` (`Sourced` lengths, each 0 or more: the length may come
    `minus` short or `plus` long) and `machined`, what the maker machines besides the cut ("" none; a ball screw's
    "ends")."""

    maker: str
    longest: Quantity
    minus: Quantity
    plus: Quantity
    machined: str = ""

    def __post_init__(self):
        for name in ("longest", "minus", "plus"):
            v = getattr(self, name)
            if not (isinstance(v, Quantity) and v.dim == "length" and math.isfinite(v.value) and v.value >= 0):
                raise AicadError(f"CutStock {self.maker}: {name} is a length of 0mm or more, got {v!r}", code="bad-part")
        if self.longest.value <= 0:
            raise AicadError(f"CutStock {self.maker}: longest is the maker's longest piece, over 0mm", code="bad-part")

    def fits(self, length: float) -> bool:
        """Whether a cut of `length` (mm) and its plus tolerance comes out of one piece."""
        return length + self.plus.value <= self.longest.value + 1e-9

    @property
    def tolerance(self) -> str:
        """The cut tolerance as an order writes it: "±1mm", "+1/-2mm"."""
        lo, hi = self.minus.value, self.plus.value
        if abs(lo - hi) < 1e-9:
            return f"±{_g(hi)}mm"
        return f"+{_g(hi)}/-{_g(lo)}mm"

    def order(self, name: str, length: float, ends: str = "") -> str:
        """The order line for `name` cut to `length` (mm): the length, its tolerance and whose, what is machined
        (`ends`, the machining named per end), and what it is cut from."""
        whose = "typical" if getattr(self.plus, "typical", False) else self.maker
        text = f"order cut to {_g(length)}mm {self.tolerance} ({whose})"
        if self.machined and ends:
            text += f", {self.machined} machined {ends}"
        piece = (f"one piece of {self.maker} {name} (longest {_g(self.longest.value)}mm)" if self.fits(length) else
                 f"longer than {self.maker}'s longest {name} ({_g(self.longest.value)}mm): see the finding")
        return f"{text}; {piece}"


def _g(v: float) -> str:
    return f"{round(v, 3) + 0.0:g}"


def _rail_cut(longest: float, src: Source) -> CutStock:
    return CutStock("HIWIN", sourced(longest * mm, src), sourced(2.0 * mm, src), sourced(1.0 * mm, src))


def _screw_cut(longest: float) -> CutStock:
    return CutStock("THK C7", sourced(longest * mm, THK_ROLLED_MAX), sourced(1.0 * mm, SCREW_CUT_TYPICAL),
                    sourced(1.0 * mm, SCREW_CUT_TYPICAL), machined="ends")


RAIL_CUTS = {"MGN9": _rail_cut(1200, HIWIN_MGN_CUT), "MGN12": _rail_cut(2000, HIWIN_MGN_CUT),
             "MGN15": _rail_cut(2000, HIWIN_MGN_CUT), "HGR15": _rail_cut(4000, HIWIN_HG_CUT),
             "HGR20": _rail_cut(4000, HIWIN_HG_CUT)}
# THK's Table 16 by shaft diameter (C7): 10 to 12mm 500, 16 to 18mm 1500, 20mm 2000
SCREW_CUTS = {"SFU1204": _screw_cut(500), "SFU1605": _screw_cut(1500), "SFU1610": _screw_cut(1500),
              "SFU2005": _screw_cut(2000)}
