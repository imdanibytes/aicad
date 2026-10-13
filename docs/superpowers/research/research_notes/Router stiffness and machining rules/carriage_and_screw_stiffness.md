# Carriage moment stiffness and ball-screw drive axial stiffness (for aicad R2)

Scope: stiffness of profiled linear-guide carriages in each direction and under moments, how 2 rails x 2 carriages combine into a stage's 6-DOF stiffness, and the axial stiffness of a ball-screw drive (screw by nut position, nut, BK/FK supports, coupling and motor reflected axially). Builds on `reports/Router drive parts and tool tip.md`, which already holds Hiwin's radial-only tables (MGN Z0/Z1, HG Z0/ZA/ZB), the THK series sum and the BK10 65 N/µm figure; those are not repeated except where a cross-check needs them.

Unit note: 1 kgf/µm = 9.81 N/µm. "Derived" means computed here from the cited numbers; it is not a published value.

## 1. Published single-carriage stiffness by direction (radial, reverse-radial, lateral, moment) and preload class

### Takeaway
Hiwin publishes radial stiffness only. Three other makers publish more, and none of them publish a carriage's own moment (roll, pitch or yaw) stiffness in numbers. NSK's NH/NS tables give lateral at about 0.70–0.75 of vertical at light preload (Z1) and 0.73–0.85 at medium (Z3). Rexroth's miniature charts put lift-off (reverse-radial) stiffness at about 0.6–0.8 of down-load stiffness for sizes 12 and 15. Schneeberger's BM 15 chart puts tension at about half of compression. A sound default for aicad is lateral = 0.7 x radial and reverse-radial = 0.6–0.8 x radial (0.5 for Schneeberger-type blocks), not "equal in all directions". A single block's moment stiffness has to be estimated from its geometry (see Inferences) and labelled as an estimate.

### Cited Findings
**Hiwin (radial only)**
- Hiwin's MGN/MGW and HG/QH chapters each give one table, "Radial rigidity", with δ = P/k. No reverse-radial, lateral or moment stiffness is published for any series in the 2024 catalogue. MGN12H is 63 N/µm (Z0) and 81 (Z1). MGN15H is 87 and 113. HG15C is 196, 365 and 483 (Z0, ZA, ZB). HG20C is 232, 460 and 678. HG20H is 300, 611 and 824. — [Hiwin linear guideways 2024, Tables 3.5, 3.77, 3.78](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf); [Hiwin MG 2023](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf)
- Hiwin says of HG preload: "the rigidity doubles at high preload". HG classes are Z0 at 0–0.02 Cdyn ("slight preload"), ZA at 0.05–0.07 Cdyn and ZB above 0.1 Cdyn. — [Hiwin 2024 §3.1.6, Table 3.3](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf)
- The **MGN** classes differ. ZF is "slight backlash: 4–10 µm". Z0 is "**reduced play to very light preload: 0–3 µm**". Z1 is "light preload: 0–0.02 Cdyn". So an MGN at Z0 may have up to 3 µm of play. — [Hiwin MG 2023 Table 3.75](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf)
- HG and MGW are described as taking equal *load ratings* in all four directions. That is a statement about ratings, not stiffness. — [Hiwin HG 2023 §3.1.1](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf); [RS WE series datasheet](https://docs.rs-online.com/21be/A700000013733913.pdf)

**NSK (vertical and lateral, by preload)**
- NSK NH series, preloaded assemblies. Rigidity in N/µm is given as vertical Z1 / vertical Z3 / lateral Z1 / lateral Z3, with preload force in N as Z1 / Z3:
  - NH15 AN, EM: 137 / 226 / 98 / 186 (preload 78 / 490 N)
  - NH20 AN, EM: 186 / 335 / 137 / 245 (147 / 835 N)
  - NH25: 206 / 380 / 147 / 284 (196 / 1,270 N)
  - NH15 BN, GM (long): 196 / 345 / 137 / 284 (98 / 685 N)
  - NH20 BN, GM (long): 265 / 480 / 196 / 355 (196 / 1,080 N)
  — [NSK NH/NS catalogue, Table 5](https://www.almotion.nl/wp-content/uploads/2020/02/NSK_NH_NS_lineair.pdf)
- NSK NS series (compact). NS15 AL, EM: 127 / 226 / 88 / 167 (preload 69 / 390 N). NS20 AL, EM: 147 / 284 / 108 / 206. NS15 CL, JM (short): 78 / 147 / 59 / 108. — [NSK NH/NS Table 7](https://www.almotion.nl/wp-content/uploads/2020/02/NSK_NH_NS_lineair.pdf)
- NSK fine clearance Z0 is "0 to 3 µm, therefore preload is zero", and Z0 of PN grade is 0 to 15 µm. Random-matching (interchangeable) parts are ZT (fine clearance, −4 to +15 µm for size 15), ZZ (slight, −4 to 0 µm) and ZH (medium, −3 to −7 µm). — [NSK NH/NS Tables 5–8](https://www.almotion.nl/wp-content/uploads/2020/02/NSK_NH_NS_lineair.pdf)
- NSK miniature PE/PU (sizes 9–15) are listed only with clearance of 0–3 µm (standard blocks) or 0–5 µm (long blocks). No stiffness was found for them. — [NSK interchangeable-series reference guide](https://nsk.com/content/dam/nsk/am/en_us/documents/precision-americas/Linear-Guides-Reference-Guide-for-all-Interchangeable-Series.pdf)
- NSK's HA model says "the rigidity of the HA Model is the same in the vertical direction and the horizontal direction" (a high-accuracy series). — [NSK E3329b](https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/precision/e3329b.pdf)
- Older NSK LY (gothic-arch) data, reproduced by Slocum, give KY = KZ in N/µm at medium / light / very-light preload: LY15 167 / 137 / 98, LY20 196 / 167 / 127, LY25 392 / 284 / 167 (heavy 461). The table treats the vertical and lateral stiffness as equal for that design. — [Slocum, Precision Machine Design, Fig. 8.5.37 (MIT 2.70)](https://web.mit.edu/2.70/Design_Spreadsheets/Gothic%20arch%20linear%20guide%20load%20and%20stiffness.pdf)

**Bosch Rexroth miniature (down load vs lift-off, read from charts)**
- The chart is titled "Rigidity of the miniature ball rail system when preloaded", with the runner block fastened by 4 screws of class 12.9, so the screw joint is included. Approximate readings for the standard block R0442, sizes 12 and 15: down load about 26 µm at 2.4 kN and lift-off about 33 µm at 2.4 kN. Long block R0444, sizes 12 and 15: down load about 15 µm and lift-off about 26 µm at 2.5 kN. Size 9 (M3 screws) is lift-off about 21 µm at 1.25 kN. The curves are non-linear, softer near zero load in lift-off. — [Rexroth miniature ball rail systems R999001207, p.11](https://www.albeco.com.pl/pl/katalog/preview/rexroth-prowadnice-z-obiegiem-kulek-miniaturowych.pdf) (values read by eye from the chart, ±2 µm)
- Rexroth miniature preload: classes C0/C1 run from "~0 to moderate preload", depending on accuracy class. — [same, p.10](https://www.albeco.com.pl/pl/katalog/preview/rexroth-prowadnice-z-obiegiem-kulek-miniaturowych.pdf)

**Bosch Rexroth standard (preload force, charts for size 35 only)**
- Rexroth's preload classes: C0 has no preload, "a clearance between the ball runner block and the rail of 1 to 10 µm". C1 is moderate. C2 is average and "also recommended for single-rail systems". C3 is high. The pre-tensioning force Fpr for an FNS block in C1 is 160 N (size 15), 380 N (size 20) and 460 N (size 25). For SNH in C2 it is 620, 1,500 and 1,820 N, and for SNH in C3 1,010, 2,440 and 2,960 N. — [Rexroth Ball Rail Systems R999000485 (2014-12), pp.30–31](https://mmintercom.com/upload/catalog/product/14786/bosch%20rexroth%20-%20ball%20rail%20systems.pdf)
- That catalogue's rigidity charts show size 35 only (FNS, FLS, SNS at C1, C2, C3, down load). The extracted text has no lateral, lift-off or moment rigidity charts. It does note an "increase in rigidity with lift-off and lateral loading by means of additional screw connections". — [Rexroth R999000485 p.32 and feature lists](https://mmintercom.com/upload/catalog/product/14786/bosch%20rexroth%20-%20ball%20rail%20systems.pdf)

**Schneeberger MONORAIL BM (compression vs tension)**
- The BM W 15 rigidity diagram gives deformation against load in tension and compression. Approximate secants read from the chart at ±20 µm: standard A, C, F about 340 N/µm in compression and about 175 N/µm in tension. Long B, D, G about 490 and about 225 N/µm. Short J, K about 160 and about 75 N/µm. The preload class of the chart is not stated. — [Schneeberger MONORAIL/AMS catalogue, BM size 15 p.68](https://www.kozanli.com.tr/upload/doc/2022/09/14/8a4061f6-ff9d-4de8-b9e9-c9cc530cbfa1.pdf) (read by eye)
- Schneeberger notes that under tension "the rigidity achieved is largely dependent on the way that it is connected to its surrounding structure", which is why its carriages have six fixing holes. Preload classes are V0 at 0–0.02 C100, V1 at 0.03 C100, V2 at 0.08 C100 and V3 at 0.13 C100. — [Schneeberger catalogue §2.1](https://www.kozanli.com.tr/upload/doc/2022/09/14/8a4061f6-ff9d-4de8-b9e9-c9cc530cbfa1.pdf)
- BM W 15 static moment capacities are M0Q (roll) 181 / 218 N·m and M0L (pitch/yaw) 146 / 198 N·m for the standard and long blocks. — [same, p.69](https://www.kozanli.com.tr/upload/doc/2022/09/14/8a4061f6-ff9d-4de8-b9e9-c9cc530cbfa1.pdf)

**THK**
- THK's HSR places each ball row at a 45° contact angle "so that the rated loads ... are uniform in the four directions (radial, reverse radial and lateral)". Preload "increas[es] the rigidity in the four directions". No numbers for stiffness by direction are published in the HSR chapter. — [THK HSR catalogue](https://www.tuli.si/media/custom/upload/HSR_linear_THK_catalog_10_n.pdf)
- THK SR (radial type, 90° top rows): under the same radial load, its radial displacement is "only 56% of that with the contact angle of 45°". — [THK SR product page](https://www.thk.com/us/en/products/lm_guide/full_ball/sr/) (seen in a search summary only; the page itself was not opened)
- THK's equivalent-load factors for HSR are X = Y = 1.000 for radial/lateral and reverse-radial/lateral combinations. These describe load ratings, not stiffness. — [THK Equivalent Load](https://www.thk.com/eu/en/products/lm_guide/selection/0004/)

**Academic and test work on six-component stiffness**
- Rahmani's TU Wien doctoral thesis (2017) measured THK HSR 30 static stiffness "in various radial, lateral, and angular directions in compressive and tensile directions", including roll, pitch and yaw, and compared it with ANSYS FE. The abstract gives no numbers. — [Rahmani 2017, TU Wien](https://repositum.tuwien.at/handle/20.500.12708/80108)
- A 2021 paper in *Int J Adv Manuf Technol* builds a full-load model with six joint stiffnesses (tangential, normal compressive, normal tensile, pitch, yaw, roll) and test rigs. It measured three medium-preload guides, HJG-DA35/45/55, all far larger than the router needs. — [Springer s00170-021-06874-1](https://link.springer.com/10.1007/s00170-021-06874-1) (search summary only)
- MAX IV (MEDSI 2025) measured rail-to-carriage dynamic stiffness indirectly and drew "conclusions ... regarding the stiffness values provided in vendor catalogues". The values are not in the abstract. — [Felcsuti, MEDSI 2025 THP23](https://indico.jacow.org/event/88/contributions/9837/)

### Inferences
- **Ratios for aicad (derived from the above).** Lateral / vertical is 0.70–0.74 at light preload and 0.73–0.85 at medium (NSK NH/NS). Reverse-radial / radial is about 0.6–0.8 for Rexroth miniatures, read from charts that include the 4 mounting screws (lift-off 33 against down 26 µm gives 0.79; the long block 26 against 15 µm gives 0.58). It is about 0.5 for Schneeberger BM 15. Default: k_lat = 0.7 k_rad and k_rev = 0.7 k_rad, with a range of 0.5–1.0 and a label that these come from other makers' blocks, not Hiwin's.
- **Cross-check of Hiwin MGN against Rexroth miniatures.** MGN12H Z0 at 63 N/µm against a Rexroth standard size-12 secant of about 92 N/µm (down, 2.4 kN) and about 73 (lift-off). They are the same order, so Hiwin's radial value is a plausible stand-in for small-displacement stiffness. Rexroth's lift-off curve is softer near zero load (about 10 µm at 500 N, so about 50 N/µm initially).
- **Preload amplification (THK B0-13).** At 2.45 kN, an HSR deflects 9 µm at zero clearance and 2 µm at −30 µm clearance (C0), so it is 4.5x stiffer. Preload acts up to about 2.8 x the applied preload P0; above that one row unloads and stiffness falls to the no-preload curve. — [THK B0-13/14](https://tech.thk.com/en/products/pdf/en_b00_013.pdf). For aicad, a light-preload (Z0/Z1, about 0.02 C) MGN12H has P0 ≲ 75 N, so the preloaded stiffness holds only up to about 210 N per block per direction. The model should switch to the softer, clearance-type curve beyond that, or flag it.
- **Single-block moment stiffness, estimated from geometry (derived, unverified).** Treat the loaded ball rows as a uniform elastic foundation of length L_b (about the steel body length) and total radial stiffness k. Then:
  - Pitch: k_pitch ≈ k·L_b²/12. For MGN12H (k = 63 N/µm, L_b ≈ 32 mm) that is about 5.4 × 10³ N·m/rad (5.4 N·m/mrad).
  - Yaw: k_yaw ≈ k_lat·L_b²/12, about 3.8 × 10³ N·m/rad with k_lat = 0.7k.
  - Roll: k_roll ≈ k·r², with r ≈ M0X/C0 taken as the effective half-spacing of the rows. For MGN12H, 38.2/5,880 ≈ 6.5 mm gives about 2.7 × 10³ N·m/rad. Rough cross-check: catalogue M0Y/C0 = 36.3/5,880 = 6.2 mm, against L_b/6 = 5.4 mm for uniform loading, which is consistent within about 15%.
  - These numbers explain why one MGN rail is weak in roll. A tool tip 100 mm from the rail's axis on a single MGN12H would move about h²/k_roll ≈ 0.01/2,700 ≈ 3.7 µm/N, or 185 µm at 50 N. That is far worse than any other spring in the router budget. A single-rail Z or gantry design needs a lint.
- **Clearance at the tip.** MGN Z0 allows up to 3 µm play, NSK Z0 0–3 µm, Rexroth C0 1–10 µm, and MGN ZF 4–10 µm. Through a moment arm the play is amplified by h/d. For example, 3 µm across blocks 50 mm apart with the tip 145 mm out is about 9 µm at the tip (derived). The tip check should add play as a dead band separate from stiffness.

### Gaps
- No maker found publishes a numeric single-carriage roll, pitch or yaw **stiffness** for MGN, HG, SR/HSR, PMI MSA or Rexroth sizes 15/20. Hiwin, THK and NSK publish moment *capacities* only. The geometric estimates above are unverified.
- The PMI general catalogue download returned HTML, not a PDF, so PMI's rigidity tables (if any) were not read.
- Hiwin publishes no lateral or reverse-radial stiffness for MGN or HG. The ratios come from NSK, Rexroth and Schneeberger designs, which have different contact geometry (MGN is 2-row gothic arch; HG is 4-row 45°).
- THK's per-model rigidity graphs (for example SR, SHS) were not retrieved, and THK HSR moment stiffness was not found. Rahmani's measurements on THK HSR 30 are in the full thesis, which was not read.
- Rexroth's miniature charts and Schneeberger's chart were read by eye from images (±2 µm, ±10%).

## 2. Turning carriage stiffness into a stage's stiffness: 2 rails x 2 carriages

### Takeaway
No catalogue found states a stage-stiffness formula. Makers (Hiwin Table 2.3, THK, Slocum) give only the *load-distribution* statics for four blocks. The stiffness formulas follow from treating the carriage plate as rigid on four 3-axis springs (derived). Pitch stiffness ≈ ½(k_rad + k_rev)·d², roll ≈ ½(k_rad + k_rev)·w², and yaw ≈ k_lat·d². Here d is the block spacing along a rail and w the rail spacing. The blocks' own moment stiffnesses add in parallel but are small next to the spacing terms. The general case is a 6x6 stiffness assembled from per-block springs, which aicad's frame solver can host directly.

### Cited Findings
- Slocum gives the general reaction-force statics for four carriages at (x_i, z_i). For example, F3Z = F4Z = (F_Z/2)·(x1 − x_FZ)/(x4 − x1). A Z force offset in Y loads carriages 1 and 4 as a couple against 2 and 3: F1Y = F4Y = F_Z·y_FZ / (2(z1 − z2)). He adds: "With these reaction forces and bearing stiffnesses, estimates of the carriage error motions can easily be determined for inclusion in the machine's error budget." — [Slocum, Precision Machine Design §8.5, eqs 8.5.22–8.5.24](https://web.mit.edu/2.70/Design_Spreadsheets/Gothic%20arch%20linear%20guide%20load%20and%20stiffness.pdf)
- Hiwin's Table 2.3 (load per block for standard arrangements) is cited in the previous report. A pitch or yaw moment becomes ±M/d on two blocks d apart. — [Router drive parts report → Hiwin 2024 §2.3](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf)
- Rexroth recommends preload C2 "for single-rail systems". Its high-rigidity designs "permit applications with just one runner block per rail". — [Rexroth R999000485](https://mmintercom.com/upload/catalog/product/14786/bosch%20rexroth%20-%20ball%20rail%20systems.pdf)
- When two blocks touch, THK applies a contact factor of 0.81 to load ratings. — [THK A1-69](https://tech.thk.com/en/products/pdf/en_a01_067.pdf) (from the previous report)

### Inferences
Derived, rigid plate on point springs. Block i sits at (x_i, y_i) in the rail plane, with x along travel and y across. Its springs are k_z (radial, pushing toward the rail), k_z' (reverse, pulling off), k_y (lateral), and its own k_rx (roll), k_ry (pitch) and k_rz (yaw).
- Translations: K_z = Σ k_z,i in compression (Σ k_z',i in lift-off), and K_y = Σ k_y,i. Within the preload range a preloaded block is roughly linear both ways, so use the mean (k_z + k_z')/2 for moment terms.
- Pitch (about y, blocks at x = ±d/2 on each of 2 rails): K_ry = Σ k̄_z·x_i² + Σ k_ry,i = 4·k̄·(d/2)² + 4k_ry = **k̄·d² + 4k_ry**. On one rail with 2 blocks: k̄·d²/2 + 2k_ry.
- Roll (about x, rails at y = ±w/2): K_rx = **k̄·w² + 4k_rx**. With one rail, roll is only Σ k_rx,i, the block's own roll stiffness. That is the weak single-rail case.
- Yaw (about z): a yaw θ at the plate centre moves each block laterally by θ·x_i and along its rail by θ·y_i. The along-rail motion meets no guide stiffness, because the ball screw takes that direction at one point. So K_rz = Σ k_y,i·x_i² + Σ k_rz,i, which is **K_rz = k_y·d² + 4k_rz** for 2×2.
- Tip deflection from moments: δ_tip = F·h²/K_r for a tip at lever h from the rotation centre, plus the translation term F/K. With 2×2 MGN12H (Z0, k̄ ≈ 0.85 × 63 ≈ 54 N/µm) at d = 50 mm, K_ry = 54e6·0.0025 + 4·5.4e3 ≈ 1.35e5 + 0.2e5 = 1.57 × 10⁵ N·m/rad. A tip 145 mm out then moves 0.021/1.57e5 = 0.13 µm/N, or 6.7 µm at 50 N. That matches the previous report's 5–11 µm. The block's own pitch adds about 14%.
- Off-centre loads couple translation and rotation, so aicad should assemble a 6x6 K = Σ T_iᵀ k_i T_i, with each block a 6-DOF spring element (3 translational, 3 rotational, direction-dependent radial). That slots into the existing Timoshenko frame solver as a joint type. It is better than closed-form formulas when blocks are unequally spaced or the plate is flexible. If the carriage plate is thin, its own bending between the blocks is in series. That is a plate problem, not a rail one.
- The rail itself is bolted to the beam and bends with it. Its own bending stiffness (for example MGNR12, 12 × 8 mm) adds to the beam's only if it is screwed at pitch ≤ 25 mm. Treating it as a separate member is unsourced.

### Gaps
- No manufacturer or paper was found that gives a measured stage (2×2) moment stiffness to validate the rigid-plate formula. In particular, the share lost to mounting-screw compliance in lift-off is not separated out, except that Rexroth's miniature charts include 4 × 12.9 screws.
- Whether to use (k + k')/2 or the direction-specific values under a moment depends on whether the external moment exceeds the preload range. No source quantifies this for small blocks.

## 3. Ball-screw drive axial stiffness: screw (by nut position), nut, supports, mounting, coupling and motor

### Takeaway
Hiwin and THK give the same series model, 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kh. The screw term depends on the nut's position. Fixed-supported (BK/BF): Ks = A·E/(1000·a), where a is the distance from the fixed bearing to the nut, so it is softest at the far end. Fixed-fixed: Ks = A·E·L/(1000·a·b), softest at mid-span, where it is 4·A·E/(1000·L). Nut tables are rated at 30% Ca (no preload) or 10% Ca (preload), and both makers say to derate by 0.8 and scale by the cube root of load. On a desktop SFU1204/BK10 axis the screw, nut and BK are comparable (40, 50–100 and 65 N/µm). The total is about 15–20 N/µm. A jaw coupling, reflected through a 4 mm lead, can be as soft as the screw.

### Cited Findings
- THK: "1/K = 1/KS + 1/KN + 1/KB + 1/KH" (eq. 37). Fixed-supported or fixed-free: KS = A·E/(1000·L), with A = π·d1²/4, d1 the thread minor diameter, E = 2.06 × 10⁵ N/mm² and L "distance between two mounting surfaces" (eq. 38). Fixed-fixed: KS = A·E·L/(1000·a·b) (eq. 39). "KS becomes the lowest ... at the position of a = b = L/2", where KS = 4A·E/(1000L). — [THK A15-51 to 54](https://tech.thk.com/en/products/pdf/en_a15_051.pdf)
- THK nut: the table value is theoretical at an axial load of 30% Ca (no preload) or a preload of 10% Ca. It "does not include the rigidity of the components related to the nut-mounting bracket. In general, set the rigidity at roughly 80% of the value in the table." KN = 0.8·K·(Fa/0.3Ca)^(1/3) without preload (eq. 40), and KN = 0.8·K·(Fa0/0.1Ca)^(1/3) with preload (eq. 41). — [THK A15-53/54](https://tech.thk.com/en/products/pdf/en_a15_051.pdf)
- THK support bearing (angular contact): KB = 3·Fa0/δa0, with δa0 = (0.45/sin α)·(Q²/Da)^(1/3) and Q = Fa0/(Z·sin α). Fa0 is the bearing preload, Da the ball diameter and Z the number of balls (eq. 42). For the bracket: "Set the rigidity as high as possible." — [THK A15-54](https://tech.thk.com/en/products/pdf/en_a15_051.pdf)
- Hiwin: 1/Kbs = 1/Ks + 1/Kn (M34), and the feed system adds support bearing Kb and table mounting Kt (Fig. 4.28). The screw is Ks = 67.4·dr²/L1 kgf/µm for fixed-fixed (M35) and 16.8·dr²/L1 for fixed-free (M36), with dr = Dm − Db the root diameter. Hiwin's nut stiffness is tested "using an axial force equal to the highest possible preload of 10% dynamic load (C)". Kn = 0.8·K·(P/0.1C)^(1/3) (M38). A single nut with backlash is evaluated at 0.28 C: Kn = 0.8·K·(Fb/(2.8 × 0.1C))^(1/3) (M39). — [Hiwin ballscrew catalogue S99TE22, pp.34–36](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- Hiwin's worked example (Ø40 × 10, fixed-supported, Lt = 1,000 mm, Kb = 105 kgf/µm). Ks = 20.5 and Kn = 46 give K = 14.2 kgf/µm, and Kt = 12.35 kgf/µm with the bearing. Doubling the preload only raises Kt to 13.2 (about 5% less lost motion). Switching to fixed-fixed raises Ks to 82 and Kt to 23 kgf/µm (45% less lost motion). Hiwin: "The spindle stiffness is sometimes more important than the nut stiffness. The best way to increase the stiffness of the system is not in the heavy preloading of the ballscrew nut." — [Hiwin S99TE22 p.36](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- Hiwin also notes that heavier preload "will increase the temperature about 5 degrees, but the stiffness increase only by about 5%". — [Hiwin S99TE22](https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf)
- BK10 axial rigidity is 65 N/µm (THK), and TBI's sheet shows 94 in a mislabelled column. The BF is a floating support and adds nothing axially. Misumi D20 couplings: slit CPLCN20 at 170 N·m/rad, Oldham CPOC20 at 60, jaw CPJC20 at 16 / 55 (blue / red spider), and 25-class slit at 380. — [previous report → THK A15-319, Misumi p.1114–1124](https://tech.thk.com/en/products/pdf/en_a15_319.pdf)
- Clearance of an unpreloaded rolled nut: THK up to 0.05 mm for 6–12 mm screws, and TBI P0 0.05 mm for Ø4–14. — [previous report → THK A15-19](https://tech.thk.com/en/products/pdf/en_a15_011.pdf)

### Inferences
Derived, SFU1204, 400 mm between BK10 and BF10, rolled, root dr ≈ 9.9 mm:
- Screw: A = π·9.9²/4 = 77 mm², so Ks(a) = 77 × 2.06e5/(1000·a) = 15,860/a N/µm (a in mm). That is **40 N/µm with the nut at the far end (a = 400)** and 159 N/µm at a = 100. Hiwin's form gives 16.8 × 98/400 = 4.1 kgf/µm = 40 N/µm, which agrees. Fixed-fixed at 400 mm is at least 159 N/µm (at mid-span), a 4x gain at the worst position.
- Rotation path, reflected axially. An axial force F at the nut needs a holding torque T = F·l/(2π) (×η for back-driving). Torsional compliance between the nut and a holding motor therefore appears in series as k_ax = k_θ·(2π/l)². For l = 4 mm, (2π/0.004)² = 2.47 × 10⁶ m⁻², which gives:
  - slit CPLCN20 (170 N·m/rad): 420 N/µm
  - Oldham (60): 148 N/µm
  - jaw, blue spider (16): **39 N/µm, as soft as the screw**
  - jaw, red spider (55): 136 N/µm
  - screw torsion, GJ/a with J = π·9.9⁴/32 = 943 mm⁴ and G = 80 GPa: 189 N·m/rad at 400 mm, so 466 N/µm
  - motor: hybrid stepper static stiffness near a detent ≈ N_r·T_hold (N_r = 50 rotor teeth). For a 1.26 N·m NEMA 23 that is about 63 N·m/rad, or about 155 N/µm at full current. This is a textbook relation that was **not sourced** here; see Gaps.
- Total for SFU1204/BK10/slit coupling/NEMA 23 with the nut at the far end: 1/K = 1/40 + 1/70 (nut, mid-range of 46–100) + 1/65 + 1/420 + 1/466 + 1/155, so **K ≈ 15 N/µm** (17 N/µm without the motor term). With a blue jaw coupling, K ≈ 11 N/µm. This is consistent with the previous report's 16–20 N/µm. Nut-bracket stiffness Kh (a printed or thin aluminium nut block) is unbounded by any source and could dominate. aicad should take it from its own frame solver (the joint from the nut flange screws to the carriage plate).
- Ranking: unlike machine tools, where Hiwin says the spindle (screw) term matters most, a desktop 1204 has screw ≈ BK ≈ nut. So no single upgrade more than doubles K. Going fixed-fixed (BK at both ends with pretension) gives the largest single gain, but 1204 kits rarely support it.
- Lost motion: nut clearance (≤ 50 µm) dominates over elastic deflection (50 N / 15 N/µm ≈ 3 µm), so a clearance (non-preloaded) nut needs a separate dead-band check, not just a stiffness check.

### Gaps
- No source here for the stepper static stiffness k_θ = N_r·T_hold or for its reduction under microstepping or reduced hold current. A closed-loop servo's stiffness depends on its tuning gains and is unpublished for hobby drives.
- No measured axial stiffness for an unbranded SFU1204 nut. Its catalogue "K" (TBI's basis is not stated) and Hiwin's M39 extrapolation are the only values.
- The nut-bracket / table-mounting stiffness Kh has no numbers in any catalogue; both THK and Hiwin only say to make it high.
- THK's eq. 42 needs the support bearing's ball count, ball size and preload. BK10's 7000 DF internals were not found, so its 65 N/µm is taken as published.

## 4. Effect of preload class and of clone (unbranded) quality

### Takeaway
Preload multiplies small-load guide stiffness by about 1.3x (MGN Z0 to Z1) to 2–2.9x (HG Z0 to ZA/ZB, "rigidity doubles at high preload"). NSK's tables show 1.6–1.9x vertically (Z1 to Z3). THK reports up to 4.5x at −30 µm clearance against zero clearance. For ball screws, preload adds only about 5% at system level (Hiwin). There is **no measured stiffness data for unbranded MGN carriages or SFU1204 nuts** in manufacturer, standard or peer-reviewed sources. Forum reports describe play and inconsistent preload but give no N/µm values.

### Cited Findings
- MGN Z0 to Z1 is about 1.3x (MGN12H 63 to 81, MGN15H 87 to 113 N/µm). HG Z0 to ZA is 1.9–2.0x and to ZB 2.5–2.9x. — [Hiwin 2024 Tables 3.5, 3.77](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf)
- NSK NH15 vertical stiffness goes from 137 (Z1, 78 N preload) to 226 N/µm (Z3, 490 N), 1.65x. Lateral goes from 98 to 186, 1.9x. — [NSK NH/NS Table 5](https://www.almotion.nl/wp-content/uploads/2020/02/NSK_NH_NS_lineair.pdf)
- THK HSR at 2.45 kN deflects 9 µm at zero clearance and 2 µm at −30 µm clearance (C0), 4.5x. The preload effect lasts up to about 2.8 × P0. — [THK B0-13/14](https://tech.thk.com/en/products/pdf/en_b00_013.pdf)
- Clone and forum evidence (**anecdotal**): CNCZone and cncarena threads describe unbranded SBR supported-rail blocks with excessive play that lock up when the preload screw is tightened. Posters suggest 3–4 blocks per rail. A Hiwin Z0 block may not fit a clone rail. — [cncarena threads (search summary)](https://en.cncarena.com/forum/thread/153187-preloading/); [MyCNCUK "HIWIN from China"](https://www.mycncuk.com/threads/threads/threads/6352-HIWIN-from-China) (thread not opened; the server returned 503)
- The previous report has the unbranded SFU1204 rated 5.8 / 11.1 kN (Phidgets) against TBI's 8.85 / 18.48 kN for a TBI part. — [Router drive parts report](https://www.robotshop.com/products/phidgets-ball-screw-sfu01204-x-500mm-w-nut)

### Inferences
- Clone default for aicad: treat an unbranded MGN as Hiwin's Z0 stiffness with a ZF-like clearance of 4–10 µm, since it is unpreloaded. Treat an unbranded SFU1204 as an unpreloaded nut, with Hiwin M39 stiffness and up to 50 µm of play. Label both "unbranded: no measured data". The play terms, not the stiffness, drive tip error at cutting forces under about 100 N.
- Because preload holds only up to about 2.8 × P0, and light preload on a miniature block is about 0.02 C ≈ 75 N, a 50 N cutting force amplified through h/d ≈ 3 (about 150 N per block) already exceeds the preloaded range of a Z0/Z1 MGN12H. The block then runs on its softer, clearance-type curve (derived). A medium-preload HG15 (ZA ≈ 0.06 × 14.7 kN ≈ 880 N preload) stays in range.

### Gaps
- No peer-reviewed or manufacturer measurement of unbranded MGN or HGR carriage stiffness or preload, and none of SFU1204 nut stiffness or backlash distribution, was found. A cheap bench test (dial indicator, known weights, block on rail) would close this; it is suggested as an experiment, not found data.
- Forum threads were seen only as search summaries; the MyCNCUK threads returned HTTP 503.
