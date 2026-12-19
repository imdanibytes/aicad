# Numbers

Every value is a rule of thumb (typical) for a 0.4mm nozzle and PLA or PETG,
from common printing practice, not a standard: a test print on your own
printer settles it. "Research §N" is
docs/sources/2026-10-01-construction-conventions.md; "the
guide" is docs/sources/design-guides/fdm-enclosures.md, whose rules these replace.

| rule | value | source |
|---|---|---|
| strength across the layers | 30 to 50% of the strength along them (2 to 4 times weaker), typical | research §7 |
| a bend that prints strong | its plane within about 30deg of the bed, typical | research §7 (checklist) |
| overhang without support | up to 45deg from vertical ([fdm] max_overhang), typical | the guide |
| a round top that prints | up to about 5mm across ([fdm] max_round_top), typical | the guide |
| a teardrop's or pointed top's sides | 45deg from vertical, typical | the guide |
| bridge (a flat roof) | up to about 10mm with ordinary settings, longer with good cooling, typical | the guide |
| minimum wall | 1.2mm, three lines of 0.4mm ([fdm] min_wall), typical | the guide |
| a wall a screw, insert or clamp load goes through | 2mm, typical | the guide |
| rib | 0.8 to 1.2mm (2 to 3 lines) and at least min_wall (1.2mm at the default), no thicker than its wall, typical | the guide |
| solid floor under a pocket | 2mm or more, typical | the guide (the desk holder) |
| bed chamfer | 0.4 to 0.5mm round the bed face; bottom edges chamfered, top edges may be filleted, typical | the guide |
| a printed hole | about 0.2mm under its size (a 3mm hole prints about 2.8mm): a hole spec adds [fits] hole (0.2mm), clearance() adds [fits] clearance, typical | the guide |
| M3 nut pocket | 5.8mm across flats (5.5mm ISO 4032 + [fits] nut 0.3mm, BOSL2/NopSCADlib practice), 2.9mm deep (the nut's 2.4mm + 0.5mm), typical | hole.nut_trap; the D1 research (bought_in_parts.md) |
| inside fillet on a load path | 1mm or more, typical | research §7 (checklist) |
| snap beam length | 5 times its root thickness or more, typical (single source) | research §7 |
| snap root fillet | half the beam's thickness or more, typical | research §7 |
| snap strain allowed | PLA about 0.5 to 0.8%, nylon 3 to 4.5%, typical (single source; sources disagree) | research §7 |
| strength from walls | 4 to 6 perimeters before more infill, typical | research §7 |
| gear module for a 0.4mm nozzle | 1.5 to 2mm; 1mm the floor for a well-calibrated printer | https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips |
| gear backlash | 0.1 to 0.2mm per gear, 0.2 to 0.4mm per mesh | https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips |
| gear root fillet | 0.3 to 0.5 times the module | https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips (Sovol) |
| gear top land | at least the nozzle's width, 0.4mm, typical | aicad's rule (one extrusion width) |
| printed thread clearance | 0.2mm a side ([fits] thread); 0.1 to 0.2mm the range; threads_mate's floor allows at most M6 0.20mm, M8 0.25mm, M10 0.30mm | the G2a research (helical_and_threads.md §5, §7: the measured window); BOSL2's $slop; the floor, a quarter of the depth engaged, is aicad's rule (threads_mate), typical |
| smallest printed thread | M5 (M6 and up reliable; at 0.2mm a side M8 and up keep more of the thread engaged) | https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ ; https://jlc3dp.com/help/article/3D-Printing-Design-Guideline |
| helical gear's helix angle | up to 30deg, 45deg as a herringbone, typical | aicad's rule (the G2a research: JLC3DP's 25deg and 20 to 30deg are blog claims) |
| worm lead angle | 3deg or more printed axis-vertical, typical | aicad's rule (G2a) |
| worm module | 1mm or more | https://wormgear.studio/ |
| PETG's allowable, sustained | 11.8MPa along the layers, 5.88MPa across (47MPa x 0.5 / 4); at 50C beside a motor x0.52 | Prusament PETG's datasheet, https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf; the composed allowable and its safety factors are typical (a design choice; aicad help structure) |
| PLA beside a motor | about nothing at 50C (its HDT is 55C): ABS or ASA there | Prusament PLA's HDT, 55C (typical: its 0.45MPa HDT, aicad help materials) |
| a split's half-lap | an overlap 3 x the plate's thickness, screws about 30mm apart | typical: the E1 research's rule (aicad help fdm) |

Sources:
- https://www.printables.com/model/567068-wall-hook-strong-print-orientation
- https://sovol.uk/blogs/news/how-to-stop-3d-prints-breaking-along-layer-lines
- https://3dbite.com/print-orientation-for-strength-parts-that-dont-snap/
- https://www.core77.com/posts/65318/how-to-design-snap-fit-components
- https://www.sovol3d.com/blogs/news/3d-printed-snap-fit-joints-how-to-design-clips-that-work
- https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips
- https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/
- https://jlc3dp.com/help/article/3D-Printing-Design-Guideline
- https://wormgear.studio/
