# Numbers

Each value is a typical rule of thumb from service-bureau and machinist
guides, not a standard, unless a standard is named. "Research §N" is
docs/superpowers/research/2026-10-01-construction-conventions.md.

| rule | value | source |
|---|---|---|
| inside corner radius | about 1.3 times the cutter's radius, typical | research §11 (Hubs; uneedpm) |
| inside corner radius against depth | at least a third of the cavity's depth, and 1mm or more, typical | research §11 |
| pocket depth | 4 times its narrowest width or less (over 6 times is deep), typical | research §11 (Hubs) |
| wall | 0.8mm or more in metal, 1.5mm or more in plastic, typical | research §11 (Hubs) |
| drilled hole depth | 4 times its diameter recommended, 10 times typical, 40 times feasible | research §11 (Hubs) |
| smallest hole or feature | about 2.5mm, typical | research §11 (Hubs) |
| thread engagement | about 1.5 to 2 times the diameter in aluminium, 1 to 1.5 times in steel; past that it adds little, typical | common machining practice (typical); research §11 (Hubs: 1.5 times at least) |
| tap drill (ISO coarse) | the diameter less the pitch: M3 2.5mm, M4 3.3mm, M5 4.2mm, M6 5.0mm, M8 6.8mm, typical | ISO 261 pitches (M3 0.5mm, M4 0.7mm, M5 0.8mm, M6 1mm, M8 1.25mm); research §11 |
| tapped hole entry | a 90deg chamfer a little over the thread's diameter (M4: 0.5mm), typical | common machining practice (typical) |
| standard drill sizes | ISO 273 clearances (medium: M3 3.4mm, M4 4.5mm, M5 5.5mm, M6 6.6mm), the tap drills above, otherwise whole or half millimetres, typical | ISO 273; research §11 |
| default tolerance | ±0.1mm; ±0.02mm feasible but costly, typical | research §11 (Hubs) |
| IT7 band | 21µm for 18 to 30mm, 25µm only for 30 to 50mm (H7 at 22mm: +0 to +21µm) | ISO 286-1 (from the standard) |
| pressed outer ring in aluminium | about M7/N7: M7 0 to −21µm, N7 −7 to −28µm at 18 to 30mm, typical | ISO 286-2; research §10 ("tighter fits") |
| slide-in bearing seat, dowel hole | H7 (at 22mm: 22.000 to 22.021mm), typical | research §10 (SKF, NSK) |
| 608 outer ring | 22mm, 0 to −9µm (normal tolerance class, D over 18 to 30mm), typical | ISO 492 (the maker's table) |
| [fits] for cnc | press −0.015mm (inside M7 and N7, 18 to 50mm), close +0.01mm (inside H7), typical | from the bands above (typical) |
| edge break | a 0.2 to 0.5mm chamfer or round, typical | common machine-shop practice (typical) |
| counterbore for ISO 4762 | DIN 974-1: M3 6mm, M4 8mm, M5 10mm, M6 11mm across (from the standard), the head's height + 0.2mm deep: hole.clearance(M5, seat="counterbore") | DIN 974-1 as DIN 373 counterbores cut it (RUKO): https://ruko.de/de/produkte/senker/flachsenker-din373-hss-zylinderschaft-guetegrad-fein-dgl |
| material under a counterbore | about 3mm or more, typical | common practice (typical) |
| alignment slot | at least 1.5 times as long as it is wide, along the way it adjusts (a pillow block: across the shaft), typical | research §10 |
| clamping margin on plate stock | about 5mm a side, or tabs, typical | common machining practice (typical) |
| setups | 3 tool directions at most, typical | research §11 (checklist) |
| shaft hub (steel) | 2 to 2.4 times the bore across, 0.6 to 1.2 times it long, typical (single source) | research §9 (mitcalc) |
| engraved text | 20 points or more, typical | research §11 (Hubs) |
| stock plate thickness | 6, 8, 10, 12, 15 and 20mm are common, typical (check your supplier) | supplier ranges (typical) |

Sources:
- https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/
- https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-design-tips/
- https://www.uneedpm.com/cnc-internal-corner-radius-rules-sizes-and-design-tips/
- https://lkprototype.com/cnc-internal-corner-radius-design-guide/
- https://www.mitcalc.com/doc/shaftconf/help/en/shaftconf.htm
- https://www.skf.com/us/products/super-precision-bearings/axial-radial-crb/design-considerations
