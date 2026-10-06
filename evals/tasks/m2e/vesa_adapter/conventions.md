# Conventions: a machined aluminium adapter plate from a monitor's VESA 75 pattern to an arm's VESA 100 one

Date: 2026-10-06
Purpose: the m2e task `vesa_adapter`'s research: how the conventional VESA 75-to-100 adapter plate is made (one flat plate carrying both square patterns about one centre), which screws go where and how long they are, which face bears on which, the hardware, and what makes a machined aluminium plate look tidy from the side, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the VESA Flat Display Mounting Interface (FDMI) read through its public summary (Wikipedia's "VESA mount", which tabulates the MIS-D 75 and 100 parts), not the standard's text; a monitor maker's mounting instructions (Dell's U2419H user guide, via ManualsLib); commercial adapter plates' product pages (ROLINE's 75/100 steel adapter, Arkon's square aluminium 75/100 plate); a monitor-arm installation guide (MonitorArmGuide); fastener data (ISO 10642 M4 head, ISO 273 clearances and the M4 tap drill from Engineering Hardware; countersink sizes from Mackenzie Machine; M4 × 14 ISO 10642 stock lengths and black stainless from Accu); thread engagement in aluminium (Nord-Lock; Hubs's CNC design rules); edge distances (EN 1993-1-8 Table 3.3, via Graitec's help); load factors (UL Standards & Engagement on UL 2442); and the bead-blast and Type II anodize finish (Geomiq). Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical`, with its reasoning.

---

## Conventional structure

- **One flat plate, two square patterns about one centre.** The plate carries the monitor's 75 × 75mm pattern and the arm's 100 × 100mm pattern, both square, both M4, both centred on the plate's centre with their sides parallel (Wikipedia: MIS-D 75 and 100 are both M4, square, and the pattern is centred left to right on the display, and top to bottom too since 2006; ROLINE and Arkon: one plate carries both patterns). The 75 holes sit inside the 100 holes, each pair on the same diagonal, 17.7mm apart centre to centre ((50 − 37.5) × √2, arithmetic), so the monitor hangs on the arm's axis as it did on its own stand.
- **The sandwich:** monitor back, then the adapter, then the arm's VESA plate. The adapter is screwed to the monitor first, through its 75 holes into the monitor's four M4 holes; the arm's plate is then screwed to the adapter's 100 holes (MonitorArmGuide: the bracket goes on the monitor face down, then the monitor on the arm's mount). So both sets of screw heads are on the arm side of the adapter.
- **The 75 holes are clearance holes with their heads sunk.** The screws into the monitor pass through the adapter (ISO 273 medium clearance for M4, 4.5mm, Engineering Hardware) and their heads sit flush with, or just under, the arm-side face, countersunk or counterbored, so the arm's plate lies flat over them (ROLINE uses countersunk screws and recesses the plate so heads do not touch the housing).
- **The 100 holes are threaded.** The arm's screws go through the arm's plate into M4 threads in the adapter (ROLINE: M4 internal threads on one pattern, plain through-holes on the other, "no nuts needed"). A nut on the monitor side would sit between the plate and the monitor's back, so in a machined plate the convention is a tapped hole (the M4 tap drill is 3.3mm, Engineering Hardware).
- **Which face bears on which:** the adapter's monitor-side face bears on the monitor's flat VESA pad, the clearance area round the 75 holes; the arm's plate bears on the adapter's arm-side face. FDMI's clearance area is a flat rounded rectangle at least 8.5mm beyond the hole centres, which may be up to 10mm above or below the rest of the monitor's back (Wikipedia). For the 75 pattern that is a pad about 92mm square (75 + 2 × 8.5, arithmetic): the only area the standard promises is flat. The 100 holes, 50mm from the centre, lie just outside it.
- **Size and thickness:** commercial adapters are about 116 to 121mm square (ROLINE 120 × 116mm; Arkon 4.75in, 121mm) and a few millimetres of steel; a machined aluminium plate is thicker, because its 100 holes carry threads: 8mm gives the 2 × diameter of thread aluminium wants (below).

## Typical sizes

| What | Value | Source |
|---|---|---|
| Patterns | 75 × 75mm and 100 × 100mm, square, centred | Wikipedia (FDMI MIS-D) |
| Screws | M4 both patterns | Wikipedia; Dell ("M4 x 10 mm screws") |
| MIS-D weight limits | 75: up to 8kg; 100: up to 14kg | Wikipedia (FDMI table) |
| Screw thread past the bracket | 7.4mm; the screw lengths become whole numbers with a 2.6mm bracket (7.4 + 2.6 = M4 × 10) | Wikipedia (FDMI table and notes) |
| Flat clearance area | at least 8.5mm beyond the hole centres (75 pattern: about 92mm square); up to 10mm above or below the back | Wikipedia |
| Plate outline | 120 × 116mm; 4.75in (121mm) square | ROLINE; Arkon |
| Plate thickness (aluminium, tapped) | 8mm: 2 × M4 of thread; 6mm the least (1.5 × M4) | Nord-Lock; Hubs; worked below |
| M4 clearance hole | 4.3 close, 4.5 normal (medium), 4.8 loose | Mackenzie Machine; Engineering Hardware (ISO 273) |
| M4 tap drill | 3.3mm (4 − 0.7 pitch) | Engineering Hardware |
| ISO 10642 M4 head | 8.96mm across (max), 2.48mm tall, 90deg, 2.5mm hex key | Engineering Hardware; Accu |
| Countersink for M4 | 90deg, about 9.2mm across (just over the head) | Mackenzie Machine |
| ISO 4762 M4 cap screw counterbore | 8mm across, about 4.4mm deep (DIN 974-1) | `typical` shop value (head 7mm across, 4mm tall) |
| Hole centre to plate edge | at least 1.2 × the hole's diameter (4.5mm hole: 5.4mm); 6mm or more here | EN 1993-1-8 Table 3.3 (Graitec); `typical` round-up |
| Type II anodize | 5 to 25µm thick | Geomiq |

## Choices and decision rules

- **Countersunk or counterbored monitor screws.** Both put the heads below the arm-side face. ISO 10642 countersunk socket screws (90deg, head 8.96mm across, 2.48mm tall) need only a 90deg countersink about 9.2mm across over the 4.5mm hole and leave about 5.5mm of an 8mm plate under the head; ISO 4762 cap screws need an 8mm counterbore about 4.4mm deep (`typical`), leaving 3.6mm. The countersink is the tidier and leaves more metal; either is conventional (ROLINE ships countersunk screws). A pan or cap head standing proud is not: the arm's plate would rock on four heads.
- **The 100 holes: tapped, or clearance with nuts.** Tapped, in a machined plate: nuts would have to sit on the monitor side, between the plate and the monitor's back, where there is no room (the pad is flat and the plate sits on it). ROLINE threads one pattern for this reason **(single source for the product; the reasoning is `typical`)**.
- **Thread in the plate (the arm's screws).** A steel screw in tapped aluminium wants about 2 × its diameter of thread (Nord-Lock; machining-parts' 1.5 to 2 ×); Hubs's minimum is 1.5 × (6mm for M4) and recommended 3 ×. So the plate is 8mm (2 × M4, the full thread) or at least 6mm. Past about 2 × the extra thread adds little (`typical`, common machining practice).
- **Thread in the monitor (the adapter's screws).** The monitor's holes are built for the FDMI screw: 7.4mm of thread past a bracket (Wikipedia), M4 × 10 through a bracket about 2.6mm thick (Dell; Wikipedia). A longer screw bottoms out in the monitor's VESA boss and can damage it; use the shortest screw that engages fully (MonitorArmGuide). So the adapter's screws are chosen so that they reach past the adapter's monitor face by no more than about 7.4mm, and by at least about 4mm (1 × M4, the engagement a steel or brass insert wants, Nord-Lock's steel figure; `typical` for a monitor's insert). With a flush countersunk head the reach is the screw's length less the plate's thickness at the hole: an 8mm plate takes an ISO 10642 M4 × 14 (6mm in; Accu stocks it), a 6mm plate an M4 × 12 (6mm in).
- **The arm's screws must not come out of the monitor side.** The arm's screws pass its plate (about 2 to 3mm of steel, `typical` for arm VESA plates) and enter the adapter's threads. Their tips must stop at or short of the adapter's monitor face: past it they press on the monitor's back outside its flat pad, mark it and jack the plate off the pad. With an 8mm plate and a 2 to 3mm arm plate, an M4 × 10 gets 7 to 8mm of thread and ends at or inside the monitor face (arithmetic); a 6mm plate needs M4 × 8 and a 2mm arm plate to keep 6mm of thread without poking through. The 8mm plate is the one that lets the arm's ordinary M4 × 10 screws work (Dell's and FDMI's M4 × 10).
- **Seating on the pad.** The standard only promises a flat pad about 92mm square round the 75 holes, which may be raised or recessed up to 10mm (Wikipedia); a 120mm plate overhangs it. Conventional answers: assume the back is flat to beyond the 100 pattern (most monitors with a raised or flush pad), say so as assumed, and tell the user to check, with spacers for a recessed pad (MonitorArmGuide: spacers are for recessed or curved backs); or machine the monitor side with a raised land no bigger than the pad (about 92mm square) so only the land bears and the overhang clears a back that bulges a little (`typical`).
- **Load.** A wall or arm mount is tested to 4 × its rated load for displays up to 100lb (UL 2442, UL Standards & Engagement). The monitor is 3kg (U), within MIS-D 75's 8kg (Wikipedia). Strength is not what sizes this plate (worked below); fit and engagement are.
- **Finish, for "tidy".** A milled plate shows directional tool marks; bead blasting then Type II anodizing (clear, or dyed black) gives a uniform matte finish that hides them, the coating 5 to 25µm thick, and the threads masked from both blast and bath (Geomiq). The screws match: black stainless ISO 10642 for a black plate (Accu stocks black A2 M4 × 14).
- **Edges and corners, for "seen from the side".** Every outside edge broken (a 0.2 to 0.5mm chamfer, machining-parts' numbers; a visible 0.5 to 1mm chamfer or round on the perimeter reads as deliberate from the side, `typical`), plan corners rounded (5mm or more, `typical`), hole mouths chamfered, nothing standing proud of either face, the edge one clean thickness all round.

## Rules of thumb

- Load: the monitor 3kg (U) plus the plate (120 × 120 × 8mm of aluminium at about 2.7 g/cm³, about 0.3kg, `typical` density) is about 32N; × 4 (UL 2442) about 130N.
- Pull-out on the screws: with the monitor's centre of mass about 50mm in front of its back (`typical`), 130N makes about 6.5 Nm, taken by the top pair of 75 screws 75mm above the bottom pair: about 87N, 43N a screw (arithmetic). An M4 steel screw's tensile stress area is 8.78mm² (`typical`, ISO 898-1's table), so several kN: strength is far from the limit. The plate is sized by its threads, its holes and its looks.
- Thread in the plate: 2 × M4 = 8mm (Nord-Lock), at least 1.5 × = 6mm (Hubs).
- Thread in the monitor: 4 to 7.4mm past the adapter's monitor face (Nord-Lock's 1 × in steel, `typical` for an insert; Wikipedia's 7.4mm).
- Screw length, countersunk and flush: L = plate thickness at the hole + 4 to 7.4mm; 8mm plate: M4 × 12 to M4 × 14 (M4 × 14 gives 6mm).
- The arm's screws: arm plate + thread ≤ plate thickness, thread ≥ 6mm: 8mm plate, M4 × 10 through a 2 to 3mm arm plate.
- The 75-to-100 hole spacing on a diagonal: 17.7mm, so a 9.2mm countersink (r 4.6) and a 3.3mm tap drill (r 1.65) leave about 11mm of metal between them (arithmetic).
- Hole centre to edge: at least 1.2 × the hole (EN 1993-1-8; 5.4mm for 4.5mm); 6mm or more, so the plate is at least about 112mm square; 116 to 121mm is what the products use (ROLINE, Arkon).
- Material under a countersink or counterbore: about 3mm or more (`typical`, machining-parts' numbers).
- Edge break 0.2 to 0.5mm (`typical`); anodize 5 to 25µm (Geomiq), so threads and fits are not upset, and the threads are masked.

## Common beginner mistakes

- The two patterns not concentric, or the 75 pattern turned 45deg to "make room", so the monitor hangs off-centre on the arm (Wikipedia: the pattern is centred on the display).
- Pan or cap heads left standing on the arm-side face, so the arm's plate rocks on them and the monitor wobbles (ROLINE's countersunk screws and recess).
- Screws into the monitor chosen by guess: too long, they bottom out in the monitor's VESA boss and crack it; too short, a thread or two holds 3kg (MonitorArmGuide; Wikipedia's 7.4mm).
- The arm's screws long enough to come through the plate and press on the monitor's back (worked above).
- A plate too thin to tap: 3 or 4mm of aluminium gives about 1 × M4 of thread, which strips (Nord-Lock's 2 ×).
- Nuts on the monitor side, which hold the plate off the pad.
- Holes too near the edge: a 100 hole's countersink or thread breaking out of a plate cut to 104mm (EN 1993-1-8's 1.2 × the hole).
- Bare milled aluminium, tool marks and sharp edges showing from the side, or anodize left in the threads (Geomiq).
- A plate much bigger than the arm's plate and the monitor's pad, which reads as a slab from the side (`typical`; the products are 116 to 121mm).

## Checklist

1. [ ] One flat aluminium 6061 plate (one Part, cnc), cut from a named stock thickness (8mm, or 6 to 10mm with its reason), about 112 to 125mm square with rounded corners.
2. [ ] Four 75 × 75mm holes and four 100 × 100mm holes, both square patterns on the plate's centre, sides parallel; each pattern's hole centres measured.
3. [ ] The 75 holes: M4 clearance (4.5mm, ISO 273 medium) from the arm side, countersunk (ISO 10642) or counterbored (ISO 4762, DIN 974-1) so the heads sit at or just below the arm-side face, 3mm or more of metal under them.
4. [ ] The monitor's screws named (standard, M4, length) so they reach 4 to 7.4mm past the adapter's monitor face.
5. [ ] The 100 holes tapped M4 × 0.7 (3.3mm drill), with at least 6mm (better 8mm) of thread, entries chamfered.
6. [ ] The arm's screws named with a length that gives that thread and stops at or short of the adapter's monitor face, for the arm plate's thickness stated (assumed 2 to 3mm).
7. [ ] The monitor-side face flat over the 75 pattern's pad (about 92mm square) and bearing there; the arm-side face flat with nothing proud; the docstring says how the plate seats if the monitor's pad is recessed (spacers) or the back curves.
8. [ ] Each 100 hole's centre at least 6mm from the plate's edge.
9. [ ] The load stated: 3kg plus the plate, × 4 (UL 2442), within MIS-D 75's 8kg; on the faces that bear.
10. [ ] One or two setups named; the countersinks, taps and holes from the arm side.
11. [ ] Every edge broken, plan corners rounded, a finish named (bead blast and Type II anodize, clear or black), threads masked, screws to match.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "VESA adapter", "75 to 100 adapter", "conversion plate" | one plate with both patterns | concentric 75 and 100 square patterns (Wikipedia; ROLINE; Arkon) |
| "my monitor only has the small holes" | the monitor is VESA 75 | the plate screws to the monitor through its 75 holes (Wikipedia) |
| "the arm only has the 100mm holes" | the arm's plate is VESA 100 | the arm screws into the plate's 100 holes, tapped (ROLINE) |
| "it should look tidy", "you can see it from the side" | cosmetic edge and finish | flush heads, broken edges, rounded corners, bead blast and anodize (Geomiq) |
| "machined aluminium" | a CNC-milled plate from 6061 stock | tapped holes, countersinks, one or two setups (Hubs) |
| "is it safe", "will it hold" | load margin | 4 × the load (UL 2442), within MIS-D's limit (Wikipedia) |

## Sources

- Wikipedia, "VESA mount" (the FDMI's MIS-D 75 and 100: M4 screws, 8kg and 14kg limits, 7.4mm of thread past the bracket and a 2.6mm bracket, the clearance area 8.5mm beyond the hole centres and up to 10mm above or below the back, the pattern centred on the display): https://en.wikipedia.org/wiki/VESA_mount
- Dell, UltraSharp U2419H user guide, "Wall mounting (optional)", via ManualsLib ("Use M4 x 10 mm screws"; a mount rated for at least the monitor's weight): https://www.manualslib.com/manual/1527067/Dell-Ultrasharp-U2419h.html?page=30
- UL Standards & Engagement, "How standards for wall and ceiling mounts help prevent serious injuries" (UL 2442: tested to at least 4 × the weight rating for displays of 100lb or less): https://ulse.org/insight/ul-standards-engagement-standards-matter-how-standards-wall-and-ceiling-mounts-help-prevent-serious/
- ROLINE VESA adapter 75 × 75 to 100 × 100mm, product page (steel, 120 × 116 × 14mm, M4 threads on one pattern and through-holes on the other, countersunk screws, a recess so the heads clear the housing, 8kg): https://www.vesa-adapter.com/roline-vesa-adapter-75x75-to-100x100-mm-%E2%80%93-adapter-plate-for-monitor-mounts-(stable-steel-extension-for-attaching-vesa-100-screens-to-vesa-75-arms-%E2%80%93-incl-screws--scratch-protection)/310/shop-details
- Arkon, "Square VESA 75 / VESA 100 adapter plate" (4.75in square, powder-coated aluminium): https://arkon.com/products/spvesaplate-amps-vesa75-vesa100
- MonitorArmGuide, "How to install a monitor arm" (the shortest screws that engage fully; a screw too long bottoms out in the VESA boss; spacers for recessed or curved backs; tighten in a cross pattern, snug): https://monitorarmguide.com/posts/how-to-install-a-monitor-arm/
- Nord-Lock Group, "The experts: thread engagement in a tapped hole" (about 1 × the diameter in steel, 2 × in aluminium): https://www.nord-lock.com/learnings/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-hole/
- Hubs, "How to design parts for CNC machining" (threads at least 1.5 × the diameter, 3 × recommended; standard drill sizes; holes 4 × deep; inside corners a third of the depth; 0.8mm metal walls): https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/
- Engineering Hardware, "M4 countersunk socket screws" (ISO 10642 M4: head 8.96mm, 2.48mm, 90deg, 2.5mm key; ISO 273 medium clearance 4.5mm; tap drill 3.3mm): https://engineeringhardware.com/guide/size/m4-countersunk-socket-screws/
- Mackenzie Machine, "Countersunk hole size for flat head screws (ISO)" (M4: 4.3, 4.5, 4.8mm clearances; 9.18mm countersink, 90deg): https://www.mackenzie-machine.com/engineers-toolbox/countersunk-hole-size-for-flat-head-screws-iso/countersunk-hole-size-for-flat-head-screws-iso/
- Accu, M4 × 14mm socket countersunk screws, ISO 10642, A2 stainless and black A2: https://accu-components.com/us/countersunk-socket-head-screws/5449-SSK-M4-14-A2 and https://www.accu.co.uk/countersunk-socket-head-screws/153262-SSK-M4-14-A2-BL
- Graitec, "Distance conditions for round holes" (EN 1993-1-8 Table 3.3: end and edge distances at least 1.2 × the hole's diameter): https://graitec.com/Help/Advance_Design_Steel_Connection/En/Theoretical_Background_Distance_Conditions_for_Round_Holes.htm
- Geomiq, "CNC bead blasting and Type 2 sulfuric anodizing" (blast before anodize for an even matte finish; Type II 5 to 25µm; mask threads): https://geomiq.com/blog/cnc-bead-blasting-and-type-2-sulfuric-anodizing/
