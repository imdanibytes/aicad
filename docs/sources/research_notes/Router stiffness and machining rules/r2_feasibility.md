# R2 (router stiffness) feasibility, checked on master at 09de6b39

This is spec §8 task 1, "measure first", done before the plan. Five scratch investigations ran on a detached worktree of
master at 09de6b39 (`.claude/worktrees/r2-feas`), read-only, with OCCT 8.0.1 (OCP 8.0.1.0). Each was then re-run and
attacked by a separate checker:
- the router's tip-to-work loop priced by hand;
- today's `holds()` frame solver on the router;
- B-rep pocket width and the other CNC readers;
- the spec's Unsure items;
- the plate, lever, roll and torsion numbers §11 pins.

They measured `examples/router` (cold builds, `aicad measure`, `holds` on two paths and the 33-part tip loop), 29 + 11
CNC fixtures, 60 + 36 random pockets and the router's 14 machined bodies. They also built a weak router on T-nuts.
Everything here is the checked version: a claim the checker corrected appears only in its corrected form. Refuted and
unverifiable claims are listed in §2.8.

The spec is `docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md`.

**Where things are.** The notes, each with the investigator's text and a "## Checker" section, are in `r2_feasibility/`:
`loop_budget.md`, `holds_solver.md`, `pocket_width.md`, `unsure_items.md` and `plate_coefficients.md`. The probes are in
`r2_feasibility/probes/`, abbreviated below:

| short | folder |
|---|---|
| `lb/`, `lbc/` | `loop_budget/` and its checker, `loop_budget_check/` |
| `hs/`, `hsc/` | `holds_solver/`, `holds_solver_check/` |
| `pw/`, `pwc/` | `pocket_width/`, `pocket_width_checker/` |
| `ui/`, `uic/` | `unsure_items/`, `unsure_items_checker/` |
| `pc/`, `pcc/` | `plate_coefficients/`, `plate_coefficients_checker/` |
| `rp/` | `report_slotted_section/`, one probe written for this report and **not checked by a second agent** |

Scripts run from the worktree as `cd .claude/worktrees/r2-feas && uv run python "<probe>"`.

**Tags.** [M] measured (script → output), [C] computed (formula), [Q] quoted (source), [code] read from the source.

## 1. Spec §8 task 1's three questions

### 1.1 Which members today's model reads

Source: `lb/members_probe.py all` → `lb/out_members.txt` [M], checker-confirmed. The paths were the gantry
(`x.bed, left, x.mplate, brackets_l, brackets_r, base`) and the Z side, under the 30N cut at `x.cutter.tip`.

| member | how today's slicer and frame read it | what R2 needs |
|---|---|---|
| X's U (the gantry beam) | A beam along x, 13 beams. J 46.6–61.3cm⁴ (`open_wall`), 61.3 at plain stations. Prandtl FD gives 60.5cm⁴ [M `lb/section_j.py`]; a second FD scheme gives 60.55–60.56 [M `lbc/out_check_budget.txt` §4]. Two stations through tapped holes read "closed", J 100cm⁴: 1.6× high there, about 2% on the beam | Reads well. The spec's 42–57cm⁴ is low. Twist 7.45µm along Y at mid-span, Z low [C F·h²·a·b/(G·J·L), h 183.5, G 26GPa]; 4.2–4.5µm at x ±150 |
| uprights | beams along z, L/d 4.7, "approximate (Timoshenko)" | reads well |
| machined foot angles | 40mm members (L/d 2.7–4.7). The upright leg is only a section, so its heel bending can't be represented. The 2-M5 groups are "line" patterns, so rigid or pinned. Gantry sway at the beam: 13.6µm rigid to 25.0µm pinned [M `hs/out_03_specb.txt`] | Bounded, as spec §2 says. A derived fixity of 3.6–12.2 kN·m/rad puts the sway at 20.2–27.1µm, against 8.4 rigid and 33.0 pinned [M `lbc/out_check_feet.txt`]: near pinned, but untested |
| base | A 534-wide strip along x. Its validity flips with the path: with the angles the 12mm depth governs (L/d 38.56/48.37, silently a beam); on the spec's path "not a beam (L/d 1.1)" [M `hs/out_03_spec.txt` line 30]. A strip can't hold the plate at Y's bed's 248 × 500 footprint | a defined plate reading (§2.2) |
| Z plate with its cradle and boss | a beam across the rails (along x, L/d 13.75); its bending along the travel is rigid in-section | A block: 0.08–0.51µm along Y [C, ×0.3–2 on its 7.5mm span between the caps and block rows] |
| Z bed | A beam across its length (along x, L/d 9.95). Its joint to X's plate is one spread group tied at one node, so X's plate's 66mm overhangs are never loaded | X's plate by FE: 0–3.21µm along Y (5mm mesh), 3.57µm at 2.5mm [M `lbc/out_check_budget.txt` §5]. That is inside the band around a beam, 1.25–8.34µm [C] |
| caps | L/d 1.9, "not a beam". Each cap's 2 M5 read as two single-screw joints, so the pinned bound is a mechanism | rigid, named (spec §1's clamp) |
| carriages | stubby, "not a beam"; 12 one-way contacts each on its rail | §1's guide springs |

**The 1-D base closes the gantry side without a mechanism.** With the four foot brackets on the path, `holds` solves
with no spare grounded: X 13.6–25.0µm, Y 2.5–26.9µm, Z 0.93–32.6µm [M `hs/out_03_specb.txt`, re-run identical in
`hsc/out_03_specb_rerun.txt`].

### 1.2 The nut K against the research's range

- **The two K's differ.** The catalog's `SFU1204.nut_k` is 255 N/µm (TBI) [Q `aicad.parts`]. The research's 46–100
  N/µm over 50–500N comes from Hiwin 12-4B1's K = 182 N/µm: Kn 99.8 at 500N implies C ≈ 5,545N
  [C `lbc/out_check_budget.txt` §3]. So the catalog K is 1.40× the research's [C 255/182].
- **Hiwin M39 at the router's cut** [C 0.8·K·(Fa/0.28·Ca)^(1/3), Ca 5.8–8.85kN, `lbc/out_check_budget.txt` §3]:
  - with K 255: 46.8–53.9 N/µm at 30N and 37.2–42.8 at 15N;
  - with K 182: 33.4–38.5 N/µm at 30N and 26.5–30.5 at 15N.
- **The cube-root law runs below the research's range.** The router's 30N (15N aluminium) is under its 50N start, so the
  spec's "soft end 46" mixes the two K's.
- **The drive term is small either way.** At a 357.5mm (Y's softest) the drive is 15.7 N/µm (1.91µm) with K 255, or 13.9
  N/µm (2.16µm) with K 182 [C]. Over a = 357.5 to 40mm it is 15.7–26.3 N/µm [M `lb/out_budget.txt`].
- **Unit check:** an SFU1204 400mm from its BK10 at 50N gives 15.8 N/µm, against the research's 15–17
  [M `lb/out_budget.txt` header].

### 1.3 Where the 95s goes, and the 30s budget

**The router's build.** The router declares no `holds`, so none of its build time is the frame solver. A cold build
took 108.7s [M `hs/04_profile_build.py` → `hs/out_04_profile.txt`] and 98.0s [M `hsc/out_04_profile_rerun.txt`, a
lighter machine load]. Of that:

| phase | seconds |
|---|---|
| geometry | 5.4–5.9 |
| lints | 0.2 |
| checks | 92.2–102.4 |
| — `reach` | 55.2–61.2: `access._first_hit` over 4871 calls (OCCT `BRepAlgoAPI_Common` of tilted tool cylinders); `_tilted` 51–57 of it |
| — `turns` | 35.7–39.7: `Swept` 30.8–33.9, `RigidSweep` 4.9–5.75 |
| — every other check type | ≤ 1.3 |

**The spec's "about 95s for one `holds` case on 23 parts" is the dense solver.** On the 33-part tip loop (1122 nodes, 6732
dofs; 560 beams; 763 ties, 513 of them arms and 166 one-way):
- one solve attempt costs 7–12s: a dense SVD of the tie rows 8.05s, ZᵀKZ 1.61s, `eigh` of 3221² 1.94s, at the
  investigator's load;
- each active-set pass costs 2.3–3.3s;
- Y's rigid reading took 63 passes (62 contacts released), 147.5–220s.

[M `hs/out_03b_loop_x.txt`, `hs/out_08b_free_y_rigid.txt`, `hsc/out_08b_free_y_rigid_rerun.txt`,
`hsc/out_c05_trace_x_rigid.txt`.] The 4-part spec path (132 nodes) solves in 0.04–0.10s [M `hs/out_06_spec.txt`].

**The 30s budget.**
- **Independent solves cannot meet it.** Spec §4 asks for 9 poses × 3 directions × 2 signs × 5 solves = 270 solves. That
  is 32–54 min with no release, and 11–16.5 h at Y's pass count [C from the measured costs].
- **One factorisation per pose comes close.** A pose then costs 3.2–6s:
  - condense the arms with `frame._condense`'s P, so the null-space SVD is 0.44–0.80s, not 8–10s;
  - ZᵀKZ 0.90–1.9s;
  - one `eigh` at reference stiffness to classify free motions, 1.33–3.3s;
  - the complement projection, 0.17s;
  - one Cholesky per band, 0.05–0.08s × 5.

  9 poses come to 29–55s. A one-off model build adds 7.8–9.2s, and the deciding-term swings come on top. [C from the
  M steps in `hs/out_09_mechanism_reference.txt`, `hsc/out_09_rerun.txt`, `hsc/out_c08_dense_costs.txt`.]
- **Reusing the factorisation across directions is exact enough.** It agrees with independent solves to 5e-8–1.7e-7,
  and a further 3-direction solve costs 0.2ms [M `hs/out_06_spec.txt`, `hsc/out_06_rerun.txt`].
- **It needs a linear check.** Guides and drives become springs. Screwed patches are taken closed below decompression,
  and decompression is checked after the solve. Then a sign costs nothing. Each released contact costs a full
  refactorisation.
- **Not measured:** re-placing members per pose without re-slicing. The per-pose estimate assumes it.

## 2. The spec's Unsure items

### 2.1 §1: spring conditioning on the router's loop

**Answer: physical springs are benign; today's two mechanism tests are not.**
- **The element works** (`Spring(i, j, K, frame)` assembled after the beams' loop in `structure/frame.py:solve`, lines
  273–279) [M `hs/05_spring_closed_form.py` → `hs/out_05_closed_form.txt`, `hsc/out_05_rerun.txt`]:
  - it reproduces PL³/3EI + PL²/kθ to ≤ 1.54e-12 over kθ 1e5–1e10 N·mm/rad, Timoshenko members, turned frames and series
    springs;
  - its strain-energy shares match the closed form's split to 1e-12 and sum to ½F·u to 7e-13;
  - with `springs=()` it equals today's solve bit for bit.
- **On a router-shaped toy,** springs of 0.1–1000 N/µm keep the Jacobi-scaled λmin/λmax at 4.7e-9–5.8e-6, every answer
  within 3e-8 of a 50-digit solve [M `hs/07_conditioning.py` → `hs/out_07_conditioning*.txt`]. The toy is about 5 decades
  better conditioned than the real loop.
- **The real loop sits near the cut already.** With no springs its live λmin/λmax is 3.6e-11, 36× above `SINGULAR`
  (1e-12). With nominal catalog springs it is 1.3e-11. At the band's soft end (0.1 N/µm) it is 1.7e-12–2.0e-13, and
  2–3 spurious "free motions" appear [M `hs/out_08_router_springs_x.txt`, `hs/out_09_mechanism_reference.txt`].
- **A reference-stiffness test fixes the cut.** Classify free motions once with every spring stiff: that finds the 2 true
  ones, the screws spinning. Then solve the complement by Cholesky: 0.05–0.08s, with a residual of 7.5e-6 at nominal and
  6e-4 at 0.1 N/µm [M same, `hsc/out_09_rerun.txt`].
- **A second bug: the "driven" test is relative.** `frame.py:250` asks |g[free]| > 1e-6·max|g|.
  - On the loop, `holds`' first X attempt is the clean X slide ("x.z.cap_b is free to move along x").
  - `_readings` then grounds `x.z.cap_b` at its `x.z.spindle` spare, its own load point. That locks all three load
    entries (ZᵀF 3.2e-13N against 10N shares).
  - The rounding-level spins then pass the relative test. `_free_part` looks only at translations, so the message names
    noise: "x.rails[0] is free to turn about z (a line through (-537mm, 76mm, 542mm))".

  [M `hsc/out_c05_trace_x_rigid.txt`, `hsc/out_c05b_second_attempt.txt`.] A small repro raises `Unsolved` in 20 of 20
  geometries, and its control solves [M `hsc/c05c_locked_load_repro.py` → `hsc/out_c05c_locked_load_repro.txt`]. This is
  aicad's, not OCCT's.
- **Sub-millimetre beams spread the spectrum.** The shortest beams are in long members: base 0.15mm, Z plate and Z bed
  0.50mm, Z rails 0.84mm, X's beam 1.0mm. Each carriage is 17 beams of 0.83–1.00mm [M `hsc/out_c05b_second_attempt.txt`].
  On a toy, a 30mm block's λmin/λmax falls from 6.5e-5 as one beam to 5.8e-8 in 0.5mm beams, with the tip unchanged at
  16.9448µm [M `hs/out_10_short_beams.txt`].

### 2.2 §3: the base, and the Ritz superelement

**Answer: no superelement; the base needs a defined plate reading.**
- **The solve.** A Kirchhoff BFS plate FE (Navier check 0.011597 against 0.011601; its ties checked against a strip's
  closed forms) [M `ui/base_plate_fe.py` → `ui/base_plate_fe.out.txt`, `uic/plate_tie_check.out.txt`]. At 30N and Z mid,
  from footprint ties to bolt-point ties, the tip moves:

  | along | plate FE | ×0.3–2 band around a 1-D member [C Iy 76,896mm⁴, J 303,230mm⁴] |
  |---|---|---|
  | X | 0.34–3.81µm | 0.67–4.47µm |
  | Y | 1.89–11.21µm | 2.25–15.01µm |
  | Z | 3.06–27.85µm | 2.85–18.99µm |
- **In-plane, the band brackets the plate.** Realistic 10mm clamp zones land within 10% of the member: X 2.21 against
  2.23, Y 6.94 against 7.51.
- **Normal to the plate it doesn't.** Bolt points give 27.85µm, 1.47× the band's soft end. That needs ×3, or a
  "bounded" label.
- **The loop budget's own base FE** (Z low, its own ties) gives Y 0.94–2.44µm and Z 3.97–19.16µm from the feet's sink
  alone. The Z cut also puts a moment on each foot (Mx, the tip 180mm in front of the feet's centre), and with it Z is
  6.4–22.4µm [M `lb/out_budget.txt`, `lbc/out_check_budget.txt` §2]. The FE is mesh-converged: 19.85 / 19.16 / 19.35µm
  soft at 59×54, 117×107 and 176×161 [M `lbc/out_check_base_mesh.txt`].
- **The base decides a verdict only on a few-µm margin.** On the spec's own hand table, Y's 58.0–98.9µm becomes
  59.9–110.1µm (a straddle) once the base is priced [C `ui/cutter_stickout.py`, last block].
- **§8's "the lints split by default" rule does not trigger on the base.**

### 2.3 §3: does E1's classifier tell a slotted section from a tube?

**Answer: no, not as it stands.** This rests on this report's probe, which **no second agent has checked**.
- **What the code does** [code]. `kernel/sections.py` `region` classes every region with an inner wire as "closed",
  unless the wire is a concentric circle. `structure/sections.py` `torsion` then gives Bredt's J, capped at the outline's
  solid J less the holes'.
- **The probe** [M `rp/slotted_section.py` → `rp/slotted_section.out.txt`]. A drawn 40 × 40 T-slot section: mouth 8, lip
  4.5, head 14 × 7, about 2.1mm diagonal webs.
  - With a Ø8 bore: "closed", J 76,080mm⁴ (7.61cm⁴).
  - Without the bore: "open", J 32,710mm⁴.
  - Prandtl FD of the outline with the bore filled gives 34,376, 32,010 and 30,850mm⁴ at h 0.5, 0.25 and 0.125, and
    29,690mm⁴ by Richardson. That is an upper bound on the bored section's true J: a stress function held constant over a
    hole is one the filled section also admits.
- **So the closed reading is the hazard the spec names.** It is at least 2.56× the section's own J, and 4.0× item's
  1.88cm⁴ [C 76,080/29,690; 76,080/18,800]. The same rule read two of X's U stations through tapped holes as closed, at
  1.6× (§1.1).
- **The spec's criterion is cheap, but not measured.** "An inner wire and slots open to the outside" can be read from loops
  `region` already has: the outline face's area against its convex hull, as `_convex` does.

### 2.4 §4 and §11.3: per-pose re-placing, and the 30s target

See §1.3. With independent solves the target is out by two to three orders of magnitude. With one factorisation per pose
and a linear check it is 29–55s, plus 7.8–9.2s of model build. Re-placing without re-slicing is not prototyped.

### 2.5 §9: can the #201 sit deeper in the ERM11?

**Answer: not on sourced data.**
- **The example is already at its least sourced stickout.** It stands 45.5mm out: tip z 129, nut face z 174.5
  [M `aicad measure`, `uic/weak/measure_weak.txt`]. That is the full 18mm collet. REGO-FIX says to insert the collet's
  full length where possible and "never … less than 2/3 of the collet bore length" [Q REGO-FIX COL1125 p. 3, the live
  productivity.com PDF, `uic/regofix_p3.txt`].
- **Deeper means the spindle's bore.** Past 18mm the shank enters the DC52's shaft bore, and no drawing gives its depth (a
  2026-10-13 search, done twice).
- **Today `EndMill(insert=)` asks nothing** [M `ui/insert_rules.py` → `ui/insert_rules.out.txt`, re-run identical]:
  - it accepts 0–44.45mm, including 5mm (below the 12mm least) and 33mm (past the collet);
  - it refuses only 44.46mm, saying the flutes would be "inside the collet";
  - `ERM11.insert_min` is None.
- **A shorter catalogue cutter.** The LMT Onsrud 63-620 is 1/4in, 3/8in LOC, 2in OAL, single-flute upcut [Q Penn Tool
  penntoolco.com/74053539]. It stands 32.8mm out, ×0.375 the cutter term [C (32.8/45.5)³]: 18.0–30.7µm at 30N on the
  whole-stickout rod, 7.6–7.9µm stepped [C `ui/cutter_stickout.py`].
  - **Caveat:** Mitsubishi illustrates its 0.7–0.8·D on a 4-flute end mill. At an illustrative 0.6·D for a 1-flute
    gullet, the Onsrud's whole-stickout term is 56.9µm, softer than the #201's stiff end [C `uic/cutter_core.py`].
  - So "a shorter cutter" is a robust move only under the stepped reading, or with a 2-flute stub. The Kyocera SGS 31713
    rests on a search summary and is unfetched.

### 2.6 §9: the weak router on T-nuts

**Answer: it builds with today's aicad; the fallback is not needed. The spec's terms need restating.**
- **It builds clean.** `uic/weak/parts/weak_router.py`, a `Router` subclass: one HFS5-4040 on a single HBLFSN5 a side,
  one X MGN12 on 18 HNTT5-3, BK10 and BF10 on T-nutted blocks, Z on one rail. "ok — 155 checks passed", 76.8s cold
  [M `uic/weak/weak_router.build.txt`].
- **It costs 192 code lines** [M ast count]. 90 of them copy `Stage.build`/`checks` (two rails hard-coded) and
  `Router.build`/`checks` (the beam's end screws hard-coded). A rail-offsets parameter and a beam-joint method would
  bring it to about 90 lines.
- **Its geometry differs from the spec's.** The beam's axis is at z 328.5, so the lever is 199.5mm at Z mid, not 143.5
  [M `uic/weak/measure_weak.txt`].
- **Its terms at 30N along Y, Z mid** [C `ui/weak_terms.py`, `uic/weak_roll_terms.py`]:
  - beam torsion: 400–600µm [F·h²·L/(4GJ), J 0.10–0.15 × 8.89cm⁴, G 26GPa]. At the spec's h 143.5 it is 207–311µm;
  - single brackets in the beam's torsion: 332µm at 1.8 kN·m/rad, 853µm at 0.7, 3,411µm at the table's central 0.175.
    That is 5.7–8.5× the beam's torsion at the central value;
  - X's single rail, which the build also has: 200µm along Y at Z mid, 293µm at Z low and 94µm along Z, from two
    blocks' roll at 2 × 2.7×10³ N·m/rad. The two-rail X it replaced gives about 1.2µm;
  - Z's single-rail roll: 17.4µm along Y and 15.0µm along X, direct (25µm is the whole motion with its cross term).
- **It fails even at the stiff end:** the beam's torsion alone is 400µm against 100µm.
- **Three spec gaps it shows:**
  - A single bracket in torsion turns about its own leg's M5, a friction pivot. `holds` already reads it as a mechanism:
    0.115mm rigid, pinned "turns about the joint br_r–nut_r (1 M5)'s screw" [M `uic/weak/gantry.build.txt`].
  - A rail on T-nuts has no row in §2.
  - A bracket `joint()`ed 212mm off the beam reads as a link: `connections.Graph` records "jointed (a joint() alone)"
    across the gap (connections.py near line 604). A T-nut placed `.on(slot)` off the profile is joined to nothing
    [M `uic/weak/offslot_graph.py` → `uic/weak/offslot_graph.out.txt`; `gantry_offslot` builds "ok — 5 checks passed"].

### 2.7 The §11 unit numbers

[M `pc/` and `pcc/` outputs; Q as named.]
- **The corner-supported square's 0.0255.** It is 0.025507·q·a⁴/D at ν 0.3. Three independent methods agree to 7 digits:
  the BFS FE, the research's Ritz and a Gorman-style series [M `pc/bfs_plate_fe.out.txt`,
  `pc/nu_sweep_two_methods.out.txt`, `pcc/superposition_plate.out.txt`].
  - T&W-K Table 48 (§49, p. 220) is at ν 0.25: 0.0257, which the FE reproduces as 0.025669 [Q].
  - The book's ν 0.3 line, 0.0249 (from Marcus 1932), is 2.4% low. No ν gives it: the minimum is 0.025465, at ν 0.34.
- **The point load.** 0.039142·P·a²/D [Q Li et al., Sci. Rep. 5:17054 (2015), Table 1], reproduced by the FE and the
  series.
- **Batista.** 0.00406235 (SSSS) and 0.01309368 (SSFF, ν 0.3) [Q arXiv:1001.3016, Tables 2a, 4a], reproduced to 7–8
  digits. T&W-K Table 47 is off by up to 1.5% (its b/a 0.5 row), so the tests use Batista only.
- **Supports inset to 0.8a:** 2.97× stiffer than corners [M].
- **The band against aicad's E·I member** (`members.py:219` passes E) [C coefficient ÷ (5/384 or 1/48) ÷ 1/(1−ν²)]:
  - the soft end is 1.78 (uniform load) and 1.71 (point load);
  - the stiff end is 0.284, so ×0.28, not ×0.3.
  - **Orientation matters.** Corner supports on an a × 2a plate give 1.01× an E·I member along the long side, but 16× one
    along the short side [M `pcc/rect_corners_ritz.out.txt`].
  - **Shear adds compliance.** Timoshenko shear adds 3.12·(t/L)²: +3%, +9% and +20% at span/t 10, 6 and 4 [C].
- **The lever (Røsjordet & Hovland).** Eqs. 4–6 with Fig. 14's two arms (Lz 241.8mm, Ly 267.8mm) give 2.907, 5.391 and
  4.318 N/µm [Q MIC 40(1) 2019, pp. 18–19; C]. One 0.24m arm gives 5.30–5.47 N/µm, never 2.9.
- **MGN12H roll.** 2,659 N·m/rad, which gives 188µm at 50N and 100mm (Z1: 3,419 N·m/rad, 146µm)
  [C 63 N/µm × (38.2/5880 m)²; Q Hiwin MG 2023, Tables 3.76–3.77]. Hiwin publishes radial rigidity only.
- **2 × 2 Z0 pitch.** 6.67µm with radial springs only. With §1's per-block moment springs it is 5.2–5.9µm; with 0.7k
  reverse rigidity and a plate free to heave, 8.10µm [C `pcc/checker_arith.out.txt`].
- **item 40×40 torsion.** About 230µm with both ends held against twist, the load at mid-span, G 26GPa and St Venant
  only. aicad's own solver gives 230.2µm for the roll part [M `pcc/frame_twin_beams.out.txt`].
  - aicad passes Hydro's G 26GPa for `extrusion_*` (`frame_model.py:260`), not E/2(1+ν).
  - A beam whose ends are free to twist is `Unsolved`.
- **Twin 40×40s.** The roll part is 7.3–31.1µm (Euler–Bernoulli) or 8.3–32.3µm (aicad's Timoshenko members), by end
  conditions. The beams' common lateral bending adds 0.9–3.5µm [M `pcc/frame_twin_beams.out.txt`]. The research's 8–31
  brackets aicad's outer bounds.

### 2.8 Refuted, and not settled by scratch work

**Refuted** (the original claim is wrong; the corrected form is used above):
- **The 0mm X's cause.** Spec §Why's "the load runs along the X rails into the ball screw" is wrong. The gantry stands on
  the base on one-way contacts, because the foot brackets are off the path. `holds` then grounds `x.bed` at its spares
  (`x.rails[0]`, `x.rails[1]`, `x.bk`, `x.bf`, `x.chain`), which are where the carried load enters. The result is
  6.3e-32mm, "0mm to 0mm", pass [M `hs/out_03_spec.txt`, `hsc/out_03_spec_rerun.txt`].
- **The noisy mechanism message's cause.** The holds_solver investigator blamed the spares' unheld ground nodes. They are
  held (`kernel/structure.py:300`). The real cause is §2.1's locked load and relative test.
- **"Reversed() makes MakeOffset correct."** It can return a hole loop offset the wrong way (§6, issue 3).
- **FootBracket's false sharp corners.** They are not there: the corner reader `d1` reads no corner on it, with or
  without the filter [M `pwc/check_corner_filter.py`].
- **Twin beams 7.3–24.5µm.** That holds for fork supports only (above).
- **The solver's G of 26.5GPa.** It is 26GPa (above).
- **Other figures.** The joints' edge figures 5.66µm and 28× are 6.85µm and 9.5×. "EC3 pinned" for the feet is not
  robust. "The nut is below the research's range at 30N" is wrong: with K 255 it is inside it.

**Not settled by scratch work, and what would settle it:**
- **The cutter's rod reading.** Whole stickout at 0.7–0.8·D gives 48.0–81.9µm; a stepped rod gives 21.8–24.2µm at 30N
  [C `lbc/out_check_cutter_stepped.txt`]. MMC's page doesn't say which, and it illustrates on a 4-flute cutter. Settle by
  a dial at the tip of a #201 45.5mm out, or a maker's deflection chart for a stepped tool. Until then, band it (§5, item
  11).
- **The foot angles' fixity.** It is derived only. Settle by a dial at the beam under a known X load.
- **One block's roll and moment stiffness, and Z0's lateral ratio.** No maker publishes them. Settle by a maker's moment
  rigidity table or a measurement.
- **The joints' k_s 10–25 kN/mm at zero preload.** An unverified extrapolation (the research's fact-check).
- **0.0255 at ν 0.3 from a publication.** Three papers are paywalled (403). Three independent solves agree, so this is a
  sourcing gap, not a doubt.
- **The DC52's bore depth and its nose stiffness.** Unpublished. Settle by measuring; the nose is a break-even meanwhile.
- **The Kyocera SGS 31713.** Fetch its maker's or a distributor's page.
- **Spec §Why line 31's message** ("x.z.rails[1] is free to turn about x"). Plausibly the same noise, not reproduced.
  Settle by re-running the 23-part path through `hsc/c05_readings_trace.py`.
- **Per-pose re-placing without re-slicing, and classifying free motions once for all poses.** Settle by a task 8 spike.
- **A shapely-free reader, holes masked, end to end.** Plausible, not shown. Also unmeasured: the tool-fit check with
  `[cnc] cutter=` named.
- **The motors' holding stiffness.** A detent estimate, about 148 N/µm through the lead (+0.2µm), is unsourced and
  unchecked.
- **The slotted-section probe (§2.3).** Not checked by a second agent.

## 3. The split decision

**The R2b trigger does not fire on pocket width. Keep the lints in R2.**
- **The literal trigger is met.** An inward `BRepOffsetAPI_MakeOffset` of the floor outline is refused or wrong
  [M `pw/run_pw.py fixtures` + `pw/score_pw.py` → `pw/results/fixtures_score.md`; `pw/fuzz_pw.py` → `pw/results/fuzz.log`;
  re-runs identical]:
  - the best variant reads 25 of 26 fixture pockets, with 1 refused; the unified floor reads 20 (Arc) and 17
    (Intersection);
  - on the random sweep, Intersection is refused on 20 of 20 rectangular-island pockets and 20 of 20 round pockets with a
    rectangular island, and both joins on all 16 concentric round islands;
  - on the router's hole floors, it is refused on 229 of 311.
- **It also measures the wrong thing.** The offset reads the largest inscribed circle, which is not the width a cutter
  must pass. The two differ on 7 of 26 fixtures, +7% to +244% [M `pw/truth_numeric.py`]. Neither is always the more
  conservative [M `pwc/adv_run.py` → `pwc/results/adv.log`].
- **A double-normal reader is reliable where two walls face each other.** Take the shortest chord normal to the walls at
  both ends, in the section halfway up the walls, as min(b, c2): b is BRepExtrema double normals, c2 the slice chord.
  - It was right on all 133 pockets with facing walls: 27 fixtures, 60 random, 36 two-island and 10 adversarial
    [M `pwc/results/adv.log`, `pwc/results/fuzz_two_islands*.log`].
  - Neither alone is enough. c2 reads two r5 islands 6 apart as 10.002, and one of 16 axis-aligned island pairs as 40.825
    for 6.088. b reads no width on a filleted triangle whose truth is 19.675.
- **Two hardenings are needed**:
  - a defined width for pockets with no facing walls (a sharp triangle reads nothing; a trapezoid reads its length, 30);
  - the adversarial families committed as fixtures and fuzz.
- **The router can't test width.** It has no closed pocket. Its three trenches read 192, 64 and 84 = 2·(rail_y − 14)
  [M `pw/results/router_summary.md`].
- **Cost.** The recommended readers take 16.0–16.3s on the router's 14 bodies, unoptimised [M `pw/timing_recommended.py`].
- **The base rule doesn't fire either** (§2.2).
- **The size rule is the one at risk.** These findings add solver work (§5, items 5–8) and lint hardening. The plan should
  count its tasks against "about 15" before committing to one milestone.

## 4. The router's hand budget

Worst of the 9 poses, Z low, at 30N wood and 15N aluminium. The per-term models are in `loop_budget.md` §2. Rows:
- **A** is spec §1/§2 as written: the cutter a rod of 0.7–0.8·D over the whole stickout, zero-preload joints about the
  group's centroid.
- **B** is A with the joints taken about the contact's compression edge.
- **C** is B with the cutter a stepped rod: shank at Ø6.35, the flutes at 0.7–0.8·D.
- **D** (recommended) bands the cutter from C's stiff end to B's soft end.

The pass/fail tolerances are 0.1mm at 30N (0.30 N/µm) and 0.025mm at 15N (0.60 N/µm). "nose ≥" is the spindle-nose
break-even.

| reading | X (µm) | Y (µm) | Z (µm) |
|---|---|---|---|
| wood A | 58.9–162.9 **straddles**; cutter (48.0–81.9) and feet (0–24.6) decide; nose ≥ 0.71–0.73 [M `lb/out_budget.txt`] | 62.0–108.0 **straddles** on the cutter; nose ≥ 0.73–0.79 [M] | 18.4–45.7 **passes**, nose ≥ 0.55, with the feet's Mx [M `lbc/out_check_budget.txt` §2] |
| wood B | 58.9–140.1 straddles [M `lbc/out_check_budget.txt` §1] | 62.0–106.9 straddles [M] | passes |
| wood C | 32.7–82.4 **passes**, nose ≥ 1.71 [M `lbc/out_check_combined.txt`] | 35.8–49.2 **passes**, nose ≥ 0.59 [M] | passes |
| wood D | 32.7–140.1 straddles [C, C's stiff end, B's soft end] | 35.8–106.9 straddles [C] | passes |
| aluminium A | 29.5–81.5 **fails even at the stiff end** [M] | 31.1–54.1 **fails even at the stiff end** [M] | 9.3–22.9 passes; nose ≥ 7.25, a 2.1µm margin [M] |
| aluminium C | 16.4–41.3 straddles, the feet alone deciding; nose ≥ 1.75 [M] | 17.9–24.7 passes, but nose ≥ 47 [M] | passes |
| aluminium D | 16.4 to ≥ 66.3, straddles [C: A's soft end is ≥ 66.3 under any joint reading] | 17.9 to ≥ 52.0, straddles [C] | passes |
| aluminium, #201 30mm out, A | 12.4–52.3 straddles (joints closed 12.4–37.1), the feet first [M] | 14.0–24.9 passes [M] | passes |
| aluminium, #201 30mm out, C | 9.4–34.3 straddles, the feet alone [M] | 10.9–17.7 passes [M] | passes |

**The terms that matter.**
- **Along X:** the cutter, the feet (0–24.6µm, bounded), the joints at zero preload (centroid 29.7µm, edge 6.85µm), the
  uprights (3.98–8.38µm) and the carriages (X 2.52–4.50µm, Z 1.46–2.96µm).
- **Along Y:** the cutter, then X's beam torsion (7.45µm). Everything else is 0.1–3.2µm. [M `lb/out_budget.txt`.]
- **Along Z:** the base (6.4–22.4µm with the Mx), X's beam torsion about its shear centre (4.29–5.21µm) and the Y table
  (3.56–4.42µm).
- **Joint closure.** The face-to-face joints stay closed with 4–51N a screw. That is at most a sixth of an M5's 333N at
  0.5N·m with K 0.3 [C 6M/(n·b); `lbc/out_check_budget.txt` §6].

**The pose barely matters.** Soft ends move under 3µm in X and Y and about 8µm in Z over the 9 poses [M].

**Play, apart.** 60–70µm per axis, mostly the nut's 50µm (THK) [C].

**Carriage loads.** At most 37N a block, against Z1's 2.8·P0 = 208N [M, C].

**Do spec §9's expectations hold?**
- **"X straddles on the cutter and the feet"** holds under A, B and D, not under C.
- **"Y passes conditionally on the spindle's break-even"** holds only under C. Its 5 and 15 N/µm are wrong under every
  reading: the break-even is 0.59–0.79 N/µm.
- **"Aluminium fails even at the stiff end"** holds only under A.
- **"After the stickout fix, the feet decide"** holds under A and C.
- **"The weak router fails at the stiff end"** holds (§2.6).
- **Z,** which the spec doesn't give, passes under every reading.

## 5. Spec changes

Each item gives the section, the gist of the current text, and the new text. Nothing here edits the spec.

1. **§Why, "Across the gantry (Y)".** Now: 0.00194mm, rigid carry. Add: `carry()` splits the load 15N + 15N at the two
   rails' screw centroids with no moment. That drops 4.3N·m of the tip's 143.5mm lever (5.9N·m for X)
   [C `hs/out_03_spec.txt`; `kernel/loads.py:261–266`]. The right upright is also grounded at its spares.
2. **§Why, "Along the beam (X)".** Now: "the load runs along the X rails into the ball screw … a free motion". New: the
   gantry stands on the base on one-way contacts only, because the foot brackets are off the path. `holds` grounds
   `x.bed` at its rails, BK, BF and chain, where the carried load enters, and passes "0mm to 0mm" (6.3e-32mm). With the
   brackets on the path, X reads 13.6–25.0µm.
3. **§Why, line 31.** Now cites "x.z.rails[1] is free to turn about x". New: drop it, or re-check it. The 33-part loop's
   true free motions are X's stage sliding along X, Z's plate along Z, and the screws spinning [M
   `hs/out_08b_free_x_rigid.txt`].
4. **§Why, the hand table and its verdicts.** Replace them with §4's table:
   - add a Z column;
   - price the base, X's plate, the Y table and the joints;
   - J becomes 60.5cm⁴ (twist 7.45µm), not "42–57 … the slice settles it";
   - the carriages along X are 4–7.5µm, not ≈3.5;
   - the single-rail roll is 188µm, not 185;
   - drop "5 N/µm at Z mid and 15 at Z low": the nose break-even is 0.59–0.79 N/µm (wood Y);
   - state the aluminium verdict per cutter reading.
5. **§1 Spring and §8 task 2.** Now: "(Unsure: conditioning …)". New:
   - catalog springs are benign;
   - replace `SINGULAR`'s relative cut with a reference-stiffness free-motion test (every spring stiff), then Cholesky
     on the complement;
   - judge "driven" against |F|, not max|g| (`frame.py:250`), with `hsc/c05c_locked_load_repro.py` as the regression
     test;
   - let `_free_part` and `_free_motion` see rotations, so a spinning screw is named as one;
   - adopt `hs/05_spring_closed_form.py`'s cases A–F as unit tests, and `hs/07_conditioning.py`'s sweep as a property
     test against a 50-digit solve.
6. **§4 "Solves" and §11.3 "Speed".** Now: three independent solves per pose and direction, both signs, "about 30s". New:
   - make the check linear: guides and drives as springs, screwed patches closed below decompression, decompression
     checked after;
   - factor once per pose (arms condensed by `_condense`'s P), each band as A + Σα_s·B_s with one Cholesky, the
     directions and signs by back-substitution, the deciding-term swings by low-rank updates;
   - set the target from §1.3: 29–55s for 9 poses plus a 7.8–9.2s build. Say ≤ 60s, or keep 30s and name this scheme
     as the plan's spike.
7. **§4 "a stubby part is taken rigid".** Extend it to the bought blocks sliced today (carriages, caps, BK/BF, nuts).
   Take rails into their beds and carriages into their plates: 224 of 560 beams, 96 of 166 one-way ties. Also merge
   attach points closer than about a section depth: the base's 0.15mm beams and the Z plate's and Z bed's 0.5mm beams.
8. **§5.** Add:
   - `carry` keeps Σ(p − p_h)×f at each share, or carries the load as a wrench;
   - `tip_ok` never goes through `carry`;
   - the spare-grounding fallback never grounds a node that carries a load or locks one, and the verdict names what it
     grounded. `load-not-carried` covers that case.
9. **§1 "Preload range".** Now: beyond 2.8·P0 the soft end takes THK's 4.5× clearance curve. New: not for Z0. Z0 is
   "reduced play to very light preload", P0 ≈ 0, and Hiwin's 63 N/µm is already Z0's stiffness [Q Hiwin Table 3.75 via
   `carriage_and_screw_stiffness.md`]. ×4.5 would turn X's 4.50µm into 20.3µm [C]. Apply the rule only where a preload is
   stated (Z1: 0–0.02·C).
10. **§1 Drive, Kn.** Now: "46–100 … the band's soft end is 46 … (Task 1 checks …)". New: the research's range rests on
    Hiwin's K 182, and the catalog's 255 is 1.40× it. Take M39 at the cut's Fa: the soft end uses K 182 (33.4 N/µm at
    30N), the stiff end the catalog's 255 (53.9). The term is about 2µm either way.
11. **§1 "The tool end", the cutter.** Now: a rod of 0.7–0.8·D over the whole stickout; R1's 0.8·D the stiff end. New:
    the stiff end is a stepped rod (the exposed shank at its own D, the flutes at 0.8·D; derived). The soft end is the
    whole stickout at 0.7·D (MMC as R1 read it). Label both, and name the test: a dial at the tip. Note that MMC's figure is
    for a 4-flute end mill.
12. **§1 / R1's `EndMill`.** Add:
    - ER collets get `insert_min` = ⅔ × the collet's length: 12mm for an ER11 [Q REGO-FIX COL1125 p. 3];
    - `insert=` past the collet's length asks for the spindle's bore (`Spindle(..., bore=)`) or a labelled assumption;
    - the refusal says "inside the collet or the spindle's bore".
13. **§2 face-to-face joints.** Now: with no torque, the soft end is Σk·z² at zero preload (z undefined). New:
    - take z about the contact's compression edge, since an unpreloaded joint in contact pivots there. On X that is
      6.85µm, not the centroid's 29.7;
    - report a closure break-even: "stays closed with ≥ 51N a screw: `screw_fits(..., torque=)`".
14. **§2 T-slot brackets.** Add:
    - a single bracket loaded in the member's torsion turns about its own leg's screw, a friction pivot. With no torque
      its row has no basis: the pinned bound prints "a mechanism" and the verdict is a straddle, not a number;
    - add a row for a rail on T-nuts: bounded, rigid at the stiff end;
    - drop "EC3 pinned" wording for the machined feet. Keep them bounded. The derived 3.6–12.2 kN·m/rad says they sit
      near pinned.
15. **§3 Plates.** Change:
    - the soft-end label becomes "0.025507 at ν 0.3: three independent solves; T&W-K Table 48 at ν 0.25 reproduced; not
      the book's ν 0.3 0.0249";
    - the stiff end becomes ×0.28 against aicad's E·I member;
    - say whether the band multiplies the bending-only or the Timoshenko compliance;
    - orient the plate member along the long span between its support pairs, or refuse the band;
    - cite Li et al. 2015 for the point load's 0.039142.
16. **§3 the base.** Now: "(Unsure: … Ritz … §8's split)". New:
    - no superelement in R2;
    - the base gets a defined plate reading, the ×0.3–2 band around a strip of stated width, valid for in-plane loads;
    - for loads normal to a point-tied plate, ×3 or "bounded";
    - the loop solve carries each foot's moment.
17. **§3 drawn T-slots.** Now: "(Unsure: whether E1's classifier tells …)". New: it doesn't. Any inner wire reads
    "closed" (Bredt), 2.56× or more over its own J on a drawn 40×40 (§2.3, unchecked). Add the criterion as a test on the
    loops: an inner wire, and an outline well under its convex hull. Such a section is held to its open-wall J.
18. **§3 twin beams and §11 torsion.** Keep 8–31µm, but state the end conditions. aicad's roll part is 8.3–32.3µm with
    Timoshenko shear, plus 0.9–3.5µm of common bending. For item's 40×40: both ends held, load at mid-span, G 26GPa
    (Hydro), St Venant only: 230µm.
19. **§4 Inputs, `work`.** Now: −F at the tip's projection onto the work's nearest face. New: −F at the tip's own point,
    carried rigidly into the work part. The old rule leaves a couple of 1.17N·m at Z mid and 2.37 at Z high, and at Z low
    the tip is 1mm into the board [C, M].
20. **§4 Inputs, `work`'s data.** The spoilboard is MDF, which has no stiffness data: `mechanical_of` covers printed and
    metal only (`kernel/structure.py:_path_info`) [code]. So §4's refusal would refuse the example's own call. New: the
    `work` part is taken rigid and named as an omission ("the work: rigid, not priced").
21. **§4 "What it builds", the loop.** Add two checks:
    - a `joint()` between parts that don't touch is not a link (today `connections.Graph` reads one across 212mm);
    - a T-nut `.on(slot)` must lie in its profile.

    Name the floating part in the refusal.
22. **§4 deciding terms.** Rank by swing and print the top few. When no single term crosses the target, say "the
    combination decides". This is the usual wood case under the stepped cutter.
23. **§4 `play-exceeds`.** Expected to fire at the aluminium point: 60–70µm of play against 25. The example's docstring
    says the firmware takes out the nut's play.
24. **§6 `cnc-pocket-depth`.** Now: "the width the floor outline survives an inward offset of". New:
    - the narrowest double-normal chord in the section halfway up the walls, min(BRepExtrema double normals, slice chord);
    - a pocket with no facing walls takes its inscribed circle (rule to be fixed in the plan);
    - `Holes` faces and their edges are never walls or chord ends;
    - a dog-bone or slot end counts at its own diameter;
    - no `MakeOffset`, no shapely.
25. **§6 `cnc-inside-corner`.** Read r from the walls' faces: a concave cylinder gives its radius, a concave line edge is
    sharp. Drop an edge one of whose faces is reached along its own normal (a floor edge for another setup). This drops an
    open notch's back corners, so `cnc-setups` must count that side.
26. **§6 `cnc-thin-wall`.** Read with BRepExtrema double normals, testing edge and vertex supports, not aicad's planar
    `thin_walls`, which got 5 of 14 router bodies right. Grow tapped holes to the thread's major diameter. Base's M5 and
    M6 taps then leave 0.076mm, an error [C 5.576 − 2.5 − 3.0; M `pwc/tap_walls.py`].
27. **§6 `cnc-undercut`.** Rays as written. Add that a slot open at both ends reads as reachable along it, so a T-slot
    cutter must be named.
28. **§6, a new info lint (optional): acute material edges under 45°.** It finds X's motor plate's two 27.4° knife edges
    [C acos(3.55/4); M `pw/feather_edges.py`].
29. **§6, cost.** The B-rep readers took 16.0–16.3s on the router unoptimised. Budget a perf pass in task 12.
30. **§9 router showcase.** Change:
    - X "straddles on the cutter and the feet" stands under the banded cutter;
    - Y becomes "straddles on the cutter" under the band;
    - drop the 5/15 N/µm;
    - the stickout move is a shorter catalogue cutter (Onsrud 63-620, "typical", single-flute, so restate its
      `cutting_force`) or `insert=` with a measured bore. The #201 cannot sit deeper on sourced data;
    - add the lint findings: Base's 0.076mm tap wall, and X's motor-plate knife edges;
    - the aluminium `tip_ok` after the stickout fix shows the feet deciding under every reading.
31. **§9 weak router.** Change:
    - state its geometry: the 4040's axis at z 328.5, the lever 199.5mm at Z mid;
    - list its terms: beam torsion 400–600µm; single brackets 332µm at 1.8 kN·m/rad (5.7–8.5× the torsion at the
      central value); X's single-rail roll 200µm; Z's roll 15–17µm;
    - the design moves run brackets first, then twin beams, which must restore X's second rail, then two Z rails;
    - give `lib/stage.py` rail offsets and `Router` a beam-joint method.
32. **§11.1 carriages.** Pin the roll at 2.66×10³ N·m/rad and 188µm (or 185–190), labelled a geometric estimate. The 2 × 2
    pitch test states which springs are on: 6.7µm radial only, 5.2–5.9µm with per-block moment springs.
33. **§11.1 the lever.** Now: "70–120 N/µm and 3.3×10⁵ at a 0.24m arm give 2.9–5.4". New: "Eqs. 4–6, Ks 7e7/7e7/1.2e8 N/m,
    Kθ 3.3e5/3.3e5/5.2e5 N·m/rad, Lz 241.8mm, Ly 267.8mm give 2.91, 5.39, 4.32 N/µm".
34. **§11.1 the cutter.** "A 6mm cutter 35mm out deflects 46–78µm at 50N" bakes in the whole-stickout rule. Label it, and
    add the stepped rod's figure.
35. **§11.1 plates.** Test against Batista only (T&W-K Tables 47 and 48 are 3-digit checks). The 0.0255 label changes as
    in item 15.
36. **§11.3 real models.** "The cutter first, the feet deciding X" holds under the banded cutter. Add Z's expected pass.
37. **§8 the split.** Record §3's decision: no split for pocket width or the base. Count the tasks after items 5–8 and
    24–26 before committing to one milestone.

## 6. New OpenCascade issues

The next free number is OCCT-051: OCCT-049 is on `w1`, OCCT-050 on master. All repros below are pure OCP unless marked
"aicad-level".

1. **OCCT-048 widened: `MakeOffset` with `GeomAbs_Intersection` is not done on any face with an all-line hole.** This is
   not about concentricity. It refuses:
   - a rectangular hole, centred (OCCT-048's square ring) or not (4 × 4 at (12, 8); 16 × 10 at (8, 3));
   - a triangular, hexagonal, L-shaped or 0.5mm-square hole;
   - triangle and hexagon outlines with a square hole.

   A hole with an arc edge offsets. Arc joins offset all of these. Repro: `pw/repro_makeoffset_refusals.py` (cases D, G1–G3;
   log beside it) and `pwc/check_g_more.py` (`pwc/results/check_g_more.log`).

   It also depends on orientation (aicad-level): F08's FORWARD annulus floor is refused and F21's REVERSED counterbore floor
   offsets [M `pw/probe_floor_orientation.py` → `pw/results/floor_orientation.log`]. Class: refusal (detected).
2. **Proposed OCCT-051: `MakeOffset` returns silently wrong loops.**
   - Case F: a disc r20 with a 4 × 4 hole at (3, 2), Intersection, t 0.5. One wire of area 391.79, where the truth is
     1194.59 less 25.00.
   - Case H: a disc r20 with an r10 hole 5 off centre, past the pinch:
     - Arc is done with 0 wires;
     - Intersection gives one growing loop, 376, 879 and 959 at t 2.6, 4 and 7, where the true crescents are 453.5,
       255.9 and 12.6.

   Repro: `pw/repro_makeoffset_refusals.py` (cases F, H) and `pwc/check_makeoffset.py`.

   aicad-level consequence: `kernel/sections.py` `_core` takes case F's loop silently. It reports `core = "offset"` and
   area_eff 966.38 against 421.92, 2.29× too stiff [M `pw/probe_sections_core.py` → `pw/results/sections_core.log`]. The
   fix is to validate `_core`'s loops and fall back to `_loops_core`, which already gives F's 1169.591
   [M `pwc/check_reversed_retry.py`]. Class: wrong geometry (silent).
3. **Proposed OCCT-052: `MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way.**
   - OCCT-048's r10/r8 annulus, reversed, gives loops r9.5 and r7.5. The hole should be r8.5.
   - A 20 square with a concentric r8 hole is right as built (r8.5) and wrong reversed (r7.5), with both joins.

   So a Reversed() retry turns a refusal into silent wrong geometry. Repro: `pwc/repro_reversed_offset_wrong.py` (log
   beside it). Class: wrong geometry (silent).
4. **Proposed OCCT-053: `MakeOffset`'s collapse is ambiguous.** A single-edge disc r10 offset past its radius is "not
   done". A 30 × 16 rectangle past its inscribed radius, or a disc of 2–4 arcs, is done with 0 wires. Repro:
   `pw/repro_makeoffset_refusals.py` (cases A, E) and `pw/probe_makeoffset_overshrink.py`. Class: misleading error.
5. **Proposed OCCT-054: `BRepPrimAPI_MakePrism` of a planar face along its own plane.** It reports done and returns a
   SOLID of volume 0 that `BRepCheck_Analyzer` calls valid. `BRepAlgoAPI_Common` of it with a pocketed box is not done. A
   3° tilt gives a proper wedge, 754.67mm³. Repro: `pw/repro_prism_in_plane.py` (log beside it). Class: wrong geometry
   (detected).
6. **Quirk (documented semantics): `BRepExtrema_DistShapeShape` puts the minimum on vertices.** For parallel planar faces
   it reports the minimum at their vertices (`IsVertex`, 4 solutions). It does the same for partial overlaps (`IsOnEdge`)
   and for a face against a parallel face (`IsVertex`/`IsInFace`). A double-normal filter must test the faces' normals,
   and edge and vertex cones. Repro: `pwc/check_extrema_vertex.py` (`pwc/results/check_extrema_vertex.log`).

**Not OpenCascade** (aicad issues met on the way, each covered by a spec change above):
- `carry`'s dropped moment (item 8);
- the spare grounding and the relative "driven" test (items 5 and 8; repro `hsc/c05c_locked_load_repro.py`);
- `joint()` across a gap read as a link (item 21);
- `EndMill(insert=)` (item 12);
- `no_interference(self)` ending a build in a raw `TypeError` [M `unsure_items.md` §2].

No OCCT crash or refusal came up in the router builds (one cold build with 156 checks, about 23 builds without checks),
in the slicing of 33 members, or in the weak router's builds.
