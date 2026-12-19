# Rotational stiffness of T-slot extrusion joints and small bolted aluminium plate joints

Scope: measured or validated-FE moment-rotation stiffness for T-slot corner joints (brackets, gussets, end-tap, anchor/hidden fasteners, joining plates) and for small bolted 6061/6082 plate joints, plus defaults aicad's frame solver can use instead of rigid/pinned bounds. This builds on `joints_plates_torsion.md` in this folder, which has the EC3 component formulas, the 5.6 kN·m/rad worked 20-series estimate, the VDI axial result and the Misumi/Bosch capacity data. None of that is repeated here.

Labels used below: **measured** (lab test), **FE** (published finite-element result), **derived** (my calculation from published data; the script is `joint_rotational_stiffness_lframe_fit.py` in this folder), **snippet** (search-result summary only, page not read).

Access notes:
- The "Golewski 2019" paper that returned 403 at yadda.icm.edu.pl is the same paper as Golewski & Sadowski, *Archives of Metallurgy and Materials* 64(1) 2019 ("AMM" in the file name means that journal, not Advances in Mechanical Engineering). It is open access at [journals.pan.pl](https://czasopisma.pan.pl/Content/110170/PDF/AMM-2019-1-48-Sadowski.pdf) and was read in full.
- No paper titled "MATEC EDES 2021" on aluminium profile joints could be identified by search.
- MyCNCUK (stiffness thread 7155) returned HTTP 503 with Retry-After 86400, and there is no Wayback snapshot.
- The MDPI T-stub review (app11-10731) and the Semantic Scholar API returned 403/429.
- OpenAlex search worked well and found the two most useful sources: the Güler & Karagülle L-frame paper and the Macillo thesis.

## 1. Measured or FE rotational stiffness of T-slot extrusion joints

### Takeaway
Still no manufacturer, standard or paper gives a directly measured M-θ stiffness for a T-slot bracket joint. Two published sources do let a number be extracted:
- **Bosch Rexroth 45×45L, single die-cast 45 angle bracket (in-plane):** modal tests back out to about **7–11 kN·m/rad** (derived from measured frequencies). The paper's own solid FE gives about 12–23 kN·m/rad.
- **40×20 profile with a hidden "popular lock" connector:** FE gives **about 3.7 kN·m/rad about the weak axis** and about 77 kN·m/rad about the other.

Scaling the Bosch number down to 20-series puts a single 2020 bracket near **1 kN·m/rad**, several times below the earlier 5.6 kN·m/rad EC3 estimate. On that basis a single-bracket joint sits close to the EC3 "pinned" boundary relative to the members it connects.

### Cited Findings
- **Güler & Karagülle 2016, L-frame LF-45:**
  - Setup: two Bosch Rexroth 45×45L profiles, 450 mm each (A = 5.7 cm², I = 11 cm⁴, J = 1.7 cm⁴, 1.5 kg/m), joined at the corner by one Bosch die-cast 45×45×45 angle connector ("cn45", 56 g plus 47 g of bolts and nuts). Impact-hammer modal test with a MicroStrain G-Link triaxial accelerometer (sensor mass not stated).
  - In-plane bending mode ("bx"): **experiment 45.03 Hz**, solid FE 50.54 Hz, beam FE with an equivalent connector beam 54.51 Hz.
  - Torsion mode ("ty"): experiment 21.01 Hz, solid FE 22.53 Hz.
  - The equivalent connector beam was tuned so that beam FE matched solid FE, which gave cn45 the properties A = 1.23 cm², Ix = 0.87 cm⁴, Iy = 1.15 cm⁴, It = 1.42 cm⁴.
  - The authors note that "the experimental values are smaller than the simulation results".
  - Source: [LAJSS 13 (2016) 1499–1514, Tables 1, 2, 4, 6, 8](https://www.lajss.org/index.php/LAJSS/article/download/2755/1751/9637) (measured + FE).
- **Derived from Güler & Karagülle:** I built an Euler-beam model of LF-45 with a rotational spring at the corner and a fixed base.
  - With a rigid corner it gives 60.7 Hz in-plane and 21.1 Hz torsion. The torsion figure matches the paper's beam-FE value of 21.35 Hz.
  - Fitting the corner spring to each frequency:
    - **Experiment (45.03 Hz): 7.0 kN·m/rad**, rising to **10.8 kN·m/rad** if a 60 g sensor sits at the arm tip.
    - Solid FE: 11.6–22.7 kN·m/rad.
    - Paper's beam FE: 19.5 kN·m/rad. This agrees with the paper's own connector beam, whose E·I/L is 69 GPa × 0.87 cm⁴ / about 32 mm ≈ 19 kN·m/rad, which cross-checks the model.
  - The torsion mode is too insensitive to the out-of-plane spring to identify it. Even k = 10 kN·m/rad only lowers it from 21.1 to 20.2 Hz.
  - Source: script `joint_rotational_stiffness_lframe_fit.py`, using data from [LAJSS 2016](https://www.lajss.org/index.php/LAJSS/article/download/2755/1751/9637) (derived).
- **Golewski & Sadowski 2019, "popular lock" (16×16 hidden connector, tightened by a conical screw):**
  - Setup: 40×20 aluminium profile A-4858 (39.5×19.5 mm, 6060 alloy, E = 69.5 GPa), stubs 80 mm and 100 mm long, Abaqus/Explicit, friction 0.1, no clearances.
  - Bending about the y-axis: elastic ("safe") limit at **28.75 N·m at 0.45°**, which is **3.7 kN·m/rad**.
  - Bending about the x-axis: **25.5 N·m at 0.019°**, which is **about 77 kN·m/rad**.
  - The paper does not define where the rotation is measured, so it may include stub bending.
  - In the tensile test the clearance-free FE was clearly stiffer than the lab: 5.52 kN vs 3.87 kN at 4 mm. The authors trace this to clearances in the lock (body 16.27×16.18 mm in a 16.5×16 mm socket) and add an "imperfection" model to approach the test. One of three lab nodes was assembled correctly, and it reached about 4 kN where the faulty nodes reached about 2 kN.
  - Source: [Arch. Metall. Mater. 64 (2019) 339–346](https://czasopisma.pan.pl/Content/110170/PDF/AMM-2019-1-48-Sadowski.pdf) (FE for rotation; measured only in tension).
- **Macillo 2013 PhD thesis (Naples), bolt-channel component tests.** This is a T-slot channel with a steel plate nut, AW 6005A-T6, M10 and M18 grade 8.8 bolts, 26 tests. These are component stiffnesses, not joint rotations.
  - Slip along the channel (M10 at 40 N·m): k = 31.9 kN/mm up to slip at 4.77 kN (CoV 0.20). M18: 34.5–37.3 kN/mm. A 55% increase in torque raised stiffness by only 8%.
  - Transverse shear: 20.4 kN/mm (M10) and 8.3 kN/mm (M18).
  - Pull-out of the plate nut through the channel lips: 21.1 kN/mm (M10, through a 180 mm threaded bar) and 25.5 kN/mm (M18). Table 4.9 lists the M18 pull-out stiffness as 28.6 kN/mm, an inconsistency inside the thesis.
  - Source: [Macillo, "Special joint systems for aluminium structures", Univ. Naples Federico II, Tables 3.7–3.10](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf) (measured).
- **Macillo 2013, screws in aluminium screw ports.** Axial stiffness, 80 mm port with one screw engaged at each end, so two engagements plus about 70–80 mm of screw shank act in series.
  - Closed "screw-tube" port, AW 6082-T6:
    - M6 8.8 at 10 and 15 mm engagement: 8.6 and 10.0 kN/mm.
    - M6 12.9 at 15 mm: 12.7 kN/mm.
    - 5.5 and 6.3 mm self-tappers: 8.1–11.5 kN/mm.
  - Open "screw-groove" port: 5.1–8.5 kN/mm.
  - Coupled "screw-boss": 3.9 kN/mm per screw.
  - Source: [Macillo 2013, Table 3.4](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf) (measured).
- **Earlier ports and channels:** Hellgren (1996) ran 247 bolt-channel tests (AW 6063-T6, M8, channel walls 1.0/2.0/3.0 mm) and 160 screw-groove tests, aiming at "strength and stiffness". Macillo summarises only the strength conclusions, and the original report was not reached. Menzemer et al. (2008) ran 79 self-tapping pull-out tests in slot extrusions (6063-T5/6061-T6), which became the Aluminum Design Manual formula (strength only). Source: [Macillo 2013 §2.3.2–2.3.3](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf).
- **Maker data stays qualitative or capacity-only:**
  - item's connection guide rates Automatic and Universal fastening sets "++" for torsional and bending moment and the Standard (end-tap) set "+". It gives no numbers. Source: [item "Fastening technology – Technical Data"](https://catalog.item24.de/images/medienelemente/DOK/DATA/DOK_DATA_weg-zur-richtigen-Verbindung__SEN__AIN__V3.pdf).
  - Vention (M8 at 10–13 N·m, single-sided joints) rates its gusset at 2,100 N friction and 112–127 N·m moment, and its assembly plate at 6,300 N and 725 N·m (torsion 85–100 N·m). Each M8 holds 2,100 N in friction. These are capacities, not stiffness. Source: [Vention design guide](https://docs.vention.com/docs/designing-with-t-slot-aluminum-extrusions).
  - Vention's 500 mm, 1,500 N cantilever test (5.58–8.28 mm across five 45×45 profiles) does not say how the root was held, so no joint stiffness can be extracted. Source: [Vention blog](https://vention.com/blogs/automation-hardware/guide-to-assess-aluminum-extrusions-strength-rigidity-1105).
- **Builder evidence remains anecdotal.** A RouterCNC MK3 collet measured 0.04 mm at 50 N (1.25 N/µm), with a builder working back from the tool along Y/Z to locate the loss. Source: [MyCNCUK thread 7155](https://www.mycncuk.com/threads/7155-stiffness-measurements-cnc-mk3) (snippet; page 503). No RatRig, Voron, Openbuilds or LowRider joint-level test was found. Searches returned only qualitative statements such as "blind joints plus corner brackets are very stiff".

### Inferences
- **The Bosch 45 single-bracket value of 7–11 kN·m/rad is the only test-anchored T-slot joint stiffness found.**
  - It was obtained at small vibration amplitude about the preload, so it averages opening and closing of the joint and leaves out slip.
  - Static stiffness for the "opening" direction is probably lower.
  - Base-clamp compliance in the test, if any, was lumped into the joint, which also biases it low.
  - Against the member (E·I/L = 69 GPa × 11 cm⁴ / 450 mm = 16.9 kN·m/rad), S·L/(E·I) is about 0.4–0.65. EC3 calls that nominally pinned or barely semi-rigid.
  - The frequency drop is real: 60.7 Hz with a rigid corner against 45 Hz measured.
- **Idealised models overestimate joint stiffness throughout:**
  - Güler & Karagülle's solid FE vs test: 12% in frequency, which is 26% in stiffness.
  - Golewski's clearance-free model: about 43% in tension at 4 mm.
  - Macillo's perfect bolt-channel FE: +10–15%.
  - A "perfect-contact" model should therefore be discounted by at least 1.3–1.6×.
- **Scaling to other series (derived).** A geometrically similar joint has S ∝ E·z²·k with k ∝ length, so S ∝ size³. From the Bosch 45 value:
  - 40-series: about 0.70× → 5–8 kN·m/rad.
  - 30-series: about 0.30× → 2–3 kN·m/rad.
  - 20-series: about 0.09× → **0.6–1.0 kN·m/rad**.
  - The scaling is crude. 20-series brackets are relatively thicker, and M5 vs M8 screws are not geometrically similar. It does show that the 5.6 kN·m/rad EC3 estimate for a 2020 bracket is probably several times too stiff.
- **Probable reason for the EC3 overestimate.** EC3's k = 0.9·l_eff·t³/m³ assumes a T-stub flange that is restrained by prying at the bolt line. A T-slot lip loaded by a T-nut is closer to a cantilever, k = 3EI/m³ = 0.25·E·l·t³/m³. That is 3.6× softer for the same dimensions.
- **Consequence for the router.** If a 2020 single-bracket corner (about 1 kN·m/rad) carries the 12.5 N·m tool moment directly, the joint alone rotates about 12 mrad, or about 3 mm at 250 mm. The 45-series bracket gives about 0.4 mm at 250 mm. The check should flag any single-bracket joint in the tool-moment path.
- **The popular-lock value fits the same pattern.** About 3.7 kN·m/rad for a 40×20 hidden connector about its weak axis, from clearance-free FE, is consistent with the scaled bracket values (4–8 kN·m/rad for 40-series). The real value is likely lower.
- **End-tap (screw into the core bore) is softer in tension than the earlier note assumed.** The screw-in-aluminium-port path measures about 9–13 kN/mm per two-ended specimen, roughly 10–25 kN/mm per engagement (derived). That is about 10 N/µm, not the "≈10² N/µm, effectively rigid" VDI value for a steel-in-steel bolt. Thread engagement in aluminium dominates.

### Gaps
- No static M-θ test of any T-slot bracket, gusset, end-tap, anchor or joining plate at 20/30/40/45 scale, with profile, bracket part number and torque stated.
- The out-of-plane stiffness of a single bracket cannot be identified from the LF-45 data.
- The Bosch cn45 part number, screw torque and base clamping in Güler & Karagülle are not given. The accelerometer mass is not given either, and it moves the fit by about 50%.
- Hellgren (1996) bolt-channel stiffness tables were not reached.

## 2. Small bolted aluminium plate joints (6–12 mm 6061/6082, 4 × M4–M6)

### Takeaway
No measured rotational stiffness was found for a hobby-scale bolted aluminium plate joint: a Z plate on MGN blocks, a gantry side plate on an extrusion end, or face-to-face plates. For aluminium, the EC3/EC9 component method is acknowledged to be a transplant from steel that has not been recalibrated by tests. It is reported to overestimate the initial stiffness of aluminium T-stubs (snippet; magnitude not obtained). The usable physics is this: a preloaded face-to-face joint stays near-rigid until its decompression moment, which at hobby loads is usually far above the cutting moment. The compliance then lives in the plates, which aicad should model as plates, and in the screw-in-aluminium threads.

### Cited Findings
- **Aluminium component method is borrowed, not calibrated.** A 2022 review of aluminium beam-to-column joints states that for aluminium joints "most of their design rules have been taken from EC3 without detailed laboratory tests or numerical simulations". It calls for full-scale tests to obtain real M-φ curves and recalibrate the component method, and it notes that aluminium "exhibit[s] nonlinear behaviour even at low deformations". Source: [Grad. Simp. Zagreb 2022, "A research review on aluminium beam-to-column joints"](https://www.grad.hr/phd-simpozij/2022/proceedings/2022_DRS_ID_04.pdf).
- **EC3 vs aluminium T-stub tests.** De Matteis et al. calibrated FE on 26 aluminium T-stub tests (3 alloys, steel and aluminium bolts) and checked EC9's strength method. A search summary states that EC3's initial rotational stiffness "exhibits much higher results than experimental findings" for aluminium T-stub connections. Source: [DeMatteis EC9 T-stub (JRC)](https://eurocodes.jrc.ec.europa.eu/sites/default/files/2025-08/DeMatteis-Eurocodes-EC9_TStub_website.pdf) (snippet; PDF link returned an HTML stub).
- **EC3 vs steel T-stub tests.** EC3 Part 1-8 overestimates T-stub initial stiffness in steel too, especially for thick flanges. Source: [ScienceDirect, HSS T-stubs](https://www.sciencedirect.com/science/article/abs/pii/S0379711214001246) (snippet).
- **Slocum on joint interfaces:**
  - A bare interface's stiffness "can only be accurately determined by experimental means", but "typically the interface stiffness will be 5 times the bolt system stiffness".
  - Assume the bolt force acts over four to five bolt diameters (the cone of influence).
  - Flanges should be one to two bolt diameters thick so the cones under the bolt heads overlap.
  - Joint stiffness is the contact-pressure-dependent stiffness per unit area (Yoshimura and Dolby & Bell curves) times the bolted area.
  - Source: [Slocum, Precision Machine Design Topic 13 (MIT 2.70)](https://web.mit.edu/2.70/Lecture%20Materials/Documents/Week%2006/PMD%20Topic%2013%20Joint%20design.pdf).
- **Fastener-model accuracy elsewhere.** In a riveted-joint comparison, modelled stiffness averaged 16% above measured, with a maximum of 44%. Source: search summary of fastener-stiffness literature, [Altair/RIV entries](https://starfos.tacr.cz/vysledky-vyzkumu/RIV%2F00010669%3A_____%2F16%3AN0000008) (snippet; not aluminium plates).
- **Screw-in-aluminium axial path.** M6 in 6082-T6, 10–15 mm engagement: 8.6–12.7 kN/mm per two-ended specimen. Source: [Macillo 2013, Table 3.4](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf) (measured).

### Inferences
- **Face-to-face preloaded joints** (Z plate on carriage blocks, spacer plates, a plate on a plate):
  - The joint is effectively rigid in rotation while the moment stays below decompression: M_dec ≈ ΣF_p × (contact section modulus / contact area), about ΣF_p × b/6 for a solid b-wide contact.
  - Example (derived): 4 × M5 at about 5 kN preload each across a 60 mm contact gives M_dec ≈ 20 kN × 10 mm ≈ 200 N·m, about 16× the 12.5 N·m design moment.
  - aicad can treat these as rigid, add a decompression check, and model the plate itself with the plate model.
  - Above M_dec, use the bolt-plus-member tension spring at lever z: S ≈ Σk_bolt·z².
- **Plate bolted to an extrusion end by end-taps** (gantry side plate on a 40×80):
  - With preload holding the joint closed, it is likewise near-rigid. Example (derived): M_dec ≈ 4 × 8 kN × 80/6 mm ≈ 0.4 kN·m.
  - After decompression: S ≈ Σk·z². With k ≈ 10–25 kN/mm per screw (Macillo, derived per engagement) and 2 screws at 60 mm, S ≈ 70–180 kN·m/rad.
  - For a 20-series single central end-tap (M5, F_p ≈ 3–5 kN, 20 mm face), M_dec is only about 10–17 N·m. That is the same order as router moments, after which S ≈ k·(w/2)² ≈ 1–2.5 kN·m/rad (derived).
- **Rules for applying EC3 to aluminium T-slot joints.** Use E = 69–70 GPa. Replace the T-slot lip coefficient 0.9 by the cantilever 0.25. Then expect the result still to be about 1.3–1.6× stiff relative to tests, the pattern seen in every FE/test pair found. A stated error band of roughly −60%/+30% around a discounted EC3 value is the honest claim (inference).

### Gaps
- No dial-indicator or lab measurement of a 6–12 mm aluminium plate on 4 × M4–M6 at hobby scale. That includes plate-on-extrusion-end, Z plate on MGN blocks, and face-to-face.
- No numeric EC3-vs-test stiffness ratio for aluminium T-stubs was obtained; the De Matteis paper and the MDPI review were not read in full.
- No contact-stiffness-per-area data for anodised or milled 6061 at low contact pressure. The Slocum curves are for cast iron and steel.

## 3. How much braces, double brackets and full-face plates add

### Takeaway
No maker or paper publishes a stiffness gain for a diagonal brace, a second bracket or a full-face joining plate on T-slot frames. Makers give only capacities: Vention's assembly plate is rated about 6× the moment of its single gusset. The mechanics are simple enough that aicad can compute the gain from springs it already has. A diagonal brace, or a plate with several T-nuts per leg, raises corner stiffness by about an order of magnitude over a single bracket.

### Cited Findings
- **Vention capacities.** Gusset: 112–127 N·m moment, 2,100 N friction. Assembly plate: 725 N·m, 6,300 N (M8 at 10–13 N·m). Source: [Vention design guide](https://docs.vention.com/docs/designing-with-t-slot-aluminum-extrusions).
- **Güler & Karagülle reinforcement.** Adding 90×90L members and cn90 brackets (TS-1A → TS-1B → TS-1C) raised the measured frequencies:
  - Bending mode bx: 30.74 → 38.91 → 41.46 Hz.
  - Bending mode bz: 39.42 → 41.98 → 46.09 Hz.
  - Torsion mode ty: 56.35 → 61.46 → 64.0 Hz.
  - Beam-FE predictions tracked the trend.
  - These are whole-frame results, not joint-level.
  - Source: [LAJSS 2016 §6.1](https://www.lajss.org/index.php/LAJSS/article/download/2755/1751/9637) (measured).
- **Recommended practice is qualitative.** Use blind joints plus reinforcing corner brackets "on every possible corner", and gusseted brackets for torsional or dynamic loads. Sources: [VzBot frame docs](https://docs.vzbot.org/vz235_mellow/frame); [80/20 blog (snippet)](https://8020.net/blog/8020-t-slot-framing-fasteners-internal-vs-external.html).
- **T-nut slip stiffness.** About 32–37 kN/mm per nut before slip (M10/M18 structural channel). Slip load is 4.8–7 kN with CoV 0.14–0.24. Source: [Macillo 2013, Table 3.8](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf) (measured).

### Inferences
- **Double bracket on opposite faces (in-plane):** about 2× the single value, two springs in parallel. Brackets on two orthogonal faces give the out-of-plane direction what the in-plane direction has (derived).
- **Diagonal brace** attached a distance a from the corner on each member: S_brace = k_b·a²/2, where k_b is the brace's axial path stiffness (end connections in series with the strut).
  - Example (derived): two T-nut connections at about 30 kN/mm each (Macillo) give k_b ≈ 15 kN/mm. At a = 100 mm, S ≈ 75 kN·m/rad, about 10× a 45-series bracket and about 75× a 2020 bracket.
  - Valid until a nut slips, at about μ·F_p per nut.
- **Joining plate or gusset plate with n T-nuts per leg:** S_leg = Σk_s·r_i² about the leg's centroid of bolts, with the two legs in series.
  - Example (derived): 2 nuts per leg at 10 and 30 mm with k_s ≈ 30 kN/mm gives S_leg = 30 kN·m/rad and about 15 kN·m/rad for the joint.
  - Valid up to the slip moment μ·F_p·Σr, which is only about 30 N·m for M5 at F_p ≈ 4 kN and μ ≈ 0.2.
  - k_s for M5/M6 nuts in 20/30-series slots is unmeasured. The M10 value is an upper guess.

### Gaps
- No measured stiffness gain from a second bracket, gusset, joining plate or brace at T-slot scale.
- T-nut slip stiffness and slip load for 20/30-series slot-6/8 nuts at maker torques are not published.

## 4. Recommended defaults for aicad (replacing rigid/pinned bounds)

### Takeaway
Give each joint type a central rotational stiffness and a band, and keep rigid and pinned only as outer sanity bounds. Report a verdict as "fails even at the stiff end", "passes even at the soft end" or "band straddles: needs a stiffer joint or a test". The bands below are wide because only one joint type is test-anchored.

### Cited Findings
- **Bosch 45 single die-cast bracket, in-plane:** 7–11 kN·m/rad (derived from measured frequencies); solid FE 12–23 kN·m/rad. Source: [LAJSS 2016](https://www.lajss.org/index.php/LAJSS/article/download/2755/1751/9637).
- **40×20 hidden "popular lock":** 3.7 kN·m/rad weak axis, 77 kN·m/rad strong axis (clearance-free FE; real joints are softer). Source: [AMM 2019](https://czasopisma.pan.pl/Content/110170/PDF/AMM-2019-1-48-Sadowski.pdf).
- **Component springs (measured):**
  - T-nut slip: 32–37 kN/mm.
  - T-nut pull-out through lips: 21–29 kN/mm.
  - Screw in closed aluminium port: 9–13 kN/mm per two-ended specimen.
  - Source: [Macillo 2013](https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf).
- **EC3 classification boundaries:** S·L/(E·I) ≥ 8 (braced) or 25 (unbraced) is rigid; ≤ 0.5 is pinned. Source: [IDEA StatiCa](https://www.ideastatica.com/support-center/support-center-knowledge-base/joint-classification-en).

### Inferences
Proposed defaults, in kN·m/rad, about the bracket's own plane (in-plane) unless noted. All are derived; "anchor" names the evidence each rests on.

| Joint | Central | Band | Anchor |
|---|---|---|---|
| Single cast/die-cast angle bracket, 45-series (M8) | 8 | 5–20 | LF-45 test fit 7–11; solid FE 12–23 |
| Same, 40-series | 5.5 | 3.5–14 | ×0.70 size³ scaling |
| Same, 30-series | 2.5 | 1.5–6 | ×0.30 |
| Same, 20-series (M5) | 1.0 | 0.4–5.6 | ×0.09 scaling gives 0.6–1.0; 5.6 is the EC3 estimate, kept as the upper bound |
| Single bracket, out-of-plane | 0.25 × in-plane | pinned – 1 × in-plane | No data; Golewski's two axes differ ×21 |
| Two brackets, opposite faces | 2 × single | 1.5–2.5 × single | Parallel springs |
| Hidden anchor / "popular lock" type, 40×20, weak axis | 2 | 1–4 | FE 3.7 discounted ×1.3–1.6 for clearances |
| Same, strong axis | 40 | 15–80 | FE 77, discounted |
| End-tap / central screw, 20-series (M5) | rigid below M_dec ≈ F_p·w/6, then 1.5 | 0.5–5 after decompression | k ≈ 10–25 kN/mm × (w/2)² |
| End-tap, 40/45-series (M8) | rigid below M_dec, then 10 | 3–30 | Same formula |
| Joining / gusset plate, ≥2 T-nuts per leg | Σk_s·r² per leg, legs in series, k_s = 20 kN/mm (band 10–35) | Valid below slip μ·F_p·Σr; pinned-ish above | Macillo slip k |
| Diagonal brace at a from corner | k_b·a²/2 | k_b from end-nut springs in series with the strut | Mechanics |
| Face-to-face preloaded plate (Z plate on blocks, plate on plate, plate on extrusion end with ≥4 screws) | Rigid below M_dec = ΣF_p·(W/A) | Above M_dec, Σk·z² with k ≈ 10–25 kN/mm in aluminium threads | Slocum, Macillo |

- **Units in the frame solver:** pass these as N·m/rad (central × 10³). Torsion of a member about its own axis at a single-bracket joint has no data. Use the out-of-plane value as a placeholder and flag it.
- **Check logic:** if the tool-moment path runs through any single-bracket joint, the check should name it. For a 2020 corner at 1 kN·m/rad, 12.5 N·m gives 12.5 mrad, 3.1 mm at 250 mm. The fix is a brace, plate or second bracket, or a T-slot-free load path.
- **Highest-value missing measurement:** the coupon proposed in `joints_plates_torsion.md`. Two 2020 pieces, one bracket, a 200 mm arm, 1–5 kg and a dial indicator, both loading directions, repeated with a second bracket and with a 4-hole joining plate. A dial indicator reads 10 µm, and at 200 mm on 1 kN·m/rad 1 kg moves the tip about 0.4 mm, so the reading is easily resolved. A 4040 version would check the size³ scaling.

### Gaps
- What remains unknown:
  - Static, direction-dependent (opening vs closing) stiffness of any T-slot joint.
  - Out-of-plane and torsional joint stiffness.
  - T-nut slip stiffness and slip load in 20/30-series slots.
  - Bracket dimensions for each catalogue bracket, needed for a component estimate.
  - Any measured hobby-scale aluminium plate joint.
  - The numeric EC3/EC9-vs-test stiffness ratio for aluminium T-stubs.
  - Whether the size³ scaling holds between 45- and 20-series.
- Sources that were not retrieved: Hellgren 1996, the full De Matteis T-stub papers, the MyCNCUK MK3 thread, and the KTH/Daghini joint-interface work (not retried here).
