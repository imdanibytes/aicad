"""Standard hardware values.

Bolts: ISO 4762 socket-head cap screw head dimensions (head diameter, head
height), ISO 4032 hex nut dimensions (width across flats, nut height).
Clearance-hole diameters follow ISO 273's fine/medium/coarse series (mapped
here to close/normal/loose). Three exceptions are inch screws. `UNC6_32`
(named "6-32"), the US wall plate screw, is an oval countersunk head (ASME
B18.6.3): its head_d and head_h are the countersunk head's, its nut a hex
machine screw nut, and its clearances ISO 273's for M3.5, the nearest metric
size. `UNC1_4_20` ("1/4-20") and `UNC3_8_16` ("3/8-16"), the camera tripod
screws (ISO 1222), are ASME B18.3 socket head cap screws with ASME B18.2.2
hex nuts, and their clearances ASME B18.2.8's close/normal/loose (the inch
series ISO 273's fine/medium/coarse mirror; no metric row is near enough).
Inserts: typical ruthex-style heat-set inserts, values as given by the brief.
Bearing: standard 608 (8 x 22 x 7 mm), the common skateboard-bearing size."""
from aicad.core.units import inch, mm

from aicad.catalog import Bearing, Bolt, Connector, Insert

# ISO 4762 head diameter/height; ISO 4032 width-across-flats/nut height.
M2_5 = Bolt(name="M2_5", d=2.5 * mm, head_d=4.5 * mm, head_h=2.5 * mm, nut_af=5.0 * mm, nut_h=2.0 * mm)
M3 = Bolt(name="M3", d=3 * mm, head_d=5.5 * mm, head_h=3.0 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
M4 = Bolt(name="M4", d=4 * mm, head_d=7.0 * mm, head_h=4.0 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm)
M5 = Bolt(name="M5", d=5 * mm, head_d=8.5 * mm, head_h=5.0 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm)
# M6 (M2e Task 5, the VESA MIS-F screw): ISO 4762 head 10mm across, 6mm high; ISO 4032 nut 10mm across flats, 5.2mm.
M6 = Bolt(name="M6", d=6 * mm, head_d=10.0 * mm, head_h=6.0 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm)
# #6-32 UNC (M2e Task 6, the US wall plate screw, `aicad.cards.nema_wd6`): an oval countersunk head, not a cap
# screw. d 0.138in; head_d the head's largest, 0.279in (edge sharp), and head_h its countersunk side, 0.083in (the
# raised oval adds to 0.128in in all): ASME B18.6.3's #6 oval head, per Torqbolt's table
# (https://torqbolt.com/asme-b18-6-3-slotted-oval-countersunk-head-machine-screws-dimensions-standards-specifications);
# its hex machine screw nut 5/16in across flats, 7/64in thick (ASME B18.6.3, 0.102 to 0.114in).
UNC6_32 = Bolt(name="6-32", d=0.138 * inch, head_d=0.279 * inch, head_h=0.083 * inch, nut_af=0.3125 * inch,
               nut_h=7 / 64 * inch)
# 1/4-20 and 3/8-16 UNC (M2e Task 7, the camera tripod screws of ISO 1222, `aicad.cards.iso_1222`): socket head cap
# screws, head 0.375 x 0.250in and 0.562 x 0.375in (ASME B18.3, the largest, per Fuller Fasteners' table,
# https://fullerfasteners.com/tech/ansi-asme-b18-3-specifications-hex-socket-head-cap-screws/); their hex nuts 7/16 x
# 7/32in and 9/16 x 21/64in (ASME B18.2.2, per Torqbolt's table,
# https://torqbolt.com/asme-b18-2-2-hex-nuts-dimensions-standards-specifications).
UNC1_4_20 = Bolt(name="1/4-20", d=0.25 * inch, head_d=0.375 * inch, head_h=0.25 * inch, nut_af=0.4375 * inch,
                 nut_h=7 / 32 * inch)
UNC3_8_16 = Bolt(name="3/8-16", d=0.375 * inch, head_d=0.5625 * inch, head_h=0.375 * inch, nut_af=0.5625 * inch,
                 nut_h=21 / 64 * inch)

# ISO 273 clearance-hole diameters, fine/medium/coarse series, mapped to
# close/normal/loose. mm, keyed by bolt name.
CLEARANCE = {
    "M2_5": {"close": 2.7 * mm, "normal": 2.9 * mm, "loose": 3.1 * mm},
    "M3": {"close": 3.2 * mm, "normal": 3.4 * mm, "loose": 3.6 * mm},
    "M4": {"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm},
    "M5": {"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm},
    "M6": {"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm},
    # #6-32 (3.505mm) has no ISO 273 row of its own: ISO-style, the nearest metric size's, M3.5 (fine 3.7, medium
    # 3.9, coarse 4.2mm; ISO 273's table, as Engineering Hardware gives it,
    # https://engineeringhardware.com/fastener/clearance-hole-sizes/). ASME B18.2.8's inch fits are looser.
    "6-32": {"close": 3.7 * mm, "normal": 3.9 * mm, "loose": 4.2 * mm},
    # 1/4in (6.35mm) and 3/8in (9.525mm) lie between ISO 273's rows (M6's 6.4mm fine hole would leave a 1/4in screw
    # 0.05mm): ASME B18.2.8's inch close/normal/loose instead, the smallest of each (AMESweb's table,
    # https://amesweb.info/screws/Clearance-Hole-Chart.aspx): 1/4in 0.266, 0.281, 0.297in; 3/8in 0.391, 0.406, 0.422in.
    "1/4-20": {"close": 0.266 * inch, "normal": 0.281 * inch, "loose": 0.297 * inch},
    "3/8-16": {"close": 0.391 * inch, "normal": 0.406 * inch, "loose": 0.422 * inch},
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

ITEMS = [M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16, M2_5_HEATSET, M3_HEATSET, M4_HEATSET, BEARING_608, USB_C]
