# Cutting forces at the tool tip and the stiffness a desktop CNC router needs

Scope: desktop routers with 300 W to 2.2 kW spindles and 3.175 to 6.35 mm (1/8 to 1/4 in) cutters. Each finding is tagged by evidence type: **[handbook]** (tool maker, handbook or standard), **[paper]** (peer-reviewed), **[maker]** (a machine builder's own test), **[anecdotal]** (forum measurements), **[aggregator]** (secondary web page, weak). Unit conversions and worked numbers are my own and appear under Inferences.

## 1. Cutting force models and material coefficients (Kienzle kc, mean chip thickness, power, unit power)

### Takeaway
A CAD tool can estimate the mean tangential force from F̄t = Pc / vc = kc·ap·ae·vf / (π·D·n), with kc from Kienzle (kc = kc1.1·hm^−mc) for metals or from unit power for wood and plastics. For desktop work, effective kc is about 800 to 1400 N/mm² for 6061 at hobby chip thicknesses (10 to 50 µm), about 270 N/mm² for hardwoods and hard plastics, and about 90 N/mm² for softwood and MDF. Published Kienzle constants for plastics and wood are scarce and scattered.

### Cited Findings
**Core milling formulas [handbook], Sandvik Coromant metric milling sheet** — [Sandvik formulas PDF](https://cdn.sandvik.coromant.com/files/sitecollectiondocuments/services/metal-cutting-e-learning/formulas-and-definitions/formulas-and-deinitions-for-milling-metric-enu.pdf)
- Table feed: vf = fz·n·zc [mm/min]; cutting speed: vc = π·Dcap·n/1000 [m/min]; feed per tooth: fz = vf/(n·zc) [mm].
- Metal removal rate: Q = ap·ae·vf/1000 [cm³/min].
- Net power: Pc = ae·ap·vf·kc/(60·10⁶) [kW], with ae, ap [mm], vf [mm/min], kc [N/mm²].
- Torque: Mc = Pc·30·10³/(π·n) [N·m]. The sheet defines hex (maximum chip thickness) and hm (average chip thickness) in mm.

**Kienzle specific cutting force [handbook]**
- kc1 is the force in the cutting direction needed to cut a chip of 1 mm² cross-section and 1 mm thickness. It applies to a neutral 0° rake edge, and a more positive rake lowers kc. Thinner chips raise kc: kc = kc1·hm^−mc; Pc [kW] = Fc·v/60,000 — [Sandvik: Specific cutting force](https://www.sandvik.coromant.com/en-gb/knowledge/materials/specific-cutting-force)
- Typical mc is 0.2 to 0.3 and kc1.1 is 700 to 4000 N/mm² for common metals — [Machining Doctor kc glossary](https://www.machiningdoctor.com/glossary/specific-cutting-force-kc-kc1) (from the search-result text; the page returned 403 when fetched).
- Aluminium (Al > 99 %): kc1 = 350 N/mm², mc = 0.25. Rake correction fγ = 1 + 0.01·(γ0 − γ); chip-thickness factor fe = h^−mc; Ft = kc·Ac; Pt = Ft·Vc — [Wikipedia: Cutting force (machining)](https://en.wikipedia.org/wiki/Cutting_force_(machining)), citing Abellán-Nebot, Pastor & Siller (2025), *Manufacturing Process Planning*, Wiley.
- Full Kienzle form: kc = kc1.1·h^−mc·Kγ·Kv·Kst·Kver·…, with rake correction Kγ = 1 − (γact − γ0)/100 (γ0 = +6° for steel, +2° for cast iron). Speed correction Kv = 0.93 at 200 m/min and 1.15 at 30 to 50 m/min. Tool-wear factor Kver ≈ 1.5. Reference values: brass kc1.1 = 780 N/mm², mc = 0.18; S275JR 1780/0.17; 42CrMo4 2500/0.26; GG30 1130/0.30. The page gives no aluminium, plastic or wood values — [de.wikipedia: Spezifische Schnittkraft](https://de.wikipedia.org/wiki/Spezifische_Schnittkraft)

**Mechanistic (Altintas-style) model with measured 6061 coefficients [paper]** — [Rubeo & Schmitz 2016, Precision Engineering 45:311–321](https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf)
- Model: Ft = ktc·b·h + kte·b, Fn = knc·b·h + kne·b, Fa = kac·b·h + kae·b, where h = ft·sinφ (b = axial depth [mm], ft = feed per tooth [mm], φ = cutter angle).
- Workpiece 6061-T6511; 12.7 mm solid-carbide end mill, 30° helix, about 40 mm overhang, 3 mm axial depth, 10 % radial immersion, 8000 rpm.
  - Up milling: ktc = 805, knc = 418, kac = 227 N/mm²; kte = 6, kne = 6, kae = 1 N/mm.
  - Down milling: ktc = 786, knc = 417, kac = 158 N/mm²; kte = kne = 11 N/mm.
- Strong dependence on feed per tooth:
  - fz = 0.05 mm: ktc = 1422, knc = 967, kac = 421 N/mm².
  - fz = 0.25 mm: ktc = 620, knc = 337, kac = 239 N/mm².
  - The authors attribute the high values at low fz partly to about 30 µm flute-to-flute runout, which leaves one tooth cutting.
- Coefficients fall with spindle speed up to about 12,500 rpm, which the authors attribute to thermal softening.

**Al 7075-T6 coefficients [paper, via search-result text only]**
- Carbide, dry: Ktc = 767.01 N/mm², Krc = 168.8 N/mm², Kte = 27.7 N/mm, Kre = 26.6 N/mm.
- A second carbide study: Ktc = 600.46, Krc = 180.96 N/mm².
- HSS: Ktc = 951.4, Krc = 262.6 N/mm².
- Source: [CJME 2021 review, Table 5](https://cjme.springeropen.com/articles/10.1186/s10033-021-00536-9/tables/5). The table itself was not reachable (Springer login redirect).

**Unit power (power constant)**
- Aluminium alloys: 0.225 hp/(in³/min) — [Autodesk Fusion CAM help: Unit Horsepower](https://help.autodesk.com/cloudhelp/2018/ENU/FCAM/files/GUID-AD4A06B2-6972-4F93-9D7A-E2825783D69D.htm) [handbook-style; from the search snippet, not fetched]
- Shapeoko community book "K-factors" in in³/min per hp [aggregator/community handbook]: 6061-T6 = 3.34; hardwoods and plastics ≈ 10; softwoods and MDF ≈ 30. The same source says a 1.25 hp (932 W) trim router delivers about 450 W at the cutter — [Shapeoko CNC A to Z: Feeds & speeds basics](https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics)

**Wood force models [paper]**
- Classical coefficient method: Fc = ap·wc·K·CR·Cδ·Cρ·Cap·Cvc·Cmc·CT [N], where ap = uncut chip thickness [mm], wc = cut width [mm], K = specific cutting resistance [N/mm²], plus corrections for species, rake, edge dullness, chip thickness, speed, moisture and temperature. Normal force FN = CFN·FC. Literature predictions with this method can be off by 40 % or more (Orlicz 1982) — [Porankiewicz et al. 2011, BioResources 6(4):3687](https://bioresources.cnr.ncsu.edu/wp-content/uploads/2016/06/BioRes_06_4_3687_Porankiewicz_AGM_Main_Norm_Cut_Forces_Wood_1402-1.pdf)
- Kivimaa-type forms use a square-root size effect: kC0.5 = FC·aP^−1/2 [N·mm^−1/2]. Coefficient-method errors versus experiment reach 40 % and sometimes exceed 100 % — [Mandić, Porankiewicz & Danon 2015, BioResources 10(3):5489](https://bioresources.cnr.ncsu.edu/wp-content/uploads/2016/06/BioRes_10_3_5489_Mandic_PD_Attempt_Model_Cutting_Forces_Oak_6812-1.pdf)
- Wood K values [aggregator, no primary citation, low confidence], given as longitudinal / transverse in N/mm²: soft pine 50–80 / 100–150; hard pine 80–120 / 150–220; oak 120–180 / 200–350; beech 130–190 / 220–380; maple 110–160 / 190–320; walnut 100–150 / 180–300. Cross-grain cutting needs 40 to 60 % more force — [IndustrialMonitorDirect: wood milling force](https://industrialmonitordirect.com/blogs/knowledgebase/wood-milling-force-and-motor-power-calculation-methods)
- MDF orthogonal cutting (768 kg/m³) [paper]:
  - Conditions: h = 0.027 to 0.61 mm, rake 5 to 30°, vc only 0.84 to 3.36 m/s (router vc is 3 to 30 m/s).
  - Reported forces per mm width at h = 0.1 mm and 15° rake: "normal" Fc = 21 to 51 N/mm and "feed" Ff = 78 to 162 N/mm.
  - These imply 800 to 1600 N/mm², far above unit-power estimates. The force labels and the low speed make the data hard to transfer.
  - Source: [Teng et al. 2014, BioResources 9(4):5845](https://bioresources.cnr.ncsu.edu/wp-content/uploads/2016/06/BioRes_09_4_5845_Teng_Guo_Cao_Cutting_Forces_Chip_Morph_MD_Fiberboard_Lathing_5728.pdf). This conflicts with the unit-power figures above.
- Engineered wood products (particleboard, MDF, OSB, plywood) have measured specific cutting coefficients for peripheral milling. MDF and particleboard behave isotropically, and plywood is moderately directional — [Goli et al., IWMS-25 2023](https://sam.ensam.eu/bitstream/10985/24362/1/LABOMAP_IWMS25th_2023_GOLI.pdf); [Marcon et al. 2018](https://sam.ensam.eu:443/handle/10985/15686). Both pages returned 403, so only the abstracts (via search) were seen.

### Inferences
- **Mean chip thickness** (straight cutter, κr = 90°; geometric definition, matching Sandvik's hm):
  hm = 2·fz·ae / (D·φe), with φe = arccos(1 − 2·ae/D) [rad].
  - Slotting (ae = D): hm = 2fz/π ≈ 0.64·fz.
  - At ae = 0.1·D: hm ≈ 0.31·fz.
  - This is the "chip thinning" that the A-to-Z book corrects with fz,adj = fz·D / (2·√(D·ae − ae²)) for ae < D/2.
- **Force from power, the model aicad should use:**
  F̄t [N] = Pc/vc = kc·ap·ae·vf / (60·vc), with vc in m/s, vf in mm/min, kc in N/mm², ap and ae in mm. Equivalently F̄t = kc·ap·ae·fz·z / (π·D).
  F̄t is the mean tangential force (torque/radius). In slotting with cutting coefficients only (Altintas/Rubeo–Schmitz average-force expressions over φ = 0…π):
  - F̄feed = N·b·ft·Krc/4
  - F̄normal-to-feed = N·b·ft·Ktc/4 = (π/4)·F̄t
  So the mean force on the machine is about 0.8 to 0.9·F̄t, pointing mostly sideways to the feed.
- **Unit conversions:**
  - 1 hp/(in³/min) = 2.73 J/mm³ = 45.5 W per cm³/min.
  - The specific energy in J/mm³ ×1000 equals the effective kc in N/mm².
  - 6061 (K = 3.34): 0.82 J/mm³ → kc,eff ≈ 820 N/mm², or 13.6 W per cm³/min.
  - Hardwood and hard plastics (K ≈ 10): kc,eff ≈ 270 N/mm², or 4.6 W per cm³/min.
  - Softwood and MDF (K ≈ 30): kc,eff ≈ 90 N/mm², or 1.5 W per cm³/min.
  - Fusion's 0.225 hp/(in³/min) → 0.61 J/mm³ → about 610 N/mm².
- **Kienzle check for aluminium:** kc1.1 = 350, mc = 0.25 gives kc ≈ 930 N/mm² at h = 0.02 mm and ≈ 660 N/mm² at h = 0.08 mm. Rubeo & Schmitz measured 1422 at hm ≈ 0.016 mm and 620 at hm ≈ 0.078 mm (fz 0.05 and 0.25 at 10 % immersion). These agree within about ±35 %, so (350, 0.25) is a defensible default for 6061 at hobby chip loads. A 1.3 to 1.5 wear/safety factor brackets the measured high end.
- **Suggested defaults** (kc1.1 [N/mm²], mc); "flat" means h-independent:
  | Material | Default | Basis |
  |---|---|---|
  | 6061 / wrought Al | (350, 0.25), or flat 800–1000 | sourced (see above) |
  | PMMA, PC | flat ≈ 270 | assumption: A-to-Z groups plastics with hardwood |
  | HDPE | flat ≈ 150 | assumption, between the soft and hard classes |
  | Hardwood, plywood | flat ≈ 270 | A-to-Z |
  | MDF, softwood | flat ≈ 90 | A-to-Z |

  The wood figures sit inside the aggregator's K ranges (pine 50–120, maple/oak/beech 110–190 N/mm² longitudinal).

### Gaps
- No primary kc1.1/mc table for 6061 specifically, nor for PMMA, polycarbonate, HDPE, MDF or plywood, was reachable. The Sandvik, Walter and Machining Doctor material charts were blocked or absent, and the Machinery's Handbook power-constant table was not retrieved. Polymer machining literature found no usable N/mm² values for PMMA, PC or HDPE.
- The ENSAM coefficients for MDF and plywood (Goli 2023, Marcon 2018) and Curti et al. 2021 (Wood Sci Technol, a general wood milling force model) were all paywalled or returned 403.

## 2. Chip loads for router bits and the resulting forces for 3.175 mm and 6 mm cutters

### Takeaway
Hobby chip loads are 0.013 to 0.13 mm per tooth (0.0005 to 0.005 in), roughly 2 to 5 times below industrial Onsrud figures. With the formulas above they give mean tool forces of about 2 to 15 N in aluminium and 5 to 50 N in wood, MDF and acrylic. A maker's direct measurements on a LongMill agree: 0 to 20 N along the feed for 1/8 to 1/4 in bits. The drives cap the force at about 80 to 90 N, where the stepper motors slip. Radial force is roughly 0.2 to 0.7 times tangential, and axial force 0.2 to 0.4 times tangential, depending on helix.

### Cited Findings
**Hobby chip loads [community handbook]**
- Recommended chip load (in per tooth) — [Shapeoko CNC A to Z](https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics):
  | Bit diameter | Soft plastics | Soft wood and hard plastics | Hardwood and metals |
  |---|---|---|---|
  | 1/8 in | 0.002–0.005 | 0.001–0.0025 | 0.0005–0.001 |
  | 1/4 in | 0.004–0.01 | 0.001–0.005 | 0.001–0.002 |
- Same source, other guidance:
  - Absolute minimum chip load is about 0.001 in (0.0254 mm) for larger end mills.
  - Wide/shallow cuts: DOC 5–10 % of D in metals, 10–50 % in softer materials; WOC 40–100 % for roughing.
  - Narrow/deep cuts: DOC 100–300 % of D, WOC 10–25 %.
  - Stock Shapeoko force limit is about 20 lbf (9 kg). Trim routers run 10k to 30k rpm.

**Industrial chip loads, Onsrud charts [handbook]** (inches per tooth at 1×D depth; reduce chip load 25 % at 2×D depth and 50 % at 3×D)
- MDF, 52-200/57-200 two-flute spiral: 1/8 in .005–.007, 1/4 in .006–.008. Series 64-000/65-000: 1/8 in .002–.004, 1/4 in .004–.006 — [Onsrud MDF cutting data](https://www.woodweb.com/knowledge_base_images/zp/Chipload_MDF.pdf)
- Hardwood, 52-200: 1/8 in .003–.005, 1/4 in .005–.007 — [Onsrud hardwood cutting data](https://www.woodweb.com/knowledge_base_images/zp/Chipload_Hardwood.pdf)
- Softwood, 52-200: 1/8 in .006–.008, 1/4 in .007–.009 (column mapping read from the PDF layout) — [Onsrud softwood cutting data](https://www.woodweb.com/knowledge_base_images/zp/Chipload_Softwood.pdf)
- Hard plastic — [Onsrud hard plastic cutting data](https://www.woodweb.com/images_forums_public/cnc/Hard_Plastic.pdf):
  - 63-700 single-flute O-flute: 1/8 in .006–.008, 1/4 in .010–.012.
  - 52-200B: 1/8 in .002–.004, 1/4 in .004–.006.
  - The worked example cuts at 18,000 rpm.
- Onsrud 1/4 in single flute: soft wood, hard wood and MDF .004–.006; soft plastic .008–.012; hard plastic .010–.012; sheet aluminium .003–.006 at 16,000 rpm — [BuildYourCNC listing of Onsrud single-flute](https://buildyourcnc.com/products/endmill-singleflute-upcut-onsrud-1-flute-plastic-wood-aluminum) [reseller; search snippet]
- Amana Spektra spiral plunge bits: .003 to .010 in per tooth across 1/8 to 1/2 in diameters, by material — [Amana Spektra chart](https://eoasaw.com/images/Solid%20Carbide%20Spektra%20Coated%20Spiral%20Plunge%20Speed%20and%20Feed%20Chart.pdf) [search snippet; the PDF download was blocked]

**Measured hobby cutting forces [maker]**, Sienci Labs on a LongMill MK2. Forces were read by a force gauge along the feed direction after subtracting about 5 N of rolling resistance, rounded to 5 N — [Sienci stiffness report PDF](https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf):
- Maple, 1/4 in 2-flute upcut, 3500 mm/min (router setting 3):
  | DOC | Slotting | Conventional (0.5D) | Climb (0.5D) |
  |---|---|---|---|
  | 2 mm | 10 N | 10 N | 0 N |
  | 4 mm | 15 N | 15 N | 0 N |
  | 4 mm at setting 1 | unstable | 20 N | runaway |
- Plywood, 1/8 in 2-flute downcut, 3500 mm/min:
  | DOC | Slotting | Conventional | Climb |
  |---|---|---|---|
  | 8 mm | 15 N | 10 N | 0 N |
  | 6 mm (3000 mm/min) | 10 N | 10 N | −5 N |
- Sienci therefore chose 10 N as the representative test load.
- Sienci's theoretical maximum: a 1.25 hp router with a 1/4 in bit at 30,000 rpm gives 93 N. Forces "can be an order of magnitude higher" near stall or chatter.
- Sienci cites academic wood data that does not transfer to hobby tools: Douglas fir, 40 mm cutter at 0.5/1.5 mm DOC, about 20/40 N; MDF, 20 mm cutter at 2 mm DOC, about 13 N.

**Forum anecdotes [anecdotal]**
- Shapeoko steppers slip at "around 18 lbf" (about 80 N).
- Feeds and speeds calculators put good Shapeoko cuts at about 3 lb (13 N) radial and about 5 lb (22 N) axial.
- Source: [Carbide 3D forum: Quantifying modifications](https://community.carbide3d.com/t/quantifying-modifications/16893)

**Force component ratios [paper]**
- 6061, Rubeo & Schmitz: knc/ktc ≈ 0.52–0.68 and kac/ktc ≈ 0.20–0.39 (12.7 mm, 30° helix) — [Rubeo & Schmitz 2016](https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf)
- 7075-T6: Krc/Ktc ≈ 0.22–0.30 — [CJME 2021 table](https://cjme.springeropen.com/articles/10.1186/s10033-021-00536-9/tables/5)
- Wood: the normal (radial) force "takes a negative value for a wide range of the cutting parameters", meaning a sharp tool pulls into the work. Blunter tools and lower rake raise both forces — [Porankiewicz et al. 2011](https://bioresources.cnr.ncsu.edu/wp-content/uploads/2016/06/BioRes_06_4_3687_Porankiewicz_AGM_Main_Norm_Cut_Forces_Wood_1402-1.pdf). This matches Sienci's climb-milling readings of 0 to −5 N and "runaway".

### Inferences
Worked estimates use F̄t = kc·ap·ae·vf/(60·vc). The per-tooth peak assumes a straight flute and shallow ap; helix spreads the peak in deep cuts. Fr is taken as about 0.5·F̄t.

| Case | n [rpm] | fz [mm] | ap×ae [mm] | vf [mm/min] | kc [N/mm²] | Pc [W] | F̄t [N] | Peak/tooth [N] |
|---|---|---|---|---|---|---|---|---|
| 6061, 1/8 in 1F slot | 18k | 0.025 | 0.3×3.175 | 450 | 985 (Kienzle) | 7 | 2.4 | 7 |
| 6061, 1/8 in 1F 50 % | 18k | 0.025 | 0.5×1.6 | 450 | 985 | 6 | 2.0 | 12 |
| 6061, 6 mm 2F slot | 18k | 0.03 | 0.5×6 | 1080 | 941 | 51 | 9 | 14 |
| 6061, 6 mm 2F adaptive | 18k | 0.03 | 6×0.6 | 1080 | 1126 | 73 | 13 | (helix-limited) |
| 6061, 6 mm 1F 50 % | 18k | 0.05 | 1×3 | 900 | 829 | 37 | 7 | 41 |
| PMMA, 1/8 in 1F slot | 18k | 0.05 | 1.5×3.175 | 900 | 273 | 20 | 6.5 | 20 |
| PMMA, 6 mm 1F slot | 18k | 0.1 | 2×6 | 1800 | 273 | 98 | 17 | 55 |
| Hardwood, 1/4 in 2F slot | 18k | 0.05 | 3×6.35 | 1800 | 273 | 156 | 26 | 41 |
| Maple, Sienci case | 17k | 0.103 | 2×6.35 | 3500 | 273 | 202 | 36 | 56 |
| MDF, 1/4 in 2F slot | 18k | 0.1 | 3×6.35 | 3600 | 91 | 104 | 17 | 27 |
| MDF, 1/4 in 2F slot, 1×D | 18k | 0.1 | 6×6.35 | 3600 | 91 | 208 | 35 | 55 |
| Plywood, 1/8 in 2F slot | 18k | 0.05 | 3×3.175 | 1800 | 91 | 26 | 9 | 14 |

- **Cross-check against measurement.** For the Sienci maple slot, F̄t ≈ 36 N. With Krc/Ktc ≈ 0.3–0.5, the predicted feed-direction mean is (π/4)·(Krc/Ktc)·F̄t ≈ 8–14 N, against 10 N measured. The unit-power method plus the slotting average-force geometry reproduces the only direct hobby measurement found. (The 17,000 rpm figure for Makita "setting 3" is an assumption I did not verify.)
- **Power-limited upper bound:** F̄t,max = η·Prated/vc.
  - 450 W at the cutter, 18k rpm: 150 N on a 1/8 in tool, 75 N on 1/4 in.
  - 2.2 kW, 6 mm, 18k rpm: 390 N.
  - On hobby machines the stepper slip at about 80 N, the tool and the rigidity limit force long before spindle power. Sienci and the A-to-Z book both say power is rarely the limit.
- **Design-load suggestion for aicad:**
  - Check stiffness at F_design ≈ 10 N (light finishing), 25–30 N (typical wood roughing with 1/4 in tools) and 50 N (aggressive). 50 N is also LiamN's test load.
  - Treat about 80–90 N as the drive-slip ceiling of NEMA 23-class belt/stepper machines.
  - Apply the radial and axial components as 0.5·Ft and 0.3·Ft.

### Gaps
- Harvey Tool, Amana and Carbide 3D official chip load tables were not retrieved: the docs.carbide3d.com feeds-and-speeds page now redirects to a login, and the Amana PDFs were blocked. Only snippets or community copies were seen.
- No dynamometer study of hobby-scale (3–6 mm, 10–30k rpm) cutting in acrylic, HDPE or polycarbonate was found.

## 3. Tool deflection (cantilever end mill, effective diameter, carbide vs HSS, stickout)

### Takeaway
Model the cutter as a cantilever: δ = F·L³/(3·E·I) with I = π·De⁴/64 and De ≈ 0.7–0.8·D. Deflection grows with L³ and falls with D⁴; carbide is roughly three times stiffer than HSS. A 6 mm or 1/4 in carbide tool at normal stickout is 2 to 6 N/µm, ten or more times stiffer than a hobby frame, so it rarely dominates. A 1/8 in tool with more than 20 mm stickout drops to 0.2–0.5 N/µm and becomes comparable to the machine.

### Cited Findings
- Mitsubishi Materials, a cutter maker [handbook], treats an end mill as a round rod — [MMC: cutting edge classification](https://www.mmc-carbide.com/permanent/courses/70/cutting-edge-classification.html):
  - y = deflection [mm], W = load [N], ℓ = overhang [mm], E = Young's modulus [GPa], I = second moment of area.
  - Equivalent rod diameter D = (0.7 ~ 0.8)·D1, where D1 is the end mill diameter.
  - Deflection is inversely proportional to the fourth power of diameter: doubling D gives 1/16 the deflection.
- Deflection is proportional to overhang cubed: doubling overhang gives 8× deflection. MMC's example is an HSS end mill whose about 0.2 mm surface deflection becomes 1.6 mm when overhang doubles — [MMC: flute length and overhang](https://www.mmc-carbide.com/permanent/courses/70/length-of-cut.html)
- Tungsten carbide's Young's modulus is about 530–700 GPa — [Machining Doctor: tungsten carbide glossary](https://www.machiningdoctor.com/glossary/tungsten-carbide/) [search snippet]. Carbide's modulus is about three times that of steel — [AIMS Industrial: carbide vs HSS end mill](https://aimsindustrial.com.au/blogs/product-guides/carbide-vs-hss-end-mill) [aggregator, search snippet]
- Sienci treated a 1/4 in gauge pin or inverted end mill at 1.25 in (31.75 mm) stickout as negligible, "an order of magnitude smaller" than machine deflection. They measured 4 thou (about 0.1 mm) runout with an inverted bit — [Sienci report](https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf) [maker]
- About 30 µm of flute-to-flute runout made a 2-flute 12.7 mm end mill cut with only one tooth at low feed per tooth (0.025 mm), raising the apparent coefficients — [Rubeo & Schmitz 2016](https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf) [paper]

### Inferences
- **Formula for aicad:**
  - δtool = 64·F·L³ / (3·π·E·(c·D)⁴), with c = 0.8 (use 0.7 to be conservative) and E ≈ 600 GPa (600,000 N/mm²) for carbide, ≈ 210 GPa for HSS.
  - Tool stiffness: ktool = 3·E·I/L³.
  - L is measured from the collet face to the force point, roughly the mid-height of the engaged flute.
- **Worked values** (carbide, E = 600 GPa, De = 0.8·D):
  | Tool, stickout | ktool | δ at 10 N | δ at 30 N |
  |---|---|---|---|
  | 1/8 in, 12 mm | 2.1 N/µm | 5 µm | 14 µm |
  | 1/8 in, 15 mm | 1.1 N/µm | 9 µm | 28 µm |
  | 1/8 in, 20 mm | 0.46 N/µm | 22 µm | 65 µm |
  | 1/8 in, 25 mm | 0.24 N/µm | 43 µm | 128 µm |
  | 6 mm, 25 mm | 3.0 N/µm | 3 µm | 10 µm |
  | 1/4 in, 30 mm | 2.2 N/µm | 5 µm | 14 µm |
  | 6 mm, 40 mm | 0.73 N/µm | 14 µm | 41 µm |

  HSS tools deflect about 2.9× more.
- **Breakage check** from beam theory: σ = 32·F·L/(π·De³). For example, 1/8 in at 15 mm stickout and 30 N gives about 280 MPa. Because fatigue at 300 to 1000 Hz tooth frequency and chip packing dominate small-tool breakage, a CAD rule such as "warn if L/D > 4 for D ≤ 3.175 mm" is more useful than a stress check.
- **When tool deflection matters:**
  - When δtool is comparable to the chip load, roughly 25 µm at hobby feeds. The cutter then rubs, forms tapered walls (deflection ∝ L³ along the flute) and chatters.
  - Runout of 10 to 30 µm is the same size as hobby chip loads, so one-tooth cutting is common. Use z = 1 in force estimates when fz is below about 2× the runout.

### Gaps
- No cutter-maker (Harvey, Amana, Onsrud) deflection guideline with numbers (e.g. "keep deflection under 0.001 in") was retrievable: Harvey's blog was not found and Machining Doctor returned 403.
- No collet or ER-holder radial stiffness data for trim-router collets or ER11/ER20 was found.

## 4. Acceptable tip deflection and machine stiffness targets: what hobby and prosumer routers achieve

### Takeaway
Measured tool-tip stiffness spans about three orders of magnitude:

| Machine class | Tool-tip stiffness |
|---|---|
| Printed/conduit machines (MPCNC, Primo) | 0.03–0.05 N/µm |
| Belt/V-wheel and leadscrew/V-wheel routers (Shapeoko 3, LongMill) | 0.04–0.2 N/µm |
| Rail-and-ballscrew upgraded or DIY steel/aluminium gantries | 0.4–2.5 N/µm |
| Mid-range VMC | about 15–25 N/µm |

No published standard exists for an acceptable hobby deflection. Sienci accepts deflection under about 0.1 mm at 10 N for wood. A practical target follows from the tolerance budget: k ≥ F/δallow.

### Cited Findings
**LongMill MK2 [maker]**: 10 N load at mid-table, 1/4 in pin at 1.25 in stickout, machine held only by stepper torque — [Sienci report](https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf); [Sienci blog](https://sienci.com/2022/09/09/stiffness-and-deflection-testing-on-the-longmill-mk2/)

| LongMill size | X at 10 N | Y at 10 N | X at 25 N | Y at 25 N |
|---|---|---|---|---|
| 48×30 | 0.072 mm | 0.080 mm | 0.361 mm | 0.525 mm |
| 30×30 | 0.057 mm | 0.076 mm | 0.313 mm | 0.470 mm |
| 12×30 | 0.049 mm | 0.076 mm | 0.330 mm | 0.461 mm |

- Sienci says deflection scales linearly with load, yet its 25 N figures are about 5× the 10 N figures — an internal inconsistency, possibly V-wheel slip or hysteresis.
- Sienci found no standardised industry test and judges sub-0.1 mm ("a sheet of paper") deflection good enough for hobby use.
- Its 30 in machine performs similarly to a Shapeoko 3 without the stiffer Z upgrade.
- Off-axis deflection follows the X/Y "deflection ellipse" within 6.3 % (2 thou at 45°).

**Shapeoko 3 [anecdotal]**
- At 10 lb (44.5 N): Y deflection 0.040 in (1.02 mm) at full Z extension; X deflection 0.015 in (0.38 mm) at any Z height. These come from an external analysis (timf.anansi-web.com) quoted on the forum — [Carbide 3D forum: Quantifying modifications](https://community.carbide3d.com/t/quantifying-modifications/16893)
- Shapeoko 3 XXL gantry beam centre at 10 lbf in −Y: 0.005–0.008 in (0.13–0.20 mm).
- HDZero (linear rails, ballscrews, 1.5 m gantry): about 60 µm at 5 lb (22 N) — [same thread, page 2](https://community.carbide3d.com/t/quantifying-modifications/16893?page=2)

**MPCNC and Primo [anecdotal]**, V1 Engineering forum, optical vernier measurements — [V1E forum: Deflection measurement](https://forum.v1e.com/t/deflection-measurement/37968?page=2)
- Long-leg MPCNC overall: about 7.3 lb/mm.
- Primo total: 0.089 mm/lb.
- "A typical machine to be maybe roughly 0.025 mm/lb total for deflection excluding the core."

**DIY "CNC MK3" gantry router [anecdotal]**: 50 N applied with kitchen scales, dial indicator on the collet nut — [MyCNCUK: stiffness measurements CNC MK3](https://www.mycncuk.com/threads/7155-stiffness-measurements-cnc-mk3) (seen via search snippet; the site returned 503)
- Tool-tip stiffness: X 1250 N/mm, Y 1000 N/mm, Z 2450 N/mm.
- Stiffness at points down the Z axis: Y plate 10 mm from the gantry face 5000 N/mm; Z rail at 32 mm 3333; Z plate at 55 mm 2500; tool centre at 130 mm 1000 N/mm.
- Unverified context from the same search results: a 2000 thesis targeted 70 N/µm as "very stiff", and some recent VMCs measure 150 N/µm.

**Industrial references [paper]**
- Mid-range 3-axis CNC machining centre: lowest stiffness 14.8–21.1 N/µm in the XY plane and 24.7 N/µm in Z. A 2-axis trunnion: 7.4 N/µm in XY. Combined 5-axis: 5.3–16.9 N/µm. A >150 kg-payload milling robot: 0.25–1.10 N/µm. Static stiffness governs dimensional accuracy; dynamic stiffness governs finish and permissible MRR — [Røsjordet & Hovland 2019, MIC 40(1):11–25](https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf)
- Heavy cutting needs about 500 N/µm of loop stiffness; smaller machines have about 10 N/µm — [Sirris: machining dynamics part 1](https://sirris.be/en/inspiration/machining-dynamics-part-1-understanding-machine-tool-system) [industry research centre]

### Inferences
- **Converted to N/µm** (k = F/δ):
  | Machine | Tool-tip stiffness |
  |---|---|
  | LongMill MK2, 10 N | 0.13–0.20 (25 N data: 0.05–0.08) |
  | Shapeoko 3 | Y 0.044, X 0.12 |
  | HDZero-upgraded Shapeoko | ≈ 0.37 |
  | MPCNC | ≈ 0.03 |
  | Primo | ≈ 0.05 |
  | "Typical, excluding core" (V1E forum) | ≈ 0.18 |
  | DIY CNC MK3 | 1.0–2.5 |
  | Mid-range VMC | 15–25 |
  | Milling robot | 0.25–1.1 |

  Avid, Onefinity and Datron numbers were not found.
- **Targets aicad could use** (tolerance-driven, k ≥ Fdesign/δallow):
  - Wood/MDF sign and furniture work, ±0.1 mm at 25 N: k ≥ 0.25 N/µm. This is roughly where upgraded belt/V-wheel machines sit.
  - Plastics and wood joinery fits, ±0.05 mm at 25 N: k ≥ 0.5 N/µm, which needs profile rails and screws.
  - Aluminium, ±0.025 mm at 15 N (aluminium forces are lower because chip loads are tiny): k ≥ 0.6 N/µm. To use 6 mm adaptive paths at about 30 N: k ≥ 1–2 N/µm, the CNC MK3 class.
  - These are design heuristics, not published standards.
- Check stiffness at the worst position: mid-span of the longest axis, Z fully lowered (Sienci and timf both found Y and Z extension worst). Report the deflection ellipse in X and Y separately; Y (gantry-normal) was 1.1–2.7× worse than X in the LongMill and Shapeoko data.

### Gaps
- No published stiffness figures from Avid CNC, Onefinity, Datron, Carbide 3D (official) or Inventables were found.
- No academic study of a desktop router's static stiffness was found. The mycncuk thread could not be fetched directly (503), so its numbers rest on the search-engine excerpt.

## 5. Static stiffness as springs in series: which parts of the loop dominate on a desktop gantry router

### Takeaway
Tip compliance is the sum of component compliances, 1/ktotal = Σ 1/ki, with each lever-arm and rotation term reflected to the tool tip. On desktop routers the measured breakdowns point to the Z-axis assembly and its overhang (spindle mount, Z carriage, plates cantilevered from the gantry) as the largest single term, often about half. Next come V-wheel or roller guides, belt stretch on long axes, and gantry-beam bending and torsion growing with span. Tool and spindle bearings are minor except for long 1/8 in tools.

### Cited Findings
**Sienci [maker]**
- Total deflection adds up contributions from leadscrew twist, nut backlash, bench flex, gantry and rail flex, guide bearing looseness and V-wheel compression.
- Length-dependent modes scale differently: Y-rail beam bending grows with L³, torsion roughly linearly, and leadscrew/belt stretch linearly with axis length.
- Belt model: F = d·(T + λ)·(1/x + 1/(L − x)), simplified to F = d·λ·(1/x + 1/(L − x)) for λ ≫ T, and F = 4·d·λ/L at mid-span.
  - λ is the belt tensile modulus, measured at about 21,000 N per unit strain (N/(mm/mm)) for a 6.35 mm GT2 belt.
  - Pretension T must satisfy 2T > F. Beyond that, extra pretension barely helps: 75 → 150 N cut mid-span deflection by only about 0.09 %.
- Belt tension practice: X-Carve's 3 lbf per 1 in lift implies about 92.8 N tension. Shapeoko users report 44.5–66.7 N (video) to 90–120 N (forum).
- Source: [Sienci report](https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf)

**Shapeoko 3 standard vs XXL, 50 N load [anecdotal, detailed]** — [Carbide 3D forum: Backlash, deflection and vibration (LiamN)](https://community.carbide3d.com/t/backlash-deflection-and-vibration/28669)
- Five X-direction contributors listed: Y-rail sideways deflection, Y-plate deflection from V-wheels, X-belt stretch, Z-carriage wobble on the X rail, and Z-carriage rotation about the X rail (seen at the collet).
- X-beam bending: 0.0033 mm calculated on the SO3; about 0.027 mm calculated and about 0.05 mm measured peak on the XXL.
- Steel end-plates: about 0.05 mm. Y-plate V-wheels: 0.02 mm.
- Vertical deflection of the steel-strap baseboard under a 5 kg centre load: 0.27 mm (SO3) vs 2.2 mm (XXL).
- 15 mm fibreglass GT2 belts deflect only slightly less than 9 mm steel-core GT2. 9 mm aramid belts did better.
- Rolling resistance: 0.5–1.5 kg to move X, about double for Y. Backlash 0.03–0.04 mm, with belt-inherent backlash about 0.005 mm.

**MPCNC and Primo breakdowns [anecdotal]** — [V1E forum](https://forum.v1e.com/t/deflection-measurement/37968?page=2)
- MPCNC (mm/lb):
  | Contributor | mm/lb |
  |---|---|
  | Corners | 0.020 |
  | Belt attachment | 0.011 |
  | Belt stretch | 0.029 |
  | Motor pulley rotation | 0.0025 |
  | Core / Z | 0.082 |
  | Total | ≈ 0.137 |
- Primo (mm/lb): truck 0.038, Y gantry rail 0.052, Z rail above core 0.035, Z rail below core 0.089.

**DIY gantry [anecdotal]**: tip stiffness falls from 5000 N/mm near the gantry face to 1000 N/mm at the tool, 130 mm out. The base gantry is stiff, but losses build up across the Y/Z carriages and out to the tool — [MyCNCUK CNC MK3](https://www.mycncuk.com/threads/7155-stiffness-measurements-cnc-mk3) (snippet)

**Upgrade ranking for a Shapeoko [anecdotal]**: first a Z axis with linear rails and ballscrew, then linear rails on XY, then added mass. Rails gave a "mirror like finish" in place of chatter marks — [Carbide 3D forum, page 2](https://community.carbide3d.com/t/quantifying-modifications/16893?page=2)

**Industrial practice [paper]**: Røsjordet & Hovland treated the machine as springs in series and estimated per-axis stiffness from beam formulas, e.g. Kx ≈ 2.9 N/µm for a modelled sub-assembly — [MIC 2019](https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf)

### Inferences
- **Loop model for aicad** (per tip direction): δtip/F = Σ ci, with these terms:
  - **Tool:** 64L³/(3πE(0.8D)⁴).
  - **Spindle and collet:** radial bearing compliance plus collet. No hobby data was found; it is probably small next to the frame.
  - **Spindle mount and Z plate:** cantilever Lz³/(3·E·Iplate), plus mount-joint compliance.
  - **Z guides:** carriage moment compliance × (tool-to-carriage distance)².
  - **Gantry beam:** bending L³/(48EI) for a centre load on a simply supported beam (or L³/(192EI) fixed-fixed). Add torsion: the lever arm h from beam shear centre to tool tip gives δ = F·h²·Lbeam/(4·G·J) at mid-span for a beam fixed in twist at both ends.
  - **Guide carriages:** V-wheels much softer than profile rails.
  - **Drives:** belt c = L/(4λ) at mid-span, or screw axial, nut, bearing and coupler stiffness.
  - **Base and bed.**
- The measured data suggest that on belt/V-wheel desktop machines, Z/overhang terms account for about 40–60 % of tip compliance (MPCNC: 0.082 of 0.137 mm/lb ≈ 60 %; CNC MK3: stiffness halves between the Z plate and the tool). Belts dominate the axis-direction compliance on long (XXL-class) axes. Beam bending is minor on short gantries (0.0033 mm at 50 N on the SO3) but grows as span³.
- **Belt sizing rule:** with λ ≈ 21,000 N/strain for 6 mm GT2, a 1 m belt loaded at mid-span gives k = 4λ/L = 84 N/mm = 0.084 N/µm. That alone is softer than a 0.1 N/µm target, which is why belt-driven long axes cannot reach 0.25 N/µm without wider, steel/aramid or doubled belts, gearing down, or screws. This follows from Sienci's model; the λ value is for one belt.

### Gaps
- No published radial stiffness for hobby spindles (ER11/ER20 air- or water-cooled 0.8–2.2 kW) or trim-router bearings and collets was found.
- MGN12/MGN15 rail moment stiffness and SFU1204/1605 nut stiffness were not covered here (adjacent researchers' scope).
- No source gives a percentage breakdown for a rail-and-ballscrew desktop router; the breakdowns above all come from belt/V-wheel or printed machines.

## 6. Chatter and dynamic stiffness: hobby gantry natural frequencies and why static stiffness comes first

### Takeaway
The chatter-free depth scales with the product of stiffness and damping (b_lim ∝ k·ζ), so raising static stiffness also raises the stability floor. Hobby gantry and Z-carriage modes sit at about 20–70 Hz, far below tooth-passing frequencies of about 200 Hz–1.5 kHz. The structure therefore responds quasi-statically to the mean cutting force, and static tip stiffness is the right first check for accuracy. Chatter itself usually involves higher tool, spindle and Z modes, which need a measured FRF.

### Cited Findings
- Limiting axial depth: b_lim = −1 / (2·Ks·Re[Gor]·Nt*). Chatter frequency and spindle speed are related by fc/(Ω·Nt) = N + ε/2π. Average teeth in cut: Nt* = (φe − φs)/(360/Nt). Here Gor is the oriented FRF, Ks the specific force and N the lobe number — [Tyler, Troutman & Schmitz 2015, Precision Engineering 40:318–324](https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/tyler_troutman_schmitz_radial.pdf) [paper]
- Static loop stiffness is resistance to quasi-static loads such as weight and standard cutting loads. Dynamic loop stiffness is resistance to forces at the system's damped natural frequency — [Sirris](https://sirris.be/en/inspiration/machining-dynamics-part-1-understanding-machine-tool-system)
- Static stiffness affects dimensional accuracy; dynamic stiffness affects surface finish and permissible MRR — [Røsjordet & Hovland 2019](https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf)
- Hobby gantry frequencies [anecdotal, part calculated] — [Carbide 3D forum (LiamN)](https://community.carbide3d.com/t/backlash-deflection-and-vibration/28669):
  - Z carriage resonating on its drive belts: about 22 Hz, observed.
  - Z carriage on the XXL X-beam: about 34 Hz, calculated.
  - Z carriage on the SO3 X-beam: about 67 Hz.
  - Cutter rotation and tooth frequencies: 200 Hz to 1.5 kHz.
- Forces near stall or chatter can be an order of magnitude above normal cutting forces. Sienci's test is static and excludes "machine behavior in motion" — [Sienci report](https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf)
- Validation cuts in 6061 at 4 mm axial depth were unstable at 0.05 mm/tooth but stable at 0.25 mm/tooth. Higher feed raised the critical axial depth below which all spindle speeds are stable — [Rubeo & Schmitz 2016](https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf)

### Inferences
- **Single-mode limit.** For a single mode G(ω) = (1/k)/(1 − r² + 2iζr), the most negative real part is −1/(4kζ(1+ζ)). The speed-independent critical depth is then b_lim,crit = 2·k·ζ·(1+ζ)/(Ks·Nt*), the classical Tlusty result restated from the Schmitz form above (my derivation). Doubling static stiffness doubles the guaranteed chatter-free depth at the same damping. Bolted aluminium-extrusion frames typically have low ζ (a few %), so damping is the other lever (no source located for frame ζ values).
- **Why static comes first.** With tooth-passing frequency ftp = n·z/60 (300–1000 Hz at 18k rpm, 1–3 flutes) far above 20–70 Hz frame modes, the frame's response to the fluctuating force is mass-controlled (|G| ≈ 1/(m·ω²), small). The mean force F̄ then produces the static offset δ = F̄/k, which becomes wall-position error. For aicad, a static spring-series check at the tool tip catches the dominant accuracy problem.
- **Cheap dynamic proxy aicad could add:** estimate the first frame mode as fn = (1/2π)·√(k/m_eff), using the computed tip stiffness and moving mass. Flag designs below about 30 Hz, the XXL-class value LiamN associated with poor results; above 60 Hz is the standard SO3 class. Leave true chatter prediction (tool/spindle modes, a tap-test FRF) out of scope.

### Gaps
- No published modal (tap-test) FRFs of hobby routers' tool tips, and no damping ratios for extrusion gantries, were found.
- The 22/34/67 Hz figures come from one forum analyst, partly calculated.
- No source directly gives the SDOF b_lim,crit = 2kζ(1+ζ)/Ks expression; it is derived here from the cited b_lim formula.
