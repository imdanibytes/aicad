# Estimating frame and bracket stiffness and strength without full FEA (for an automatic check in an AI-native CAD DSL)

Scope: closed-form methods a CAD tool can apply to a part's geometry on its own (section properties by slicing, then beam, plate, column and joint formulas), their validity limits, and how existing CAD-integrated tools let users declare load cases and read results. Units are SI unless stated: lengths in mm, forces in N, moduli and stresses in MPa (N/mm²), I and J in mm⁴, A in mm².

Note on sourcing: some findings come from search-engine summaries, not from fetched pages. These are marked "(search summary)". Treat them as lower confidence than fetched findings.

## Section properties of arbitrary solids (A, centroid, I, J) by slicing

### Takeaway
A, centroid and the second moments I_yy, I_zz, I_yz of a planar cross-section can be computed exactly from a planar face. OpenCascade does this with BRepGProp (SurfaceProperties, then MatrixOfInertia, or principal properties). The torsion constant J cannot be obtained this way, because only for a circle does J equal the polar moment I_p = I_yy + I_zz. J needs either a formula for each shape class (rectangle, thin-walled open, thin-walled closed/Bredt) or a 2D Saint-Venant warping solve over the section.

### Cited Findings
- OpenCascade `BRepGProp::SurfaceProperties` computes the surface properties of every face in a shape. It uses adaptive 2D Gauss integration, and an `Eps` parameter sets the maximum relative error of the computed area per face. `MatrixOfInertia()` returns a symmetric matrix whose coefficients are the quadratic moments of inertia — [OCCT refman, BRepGProp_Sinert](https://dev.opencascade.org/doc/refman/html/class_b_rep_g_prop___sinert.html); [ocjs BRepGProp_Sinert](https://ocjs.org/reference-docs/classes/BRepGProp_Sinert) (search summary)
- The BRepGProp module also provides volume integrators (`BRepGProp_Vinert`, `BRepGProp_VinertGK`). These compute global properties of a region bounded by surfaces, with inertia taken about a specified point — [OCCT 7.9 refman, BRepGProp_VinertGK](https://dev.opencascade.org/doc/occt-7.9.0/refman/html/class_b_rep_g_prop___vinert_g_k.html) (search summary)
- Torsion constant formulas (J in mm⁴):
  - Solid circle: J = πr⁴/2 = πD⁴/32. This is exact, and only here does it equal the polar moment — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
  - Ellipse: J = πa³b³/(a² + b²) — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
  - Square, with a = half the side: J ≈ 2.25a⁴ — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
  - Rectangle, with a = long side and b = short side: J ≈ βab³, where β comes from a lookup table, with error ≤ 4% — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
  - Roark-type closed form for a rectangle: K = ab³/3 − 0.21b⁴ − 0.0175b⁸/a⁴, with a the long side and b the short side — [Torsion constant calculators citing Roark (search summary)](https://www.firgelliauto.com/blogs/engineering-calculators/torsional-constant-calculator)
  - Thin-walled open section, where U is the median boundary length and t the thickness: J = (1/3)Ut³. For a multi-segment section, J = Σ bᵢtᵢ³/3 — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant); [MIT 16.20 unit 12](https://ocw.mit.edu/courses/16-20-structural-mechanics-fall-2002/d01996bd6822461f4dcbdc3fbf2ea16f_unit12.pdf) (search summary)
  - Slit circular tube (open): J = (2/3)πrt³ — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
  - Thin-walled closed section (Bredt): J = 4A_m²/∮(ds/t), where A_m is the area enclosed by the wall's median line — [MIT 16.20 unit 12](https://ocw.mit.edu/courses/16-20-structural-mechanics-fall-2002/d01996bd6822461f4dcbdc3fbf2ea16f_unit12.pdf); [Sydney Uni aeromech structures notes](https://www.aeromech.usyd.edu.au/structures/acs1-p50.html) (search summary)
- Open sections and closed sections carry torsion differently. In an open section the shear stress varies linearly through the thickness. In a closed section it is roughly constant through the thickness, and the section carries shear flow around the loop — [MIT 16.20 unit 12](https://ocw.mit.edu/courses/16-20-structural-mechanics-fall-2002/d01996bd6822461f4dcbdc3fbf2ea16f_unit12.pdf) (search summary)
- "Non-circular cross-sections always have warping deformations." The assumption that plane sections stay plane in torsion (Duleau) holds only for circular sections — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
- Structural analysis packages use a Saint-Venant approximation for J of general sections — [Oasys GSA: Saint-Venant's approximation](https://docs.oasys-software.com/structural/gsa/references-theory/saint-venants-approximation) (search summary; page not fetched)

### Inferences
- A practical slicing pipeline: cut the solid with a plane normal to the load path (OCCT `BRepAlgoAPI_Section`, or a common with a thin slab), build the face, then call `BRepGProp::SurfaceProperties`. This gives A, the centroid and I about the centroid. Rotate to principal axes, or keep I_yz to handle unsymmetric bending.
- To pick a J formula, classify the slice topology. One loop with a low aspect ratio is a solid rectangle-like section, so use the Roark rectangle formula with the bounding box, or a polygon/grid Prandtl-stress-function solve. One loop that is thin (wall t ≪ width) is open thin-walled: J = Σbt³/3. A face with holes (inner wires) is closed, so use Bredt on the median line. Open and closed sections can differ in J by orders of magnitude. This is the most consequential classification for frames, because slotting a tube kills its torsional stiffness.
- A robust fallback for any section is a small 2D Poisson solve for the Prandtl stress function (∇²φ = −2Gθ) on a raster of the slice. This is a 2D problem, cheap compared with 3D FEA. It stays "without full FEA" while being exact for any shape.
- In FDM parts with perimeters plus sparse infill, the effective section is roughly the perimeter shell plus a scaled-down core. The modeled solid section overstates I and J unless infill is accounted for. (This is an inference. See the FDM gap below.)

### Gaps
- No fetched source gave a closed-form J for arbitrary multi-cell or mixed open/closed sections. The Oasys GSA approximation page was not fetched.
- Exact coefficients of Peterson-type or Roark-type tables for β(a/b) were not retrieved.

## Beam and frame idealisation: cantilever validity, Timoshenko shear, Saint-Venant, stress concentration

### Takeaway
Euler–Bernoulli formulas (δ = PL³/3EI for an end-loaded cantilever, σ = Mc/I) are good for slender members. Below about L/h ≈ 5 the shear term PL/(κGA) should be added (Timoshenko), and below L/h ≈ 2–3 the beam idealisation itself becomes doubtful. Beam stresses are invalid within about one section depth of supports, load points and joints (Saint-Venant). Local peaks at fillets and holes need a K_t factor from Peterson-type charts. Those charts can be off by around 24% for shoulder fillets, according to a modern FEA restudy.

### Cited Findings
- Timoshenko cantilever with tip load P: tip deflection δ = PL³/(3EI) + PL/(κAG). The first term is bending and the second is shear — [Wikipedia: Timoshenko–Ehrenfest beam theory](https://en.wikipedia.org/wiki/Timoshenko%E2%80%93Ehrenfest_beam_theory)
- Cowper shear coefficients are κ = 10(1+ν)/(12+11ν) for a rectangle (≈0.833 at ν = 0.3) and κ = 6(1+ν)/(7+6ν) for a solid circle (≈0.857) — [Wikipedia: Timoshenko–Ehrenfest beam theory](https://en.wikipedia.org/wiki/Timoshenko%E2%80%93Ehrenfest_beam_theory)
- The non-dimensional group 3EI/(κL²AG) controls when Timoshenko differs from Euler–Bernoulli. When it is ≪ 1, shear is negligible. Shear matters for "thick beams, sandwich composite beams", and for high-frequency excitation — [Wikipedia: Timoshenko–Ehrenfest beam theory](https://en.wikipedia.org/wiki/Timoshenko%E2%80%93Ehrenfest_beam_theory)
- One paper reports Timoshenko results agree well with FE for span-to-depth L/h < 3. Euler–Bernoulli underestimates deflection of moderately deep beams (L/h = 5) because it ignores shear — [KNTU paper (search summary)](https://nmce.kntu.ac.ir/article_160443_9ad24d55d8d46b8f5b186ff5522a90a0.pdf)
- Saint-Venant's principle: the stress distribution does not depend on how the load is applied, except near the load application points. Beyond a distance about equal to the member's width, the distribution becomes independent of the application method. Beam and plate results "are not accurate and can be even misleading" near loaded regions — [JoVE: Saint-Venant's Principle](https://www.jove.com/science-education/15604/saint-venant-s-principle) (search summary)
- Peterson's stress-concentration data come as separate charts for tension, bending and torsion. They have been reproduced in design texts since 1953. A fitted approximation for stepped shafts is K_t = 1 + C·(D/d − 1)^α/(r/d)^β, where C, α and β depend on the load mode — [Machine Design: Shoulder-Fillet Stresses Finesse](https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/shoulderfillet-stresses-finesse); [F-Chart EES stress-concentration library](https://fchartsoftware.com/ees/mechanical_design/stress_concentration_factors/hs203.htm) (search summary)
- University of Tulsa FEA work, using refined meshes, found that "Peterson's stress concentration factors for shaft shoulder fillets underpredict by 24%". The authors recommend FEA-derived design equations over the 1953 curves — [Machine Design: Shoulder-Fillet Stresses Finesse](https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/shoulderfillet-stresses-finesse)
- The modern compilation is Pilkey and Pilkey, *Peterson's Stress Concentration Factors*, 3rd ed. (Wiley). It covers notches, grooves, shoulder fillets and holes — [Peterson's SCF 3rd ed. listing](https://campusstore.miamioh.edu/petersons-stress-concentration-factors-3rd/bk/9780470211106)

### Inferences
- Shear-to-bending ratio for a solid rectangle, worked from the Wikipedia formulas (my arithmetic, not a cited figure): δ_shear/δ_bend = 3EI/(κGAL²). With I/A = h²/12, E/G = 2(1+ν) = 2.6 and κ = 0.833, the ratio ≈ 0.78·(h/L)². That gives ≈3% at L/h = 5, ≈9% at L/h = 3, ≈20% at L/h = 2 and ≈78% at L/h = 1. So a rule of "Euler–Bernoulli if L/h > 5, add the Timoshenko term if 2 < L/h ≤ 5, and flag below 2" is consistent with the cited KNTU finding.
- FDM parts have a lower in-plane shear modulus relative to E than isotropic material, and interlayer shear is weaker. So the shear term is likely larger than the isotropic estimate. For printed parts the threshold should lean conservative, e.g. include shear always, since it is cheap.
- A frame idealisation for a printed machine is a set of members (centroid lines through slices) meeting at joints. Saint-Venant implies the member formulas are trustworthy only in the middle of members, at least about one depth from each joint or load pad. Stresses in joints and pads need K_t or a "needs FEA" flag.
- A tool that applies K_t automatically must detect the fillet radius r, the step ratio D/d and the hole diameter from B-rep features. Given the 24% Peterson finding and FDM notch sensitivity, the reported peak stress should carry an explicit ±25% band.

### Gaps
- No fetched source gave the classic K_t = 3 for a small circular hole in a wide plate under tension, or the Heywood finite-width hole formula. These are standard textbook values, but they are not verified here.
- No primary source was found that gives an L/d threshold specifically for brackets, as opposed to idealised beams.
- Notch sensitivity q for printed polymers was not found.

## Plates, tubes and buckling (Roark plates; Euler, Johnson and local buckling)

### Takeaway
Printed panels can be checked with Roark-style plate formulas, y_max = α·q·b⁴/(E·t³) and σ_max = β·q·b²/t², using tabulated α and β against a/b and edge condition. These are valid only for small deflection, roughly w < t/2 (more conservatively t/5). Struts are checked with Euler, P_cr = π²EI/(KL)², above the transition slenderness. Below it the Johnson parabola applies. Thin walls are checked for local plate buckling, σ_cr = kπ²E/[12(1−ν²)]·(t/b)².

### Cited Findings
- Roark rectangular plate, uniform load q over the whole plate, two long edges fixed and two short edges simply supported. Coefficients:

  | a/b | 1.0 | 1.2 | 1.4 | 1.6 | 1.8 | 2.0 | ∞ |
  |-----|-----|-----|-----|-----|-----|-----|-----|
  | β | 0.4182 | 0.4626 | 0.4860 | 0.4968 | 0.4971 | 0.4973 | 0.500 |
  | α | 0.0210 | 0.0243 | 0.0262 | 0.0273 | 0.0280 | 0.0283 | 0.0285 |

  Poisson's ratio is assumed to be 0.3. The source is Roark 7th ed. — [EngineersEdge plate calculator (Roark 7th ed.)](https://engineersedge.com/calculators/flat_rectangular_plate_15102.htm). The formula images were not extractable. The general form y = αqb⁴/(Et³), σ = βqb²/t² is given in the [EngineersEdge plate calculator family](https://engineersedge.com/calculators/all_edges_fixed_uniform_loading_15110.htm) (search summary).
- For a simply supported rectangular plate under uniform load, α runs from 0.0444 at a/b = 1 to 0.1417 at a/b = 5 — [Plate-Rectangular spreadsheet derived from Roark (search summary)](https://www.scribd.com/document/528637253/Plate-Rectangular)
- Small-deflection plate theory applies when the lateral deflection w < h/2. Above that, membrane forces develop and the response becomes nonlinear. A more conservative criterion is w < h/5 — [Wikipedia: Bending of plates and course notes (search summary)](https://en.wikipedia.org/wiki/Bending_of_plates); [NBU plate notes (search summary)](https://ir.nbu.ac.in/bitstreams/a3c20291-f3a4-45f0-ba68-f1163a096285/download)
- Euler column: P_cr = π²EI/(KL)², σ_cr = π²E/(KL/r)², with r = √(I/A). Recommended K (theoretical in brackets): pinned-pinned 1.0 (1.0), fixed-fixed 0.9 (0.5), fixed-pinned 0.9 (0.699), fixed-free 2.1 (2.0) — [MechaniCalc: Column Buckling](https://mechanicalc.com/reference/column-buckling)
- Transition slenderness R_t = π√(2E/S_y). Above it use Euler. Below it use Johnson, σ_cr = S_y − S_y²(KL/r)²/(4π²E). Eccentric loads use the secant formula, which "is only valid for pinned-pinned or fixed-free columns" — [MechaniCalc: Column Buckling](https://mechanicalc.com/reference/column-buckling); [Wikipedia: Johnson's parabolic formula](https://en.wikipedia.org/wiki/Johnson%27s_parabolic_formula)
- Local plate buckling: σ_cr = kπ²E/[12(1−ν²)]·(t/b)². k is a buckling coefficient from charts that depends on aspect ratio and edge support. Local buckling is governed by the width-to-thickness ratio b/t — [U. Iowa compression design notes (search summary)](https://user.engineering.uiowa.edu/~design1/structuraldesignii/compresiondesign.pdf); [NASA NTRS plate-buckling report (search summary)](https://ntrs.nasa.gov/api/citations/19930083739/downloads/19930083739.pdf)

### Inferences
- An automatic check should compute w/t after applying a plate formula. If w/t > 0.5 it should report "large deflection: formula overestimates deflection, needs a nonlinear solve". Membrane stiffening makes linear theory conservative for deflection but unreliable for stress.
- For printed struts the K values matter more than E. Printed joints are rarely truly fixed, so the recommended (larger) K values, not the theoretical ones, are the safer default.
- Commonly used k values (4.0 for a long plate simply supported on both unloaded edges, about 0.43 for one free edge) come from standard plate-buckling charts. They are not verified in a fetched source here, so verify before coding them.

### Gaps
- Full Roark tables for other edge conditions (all edges fixed, all simply supported, circular plates) were not fetched in full.
- No source found on buckling of FDM thin walls, where layer adhesion and perimeter seams may trigger early failure.

## Combining parts into a load path; joint compliance (incl. bolted printed joints)

### Takeaway
Treat a load path as springs. Members in series add compliance (1/k_tot = Σ1/kᵢ), and parallel paths add stiffness. The springs are axial k = EA/L, bending k = 3EI/L³ for a cantilever tip, and torsional k = GJ/L. Shigley-style bolted joints model the bolt (k_b) in parallel with the clamped members (k_m, a series stack of frusta). Nothing quantitative was found for printed bolted joints.

### Cited Findings
- Shigley frustum member stiffness: each clamped part acts as a compressive spring and the members act in series. A pressure cone half-angle of 30° is typical. Lehnhoff et al. give k_m = πdE_m·tan α / {2·ln[((L·tan α + γd − d)(γd + d)) / ((L·tan α + γd + d)(γd − d))]} — [engrXiv preprint on bolted-joint stiffness (search summary)](https://engrxiv.org/preprint/download/1013/2144/1539); [Çankaya Univ. MECE307 bolts notes (search summary)](https://mece307.cankaya.edu.tr/uploads/files/bolts2.pdf)
- Bolt stiffness: k_b = A_d·A_t·E / (A_d·l_t + A_t·l_d). Here A_t is the tensile-stress area, l_t the threaded length in the grip, A_d the major-diameter area and l_d the unthreaded length in the grip — [engrXiv preprint (search summary)](https://engrxiv.org/preprint/download/1013/2144/1539)
- Ansys course material on the mechanics of bolted connections exists as a reference — [Ansys Innovation Space: Mechanics of Bolted Connections](https://innovationspace.ansys.com/courses/wp-content/uploads/sites/5/2022/12/Mechanics_of_Bolted_Connections.pdf) (search summary, not fetched)

### Inferences
- For a bracket bolted to a frame, the dominant compliance in shear and bending is usually not the bolt's axial stiffness. It is (a) the local bending of the flange around the bolt, (b) slip, if preload × μ is below the shear load, and (c) for printed parts, creep relaxation of preload. None of these are captured by k_m and k_b. The tool should therefore add an explicit joint-compliance term, or flag that joint stiffness is unknown.
- Printed-material E for k_m (≈2–3.5 GPa for PLA; see FDM finding below) is about 60–100× lower than for steel. So a printed clamped stack is a much softer spring, and the bolt preload is lost to creep.

### Gaps
- No source quantified the compliance of bolted 3D-printed joints, heat-set inserts or printed snap and dovetail joints relative to the members. This is a real gap and should be covered by an empirical test or by a dedicated search.
- No source found that gives a general "joint adds X% compliance" rule for frames, e.g. for aluminium extrusion T-slot joints.

## Existing tools: how loads, supports and results are presented, and their caveats

### Takeaway
Every mainstream CAD-integrated tool uses the same vocabulary. Supports are fixed, pin or frictionless. Loads are force, pressure, moment, bearing or gravity/acceleration, applied to faces, edges or vertices. The outputs are von Mises stress, displacement, and a safety factor of yield (or UTS) divided by von Mises. All are linear static, and the entry-level tools restrict supports and loads further. No code-CAD library (CadQuery, build123d, OpenSCAD) was found with a built-in load-case or analysis API.

### Cited Findings
- Onshape Simulation provides force, moment, bearing, pressure, acceleration and angular-velocity loads. At least one instance must be fixed, or inertial relief must be on. Part interactions are inferred from mates and touching faces. Results are von Mises, signed von Mises, max principal stress, displacement and safety factor, defined as "Yield strength divided by the von Mises stress". The solver is linear static only and works at assembly level. Tangent, pin-slot, parallel and width mates are unsupported. Aspect ratios above 100:1 (thin walls) are not recommended. Limits are ≤ 100 instances and ≤ 10,000 contact pairs. Materials need density, ν, E and yield — [Onshape Help: Simulation](https://cad.onshape.com/help/Content/simulation.htm)
- SolidWorks SimulationXpress is linear static only, on one part at a time (no assemblies or multibody parts). Fixtures are "fixed" only and loads are force or pressure only. Rollers, elastic supports, torque and bearing loads need the full Simulation add-in. Outputs are limited to stress, displacement, factor-of-safety plots and a deformed view — [SolidWorks blog: Simulation vs SimulationXpress](https://blogs.solidworks.com/products/solidworks/solidworks-simulation-vs-simulationxpress); [Hawk Ridge: Is SimulationXpress enough?](https://hawkridgesys.com/blog/solidworks-simulation-simulationxpress-enough) (search summary)
- Fusion static stress offers fixed, pin, frictionless, prescribed-displacement and remote constraints. Loads (force, pressure, moment and others) go on faces, edges or vertices. The safety factor can be based on yield or ultimate strength. Adaptive mesh refinement has a "Results Convergence Tolerance (%)" and a "Portion of Elements to Refine (%)". It is recommended when fillets are critical — [Autodesk Fusion blog: static stress simulations](https://www.autodesk.com/products/fusion-360/blog/static-stress-simulations-autodesk-fusion/) (search summary; direct fetch returned 403); [Autodesk Learn: Set up a static stress simulation](https://app.learn-one.autodesk.com/learn/ondemand/course/static-stress-simulation/unit/3Dfx6yHaSmPIkDKX45KXa0) (search summary)
- The FreeCAD FEM Workbench uses an external mesher (Gmsh or Netgen) and solver (CalculiX by default). An analysis needs at least one fixed constraint and one force or pressure constraint bound to faces — [FreeCAD wiki: FEM Install](https://wiki.freecad.org/FEM_Install); [Qarnot: FEA with FreeCAD](https://qarnot.com/en/blog/finite-element-analysis-freecad) (search summary)
- build123d is a Python B-rep framework on OpenCascade and an evolution of CadQuery. Search found no built-in FEA or load-case feature. Models export to FreeCAD and SolidWorks for analysis — [build123d on PyPI](https://pypi.org/project/build123d/0.1.1/); [OCCT project page: build123d](https://dev.opencascade.org/project/build123d) (search summary)

### Inferences
- A DSL can adopt the common vocabulary directly. For example: `support(face, kind="fixed"|"pin"|"slider")` and `load(face|point, force=(x,y,z) N | moment | pressure | gravity)`. Results would be δ_max (mm), σ_vm,max (MPa) and SF = S_y/σ. The tool should always report which formula produced each number and its validity band. Onshape's and SimulationXpress's minimal sets (fixed plus force or pressure) cover most bracket checks.
- Onshape defines SF on yield / von Mises. For FDM parts a yield-based SF on bulk properties overstates strength (see the FDM finding). The DSL should use a build-orientation-derated allowable.

### Gaps
- Not covered: SkyCiv and other beam calculators' UI, and OpenSCAD-ecosystem analysis tools. No relevant sources were retrieved within the tool budget.
- No CadQuery or build123d community FEA plugins (e.g. gmsh/CalculiX wrappers) were found in this search pass. Their absence is not confirmed.

## Accuracy of hand estimates vs FEA

### Takeaway
For slender, well-idealised beams, hand formulas match FEA to within a few percent. Errors grow sharply with boundary-condition ambiguity: one report shows 3.3% for simply supported and 21.3% for fixed ends. Errors also grow at stress concentrations (Peterson about 24% low for fillets). For printed parts, material uncertainty (E varying by up to about 40% with orientation) dominates. No source was found that directly quantifies ±20–30% for typical brackets.

### Cited Findings
- Reported deflection differences between analytical and FE results range from about 0.1% to 3.3% for simple beam geometries. One case gives 3.3% for a simply supported centre deflection, rising to 21.3% when the ends are fixed — [search summary across: ResearchGate thread](https://www.researchgate.net/post/Difference_Between_FEA_Result_and_Hand_Calculation_in_Beam_Bending_stress_and_deflection); [Beam Deflection Study](https://wisemansg.github.io/fea/). The exact originating page for the 3.3% and 21.3% figures was not verified by fetching.
- Shoulder-fillet K_t from Peterson's charts underpredicts by 24% against refined FEA — [Machine Design](https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/shoulderfillet-stresses-finesse)
- FDM anisotropy: in one study, on-edge PLA specimens had UTS 55 MPa and E 3.5 GPa, with upright (Z) specimens about 91% lower in strength and 40% lower in modulus. Infill density and build orientation strongly affect E and UTS. Layer thickness and infill pattern have a weak effect — (search summary across [Clemson CEDAR thesis](https://cecas.clemson.edu/cedar/wp-content/uploads/2017/03/Baikerikar_03_17_2017.pdf), [NSF PAR 10291825](https://par.nsf.gov/servlets/purl/10291825) and [Springer IJAMT 2020](https://link.springer.com/10.1007/s00170-020-06138-4); the specific numbers were not attributed to a single fetched page)
- Elastic FEA with orthotropic laminate-ply properties predicted the stiffness of printed structures accurately. A simple maximum-stress failure criterion was not sufficient to predict strength — (search summary, same set of FDM sources; originating paper not pinned down)
- 0° raster gave about 14% higher flexural modulus than 90° raster at 100% infill (PLA+) — [Şırnak Univ.: Effect of infill density and raster angle on flexural properties of FDM PLA+](https://openaccess.sirnak.edu.tr/items/331c1fc9-a1f5-463b-84f2-eee43302801a/full) (search summary)

### Inferences
- For a printed-machine check, the error budget is roughly: idealisation error (a few % for slender members, 10–20%+ for stubby members or uncertain fixity), plus K_t error (about 25%), plus material error (tens of %, with orientation alone up to about 40% in E). Stiffness estimates are therefore plausibly within ±30% when the idealisation is valid. Strength estimates are much less reliable, because failure in FDM is interlayer-driven.
- Fixity is the largest controllable error source. A bolted printed flange is neither fixed nor pinned, so the tool could report both bounds (fixed and pinned) rather than one number.

### Gaps
- No peer-reviewed study was found that compares beam-theory hand calculations against FEA on a population of realistic L-brackets or gussets with a quantified error distribution. The ±20–30% figure in the brief is unsupported by sources retrieved here.

## When to say "needs FEA"

### Takeaway
A formula-based check should refuse to give a confident number, and say "needs FEA" or give wide bounds, when any of these hold:
- the slice-derived member is stubby (L/h below about 2–3);
- the point of interest lies within about one section depth of a load, support or joint (Saint-Venant);
- stress is governed by an undetected or complex notch;
- the plate deflection exceeds about t/2 (nonlinear);
- the section is thin-walled open under torsion (warping restraint);
- the loads are not static;
- the analysis is outside linear-elastic assumptions.

### Cited Findings
- Near load application points, beam and plate results "are not accurate and can be even misleading". The stress distribution is independent of the load application only beyond about one member width — [JoVE: Saint-Venant's Principle](https://www.jove.com/science-education/15604/saint-venant-s-principle) (search summary)
- Euler–Bernoulli underestimates deflection at L/h = 5, and Timoshenko agrees with FE for L/h < 3 — [KNTU paper (search summary)](https://nmce.kntu.ac.ir/article_160443_9ad24d55d8d46b8f5b186ff5522a90a0.pdf)
- Small-deflection plate theory is valid only for w < h/2 (or h/5 conservatively) — [Wikipedia: Bending of plates (search summary)](https://en.wikipedia.org/wiki/Bending_of_plates)
- Plane sections do not stay plane for non-circular torsion, and warping always occurs — [Wikipedia: Torsion constant](https://en.wikipedia.org/wiki/Torsion_constant)
- Even commercial entry-level FEA restricts itself to linear static analysis, and Onshape warns against aspect ratios > 100:1. These are the same boundaries a formula check inherits — [Onshape Help: Simulation](https://cad.onshape.com/help/Content/simulation.htm); [SolidWorks blog](https://blogs.solidworks.com/products/solidworks/solidworks-simulation-vs-simulationxpress)
- Fusion recommends adaptive mesh refinement when fillets are critical. This acknowledges that peak stresses at fillets are mesh-sensitive even in FEA — [Autodesk Fusion blog (search summary)](https://www.autodesk.com/products/fusion-360/blog/static-stress-simulations-autodesk-fusion/)
- The Johnson/Euler transition and the secant formula's restriction to pinned-pinned or fixed-free ends define where the column check stops being valid — [MechaniCalc: Column Buckling](https://mechanicalc.com/reference/column-buckling)

### Inferences (proposed automatic trust rules for the DSL)
1. **Member slenderness.** Use L/h, with h the slice depth in the bending plane. Above 5: Euler–Bernoulli, OK. From 2 to 5: add the Timoshenko shear term and label "approximate". Below 2: "not a beam; needs FEA, or use as a rough bound".
2. **Section consistency along the path.** Slice at N stations. If A or I varies by more than about 2× between adjacent stations, integrate δ = ∫M·m/(EI) dx numerically instead of using a uniform formula. If the section topology changes (open to closed), flag it.
3. **Saint-Venant zone.** Do not report σ at stations within about one depth of supports, loads or joints. Report the nearest valid station plus a K_t-scaled estimate, flagged.
4. **Notches.** Detect fillets, holes and re-entrant corners on the stress-critical path. Use K_t if the geometry matches a Peterson case. If it does not, or the radius is near 0 (a sharp corner gives a singularity), give "peak stress unknown; needs FEA or add fillet".
5. **Plates.** After computing w, if w/t > 0.5, give "nonlinear; formula conservative for deflection, stress unreliable".
6. **Buckling.** Check Euler or Johnson for every compression member and local plate buckling for every thin wall with b/t above about 30 (inference threshold; verify). Report the buckling SF separately from the strength SF.
7. **Torsion of open sections.** If an open thin-walled member carries torque and its ends are restrained, the Saint-Venant J underestimates stiffness and misses warping stresses. Flag it.
8. **Fixity.** Report deflection for both pinned and fixed end assumptions when supports are bolted printed parts. A large spread signals that a joint model is needed.
9. **Material.** For FDM, use orientation-dependent E and the strength of the weakest direction (Z) for any member whose bending stress crosses layers. Show the SF against both.

### Gaps
- No published standard or vendor document was found that lists "formula vs FEA" decision criteria. These rules are synthesised from the validity limits of each formula.
