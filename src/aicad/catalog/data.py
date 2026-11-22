"""Standard hardware values.

Bolts: made by `aicad.fastener` from the standards' tables (aicad help fasteners): ISO 4762 socket heads with their
ISO 4032 nuts and ISO 273 holes, ISO 10642 flat heads, ASME B18.3 inch socket heads, and `UNC6_32` (named "6-32"),
the US wall plate screw, ASME B18.6.3's oval countersunk head with ISO 273's M3.5 holes (no metric row is nearer).
Inserts: typical ruthex-style heat-set inserts, values as given by the brief.
Bearing: standard 608 (8 x 22 x 7 mm), the common skateboard-bearing size.
Battery contacts: Keystone's, from its catalog M65's drawings
(the snap-on and the spring and button contacts) and its contact layout
tables; the derivation of each value is in
docs/superpowers/research/cards/cells.md.
Wood screws: ASME B18.6.1's #6 to #12, countersunk (flat) and
pan heads, as AFT Fasteners' and Engineers Edge's tables give them, their
shank and pilot holes from the makers' drill charts; the derivation is in
docs/superpowers/research/cards/wood_screws.md.
Inserts' minimum walls: Ruthex's (3DJake's listing).
Shafts and panel parts (M6a): their makers' drawings, cited in `source`."""
from dataclasses import replace

from aicad import fastener
from aicad.core.units import deg, inch, mm

from aicad.catalog import Bearing, Bolt, Connector, Contact, Insert, PanelPart, Shaft, WoodScrew

# The catalog's screws, made by `aicad.fastener` from the standards' tables (aicad help fasteners): the ISO 4762
# socket head cap screws (each with its ISO 4032 nut, ISO 261 coarse pitch and ISO 273 holes), ISO 10642's flat heads,
# and the inch screws. The names are the ones models write; any other size or head is `fastener.screw(...)`.
M2 = fastener.screw("ISO 4762 M2")
M2_5 = fastener.screw("ISO 4762 M2.5")
M3 = fastener.screw("ISO 4762 M3")
M4 = fastener.screw("ISO 4762 M4")
M5 = fastener.screw("ISO 4762 M5")
M6 = fastener.screw("ISO 4762 M6")  # the VESA MIS-F screw
M8 = fastener.screw("ISO 4762 M8")  # R1: a 30-series extrusion's end tap, an M8 rubber mount
M10 = fastener.screw("ISO 4762 M10")  # the vise example's bench bolts
M12 = fastener.screw("ISO 4762 M12")
M3_FLAT = fastener.screw("ISO 10642 M3")
M4_FLAT = fastener.screw("ISO 10642 M4")
M5_FLAT = fastener.screw("ISO 10642 M5")
M6_FLAT = fastener.screw("ISO 10642 M6")
# #6-32 UNC, the US wall plate screw (`aicad.cards.nema_wd6`): ASME B18.6.3's oval countersunk head with its hex
# machine screw nut. #6 (3.505mm) has no ISO 273 row of its own and ASME B18.2.8's inch fits are looser than a wall
# plate's: its holes are the nearest metric size's, ISO 273's M3.5 (fine 3.7, medium 3.9, coarse 4.2mm).
UNC6_32 = replace(fastener.screw("ASME B18.6.3 oval #6-32"), name="6-32",
                  clearances={k: v * mm for k, v in fastener.thread_sizes.clearances("M3.5").items()})
# 1/4-20 and 3/8-16 UNC (the camera tripod screws of ISO 1222, `aicad.cards.iso_1222`): ASME B18.3 socket head cap
# screws with ASME B18.2.2 hex nuts, their holes ASME B18.2.8's
UNC1_4_20 = fastener.screw("ASME B18.3 SHCS 1/4-20")
UNC3_8_16 = fastener.screw("ASME B18.3 SHCS 3/8-16")

# Typical ruthex-style heat-set inserts (hole diameter x depth), as given by the brief. M2.5:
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

# USB Type-C, typical values: the receptacle's opening is 8.94 x 3.26mm (the USB Type-C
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

# Battery contacts (the `cells` card, `aicad.cards.cells`): Keystone Electronics' catalog M65 (Keystone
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

# Wood screws (the `wood_screws` card, `aicad.cards.wood_screws`): ASME B18.6.1, per AFT Fasteners' table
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
