# Mechanical properties of FDM-printed plastics (PLA, PETG, ABS/ASA, PA) for printed machine frames

Labels used on every value:
- **[TDS]** maker technical data sheet, printed specimens unless noted
- **[PR]** peer-reviewed or academic test
- **[CT]** community typical / maker-adjacent test (e.g. CNC Kitchen)
- **[BULK]** filament, moulded or unspecified specimen. Not a printed-part value.

Orientation vocabulary (ISO/ASTM 52900 style, as BASF uses it): **XY** = printed flat, load in the layer plane. **XZ** = printed on its edge, still loaded in the layer plane, with the perimeters along the load. **ZX / Z** = printed upright, load across the layers (layer adhesion governs). Prusament sheets report "Horizontal" and "Vertical xz". Their "vertical" is **on edge (XZ), not upright Z**, so Prusa's vertical values are *not* across-layer values.

---

## 1. Stiffness and strength of printed specimens, XY vs Z, and typical Z/XY ratios

### Takeaway
Across-layer (Z) **stiffness** is close to in-plane: 77–96% of XY in maker data. Across-layer **strength** is the weak property. Maker datasheets at 100% infill give Z/XY tensile strength of about 0.6–0.9: PLA 0.61–0.70, PETG 0.81–0.84, ASA 0.73, ABS 0.89, dry PA 0.59, wet PA 0.40. Dedicated layer-adhesion tests and hook tests give lower values, about 0.3–0.55. So a designer should model the printed part as roughly isotropic in stiffness and transversely weak in strength.

### Cited Findings

**Table 1A: Tensile properties of printed specimens, by orientation (maker datasheets)**

| Material (product) | E_XY (MPa) | E_Z (MPa) | σt_XY (MPa) | σt_Z (MPa) | Z/XY strength | Conditions / standard | Label |
|---|---|---|---|---|---|---|---|
| PLA (Prusament PLA) | 2300 ± 100 | (XZ on edge: 2400 ± 100) | 51 ± 3 (yield) | (XZ on edge: 59 ± 2). True Z: "interlayer adhesion" 17 ± 3 | ~0.33 (17/51, different test method) | Original Prusa i3 MK3, Slic3r PE 1.40.0, 0.20 mm layers, **2 perimeters, 0 top/bottom solid layers, 100% rectilinear infill**, 200 mm/s, 215 °C nozzle, 60 °C bed; ISO 527-1. Interlayer adhesion by an unspecified "Prusa Polymers" in-house method | [TDS] — [Prusament PLA TDS v1.1 (2022), via MatterHackers](https://www.matterhackers.com/r/xFvGl8) |
| PETG (Prusament PETG) | 1500 ± 100 | (XZ: 1600 ± 100) | 47 ± 2 (yield) | (XZ: 50 ± 1). True Z: interlayer adhesion 18 ± 4 | ~0.38 (18/47, different method) | i3 MK3, 0.20 mm, **2 perimeters, 0 top/bottom, 100% rectilinear**, 200 mm/s, 250 °C, 80 °C bed; ISO 527-1 | [TDS] — [Prusament PETG TDS v1.1 (2022)](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf) |
| PETG (Polymaker PolyLite PETG) | 2116.8 ± 68.1 | 1898.7 ± 98.5 | 50.8 ± 0.9 | 42.8 ± 2.8 | 0.84 | 240 °C nozzle, 80 °C bed, **100% infill, 2 walls, 3 top/bottom**, fan off; ISO 527 / GB/T 1040 | [TDS] — [Polymaker wiki TDS](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polylite-tm-petg) |
| PETG (Bambu PETG Basic) | 1460 ± 190 | 1120 ± 130 | 48 ± 5 | 39 ± 3 | 0.81 | 255 °C, 70 °C bed, 150 mm/s, **100% infill**; **specimens annealed/dried at 65 °C for 8 h before test**; ISO 527 / GB/T 1040 | [TDS] — [Bambu PETG Basic TDS v2.0 (Additive-X mirror)](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330) |
| PLA (BASF Ultrafuse PLA) | 2308 | 2131 (ZX) | 34.7 | 21.2 (ZX) | 0.61 | ISO 527. Recommended print settings 210–230 °C, 40–80 mm/s; specimen infill not stated in the TDS | [TDS] — [Ultrafuse PLA TDS v4.3 (2020)](https://info.sculpteo.com/hubfs/Material%20documentation/Big%20Rep%20PLA/Ultrafuse_PLA_TDS_EN_v4.3.pdf) |
| PLA Tough (BASF Ultrafuse PLA Tough) | 2672 | 2576 (ZX) | 40 | 28 (ZX) | 0.70 | Ultimaker S5, 220 °C, 60 °C bed, 0.4 mm nozzle, 40 mm/s; ISO 527 type 1A at 5 mm/min (strength) and 1 mm/min (modulus); conditioned 23 °C/50% RH for 72 h; **ZX specimens were milled** | [TDS] — [Ultrafuse PLA Tough TDS v2.1 (DE)](https://move.forward-am.com/hubfs/AES%20Documentation/Engineering%20Filaments/PLA%20Tough/TDS/Ultrafuse_PLA_Tough_TDS_DE.pdf?hsLang=en) |
| ASA (Polymaker PolyLite ASA) | 2379 ± 157 | 1965 ± 136 | 43.8 ± 0.8 | 32 ± 1.8 | 0.73 | ISO 527 / GB/T 1040; specimen settings **not retrieved** (PDF fetch failed; values from the search-indexed TDS) | [TDS] — [PolyLite ASA TDS V5.4](https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite_ASA_TDS_EN_V5.4.pdf) |
| ABS (Polymaker PolyLite ABS) | 2246.6 ± 58.2 | 2080.9 ± 92.7 | 33.4 ± 0.6 | 29.7 ± 0.3 | 0.89 | Same as above: values from the indexed TDS, settings not retrieved | [TDS] — [PolyLite ABS TDS V5.5](https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite-ABS_TDS_EN_V5.5.pdf) |
| PA6/66 copolymer (Polymaker PolyMide CoPA), **dry** | 2703 ± 259 | 2209 ± 59 | 78.0 ± 0.7 | 45.8 ± 1.5 | 0.59 | 260 °C, 50 °C bed, **100% infill, 2 shells, 3 top/bottom**, fan off; ISO 527 | [TDS] — [PolyMide CoPA TDS V5.5 (2026)](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf) |
| PolyMide CoPA, **wet** (conditioned 70% RH, 23 °C) | 724 ± 61 | 660 ± 29 | 34.3 ± 2.5 | 13.7 ± 1.2 | 0.40 | as above | [TDS] — same source |

**Table 1B: Flexural properties of printed specimens (maker datasheets)**

| Material | E_flex XY (MPa) | E_flex XZ / Z (MPa) | σf XY (MPa) | σf XZ / Z (MPa) | Conditions | Label |
|---|---|---|---|---|---|---|
| Prusament PLA | 3100 ± 100 | XZ 3200 ± 100 | 83 ± 6 | XZ 99 ± 1 | Same settings as Table 1A; ISO 178 | [TDS] — [Prusament PLA TDS](https://www.matterhackers.com/r/xFvGl8) |
| Prusament PETG | 1700 ± 100 | XZ 1600 ± 100 | 66 ± 2 | XZ 70 ± 1 | ISO 178 | [TDS] — [Prusament PETG TDS](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf) |
| PolyLite PETG | 1898.5 ± 35.5 | n/a | 69.6 ± 0.8 | n/a | ISO 178 | [TDS] — [Polymaker wiki](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polylite-tm-petg) |
| Bambu PETG Basic | 1790 ± 120 | Z 1580 ± 130 | 81 ± 4 | Z 64 ± 3 (0.79) | annealed 65 °C/8 h; ISO 178 | [TDS] — [Bambu TDS](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330) |
| Ultrafuse PLA | 1860 | XZ 1708 / ZX 1715 | 98.0 | XZ 105 / ZX 54.9 (0.56) | ISO 178 | [TDS] — [Ultrafuse PLA TDS](https://info.sculpteo.com/hubfs/Material%20documentation/Big%20Rep%20PLA/Ultrafuse_PLA_TDS_EN_v4.3.pdf) |
| Ultrafuse PLA Tough | 2690 | XZ 2410 / ZX 2390 | 73 | XZ 75 / ZX 51 (0.70) | ISO 178 at 2 mm/min; ZX milled | [TDS] — [PLA Tough TDS](https://move.forward-am.com/hubfs/AES%20Documentation/Engineering%20Filaments/PLA%20Tough/TDS/Ultrafuse_PLA_Tough_TDS_DE.pdf?hsLang=en) |
| PolyMide CoPA dry / wet | 2510 ± 25 / 636 ± 11 | n/a | 109.8 ± 1.3 / 22.6 ± 0.5 | n/a | ISO 178 | [TDS] — [CoPA TDS](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf) |

**Other anisotropy evidence**
- **Ahn et al. 2002** (FDM 1650, ABS P400): injection-moulded FDM ABS P400 failed at 26 MPa. Printed specimens reached **10–73% of that, depending on raster orientation**. The default ±45° criss-cross and 0/90 cross rasters gave **65–72%** of injection-moulded strength, and transverse-raster specimens were weakest. Compressive strength was **80–90%** of injection-moulded, and the transverse specimen was 15% weaker in compression than the axial one. A negative air gap (−0.003 in) raised strength for all but the axial rasters. Their build rule 1: "Build parts such that tensile loads will be carried axially along the fibers." [PR] — [Ahn et al., Rapid Prototyping J. 8(4):248–257 (PDF)](https://iss.mech.utah.edu/wp-content/uploads/sites/103/2012/10/Ahn-Anisotropic_material-2002.pdf); [DOI 10.1108/13552540210441166](https://www.doi.org/10.1108/13552540210441166)
- **CNC Kitchen, Prusament comparison** (stock MK3S, stock profiles; PLA 215 °C at 100% fan, PETG 250 °C at 30–50% fan, ASA 260 °C at 20% fan; no enclosure; same wall and infill settings for every hook). Hooks printed flat failed at PLA 73 kg, ASA 57 kg and PETG 55 kg; the PETG hook yielded without snapping. Hooks printed upright (layer adhesion) reached **PLA 40 kg (55% of flat), PETG 25 kg (46%), ASA 17 kg (29%)**. A ~30 °C enclosure raised ASA by 20%, to 20 kg. Flexural stiffness was PLA 3300 MPa, ASA 2300 MPa and PETG 1900 MPa. [CT] — [CNC Kitchen, "Comparing PLA, PETG & ASA" (2020)](https://cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament)
- Laureto & Pearce studied how anisotropic property variance differs between ASTM D638 Type I and Type IV specimens. Specimen geometry changes the measured anisotropy. Numbers were not retrieved. [PR] — [Digital Commons MTU](https://digitalcommons.mtu.edu/materials_fp/180)

**Bulk and filament values (for contrast only, not for design)**
- Prusament filament tensile yield is PLA 57 ± 1 MPa and PETG 46 ± 1 MPa (ISO 527, on the filament). [BULK] — [Prusament PLA TDS](https://www.matterhackers.com/r/xFvGl8), [Prusament PETG TDS](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf)
- MCPP (Additive-X) PLA, specimen type unstated: 66 MPa yield, E = 3027 MPa, Tg 57 °C, Vicat 60 °C. [BULK] — [Additive-X PLA sheet](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/417/product_id/1510)

**Data-quality notes**
- The Alza "Alzament PETG" TDS repeats PolyLite PETG's numbers exactly (E_XY 2116.78, σ_XY 50.8, σ_Z 42.8). It is likely relabelled Polymaker data, so it is not independent corroboration. [TDS] — [Alzament PETG TDS](https://dwn.alza.cz/manual/149498)
- Maker values for one nominal material spread widely: PETG E_XY runs from 1460 (Bambu) to 2117 MPa (Polymaker), and PLA σ_XY from 34.7 (BASF) to 51 MPa (Prusament). Sources above.

### Inferences
- **Stiffness:** for a frame, model E as roughly isotropic and use the lower-bound Z value. Suggested defaults for "standard settings, 100% solid section": PLA ≈ 2.1–2.6 GPa, PETG ≈ 1.1–2.0 GPa (design ≈ 1.5 GPa), ABS/ASA ≈ 1.9–2.4 GPa, PA dry ≈ 2.2–2.7 GPa but **≈ 0.65–0.75 GPa once moisture-equilibrated**. A nylon frame part should use the wet values.
- **Strength:** use σ_Z ≈ 0.5–0.6 × σ_XY as a conservative general default, and ~0.3–0.4 × σ_XY for PLA/PETG under peeling or bending across layers. Prusa's interlayer adhesion of 17–18 MPa and CNC Kitchen's 29–55% hook ratios point to that lower range. ASA/ABS printed without a heated enclosure shows the worst layer adhesion (29%). Datasheet Z ratios (0.73–0.89) come from tuned settings, and ABS/ASA ratios may assume an enclosure.
- **"How much is due to interlayer bonding":** Z stiffness stays at 77–96% of XY while Z strength falls to 30–85%. So the loss is mostly in the bond interface (a fracture/strength effect), not in load-path stiffness. This agrees with Ahn's observation that transverse failures run between roads, not through them.
- Prusa's "vertical xz" being *stronger* than horizontal (PLA 59 vs 51 MPa) shows that perimeters running along the load beat 100% rectilinear infill rastered at ±45°. Wall-dominated loading paths are favourable.

### Gaps
- eSun and Ultimaker printed-specimen values were not retrieved (the eSun PDF URL returned HTML). The Polymaker PolyLite PLA TDS was not retrieved.
- Specimen print settings for the PolyLite ASA/ABS values were not verified, because the PDF download returned HTML.
- No source here gave a separate interlayer **shear** strength, which matters for bolted joints loaded in shear across layers.
- The Prusa "Interlayer Adhesion" test method is not documented in the TDS.

---

## 2. Maker datasheets: values and their print settings

### Takeaway
Maker TDS values are measured at 100% infill with 2 walls (Prusa, Polymaker) and often at idealised settings: annealed (Bambu), milled Z specimens (BASF), fan off for PETG (Polymaker). They are upper-bound "material" numbers for a solid section, not values for a typical frame part at 3–4 walls and 15–40% infill.

### Cited Findings
- Prusament specimen recipe: i3 MK3, 0.20 mm layers, 2 perimeters, **0 top/bottom solid layers**, 100% rectilinear infill, 200 mm/s. PLA at 215/60 °C, PETG at 250/80 °C. ISO 527-1, ISO 178, ISO 179-1. [TDS] — [PLA TDS](https://www.matterhackers.com/r/xFvGl8), [PETG TDS](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf)
- Polymaker specimen recipe (PETG, CoPA): 100% infill, 2 walls/shells, 3 top/bottom layers, fan off. PETG at 240/80 °C, CoPA at 260/50 °C. [TDS] — [PolyLite PETG](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polylite-tm-petg), [PolyMide CoPA](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf)
- Bambu specimen recipe (PETG Basic): 255/70 °C, 150 mm/s, 100% infill. All specimens annealed and dried at 65 °C for 8 h before testing. [TDS] — [Bambu PETG Basic TDS](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330)
- BASF Forward AM (PLA Tough) specimen recipe: Ultimaker S5, 220 °C nozzle, 60 °C bed, indirectly heated (covered) chamber, 0.4 mm nozzle, 40 mm/s. Conditioned 23 °C/50% RH for 72 h. ZX tensile specimens milled. [TDS] — [PLA Tough TDS](https://move.forward-am.com/hubfs/AES%20Documentation/Engineering%20Filaments/PLA%20Tough/TDS/Ultrafuse_PLA_Tough_TDS_DE.pdf?hsLang=en)
- The Prusa disclaimer says values "are significantly dependent on print settings, operator experiences, and surrounding conditions". [TDS] — [Prusament PETG TDS](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf)
- Standards context: Prusa and BASF use ISO 527-1 (tensile; BASF Type 1A), ISO 178 (flexural) and ISO 179/180 (impact). Polymaker and Bambu use ISO 527 + GB/T 1040 and ISO 178 + GB/T 9341. Sources as above. Ahn et al. used ASTM D3039-style geometries (Fig. 16 of the paper). [PR] — [Ahn 2002](https://iss.mech.utah.edu/wp-content/uploads/sites/103/2012/10/Ahn-Anisotropic_material-2002.pdf)

### Inferences
- When a CAD tool reads a TDS value, it should record the source's infill, walls, anneal state and whether Z was milled. It should then apply an infill/wall factor (Section 3) and an orientation factor (Section 1) rather than use the value raw.
- Prefer Polymaker and Bambu for true Z data. Prusament gives XZ, plus an interlayer adhesion number from a different test.

### Gaps
- ISO 527 vs ASTM D638 specimen-geometry effects on printed values were not quantified here.

---

## 3. Infill and walls: how they scale effective stiffness and strength

### Takeaway
Effective tensile modulus and strength fall much less than linearly with infill, because the walls carry a large share of the load. One maker-printer dataset (ASA, honeycomb) shows 20% infill retaining about 54% of the 100%-infill modulus and strength. Gibson–Ashby power laws fit the infill-core response well. For bending, a shell + core sum of second moments is the natural model: walls dominate bending stiffness.

### Cited Findings
- **ASA, honeycomb infill**, printed flat (long axis in plane) on an Original Prusa MK3S+ at 255–270 °C, ventilation on, <100 mm/s; wall count not stated. Tensile strength **23.43 / 26.37 / 28.59 / 34.09 / 43.56 MPa** at **20 / 40 / 60 / 80 / 100%** infill. Young's modulus **1046 / 1084 / 1234 / 1553 / 1924 MPa**. PETG: max strength 50.09 MPa at 100%, and minimum modulus 934 MPa at 20% infill. [PR] — [Krawulski et al., Sci. J. Gdynia Maritime Univ. 136 (2025), DOI 10.26408/136.01](https://sjgmu.umg.edu.pl/index.php/sjgmu/article/download/506/362/1250)
- An analytical-model comparison for FDM parts found **Gibson–Ashby the most accurate**, followed by an "efficiency" model and other exponential models, with prediction errors under 5%. Exponents were not retrieved. [PR] — [Analytical models to estimate the structural behaviour of FDM components, Rapid Prototyping J. (DOI 10.1108/RPJ-07-2020-0145)](https://www.emerald.com/insight/content/doi/10.1108/RPJ-07-2020-0145/full/html)
- CNC Kitchen's gradient-infill bending bars (denser infill near the walls) were **~30% stiffer at the same weight** than standard infill. [CT] — [CNC Kitchen, Gradient Infill](https://www.cnckitchen.com/blog/gradient-infill-for-3d-prints) (seen via search snippet; page not fully read)
- Community summaries of CNC Kitchen tests say more perimeters give more strength than infill for the same plastic weight, and that returns diminish sharply past 40–50% infill. [CT, secondary] — [printerknowledge forum](https://www.printerknowledge.com/goto/post?id=130300), [stacksheriff glossary](https://stacksheriff.com/glossary/infill/). These are secondary, so primary CNC Kitchen numbers are still needed.
- In creep, infill geometry and stress level significantly affect creep rate, while density mainly affects time to failure (PETG, FDM). [PR] — [as summarised in search results for degruyterbrill eng-2024-0084](https://www.degruyterbrill.com/document/doi/10.1515/eng-2024-0084/html) (not fully read)

### Inferences
- **Simple usable model (inference, not validated in a fetched source):**
  - Axial or tensile member: E_eff ≈ E_s · [A_shell + φ(ρ)·A_core]/A, where A_shell = perimeter length × n_walls × line width, and φ(ρ) is the core's relative stiffness. Gibson–Ashby gives φ ≈ C·ρ^n, with n ≈ 1 for stretch-dominated infill loaded along its lines (rectilinear, grid, triangles) and n ≈ 2 for bending-dominated infill (gyroid, honeycomb loaded off-axis). The exponents come from cellular-solids theory and should be verified for FDM.
  - Bending: EI_eff ≈ E_s·I_shell + E_s·φ(ρ)·I_core. Example: a 20 × 20 mm square section with 4 walls of 0.4 mm (t = 1.6 mm) has I_shell/I_solid = 1 − (16.8/20)^4 ≈ **0.50**. Four walls alone give about half the solid bending stiffness, so 15–40% infill adds only modestly. Calculated here from beam theory.
  - The ASA data (54% of modulus retained at 20% infill) is consistent with a large shell fraction in a thin dog-bone gauge section.
- Top and bottom solid layers act as flanges in bending about an in-plane axis, so they matter the way walls do.
- Treat infill as mostly a shear-transfer and anti-buckling core. Put stiffness in walls and skins.

### Gaps
- No fetched source gave a validated FDM-specific Gibson–Ashby exponent per infill pattern, or a shell + core model with fitted constants. PMC12788003 (an infill-geometry study) and MDPI JMMP 9(3):103 were blocked (captcha / 403).
- No primary CNC Kitchen perimeters-vs-infill numbers were retrieved.

---

## 4. Creep and temperature (HDT, Tg, warm stepper motors)

### Takeaway
PLA has HDT ≈ 55 °C and Tg ≈ 55–62 °C, so it is unsuitable for loaded parts touching a 40–60 °C motor case. PETG (HDT 65–75 °C, Tg 68–81 °C) is marginal-to-OK. ABS/ASA (failing around 110–120 °C in CNC Kitchen's test) is the safe choice near warm motors and in enclosures. Creep tests on printed specimens rank PLA worst. At 60 °C, all of PLA, ABS, CPE (a copolyester like PETG) and nylon ruptured within 3 h at 10–20 MPa; only PC survived.

### Cited Findings

**Table 4: Thermal properties**

| Material | HDT @1.8 MPa | HDT @0.45 MPa | Tg | Vicat | Label / source |
|---|---|---|---|---|---|
| Prusament PLA | 55 °C | 55 °C | – | – | [TDS] [Prusament PLA](https://www.matterhackers.com/r/xFvGl8) |
| Ultrafuse PLA | 55 °C | 65 °C | 61 °C (ISO 11357-2) | – | [TDS] [Ultrafuse PLA](https://info.sculpteo.com/hubfs/Material%20documentation/Big%20Rep%20PLA/Ultrafuse_PLA_TDS_EN_v4.3.pdf) |
| Ultrafuse PLA Tough, as printed / annealed (120 °C, 30 min) | 55 / 65 °C | 57 / 94 °C | 62 °C | 59 / 86 °C (50 N) | [TDS] [PLA Tough](https://move.forward-am.com/hubfs/AES%20Documentation/Engineering%20Filaments/PLA%20Tough/TDS/Ultrafuse_PLA_Tough_TDS_DE.pdf?hsLang=en) |
| Prusament PETG | 68 °C | 68 °C | – | – | [TDS] [Prusament PETG](https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf) |
| PolyLite PETG | 75 °C | 78 °C | 81 °C | 84 °C | [TDS] [Polymaker wiki](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polylite-tm-petg) |
| Bambu PETG Basic | 65 °C | 69 °C | 68 °C (DSC) | 78 °C | [TDS] [Bambu](https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330) |
| PolyMide CoPA | 70 °C | 111 °C | 66 °C (DSC) | 180 °C | [TDS] [CoPA](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf) |
| Prusament PLA / PETG / ASA, practical (CNC Kitchen) | "PLA gives at 60 °C, PETG at 80, ASA at 110 and fails at 120" | | | | [CT] [CNC Kitchen](https://cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament) |

**Creep**
- Dogan (2022): printed then CNC-milled ASTM D638-style specimens on an Ultimaker 2+ Extended (0.4 mm nozzle, 0.2 mm layers, "Lines" infill; PLA at 200 °C, ABS 230 °C, CPE 240 °C, nylon 245 °C, PC 270 °C). 3 h creep tests at 25/40/60 °C under 10 and 20 MPa. Findings:
  - creep rate rises with temperature and stress for all materials, and load mattered more than temperature;
  - PLA had the worst creep resistance, with tertiary creep at 60 °C/10 MPa, and is recommended only at room temperature "with no load or under very low static loads";
  - ABS ruptured in ~3 min at 60 °C/20 MPa;
  - CPE (copolyester) resisted creep better than ABS, PLA and Tough PLA;
  - no rupture at 25 or 40 °C, but at 60 °C every material except PC broke;
  - nylon crept most but did not rupture.

  [PR] — [Dogan, Strojniški vestnik – J. Mech. Eng. 68(7-8):451–460 (2022), DOI 10.5545/sv-jme.2022.191](https://ojs30.sv-jme.eu/index.php/sv-jme/article/download/191/118/2454). The infill density value in the paper's Table 1 is garbled in the text extraction.
- Studies exist on viscoelastic creep models for unidirectional printed PETG including anisotropy, and on accelerated creep prediction (stepped isostress) for printed PETG within <5% of 24 h tests. Numbers not retrieved. [PR] — [UJaén repository](https://ruja.ujaen.es/jspui/handle/10953/3504), [De Gruyter eng-2024-0084](https://www.degruyterbrill.com/document/doi/10.1515/eng-2024-0084/html)
- DMA on printed PLA: storage modulus stays nearly constant up to ~60 °C while loss modulus peaks at 62 °C (Tg by DMTA). [PR] — [PMC11991267, 3D-printed PLA viscoelastic behaviour vs nozzle temperature and orientation](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11991267/) (via search snippet)
- PLA compressive yield of printed samples drops with temperature from 25 to 50 °C (Tg measured 55 °C). [PR] — [Pelin et al., INCAS Bulletin](https://bulletin.incas.ro/files/pelin-g_pelin-c-e_botan_stefan_cristea_panait__vol.pdf) (via search snippet; numbers not extracted)
- Annealing PLA Tough (120 °C for 30 min) raises HDT_B from 57 to 94 °C, with up to +2% thickness and −1% width change on ISO 527 1A bars. [TDS] — [PLA Tough TDS](https://move.forward-am.com/hubfs/AES%20Documentation/Engineering%20Filaments/PLA%20Tough/TDS/Ultrafuse_PLA_Tough_TDS_DE.pdf?hsLang=en)

### Inferences
- **Stepper motor case at 40–60 °C:** a PLA motor mount at 50–60 °C is at or above its HDT (55 °C), so expect creep and loss of belt tension. Disallow PLA, or apply a very large derate, for parts in contact with motors. PETG at 50–60 °C is 10–20 °C below HDT. It is acceptable for low stress, but creep under sustained belt tension should be limited (e.g. ≤ 5 MPa sustained; this is a guess, see Gaps). ABS/ASA has margin. This is why enclosed printers (e.g. Voron) print frame parts in ABS/ASA.
- **Belt tension:** a sustained load is the creep case. Use the creep rule that load matters more than temperature: keep sustained stress well under 10 MPa (the lowest level Dogan tested) for PLA/PETG near ambient. Prefer geometry where belt tension is carried in compression or along walls (XY).
- Nylon creeps most but tolerates it. Its wet modulus (~0.7 GPa) makes it poor for stiffness-critical frames.

### Gaps
- No fetched source gave a numeric strength or modulus retention for PETG or PLA at 40/50/60 °C. The Theseus thesis (20/35/40/50 °C) and PETG DMA studies were blocked or not extracted.
- No long-term (≥1000 h) creep data or creep-rupture curves for printed PETG/PLA were obtained. The "≤ 5 MPa sustained" figure is an unsourced engineering guess.

---

## 5. Design allowables and safety factors for printed load-bearing parts

### Takeaway
No authoritative standard for FDM design allowables was found. What is available is weak, secondary guidance: SF 2–3 on reported tensile strength, and orientation knockdowns of 40–60%. A defensible approach builds an allowable from: the lower of the Z or XY datasheet strength × an infill/wall factor × a temperature/creep factor, all divided by SF ≈ 2–3, or ≥ 4 for sustained or creep loads.

### Cited Findings
- The suggested safety factor is 2.0–3.0 on reported tensile strength for functional printed parts, accounting for print variability and environment. [CT, low-quality secondary] — [Industrial Monitor Direct knowledge base](https://industrialmonitordirect.com/blogs/knowledgebase/calculating-tensile-strength-of-3d-printed-abs-parts)
- Brackets with layers parallel to the load direction typically fail at 40–60% lower loads than perpendicular-layer brackets. [CT, vendor blog] — [QIDI print lab](https://qidi3d.com/blogs/print-lab/3d-printed-shelf-brackets-load-capacity-design)
- Research exists on choosing build orientation by maximising the minimum factor of safety under prescribed loads, using anisotropic strength data. [PR] — [Malviya, CAD'19 proceedings, DOI 10.14733/cadconfP.2019.232-236 (engrXiv)](https://engrxiv.org/preprint/view/570); [Queen's anisotropic topology optimisation](https://qspace.library.queensu.ca/items/4a28f61d-0cf6-4083-8577-e24378aced22)
- Scatter: maker-reported standard deviations run up to ±10% on strength and ±13% on modulus (Bambu PETG: 48 ± 5 MPa, E 1460 ± 190 MPa). Different makers' values for one nominal material differ by up to ~1.5× (Section 1). [TDS] — sources in Table 1A

### Inferences
- A proposed allowable for a CAD tool (inference): σ_allow = σ_XY,TDS × k_orient × k_infill × k_temp / SF, where:
  - k_orient = 1.0 if the load is in-plane along the walls, and 0.5 for loads across layers. Use 0.3 for PLA/PETG peel or bending across layers, and for ABS/ASA printed without an enclosure.
  - k_infill comes from Section 3 (~0.55 at 20% infill for a thin, wall-dominated section).
  - k_temp ≈ 1 at 23 °C, ≈ 0.5 for PETG at 50–60 °C, and 0 (do not use) for PLA at ≥ 50 °C. These numbers are guesses and need sourcing.
  - SF = 2–3 for static loads and ≥ 4 for sustained or creep loads.
- For stiffness-limited frames (deflection), use E_Z with a scatter knockdown of ~0.85 (about 1σ).

### Gaps
- No standards body (ASTM F42, ISO/ASTM 52900 series, NASA, MMPDS-like) A/B-basis allowables for desktop FDM materials were found. Sources on statistical design values (e.g. mean − 2σ) were not confirmed.

---

## 6. Fatigue (brief)

### Takeaway
Printed PLA fatigue is poor in absolute terms. One peer-reviewed study puts the 2×10⁶-cycle endurance limit at about 10% of UTS, with an S–N inverse slope k ≈ 5.5 and little effect of print direction. For a machine frame under cyclic belt or motor loads, keep alternating stress to a small fraction of static strength.

### Cited Findings
- Ezeh & Susmel (2018), printed PLA. Reference S–N curves give an endurance limit at 2×10⁶ cycles "equal to 10% of the material ultimate tensile strength", with negative inverse slope 5.5. Mean stress is captured by using the maximum stress in the cycle. Print direction "appears to have little effect" on overall fatigue, and the material can be treated as homogeneous, isotropic and linear-elastic for fatigue assessment. [PR] — [Ezeh & Susmel, Procedia Structural Integrity (2018), DOI 10.1016/j.prostr.2018.06.007](https://eprints.whiterose.ac.uk/id/eprint/133457/) (from the abstract; the 10% figure should be checked against the full text)
- An S–N "tolerance limit of 10⁶ cycles" study on printed PLA reports an inverse slope of 5.5. [PR] — [Ali & Alazawi, PEN 10(3) (2022), DOI 10.21533/pen.v10.i3.667](https://pen.ius.edu.ba/index.php/pen/article/view/667) (abstract only)
- S–N curves exist for PLA and PETG printed at 45°, at R = 0.2 and room temperature. [PR] — [Mechanical Properties of Additively Manufactured PLA and PETG for Biomechanical Applications (RUN repository)](https://run.unl.pt/handle/10362/170251) (numbers not retrieved; 403)
- Building an S–N curve as a percentage of ultimate strength for PLA was hampered by static-strength scatter across printers and filament colours. [PR] — [Mechanical fatigue of PLA in additive manufacturing (Tec de Monterrey / Scopus record)](https://research.tec.mx/vivo-tec/display/AcademicArticleSCO_85154020881) (via search snippet)

### Inferences
- With k ≈ 5.5, a stress at 2× the endurance limit gives ~45× fewer cycles (2^5.5 ≈ 45). Taking endurance ≈ 10% of UTS for PLA (≈ 5 MPa for σ_XY ≈ 50 MPa), cyclic stresses of a few MPa are the practical ceiling for parts that see millions of cycles (motor vibration, reversing belt loads).

### Gaps
- No PETG, ABS/ASA or PA printed-specimen endurance values were retrieved. Fatigue across layers (Z) was not quantified beyond Ezeh & Susmel's "little effect" statement.
