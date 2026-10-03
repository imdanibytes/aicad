# Numbers

Every value is a rule of thumb (typical) for a 0.4mm nozzle and PLA or PETG,
or the catalog's typical value, not a standard: a test coupon on your own
printer settles it. "Research §N" is
docs/superpowers/research/2026-10-01-construction-conventions.md; "the
guide" is the M2c fdm-enclosures guide.

| rule | value | source |
|---|---|---|
| printed hole clearance | 0.2 to 0.3mm over the screw, typical | research §7; the guide |
| a printed 3mm hole | prints about 2.8mm, typical | the guide |
| screw clearance hole | nominal plus 0.25mm, typical (clearance() uses ISO 273 plus [fits] clearance) | research §6 (Hubs) |
| self-tap hole | nominal less 0.25mm, typical | research §6 (Hubs) |
| self-tap boss wall | at least one hole diameter (M2.5: a 5.5 to 6mm boss), typical | research §6, §7 |
| boss round a heat-set insert | about 2mm of wall: an M3 insert (4.5 to 5mm across) takes an 8 to 9mm boss, an M2.5 one about 7 to 7.5mm, typical | the guide; research §6 (Digi-Key) |
| insert hole depth | the insert's length plus about 1mm, typical | the guide |
| floor under an insert's hole | at least a wall's thickness, typical | the guide |
| printed press fit | the bore about 0.1mm under the part, typical (calibrate [fits] press) | the guide |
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
