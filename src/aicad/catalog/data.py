"""Standard hardware values.

Bolts: ISO 4762 socket-head cap screw head dimensions (head diameter, head
height), ISO 4032 hex nut dimensions (width across flats, nut height); M2 (L1)
too, cited in its `source`.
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
Bearing: standard 608 (8 x 22 x 7 mm), the common skateboard-bearing size.
Battery contacts (M2e Task 8): Keystone's, from its catalog M65's drawings
(the snap-on and the spring and button contacts) and its contact layout
tables; the derivation of each value is in
docs/superpowers/research/cards/cells.md.
Wood screws (M2e Task 9): ASME B18.6.1's #6 to #12, countersunk (flat) and
pan heads, as AFT Fasteners' and Engineers Edge's tables give them, their
shank and pilot holes from the makers' drill charts; the derivation is in
docs/superpowers/research/cards/wood_screws.md.
Pitches: ISO 261's coarse series (Optimas' tap-drill table), and the inch screws' threads per inch. Flat heads (M6a):
ISO 10642's theoretical sharp dk and k max (Engineers Edge). Counterbores (M6a): DIN 974-1 as DIN 373 tooling cuts
them (RUKO), M2 and M2.5 Machinery's Handbook's (AmesWeb). Inserts' minimum walls: Ruthex's (3DJake's listing).
Shafts and panel parts (M6a): their makers' drawings, cited in `source`."""
from aicad.core.units import deg, inch, mm

from aicad.catalog import Bearing, Bolt, Connector, Contact, Insert, PanelPart, Shaft, WoodScrew

# ISO 4762 head diameter/height; ISO 4032 width-across-flats/nut height.
# coarse pitches: ISO 261's, as Optimas' tap-drill table lists them
# (https://optimas.com/technical-resources/tapping-sizes/); the inch screws' threads per inch (32, 20, 16)
# M2 (L1 spec §8). From the M6a research notes (docs/superpowers/research/research_notes/Hole features in
# CAD/standards_and_printing.md): the head height k 2.0mm (Machinery's Handbook's row, AmesWeb), the ISO 273
# clearances 2.2/2.4/2.6mm (Optimas) and the coarse pitch 0.4mm (ISO 261, from Optimas' 1.6mm tap drill, d - P).
# From the ISO 4762 and ISO 4032 tables directly (the notes did not fetch them): the head 3.8mm across (dk max) and
# the nut 4.0mm across flats, 1.6mm high.
_M2 = ("ISO 4762 M2 socket head: dk 3.8mm (ISO 4762's table), k 2.0mm (Machinery's Handbook, AmesWeb: "
       "https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx); ISO 4032 nut 4.0mm across "
       "flats, 1.6mm high; ISO 273 clearances 2.2/2.4/2.6mm and pitch 0.4mm "
       "(Optimas: https://optimas.com/technical-resources/tapping-sizes/)")
M2 = Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2.0 * mm, nut_af=4.0 * mm, nut_h=1.6 * mm, pitch=0.4 * mm,
          source=_M2)
M2_5 = Bolt(name="M2_5", d=2.5 * mm, head_d=4.5 * mm, head_h=2.5 * mm, nut_af=5.0 * mm, nut_h=2.0 * mm, pitch=0.45 * mm)
M3 = Bolt(name="M3", d=3 * mm, head_d=5.5 * mm, head_h=3.0 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm, pitch=0.5 * mm)
M4 = Bolt(name="M4", d=4 * mm, head_d=7.0 * mm, head_h=4.0 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm, pitch=0.7 * mm)
M5 = Bolt(name="M5", d=5 * mm, head_d=8.5 * mm, head_h=5.0 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm, pitch=0.8 * mm)
# M6 (M2e Task 5, the VESA MIS-F screw): ISO 4762 head 10mm across, 6mm high; ISO 4032 nut 10mm across flats, 5.2mm.
M6 = Bolt(name="M6", d=6 * mm, head_d=10.0 * mm, head_h=6.0 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm, pitch=1.0 * mm)
# M8 (R1, a 30-series extrusion's end tap, an M8 rubber mount): ISO 4762 head 13mm across, 8mm high; ISO 4032 nut
# 13mm across flats, 6.8mm; ISO 261 coarse pitch 1.25mm; ISO 273 clearances 8.4/9/10mm; DIN 974-1's 15mm counterbore
M8 = Bolt(name="M8", d=8 * mm, head_d=13.0 * mm, head_h=8.0 * mm, nut_af=13.0 * mm, nut_h=6.8 * mm, pitch=1.25 * mm)
# M10 and M12 (the vise example's bench bolts): ISO 4762 heads 16 x 10mm and 18 x 12mm; ISO 4032 nuts 16mm across flats,
# 8.4mm high and 18mm, 10.8mm; ISO 261 coarse pitches 1.5 and 1.75mm; ISO 273 clearances 10.5/11/12 and 13/13.5/14.5mm;
# DIN 974-1's 18 and 20mm counterbores (the standards' tables, as the M8 row's sources give them)
M10 = Bolt(name="M10", d=10 * mm, head_d=16.0 * mm, head_h=10.0 * mm, nut_af=16.0 * mm, nut_h=8.4 * mm, pitch=1.5 * mm)
M12 = Bolt(name="M12", d=12 * mm, head_d=18.0 * mm, head_h=12.0 * mm, nut_af=18.0 * mm, nut_h=10.8 * mm,
           pitch=1.75 * mm)
# #6-32 UNC (M2e Task 6, the US wall plate screw, `aicad.cards.nema_wd6`): an oval countersunk head, not a cap
# screw. d 0.138in; head_d the head's largest, 0.279in (edge sharp), and head_h its countersunk side, 0.083in (the
# raised oval adds to 0.128in in all): ASME B18.6.3's #6 oval head, per Torqbolt's table
# (https://torqbolt.com/asme-b18-6-3-slotted-oval-countersunk-head-machine-screws-dimensions-standards-specifications);
# its hex machine screw nut 5/16in across flats, 7/64in thick (ASME B18.6.3, 0.102 to 0.114in).
UNC6_32 = Bolt(name="6-32", d=0.138 * inch, head_d=0.279 * inch, head_h=0.083 * inch, nut_af=0.3125 * inch,
               nut_h=7 / 64 * inch, pitch=inch / 32)
# 1/4-20 and 3/8-16 UNC (M2e Task 7, the camera tripod screws of ISO 1222, `aicad.cards.iso_1222`): socket head cap
# screws, head 0.375 x 0.250in and 0.562 x 0.375in (ASME B18.3, the largest, per Fuller Fasteners' table,
# https://fullerfasteners.com/tech/ansi-asme-b18-3-specifications-hex-socket-head-cap-screws/); their hex nuts 7/16 x
# 7/32in and 9/16 x 21/64in (ASME B18.2.2, per Torqbolt's table,
# https://torqbolt.com/asme-b18-2-2-hex-nuts-dimensions-standards-specifications).
UNC1_4_20 = Bolt(name="1/4-20", d=0.25 * inch, head_d=0.375 * inch, head_h=0.25 * inch, nut_af=0.4375 * inch,
                 nut_h=7 / 32 * inch, pitch=inch / 20)
UNC3_8_16 = Bolt(name="3/8-16", d=0.375 * inch, head_d=0.5625 * inch, head_h=0.375 * inch, nut_af=0.5625 * inch,
                 nut_h=21 / 64 * inch, pitch=inch / 16)

# ISO 10642 hexagon socket countersunk (flat) heads, 90deg: the theoretical sharp head diameter dk (2.24·d) and the
# head height k max (0.62·d), per Engineers Edge's BS EN ISO 10642 table; their nuts are ISO 4032's, as the cap
# screws'. ISO 10642 has no M2.5; ISO 7046's cross-recessed heads are not verified (M6a spec §2).
_ISO_10642 = ("ISO 10642 socket countersunk head, theoretical sharp dk and k max (Engineers Edge): "
              "https://engineersedge.com/hardware/bs_en_iso_10642_14583.htm")
M3_FLAT = Bolt(name="M3_FLAT", d=3 * mm, head_d=6.72 * mm, head_h=1.86 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm,
               head="flat", head_angle=90 * deg, pitch=0.5 * mm, source=_ISO_10642)
M4_FLAT = Bolt(name="M4_FLAT", d=4 * mm, head_d=8.96 * mm, head_h=2.48 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm,
               head="flat", head_angle=90 * deg, pitch=0.7 * mm, source=_ISO_10642)
M5_FLAT = Bolt(name="M5_FLAT", d=5 * mm, head_d=11.2 * mm, head_h=3.1 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm,
               head="flat", head_angle=90 * deg, pitch=0.8 * mm, source=_ISO_10642)
M6_FLAT = Bolt(name="M6_FLAT", d=6 * mm, head_d=13.44 * mm, head_h=3.72 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm,
               head="flat", head_angle=90 * deg, pitch=1.0 * mm, source=_ISO_10642)

# Counterbores for ISO 4762 socket heads, by bolt name: (diameter, source). The depth is the head height k plus the
# hole's recess (`hole.clearance`). No sourced inch table: an inch counterbore is refused.
_DIN_974 = ("DIN 974-1 counterbore diameters, as DIN 373 counterbores cut them (RUKO): "
            "https://ruko.de/de/produkte/senker/flachsenker-din373-hss-zylinderschaft-guetegrad-fein-dgl")
_MH = ("Machinery's Handbook counterbore diameters (AmesWeb): "
       "https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx")
COUNTERBORE = {"M2": (4.4 * mm, _MH), "M2_5": (5.4 * mm, _MH), "M3": (6.0 * mm, _DIN_974),
               "M4": (8.0 * mm, _DIN_974), "M5": (10.0 * mm, _DIN_974), "M6": (11.0 * mm, _DIN_974),
               "M8": (15.0 * mm, _DIN_974), "M10": (18.0 * mm, _DIN_974), "M12": (20.0 * mm, _DIN_974)}

# ISO 273 clearance-hole diameters, fine/medium/coarse series, mapped to
# close/normal/loose. mm, keyed by bolt name.
CLEARANCE = {
    "M2": {"close": 2.2 * mm, "normal": 2.4 * mm, "loose": 2.6 * mm},
    "M2_5": {"close": 2.7 * mm, "normal": 2.9 * mm, "loose": 3.1 * mm},
    "M3": {"close": 3.2 * mm, "normal": 3.4 * mm, "loose": 3.6 * mm},
    "M4": {"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm},
    "M5": {"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm},
    "M6": {"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm},
    "M8": {"close": 8.4 * mm, "normal": 9.0 * mm, "loose": 10.0 * mm},
    "M10": {"close": 10.5 * mm, "normal": 11.0 * mm, "loose": 12.0 * mm},
    "M12": {"close": 13.0 * mm, "normal": 13.5 * mm, "loose": 14.5 * mm},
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
_RUTHEX = ("Ruthex standard inserts (3DJake's listing): M3 hole 4.0mm, 5.7mm long, wall 1.6mm; M4 5.6mm, 8.1mm, "
           "2.1mm: https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten")
M2_HEATSET = Insert(name="M2_HEATSET", bolt=M2, hole_d=3.2 * mm, depth=4.0 * mm, min_wall=1.3 * mm,
                    source="Ruthex standard M2 insert (3DJake's listing): hole 3.2mm, 4.0mm long, wall 1.3mm: "
                           "https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten")
M2_5_HEATSET = Insert(name="M2_5_HEATSET", bolt=M2_5, hole_d=3.5 * mm, depth=4.0 * mm, min_wall=1.6 * mm,
                      source="typical: a short M2.5 insert's 3.5mm hole, 4mm deep; its wall M3's 1.6mm, "
                             "conservatively (no M2.5 figure found); " + _RUTHEX)
M3_HEATSET = Insert(name="M3_HEATSET", bolt=M3, hole_d=4.0 * mm, depth=5.7 * mm, min_wall=1.6 * mm, source=_RUTHEX)
M4_HEATSET = Insert(name="M4_HEATSET", bolt=M4, hole_d=5.6 * mm, depth=8.1 * mm, min_wall=2.1 * mm, source=_RUTHEX)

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

# Battery contacts (M2e Task 8, the `cells` card, `aicad.cards.cells`): Keystone Electronics' catalog M65 (Keystone
# Europe's copy, _KEYSTONE), its drawings in inches. Each reach is from the contact's seat, the face it mounts on
# facing the cell: a snap-on contact's panel's inner face, a plate contact's wall (the seats Keystone's layout tables
# measure 'L' between). A spring's free reach is its drawing's; its working reach the least Keystone's own layouts
# (pp. 36 and 37, "L dimensions reflect initial insertion deflection") press it to, holding the longest standard cell
# (AA 50.5mm, AAA 44.5mm, C 50.0mm, D 61.5mm: Energizer's, Duracell's and Panasonic's datasheets): the layout's 'L'
# less that cell and the reach of the button opposite. Keystone publishes no contact force.
_KEYSTONE = "https://keystone-europe.com/wp-content/uploads/catalog-keystone-europe.pdf"
_SNAP_ON = "Keystone Electronics catalog M65, p. 14 (snap-on contacts) and p. 36 (layout & mounting details)"
_PLATE = "Keystone Electronics catalog M65, p. 18 (spring & button contacts) and p. 37 (layout & mounting details)"
_PANEL = dict(panel_min=0.060 * inch, panel_max=0.070 * inch)  # "clips easily onto .060 (1.52) to .070 (1.78) wall"


def _working(layout, cell, button):
    """A spring's working reach: the layout's 'L', less the cell and the button opposite (to 0.1um)."""
    return round((layout - cell - button).value, 4) * mm


# AA: 209 with 228 (and with the duals 290, 291), 'L' 2.13in; the least working reach is the leaf's opposite the
# duals' 0.027in button: 2.13in - 50.5mm - 0.027in = 2.92mm (209 with 209, 2.27in, presses each to 3.58mm)
_AA_WORKING = _working(2.13 * inch, 50.5 * mm, 0.027 * inch)
KEYSTONE_209 = Contact(name="KEYSTONE_209", maker="Keystone", style="spring", cell="AA", width=0.312 * inch,
                       height=0.476 * inch, spring_free=0.254 * inch, spring_working=_AA_WORKING, mate="KEYSTONE_228",
                       layout=2.13 * inch, source=_SNAP_ON, url=_KEYSTONE, **_PANEL)
KEYSTONE_228 = Contact(name="KEYSTONE_228", maker="Keystone", style="button", cell="AA", width=0.312 * inch,
                       height=0.450 * inch, button_reach=0.025 * inch, mate="KEYSTONE_209", layout=2.13 * inch,
                       source=_SNAP_ON, url=_KEYSTONE, **_PANEL)
# the dual, left (290) and right (291) handed: a 0.027in button and a 0.250in leaf, 0.570in (14.5mm) apart, 0.820 x
# 0.449in
KEYSTONE_290 = Contact(name="KEYSTONE_290", maker="Keystone", style="dual", cell="AA", width=0.820 * inch,
                       height=0.449 * inch, spring_free=0.250 * inch, spring_working=_AA_WORKING,
                       button_reach=0.027 * inch, pitch=0.570 * inch, layout=2.13 * inch, source=_SNAP_ON,
                       url=_KEYSTONE, **_PANEL)
KEYSTONE_291 = Contact(name="KEYSTONE_291", maker="Keystone", style="dual", cell="AA", width=0.820 * inch,
                       height=0.449 * inch, spring_free=0.250 * inch, spring_working=_AA_WORKING,
                       button_reach=0.027 * inch, pitch=0.570 * inch, layout=2.13 * inch, source=_SNAP_ON,
                       url=_KEYSTONE, **_PANEL)
# AAA: 204 with 238, 'L' 1.87in: 1.87in - 44.5mm - 0.011in = 2.72mm (204 with 204, 1.97in, presses each to 2.77mm)
KEYSTONE_204 = Contact(name="KEYSTONE_204", maker="Keystone", style="spring", cell="AAA", width=0.250 * inch,
                       height=0.358 * inch, spring_free=0.195 * inch,
                       spring_working=_working(1.87 * inch, 44.5 * mm, 0.011 * inch), mate="KEYSTONE_238",
                       layout=1.87 * inch, source=_SNAP_ON, url=_KEYSTONE, **_PANEL)
KEYSTONE_238 = Contact(name="KEYSTONE_238", maker="Keystone", style="button", cell="AAA", width=0.234 * inch,
                       height=0.338 * inch, button_reach=0.011 * inch, mate="KEYSTONE_204", layout=1.87 * inch,
                       source=_SNAP_ON, url=_KEYSTONE, **_PANEL)
# C: 5240 with 5241, 'L' 2.25in between the plates' backs: 2.25in - 50.0mm - 0.062in = 5.58mm
KEYSTONE_5240 = Contact(name="KEYSTONE_5240", maker="Keystone", style="button", cell="C", width=0.750 * inch,
                        height=0.750 * inch, button_reach=0.062 * inch, mate="KEYSTONE_5241", layout=2.25 * inch,
                        source=_PLATE, url=_KEYSTONE)
KEYSTONE_5241 = Contact(name="KEYSTONE_5241", maker="Keystone", style="spring", cell="C", width=0.750 * inch,
                        height=0.750 * inch, spring_free=0.646 * inch,
                        spring_working=_working(2.25 * inch, 50.0 * mm, 0.062 * inch), mate="KEYSTONE_5240",
                        layout=2.25 * inch, source=_PLATE, url=_KEYSTONE)
# D: 5250 with 5251, 'L' 2.75in: 2.75in - 61.5mm - 0.059in = 6.85mm (Keystone's table gives the D cell as 2.24in,
# 56.9mm: a transposition of 2.42in, 61.5mm, the makers' longest D; with 56.9mm the spring would be pressed to 11.5mm)
KEYSTONE_5250 = Contact(name="KEYSTONE_5250", maker="Keystone", style="button", cell="D", width=0.728 * inch,
                        height=1.260 * inch, button_reach=0.059 * inch, mate="KEYSTONE_5251", layout=2.75 * inch,
                        source=_PLATE, url=_KEYSTONE)
KEYSTONE_5251 = Contact(name="KEYSTONE_5251", maker="Keystone", style="spring", cell="D", width=0.728 * inch,
                        height=1.260 * inch, spring_free=0.847 * inch,
                        spring_working=_working(2.75 * inch, 61.5 * mm, 0.059 * inch), mate="KEYSTONE_5250",
                        layout=2.75 * inch, source=_PLATE, url=_KEYSTONE)
CONTACTS = [KEYSTONE_209, KEYSTONE_228, KEYSTONE_290, KEYSTONE_291, KEYSTONE_204, KEYSTONE_238, KEYSTONE_5240,
            KEYSTONE_5241, KEYSTONE_5250, KEYSTONE_5251]

# Wood screws (M2e Task 9, the `wood_screws` card, `aicad.cards.wood_screws`): ASME B18.6.1, per AFT Fasteners' table
# (Engineers Edge's the same). d is the basic diameter; the flat head's head_d its largest (A, edge sharp), head_h its
# height (H, reference), its cone 82deg (Aspen Fasteners' #8); the pan head's head_d and head_h its largest (B, K).
# root_d is Bolt Depot's chart's root (as Ray Girling copies it; NDS table L3's run about 0.02in larger). The shank
# (clearance) hole is every chart's alike (Engineering ToolBox, WorkshopCalc, Popular Woodworking's); the pilots are
# Blacksmith Bolt's straight-bit chart (Bolt Depot's the same): one fit, "normal", as the charts give one hole.
_WOOD = "AFT Fasteners, wood screw sizes (ASME B18.6.1); Blacksmith Bolt, pilot hole chart for wood screws"
_AFT = "https://www.aftfasteners.com/wood-screws-dimensions-mechanical-specs/"
_GAUGES = {  # gauge: (d, root, flat head A max, H, pan head B max, K max, shank hole, pilot softwood, hardwood), in
    6: (0.138, 0.092, 0.279, 0.083, 0.270, 0.082, 9 / 64, 3 / 32, 7 / 64),
    8: (0.164, 0.112, 0.332, 0.100, 0.322, 0.096, 11 / 64, 7 / 64, 1 / 8),
    10: (0.190, 0.130, 0.385, 0.116, 0.373, 0.110, 3 / 16, 1 / 8, 9 / 64),
    12: (0.216, 0.148, 0.438, 0.132, 0.425, 0.125, 7 / 32, 9 / 64, 5 / 32),
}


def _wood_screw(gauge: int, head: str) -> WoodScrew:
    d, root, flat_d, flat_h, pan_d, pan_h, shank, soft, hard = _GAUGES[gauge]
    flat = head == "countersunk"
    return WoodScrew(name=f"WOOD_{gauge}" + ("" if flat else "_PAN"), gauge=gauge, d=d * inch, root_d=root * inch,
                     head=head, head_d=(flat_d if flat else pan_d) * inch, head_h=(flat_h if flat else pan_h) * inch,
                     head_angle=82 * deg if flat else None, pilot_softwood=soft * inch, pilot_hardwood=hard * inch,
                     clearances={"normal": shank * inch}, source=_WOOD, url=_AFT)


WOOD_6, WOOD_8, WOOD_10, WOOD_12 = (_wood_screw(g, "countersunk") for g in _GAUGES)
WOOD_6_PAN, WOOD_8_PAN, WOOD_10_PAN, WOOD_12_PAN = (_wood_screw(g, "pan") for g in _GAUGES)
WOOD_SCREWS = [WOOD_6, WOOD_8, WOOD_10, WOOD_12, WOOD_6_PAN, WOOD_8_PAN, WOOD_10_PAN, WOOD_12_PAN]

# Shafts and panel-mount parts (M6a): the makers' drawings. Items whose limits the research only inferred (the M7
# pot bushing) are left out.
D_SHAFT_6 = Shaft(name="D_SHAFT_6", d=6 * mm, flat=4.5 * mm,
                  source="Bourns PTV09 'F' shaft: 6.0mm, 4.5mm across the flat: "
                         "https://www.bourns.com/docs/Product-Datasheets/PTV09.pdf")
SHAFT_1_4 = Shaft(name="SHAFT_1_4", d=0.25 * inch,
                  source="Alpha 16mm pots: a 1/4in (6.35mm) solid shaft (Amplified Parts): "
                         "https://www.amplifiedparts.com/node/9608")
_PF = "https://files.pepperl-fuchs.com/webcat/navi/productInfo/pds/124355_eng.pdf"
PANEL_M8 = PanelPart(name="PANEL_M8", thread="M8x0.5", hole_d=8.2 * mm, flat=7.1 * mm, panel_min=2 * mm,
                     panel_max=4 * mm, what="a Pepperl+Fuchs M8 sensor connector's panel cutout",
                     source=f"Pepperl+Fuchs panel cutout, M8x0.5 row: hole 8.2mm, 7.1mm across "
                                              f"the anti-rotation flat, a 2 to 4mm wall: {_PF}")
PANEL_M12 = PanelPart(name="PANEL_M12", thread="M12x1", hole_d=12.2 * mm, panel_min=0 * mm, panel_max=4.5 * mm,
                      what="a Pepperl+Fuchs M12 sensor connector's panel cutout",
                      source=f"Pepperl+Fuchs panel cutout, M12x1 row: hole 12.2mm, a wall under 4.5mm (no minimum "
                             f"given): {_PF}")
JACK_712A = PanelPart(name="JACK_712A", thread=None, hole_d=0.313 * inch, panel_min=0 * mm, panel_max=0.125 * inch,
                      also=("jack", "barrel", "dc", "power", "switchcraft"), what="a Switchcraft 712A DC barrel jack",
                      source="Switchcraft 712A barrel jack: a 0.313in hole, panels up to 0.125in (Digi-Key); its "
                             "thread is unconfirmed: https://digikey.cn/en/products/detail/switchcraft-inc/712A/109407")

ITEMS = [M2, M2_5, M3, M4, M5, M6, M8, M10, M12, UNC6_32, UNC1_4_20, UNC3_8_16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, M2_HEATSET,
         M2_5_HEATSET, M3_HEATSET, M4_HEATSET, BEARING_608, USB_C, *CONTACTS, *WOOD_SCREWS, D_SHAFT_6, SHAFT_1_4,
         PANEL_M8, PANEL_M12, JACK_712A]
