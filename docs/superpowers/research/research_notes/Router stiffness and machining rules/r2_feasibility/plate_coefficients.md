# R2 feasibility: the plate, lever, roll and torsion numbers §11 pins

Topic: the plate and lever numbers the R2 spec (`docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md`, §3 "Plates" and §11 "Units") pins but had not yet checked against a primary source. This is part of the spec's §8 task 1, "measure first".

Scratch scripts and their saved outputs are in `r2_feasibility/probes/plate_coefficients/`. Run each one with:

```
cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<probes>/<script>.py" [args]
```

| script | what it does | output |
|---|---|---|
| `bfs_plate_fe.py 16 32 64 128` | a conforming Bogner–Fox–Schmit (C1 bicubic) Kirchhoff plate FE: SSSS, SSFF and the corner-supported square, under uniform and centre point loads | `bfs_plate_fe.out.txt` (73 s) |
| `bfs_plate_moments.py` | the same element: moments at the centre and mid-edge, and supports inset to 0.8a | `bfs_plate_moments.out.txt` (31 s) |
| `nu_sweep_two_methods.py` | the research's own Legendre Ritz (imported unchanged) against the FE for ν = 0…0.4, plus the Ritz's convergence under a point load | `nu_sweep_two_methods.out.txt` (12 s) |
| `lever_roll_torsion.py` | Røsjordet & Hovland Eqs. 4–6, MGN12H roll and pitch, item 40×40 torsion, the twin beams (stdlib only) | `lever_roll_torsion.out.txt` |

No OpenCascade was used, so there is no OCCT misbehaviour to record. All the work is numpy/scipy.

Notation: w = α·q·a⁴/D for a uniform load q, and w = β·P·a²/D for a centre point load P. Here a is the full side (for SSFF, the full span between the simply supported edges) and D = E·t³/(12(1−ν²)).

## Verdicts

| § | number as the spec pins it | verdict | value and source |
|---|---|---|---|
| §3, §11 | corner-supported square, **0.0255** q·a⁴/D, "own Ritz, not yet checked against Timoshenko §49" | **confirmed** for a uniform load at ν = 0.3 | **0.025507** (computed by two independent methods that agree to 6 digits). Timoshenko & Woinowsky-Krieger §49, Table 48 (p. 220) gives **0.0257 at ν = 0.25**; the FE gives 0.025669 there. The book's ν = 0.3 figure, **0.0249** (which it attributes to Marcus 1932), is **2.4% low** and must not be used (see Q1). |
| §3 | the same plate under a centre point load (the research's 0.0391 P·a²/D) | **confirmed** | **0.039142** P·a²/D (quoted: Li et al. 2015, Table 1, ν = 0.3; their ABAQUS run gives 0.039140 and Rajaiah & Rao 1978 give 0.039135). The FE gives 0.039142. The research's Ritz gives 0.03906 (0.2% low, slow convergence under a point load). |
| §3, §11 | Batista's **0.00406** | **confirmed** | **0.00406235** q·a⁴/D: SSSS square, uniform load, independent of ν (quoted: Batista Table 2a; Timoshenko Table 8 gives 0.00406). The FE gives 0.0040624. |
| §3, §11 | Batista's **0.01309** | **confirmed** | **0.01309368** q·a⁴/D: square with x = 0 and a simply supported and the other two edges free (SSFF), uniform load, ν = 0.3, at the centre (quoted: Batista Table 4a; Timoshenko Table 47, §48, gives 0.01309). The FE gives 0.0130937. |
| §3 | supports inset to a 0.8a square are "about 3× stiffer" | **confirmed** | 0.008596 against 0.025507, which is **2.97×** (computed, FE; the research's Ritz gives 0.00859). |
| §3 | ×2 soft and ×0.3 stiff, "around the member's bending compliance" | **corrected (the reference needs stating)** | Against the D-strip (5/384) the ends are 1.96 and 0.312, so the band holds. aicad's members bend with E·I, not D (`kernel/members.py:219`). Against E·I the ends are **1.78 and 0.284**, so the stiff end should be **×0.28** (see Q1, band). |
| §11 | the lever: "70–120 N/µm and 3.3×10⁵ N·m/rad at a 0.24 m arm give 2.9–5.4 N/µm" | **corrected** | The paper's three equations use two arms from its Fig. 14 (**Lz = 241.8 mm, Ly = 267.8 mm**) and Kθ,z = 5.2×10⁵. They give **Kx = 2.91, Ky = 5.39, Kz = 4.32 N/µm**. A single 0.24 m arm gives 5.30–5.47 N/µm, never 2.9. |
| §11 | one MGN12H's roll, **2.7×10³** N·m/rad, and **185 µm** at 50 N with the tool 100 mm off the rail | **arithmetic corrected; input unverifiable** | k·(M0X/C0)² = 63 N/µm × (6.50 mm)² = **2,659 N·m/rad**, which gives **188 µm** (the 185 came from rounding k_roll to 2.7×10³). Z1 (81 N/µm) gives 3,419 N·m/rad and 146 µm. Hiwin publishes radial rigidity only, and no maker reached publishes a block's roll stiffness. |
| §11 | 2 × 2 Z0 blocks 50 mm apart pitch **6.7 µm** with the tip 145 mm out | **confirmed** (arithmetic) | 4 × 63 N/µm × (25 mm)² = 157,500 N·m/rad, which gives **6.67 µm** (radial k for every block, own block moments ignored). |
| §11 | item 40×40, **It 1.88 cm⁴**, 400 mm, tool 150 mm below, **≈ 230 µm** at 50 N | **confirmed, with its end conditions now stated** | It = 1.88 cm⁴ (quoted: item24, 0.0.026.03). 230 µm assumes **both ends held against twist, the carriage at mid-span** (item's "Load 2", θ = T·L/(4·G·It)), **G = 26 GPa** and St Venant torsion only. item's own G = 25 GPa gives **239 µm**. A 400 mm cantilever ("Load 1") gives 921–957 µm. item states its torsion angles can be up to 15% off. |
| §3, §11 | twin 40×40s 100 mm apart, **8–31 µm** | **corrected** | 7.8–31.1 µm counts only the differential-bending couple. Each beam's own torsion acts in parallel, and the frame solver will include it, giving **7.3–24.5 µm** (fixed-fixed to simply supported ends). |

## Q1. The plate coefficients

### What Timoshenko §49 actually says

Source: Timoshenko & Woinowsky-Krieger, *Theory of Plates and Shells*, 2nd ed. (McGraw-Hill, 1959). I read §49, pp. 218–221, from the archive.org OCR text: https://archive.org/details/TheoryOfPlatesAndShells, file `TheoryOfPlatesAndShellsS.timoshenko2ndEdition_djvu.txt`.

- §49 covers a square plate on four edge beams that rest on rigid corner supports, under a uniform load. It is Galerkin's series, truncated to **four terms** (n = 1, 3, 5, 7).
- Table 48 is at **ν = 0.25**. Its columns are w at the centre (α·q·a⁴/D), M_x = M_y at the centre and M_x at the edge midpoint (both β·q·a²). The rows run over γ = EI/(aD) of the edge beams:

  | γ | ∞ (SSSS) | 10 | 5 | 2 | 1 | 0.5 | 0 (corners only) |
  |---|---|---|---|---|---|---|---|
  | α | 0.00406 | 0.00464 | 0.00519 | 0.00668 | 0.00873 | 0.01174 | **0.0257** |

  Its γ = 0 moments are 0.1109 at the centre and 0.1527 at the edge.
- Below the table the book says that ν has little influence on the centre values. For ν = 0.3 it gives 0.0249, 0.1090 and 0.1404 instead, citing Marcus, *Die Theorie elastischer Gewebe*, 2nd ed., 1932, p. 173.
- The book says only that the centrally loaded corner-supported plate "has also been discussed" (Marcus). It gives no deflection coefficient for a point load.
- Table 47, the SSFF plate, belongs to §48 (p. 219), not §49. Its square-plate values at ν = 0.3 are 0.01309 at the centre and 0.01509 at the free-edge midpoint. Batista's 0.01501126 and the FE's 0.0150113 show that this 0.01509 is a 0.5% misprint or approximation. Ramsay & Maunder (2016) report a separate misprint in the same table, in M_y at b/a = 0.5 ([STRUCTURE magazine](https://www.structuremag.org/article/an-error-in-timoshenkos-theory-of-plates-and-shells/)). The book's tables are a good check to 3 digits, not a 1% oracle.

### Independent computation

Measured with two independent methods. `bfs_plate_fe.py` is a conforming BFS FE, meshes 16–128, converged to 7 digits at the centre. `nu_sweep_two_methods.py` runs the research's Legendre Ritz with total degree below 22 against the FE at n = 32.

| corner-supported square, uniform q | ν = 0 | 0.1 | 0.2 | 0.25 | **0.3** | 1/3 | 0.4 |
|---|---|---|---|---|---|---|---|
| α at the centre (Ritz = FE) | 0.028204 | 0.026844 | 0.025949 | 0.025669 | **0.025507** | 0.025466 | 0.025568 |
| α at the edge midpoint | 0.017428 | 0.017180 | 0.017273 | 0.017458 | **0.017747** | 0.018006 | 0.018707 |

- At ν = 0.25 the FE gives 0.025669, which matches Table 48's 0.0257. The moments agree too: the FE's 0.1108 and 0.1521 against the table's 0.1109 and 0.1527 (`bfs_plate_moments.out.txt`).
- At ν = 0.3 the FE gives 0.025507, 0.1117 and 0.1504, against the book's 0.0249, 0.1090 and 0.1404, which are off by −2.4%, −2.4% and −6.7%.
- The centre coefficient has a shallow minimum near ν ≈ 1/3, at 0.02547. **No ν in 0…0.4 gives 0.0249**, so the book's ν = 0.3 line is not a ν effect. It is Marcus's approximate result, and it is wrong.
- The edge-moment check (FE 0.20301 against Li et al.'s 0.20299 for the point load) confirms that the FE's free edges and point supports are right.
- The research's Ritz is accurate for the uniform load (0.02551 at N = 14–22). Under a point load it creeps up slowly: 0.03892, 0.03902, 0.03906, 0.03909 and 0.03910 at N = 14, 18, 22, 26 and 30, against 0.039142. A global polynomial can't follow a point load's log-singular curvature.
- Not checked: the research's rectangular corner values (0.0798 at a × 1.5a, 0.231 at a × 2a). §11 doesn't pin them, and the FE script handles square plates only.

### Primary sources

- **0.00406235** (SSSS, uniform, any ν) and **0.01309368** (SSFF, ν = 0.3): Batista, "Uniformly loaded rectangular thin plates with symmetrical boundary conditions", [arXiv:1001.3016](https://arxiv.org/abs/1001.3016), Tables 2a and 4a. These are quad-precision Fourier series, accurate to 8 decimals. Batista's sides are a′ = 2a, and α multiplies a′⁴, so it is the full side.
- **0.039142** (corners, centre point load, ν = 0.3): Li, Wang, Tian, Wang & Li, "A unified analytic solution approach to static bending and free vibration problems of rectangular thin plates", *Sci. Rep.* 5, 17054 (2015), Table 1, read through Europe PMC's full text of PMC4660308. The value is at x = y = 0.5a with the origin at a corner. The same table gives 0.022913 at the edge midpoint, which the FE also gives.
- **The uniform-load corner coefficient at ν = 0.3:** no fetched primary source states it. Batista's dedicated paper (*IES J. A* 3(2), 2010, doi:10.1080/19373261003607907), Lim, Yao & Cui (*IES J. A* 1(2), 2008) and Lee & Ballesteros (*Int. J. Mech. Sci.* 2, 1960) are paywalled and returned 403. The value therefore rests on two independent computations that agree to 6 digits, and on Table 48's ν = 0.25 row, which they reproduce.

### The band: what it multiplies matters

Computed from the coefficients above. The two reference compliances are:
- the D-strip: a one-way strip of width a with D, 5/384 = 0.0130208 under a uniform load and 1/48 = 0.0208333 under a point load;
- the E·I beam that aicad's frame actually builds (`members.py:219` passes E, not E/(1−ν²)): the D-strip divided by (1 − ν²) = 0.91, so 0.0143086 and 0.0228938.

| plate / load | α or β | ÷ D-strip | ÷ E·I beam |
|---|---|---|---|
| corners, uniform | 0.025507 | 1.959 | 1.783 |
| corners, point | 0.039142 | 1.879 | 1.710 |
| inset 0.8a, uniform | 0.008596 | 0.660 | 0.601 |
| SSFF, uniform | 0.0130937 | 1.006 | 0.915 |
| SSSS, point (Timoshenko Table 23 gives 0.01160) | 0.011601 | 0.557 | 0.507 |
| SSSS, uniform | 0.0040624 | 0.312 | **0.284** |

The soft end, ×2, covers every case either way, and with E·I it is about 12% conservative. The stiff end, ×0.3, holds against D but sits 5% above the true SSSS ratio against E·I. The spec should therefore either say that the band multiplies the D-strip's compliance, or make the stiff end ×0.28. Table 48's γ rows are a sourced in-between for a plate on flexible rails (ν = 0.25): γ = 1 is 0.00873 and γ = 0.5 is 0.01174.

## Q2. The lever, roll and torsion numbers

### Røsjordet & Hovland

Source: [MIC 40(1) 2019, PDF](https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf), p. 18 (the ATI Omega160 stiffness and Eqs. 4–6) and p. 19 (Fig. 14, whose labels I read from the rendered page).

- The inputs are Ks,x = Ks,y = 7×10⁷ N/m, Ks,z = 1.2×10⁸ N/m, Kθ,x = Kθ,y = 3.3×10⁵ N·m/rad and Kθ,z = 5.2×10⁵ N·m/rad. The arms are Ly = 267.8 mm and Lz = 241.8 mm.
- Measured (`lever_roll_torsion.py`):
  - Kx = (1/Ks,x + Lz²/Kθ,z + Ly²/Kθ,y)⁻¹ = **2.907**
  - Ky = (1/Ks,z + Lz²/Kθ,x)⁻¹ = **5.391**
  - Kz = (1/Ks,y + Ly²/Kθ,x)⁻¹ = **4.318** N/µm
  - The paper rounds these to 2.9, 5.4 and 4.3. Back-solving its rounded values gives Lz = 241.6 mm and Ly = 268.4 mm, within 0.6 mm of the figure.
- The equations pair the axes correctly in the sensor's frame (its z runs along the spindle bracket). The x force at the tool sees two lever terms, so it is the softest direction.
- The spec's one-arm reading is wrong for 2.9. At a 0.24 m arm with Kθ = 3.3×10⁵, Ks = 70 and 120 N/µm give 5.30 and 5.47 N/µm.
- Translational-to-tip ratios are 24.1 (x), 22.3 (y) and 16.2 (z). This matches the research fact-check's 16–24×.

### MGN12H roll

- **Inputs, quoted from the [Hiwin MG 2023 catalogue](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf):** Table 3.76 gives C0 = 5,880 N, M0X = 38.2 N·m and M0Y = M0Z = 36.3 N·m. Table 3.77 gives radial rigidity 63 N/µm (Z0) and 81 N/µm (Z1).
- **Hiwin publishes radial rigidity only.** §3.5.11 has no moment rigidity table.
- **No other maker gives a number either.** NTN-SNR's catalogue defines angular rigidity (roll, pitch, yaw; [Fig. 2.19](https://ntnamericas.com/wp-content/uploads/2020/12/NTN-Automation_SNR_Linear-Guide-Catalog.pdf)) but publishes no values. IKO's explanation PDF returned HTML.
- **Recomputed:** k_roll = k·(M0X/C0)² = 63×10⁶ × (6.497×10⁻³)² = **2,659 N·m/rad**. At 50 N, h = 100 mm, F·h²/k_roll = **188 µm**, plus 0.8 µm of radial translation. Z1 gives 3,419 N·m/rad and 146 µm.
- **Verdict:** unverifiable as a stiffness. It remains a geometric estimate, and its label stays. §11 should pin 188 µm (or "185–190"), not 185.

### Carriage pitch (same bullet)

Four Z0 blocks at ±25 mm on two rails, with a rigid plate: K = Σk·x² = 157,500 N·m/rad. At 50 N with the tip 145 mm out that is **6.67 µm**, so the spec's 6.7 is confirmed. This counts radial k only and ignores the blocks' own moment stiffness and the reverse-radial softness. With k̄ = 0.85k it would be 7.8 µm.

### item 40×40 torsion

- **It, quoted from [item24, 0.0.026.03](https://www.item24.com/de-nl/profile-8-40x40-natural-2603):** It = 1.88 cm⁴, with Ix = Iy = 13.96 cm⁴, A = 9.16 cm² and 2.47 kg/m.
- **item's own rules, quoted from item's technical-data PDF** (version 02/2026, [mirror](https://www.klefinghaus.de/datasheet/DOK_DATA_profil-tech-daten_SEN_AIN_V5.pdf), "Determination of the torsion angle"):
  - "Load 1": a cantilever with the torque at its free end, θ = Mt·l/(G·It).
  - "Load 2": both ends clamped with the torque at mid-span, θ = Mt·l/(4·G·It).
  - G = 25,000 N/mm² and E ≈ 70,000 N/mm².
  - item says It was found by experiment or approximate calculation, and that real angles can differ by up to 15%.
- **Computed with T = 50 N × 150 mm = 7.5 N·m, L = 400 mm:**
  - Load 2 with G = 26 GPa: **230 µm** (0.217 N/µm). This is the research's δ = F·h²·L/(4·G·J).
  - Load 2 with item's G = 25 GPa: **239 µm**.
  - Load 1: 921 µm (G = 26 GPa) or 957 µm (G = 25 GPa).
  - With both ends held, the twist at the load point is T·x(L−x)/(G·J·L), so mid-span is the worst pose. At 100 mm and 50 mm from an upright it is 173 and 101 µm.
- **What the 230 µm assumes:** both ends held against twist (rigidly, at both uprights); the carriage at mid-span; St Venant torsion only, with no warping credit; the arm measured from the shear centre, which is the centroid of the symmetric profile; and the beam's lateral bending (another ≈ 7 µm, simply supported) left out.
- **Spec impact:** state these assumptions and G in §11. The solver's G will be E/(2(1+ν)) unless a catalogue G is passed, which is 26.5 GPa for E = 69 GPa (`members.py:219`). That gives about 225 µm, so a 230 ± 5% test fits G = 25–26.5 GPa.

### Twin beams

Computed in `lever_roll_torsion.py`, section 4: two item 40×40s 100 mm apart, coupled at mid-span by a rigid plate, with E = 69 GPa and G = 26 GPa.
- The differential-bending couple alone gives 31.1 µm with simply supported ends and 7.8 µm with fixed ends. These reproduce the research's figures.
- Adding both beams' own torsion in parallel (2 × 4·G·It/L = 9,776 N·m/rad) gives **24.5 µm and 7.3 µm**.
- The frame solver couples both paths. The §3/§11 expectation "8–31 µm" should therefore become 7.3–24.5 µm, or the test should switch off the members' torsion to match.

## What can't be answered from scratch work

- **A published uniform-load corner-supported coefficient at ν = 0.3** (Batista 2010, Lim et al. 2008, Lee & Ballesteros 1960): all paywalled, 403 on fetch. Two independent solves agree, and they agree with Table 48 at ν = 0.25, so this is a sourcing gap, not a doubt about the value.
- **A measured or maker-published roll stiffness for any size-12 miniature block:** none found. The 2.7×10³ (2,659) N·m/rad stays an estimate.
- **The research's rectangular corner values** (0.0798, 0.231): not rechecked, because §11 doesn't pin them.

## Checker

An adversarial pass over the claims above. The checker's scripts and their saved outputs are in `r2_feasibility/probes/plate_coefficients_checker/`. Run each one with `cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<probes>/plate_coefficients_checker/<script>.py"`. The two that import a sibling module (`superposition_moments.py`, and the investigator's own FE scripts) are run from their own folder with `uv run --project /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas python <script>.py`.

**Re-runs.** All four investigator scripts were re-run. Their outputs are byte-identical to the saved ones (`rerun_*.out.txt`; `diff` is empty). The FE took 72 s and the moments 29 s.

**A third, independent method.** `superposition_plate.py` is an analytic series in the style of Gorman's superposition, with no FE and no Ritz:
- It starts from the SSSS Levy solution for the same load.
- It adds doubly symmetric homogeneous terms, cosh(bx)·cos(by) and bx·sinh(bx)·cos(by) and their x↔y swaps. Each of these vanishes at the corners.
- It imposes M_x = 0 and V_x = 0 on the free edges by Galerkin projection, using closed-form integrals. The free edges are natural boundary conditions here.
- A sympy check confirms the hand-derived edge formulas (worst relative error 3.4e-14).
- It reproduces SSSS uniform 0.00406235, SSSS point 0.01160084, and Batista's SSFF 0.01309368 and 0.01501126, along with both strip limits.

### Verdicts

| # | claim | verdict | what the checker did and got |
|---|---|---|---|
| 1 | Corners, uniform, ν = 0.3: **0.025507** (edge midpoint 0.017747) | **confirmed** | Superposition gives 0.0255065 and 0.0177474, stable from N = 5 to 160 (`superposition_plate.out.txt`). There are now three methods (FE, Ritz, series), and they agree to 7 digits. Still no published ν = 0.3 value was found: a web search and two open papers turned up nothing citable. |
| 2 | T&W-K Table 48 (p. 220, ν = 0.25) 0.0257 / 0.1109 / 0.1527; ν = 0.3 text 0.0249 / 0.1090 / 0.1404 (Marcus) is wrong | **confirmed** | Read in the archive.org OCR (`TheoryOfPlatesAndShellsS.timoshenko2ndEdition_djvu.txt`, §49): the table header is ν = 0.25, the γ = 0 row and the sentence below it read as quoted, the footnote cites Marcus 1932 p. 173, and the four-term Galerkin is stated. Superposition gives centre moments 0.11074 (ν 0.25) and 0.11171 (ν 0.3), and mid-edge moments 0.15204 and 0.15044 (`superposition_moments.out.txt`). The book's ν = 0.3 line is therefore off by −2.4%, −2.4% and −6.7%. The minimum over ν is 0.025465 at ν ≈ 0.34, so no ν gives 0.0249. |
| 3 | Corners, centre point load: **0.039142** (Li et al. 2015) | **confirmed** | Li et al. Table 1 was read from the Europe PMC XML (PMC4660308). It states ν = 0.3 and gives 0.039142 (present), 0.039140 (ABAQUS S4R, 200 × 200 mesh) and 0.039135 (Rajaiah & Rao, after the paper's ÷40). It also gives 0.022913 at the edge midpoint and M_y/P 0.20299. Superposition gives 0.0391419 and 0.0229131. |
| 4 | Batista 0.00406235 (SSSS) and 0.01309368 (SSFF, ν = 0.3), full side; T&W-K Table 47's 0.01509 is 0.5% off | **confirmed, and the book is worse than stated** | The checker read Batista's arXiv PDF: sides a′ = 2a, w = α·q·a′⁴/D, Table 2a 0.00406235, Table 4a 0.01309368 and Table 4b 0.01501126. Table 47's **b/a = 0.5 row is also off**: 0.01377 against 0.013713 (+0.4%) and 0.01443 against 0.014645 (−1.5%). Those reference values are Batista's a/b = 2 rows (0.21940976 and 0.23431397 ÷ 16) and the checker's Levy series. Ramsay & Maunder's M_y misprint (0.0102 for 0.0122, same row) is confirmed on structuremag.org. The book misses 1% in that row. |
| 5 | Inset 0.8a: 0.008596, **2.97×** stiffer | **confirmed** | The research Ritz at N = 30 gives 0.008592 inset against 0.025507 at the corners, a ratio of 2.969 (`inset_ritz.out.txt`). It and the FE are independent. |
| 6 | Band ends: 1.96 / 1.88 / 0.312 / 0.557 against the D-strip, and 1.78 / 1.71 / 0.284 / 0.507 against E·I; stiff end ×0.28 | **confirmed** | Re-derived in `checker_arith.py`. The members do bend with E·I: `members.py:219` passes E, and `frame.py:92–100` uses E·Iz and E·Iy. The arithmetic stands. Two caveats bear on the band, listed under "missed" (shear, and orientation). |
| 7 | Røsjordet & Hovland: Eqs. 4–6 with two arms, giving 2.907 / 5.391 / 4.318 N/µm; one arm gives 5.30–5.47 | **confirmed** | The checker read the MIC PDF. The Omega160 stiffnesses are in the p. 18 text. Eqs. 4–6 and Fig. 14 are on p. 19 (rendered from PDF page 9): Ly = 267.8 mm, Lz = 241.8 mm, and the equations pair the terms as claimed. Recomputed: 2.907, 5.391, 4.318. The paper also says these sensor stiffnesses are "considerably higher than the robot stiffness" and were neglected, so they are a sensor-to-TCP lever and not a machine stiffness. |
| 8 | MGN12H roll 2,659 N·m/rad, **188 µm** (not 185); Z1 3,419 / 146 µm; roll unverifiable | **confirmed** | The checker read the Hiwin 2023 PDF: Table 3.76 gives MGN12H C0 5,880 N and M0X 38.2 N·m, and Table 3.77 gives MGN12H radial 63 (Z0) and 81 (Z1) N/µm. §3.5.11 has radial tables only. The arithmetic is reproduced. 185 against 188 is a 1.6% rounding difference, so either is fine to pin. NTN-SNR's §2.6.2 was not re-checked. |
| 9 | 2 × 2 Z0 pitch 157,500 N·m/rad, **6.67 µm**; k̄ = 0.85k gives 7.8 | **confirmed (arithmetic); refinements** | Reproduced. (a) With the rear pair at 0.7k and the plate free to heave under a pure moment, K = Σkx² − (Σkx)²/Σk = 129,706, which gives **8.10 µm**, not 7.85. (b) The spec's own §1 gives each block a moment spring, k_pitch = k·L_b²/12, and the solver sums them. That adds 4 × 5,511 to 10,821 N·m/rad, so the solver would report **5.2–5.9 µm**, not 6.7 (`checker_arith.out.txt`). |
| 10 | item 40×40 ≈ 230 µm with both ends held, mid-span, G 26 GPa, It 1.88 cm⁴; 239 µm at G 25 GPa; solver ≈ 225 µm | **confirmed, side remark corrected** | The checker read the item24 page (0.0.026.03: It 1.88 cm⁴, Ix = Iy 13.96 cm⁴, A 9.16 cm²). item's tech data (02/2026, Klefinghaus mirror) gives Load 1 θ = 180·Mt·l/(π·G·It·10), Load 2 the same over 4, G_Al 25,000, and "up to 15 %". Through aicad's own frame solver (`frame_twin_beams.py`) the roll part is **230.2 µm**, and the total tip motion is 231.9 µm (fixed ends) or 237.1 µm (fork-supported ends), which includes lateral bending. **Correction:** the solver does not use E/(2(1+ν)) = 26.5 GPa for an extrusion. `frame_model.py:260` passes the material's G, which for any `extrusion_*` material is Hydro's 26 GPa (`data.py:263–279`). The solver therefore gives 230, not about 225. A single beam whose ends are free to twist is a mechanism in the solver (`Unsolved`), so the unit test must hold twist at the ends. |
| 11 | Twin 40×40s: 31.1 / 7.8 µm couple only; **7.3–24.5 µm** with the members' torsion; the spec's 8–31 should change | **corrected** | The arithmetic is right only for **fork-supported** ends (twist held, bending free). The solver confirms the 24.5 figure under that condition. But aicad's pinned bound holds translations only for a single screw (`Joint.held`, `frame_model.py:44–47`). With twist free at the ends, the members' torsion carries nothing, and the solver gives **31.1 µm** at the soft end, with or without the members' J. aicad's members are also Timoshenko with a shear area of 5/6·A (`members.py:308`). With that shear the roll part becomes **8.3 µm** (fixed), 25.2 (fork) and 32.3 (pinned). The tip also moves 0.9–3.5 µm by the beams' common lateral bending, which no figure counts: totals are 9.3, 28.8 and 35.9 µm. So the research's 8–31 is the closer bracket for aicad's two outer bounds, and "7.3–24.5" is not. **Corrected claim:** the expected roll part is 7.3–31.1 µm (Euler–Bernoulli) or 8.3–32.3 µm (aicad's Timoshenko members), depending on the end conditions. The test must state the end conditions and whether shear and the common-mode bending are counted. |
| 12 | No OCCT used | **confirmed** | The investigator's probes import only math, numpy, scipy and the research Ritz. The checker's probes add sympy and `aicad.structure.frame`, which is pure numpy. No OCP was used. |

### Missed, bearing on the spec

- **§1/§11 Carriages:** once §1's per-block moment springs exist, the pitch test cannot expect 6.7 µm. The solver gives 5.2–5.9 µm with them, or 8.1 µm with 0.7k reverse rigidity and a heaving plate. The test must say which springs are on.
- **§3 band orientation:** the ×2 soft end bounds a corner-supported rectangle only when the member runs along the long side. The research's a × 1.5a and a × 2a values (0.07982 and 0.23116, converged at Ritz N = 18–30, `rect_corners_ritz.out.txt`) are 1.10× and 1.01× an E·I member along the long side, but 5.6× and 16× one along the short side. `member_axis` chooses an axis from the load to the farthest support (`frame_model.py:257`), so the plan must make the plate member span the support pairs' long direction, or refuse the band otherwise.
- **§3 band reference includes shear:** aicad's members are Timoshenko with 5/6·A, so a stubby plate member is softer than E·I alone. For a centre point load the extra compliance is 3.12·(t/L)²: +3% at span/t = 10, +9% at 6 and +20% at 4. The band's coefficients are Kirchhoff. The plan should say whether the band multiplies the bending-only compliance or the Timoshenko compliance.
- **§11 Plates:** T&W-K Table 47 is off by up to 1.5% in its b/a = 0.5 row (deflections), as well as in the 0.01509 entry and the known M_y misprint. Test against Batista only.
- **§9 weak router** (outside §11, same formula): "210–310 µm at 30 N" (J = 0.10–0.15 × 8.89 cm⁴, 465 mm, G 26 GPa) holds only with the tip 143.5 mm below the beam. At 183 mm it is **337–505 µm** (`checker_arith.out.txt`). This assumes the weak router keeps the router's span and tip heights.
- **Not a gap:** the uniform-load corner coefficient at ν = 0.3 still has no fetched published value. With three independent methods agreeing to 7 digits, and Table 48 at ν = 0.25 and Li et al.'s point load both reproduced, the label can read "three independent solves; T&W-K Table 48 at ν = 0.25 reproduced".
