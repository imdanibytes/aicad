# Bought-in hardware dimensions for hobby 3D-printed mechanisms (aicad catalog notes)

Conventions. "PRIMARY" = read by me from a manufacturer catalog/datasheet/standard table (PDF fetched and parsed or viewed). "VENDOR" = marketplace/retailer page. "SEARCH-SUMMARY" = only the WebSearch summary was available (page itself blocked or not fetched); treat as unverified. All dimensions in mm unless stated. Retrieved 2026-10-10.

---

## 1. NEMA 17 steppers (plus NEMA 14 and 23)

### Takeaway
The NEMA 17 mechanical interface is stable across makers: 42.3 square, 31 square M3 hole pattern, a 22 mm pilot boss 2 mm high, 5 mm shaft with a 24 mm length and a 15 mm-long, 4.5 mm-across-flats D-cut. Body length is the only large variable: Moons lists 25.3/34.3/39.8/48.3/62.8 mm maxima and Leison/Hanpose lists 28/34/40/48 mm. Both primary drawings give the flat as 15 mm long, not the "20 mm" in the brief.

### Cited Findings

**NEMA 17 (Moons MS17HD, primary dimensional drawing, p.37; Leison/Hanpose 17HS, primary catalog drawing)**

| Feature | Moons MS17HD | Leison/Hanpose 17HS | Source |
|---|---|---|---|
| Faceplate square | 42.3 | 42.3 max | [Moons p.37](https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf); [Hanpose p.1](https://baa.vn/document/17hs-series-hanpose-dong-co-buoc-2-pha-lai-6877-catalog1.pdf) |
| Mounting hole square | 31 (square, 4 holes) | 31 +-0.1 | same |
| Mounting thread | 4x M3, depth 4.5 min (2.5 min on the 25.3 mm motor) | 4x M3, deep 4.5 min | same |
| Front pilot (boss) diameter | 22 (tolerance 0/-0.052) | 22 (0/-0.033) | same |
| Pilot height | 2 | 2.0 | same |
| Shaft diameter | 5 (0/-0.012) | 5 (0/-0.012) | same |
| Shaft length from boss face | 24 +-0.5 | 24 +-0.5 | same |
| D-cut (flat) length, from shaft tip | 15 | not drawn | Moons p.37 |
| Across-flat dimension (shaft height over the flat) | 4.5 +-0.1 (flat is 0.5 deep) | not drawn | Moons p.37 |
| Rear shaft (option -M) | 5 dia, 13 +-1 long, plus 2x M2.5 depth 2.5 encoder holes on 19.05 bolt circle | n/a | Moons p.37 |
| Connector | JST S6B-PH-K plug on the underside at the rear; drawing shows 16 wide plug (dimension "16"), with 7 and 11 mm step dims; 2 mm shown at the front end | flying leads, 300 mm, AWG26 UL1007 | Moons p.37; Hanpose p.1 |

**NEMA 17 body length families**

| Family | Length | Source |
|---|---|---|
| Moons MS17HD5 / HD4 / HD2 / HD6 / HDB (max) | 25.3 / 34.3 / 39.8 / 48.3 / 62.8 (1, 1.35, 1.57, 1.90, 2.47 in) | [Moons p.37](https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf) |
| Leison/Hanpose 17HS2xxx / 3xxx / 4xxx / 8xxx | 28 / 34 / 40 / 48 | [Hanpose p.1](https://baa.vn/document/17hs-series-hanpose-dong-co-buoc-2-pha-lai-6877-catalog1.pdf) |
| Pololu 2267 (VENDOR) | 42.3 x 42.3 x 38 body, 5 mm D shaft | [Pololu](https://www.pololu.com/product/2267/specs) |

- Motors named 17HS4401S (40 mm, 1.5-1.7 A) are the typical printer part; the Stepperonline-style listings quote 25 +-1 mm shaft, 22 mm pilot, 31 +-0.15 mm hole spacing, M3 about 4.5 mm deep — SEARCH-SUMMARY only (Stepperonline product pages return 403) — [search result list](https://openelab.io/products/hanpose-nema17-42mm-12v-stepper). Note the 25 mm vs the 24 mm in both primary drawings; vendors differ by 1 mm.
- A Stepperonline NEMA 17 model (17HS19-2004S2) is quoted with 5 mm shaft, 24 mm shaft length and 15 mm D-cut length — SEARCH-SUMMARY only, page not identified (agrees with Moons 24/15).
- Double-shaft/rear-shaft variants: rear shaft length 13 mm quoted for Stepperonline double-shaft motors (SEARCH-SUMMARY only); Moons gives 13 +-1 with the -M option (primary, table above).
- Moons shaft load rating: 25 N axial push / 65 N pull, 29 N radial at the flat centre (MS17HD) — [Moons p.37](https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf).

**NEMA 14 (Moons MS14HS, p.23, primary)**

| Feature | Value |
|---|---|
| Faceplate square | 35.3 max |
| Hole square | 26, 4x M3, depth 3 min |
| Pilot | dia 22 (0/-0.052), 2 high |
| Shaft | dia 5 (0/-0.012), 24 +-0.5 long, flat 15 long, 4.5 +-0.1 across flat |
| Length (max) | MS14HS1 27.3, HS3 36, HS5 55.5 |
| Connector | JST S11B-ZR; 21.6 dimension on drawing; rear shaft step 3.7 |

Source: [Moons p.23](https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf). Note: a 35.3 mm square with a 22 mm pilot is the same pilot as NEMA 17.

**NEMA 23 (Moons ML23HS, p.43, primary)**

| Feature | Value |
|---|---|
| Faceplate square | 56.4 |
| Hole square | 47.14, 4x dia 5.1 (through, not threaded) |
| Pilot | dia 38.1 +-0.05, 1.6 high |
| Shaft | dia 6.35 (0/-0.012), 20.6 +-0.5 long, flat 15 long, 5.8 +-0.1 across flat |
| Alt. 8 mm shaft (for ML23HSC, 3-stack) | dia 8, 7.5 +-0.1 across flat, flat length shown 15 |
| Length (max) | ML23HS0 39, HS4 45, HS8 55, HSA 77, HSC 112 |
| Rear shaft option -E | 0.25 in (6.35) dia, 13 +-1 long |

Source: [Moons p.43](https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf). The "8 mm" NEMA 23 variant with 6.35 vs 8 mm shaft matters for coupler choice.

### Inferences
- A catalog NEMA card should carry: square 42.3, hole square 31, boss dia 22 x 2, shaft dia 5 x 24, D-cut 15 long with 4.5 across flat, M3 thread depth 4.5 (use 4.5 as the engagement limit; screw length under a printed plate must not exceed plate thickness + 4.5 mm). Body length should be a parameter with the families 28/34/40/48 (Leison) or 34.3/39.8/48.3 (Moons) rather than a single number.
- Face corners: neither drawing gives the corner chamfer radius, so the card cannot model the corner cut precisely.
- The connector sits on one underside-rear position; for clearance checks treat a 16-wide, about 11 mm-tall block under the rear end as a keep-out. This reading of the 7/11/16 callouts is mine.

### Gaps
- No primary source for the 20 mm-long "pancake" NEMA 17 (42x20) and for the "60 mm" family beyond Moons' 62.8 mm max. Stepperonline pages are blocked (403).
- No primary source for a 20 mm-long D-cut; both primary drawings say 15 mm. A 20 mm flat may exist on some vendors' parts (not verified).
- Corner chamfer, exact connector height and position tolerances are not in the text I could parse.

---

## 2. Flexible couplers (5x8, 5x5, 6.35x8; helical, jaw, Oldham)

### Takeaway
Printer-grade aluminium helical couplers for 5x8 are sold as D19 x L25 with M3 set screws (VENDOR); Misumi's catalog slit coupling for the same 5/8 bores is D20 x L26. Set-screw positions are not documented in any dimensioned source I could reach.

### Cited Findings
- 5x8 helical coupler, aluminium: OD 19, length 25, four M3 set screws (two per end), bores 5 and 8 — VENDOR listings: [Handsontec](https://handsontec.com/index.php/product/shaft-couplings/), [Vortex-RC](https://www.vortex-rc.com/product/aluminium-flexible-coupling-coupler-helical-shaft-couplings-5mm8mm25mm-2pcs/) (SEARCH-SUMMARY only).
- D19 L25 aluminium helical coupler with 6 and 6.35 mm bores uses 2x M4 set screws per side — SEARCH-SUMMARY only: [ifuturetech](https://ifuturetech.org/?p=2608).
- Misumi slit couplings GSASL20-5-8 (set-screw type): OD 20, length 26, bores 5 and 8 — SEARCH-SUMMARY only: [eezee/Misumi](https://eezee.sg/product/misumi-gsasl20-5-8-slit-couplings-long-set-screw-type-39c31c6648). The Misumi catalog drawing was not retrieved.

### Inferences
- Use D19 x L25 as the default envelope for 5x8 and 5x5; give it a +-1 mm tolerance and flag that Misumi's metric catalog part is 20 x 26. For 6.35x8, use the same 19 x 25 envelope (vendor-typical, not verified).
- Set-screw axial positions: assume one per bore, roughly mid-way along each clamped half (about 4-5 mm from each end), 90 degrees apart if two per end; this is an estimate, not sourced.

### Gaps
- No manufacturer drawing for set-screw positions, Oldham or jaw coupler dimensions (e.g. D20 L30 jaw with spider). Not found.

---

## 3. Lead screws (T8/Tr8), brass and anti-backlash nuts, KFL08/KP08

### Takeaway
The T8 flange nut is consistent across vendors: 22 mm flange, 15 mm total length, about 10 mm body, 3.5 mm flange thickness, four 3.5 mm holes on a 16 mm pitch circle (which is a square pattern about 11.3 mm). No manufacturer drawing was reachable; all numbers are VENDOR/SEARCH-SUMMARY. Bearing housings KFL08/KP08 also have only vendor data and the vendors disagree on hole spacing.

### Cited Findings
- T8 brass flange nut (4-start, lead 8, pitch 2): flange OD 22, body ("small diameter") 10, height 15, 4 holes dia 3.5 — SEARCH-SUMMARY: [3dprintingusa T8 nut](https://3dprintingusa.com/products/t8-brass-lead-nut), [makerstore.com.au](https://www.makerstore.com.au/product/hard-t8x8x2-c-nut/).
- Same nut family: flange thickness 3.5, mounting-hole pitch circle 16, hole dia 3.5, length 15 — SEARCH-SUMMARY of vendor listings: [Flylock/uxcell/BC Robotics set](https://bc-robotics.com/shop/t8-brass-nut/). A vendor title says "11mm mounting holes" ([Pixel Electric](https://www.pixelelectric.com/3d-printer-cnc-parts/mechanical-parts/lead-screw/t8-trapezoidal-8mm-brass-nuts/)).
- Tr8x1.5 gauge data (ISO class 7e): major 8.000, pitch dia 7.183-7.013, minor 6.200-5.921 — SEARCH-SUMMARY: [accu-components](https://accu-components.com/us/metric-trapezoidal-ring-thread-gauges/824967-JBO-RG-501198-CALIB). Only Tr8x1.5 is in ISO 2904; the common "T8 x 2" (2 mm pitch, 4 starts, lead 8) is a vendor thread.
- Anti-backlash POM nut: TR8x8 anti-backlash flange nut exists with adjustable preload (details not parsed) — [West3D](https://west3d.com/products/tr8x8-anti-backlash-flange-nut-8mm-pom). OpenBuilds sells an anti-backlash nut block for T8 and a nut plate — [OpenBuilds nut plate](https://openbuildspartstore.com/nut-plate-for-8mm-metric-lead-screw).
- KFL08 flange bearing: bore 8; overall about 47-48 x 27 x 11; mounting holes dia about 5 (4.8 per another vendor); hole spacing 36 (one listing) or 37 (another) — SEARCH-SUMMARY, conflicting: [Sigmanortec](https://sigmanortec.ro/en/sealed-bearing-kfl08), [Grobotronics](https://grobotronics.com/pillow-block-flanged-8mm-kfl08.html?sl=en).
- KP08 pillow block: bore 8, housing 55 long x 29 wide, hole spacing 42, hole dia 5 (4.8 in another listing), bearing width 15 (another source b=13) — SEARCH-SUMMARY: [Motedis KP08](https://www.motedis.com/en/Pillow-blocks-8mm-KP08), [Maker Store KP08](https://makerstore.cc/product/us-bear-kp08/).

### Inferences
- Four holes on a 16 mm PCD means a 45-degree-rotated square of about 11.3 mm side; this reconciles the "16 mm pitch" and "11 mm holes" claims, but I have not seen a drawing confirming the rotation.
- From ISO 2904 formulas (not retrieved): a T8x2 nut thread would have D1 = d - P = 6.0 and an external minor d3 about 5.5; flagged as derived.

### Gaps
- No manufacturer/standard drawing for the T8 nut; flange thickness and body OD (10 vs 10.2) unconfirmed.
- No dimensioned source for anti-backlash POM nut block (flange, holes), KFL08 height from the base to the shaft axis, or KP08 shaft height.

---

## 4. Linear motion: rods, LM-UU bearings, SC housings, shaft supports, MGN rails

### Takeaway
The metric LM..UU series (MYT/Misumi catalog) and the SC and SH housings are all in a manufacturer catalog with dimensions. HIWIN's MGN9/MGN12 block and rail tables are primary. The common "SCS8UU" and "SK8" parts match MYT's SC8UU and SH8 dimensions.

### Cited Findings

**LM..UU and long LM..LUU bushings (MYT metric series, primary; B = distance between the groove pair, W = groove width, D1 = groove bottom diameter)**

| Part | d | D | L | B | W | D1 | Source |
|---|---|---|---|---|---|---|---|
| LM8UU | 8 | 15 | 24 | 17.5 | 1.1 | 14.3 | [MYT p.8](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf) |
| LM8SUU (short) | 8 | 15 | 17 | 11.5 | 1.1 | 14.3 | same |
| LM10UU | 10 | 19 | 29 | 22 | 1.3 | 18 | same |
| LM12UU | 12 | 21 | 30 | 23 | 1.3 | 20 | same |
| LM8LUU | 8 | 15 | 45 | 35 | 1.1 | 14.3 | [MYT p.11](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0018.pdf) |
| LM10LUU | 10 | 19 | 55 | 44 | 1.3 | 18 | same |
| LM12LUU | 12 | 21 | 57 | 46 | 1.3 | 20 | same |

- Tolerance: D 0/-9 to -13 um by size; L 0/-200 um; B 0/-200 um (L-type 0/-300) — MYT pages above.
- LM8UU 8x15x24 and the groove values 17.5 / 1.1 / 14.3 are cross-confirmed by a retailer summary — SEARCH-SUMMARY: [Prusa LM8UU](https://www.prusa3d.com/de/product/linear-bearing-lm8uu).
- European LME series differs (LME8UU: D16, L25, B16.5, W1.1, D1 15.2; LME12UU: D22, L32, B22.9, W1.3, D1 21) — [MYT LME](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0017.pdf). Ensure the catalog entry says LM (not LME) for the 15 mm OD part.

**SC..UU housing (MYT "Linear Motion Ball Slide Unit SC", p.58, primary). Axis along the L dimension.**

| Part | Shaft | h (axis to base) | W (across) | H (height) | J (hole pitch across) | K (hole pitch along) | L (length) | Holes | Source |
|---|---|---|---|---|---|---|---|---|---|
| SC8UU | 8 | 11 | 34 | 22 | 24 | 18 | 30 | 4x M4 x 8 tapped from the top, 4x dia 3.4 thru; G=18, A=6, E=5, D=17 | [MYT p.58](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0065.pdf) |
| SC8LUU | 8 | 11 | 34 | 22 | 24 | 42 | 58 | same | same |
| SC10UU | 10 | 13 | 40 | 26 | 28 | 21 | 35 | M5 x 12, dia 4.3 | same |
| SC12UU | 12 | 15 | 42 | 28 | 30.5 | 26 | 36 | M5 x 12, dia 4.3 | same |

Vendor "SCS8UU" is quoted as 34 x 30 x 22 with a 24 x 18 hole pitch and M4 holes — SEARCH-SUMMARY: [makerstore.com.au SCS8UU](https://www.makerstore.com.au/?p=3622); this matches MYT's SC8UU, so SCS8UU = SC8UU geometry (my reading).

**SH8 shaft support (MYT "Slide Support", p.66, primary; equals the generic SK8)**

| Part | Shaft | h (axis height) | W | H | T (base thickness) | C (hole pitch) | B (thickness) | S (hole) | J (clamp screw) | A | E | D | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SH8 (SK8) | 8 | 20 | 42 | 32.8 | 6 | 32 | 14 | dia 5.5 | M4 | 21 | 18 | 5 | [MYT p.66](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0073.pdf) |
| SH10 (SK10) | 10 | 20 | 42 | 32.8 | 6 | 32 | 14 | 5.5 | M4 | 21 | 18 | 5 | same |
| SH12 (SK12) | 12 | 23 | 42 | 37.5 | 6 | 32 | 14 | 5.5 | M4 | 21 | 20 | 5 | same |

- SK8 vs SH8 equivalence is by dimension (same 8 mm shaft, 42 wide, 32 hole pitch); the SK8 name itself was not found in MYT.

**HIWIN MGN (primary, HIWIN MG catalog GW-11-5-EN-2207-K, Table 3.79 p.97 and Table 3.81)**

Block (C = standard, H = long):

| Part | H (rail base to top of block) | H1 (rail base to block underside) | N (rail edge to block edge) | W (block width) | B (hole pitch across) | C (hole pitch along) | L1 (body) | L (overall with end caps) | Hole thread x depth | H2 | Cdyn N | C0 N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MGN9C | 10 | 2.0 | 5.5 | 20 | 15 | 10 | 18.9 | 28.9 | M3 x 3 | 1.8 | 1,860 | 2,550 |
| MGN9H | 10 | 2.0 | 5.5 | 20 | 15 | 16 | 29.9 | 39.9 | M3 x 3 | 1.8 | 2,550 | 4,020 |
| MGN12C | 13 | 3.0 | 7.5 | 27 | 20 | 15 | 21.7 | 34.7 | M3 x 3.5 | 2.5 | 2,840 | 3,920 |
| MGN12H | 13 | 3.0 | 7.5 | 27 | 20 | 20 | 32.4 | 45.4 | M3 x 3.5 | 2.5 | 3,720 | 5,880 |

Rail (Table 3.81): 

| Part | WR | HR | D (cbore dia) | h (cbore depth) | d (through hole) | P (hole pitch) | Rail screw | Std end distance E | E min/max | Max rail length |
|---|---|---|---|---|---|---|---|---|---|---|
| MGN9R | 9 | 6.5 | 6.0 | 3.5 | 3.5 | 20 | M3 x 10 | 30 | 5 / 15 | 1,200 |
| MGN12R | 12 | 8.0 | 6.0 | 4.5 | 3.5 | 25 | M3 x 10 | 35 | 5 / 20 | 2,000 |

Source for both: [HIWIN MGN/MGW catalog 2023](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf). Grease-nipple end seal EL adds 5 mm per side to L for MGN9/12 (Table 3.85). MGN12C block: ID 12, thickness 27 per [123bearing summary](https://www.123bearing.co.uk/power-transmission/linear/rollers-guide-carriage/mgn12c2r300z1hm-hiwin) (VENDOR) agrees with W = 27.

**Guide rods**
- Common 8/10/12 mm hardened rods are fits for LM8/10/12 (dr in the MYT tables above: dr = 8, 10, 12 with 0/-9..-13 um on the bearing bore) — [MYT p.8](https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf). No separate rod catalog was sought.

### Inferences
- Groove positions along the LM8UU: with B = 17.5 and L = 24 the grooves (if B is the inside-edge spacing, as the catalog drawing suggests) start 2.15 mm from each end (6.5/2 - 1.1) and are 1.1 wide, so groove centers are about 2.7 mm from each end. The drawing shows B between the inner sides of the two W marks, but I have not confirmed it with a second source.
- For printed housings: bore for LM8UU = 15 + clearance, length 24; a retaining-ring groove is not needed if the bearing sits in a printed pocket with end lips.
- SK8/SH8 and SC8UU can be one catalog family keyed by rod diameter; the data here covers 8, 10 and 12 mm.

### Gaps
- No rod-diameter tolerance/straightness spec from a rod maker. LM8UU retaining-ring part number (e.g. ring size for 15 mm bore) not found.
- MGN rail screw head height and the carriage's M2/M3 tapped hole chamfer not parsed; MGN9 rail screw length (M3 x 10 listed for both sizes) looks unusual and should be checked against the page image.

---

## 5. Ball bearings: 608 shoulder, 623/624/625/626/688, F623 flanged

### Takeaway
NSK's miniature catalog (E126h) gives abutment (shoulder) diameters directly. For a 608 the supporting shoulder or spacer must sit between 10.0 and 12.2 mm OD on the inner ring side (NSK min, NTN max) and the housing shoulder must stay at or below 20.0 mm (19.0 mm with shields).

### Cited Findings

**Open and shielded sizes with abutment/fillet dimensions (NSK E126h, primary)**

| Bearing | d | D | B (open / shielded) | r min | da min (open / shielded) | Da max (open / shielded) | ra max | Source |
|---|---|---|---|---|---|---|---|---|
| 623 | 3 | 10 | 4 / 4 | 0.15 | 4.2 / 4.3 | 8.8 / 8.0 | 0.15 | [NSK E126h](https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf) |
| 624 | 4 | 13 | 5 / 5 | 0.2 | 5.6 / 6.0 | 11.4 / 11.3 | 0.2 | same |
| 625 | 5 | 16 | 5 / 5 | 0.3 | 7.0 / 7.5 | 14.0 / 13.8 | 0.3 | same |
| 626 | 6 | 19 | 6 / 6 | 0.3 | 8.0 / 8.5 | 17.0 / 16.5 | 0.3 | same |
| 688 (688A) | 8 | 16 | 4 / 5 | 0.2 | 9.6 / 10.2 | 14.4 / 14.2 | 0.2 | same |
| 608 | 8 | 22 | 7 / 7 | 0.3 | 10.0 / 10.5 | 20.0 / 19.0 | 0.3 | same |

- Interpretation of the NSK columns: da = minimum diameter of the shaft-side shoulder or spacer face (open bearing), db the same for the shielded type; Da/Db = maximum diameter of the housing-side shoulder; this is my reading of the headers "da db Da Db" (table headers parsed from text).
- NTN data for the 608Z/2AS (via a retailer): da min 10.0 (0.3937 in), da max 12.2 (0.4803 in), Da max 20.0 (0.7874 in) — [MROSupply NTN 608](https://www.mrosupply.com/products/280159/as-markdown/) (VENDOR page quoting NTN).

**Flanged versions (NSK E126h, primary). D1 = flange OD, C = flange thickness**

| Bearing | d | D | D1 | B (open / shielded) | C (open / shielded) | r | da min | Source |
|---|---|---|---|---|---|---|---|---|
| F623 | 3 | 10 | 11.5 | 4 / 4 | 1 / 1 | 0.15 | 4.2 | [NSK E126h](https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf) |
| F624 | 4 | 13 | 15 | 5 / 5 | 1 / 1 | 0.2 | 5.6 | same |
| F625 | 5 | 16 | 18 | 5 / 5 | 1 / 1 | 0.3 | 7.0 | same |
| F626 | 6 | 19 | 22 | 6 / 6 | 1.5 / 1.5 | 0.3 | 8.0 | same |
| F688A | 8 | 16 | 18 | 4 / 5 | 1 / 1.1 | 0.2 | 9.6 | same |
| F608 | 8 | 22 | 25 | 7 / 7 | 1.5 / 1.5 | 0.3 | 10.0 | same |

SKF listings confirm basic sizes for 623 (3x10x4), 624 (4x13x5), 626 (6x19x6), 608 (8x22x7) — SEARCH-SUMMARY: [Rubix SKF](https://uk.rubix.com/en/deep-groove-ball-bearing/p-G1321009070).

### Inferences
- A spacer or washer stack that shoulders on the inner ring of a 608 should have OD between 10.5 and 12 (and an ID that clears the 8 mm bore); a printed bore shoulder should be about 20 or less (about 19 for shielded).
- Bore tolerance and a printed-seat fit are not covered here.

### Gaps
- The SKF "d1/D1" (inner-ring shoulder/outer-ring shoulder) physical diameters are not found; SKF product pages returned no data. The NSK "da/Da" abutment values are the substitute.
- No NSK da max value (NSK gives min and fillet radius only for the inner ring); NTN's 12.2 for 608 is the only max I have.

---

## 6. Hex keys, screwdrivers, access clearance

### Takeaway
Hex key long and short arm lengths and across-corner sizes are in the (withdrawn) DIN 911 / ISO 2936 table via Böllhoff. Socket depth `t` and key flat sizes per ISO 4762/DIN 912 are primary too. Ball-end tilt (25 degrees) is vendor-claimed by Wera. Screwdriver data is sparse and mostly vendor.

### Cited Findings

**Hex key (DIN 911 similar to ISO 2936) — [Böllhoff DIN 911 data sheet](https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf), primary**

| Key s | e max (across corners) | e min | l1 (long arm) | l2 (short arm) |
|---|---|---|---|---|
| 1.5 | 1.68 | 1.63 | 45 | 14 |
| 2 | 2.25 | 2.18 | 50 | 16 |
| 2.5 | 2.82 | 2.75 | 56 | 18 |
| 3 | 3.39 | 3.31 | 63 | 20 |
| 4 | 4.53 | 4.44 | 70 | 25 |
| 5 | 5.67 | 5.58 | 80 | 28 |
| 6 | 6.81 | 6.71 | 90 | 32 |
| 8 | 9.09 | 8.97 | 100 | 36 |

A search summary gave different, higher l1 values (e.g. 58.5 mm for 2.5, 66 mm for 3, 74 mm for 4) attributed to "DIN ISO 2936" — SEARCH-SUMMARY: [fasten.it ISO 2936](https://fasten.it/en/norms/norm/din_iso_2936); I did not verify (page content not parsed). The Böllhoff table is the one I read.

**Screw to key mapping and socket depth (DIN 912 similar to ISO 4762, Böllhoff data sheet, primary)** — [Böllhoff DIN 912](https://eshop-cz.boellhoff.com/out/media/pdf/DIN_912_Stahl_8.8___en.pdf)

| Screw | Key s | Socket depth t (min) | Socket across-corners e (min) | Head dk max | Head k max |
|---|---|---|---|---|---|
| M3 | 2.5 | 1.3 | 2.87 | 5.5 | 3 |
| M4 | 3 | 2.0 | 3.44 | 7.0 | 4 |
| M5 | 4 | 2.5 | 4.58 | 8.5 | 5 |
| M6 | 5 | 3.0 | 5.72 | 10.0 | 6 |
| M8 | 6 | 4.0 | 6.86 | 13.0 | 8 |

M2 takes a 1.5 mm key (ISO 4762; standard knowledge, row not in the Böllhoff table I read).

**Wera Hex-Plus long-arm keys (3950/9), overall lengths by key size** — 1.5x90, 2.0x101, 2.5x112, 3.0x123, 4.0x137, 5.0x154, 6.0x172 mm — SEARCH-SUMMARY of an RS listing: [RS Wera 3950](https://twen.rs-online.com/web/p/hex-keys/2666312). Whether this length is the long arm or the overall dimension is not stated; it is longer than DIN 911 l1, so it is probably the long-arm length.

**Ball end:** Wera states the ball end on the long arm "enables safe, efficient working at angles of up to 25 degrees" — [Tooled-Up Wera 950 SPKL](https://www.tooled-up.com/wera-950spkl-multicoloured-ball-end-hexagon-allen-key-metric/prod/412142/?manId=wera) (VENDOR page quoting Wera). Brownells quotes a 25 degree off-axis figure for Bondhus-style ball keys too — SEARCH-SUMMARY: [Brownells](https://www.brownells.at/PROHOLD-BALL-HEX-L-WRENCHES).

**Screwdrivers**

| Item | Shaft dia | Blade length | Overall | Handle dia | Source |
|---|---|---|---|---|---|
| Wiha PicoFinish PH00 (42402) | 2.5 | 40 | 134 | 9 | [Wiha digicat](https://digicat.wiha.com/detail/1ba6e3748e688c2be625f1bba4994fd8) (fetched summary) |
| Wiha PicoFinish PH0 (261P series) | 3 | 50 | 150 | 18 | SEARCH-SUMMARY: [Voltimum](https://www.voltimum.co.uk/product-details/8p55Hya2/wiha/wiha-picofinish-fine-screwdriver-phillips-ph0-x-50-mm-43371) |
| Wiha PicoFinish PH1 (261P series) | 4 | 60 | 160 | 18 | same (SEARCH-SUMMARY) |
| Wiha precision PH1 (WT26110) | 4.0 | 60 | 170 | not given | [AutomationDirect cut sheet](https://cdn.automationdirect.com/static/specs/cutsheet/WT26110_cutsheet.pdf) (primary vendor sheet) |
| Wiha SoftFinish PH0 / PH1 / PH2 / PH3 | 3 / 4.5 / 6 / 8 | not given | not given | 23 / 30 / 36 / 41 | SEARCH-SUMMARY, source page not identified (Wiha-related results, e.g. [Aims Industrial](https://aimsindustrial.com.au/products/wiha-softfinish-phillips-screwdriver)) |

### Inferences
- Hex key access rule (derived from the tables above): with the short arm in the socket, the axial headroom above the screw head needs at least l2 (18 mm for M3, 20 for M4, 25 for M5, 28 for M6) and a swing clearance radius of about l1 in the turning plane (56, 63, 70, 80). With the long arm inserted axially (needed for a ball end working through a hole), headroom is at least l1.
- Ball end tilt: with a pivot at the socket entry and a 25 degree tilt, a hole or counterbore of diameter Dc over a screw head, with wall height h above the head top, needs Dc >= e + 2 h tan(25 degrees), i.e. e + 0.93 h, with e the key across-corners (2.82 for M3, 3.39 M4, 4.53 M5, 5.67 M6). This is my geometry, not from a source.
- Screwdriver access hole for a PH1 in a printed part: shaft 4 mm, so a 6 mm clearance hole and, for handle clearance, at least an 18 mm handle OD (PicoFinish) to 30 mm (SoftFinish PH1) at the top of the hole depth.
- Minimum clearance around a socket head for a straight key is the head dk plus nothing (the key does not touch the head sides); the real constraint is the swing arc and the headroom.

### Gaps
- No Bondhus/Wera/Wiha primary dimensioned tables for ball-end keys (short/long arm lengths, ball diameter), or for Torx (ISO 10664 T10/T20 flat sizes) and Phillips sizes; not retrieved. The Torx and flat-blade rows requested are missing.
- No source for a "minimum clearance around a head" rule; only a search hint that an M8 screw needs about 40 mm headroom (32 mm key + head) — SEARCH-SUMMARY: [RS Components design note](https://docs.rs-online.com/01da/0900766b81579246.pdf).

---

## 7. Small parts: GT2 pulleys, M3 T-nut, 2020 extrusion

### Takeaway
Vendor data only: GT2 20T 5 mm bore pulley 16 mm flange OD and 16 mm total length; 20 series extrusion has a 6.2 mm slot, a 6.1 mm slot height and a 5 mm centre hole; M3 drop-in T-nuts are about 10 x 6 x 4.

### Cited Findings
- GT2 20-tooth, 5 mm bore, 6 mm belt aluminium pulley: tooth OD 12.2, flange OD 16, total length 16, two set screws — [Adafruit 1251](https://www.adafruit.com/products/1251) (VENDOR, fetched).
- GT2 20T idler with 3 mm bore and a bearing: OD 18, height 8.5 (6 mm belt) — SEARCH-SUMMARY: [TinyTronics](https://www.tinytronics.nl/en/mechanics-and-actuators/parts/pulleys/gt2-20-pulley-20-teeth-3mm-axis-with-ball-bearing-1).
- 20x20 T-slot extrusion: slot width 6.2, T-slot height 6.1, centre hole dia 5, diagonal bar thickness 1.5, weight 0.5 kg/m, 6063-T5 — [Haluminium datasheet (copy)](https://fab.academany.org/2021/labs/agrilab/students/antonio-anaya/files/week10/profile_alum_2020_datasheet.pdf) (VENDOR datasheet, fetched). Slot width 6 for "5 series" 20x20 — SEARCH-SUMMARY: [Misumi 5 series](https://api.uk.misumi-ec.com/vona2/detail/110302685570).
- M3 drop-in T-nut for 2020: about 10 x 6 x 4 (length x width x thickness), another listing 10 x 9.8 x 5 with a 6 mm x 1 mm step — SEARCH-SUMMARY: [3dprintingcanada M3 T-nuts](https://3dprintingcanada.com/products/m3-t-nuts-for-20-series-10-pack), [Electrokit](https://electrokit.com/en/t-nut-drop-in-for-2020-m3-single).

### Inferences
- A 2020 slot cut-out profile needs slot 6.2 (printer-friendly 6.0-6.2) opening and about 5-6 mm interior depth; interior width not found.
- The 2040 profile dimensions were not found; treat it as two 2020 modules (40 x 20 with a 20 mm slot pitch).

### Gaps
- No manufacturer drawing (Misumi HFS5-2020) with slot interior width/depth; 2040 not retrieved; M3 T-nut manufacturer drawing missing. GT2 pulley hub OD and set-screw position, and GT2 tooth profile data, are for G2b and not covered.
