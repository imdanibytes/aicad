# M2d re-run: scores

*(Saved by the controller from the scorer's returned text, condensed in layout.)*

Scorer: a fresh, strict agent (opus) that modelled none of the twelve and scored no earlier round; practice agents `sonnet`, one per tier. Method: `.superpowers/sdd/m2d-rerun-scorer-brief.md` (the M2 re-run's method, plus every applicable Check item of every skill each build lists; "partially" is no). Each of the twelve was built, tested, rendered (iso, front, at least one section, in `<slug>/out/score/`, gitignored) and measured, one at a time.

`aicad test` passes on every project, including the option files (pipe_flange_slip_on, picture_frame_butt, enclosure_two_screws). No `error` or `deprecated` diagnostic. Three warnings, each with a narrow allow: gridfinity_bin `potential-overhang` on `body`, knob `potential-overhang` on `bore`, picture_frame `load-unsupported` on `top.hanger`.

| # | slug | builds / checks | agent | scorer | misses (class) | key measurement |
|---|---|---|---|---|---|---|
| 1 | wall_hook | yes / 11 of 11 | yes | **yes** | – | loop gap 21mm; holes 4.8mm at z 8 and 50; countersinks 8mm across on the front; 32 × 20 × 60mm, on its side |
| 2 | cable_clip | yes / 13 of 13 | yes | **yes** | – | jaw gap 24.5mm (25mm desk); channel 5.3mm; slot 4.2mm (5mm cable), away from the desk |
| 3 | hex_organizer | yes / 7 of 7 | partially | **no** | labels (outside: text) | 8 hex pockets, 1.8–8.3mm across flats, 16.4–37.4mm deep; 0.6mm entry chamfers |
| 4 | gridfinity_bin | yes / 8 of 8 | partially | **no** | the stacking lip is not the standard's: `designing-for-fdm/standard`, `working-to-a-standard/every-dimension`, `working-to-a-standard/thin-feature` (inside: skill content, and the author's derivation) | 41.5 × 83.5 × 25.4mm; the foot's uprights and the lip's both at x ±18.6: zero clearance |
| 5 | knob | yes / 7 of 7 | yes | **yes** (copied) | – | 40 × 40 × 22mm; D bore 6.25mm, flat 5.7mm, 14mm deep, blind |
| 6 | shelf_bracket | yes / 11 of 11 | yes | **yes** | – | arm 140mm (0.7 of 200); gusset to x 106mm; top slot 14.65mm below the arm's top |
| 7 | pipe_flange | yes / 10 of 10 | partially | **no** | `machining-parts/edges`: the raised face's outer edge sharp (inside: author); `machining-parts/standard`: hub sizes from memory (inside: skill content) | Ø115; PCD 85 (bolts[0] at (−30.052, −30.052)); 4 × 14mm; raised face 68 × 2mm |
| 8 | pillow_block | yes / 13 of 13 | yes (options self-scored no) | **yes** | – | seat 21.985 × 7mm at z 24; shoulder 16mm; slots 10 × 5.5mm across the shaft |
| 9 | picture_frame | yes / 18 of 18 | yes | **yes** | – | glass 127 × 177.8mm; rebate 6 × 6.5mm; 177 × 227.8 × 18mm; screw on the slot's end, distance 0 |
| 10 | sliding_box | yes / 28 of 28 | yes | **yes** | – | lid 0.15mm a face; front top z 69.5 under the groove floor at 69.85; notch 30 × 12 × 3mm |
| 11 | bookshelf | yes / 21 of 21 | yes | **yes** (copied) | – | 800 × 280 × 1200mm; base shelf z 78–100; back y 134–140; cord hole Ø40 at y 104 |
| 12 | enclosure | yes / 13 of 13 | yes | **yes** (adapted from the skill's sensor_box) | – | holes on 76 × 37mm; `distance(pcb.usb, case.outside)` 2.5mm, counterbored; lip 0.3mm |

**Tally: 9 of 12.** Misses outside scope: 1 (hex_organizer, text). Misses inside scope: 2 (gridfinity_bin, pipe_flange). **Criterion 5 is not met:** the count is, the scope condition is not.

## Per part (condensed)

1. **wall_hook, yes.** A 5mm plate with two countersunk M4 holes (one below the arm, one above), a 6mm arm into a lip, on its side, 3mm root fillets, a bed chamfer. The top screw is 28mm above the seat against the "within 15mm" rule, stated and checked (the driver clears the lip). Adapted from designing-an-object's hook, not copied.
2. **cable_clip, yes.** A PETG C clamp on its side, jaws tapering 4 → 2.5mm with root fillets and lead-ins; a 5.3mm channel with a 4.2mm slot. `flex` holds.
3. **hex_organizer, no (outside scope).** Eight hex pockets `fit(key, "clearance")`, stopping 3mm above the bed, a 3mm step per size, chamfered entries. Only the labels (text) are missing.
4. **gridfinity_bin, no (inside scope).** The foot is right (0.8/1.8/2.15, 4.75mm, bottom area 1266.81mm², 42mm pitch, 0.5mm gap). The lip's upright is at the foot's inset (2.15mm), so its top is a 1.45mm flat set in from the wall; the lip's and foot's uprights coincide at x ±18.6, so a bin stacked on top nests line to line, lands on the lip's lower chamfer at z 22.1 and sits 1.1mm high, losing the 7mm pitch. The standard's lip starts at the outer wall's top edge (1.9mm at 45°, 1.8 upright, 0.7 at 45°): about 0.25mm of clearance, a knife-edge top. `thin-feature` was wrongly marked not applicable. Cause: `numbers.md` gives the steps without their place, and, the scorer believed, in reverse order.
5. **knob, yes (copied).** `examples/knob`'s `build()` line for line, sizes, rib count, the flat's press fit and seven checks added; every given size measures exactly.
6. **shelf_bracket, yes.** SLS PA12; leg 6 × 120, arm 6 × 140mm; an 8mm centre gusset meeting the arm at 106mm; three vertical slots and four shelf holes; gusset size compared with `aicad compare`, the bare L argued.
7. **pipe_flange, no (inside scope).** EN 1092-1 DN25 PN16 type 11, one `Revolve`, a weld bevel, D, K, n × d, C and the raised face per `numbers.md`, straddling bolts, a slip-on option compared. Misses: `edges` (the raised face's outer edge is sharp: the seal face's 3002.66mm² is an unchamfered Ø68; the agent claimed `edges` held); `standard` (hub base 52mm, length 28mm, root radius, 3.2mm wall "typical, from memory", from no table: `numbers.md`'s flange table has no hub row).
8. **pillow_block, yes.** 6061, one silhouette `Extrude` along the shaft; seat 21.985mm in M7/N7, stated in a check; 16mm shoulder; notches; a 6.5mm fillet checked against a 10mm cutter; slots across the shaft; edges broken; machined `[fits]`.
9. **picture_frame, yes.** Four mitred oak rails, a continuous rebate cut by an `Opening` tool, splines, glass, print, backing, a keyhole; mitre compared with a butt.
10. **sliding_box, yes.** Rebated plywood corners, a floating bottom in four `wood.groove`s, lid grooves in exactly three walls, the front lowered, six `gap()`s of 0.15mm, a notch. The finger option, refused by the kit, is not a plausible plywood convention anyway.
11. **bookshelf, yes (copied).** `examples/bookshelf`'s `build()` line for line, material, sizes, `base_top`, foot loads and checks changed. Dados for the base and four shelves, the top in end rebates, the back in rebates; cord hole centre 30mm from the back's front face; the 78mm skirt forced by the 100mm base height.
12. **enclosure, yes.** Adapted from housing-electronics' `sensor_box` (a skill example, not `examples/`). fr4 board on its pattern, underside "up", 7mm standoffs with blind inserts, 8mm bosses, a lipped lid (0.3mm `gap()`), four screws, pointed vents above the board, the plug counterbored to the 2.5mm-deep mouth, a two-screw option compared.

## Scorer's rulings

- **Copying:** knob and bookshelf are copied (line for line, params and checks added), scored yes on their results; the enclosure and wall hook are adapted from skill examples.
- **`options` where the task fixes the structure** (a J hook, a C clamp, a knob, a block of holes): no second model required. The pillow block's own "options does not hold" is overruled (plate against bar is the same shape from different stock; a split housing is not plausible for a pressed 608). Overruling this would lower the pillow block to no (inside: author).
- **The picture frame's `allow("load-unsupported", on=top.hanger)`** is accepted: narrow, and true (a round shank on a flat end is a line contact the lint's area test cannot see). Overruling would lower it to no (inside: lint).
- **The pillow block's setups text** is inconsistent (the plate on its edge yet cut from its face), but a two-setup plan exists and nothing undercuts; accepted. Overruling would lower it to no (inside: author).
- **The flange's `edges`:** the raised face's outer edge counted as an outside edge; drilled holes' exit edges not counted (the flange's and the pillow block's alike). This miss alone makes the flange a no, inside scope.
- **The flange's hub sizes** could be read as "catalog tables of standard dimensions" (friction 32, deferred to Later), so outside scope; it does not change the part's class, because `edges` is inside.
- **The Gridfinity verdict rests on the model's own geometry** (the coinciding uprights), not on the scorer's memory of the specification.
- **Not misses:** the knob's pointer 90° from the flat; countersunk screws through the bracket's plain slots in its BOM; the bookshelf's self-referential anchor check (the skill asks for that rule as a check); the hex organizer's "short arm down" with "upright" keys.

## Controller review

All scores upheld. Each inside-scope miss was checked at its source:

- **gridfinity_bin.** gridfinity-rebuilt-openscad's `src/core/standard.scad` defines `STACKING_LIP_LINE` from the inner tip up and out: 0.7mm at 45°, 1.8mm upright, 1.9mm at 45°. `working-to-a-standard`'s `numbers.md` and `decisions.md` gave the same steps "from its top, inward and down", so reversed, and said nothing of where the upright sits. The agent derived the place, wrongly; the cause is ours (skill content, written in M2d Task 9).
- **pipe_flange.** `parts/pipe_flange.py` chamfers the rim, the bore's mouth and the hole mouths only: the raised face's outer edge is sharp, as the scorer measured. The hub: EN 1092-1 type 11 PN16 DN25 is N1 46mm, S 2.6mm, H2 40mm, H3 6mm, R 4mm (wermac.org's PN16 table, agreeing with a second source), against the agent's remembered 52mm, 28mm and 3.2mm. `working-to-a-standard/SKILL.md`'s standards table claimed the hub was in `numbers.md`; it was not.

The three judgement calls that could move a score (the pillow block's options and setups, the frame's allow) each lower the tally if overruled, never raise it. Fixed after the run (commit 562dbc1; the verdict stands as scored): the lip's order and place in `numbers.md` and `decisions.md`; an EN 1092-1 type 11 PN16 hub table (DN15–50) with sources; `machining-parts/edges` names a turned part's rim, raised face and bore mouths.

## Friction (the scorer's, de-duplicated; numbered into `../../../friction-log.md`, 105 on)

`arc_to(center=)`'s default direction; a profile left without `.on()` failing later as a chamfer error; `feature-failed chamfer` naming no edge, one chamfer per statement; no `**`, `sqrt`, `tan` or areas on lengths; no PETG strain allowance and no `[sls]` minimum wall; no text (labels); different-sized holes in a loop need `self.add(...)`; the Gridfinity lip's place and order, a single-foot example only; whether a press allowance applies to a D's flat; a structural option cannot be made by `-o`; a face's centre is its centroid; no EN 1092-1 hub row, no weld-prep feature, no M12; making-joints' frame rebate against `wood.mitre`; no `gap()` to the wall of a cut made in an assembly; `load-unsupported` on a line contact, an assembly cannot `allow` on a child's port; `wood.finger_joint` refuses boards of different heights, no `wood.sliding_lid`; `measure` refuses `.center`/`.diameter` on a feature and a part-pattern instance, `.count` on a feature pattern; the skirt rule "10 to 20mm"; the lid's screw positions need two lists and a turned flag; no in-plane distance; no flush-socket example; nothing measures an unbroken outside edge on a cnc part; no setups example in machining-parts.
