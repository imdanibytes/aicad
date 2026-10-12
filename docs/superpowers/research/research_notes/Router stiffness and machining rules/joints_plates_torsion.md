# Joint, plate and open-section torsion stiffness in small machine frames

Scope: formulas and sourced data that let aicad's frame solver (Timoshenko members, joints from screws/contacts/press fits, rigid and pinned bounds) (a) give bolted joints a stiffness, (b) decide when a plate must be a plate, (c) do honest T-slot torsion, (d) give extrusion corner joints a stiffness. Builds on "Router drive parts and tool tip.md" (which already has the item/Bosch It table, the δ = F·h²·L/(4GJ) gantry-twist formula, Misumi bracket allowable loads, G = 26 GPa for 6063) and "Frame strength for printed machines.md" (Shigley frustum mention, Roark plate form, Bredt/Σbt³/3 classification). Those numbers are not repeated here.

"Derived" marks numbers computed for these notes, not taken from a source. The two scripts that produced them are saved beside this file: `joints_plates_torsion_derived.py` (bolt, twist, twin-beam, warping numbers) and `joints_plates_torsion_plate_ritz.py` (Ritz plate solve).

Fetch problems that limit sourcing: the VDI 2230 standard is paywalled. Every public PDF that reproduces its formulas (Politecnico di Torino thesis, HEXAGON SR1 notes, Shigley lecture slides) had them as images, so the formulas below come from the textbook and standard as I know them. Each is flagged "verify against the standard" where no fetched text confirmed it. Several research PDFs (Golewski 2019 on T-slot "bolt channel" joints, MATEC EDES 2021, the KTH/Daghini joint-interface work, SCIA's EC3 help pages) returned 403 to both WebFetch and curl.

## Bolted joint stiffness (VDI 2230, Shigley, EC3 component method, contact)

### Takeaway
The axial stiffness of an M5/M6 bolted joint in aluminium is not the problem. Bolt and clamped members are each about 170–460 N/µm (derived), stiffer than anything else in the tool loop except the rails. What makes a bolted joint soft under a moment is plate or flange bending around the bolt, then gapping, then slip. The tool for that is the Eurocode 3 (EN 1993-1-8) component method: S_j = E·z²/(μ·Σ1/k_i) with k_i for plate bending (0.9·l_eff·t³/m³) and bolt tension (1.6·A_s/L_b). It is calibrated for steel T-stubs, so applying it to aluminium plates and T-slot lips is an extrapolation and must be labelled as one.

### Cited Findings
- VDI 2230 treats the bolt as cylindrical elements in series, δ_i = l_i/(E·A_i), with total bolt resilience δ_S = Σδ_i within the clamp length. Clamped parts are a "substitution" deformation cone defined by the part diameter D_A, the head bearing diameter d_w, the clamp length l_k and the hole diameter d_h. Separate formulas apply for D_A ≥ D_A,Gr (full cone) and d_w < D_A < D_A,Gr (cone plus sleeve). A tapped-thread joint replaces the two cones with one substitution cone of the same resilience — [Politecnico di Torino thesis, "New equation for the resilience of the clamped part"](https://webthesis.biblio.polito.it/9374/1/tesi.pdf) (formula images not machine-readable).
- The same thesis's axisymmetric Abaqus model of tapped-thread joints differs "considerably" from VDI resilience only at low l_k/d_h and D_A/d_w ratios, i.e. thin plates and narrow parts. It fits a new resilience equation for that range — [PoliTo thesis](https://webthesis.biblio.polito.it/9374/1/tesi.pdf).
- VDI 2230-1:2014 replaced the 1986 deformation cylinders with deformation cones. For a stack of plates with different diameters or E, each plate's cone piece uses tan φ = (d_w,max − d_w,min)/(2·l_i), d_w,max = d_w + 2·l_v·tan φ, and δ_P,i = ln[(d_w,min + d_h)(d_w,max − d_h)/((d_w,min − d_h)(d_w,max + d_h))]/(E_P·d_h·π·tan φ). The cone formula is valid only when every plate's outside diameter lies outside the calculated cone. HEXAGON also notes that VDI's own example B1 mixes cone and cylinder bodies for a tapped joint, which gives "sequential errors" — [HEXAGON Info 149 (SR1 deformation cone to VDI 2230-1:2014)](https://hexagon.de/info149/info149e.pdf).
- Researchers have modified VDI's cone angle tan φ by adding a log term in the thickness ratio t1/t2 to capture plates of unequal thickness, for both axial and bending compliance — [J. Solid Mech. Mater. Eng. (J-STAGE)](https://www.jstage.jst.go.jp/article/jmmp/6/5/6_397/_article) (search summary only).
- Shigley's method: the joint is a soft bolt spring in parallel with a stiff member spring. Members are frusta spreading from head and nut to mid-grip with half-apex angle α, typically 30°. Same-material grips use a single closed-form equation with washer face d_w = 1.5d. A finite-element model agrees with the frustum model for a common material, and an exponential curve fit of the FE results (Wileman) is offered as an alternative — [Shigley Ch. 8 slides, ITU](https://web.itu.edu.tr/~halit/Makel/Ch_8_slides_m.pdf) (equations are images).
- The textbook forms (from Shigley 9th ed. §8-5, quoted from knowledge because the slides' equations are images; verify before hard-coding): k_b = A_d·A_t·E/(A_d·l_t + A_t·l_d). For a same-material grip with α = 30° and d_w = 1.5d, k_m = 0.5774·π·E·d / (2·ln[5·(0.5774·l + 0.5d)/(0.5774·l + 2.5d)]). Wileman: k_m = E·d·A·exp(B·d/l), with A = 0.79670, B = 0.63816 for aluminium and A = 0.78715, B = 0.62873 for steel — [Shigley Ch. 8 slides](https://web.itu.edu.tr/~halit/Makel/Ch_8_slides_m.pdf) for the method; constants unverified in fetched text.
- VDI 2230-1:2015 cone constants, quoted from knowledge (no fetched source showed them; verify against the standard). Through-bolt (DSV): tan φ_D = 0.362 + 0.032·ln(β_L/2) + 0.153·ln y. Tapped thread (ESV): tan φ_E = 0.348 + 0.013·ln β_L + 0.193·ln y, with β_L = l_K/d_W and y = D'_A/d_W. Limit diameter D_A,Gr = d_W + w·l_K·tan φ, with w = 1 for DSV and 2 for ESV. For D_A ≥ D_A,Gr: δ_P = 2·ln[((d_W + d_h)(d_W + w·l_K·tan φ − d_h))/((d_W − d_h)(d_W + w·l_K·tan φ + d_h))]/(w·E_P·π·d_h·tan φ). Bolt substitute lengths: head 0.5d for a hex head and 0.4d for a socket head, engaged thread 0.5d, nut 0.4d (DSV), and 0.33d in a tapped part (ESV). The HEXAGON note above confirms the cone-piece form of δ_P.
- EN 1993-1-8 component method: initial rotational stiffness S_j,ini = E·z²/Σ(1/k_i), with z the lever arm and k_i the stiffness coefficient of each basic component — [Dlubal knowledge base 002043](https://www.dlubal.com/en/support-and-learning/support/knowledge-base/002043). At a general load level, S_j = E·z²/(μ·Σ1/k_i) with μ a stiffness ratio — [IDEA StatiCa, bending stiffness of bolted joint of open sections](https://ideastatica.com/cz/podpora/bending-stiffness-of-bolted-joint-of-open-sections).
- EN 1993-1-8 Table 6.11 coefficients: k4 (column flange in bending) = 0.9·l_eff·t_fc³/m³, k5 (end plate in bending) = 0.9·l_eff·t_p³/m³, k10 (bolts in tension) = 1.6·A_s/L_b. Here l_eff is the smallest effective length of the bolt row, m the bolt-to-weld/web distance, and L_b the bolt elongation length. Multiple bolt rows combine into k_eq and z_eq — [search summary of SCIA/Dlubal help pages](https://help.scia.net/19.1/en/por/steelconnectionstb/stiffness_coefficients.htm) (page itself 403). The k values are lengths in mm and are multiplied by E.
- μ = 1 up to M ≤ 2/3·M_j,Rd, and μ = (1.5·M/M_j,Rd)^ψ above it with ψ = 2.7 for bolted end plates. This is from knowledge of EN 1993-1-8 §6.3.1; no fetched page confirmed ψ. IDEA's benchmark loads at 2/3·M_j,Rd — [IDEA StatiCa](https://ideastatica.com/cz/podpora/bending-stiffness-of-bolted-joint-of-open-sections).
- Classification (EN 1993-1-8 §5.2.2): rigid when S_j,ini·L_b/(E·I_b) ≥ k_b, with k_b = 8 for braced frames and 25 otherwise; nominally pinned when ≤ 0.5; semi-rigid in between — [IDEA StatiCa joint classification (EN)](https://www.ideastatica.com/support-center/support-center-knowledge-base/joint-classification-en).
- Scale reference only: an IPE330 beam on an HEB200 column with a 15 mm end plate and M24 8.8 bolts has about 40 MN·m/rad initial and secant stiffness, and CBFEM agrees well with the component method — [IDEA StatiCa](https://ideastatica.com/cz/podpora/bending-stiffness-of-bolted-joint-of-open-sections).
- Contact stiffness of machined joints is a hardening spring in interface pressure that becomes nearly constant above some pressure, while damping peaks at intermediate pressure. Many joints raise a machine's damping but lower its static stiffness — [Shimizu et al., euspen 2013](https://www.euspen.eu/knowledge-base/ICE13445.pdf). Their test joint was clamped at 4.7–6.1 MPa interface pressure (7–9 kN on a bolted cylinder stack) — same source.
- Reshetov is cited as recommending a minimum metallic-joint pressure of 1–2 MPa — [search summary; source among Vestnik MGTU / Russ. Eng. Res. results](https://link.springer.com/article/10.3103/S1068798X08120058) (not opened; attribution uncertain).
- Machine-tool joint models use fractal/Hertz asperity contact to get normal and tangential stiffness from an uneven contact pressure under multiple bolts — [Stiffness and damping model of bolted joints with uneven surface contact pressure, SV-JME](https://www.sv-jme.eu/?p=3287) (search summary; no usable per-area values extracted).

### Inferences
- Derived axial numbers, aluminium members (E 69 GPa) and steel bolt:

  | Joint | k_m Wileman | k_m frustum 30° | k_b (approx.) | C = k_b/(k_b+k_m) |
  |---|---|---|---|---|
  | M5, 10 mm grip | 378 N/µm | 383 N/µm | ~248 N/µm | 0.40 |
  | M5, 16 mm grip | 336 | 315 | ~166 | 0.33 |
  | M6, 12 mm grip | 454 | 460 | ~293 | 0.39 |
  | M6, 20 mm grip | 399 | 373 | ~188 | 0.32 |

  These are 5–10× the HIWIN carriage (63 N/µm) and 100× the cutter (0.6–1.1 N/µm) from the router report. aicad can give a joint's axial spring from VDI/Shigley and then ignore it: series compliance below 1% of the tool's.
- The joint's moment stiffness is what matters. A practical model for aicad: rotational spring S_j = z²/Σ(1/(E_i·k_i)), built from the components in the load path. These are plate or bracket leg bending (0.9·l_eff·t³/m³), T-slot lip bending (same form, t = lip thickness, m = nut-to-web distance), bolt tension (1.6·A_s/L_b) and, if needed, contact. Then classify against E·I/L of the connected member with the EC3 bounds: ≥ 8 (braced) or 25 (unbraced) is rigid, ≤ 0.5 is pinned. That replaces the current "rigid and pinned bounds" with a central estimate plus the two bounds, labelled "EC3 component method, extrapolated to aluminium".
- Worked example (derived, all geometry assumed, not validated): a 20-series bracket with 4 mm legs, m = 8 mm, l_eff = 20 mm, slot lips 1.8 mm at m = 3.5 mm, l_eff = 10 mm, an M5 with L_b ≈ 9 mm, z ≈ 15 mm, and both legs in series. This gives S_j ≈ 5.6 kN·m/rad. A 400 mm 2020 member has E·I/L ≈ 1.28 kN·m/rad, so S·L/(E·I) ≈ 4.3, semi-rigid. Under a 12.5 N·m moment (50 N at 250 mm) the joint alone rotates about 2.2 mrad, or about 0.56 mm at 250 mm. If that is even roughly right, bracketed 20-series joints dominate a router's compliance.
- The contact spring is secondary at bolt preloads. An M5/M6 preload of several kN over its cone area gives tens of MPa locally, far above the 1–2 MPa "minimum pressure" and the near-constant stiffness region. It matters where pressure falls away from the bolts (wide flanges, few bolts), and that is exactly where the component method's gapping and plate bending already dominate.
- Slip is the nonlinear failure of the linear model. A joint check should report the friction capacity μ·n·F_V against the joint's shear, and treat a slipped joint as pinned in that direction.

### Gaps
- No public, machine-readable copy of VDI 2230-1:2015 formulas was found. The tan φ constants, D_A,Gr and substitute lengths above need checking against the standard before they are hard-coded.
- No sourced per-area normal contact stiffness (N/µm/mm²) for milled aluminium joints vs pressure. The machine-tool papers found give models, not usable constants.
- No validation of the EC3 0.9·l_eff·t³/m³ and 1.6·A_s/L_b coefficients for aluminium plates, thin T-slot lips or T-nut bearing. The 0.9 factor and the l_eff rules are steel-T-stub calibrations.
- No measured rotational stiffness of an M5/M6 bolted aluminium end-plate or flange joint at hobby-machine scale.

## Plates: when beam theory fails and how to put a plate in a frame model

### Takeaway
The support layout decides whether a beam model works, not the thickness. Supported along two opposite edges, a plate is a beam with D = E·t³/(12(1−ν²)) in place of E·I/b. Supported on all four edges, a square plate is 3.2× stiffer than that beam. Supported only at four corners (a Z plate on four carriages, a base on four feet), it is about 2× softer. For edge-supported plates the beam is within about 6% once the aspect ratio reaches 3. Elsewhere the beam is off by a factor of 2–3 in either direction, so aicad needs a small plate solver. A Ritz solve condensed to a stiffness at the bolt points is cheap and drops into the frame model.

### Cited Findings
- Simply supported (SSSS) rectangle under uniform q, ν = 0.3: centre deflection w = α·q·a⁴/D, with α = 0.00406235 (b/a = 1), 0.00772402 (1.5), 0.01012866 (2), 0.01223281 (3), 0.01281865 (4), 0.01297083 (5), → 0.01302083 (∞, the one-way strip 5/384). Centre moments are M_x = M_y = 0.0479·q·a² for a square. These match Timoshenko & Woinowsky-Krieger Table 8 — [Batista 2010, arXiv:1001.3016, Table 2a](https://arxiv.org/pdf/1001.3016).
- Two opposite edges simply supported, two clamped (ν = 0.3): α = 0.00191714 for a square, 0.00844500 at b/a = 2. These match Timoshenko Table 29 — [Batista Table 3a](https://arxiv.org/pdf/1001.3016).
- Two opposite edges simply supported, two free (SSFF, ν = 0.3): α = 0.01309368 for a square, 0.01288730 at b/a = 2. This is essentially the one-way strip (0.0130), and the values match Timoshenko Table 47 — [Batista Table 4a](https://arxiv.org/pdf/1001.3016).
- Fully clamped square: w = 0.00126·q·a⁴/D — [iMechanica thread citing Timoshenko & Woinowsky-Krieger 1959](https://imechanica.egr.uh.edu/node/10302) (search summary).
- Timoshenko & Woinowsky-Krieger §49 covers "rectangular plates having four edges supported elastically or resting on corner points with all edges free" — [iMechanica (search summary)](https://imechanica.egr.uh.edu/node/10302). A dedicated study of corner-supported plates under symmetrical loads exists — [KFUPM, Analysis of corner supported plates under symmetrical loading](https://pure.kfupm.edu.sa/en/publications/analysis-of-corner-supported-plates-under-symmetrical-loading/) (not opened).
- Roark's plate form y = α·q·b⁴/(E·t³) and the small-deflection limit (deflection < t/2) are already in the frame-strength report — [EngineersEdge, Roark 7th ed.](https://engineersedge.com/calculators/flat_rectangular_plate_15102.htm).
- A Timoshenko-table comparison with Strand7 FE for clamped plates found the Timoshenko deflections "in good agreement" — [Newton Excel Bach](https://newtonexcelbach.com/2020/08/09/deflections-and-moments-in-rectangular-plates/).
- Forum and anecdotal: on a LowRider 4 (1,420 mm gantry, 30 × 1.5 mm tubes), swapping 5 mm HDF strut plates for 5 mm 6060 aluminium was tested with a ratchet strap. One user reports 1.5 mm at 10.29 kg, and the method was disputed in the thread — [V1E forum, LR4 twist test](https://forum.v1e.com/t/lr4-twist-test/45860?page=2).

### Inferences
- Derived with a Legendre-polynomial Ritz solve of a free Kirchhoff plate with point supports (ν = 0.3, converged at N = 14–22):
  - Square on four corner points, uniform q: w_centre = 0.0255·q·a⁴/D, and w at the mid-edge = 0.0178·q·a⁴/D. This is 1.96× the one-way strip (0.0130) and 6.3× the SSSS plate (0.00406).
  - a × 1.5a on corners: 0.0798·q·a⁴/D. a × 2a: 0.231·q·a⁴/D (the long free edges act as soft beams).
  - Square with its four supports inset to a 0.8a square (a typical bolt pattern): 0.0086·q·a⁴/D, 3× stiffer than true corners. Bolt position matters as much as thickness.
  - Square on four corners, centre point load P: w = 0.0391·P·a²/D. Example: a 150 mm square 6061 plate, 10 mm thick (D = 6.3 kN·m), under 50 N deflects 7.0 µm. The beam model (strip on two edges) gives 4.1 µm, 1.7× too stiff.
- Rule for aicad (derived from the tables):
  - Treat a plate as a beam (with D, i.e. ×1/(1−ν²) ≈ 1.10 stiffer than E·I) only when it is supported along two opposite edges and loaded uniformly across its width, or is edge-supported with aspect ratio ≥ 3.
  - Use a plate model for point or corner supports, supports on three or four edges with aspect ratio < 3, and point or patch loads such as carriage blocks, spindle clamps or bolt pads.
  - Keep the frame report's large-deflection limit, w < t/2.
- In-plane-loaded plates (gantry side plates, uprights as shear walls) are deep beams. Timoshenko shear correction holds down to L/h ≈ 2–3 (frame-strength report). Below that, the plate needs a 2D membrane solve or a "needs FEA" verdict.
- How to put a plate in the frame model, cheapest first:
  1. Closed-form table lookup: Roark/Timoshenko/Batista coefficients plus the corner-support values above.
  2. A Ritz plate superelement: polynomial basis, constraints at the bolt/support points, and condensation to a stiffness matrix at the connection DOFs (w, θx, θy per bolt). It is then assembled into the existing frame solver like a member. The Ritz script here runs in well under a second.
  3. A grillage of crossing beams, which is easy but needs torsion terms to be honest.
  4. Real shell elements (DKT/MITC), the most effort.
  Option 2 fits aicad's "sliced from solids" philosophy: the plate's outline, thickness and bolt points come from the solid.
- Mindlin (shear-deformable) corrections matter only for thick plates, by analogy with the Timoshenko beam's 0.78(h/L)² term from the frame-strength report: about 3% at span/t = 5. Router plates (10–15 mm over 100–200 mm spans) are span/t ≥ 7, so Kirchhoff is adequate (derived analogy, not a sourced plate result).

### Gaps
- No fetched published coefficient for the corner-supported square plate. The 0.0255 above is my own Ritz result and should be cross-checked against Timoshenko & Woinowsky-Krieger §49 or Roark before it is cited as a constant.
- No sourced test of a bolted aluminium plate in a small machine (e.g. a Z plate on four MGN blocks) with measured deflection.
- Plates bolted at discrete points to a frame are only partly restrained (the bolt joint springs above). No source combines plate and joint flexibility for this case.

## Extrusion torsion: published It, warping, restrained ends, measured gantry twist

### Takeaway
Open T-slot profiles have It of about 10–15% of I. Closing even some slots in the extrusion raises It 4–6× (item 40×40 light: 1.36 → 8.27 cm⁴ with three closed grooves), and a closed tube of similar size is about 20× stiffer in torsion than a 40×40 T-slot. For the router's 400 mm gantry with the tool 150 mm below, that is the difference between a 0.15 N/µm spring and a 3.6 N/µm one (derived). Restrained warping (Vlasov) can only help, and how much depends on k·L with k = √(G·J/(E·C_w)). No maker publishes C_w for T-slot profiles, so aicad must compute it from the section, which needs the same warping-function solve that gives J.

### Cited Findings
- item Profile 8 40×40 light (four open grooves): It = 1.36 cm⁴. 40×40 1N light: It = 3.14 cm⁴. 3N light: 8.27 cm⁴. 4NO light: 8.02 cm⁴. The difference comes from open vs closed grooves — [aluflex (item distributor) product pages via search](https://www.aluflex.com/product/profile-8-40x40-light/).
- item Profile 8 40×40 3N light: A = 6.96 cm², m = 1.9 kg/m, Ix = 9.62 cm⁴, Iy = 10.22 cm⁴, It = 8.27 cm⁴, "three closed Line 8 profile grooves", groove extraction force 2,500 N — [aluflex, Profile 8 40×40 3N light](https://www.aluflex.com/product/profile-8-40x40-3n-light/).
- Bosch Rexroth 45×45L 2N (two opposing open slots, slot 10): 1.7 kg/m, Ix = 11.6 cm⁴, Iy = 13.5 cm⁴, It = 5.5 cm⁴ — [Boxic24, 3842992403](https://boxic24.com/english/bosch-rexroth-3842992403.html).
- Bosch Rexroth 45×90 M16/M16 (six open slots, slot 10): 4.2 kg/m, Ix = 124.6 cm⁴, Iy = 32.8 cm⁴, It = 15.4 cm⁴, Wt = 6.61 cm³ — [Boxic24, 3842990304](https://boxic24.com/english/bosch-rexroth-3842990304.html). The 45×90L has It = 15.1 cm⁴ and Iy = 23.6 cm⁴ — [Boxic24, 3842992452 (search summary)](https://boxic24.com/english/bosch-rexroth-3842992452.html).
- Bosch Rexroth 90×90 F2 (eight open slots, slot 10): A = 38.4 cm², 10.4 kg/m, Ix = Iy = 299.8 cm⁴, It = 118.6 cm⁴ — [Boxic24, 3842990505](https://boxic24.com/english/bosch-rexroth-3842990505.html).
- Vention: 45×45 profiles on the market span a torsional constant of 19,394–39,719 mm⁴ (1.94–3.97 cm⁴), a 2× spread — [Vention, assessing extrusion strength and rigidity](https://vention.com/blogs/automation-hardware/guide-to-assess-aluminum-extrusions-strength-rigidity-1105) (vendor blog).
- 80/20 1010 (1"×1"): Ix = Iy = 0.0442 in⁴, E = 10.2 Msi. No J was found in the 80/20 data — [RS datasheet (search summary)](https://assets.rs-online.com/v1691207229/Datasheets/4f46794a2dd82157e98593622819e88e.pdf).
- Vlasov theory: the warping constant C_w (length⁶) measures resistance to warping. When warping is restrained, torque is shared between St Venant shear and warping normal stresses, giving T = G·J·θ' − E·C_w·θ''' (search summaries of [UBC warping torsion notes](https://civil-terje.sites.olt.ubc.ca/files/2023/08/Warping-Torsion.pdf) and [Unimore notes](https://cdm.ing.unimore.it/dokuwiki/_media/wikitelaio2016/b16_chap7.pdf); both pages blocked or 404 on fetch). The decay parameter is k = √(G·J/(E·C_w)). For a warping-restrained cantilever, λ = √(E·Γ/(G·J)) and the tip twist behaves as if the length were L' ≈ L − λ — [search summary citing AISC Design Guide 9 / Cambridge 3D4 crib](https://teaching.eng.cam.ac.uk/system/files/Crib_3D4_2019.pdf). The full AISC DG9 is at [UMD mirror](https://user.eng.umd.edu/~ccfu/ref/Design-Guide-9-torsion.pdf) (not opened).
- `sectionproperties` (Python, MIT) computes the St Venant J and the warping constant of arbitrary sections by FE (Tri6) on the warping function — [JOSS paper](https://joss.theoj.org/papers/10.21105/joss.06105.pdf); [docs, theory](https://sectionproperties.readthedocs.io/en/latest/user_guide/theory.html).
- Measured gantry twist data are thin: only the LR4 forum test above (1.5 mm at 10.29 kg, lever not stated) — [V1E forum](https://forum.v1e.com/t/lr4-twist-test/45860?page=2). One builder estimates a single-flute 6 mm cutter at 6 mm DOC in plywood at 6.8 kgf — same thread, anecdotal.

### Inferences
- Derived gantry twist, 400 mm beam held against twist at both ends, load at mid-span, F = 50 N, tool 150 mm below the shear centre, G = 26 GPa, δ = F·h²·L/(4·G·J):

  | Section | It (cm⁴) | Tip δ (µm) | Torsion spring at tip (N/µm) |
  |---|---|---|---|
  | item 5 20×20 | 0.07 | 6,180 | 0.008 |
  | Bosch 40×40L | 1.30 | 333 | 0.15 |
  | item 8 40×40 light | 1.36 | 318 | 0.16 |
  | item 8 40×40 | 1.88 | 230 | 0.22 |
  | 45×45 (Vention's range) | 1.94–3.97 | 223–109 | 0.22–0.46 |
  | Bosch 45×45L 2N | 5.5 | 79 | 0.64 |
  | item 8 40×40 3N light | 8.27 | 52 | 0.96 |
  | Bosch 45×90 | 15.4 | 28 | 1.8 |
  | Al tube 50×50×3 (Bredt, 31.2 cm⁴) | 31.2 | 14 | 3.6 |
  | Al tube 60×60×3 (Bredt, 55.6 cm⁴) | 55.6 | 7.8 | 6.4 |
  | Bosch 90×90 | 118.6 | 3.6 | 13.7 |

  On a tool-tip budget of 0.34–0.72 N/µm from the router report, any single 40-series open profile as the gantry beam eats the whole budget in torsion.
- Two beams spaced apart resist the torque as a force couple, by differential bending (derived, same load). Two HFS5-2040s (I = 5.13 cm⁴) 100 mm apart give 85 µm with simply supported ends and 21 µm with fixed ends; at 60 mm apart, 235 and 59 µm. Two item 40×40s at 100 mm give 31 and 8 µm. A twin-beam or box gantry is the honest fix, and aicad's frame solver already captures it if the carriage plate couples both beams. That is a plate-in-frame case (section 2).
- Restrained warping (derived from T = G·J·θ' − E·C_w·θ'''): for a beam with both ends fixed against twist and warping and a torque at mid-span, twist/St-Venant twist = 1 − tanh(kL/4)/(kL/4). That is 0.24 at kL = 4, 0.52 at 8, 0.75 at 16 and 0.88 at 32. So if a T-slot's C_w puts kL below about 10 over a 300–400 mm gantry, end plates that clamp the profile's whole face (rather than one centre bolt) could halve the twist. If kL > 30 it is irrelevant. This can't be decided without C_w.
- A near-square, four-fold-symmetric T-slot section is probably close to warping-free in its core, like a square tube or a cruciform. The open lip pairs at the corners are what would warp. My guess is a small C_w and a large kL, so a St Venant model is honest and slightly conservative. That is unverified. A `sectionproperties` run on a traced item/Bosch outline would settle it, after checking that the computed J matches the catalogue It.
- Classification hazard for aicad's own slicer: a T-slot slice has holes (the core bore and the lightening cavities), so the existing classifier would call it "closed" and apply Bredt. The closed cell is only the small core tube; the lips, which carry much of the bending I, are open walls. The published It values (0.07, 1.30, 1.36, 1.88, 5.5, 8.27, 15.4 and 118.6 cm⁴) make a ready test fixture for whatever torsion method aicad uses on traced profile outlines. The best path is the 2D warping-function (Prandtl/Neumann) solve the frame report already proposed, which gives J and C_w together.
- Where only Misumi or 80/20 data exist (no It published), keep the router report's labelled It ≈ 0.1·I. Note that the closed-groove variants break that ratio, at 0.8–0.86·I for item 3N/4NO.

### Gaps
- No manufacturer publishes a warping constant C_w for any T-slot profile.
- Misumi and 80/20 publish no It in the sources reached. A forum claim that an 80/20 3060 has 111% of the torsional constant of a 3"×6" steel tube appeared only in a search summary with no traceable source, so it is not used.
- No controlled measurement of the twist of a T-slot gantry beam under a known torque, with or without end-plate warping restraint. The forum tests found give no lever arm or method control.

## Extrusion corner joint stiffness (brackets, gussets, end-tap, anchor fasteners)

### Takeaway
No manufacturer, standard or paper reached publishes the rotational stiffness of a T-slot bracket, gusset, end-tapped or anchor-fastener joint. Makers rate strength (allowable load or moment) only. Academic aluminium-joint tests exist for building-scale connections and say "neither pinned nor rigid", but give no small-profile values. aicad should therefore model corner joints with a component-method estimate (section 1) between explicit pinned and rigid bounds. It should label the estimate unvalidated and require triangulation (a gusset plate or diagonal) wherever the bounds disagree on the verdict.

### Cited Findings
- Aluminium gutter–steel column connections (greenhouse scale) measured secant rotational stiffnesses of 108.5–185.5 kN·m/rad for one joint type and 5.63–19.03 kN·m/rad for another. The study concludes such connections cannot be represented as either pinned or fully rigid — [MDPI Symmetry 18(9):1491](https://doi.org/10.3390/sym18091491) (search summary).
- Stiffened and unstiffened steel angle connections show initial rotational stiffness of about 2,000–6,000 kN·m/rad depending on pretension and thickness — [Wang et al. 2020, Science Progress](https://doi.org/10.1177/0036850420973521) (search summary; building scale).
- Aluminium bolted joints for rectangular hollow sections behave as semi-rigid; a spring model gives initial rotational stiffness under pure bending — [HIT, testing of aluminium alloy bolted joints](https://scholar.hit.edu.cn/en/publications/testing-of-aluminum-alloyed-bolted-joints-for-connecting-aluminum/); [Thin-Walled Structures, aluminium bolted joint (HBJ) system](https://www.sciencedirect.com/science/article/abs/pii/S0263823116303330) (abstract-level only).
- T-slot "bolt channel" connections, as used in "numerical machine tables and plotters", need shear, bending and tensile tests — [Golewski 2019, Advances in Mechanical Engineering/Applied Mechanics (search summary)](https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-36e92572-f63d-4945-9ff9-ea79ba53a940/c/Golewski_Numerical_AMM_1_2019.pdf) (PDF 403; no numbers extracted).
- Bosch-type profile connectors are rated by moment: one datasheet lists bending moments up to 320 and 370 N·m and a torsion moment of 110 N·m, another 180 N·m and 400 N·m about its two axes. These are capacities, not stiffness — [boxic24 datasheets (search summary)](https://boxic24.com/deutsch/datasheet/pdf/index/id/14103/).
- Vention (vendor claim): traditional T-slot joints have angular misalignment of up to ±0.50 mm per 25 mm, against < ±0.04 mm per 25 mm for its V-groove interface. Moving a gusset's position raised moment capacity 13% with the same hardware — [Vention blog](https://vention.com/blogs/automation-hardware/guide-to-assess-aluminum-extrusions-strength-rigidity-1105).
- Maker and retail claims: "basic corner brackets may not resist torsion or shear loads", and one review reports "zero measurable deflection" after torquing eight joints to 1.8 N·m — [AliExpress wiki article (search summary)](https://www.aliexpress.com/s/wiki-ssr/article/2020-extrusion-corner-bracket). Anecdotal and unquantified; not usable as data.
- Misumi's per-bracket "allowable load" (slip/break strength) is already tabulated in the router report — [Misumi p.2-535](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_535.pdf).

### Inferences
- The worked component-method estimate in section 1 (a 20-series bracket of about 5.6 kN·m/rad, semi-rigid at S·L/(E·I) ≈ 4) is the best available central value. Its components point at what to model for each joint type:
  - Brackets and gussets: leg bending (t³/m³) + lip bending + bolt tension, legs in series. A gusset plate with several bolts per leg raises l_eff and z; a triangulated gusset moves the load into in-plane plate shear and is near-rigid.
  - End-tapped butt joint (a screw into the profile's core bore, with an access hole or anchor in the other profile): one bolt, z ≈ half the profile width (the heel is the far edge of the end face). The components are bolt tension (long L_b, soft) and lip bending at the anchor/T-nut. Its rotational stiffness should be lower than a bracket's in bending but it has no slip path. The same z²·Σ formula applies.
  - Anchor or blind joints: the same as end-tap, with the anchor's own lip bearing.
- In aicad's holds()/frame solver, the joint should become a 6-DOF spring. It needs axial (VDI/Shigley, about 10² N/µm, effectively rigid), rotation in the bracket's plane (component method) and rotation out of plane. For out of plane with a single bracket, the bracket leg bends on its weak axis and the lip pair twists. Treat it as pinned unless there is a second bracket or plate on the orthogonal face. Shear capacity is the T-nut friction until slip, then pinned.
- Classification against E·I/L tells the agent what to do. A joint with S·L/(E·I) < 0.5 is pinned, and the design needs a diagonal or gusset plate. Between 0.5 and 8, report both bounds and the component estimate. Above 8, treat it as rigid.
- A cheap physical coupon (two 2020 pieces, one bracket, a known weight on a 200 mm arm, a dial indicator) would calibrate the whole family. It is the single most valuable missing measurement, the way the frame-strength report proposed printed coupons.

### Gaps
- No measured rotational stiffness for any bracket, gusset, end-tap or anchor joint on 20/30/40/45-series T-slot. This covers manufacturer data (item, Bosch Rexroth, Misumi, 80/20), theses and maker tests with numbers alike. The Golewski 2019 and MATEC EDES 2021 papers may have FE or test numbers but could not be fetched (403).
- No data on how T-nut friction slip, preload loss or anodised-surface contact change a joint's stiffness over time or under vibration.
- The component example's geometry (leg thickness, m, l_eff, lip thickness) is assumed, not taken from a drawing. The bracket entries in aicad's catalogue need those dimensions before the estimate means anything.
