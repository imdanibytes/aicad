# Sizing and checking a belt-driven linear axis and a servo pen lift (hobby scale)

Scope: NEMA 17 steppers, GT2 2 mm pitch belts 6–9 mm wide, 8–12 mm hardened steel rods with LM8UU-class ball bushings, SG90-class hobby servos. Each value carries a label: **[standard]** (manufacturer or engineering reference method), **[maker data]** (a specific product's catalog or datasheet), **[community typical]** (forum or hobby practice), **[derived]** (computed here from the cited formulas; not itself a sourced number).

Sources that were already extracted to text and then read in full: the Oriental Motor Technical Reference (TecRefAll.pdf), the SDP/SI belt tensile data sheet (hosted by MIT CBA), the Gates PowerGrip GT2 Drive Design Manual (5/8/14 mm pitch edition), the THK Linear Bushing Series catalog 388E, and the THK "Friction Coefficient" page (515-1E). The other sources were read through WebFetch summaries or search snippets. Where a claim rests only on a snippet, the note says so.

---

## 1. Required motor torque for a belt axis

### Takeaway
Oriental Motor's method is the standard: T_M = (T_L + T_a) · S_f. For a belt or rack drive, T_L = F·D/(2η) with F = F_A + m·g(sinθ + μcosθ). T_a = (J_0 + J_L)·α, where the linear mass reflects to J_L = m(D/2)². Oriental Motor gives S_f = 1.5–2 for steppers. It also caps the inertia ratio J_L/J_0 at 10 (RK series) or 30 (AlphaStep closed loop). A plotter- or printer-class axis needs only a small fraction of a NEMA 17's holding torque. In practice the binding limits are torque at speed, the inertia ratio and the belt.

### Cited Findings
- **Required torque [standard]:** "Required Torque T_M = (Load Torque T_L + Acceleration Torque T_a) × Safety Factor S_f". The required torque must "fall within the pull-out torque of the speed-torque characteristics." — [Oriental Motor Technical Reference, F-4/F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Safety factor S_f (reference values) [standard]:** AlphaStep (A series, closed loop) 1.5–2; RK series (open-loop stepper) 2. — [Oriental Motor Technical Reference, F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf). A WebFetch summary of Oriental Motor's pulley sizing example also reported S_f = 2. The page itself returned 403 to direct fetch, so this rests on the search snippet: [Oriental Motor sizing example, pulley](https://www.orientalmotor.eu/it/tech/calculation/sizing-motor07)
- **Load torque, wire-belt or rack-and-pinion mechanism [standard]:** T_L = F·πD/(2πηi) = F·D/(2ηi), with F = F_A + m·g(sinθ + μcosθ). Symbols:
  - F_A: external force;
  - m: total moved mass;
  - θ: incline;
  - μ: friction coefficient of the sliding surfaces (Oriental uses 0.05 as its sliding-surface example);
  - D: final pulley diameter;
  - η: efficiency, 0.85–0.95;
  - i: gear ratio.

  Source: [Oriental Motor Technical Reference, F-3](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Inertia of an object in linear motion [standard]:** J = m·(A/2π)², where A is the travel per motor revolution. For a belt pulley A = πD, so J = m(D/2)². Oriental also gives the solid cylinder J_x = (1/8)·m·D², used for the pulley, and the hollow cylinder J_x = (1/8)·m(D_1² + D_2²). — [Oriental Motor Technical Reference, F-3](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Acceleration torque (stepper, accel/decel profile) [standard]:** T_a = (J_0 + J_L) · (π·θ_s/180°) · (f_2 − f_1)/t_1. Symbols:
  - J_0: rotor inertia;
  - θ_s: step angle;
  - f_1: starting pulse speed;
  - f_2: operating pulse speed;
  - t_1: acceleration time.

  This equals (J_0 + J_L)·α with α in rad/s². Oriental suggests t_1 ≈ 25% of the positioning period. — [Oriental Motor Technical Reference, F-4](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Inertia ratio check [standard]:** inertia ratio = J_L/J_0, or J_L/(J_0·i²) with a gearhead. Reference limits: A series 30; RK series "10 Maximum". Above these, Oriental recommends a geared motor. Its stated reason: "Large inertia ratios cause large overshooting and undershooting during starting and stopping … operation may be impossible." — [Oriental Motor Technical Reference, F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Duty cycle [standard]:** "A stepping motor is not intended to be run continuously with rated current. Lower than 50% running duty cycle is recommended." — [Oriental Motor Technical Reference, F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- **Typical NEMA 17 (17HS4401-class) [maker data, vendor listing]:**
  - holding torque 40 N·cm;
  - 1.5 A/phase;
  - rotor inertia 54 g·cm²;
  - 1.8°;
  - 40 mm body.

  Listings disagree on phase inductance: 2.8 mH in some, 3.8–4.2 mH in others. — [HANPOSE 17HS4401S listing (openelab)](https://openelab.io/products/hanpose-nema17-42mm-12v-stepper)
- **Typical speeds and accelerations:**
  - Prusa MK3/MK3S X axis: default max feedrate 200 mm/s (100 mm/s in stealth mode) and default max acceleration 1000 mm/s². [community typical: forum report of firmware defaults; read from a search snippet] — [Prusa forum, machine limits](https://forum.prusa3d.com/forum/prusaslicer/help-with-understanding-machine-limits-settings-in-prusa-slicer)
  - AxiDraw V3: max XY travel speed 15 in/s (38 cm/s); V3/A3 rapid mode 11 in/s (28 cm/s); native resolution 2032 steps/in (80 steps/mm). [maker data, via reseller listing] — [Elektor AxiDraw V3 listing](https://elektor.com/products/axidraw-v3-writing-and-drawing-machine)
  - 80 steps/mm at 1/16 microstepping with a 200-step motor equals 40 mm/rev, which is GT2 on a 20T pulley [derived].

### Inferences
- **[derived] Worked example: plotter or light printer axis.** Inputs:
  - moved mass m = 0.5 kg;
  - acceleration a = 3 m/s²;
  - GT2 20T pulley: pitch diameter 20·2/π = 12.73 mm, r = 6.37 mm;
  - η = 0.9;
  - four sealed bushings at an assumed 0.3 N seal drag each, plus μ = 0.003 rolling friction.

  Results:
  - J_L = m·r² = 203 g·cm²;
  - inertia ratio against a 54 g·cm² rotor = 3.8, inside the RK limit of 10;
  - α = a/r = 471 rad/s²;
  - T_L = (1.2 N + 0.015 N)·r/η = 8.6 mN·m;
  - T_a = m·a·r/η + (J_0 + J_pulley)·α = 10.6 + 2.7 = 13.3 mN·m;
  - required torque with S_f = 2: ≈ 44 mN·m.

  That is about 11% of a 0.40 N·m holding torque. The speed 200 mm/s on 40 mm/rev is 300 rpm.
- **Rotor inertia matters at small pulleys.** With a 20T pulley the rotor term is about 20% of the acceleration torque in the example. On a very light carriage, such as a plotter's pen carriage at 0.1–0.2 kg, the rotor inertia can dominate the reflected load inertia. A tool should therefore always include the J_0·α term and never only m·a·r.
- **The check a tool should run:** T_required(v) · S_f ≤ T_pullout(v) at the peak speed and at the speed where acceleration ends. Check also J_L/J_0 ≤ 10 for an open-loop stepper.

### Gaps
- I could not fetch the MOONS or Applied Motion sizing guides; the MOONS catalog text on hand lacked the spec tables. Their safety-factor wording is unconfirmed here.
- No primary source for AxiDraw acceleration or moved mass. The AxiDraw docs give speed, not acceleration.
- No primary source for Prusa moved masses.
- The 0.3 N per-bushing seal drag is an assumption extrapolated from one THK value (see §3). It is not LM8UU data.

---

## 2. Stepper torque at speed (pull-out from limited data)

### Takeaway
A stepper's torque is roughly flat up to a "corner speed" and then falls roughly as 1/speed, the constant-power region. The corner speed is proportional to supply voltage and inversely proportional to current × inductance. A community formula is n_corner [rpm] ≈ 191·V/(I·L_mH) for a 1.8° motor. When only the holding torque is known, a tool should use a derated plateau below the corner speed and a 1/n roll-off above it, and label both as assumptions.

### Cited Findings
- **Speed-torque shape [maker data / industry note]:** the speed-torque curve has two parts: "constant torque from zero speed until it intersects the motor's natural load line, called the corner speed, beyond which the motor is in the constant power region." Winding current, set by the drive, sets low-speed and holding torque; supply voltage does not affect it. — [Geckodrive, Speed-Torque Curve Basics](https://www.geckodrive.com/?p=4420) (403 on direct fetch; content from the search snippet)
- **Corner speed formula [community typical]:** corner speed ≈ 191·V/(I·L), with V in volts, I in amps (phase), L in mH, result in rpm. "Doubling the power supply voltage doubles the corner speed." — [MYCNCUK forum thread](https://www.mycncuk.com/showthread.php?p=29755) (snippet only; the archive page was in maintenance when fetched)
- **Corner frequency [maker data / industry note]:** "higher input voltages raise the corner frequency." — [Good Robotics Wi-Fi Stepper update, Crowd Supply](https://www.crowdsupply.com/good-robotics/wi-fi-stepper/updates/max-speed-and-torque)
- **Pull-out curve as the check boundary [standard]:** the operating point must stay under the pull-out torque curve with S_f applied. — [Oriental Motor Technical Reference, F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)

### Inferences
- **[derived] Where the 191 comes from.** The drive can just force rated current when the supply voltage equals the inductive reactance: V = I·2πf_e·L. A 200-step hybrid has 50 pole pairs, so f_e = 50·n/60. Then n = 60·V/(2π·50·L·I) = 0.191·V/(L_H·I) = 191·V/(L_mH·I). The community constant is therefore physically grounded, but approximate: it ignores winding resistance and back-EMF.
- **[derived] Example.** A 17HS4401-class motor (1.5 A, 3.8 mH) has a corner speed of ≈ 804 rpm at 24 V and ≈ 402 rpm at 12 V. The 300 rpm axis in §1 sits below the corner at both voltages.
- **Suggested default model when only holding torque is known [derived, label as assumption]:**
  - T_pullout(n) ≈ k·T_hold for n ≤ n_c;
  - T_pullout(n) ≈ k·T_hold·n_c/n above n_c.

  Take k ≈ 0.7 for microstepping and dynamic losses. k is an assumption: I found no primary source for 0.7. If V, I and L are unknown, the tool should assume a conservative corner, e.g. 12 V with a typical 1.5 A / 3–4 mH motor, giving ~400 rpm, and flag "datasheet curve recommended".
- Mid-band resonance can cause stalls below the curve. It cannot be checked from geometry alone; mention it in the report.

### Gaps
- I found no manufacturer-published rule for usable torque as a fraction of holding torque. The k factor above needs a source or must be labelled an assumption.
- The Geckodrive primary page was blocked. Its exact formula (some quotations use 1000·V/(2·L·I·…)) is unverified here.

---

## 3. Linear bearing friction

### Takeaway
Ball bushings have μ ≈ 0.001–0.003 (THK). At hobby loads that rolling friction is negligible, so the drag of the contact seals dominates. THK lists 0.294 N for one sealed 13 mm bushing; no LM8UU seal value was found. Polymer plain bearings (Igus Drylin, iglidur J) run μ ≈ 0.06–0.18 dry on steel, about 20–60× higher. For plain bearings the 2:1 binding rule then becomes the governing geometric check.

### Cited Findings
- **Rolling LM systems [maker data]:** Table 4, "Frictional Resistances (μ) of each type of LM System":
  - Linear bushing (LM, LMK, LMF, SC): μ = 0.001 to 0.003;
  - ball LM guides (SHS, SSR, HSR, RSR…): 0.002–0.003;
  - ball spline: 0.002–0.003.

  Rolling LM systems have "1/20 to 1/40" the frictional resistance of a sliding guide. Friction "increases" "when a moment is given or a preload is applied". It also varies with "the viscosity resistance of the lubricant". — [THK, Friction Coefficient (515-1E)](https://tech.thk.com/en/products/pdf/en_b00_015.pdf)
- **Seal resistance [maker data]:** THK LMF13 (13 mm flanged, sealed) seal resistance 0.294 N. — [IMS Supply THK LMF13 page](https://www.imssupply.com/catalog/thk/lmf13.html) (search snippet)
- **Lower-drag seals [maker data]:** THK offers felt seals (model FLM, e.g. FLM 8 for LM 8) "to lower the seal resistance". — [THK Linear Bushing catalog 388E](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf)
- **LM8UU size and ratings [maker data]:** THK LM 8: bore 8 mm, OD 15 mm, length 24 mm; LM8UU basic dynamic load rating 265 N, static 402 N. — [THK 388E](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf). The Samick LM8UU is 260 N dynamic and 400 N static. — [SLS Bearings, Samick LM8UU](https://shop.slsbearings.com/sg/samick-lm8uu-linear-bushing.html)
- **Shaft hardness [maker data]:** raceway (shaft) hardness must be 58–64 HRC. Below that, load ratings are multiplied by a hardness factor f_H < 1. — [THK 388E](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf)
- **Eccentric load [maker data]:** "Since Linear Bushing is not suitable for application of an eccentric load, we recommend using Guide Ball Bushing or Ball Spline." Moment loads on a single bushing, or two in contact, are converted to an equivalent radial load. — [THK 388E](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf)
- **Shaft tolerance [maker data]:** Misumi recommends hardened shafts with g6 tolerance for its bushings. — [Misumi linear bushing LMF page](https://th.misumi-ec.com/en/vona2/detail/221000091735/) (search snippet)
- **Other ball-bushing ranges [maker data]:** search summaries report Bosch Rexroth ball bushings at μ 0.001–0.004. Snippet only; not verified on a Rexroth page. — [Rexroth compact linear bushing listing](https://www.sp-spareparts.de/en/p/r065822530-bosch-rexroth)
- **Polymer plain bearings [maker data]:** iglidur J (the standard Drylin liner) dynamic μ against steel 0.06–0.18; iglidur X 0.09–0.27; J200 0.11–0.22. pv max (dry) for J is 0.34 MPa·m/s. — [igus Drylin technical information](https://www.igus.eu/linear-technology/wiki/technical-information) (search summary)
- **Plain-bearing friction behind the 2:1 rule [maker data]:** PBC Linear: "Using the generally accepted coefficient of friction of 0.25 for plain bearings, the ratio is 2:1." — [Machine Design / PBC Linear, Understanding the 2:1 ratio](https://www.machinedesign.com/motion-control/linear-bearings-understanding-21-ratio-and-how-overcome-stick-slip-phenomenon) (search snippet)
- **Sliding-surface μ in sizing examples [standard]:** Oriental Motor uses 0.05. — [Oriental Motor Technical Reference, F-3](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)

### Inferences
- **[derived] Friction force model for a check:** F_friction = μ·N_total + n_bushings·F_seal.
  - For 4 × LM8UU carrying 0.5 kg: μ·N ≈ 0.003·4.9 N ≈ 0.015 N. Seals at ~0.2–0.3 N each give 0.8–1.2 N. Seal drag is two orders of magnitude larger.
  - Unsealed (LM8U) or felt-sealed bushings drop most of this.
- **Misalignment** (non-parallel rods) shows up as preload or moment on the bushings, which THK says raises friction. No quantitative model was found for hobby-scale misalignment. A tool can flag rod parallelism outside a tolerance rather than compute added drag.
- **Printed (PLA/PETG) bushings:** no authoritative μ was found. As a placeholder, a tool should use the plain-bearing range: 0.1–0.25, with 0.25 conservative as in PBC's binding rule.

### Gaps
- No primary seal-resistance figure for LM8UU, LM10UU or LM12UU. The THK 388E pages extracted here did not contain them, and Misumi's page returned 403.
- No source on the friction of 3D-printed bushings.
- No quantitative misalignment-to-friction relation.

---

## 4. Belt load limits (GT2 2 mm pitch, 6 and 9 mm)

### Takeaway
SDP/SI and Gates data give a recommended working tension for 2M PowerGrip GT2 of 111 N per 25.4 mm (1 in) width, proportioned directly. That is ≈ 26 N for a 6 mm belt and ≈ 39 N for a 9 mm belt. Rated torque is derated by a teeth-in-mesh factor below 6 teeth engaged: 5 → 0.8, 4 → 0.6, 3 → 0.4, 2 → 0.2. The breaking strength (≈ 1 kN for 6 mm) must not be used for design.

### Cited Findings
- **2M PowerGrip GT2, per 1 in (25.4 mm) width [maker data]:**
  - minimum total ultimate strength 1200 lb (5338 N);
  - recommended working tension 25 lb (111 N);
  - average tensile modulus 18,000 lb/in/in.
  - 2M GT TruMotion: 20 lb (89 N) working tension.
  - For comparison, 3M GT2: 114 lb (507 N).

  Source: [SDP/SI Synchronous Belt Data Summary, Belt Tensile Properties (hosted by MIT CBA)](https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf)
- **Notes on that table [maker data]:**
  - working tensions are "based upon: Near minimum recommended pulley/sprocket diameters; Operating speeds below 300 rpm";
  - "To calculate Recommended Belt Working Tensions, proportion directly from 1" table value";
  - ultimate strength is "based upon total tension (2 Belt Spans)" and "is not appropriate for use in belt drive design";
  - for widths under 1 in, ultimate strength is proportioned and reduced: 1/4–1/2 in, reduce 10%; below 1/4 in, reduce 18%;
  - elongation = (span length × tensile load)/tensile modulus.

  Source: [SDP/SI Belt Tensile Properties](https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf)
- **Teeth-in-mesh correction [standard, Gates]:**
  - "In cases where fewer than six teeth are in full contact, 20% of the horsepower rating must be subtracted for each tooth less than six not in full contact."
  - K_TM: 6 or more teeth 1.00; 5 teeth 0.80; 4 teeth 0.60; 3 teeth 0.40; 2 teeth 0.20.
  - Teeth in mesh = (angle of sprocket contact/360°) × sprocket teeth.
  - Each loaded sprocket should have a wrap angle of at least 60°.

  Source: Gates PowerGrip GT2 Belt Drives Drive Design Manual, Engineering Data §13 "Minimum Belt Wrap and Tooth Engagement", and the Step 5 selection procedure. Extracted from the Gates manual PDF. The copy found in search is mirrored at [PowerGrip Drive Design Manual (mirror)](https://instrumentationdemo.yodify.com/Documentation/Document/g3LBM/PowerGrip-Drive-Design-Manual.pdf); the Gates-hosted URL was not confirmed in this session.
- **Linear-motion drives [standard, Gates]:** in linear motion drives the belt ends are clamped and the belt is "not transmitting a load in the conventional rotational manner". The designer relates "a maximum belt load or pull … to the belt's allowable working tension", and "Reasonably sized sprocket diameters are still required to prevent excessive stress fatigue in the belt." — Gates PowerGrip GT2 Drive Design Manual, Engineering Data §6 (same document as above)
- **Gates calculator [maker data]:** Gates provides a PowerGrip tension calculator. — [Gates PowerGrip tension calculator](https://www.gates.com/us/en/knowledge-center/calculators/powergrip-tension-calculator.html) (URL from search results; not fetched)

### Inferences
- **[derived] Allowable working tension:** T_allow = 111 N × (w/25.4 mm).
  - 6 mm: 26.2 N; 9 mm: 39.3 N.
  - 2M TruMotion variant: 21 N (6 mm) and 32 N (9 mm).
- **[derived] Effective pull.** For an open-ended (clamped) linear belt, the peak effective pull is F_e = m·a + F_friction + F_ext. The motor-side tooth load is F_e = T_motor/r_pitch. The check is F_e ≤ T_allow · K_TM.
  - Example §1: F_e ≈ 1.5 + 1.2 ≈ 2.7 N, about 10% of the 6 mm limit.
  - **Crash case:** a 0.40 N·m NEMA 17 at full holding torque on a 20T pulley (r = 6.37 mm) can pull ≈ 63 N. That exceeds the 6 mm working tension. A tool can usefully report "motor can over-tension belt on a hard stop or crash".
- **[derived] Teeth in mesh on a 20T pulley:** 180° wrap gives 10 teeth (K_TM = 1). The ≥ 6 teeth condition needs wrap ≥ 108° on 20T, or ≥ 135° on 16T. Many printer and plotter drives (e.g. a motor pulley with idlers forming an omega) should be checked by wrap angle.
- **[derived] Belt stretch for stiffness.** For widths under 1 in, the modulus is proportioned and reduced: 6 mm is below 1/4 in, so −18%; 9 mm is 1/4–1/2 in, so −10%.
  - 6 mm: 18,000 lb × 0.236 × 0.82 ≈ 3,490 lb per unit strain ≈ 15.5 kN.
  - 9 mm: 18,000 × 0.354 × 0.90 ≈ 5,740 lb ≈ 25.5 kN.
  - Elongation = L_span·F/EA.
- **[derived] Ultimate strength** (do not design to it): 6 mm ≈ 1.03 kN; 9 mm ≈ 1.70 kN, total over two spans.
- **Open question:** whether the "working tension" should also bound the static pretension. Gates treats installation and working tension separately. Hobby printers often pretension GT2 well above 26 N according to community reports. That is unverified here; see Gaps.

### Gaps
- I did not find a Gates document that covers 2 mm GT2 itself. The Gates manual extracted covers 5/8/14 mm. The 2M figures come from SDP/SI's data sheet, which lists "2M PowerGrip GT2", i.e. Gates-licensed belting.
- No authoritative recommended installation pretension for 6 mm GT2 in printers. Prusa and Voron community values were not researched in this session.
- No 2M-specific minimum pulley tooth count was found in a primary source. The SDP/SI note says ratings assume "near minimum recommended" diameters.

---

## 5. Guide rod deflection

### Takeaway
Use standard beam formulas with E ≈ 200 GPa:
- point load at mid-span: δ = F·L³/(48·E·I) simply supported; F·L³/(192·E·I) fixed both ends;
- self-weight: δ = 5qL⁴/(384EI) simply supported; qL⁴/(384EI) fixed both ends;
- I = πd⁴/64.

Real printed clamps sit between simply supported and fixed. One community measurement falls between the two predictions. No published hobby deflection limit was found. A tool should treat 0.05 mm, or about half a layer height, as a configurable target and label it community/derived.

### Cited Findings
- **Fixed-both-ends formulas [standard]:** point load at a, b from the ends: δ_F = F·a³·b³/(3·L³·E·I). At mid-span (a = b = L/2) this reduces to F·L³/(192·E·I). Uniform load: δ_max = q·L⁴/(384·E·I). — [Engineering ToolBox, beams fixed at both ends](https://www.engineeringtoolbox.com/beams-fixed-both-ends-support-loads-deflection-d_809.html)
- **Simply supported formulas [standard, textbook]:** F·L³/(48EI) for a central point load and 5qL⁴/(384EI) for a uniform load. These are the standard results; the Engineering ToolBox simply-supported page was not fetched in this session.
- **Community measurement [community typical]:** "A 400mm rigidly supported length of 8mm stainless rod deflects 0.07mm with a 482g load hanging from it." — [Makerforums, empirically testing Young's modulus of rods](https://forum.makerforums.info/t/empirically-testing-youngs-modulus-of-stainless-and-carbon-rods/54394) (search snippet)
- **Community estimate [community typical]:** a 500 g X carriage on two 8 mm steel rods gives ~30 µm; 10 mm rods give ~15 µm. Span not stated in the snippet. — [Makerforums, E3D BigBox discussion](https://forum.makerforums.info/t/unbeatable-performance-on-a-budget-can-the-e3d-bigbox-pull-it-off/35462)
- **Rod sizes in RepRap practice [community typical]:** RepRap designs commonly use 8 mm rods. Larger build envelopes move to 10 or 12 mm, or add a third rod. — [RepRap wiki, RUG State College Alpha](https://reprap.org/wiki/RUG/Pennsylvania/State_College/Printers/Alpha) (search snippet)

### Inferences
- **[derived] Precomputed values.** E = 200 GPa, per rod, F = 5 N at mid-span (≈ 0.5 kg on one rod, or 1 kg on two), steel at 7850 kg/m³. Format: point SS / point fixed / self-weight SS / self-weight fixed, in mm.

  | d (mm) | I (mm⁴) | q self (N/mm) | L = 300 | L = 400 | L = 500 |
  |---|---|---|---|---|---|
  | 8 | 201.1 | 0.00387 | 0.070 / 0.017 / 0.010 / 0.002 | 0.166 / 0.041 / 0.032 / 0.006 | 0.324 / 0.081 / 0.078 / 0.016 |
  | 10 | 490.9 | 0.00605 | 0.029 / 0.007 / 0.007 / 0.001 | 0.068 / 0.017 / 0.021 / 0.004 | 0.133 / 0.033 / 0.050 / 0.010 |
  | 12 | 1017.9 | 0.00871 | 0.014 / 0.004 / 0.005 / 0.001 | 0.033 / 0.008 / 0.014 / 0.003 | 0.064 / 0.016 / 0.035 / 0.007 |

- **[derived] Sanity check against the Makerforums measurement** (8 mm, L = 400 mm, F = 4.73 N): simply supported predicts 0.157 mm and fixed-fixed 0.039 mm; the measured value was 0.07 mm. Printed or clamped ends are partially fixed. A conservative check uses the simply supported formula; a "typical" estimate could use the mean of the two bounds.
- **Load case for a check:** the carriage mass (plus pen or hotend), split between the rods as a point load at mid-span. Add self-weight (superpose) for horizontal rods. Rods in a vertical plane, one above the other, still sag under gravity individually. Belt tension along the axis does not bend the rods.
- **Suggested limit [derived, label as assumption]:**
  - plotter: pen-height variation is absorbed by a gravity-loaded pen, so 0.1–0.2 mm is tolerable;
  - printer: target ≤ 0.05 mm, a fraction of a 0.2 mm layer.

  These are not sourced limits.

### Gaps
- I found no RepRap, Prusa or other published acceptance limit for rod deflection (e.g. "0.05 mm"). The 0.05–0.1 mm in the brief remains unsourced.
- Dynamic deflection (rod whip under acceleration) and the bushings' own radial clearance (THK lists clearance in µm per size) were not quantified.

---

## 6. Servo pen lift

### Takeaway
An SG90 is rated at 1.8 kgf·cm stall at 4.8 V, which is 0.177 N·m, or 17.7 N at a 10 mm horn radius. A gravity pen holder needs well under 1 N, so torque is rarely the limit. Evil Mad Scientist caps AxiDraw's pen-plus-holder load at 45 g and warns that extra springs or rubber bands shorten servo life. A check is F_required·r_arm ≤ k·T_stall. k is a usable fraction (0.5 conservative); the hobby sources found for k were weak.

### Cited Findings
- **SG90 [maker data, datasheet]:**
  - stall torque 1.8 kgf·cm;
  - operating speed 0.1 s/60°;
  - operating voltage 4.8 V (~5 V);
  - weight 9 g;
  - ~180° travel;
  - dead band 10 µs.

  Source: [SG90 datasheet (TU Hamburg mirror)](https://tams.informatik.uni-hamburg.de/lehre/2023ss/vorlesung/es/doc/sg90.pdf)
- **AxiDraw load limit [maker data, staff forum post]:** the nominal maximum pen weight is 45 g. "Heavier weights (or especially rubber bands) can dramatically reduce the lifetime of the pen lift motor." Example masses: pen bracket and holder 6.76 g; Pilot Precise V5 pen 9.77 g. A user who added rubber bands reported the servo "seems sluggish now". — [Evil Mad Scientist forum, Servo weight limit?](https://www.evilmadscientist.com/?p=28109)
- **AxiDraw downforce [maker data]:** the only thing applying pen pressure is the weight of the pen and holder. A spring kit is offered for extra downforce. — [Evil Mad Scientist forum, Servo weight limit? (search summary)](https://www.evilmadscientist.com/?p=28110)
- **AxiDraw servo options [maker data]:** Evil Mad Scientist sells a brushless servo upgrade for the pen lift. Pen-lift servo failures are a known support topic. — [EMSL wiki, Brushless Servo](https://wiki.evilmadscientist.com/Brushless_Servo); [EMSL forum, Pen Lift servo failures](https://evilmadscientist.com/?p=27437)
- **Usable fraction of stall [community typical, weak]:** search summaries surfaced unattributed rules: operate at about 2/3 of rated torque; never exceed 80% of stall continuously; choose stall ≥ 1.5× load. These came from servo-vendor blog and forum pages (e.g. [Kpower insight](https://www.kpower.com/insight_driver/7951.html), [Parallax forum](https://forums.parallax.com/discussion/comment/1004647)). I could not tie each number to a specific page, so treat them as unverified.

### Inferences
- **[derived] Force needed:** F_lift = (m_pen + m_holder)·g + F_spring_preload + F_friction,sleeve. Then T_required = F_lift·r_arm (r_arm is the horn or cam lever radius at the contact). Check T_required ≤ k·T_stall at the supply voltage.
  - AxiDraw-class: 45 g × 9.81 = 0.44 N. At r = 10 mm this is 4.4 mN·m, about 2.5% of SG90 stall.
  - Even at k = 0.5, the SG90 can lift ≈ 8.8 N at 10 mm, or ≈ 4.4 N at 20 mm.
- **Unit conversion [derived]:** 1 kgf·cm = 0.0981 N·m.
- **The real failure modes** are servo holding current at the endpoint (heat and wear when spring- or band-loaded), gear wear, and sticking sleeves. Torque is not. A useful check therefore reports two things: the torque margin, and whether a continuous preload is held by the servo. A gravity-down design, where the servo only lifts, is better than a servo pressing down.
- **Sleeve friction:** if the pen slides in a printed sleeve, the drag is μ·N, where N comes from any side load or cocking. Use μ ≈ 0.25 (PBC plain-bearing figure, §3) as a conservative placeholder. Keep the sleeve length ≥ half the distance from the sleeve to the lift point (the 2:1 rule, §7) so the pen cannot bind.
- **Travel:** the lift needed is pen clearance plus paper cockle, a few mm. For a horn lever, travel ≈ r_arm·Δθ (radians): r = 10 mm × 60° (1.05 rad) ≈ 10.5 mm.

### Gaps
- I found no primary source for AxiDraw pen-lift travel in mm (its software sets servo positions as percentages). The 3–10 mm range in the brief is unsourced here.
- No authoritative source (manufacturer) for the "50% of stall" usable-torque rule for hobby servos.
- Cam-lift and rack-lift designs in DIY plotters were not documented with sources.

---

## 7. Racking and the 2:1 binding rule

### Takeaway
For plain or high-friction bearings, keep the drive force, or the load, within 2× the bearing spacing of the fixed rail. This is the PBC/Igus "2:1 rule". It falls out of μ = 0.25: binding occurs when h/L ≥ 1/(2μ). Rolling ball bushings (μ ≈ 0.003) do not bind by this mechanism. A one-side drive on them still applies a yaw moment, which THK says linear bushings handle poorly. Industry guidance accepts a single driven side with a follower only for short spans, under about 1 m. Hobby plotters and printers fall within that.

### Cited Findings
- **The 2:1 rule [maker data]:** "if either the drive force (Fa) or applied load force (Fs) are a greater distance than twice the bearing length (wx), then a binding or chattering of the system can occur". Distance is measured to the fixed-bearing rail. Example: two bearings 10 in apart on the fixed rail → drive and load within 20 in of that rail. Floating bearings compensate for rail misalignment. — [igus, Linear guides: the 2:1 rule](https://www.igus.com/company/linear-guides-the-2-1-rule-ca)
- **Binding-ratio definition [maker data]:** the "Binding Ratio" is the max ratio of moment-arm distance to bearing length that will not bind. It "isn't always 2:1", because it depends on the bearing's friction coefficient. — [PBC Linear white paper](https://pbclinear.com/blogs/blog/white-paper-demystifying-the-2-1-ratio)
- **Friction behind the 2:1 rule [maker data]:** "Using the generally accepted coefficient of friction of 0.25 for plain bearings, the ratio is 2:1." Fixes include a longer carriage, wider bearing spacing, or adding a second bearing. Use only two fixed bearings; the rest float. — [Machine Design / PBC Linear](https://www.machinedesign.com/motion-control/linear-bearings-understanding-21-ratio-and-how-overcome-stick-slip-phenomenon) (search snippet)
- **One-side drive [industry note]:**
  - "the 'driven-follower' arrangement is generally recommended for applications where the distance between X axes is less than one meter";
  - a connecting shaft from one motor suits 1–3 m spans if the shaft is torsionally rigid;
  - otherwise use dual synchronised motors;
  - the rigidity of the connection between the axes is the limiting factor.

  Source: [Linear Motion Tips, What is racking in gantry systems (part 1)](https://www.linearmotiontips.com/what-is-racking-in-gantry-systems-and-how-can-it-be-avoided-part-1/)
- **Mismatched travel on a single motor [industry note]:** with a single motor, driving only one X axis is acceptable for low speed and short spans, but travel errors must match or "racking and binding can be caused". — [Linear Motion Tips (search summary)](https://www.linearmotiontips.com/?p=9251)
- **Eccentric load on linear bushings [maker data]:** THK says linear bushings are "not suitable for application of an eccentric load". — [THK 388E](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf)

### Inferences
- **[derived] Binding derivation.** A carriage has two bearings spaced L along the rail. A force F along the rail acts at a lateral offset h, from a belt clamp on one side or from the other rail's drag. The moment is resisted by a couple of normal forces N = F·h/L at the two bearings, so the friction is 2μN = 2μF·h/L. Motion binds when 2μ·h/L ≥ 1, i.e. h/L ≥ 1/(2μ).
  - μ = 0.25 → 2:1, matching PBC.
  - μ = 0.1 → 5:1.
  - μ = 0.003 (ball bushing) → ~167:1, so binding is not the issue with ball bushings.
- **Check for a one-side-driven gantry (e.g. single Y belt on one side):**
  1. Geometric binding check: h_drive / L_bearing_spacing ≤ 1/(2μ)/S. Use μ for the bearing type and S ≈ 1–2. For plain or printed bushings this is the 2:1 rule.
  2. Moment check: the yaw moment M = F_drive·h becomes an equivalent radial load on the driven-side bushings, which is compared with their rating.
  3. Advisory: span < 1 m for a single-side drive (Linear Motion Tips).

  For ball-bushing printers and plotters, (2) and (3) are the meaningful ones. For printed or Drylin bushings, (1) governs.
- **The follower side's friction** (seals) also acts at offset h = gantry span. Including it in F·h is what makes one-side drives rack under acceleration. With seal drag ~0.3 N per bushing, the moment is small at hobby scale, but the carriage's own inertia m·a acting at its centre of mass also counts.

### Gaps
- No numeric ratio of gantry span to bearing spacing for ball-bushing gantries was found, beyond the friction-derived ratio above and the 1 m advisory.
- No hobby-specific (RepRap/Voron/plotter) racking guidance was researched in this session.

---

## 8. Reporting a check with provenance

### Takeaway
Each check should report:
- the formula used;
- every input with its provenance: model-measured, user-supplied, datasheet, or assumed-typical with a source;
- the safety factor and its source;
- the margin (capacity ÷ demand);
- a pass/fail verdict.

Assumptions should be labelled visibly, so the user knows which number to replace with a datasheet value.

### Cited Findings
- Manufacturer sizing guides present sizing as an explicit chain: load torque, then acceleration torque, then the safety factor, then a comparison against the pull-out curve and the inertia ratio. Each step's inputs are named. — [Oriental Motor Technical Reference, F-2 to F-5](https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf)
- Belt ratings carry stated validity conditions: near-minimum pulley diameters and < 300 rpm. These should travel with the number into a report. — [SDP/SI Belt Tensile Properties](https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf)

### Inferences
- **Suggested record per check [derived]:**
  - check name;
  - formula (symbolic);
  - inputs, each `{value, unit, provenance: measured|declared|datasheet|typical, source_url}`;
  - safety factor `{value, source}`;
  - demand;
  - capacity;
  - margin;
  - verdict (pass, marginal, fail);
  - caveats, for example:
    - "pull-out modelled from holding torque with k = 0.7 (assumption)";
    - "seal drag 0.3 N per bushing (extrapolated from THK LMF13)";
    - "rod ends assumed simply supported (conservative)".
- Units should be shown in the user's terms alongside SI: N·m and N·cm for steppers, kgf·cm for hobby servos, N for belts, mm for deflection.
- Ranges (THK μ 0.001–0.003, η 0.85–0.95, S_f 1.5–2) should be evaluated at the conservative end, and the report should say which end was used.

### Gaps
- No standard (ISO or other) for provenance labelling in design-check reports was researched; the record above is a suggestion.
