# Ball-screw drives for a desktop CNC router: rolled screws, nuts, end supports and couplers

Scope: rolled ball screws of 12–20 mm (SFU1204, SFU1605, SFU1610, SFU2005 and the large-lead nuts), their nuts, the machined journal ends that mate BK/BF and FK/FF support units, and the coupler from a 6.35 or 8 mm motor shaft. Every number carries a label:
- **[maker]**: a manufacturer catalogue (Hiwin, THK, TBI Motion, Misumi).
- **[vendor]**: a reseller page or listing.
- **[community]**: a forum post.
- **[derived]**: computed here from cited formulas. The working is shown, and the result is not itself a sourced number.

**Sources read in full.** These were downloaded and text-extracted, and their drawings were checked as rendered images:
- **Hiwin, *Ballscrews Technical Information* (S99TE22-2009, 220 pp.)**, hereafter "Hiwin". https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf
- **TBI Motion, *Ball Screw* catalogue (88 pp., hosted by Anaheim Automation)**, hereafter "TBI". https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf
- **TBI BK support-unit sheet (Anaheim L011175).** https://anaheimautomation.com/media/anaheim/files/manuals/linearcomponents/L011175_-_TBI_Support_Unit_BK_Series.pdf
- **THK General Catalog 515-1E, Ball Screw section.** These pages:
  - A15-11 to A15-23: accuracy, axial clearance, preload torque. https://tech.thk.com/en/products/pdf/en_a15_011.pdf
  - A15-30/31: buckling. https://tech.thk.com/en/products/pdfs/en_a15_030.pdf
  - A15-32 to A15-34: critical speed and DN. https://tech.thk.com/en/products/pdfs/en_a15_032.pdf
  - A15-51 to A15-54: rigidity. https://tech.thk.com/en/products/pdfs/en_a15_051.pdf
  - A15-319 to A15-349: support units EK/BK/FK/EF/BF/FF and recommended shaft-end shapes. https://tech.thk.com/en/products/pdf/en_a15_319.pdf
- **Misumi 2019 US catalogue, coupling pages 1114 (Oldham), 1118 (jaw) and 1124 (slit).** https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1114.pdf, https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1118.pdf, https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf

**Blocked sources.** ruland.com, rs-online.com and the Misumi web shop returned HTTP 403, as did makerstore product pages. No Ruland datasheet numbers were obtained first-hand.

**Unit note.** Hiwin and TBI give loads in kgf and stiffness in kgf/µm (1 kgf = 9.807 N, so 1 kgf/µm = 9.807 N/µm). THK uses N and N/µm; the µ is lost in its text layer, which prints "N/m".

**Clone note.** TBI's catalogue lists the SFU01204-4 and the DIN 69051 form-B SFNU/SFU nuts with exactly the D/A/B/L/W/H/X names that hobby "SFU1204/1605/2005" listings copy. Most hobby SFU screws are treated as TBI clones. I found no clone maker's own drawing in machine-readable form.

---

## 1. Rolled SFU/SFE screws 1204, 1605, 1610, 2005: screw geometry, nut dimensions (DIN 69051 form B) and load ratings

### Takeaway
TBI's own table gives exact nut geometry and ratings for every size:

| Size | D | A | B | L | W | H | X | Q | Ca / C0a |
|---|---|---|---|---|---|---|---|---|---|
| SFU01204-4 | 24 | 40 | 10 | 40 | 32 | 30 | 4.5 | none | 902/1884 kgf |
| SFNU01605-4 | 28 | 48 | 10 | 45 | 38 | 40 | 5.5 | M6 | 1380/3052 kgf |
| SFNU01610-3 | 28 | 48 | 10 | 57 | 38 | 40 | 5.5 | M6 | — |
| SFNU02005-4 | 36 | 58 | 10 | 51 | 47 | 44 | 6.6 | M6 | — |

Columns: D = body diameter, A = flange OD, B = flange thickness, L = nut length, W = bolt circle, H = width across the flange flats, X = through-hole diameter, Q = lube hole.

The flange has 6 holes for d ≤ 32. Two lie on the axis parallel to the flats and four at ±45° to it. TBI does not publish root or pitch diameters. Hiwin does: 12×4 has PCD 12.25 and root 9.792; 16×5 has 16.6 and 13.324; 20×5 has 20.6 and 17.324. The load ratings for a "1204" disagree by almost 2× between TBI and a reseller.

### Cited Findings

**TBI nut code [maker].** "SFU" = **S**ingle nut, **F**lange, **U**-type nut, which is an internal-circulation type. The turns code is T = 1 turn, B = 2.5/2.8, C = 3.5, D = 4.8. In the n column, "1×4" means 1 turn × 4 circuits. Product code F = rolled, G = ground. Rolled grades are C5, C7 and C10. — [TBI C36, C64 and the circulation-type table](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)

**TBI rolled-series table "SFNU/SFU (DIN 69051 FORM B)" [maker]** — [TBI C76](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf). All dimensions in mm.

| Model | d | lead | ball Da | D | A | B | L | W | H | X | Q | n | Ca kgf (kN) | C0a kgf (kN) | K kgf/µm (N/µm) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SFU01204-4 | 12 | 4 | 2.5 | 24 | 40 | 10 | 40 | 32 | 30 | 4.5 | — | 1×4 | 902 (8.85) | 1884 (18.48) | 26 (255) |
| SFNU01605-4 | 16 | 5 | 3.175 | 28 | 48 | 10 | 45 | 38 | 40 | 5.5 | M6 | 1×4 | 1380 (13.53) | 3052 (29.93) | 32 (314) |
| SFNU01610-3 | 16 | 10 | 3.175 | 28 | 48 | 10 | 57 | 38 | 40 | 5.5 | M6 | 1×3 | 1103 (10.82) | 2401 (23.55) | 26 (255) |
| SFNU02005-4 | 20 | 5 | 3.175 | 36 | 58 | 10 | 51 | 47 | 44 | 6.6 | M6 | 1×4 | 1551 (15.21) | 3875 (38.00) | 39 (382) |
| SFU01604-4 | 16 | 4 | 2.381 | 28 | 48 | 10 | 40 | 38 | 40 | 5.5 | M6 | 1×4 | 973 | 2406 | 32 |
| SFU02004-4 | 20 | 4 | 2.381 | 36 | 58 | 10 | 42 | 47 | 44 | 6.6 | M6 | 1×4 | 1066 | 2987 | 38 |

- TBI states "Standard ball nut SFU01204-4 is assembled without wiper". The ground-series table repeats the same dimensions and ratings. [maker] — [TBI C48 and C76](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)

**Form-B flange geometry, from TBI's drawing [maker]** — [TBI C76 drawing](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- For d ≤ 32 the flange is round (ØA) with two parallel flats H apart. It carries "6-X (thr.)" through holes on bolt circle ØW:
  - one hole on each end of the axis parallel to the flats (0° and 180°);
  - four holes at 45° from that axis.
- The lube hole Q is drawn 22.5° from the hole axis and enters radially through the flange rim.
- For d ≥ 40 the flange has 8 holes ("8-X", 30°/15° pattern).

**Hiwin DIN rolled nuts "FSC/FSI type (DIN 69051 part 5 form B)" [maker]** — [Hiwin p.166–167](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)

| Model | PCD | ball | circuits | C kgf | C0 kgf | L2 | D | D4 (BCD) | D5 (hole) | D6 (flange OD) | H1 (flats) | L7 (flange) | oil hole |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16-5T3 | 16.175 | 3.175 | 3 | 1000 | 2000 | 40 | 28 | 38 | 5.5 | 48 | 40 | 10 | M6×1P |
| 20-5K3 | 20.2 | 3.175 | 3 | 1280 | 2410 | 36 | 36 | 47 | 6.6 | 58 | 44 | 10 | M6×1P |
| 20-5K4 | 20.2 | 3.175 | 4 | 1670 | 3270 | 40 | 36 | 47 | 6.6 | 58 | 44 | 10 | M6×1P |

- Hiwin's form-B flange interface matches TBI's: D = 28 / A = 48 / W = 38 / X = 5.5 / H = 40 / B = 10 for size 16, and 36 / 58 / 47 / 6.6 / 44 / 10 for size 20. Nut length differs: Hiwin 16-5T3 is 40 mm and TBI SFNU01605-4 is 45 mm.

**Screw-shaft geometry: pitch and root diameter, from Hiwin's ground nut tables [maker]** — [Hiwin p.43 FSZ table, plus the 20-5 rows of later tables](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)

| Model | PCD | Root RD | ball | stiffness K kgf/µm | C kgf | C0 kgf |
|---|---|---|---|---|---|---|
| 12-4B1 (2.6 turns) | 12.25 | 9.792 | 2.381 | 18.6 | 570 | 1100 |
| 12-4C1 (3.6 turns) | 12.25 | 9.792 | 2.381 | 25.4 | 750 | 1520 |
| 16-5B1 | 16.6 | 13.324 | 3.175 | 24.1 | 950 | 1960 |
| 16-5C1 | 16.6 | 13.324 | 3.175 | 33 | 1260 | 2710 |
| 20-5 (K4 row) | 20.6 | 17.324 | 3.175 | — | 1490 | 3640 |

- For 16-10 Hiwin is inconsistent. Some tables give PCD 16.6 / RD 13.324; the R-type table gives RD 12.324 for both 16-5 and 16-10, which looks like a typo. [maker]
- Hiwin's root-diameter approximation is dr ≈ Dm − Db (eq. M37). [maker] — [Hiwin p.34](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)

**Hiwin rolled FSZ nuts, for comparison with TBI [maker].** All are flange-end single nuts. — [Hiwin p.155](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)

| Model | ball | Ca kgf | C0a kgf | D | L | F (flange OD) | T (flange) | BCD | X |
|---|---|---|---|---|---|---|---|---|---|
| 12-4B1 | 2.381 | 510 | 990 | 22.5 | 30 | 40 | 5 | 32 | 4.5 |
| 16-5B1 | 3.175 | 860 | 1760 | 28 | 34 | 49 | 6 | 38 | 5.5 |
| 16-5C1 | — | 1140 | 2430 | — | — | — | — | — | — |

**Large-lead nuts (the "SFE" class) [maker]** — [TBI SFY series specifications, C54/C79](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- TBI calls these SFY/SFYA; they are end-cap nuts. The flange has 4 holes ("4-X", 60°).
- **SFY01616-5.6:** d 16, lead 16, ball 2.778, D 32, A 53, E 10.1, B 10, L 61, W 42, H 34, X 4.5, Q M6, n 2.8×2, Ca 1568 kgf, C0a 3968 kgf, K 47.
- **SFY02020-3.6:** d 20, lead 20, ball 3.175, D 39, A 62, E 13, B 10, L 52, W 50, H 41, X 5.5, Q M6, n 1.8×2, Ca 1387 kgf, C0a 3515 kgf, K 37.

**Masses [maker]** — [TBI weight list, C86](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- Nuts: SFU01204-4 0.13 kg; SFNU01605-4 0.183 kg; SFNU01610-3 0.215 kg; SFNU02005-4 0.306 kg.
- Screw shaft: 12 mm 0.87 kg/m; 16 mm 1.56 kg/m; 20 mm 2.45 kg/m.

**Conflicting ratings [vendor].** Phidgets sells "SFU01204". It lists screw Ø12, motor-end shaft Ø8 and lead 4. Its ratings are "Static Load: 11.1 kN, Dynamic Load: 5.8 kN", against TBI's 18.5 / 8.85 kN. A 300 mm screw gives 187 mm of travel. — [Phidgets product 654](https://www.phidgets.com/?prodid=654)

### Inferences
- The X values match the usual ISO 273 medium-fit clearance holes: X 4.5 takes M4 cap screws (SFU1204), 5.5 takes M5 (1605/1610), 6.6 takes M6 (2005). This is standard practice and was not stated in the sources read.
- For a catalog part, use TBI's D/A/B/L/W/H/X for the nut envelope, because hobby clones copy TBI's names. Take root diameter from Hiwin: 9.79 mm (12×4), 13.32 mm (16×5 and 16×10), 17.32 mm (20×5). Hiwin's 12×4 uses a 2.381 mm ball where TBI uses 2.5 mm, so a TBI-clone root may differ by about 0.1 mm. For checks, round down: d_r ≈ 9.7 mm for SFU1204.
- Ratings for a clone are uncertain to about 2×. A conservative check should use the lower value, e.g. Ca ≈ 5.8 kN for SFU1204 (Phidgets) rather than TBI's 8.85 kN.
- The Phidgets numbers give a rule for kit screws: usable travel ≈ overall length − ~113 mm, which covers the machined ends, the supports and the 40 mm nut. This is one data point.

### Gaps
- TBI publishes neither pitch-circle nor root diameter for SFU nuts. Hiwin's values come from Hiwin's own ball sizes.
- No clone-maker drawing with a lube hole or wiper for SFU1204 was obtained. The TBI table leaves Q blank for SFU01204-4.
- "SFE" as a model name does not appear in the TBI catalogue. The TBI equivalent is SFY/SFYA, and clone "SFE1616" data was not verified.
- TBI's basis for K (preload or load level) was not found in the extracted text.

---

## 2. Standard machined journal ends for BK/BF (and FK/FF)

### Takeaway
Each support pair has a fixed and a floating end.
- **Fixed end** (shoulder → screw end): a bearing journal ØA h7 of total length E. The outer S of E is threaded M (fine pitch). Beyond it is a motor journal ØB h7 of length F.
- **Floating end:** a ØA h7 journal of length E, with a snap-ring groove (Ø B, width G) at F from the shoulder.

| Support | Fixed-end A / B, thread, F | Fixed-end E and S by source | Floating end (BF) |
|---|---|---|---|
| BK10 | Ø10 / Ø8, M10×1, F = 15 | THK E 39, S 16; TBI E 36, S 16; Hiwin E 36, S 12 | Ø8 × 10, groove Ø7.6 × 0.9 at 7.9 |
| BK12 | Ø12 / Ø10, M12×1, F = 15 | THK E 39, S 14; TBI E 36, S 14; Hiwin E 36, S 12 | Ø10 × 11, groove Ø9.6 × 1.15 at 9.15 |
| BK15 | Ø15 / Ø12, M15×1, F = 20 | THK E 40, S 12; TBI E 40, S 12; Hiwin E 40, S 12 | Ø15 × 13, groove Ø14.3 × 1.15 at 10.15 |

The FK10/FK12 ends match in diameter but are shorter: E = 36, S = 11.

### Cited Findings

**THK "Recommended Shapes for Shaft Ends - Shape J (J1, J2, J3) (For Support Unit Model BK)" [maker]** — [THK A15-346/347](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)
- Drawing (checked as an image):
  - Ø B h7 motor journal, length F, at the end.
  - Then M thread, length S, within E.
  - Then Ø A h7 bearing journal, which ends at the shoulder on the screw OD d. E runs from the end of F to the shoulder.
  - On the screw OD sit two wrench flats: "width across flat" J, at N from the shoulder, length H.
- Variants: J2 adds a keyway (width G N9, depth T +0.1/0, length P) on ØB. J3 has "cut flat on two sides", width R, length P.

| BK | d (screw OD) | A | B | E | F | M | S | J | N | H | J2 G×T×P | J3 R×P |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BK10 | 14, 15 | 10 | 8 | 39 | 15 | M10×1 | 16 | 10 | 5 | 7 | 2×1.2×11 | 7.5×11 |
| BK12 | 16, 18 | 12 | 10 | 39 | 15 | M12×1 | 14 | 13 | 6 | 8 | 3×1.8×12 | 9.5×12 |
| BK15 | 20 | 15 | 12 | 40 | 20 | M15×1 | 12 | 16 | 6 | 9 | 4×2.5×16 | 11.3×16 |
| BK17 | 25 | 17 | 15 | 53 | 23 | M17×1 | 17 | 18 | 7 | 10 | 5×3×21 | 14.3×21 |
| BK20 | 28/30/32 | 20 | 17 | 53 | 25 | M20×1 | 15 | 21/24/27 | 8/8/9 | 11/12/13 | 5×3×21 | 16×21 |

**THK Shape K (supported side for FF/EF/BF) [maker]** — [THK A15-348/349](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)
- Drawing: Ø A h7 journal of length E from the shoulder. Snap-ring groove Ø B (0/−0.2), width G (+0.14/0). The groove's shoulder-side edge is at F (+0.2/0) from the shoulder.

| Unit | d | A | E | B (groove Ø) | F | G |
|---|---|---|---|---|---|---|
| FF6/EF6 | 8 | 6 | 9 | 5.7 | 6.8 | 0.8 |
| FF10/EF10/BF10 | 14, 15 | 8 | 10 | 7.6 | 7.9 | 0.9 |
| FF12/EF12/BF12 | 16, 18 | 10 | 11 | 9.6 | 9.15 | 1.15 |
| FF15/EF15/BF15 | 20, 25 | 15 | 13 | 14.3 | 10.15 | 1.15 |
| BF17 | 25 | 17 | 16 | 16.2 | 13.15 | 1.15 |
| BF20 | 28–32 | 20 | 16 | 19 | 13.35 | 1.35 |

- THK also states: "THK does not offer shape K ... if the outer diameter of the screw shaft is ø10 mm". It adds that "models FK and FF, models EK and EF, or models BK and BF" are designed to be used on the same shaft. [maker]

**THK Shape H (fixed side for FK/EK) [maker]**. Same layout as J. — [THK A15-344/345](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)
- **FK10/EK10, d 14 or 15:** A 10, B 8, E 36, F 15, M10×1, S 11, J 10, N 5, H 7.
- **FK12/EK12, d 16 or 18:** A 12, B 10, E 36, F 15, M12×1, S 11, J 13, N 6, H 8.
- **FK15/EK15, d 20 or 25:** A 15, B 12, E 49, F 20, M15×1, S 13.
- **FK8/EK8, d 12:** A 8, B 6, E 35, F 9, M8×1, S 10.

THK assigns d = 12 to FK8, not FK10.

**Hiwin Table 3.2 "Dimension for spindle ends" [maker].** It lists AK/BK/EK/FK/LK together. The supported-side groove dimensions match THK exactly. — [Hiwin p.11](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- Fixed side:
  - BK10/FK10: d 10–15, D1 10, D2 8, E 36, M10×1P, S 12.
  - BK12/FK12: d 14–18, D1 12, D2 10, E 36, M12×1P, S 12.
  - BK15: d 20, D1 15, D2 12, E 40, M15×1P, S 12.
- Supported side:
  - AF/BF/EF/FF10: d 10–15, D1 8, E 10, F 7.9, G 0.9.
  - BF12/FF12: d 14–18, D1 10, E 11, F 9.15, G 1.15.
  - BF15/FF15: d 20, D1 15, E 13, F 10.15, G 1.15.

**TBI "Recommended shaft end shape dimensions" for BK [maker]** — [TBI BK sheet p.2](https://anaheimautomation.com/media/anaheim/files/manuals/linearcomponents/L011175_-_TBI_Support_Unit_BK_Series.pdf)

| BK | screw d | A | B | E | F | M | S |
|---|---|---|---|---|---|---|---|
| BK10 | 12, 14, 15 | 10 | 8 | 36 | 15 | M10×1 | 16 |
| BK12 | 14, 15, 16 | 12 | 10 | 36 | 15 | M12×1 | 14 |
| BK15 | 18, 20 | 15 | 12 | 40 | 20 | M15×1 | 12 |
| BK17 | 20, 25 | 17 | 15 | 53 | 23 | M17×1 | 17 |

**Hiwin end-journal notes [maker]** — [Hiwin p.13](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- For internal-recirculation nuts, which include SFU-type nuts, "one end of the ball thread must be cut through to the end surface". The adjacent journal must be "0.5 ~ 1.0 mm less than the root diameter".
- "both ends of the balltracks adjacent to the journal have about 2 to 3 leads left soft, for the purpose of machining".

**Vendor kits [vendor]**
- Hobby BK10/BF10 kits are sold "for SFU1204". They include a lock nut and circlip; BK10 is 60×25×39 mm and BF10 is 60×20×39 mm. — [VXB BK10/BF10 kit](https://vxb.com/products/fixed-side-and-bf10-end-supports-kit-for-sfu1204-r)
- SFU1605 kits ship "machined for BK/BF12". — [eBay DMMOTION listing (search snippet)](https://www.ebay.de/itm/161744194601)

### Inferences
- **Recommended catalog default for SFU1204 + BK10/BF10:** fixed end Ø10 h7 × 39 (THK) or × 36 (TBI/Hiwin), containing M10×1 × 16, then Ø8 h7 × 15 motor end. Floating end: Ø8 h7 × 10 with a Ø7.6 × 0.9 groove at 7.9 from the shoulder, which takes a C8 snap ring. E = 39 leaves more room for the BK10 lock nut. BK10's stack, lock-nut face to collar face, is L2 + L3 = 29 + 5 = 34 mm (§8).
- The same pattern applies to SFU1605/1610 + BK12/BF12 (Ø12 h7 × 39 or 36, M12×1 × 14, Ø10 h7 × 15; float Ø10 × 11) and SFU2005 + BK15/BF15 (Ø15 × 40, M15×1 × 12, Ø12 × 20; float Ø15 × 13).
- THK's wrench flats (J/N/H) do not fit on a 12 mm screw with BK10, since J = 10 is too close to Ø12. Treat them as optional for d = 12.
- Make the shoulder diameter at the screw end ≤ the root diameter, e.g. 9.0–9.3 mm for a 9.79 mm root, per Hiwin's 0.5–1.0 mm rule. This lets an internal-return nut be threaded on or off the end.

### Gaps
- No machine-readable clone-vendor drawing of a "standard SFU1204 BK/BF end" was found. Vendor drawings are images on eBay/AliExpress pages, so the actual E (36 or 39) used by clones is unconfirmed.
- THK and TBI give no chamfer or undercut sizes for the thread run-out.

---

## 3. Efficiency, drive torque, back-drive torque and preload drag torque

### Takeaway
Use Hiwin's formulas (θ = lead angle in degrees; the source labels it α):
- forward efficiency η1 = tanθ / tan(θ+β);
- reverse efficiency η2 = tan(θ−β) / tanθ;
- θ = atan(l/(π·Dm)), β = atan(μ).

μ is 0.003–0.01; TBI uses μ = 0.01 for rolled screws and 0.005 for ground. A rolled 1204 then gives η1 ≈ 0.91 and η2 ≈ 0.90. Trapezoidal screws with μ = 0.1–0.2 give 0.3–0.46 and self-lock at small leads.

The torques are:
- drive torque T = F·l/(2π·η1);
- back-drive torque T = F·l·η2/(2π);
- preload drag torque Td = Kp·P·l/(2π), with Kp = 0.05/√(tanθ).

### Cited Findings
- **Efficiency claims [maker].** Hiwin: "Ballscrews can reach an efficiency as high as 90% ... the torque requirement is approximately one third of that of conventional screws". Its Fig 2.2 plots efficiency against lead angle 0–10° for μ = 0.003, 0.005 and 0.01 (ball screws) and μ = 0.1 and 0.2 ("conventional lead screw"), for both forward and reverse transmission. — [Hiwin §2.1, p.3](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Efficiency formulas, Hiwin M3–M6 [maker]:**
  - η1 = tan α / tan(α+β) = (1 − μ tan α)/(1 + μ/tan α);
  - η2 = tan(α−β)/tan α = (1 − μ/tan α)/(1 + μ tan α);
  - α = tan⁻¹(l/πDm), β = tan⁻¹ μ;
  - "β: friction angle (0.17°~0.57°)", "μ: friction coefficient (0.003~0.01)"; Dm = pitch circle diameter.

  Source: [Hiwin p.23](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **TBI friction coefficients [maker]:** "μ : Friction Coefficient (Ground Ball Screw μ=0.005, Rolled Ball Screw μ=0.01)". TBI labels the plots "Positive Efficiency η1" for rotary→linear and "Negative Efficiency η2" for linear→rotary. — [TBI Fig 1.1.1, C02](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Drive torque, Hiwin M19 [maker]:** Ta = Fb·l/(2π·η1), with η1 = 0.9–0.95. Fb = Fbm + μ·W for horizontal motion, where μ is the guide friction.
- **Reverse transmission, Hiwin M20 [maker]:** Tc = Fb·l·η2/(2π).
- **Motor torque, Hiwin M21 [maker]:** TM = (Ta + Tb + Td)·N1/N2. Tb = support-bearing friction torque; Td = preload drag torque.
- **Acceleration, Hiwin M22–M24 [maker]:** T′a = J·α. J sums the motor, gear, screw and load inertias; the load term is (W/g)(l/2π)².

  Source for M19–M24: [Hiwin p.28](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Preload drag torque, Hiwin M2 [maker]:** Td = Kp·P·l/(2π), with Kp = 1/η1 − η2 ("between 0.1 and 0.3"), approximated as Kp = 0.05/√(tan α). Preload from the mean load, M1: P = Fbm/2.8. Hiwin measures drag torque per JIS B1192. — [Hiwin p.23](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **THK reference preload torque, eq. 4 [maker]:** Tp = 0.05·(tanβ)^−0.5·Fa0·Ph/(2π) [N·mm], where β is the lead angle, Fa0 the applied preload (N) and Ph the lead (mm). THK follows JIS B 1192 (ISO 3408). — [THK A15-22](https://tech.thk.com/en/products/pdf/en_a15_011.pdf)
- **Preload limits [maker]:**
  - Hiwin: "maximum preload used for CNC machine tools should not exceed 8% of the basic dynamic load C". Offset-pitch single-nut preload is best "below 5% of dynamic load (C)". — [Hiwin p.14, p.22](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
  - TBI, double nut: set preload "under 1/3 of the maximum axial load". When the load reaches about 3× preload, the preloaded nut's displacement is half that of a single nut. — [TBI C22–C23](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)

**[Derived] efficiencies.** PCD from Hiwin; μ per Hiwin/TBI; Kp = 0.05/√tanθ.

| Screw | lead angle θ | η1 / η2 at μ = 0.005 | η1 / η2 at μ = 0.01 | Kp |
|---|---|---|---|---|
| 1204 (Dm 12.25) | 5.93° | 0.954 / 0.951 | 0.911 / 0.903 | 0.155 |
| 1605 (Dm 16.6) | 5.48° | 0.950 / 0.947 | 0.905 / 0.895 | 0.161 |
| 1610 (Dm 16.6) | 10.85° | 0.974 / 0.973 | 0.949 / 0.946 | 0.114 |
| 2005 (Dm 20.6) | 4.42° | 0.939 / 0.935 | 0.885 / 0.870 | 0.180 |

**[Derived] trapezoidal comparison.** Effective friction angle ρ′ = atan(μ/cos15°) for the 30° Tr flank, on the pitch diameter d2. The flank correction is standard thread mechanics, not from the sources above.

| Thread | θ | η at μ = 0.1 | η at μ = 0.2 | Back-drives? |
|---|---|---|---|---|
| Tr12×3 (d2 10.5) | 5.20° | 0.46 | 0.30 | No: self-locking, θ < ρ′ = 5.9° |
| Tr8×8 (4-start, d2 7.0) | 19.99° | 0.75 | 0.59 | Yes: η2 = 0.69 to 0.40 |

**[Derived] drive torque** T = F·l/(2π·0.9):

| Axial load | lead 4 | lead 5 | lead 10 |
|---|---|---|---|
| 200 N | 0.14 N·m | 0.18 N·m | 0.35 N·m |
| 500 N | 0.35 N·m | 0.44 N·m | 0.88 N·m |
| 1000 N | 0.71 N·m | 0.88 N·m | 1.77 N·m |

**[Derived] preload drag torque** from Hiwin M2, with Ca from TBI:

| Screw | P = 2% Ca | P = 5% Ca | P = 8% Ca |
|---|---|---|---|
| SFU1204 (Ca 8.85 kN) | 0.017 N·m | 0.044 N·m | 0.070 N·m |
| SFNU1605 (Ca 13.5 kN) | 0.035 N·m | 0.087 N·m | 0.139 N·m |

### Inferences
- For checks, use η1 = 0.9 for a rolled screw (TBI's μ = 0.01) and η2 = 0.9 for back-driving. Hiwin's suggested η1 = 0.9–0.95 applies to ground screws.
- On a NEMA 23 router axis, preload drag (≤ 0.07 N·m for a lightly preloaded 1204) is small against cutting and inertia torque. It matters only when budgeting a small motor at high speed.

### Gaps
- No published "typical preload torque" table for SFU nuts was found. TBI rolled nuts ship at P0, with clearance and no preload. The numbers above use Hiwin's/THK's formula with assumed preloads.
- No manufacturer value for BK10/BF10 bearing friction torque (Hiwin's Tb) was found.

---

## 4. Backlash and axial play by grade and nut type

### Takeaway
Rolled single nuts as shipped have clearance:
- THK maximum: 0.05 mm for 6–12 mm screws, 0.1 mm for 14–28 mm.
- TBI P0 maximum: 0.05 mm for Ø4–14, 0.08 mm for Ø15–40.
- Hiwin precision-rolled maximum: 0.02 mm for 2–2.381 mm balls, 0.04 mm for 3.175–3.969 mm balls.

Ground nuts are 5–25 µm (Hiwin C0–C6), or 0 to 0.05 mm by THK clearance class (G0–G3). Zero play needs preload from oversized balls (4-point contact), an offset-pitch single nut, or a double nut with a spacer. TBI ships rolled nuts at P0 (clearance); P1 is on request.

### Cited Findings
- **THK rolled screws, Table 13 [maker].** Maximum axial clearance (mm) by screw OD:

  | Screw OD | 6–12 | 14–28 | 30–32 | 36–45 | 50 |
  |---|---|---|---|---|---|
  | Max clearance | 0.05 | 0.1 | 0.14 | 0.17 | 0.2 |

  Source: [THK A15-19](https://tech.thk.com/en/products/pdf/en_a15_011.pdf)
- **THK precision screws, Table 10 [maker].** Clearance classes: G0 "0 or less", GT 0–0.005, G1 0–0.01, G2 0–0.02, G3 0–0.05 mm. — [THK A15-19](https://tech.thk.com/en/products/pdf/en_a15_011.pdf)
- **TBI, Table 1.3.5 [maker].** Maximum axial clearance (P0), rolled vs ground:

  | Diameter | Rolled | Ground |
  |---|---|---|
  | Ø4–14 | 0.05 | 0.015 |
  | Ø15–40 | 0.08 | 0.025 |
  | Ø50–100 | 0.12 | 0.05 |

  Preload grades: P0 = axial play, no preload; P1 = no play, no preload; P2/P3/P4 = light/medium/heavy preload. — [TBI C07](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **TBI rolled series [maker]:** "The standard preloading for Rolled Ball Screw is P0. If P1 preloading is required, please contact TBI". Ball nuts "are standardized with P0 preloaded, preload value can be adjusted through reballing". — [TBI C64, C67](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Hiwin precision-rolled, Table 7.2 [maker].** Maximum axial play by ball diameter:

  | Ball (mm) | ≤1.2 | 2–2.381 | 3.175–3.969 | 4.763 | 6.35–7.144 | 7.938 | 9.525 | ≥12.7 |
  |---|---|---|---|---|---|---|---|---|
  | Play (mm) | 0.01 | 0.02 | 0.04 | 0.05 | 0.07 | 0.08 | 0.09 | 0.11 |

  Source: [Hiwin p.153](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Hiwin ground screws, Table 4.4 [maker].** Standard axial play C0–C2 5 µm, C3 10, C4 15, C5 20, C6 25 µm. — [Hiwin p.16](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Lead accuracy e300 per 300 mm [maker].**
  - Hiwin Table 4.3: C3 8 µm, C5 18 (JIS) / 23 (ISO/DIN), C7 50 (JIS) / 52 (ISO/DIN), C10 210 µm.
  - Hiwin rolled Table 7.1: C6 23, C7 50, C8 100, C10 210 µm. "HIWIN makes precision grade rolled ballscrew up to C6 grade".
  - TBI rolled: C5 23, C7 50, C10 210 µm. "C7 and C10 Screws have been Standardized. C5 on request."

  Sources: [Hiwin p.16, p.153](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf); [TBI C64, C67](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Preload methods [maker].** Hiwin lists:
  - a double nut with a spacer: "tension preload" uses an oversize spacer, "compression preload" an undersize one;
  - a single nut with "oversized balls ... to contact at four points";
  - "offset pitch" single nuts.

  The Gothic-arch track has two kinds of backlash: a clearance backlash Sa, which preload removes, and an elastic "deflection backlash" Δl. — [Hiwin p.22](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Vendor and community [vendor/community]:**
  - Hobby SFU1204 screws are sold as "C7 rolled". — [VXB SFU1204](https://vxb.com/products/sfu1204-ball-screw-with-12mm-shaft-and-matched-nut)
  - One forum user measured "screw 0.02 mm, nut 0.07 mm". The user called SFU1204/1605 from Chinese vendors "very hit and miss", with variable internal backlash. This rests on a search snippet; the page was not read in full. — [CNCarena forum](https://de.cncarena.com/forum/user-post-list/634018-iceturf/)

### Inferences
- For a cheap SFU1204 single nut, model axial play as 0.02–0.05 mm. 0.02 is Hiwin's rolled maximum for 2.381 mm balls; 0.05 is THK's and TBI's maximum for screws ≤ 12–14 mm. Use 0.05 mm as the default "worst case" in a backlash check, and 0.08–0.1 mm for 16–20 mm rolled nuts.
- C7 means ±50 µm per 300 mm cumulative lead error. That is larger than the backlash. Firmware backlash compensation can fix play, but not lead error.

### Gaps
- No clone vendor publishes a measured play spec. The only measured figure is one forum snippet.

---

## 5. Axial stiffness: screw, nut, support bearings, and the series total

### Takeaway
1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kh.
- Screw shaft: Ks = A·E/(1000·L) [N/µm] for fixed-free or fixed-supported, and 4·A·E/(1000·L) at mid-span for fixed-fixed. A = π·d_r²/4 and E = 206 GPa.
- Nut: scale the catalogue K by 0.8·(load/reference)^(1/3).
- BK10 bearing pair: 65 N/µm; BK12: 88 N/µm (THK).

For SFU1204 on BK10/BF10 with 400 mm from the fixed bearing to the nut, the total is about 20 N/µm, or about 26 µm at 500 N. SFU1605 gives about 29 N/µm.

### Cited Findings
- **THK system rigidity [maker]:** δ = Fa/K, with 1/K = 1/KS + 1/KN + 1/KB + 1/KH (eq. 36–37).
  - KS = A·E/(1000·L) for "Fixed-Supported or Fixed-Free" (eq. 38).
  - KS = A·E·L/(1000·a·b) for fixed-fixed (eq. 39). This is lowest at a = b = L/2, where KS = 4A·E/(1000L).
  - A = π·d1²/4, d1 = thread minor diameter, E = 2.06×10⁵ N/mm², L = distance between mounting surfaces.

  Source: [THK A15-51/52](https://tech.thk.com/en/products/pdfs/en_a15_051.pdf)
- **THK nut rigidity [maker]:**
  - Without preload, the table K is the theoretical rigidity at an axial load of 30% Ca, and THK says to use about 80% of it: KN = K·(Fa/0.3Ca)^(1/3)·0.8 (eq. 40).
  - With preload, the table K is at a 10% Ca preload: KN = K·(Fa0/0.1Ca)^(1/3)·0.8 (eq. 41).
  - Support bearing (angular contact): KB = 3Fa0/δa0, with δa0 = (0.45/sinα)(Q²/Da)^(1/3) and Q = Fa0/(Z·sinα) (eq. 42).

  Source: [THK A15-53/54](https://tech.thk.com/en/products/pdfs/en_a15_051.pdf)
- **Hiwin [maker]:** 1/Kbs = 1/Ks + 1/Kn (M34).
  - Ks = 67.4·dr²/L1 kgf/µm for fixed-fixed (M35) and Ks = 16.8·dr²/L1 for fixed-free (M36).
  - Nut K is tested "using an axial force equal to the highest possible preload of 10% dynamic load (C)". Below that, Kn = 0.8·K·(P/0.1C)^(1/3) (M38).
  - "Single nut with backlash is calculated when the external axial force is equal to 0.28 C": Kn = 0.8·K·(Fb/(2.8×0.1C))^(1/3) (M39).
  - The feed system also includes Kb (support bearing) and Kt (table mounting).

  Source: [Hiwin p.34](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Nut stiffness values [maker]:**
  - Hiwin 12-4B1: 18.6 kgf/µm (182 N/µm); 12-4C1: 25.4; 16-5B1: 24.1 (236 N/µm); 16-5C1: 33. — [Hiwin p.43](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
  - TBI SFU01204-4: 26 kgf/µm (255 N/µm); SFNU01605-4: 32; SFNU02005-4: 39. — [TBI C76](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **TBI double nut [maker]:** KN = 6·P_PL/δNS, i.e. twice the single-nut rigidity when the load ≈ 3× preload. — [TBI C22](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Support-unit bearing rigidity (THK, axial) [maker]:**

  | Unit | Bearing | Rigidity |
  |---|---|---|
  | BK10/FK10 | 7000 DF P5 | 65 N/µm |
  | BK12/FK12 | 7001 | 88 N/µm |
  | BK15/FK15 | 7002 | 100 N/µm |
  | BK17 | 7203 | 125 N/µm |
  | BK20 | 7004 | 140 N/µm |

  The bearings are angular contact, "contact angle: 30°; DF configuration". — [THK A15-321, A15-324](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)
- **TBI BK sheet [maker]** gives 9.6, 10.6 and 11.5 kgf/µm for BK10, BK12 and BK15 (94, 104 and 113 N/µm). The column headings on this sheet are garbled (see §8). — [TBI BK sheet](https://anaheimautomation.com/media/anaheim/files/manuals/linearcomponents/L011175_-_TBI_Support_Unit_BK_Series.pdf)

**[Derived] screw stiffness Ks (N/µm)**, using root diameters from Hiwin:

| Screw (d_r) | fixed-free / fixed-supported, L = 200 | 300 | 400 | 450 | fixed-fixed min, L = 300 | 400 | 450 |
|---|---|---|---|---|---|---|---|
| 1204 (9.792) | 77.6 | 51.7 | 38.8 | 34.5 | 207 | 155 | 138 |
| 1605 (13.324) | 143.6 | 95.7 | 71.8 | 63.8 | 383 | 287 | 255 |
| 2005 (17.324) | 242.8 | 161.9 | 121.4 | 107.9 | 647 | 486 | 432 |

**[Derived] series totals.** Single nut with backlash, Hiwin M39, at Fb = 500 N; Kb from THK:
- **SFU1204, BK10, L = 400:** Ks 38.8 + Kn 99.8 + Kb 65 in series → K ≈ 19.5 N/µm, δ ≈ 26 µm at 500 N. At L = 300: K ≈ 22.3 N/µm, δ ≈ 22 µm.
- **SFU1605, BK12, L = 400:** Ks 71.8 + Kn 109 + Kb 88 in series → K ≈ 29 N/µm, δ ≈ 17 µm. At L = 300: K ≈ 32 N/µm, δ ≈ 15.5 µm.
- **Nut stiffness at Fb = 200 N:** Kn ≈ 74 N/µm (12-4B1) and 80 N/µm (16-5B1). Applying THK eq. 40 to TBI's K instead gives 86–125 N/µm.

### Inferences
- With BK/BF, axial load is carried only between the BK pair and the nut. Ks therefore uses the distance from the BK bearing to the nut, and stiffness is worst when the nut is at the far (BF) end.
- On a desktop router the shaft dominates at long spans, and the support bearing at short spans. Going from 1204 to 1605 roughly doubles shaft stiffness (d_r² ratio 1.85).
- Kh (nut bracket, printed or aluminium housing) is not included above. A printed nut mount can easily be the weakest spring.

### Gaps
- TBI's K basis (load level) was not stated in the extracted text.
- No published stiffness was found for clone BK10 units.

---

## 6. Critical speed, buckling, the DN limit, and a worked example for a 12 mm screw

### Takeaway
The formulas below already include the makers' safety factors (0.8 on critical speed, 0.5 on buckling).
- **Critical speed:** N = λ2·d_r/L²·10⁷ rpm. λ2 = 3.4 (fixed-free), 9.7 (supported-supported), 15.1 (fixed-supported), 21.9 (fixed-fixed).
- **Buckling:** P = η2·d_r⁴/L²·10⁴ N. η2 = 1.3 (fixed-free), 10 (fixed-supported), 20 (fixed-fixed); TBI gives 5.1 for supported-supported, in kgf, ≈ 5 in N.
- **DN limit:** Dm·n ≤ 50,000 for rolled screws (TBI) or ≤ 70,000 (THK, Hiwin).

For SFU1204 on BK10/BF10 at 300–450 mm the critical speed is 7,300–16,400 rpm. The DN limit, about 4,100 rpm (50k) or 5,700 rpm (70k), governs. Fixed-free (no BF) drops to 1,640–3,700 rpm.

### Cited Findings
- **THK critical speed, eq. 7 [maker]:** N1 = (60·λ1²/(2π·ℓb²))·√(E·10³·I/(γ·A))·0.8 = λ2·(d1/ℓb²)·10⁷ min⁻¹.

  | Mounting | λ1 | λ2 |
  |---|---|---|
  | Fixed-free | 1.875 | 3.4 |
  | Supported-supported | 3.142 | 9.7 |
  | Fixed-supported | 3.927 | 15.1 |
  | Fixed-fixed | 4.73 | 21.9 |

  E = 2.06×10⁵ N/mm², γ = 7.85×10⁻⁶ kg/mm³, d1 = thread minor diameter. — [THK A15-32](https://tech.thk.com/en/products/pdfs/en_a15_032.pdf)
- **THK buckling, eq. 5 [maker]:** P1 = (η1·π²·E·I/ℓa²)·0.5 = η2·(d1⁴/ℓa²)·10⁴ N.

  | Mounting | η1 | η2 |
  |---|---|---|
  | Fixed-free | 0.25 | 1.3 |
  | Fixed-supported | 2 | 10 |
  | Fixed-fixed | 4 | 20 |

  Permissible tensile/compressive load (yield), eq. 6: P2 = σ·π·d1²/4 = 116·d1² N, with σ = 147 MPa. — [THK A15-30](https://tech.thk.com/en/products/pdfs/en_a15_030.pdf)
- **TBI [maker]:**
  - Buckling: P = α·N·π²·E·I/L² = m·dr⁴/L²·10³ kgf, with α = 0.5. m (N) = 5.1 (1) floated-floated, 10.2 (2) fixed-floated, 20.3 (4) fixed-fixed, 1.3 (1/4) fixed-free. Allowable tensile/compressive load P = 11.8·dr² kgf.
  - Critical speed: n = f·dr/L²·10⁷ rpm, with α = 0.8. f = 9.7 floated-floated, 15.1 fixed-floated, 21.9 fixed-fixed, 3.4 fixed-free. "When ε, the ratio of screw length and shaft diameter has exceeded 70, please contact" TBI.
  - Dm·n: "For precision (Ground shaft C7 to C0) Dm × N ≤ 70,000"; "For general industry (Rolled shaft) Dm × N ≤ 50,000".

  Source: [TBI C13, C16](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Hiwin [maker]:**
  - Buckling: Fk = 40720·Nf·dr⁴/Lt² kgf, and Fp = 0.5·Fk (M29–M30). Nf = 1.0 fixed-fixed, 0.5 fixed-supported, 0.25 supported-supported, 0.0625 fixed-free.
  - Critical speed: Nc = 2.71×10⁸·Mf·dr/Lt² rpm, and Np = 0.8·Nc (M31–M32). Mf = 1, 0.689, 0.441 and 0.157 for the same four mountings.
  - "Dm × N ≤ 70,000" (M33). Hiwin applies "structure enhancement" for 70,000–180,000.

  Source: [Hiwin p.32–33](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **Hiwin's mounting convention, Fig 3.4 [maker].** The nut acts as a support for buckling:
  - fixed-fixed: buckling F-F, critical speed F-F;
  - fixed-supported: buckling F-F, critical speed F-S;
  - both supported: buckling F-S, critical speed F-S;
  - fixed-free: buckling F-F, critical speed F-free.

  Source: [Hiwin p.10](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **THK DN for rolled models [maker]:** BLK/BLR (and WTF/CNF) N2 = 70,000/D. JPF/BNT/MTF N2 = 50,000/D. The permissible speed is "the lower of" the critical speed and the DN speed; D is the ball centre-to-centre diameter. — [THK A15-33](https://tech.thk.com/en/products/pdfs/en_a15_032.pdf)

**[Derived] worked example: SFU1204, d_r = 9.792, D = 12.25**

Critical speed (rpm), THK eq. 7:

| L (mm) | fixed-free | supported-supported | fixed-supported (BK/BF) | fixed-fixed |
|---|---|---|---|---|
| 300 | 3,699 | 10,554 | 16,429 | 23,827 |
| 350 | 2,718 | 7,754 | 12,070 | 17,506 |
| 400 | 2,081 | 5,936 | 9,241 | 13,403 |
| 450 | 1,644 | 4,690 | 7,302 | 10,590 |

- DN limit: 50,000/12.25 = 4,082 rpm (16.3 m/min at 4 mm lead); 70,000/12.25 = 5,714 rpm (22.9 m/min).
- Buckling (N), THK eq. 5, η2 = 1.3 / 10 / 20 (fixed-free / fixed-supported / fixed-fixed):

  | L (mm) | fixed-free | fixed-supported | fixed-fixed |
  |---|---|---|---|
  | 300 | 1,328 | 10,215 | 20,430 |
  | 400 | 747 | 5,746 | 11,492 |
  | 450 | 590 | 4,540 | 9,080 |

- Yield limit P2 = 116·d_r² = 11,122 N. TBI's ε = 70 limit means L/d > 70, i.e. about 840 mm for d = 12.

**[Derived] 16 mm and 20 mm screws** (λ2 = 3.4 / 15.1 / 21.9; η2 = 1.3 / 10 / 20):
- **SFU1605/1610 (d_r 13.324, D 16.6):**
  - L = 600: critical speed 1,258 / 5,589 / 8,105 rpm; buckling 1,138 / 8,755 / 17,509 N.
  - L = 800: 708 / 3,144 / 4,559 rpm.
  - DN limits: 3,012 rpm (50k) and 4,217 rpm (70k).
- **SFU2005 (d_r 17.324, D 20.6):**
  - L = 800: 920 / 4,087 / 5,928 rpm.
  - DN limits: 2,427 rpm (50k) and 3,398 rpm (70k).

### Inferences
- On a desktop BK/BF axis of ≤ 450 mm, critical speed and buckling do not bind; the DN limit and motor torque at speed do. Stepper pull-out torque usually limits a 1204 to well under 1,500–2,000 rpm, so DN is a ceiling check rather than the design driver.
- An aicad check should compute N1 with the BK/BF case as fixed-supported. Use the bearing-centre-to-bearing-centre span for critical speed, and the fixed-bearing-to-farthest-nut-position distance for buckling and stiffness. It should report min(N1, N2).
- If only one BK is used (no BF), use the fixed-free factors. Speed drops about 4.4× and buckling about 7.7×.

### Gaps
- TBI does not publish Dm for the SFU01204, so Hiwin's 12.25 was used.
- No manufacturer worked example for exactly 12 mm and 300–450 mm was found; the tables above are derived.

---

## 7. Back-driving on a vertical axis and how to hold it

### Takeaway
Yes. A rolled ball screw has η2 ≈ 0.87–0.95, so it back-drives whenever F·l·η2/(2π) exceeds the friction of the nut, seals and bearings. A 5 kg Z carriage on a 1204 produces about 28 mN·m at the screw; on a 1610 it produces about 74 mN·m.

Ways to hold the axis:
- a power-off (spring-applied) brake on the motor or screw;
- a counterbalance (gas strut, constant-force spring, or counterweight);
- an energized stepper's holding torque;
- a self-locking trapezoidal screw (θ < ρ′), at the cost of about 0.3–0.46 efficiency.

### Cited Findings
- **Reverse efficiency [maker].** Hiwin defines reverse transmission (linear→rotary) with η2 and torque Tc = Fb·l·η2/(2π) (M20). Its efficiency figure shows reverse efficiency of ball screws staying high from small lead angles upward, while "conventional lead screw" reverse efficiency falls to zero at small lead angles. — [Hiwin p.3, p.28](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- **TBI [maker]** plots "Negative Efficiency η2" for "Special usage (to convert linear motion to rotary motion)". — [TBI C02](https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf)
- **Back-drive check [vendor/editorial]:**
  - Back-driving torque uses F, lead and reverse efficiency, with "0.8 to 0.9 for ball screws".
  - Rule: if the back-driving torque is below the system friction (nut drag, seals, end bearings), back-driving is unlikely. The worked example compares 0.13 N·m with 0.26 N·m of friction.
  - The page also gives a rule of thumb, "use a lead that is less than 1/3 the diameter of the screw". This conflicts with the efficiency math above: a 1204 has lead/d = 1/3 and η2 ≈ 0.9. Treat the rule as unreliable.

  Source: [Linear Motion Tips](https://www.linearmotiontips.com/how-to-determine-if-a-screw-will-back-drive/)
- **Brakes [editorial, search snippet only].** "Unlike Acme screws, which have enough internal friction to hold their position, the low friction in ball screws tends to let them back drive under load, making a brake necessary in most vertical mounting applications". Ball-screw brakes are "spring-engaged brakes mounted on the machined end of a ball screw". These quotes come from a search summary of the pages below; the Thomson page returned 403. — [Machine Design](https://www.machinedesign.com/motors-drives/article/21826986/brakes-beat-ball-screw-back-drive); [Nexen ball screw brakes](https://www.nexengroup.com/rotary-motion-control/precision-brakes/ball-screw-brakes); [Thomson](https://www.thomsonlinear.com/en/support/tips/can-ball-screws-be-used-in-vertical-applications-without-back-driving)

**[Derived] back-drive torque at the screw**, T = m·g·l·η2/(2π), with η2 at μ = 0.01 from §3:

| Moving mass | SFU1204 (η2 0.903) | SFU1605 (0.895) | SFU1610 (0.946) |
|---|---|---|---|
| 3 kg | 16.9 mN·m | 21.0 mN·m | 44.3 mN·m |
| 5 kg | 28.2 mN·m | 34.9 mN·m | 73.8 mN·m |
| 8 kg | 45.1 mN·m | 55.9 mN·m | 118.2 mN·m |
| 10 kg | 56.4 mN·m | 69.9 mN·m | 147.7 mN·m |

**[Derived] self-locking condition:** θ < ρ′ = atan(μ/cos15°).
- Tr12×3: θ 5.2° < ρ′ 5.9° at μ 0.1, so it self-locks.
- Tr8×8 (4-start): θ 20°, so it back-drives.

### Inferences
- **Sizing rule for a holding element:**

  T_hold ≥ S·(m·g + F_cut,up)·l·η2/(2π) − T_friction,min

  with S ≈ 2. Take T_friction,min ≈ 0 for an unpreloaded clone nut, because drag varies along the stroke.
- An energized NEMA 23 stepper (≥ 1 N·m holding) holds any desktop Z easily. When unpowered, only detent torque and friction hold it, typically tens of mN·m. So a 1204 Z with a ≥ 5 kg spindle carriage can drift or drop when the drivers are disabled. A 1605 or 1610 is worse.
- **Counterbalance:** a gas strut or constant-force spring sized to about m·g cancels most of the static term, and also offloads the motor during up-moves.
- **Alternatives:** a timing-belt reduction between motor and screw multiplies the effective holding torque by the ratio. A Z on a self-locking Tr screw avoids the issue but costs efficiency and adds backlash.

### Gaps
- No manufacturer gives an explicit "brake required" statement in the pages read. The brake guidance is from editorial pages read through search snippets.
- Stepper detent-torque figures were not sourced here; see the motor research notes.

---

## 8. BK10/BF10, BK12/BF12, FK10/FF10, FK12/FF12 support units: dimensions, bearings, ratings

### Takeaway
The THK tables give exact envelopes and hole patterns.
- **BK10:** 60 W × 39 H × 25 L, centre height 22 ±0.02. Four Ø6.6 through holes with Ø10.8 × 5 counterbores (M6 cap screws), on a 46 × 13 mm pattern centred in the length. Bearing pair: 7000 DF P5.
- **BF10:** 60 × 39 × 20, same centre height. Two Ø6.6 holes at 46. Bearing: 608ZZ with a C8 snap ring.
- **BK12/BF12:** same footprint, 43 tall, centre height 25. Bearings 7001 DF and 6000ZZ.
- **FK10/FF10:** round flanged units. Pilot Ø34 g6 and Ø28 g6, square/round flanges 42/52 and 35/43.

Axial ratings (THK): BK10 Ca 6.08 kN, permissible 3.1 kN, 65 N/µm; BK12 Ca 6.66 kN, 3.25 kN, 88 N/µm.

### Cited Findings

**THK square fixed-side unit, Model BK [maker].** The drawing was checked as an image.
- Housing width B, height H, b = centre to side datum (±0.02), h1 = centre height (±0.02), B1 = width of the raised body, H1 = height of the side ears.
- "4-φd1 through hole, φd2 counter bore depth h": 2 holes per ear. The ears are P apart (across). Along the axis the holes are C1 apart, C2 from the face, which places them symmetric in L for BK10/12 (6 + 13 + 6 = 25).
- M = the lock nut's set-screw size. T is drawn as □T at the lock nut. D and t are the screw-side collar's OD and width.
- Parts: housing, bearing set, holding lid, 2 collars, 2 seals, lock nut, and a hex socket set screw with set piece.

Source: [THK A15-332/333](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

| BK | bore d | L | L1 | L2 | L3 | B | H | b | h1 | B1 | H1 | P | C1 | C2 | d1 | d2 | h | M | T | D | t | Bearing | kg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BK10 | 10 | 25 | 5 | 29 | 5 | 60 | 39 | 30 | 22 | 34 | 32.5 | 46 | 13 | 6 | 6.6 | 10.8 | 5 | M3 | 16 | 13.9 | 5 | 7000 DF P5 | 0.39 |
| BK12 | 12 | 25 | 5 | 29 | 5 | 60 | 43 | 30 | 25 | 35 | 32.5 | 46 | 13 | 6 | 6.6 | 10.8 | 1.5 | M3 | 19 | 14.9 | 5 | 7001 DF P5 | 0.41 |
| BK15 | 15 | 27 | 6 | 32 | 6 | 70 | 48 | 35 | 28 | 40 | 38 | 54 | 15 | 6 | 6.6 | 11 | 6.5 | M3 | 22 | 19.5 | 6 | 7002 DF P5 | 0.57 |
| BK20 | 20 | 35 | 8 | 43 | 8 | 88 | 60 | 44 | 34 | 52 | 50 | 70 | 19 | 8 | 9 | 14 | 8.5 | M4 | 30 | 27.4 | 8 | 7004 DF P5 | 1.19 |

**THK square supported-side unit, Model BF [maker].** "2-φd1 through hole, φd2 counter bore depth h". Parts: housing, bearing, snap ring. — [THK A15-340/341](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

| BF | bore d | L | B | H | b | h1 | B1 | H1 | P | d1 | d2 | h | Bearing | Snap ring | kg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BF10 | 8 | 20 | 60 | 39 | 30 | 22 | 34 | 32.5 | 46 | 6.6 | 10.8 | 5 | 608ZZ | C8 | 0.29 |
| BF12 | 10 | 20 | 60 | 43 | 30 | 25 | 35 | 32.5 | 46 | 6.6 | 10.8 | 1.5 | 6000ZZ | C10 | 0.30 |
| BF15 | 15 | 20 | 70 | 48 | 35 | 28 | 40 | 38 | 54 | 6.6 | 11 | 6.5 | 6002ZZ | C15 | 0.38 |
| BF20 | 20 | 26 | 88 | 60 | 44 | 34 | 52 | 50 | 70 | 9 | 14 | 8.5 | 6004ZZ | C20 | 0.76 |

**THK round fixed-side unit, Model FK (sizes 10–30) [maker].** Flange: a square of side B with corners turned to ØA. "4-φd1 through hole, φd2 counter bore depth h (90° equidistant)" on PCD; spigot ØD g6. Mounting method A (L1, T1) puts the flange at the motor end; method B (L2, T2) is the alternative. — [THK A15-336/337](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

| FK | d | L | H (flange thick) | F | E | D g6 | A | PCD | B | L1 / T1 | L2 / T2 | d1 / d2 / h | M | T | D (collar) / t | Bearing | kg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FK10 | 10 | 27 | 10 | 17 | 29.5 | 34 (−0.009/−0.025) | 52 | 42 | 42 | 7.5 / 5 | 8.5 / 6 | 4.5 / 8 / 4 | M3 | 16 | 13.9 / 5.5 | 7000 DF P5 | 0.21 |
| FK12 | 12 | 27 | 10 | 17 | 29.5 | 36 (−0.009/−0.025) | 54 | 44 | 44 | 7.5 / 5 | 8.5 / 6 | 4.5 / 8 / 4 | M3 | 19 | 14.9 / 5.5 | 7001 DF P5 | 0.22 |
| FK15 | 15 | 32 | 15 | 17 | 36 | 40 | 63 | 50 | 52 | 10 / 6 | 12 / 8 | 5.5 / 9.5 / 6 | M3 | 22 | 19.5 / 10 | 7002 DF P5 | 0.39 |

**THK round supported-side unit, Model FF [maker].** 4 holes at 90° on PCD; spigot ØD g6. — [THK A15-342/343](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

| FF | d | L | H | F | D g6 | A | PCD | B | d1 / d2 / h | Bearing | Snap ring | kg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FF10 | 8 | 12 | 7 | 5 | 28 (−0.007/−0.02) | 43 | 35 | 35 | 3.4 / 6.5 / 4 | 608ZZ | C8 | 0.07 |
| FF12 | 10 | 15 | 7 | 8 | 34 (−0.009/−0.025) | 52 | 42 | 42 | 4.5 / 8 / 4 | 6000ZZ | C10 | 0.11 |
| FF15 | 15 | 17 | 9 | 8 | 40 | 63 | 50 | 52 | 5.5 / 9.5 / 5.5 | 6002ZZ | C15 | 0.20 |

**Bearing ratings, THK "Model Numbers of Bearings and Characteristic Values" [maker]** — [THK A15-324](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

Fixed side (axial):

| Units | Bearing | Ca (kN) | Permissible load (kN) | Rigidity (N/µm) |
|---|---|---|---|---|
| EK/FK/BK10 | 7000 equiv. DF P5 | 6.08 | 3.1 | 65 |
| EK/FK/BK12 | 7001 | 6.66 | 3.25 | 88 |
| EK/FK/BK15 | 7002 | 7.6 | 4 | 100 |
| BK17 | 7203 | 13.7 | 5.85 | 125 |
| BK20 | 7004 | 12.7 | 7.55 | 140 |
| EK/FK20 | 7204 | 17.9 | 9.5 | 170 |

Supported side (radial):

| Units | Bearing | C (kN) | C0 (kN) |
|---|---|---|---|
| EF/FF/BF10 | 608ZZ | 3.35 | 1.4 |
| EF/FF/BF12 | 6000ZZ | 4.55 | 1.96 |
| EF/FF/BF15 | 6002ZZ | 5.6 | 2.84 |
| BF20 | 6004ZZ | 9.4 | 5.05 |

THK notes that the fixed side uses a "JIS Class 5-compliant angular bearing provided with an adjusted preload" (contact angle 30°, DF), with lithium-soap grease and special seals. The supported side uses a deep-groove bearing. — [THK A15-320/321](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)

**Applicable screw diameters [maker]:**

| Unit | THK | Hiwin | TBI |
|---|---|---|---|
| BK10/BF10 | d 14–15 | d 10–15 | d 12, 14, 15 |
| BK12/BF12 | d 16–18 | d 14–18 | d 14, 15, 16 |
| BK15 | d 20 | — | — |

THK assigns d = 12 to FK8/EF8. — [THK A15-323](https://tech.thk.com/en/products/pdf/en_a15_319.pdf); [Hiwin p.11](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf); [TBI BK sheet](https://anaheimautomation.com/media/anaheim/files/manuals/linearcomponents/L011175_-_TBI_Support_Unit_BK_Series.pdf)

**TBI BK sheet [maker]** — [TBI BK sheet](https://anaheimautomation.com/media/anaheim/files/manuals/linearcomponents/L011175_-_TBI_Support_Unit_BK_Series.pdf)
- BK10 envelope matches THK exactly: d1 10, L 25, L1 5, L2 29, L3 5, C1 13, C2 6, B 60, H 39, b 30, h 22, B1 34, H1 32.5, P 46, X 6.6, Y 10.8, Z 5.
- Its rating columns read 620 kgf / 9.6 / 16,800 rpm for BK10 and 679 / 10.6 / 15,400 for BK12. 620 kgf = 6.08 kN and 679 kgf = 6.66 kN, which match THK's dynamic Ca, so the column heading "Static Axial Load" is likely mislabeled. The sheet's own feature list says "Dynamic Axial Load: Up to 27.5 kgf/μm", so the second column is stiffness in kgf/µm.
- Maximum speed: BK10 16,800 rpm, BK12 15,400 rpm. Accuracy suits C3/C5/C7 screws.

**Vendor clones [vendor]:** BK10 60×25×39 and BF10 60×20×39 "fits 12 mm ball screw". The same envelope as THK. — [VXB](https://vxb.com/products/fixed-side-and-bf10-end-supports-kit-for-sfu1204-r)

### Inferences
- For a catalog part, use THK's BK/BF tables as the canonical geometry. Clones copy them, as the VXB envelope and the TBI table show.
- BK10 counterbores take M6 socket-head screws: Ø6.6 clearance, Ø10.8 counterbore. The counterbore depth h for BK12/BF12 is only 1.5 mm. That is THK's printed value, and it suggests the BK12 ears are taller (H1 32.5 at a centre height of 25) with a shallow spot-face.
- Mount BK and BF from the same datum so that h1 matches: 22 for BK10/BF10, 25 for BK12/BF12. b = 30 ±0.02 gives a side datum for alignment.
- The screw's permissible axial load is about 3.1 kN for BK10 and about 3.25 kN for BK12. That is far above router cutting loads, so the bearing pair is a stiffness item, not a strength limit.

### Gaps
- The meaning of THK L1/L2/L3 was inferred from the side view. L = housing length, L1 = holding-lid protrusion on the motor side, L2 runs from the lock-nut face to the housing face, and L3 is the collar protrusion on the screw side. The table values are exact; the labels are my reading of the drawing.
- No published stiffness or speed for clone units.
- THK BF hole position along L was not dimensioned in the text. Assume it is centred.

---

## 9. Couplers from a 6.35/8 mm motor shaft to an 8/10 mm screw journal

### Takeaway
The figures below are for Misumi's 20 mm-class aluminium clamping couplings.

| Type (Misumi) | Length | Torque | Torsional stiffness | Lateral misalignment | Angular | Axial |
|---|---|---|---|---|---|---|
| Slit (CPLCN20) | 26 mm | 1 N·m | 170 N·m/rad | 0.10 mm | 2° | ±0.4 mm |
| Oldham (CPOC20) | 33 mm | 1.2 N·m | 60 N·m/rad | 1.5 mm | 3° | — |
| Jaw (CPJC20) | 30 mm | 1.8 / 3 / 5 N·m | 16 / 29 / 55 N·m/rad | 0.20 / 0.15 / 0.1 mm | 1° | — |

The jaw figures are for the blue, white and red spiders respectively.

Moving to the 25 mm class roughly doubles torque and stiffness. A slit or helical/beam coupler is stiffest, but it tolerates only about 0.1 mm of offset. An Oldham tolerates millimetres of offset but is softer. Hobby SFU1204 kits ship a "D20L25" 6.35×8 flexible coupler.

### Cited Findings

**Misumi slit couplings, clamping, aluminium CPLCN [maker]** — [Misumi 2019 US p.1124–1125](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf)
- Dimensions:

  | Size | L | ℓ (hub) | Bores offered | Clamp screws | Tightening torque |
  |---|---|---|---|---|---|
  | D20 | 26 | 7.5 | 5–8, incl. 6.35↔8 | 4 × M2.5 | 1 N·m |
  | D25 | 31 | 8.5 | 5–10, incl. 6.35↔8/10 and 8↔10 | 4 × M3 | 1.5 N·m |

- Characteristics:

  | Size | Torque | Max speed | Inertia | Stiffness | Lateral | Angular | Axial | Mass |
  |---|---|---|---|---|---|---|---|---|
  | D16 | 0.5 N·m | 39,000 r/min | 3.4×10⁻⁷ kg·m² | 80 N·m/rad | 0.10 mm | 2° | ±0.4 mm | 9.2 g |
  | D20 | 1 N·m | 31,000 r/min | 9.1×10⁻⁷ kg·m² | 170 N·m/rad | 0.10 mm | 2° | ±0.4 mm | 16 g |
  | D25 | 2 N·m | 25,000 r/min | 2.6×10⁻⁶ kg·m² | 380 N·m/rad | 0.15 mm | 2° | — | 28 g |

- Short type CPSCN D20: L 20, 1 N·m, 200 N·m/rad, angular 1°. Misumi states "CPSCN does not allow eccentricity".
- Stainless CPLSC D20: 250 N·m/rad.

**Misumi Oldham, clamping CPOC [maker]** — [Misumi 2019 US p.1114–1115](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1114.pdf)
- Hubs are aluminium alloy and spacers polyacetal; operating temperature −20 to 80 °C.
- "The lateral, angular, and axial misalignment values shown are for each occuring individually. When more than one misalignments are occuring simultaneously, the allowable maximum value of each will be reduced by 1/2."

| Size | L | Bores | Torque | Angular | Lateral | Stiffness | Max speed | Inertia | Mass | Clamp |
|---|---|---|---|---|---|---|---|---|---|---|
| D20 | 33 | 6, 6.35, 8 | 1.2 N·m | 3° | 1.5 mm | 60 N·m/rad | 31,000 | 1.5×10⁻⁶ | 19 g | M2.5, 1 N·m |
| D25 | 39 | 6.35, 8, 10 | 2 N·m | 3° | 2 mm | 140 N·m/rad | 25,000 | 4.4×10⁻⁶ | 36 g | M3, 1.5 N·m |

- Short CPOCG D20: L 22.1, 0.7 N·m, 2°, 1.3 mm, 47 N·m/rad.

**Misumi jaw, clamping CPJC [maker].** Spacer hardness (JIS A): BL 80, WH 92, RD 98. Hubs are aluminium and spacers polyurethane. — [Misumi 2019 US p.1118–1119](https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1118.pdf)
- **D20:** L 30, bores 5/6/6.35/7/8, set screw M2.5 at 1 N·m.
  - Torque BL / WH / RD: 1.8 / 3 / 5 N·m.
  - Angular 1°; lateral 0.20 / 0.15 / 0.1 mm.
  - Static torsional spring constant: 16 / 29 / 55 N·m/rad.
  - Max speed 31,000 r/min; inertia 1.1×10⁻⁶ kg·m²; axial +0.8/0 mm; mass 19 g.
- **D30:** L 35, bores 7–12. Torque 4 / 7.5 / 12.5 N·m; stiffness 46 / 73 / 130 N·m/rad.

**Ruland [vendor].** FCMR19-8-6-A is a "clamp style six beam coupling": OD 19.1 mm, length 31.8 mm, bores 8 × 6 mm, aluminium, 2 alloy-steel screws. "Maximum speed: 6,000 RPM", "Zero backlash", bore tolerance +0.025/−0.000 mm. — [Acorn Industrial, FCMR19-8-6-A](https://www.acorn-ind.co.uk/p/ruland/beam-couplings/fcmr19-8-6-a-ruland/)
- Search snippets only; Ruland and RS pages returned 403:
  - FSMR19-8-6-A (set-screw six-beam): torque 2.26 Nm.
  - Ruland four-beam couplings: 3.0° angular, 0.38 mm parallel, 0.25 mm axial misalignment.
  - Single-beam couplings: 5° angular, 0.25 mm parallel.
  - These are unverified. — [RS listing FCMR/FSMR19 (snippet)](https://uk.rs-online.com/web/p/couplings/0591400)

**Hobby kit [vendor].** SFU1204 kits bundle "1 piece D20L25 coupling 6.35mm x 8mm" with the BK/BF10 set and a nut housing. This rests on a search snippet. — [Makerstore SFU1204 kit](https://www.makerstore.com.au/?p=145424)

**[Derived] lost motion from coupling wind-up** at drive torque T: Δx = (T/k_t)·l/(2π). For T = 0.3 N·m on a 4 mm lead:

| Coupling | k_t (N·m/rad) | Δx |
|---|---|---|
| Misumi slit D20 | 170 | ≈ 1.1 µm |
| Oldham D20 | 60 | ≈ 3.2 µm |
| Jaw D20, blue spider | 16 | ≈ 12 µm |
| Jaw D20, red spider | 55 | ≈ 3.5 µm |

### Inferences
- **Slit (helical/beam-style) D20×L25–26:** best for a router X/Y axis with machined BK/motor mounts that are coaxial within ≈ 0.1 mm. It is zero-backlash and stiff.
- **Oldham:** suits printed or adjustable motor mounts, where offset can reach 0.5–1.5 mm. Note its lower stiffness, and that the polyacetal disc can develop play as it wears. That last point is general practice and not from these sources.
- **Jaw:** use the red (98A) spider for stiffness, and keep the motor and BK coaxial within 0.1 mm.
- A NEMA 23 can produce ~1–3 N·m. A D20 slit or Oldham coupling rated 1–1.2 N·m is undersized for a 3 N·m motor driven to stall, so a 25 mm-class coupling (2 N·m) is the safer default. The common hobby D20L25 is adequate only for NEMA 17-class motors, or NEMA 23 with current-limited drivers.
- The coupling's 6.35/8 mm bore maps onto the motor shaft and the screw's motor journal: Ø8 h7 for BK10 (SFU1204), Ø10 for BK12 (SFU1605/1610), Ø12 for BK15 (SFU2005). The coupling length must clear the BK lock nut (L1 + lock nut) and the motor pilot.

### Gaps
- Ruland's own torque, stiffness and misalignment tables could not be read: ruland.com and rs-online.com returned 403. Only reseller dimensions and snippet-level figures are given.
- No manufacturer data was found for the generic "D20L25" helical coupler sold in hobby kits: no torque rating or stiffness. Treat it as roughly equal to Misumi CPLCN20 (1 N·m), which is an inference.
