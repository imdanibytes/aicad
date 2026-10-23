# HTMCNC aluminium version: geometry for a tip_ok validation model

Scope: collect the geometry needed to model the HowToMechatronics HTMCNC in its all-aluminium build, so it can serve as a validation machine for `tip_ok`. Its measured tip stiffness is X and Y 0.50 N/µm, Z 0.41 N/µm. Background is in `../Router stiffness and machining rules/router_validation_cases.md` §1 Case A, and this note only adds to it or corrects it.

Abbreviations used below:
- ALU: the aluminium-upgrade article, https://howtomechatronics.com/cnc/upgrading-my-diy-cnc-machine-from-3d-printed-to-all-aluminum-parts (published 5 Aug 2026, modified 3 Sep 2026).
- BUILD: the 3D-printed complete-build article, https://howtomechatronics.com/cnc/diy-3d-printed-cnc-machine-can-cut-metal-complete-build-htmcnc/
- PLATES: the plates-and-bars kit, https://ht-mechatronics.com/products/aluminum-plates-and-bars-kit-for-htmcnc-aluminum-diy-cnc-router
- KIT: the full build kit, https://ht-mechatronics.com/products/diy-cnc-build-kit-for-htmcnc-3d-printed-and-aluminum-cnc-router?variant=47770501218435

**Access note.** The ALU URL *with* its trailing slash returned a stub of about 390 words. That stub has no BOM and no rigidity section, and says "This article is still under construction." The URL *without* the trailing slash returned the full article. Any re-fetch should use the slash-less form. Quotes in this note came through WebFetch's extraction model. They keep the author's spellings ("tick", "ware", "week spot"), which suggests they are verbatim, but each was capped at about 125 characters.

## Takeaway

The articles give a full extrusion, rail and screw BOM with lengths, and the exact load-point series. They also give one plate thickness: the 15 mm **X-plate**. Note the correction: the 15 mm plate is the X-plate, not the Z-plate as the background note says.

A plate stock list (PLATES) bounds the sizes of the other aluminium plates. A reader comment and the kit listing point to HGH15CA (non-flanged) blocks.

The main geometry is not published anywhere this session could reach: no plate outlines, no beam spacings, no block counts or spacing, no Z-plate thickness, no router-mount design, no stickout and no parked positions. The Onshape model would have answered most of this, but it blocks robots both in the UI and in the REST API.

The load-point data are the strongest asset. In X, 0.06 of the 0.14 mm comes from the gantry, and the other 0.08 mm is added between the X-plate and the tip. That split is what a model has to reproduce, and the unpublished geometry downstream of the X-plate dominates the uncertainty.

## 1. Overall frame

- **Y beams.** 2× 2080, 600 mm. Quote: "Aluminum Extrusion 2080 – 600mm (Y-axis, Custom Length)", qty 2. Source: ALU BOM table (the same line is in BUILD).
- **X base.** 3× 2040, 600 mm. Quote: "Aluminum Extrusion 2040 – 600mm (X-axis Base, Custom Length)", qty 3. Source: ALU and BUILD. Their placement is not stated. *Inferred from the name and the count:* they are cross-members tying the two 2080s together, which would make the outside width about 600 mm plus the two 2080 widths if they butt between them. That arrangement is not stated.
- **Gantry beams.** 2× 2040, 700 mm. Quote: "Aluminum Extrusion 2040 – 700mm (X-axis Gantry, Custom Length)", qty 2. Source: ALU.
  - The spacing between the two beams is **not stated**.
  - *Inferred, from "pushing at the lower rail of the gantry" (ALU):* the two X rails are on vertically separated beams. That points to the two 2040s being stacked, one above the other, each carrying one rail.
- **Short 2040s.** 2× 200 mm and 2× 100 mm, purpose not stated. Source: ALU and BUILD BOM. *Speculative:* they are uprights or truss members of the gantry sides.
- **Gantry construction.** Quote: "those big corner brackets and the truss elements makes gantry of the 3D printed version as rigid as the aluminum version". Also: "The gantry structure and rigidity of the two CNC machines is almost the same". Source: ALU.
  - BUILD says a wider gantry "would need to add another truss structure element". So the gantry sides are a truss of extrusions and brackets, not just solid plates.
- **Brackets.**
  - ALU: "Corner Bracket 28x20x28mm (with suitable T-slot nuts and M5 Bolts)" qty 20, and 20x20x20 mm qty 10.
  - BUILD lists 18 and 8. The two extra of each in ALU are a difference between the builds, with no reason given.
- **Bolts (ALU).** M4x12 (16), M4x14 (50), M4x16 (16), M4x20 (16), M5x12 (8), M5x16 (50), M5x20 (28), M5x35 (8), M6x20 (8), M6x25 (8), M6x35 (20), M6x40 (24). Source: ALU BOM.
  - *Inferred:* the 52 M6 bolts are new against BUILD (which has no M6) and fix the machined plates. The 24× M6x40 are long enough to pass through a thick plate.
- **Gantry side plates and Y carriage plates.** Material, thickness and outline are **not stated** in ALU. ALU does say "I machined all the parts for this CNC build, out of aluminum".
- **Plate stock for the whole machine.** All 6061: "300 x 300 x 12 mm" ×1; "150 x 300 x 12 mm" ×1; "250 x 250 x 10 mm" ×1; "300 x 130 x 15 mm" ×1; "25 x 50 x 200 mm" ×2. Source: PLATES ("All the aluminum plates and bars needed for the All-Aluminum DIY CNC Router - HTMCNC ALU"; "raw material that needs to be machined"; $245).
  - *Inferred:* the X-plate comes from the 300×130×15 piece, since it is the only 15 mm stock and ALU says the X-plate is 15 mm. That makes the X-plate at most 300 × 130 mm.
  - *Speculative:* the 12 mm plates make the Y carriage/gantry side plates and the Z-plate. The 10 mm plate makes the router mount or the motor mounts. The 25×50 bars make the bearing blocks. None of this is stated. It does mean that **every** aluminium plate on the machine is 15 mm thick or less.
- **Work area.** Quote: "The work area is 450x350x110mm". Source: BUILD. Also: "The given dimensions are for the exact same size as the CNC I demonstrated building with 450x350mm work area". Source: ALU.

## 2. Rails and carriages

- **Rail lengths.** "Linear Rail HGR15 – 600mm (Y-axis, Custom Length) & (X-axis, Custom Length)" qty 4, and "Linear Rail HGR15 – 300mm (Z-axis)" qty 2. Source: ALU and BUILD.
  - *Inferred:* 2 rails on Y (one per 2080) and 2 on X (one per gantry 2040). Two rails are also implied by "lower rail of the gantry".
- **Block type.**
  - KIT: "HGR15 Linear Rails with HGH15CA Blocks". It gives no quantity and does not mention HGW15CC.
  - ALU comment by Evan, 15 Aug 2026: "The holes for the bearing blocks are in a square pattern but my blocks have more of a rectangle pattern?". He later wrote "I had the wrong part that I was going to fasten to the rail."
  - *Inferred:* the printed parts use the square pattern of an HGH15CA (34 wide, 26×26 holes). The HGW15CC has a 38×30 pattern. Both figures are from aicad's catalogue, `src/aicad/parts/data.py:1060-1062`.
  - On balance, the **HGH15CA** is the block type, but this is inferred, not stated.
- **Blocks per rail and block spacing.** **Not stated** for any axis. ALU says: "Number of carriages: Not mentioned".
- **Rail spacing.** **Not stated** for any axis: not Y (2080 to 2080), not X (beam to beam), not Z.

## 3. Ball screws and supports

- **Lengths.** "Ball Screw SFU1605 – 500mm (Y-axis, Custom Length)" qty 2; "– 600mm (X-axis …)" qty 1; "– 300mm (Z-axis)" qty 1. Source: ALU and BUILD. Dual Y screws, with 4× NEMA23, which implies dual Y motors (*inferred*).
- **Bearings (ALU BOM).** "Angular Contact Bearings – 7001 P5-DB A-Pair" (4 pairs), "M12x1mm Locknut" ×4, "Radial Ball Bearing – 6000 – 2RS" ×4.
  - *Inferred:* each of the 4 screws has a fixed end with a DB pair and a locknut, and a floating end with a 6000.
  - The housing in the aluminium build is **not stated**. In BUILD, "the ball screw bearing blocks are 3D printed". *Speculative:* the 2× 25×50×200 mm bars in PLATES are machined into those housings.
- **Conflict.** KIT includes "BK12, BF12 blocks and Lucknuts and retaining rings", but the ALU article's BOM lists 7001 pairs and 6000 bearings, and "BK12 and BF12 do not appear anywhere on the page" (ALU). It is not known which support type was on the measured machine. The BOM suggests custom housings holding 7001 pairs.
- **Couplers.** "Shaft Coupler 8mm to 10mm" ×4. The author explains: "the steppers I used had 8mm shaft, so I used a 8mm to 10mm coupler (the ball screw is 10mm)". Source: BUILD comment reply. KIT: "NEMA 23 Stepper motors 3A 76mm".

## 4. Z axis

- **X-plate (the carriage plate the Z rails or blocks mount on): 15 mm aluminium.** Quote: "the 3D printed X-plate was only 14mm tick, while this aluminum plate is 15mm tick". Source: ALU.
  - **This corrects the background note**, which calls it the "Z plate 15 mm".
  - Outline not stated. It is ≤300×130 mm if cut from the 15 mm PLATES stock (inferred).
- **Z-plate.** Thickness and outline are **not stated** ("The page does not give a Z-plate thickness", ALU).
- **Router mount.**
  - Aluminium version: design **not stated**.
  - 3D-printed version: "only 10mm tick wall on the sides" and a "14mm tick flange for connecting it to the Z plate". Source: ALU.
  - The author: "biggest difference in the overall rigidity makes the router mount". Source: ALU. An image filename `Makita-router-mount-3D-printed-vs-Aluminum-machined.jpg` exists, but the image could not be fetched.
- **Router.** "hardware store Makita router" (ALU); "This is definitely a week spot for the Makita router, which is not intended for precision works" (ALU).
  - The model and clamp diameter are **not stated**: RT0701 and 65 mm do not appear on the page.
  - *Assumed:* it is a Makita RT0701-class compact router with a 65 mm body, from "Makita" plus "trimmer router" (BUILD). The author later "got myself a real VFD 2.2kW spindle with high precision ER20 collets" (ALU), but the measurements were made with the Makita.
- **Z travel.** Not stated. The work-area height of 110 mm is the only figure (BUILD). The author: "It's possible to get 15cm working range in the Z-axis but it will need modifications on several parts … the gantry height, the Z-axis plate and maybe the X-axis plate". Source: BUILD comment reply.
- **Z rails and screw.** 2× HGR15 300 mm, 1× SFU1605 300 mm. Rail spacing and block count are not stated.
- **Distance from the Z rails to the router axis.** **Not stated.**
- **Runout.** "around 0.03mm or 0.04 misalignment … And that was near the collet of the router, and it might be greater that the tip of the end mill". Also "on other collets and end mills even 0.08mm misalignment". Source: ALU.

## 5. Base and table

- The Y beams stand on nothing stated. The 3× 600 mm 2040 "X-axis Base" members are the only base parts listed. *Inferred:* the 2080s plus the 2040 cross-members form a free-standing frame on a bench.
- **Spoilboard.** Not described. BUILD: "there will be also a separate video where I will show you how to make the waste board and the dust shoe". Not in ALU.

## 6. Measurement setup (ALU unless noted)

- **Tool.**
  - BUILD (printed): "I inserted a 6mm shaft on the router".
  - ALU says only "the end mill"; no shaft, collet or end mill type is named in the rigidity sections. A 6 mm shaft is assumed for both builds.
- **Indicator.** "using a dial indicator I will measure how much the machine will deflect under a load". BUILD adds: "I'm using a force meter and a dial indicator for that purpose". The indicator's location and resolution are **not stated**.
- **Parked positions and stickout.** **Not stated** in either article.
- **Direct (tip) results.**
  - "First I'm testing the X-axis rigidity." / "At the force of 50N, the deflection was 0.1mm, and at a force of 70N, 0.14mm."
  - "Compared to the 3D printed version, which had around 0.16mm deflection at a force of 50N" / "and 0.22mm deflection at a force of 70N, that's quite better rigidity of around 35%."
  - "The deflection in the Y-axis was the same as the X-axis for both CNC machines."
  - "As for the Z-axis there was even more significant difference between the all-aluminum and the 3D printed version." / "At a force of 70N, the deflection of the all-aluminum CNC in the Z-axis was around 0.17mm" / "and on the 3D printed version 0.39mm."
  - The very next sentence is the X-plate thickness remark ("the 3D printed X-plate was only 14mm tick, while this aluminum plate is 15mm tick").
- **Load-point series, re-quoted exactly in article order.** The author's lead-in: "when I was testing the deflection at the end mill, while applying force at different locations."
  - X: "Testing the X-axis, when applying a force of 70N at the gantry top corner, the deflection at the end mill was 0.06mm" / "and the same results when applying the same force at the X-plate." / "I got almost the same results with the 3D printed CNC, 0.06mm when pushing the gantry top corner, and 0.08mm when pushing at the X-plate."
  - Y: "The results ware similar to for the Y-axis as well." / "A deflection of 0.03mm when pushing at the middle of the router or the gantry" / "and 0.05mm, when pushing at the lower rail of the gantry." / "On the 3D printed version, the results were almost the same, 0.04mm and 0.05mm at those locations."
  - Z: "when pushing on top of the router, the all-aluminum CNC end mill deflected 0.13mm" / "0.09 when pushing the Z-plate, and 0.03mm when pushing the top of the gantry." / "On the 3D printed version, the results were 0.28mm, 0.17mm and 0.02mm respectively."
  - The author's interpretation: "The difference starts to occur on the X plate, where the 3D printed version lose some rigidity" / "Though, biggest difference in the overall rigidity makes the router mount."
- **Tabulated (deflection at the end mill, mm):**

  | Axis | Push point | ALU | Printed | Force |
  |---|---|---|---|---|
  | X | gantry top corner | 0.06 | 0.06 | 70 N (stated) |
  | X | X-plate | 0.06 | 0.08 | 70 N (stated, "same force") |
  | Y | middle of the router or the gantry | 0.03 | 0.04 | not stated; 70 N inferred from "similar … as well" |
  | Y | lower rail of the gantry | 0.05 | 0.05 | not stated; 70 N inferred |
  | Z | top of the router | 0.13 | 0.28 | not stated; 70 N inferred |
  | Z | Z-plate | 0.09 | 0.17 | not stated; 70 N inferred |
  | Z | top of the gantry | 0.03 | 0.02 | not stated; 70 N inferred |

  **This corrects the background note's Y row.** The two Y points are "middle of the router or the gantry" (0.03) and "lower rail of the gantry" (0.05), not "middle / gantry".
- **What "Z-axis" means: not stated, and both readings are possible.**
  - *For a horizontal push in Y (perpendicular to the gantry beam):* the author attributes the Z difference to the X-plate thickness and the router mount, and "top of the gantry" is a natural point for a horizontal push. In this reading the Y and Z series are both pushes in the gantry's weak direction, applied at different heights.
  - *For a vertical push:* the series is labelled Z-axis, separately from Y. It also ranks top of the router > Z-plate > gantry top, which a vertical load path (router mount slip, then Z-plate, Z blocks, Z screw and support, X-plate, gantry) would also produce.
  - The Y series result ("middle of router" 0.03 is less than "lower rail" 0.05) is odd for a horizontal push: a push nearer the tip giving *less* tip deflection. That oddity is unexplained either way.
  - **Recommendation:** model both and see which one matches. The image `3D-Printed-vs-All-Aluminum-DIY-CNC-Machine-comparison-Z-axis-rigidity.jpg` would settle it but could not be fetched.
- **Contradiction with BUILD.**
  - BUILD gives the printed version as X 0.16/0.24 mm, Y 0.22/0.32 mm and Z 0.18/0.25 mm at 50/70 N.
  - ALU gives the printed version as X 0.16/0.22 mm, with Y the same as X and Z 0.39 mm at 70 N.
  - Use the ALU figures for the A/B comparison, since they are the author's later side-by-side test.

## 7. Photo captions and video timestamps

- **ALU images.** There are no alt texts or captions, only filenames on `fb00d14c.delivery.rocketcdn.me/wp-content/uploads/2026/08/`. The relevant ones:
  - `…comparison-x-axis-rigidity.jpg`
  - `…comparison-Y-axis-rigidity.jpg`
  - `…comparison-Z-axis-rigidity.jpg`
  - `3D-printed-vs-all-aluminum-DIY-CNC-machine-rigidity-comparison.jpg` (very likely the load-point graphic)
  - `Makita-router-mount-3D-printed-vs-Aluminum-machined.jpg`
  - `DIY-CNC-Build-Kit-for-HTMCNC-Aluminium-CNC-Router-4.jpg`

  None could be fetched: curl was rejected by the proxy, and WebFetch got a server error. No image was scaled for dimensions.
- **BUILD.** The only caption-like line is "Testing my DIY 3D Printed CNC Machine rigidity - Impressive results".
- **YouTube.** The channel page returned no video list, and the RSS feed was blocked by robots. No video descriptions or timestamps were obtained.

## Assumptions a model must make (ranked by likely effect on tip stiffness)

1. **The Z-assembly lever arm: parked Z height, stickout, and router-axis offset from the Z rails.** This is the biggest effect.
   - The X series shows 0.08 of the 0.14 mm (57%) is added between the X-plate and the tip.
   - The Z series shows 0.04 mm is added between the Z-plate and the router top, and 0.06 mm between the gantry top and the Z-plate.
   - The block-moment and rotation terms scale with the lever arm squared, so a ±30% error in the overhang moves the downstream part by about ±70%, which is about ±40% on the tip.
   - Assume Z parked mid-travel or at its lowest, and a 6 mm shaft with about 20–30 mm stickout. Both are assumptions.
2. **Router-mount design and router body/collet compliance.** The author names the mount as the biggest difference between builds (printed Z 0.39 vs aluminium 0.17 mm). The aluminium mount geometry is unknown, but its stock is ≤12 mm (PLATES). The compliance of the RT0701 body clamp is not modelled anywhere known. It could move the Z tip by ±30%.
3. **Block count and spacing on the Z rails and the X carriage.** These are unknown; assume 2 blocks per rail, i.e. 4 per axis. Spacing sets how stiff the carriage is against moments. Using 1 block per rail instead of 2 would roughly double the moment compliance of that axis. It moves X and Y by ±20–30%.
4. **Gantry beam spacing and side-truss geometry.** The gantry accounts for 0.06 of the 0.14 mm in X (about 43%) and for the 0.03–0.05 mm Y points. Stacked 2040s with an unknown gap, plus an unknown truss of 200/100 mm 2040s, move X by ±15–25%.
5. **Ball-screw support type (custom 7001 DB housing vs BK12) and the screw-end arrangement.** These enter the axial chain for X/Y and, if the load is vertical, for Z. A 3D-printed or 25×50 bar housing vs BK12 changes the support stiffness by perhaps 2×, but that is in series with screw shaft compliance over ≤600 mm. It moves the tip by ±10%.
6. **Z-plate thickness and outline.** The Z-plate is ≤12 mm by inference. Plate bending is usually minor next to the block and mount terms: ±5–10%.
7. **Y-beam spacing, the X-base cross-members, and the bench.** Below the gantry top corner, only part of the 0.06 mm. Less than ±5% on the tip.
8. **Load direction for "Z-axis".** This is not geometry, but a wrong guess changes which compliance chain is checked. Run both.

## Gaps

- **Onshape.** The document 82de26a1cc5bbc95ff76652f was not readable. The UI link (with `renderMode=0&uiState=…` as linked in ALU) and the REST API endpoint `https://cad.onshape.com/api/documents/82de26a1cc5bbc95ff76652f` both failed with `robots_disallowed` through WebFetch. curl was rejected by the egress proxy (403 CONNECT). The REST API's actual response is therefore unknown. It is also unknown whether the document holds the aluminium parts. The author fixed a broken link in Aug 2026 (ALU comment), which suggests it does.
- **Cults3D.** Both listings failed with a client error: `cults3d.com/en/3d-model/tool/all-aluminum-diy-cnc-router` (aluminium; may hold STEP files) and `…/diy-3d-printed-cnc-machine-htmcnc`.
- **Not stated anywhere reached:** plate outlines; Z-plate thickness; router-mount design; block count and spacing; rail spacings; gantry beam gap; stickout; parked positions; indicator location and resolution; forces for the Y and Z load-point series; the meaning of "Z-axis"; Z travel.
- **Not fetchable:** the images (rocketcdn) and the YouTube videos and their descriptions (robots).
- **Unanswered:** the support conflict (BK12/BF12 in KIT vs 7001 pairs in the ALU BOM).
- **Next step.** The best route to geometry is the Onshape model from a session that can reach `cad.onshape.com` (for example the user's Mac browser). Otherwise, buy the Cults3D STEP files. Ask the user before either, since one needs a login and the other a spend.
