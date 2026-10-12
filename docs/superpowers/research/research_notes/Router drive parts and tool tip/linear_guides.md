# Linear guide rails for desktop CNC routers: Hiwin MGN9/12/15 and HGR15/20 catalog data, ratings, preload and stiffness, life, mounting tolerances, friction, clone caveats

Source note (applies to every Hiwin number below). The primary source is the HIWIN GmbH (Germany) "Linear guideways" catalog, read from three manufacturer-catalog mirrors:
- **[H-MG22]** MG series section, edition GW-11-5-EN-2207-K, catalog pp. 92–105, mirrored by DamenCNC: https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf
- **[H-HG23]** HG/QH series section, edition GW-11-6-EN-2302-K, pp. 31–47, mirrored by Almotion: https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf
- **[H-ALL24]** Full catalog, edition GW-11-7-EN-2401-K (154 pp.; general calculation chapter pp. 9–21; its MG and HG tables match the two above), mirrored by Albeco: https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf
- **[H-MG-DE]** Older German MG section (PDF dated 2020), which adds dynamic moments and a screw-torque table, mirrored by Almotion: https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf

The Hiwin Taiwan/USA catalog (G99TE, https://hiwin.com/wp-content/uploads/Linear_Guideway-E.pdf) is over 10 MB, so the fetch tool could not read it. None of its numbers appear here. Where G99TE is often quoted (for example "M3x8 rail screw for MGN12"), the note says which HIWIN GmbH figure confirms or contradicts it.

Symbols used throughout (from the Hiwin drawings): H = assembly height (rail underside A to block top C); H1 = gap from rail mounting surface to block underside; N = rail reference side to block reference side (block overhang); W = block width; B × C = block mounting-hole pattern (across × along travel); B1 = (W−B)/2 edge distance; L1 = steel body length; L = overall block length including end caps and seals; M×l = mounting thread × thread depth; WR, HR = rail width and height; D, h, d = rail counterbore diameter, counterbore depth, through-hole diameter; P = rail hole pitch; E1/E2 = distance from the end hole centre to the rail end. Datum surfaces are A = rail underside, D = rail reference side, B = block reference side, C = block top. Hiwin defines "H" between C and A and "N" between D and B [H-MG22 §3.5.16].

---

## 1. Geometry: rail and carriage dimensions (MGN9/12/15 C & H; HGR15/20 with HGH/HGW)

### Takeaway
HIWIN GmbH's 2022–2024 tables give every dimension needed for exact catalog parts. MGN12 is a 12 × 8 mm rail with M3 holes at 25 mm pitch and an M3 counterbore of Ø6 × 4.5 deep. The MGN12H block is 27 wide × 45.4 long, H = 13, with a 4×M3×3.5 pattern of 20 × 20. HGR15 is 15 × 15 with M4 holes at 60 mm pitch. The HGH15CA block is 34 × 61.4, H = 28, with 4×M4×5 on 26 × 26. One conflict: the rail screw length is M3×10 in the rail table but M3×8 in Hiwin's own torque table.

### Cited Findings

**MGN blocks (Hiwin Table 3.79), all mm, mass kg** — [H-MG22 p.97](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf); identical rows in [H-ALL24](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf) and [H-MG-DE](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf)

| Block | H | H1 | N | W | B | B1 | C | L1 | L | G | Gn (lube port) | M×l | H2 | mass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MGN09C | 10 | 2.0 | 5.5 | 20 | 15 | 2.5 | 10 | 18.9 | 28.9 | — | Ø1.4 | M3×3 | 1.8 | 0.020 |
| MGN09H | 10 | 2.0 | 5.5 | 20 | 15 | 2.5 | 16 | 29.9 | 39.9 | — | Ø1.4 | M3×3 | 1.8 | 0.030 |
| MGN12C | 13 | 3.0 | 7.5 | 27 | 20 | 3.5 | 15 | 21.7 | 34.7 | — | Ø2 | M3×3.5 | 2.5 | 0.030 |
| MGN12H | 13 | 3.0 | 7.5 | 27 | 20 | 3.5 | 20 | 32.4 | 45.4 | — | Ø2 | M3×3.5 | 2.5 | 0.050 |
| MGN15C | 16 | 4.0 | 8.5 | 32 | 25 | 3.5 | 20 | 26.7 | 42.1 | 4.5 | M3 | M3×4 | 3.0 | 0.060 |
| MGN15H | 16 | 4.0 | 8.5 | 32 | 25 | 3.5 | 25 | 43.4 | 58.8 | 4.5 | M3 | M3×4 | 3.0 | 0.090 |

- The H rows share the C rows' H, H1, N, W, B, B1, M×l and H2 in the catalog's merged cells. The thread depth for MGN12 (M3×3.5) is split across two lines in the English text extraction, but the German edition prints it as "M3 × 3,5" in one cell — [H-MG-DE](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf). The MGN block has 4 tapped holes (sizes 7–15); MGN05 has only 2 — [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- MG blocks: "Balls are secured in the block by retaining wire". Block and rail are stainless steel. A grease nipple is available only on MGN15 (others have a Gn port) — [H-MG22 §3.5.2](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- With the optional long-term lubrication unit EL (5 mm per side for MGN09/12): MGN12C L = 44.7 and MGN12H L = 55.4 — [H-MG22 Table 3.85](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- A bottom seal (+U) is available only for sizes 12 and 15. With a bottom seal, the rail's lateral shoulder must not exceed H1 = 2.0 (MGN12) or 3.0 (MGN15) — [H-MG22 Table 3.84](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

**MGN rails (Hiwin Table 3.81), mm** — [H-MG22 p.99](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf)

| Rail | Rail screw (table) | WR | HR | D (cbore Ø) | h (cbore depth) | d (thru Ø) | P (pitch) | Max L | E1/2 min | E1/2 max | Min length | kg/m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MGNR09R | M3×10 | 9 | 6.5 | 6.0 | 3.5 | 3.5 | 20 | 1200 | 5 | 15 | 30 | 0.38 |
| MGNR12R | M3×10 | 12 | 8.0 | 6.0 | 4.5 | 3.5 | 25 | 2000 | 5 | 20 | 35 | 0.65 |
| MGNR15R | M3×12 | 15 | 10.0 | 6.0 | 4.5 | 3.5 | 40 | 2000 | 6 | 34 | 52 | 1.06 |

- **Screw-length conflict.** In the 2022 and 2024 English tables the rail screws are M3×10 (MGN9, MGN12) and M3×12 (MGN15) — [H-ALL24](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf). The older German edition prints the same M3×10/M3×12 in its rail table. But its "tightening torques of fixing screws per ISO 4762-12.9" table lists **MGN09 M3×8, MGN12 M3×8, MGN15 M3×10, all at 2.0 Nm**; MGN07 M2×6 at 0.6 Nm — [H-MG-DE Table 3.88](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf). The often-quoted "M3×8 for MGN12" matches the torque table.
- **Minimum-length conflict.** The German edition gives longer minimum rail lengths (MGN09 50, MGN12 60, MGN15 92) than the 2022 English edition (30 / 35 / 52) — [H-MG-DE](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf) vs [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- Rail length formula (Hiwin F 3.16): **L = (n − 1)·P + E1 + E2** [mm], n = number of mounting holes. "E should not exceed half the distance between the mounting holes (P)" so the rail end stays stable, and E1/2 must lie between E1/2 min and max "so that the mounting hole does not break out". E tolerance is +0.5/−1 mm standard and 0/−0.3 mm for butt-joined rails. Without a stated E, rails are cut symmetric — [H-MG22 §3.5.13](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- Hole cover caps for MGNR09/12/15 are Ø6 × 1.2 mm high (M3). Brass caps for MGNR09 work only with low-head DIN 7984 screws — [H-MG22 Table 3.83](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

**HG blocks (Hiwin Tables 3.6 HGH and 3.8 HGW), mm, mass kg** — [H-HG23 pp.36–38](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf); identical in [H-ALL24](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf)

| Block | H | H1 | N | W | B | B1 | C | L1 | L | K1 | K2 | G | Mounting thread | T | H2 | H3 | mass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HGH15CA (square, top-mount) | 28 | 4.3 | 9.5 | 34 | 26 | 4.0 | 26 | 39.4 | 61.4 | 10.00 | 4.85 | 5.3 | 4×M4×5 | 6.0 | 7.95 | 7.7 | 0.18 |
| HGH20CA | 30 | 4.6 | 12.0 | 44 | 32 | 6.0 | 36 | 50.5 | 77.5 | 12.25 | 6.00 | 12.0 | 4×M5×6 | 8.0 | 6.00 | 6.0 | 0.30 |
| HGH20HA (long) | 30 | 4.6 | 12.0 | 44 | 32 | 6.0 | 50 | 65.2 | 92.2 | 12.60 | 6.00 | 12.0 | 4×M5×6 | 8.0 | 6.00 | 6.0 | 0.39 |
| HGW15CC (flange, top or bottom) | 24 | 4.3 | 16.0 | 47 | 38 | 4.5 | 30 | 39.4 | 61.4 | 8.00 | 4.85 | 5.3 | 4×M5 (T1 8.9, T2 7.0) | 6.0 | 3.95 | 3.7 | 0.17 |
| HGW20CC | 30 | 4.6 | 21.5 | 63 | 53 | 5.0 | 40 | 50.5 | 77.5 | 10.25 | 6.00 | 12.0 | 4×M6 (T1 10.0, T2 9.5) | 8.0 | 6.00 | 6.0 | 0.40 |
| HGW20HC | 30 | 4.6 | 21.5 | 63 | 53 | 5.0 | 40* | 65.2 | 92.2 | 17.60 | 6.00 | 12.0 | 4×M6 | 8.0 | 6.00 | 6.0 | 0.52 |

- *The HGW20HC row leaves C blank in a merged cell under HGW20CC's 40. Hiwin's HGH-HA (C = 50) gets its own value, so HGW-HC keeps C = 40 and only gets longer (K1 grows from 10.25 to 17.60) — [H-HG23 Table 3.8](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf). Verify this against a drawing before relying on it.
- Block type codes: H = high square block, W = flange block, L = low square block. Mounting code A = from above; C = from above or below. Load class S/C/H = average/heavy/super-heavy (HG "C" is the standard length) — [H-HG23 §3.1.3](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Overall L grows with the seal option, e.g. HG_15C: SS 61.4, ZZ 69.0, DD 68.0, KK 75.6. HG_20C: SS 77.5, ZZ 82.5, KK 87.5. HG_20H: SS 92.2, ZZ 97.2 — [H-HG23 Table 3.12](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).

**HG rails (Hiwin Table 3.9, top-mount "R" type), mm** — [H-HG23 p.39](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf)

| Rail | Rail screw | WR | HR | D | h | d | P | Max L | E1/2 min | E1/2 max | Min length | kg/m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HGR15R | M4×20 | 15 | 15.0 | 7.5 | 5.3 | 4.5 | 60 | 4000 | 6 | 54 | 72 | 1.45 |
| HGR20R | M5×20 | 20 | 17.5 | 9.5 | 8.5 | 6.0 | 60 | 4000 (5600 opt.) | 7 | 53 | 74 | 2.21 |

- Bottom-mount "T" rails: HGR15T has M5 tapped holes, 8 deep; HGR20T has M6, 10 deep; same P = 60 — [H-HG23 Table 3.10](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Cover caps: HGR15R Ø7.5 × 1.2 (M4); HGR20R Ø9.5 × 2.5 (M5) — [H-HG23 Table 3.11](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- The same L = (n−1)·P + E1 + E2 rule and the E ≤ P/2 advice apply (Hiwin F 3.2) — [H-HG23 §3.1.10.3](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).

**Reference edges.** "The reference edge is marked by arrows on the top of the rail. For very short rail sections, the marking is on the front side of the rail" — [H-ALL24 §2.7](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf). The datum surfaces (A rail underside, D rail side, B block side, C block top) define H and N — [H-MG22 §3.5.16](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

**Conflicting reseller figures.** One reseller lists MGN12H as C = 4.27 kN, MR 38.4 N·m, MP/MY 37.49 N·m — [lily-bearing (search snippet)](https://www.lily-bearing.com/products/mgn12h2r320z0cm/). A search summary of DamenCNC listings quotes L = 47.6 mm. Both contradict Hiwin's own 3,720 N and L = 45.4 mm — [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf). RS PRO's MGN12H-type block is also listed at 3.72 kN — [RS](https://hkcn.rs-online.com/web/p/linear-guide-blocks/0360812).

### Inferences
- Consistency checks hold for every row: N = (W − WR)/2 (MGN12: (27−12)/2 = 7.5; HGH15: (34−15)/2 = 9.5; HGW15: (47−15)/2 = 16) and B1 = (W − B)/2. So the block is centred on the rail, and a CAD part can be built from {WR, HR, W, H, H1, L1, L, B, C, M×l} alone.
- For a box model: block body z-range = [H1, H] above the rail base; the rail occupies [0, HR]. For MGN12 the block top is 13 − 8 = 5 mm above the rail top, and the block body is 13 − 3 = 10 mm tall.
- Rail-screw choice for aicad: take the thread from the rail table. Choose the length from engagement in the base material. Hiwin itself prints both 8 and 10 mm for MGN12, so length is a design choice, not a catalog constant. Into printed plastic or a heat-set insert, the longer M3×10 helps.
- E rule for aicad: require E_min ≤ E ≤ min(P/2, E_max). E_max (e.g. 20 for MGN12) is the break-out limit, while P/2 (12.5 for MGN12) is Hiwin's stability advice. Example: 12 holes on MGN12 with E = 10 gives L = 11·25 + 20 = 295 mm.

### Gaps
- Hiwin Taiwan G99TE values (MR/MP/MY in kN·m, its rail-bolt lengths and "E standard" values) could not be read (file > 10 MB). Its bolt lengths are not verified here.
- The exact meaning of HG columns K1, K2, H2, H3, T, T1, T2 (lube-port/end-cap geometry and flange thicknesses) is defined only in the catalog drawings, which did not survive text extraction. They are not needed for an envelope model.
- Which block side is the ground reference side B (Hiwin marks the rail with arrows; block marking not found).
- Rail cross-section raceway geometry (groove radii) is not published; model the rail as a WR × HR rectangle with counterbored holes.
- Whether HGW-CC flange blocks bolted from below use a smaller through-bolt was not found in the extracted text.

---

## 2. Load ratings C, C0 and static moments (single block; tandem notes)

### Takeaway
MGN12H: C = 3,720 N, C0 = 5,880 N, M0X (roll) 38.2 N·m, M0Y = M0Z (pitch/yaw) 36.3 N·m. HGH/HGW15C: C = 14,700 N, C0 = 23,470 N, 120/100/100 N·m. HG20C: 27,100 / 36,680 N, 270/200/200 N·m. Every Hiwin C here is for **50 km**. Hiwin publishes no tandem (two blocks touching) moment ratings. Use THK's contact factor fC = 0.81 for two blocks in close contact.

### Cited Findings

**Load ratings and static moments (Hiwin Tables 3.76 / 3.4). C for 50,000 m travel** — MG: [H-MG22 p.95](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf); HG: [H-HG23 p.34](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf); dynamic moments from [H-MG-DE Table 3.81](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf)

| Block | Cdyn [N] | C0 [N] | M0X roll [N·m] | M0Y [N·m] | M0Z [N·m] | Dynamic MX / MY / MZ [N·m] (DE ed.) |
|---|---|---|---|---|---|---|
| MGN09C | 1,860 | 2,550 | 11.8 | 7.4 | 7.4 | 8.0 / 5.0 / 5.0 |
| MGN09H | 2,550 | 4,020 | 19.6 | 18.6 | 18.6 | 12.4 / 11.8 / 11.8 |
| MGN12C | 2,840 | 3,920 | 25.5 | 13.7 | 13.7 | 18.0 / 10.0 / 10.0 |
| MGN12H | 3,720 | 5,880 | 38.2 | 36.3 | 36.3 | 24.0 / 23.0 / 23.0 |
| MGN15C | 4,610 | 5,590 | 45.1 | 21.6 | 21.6 | 37.0 / 18.0 / 18.0 |
| MGN15H | 6,370 | 9,110 | 73.5 | 57.8 | 57.8 | 52.0 / 41.0 / 41.0 |
| HG_15C (HGH15CA / HGW15CC) | 14,700 | 23,470 | 120 | 100 | 100 | — |
| HG_20C (HGH20CA / HGW20CC) | 27,100 | 36,680 | 270 | 200 | 200 | — |
| HG_20H (HGH20HA / HGW20HC) | 32,700 | 47,960 | 350 | 350 | 350 | — |

- The QH (SynchMotion, caged-ball) blocks fit the same HGR rail. QH_15C is 17,940 / 19,860 N, 100/80/80 N·m; QH_20C is 30,000 / 33,860 N — [H-HG23](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Wide-rail MGW alternative (much higher roll capacity): MGW12H is 5,100 / 8,240 N, M0X 102.7, M0Y/M0Z 57.4 N·m. MGW15H is 8,930 / 13,380 N, 299.0 / 122.6 N·m — [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- Definitions: C0 "causes permanent deformation of 0.0001 × ball diameter at the contact point that is loaded the most". M0 is the moment that "corresponds to the maximum possible load on the moving parts by the basic static load rating", defined for MX, MY, MZ. Cdyn is for 50 km (HG, QH, EG, CG, MG…) or 100 km (RG/QR roller series). Conversion: **Cdyn,50 = 1.26 × Cdyn,100** (ball), 1.23 (roller) — [H-ALL24 §2.3](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- THK also rates ball guides at 50 km and rollers at 100 km. It converts per ISO 14728-1 with C100 = C50/1.26 (balls) and C50/1.23 (rollers) — [THK A1-67](https://tech.thk.com/en/products/pdf/en_a01_067.pdf).
- HG blocks have "equal load ratings in the radial, reverse radial and lateral directions" (45° four-row contact) — [Hiwin USA HG block page (search snippet)](https://motioncontrolsystems.hiwin.com/en-us/configurator/hg-series-block). The HG catalog adds that "due to the 45° arrangement of the ball tracks, the HG series can take loads from all directions equally" — [H-HG23 §3.1.1](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Contact factor when blocks are mounted in close contact (multiply C and C0): 2 blocks 0.81; 3: 0.72; 4: 0.66; 5: 0.61; ≥6: 0.6; normal use 1 — [THK Table 11, A1-69](https://tech.thk.com/en/products/pdf/en_a01_067.pdf).
- Static safety: **fSL = C0/P** and **fSM = M0/M**. Recommended minimum is 1.25–3.0 for normal load and 3.0–5.0 with jolting and vibration. Hiwin notes the load capacity "is often restricted – not by its load-bearing strength, but by the screw connection" and recommends checking it per VDI 2230 — [H-ALL24 §2.3.3, Table 2.1](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).

### Inferences
- Moment naming map: Hiwin GmbH's M0X/M0Y/M0Z (X = travel axis) are G99TE's MR (roll) / MP (pitch) / MY (yaw), and THK's MC (roll) / MA (pitch) / MB (yaw). Because M0Y = M0Z in every Hiwin row, pitch-vs-yaw mix-ups do not change any number.
- To compare a 100 km-rated guide (some other makers, per the Hiwin/THK notes) with Hiwin, multiply its C by 1.26. Example: MGN12H's 3,720 N equals about 2,952 N on a 100 km basis.
- Tandem/paired blocks: with two blocks on one rail at centre distance d, a pitch or yaw moment M becomes a force couple of ±M/d per block (the same geometry as Hiwin's Table 2.3 load-distribution formulas, §4). So the allowable M ≈ C0·d/fSL is far above a single block's M0Y once d exceeds about one block length. Roll (M0X) does not scale with d; only a second rail fixes it. All of this is inferred, not a published tandem rating.
- A single MGN rail is roll-weak: M0X = 38.2 N·m for MGN12H against 120 N·m for HG15. Desktop-router axes should use two rails, or MGW/HGR, wherever cutting forces act with an offset.

### Gaps
- Hiwin's published tandem or double-block moment ratings were not found. THK lists "double block" MA/MB values in its model tables, but THK's HSR/SR/RSR pages hide their tables behind an interactive viewer and returned no data.
- THK HSR15/HSR20, SR15, RSR12 and PMI MSA/MSB ratings were not obtained, so there is no cross-brand table. One RS listing shows THK HSR15C1SSC1 at C = 10.9 kN (search-snippet title only) — [RS](https://sg.rs-online.com/web/p/linear-guide-blocks/2175216).

---

## 3. Preload classes, what they mean, and stiffness per class

### Takeaway
MGN: **ZF** = 4–10 µm clearance; **Z0** = 0–3 µm, "reduced play to very light preload"; **Z1** = light preload, 0–0.02·C. HG: **Z0** = 0–0.02·C; **ZA** = 0.05–0.07·C; **ZB** > 0.1·C. Hiwin publishes **radial** stiffness only. MGN12H is 63 N/µm (Z0) and 81 N/µm (Z1). HG15C is 196 / 365 / 483 N/µm (Z0/ZA/ZB). HG20C is 232 / 460 / 678 N/µm. Going from light to medium preload roughly doubles stiffness; ZB gives about 2.5–2.9×.

### Cited Findings
- MGN/MGW preload classes: ZF "slight backlash: 4 – 10 μm" (accuracy C, H; not for size 5 or for paired rails); Z0 "reduced play to very light preload: 0 – 3 µm" (C–P); Z1 "light preload: 0 – 0.02 Cdyn" (C–P) — [H-MG22 Table 3.75](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf). The German edition words Z0 as "Spielfrei: sehr leichte Vorspannung" (play-free, very light preload) — [H-MG-DE](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf).
- HG/QH preload classes: ZO slight preload 0–0.02 Cdyn (constant load direction, little vibration, less accuracy; e.g. transport, X-Y axes of industrial machines). ZA medium preload 0.05–0.07 Cdyn (high accuracy; machining centres, Z axes of industrial machines). ZB high preload over 0.1 Cdyn (high rigidity, vibration and jolting; machining centres, milling machines) — [H-HG23 Table 3.3](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf). "The curve shows that the rigidity doubles at high preload" — [H-HG23 §3.1.6](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Deflection formula (Hiwin F 3.1 / F 3.15): **δ = P / k**, with δ [µm], P operating load [N], k rigidity [N/µm] — [H-HG23](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf), [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

**Radial rigidity, N/µm (Hiwin Tables 3.77 MGN, 3.5 HG)** — [H-MG22 p.96](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf), [H-HG23 p.35](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf)

| Block | ZF | Z0 | Z1 / ZA | ZB |
|---|---|---|---|---|
| MGN09C | n/p | 37 | 48 (Z1) | — |
| MGN09H | n/p | 56 | 73 (Z1) | — |
| MGN12C | n/p | 44 | 56 (Z1) | — |
| MGN12H | n/p | 63 | 81 (Z1) | — |
| MGN15C | n/p | 57 | 74 (Z1) | — |
| MGN15H | n/p | 87 | 113 (Z1) | — |
| HG_15C | — | 196 | 365 (ZA) | 483 |
| HG_20C | — | 232 | 460 (ZA) | 678 |
| HG_20H | — | 300 | 611 (ZA) | 824 |
| QH_15C | — | 174 | 292 (ZA) | 384 |
| QH_20C | — | 221 | 396 (ZA) | 542 |

(n/p = not published; ZF has clearance, so its stiffness is undefined near zero load.)

- MGW radial rigidity for comparison, Z0/Z1: MGW12H 89/114, MGW15H 113/145 N/µm — [H-MG22 Table 3.78](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).
- For roller guides, Hiwin warns: "For smaller size models, preload is not recommended above ZA to avoid preload-related reductions in service life". Its chart shows rigidity and friction rising and lifetime falling from Z0 to ZB (RG series section) — [H-ALL24](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- THK: "when a moment is given or a preload is applied to increase rigidity, the frictional resistance increases" — [THK B0-15](https://tech.thk.com/en/products/pdf/en_b00_015.pdf).
- A generic Korean miniature guide (BSQ "MCM/AM") specifies radial clearance as K1 (normal) −2 to +2 µm for sizes 5–15. K2 (light preload) is −4 to 0 µm for sizes 5–9, −6 to 0 µm for size 12 and −10 to 0 µm for size 15 (typical, non-Hiwin vendor) — [BSQ Miniature Guide catalog, B-4](https://pibsales.com/wp-content/uploads/2024/03/BBSQ_Minature-Guide-1.pdf).

### Inferences
- Stiffness ratios from the table: MGN Z1/Z0 ≈ 1.27–1.30 (MGN12H 81/63 = 1.29). HG15C ZA/Z0 = 1.86 and ZB/Z0 = 2.46. HG20C ZA/Z0 = 1.98 and ZB/Z0 = 2.92. For aicad, treat k(class) as a lookup table, not a formula.
- Direction: HG blocks have equal load ratings in all four directions (45° contact), so a first-order model can use k_reverse-radial ≈ k_lateral ≈ k_radial. This is **typical/assumed, not published by Hiwin**. Flag it as unverified in any check that depends on it.
- Worked deflection: 300 N on one MGN12H gives δ = 300/63 = 4.8 µm (Z0) or 300/81 = 3.7 µm (Z1). 1000 N on HG15C gives 5.1 µm (Z0), 2.7 µm (ZA) or 2.1 µm (ZB). For a desktop router, guide deflection is small next to frame and printed-part compliance. MGN ZF clearance (4–10 µm) is play, not compliance, and shows directly as tool-tip backlash under reversing cutting loads.
- Suggested router defaults: MGN Z0 or Z1; HG Z0 or ZA. Avoid MGN ZF on cutting axes, and avoid ZB on light printed frames, because ZB needs much tighter mounting (§5) and costs friction and life.

### Gaps
- No manufacturer source found giving **reverse-radial or lateral** stiffness in N/µm for MGN or HG. Hiwin tables are radial only. THK, NSK and Bosch Rexroth publish deflection charts, which were not obtained.
- No published stiffness for MGN ZF.

---

## 4. Life calculation: formulas, factors, equivalent loads, worked example

### Takeaway
Hiwin (ball series including MG and HG): **L = (fh·ft·C / (fw·P))³ × 50 km**. THK: **L10m = (α·C/PC)³ × 50 km** with α = fH·fT·fC/fW, which is the same thing. Life in hours is Lh = L/(v·60) (L in m, v in m/min). Per-block loads come from Hiwin's lever-arm formulas, and varying loads combine as a cubic mean. Example: an MGN12H carrying 300 N at fw 1.5 lasts about 28,000 km, roughly 94,000 h at a 5 m/min average.

### Cited Findings
- Nominal life, ball series (Hiwin F 2.2): **L = (Cdyn/P)³ × 50 km**. Roller series RG/QR (F 2.3): L = (Cdyn/P)^(10/3) × 100 km. L [km], Cdyn [N], P dynamic equivalent load [N]; L is the distance 90 % of a group reaches without pitting — [H-ALL24 §2.4](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- With factors (Hiwin F 2.4): **L = (fh × ft × Cdyn / (fw × P))³ × 50 km** — [H-ALL24 §2.4.2.2](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- fh (hardness): Hiwin raceways are 58 HRC, so fh = 1.0. Lower hardness multiplies both C and C0 by fh from a chart. ft (temperature): standard rails work from −10 to 80 °C ambient; above 100 °C multiply C and C0 by ft. The extracted chart labels pair 80/100/150/200/250 °C with 1.0/0.9/0.8/0.7/0.6. SE (steel deflector) blocks are needed up to 150 °C — [H-ALL24](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- fw (load factor) per Hiwin Table 2.2:

| Load type | Speed | fw |
|---|---|---|
| No jolting or vibration | ≤ 15 m/min | 1.0–1.2 |
| Normal load | 15–60 m/min | 1.2–1.5 |
| Minor jolting | 60–120 m/min | 1.5–2.0 |
| Jolting and vibration | > 120 m/min | 2.0–3.5 |

  For short strokes (stroke < 2 × block length) "the calculated load factor must be doubled" — [H-ALL24 Table 2.2](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- THK's equivalent formulas: L10 = (C/PC)³ × 50 [km] for balls and (C/PC)^(10/3) × 100 for rollers. Modified life L10m uses α = fH·fT·fC/fW. fH = 1.0 for raceway hardness 58–64 HRC. Apply fT above 100 °C; non-high-temperature types should run at ≤ 80 °C. fC per Table 11 (§2). THK fW: faint vibration, V ≤ 0.25 m/s: 1–1.2; weak, 0.25–1 m/s: 1.2–1.5; medium, 1–2 m/s: 1.5–2; strong, > 2 m/s: 2–3.5. "These nominal life formulas may not apply if the length of the stroke is less than or equal to twice the length of the LM block." — [THK A1-67 to A1-70](https://tech.thk.com/en/products/pdf/en_a01_067.pdf).
- Life in hours: Hiwin F 2.6: **Lh = L / (v × 60) = (Cdyn/P)³ × 50,000 / (v × 60)** [h], with L in m and v in m/min — [H-ALL24 §2.4.3](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf). THK: **Lh = L10 × 10⁶ / (2 × ℓs × n1 × 60)** [h], with ℓs = stroke [mm] and n1 = reciprocations per minute — [THK A1-68](https://tech.thk.com/en/products/pdf/en_a01_067.pdf).
- Per-block load, 2 rails × 2 blocks (Hiwin Table 2.3), with W = payload weight, F = external force, c = rail spacing, d = block spacing, and a, b = offsets of F from the centre:
  P1 = W/4 + F/4 + F·a/(2c) + F·b/(2d); P2 = W/4 + F/4 + F·a/(2c) − F·b/(2d); P3 = W/4 + F/4 − F·a/(2c) + F·b/(2d); P4 = W/4 + F/4 − F·a/(2c) − F·b/(2d).
  Acceleration over time t1 to speed vc, with the centre of gravity at height l (Table 2.4): P1 = P3 = W/4 + ½·(W/g)·(vc/t1)·(l/d); P2 = P4 = W/4 − ½·(W/g)·(vc/t1)·(l/d). Braking is the same with t3 and the signs swapped — [H-ALL24 Tables 2.3–2.4](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- Varying loads (Hiwin Table 2.5): stepwise **Pm = ∛((1/L)·Σ Pn³·Ln)**; uniform change Pm = (Pmin + 2·Pmax)/3; sinusoidal Pm = 0.65·Pmax — [H-ALL24 §2.5.2](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).

### Inferences
- **Equivalent load from moments on a single block (inferred method, typical):** M0 is by definition the moment that loads the most-stressed contact like C0 does. So C0/M0 is a force-per-moment conversion: P_eq ≈ |Fradial or reverse| + |Flateral| + (C0/M0X)|MX| + (C0/M0Y)|MY| + (C0/M0Z)|MZ|. This matches the "equivalent factor" (K = C0/M0) method other makers publish, but the formula itself was **not** found in the Hiwin GmbH text. The 4-block geometry formulas above avoid it whenever two rails × two blocks are used.
  - Example: one MGN12H with Fz = 200 N and a roll moment MX = 5 N·m gives P_eq ≈ 200 + (5880/38.2)·5 = 200 + 770 ≈ 970 N. Moment dominates, so do not run a single narrow block under offset loads.
- **Worked example A (MGN12H, router Y/Z axis):** P = 300 N per block, fw = 1.5 (normal load, 15–60 m/min), fh = ft = 1. L = (3720/(1.5·300))³ × 50 = (8.27)³ × 50 ≈ 28,200 km. At a 5 m/min average, Lh = 28.2×10⁶ m / (5·60) ≈ 94,000 h. Static safety fSL = 5880/300 = 19.6, far above the 3–5 needed with vibration.
- **Worked example B (HGH15CA):** P = 1000 N, fw = 1.5 gives L = (14700/1500)³ × 50 = 9.8³ × 50 ≈ 47,000 km; fSL = 23.47.
- For desktop routers, life almost never limits sizing. The binding checks are static safety under crash or plunge loads, moment capacity (§2), deflection (§3), and mounting accuracy (§5). Apply the short-stroke doubling of fw for Z axes whose stroke is under 2 × block length (e.g. under ~91 mm for MGN12H).

### Gaps
- Hiwin's published moment-to-equivalent-load formula (if any, in G99TE) was not read. The equivalent-factor method above is inferred.
- No source for router-specific duty-cycle or cutting-force data (out of scope for this note).

---

## 5. Mounting-surface requirements: rail parallelism, height difference, flatness, shoulders (machined vs printed)

### Takeaway
Hiwin's limits for two parallel rails are tight. For MGN12, rail-to-rail parallelism P ≤ 9 µm (ZF/Z0) or 5 µm (Z1). Height difference S1 = a·K with K = 1.0×10⁻⁴ (Z0) or 0.24×10⁻⁴ (Z1), i.e. 10 µm or 2.4 µm over 100 mm spacing. Flatness ≤ 0.050 mm/200 mm, halved for Z1 or several rails. HG15/20 allow more: P = 25 µm (Z0) and K = 2.6×10⁻⁴. A printed surface cannot meet these directly. Rails need a machined or extruded datum, or a loose-preload (ZF/Z0) block plus an alignment procedure.

### Cited Findings
**MG series (Hiwin Tables 3.88–3.90)** — [H-MG22 pp.103–104](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf)

| Size | Parallelism P [µm] ZF / Z0 / Z1 | K (S1 = a·K) ZF / Z0 / Z1 | Mounting-surface flatness (ZF/Z0) |
|---|---|---|---|
| MG_09 | 4 / 4 / 3 | 0.7e-4 / 0.7e-4 / 0.12e-4 | 0.035/200 |
| MG_12 | 9 / 9 / 5 | 1.0e-4 / 1.0e-4 / 0.24e-4 | 0.050/200 |
| MG_15 | 10 / 10 / 6 | 1.2e-4 / 1.2e-4 / 0.40e-4 | 0.060/200 |

- "The values in the table apply to preload classes ZF and Z0. For Z1 or if more than one rail is mounted on the same surface, the table values must be at least halved." S1 [mm] = a [mm, rail spacing] × K (F 3.17) — [H-MG22](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

**HG series (Hiwin Tables 3.16–3.17)** — [H-HG23 p.46](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf)

| Size | Parallelism P [µm] Z0 / ZA / ZB | K Z0 / ZA / ZB |
|---|---|---|
| HG/QH_15 | 25 / 18 / — | 2.6e-4 / 1.7e-4 / — |
| HG/QH_20 | 25 / 20 / 18 | 2.6e-4 / 1.7e-4 / 1.0e-4 |

- Shoulder heights and corner radii. MGN12: max edge radius r1 0.3 (rail) and r2 0.4 (block); rail shoulder H1 1.7; block shoulder H2 4. MGN09: 0.2 / 0.3 / 1.7 / 3. MGN15: 0.5 / 0.5 / 2.5 / 5 — [H-MG22 Table 3.91](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf). HG_15: r ≤ 0.5, rail shoulder 3.0, block shoulder 4.0, clearance under block 4.3. HG_20: r ≤ 0.5, 3.5, 5.0, 4.6 — [H-HG23 Table 3.18](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- Rail screw tightening torques (ISO 4762-12.9): M3 on MGN09/12/15 at 2.0 Nm; M2 on MGN07 at 0.6 Nm — [H-MG-DE Table 3.88](https://www.almotion.nl/wp-content/uploads/2020/01/MG_Hiwin-1.pdf). For HG the 2024 catalog points to the assembly instructions: "Insufficient tightening of the fixing screws severely affects the accuracy" — [H-ALL24 §2.8.5](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- Mounting guidance:
  - With strong vibrations, jolting or lateral forces, "guideways and blocks may shift". Mount against reference edges with clamps on both sides (clamping plate, clamping screws, terminal blocks or needle rollers).
  - Without a reference edge, align the reference rail to a temporary edge or to a straightedge with a dial gauge. Then align the follower rail by running a plate fixed on two reference-rail blocks and one follower block while tightening the follower's screws.
  - Rails "that are not pressed against a contact surface may have greater tolerances in terms of straightness".
  — [H-ALL24 §2.7–2.8](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf)
- Block-to-rail running accuracy (the guide itself): MG class C is ±0.04 mm on H and ±0.04 on N; class H is ±0.02 / ±0.025; class P is ±0.01 / ±0.015. Parallelism of block travel over a 200–250 mm rail is C 16 µm, H 10 µm, P 5 µm — [H-MG22 Tables 3.86–3.87](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf). HG15/20 class C is ±0.1 on H and N; class H is ±0.03; class P (assembled) is 0/−0.03 — [H-HG23 Table 3.15](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).
- FDM warpage studies report flatness/warpage errors of order 0.2–1.5 mm on test parts (e.g. ~0.32 mm best-case after optimisation; 0.223–1.463 mm depending on chamber temperature). This is search-summary level only, and which study gives which value was not verified — [Polimi RCIM 2018](https://re.public.polimi.it/bitstream/11311/1048317/4/RCIM-2018%20postprint%20%281%29.pdf), [ETASR](https://mail.etasr.com/index.php/ETASR/article/download/9762/4637/43319).

### Inferences
- Numbers aicad can check (two rails at spacing a):
  - MGN12, Z0: parallelism ≤ 9 µm, ΔH ≤ 1.0e-4·a (a = 300 mm gives 30 µm), flatness ≤ 50 µm/200 mm (25 µm if two rails share the surface).
  - MGN12, Z1: 5 µm, 0.24e-4·a (a = 300 gives 7.2 µm), 25 µm/200 mm.
  - HG15, Z0: 25 µm, 2.6e-4·a (a = 300 gives 78 µm).
  - HG15, ZA: 18 µm, 1.7e-4·a (a = 300 gives 51 µm).
- Machined vs printed: even the loosest case (MGN12 Z0, 50 µm per 200 mm) is around an order of magnitude below the FDM warpage figures above. So rails should not sit directly on a printed surface. Mount them on aluminium extrusion (milled face), a machined or ground plate, or steel bar. Printed parts belong in the load path *between* rail carriers (with shims or epoxy-levelling if needed), not as the rail datum. Prefer ZF/Z0 (MGN) or Z0 (HG) when the mount is not machined, because their K and P allowances are 2–4× larger than Z1/ZB. This is an inference from the Hiwin tables; it needs a measured check on the user's printer.
- Model printed reference shoulders with Hiwin's height limits (MGN12 rail shoulder ≤ 1.7 mm, and ≤ H1 = 2.0 with bottom seals) and corner-radius limits (relief or chamfer ≤ 0.3 mm) so the rail seats flat.

### Gaps
- No manufacturer statement directly on 3D-printed mounting surfaces was found. The printed-surface conclusion is inferred.
- No source quantifies how much life or preload a given mounting error costs (Hiwin only gives the limits).

---

## 6. Friction: rolling friction coefficient and seal drag

### Takeaway
Use **F = µ·W + S**. THK gives µ = 0.002–0.003 for its ball LM guides (HSR, SSR, SRS, RSR…). Hiwin's 2024 catalog says "about 0.004, depending on the series". Seal drag S dominates when the load is below about 10 % of C. Published seal values for miniature blocks are about 0.6 N (size 12) and 1.2 N (size 15). That figure is typical, from a non-Hiwin vendor.

### Cited Findings
- Hiwin F 2.8: **F = µ × W + S**, with F frictional force [N], µ friction coefficient, W load [N], S frictional resistance (seals + grease) [N]. "In general, the friction coefficient is about 0.004, depending on the series. If the load is only 10% or less of the basic dynamic load rating, most of the frictional resistance is generated by the wipers and by the grease and friction between the rolling elements" — [H-ALL24 §2.6.1](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf).
- THK Table 4 friction coefficients (µ): LM Guide SHS, SSR, SRS, HSR, NR/NRS, RSR **0.002–0.003**; SRG, SRN (roller) 0.001–0.002; linear bushing 0.001–0.003; cross-roller 0.001–0.0025. Rolling friction is "1/20 to 1/40 that of a sliding guide". µ rises with applied-load ratio P/C (Fig. 7 plots µ from 0 to 0.015 over P/C = 0–0.2) and with preload — [THK B0-15](https://tech.thk.com/en/products/pdf/en_b00_015.pdf).
- Seal resistance per block, generic miniature guide (BSQ AM series): size 12 is 0.59 (AM/AML) and 1.1 (wide AMW); size 15 is 1.18 (AM) and 1.3 (AMW); size 9 is 0.2 / 0.8. The table prints no unit; N is inferred from magnitude (≈ 60 gf and 120 gf). **Typical, non-Hiwin** — [BSQ Miniature Guide B-4, Table 2](https://pibsales.com/wp-content/uploads/2024/03/BBSQ_Minature-Guide-1.pdf).
- A search snippet attributes "seal resistance 2.00 N" to THK HSR15A with UU seals (reseller page, not verified) — [IMS Supply](https://www.imssupply.com/catalog/thk/hsr-15a.html). Misumi pages (search snippets) quote miniature sliding resistance "approx. 0.5 N" for H = 10 and "approx. 1.2 N or lower" for standard types; the pages returned 403 and could not be checked — [Misumi](https://vn.misumi-ec.com/vona2/detail/110300046230/).
- Seal options lengthen blocks and add drag. HG offers SS standard, SSL "smooth running seal without scraper", ZZ, DD (double), KK and others — [H-HG23 §3.1.11](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf).

### Inferences
- Router drive-force budget per axis: F_guides ≈ Σblocks (µ·W_i + S_i). Example: 4 × MGN12H carrying 100 N total gives 0.003·100 + 4·0.6 ≈ 2.7 N. Seals dominate, so the 0.002 vs 0.004 µ disagreement barely matters at these loads. For HG15 use S ≈ 1–2 N per block (typical, unverified).
- Preload raises friction (THK, Hiwin RG chart). Z1/ZA blocks will measure higher S than Z0. No numeric preload-to-drag relation was found.

### Gaps
- Hiwin's own per-size seal resistance table (if G99TE has one) was not read. There are no verified HG15/HG20 or MGN seal-drag values from Hiwin or THK.

---

## 7. Unbranded "MGN" clone quality caveats

### Takeaway
Only forum-level evidence exists. Clones commonly ship coated in preservative that must be cleaned off and replaced with real grease. Their machining finish is visibly worse, and some bind slightly along the length even after cleaning. Preload consistency varies. Hiwin's catalog figures (ratings, stiffness, Z-class tolerances) should **not** be assumed for unbranded blocks.

### Cited Findings
- Duet3D forum thread on MGN12 clones:
  - One user found a cloned MGN12 "ever so slightly binding randomly along the length" even after thorough cleaning and relubrication, unlike genuine HIWIN. Choosing a medium-preload clone gave "no play".
  - Another poster saw under a microscope that a cheap clone's "ball guide hole in the back was drilled from both sides". Robotdigg clones (SUS440C) were called "better quality clones of the hiwin rails".
  - One user swapped the clone's balls for "3/32inch chrome steel balls" (≈ 2.38 mm) and reported "play-free and clean running".
  - Owners must "clean them of there protective coating and then re-grease them before they fit them to the printer".
  — [Duet3D forum](https://forum.duet3d.com/post/92854)
- Reseller and practitioner notes (search snippets, not fetched): factory shipping oil "is not a lubricant" and must be removed; higher-preload rails (Z1) especially need regular regreasing; carriages are matched to their rails and "are not interchangeable" — [DREMC / LDO linear rails support](https://support.dremc.com.au/support/solutions/articles/51000340319-ldo-motors-linear-rails). Factory ball sizing matches the block to the specified preload, so taking blocks apart risks lost or misplaced balls — [iFixit MGN guide (snippet)](https://www.ifixit.com/Guide/MGN+Linear+Guide/143887).
- Genuine Hiwin MG blocks keep their balls with a retaining wire. Hiwin offers interchangeable (unassembled) blocks and rails only in defined accuracy classes — [H-MG22 §3.5.2, §3.5.6](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf).

### Inferences
- For aicad checks on unbranded rails, consider derating C/C0 and moment ratings by a safety margin (e.g. fSL ≥ 3–5 instead of 1.25–3). Treat stiffness as "Z0-or-worse" and flag a possible 5–10 µm (ZF-like) play. These are engineering judgements, not sourced numbers.
- Unbranded blocks may not keep their balls when slid off the rail, so a design that needs blocks removed during assembly should include a rail-end loading arbor or avoid removal.

### Gaps
- No systematic measurement (published test or study) of clone preload, play, running parallelism or load capacity was found. Evidence is anecdotal forum posts.
- No source documented clone ball diameters, hardness or raceway geometry versus Hiwin.
