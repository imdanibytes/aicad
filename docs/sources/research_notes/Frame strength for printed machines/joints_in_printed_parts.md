# Strength of fastened joints and seams in FDM-printed parts (M2–M5, PLA/PETG/ABS)

Source labels used below: **[maker]** = fastener or printer manufacturer data; **[peer-reviewed]** = journal paper; **[community]** = independent tester or blog (e.g. CNC Kitchen); **[derived]** = arithmetic from cited numbers, not a measurement.

Caution: several numbers came to me through a fetch tool that summarises pages. Values marked "(via search snippet)" were not read on the source page itself and should be checked before they are hard-coded.

## Heat-set inserts (M2–M5): pull-out, torque-out, hole and boss sizing

### Takeaway
A well-installed M3 brass heat-set insert in 100%-infill PLA/PETG pulls out at about 1.2–1.8 kN and resists about 3 Nm of torque. That is roughly the same pull-out as a plain M3 screw in a tight printed hole, but about 3x the torque-out. Maker data for M3 in moulded ABS is lower: 0.68–0.73 kN and 1.6 Nm. Strength depends mostly on hole size (it drops sharply once the hole is more than about 0.1–0.2 mm oversize), on solid boss wall (at least 1.5x the knurl diameter, best at 2x), on infill (above 50%) and on installation quality.

### Cited Findings
**Pull-out and torque-out, M3**
- [community] CNC Kitchen pulled M3 inserts out of Prusament PLA (100% infill, 0.15 mm layers, installed at 210 °C). Ruthex M3 in a 4.0 mm hole: **181 kg (~1,775 N)**. eBay M3 in a 4.1 mm hole: **157 kg (~1,540 N)**. Cheap AliExpress M3 with vertical-only knurl in a 4.5 mm hole: **39 kg (~382 N)**. In torque, all three PLA inserts reached **3–4 Nm**, where the M3 bolt head sheared rather than the insert spinning. In ASA the eBay insert rotated in the plastic. — [CNC Kitchen, Threaded Inserts Cheap vs Expensive](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive)
  - Note: the cheap insert's hole was also larger (4.5 mm), so knurl design and hole size are confounded in that result.
- [community] CNC Kitchen, M3 in PETG (4 perimeters, 100% infill). Heat-set insert pull-out averaged **119 kg (~1,170 N)**, failing by the insert ripping out. Torque-out was **3 Nm**, failing by the insert rotating. — [CNC Kitchen, Helicoils vs Threaded Inserts vs Embedded Nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)
- [community] CNC Kitchen hole-size study: about 50 M3 inserts in Polymaker PolySonic PLA on a CORE One L, installed at 240 °C, 3 per diameter, holes 3.6–4.6 mm. As-printed holes of **3.6–4.0 mm (CAD) averaged ~1,400 N (150 kg)**. A 4.2 mm CAD hole reached **~90% of maximum**, with a sharp fall beyond it. In drilled (exact-diameter) holes the big drop came **between 4.1 and 4.2 mm**. Printed holes came out **~0.25 mm smaller than CAD**. The author's rule is to add **0.2–0.3 mm** to the insert maker's hole diameter in CAD, so that the insert just pre-seats. — [CNC Kitchen, Are Our Heat-Set Insert Datasheets Wrong?](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong)
- [maker] PEM ISA/ISB/ISC symmetrical heat-staking insert, M3 (length 5.74 mm, hole 3.99 mm +0.08). In ABS: **680 N pull-out, 1.62 Nm torque-out**. In polycarbonate: **1,550 N, 2.6 Nm**. These are moulded test sheets, not prints. — [PEM ISB-M3](https://www.pemnet.com/de/products/product-finder/isb-m3/)
- [maker] PEM IUTA/IUTB/IUTC straight-wall insert, M3. In ABS: **730 N, 1.6 Nm**. In PC: **823 N, 1.8 Nm** (via search snippet). — [PEM IUTA-M3](https://www.pemnet.com/products/product-finder/iuta-m3/)

**Pull-out and torque-out, M4 and M6 (maker, moulded plastics)**
- [maker] PEM IUTFA/B/C flanged straight-wall insert, M4 (hole 5.67 mm +0.08, minimum hole depth 8.91 mm). In ABS: **963 N, 4.1 Nm**. In PC: **1,710 N, 5.9 Nm**. — [PEM IUTFC-M4](https://stageaws.pemnet.com/products/product-finder/iutfc-m4/)
- [maker] PEM IUTF series in ABS. M6: **2,130 N, 11.7 Nm**. #8-32: 216 lb / 36 in·lb. #10-24 and #10-32: 269 lb / 54 in·lb (via search snippet). — [PEM IUTFA-024](https://www.pemnet.com/products/product-finder/iutfa-024/)

**Effect of boss wall, infill, layer height and install quality**
- [maker] SPIROL white paper, with these rules:
  - Design the outer wall loops to make a solid boss of **at least 1.5x the insert knurl diameter**; **maximum performance is reached at 2x**. For an M6 insert, 1.5x is about 6 wall loops with a 0.4 mm nozzle.
  - Insert performance **rises linearly with infill**; use **more than 50% infill**.
  - Best layer height is **0.16–0.2 mm**.
  - Overall rule: wall loops of at least the nominal metric size (e.g. 3 loops or more for M3).
  - At high infill and wall, FDM parts carry **about 70–80% of the insert performance in the equivalent moulded material**. SLS parts carry 50–70%.
  - **About 70% of an insert's performance comes from installation quality.**
  - Soldering-iron install temperature: T_install = HDT + 65 °C (150 °F); a typical iron is set to 343–399 °C.
  - Test basis: SPIROL INS 29 M6 in PLA at 15% infill, varying wall loops and infill. The comparison tests used 55% infill, 5 loops and 0.16 mm layers.
  - The paper's charts carry no extractable numbers in the PDF text.

  — [SPIROL, How to Select a Threaded Insert for Your 3D Printed Assembly](https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf)
- [community] CNC Kitchen tips: set the iron 10–20 °C above the print temperature (about 225 °C for PLA, 245 °C for PETG, 265 °C for ABS). Melt the insert in about 90% of the way, then press it flush with a flat tool. — [CNC Kitchen, Tips & Tricks for Heat-Set Inserts](https://www.cnckitchen.com/blog/tips-and-tricks-for-heat-set-inserts)
- [community/maker] Hubs: the minimum wall thickness around a thread should equal the fastener diameter (e.g. 5 mm of wall for M5). — [Hubs, How to assemble 3D printed parts with threaded fasteners](https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/)
- [peer-reviewed] Ongul, Kandemir & Ongul, *Applied Sciences* 14(12):5172, 2024 (DOI 10.3390/app14125172). PLA specimens with two heat-set insert variants and two embedded-nut variants, tested at several infill ratios in tension, flexure and tightening torque. Findings:
  - The strength of the "basic" insert depends on surface adhesion and is little affected by infill.
  - For the "advanced" insert, infill ratio is the determining factor.
  - Embedded nuts depend on infill at low loads and increasingly on wall thickness at high loads.
  - I did not get the numeric values: MDPI returned 403 and the mirror had a TLS error.

  — [GTU repository record](https://acikerisim.gtu.edu.tr/items/7dc4c1e6-b025-46be-b346-43deb1c8d02e/full)
- [community] insertguide.com publishes no numeric torque limits and states that safe torque must be verified with printed test coupons. — [Insertguide torque reference](https://insertguide.com/heat-set-insert-torque-range-reference-for-3d-printed-parts/)

### Inferences
- [derived] Working capacities for a checker, for M3 in 100%-infill PLA/PETG with a correct hole and a boss at least 2x the knurl diameter:
  - Pull-out: 1.2–1.8 kN mean (CNC Kitchen). The maker floor for moulded ABS is 0.68–0.73 kN, and printed parts give about 70–80% of moulded, so about **0.5 kN is a conservative printed-ABS characteristic value**.
  - Torque-out: about 3 Nm in PLA/PETG. ABS (PEM) is about 1.6 Nm, and printed ABS likely about 1.1–1.3 Nm (0.7–0.8 x 1.6).
- [derived] For M4, scale from the PEM ABS ratio: M4 is about 1.4x the M3 pull-out (963 vs 680–730 N) and about 2.5x the torque (4.1 vs 1.6 Nm).
- Low infill around an insert is a strength multiplier below 1, and SPIROL reports it as linear in infill. If the boss is fully solid (by wall loops or a solid-infill modifier), infill outside the boss matters less. Ongul et al. support this for the "advanced" insert.
- Hole-size tolerance is the biggest single risk. A checker should flag CAD holes more than about 0.3 mm above the maker's hole diameter: CNC Kitchen's data show a cliff just above nominal + 0.1–0.2 mm in exact holes.

### Gaps
- No sourced numbers for **M2, M2.5 or M5** heat-set inserts in printed PLA/PETG/ABS. PEM product pages for those sizes exist but were not fetched.
- No sourced **short vs long insert** comparison in prints. The CNC Kitchen insert-type and length video data were not found in text form.
- The Ruthex datasheet (pull-out per size) was not found. The Ruthex figure above is CNC Kitchen's own test.
- The Sculpteo insert pull-out study (PA12 SLS, M2–M6) returned 403.
- McMaster data were not retrieved.
- SPIROL's curves (performance vs wall loops and vs infill) are images without readable numbers.

## Screws into printed pilot holes (self-tapping and printed threads)

### Takeaway
A plain M3 screw driven into a tight printed hole (2.7 mm in PLA) pulls out at about 1.2–1.4 kN, comparable to an insert, but its threads strip at only about 1 Nm. Size the torque, not the pull-out. Maker rules for thread-forming screws in thermoplastics: hole about 0.8–0.86 d, boss outer diameter about 2 d, engagement about 2 d. I found no per-mm-of-engagement pull-out data for printed parts.

### Cited Findings
- [community] CNC Kitchen, M3 screw driven directly into PLA: **142 kg (~1,393 N)** pull-out in a slightly undersized **2.7 mm** hole (100% infill). Torque-out was **~1 Nm**, failing by plastic thread shear. — [CNC Kitchen, Cheap vs Expensive inserts](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive)
- [community] CNC Kitchen, M3 screw directly into PETG (4 perimeters, 100% infill): **118 kg (~1,160 N)** pull-out and **1 Nm** torque-out, both by plastic thread shear. A Helicoil gave the same result (**120 kg, 1 Nm**) because its shear area is similar. — [CNC Kitchen, Helicoils vs Threaded Inserts vs Embedded Nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)
- [maker] EJOT DELTA PT thread-forming screws for thermoplastics:
  - Hole d_h = **0.8 x d1** in general, up to 0.88 x d1 for highly filled or stronger materials.
  - For **ABS: hole 0.86 d1, boss OD 2.0 d1, engagement 2.0 d1** (via search snippet; the flyer PDF did not download cleanly).

  — [EJOT DELTA PT flyer](https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf); [EJOT DELTA PT DS catalogue](https://pdf.directindustry.com/pdf/ejot/ejot-delta-pt-ds/18890-99702.html)
- [community/maker] Hubs advice:
  - Choose a pilot hole that gives **75–80% thread engagement** as a starting point.
  - Self-tapping screws do not suit repeated assembly.
  - **Avoid FDM-printed threads smaller than M5.**

  — [Hubs](https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/)
- [community] Sovol's guide says engagement depth in printed plastic threads should be **2.0–2.5x the screw diameter** (snippet only; no test data). — [Sovol, 3D printing threads and screws](https://www.sovol3d.com/blogs/news/3d-printing-threads-and-screws-how-to-design-reliable-fdm-fasteners)

### Inferences
- [derived] Thread-stripping formula for the checker: F_strip ≈ τ_eff · π · d · L_e. The engagement length in the CNC Kitchen tests was not stated. If it was about 6 mm (a typical test depth, **assumed**), 1,160–1,390 N implies τ_eff ≈ 20–25 MPa for M3 in 100%-infill PETG/PLA. That gives about **200–230 N per mm of engagement for M3**. Treat this as a placeholder to calibrate, not a measured value.
- Self-tapped M3 joints are torque-limited at about 1 Nm, and the preload formula F = T/(K·d) gives about 1.1–1.7 kN at 1 Nm (see the clamping section below). So a direct-screw joint can only be preloaded to a fraction of its pull-out before the thread strips during tightening. Recommended tightening for direct screws into PLA/PETG: **≤0.5 Nm for M3** (about 50% of strip torque).
- Use about 0.8–0.86 d as the default pilot hole (M3 → 2.4–2.6 mm; #4 (2.84 mm) → ~2.3–2.45 mm), then apply the printed-hole shrinkage CNC Kitchen observed (~0.25 mm). A 2.5 mm CAD pilot for M3 is consistent with these rules.

### Gaps
- No sourced **pull-out per mm of engagement** for self-tapping screws in printed PLA/PETG/ABS, and no study varying engagement length.
- No sourced strength data for **machine screws in FDM-printed threads** at M2–M5.
- No data on repeated assembly cycles for direct screws in prints.

## Nut traps and through-bolts: pull-through and bearing area

### Takeaway
Pull-through is a bearing and punching-shear problem. Capacity is roughly the bearing area under the nut, head or washer times the printed material's compressive strength: about 78 MPa for 100%-infill PLA and 66 MPa for PETG, measured on cubes. A bottom-loaded nut trap in PETG held 166 kg. A side-loaded trap, where the nut pulls toward the open pocket, held only 86 kg. Orient traps so that the load pushes the nut into solid material.

### Cited Findings
- [community] CNC Kitchen, M3 in PETG (4 perimeters, 100% infill):
  - **Bottom-pocket nut: 166 kg (~1,630 N)** pull-out, failing by a large crater (punch-through).
  - **Side-pocket nut: 86 kg (~840 N)**, sheared cleanly through.
  - Torque-out was **2 Nm** for both, failing by PETG compression.

  — [CNC Kitchen, Helicoils vs Inserts vs Embedded Nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)
- [peer-reviewed] Amza et al., *Polymers* 13:4132, 2021 (DOI 10.3390/polym13234132). Specimens on an Ender-3: 0.4 mm nozzle, 0.2 mm layers, 2 contours, 100% grid infill at 45/−45°. **15 mm cubes loaded along Z**, measured compressive strength:

  | Material | Compressive strength | Tensile strength |
  |---|---|---|
  | PLA (Fillamentum) | **78.06 ± 0.55 MPa** | 29.54 MPa |
  | PETG | **65.94 ± 9.0 MPa** | 31.30 MPa |

  After 24 h of UV-B exposure, PETG compressive strength fell to 47 MPa (−38.6%) and PLA to 73 MPa. — [Amza et al. 2021, PMC8659210](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/)
- [peer-reviewed] Budziński & Federowicz, *Materials* 18:3794, 2025. Cubes at partial infill: PLA compressive failure loads ran from **23.5 kN at 10% infill to 70.7 kN at 50% infill**. PETG ran from 12.4 kN to 44.1 kN. Strength was linear in infill. The cube size for these loads was not captured. — [PMC12387354](https://pmc.ncbi.nlm.nih.gov/articles/PMC12387354/)
- [community/maker] Hubs: give nut traps a **0.2 mm clearance offset** (0.1 mm per side) and seat the nut just below flush. — [Hubs](https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/)
- [peer-reviewed] Ongul et al. 2024 (above): embedded-nut strength depends on infill at low loads and on wall thickness at high loads. — [GTU record](https://acikerisim.gtu.edu.tr/items/7dc4c1e6-b025-46be-b346-43deb1c8d02e/full)

### Inferences
- [derived] **Formula for bearing (crush) capacity under a head or washer:**

  F_bear = σ_c · π/4 · (D_o² − D_h²)

  Examples for M3, with a 3.4 mm clearance hole and PLA at σ_c = 78 MPa:

  | Under the fastener | D_o | Area | Crush load (PLA) |
  |---|---|---|---|
  | Socket head | 5.5 mm | ≈14.7 mm² | ≈1.15 kN |
  | DIN 125 washer | 7 mm | ≈29.4 mm² | ≈2.3 kN |
  | M3 nut, about 5.5 mm across flats (hex area minus hole) | — | ≈17 mm² | ≈1.3 kN |

  These are short-term ultimate values for 100% infill. For partial infill, scale σ_c by the infill-dependent strength.
- [derived] **Punch-through (shear-out) of the material above a nut or head:**

  F_punch ≈ τ · π · D_o · t

  Here t is the solid material thickness between the nut or head and the free surface, and τ is the shear strength of the printed material, roughly 0.5–0.6 of its tensile strength. Across layers, the interlayer strength governs. That factor is general polymer practice and is not sourced here.
- The sustained bearing stress should stay well below σ_c because of creep (next section). Amza et al. held **~45 MPa** (2,816 N on 62.9 mm²) for 7 days. PLA lost 3.3% of clamp and PETG 11.5%. So about 45 MPa is already a creep-active level for PETG.
- Side-loaded nut traps lose about half their strength versus bottom-loaded ones (86 vs 166 kg). A checker should derate a trap whose load path pushes the nut toward the pocket opening.

### Gaps
- No sourced pull-through tests comparing **with vs without washers** in printed parts.
- No ABS bearing-strength figure for prints. ABS compressive strength was not found in a printed-specimen paper.
- No sourced interlayer (Z) shear strength values in this research; another researcher may cover printed-material strength.

## Joint shear and clamping: friction from preload vs bolt shear; preload and torque limits

### Takeaway
At about 1 Nm an M3 screw already makes more than 1.5 kN of preload, which is more than a direct-screwed printed thread or a nut trap can carry long term. So the clamp force in printed joints is limited by the plastic, not the steel. Slip resistance is μ x the residual preload. Measured μ of printed PLA/PETG against steel is about 0.1–0.4, so design shear joints to bear on the bolt shank or on printed shear features, not on friction alone.

### Cited Findings
- [community] CNC Kitchen: **1 Nm on an M3 bolt already produces more than 1,500 N of pretension**. — [CNC Kitchen, Helicoils vs Inserts vs Embedded Nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment)
- [peer-reviewed] Amza et al. 2021 used preload F = T/(K·d) with **K = 0.3**: an M6 screw at 5.07 Nm gave **2,816 N**. — [PMC8659210](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/)
- [community] Torque limits measured for M3, before failure:

  | Fastening | Material | Torque limit | Failure mode |
  |---|---|---|---|
  | Direct screw or Helicoil | PETG | **1 Nm** | thread shear |
  | Direct screw | PLA | **~1 Nm** | thread shear |
  | Nut trap | PETG | **2 Nm** | plastic compression |
  | Heat-set insert | PETG | **3 Nm** | insert spun |
  | Heat-set insert | PLA | **3–4 Nm** | bolt head sheared |

  — [CNC Kitchen, Helicoils vs Inserts vs Embedded Nuts](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment); [CNC Kitchen, Cheap vs Expensive](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive)
- [maker] PEM M3 torque-out in ABS is **1.6–1.62 Nm**, and M4 is **4.1 Nm**. These cap the tightening torque for inserts in ABS. — [PEM ISB-M3](https://www.pemnet.com/de/products/product-finder/isb-m3/); [PEM IUTFC-M4](https://stageaws.pemnet.com/products/product-finder/iutfc-m4/)
- [peer-reviewed] Gkougkousi et al., *Materials* 17:1215, 2024. Ball-on-disk friction coefficients on patterned printed surfaces: **PLA 0.215 ± 0.03, PETG 0.098 ± 0.035**. — [PMC10933746](https://pmc.ncbi.nlm.nih.gov/articles/PMC10933746/)
- [peer-reviewed] Stoimenov et al., *Tribology in Industry* 2024, measured static and kinetic friction of printed polymers against steel, dry and oiled. A search snippet reports static μ of **PLA 0.12–0.38 and PETG 0.13–0.21**. I could not confirm these numbers on the page itself, and the snippet's attribution is unclear. — [Tribology in Industry 2024](https://www.tribology.rs/journals/2024/2024-1/2024-1-09.html)

### Inferences
- [derived] **Preload:** F_p = T / (K·d), with K ≈ 0.2 (dry steel) to 0.3 (Amza's choice). For M3:
  - 0.5 Nm → 0.55–0.83 kN
  - 1 Nm → 1.1–1.7 kN

  This matches CNC Kitchen's "more than 1.5 kN at 1 Nm".
- [derived] **Torque caps for a checker (M3, about 50–60% of measured failure):**

  | Fastening | Torque cap |
  |---|---|
  | Direct screw into PLA/PETG | **≤0.5 Nm** |
  | Nut trap in PETG | **≤1 Nm** |
  | Heat-set insert in PLA/PETG | **≤1.5 Nm** |
  | Heat-set insert in ABS | **≤0.8 Nm** |

  Scale to M4 by the PEM ratio (about 2.5x).
- [derived] **Slip capacity:** F_slip = μ · n_bolts · n_interfaces · F_p,residual. F_p,residual should be derated for creep: PLA −3% and PETG −12% in a week (data below); longer service times are a gap. With μ ≈ 0.2 (printed-on-printed is unknown), an M3 at 0.5 Nm gives only about 0.1–0.15 kN of slip resistance per bolt. Slip therefore governs early, and joints that carry shear should use dowels, shank bearing or printed interlocks.
- **Bolt shear vs printed-hole bearing:** steel M3 shear capacity is far above the printed-hole bearing capacity. Bearing in the printed plate, F ≈ σ_bearing · d · t, governs. For example, M3 bearing on a 5 mm PLA plate at about 78 MPa (compressive, short-term) gives about 1.2 kN. The steel shear figure (ISO 898-1 class 8.8, about 2–2.5 kN for M3) is standard practice and was not fetched here.

### Gaps
- No sourced **printed-on-printed** static friction coefficients. The friction sources measured against a steel ball or counter-body.
- No sourced bearing-strength tests (pin or bolt in a printed plate) with e/D and w/D design rules. One relevant paper on PLA pin-joint failure loads (Springer, J. Braz. Soc. Mech. Sci. Eng., 2025) was paywalled. — [Springer s40430-025-05690-y](https://link.springer.com/article/10.1007/s40430-025-05690-y)

## Printed seams for split parts: lap, dovetail, pins/dowels, glue and screws

### Takeaway
I found no quantitative, peer-reviewed comparison of lap vs dovetail vs pin seams that a CAD tool could use directly. Available evidence:
- cyanoacrylate adds strength to both dovetail and screwed PLA seams;
- the best CA glues reach about 10–13 MPa on PLA/PETG in a quick maker test;
- interlocking-tooth lap interfaces improve lap strength by about 59%;
- community tests find printed dovetails stronger than tenons or plain screws.

Seam sizing therefore has to fall back on first principles: glue area x adhesive strength, number of fasteners x per-fastener capacity, and bearing of keys.

### Cited Findings
- [maker blog] Prusa's quick (single-sample) tensile test of glued butt joints:

  | Adhesive | PLA | PETG | ASA |
  |---|---|---|---|
  | Peckalep Medium | **10.2 MPa** | 12.6 MPa | 7.2 MPa |
  | Alteco Super Glue | **9.8 MPa** | **13.1 MPa** | 9.4 MPa |
  | UHU Plast Special | **0.86 MPa** | 2.5 MPa | 2.5 MPa |

  Prusa calls this "a very quick overview" and not a controlled test. — [Prusa, The Great Guide to Gluing and Assembling 3D Prints](https://blog.prusa3d.com/the-great-guide-to-gluing-and-assembling-3d-prints_44908/)
- [peer-reviewed, abstract only] A 2024 conference chapter (Springer, 978-3-031-76025-9_27) found that cyanoacrylate raises the tensile strength of assembled PLA joints for both **dovetail and screw** joining. Numbers were not accessible (paywall). — [Springer chapter](https://link.springer.com/chapter/10.1007/978-3-031-76025-9_27)
- [peer-reviewed, abstract only] FDM single-lap joints between dissimilar materials with **interlocking teeth** at the bond interface showed about **59% higher strength** and about **143% higher failure strain** than plain single-lap joints. — [ScienceDirect, Int. J. Adhesion & Adhesives 2024](https://www.sciencedirect.com/science/article/abs/pii/S0143749624002586)
- [community, second-hand] NeedItMakeIt (YouTube), as reported by 3Druck/3printr, compared a dovetail, a slotted tenon and a plain screw connection. The **dovetail was best**, and the structure broke at **55 kg but not at the joint**. Specimen size and material were not captured. — [3printr, How to best connect 3D printed parts](https://3printr.com/how-to-best-connect-3d-printed-parts-3368540)
- [unverified guide] PartForm's splitting guide states that dovetails with **unfilleted shoulders failed at 42% of rated load vs 98% with 0.3 mm fillets**. It cites no test source, so treat this as unverified. — [PartForm, splitting oversized parts](https://partform.eu/guides/splitting-oversized-parts)
- [community] Tongue-and-groove gives about twice the glued area of a simple lap and is stiffer in bending. Recommended for structural seams: epoxy plus dowels. — [Printpool, How to join and bond 3D printed parts](https://www.printpool.co.uk/articles/how-to-join-and-bond-3d-printed-parts)
- [maker] PrusaSlicer's Cut tool generates plug, dowel and snap connectors for split parts (alignment features, no strength data). — [Prusa forum / PrusaSlicer cut](https://forum.prusa3d.com/forum/prusaslicer/large-model-splitting/)
- [peer-reviewed, title only] A segmental joining method for large additive parts (fan-blade case study, *J. Manuf. Mater. Process.* 10(3):87, 2026) exists but was not readable (MDPI 403). — [DOI 10.3390/jmmp10030087](https://doi.org/10.3390/jmmp10030087)

### Inferences
- [derived] **Seam capacity model for a CAD checker** (lap or tile seam carrying in-plane shear V and/or tension N):

  - Glued lap: V_glue = τ_adh · A_overlap · η.
    - τ_adh for CA on PLA/PETG is about 10 MPa as a maker butt-tension figure. Lap shear is not measured here, so use about 5 MPa characteristic.
    - η is about 0.3–0.5 for long overlaps, because lap-joint stress peaks at the ends. That is general adhesive-joint practice, not sourced here.
  - Screwed lap: V_screw = n · min(bearing in the printed plate, slip, fastener).
    - Per M3 in 4–5 mm PLA, bearing is about 1 kN (short-term) and slip is about 0.1 kN (see above).
  - Dovetail or key: V_key = σ_c,derated · A_key-bearing face. Check also the neck in tension: σ_t · neck area, using interlayer strength if the neck is loaded across layers.
  - Combined (glue + screws): do **not** add the capacities simply. Glue is stiff and fails first, then the screws carry the load. Use max(V_glue, V_screw) unless test data say otherwise.
- **Design rules** (none sourced quantitatively):
  - overlap ≥ 3–4x the wall thickness;
  - at least 2 fasteners per seam, so that one cannot pivot;
  - place fasteners at least 2 d from the edges (by analogy with the EJOT boss of 2 d);
  - fillet dovetail shoulders (PartForm's unverified 0.3 mm claim);
  - orient seams so that layers are not loaded in peel.

### Gaps
- No sourced CNC Kitchen or Prusa test comparing **lap vs dovetail vs pin vs glue+screws** seam strength with numbers.
- No sourced **overlap-length or screw-count** design rules from a test.
- No lap-**shear** (as opposed to butt-tension) adhesive data on printed PLA/PETG.
- Numeric results of the dovetail+CA chapter and the JMMP 2026 segmental joining paper are not available (paywall / 403).

## Creep relaxation of bolted joints in PETG/PLA

### Takeaway
In the only peer-reviewed bolted-creep test I found, an M6 bolt through 100%-infill printed PLA lost 3.3% of clamp force in 7 days and PETG lost 11.5% (21% after UV ageing). Most of the deformation came in the first hours. Budget at least 10–20% preload loss for PETG and about 5% for PLA at room temperature. PLA's low glass-transition temperature makes it lose clamp fast above about 30 °C.

### Cited Findings
- [peer-reviewed] Amza et al., *Polymers* 2021, 13:4132.
  - **Setup:** M6 bolt and nut through a 6 mm bore, with 12 mm OD / 7.5 mm ID washers on both sides (62.92 mm² bearing). Torque 5.07 Nm → computed **2,816 N (K = 0.3)**, so **~45 MPa** bearing stress. Room temperature, 7 days (168 h). 100% grid infill at 45/−45°, 2 contours, 0.2 mm layers.
  - **Results:**

    | Material | Breakaway torque after 7 days | Change |
    |---|---|---|
    | PLA | **4.92 Nm** | **−3.3%** |
    | PETG | **4.49 Nm** | **−11.5%** |
    | PETG after 24 h UV-B | 4.18 Nm | **−21.3%** total |
    | PLA after 24 h UV-B | 4.87 Nm | essentially unchanged |

  - "Most of the deformation occurred within the first hours."
  - The authors limit the findings to the 45/−45° raster.

  — [Amza et al. 2021, PMC8659210](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/)
- [community] filamentspecs.com repeats these figures and warns not to transfer them to other fastener sizes or geometries. — [Filamentspecs, Creep resistance](https://filamentspecs.com/creep-resistance-3d-printed-parts/)
- [peer-reviewed] Self-loosening of 3D-printed PLA bolts under heating: preload rose slightly, then dropped after about 30 °C, because PLA's glass-transition temperature is low (from the search summary; full text not read). — [ResearchGate, Self-loosening of 3D printed bolted joints](https://www.researchgate.net/publication/326713596_Self-loosening_of_3D_printed_bolted_joints_for_engineering_applications)
- [community] Walter Hsiao's clip test (ABS, PLA, PETG under a constant clip load for a week): the PLA clip kept useful clamping force, which surprised the tester (qualitative). — [Fabbaloo, Creep: Your 3D Printing Nemesis](https://www.fabbaloo.com/2018/03/creep-your-3d-printing-nemesis)

### Inferences
- Note that "clamp force" in Amza et al. is inferred from breakaway torque, which also depends on thread friction. It is an indirect measure.
- [derived] For a checker, apply residual preload factors at room temperature:
  - **PLA 0.9**, from 3.3% per week with margin for longer service. Keep PLA joints well below about 40–50 °C.
  - **PETG 0.8**, or 0.7 if exposed to UV.
  - **ABS:** no data.

  Lower bearing stress than Amza's ~45 MPa (bigger washers) should reduce creep, but no quantitative source was found.

### Gaps
- No creep data for **M3 joints**, for **inserts** (insert creep and pull-out under sustained load), for **ABS**, beyond 7 days, or at elevated temperature for PETG/ABS.

## Safety factors used

### Takeaway
None of the sources state a safety factor for printed-part joints. Makers (SPIROL, insertguide) say instead that results vary and should be verified with test coupons. Any factor a CAD tool applies is a design choice, and it should be reported as such.

### Cited Findings
- [maker] SPIROL says that because of the variety of printing methods, materials and parameters, results may vary and assemblies should be tested. It also says that about 70% of insert performance depends on installation quality. — [SPIROL white paper](https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf)
- [community] insertguide.com says there is no universal torque value and that torque should be verified with printed test coupons. — [Insertguide](https://insertguide.com/heat-set-insert-torque-range-reference-for-3d-printed-parts/)
- [maker] Sources of scatter:
  - FDM parts carry about 70–80% of moulded insert performance ([SPIROL](https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf));
  - desktop printers hold holes only to ±0.3–0.5 mm ([SPIROL](https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf));
  - printed holes run about 0.25 mm undersize ([CNC Kitchen](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong));
  - PETG compressive strength showed ±9 MPa (14%) scatter ([Amza et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/)).

### Inferences
- [derived] Suggested composition for a checker (a design proposal, not sourced practice):

  allowable = mean test value x process factor (0.7–0.8 for printed vs moulded maker data; 1.0 for in-print community data) x creep factor (PLA 0.9 / PETG 0.8) x infill factor (SPIROL: linear; 1.0 at 100%) / SF

  Use **SF ≈ 2.5–3** on static single-test community means (n = 3 or fewer per point, hole-size sensitivity) and about 2 on maker datasheet values. Use torque caps of about 50% of measured strip or torque-out.

### Gaps
- No published safety-factor convention for FDM joints from Prusa, CNC Kitchen or the papers reviewed.
- No fatigue or vibration-loosening data at M2–M5 in printed parts were found.
