# Router frame and bought parts: T-slot extrusion, NEMA 23 steppers, drag chains, feet

Scope: catalog-grade numbers for a desktop CNC router's frame (aluminium T-slot), fasteners/brackets, NEMA 23 motors, cable drag chains and feet, so aicad can make catalog parts and checks (beam stiffness, joint load, motor torque, chain length). Units are metric. 1 oz-in = 0.0070616 N·m; 1 oz-in² = 182.9 g·cm²; 1 lb = 0.4536 kg (my conversions). "Typical" means generic vendor or reseller data, not a manufacturer catalog.

Fetch notes: Misumi product pages, 8020.net, omc-stepperonline.com, systeal.com and openbuilds.com all blocked or failed for automated fetch (403/406/DNS). Misumi catalog PDFs on misumi-ec.com hosts did download, and most of the extrusion and bracket numbers below come from those PDFs. Where a value came only from a search-engine summary of a page I could not open, it is marked "(search summary)".

## 1. T-slot extrusion profiles: geometry, section properties, alloy, tolerances

### Takeaway
Misumi's catalog gives exact A, Ix, Iy and mass for the 20-mm (slot 6) and 30-mm (slot 8) families. Item and Bosch Rexroth also publish the torsion constant It, which Misumi does not. A 40x40 "slot 8" profile exists only in the item/80/20 B-type systems. Misumi's 40-series (HFS8) and Bosch's 40x40 use slot 10. Use E = 69 to 70 GPa and G = 26 GPa. The torsion constant of an open-slot profile is very small, so frames must not rely on profile torsion.

### Cited Findings

**Misumi 5 series (slot width 6, 20-mm module); HFS = high-strength alloy, NFS = 6063**

| Profile | Mass kg/m | A mm² | Ix ×10⁴ mm⁴ | Iy ×10⁴ mm⁴ | Source |
|---|---|---|---|---|---|
| HFS5-2020 | 0.50 | 183 | 0.742 | 0.742 | [Misumi p.2-529](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf); [Misumi US HFS5 page](https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf) |
| HFSF5-2020 (variant) | 0.53 | 195 | 0.834 | 0.746 | same |
| HFS5-2040 | 0.88 | 324 | 1.358 | 5.13 | [Misumi p.2-529](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf) |
| HFS5-2060 | 1.26 | 464 | 1.97 | 15.98 | [Misumi p.2-531/532 (DE)](https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf) |
| HFS5-2080 | 1.64 | 605 | 2.56 | 36.0 | same |
| HFS5-4040 (slot 6) | 1.28 | 472 | 8.89 | 8.89 | [Misumi p.2-529](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf) |
| HFS5-4060 (slot 6) | 1.8 | 665 | 12.63 | 27.0 | [Misumi p.2-531/532](https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf) |
| HFS5-4080 (slot 6) | 2.69 | 994 | 18.29 | 63.3 | same |
| HFS5-2525 | 0.81 | 320 | 1.71 | 1.71 | same |
| HFSR5-2020 (rounded) | 0.42 | 153 | 0.57 | 0.57 | [Misumi p.2-557 (2015)](https://in.misumi-ec.com/pdf/fa/2015/p2_557.pdf) |

- Misumi 5-series drawings show a central bore of **Ø4.2**, which is the M5 tap drill, and **4-Ø4.2** corner holes on the 2040 and 4040. The slot-detail callout reads "6 / 12 / 4 / 2 / 0.3 / 120°": slot opening 6 mm, 12 mm across the slot cavity, 2 mm lip. Configurable lengths are cut to **L ±0.5 mm** in 0.5-mm steps, from 50 to 4000 mm. — [Misumi US HFS5 page](https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf)
- Misumi materials: HFS5 is "A6N01SS-T5 Aluminum Alloy or 6005A-T5 Aluminum Alloy" (US page). NFS5 is A6063SS-T5 / A6063S-T5. — [Misumi US HFS5 page](https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf); [Misumi p.2-529](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf). The German catalog instead lists HFS5 as "EN AC-51400-T5 Äquivalent" and NFS5 as "EN AW-6063-T5 Äquivalent". — [Misumi DE p.2-531](https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf). The two catalogs conflict on the HFS alloy designation, but both say T5.

**Misumi 6 series (slot width 8, 30-mm module)**

| Profile | Mass kg/m | A mm² | Ix ×10⁴ mm⁴ | Iy ×10⁴ mm⁴ | Source |
|---|---|---|---|---|---|
| HFS6-3030 | 0.9 | 333 | 2.83 | 2.83 | [Misumi p.2-571](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf) |
| HFS6-3060 | 1.6 | 592 | 5.33 | 20.56 | [Misumi p.2-573](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_573.pdf) |

- HFS6-3030 drawing: central bore **Ø6.8** (M8 tap drill) and 4-Ø4.2 corner holes. Slot callouts are 8 (opening), 12, 16.5, 2 (lip) and 7. HFS6 alloy is A6N01SS-T5; NEFS6 is A6063S-T5. — [Misumi p.2-571](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf). A search summary of the current Misumi page gives the HFS6-3030 alloy as "A6005CSS-T5". — [Misumi HFS6-3030 (search summary)](https://vn.misumi-ec.com/vona2/detail/110302686450)
- Misumi brackets for the 6 series use CBM6 screws with HNTT6-6 nuts, so the slot-8 bracket fastener is M6. — [Misumi p.2-585](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_585.pdf)

**Misumi 8 series (slot width 10, 40-mm module).** These are larger sections, listed here to show how the series scale.
- HFS8-8080: 4.45 kg/m, A 1649 mm², Ix = Iy = 130.0×10⁴ mm⁴. Corner bores 4-Ø6.8 (M8). The slot-detail callout shows opening 10 with 5.5 and 7 dimensions. Cut tolerance is L ±0.5. — [Misumi HFS8 catalog PDF](https://pt.misumi-ec.com/files/images/products/docs/nutsforaluminiumextrusions.pdf)
- HFSR8-4040 (rounded): 1.53 kg/m, A 564 mm², Ix = Iy = 7.79×10⁴ mm⁴. — same
- Search summary of the Misumi HFSF8-4040 page: 1.63 kg/m, 601 mm², Ix 9.63×10⁴ and Iy 9.94×10⁴ mm⁴. — [Misumi 8 series 40x40 (search summary)](https://th.misumi-ec.com/en/vona2/detail/110302689860/). I could not verify this.

**Item (MB building kit) and Bosch Rexroth: these publish the torsion constant It**

| Profile | Slot | A cm² | Ix = Iy cm⁴ | It cm⁴ | W cm³ | Wt cm³ | Mass kg/m | Source |
|---|---|---|---|---|---|---|---|---|
| item Profile 5 20x20 natural | 5 | 1.8 | 0.72 | 0.07 | 0.72 | – | 0.48 | [item24 (search summary)](https://www.item24.com/en-ae/profil-5-20x20-natur-44804) |
| item Profile 8 40x40 (0.0.026.03) | 8 | 9.16 | 13.96 | 1.88 | 6.98 | – | 2.47 | [item24 Profile 8 40x40](https://www.item24.com/en-gb/directlink/pro/2603) |
| item Profile 8 40x40 light | 8 | 6.46 | 9.0 | 1.36 | – | – | 1.74 | [Aluflex reseller (search summary)](https://www.aluflex.com/product/profile-8-40x40-light/) |
| Bosch Rexroth 40x40L (3842529339) | 10 | 5.6 | 9.1 | 1.3 | 4.5 | 0.74 | 1.5 | [Boxic24 reseller listing Bosch data](https://boxic24.com/english/bosch-rexroth-3842529339.html) |
| RS PRO 40x40 (typical) | 8 | – | 9.18 | – | 4.59 | – | 1.75 | [RS PRO datasheet](https://docs.rs-online.com/3e90/A700000015512630.pdf) |

- Item Profile 8 40x40 lists a "Permissible groove extraction force" of **5000 N**. Item says the light variant is about 30% lighter and the economy variant about 45% lighter. — [item24 Profile 8 40x40](https://www.item24.com/en-gb/directlink/pro/2603)

**Alloy and elastic constants**
- Hydro EN AW-6063 datasheet: modulus of elasticity **69 GPa**, modulus of rigidity **26 GPa**, density 2.70 g/cm³, expansion 23.5×10⁻⁶ /K. — [Hydro EN AW-6063](https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6063.pdf)
- EN 755-2 minimum properties as listed by Hydro, given as Rp0.2 / Rm in MPa:
  - T5, t ≤ 10 mm: 130 / 175
  - T6, t ≤ 10 mm: 170 / 215
  - T66, t ≤ 10 mm: 200 / 245
  — [Hydro EN AW-6063](https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6063.pdf)
- EN 12020-2 is the standard for tolerances on dimensions and form of 6060/6063 precision profiles. — [BSI EN 12020-2](https://knowledge.bsigroup.com/products/bs-en-12020-2-aluminium-and-aluminium-alloys-extruded-precision-profiles-in-alloys-en-aw-6060-and-en-aw-6063-part-2-tolerances-on-dimensions-and-form) (the standard is paywalled; see Gaps)

### Inferences
- Section moduli computed as W = I/(h/2) from the Misumi values above:

  | Profile | W (each axis) mm³ |
  |---|---|
  | HFS5-2020 | 742 |
  | HFS5-2040 | 1358 weak / 2565 strong |
  | HFS5-2060 | 1970 / 5327 |
  | HFS5-2080 | 2560 / 9000 |
  | HFS5-4040 | 4445 |
  | HFS6-3030 | 1887 |
  | HFS6-3060 | 3553 / 6853 |

  Item's published W (0.72 cm³ for 20x20, 6.98 cm³ for 40x40) matches I/(h/2), so the formula is the right one for catalog parts.
- Torsion is weak. Item's 20x20 has It = 700 mm⁴ against Ix = 7200 mm⁴ (J/I ≈ 0.1). A solid 20-mm square has J ≈ 0.141·a⁴ ≈ 22,600 mm⁴, so the open-slot profile has about 3% of a solid bar's torsional stiffness. For 40x40 profiles J/I is about 0.13 to 0.14. A torsion check should use the item/Bosch It values, falling back to about 0.1·Ix as a "typical" estimate when only Misumi data exists.
- "Slot 8, 40 series" is not universal. Item Profile 8 and 80/20 metric 40-series use slot 8. Misumi HFS8 and Bosch 40x40 use slot 10. A catalog part should carry `slot_width` explicitly, not infer it from the outer size.
- Worked check: a simply supported HFS5-2040 on the strong axis, L = 600 mm, F = 500 N at mid-span. δ = F·L³/(48·E·I) = 500·600³/(48·69000·51300) ≈ 0.64 mm. On the weak axis (I = 13,580 mm⁴) it is ≈ 2.4 mm. This shows why 2040s are mounted "tall" against the load.
- The central bore is the tap drill for end-tapping: Ø4.2 for M5 in 20-series, Ø6.8 for M8 in 30/40-series with that bore.

### Gaps
- **80/20 Inc. metric data** (20-2020, 40-4040, 40-4080) and the 80/20 straightness/twist spec: 8020.net returned 403, and no mirror carrying the full table was found.
- **4080 with slot 8** (item Profile 8 80x40, 80/20 40-4080): no verified A/I/It. One search summary gave figures I judged inconsistent, so I omitted them.
- **Straightness and twist tolerance.** A search summary claimed EN 12020-2 allows 3 mm straightness over a 6 m bar and 2 mm twist for widths ≤ 75 mm. I could not see the standard or a manufacturer page stating this, so treat it as unverified. Misumi's catalog gives only the cut-length tolerance (±0.5).
- The torsion constant for Misumi profiles is not published. Bosch 20x20 It was not retrieved.

## 2. T-nuts, fasteners, brackets and joint behaviour

### Takeaway
Misumi publishes an "allowable load" for each bracket, defined as holding position without breaking or sliding. For the 20-series these run from 686 N to 2156 N depending on screw count. Slot-8 (6 series) brackets run from 980 N to 2940 N, and slot-10 (8 series) M8 brackets from 2058 N to 3920 N. Nobody publishes joint rotational stiffness, so aicad should treat bracketed joints as near-pinned for racking. Diagonal braces, gussets or plates should carry the stiffness.

### Cited Findings
- **Nut types (Misumi).** "Pre-Assembly Insertion" nuts slide in from the profile ends; their large width means "less plays in the slots". "Post-Assembly" nuts drop in from the slot face after assembly. Spring and ball variants hold position, and spring nuts do "not fall even if the extrusion is placed vertically". — [Misumi nuts overview p.2-557](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_557.pdf)
- **Slot-6 nut sizes (Misumi 5 series).** Pre-assembly nut HNTT5 comes in M3, M4 and M5; the body is about 10 × 10 with a 5.8 mm callout. Post-assembly stopper nut HNTA5 has L1 = 15 and is about 8.3 wide. — [Misumi p.2-557](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_557.pdf)
- **Slot-10 M8 nuts (Misumi 8 series).** Reference tightening torque is **23.5 N·m** for M8 (HNTT8, HNTA8, HNTF8). — [Misumi HFS8 catalog PDF](https://pt.misumi-ec.com/files/images/products/docs/nutsforaluminiumextrusions.pdf)
- **Groove pull-out.** Item Profile 8 40x40 has a permissible groove extraction force of 5000 N. — [item24](https://www.item24.com/en-gb/directlink/pro/2603)
- **How Misumi defines "allowable load".** It is computed "with one beam extrusion between two vertical extrusions supported by a bracket under each side of the beam". It is "the load applied when all mounting holes of the brackets are fixed with screws and the brackets can hold the position without break or sliding." — [Misumi brackets overview p.2-535](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_535.pdf)
- **Misumi 5-series (slot 6) bracket allowable loads per bracket:**
  - Die-cast L brackets (HBLFSL5, HBLFSN5, HBLFSNK5, HBLFSR5, HBLFSNT5) with 2× CBM5-10 and 2× HNTT5-5: **1176 N**
  - Double-width die-cast HBLFSSW5 with 4 screws: **1470 N**
  - Extruded brackets HBLTH5, HBLUS5, HBKTS5, HBKUS5 with 2× M5: **833 N**
  - Extruded HBLTSW5 with 4× M5: **1176 N**
  — [Misumi p.2-537](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_537.pdf); [Misumi p.2-539](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_539.pdf)
- Across all 5-series bracket pages, the allowable loads by screw count are:
  - 2 screws: 686, 833 or 1176 N
  - 3 screws: 1004 N
  - 4 screws: 1176 or 1470 N
  - 6 screws: 1960 N
  - 8 screws: 2156 N
  — [Misumi p.2-537 to 2-549](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_541.pdf)
- **Misumi 6-series (slot 8, M6) brackets:**
  - Die-cast HBLFSL6, HBLFSNK6, HBLFSR6, HBLFSH6 with 2× CBM6-12 and 2× HNTT6-6: **1176 N**
  - 4-screw versions: 1764 or 1960 N
  - 6 screws: 2744 N
  - 8-screw HBLFSDD6: 2940 N
  - Light HBLSP6 with 2 screws: 980 N
  — [Misumi p.2-585](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_585.pdf) and following pages
- **Misumi 8-series (slot 10, M8) brackets:**
  - 2× CBM8-20 with 2× HNTT8-8: **2058 N**
  - 3 screws: 2572 N
  - 4 screws: 3087 N
  - Ultra-thick HBLFUD8 with 4× CBM8-25: **3920 N**
  - Recommended joint-plate tightening torque: 15 N·m ("overtightening may cause deformation of joint plates")
  — [Misumi HFS8 catalog PDF](https://pt.misumi-ec.com/files/images/products/docs/nutsforaluminiumextrusions.pdf)
- **End-connector joints.** These "attach two profiles at their faces", with a central bolt into the profile end plus screws reachable through the slots. "Extended length connectors with two bolts improve joint stiffness and reduce prying action", and a single die-cast bracket is weak against rotational loads, so use several. — [JLCMC blog (vendor, typical)](https://jlcmc.com/blog/two-series-inside-corner-connector-aluminium-framing); [GAP Engineering (search summary)](https://www.gapengineering.com.au/?p=15202)

### Inferences
- Bracket allowable load scales with screw count, and the slot/screw size sets the base value: about 590 N per M5 screw in die-cast brackets and about 1030 N per M8 screw. A `joint_ok()` check can compare joint load against Misumi allowable ÷ safety factor. This is a strength/slip check only.
- Stiffness check: there is no published rotational stiffness for bracket, end-tap or anchor joints. For a machine frame, model bracket corners as hinges, a conservative assumption. Require triangulation for racking: diagonal braces, gusset plates screwed into two slots, or a plate across the corner. End-tapped joints (M5 into Ø4.2 or M8 into Ø6.8 bores) give face contact and are typically stiffer than a single L-bracket, but they depend on bolt preload. I found no number to quantify this.

### Gaps
- No manufacturer (Misumi, item, Bosch, 80/20) publishes joint rotational stiffness, or the percentage stiffness lost against a welded or monolithic frame. Searches for academic tests of T-slot joint stiffness found only general bolted-joint literature.
- I found no published per-nut slip (slide) load for slot-6 T-nuts. A search summary quoted "56.8 N·m" as the HNTP5 (M3–M5) tightening torque; that is implausible for M5 and I discarded it.
- 80/20 fastener pull-out and slide ratings exist in 80/20's catalog but could not be fetched.
- Corner-bracket dimensions and hole positions are in the Misumi PDFs as drawings, for example the 5-series L-bracket at 20 × 20 with Ø5.2–5.3 holes for M5. I did not tabulate them systematically.

## 3. V-slot (OpenBuilds-style) versus T-slot

### Takeaway
V-slot 20x20 uses the same 20-mm module and 6-mm slot as T-slot. Its slot has a V-groove profile so polymer V-wheels can run directly on the extrusion. It is slightly lighter and less stiff than Misumi HFS5-2020: A 169 mm² and I 0.689×10⁴ mm⁴, against 183 mm² and 0.742×10⁴ mm⁴.

### Cited Findings
- V-slot 20x20 with 4 slots: second moment 0.689×10⁴ mm⁴ about both axes, cross-section 169 mm², EN AW-6063-T5. Two-slot variants are 198 mm² with 0.810×10⁴ mm⁴ (or 0.924 / 0.711), and the 3-slot variant is 185 mm² with 0.803 / 0.705. — [Systeal V-slot 20x20 (search summary)](https://www.systeal.com/en/profiles-20-series/1221-v-slot-aluminium-profile-20x20-6mm-slot.html)
- V-slot 20x20 resellers list 6063-T5, a 6-mm slot and about 0.5 kg/m. — [3DPrintingUSA (search summary)](https://3dprintingusa.com/products/2020-v-slot-extrusion-20mm-x-20mm-x-2-5m)

### Inferences
- For aicad, V-slot can be the same catalog family as 20-series T-slot with its own A and I. It takes M5 drop-in or slide-in T-nuts.
- V-slot is mainly chosen for wheel-guided axes. A router moving table with MGN12 rails mounts the rails on the extrusion face, so the V-groove brings nothing there.

### Gaps
- openbuilds.com did not resolve (DNS failure), so I could not take V-groove geometry (angle, opening) or official Ix/Iy from OpenBuilds drawings.

## 4. NEMA 23 steppers: mounting geometry, models, torque-speed

### Takeaway
The NEMA 23 interface is:
- 56.4 mm square flange
- Ø38.10 mm pilot × 1.6 mm high
- 4 × Ø5.0 holes on a 66.67-mm bolt circle (47.14 mm square)
- Ø6.35 or Ø8 shaft about 21 mm long

Common 2.8-A motors are 1.26 N·m at 56 mm, 1.9–2.0 N·m at 76 mm and 2.26 N·m (Oriental) at 76 mm, with inductance 2.5–4.4 mH and rotor inertia about 260–500 g·cm². Pull-out torque collapses fast with speed at 24 V. A 76-mm 3-A motor keeps only about 74 N·cm at 300 rpm and about 29 N·cm at 600 rpm at 24 V. At 45 V it holds about 106 N·cm and 53 N·cm. Voltage matters more than motor length above roughly 300 rpm.

### Cited Findings

**Flange interface (Novanta IMS drawing)**
- Square flange: □2.22 in (56.39 mm)
- Pilot: Ø1.50 ±0.002 in (**Ø38.10 ±0.05 mm**), 0.063 in (**1.60 mm**) high
- Holes: 4 × **Ø5.0 ±0.25 mm** equally spaced on a **66.67 mm** bolt circle (□47.1)
- Shaft: Ø6.35 +0/−0.013 mm, **20.6 ±0.5 mm** long
- Flat: 5.8 ±0.1 mm across the flat, 15.0 mm long
— [Novanta IMS NEMA23 motors](https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf)

The generic NEMA 23 table gives pilot 1.500 in, bolt circle 2.625 in, hole 0.195 in (4.95 mm) and bolt square 1.854 in (47.14 mm). — [Hallikainen NEMA sizes (search summary)](https://pic.hallikainen.org/techref/io/stepper/nemasizes.htm)

**Motor data**

| Model | Length mm | Holding torque N·m | I A | R Ω | L mH | Rotor inertia g·cm² | Shaft | Source |
|---|---|---|---|---|---|---|---|---|
| StepperOnline 23HS22-2804S | 56 | 1.26 (current omc title says 1.2) | 2.8 | 0.9 | 2.5 | not found | Ø6.35 × 21, 0.7 kg | [OzRobotics reseller](https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/); [omc title (search)](https://www.omc-stepperonline.com/nema-23-bipolar-1-8deg-1-26nm-178-4oz-in-2-8a-2-5v-57x57x56mm-4-wires-23hs22-2804s) |
| StepperOnline 23HS30-2804S (S series) | 76.5 | 2.0 (title still says 1.9) | 2.8 | 1.17 ±10% | 4.36 ±20% | 500 ±10 (search summary of full datasheet) | Ø6.35 × 21, D-cut 15, 1.2 kg gross | [StepperOnline UK](https://www.stepperonline.co.uk/nema-23-bipolar-1-8deg-1-9nm-269-06oz-in-2-8a-57x57x76mm-4-wires-23hs30-2804s.html); [omc full datasheet (search summary)](https://files.omc-stepperonline.com/23HS30-2804S_Full_Datasheet.pdf) |
| Oriental PKP266D28A2 | 54 (2.13 in) | 1.40 (198 oz-in) | 2.8 | – | – | 271 (1.48 oz-in²) | Ø8 | [Proax listing (search summary)](https://proax.ca/en/product/2232467/oripkp266d28a2) |
| Oriental PKP268D28AA | 76 (2.99 in) | 2.26 (320 oz-in) | 2.8 | 1.23 | 4.4 | 494 (2.70 oz-in²) | round shaft with flat | [Proax PKP268D28AA](https://proax.ca/en/product/2232589/oripkp268d28aa) |
| Oriental PKP268D28M-L (with brake) | 112.5 (4.43 in) | 2.26 | 2.8 | 1.23 | 4.4 | 640 (3.5 oz-in², includes brake) | Ø8 | [Oriental datasheet PDF](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/38/PKP268D28M_2D00_L_2D00_StepperMotor.pdf) |
| Leadshine 57CM22C | 74 | 2.2 | 5.0 | 0.38 | 1.6 | 480 | Ø8, 1.1 kg, centre Ø38.1 | [Leadshine 57CM22C](https://www.leadshine.com/product-detail/57CM22C.html) |
| Nanotec SCA5618L2804-A | 76.5 | 2.3 | 2.8 | 1.3 | 5.3 | 480 | – | [Nanotec](https://nanotec.com/eu/en/products/2771-sca5618l2804-a) |
| Novanta M-2218-3.0 | 45 | 0.64 | 3.0 | 0.65 | 1.5 | 180 | Ø6.35, 480 g | [Novanta IMS](https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf) |
| Novanta M-2222-3.0 | 54 | 1.02 | 3.0 | 0.85 | 2.6 | 260 | 600 g | same |
| Novanta M-2231-3.0 | 76 | 1.69 | 3.0 | 0.95 | 3.36 | 460 | 1000 g | same |
| Novanta M-2231-6.0 | 79 | 1.81 | 6.0 | 0.23 | 1.04 | 480 | 1000 g | same |

- Oriental PKP268 mechanical limits: shaft runout 0.05 mm TIR; concentricity and perpendicularity 0.075 mm TIR; radial play 0.025 mm; axial play 0.075 mm. Permissible overhung load is 11 / 13.5 / 17.7 / 24 lb at 0 / 0.2 / 0.39 / 0.59 in from the shaft end. Permissible thrust load is no greater than the motor mass. Winding temperature rise is ≤ 80 °C. — [Oriental datasheet PDF](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/38/PKP268D28M_2D00_L_2D00_StepperMotor.pdf)
- Leadshine has no "57HS22" model on its current site; its NEMA 23 standard steppers are the "CM" series, for example 57CM22C. — [Leadshine 57CM22C](https://www.leadshine.com/product-detail/57CM22C.html)

**Pull-out torque read from the Novanta IMS speed-torque curves.** I read these by eye from the PDF graphs at 1000 full steps/s = 300 rpm, so expect about ±10%. The drive conditions are not stated on the sheet.

| Motor (holding torque) | Supply | 300 rpm | 600 rpm | 1200 rpm |
|---|---|---|---|---|
| M-2222-3.0 (1.02 N·m, 2.6 mH) | 24 V | ≈ 68 N·cm | ≈ 28 N·cm | ≈ 8 N·cm |
| | 45 V | ≈ 76 | ≈ 57 | ≈ 18 |
| | 75 V | ≈ 84 | ≈ 77 | ≈ 50 |
| M-2231-3.0 (1.69 N·m, 3.36 mH) | 24 V | ≈ 74 | ≈ 29 | ≈ 18 |
| | 45 V | ≈ 106 | ≈ 53 | ≈ 36 |
| | 75 V | ≈ 135 | ≈ 106 | ≈ 54 |

— [Novanta IMS NEMA23 motors, p.3](https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf)

**Supply-voltage rules (Gecko)**
- Rule of thumb: "32 * (√mH inductance) = Power Supply Voltage". — [Geckodrive G203V manual](https://logosfoundation.org/instrum_gwr/bug/datasheets/G203V_Motor_Drive.pdf)
- "Doubling the power supply voltage doubles the corner speed." Power output is proportional to "the power supply voltage divided by the square root of the motor inductance". Above the corner speed, torque falls roughly as 1/speed. — [Gecko "Step motor basics"](https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf)

### Inferences
- **Corner-speed estimate** (my derivation, not from a source). Current must reverse through ±I in time 2·L·I/V per full step, with 200 full steps per revolution:

  n_c [rpm] ≈ 60·V / (400·L·I) = 0.15·V / (L[H]·I[A])

  | Motor | 24 V | 48 V |
  |---|---|---|
  | 23HS22-2804S (2.5 mH, 2.8 A) | ≈ 510 rpm | ≈ 1030 rpm |
  | 23HS30-2804S / PKP268 (≈4.4 mH, 2.8 A) | ≈ 295 rpm | ≈ 590 rpm |

  For M-2231-3.0 at 24 V the formula gives 357 rpm, but the measured curve has already fallen to ≈ 44% of holding torque at 300 rpm. Treat n_c as an upper bound on the flat-torque region and derate.
- Gecko maximum supply: 23HS22 ≈ 51 V; 23HS30 and PKP268 ≈ 67 V; 57CM22C ≈ 40 V. A 48-V supply suits all of them.
- **Torque check for a ballscrew axis.** This is my inference; the ballscrew data itself belongs to another note. Axial force F = 2π·T·η/lead. For SFU1204 (lead 4 mm), η ≈ 0.9 and T = 0.5 N·m (a 76-mm motor at 45 V near 300 rpm): F ≈ 700 N, at a feed of 300 rpm × 4 mm = 1.2 m/min. At 1200 rpm (4.8 m/min) T drops to about 0.36 N·m at 45 V. A `motor_ok()` check should take V, L, I and the target rpm and look up derated torque, not use holding torque.
- **Inertia matching.** Rotor inertia is 260–500 g·cm². A 12-mm × 400-mm steel screw has J = (π/32)·ρ·L·d⁴ = (π/32)·7850·0.4·0.012⁴ ≈ 6.4×10⁻⁶ kg·m² ≈ 64 g·cm². That is small against the rotor. The table mass reflected through the lead, m·(lead/2π)², is also small: a 10-kg table on a 4-mm lead gives ≈ 41 g·cm². With 4-mm-lead screws the load-to-rotor inertia ratio stays well under 1, so acceleration is torque-limited, not inertia-limited.
- **Shaft.** StepperOnline and Novanta default to Ø6.35 (1/4 in); Oriental PKP and Leadshine CM use Ø8. Coupler bores must follow the chosen model.

### Gaps
- Rotor inertia for 23HS22-2804S could not be confirmed; omc-stepperonline.com blocked automated access. The 500 g·cm² for 23HS30-2804S comes from a search summary of the datasheet PDF. A typical 54–56 mm double-stack is 260 g·cm² (Novanta M-2222).
- StepperOnline's and Oriental's own torque curves are image-only behind blocked pages. The table above uses Novanta IMS curves as the representative source, so there are no 24/48-V numbers specific to 23HS22 or 23HS30.
- The 100-mm-class NEMA 23 (for example 23HS45-4204S, about 3 N·m) is not sourced.
- Oriental PKP264 data is not verified. One search summary gave figures that looked like geared-motor values, so I left them out.

## 5. Cable drag chains: sizes, bend radii, length formula, brackets

### Takeaway
igus gives chain length for a fixed end at mid-stroke as **L = S/2 + K**, with K ≈ π·R + 2 links. For the E2 micro series 08 (15 × 10–50 mm inner), K is 120/130/160/195 mm for R = 25/28/38/48. Generic 10x15 R18 chains are 15 × 23 mm outside. A router axis of 600 mm with series 08 R38 needs 300 + 160 = 460 mm of chain, which is 23 links of 20 mm.

### Cited Findings
- **igus formulas.** Fixed end at the centre of travel: "Lk = S/2 + K", where K is the "Add-on for bend radius" from each series table. With the fixed end offset: "Lk = S/2 + ∆M + K". The centre fixed point is "the most economical solution". Camber gives "Longer unsupported lengths". — [igus e-chain calculation](https://www.igus.com/cable-carriers/resources/e-chain-designing-calculation)
- A distributor's restatement of igus gives K = R·π + (2 × T). — [DACPOL (igus distributor, search summary)](https://dacpol.eu/ua/vibir-kabelnogo-lotku-32208)
- **igus E2 micro series 08 (non-openable).** igus recommends series E2C.15 for new designs.
  - Inner height **15 mm**, outer height **19.3 mm**, max cable Ø12 mm
  - Pitch **20 mm/link**, 50 links/m
  - Inner width Bi / outer width Ba: 10/18.2, 13/21.2, 16/24.2, 20/28.2, 30/38.2, 40/48.2, 50/58.2 mm (Ba = Bi + 8.2)
  - Weight 0.21–0.37 kg/m
  - R options 025 (08.10 and 08.20 only), 028, 038, 048

  | R | H | D | K |
  |---|---|---|---|
  | 025 | 69 | 65 | 120 |
  | 028 | 75 | 68 | 130 |
  | 038 | 95 | 78 | 160 |
  | 048 | 115 | 88 | 195 |

  - Required clearance height HF = H + 15 mm (with 0.3 kg/m fill weight)
  — [igus series 08 delivery program](https://static.chipdip.ru/lib/417/DOC038417326.pdf); [igus series 08 (RS datasheet)](https://assets.rs-online.com/v1698849342/Datasheets/1e142527837f70e689e814263aea9519.pdf)
- **Series 08 unsupported length** (my reading of the chart). FLG (straight upper run) ≈ 0.5 m at fill weights up to about 0.72 kg/m, rising to about 0.78 m at zero fill. FLB (with permitted sag) is up to about 1.0 m at zero fill. — [igus series 08](https://static.chipdip.ru/lib/417/DOC038417326.pdf)
- **Series 08 mounting brackets.** One-piece polymer brackets come in moving-end (…1) and fixed-end (…2) versions, with or without tie-wrap strain-relief plates. Hole pattern width B equals Ba (18.2–58.2 mm). Widths 30/40/50 add an inner hole pair at A = 22/32/42 mm. The drawing shows Ø3.2 holes and a 5.8/90° countersink callout, with 2–3° pivot allowance. — [igus series 08](https://static.chipdip.ru/lib/417/DOC038417326.pdf)
- **E2 micro overview** (inner height × inner width, smallest R, pitch):

  | Series | Inner h × w mm | Smallest R mm | Pitch mm |
  |---|---|---|---|
  | 03 | 5 × 5 | R18 | 10 |
  | 04 | 7 × 7 | R28 | 16.7 |
  | 05 | 10 × 6 | R18 | 20 |
  | 06 | 10.5 × 6 | R38 | 20 |
  | 08 | 15 × 10 | R38 | 20 |
  | B09 | 14.3 × 16 | R48 | 20 |

  — [igus E2 micro overview](https://www.igus.co.uk/wpck/1767/overview_E2micro). The listing shows one variant per series; for example series 08 also comes in R25/R28.
- **igus E2 mini B15 (openable from the outer radius).**
  - Inner height 17 mm
  - Bi 15, 25, 38, 50, 63, 80, 100 mm
  - R 38, 48, 75, 100, 110, 125, 145, 180 mm
  - Pitch 30.5 mm (33 links/m)
  — [igus B15](https://www.igus.ca/product/series-B15) (pitch and widths from search summary)
- **Generic 10x15 chain** (typical): inner 10 × 15 (H × W), outer 15 × 23 mm, R18, "Total Bending Height: 51 mm", PA66, rated −30 to 120 °C. — [VXB](https://vxb.com/es/products/10-x-15-mm-inner-height-by-width-drag-chain-cable)
- **Generic 15x20 chain** (typical): inner 15 H × 20 W, "Outer Dimensions: 28x20mm" (probably W × H), PA66, non-openable. — [Grobotronics](https://grobotronics.com/cable-drag-chain-15x20mm-1m.html?sl=en)
- **Generic 10x10 R28** (typical): outer 15 × 18 mm. — [Funduino (search summary)](https://funduinoshop.com/en/3d-printing/mechanics/drag-chains/drag-chain/cable-guide/cable-duct-r28-10x10mm)

### Inferences
- The igus series 08 K values confirm K ≈ π·R + 2·pitch: for R38, π·38 + 40 = 159 against a table value of 160; for R28, 128 against 130.
- A `chain_length()` helper: L = S/2 + π·R + 2·p (or the table K), plus ΔM if the fixed end is not at mid-stroke. Round up to whole links: n = ceil(L/p).
  - Example: S = 600 mm, series 08 R38 gives L = 460 mm, which is 23 links.
- Bend height: H ≈ 2R + outer height. Series 08 R38: 2·38 + 19.3 = 95.3, matching H = 95. For the generic 10x15 R18: 2·18 + 15 = 51, matching the vendor's 51-mm "total bending height". Use H for clearance checks, plus about 15 mm of camber allowance (igus HF).
- The self-supporting stroke limit is about 2·FLG. Series 08 at light fill reaches about 1.0–1.3 m of stroke, which is enough for a desktop router.
- The cable's minimum bend radius sets the floor for R. Motor cables are typically 7.5–10× the cable diameter for continuous flexing, a common rule I have not sourced here. So R38–R48 is safer than R18 for shielded spindle and stepper cables.

### Gaps
- Generic 15x20 and 18x25 chains: no reliable pitch, unsupported length, or 18x25/R38 outer dimensions were found. Vendor pages list only inner and outer sizes.
- The igus E2.1 series data (2.15 and similar) was not retrieved.
- Mounting-bracket screw size is not stated explicitly in text for series 08. Ø3.2 suggests M3; this is inferred from the drawing.

## 6. Feet and anti-vibration mounts for a 30–60 kg machine

### Takeaway
On 4 feet, a 30–60 kg router puts 7.5–15 kg on each. Load-rated options:
- Sorbothane 2.0-in hemispheres at 70 duro (11–17 kg each)
- Newport's Sorbothane M6 foot (8–12 kg per mount)
- M8 rubber bobbin mounts (about 50 kg compression each), which are stiff and better for damping than isolation
- Ganter levelling feet, rated by the ball joint (7.5 kN for M6)

3M Bumpon pages list hardness and size but no load rating.

### Cited Findings
- **Sorbothane isolation hemispheres (PSA).** "Expect a 20 to 30% deflection when statically loaded. Under loading will result in poor isolation." Load range per hemisphere:

  | Diameter × height | 50 duro | 70 duro |
  |---|---|---|
  | 1.5 × 0.75 in | 7–14 lb | 14–30 lb |
  | 1.75 × 0.875 in | 12–19 lb | 15–27 lb |
  | 2.0 × 1.0 in | 17–24 lb | 25–38 lb |
  | 2.25 × 1.125 in | 31–42 lb | 38–52 lb |
  | 2.5 × 1.25 in | 45–60 lb | 60–80 lb |

  The 30-duro values are lower.
  — [Sorbothane hemisphere](https://www.sorbothane.com/sorbothane-products/standard-industrial-products/product/isolation-hemisphere-with-psa/)
- **Newport M-SA2-FT-70** Sorbothane foot: 70 duro, M6 thread, height 25.4 mm, base Ø38.1 mm, **8–12 kg per mount**. A 50-duro version is softer for lighter loads. — [Newport M-SA2-FT-70](https://www.newport.com/p/M-SA2-FT-70)
- **RS PRO cylindrical M8 bobbin mounts** (typical):
  - Male-female, 30 mm dia, natural rubber 55 Shore A: 51.92 kg compression, 15.2 kg shear
  - 30 × 30 mm, 60 Shore A: 54.56 kg compression, 19 kg shear
  - Male-male: 18 kg to 47.2 kg compression, depending on size
  — [RS PRO 1263918 (search summary)](https://uk.rs-online.com/web/p/anti-vibration-mounts/1263918); [RS PRO 1264314 (search summary)](https://uk.rs-online.com/web/p/anti-vibration-mounts/1264314)
- **Ganter GN 343.1 levelling feet.** Static load is "limited by the load capacity of the ball joint (property class 5.8)" and assumes a net vertical load. Side or angular loading reduces capacity considerably. The M6 variant (GN 343.1-25-M6) is rated 7.5 kN. — [toolteam/Ganter (search summary)](https://toolteam.com/en-GB/ganter-leveling-feet-steel-with-internal-thread-343-1-25-m8-kr-t-946873-4045525201309)
- **3M Bumpon SJ5023.** Polyurethane, 72 Shore M hardness, 20.6 mm base, 7.0–7.9 mm high. Product pages describe "high load-bearing capacity" but give no numeric load rating. — [3M SJ5023](https://www.3m.com/3M/en_US/p/dc/v000057377/) (search summary)

### Inferences
- **Per-foot load** = m·g / n_feet; use 1.5× for an off-centre CoG.
  - 30 kg on 4 feet: 7.5 kg each. The Newport M6 foot (8–12 kg) or a 1.5-in 70-duro hemisphere (6.4–13.6 kg) fits.
  - 60 kg on 4 feet: 15 kg each. Use 2.0-in 70-duro (11.3–17.2 kg) or 2.25-in 50-duro (14–19 kg) hemispheres, or 6 Newport feet.
- Sorbothane only isolates inside its load window (20–30% static deflection). An overrated mount, such as a 52-kg M8 bobbin under 15 kg, barely deflects. It damps impact and walking but does little to isolate cutting vibration from the bench.
- For a router, the bigger concern is a stable, level base. A practical design is levelling feet (M8, threaded into the frame's end bores or a bracket) with Sorbothane or rubber pads, checked against both the per-foot load window and the foot thread/ball-joint rating.

### Gaps
- Mason Industries and Misumi anti-vibration levelling-mount tables (load per size and natural frequency) were not retrieved.
- The Ganter M8 static rating was not shown in the snippet.
- 3M does not appear to publish a load rating for Bumpon. I could not open the technical data sheet to confirm.
- Static-deflection or natural-frequency data for the RS PRO bobbin mounts was not available.
