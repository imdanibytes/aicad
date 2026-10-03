# Assemblies re-run: bookshelf and enclosure (slugs `bookshelf`, `enclosure`)

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout only.)*

# Bookshelf (bookshelf, re-run): woodwork (process none), oak

## Result

- **Builds:** yes. **Checks passing:** 21/21 (`no_interference` of every board against both sides and of the sides; the base shelf's top at 100mm; the skirt under it; the top level with the sides; the openings; a shelf's sag; the wall-anchor rule). **Warnings:** none. **Edit→build cycles:** 2 (no failures).
- **Skills listed:** designing-an-object, making-joints.
- **Matches the conventional design:** yes. Full-height oak sides to the floor; the base shelf and four shelves each in a dado in both sides; the top in a rebate across each side's end; a 6mm plywood back in rebates down the sides' back edges; anti-tip anchors. Short of full convention: no separate plinth (the sides are the 78mm skirt), and the anchors are named only (the catalog has no anchor part).

## Design

- `left`, `right`: oak 22 × 280 × 1200, floor to top; dados for the shelves, rebates for the top and back; `foot` ports `load="up"` (the floor).
- `bottom`: the base shelf in a dado in each side, with the 40mm cord hole; top 100mm, underside 78mm.
- `shelves[0..3]`: four oak shelves in dados. `top`: oak, in end rebates, flush at 1200mm. `back_panel`: 6mm plywood in rebates, from the base shelf's underside to the top.
- Options: dados between full-height sides (chosen); the base in an end rebate (refused by making-joints for a loaded bottom; cannot give a 100mm top without extra pieces); four posts with pins (no back, racks).
- Anti-wobble: the back in rebates and every shelf in dados stop racking; both sides stand on a full 22 × 280mm foot at z = 0; anchored to the wall above 700mm tall.
- Assumed: 22mm boards, equal openings (198mm), 1.5kPa of books for sag. Departures: openings 198mm (from the user's counts and height; paperbacks and A5, said so rather than fail a check); a 78mm skirt (more than the skill's 10–20mm; only adds material under the housing).

## Check items

designing-an-object: all **hold** (loads: the sides' feet "up"; no `load-unsupported`). making-joints: `corner-joint` **holds** (ten `wood.dado`, two `wood.rebate` for the top, two for the back; no `wood.butt`); `plywood-corner` **holds**; `shelf-housed` **holds** (every shelf including the base in dados; `bbox(bookshelf.bottom)` from z 78 against the sides' 0; checked); `back-rebated` **holds**; `depth-limit` **holds** (dados 7.33mm, rebates 11mm in 22mm; no `bad-joinery`); `bottom-groove`, `sliding-lid`, `hinged-lid`, `front-rail` **not applicable**.

## Measurements

`bbox(bookshelf)` 800 × 280 × 1200mm; `bbox(bookshelf.bottom)` z 78–100mm; `shelves[3]` z 958–980mm; top z 1178–1200mm; openings 198mm; back 778 × 6 × 1122mm at y 134–140mm; cord hole 40mm, centre y 104mm, so 30mm from the back's front face at 134mm; feet at z 0, 756mm apart; oak, process none, 34.6kg.

## Friction

`.center` of a cut feature not measurable; the back panel modelled flat and jointed to a datum; the skill's "10 to 20mm" skirt should read "at least 10mm"; no `.count` of a part pattern in `measure`.

## Renders

`docs/superpowers/practice/m2d/rerun/bookshelf/out/` (iso, front, sections xz, xy at 90mm, yz at −385mm).

---

# Electronics enclosure (enclosure, re-run): fdm, PETG

## Result

- **Builds:** yes. **Checks passing:** 13/13 (`no_interference` board/case, lid/case, lid/board, lid/plug; `gap()` of the lid's lip to the wall, of the board's USB end to the inner wall, of the socket face to the outside; the counterbore's reach; boss clearance to the board; `min_wall` on case and lid; inserts blind; boss size). A two-screw option (`parts/enclosure_two_screws.py`) also builds 13/13. **Warnings:** none (no `opening-too-small`, `thin-wall`, `potential-overhang`, `load-unstated`).
- **Edit→build cycles:** 7 (an `int` param refused; a length × length in a check; the two-screw lid overlapped because the joint turns the lid over; the rim port's centre moved with the bosses, so the rim became a datum on the case's axis).
- **Skills listed:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics.
- **Matches the conventional design:** yes. A tub with standoffs on the board's hole pattern and heat-set inserts, corner bosses to the rim, a lipped lid screwed on, pointed vents, the flush USB-C socket brought out by a counterbored Plug. Short: the screw heads stand proud of the 2mm lid, as the skill allows.

## Design

- `pcb` (`SensorBoard`, fr4, process none, bought in): 84 × 45 × 1.6mm, four 3.2mm holes on 76 × 37mm, a 14mm components envelope, a USB-C socket mid short edge, flush; jointed by its hole pattern; underside `load="up"`; `usb` port with `USB_C`.
- `case` (fdm, PETG, open side up): 91.5 × 63 × 25.6mm, 2mm walls; four 7mm standoffs with M3 heat-set inserts; four 8mm corner bosses to the rim with inserts; nine pointed 2mm vent slots on 2mm webs in each long wall; the opening cut by the plug.
- `lid` (fdm, PETG, face down): a 2mm plate, a lip 0.3mm inside the wall notched round the bosses, four 3.5mm screw holes; seated on the rim plane.
- `plug` (`Plug`, USB_C, `counterbore=USB_C.tip_length`) jointed to `pcb.usb`; `Cut(case, by=plug)`.
- Options: socket — a counterbored Plug (chosen), a 1.2mm web (would leave the mouth 1.2mm behind), a socket-sized hole (the cable stops on the wall); lid — A, four corner screws (chosen: the lid cannot lift at the cable end), B, two screws at the far end. `aicad compare` of A and B: 91.5 × 63 × 27.6mm, 124.7g against 95.5 × 55 × 27.6mm, 119.7g, both 13/13, no lints.
- Departures: the mouth is 2.5mm in (the socket is flush with the board), reached by the counterbore; the case is 63mm wide to fit bosses beside the board at the USB end.

## Check items

- designing-an-object: all **hold** (options compared with `aicad compare`; `pcb.underside` "up"; the lid a closure; no `load-unstated`).
- designing-for-fdm: `orientation`, `bed-face`, `overhangs`, `round-tops` (pointed vents and roof; round holes vertical and under 5mm), `walls`, `bed-chamfer` (0.5mm on case and lid) **hold**; `layers`, `bridges`, `hollow`, `corners`, `flex`, `standard` **not applicable**.
- fitting-parts: `from-mating-part`, `plug-envelope` (opening 2 × 13 × 13.6mm), `reach`, `insert-boss` (8mm round a 4mm hole, 6.7mm deep, blind), `sliding-fit` (lip 0.3mm by `gap()`; board's USB end 0.5mm) **hold**; `bearing-seat`, `press-stated` **not applicable**.
- housing-electronics: `board-part`, `standoffs` (on the pattern, blind inserts, load stated; 7mm tall for the 5.7mm insert over a 2mm floor), `connectors-declared`, `connector-flush` (counterbore to the mouth; `distance(pcb.usb, case.outside)` = 2.5mm; `gap()` passes), `board-clearance`, `lid` (lip 0.3mm; four M3 into inserts; components clear by 1mm; plug clear by 0.32mm), `vents` (z 13–22mm, above the board's top at 10.6mm), `walls` **hold**.

## Measurements

`bbox(enclosure.pcb.board)` 84 × 45 × 1.6mm; holes on 76 × 37mm; components z 10.6–24.6mm; socket centred on the short edge and flush with it; opening 13 × 13.6mm through the wall; lid clear of the plug by 0.32mm; inserts at (±43.25, ±29); case 91.5 × 63 × 25.6mm (27.6mm with the lid), 124.7g.

## Friction

`int`/`bool` params refused (a structural option needs a second file); a joint on a rim face uses its centre of area, which moves with the bosses; the lid's screw positions need two lists and a turned flag (u runs opposite ways on the plate and the lip); no in-plane distance for boss-to-board-edge clearance; `.center` of a pattern instance works on `Holes` but not on `board_inserts[0]`; no flush-socket example in housing-electronics.

## Renders

`docs/superpowers/practice/m2d/rerun/enclosure/out/` (iso, front, sections through the socket and at z = 12mm and y = 27mm, and `compare/compare.png`).
