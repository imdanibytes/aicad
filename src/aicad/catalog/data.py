"""Standard hardware values.

Bolts: ISO 4762 socket-head cap screw head dimensions (head diameter, head
height), ISO 4032 hex nut dimensions (width across flats, nut height).
Clearance-hole diameters follow ISO 273's fine/medium/coarse series (mapped
here to close/normal/loose).
Inserts: typical ruthex-style heat-set inserts, values as given by the brief.
Bearing: standard 608 (8 x 22 x 7 mm), the common skateboard-bearing size."""
from aicad.core.units import mm

from aicad.catalog import Bearing, Bolt, Connector, Insert

# ISO 4762 head diameter/height; ISO 4032 width-across-flats/nut height.
M2_5 = Bolt(name="M2_5", d=2.5 * mm, head_d=4.5 * mm, head_h=2.5 * mm, nut_af=5.0 * mm, nut_h=2.0 * mm)
M3 = Bolt(name="M3", d=3 * mm, head_d=5.5 * mm, head_h=3.0 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
M4 = Bolt(name="M4", d=4 * mm, head_d=7.0 * mm, head_h=4.0 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm)
M5 = Bolt(name="M5", d=5 * mm, head_d=8.5 * mm, head_h=5.0 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm)
# M6 (M2e Task 5, the VESA MIS-F screw): ISO 4762 head 10mm across, 6mm high; ISO 4032 nut 10mm across flats, 5.2mm.
M6 = Bolt(name="M6", d=6 * mm, head_d=10.0 * mm, head_h=6.0 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm)

# ISO 273 clearance-hole diameters, fine/medium/coarse series, mapped to
# close/normal/loose. mm, keyed by bolt name.
CLEARANCE = {
    "M2_5": {"close": 2.7 * mm, "normal": 2.9 * mm, "loose": 3.1 * mm},
    "M3": {"close": 3.2 * mm, "normal": 3.4 * mm, "loose": 3.6 * mm},
    "M4": {"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm},
    "M5": {"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm},
    "M6": {"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm},
}

# Typical ruthex-style heat-set inserts (hole diameter x depth), as given by the brief. M2.5 (M2d Task 6):
# typical, a short M2.5 insert's 3.5mm hole, 4mm deep (makers list about 3.5 to 3.6mm; check the datasheet).
M2_5_HEATSET = Insert(name="M2_5_HEATSET", bolt=M2_5, hole_d=3.5 * mm, depth=4.0 * mm)
M3_HEATSET = Insert(name="M3_HEATSET", bolt=M3, hole_d=4.0 * mm, depth=5.7 * mm)
M4_HEATSET = Insert(name="M4_HEATSET", bolt=M4, hole_d=5.6 * mm, depth=8.1 * mm)

# Standard 608 bearing: 8mm bore, 22mm OD, 7mm width.
BEARING_608 = Bearing(name="BEARING_608", bore=8 * mm, od=22 * mm, width=7 * mm)

# USB Type-C (M2d Task 3), typical values: the receptacle's opening is 8.94 x 3.26mm (the USB Type-C
# specification's receptacle); a plug's tip about 8.25 x 2.40mm, inserted about 6.65mm; its overmold about 11 to
# 13 x 6 to 8mm (the M2d research, docs/superpowers/research/2026-10-01-construction-conventions.md §6), taken
# here as 12.4 x 6.5mm and 20mm long; its mouth within 1mm of the outside (`max_recess`, the default: the research's
# "socket near flush", "within about 1 mm"). A datasheet's numbers go in a `Connector(...)` of their own.
USB_C = Connector(name="USB_C", socket_w=8.94 * mm, socket_h=3.26 * mm, tip_w=8.25 * mm, tip_h=2.40 * mm,
                  tip_length=6.65 * mm, overmold_w=12.4 * mm, overmold_h=6.5 * mm, overmold_length=20 * mm,
                  typical=True)

# The overmolds a connector's cables have, as ranges (width, then height, each (least, most)): typical, from the
# same research. The `opening-too-small` lint names the range when an overmold must enter a wall.
OVERMOLD_RANGES = {"USB_C": ((11 * mm, 13 * mm), (6 * mm, 8 * mm))}

ITEMS = [M2_5, M3, M4, M5, M6, M2_5_HEATSET, M3_HEATSET, M4_HEATSET, BEARING_608, USB_C]
