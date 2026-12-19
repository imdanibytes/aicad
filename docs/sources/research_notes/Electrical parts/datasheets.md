# Datasheet values read from the maker PDFs (W3, 2026-10-23)

The cloud environment's network policy denies the maker hosts, so these PDFs were fetched with curl on the user's own server (theaiserver, `/home/user/projects/w3-datasheets/pdf/`), rendered, and read there. The values below are that reading, as returned. Sources:
- Mean Well LRS-350, LRS-600, RSP-500, SE-600, LRS-50 SPEC sheets: meanwell.com (`https://www.meanwell.com/Upload/PDF/<SERIES>/<SERIES>-SPEC.PDF`).
- Omron D2HW and D2F: omronfs.omron.com (`/en_US/ecb/products/pdf/en-d2hw.pdf`, `en-d2f.pdf`).
- Leadshine DM556 user's manual V1.0: a Shopify CDN copy (`cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf`).
- StepperOnline DM556T manual: a LinuxCNC forum mirror (`forum.linuxcnc.org/media/kunena/attachments/25467/DM556T.pdf`); DM542T: `stepperonline.co.uk/download/DM542T.pdf`.

Page numbers are PDF page indices from 1; mm unless stated. **read by eye** marks a value scaled off a drawing or curve. Blank: the PDF doesn't state it.

## Mean Well supplies

None of the five SPEC sheets give the terminal block's wire range or torque (they point to the installation manual, not fetched). Each derating curve is load against ambient only; input voltage is a separate "Static Characteristics" curve, so the ambient curve holds for 115 and 230VAC unless noted. Hole positions are from the drawing's left end, the terminal-block end.

### LRS-350 (file date 2025-09-12)
- Derating (p3): (-25°C, 100%) → (50°C, 100%) → (70°C, 60%). The 50°C knee is on a labelled tick; 60% at 70°C read by eye.
- Low line (p3): (90VAC, 80%) → (100VAC, 100%), 100% to 264VAC (read by eye).
- Outline 215 × 115 × 30 (p2 table, p4 drawing, case 207A, ±1).
- Holes (p4): bottom 4 × M4, L = 3, at x = 32.5 and 182.5 (150 apart), rows 32.5 and 82.5 across the 115 width (50 apart). Both long sides 4 × M4 in total, L = 5, at x = 32.5 and 182.5, 12.5 up from the base.
- Terminals: 9-position strip (1-3 AC/L, AC/N, FG; 4-6 −V; 7-9 +V), pitch drawn 9.5 (8 on the lower pins). Wire range, torque: blank.

### LRS-600 (file date 2025-09-12)
- Derating (p3): others (-20°C, 100%) → (45°C, 100%) → (65°C, 60%); 5V model knee at 40°C. Knees and the 60% level on dashed guide lines.
- Low line (p3): (90VAC, 80%) → (100VAC, 100%) (read by eye).
- Outline 225 × 124 × 41 (p2, p4, case 292).
- Holes (p4): bottom 4 × M4, L = 3, at x = 33.5 and 183.5 (150 apart), rows 37.5 and 87.5 from one long edge. Sides 8 × M4 (4 per side), L = 6, at x = 26.7 and 186.7 (160 apart), rows 13 and 31 up.
- Terminals: 9-position strip as the LRS-350, pitch 9.5 and 8.

### RSP-500 (file date 2025-09-26)
- Derating (p3): (-30°C, 100%) → (50°C, 100%) → (70°C, 50%); 50% read by eye.
- Low line (p3): (85VAC, 80%) → (100VAC, 100%) (read by eye).
- Outline 230 × 127 × 40.5 (p2, p3, case 226A, ±1).
- Holes (p3): bottom 5 × M4, L = 4: corners at x = 39.3 and 199 (159.7 apart), 19 and 108 from one long edge; a fifth at x = 88, 69 from that edge. Sides 4 × M4 per side, L = 5, at x = 40 and 210 (170 apart), rows 12.5 and 30.5 up.
- Terminals: TB1 AC in, 3 positions (pitch 9.5, 8.2); TB2 DC out, 6 positions (1-3 −V, 4-6 +V; pitch 9.2, 11); CN100 HRS DF11-04DP-2DS.

### SE-600 (file date 2024-09-30)
- Derating (p2): (-20°C, 100%) → (40°C, 100%) → (60°C, 60%); 60% read by eye.
- Low line (p2, switch-selected 115/230): others about 92% at 90 (180)VAC to 100% at 100 (200)VAC; 5V 80% to 100% (read by eye).
- Outline 247 × 127 × 63.5 (p1, p2, case 926A); terminal blocks stand 14 proud at the input end, 17 at the output end.
- Holes (p2): none in the base; each long side 4 × M3, L = 4, on lines 11 and 231 from the input end (220 apart), rows 30 and 50 from one face edge (the two side views are drawn mirrored).
- Terminals: output 6 positions (1-3 +V, 4-6 −V; 13 and 10 dimensioned); input 3 (10 and 8.2).

### LRS-50 (file date 2025-04-07)
- Derating (p3): 230VAC (-30°C, 100%) → (50°C, 100%) → (70°C, 60%); 100VAC only: (-30°C, 75%) → (-25°C, 100%); 100VAC for 5V: knee at 40°C. Knees read by eye, on ticks.
- Low line (p3): (85VAC, 80%) → (100VAC, 100%) (read by eye).
- Outline 99 × 82 × 30 (p2, p4, case 239A).
- Holes (p4): bottom 2 × M3, L = 3.0, at x = 20.5 and 75.5 (55 apart), 40.5 from one long edge, and a Ø3.5 hole 4.5 from the terminal end near the far edge. Side 2 × M3, L = 5, at x = 10 and 84 (74 apart), 15 up; a Ø3.5 hole 6.5 from the end.
- Terminals: 5-position strip (1 AC/L, 2 AC/N, 3 FG, 4 −V, 5 +V), pitch 9.5 and 8.

## Stepper drivers

None of the three manuals gives a terminal pitch or wire range (P1 and P2 pin functions only).

- **Leadshine DM556** (p3, Figure 1): 118 × 75.5 × 34 (118 over the side ears). Base 4 × Ø3.5, 112 apart lengthwise, rows 25.3 and 47.8 from one long edge (22.5 apart). Side mounting (recommended): open slots 4.5 wide in the end ears, 9.25 from the top face, 112 apart.
- **StepperOnline DM556T** (p4, Figure 1, §2.3): the same drawing: 118 × 75.5 × 34, the same holes and slots; about 300g.
- **StepperOnline DM542T** (p4, Figure 1): 118 × 75.5 × 25.5 as drawn (lower than the DM556's 34: check against a unit); base holes as the DM556; side slots 4.5 wide, 14 up from the base face, 112 apart.

## Omron switches

- **D2HW** (p6, p8; ±0.2 unless stated): body 13.3 × 5.3; height 6.5 for the post and M3-screw models (-B, -E, -C), 7 for -A. -C adds an ear, 18.5 overall. No through-holes: -A base-mounts; -B (long post) and -E (short post) have moulded posts Ø2.6±0.05, 8±0.1 apart, 3 below the body top, into Ø2.4 (+0.1/0) holes 1.5 min deep (-E) or 5 min (-B), post length 5 (-B) or 1.5 (-E); -C a Ø3 (0/−0.1) post and an M3 hole Ø3.3±0.15 in the ear, 13±0.1 apart (mating: a Ø3 (+0.1/0) hole 1.5 min deep and an M3 tap).
- **D2F** (p3-p5): 2 × Ø2 (+0.12/0) through holes, 6.5±0.15 apart, M2 screws; 5 from the hole axis to the housing top (p4); overall height about 6.5, read by eye (not dimensioned); body 12.7 × 5.8±0.15; default tolerance ±0.4.
