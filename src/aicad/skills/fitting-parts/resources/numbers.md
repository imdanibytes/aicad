# Numbers

Every value is a rule of thumb (typical) for a 0.4mm nozzle and PLA or PETG,
or the catalog's typical value, not a standard: a test coupon on your own
printer settles it. "Research §N" is
docs/sources/2026-10-01-construction-conventions.md; "the
guide" is docs/sources/design-guides/fdm-enclosures.md.

| rule | value | source |
|---|---|---|
| printed hole clearance | 0.2 to 0.3mm over the screw, typical | research §7; the guide |
| a printed 3mm hole | prints about 2.8mm, typical | the guide |
| screw clearance hole | ISO 273 normal (M3 3.4mm), from the standard; printed, plus [fits] hole (0.2mm) | hole.clearance; https://optimas.com/technical-resources/tapping-sizes/; https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong |
| thread-forming pilot | 0.8·d (M3 2.4mm), as printed | EJOT DELTA PT: https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf |
| machine-screw pilot | the tap drill + 0.1mm (M3 2.6mm), typical | https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352 |
| pilot boss wall | at least 0.5·d round the pilot (a boss about 2·d) | EJOT (above) |
| boss round a heat-set insert | at least the insert's min_wall round its printed hole (the insert wall check): an M3's 4.2mm hole takes an 8mm boss (1.9mm), an M2.5's 3.7mm about 7 to 7.5mm, typical | the guide; research §6 (Digi-Key) |
| an insert's least wall (hole.insert's insert wall check) | M3 1.6mm, M4 2.1mm (M2.5 takes M3's, conservatively) | Ruthex: https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten |
| insert hole depth | the insert's length plus about 1mm, typical | the guide |
| floor under an insert's hole | at least a wall's thickness, typical | the guide |
| printed press fit | the bore 0.1mm over the pin in CAD (0.05mm a side): the print shrinks onto it; hole.bore(..., fit="press") | https://qidi3d.com/blogs/print-lab/design-print-replacement-knobs |
| machined seat, outer ring pressed in | about M7/N7: 0 to −28µm at 18 to 30mm (a 608: 21.972 to 22.000mm), typical; [fits] press −0.015mm | ISO 286-2 (typical); the machining-parts skill's numbers |
| machined seat the ring slides into | H7: +0 to +21µm at 18 to 30mm, +0 to +25µm at 30 to 50mm (IT7) | research §10 (SKF, NSK); ISO 286-1 (from the standard) |
| bearing seat's inside corner | smaller than the bearing's chamfer r (a 608: about 0.3mm), typical | research §10 (engineersedge) |
| 608 bearing | 8mm bore, 22mm outside, 7mm wide (a standard size) | the catalog's BEARING_608; research §10 |
| 608 inner ring's outside | about 12.1mm, typical (see the maker's table) | research §10 (SKF abutment tables) |
| USB-C receptacle opening | 8.94 x 3.26mm, typical | the catalog's USB_C (the USB Type-C specification) |
| USB-C plug tip | about 8.25 x 2.40mm, inserted about 6.65mm, typical | the catalog's USB_C |
| USB-C overmold | about 11 to 13 x 6 to 8mm, typical | research §6 (gsconn) |
| connector cutout for FDM | the body plus 0.3 to 0.5mm a side (Hubs says 1mm), typical | research §6 |
| socket face to the outside | within about 1mm (`USB_C.max_recess`), or a `min_wall` web (1.2mm) where the wall is thinned, typical | research §6 ("flush with, or just short of"); the guide |
| lid lip to wall | 0.2 to 0.3mm each side, typical | the guide |
| board to inner wall | 0.5mm, typical | research §6 |
| snap beam | length 5 times its root thickness or more; root fillet half its thickness or more, typical | research §7 (single source) |

Sources:
- https://www.hubs.com/knowledge-base/enclosure-design-3d-printing-step-step-guide/
- https://www.digikey.com/en/maker/projects/tips-and-tricks-heat-set-inserts/20d08299316c4ed6b66c730de4923ced
- https://gsconn.com/right-angle-usb-connector/
- https://www.engineersedge.com/bearing/bearing_shaft_and_housing_16016.htm
- https://www.skf.com/us/products/super-precision-bearings/axial-radial-crb/design-considerations
- https://tflbearing.com/blog/bearing-fits-shaft-housing-tolerances-guide.html
