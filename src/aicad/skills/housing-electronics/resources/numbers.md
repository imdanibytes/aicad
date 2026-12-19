# Numbers

Every value is a rule of thumb (typical) for a 0.4mm nozzle and PLA or PETG,
not a standard. "Research §N" is
docs/sources/2026-10-01-construction-conventions.md; "the
guide" is docs/sources/design-guides/fdm-enclosures.md. Fit numbers (screw holes, inserts)
are in the fitting-parts skill.

| rule | value | source |
|---|---|---|
| wall thickness | 2mm or more, uniform, typical | research §6 (Hubs, Hackaday) |
| FDM minimum wall | 1.2mm, three perimeters at 0.4mm, typical | the guide |
| board to inner walls | 0.5mm, typical | research §6 |
| standoff height | 3 to 5mm, more for parts underneath, typical | research §6 |
| standoffs on the board's pattern | within 0.2mm of its holes, typical | research §6 checklist |
| boss round an M3 insert | 8mm: 1.9mm round the 4.2mm printed hole, over the insert's 1.6mm min_wall (the insert wall check), typical | the guide; Ruthex: https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten |
| boss round an M2.5 insert | about 7 to 7.5mm: the same 1.6mm min_wall round its 3.7mm printed hole (3.5mm + [fits] hole), typical | the catalog's M2_5_HEATSET (M3's wall, conservatively) |
| a counterbored Plug's pointed roof | half the overmold's width above its top (USB_C: 6.5mm), typical | the Plug's geometry (`aicad.kits.electronics`) |
| insert hole | the insert's length plus 1mm, blind over a wall-thick floor, typical | the guide |
| socket face to the outside | within about 1mm (`USB_C.max_recess`), or a `min_wall` web (1.2mm) where the wall is thinned, typical | research §6 ("flush with, or just short of"); the guide |
| face to outside, at most | the plug's insertion depth (USB-C about 6.5mm), typical | research §6 checklist |
| connector cutout | the body plus 0.3 to 0.5mm a side for FDM (Hubs says 1mm), typical | research §6 |
| USB-C overmold | about 11 to 13 x 6 to 8mm, typical | research §6 (gsconn) |
| lid lip | 1.6 to 2mm thick, typical | research §6 |
| lid lip to wall | 0.2 to 0.3mm each side, typical | the guide |
| alignment lugs | 5mm wide or more, typical | research §6 |
| vents | 2mm slots on 2mm webs, typical | research §6 |
| overhangs | up to 45deg from vertical without support, typical | the guide |
| a round hole's top in an upright wall | up to about 5mm across prints; larger, point it, typical | the guide |
| bed edge chamfer | 0.4 to 0.5mm against the first layer's flare, typical | the guide |

Sources (research §6):
- https://www.hubs.com/knowledge-base/enclosure-design-3d-printing-step-step-guide/
- https://hackaday.com/2020/11/16/simple-tips-for-better-3d-printed-enclosures/
- https://facfox.com/docs/kb/enclosure-design-guide-for-3d-printing
- https://www.digikey.com/en/maker/projects/tips-and-tricks-heat-set-inserts/20d08299316c4ed6b66c730de4923ced
- https://gsconn.com/right-angle-usb-connector/
