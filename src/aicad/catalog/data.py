"""Standard hardware values.

Bolts: ISO 4762 socket-head cap screw head dimensions (head diameter, head
height), ISO 4032 hex nut dimensions (width across flats, nut height).
Clearance-hole diameters follow ISO 273's fine/medium/coarse series (mapped
here to close/normal/loose).
Inserts: typical ruthex-style heat-set inserts, values as given by the brief.
Bearing: standard 608 (8 x 22 x 7 mm), the common skateboard-bearing size."""
from aicad.core.units import mm

from aicad.catalog import Bearing, Bolt, Insert

# ISO 4762 head diameter/height; ISO 4032 width-across-flats/nut height.
M3 = Bolt(name="M3", d=3 * mm, head_d=5.5 * mm, head_h=3.0 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
M4 = Bolt(name="M4", d=4 * mm, head_d=7.0 * mm, head_h=4.0 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm)
M5 = Bolt(name="M5", d=5 * mm, head_d=8.5 * mm, head_h=5.0 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm)

# ISO 273 clearance-hole diameters, fine/medium/coarse series, mapped to
# close/normal/loose. mm, keyed by bolt name.
CLEARANCE = {
    "M3": {"close": 3.2 * mm, "normal": 3.4 * mm, "loose": 3.6 * mm},
    "M4": {"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm},
    "M5": {"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm},
}

# Typical ruthex-style heat-set inserts (hole diameter x depth), as given by the brief.
M3_HEATSET = Insert(name="M3_HEATSET", bolt=M3, hole_d=4.0 * mm, depth=5.7 * mm)
M4_HEATSET = Insert(name="M4_HEATSET", bolt=M4, hole_d=5.6 * mm, depth=8.1 * mm)

# Standard 608 bearing: 8mm bore, 22mm OD, 7mm width.
BEARING_608 = Bearing(name="BEARING_608", bore=8 * mm, od=22 * mm, width=7 * mm)

ITEMS = [M3, M4, M5, M3_HEATSET, M4_HEATSET, BEARING_608]
