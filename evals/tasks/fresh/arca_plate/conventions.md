# Conventions: a machined Arca-Swiss quick-release camera plate

Date: 2026-10-04
Purpose: the fresh task `arca_plate`'s research: how an Arca-Swiss-type camera plate is conventionally made (the dovetail, the camera screw, how it stops the camera twisting, the safety stops), with the published and measured numbers, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the text and figures of ISO 1222:2010 (*Photography, Tripod connections*; the full text is in iTeh's preview PDF, figures read as rendered pages), makers' pages (Really Right Stuff's BP-CS plate, its dovetail-standard note and MPR rail; Arca-Swiss USA's Classic plates; Hejnar Photo's plates; Kirk's plates), Ulanzi's compatibility article, the AFX Images cross-reference of measured plates and clamps, the Tripod head encyclopedia article, a dovetail-size comparison (Astropix), drill and counterbore charts, an anodizing shop's Type II page, a dovetail cutter maker, and section 11 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (CNC design for manufacture), cited as R §11. There is no published Arca-Swiss standard: the profile is the makers' convention, so its numbers are the makers' stated values and readers' measurements of their plates. Claims backed by only one source are marked **(single source)**. 1 in = 25.4mm.

---

## Conventional structure

- **A flat bar with a dovetail on both long sides.** Arca-type plates are "38 mm wide mounting plates with a 45° dovetail rail on the sides", clamped in the head's receiver by a screw-closed jaw (Tripod head article; RRS: "45° dovetail"; Ulanzi: "38.1 mm width and a 45-degree dovetail angle"; Arca-Swiss USA: "Classic ARCA-SWISS 38 mm dovetail").
- **The profile:** the plate is widest at its bottom (the face on the clamp), about 38mm, and its sides bevel inward at 45° going up, to about 32.8mm, the dovetail's edge about 5mm tall; the clamp's jaws overhang the bevels from above and pull the plate down onto the clamp (AFX: RRS 38.0 / 32.8mm, 5.0mm; Kirk 38.1 / 32.8mm, 5.2mm; Benro 38.0 / 32.8mm, 5.0mm; clamps' openings narrower at the top than the bottom, jaws 3.9 to 4.9mm tall).
- **One 1/4-20 UNC camera screw**, from below, through a slot running along the plate so the plate can be placed under the camera's socket; the screw is captive and its head sits in a counterbore so nothing stands below the clamp face (RRS BP-CS: "captive-style 1/4"-20 screw", "dual 1/4" adjustment slots"; Arca-Swiss USA: "1/4"-20 Screw centered in the plate").
- **Anti-twist:** a single screw and friction let a plate twist when the camera is loaded sideways. Camera plates use "an anti-rotation flange or lip" bearing on the body; lens plates use two screws (Tripod head article). A plain metal-topped plate "will twist when used sideways"; a rubber or cork top is "prone to twist under heavy load" (AFX's plate key). RRS's universal plate has a "precision anti-twist flange" (BP-CS); Kirk's compact plate an "anti-twist lip" (PZ-122); Hejnar's plates come "with ridge", 1/8in tall.
- **Safety stops:** "small protrusions (stops) ... added to the plate (often in the form of small screws, so that they are removable)" at its ends, so a loosened clamp cannot drop the camera (Tripod head article; RRS includes an "M3 safety stop screw"; AFX: stopper screws "might need to be removed to fit into some clamps when sliding in sideways").
- **The bearing face** (the plate's top, the camera's base on it) "shall be free from protrusions"; a recess round the bolt is at most 12mm across for 1/4in, and as shallow as possible (ISO 1222:2010 clause 4).
- **Material and finish:** 6061-T6 aluminium, Type II black anodized (RRS BP-CS: "machined from premium 6061-T6 aluminum and finished with a durable Type II black anodization"; Kirk PZ-122: 6061-T6).

## Published and measured sizes

| What | Value | Source |
|---|---|---|
| Dovetail width (bottom, widest) | 38mm nominal; 38.1mm (1.5in); measured 38.0 to 38.8mm | Arca-Swiss USA; Ulanzi; RRS MPR (1.5in); AFX |
| Dovetail angle | 45° | Tripod head article; RRS dovetail note; Ulanzi |
| Width at the top of the bevels | about 32.8mm (RRS, Kirk, Benro measured); RRS states a "35mm (about 1.38 in) wide base" | AFX; RRS dovetail note (the two disagree) |
| Dovetail edge height | 5.0mm (RRS), 5.2mm (Kirk), 4.9 to 5.5mm others | AFX |
| Clamp jaw height | 3.9 to 4.9mm | AFX |
| Plate thickness | 3/8in (9.5mm), Hejnar; 0.4in (about 10mm), RRS MPR rail; RRS BP-CS 11mm tall with its flange | Hejnar listings; RRS |
| Anti-twist ridge | 1/8in (3.2mm) above a 3/8in plate | Hejnar "plate with ridge" listings **(single source)** |
| A universal plate's size | RRS BP-CS 70 × 40 × 11mm, 46g | RRS |
| Camera thread | 1/4-20 UNC: major 6.350mm, pitch 1.270mm | ISO 1222 Tables 1 and 2 |
| The bolt (the plate's screw) | protrudes 4.5 ±0.2mm from the bearing face; full thread over at least 3.5mm; its point chamfered, under 1.3mm | ISO 1222 Figure 1 b) |
| The nut (the camera's socket) | full thread at least 4mm deep, the hole at least 5.5mm deep | ISO 1222 Figure 1 a) |
| Optional stabilizing lock | the camera's hole at least 4.8mm across, 4.5mm or more deep, 14 ±0.1mm from the socket's centre; the plate's pin 4 ±0.1mm across, standing 4.5 ±0.5mm, 14 ±0.4mm from the bolt, sinkable or removable | ISO 1222 Figures 2 to 5 |
| Recess round the bolt in the bearing face | at most 12mm across (1/4in), as shallow as possible | ISO 1222 clause 4 |
| 1/4in clearance | F drill 0.2570in (6.53mm) close fit; H drill 0.2660in (6.76mm) free fit | AeroElectric drill chart |
| 1/4-20 socket head cap screw | head 0.375in (9.53mm) across, 0.250in (6.35mm) tall; counterbore 7/16in (11.1mm), 0.250in deep | Engineers Edge (ASME B18.3) |
| Type II anodize | 0.0001 to 0.001in (2.5 to 25µm), about two thirds into the metal and one third built up | Anoplate |

## Choices and decision rules

- **The dovetail along the length:** a camera plate's dovetails run along its long sides, so the camera slides fore and aft in the clamp to balance (Tripod head article; RRS universal plates). The user asked for about 90mm, the camera base's length.
- **Anti-twist, by what the camera offers:** a lip or flange that bears on the camera body's back (or front) face is the convention for a body plate (Tripod head article; RRS; Kirk; Hejnar); the slot lets the plate slide until the lip touches. If the camera has ISO 1222's stabilizing-lock hole (some video cameras), a pin 14mm from the screw does it instead (ISO 1222 Figures 2 to 5). A rubber or cork pad alone is not enough (AFX). A camera-specific plate fits the body's contours; a universal plate uses an adjustable flange (RRS BP-CS).
- **The screw:** captive, so it cannot drop out when the plate is off the camera; its head below the bottom face, in a counterbore along the slot (RRS; ISO 1222 bolt figure). It protrudes 4.5mm: longer bottoms out in the 5.5mm-deep socket before the plate clamps, shorter engages too little thread (ISO 1222 Figure 1).
- **Profile tolerance:** a lever clamp takes a narrower range of widths than a knob clamp, so stay on the 38mm nominal (AFX; Tripod head article: lever clamps "often ... only guaranteed to be compatible with plates from the same brand").
- **Machining:** the plate is cut from bar or plate a little over its thickness; the bevels face up and out, so a 90° chamfer mill (or a 45° dovetail cutter) cuts them from the top, in the setup that cuts the top face, the slot and the lip; the counterbored slot and the stop-screw holes are cut from the bottom in a second setup (Harvey Tool on 45° dovetail cutters for "undercutting, dovetailing, and chamfering"; R §11).
- **Finish:** anodized after machining; the coat grows the part about a third of its thickness on each face, a few µm, inside the clamp's tolerance (Anoplate).

## Rules of thumb

- Width 38.0mm at the bottom (38.0 to 38.1, the makers'), 45° bevels to about 32.8mm, the dovetail's edge about 5mm tall, so the clamp's jaws (3.9 to 4.9mm) bear on the bevel (AFX; RRS; Ulanzi).
- Thickness 9.5 to 11mm (Hejnar; RRS).
- An anti-twist lip about 3mm above the top face (Hejnar's 1/8in ridge) **(single source)**, across the plate's width at one end, square to the top.
- The camera screw: 1/4-20 UNC, protruding 4.5 ±0.2mm (ISO 1222); its slot 6.5 to 6.8mm wide (F to H drill), the counterbore for its head 11.1mm wide for a 1/4in cap screw (AeroElectric; Engineers Edge).
- Seating torque for a 1/4-20 into a camera, 2.5 to 4.0Nm **(single source, Ulanzi)**; in practice hand tight with the plate's key.
- Safety stops: M3 screws (RRS), one near each end on the bottom face, tapped M3 (2.5mm tap drill) with 1.5 to 2 × D of thread in aluminium (machining-parts numbers).
- CNC: inside corners radiused at least 1.3 × the cutter's radius; walls at least 0.8mm in metal; standard drill sizes; ±0.1mm default tolerance, tighter only on fits (R §11). Edges broken 0.2 to 0.5mm (machining-parts).

## Common beginner mistakes

- A plate wider at the top than the bottom (the dovetail upside down), or a dovetail at the wrong angle, so the clamp's jaws push it up instead of pulling it down (AFX's clamp openings).
- A width rounded to 40mm or 36mm, which slips through or will not enter a lever clamp (AFX; Tripod head article).
- One screw and a bare metal top, which twists the camera when it is tilted or turned sideways (AFX: "Will twist when used sideways").
- A screw that protrudes too far and bottoms in the camera's socket before the plate is tight, or damages the body; or too little, stripping the thread (ISO 1222 Figure 1).
- The screw's head standing below the bottom face, so the plate rocks in the clamp.
- No safety stops, so a loosened clamp lets the camera slide out (Tripod head article).
- Sharp, unbroken edges on the dovetail that bite the clamp, and a plate left raw that corrodes and marks the camera (RRS anodize).

## Checklist

- [ ] The plate is about 90mm long, 38.0mm wide at its bottom, with 45° dovetail bevels on both long sides running its full length, to about 32.8mm at about 5mm up.
- [ ] One captive 1/4-20 UNC screw through a slot along the plate's centre line, its head in a counterbore below the bottom face, protruding 4.5 ±0.2mm above the top.
- [ ] An anti-twist feature that bears on the camera body (a lip or flange at one end, square to the top), or ISO 1222's stabilizing-lock pin; not friction alone.
- [ ] The top face is flat and free of protrusions under the camera's base; any recess round the screw is at most 12mm across.
- [ ] A safety stop at each end of the bottom face (M3 screws in tapped holes), removable.
- [ ] Cut from 6061-T6 plate in two named setups (top and bottom), inside corners radiused, edges broken 0.2 to 0.5mm, Type II anodized.
- [ ] Walls at least 0.8mm (between the counterbore and the bevels, round the stop holes); holes standard sizes; the threads named.
- [ ] ISO 1222 and the Arca-Swiss makers' profile are named, every dimension a named constant with its source.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "a plate that fits my Arca head", "Arca-Swiss compatible plate" | an Arca-type dovetail plate | 38mm, 45° dovetail (Tripod head article; RRS) |
| "my camera twists on the plate", "the camera rotates when I go vertical" | anti-twist | a lip or flange against the body; an L-plate for portrait (Tripod head article; RRS; Kirk) |
| "won't fit my clamp", "slides through the clamp" | width or profile off the makers' range | 38.0mm, 45°, 5mm edge (AFX) |
| "the screw won't reach", "the screw bottoms out" | screw protrusion | 4.5 ±0.2mm (ISO 1222) |
| "so it can't fall out if the knob loosens" | safety stops | stop screws at the plate's ends (Tripod head article; RRS) |

## Sources

- ISO 1222:2010, *Photography, Tripod connections* (Figure 1 nut and bolt; Figures 2 to 5 stabilizing lock; Tables 1 and 2 threads; clause 4 bearing face): iTeh preview, https://cdn.standards.iteh.ai/samples/55918/c73a7958dcef45ada49bf2fdcc959786/ISO-1222-2010.pdf (catalogue page https://standards.iteh.ai/catalog/standards/iso/9f2980e1-88a3-43cc-b791-4a20a2238a54/iso-1222-2010).
- Tripod head (Arca-Swiss: 38mm plates, 45° dovetail; anti-rotation flange or lip; two screws on lens plates; stops; lever-clamp compatibility): https://en.wikipedia.org/wiki/Tripod_head
- AFX Images, "Arca Swiss style plates and clamp cross reference" (measured plate widths lower / upper edge and edge heights; clamp openings and jaw heights; plate styles: plain metal top twists, rubber or cork prone to twist; stopper screws): http://www.afximages.com/stuff/arca-plates-xref.html
- Really Right Stuff, BP-CS universal base plate (70 × 40 × 11mm; 6061-T6; Type II black anodization; anti-twist flange; dual 1/4in adjustment slots; captive 1/4-20 screw; M3 safety stop screw): https://reallyrightstuff.com/bpcs/
- Really Right Stuff, "What is the RRS-Dovetail Standard?" (45° dovetail; 35mm base): https://kb.reallyrightstuff.com/knowledge/what-is-the-rrs-dovetail-standard-1 ; and the MPR rails (1.5in wide, 0.4in tall): https://reallyrightstuff.com/mounts/mprrails/
- Arca-Swiss USA, Camera Plate Classic 80mm 1/4 ("Classic ARCA-SWISS 38 mm dovetail"; 1/4-20 screw centred): https://arca-swiss-usa.com/products/camera-plate-classic-80-mm-1-4
- Ulanzi, "Arca-Swiss compatibility: F38 plates explained" (38.1mm, 45°): https://www.ulanzi.com/blogs/knowledges/arca-swiss-compatibility-f38-plates ; and "Pin clearance guide" (1/4-20 seating torque 2.5 to 4.0Nm): https://www.ulanzi.com/blogs/knowledges/pin-clearance-prevent-camera-base-damage
- Hejnar Photo Arca-type plates (1.50in wide, 3/8in thick; "with ridge", 1/8in): https://www.amazon.com/Hejnar-Photo-2-750-Plate-Ridge/dp/B00STU8KKA and https://www.amazon.com/Hejnar-Photo-Arca-type-Plate/dp/B00STU8XKM (listings seen via search).
- Kirk PZ-122 compact plate (6061-T6; anti-twist lip): https://www.bhphotovideo.com/c/product/586111-REG/Kirk_PZ_122_PZ_122_Arca_Type_Compact_Quick.html
- Astropix, "Dovetail sizes" (Arca-Swiss 38mm against Vixen 44mm and Losmandy 75mm; measured Arca plates 38.0 to 38.75mm): https://www.astropix.com/wp/dovetail-sizes/
- AeroElectric Connection, tap and clearance drill sizes (1/4-20: F 0.2570in close, H 0.2660in free): http://www.aeroelectric.com/Reference_Docs/Misc_Pdf/Tap_and_Clearance_Drill.pdf
- Engineers Edge, drill and counterbore sizes for socket head cap screws per ASME B18.3 (1/4in: head 0.375in, counterbore 7/16in, 0.250in deep): https://www.engineersedge.com/mechanical,045tolerances/drill_and_counterbore_sizes_14163.htm
- Anoplate, sulfuric acid (Type II) anodize (0.0001 to 0.001in; 67% penetration, 33% growth): https://www.anoplate.com/finishes/sulfuric-anodize/
- Harvey Tool, dovetail cutters (45° included angle, for undercutting, dovetailing and chamfering): https://www.harveytool.com/products/dovetail-cutters---long-reach
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §11 (CNC design for manufacture), cited as R §11; aicad's `machining-parts` numbers for tap drills, thread length and edges.
