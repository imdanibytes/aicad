"""The sheet-goods rules the board lints, the framing kit's sheets and the fab pack's `boards.md` read
(`aicad.kits.framing.kernel.board_lints`, `aicad.kits.framing.sheet`, `aicad.kits.framing.kernel.framing_measured`, `aicad.kits.framing.kernel.fab_boards`), each on
its source: the sheets a merchant sells, the saw's kerf, and where a nail may go through a sheet into the member under it (Eurocode 5's panel-to-timber
spacings and the diaphragm rules' most). The products (plywood, OSB) and their thicknesses are the `timber` card's
(`aicad.cards.timber`).

EN 1995-1-1 is sold, not read (as `aicad.kits.framing.framing_rules` says): its sheathing rules here are the ones the design
guides summarise, each labelled `typical`. A project's engineer replaces them.

**Nesting**: the pieces are nested on the sheets sold (`SHEETS`, `[board] sheets`) with the saw's `KERF` by
`aicad.kits.wood.guillotine.nest`.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.kits.framing.framing_rules import ALONG, EDGE, END, clip, inset

SHEETS_SOLD = Source("the sheet sizes UK and European merchants sell", "2440 x 1220mm (8 x 4ft, the imperial "
                     "module) and 2400 x 1200mm (the metric one) for plywood, OSB and MDF", "typical",
                     note="merchants' listings (Jewson's, Travis Perkins' and Wickes' sheet materials), remembered: "
                          "the cloud environment could not open them; a T&G flooring board (2397 x 597mm) and a "
                          "cladding product's own sizes go in [board] sheets")
KERF_SOURCE = Source("a panel saw's or a track saw's kerf", "about 3mm (a 2.2 to 3.2mm blade)", "typical",
                     note="the common saw blades' widths; a CNC router's cutter is wider: set [board] kerf")
EC5_SHEATHING = Source("EN 1995-1-1:2004 (Eurocode 5) 8.3.1.3 and 10.8, nailed panel-to-timber connections and "
                       "diaphragms", "8.3.1.3: the spacings of a nail through a panel into timber are table 8.2's times "
                       "0.85; in plywood a nail at least 3d from an unloaded edge ((3 + 4 sin a)d from a loaded one); "
                       "the pointside penetration at least 8d (8.3.1.2); 10.8 (execution): nails along a sheet's edges "
                       "at most 150mm apart, on the intermediate supports at most 300mm", "typical",
                       note="the standard is sold, not read: as the design guides (TRADA's and the Structural Timber "
                            "Association's sheathing notes) summarise it, remembered: the cloud environment could not "
                            "open them. aicad reads each edge as unloaded (3d), takes plywood's 3d for OSB and MDF too, "
                            "and in the member the timber's own unloaded edge and end (5d, 10d: framing_rules)")
SHEETS = ((2440.0, 1220.0), (2400.0, 1200.0))  # mm, (length, width): the sizes sold (`SHEETS_SOLD`)
KERF = 3.0  # mm between pieces on a sheet (`KERF_SOURCE`)

PANEL_EDGE = 3.0  # d: a nail from a sheet's unloaded edge (`EC5_SHEATHING`)
PANEL_FACTOR = 0.85  # of table 8.2's spacings, for a nail through a panel into timber
EDGE_MOST = 150.0  # mm: the most between nails along a sheet's edge (`EC5_SHEATHING`, 10.8)
FIELD_MOST = 300.0  # mm: on an intermediate support
PARALLEL = math.cos(math.radians(10))  # an outline edge within 10deg of a contact's strip runs along it


# --- a sheet nailed to the member under it ---------------------------------------------------------------------------

def on_outline(p: tuple, q: tuple, outline: list, tol: float = 0.05) -> bool:
    """Whether the segment p-q (2D) lies on an edge of the convex `outline`."""
    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ey)
        if n < 1e-9:
            continue
        if all(abs((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / n <= tol for c in (p, q)):
            return True
    return False


def clip_to(poly: list, outline: list) -> list:
    """Convex `poly` clipped to convex counter-clockwise `outline`."""
    out = list(poly)
    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        inward = (-(b[1] - a[1]), b[0] - a[0])
        out = clip(out, inward, inward[0] * a[0] + inward[1] * a[1])
        if not out:
            break
    return out


@dataclass(frozen=True)
class NailRow:
    """A row of nails along a sheet's contact with the member under it: `usable` (mm, along the member, inside the
    distances), `edge` (the sheet's edge lies on the member: `EDGE_MOST` apart, else `FIELD_MOST`), `most` and
    `least` the spacings allowed (mm), `fewest` and `room` the fewest nails that keep within `most` and the most
    that keep `least` apart; `fewest` 0 when no nail fits at all."""

    usable: float
    edge: bool
    most: float
    least: float
    fewest: int
    room: int


def nail_row(poly: list, along: tuple, outline: list, d: float) -> NailRow:
    """The row of `d` mm nails a sheet's contact `poly` (convex, counter-clockwise, in the sheet's face: its own
    `(z, x)`) holds along the member's grain `along` (a unit 2D direction in the same axes); `outline` the sheet's
    (convex, counter-clockwise). Each nail lies `PANEL_EDGE` d from the sheet's edges, and in the member `EDGE` d
    from its sides and `END` d from its ends (`framing_rules`, unloaded), `PANEL_FACTOR` x table 8.2's along-grain
    spacing apart at least (`EC5_SHEATHING`)."""
    edge = False

    def distance(p, q) -> float:
        nonlocal edge
        if on_outline(p, q, outline):
            n = math.hypot(q[0] - p[0], q[1] - p[1])
            if n > 1e-9 and abs((q[0] - p[0]) * along[0] + (q[1] - p[1]) * along[1]) / n >= PARALLEL:
                edge = True  # the sheet's edge runs along the member: it lands on it
            return PANEL_EDGE * d
        n = math.hypot(q[0] - p[0], q[1] - p[1])
        lengthwise = n > 1e-9 and abs((q[0] - p[0]) * along[0] + (q[1] - p[1]) * along[1]) / n >= PARALLEL
        return (EDGE if lengthwise else END) * d

    inner = inset(poly, distance)
    most = EDGE_MOST if edge else FIELD_MOST
    least = PANEL_FACTOR * ALONG * d
    if not inner:
        return NailRow(0.0, edge, most, least, 0, 0)
    reach = [p[0] * along[0] + p[1] * along[1] for p in inner]
    usable = max(reach) - min(reach)
    room = int(math.floor(usable / least + 1e-9)) + 1
    fewest = 1 if room == 1 else math.ceil(usable / most - 1e-9) + 1  # one nail where two can't be spaced
    return NailRow(usable, edge, most, least, fewest, room)
