# Racking mechanics and the gantry's yaw

Scope: what racks (yaws) a moving gantry driven at both ends, how to split the moving mass and cutting force between the two drives, how stiff the gantry is in yaw, how far one side may lead before the blocks bind, what squareness machines target, and the resulting design rules. All worked numbers are for a **600 mm-wide gantry (rail centre to rail centre, W = 0.600 m) of 15 kg**. The split assumed throughout is 5 kg for the X carriage, Z and spindle (m_c) and 10 kg for the beam, uprights and Y carriages (m_b), placed symmetrically. The X carriage sits at x = +250 mm from the beam centre (near side = side 2), the cutting force is 50 N in Y (the tip force the stiffness report uses), and the example acceleration is 1 m/s². Everything scales linearly with a and F. The worked numbers were computed in a script, and the racking-stiffness formula was checked against a beam stiffness matrix; they agree to machine precision. Numbers marked "derived" are my arithmetic on the sourced inputs, not quotations.

Earlier aicad reports supply the rail, screw, belt and joint numbers reused here and are not repeated: [Router drive parts and tool tip](../../reports/Router%20drive%20parts%20and%20tool%20tip.md) (Hiwin parallelism and height tables, MGN/HG ratings) and [Router stiffness and machining rules](../../reports/Router%20stiffness%20and%20machining%20rules.md) (block stiffness ratios, screw and joint stiffness).

## 1. What racks a gantry

### Takeaway
A gantry yaws whenever the net Y force on it does not act through its centre of mass, friction or stiffness. In practice that means an off-centre cut, accelerating an off-centre carriage, unequal friction or damping on the two sides, or one drive falling behind the other (lost steps, a stall, a slipped coupling, a homing switch triggering early). The first three are elastic and recover. Lost steps leave a permanent racking error until the gantry is homed and squared again.

### Cited Findings
- Slocum defines three "centers of action": the centres of mass, stiffness and friction. A force applied at one of them creates no moment, and "a system is most robust when forces are applied as near as possible to the Centers of Action". Forces applied elsewhere produce angular motion, which Slocum ties to Abbe errors — [Slocum, MIT 2.75 Topic 3 Fundamental Principles, pp. 3-28 to 3-31](https://ocw.mit.edu/courses/2-75-precision-machine-design-fall-2001/78ed54010cbeebb5a27af05d734a26ad_topic3fundamentalprinciples.pdf)
- Xie & Wang (Entropy 2022) list the sources of dual-drive mismatch as "heavy-load motions on the crossbeam, varying damping characteristics of the dual-drive motors, and time-varying thermal-mechanical properties". The result is a synchronisation error and a small-angle rotation of the crossbeam. Because the crossbeam is physically tied to the sliders on two parallel guides, this "could cause the sliders to deform", leading to wear or damage — [Xie & Wang 2022, §1](https://doi.org/10.3390/e24081153) (full text via [PMC9407488](https://pmc.ncbi.nlm.nih.gov/articles/PMC9407488))
- In the same model, friction or damping differences couple directly into yaw. The translational equation carries a cross term C = b1·l1 − b2·l2, and the yaw damping is B_α = b1·l1² + b2·l2², where b1 and b2 are the damping of each side and l1 and l2 are the distances from the gantry's centroid to each motor — [Xie & Wang 2022, eqs. 5–6](https://doi.org/10.3390/e24081153)
- Yuan et al. model an industrial laser gantry (1.5 m beam, 3 m Y stroke). The difference in motor currents, (i2 − i1), and in side velocities, (ẏ2 − ẏ1), drives the yaw coordinate: Q_θ = (k_y(i2 − i1) − b_y(ẏ2 − ẏ1))·L·cos θ. The X head's position x_m adds an inertial coupling M_e·x̄_m·θ̈ into the Y equation — [Yuan et al. 2019, CCTA, eqs. 6, 11–12](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- grbl's dual-motor code aborts homing "to prevent the homing cycle from racking the dual axis, when one limit triggers before the other due to switch failure or noise" — [grbl config.h, DUAL_AXIS section](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- LinuxCNC disallows joint-mode jogging of joints that have a negative HOME_SEQUENCE, which is its tandem/gantry mechanism, so the two sides of one axis cannot be moved apart — [LinuxCNC INI homing docs](https://linuxcnc.org/docs/html/config/ini-homing.html)
- Stepcraft's D-series Performance Kit adds "electronic encoding on each motor". This "ensures that the gantry is always synchronized and will immediately stop in the event of lost steps", and the machine then re-references to realign the gantry — [Stepcraft Performance Kit D.600](https://shop.stepcraft.us/shop/11571-performance-kit-for-d-600-202965)
- Forum (Sienci): LongMill users report the gantry going out of square after "movements which exceeded the motors' force", and fix it by turning the lead screws by hand against the front stops — [Sienci forum](https://forum.sienci.com/t/lining-up-y-axis-lead-screws-in-sync/3652) (search-summary level, forum)

### Inferences
- Racking falls into two classes, and they need different checks. The **elastic** class covers the off-centre cut, off-centre acceleration and friction differences. It is a static or dynamic yaw deflection, θ = M_z/K_yaw, which disappears when the load does. The **kinematic** class covers lost steps, a stall, a slipping coupling, a set-screw on a flat, or one homing switch firing early. Here a lead Δ is imposed on the frame and stays until re-homing. The elastic class belongs in the stiffness budget. The kinematic class needs a synchronisation and "fight" check (§4).
- A single lost full step is already a large lead (derived from 200 steps/rev): 25 µm on a 5 mm-lead screw, 50 µm on a 10 mm lead and **200 µm on a GT2 belt with a 20-tooth pulley (40 mm/rev)**. A 1/8 microstep is 3.1, 6.2 and 25 µm respectively.
- Two motors wired to one driver (series or parallel) receive the same step stream but have no independent correction. Any step one motor loses is never recovered until the gantry is squared by hand or by homing against stops. That is the failure the Sienci forum reports describe. Independent drivers with a switch on each side (grbl, MASSO, LinuxCNC, V1 Marlin) restore squareness at every homing cycle but not mid-job. Only per-motor encoders (Stepcraft) catch the error mid-job.

### Gaps
- I found no manufacturer data on how much friction differs between the two sides of a hobby router: V-wheel eccentric preload versus sealed blocks, or one side greased and the other dry. Rails alone are small: Hiwin gives μ ≈ 0.004 and about 0.6 N of seal drag per MGN12 block (from the drive-parts report). V-wheel friction is unquantified.
- Thermal racking (one side warmer, so one screw grows) is named by Xie & Wang. I found no numbers for desktop machines.

## 2. The yaw moment and the force each side's drive sees

### Takeaway
For a gantry that is stiff in yaw and driven at both ends, statics alone gives each drive's share by the lever rule. Each side carries half the symmetric mass plus a fraction (W/2 ± x)/W of the off-centre carriage's inertia and of the cutting force. At x = 250 mm on a 600 mm gantry, the near drive sees **64% of the moving mass and 92% of a Y cutting force**. Charging each motor the whole 15 kg overstates the inertial load by 1.57×. Charging it the whole cutting force is nearly right for the near side and 12× too high for the far side. When the drives are soft (belts) and the frame–rail chain is stiff, the rails take part of the yaw moment and the near drive sees less than the lever rule gives.

### Cited Findings
- Xie & Wang give the dual-drive gantry dynamics with the centroid C at distances l1 and l2 from the two motors (L = l1 + l2): M·ÿ_C = f1 + f2 − B_t·ẏ_C + C·α̇ and J·α̈ = −f1·l1 + f2·l2 + C·ẏ_C − B_α·α̇ − K_α·α. Here **α = (y2 − y1)/L** and y_C = (l2/L)·y1 + (l1/L)·y2 — [Xie & Wang 2022, eqs. 1–6](https://doi.org/10.3390/e24081153)
- Their yaw inertia depends on where the load sits: J = M·L²/12 + M·(L/2 − l1)², which expands to **J = (M/3)·(l1² − l1·l2 + l2²)**. "The movement of M_l will cause a change in centroid C... resulting in the unbalanced load of the Y1 and Y2 motors" — [Xie & Wang 2022, eqs. 3–4](https://doi.org/10.3390/e24081153)
- Their test stage has a 25 kg crossbeam (including a 10 kg load), a 0.8 m beam, 5 N·m·s damping per side, motors of 61 N/A, and a "stiffness of joint between crossbeam and rails" K_α = 52,520 (printed with units of N/m; by its role in the yaw equation it is a rotational stiffness in N·m/rad). They linearised at l1 = 0.2 m, l2 = 0.6 m — [Xie & Wang 2022, Table 1](https://doi.org/10.3390/e24081153)
- Yuan et al. use J(x̄_m) = J0 + M_e·x̄_m², with **J0 = L²(M1 + M2) + M_n(L² + w_N²)/3 + M_e·d²**. Here L is the beam's half-length, w_N its half-width, M1 and M2 the side drives' masses, M_n the beam's mass, M_e the head's mass and d the head's offset from the beam axis. Measured anti-resonance moved from about 47 Hz to 45 Hz as the head travelled 0.66 m along a 1.5 m beam — [Yuan et al. 2019, eq. 12 and §III](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- Slocum: the centre of mass "is the point at which when a force is applied, an object undergoes only linear acceleration and thus has no angular acceleration component" — [Slocum Topic 3, p. 3-29](https://ocw.mit.edu/courses/2-75-precision-machine-design-fall-2001/78ed54010cbeebb5a27af05d734a26ad_topic3fundamentalprinciples.pdf)

### Inferences (formulas and worked numbers, derived)
- **Lever rule (rigid yaw, both drives holding).** Measure x from the beam's centre toward side 2. Then
  F_2 = [m_b,2 + m_c·(W/2 + x)/W]·a + F_y·(W/2 + x)/W + μ·N_2 + S_2
  F_1 = [m_b,1 + m_c·(W/2 − x)/W]·a + F_y·(W/2 − x)/W + μ·N_1 + S_1
  where m_b,i is the symmetric mass on side i (half of m_b when symmetric) and S is seal drag. This is Xie & Wang's eqs. 5–6 with α̈ = 0 and K_α·α = 0: f1·l1 = f2·l2 and f1 + f2 = M·a.
- **Worked example.** Near side at x = +250 mm: 5 + 5·(550/600) = **9.58 kg (63.9%)**; far side 5.42 kg (36.1%). At 1 m/s² that is 9.6 N and 5.4 N, against 15 N each in aicad's current model. A 50 N Y cut at x = 250 splits **45.8 N near and 4.2 N far**. Friction (μ = 0.004 × 147 N) plus seal drag (4 × 0.6 N) adds about 3 N in total, split by weight. Near-side total at 1 m/s² with the cut: about 57 N.
- **Yaw moment about the gantry centre:** M_z = (m_c·a + F_y)·x + (F_fr,2 − F_fr,1)·W/2. Example: (5·1 + 50)·0.25 = **13.75 N·m**, which the drives would carry as a couple ΔF = M_z/W = 22.9 N.
- **When the yaw is not rigid.** The two drives (axial stiffness k_d each, at ±W/2) and the frame–rail chain (racking stiffness k_rack, §3) share M_z in proportion to their yaw stiffnesses: K_drives = k_d·W²/2 and K_frame = k_rack·W². The drives' share is (k_d/2)/(k_d/2 + k_rack). For the example frames:
  - a ball screw (k_d ≈ 15 N/µm, drive-parts report) carries 88–100% of M_z, so the lever rule holds;
  - a 9 mm GT2 belt (EA ≈ 25.4 kN, from the belts report; spans 2 × 0.35 m gives k_d ≈ 0.145 N/µm) carries only **7%** with a stiff welded- or plate-type frame, and the blocks take the rest as lateral forces. It carries 72% with a bracket-jointed frame.
  - The lever rule therefore bounds the near-side drive force from above only when the frame is soft. When the frame is stiff, the "missing" share goes into the rails (§3).
- **Yaw inertia for the example** (Yuan's form, assuming side carriages M1 = M2 = 2 kg, beam M_n = 6 kg, L = 0.3 m, w_N = 0.04 m, head 5 kg): J0 = 0.543 kg·m² and J(x = 0.25) = **0.856 kg·m²** (+58%). The yaw mode therefore drops by about 20% in frequency when the head moves to one end, consistent in direction with Yuan's measured 47 → 45 Hz shift.

### Gaps
- No hobby controller (grbl, grblHAL, FluidNC, Masso) documents feed-forward or force sharing between the two motors of a gantry. They all treat the second motor as a step clone. Torque-sharing control appears only in the industrial-control literature (Xie & Wang; Yuan et al.).

## 3. The gantry's yaw (racking) stiffness

### Takeaway
A lead Δ between the drives must be absorbed by a chain of springs in series, and four elements make it up. The first is the beam bending in the horizontal plane. The second is the beam-to-upright joints. The third is the uprights twisting about their vertical axis. The fourth is each side's carriage rotating against its rail, which needs two blocks spaced along Y to be stiff. The closed form is k_rack = F/Δ = **2 / (W²·c + W³/(6·E·I_z))**, where c is the per-end rotational compliance, 1/K_side + 1/K_joint + 1/K_upright. For the 600 mm example it ranges over **three orders of magnitude, from 0.004 to 2 N/µm**, depending almost entirely on the joints and on whether there are two blocks per side.

### Cited Findings
- THK's static permissible moments for HSR15 show what a second block does. One block takes M_A = M_B = **0.0805 kN·m**. "Double blocks closely contacting with each other" take **0.457 kN·m** (5.7×). Roll M_C = 0.0844 kN·m, C = 8.33 kN and C0 = 13.5 kN — [THK HSR catalogue A1-187](https://cdn.shopify.com/s/files/1/1148/4670/files/HSR_-_Catalog.pdf) (distributor-hosted copy of THK 515-2E)
- Hiwin MG series static moments: **MGN12H M0X 38.2, M0Y 36.3, M0Z 36.3 N·m** (C 3,720 N, C0 5,880 N). MGN15H: 73.5, 57.8 and 57.8 N·m — [Hiwin Linear Guideways catalogue Table 3.76](https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf). (These were read from a hiwin.de linear-guideways catalogue text; the M0X value matches what the drive-parts report cites from this catalogue.) HG15: M0X 120, M0Y = M0Z 100 N·m (from the drive-parts report's table, same catalogue)
- Hiwin publishes no tandem moment ratings. With two blocks at spacing d, a pitch or yaw moment becomes ±M/d on each block (inference recorded in the [drive-parts report](../../reports/Router%20drive%20parts%20and%20tool%20tip.md), following Hiwin's Table 2.3 geometry)
- Block stiffness inputs from the [stiffness report](../../reports/Router%20stiffness%20and%20machining%20rules.md): MGN12H radial 63 N/µm (Z0); HG15 196 N/µm (Z0); lateral ≈ 0.7 × radial (NSK and Rexroth ratios, band 0.5–1.0). Single-block angular stiffness has been estimated as k·L_b²/12 (≈ 5.4×10³ N·m/rad for an MGN12H in pitch; unverified). Four blocks under a rigid plate give **yaw K = k_lat·d² + 4·k_rz**.
- Joint stiffness inputs from the same report: one 45-series bracket ≈ 8 kN·m/rad in plane (band 5–20); one 20-series bracket ≈ 0.7 kN·m/rad (band 0.4–1.8). Out-of-plane or torsional loading of a bracket is a placeholder at 0.25× in-plane.
- Xie & Wang model the "joint between crossbeam and rails" as a single equivalent spring K_α, because "both joints are subjected to the same angle". They justify it by "the low rigidity of the sliding block ball's bearing relative to the joint part" — [Xie & Wang 2022, §2.1.1](https://doi.org/10.3390/e24081153)
- Yuan et al. include a torsional spring k_r on the yaw angle and a linear spring k_s (potential P = k_r·θ² + k_s·L²(1 − cos θ)). They identify k_r from frequency response rather than computing it — [Yuan et al. 2019, §II-B and §III](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)

### Inferences (derived; formula verified against a beam stiffness matrix to machine precision)
- **Derivation.** Impose a lead Δ = y2 − y1. The drives exert a couple F at lever W, so each end carries M = F·W/2 (antisymmetric). Each side rotates M·c against its rails and joints. The beam, in double curvature, adds M·W²/(6EI). Hence Δ = M·(W·c + W²/(6EI)) and **k_rack = 2/(W²c + W³/(6EI))**. Limits: with rigid ends k = 12EI/W³ (fixed-guided beam); with a rigid beam k = 2/(W²c).
- **Per-side rail term.** K_side = k_lat·d²/2 + 2·k_rz for two blocks spaced d along Y, and K_side ≈ k_rz for one block.
  - MGN12H, two blocks at d = 100 mm: 44·10⁶·0.01/2 + 2·3.8·10³ ≈ **2.3×10⁵ N·m/rad**
  - MGN12H, two blocks at d = 60 mm: 8.7×10⁴
  - MGN12H, one block: **≈ 3.8×10³** (60× softer than two blocks at 100 mm)
  - HGH15, two blocks at d = 100 mm: **7.2×10⁵**
- **Upright torsion.** The beam sits on uprights of height h, so the yaw moment travels down them as torsion about the vertical axis: K_up = G·J/h with J ≈ b·t³/3·(1 − 0.63t/b). A 12 mm aluminium side plate, 150 mm wide in Y and 150 mm tall, gives J ≈ 82,000 mm⁴ and **K_up ≈ 1.4×10⁴ N·m/rad**. That is 16× softer than the MGN rail pair. A "low" gantry, with the beam bolted directly to the carriage plates, removes this term.
- **Beam term.** I_z is the second moment about the vertical axis, so the beam's depth in Y is what counts.
  - 80×80×4 aluminium box: I_z = 1.17×10⁶ mm⁴, giving 12EI/W³ = 4.5 N/µm on its own
  - 40 (Y) × 80 (Z) × 3 tube: 1.8×10⁵ mm⁴ (6× softer)
  - The same tube laid flat, 80 in Y: 5.6×10⁵ mm⁴
- **k_rack for the 600 mm example** (E = 69 GPa, G = 26 GPa):

| Frame | k_rack (N/µm) |
|---|---|
| Rigid joints, low gantry, 80 box, MGN12H ×2 at 100 | 0.99 |
| Same with HGH15 ×2 | 2.1 |
| Same, but 40-deep tube | 0.45 |
| Rigid joints, 12 mm plate uprights, box, MGN ×2 | 0.073 |
| 45-series bracket (8 kN·m/rad), plate uprights, MGN ×2 | 0.028 |
| One MGN12H per side, otherwise rigid | 0.021 |
| 20-series bracket (0.7 kN·m/rad), plate uprights | 0.0037 |

- **Total yaw stiffness** with the drives: K_yaw = W²·(k_d/2 + k_rack). Natural frequency f = (1/2π)·√(K_yaw/J).
  - Belt drive with the bracket frame: K_yaw = 3.6×10⁴ N·m/rad, **f ≈ 33 Hz**. The 13.75 N·m example moment yaws it 0.38 mrad: a 0.23 mm lead across 600 mm and 95 µm of Y error at a tool 250 mm off centre.
  - Belt drive with the rigid frame: 3.8×10⁵ N·m/rad, 106 Hz, 9 µm at the tool.
  - Screw drive with either frame: about 2.7–3.1×10⁶ N·m/rad, about 280–300 Hz, about 1 µm.
  - Cross-check: Xie & Wang's identified K_α of 5.3×10⁴ for an industrial 0.8 m linear-motor gantry falls in the same decade as the bracket-jointed estimate.
- **One versus two blocks per side.** With one block per side, the rails contribute almost nothing to yaw (k_rz only). The drives alone hold squareness, and any lead turns straight into a squareness error rather than a block load. With two blocks, the rails hold the sides square, so any lead must be fought through the frame (see §4).
- **Block spacing d.** K_side grows with d². Doubling d quadruples the rails' grip on squareness. That is good for tool-tip pitch (the stiffness report) and for elastic yaw. It is bad for tolerance to desynchronised drives, because the same lead then produces 4× the fight.

### Gaps
- No maker publishes angular (yaw) stiffness for a single block, nor tandem-block moment ratings at arbitrary spacing (Hiwin gives none; THK gives only "closely contacting"). k_rz is a geometric estimate.
- I found no measured in-plane (yaw) stiffness for a beam-to-upright joint of the plate-and-bolts type used on Shapeoko, LongMill or Onefinity side plates. The 45-series bracket value is the nearest test-anchored number, and it is for brackets.
- T-slot sections were not traced here. A 40×80 extrusion's I_z should come from the supplier's table, or from BRepGProp on the profile, rather than from my thin-wall tube approximation.

## 4. How far one side may lead before the blocks bind

### Takeaway
The rail-to-rail parallelism allowance is the right yardstick for the block-pair misalignment that racking creates. **It is not a limit on the lead itself**, because yawing a rigid gantry changes the rail-to-rail width only to second order (W·(1 − cos θ) ≈ 0.003 µm at 0.1 mrad). Treat each side's block pair like Hiwin's two-rail table, so that misalignment θ·d ≤ P. With a stiff frame, MGN12 Z0 rails reach that limit at about **70 µm of lead** (HG15: about 280 µm, because its P is larger). That is less than one full step of a GT2 belt drive. With a bracket-jointed frame the same limit takes 2.5 mm or more of lead, so the frame absorbs the lead as a squareness error and the blocks never bind. If one side jams, a screw drive can push MGN12 blocks below a static safety factor of 2, while a belt drive cannot.

### Cited Findings
- Hiwin's rail-to-rail parallelism allowance P (µm) is 9 (Z0) / 5 (Z1) for MG12; 10 / 6 for MG15; 25 / 18 (Z0 / ZA) for HG15; and 25 / 20 for HG20. The height-difference allowance is S1 = a·K with K = 1.0×10⁻⁴ / 0.24×10⁻⁴ (MG12), 1.2×10⁻⁴ / 0.40×10⁻⁴ (MG15) and 2.6×10⁻⁴ / 1.7×10⁻⁴ (HG15, HG20), where a is the rail spacing — [drive-parts report table](../../reports/Router%20drive%20parts%20and%20tool%20tip.md), citing [Hiwin MG 2022 Tables 3.88–3.91](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf) and [Hiwin HG 2023 Tables 3.16–3.18](https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf)
- THK states that its two-rail parallelism allowances are "values that will not affect the service life in normal operation", and that vertical-level allowances are "proportional to the axis-to-axis distances" — [THK catalog excerpt (DirectIndustry)](https://pdf.directindustry.com/pdf/thk/model-hr-separate-type/328-256181.html) (search-summary level; THK's HSR table on page A1-450/452 could not be retrieved, see Gaps)
- THK's running parallelism for a Normal-grade rail is 11 µm for rail lengths of 500–630 mm and 12 µm for 630–800 mm (Table 15). THK warns that "if it is mounted on a less rigid base such as an aluminum base, the curve of the rail will affect the accuracy of the machine". Its accuracy-grade guide lists woodworking machines under the Normal, H and P grades — [THK A1-76 to A1-78](https://tech.thk.com/en/products/pdf/en_a01_076.pdf)
- Preload acts up to about 2.8 × P0, after which one row unloads. Hiwin's MGN Z1 preload is ≤ 0.02·C (≈ 75 N for MGN12H). Static safety fS = C0/P should be 1.25–3 for normal loads and 3–5 under vibration — [stiffness report](../../reports/Router%20stiffness%20and%20machining%20rules.md) and [drive-parts report](../../reports/Router%20drive%20parts%20and%20tool%20tip.md), citing THK B0-13 and Hiwin 2024 §2.3
- Yuan et al. constrain the yaw angle in their controller to θ_max = 0.0025 rad on a 1.5 m-beam laser machine, with a 0.5 mm X error bound — [Yuan et al. 2019, §V](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- The grbl dual-axis homing abort distance is 5% of the other axis's max travel, clamped to 2.5–25 mm — [grbl config.h](https://github.com/gnea/grbl/blob/master/grbl/config.h)

### Inferences (derived)
- **Bind criterion per side (two blocks at d).** Elastic misalignment of the block pair θ_side·d ≤ P, i.e. side moment M ≤ K_side·P/d. Equivalently, the lateral load per block M/d should stay within the preloaded range, about 2.8·P0, and well below C0/fS.
  - MGN12H Z0, d = 100 mm: θ = 9×10⁻⁵ rad, **M = 20.5 N·m**, about 205 N lateral per block (just inside a Z1 block's ≈ 210 N preloaded range), fight force between drives F = 2M/W = 68 N.
  - HGH15 Z0: θ = 2.5×10⁻⁴, M = 180 N·m, 1.8 kN per block, F = 600 N.
- **Lead needed to reach the limit**, Δ = F/k_rack, for the frames in §3:

| Frame | Lead to reach the limit |
|---|---|
| Rigid, low gantry, 80 box, MGN ×2 | **69 µm** |
| Rigid, HG15 ×2 | 284 µm |
| Rigid, 40-deep tube | 151 µm |
| Rigid joints, plate uprights | 0.94 mm |
| 45-series brackets, plate uprights | 2.5 mm |
| 20-series brackets | 18 mm (the frame folds long before) |

- With one block per side the pair criterion does not apply. Use M ≤ M0Z/fS instead: 36.3/3 ≈ 12 N·m, giving F = 40 N and a lead of about 1.9 mm with the 0.021 N/µm frame. Such a gantry simply goes out of square.
- **Consequence.** On a stiff frame (milled plates, closed beam, two blocks per side), a single lost full step of a belt drive (200 µm) exceeds the binding lead, and a few lost steps of a 5 mm screw (25 µm each) do too. Such machines need drives that cannot desynchronise: independent drivers, auto-squaring homing and ideally encoders. On a bracket-jointed hobby frame the blocks are safe, but the same lead appears as squareness error: 2.5 mm over 600 mm is 4 mrad.
- **Jammed-side fight** (one side stalls while the other motor keeps pushing; 1.0 N·m motor torque as a round example):
  - Belt, GT2 20T: F = T/r = 157 N. Side moment 47 N·m, 471 N per block at d = 100 mm, C0/P = 12 on MGN12H, harmless. The frame racks 0.16 mm (rigid) to 5.7 mm (brackets) before the belt motor stalls.
  - Screw, 5 mm lead, η = 0.9: F = 2π·T·η/l = 1.13 kN. Side moment 339 N·m, **3.4 kN per block, so C0/P = 1.7 on MGN12H** (below the 3–5 recommended under vibration) and 6.9 on HG15. Screw-driven gantries on MGN12 therefore need either the fight force limited (current or torque limit, stall detection) or larger blocks.
- **Height difference across the gantry** (a = W = 600 mm): MG12 Z0 60 µm, Z1 14 µm; HG15 Z0 156 µm, ZA 102 µm. Racking does not change these, but they are the frame-build tolerance for the two Y rails, alongside parallelism P (9–25 µm over the whole stroke). Both are far tighter than the 0.2–1.5 mm flatness of printed parts quoted in the drive-parts report.
- **Width change from non-parallel rails** (distinct from racking): a gantry's X compliance absorbs a rail-parallelism error e with a force k_X·e. Taking 12 mm plate uprights 150 mm tall as cantilevers in series with the block pairs, k_X is about 0.65 N/µm, so 25 µm costs about 16 N. A compliant upright is the reason hobby gantries tolerate imperfect rail parallelism.

### Gaps
- THK's HSR "Error allowance in the parallelism (P) between two rails" and "vertical level (X)" tables (General Catalog, "Permissible Error of the Mounting Surface", A1-450/452 depending on edition) could not be retrieved. The tech.thk.com per-page PDFs for the current edition did not contain them. I scanned pages 440–600 and found no hit.
- No maker states a "binding lead" for a gantry. The θ·d ≤ P criterion is my analogy between a block pair on one rail and Hiwin's two-rail table, and it needs a test (dial indicators on both sides while offsetting one drive by known steps).

## 5. Squareness tolerances and how controllers hold them

### Takeaway
Machine-tool standards hold X–Y squareness to **0.02 mm per 500 mm (40 µrad)**. That is about 24 µm of lead across a 600 mm gantry. Hobby makers and their users work two orders of magnitude looser: auto-squaring tolerances of about 1–2 mm of diagonal error, and "1/32 in on the diagonals" counted as good on forums, which is about 0.9 mrad or 0.56 mm of lead at 600 × 600. Every hobby controller squares the same way: independent switches per motor, each side stopping at its own switch, then a per-side offset to trim.

### Cited Findings
- ISO 10791-1:1998 (reprinted as IS 15250 Part 1:2002), test G7, "Checking of squareness between the Y-axis motion and the X-axis motion": tolerance **0,02 for a measuring length of 500**, measured with a straightedge or surface plate, square and dial gauge — [IS 15250 (Part 1) / ISO 10791-1, §4.3](https://tenders.bhel.com/sites/default/files/ISO_Test_Chart_56350-2021-01-27-10%3A02%3A45.pdf) (tender copy; standard is horizontal-spindle machining centres)
- grbl 1.1h: a dual motor is "efficiently mirrored to a dedicated set of step and direction pins", and with switches set up correctly "Grbl will self-square the gantry". The abort distance is 5% of the other axis's travel, clamped to 2.5–25 mm — [grbl v1.1h release notes](https://github.com/gnea/grbl/releases/tag/v1.1h.20190825); [grbl config.h](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- MASSO: "The relative position of the two sensors determines the squareness of the axis. Squaring is best done by physically adjusting one sensor relative to the other." Pull-off differences are for "minor squaring corrections only", because that method forces the axis out of square and back on every homing cycle — [MASSO homing guide](https://docs.masso.com.au/quick-start-guides/homing)
- V1 Engineering: dual-endstop firmware squares the axis, "then do[es] it again slower". M666 sets per-motor offsets (e.g. "M666 X0.72"). Repeatability is "on the order of your endstops resolution". If the measured error is more than two millimetres, users should move the endstop blocks rather than compensate in software — [V1 Engineering dual endstops](https://docs.v1e.com/electronics/dual-endstops/)
- LinuxCNC: a negative HOME_SEQUENCE makes tandem joints "synchronize the final move". HOME_OFFSET is per joint, which is how a one-time squaring correction is entered — [LinuxCNC INI homing](https://linuxcnc.org/docs/html/config/ini-homing.html); offset-for-squaring usage per [LinuxCNC forum](https://www.forum.linuxcnc.org/39-pncconf/40131-square-gantry-without-customizing-ini) (forum)
- Forum (Carbide 3D community): 1/32 in on diagonal measurements is "pretty good"; users report 1/16 to 1/32 in — [Carbide 3D community](https://community.carbide3d.com/t/tolerance-in-squaring-machine-during-initial-assembly/77443) (forum, search-summary level)
- Forum (Avid CNC): CNC12's auto-squaring raises an error when the gantry is more than 0.500 in out of square during the squaring step — [Avid CNC forum](https://forum.avidcnc.com/t/seeing-an-error-stating-the-gantry-is-over-0-500-inches-out-of-square-during-squaring-step/4725) (forum)
- Forum (Onefinity): get the physical end stops within about a millimetre of square, then fine-tune in software so the machine squares itself while homing — [Onefinity forum](https://forum.onefinitycnc.com/t/is-it-possible-to-tram-x-y-squareness-with-fixed-feet/7486) (forum, search-summary level)

### Inferences (derived)
- Convert a diagonal difference δ on an a × b rectangle to a squareness angle with γ ≈ δ·√(a² + b²)/(2ab). At 600 × 600:
  - 1/32 in → 0.94 mrad, which is 0.56 mm of lead at W = 600
  - 1/16 in → 1.9 mrad (1.1 mm)
  - V1's 2 mm → 2.4 mrad (1.4 mm)
  - Avid's 0.5 in alarm → 15 mrad (9 mm)
  - ISO 0.02/500 → 0.04 mrad (24 µm)
- Suggested tiers for an aicad check: "industrial" ≤ 0.04 mrad (ISO 10791 G7); "good hobby" ≤ 1 mrad (forum 1/32 in); "needs work" > 2.4 mrad (V1's threshold for moving the endstops). The squaring repeatability a homing switch can deliver is the switch's own repeatability, so the switch type sets which tier is reachable.
- On a stiff frame (§4) the ISO tier is about the same size as the blocks' binding lead (24 µm against 69 µm). On a hobby frame the squareness tier, not block binding, is what limits the lead.

### Gaps
- No hobby maker publishes a numeric squareness specification in its own documentation; Carbide 3D, Sienci and Onefinity figures come only from forums. Avid's 0.5 in threshold is from a forum thread, not from CNC12's manual.
- FluidNC and grblHAL squaring parameters (per-motor pull-off, $-settings for the fail distance) were seen only in search summaries and are not cited.

## 6. Design rules

### Takeaway
Drive a gantry at both ends (two motors, or one motor with a cross shaft). Slocum's bearing-spacing rule (spacing along the travel ≥ 1:1, ideally 2:1, of the width) cannot be met by a 600 mm gantry driven from one side. Put the drive line close to the centres of mass and friction. Make the gantry stiff in the horizontal plane only to the extent that the drives' synchronisation can keep up. Pair a stiff frame with two blocks per side, independent drivers, auto-squaring and some fight limit. A cross shaft is torsionally stiff enough for belts at desktop widths. Its cost is that squareness is set once by hand, with no homing correction.

### Cited Findings
- Slocum on bearings: the greater the ratio of longitudinal to lateral bearing spacing, "the smoother the motion will be and the less the chance of walking (yaw error)". Design first for about 2:1; "for the space conscious", 1.618:1; "the minimum length to width ratio is 1:1 to minimize yaw error"; and higher speed needs a higher ratio — [Slocum Topic 3, p. 3-6](https://ocw.mit.edu/courses/2-75-precision-machine-design-fall-2001/78ed54010cbeebb5a27af05d734a26ad_topic3fundamentalprinciples.pdf)
- Slocum, Saint-Venant for linear bearings: L/D > 1, 1.6:1 "very good", 3:1 "super ideal". "Wide drawers guided at the outside edges can jam", while those "guided by a central runner do not!" — [Slocum Topic 3, p. 3-3](https://ocw.mit.edu/courses/2-75-precision-machine-design-fall-2001/78ed54010cbeebb5a27af05d734a26ad_topic3fundamentalprinciples.pdf)
- PBC Linear's "binding ratio" is "the maximum ratio of moment-arm distance to bearing length that will not bind". Its quoted pairs are μ = 0.001 → 500:1, μ = 0.1–0.25 → the common 2:1, and μ = 0.5 → about 1:1. The author says the rule "applies to all linear motion systems, not just plain bearings" — [Schroeder (PBC Linear), Machine Design](https://www.machinedesign.com/motion-control/linear-bearings-understanding-21-ratio-and-how-overcome-stick-slip-phenomenon). A search summary drawn from Design World and LinearMotionTips pages instead gives 0.10 → 5:1, a mild conflict with "0.1–0.25 → 2:1" ([LinearMotionTips](https://www.linearmotiontips.com/can-plain-bearings-be-used-for-cantilevered-loads/); search-summary level, exact page not verified). PBC's own white paper frames the rule around plain bearings — [PBC Linear](https://pbclinear.com/blogs/blog/white-paper-demystifying-the-2-1-ratio)
- grbl supports a dual motor only on X or Y, as a mirrored step stream, and warns that motors running in opposite directions "can cause serious damage to your machine" — [grbl config.h](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- Stepcraft upgraded its D-series to dual Y drivers with per-motor encoding, the Q-series gantry system, and gained 40% Y speed (70 mm/s) — [Stepcraft Performance Kit](https://shop.stepcraft.us/shop/11571-performance-kit-for-d-600-202965)
- Forum claims on single versus dual drive:
  - a single motor with a cross shaft mechanically synchronises both sides;
  - dual motors give per-side tuning, double the torque and "separate home switches to force the gantry to square";
  - one builder running three dual-drive tables and one single-drive router reports that the single-drive table racks under heavier cuts.

  Sources: [usinages.com](https://www.usinages.com/threads/cnc-portique-1-ou-2-vab-sur-laxe-x.57657/?amp=1) and [CNCArena racking thread](https://en.cncarena.com/forum/thread/243845-racking-question/) (forums, search-summary level)

### Inferences (derived)
- **The binding ratio as a formula.** PBC's pairs fit D/L ≤ 1/(2μ): 0.25 gives 2, 0.1 gives 5, 0.5 gives 1, 0.001 gives 500. The WebFetch extraction rendered the equation as "μ/2", which contradicts the article's own numbers, so trust the pairs. For ball rails, μ = 0.002–0.004 (THK, Hiwin) gives 125–250:1, so friction jamming of a side-driven gantry on ball rails is not the limit. The limits are Slocum's yaw-error rule and elastic yaw, θ = M/K_yaw. Friction jamming remains a real risk for plain bushings and printed sliding guides.
- **The width-to-spacing ratio for a single-side drive.** At W = 600, Slocum's 1:1 minimum would need Y blocks 600 mm apart on each side, which is impossible on a 300–1000 mm travel machine. A gantry must therefore be driven at both ends, or through its centre of mass (a central screw, which is used on small 3018-class machines). For the two-ended drive, d sets K_side (§3) rather than a binding ratio. Pick d by the tip-pitch budget (stiffness report), then check the fight from §4.
- **Cross-shaft stiffness.** Compare k_θ = G·J/L, referred to the linear axis as k_θ/r², with the belt.
  - 10 mm steel shaft, 650 mm long: k_θ = 120 N·m/rad. At a GT2 20T pulley (r = 6.37 mm) that is **3.0 N/µm**, 20× stiffer than the 9 mm belt itself (0.145 N/µm). Wind-up at 0.5 N·m is 27 µm at the belt.
  - 8 mm shaft: 1.2 N/µm, 65 µm at 0.5 N·m.
  - On a 5 mm-lead screw the same 10 mm shaft refers to 189 N/µm.
  - So a cross shaft is not the soft link at desktop widths. The disadvantage is that squareness is set by hand at assembly: no per-side homing correction, no recovery from a slipped set-screw on either pulley. Torsional resonance of a long shaft was not researched.
- **Two motors.** They give twice the thrust and per-side homing squareness, but they add the §4 risk: kinematic desync that is only corrected at homing. A belt-driven pair is fight-safe (157 N cannot hurt the blocks) but not square-safe. A screw-driven pair is square-safe after homing, but a one-side jam can overload MGN12 blocks.
- **Stiff beam versus torsion tube.** Yaw racking loads the beam in horizontal-plane bending (I_z, the beam's depth in Y) and the beam-to-upright joints in in-plane rotation, not in torsion. A torsion tube's closed section helps the tool-tip pitch path (the Y cutting force acts below the beam axis, which the stiffness report covers). It also happens to have a large I_z. The joint and upright-torsion terms dominate the yaw chain in every hobby case computed here: joints 0.7–8 kN·m/rad and plate uprights 1.4×10⁴, against a beam equivalent of order 10⁵–10⁶. Joints are therefore the first place to spend stiffness. A 40 × 80 beam laid with 80 mm along Y has 3× the I_z of the same beam standing up.
- **Rules for an aicad check** (proposed; each follows from the above):
  1. Charge each side's drive its lever-rule share of mass and of the cutting force at the worst carriage position, not the whole gantry.
  2. Compute k_rack and K_yaw from the chain (beam I_z, joints, upright torsion, rail pair). Report the elastic yaw lead and tool error for the off-centre cut, plus f_yaw = √(K_yaw/J(x))/2π.
  3. Report the binding lead Δ_bind = (2·K_side·P/(d·W))/k_rack and compare it with one full step of each drive and with the controller's squaring capability. Flag when one full step exceeds Δ_bind, or when the drives share one driver.
  4. Compute the jammed-side fight F_max = motor thrust and the resulting per-block load against C0/fS (3–5), with the frame's rack at that force.
  5. Report squareness tiers by homing method: 0.04 mrad ISO, about 1 mrad good hobby, > 2.4 mrad poor.

### Gaps
- No primary maker document explains why a maker chose dual motors over a cross shaft. Evidence is forums plus Stepcraft's upgrade path. Carbide 3D, Sienci, Onefinity, Avid, PrintNC and LowRider design rationales were not found in their own documentation (another researcher's `maker_designs.md` in this folder may cover them).
- No source gives a torsional-resonance limit for cross shafts on routers.
- The gantry-width to Y-block-spacing ratio for **dual-driven** gantries has no published rule. Slocum's 1:1–2:1 rule is for a carriage driven at one point.
