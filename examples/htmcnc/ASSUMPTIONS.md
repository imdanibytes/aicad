# HTMCNC (all-aluminium): the reconstruction's assumptions

This file fixes every unknown before the model exists (R3 plan, Decision 4). It is committed alone. Once the
example's first `tip_ok` has run, it is never edited. A mistake found later goes below the last line as a note.

**Sources.** The research is `docs/superpowers/research/research_notes/Router stiffness R3/htmcnc_geometry.md`
(here "the research"), which quotes the author's articles:
- **ALU:** the aluminium upgrade, https://howtomechatronics.com/cnc/upgrading-my-diy-cnc-machine-from-3d-printed-to-all-aluminum-parts
- **BUILD:** the printed build, https://howtomechatronics.com/cnc/diy-3d-printed-cnc-machine-can-cut-metal-complete-build-htmcnc/
- **PLATES:** the plate stock list, https://ht-mechatronics.com/products/aluminum-plates-and-bars-kit-for-htmcnc-aluminum-diy-cnc-router
- **KIT:** the build kit, https://ht-mechatronics.com/products/diy-cnc-build-kit-for-htmcnc-3d-printed-and-aluminum-cnc-router

ALU and BUILD were re-read on 2026-10-23 with plain HTTP. Neither gives any assembly geometry: BUILD's assembly
section is a video, and the Onshape model and the Cults3D files can't be reached (the research's Gaps).

**The rules.** Each value is labelled with the rule that fixed it:
- **[research]:** the research's reading of a published fact or of the BOM.
- **[convention]:** a stated choice. It is made to fit the BOM's lengths, the 450 × 350 × 110mm work area and the
  plate stock together, and it is checked against them here. Nothing published decides it.
- **[practice]:** a sourced median of hobby practice. The URL is given with the value.

**Coordinates.** Units are mm. The bench top is z = 0, and z points up. X runs along the gantry beams, with +X to the
right. Y runs along the Y beams, with +Y toward the back. The gantry's front face is toward −Y, and the router
hangs in front of the gantry.

## 1. Parts and stock

| What | Value | Rule |
|---|---|---|
| Extrusions | The BOM's 2040 and 2080 are Misumi HFS5-2040 and HFS5-2080 (slot 6). These are the catalogue's traced outlines and published sections. | [convention]: the BOM names a 20-series profile and no maker. HFS5 is the 20 series in `aicad.parts`. |
| Rails and blocks | HGR15 rails carry HGH15CA blocks in the Z0 preload class. | [research]: HGH15CA comes from KIT and the square hole pattern in the ALU comment. Z0 is the class `Carriage.stiffness` uses on an unmachined face, and an extrusion's face is unmachined. Unbranded blocks sold without a preload code are taken as Z0. |
| Ball screws | SFU1605 throughout, on the catalogue's DIN 69051 form-B nut (`NUT_1605`). The lengths are the BOM's: Y 2 × 500, X 600, Z 300. | [research] |
| Screw supports | BK12 (fixed) and BF12 (floating) on every screw. See §6. | [convention], with the reason in §6 |
| Motors | Four NEMA 23s, read as the catalogue's StepperOnline 23HS30-2804S (76mm, 2.8A). There are two on Y. | [research]: KIT says "NEMA 23 Stepper motors 3A 76mm", and that is the catalogue's nearest model. Its 6.35mm shaft is not the author's 8mm; the shaft only sets the coupler, not any stiffness. |
| Brackets | The BOM's "Corner Bracket 28x20x28mm" is `BRACKET_2028`, added in R3 Task 9 step 2. Its "20x20x20mm" bracket is Misumi HBLFSN5. | [research]: the BOM names both brackets. |
| Plate stock | PLATES lists five pieces, all 6061: 300 × 300 × 12, 150 × 300 × 12, 250 × 250 × 10, 300 × 130 × 15, and two bars of 25 × 50 × 200. | [research] |
| X plate | It is the whole 300 × 130 × 15 piece. | [research]: it is the only 15mm stock, and ALU says the X plate is 15mm. |
| Z plate | It is cut from the 300 × 300 × 12 sheet. See §4. | [convention]: the research reads the 12mm sheets as the carriage plates and the Z plate. |
| Y carriage plates | The 150 × 300 × 12 sheet is cut in half into two plates of 150 × 150 × 12. | [convention], same reading |
| Router mount | It is the two 25 × 50 × 200 bars. See §5. | [convention], as the plan states it |
| Brackets, adapters and motor plates | The 250 × 250 × 10 sheet makes the motor plates, the X and Y nut brackets and the X and Y supports' adapter blocks (§2, §3). Of these, the nut brackets and the adapter blocks sit on measured load paths. The Z supports sit in pockets in the X plate (§4) and need no brackets. | [convention] |
| Router | The catalogue's `MAKITA_RT0701C` (a 65mm clamp, 1.8kg) is fitted with a 6mm collet, `ROUTER_6MM`, added in Task 9 step 2. | [research]: ALU says "Makita" router and BUILD says "trimmer router". The 6mm collet is for the "6mm shaft" in BUILD, and the RT0700C takes 6mm collets: https://makita.com.hk/en/products/detail/220 |
| Spoilboard | None. The bed is the top of the base cross members, at S = z 40. | [research]: no spoilboard is listed. |

## 2. Base and Y axis

- **Y beams.** The 2 × 2080 × 600 stand on edge, 80 tall and 20 wide, at x ±300 to ±320, y −300 to +300 and z 0 to 80. [convention]
  - On edge, each beam's 80mm inner face takes its Y screw's BK12 and BF12: the supports' 60mm width B fits that face, and would not fit a flat 2080's 20mm side.
  - That puts the two Y rails 620 apart, inside the 700mm gantry beams.
- **Base cross members.** The 3 × 2040 × 600 stand on edge, 40 tall and 20 deep, butted between the Y beams' inner faces. Their centres are at y −290, 0 and +290, and they span z 0 to 40. [convention]
  - The end members sit flush with the Y beams' ends, clear of the supports.
  - The middle member lies under the parked gantry.
  - Their tops make the bed at S = 40, which leaves the 110mm work height under the gantry (§3).
- **Base joints.** The joints are corner brackets only. [convention]
  - Each end member's butt takes 2 × HBLFSN5 on its inboard corner, one per 20mm module, so the four butts take 8.
  - Each middle-member butt takes 1 × HBLFSN5, for 2 more.
  - That uses all 10 of the BOM's 20 × 20 × 20 brackets.
- **The bench.** The bench is rigid. The Y beams' bottom faces are held, and the cross members sit on the bench without being held. [convention]: the research ranks the base and bench under ±5%.
- **Y rails.** One HGR15 × 600 runs along each Y beam's 20mm top face, centred at x ±310, from z 80 up. M4 screws go into T-nuts at the rail's 60mm pitch. [research]: 4 × 600 rails, two of them on Y.
- **Y blocks.** There are 2 × HGH15CA per Y rail, 80 apart on centres (y ±40 about the plate's middle). [practice] and [convention]
  - Rail sets sold with two blocks a rail are the hobby norm, for example "HGR15 ... with 4 HGH15CA ... Blocks" for a pair of rails: https://www.fruugo.us/linear-guide-rail-hgr15-hgr20-with-4-hgh15ca-hgh20ca-blocks-for-cnc-router-engraving-and-grinding/p-389187211-834367940
  - aicad's own router uses 12 blocks on 6 rails.
  - The 80mm pitch is the 150mm plate's length less one block (61.4mm), less 8mm of margin.
- **Y carriage plates.** Each is 150 × 150 × 12, at z 108 to 120 (the block top is HGH15CA's H = 28 over the rail's base). It spans x ±245 to ±395, centred over its rail and the gantry side. It is screwed to each block with 4 × M4. [convention]
- **Y screws.** There are two, one per side. [convention], within the research's reading of the BOM's dual Y screws
  - Each screw's BK12 sits at the back (+Y, the motor end) and its BF12 at the front.
  - Each support stands on an adapter block of 10mm 6061 from the 250 × 250 × 10 sheet: 60 across (z 20 to 80) × 50 along Y. The block is tapped for the support's M6 and screwed to the Y beam's outer face by 4 × M5 into HNTT5-5 T-nuts in the face's slots at z 30 and 70, 19mm either side of the support's centre along Y. (A BK12's or BF12's 46mm hole pitch fits no pair of 20-series slots.)
  - The screws are outboard of the beams: on an inboard axis at z 50 the nut (its Ø48 flange and Ø28 body) could not pass the cross members, whose tops are at z 40.
  - The BK12's housing is centred at y +255. The BF12's is at y −207.5, where the 500mm screw's journals put it (the catalogue SFU1605's housing centres are its length less 37.5 apart).
  - Each screw axis is 35 outboard of its beam (the block's 10 plus the support's 25), at x ±355, and at the face's middle, z 50.
  - The nut is bolted to a 10mm 6061 L bracket that hangs from the carriage plate's outboard underside, x ±330 to ±380, its web at y −5 to 5.

## 3. Gantry

- **Gantry sides: the "truss" of short 2040s and brackets.** Each side is an inverted T in the Y–Z plane. [convention]
  - **The foot** is the 100mm 2040, lying flat (40 wide in X, 20 tall) along Y on the carriage plate: x ±330 to ±370, y −50 to +50, z 120 to 140. It is screwed to the plate by 4 × M5 into T-nuts in its bottom slots.
  - The foot's top slots are at x ±340 and ±360. The upright stands over its outer half, so each bracket's leg on the foot meets the slot at ±360, under the upright's own front and back slots.
  - **The upright** is the 200mm 2040, standing on the foot's middle (20 in X, 40 deep in Y): x ±350 to ±370, y −20 to +20, z 140 to 340.
  - **The joint** between them is 2 × `BRACKET_2028`, one on the upright's front face and one on its back.
  - Why this reading: the research says the sides are "a truss of extrusions and brackets, not just solid plates", and the BOM's 2 × 200 and 2 × 100 2040s are its only short members. A 90° corner bracket can't join a 45° brace, so the 100s are read as feet, not diagonals.
- **Gantry beams.** The 2 × 2040 × 700 lie flat (40 deep in Y, 20 tall), butted between the uprights' inner faces at x ±350 and flush with the uprights' front and back faces (y −20 to +20). [convention]
  - The top beam spans z 320 to 340, flush with the uprights' tops.
  - The lower beam spans z 150 to 170. Its underside is 110 over the bed, the work height.
  - Why flat: an HGR15 rail fits a 20mm face, and lying flat puts the beams' strong axis across Y.
  - The two beams are stacked one above the other, after the research's reading of "the lower rail of the gantry".
- **Beam ends.** Each beam end takes 2 × `BRACKET_2028`, one per 20mm module, each onto the upright's inner face: the top beam's on its bottom face and the lower beam's on its top face. No end-tap screws are used. [convention]: ALU credits "those big corner brackets".
  - A bracket on the top beam's top face would stand above the upright's top (z 340), and one under the lower beam would reach below the upright's foot (z 140). So 8 brackets join the beams, and with the feet's 4 the model uses 12 of the BOM's 20.
- **X rails.** One HGR15 × 600 sits on each beam's 20mm front face (y −20), centred on x = 0, at z 330 (top) and z 160 (lower). The rails are 170 apart. [convention]
  - 170 comes from where the beams sit (above). The X plate's 300mm height covers both rails with 75mm below the lower rail and 55mm above the top one.
- **X blocks.** There are 2 × HGH15CA per X rail, 65 apart on centres (x ±32.5 about the plate's middle). [practice] as for Y, and [convention] for the pitch
  - 65 is the most the 130mm plate allows: two blocks of 61.4mm with a 3.6mm gap between them.
  - At the 450mm travel the blocks reach ±288, inside the 600mm rails.
- **X plate.** It is 130 wide (X) × 300 tall (Z) × 15, a plain rectangle (the whole stock). It spans z 85 to 385, its back face at y −48 and its front face at y −63. It is screwed to each block with 4 × M4. [research] for the stock, [convention] for the outline
  - Why 130 is its width: the 600mm X rails less the 450mm X travel leaves 150, which a 300mm width can't fit.
- **X screw.** The axis is at y 0 (the beams' mid-depth) and z 205, in the 150mm gap between the beams. [convention]
  - The BK12 is at +X (the motor end) and the BF12 at −X. Each stands on an adapter block of 10mm 6061, 60 across (Y) × 50 along X. The block is tapped for the support's M6 and screwed by 4 × M5 into T-nuts in the lower beam's top slots (y ±10), 19mm either side of the support's centre.
  - The BK12's block sits just inside the beam's end brackets (x 272 to 322), the BK12 centred at x +297. The BF12 is centred at x −265.5, where the 600mm screw's journals put it, its block at −290.5 to −240.5.
  - The block's 10mm and the BK12's 25mm centre height over z 170 give the axis at z 205.
  - The nut is bolted to a 10mm 6061 bracket on the X plate's back. The bracket reaches back between the beams.

## 4. Z axis

- **Z rails.** The 2 × HGR15 × 300 are fixed to the X plate's front face over its full height (z 85 to 385), at x ±45. They are 90 apart. [convention]
  - Each rail's second hole (z 175) takes no screw: the lower X blocks' outer screws (x ±45.5, z 173) are counterbored under it.
  - The 300mm rails on the 300mm X plate fix the rails to the X plate, with the blocks on the Z plate.
  - 90 is the spacing that keeps a BK12 (60 wide) clear between the rails and the Z plate's blocks (x ±28 to ±62) inside its 150mm width.
- **Z plate.** It is 150 wide (X) × 145 tall (Z) × 12, a plain rectangle from the 300 × 300 × 12 sheet. Its back face is at y −91 (the X plate's front face plus 28) and its front face at y −103. [convention]
  - Why 145: the 300mm rail holds the BF12 (20 long), the travel, the plate and the BK12 (25 long), first reckoned as 20 + 110 + 145 + 25 = 300. The travel is now 80 (below).
  - Why 12mm: the research reads the 12mm sheets as the carriage and Z plates, and the 10mm sheet as brackets.
- **Z blocks.** There are 2 × HGH15CA per Z rail, flush with the Z plate's top and bottom ends, so 83.6 apart on centres (145 − 61.4). Each is screwed to the plate with 4 × M4. [practice] as for Y, and [convention] for the pitch
- **Z travel.** The travel is 80, not the work area's 110 [research]: the Z plate's bottom runs from z 130 to 210. [convention]
  - The 300mm screw's journals put the BF12 at z 100 to 120 under the BK12 at 360 to 385, and the nut's flange hangs 10 under the plate. So the plate's bottom stops at 130, and its top at the BK12's collar (z 355).
- **Z screw.** The axis is at x 0 and y −83.5, in the 28mm gap between the X plate and the Z plate, 5.5 nearer the Z plate than its middle. [convention]
  - The BK12 is at the top (z 360 to 385) and the BF12 at the bottom (z 100 to 120). Each stands in a 4.5mm pocket in the X plate's front, its base at y −58.5 on the pocket's floor (10.5 thick), tapped for its M6. Each pocket is 3mm larger than the support's base all round, with r 3 corners. The BK12's pocket opens through the plate's top edge.
  - The nut's flange sits under the Z plate's bottom edge, its flats (40) across Y, from y −63.5 to −103.5. Its body runs up a Ø28 bore in a 6061 boss on the Z plate's back (x ±26, y −64 to −91, 40 tall from the bottom edge). The bore cuts into the plate's back to y −97.5.
  - In the build the boss is a block bolted to the plate. The model makes it one piece with the plate, its bolts rigid.
  - **Found later (parts-overlap, 2026-10-25), kept as fixed.** At y −83.5 the SFU1605's Ø16 shaft reaches y −91.5: 0.5mm into the Z plate's back face (y −91) for the length above the nut's bore, and 3mm through the boss's top over the 37mm bore (799mm³ at the parked pose). These assumptions were fixed before `tip_ok` first ran, so the model keeps them; the overlap stays an unallowed warning (`tests/test_r3_htmcnc.py` pins it). In the build the plate's back would be relieved, or the axis moved 0.5mm toward the X plate, which brings the nut's flats onto it.
  - Why −83.5: on the gap's middle (−77) the nut's Ø28 body would fill the whole 28mm gap, leaving no wall for a holder.

## 5. Router mount and router

- **Mount.** There are two clamps, and each is a pair of jaws. [convention]
  - **The jaws:** each 25 × 50 × 200 bar is cut in half, giving four jaws of 100 (X) × 50 (Z) × 25 (Y).
  - **The bore:** each jaw has a Ø65 arc 20 deep. That leaves 25mm between a clamp's back and front jaws, a chord of 60 on the body and 20mm of jaw past the arc on each side for screws.
  - **The back jaws** are screwed to the Z plate's front face by 4 × M6 each, from the front (counterbored), at x ±38 and 12.5 and 37.5 above the jaw's bottom, into taps through the plate. From behind, at x ±15, they would come up under the Z nut's boss.
  - **The front jaws** are each held to their back jaw by 1 × M6 × 65 a side, at x ±44 and 25 up, between the back jaw's own screws. They cross the 25mm between the jaws.
  - **The lower clamp's** bottom is flush with the Z plate's bottom (0 to 50 above it). **The upper clamp** sits 80 to 130 above it.
  - The router's band (the clamp port) is jointed to the lower back jaw's arc, a rigid seat. The other three jaws touch the body.
  - **The router axis** is 37.5 in front of the Z plate's front face, at y −140.5 (5mm of back jaw behind the arc, plus the 32.5 radius).
  - Why this reading: the plan states the mount is made from the bars and clamps the 65mm body. A bar is 50 wide, less than 65, so no single bar can ring the body, and two jaws with a gap between them are the shape the bars allow.
- **Router body.** The 65mm cylinder rises from the clamp band's lower edge, which is level with the Z plate's bottom. It is 150 long, the catalogue's `BODY_ASSUMED` "typical". [convention]
- **Nose.** The nose runs 40mm from the band's lower edge to the collet nut's face. [convention]
  - No maker publishes it. 40 is the catalogue's assumed collet nut (Ø25 × 20, `NOSE_ASSUMED`) plus 20 of spindle neck.
  - The router's own compliance (its bearings and collet) is not modelled: the nose's `stiffness=` is left out. This is the research's ranked item 2.
- **The pin.** A 6mm steel pin (E 200GPa) stands 25mm out of the collet nut's face, with 20mm in the collet (Bosch's least insertion, the catalogue's `BOSCH_INSERT`). It is a plain rod: its equivalent diameter is 6, not 0.8 × 6. [research] for the 6mm shaft in BUILD (ALU names none; the research assumes 6mm for both builds). The 25 is the plan's choice from the research's 20 to 30.

## 6. Screw supports: BK12/BF12, not custom 7001 housings

All four screws are on a BK12 (fixed, at the motor) and a BF12 (floating). This is the catalogue's THK data: the
BK12's 7001 DF P5 pair and its rigidity, and the BF12's 6000ZZ. [convention]

The reasons:
1. KIT ships "BK12, BF12 blocks and Lucknuts".
2. The bearings are the same either way. The ALU BOM's "7001 P5-DB A-Pair", "M12x1mm Locknut" and "6000-2RS" are exactly what a BK12 and a BF12 hold: a 7001 P5 pair on an M12 × 1 locknut, and a 6000.
3. Only the housing would differ, and the aluminium build's housing is unpublished. Modelling one would mean inventing its geometry, and the bars it might come from are the router mount here (§5).
4. The pair's mounting doesn't change its axial stiffness. A DB pair (back-to-back) only stiffens the moment, which aicad's support model doesn't carry.

## 7. The parked pose

- **Every axis is at mid-travel.** [convention], as the plan states it
  - X: the X plate is centred on x = 0, the gantry's middle.
  - Y: the carriage plates are centred on the Y rails' middle, y = 0.
  - Z: the Z plate's bottom is at z 170, midway between 130 and 210.
- **The tip.** The band is at z 170, the nut face at z 130 and the pin's end (the tip) at **(0, −140.5, 105)**.
  - That is 225 below the top X rail and 55 below the lower one.
  - At Z's lowest, the tip stops at z 65, 25 above the bed. (A cutter longer than the pin reaches it.)

## 8. The measured cases and how each is read

- **The dial.** The dial reads at the pin's end, along the push, at 0.01mm resolution (the readings' last digit). The force is applied where each case says. All pushes are static, the frame is linear and there is no gravity. [convention]
- **The tip cases (`tip_ok`).** The push is at the pin's end. [research] for the figures
  - X: 50N along +X, measured 0.10mm (0.14 at 70N).
  - Y: 50N along +Y, measured 0.10mm ("the same as the X-axis").
  - Z: 70N along the tool axis, measured 0.17mm.
- **Which way "Z" pushes.** The research leaves two readings open. This model reads Z as vertical (along Z). [convention]
  - ALU reports Z separately from Y, and Y "was the same as the X-axis".
  - The Z figure (0.17mm at 70N) differs from Y's 0.14 at the same force, so a horizontal reading would give one axis two results.
  - The other reading (the same pushes along +Y) is solved once and printed beside it, never asserted.
- **The load-point series.** Every push is 70N. X's force is stated, and Y's and Z's are inferred from "similar … as well". The dial reads at the tip, along the push. [research] for the values, [convention] for the points
  - **X: "gantry top corner", 0.06mm.** Along +X on the −X upright's outer face at its top end, (−370, 0, 340).
  - **X: "at the X-plate", 0.06mm.** Along +X on the X plate's −X edge at its mid-height, (−65, −55.5, 235).
  - **Y: "middle of the router or the gantry", 0.03mm.** Along +Y on the router body's front at its mid-height (the band + 75), (0, −173, 245).
    - The "or the gantry" is read as the same height between the rails, at mid-span: one point, as the author reports one figure.
    - This reading also explains the research's oddity, that a push "nearer the tip" gave less. The body's middle (z 245) lies between the X rails (160 and 330), where the push splits between the beams. A push at the lower rail loads one beam and turns the X plate.
  - **Y: "lower rail of the gantry", 0.05mm.** Along +Y on the lower X rail's top face beside the X plate, clear of its blocks, at (−80, −35, 160).
  - **Z: "top of the router", 0.13mm.** Along −Z on the router body's top end, on its axis, at (0, −140.5, 320).
  - **Z: "the Z-plate", 0.09mm.** Along −Z on the Z plate's top edge at its middle, (0, −97, 315).
  - **Z: "top of the gantry", 0.03mm.** Along −Z on the top beam's top face at mid-span, (0, 0, 340).

## 9. The three assumptions the result should be most sensitive to

1. **The Z lever arm.** It is made of the 40mm nose, the 25mm pin and Z at mid-travel. Together they put the tip 225 below the top X rail and the router axis 120.5 in front of the beams' front face. The research ranks this first (±40% on the tip).
2. **The router mount and the router itself.** The mount is two bar clamps (§5), modelled as bolted aluminium jaws with no slip. The router's own compliance is omitted. The author names the mount as the biggest difference between the builds. The research ranks it second (±30% on Z).
3. **Block pitch on the X and Z carriages** (65 and 83.6, two blocks a rail). These set the carriages' moment stiffness. The research ranks this third (±20 to 30% on X and Y).

The next one down is the gantry beams lying flat with their rails 170 apart and only bracketed ends (§3). It moves Y
most.

Corrected before the first result (2026-10-23, no HTMCNC tip_ok had run): the X and Y supports stand on 10mm adapter blocks screwed to T-nuts (§2, §3), because a BK12's or BF12's 46mm hole pitch fits no pair of 20-series slots.

Corrected again before the first result (2026-10-23, still no HTMCNC tip_ok run), from placing the parts in the model:
- The Y screws are outboard of the Y beams (§2), because the nut couldn't pass the cross members on an inboard axis.
- Each BF12 sits where its screw's journals put it: Y at −207.5, X at −265.5, Z at z 100 to 120 (§2, §3, §4).
- The Z axis is at y −83.5. Its supports sit in pockets in the X plate. Its nut's flange is under the Z plate, its body in a boss on the plate's back (§4).
- So Z travels 80 (bottom 130 to 210), and the parked tip is at (0, −140.5, 105). The Z-carried load points move up 10 (§7, §8).
- The feet sit at x ±330 to ±370 so the brackets' legs meet a slot (§3).
- Each beam end takes 2 brackets, not 4, on the one face that meets the upright (§3).
- The router jaws' screws are moved clear of the nut's boss (§5).
- Each Z rail's second hole takes no screw (§4).
- Not modelled, because they carry nothing in a tip push: the motors and couplers, and the base's corner brackets (the bench holds both Y beams).

Found after the first result:

- **2026-10-23, the first result. Y and the X split miss; nothing here is changed.** Y's centre is 2.08× the
  author's 0.10mm and X's corner share is 0.94 against 0.43. X brackets its reading and Z's centre is within 2×
  (1.93×). The review found no modelling error: the X plate's four blocks tie both beams, the beams are flat as §3
  says, each corner reads the bracket row once, and a hand check of Z agrees with the model (0.28 to 0.35mm against
  0.33).
  - **The gantry beams lying flat (§3, §9's fourth) was the suspected cause, and the alternative argues against it.**
    With the beams' section turned on edge (the parts left where they are), Y's centre goes from 208 to 421µm and
    Z's from 329 to 462µm. The horizontal couple that resists the Z stack's overhang loses more than the vertical
    sag gains.
  - **A candidate, not shown to be the cause: the steel HGR15 rails screwed along each gantry beam,** which the model
    leaves out. A rail is read as its guide only, so it adds nothing to the beam. Credited as a full composite section
    (an upper bound), Y's centre is 99µm and Z's 173µm, but the X split stays at 0.98, so the rails don't account for
    the load points. (Corrected by the review below, which found the bench error and every load-point miss.)
  - **Also wide: the 2040's torsion band.** Its soft end is 0.1·I on the weaker I (1358mm⁴), 4.2× under the It that
    item publishes for its look-alike 40×20. Torsion is 30% of Y's centre and 39% of Z's.
  - **The X split points below the gantry,** at the router mount and the router itself (§9's second). The pin tip
    models neither the router's own give nor a clamp's slip, and no alternative here moves the split under 0.84.

- **2026-10-23, the review: the model didn't build §2's bench hold. Fixed.** §2 says the bench holds the Y beams'
  bottom faces, but the model held each beam at one point: its middle seat's joint(). That was a model error, not a
  change to the assumption.
  - The fix: six M5 now come up through the bench at y ±90, ±180 and ±270 into T-nuts in each beam's bottom slot.
    The loop reads them as six Bench–TNut joints a beam, beside the middle seat.
  - Before and after, each band centre against the author's reading:

    | | X | Y | Z | X split |
    |---|---|---|---|---|
    | Before (one seat a beam) | 162µm, 1.62× | 208µm, 2.08× | 329µm, 1.93× | 0.94, 2.2× |
    | After (the fix) | 142µm, 1.42× | 204µm, 2.04× | 327µm, 1.92× | 0.88, 2.05× |

    X still brackets its reading, Z is still within 2×, and Y and the X split still miss.
  - **Every load-point push misses** (after the fix, at 70N, its centre against the author's reading):
    - X gantry top corner: 175µm, 2.9×
    - X plate: 120µm, 2.0×
    - Y router middle: 97µm, 3.2×
    - Y lower gantry rail: 182µm, 3.6×
    - Z router top: 326µm, 2.5×
    - Z plate: 270µm, 3.0×
    - Z gantry top: 133µm, 4.4×

    The model's gantry is softer than the author's at every point his dial touched. The reciprocity read now carries
    each node's motion rigidly to its point.
  - **No single cause is shown.** The candidates are the rails' omitted section, the 2040's torsion soft end and the
    router mount's and router's own give. Only the rails were tried as an alternative: as an upper bound they bring
    Y to 95µm and Z to 171µm, but they leave the X split at 0.92 (SENSITIVITY.md).
