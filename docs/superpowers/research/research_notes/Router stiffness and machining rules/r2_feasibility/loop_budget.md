# R2 feasibility: the router's tip-to-work loop as a hand budget

2026-10-13. Spec §8 task 1, in part: every member and joint between the #201's tip and the spoilboard, each one's
compliance band under the 30N cut along X, Y and Z at R2's 9 default poses, the budget per axis with its verdict
against both tolerances, and what today's beam model can read. Worktree `r2-feas` (master 09de6b39); read-only.

**Where numbers come from.** [M] measured: a probe in `probes/loop_budget/`, run from the worktree as
`cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<probes/loop_budget/file>"`, with
its output file named. [C] computed: the formula is given. [Q] quoted: the source is named, usually a catalog
value that `budget.py` reads from `aicad.parts` at run time.

| probe | what it does | output |
|---|---|---|
| `budget.py --poses --al` | the whole budget: 27 terms, 9 poses, 3 axes, both tolerances, variants, checks (about 12s) | `out_budget.txt` |
| `plate_fe.py` | a conforming BFS Kirchhoff plate FE on rectangles, point and patch supports, rigid feet; self-check | stdout (β 0.03914) |
| `section_j.py` | St Venant J by Prandtl's stress function (finite differences) for the router's three U beds | `out_section_j.txt` |
| `members_probe.py all` | today's `holds` model-building on two loop paths: members, sections, joints, validity | `out_members.txt` |
| `aicad measure` (two commands below) | the loop's geometry, mid-travel and at a corner with Z low | `out_measure_mid.txt`, `out_measure_corner_zlow.txt` |

Geometry commands (from `examples/router`):
`uv run aicad measure parts/router.py "bbox(base)" "bbox(left)" … "x.z.cutter.tip.center"` (32 expressions, mid-travel)
and `uv run aicad measure parts/router.py -o z_pos=-40mm -o x_pos=150mm -o y_pos=-150mm "bbox(x.z.cutter)" …`.

## Answers in brief

1. **X straddles, as spec §9 expects.** The band is 58.9–162.9µm at the worst pose, 0.18–0.51 N/µm against a 0.30
   N/µm target [M `out_budget.txt`]. The deciding terms are the cutter (48.0–81.9µm) and the foot angles (0–24.6µm),
   as §9 says.
2. **Y straddles; it does not "pass conditionally".** The band is 62.0–108.0µm at x 0, y −150, Z low [M], and the
   cutter alone decides it. Pricing only the spec's own five Y rows with these numbers gives 60.7–95.9µm, a
   conditional pass with a 7.3 N/µm break-even [M]. The terms the hand table left out add 12.1µm at the soft end:
   - X's plate, 3.2µm;
   - the Z bed's four M5 at zero preload, 2.8µm;
   - the base, 2.4µm;
   - smaller ones.

   Even with every joint closed (a torque stated), Y is 62.0–103.9µm, still a straddle. The spindle's break-even is
   therefore the straddle's stiff-end figure, 0.73–0.79 N/µm over the 9 poses [M]. The spec's 5–15 N/µm does not
   apply.
3. **Z passes even at the soft end:** 15.4–39.2µm, against a 100µm target [M]. Its top term is the base
   (3.97–19.16µm, plate FE) [M].
4. **Aluminium (15N, 25µm).**
   - X and Y fail even at the stiff end, at 29.5 and 31.1µm [M].
   - With the #201 30mm out, Y passes (14.0–24.9µm) and X straddles (12.4–52.3µm; with the joints closed,
     12.4–37.1µm). The feet head X's deciding terms, as §9 expects [M].
   - Z passes, 7.8–19.7µm, with a 2.81 N/µm break-even [M].
5. **X's beam has J = 60.5cm⁴.** Prandtl FD gives 60.5 [M `section_j.py`]; today's slicer reads 61.3cm⁴ at plain
   stations [M `members_probe.py`]. The spec's 42–57cm⁴ (two Roark sums) are both low. The beam's twist is 7.45µm in
   Y at Z low, mid-span [C].
6. **Spec §2's zero-preload soft end adds 29µm to X for joints that stay shut with almost no preload.** The Z bed–X
   plate joint gives 15.5µm and the beam–upright joints 13.3µm [M]. Yet each joint stays closed (M < M_dec) with
   little preload a screw [C, M_dec ≈ ΣF_p·b/6]: the Z bed's 34–35N, the beam ends' 26–51N, Y's bed's 4–14N. That is
   at most a seventh of the 333N an M5 gets from 0.5N·m (F = T/(K·d), K 0.3). About the contact's far edge
   instead of the centroid, the same joints give 5.7µm, not 29.7 [M].
7. **What today's model reads.**
   - X's U and the uprights read as beams.
   - The foot angles read as 40mm members with "line" screw joints: effectively rigid to pinned.
   - The base reads as a 534-wide strip along x, and its validity flips with the path.
   - The Z plate with its cradle, and the Z bed, are sliced across the span that carries the load, not along it, so
     that bending can't be read (small here: under 0.5µm each).
   - `carry()` drops the tip's lever moment, a finding holds_solver.md also reached independently.

   Details are in §4.
8. **Play, apart:** 60–70µm on each axis, most of it the nut's 50µm (THK) [C].

## 1. The loop as built (Q1)

World frame, mm: the base's top at z 0; X along the beam, Y along the table's travel. Mid-travel unless stated. "Z
low" is `z_pos = -40mm`, where the tip is at z 89, 1mm into the spoilboard. Positions are [M] from the measure
outputs; sections are [M] from `section_j.py` or [Q] from the part's source file.

| # | member or joint | as built | from |
|---|---|---|---|
| 1 | cutter, Carbide 3D #201 | Ø6.35, OAL 63.5, flutes 19.05, shank 44.45. 45.5 out of the ERM11 nut. Tip z 129, or 89 at Z low | [M] bbox(x.z.cutter); [Q] `tool_data.C3D_201`, `stickout()` |
| 2 | collet and spindle nose | ERM11: nut Ø16 × 12, grips 18 deep. Nose: the clamp band's edge to the nut's face, 45 (`NOSE`, stated) | [Q] `router.py`, `tool_data.ERM11` |
| 3 | spindle, DC52_500W | Ø52 × 200, z 174.5–374.5 (134.5–334.5 at Z low) | [M] |
| 4 | clamp: cradle and 2 caps | cradle 106 (z) × 84 (x) × 31 (y) with a Ø52 groove. Caps 36 long at ±35 along z, 2 M5 each at x ±34. `joint(plate.saddle, spindle.clamp)` | [Q] `router_parts.py`; [M] bbox(x.z.cap_a, cap_b) |
| 5 | Z plate | slab 165 (x) × 150 (z) × 12 at y 31–43, cradle at y 0–31, nut boss 30 × 44 × 50 at y 43–93 | [M] bbox(x.z.plate) |
| 6 | Z plate to its carriages | 16 M3, 4 a block on 20 × 20 | [Q] `stage.py` `Plate.cscrews` |
| 7 | Z carriages, 4 MGN12H | rails at x ±56, rail y 48–56. Blocks at the plate's z ± 42.5 (85 apart): z 190 and 275 at Z low | [M] bbox(x.z.carriages): z 167.3–297.7 at Z low |
| 8 | Z rails to Z bed | 2 MGN12 × 240, 10 M3 each | [M], [Q] |
| 9 | Z drive | SFU1204 × 198, BK10 at the top (z 355.5), BF10 at z 194. Nut centre z 267.5 + z_pos: 128 from the BK10 at Z low. Screw axis x 0, y 73. Slit coupler (25 class), NEMA 23 | [M] bbox(x.z.nut, x.z.bk, x.z.bf) |
| 10 | Z bed | U: floor 140 × 14 at y 95–109, ribs 28 × 39 at x ±56. 250.7 long (z 152.5–403.2). J 62.4cm⁴ | [M] bbox; [M] `section_j.py` |
| 11 | Z bed to X plate | 4 M5 × 12 at x ±24 and z 272.5 ± 112, onto X's plate's face (y 109) | [Q] `ZStage.make_bed` (mount 112/24), `XPlate.z_taps` |
| 12 | X plate | slab 150 (x) × 245 (z) × 12 at y 109–121, plus boss. z 150–395 | [M] bbox(x.plate) |
| 13 | X plate to its carriages | 16 M3 | [Q] |
| 14 | X carriages, 4 MGN12H | blocks at x_pos ± 50. Rails at z 226.5 and 318.5 (92 apart), on the beam's face at y 134 | [M] bbox(x.carriages, x.rails) |
| 15 | X drive | SFU1204 × 410: BK10 at x 185 (by the right upright), BF10 at −188.5. Nut at x_pos − 5, so a = 340 / 190 / 40 | [M] bbox(x.nut, x.bk, x.bf) |
| 16 | X bed (the gantry beam) | U open toward the tool: floor 120 (z) × 14 at y 173–187, ribs 28 × 39 at y 134–173. 464.7 between the uprights (x −235 to 229.7). I 6.78e6 (vertical), 9.71e5 (horizontal), J 60.5cm⁴, centroid y 165, shear centre y ≈ 198.5 | [M] bbox(x.bed); [M] `section_j.py` |
| 17 | beam to uprights | 4 M5 at each end, at y 144/164 and z 226.5/318.5. The beam's end face (53 × 120) bears on the upright | [Q] `Upright.bed_screws`, `Bed.end_taps` |
| 18 | uprights | left plate and X's motor plate, each 15 (x) × 160 (y 100–260) × 342.5; x −250..−235 and 229.7..244.7 | [M] bbox(left, x.mplate) |
| 19 | upright to base | stands on the base (contact) and two foot angles on its outer face, at y 125 and 235 | [M] bbox(brackets_l, brackets_r) |
| 20 | foot angles (4) | 6061, foot 40 × leg 45 × 8, 50 wide. 2 M5 across into the upright at z 24; 2 M5 down into the base, 26 from the upright (x −276 and 270.7) | [Q] `FootBracket`; [M] |
| 21 | base | 585 × 534 × 12 (x −295..290, y −262..272). Its 5 feet are off the loop, which is self-balanced | [M] bbox(base) |
| 22 | base to Y bed | 8 M5 × 12 at x ±60, y ±120 and ±215 | [Q] `router.py` `Y_MOUNTS` |
| 23 | Y bed | U: floor 248 × 14, ribs at x ±110, 500.2 long, z 0–53. J 72.2cm⁴ | [M] |
| 24 | Y rails and carriages | 2 MGN12 × 500 at x ±110, rails at z 53–61. Blocks at y_pos ± 75 (150 apart) | [M] |
| 25 | Y drive | SFU1204 × 428: BK10 at y 202.5 (the back), nut at y_pos − 5, so a = 357.5 / 207.5 / 57.5. Screw axis z 36 | [M] bbox(y.nut, y.bk) |
| 26 | Y table | 340 × 340 × 12 at z 66–78, plus boss; 16 M3 on its blocks | [M] bbox(y.plate) |
| 27 | spoilboard (the work) | MDF 340 × 340 × 12 at z 78–90; 4 M5 countersunk at ±160 | [M] bbox(y.spoil) |

Off the loop: the feet, the drag chain, the tray and board, the BF10s (floating: they carry nothing along the
screw), the Y and Z motor plates, and the motors. The motors enter only as the drives' omitted holding stiffness.

## 2. Each term's band at 30N (Q2)

**Catalog values, read from the code at run time** [Q]:
- **MGN12H:** `stiffness("Z0")` 63 N/µm (Z1 81), C 3720N, C0 5880N, M0X 38.2N·m, body 32.4mm, block 45.4mm. The
  derived roll k·(M0X/C0)² is 2.66 kN·m/rad; pitch k·L²/12 is 5.5–10.8 kN·m/rad.
- **SFU1204:** `nut_k` 255 N/µm (TBI), Ca 5.8kN (Phidgets) and 8.85kN (`ca_alt`, TBI), root 9.7mm, lead 4mm, play
  0.05mm.
- **BK10:** rigidity 65 N/µm (THK).
- **Coupler:** `coupler(6.35, 8, kind="slit")` picks `COUPLER_SLIT_25_6_35X8` at 380 N·m/rad (Misumi). Its value is
  stored in N·m.
- **Cutter:** `stickout(C3D_201, ERM11)` = 45.5mm.
- **Moduli:** `METAL` aluminium_6061 E 69GPa (G 26GPa, the research's), carbide 600GPa; THK's screw E 206GPa.

Each term below gives its model and its band, stiff end first. The µm values are along the cut at the worst pose,
wood, 30N [M `out_budget.txt`].

- **Cutter.** 3EI/L³ on a rod of 0.8 to 0.7 × 6.35, E 600GPa, L 45.5: 48.0 to 81.9µm across the tool [C, matching
  the spec's 48–82]. Along it, FL/EA gives 0.11–0.15µm. The spec's "0.6–1.1 N/µm" is the research's 35mm figure;
  at 45.5mm out the cutter is 0.37–0.62 N/µm [C].
- **Spindle nose and collet:** omitted, priced as a break-even (§3).
- **Clamp (cradle and caps):** rigid, named, as spec §1 says.
- **A stage (Z, X, Y): carriages and drive.**
  - **Model.** A rigid plate on four blocks plus the drive as an axial spring at the nut, K = Σ Aᵀ·k·A. Each term's
    share is its strain energy, so carriages and drive add up exactly. Block springs:
    - normal: the mean of radial and reverse;
    - lateral and reverse: 1.0× radial at the stiff end, 0.5× at the soft end (spec §1);
    - free along the rail;
    - own pitch on the 45.4 block at the stiff end, the 32.4 body at the soft end.
  - **Drive.** 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc + 1/K_torsion:
    - Ks = A·E/a (THK eq. 38), root 9.792 at the stiff end, 9.7 at the soft end;
    - Kn by Hiwin M39 at Fa equal to the cut: 53.9 / 46.8 N/µm at 30N, 42.8 / 37.2 at 15N (Ca 5.8 / 8.85kN) [C];
    - Kb 65;
    - Kc = 380·(2π/0.004)² = 938 N/µm [C];
    - the motor is omitted.

    The drive comes to 15.7–26.3 N/µm over a = 357.5 to 40mm [M].
  - **Values:**
    - X carriages: 2.52–4.50µm in X, 1.98–2.62 in Y, 1.05–1.47 in Z.
    - Z carriages: 1.46–2.96 in X, 1.36–1.88 in Y, 0.32–0.45 in Z.
    - Y carriages: 0.06–1.19.
    - X drive (X): 1.77–1.87.
    - Y drive (Y): 1.81–1.91.
    - Z drive (Z): 1.33–1.41.
- **Z plate and cradle.** The caps sit at ±35, inside the block rows at ±42.5, so the slab (165 × 12) spans 7.5mm
  between them. Priced as a beam, ×0.3 to ×2 (the spec §3 band): 0.08–0.51µm in Y, about 0 in X and Z [C]. In
  effect it is a block.
- **Z bed.**
  - In Y: a simply supported beam between its M5 rows (224 apart), loaded at the pulled block row, 0–0.36µm.
  - In X: its own twist (J 62.4cm⁴), 0–0.39µm.
  - Its floor bearing on X's plate makes the stiff end 0 [C].
- **X plate, by plate FE.**
  - Stiff end: 0. Z's bed's 140-wide floor, bonded over the plate, lies over the blocks' faces.
  - Soft end: Z's bed hangs on its 4 M5 only, and the plate is held at its blocks' 16 M3. That gives 3.37 (X), 3.21
    (Y) and 0.82 (Z) µm [M].
  - The spec's ×0.3–×2 band around a 66mm-overhang beam (4.17µm) is 1.25–8.34µm. The FE's soft end lies inside it.
- **X beam torsion.** F·h²·a·b/(G·J·L), with J 60.5cm⁴, G 26GPa and the ends held against twist (the uprights,
  in-plane), no warping credit [C].
  - Y: h = 272.5 − 89 = 183.5, giving 7.45µm at mid-span (4.2–4.5 at x ±150) [M].
  - Z: h is the shear centre's y, 180–198.5 (from the floor's centreline to a thin-wall channel's), giving 4.29–5.21µm.

  This Z term is new: the spec's table has no Z column.
- **X beam bending,** fixed to pinned ends:
  - Y (horizontal, I 9.71e5): 0.23–0.94µm.
  - X, under the cut's couple F × 165 about z: 0.47–1.04µm.
  - Z: about 0.05µm.
- **X's sway: uprights, feet, beam joints.** A 2D portal (`budget.py` `portal()`): two 15 × 160 uprights bending
  about their weak axis (EI 3.1e9 N·mm²), the beam (I 6.78e6), the tip hung at x_pos.
  - Uprights:
    - stiff end: feet rigid, height to the beam's bottom face (212.5), 3.98µm;
    - soft end: height to the beam's axis (272.5), 8.38µm.
  - Feet (bounded, spec §2): rigid to pinned, adding 0 to 24.57µm.
  - Beam–upright joints: rigid, or Σk_s·z² = 4 × 10kN/mm × 46² = 8.46e7 N·mm/rad plus the tension side's 4k_s,
    adding 0 to 13.34µm.

  The spec's own reading (height 272.5, rigid joints) gives 8.4µm (feet rigid) to 33.0 (pinned) [M], matching its
  "8–33µm".
- **Gantry yaw (X).** The cut's couple F × 165 about z, as ±10.3N in the uprights' own plane, with the feet rigid or
  rocking: 0.14–2.28µm [M].
- **Uprights in their own plane (Y):** 0.10µm. Feet:
  - rocking in Y: 0–0.48µm;
  - lifting in Z: 0–0.56µm, which assumes the gantry's weight does not keep the contact closed (it does, under 30N).

  Both use one angle's leg as a 22mm cantilever (41 N/µm) in series with its 2 M5 (k_s each): 13.5 N/µm, 246
  kN·m/rad of rocking [C, derived, unverified].
- **Base, by plate FE.** 585 × 534 × 12, free, ν 0.33, a 117 × 107 BFS mesh. Each upright's foot is a rigid body.
  - Stiff end: the foot is the footprint and its angles' feet; Y's bed is bonded over its 248 × 500 footprint.
  - Soft end: the foot is the footprint and its angles' screws; Y's bed holds the base at its 8 M5 only.
  - Results: Y 0.94–2.44µm, Z 3.97–19.16µm, X about 0 (in-plane) [M].
  - A foot's tilt stiffness: 18–29 kN·m/rad about y, 49–122 about x [M].
- **Joints at spec §2's soft end** (zero preload, k_s 10kN/mm a screw, Σk_s·z² about the group's centroid, n·k_s
  along the normal in tension; stiff end rigid):
  - Z bed–X plate: 15.47 (X), 2.76 (Y), 0.71 (Z) µm;
  - Y bed–base: 0.84 (X), 0.10 (Y), 2.72 (Z) µm;
  - the carriage joints (16 M3, 4k_s a block in series with the reverse side): at most 0.44µm;
  - the nut flanges (6 M4): 0.50µm.
- **Y table, by plate FE.** 340 × 340 × 12 on its 4 blocks (their faces, or their M3), the work's load at the
  tip's projection: 3.56–4.42µm in Z at the corner pose [M].
- **Spoilboard (MDF):** omitted. aicad has no stiffness for MDF.

**Unit checks against the research** [M, `out_budget.txt` header]:
- 2 × 2 MGN12H 50mm apart with the tip 145mm out at 50N: 7.1µm, against the research's 6.7µm pitch plus 0.2µm
  translation;
- SFU1204 400mm from its BK10 at 50N: 15.8 N/µm, against about 17 (nut at 70) or 15 (with the motor);
- the lever: 70 N/µm and 3.3e5 N·m/rad 240mm from the tip give 5.3 N/µm, against the research's 5.4 for one arm;
- item 40×40 torsion: 230µm, against 230;
- `plate_fe.py`: a square on its corners under a centre point load gives β = 0.03914, the converged value (Li et
  al., the plate_coefficients probe).

## 3. The budget per axis, and the verdicts (Q3)

Shares are taken at each band's middle: the term's mean of low and high, over the mean total. Rows under 0.3% and
the "nothing along this cut" rows are dropped; the full tables are in `out_budget.txt`.

**Along X, worst pose x −150, y −150, Z low (wood, 30N)** [M]

| term | low µm | high µm | share | kind |
|---|---|---|---|---|
| cutter | 48.02 | 81.93 | 58.6% | derived (MMC rule) |
| feet (foot angles) | 0 | 24.57 | 11.1% | bounded |
| Z bed–X plate joint (4 M5) | 0 | 15.47 | 7.0% | unverified (spec §2 soft end) |
| beam–upright joints (2 × 4 M5) | 0 | 13.34 | 6.0% | unverified (spec §2 soft end) |
| uprights (sway) | 3.98 | 8.38 | 5.6% | derived |
| X carriages | 2.52 | 4.50 | 3.2% | sourced + derived |
| Z carriages | 1.46 | 2.96 | 2.0% | sourced + derived |
| X drive (a 340) | 1.77 | 1.87 | 1.6% | sourced + derived |
| X plate | 0 | 3.37 | 1.5% | derived (FE) |
| gantry yaw | 0.14 | 2.28 | 1.1% | derived |
| Y carriages | 0.59 | 1.19 | 0.8% | sourced + derived |
| X beam bending | 0.47 | 1.04 | 0.7% | derived |
| Y bed–base joint, nut flange, Z bed, carriage joints | 0 | 1.99 | 0.9% | |
| **total** | **58.9** | **162.9** | | **0.184–0.509 N/µm** |

**Along Y, worst pose x 0, y −150, Z low** [M]

| term | low µm | high µm | share | kind |
|---|---|---|---|---|
| cutter | 48.02 | 81.93 | 76.4% | derived |
| X beam torsion (J 60.5) | 7.45 | 7.45 | 8.8% | derived |
| X carriages | 1.98 | 2.62 | 2.7% | sourced + derived |
| Y drive (a 357.5) | 1.81 | 1.91 | 2.2% | sourced + derived |
| base | 0.94 | 2.44 | 2.0% | derived (FE) |
| Z carriages | 1.36 | 1.88 | 1.9% | sourced + derived |
| X plate | 0 | 3.21 | 1.9% | derived (FE) |
| Z bed–X plate joint | 0 | 2.76 | 1.6% | unverified |
| X beam bending | 0.23 | 0.94 | 0.7% | derived |
| Z plate and cradle, nut flange, feet, carriage joints, Z bed, uprights, Y carriages, Y bed joint | 0.24 | 2.80 | 1.9% | |
| **total** | **62.0** | **108.0** | | **0.278–0.484 N/µm** |

**Along Z, worst pose x −150, y −150, Z low** [M]

| term | low µm | high µm | share | kind |
|---|---|---|---|---|
| base | 3.97 | 19.16 | 42.4% | derived (FE) |
| X beam torsion (shear centre) | 4.29 | 5.21 | 17.4% | derived |
| Y table | 3.56 | 4.42 | 14.6% | derived (FE) |
| Z drive (a 128) | 1.33 | 1.41 | 5.0% | sourced + derived |
| Y bed–base joint | 0 | 2.72 | 5.0% | unverified |
| X carriages | 1.05 | 1.47 | 4.6% | sourced + derived |
| Y carriages | 0.80 | 1.08 | 3.4% | sourced + derived |
| X plate, Z carriages, Z bed joint, feet, nut flange, cutter, joints | 0.44 | 3.69 | 8.5% | |
| **total** | **15.4** | **39.2** | | **0.77–1.94 N/µm** |

**Over the 9 poses (Z low)** [M]:
- **X:** 58–163µm, a straddle at every pose; spindle break-even 0.71–0.73 N/µm.
- **Y:** 59–108µm, a straddle at every pose; break-even 0.73–0.79 N/µm.
- **Z:** 12–39µm, a pass at every pose; break-even 0.44–0.49 N/µm.

The pose moves totals by under 3µm in X and Y (the screw's a and the beam's mid-span), and Z by 8µm (the table's
overhang, the base's split).

**Verdicts** (the target k = F/δ; the break-even is the spindle-nose stiffness that keeps the stiff end's pass on a
straddle, or the soft end's pass on a pass):

| case | X | Y | Z |
|---|---|---|---|
| wood, 0.1mm at 30N (0.30 N/µm) | straddles: cutter, feet; nose ≥ 0.73 | straddles: cutter; nose ≥ 0.79 | passes; nose ≥ 0.49 |
| the same, joints closed (a torque stated) | straddles, 58.9–132.5 | straddles, 62.0–103.9 | passes, 15.4–34.8 |
| the same, #201 30mm out, joints closed | passes, 24.7–74.0; nose ≥ 1.16 | passes, 27.8–45.5; nose ≥ 0.55 | passes; nose ≥ 0.46 |
| aluminium, 0.025mm at 15N (0.60 N/µm) | fails even at the stiff end, 29.5 | fails even at the stiff end, 31.1 | passes, 7.8–19.7; nose ≥ 2.81 |
| aluminium, #201 30mm out | straddles, 12.4–52.3 (joints closed 12.4–37.1): feet first | passes, 14.0–24.9 | passes |
| aluminium, #201 19.05mm out (insert = whole shank) | straddles, 7.3–43.6 (closed 7.3–28.4): no single term decides | passes, 8.8–16.1 | passes |

The variants are measured at the base case's worst pose [M], except the "30mm out, joints closed" wood row, which
is the worst over all 9 poses [M].

**Spec §9 against these numbers:**
- **X:** "straddles on the cutter and the feet" is borne out.
- **Y:** "passes conditionally on the spindle's break-even" is not borne out. Y straddles on the cutter alone.
  - The spec's five rows add up to 60.7–95.9µm here (a pass, nose ≥ 7.3 N/µm). The unpriced 12.1µm of the soft end
    tips it: X's plate 3.21, the Z bed joint 2.76, the base 2.44, beam bending 0.94, Z plate 0.51, nut flange 0.50,
    feet 0.48, carriage joints 0.76, Z bed 0.36.
  - The spec's Z-mid and Z-low break-evens (5 and 15 N/µm) come from that unpriced margin.
  - The showcase story still works: the stickout fix passes both X and Y for wood once a torque is stated.
- **Aluminium:** "fails even at the stiff end … at 30mm out … the foot angles then decide it" holds for X.

**Where the feet probably sit.** An angle's heel bends at 2 × EI/L per leg, in series, about 7.0 kN·m/rad for two
angles. In series with the base's tilt from the FE (18–29 kN·m/rad), that gives a foot fixity of 5.1–5.7
kN·m/rad, so S·L/EI = 0.44–0.50: EC3 calls that pinned below 0.5 [C, derived, unverified]. X's sway with it is
24.8–25.4µm, against 8.4 with rigid feet and 33.0 pinned [M]. The machined angles therefore sit near the pinned
bound. No test anchors this, so it supports the spec's keeping them bounded ("stiffen it or test it") and
suggests the straddle resolves toward the soft end.

**Play, apart** (worst-case sums at Z low) [C]:
- X: the nut's 50µm (THK A15-19) plus Z0's 3µm at Z's and X's blocks, turned through their levers (8.1 and 8.5) and
  Y's 3.0: 70µm.
- Y: 67µm.
- Z: 60µm.

Play alone is under 0.1mm, but it is twice the aluminium target.

**Carriage block loads** [M]: at most 37N on one block (X's, under the Y cut). Z1's 2.8·P0 is 208N (P0 = 0.02·C =
74N), so a Z1 block stays preloaded. HIWIN's Z0 is "reduced play to very light preload": its P0 is about 0, so the
spec's preload-exceeded rule would fire on every Z0 block (open question 3).

## 4. What today's beam model reads (Q4)

Measured with `members_probe.py all` on two paths under the 30N cut at `x.cutter.tip`:
- the gantry: `x.bed, left, x.mplate, brackets_l, brackets_r, base`;
- the Z side: `x.z.plate, caps, x.z.carriages, x.z.rails, x.z.bed, x.plate`.

Output in `out_members.txt`: about 8–17s a run, after a 5s build without checks from the CLI's cache.

| member | how today's slicer and frame read it | what the budget needs | band kind |
|---|---|---|---|
| X's beam (the U) | a beam along x: 45 slices, 13 beams. 55 stations "open", J 46.6–61.3cm⁴ (`open_wall`), 61.3 at plain stations against the Prandtl 60.5. 2 stations through tapped holes classed "closed", J 100cm⁴ (Bredt capped at the outline's solid J: 1.6× high there, about 2% on the whole beam). I's match the hand values (6.66–6.78e6, 9.19–9.71e5) | reads well; J settled at about 61cm⁴ | member, derived |
| uprights | beams along z, solid 15 × 160 sections (I2 4.3–4.5e4). L/d 4.7 in-plane: "approximate (Timoshenko)" | reads well | member |
| foot angles | 40mm members along x (L/d 2.7–4.7: approximate). The foot leg is an 8 × 50 strip; the upright leg is only a fat 45 × 50 section at x 0..8, so **its bending about the heel can't be represented**. Their 2-M5 groups are "line" patterns: rigid, or free about the screw line. Today's gantry sway under the X cut, at the load's entry on the beam: **13.6µm rigid to 25.0µm pinned** [M], against this budget's 8.4–33.0 for rigid–pinned feet with the beam's joints rigid | rigid to pinned (spec §2: "bounded, not modelled"); the derived angle estimate puts them near pinned | bounded |
| base | a 1D strip along x: 534 × 12 solid sections, I2 7.5e4, J 3.0e5. Its validity flips with the path. On the gantry with the angles, the 12mm depth governs: L/d 38–48, a silent beam. On holds_solver's path (no angles), the 534 in-plane depth governs: "not a beam (L/d 1.1), needs FEA". A strip along x can't hold the plate at Y's bed's footprint, which is a patch in the middle | plate FE: Y 0.94–2.44µm, Z 3.97–19.16µm. It decides no verdict here (Z has 61µm to spare in wood, 5µm in aluminium) | FE, or the §3 plate band |
| Z plate with its cradle and boss | a beam **across** the rails, along x (165, L/d 13.8), with composite sections (slab, cradle, boss; I2 2e4–1.9e6). Its bending **along the travel**, between the block rows, is the mode the spindle's couple loads, and it is rigid in-section | budget 0.08–0.51µm: a block | rigid ("a block, its give not priced") |
| caps | L/d 1.9: "not a beam, needs FEA". Each cap's 2 M5 (x ±34) read as **two single-screw joints** (two contact patches), so the pinned bound folds: "it turns about the joint x.z.cap_b–x.z.plate (1 M5)", fixity decides | off the loop if the spindle's `joint()` is the clamp (spec §1: rigid, named) | rigid |
| Z bed | a beam **across** its length, along x (140, L/d 9.95). Its joint to X's plate is one "spread" group tied at its centroid, so X's plate is loaded at one node and **its overhangs (66mm past the block rows to the M5 at ±112) are never loaded** | Z bed 0–0.39µm; X plate 0–3.37µm (FE) | member; plate FE / band |
| X plate | a beam along z (245, L/d 2.27, approximate); solid 150 × 12 sections, plus the boss | plate FE (above) | plate band |
| carriages | stubby: L/d 0.2–1.3, "not a beam, needs FEA"; one-way contacts on their rails | R2 §1's guide springs | spring |

**`carry()` drops the transfer moment** [M `out_members.txt`; code `kernel/loads.py` `carry`, the `len(found) > 1`
branch]. The tip's load reaches `x.bed` through two routes, one per rail, so it is shared 15N + 15N at each rail's
screw centroid (z 226.5 and 318.5) with "M [0 0 0]". The transfer moment r×F is lost: 30N × 143.5mm = 4.3N·m about
x for the Y cut at Z mid [C].
- Today's `holds` therefore loads no beam torsion from a tip load. That is another reason for the spec's
  "0.00194mm".
- The sibling holds_solver.md (finding 3) found this independently.
- For R2 it means `holds` with a tip load needs `carry` fixed (keep Σ(p − p_h)×f at each share) before §5's numbers
  mean anything. `tip_ok` must place the load at the tip on a loop that includes every part, as §4 designs, and
  never go through `carry`.

## 5. For the plan

- **§4's showcase story needs a rewrite for Y.** Both X and Y straddle on the cutter at 45.5mm out (wood). The fix
  the check names (30mm out, a torque stated) passes both, with nose break-evens of 1.16 (X) and 0.55 (Y) N/µm. The
  illustrative straddle line in §4 matches X (0.73 against its "0.8 N/µm").
- **§2's no-torque soft end decides X for joints that are physically shut.**
  - The face-to-face groups need 4–51N of preload a screw to stay closed under the cut (M_dec ≈ ΣF_p·b/6, [C]).
  - The three that carry moments (the Z bed on X's plate, the beam's ends, Y's bed) add 29.7µm to X at zero preload
    with Σk·z² about the group's centroid [M]. About the contact's far edge they add 5.7µm [M]: the Z bed's joint
    drops from 15.47 to 0.55µm, the beam ends' from 13.34 to 5.06.
  - Recommendations:
    - print a **closure break-even** ("stays closed with ≥ 35N a screw: screw_fits(..., torque=)") instead of
      folding zero preload into the band;
    - define z in Σk·z² (centroid or contact edge): 10× apart on a narrow pattern like the Z bed's ±24mm.
- **§3's plate band.**
  - X's plate's FE (0–3.21µm) and the band around a beam (1.25–8.34) agree at the soft end. The stiff end is 0,
    because the Z bed's floor covers the blocks.
  - The base has no beam to band around: today's strip is neither valid nor invalid consistently. The FE gives Z
    3.97–19.16µm, the top Z term, but it decides no verdict.
  - So the Ritz superelement is not needed to settle the router's verdicts. The base does need a defined
    plate reading (FE or a band around a strip with a stated width), or the Z budget is unpriced.
- **The deciding-terms rule (§4) has two edge cases:**
  - a straddle with **no** single deciding term (aluminium X at 19.05mm, joints closed: 7.3–28.4µm);
  - **seven** deciding terms when the centre sits near the target (aluminium X at 30mm, joints closed).

  Rank by swing and list the top few; when none decides alone, say that the combination does.
- **The joints the loop must make explicit,** each a term of 0.4–15µm here that §2 prices: the Z bed on X's
  plate, the beam's ends, Y's bed on the base, the nut flanges and the carriage plates.
- **The nut K.** TBI's 255 N/µm through Hiwin M39 gives 46.8–53.9 N/µm at 30N, and 37.2–42.8 at 15N [C]. That is
  below the research's 46–100 over 50–500N, which starts at 50N. The cube-root law runs below its tested range at a
  hobby cut. The nut is 1–2µm of any axis.

## Open questions

1. **The spoilboard is the work and has no stiffness data** (MDF; `holds` refuses woods and boards).
   - §4 refuses "a part on the loop with no stiffness data", so `tip_ok(..., work=self.y.spoil)` on the router's
     own example would refuse.
   - The plan must choose: take the work part rigid (the workholding), or give MDF a modulus.
   - In-plane and through-thickness moduli differ greatly, and neither is sourced in aicad.
2. **The caps:** do they land on the loop? They touch the spindle's band and are screwed to the plate, so the
   connection graph may make them a parallel path. Each cap's 2 M5 read as two single joints, so the pinned bound
   is a mechanism.
3. **Z0 blocks have P0 ≈ 0.** §1's "beyond 2.8·P0 the soft end takes the clearance curve (4.5× softer)" would fire on
   every Z0 MGN. HIWIN's 63 N/µm is already the Z0 class's own stiffness. Applying THK's HSR ratio on top would
   double count, and would multiply the carriage terms by 4.5: X's 4.5µm along X would become about 20µm, Z's 3.0
   about 13 [C].
4. **The gantry's weight closes the uprights' contact under a 30N uplift.** `tip_ok` excludes weight, so the Z
   cut's uplift soft end (0.56µm through the angles) is an artefact of leaving gravity out. It is small, but the rule
   should be stated.
5. **The motors' holding stiffness** is omitted, with no source. A detent estimate (N_r·T_hold ≈ 60 N·m/rad, about
   148 N/µm through the lead) would add about 0.2µm along each drive's axis [C, unsourced].

No OpenCascade misbehaviour was met. Every build, measure and slice ran: the router built in about 5s without
checks from the CLI's cache, and the `holds` model-building took 8–17s a path [M]. No repro is needed.

## Checker

2026-10-13, an adversarial check of the claims above, on the same worktree (`r2-feas`, master 09de6b39), read-only.
The investigator's text above is unchanged. The checker's probes are in `probes/loop_budget_check/`. Each is run as
`cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<probes/loop_budget_check/file>"`,
and its output file is named below.

| probe | what it does | output |
|---|---|---|
| (the investigator's) `budget.py --poses --al` | the re-run | `rerun_budget.txt`, identical to `out_budget.txt` (`diff` empty, 10.6s) |
| (the investigator's) `plate_fe.py` | the FE self-check | `out_plate_fe_selfcheck.txt`: β 0.03914 |
| `check_budget.py` | the corrected edge reading of the joints, the Z cut's missing foot moment, closed forms, the nut with Hiwin's K, J by a second FD scheme, the plate FE at twice the mesh, and two more closure preloads | `out_check_budget.txt` |
| `check_cutter_stepped.py` | the #201 as a stepped rod (a full-Ø shank, then the flutes at 0.7–0.8·D); X and Y re-priced | `out_check_cutter_stepped.txt` |
| `check_combined.py` | the stepped rod and the corrected edge joints together, worst of the 9 poses | `out_check_combined.txt` |
| `check_base_mesh.py` | the base FE at 59×54, 117×107 and 176×161 | `out_check_base_mesh.txt` |
| `check_feet.py` | the derived foot fixity under four readings of the angle | `out_check_feet.txt` |

### Three findings that change verdicts

1. **The cutter rule ignores the #201's solid shank.** This is the largest effect. Spec §1, `budget.py` and
   `tool_data.MMC_ROD` all take a rod of 0.7–0.8·D over the whole 45.5mm out of the nut. MMC_ROD's own note says
   "taken over the whole stickout as its figures take it". But the #201's shank is a full Ø6.35 (`C3D_201`: shank
   0.25in = d), and only its 19.05mm of flutes are fluted, so 26.45mm of the stickout is solid shank.
   - **MMC's page doesn't settle it.** It gives "D = (0.7 ~ 0.8) D1" for the rod and says nothing about the shank
     [Q, WebFetch of the URL in `MMC_ROD`].
   - **A stepped cantilever** [C]: δ = F/(3E)·[L³/I_s − L_f³/I_s + L_f³/I_f], with I_s = π·6.35⁴/64 = 79.8mm⁴ and
     I_f at 0.8/0.7·D = 32.7/19.2mm⁴. At 30N it gives:
     - **45.5mm out: 21.8–24.2µm, not 48.0–81.9.** The band also narrows from 34µm to 2.4µm.
     - 30mm out: 7.7–10.2µm, not 13.8–23.5.

     [M `check_cutter_stepped.py`]
   - **Re-priced, everything else unchanged** [M `out_check_cutter_stepped.txt`]:
     - **wood X:** 32.7–105.2µm, still a straddle, but no single term decides it and the nose break-even is 0.45
       N/µm. With the joints closed it passes, 32.7–74.8µm.
     - **wood Y:** passes, 35.8–50.4µm, with a nose break-even of 0.60 N/µm.
     - **aluminium X:** 16.4–52.7µm and **aluminium Y:** 17.9–25.3µm. Both straddle; neither fails even at the
       stiff end.
2. **`budget.py`'s "contact far edge" variant passes the joints' half-widths swapped.** `joint_c6` takes
   (half-width along a, along b).
   - For the Z bed on X's plate, a = −z and b = −x, so the call should pass (122.5, 70) where it passes (70, 125).
   - For Y's bed on the base, a = y and b = −x, so the call should pass (250, 124) where it passes (124, 250).
   - Corrected, at X's worst pose [M `out_check_budget.txt` §1]:
     - Z bed joint: 1.63µm, not 0.55;
     - Y bed joint: 0.16µm, not 0.05;
     - the three joints together: 6.85µm, not 5.66.

     Centroid against edge is therefore 4.3× overall, not 5×. On the Z bed it is 9.5×, not 28× (the notes' own §5
     says "10×").
   - The variant's totals barely move: X 58.9–140.1µm, Y 62.0–106.9µm, Z 15.4–36.9µm.
   - **With both fixes** (stepped rod, corrected edge joints), at the worst of the 9 poses [M
     `out_check_combined.txt`]:
     - wood X passes, 32.7–82.4µm (nose ≥ 1.71 N/µm);
     - wood Y passes, 35.8–49.2µm (nose ≥ 0.59 N/µm);
     - aluminium X straddles, 16.4–41.3µm, with **the feet alone** deciding it;
     - aluminium Y passes, 17.9–24.7µm, but its break-even is 47 N/µm, so in effect it rides on the nose.
3. **The Z cut is missing the feet's moment.** `budget()` prices the base along Z from each foot's sink w0 only. The
   tip at y 0 is 180mm in front of the feet's centre (y 180), so each foot also carries Mx = −180·share·F.
   - The same FE flexibility with (V, Mx) together adds 2.47–3.23µm [M `check_budget.py` §2].
   - The angles' rocking (`budget.ROCK_SOFT`) adds 0–2.77µm, and the uprights' in-plane bending 0.53µm [C].
   - Z then comes to 18.4–45.7µm for wood (still a pass) and **9.3–22.9µm for aluminium**. That aluminium figure is
     still a pass, but the nose break-even is **7.25 N/µm, not 2.81**: the margin falls from 5.3µm to 2.1µm.
   - The base FE itself is converged [M `out_check_base_mesh.txt`]: the Z term at x −150 is 19.85 / 19.16 / 19.35µm
     soft and 4.44 / 3.97 / 3.73µm stiff at the three meshes.

### Verdicts on the claims

| # | claim | verdict | what the checker re-ran or re-derived |
|---|---|---|---|
| 1 | X straddles 58.9–162.9µm; cutter and feet decide; nose 0.71–0.73 | corrected | The re-run is identical. Closed forms agree: the cutter 48.02 and 81.93µm; the portal with a rigid beam (F/2)h³/12EI 8.15 and h³/3EI 32.58µm, against the budget's 8.38 and 33.0 with the beam's flex [C]. That holds only under the whole-stickout rod and the centroid z. With a stepped rod, X is 32.7–105.2µm with no single deciding term (nose 0.45); with both fixes it passes, 32.7–82.4µm |
| 2 | Y straddles 62.0–108.0µm on the cutter; the spec's five rows give 60.7–95.9µm; the 12.1µm of unpriced terms tip it over | corrected | The row sums (60.72–95.89), the 7.3 N/µm break-even and the 12.1µm list all reproduce. The verdict rests on the whole-stickout cutter: with a stepped rod Y passes, 35.8–50.4µm, nose ≥ 0.60 N/µm. Spec §9's "passes conditionally" then stands; only its 5 and 15 N/µm are wrong (0.6) |
| 3 | Z passes, 15.4–39.2µm; the base is the top term | corrected | It omits each foot's Mx (the tip 180mm in front of the feet). With it, Z is 18.4–45.7µm and the base term 6.4–22.4µm at x −150 [M]. The pass stands for wood; aluminium's margin is 2.1µm, not 5 |
| 4 | Aluminium: X and Y fail at the stiff end (29.5, 31.1µm); at 30mm out Y passes and X straddles with the feet first; Z passes, nose ≥ 2.81 | corrected | The numbers reproduce under the whole-stickout rod. With a stepped rod, X is 16.4–52.7µm and Y 17.9–25.3µm: they straddle, not fail. At 30mm out, Y passes (10.9–18.2µm) and X straddles (9.4–45.7µm; closed 9.4–30.5µm), the feet deciding: confirmed. Z with the feet's Mx is 9.3–22.9µm, nose ≥ 7.25 |
| 5 | J of X's U is 60.5cm⁴; the slicer reads 61.3; the twist is 7.45µm in Y at x 0, 4.2–4.5µm at x ±150 | confirmed | A second FD scheme, vertex-centred and second-order, gives 60.33, 60.50 and 60.55cm⁴ → 60.55–60.56cm⁴; its 40×40 check gives 359,877 against Roark's 359,936 [M]. F·h²·a·b/(GJL) gives 7.45µm (7.92 at the spec's 57) [C]. In `out_members.txt`, the "open" sections reach J 6.13e5 and the 2 "closed" ones read 1e6 |
| 6 | Zero preload at the centroid adds 29.7µm to X; 4–51N a screw keeps the joints closed; about the edge, 5.66µm | corrected | The centroid figures (15.47, 13.34, 0.84µm) and every closure preload (34, 35, 4, 14, 26 and 51N) reproduce. The edge figure is wrong, from the swap above: it is 6.85µm, 4.3× (9.5× on the Z bed, not 28×). Two closures were not listed: the beam's ends need 49N a screw under the Y cut (its fixed-end moment of 1.72N·m across the 53mm face) and 35N under the X cut's couple, both within the range [C]. 51N is about a sixth of 333N (K 0.3), not a seventh, and a tenth at K 0.2 |
| 7 | Derived foot fixity 5.1–5.7 kN·m/rad, S·L/EI 0.44–0.50, sway 24.8–25.4µm | confirmed | The arithmetic reproduces. It depends on the reading [M `out_check_feet.txt`]: 3EI/L legs, or the zero-preload screws in series, give 3.6–12.2 kN·m/rad, S·L/EI 0.32–1.07, sway 20.2–27.1µm. "Near the pinned end" is robust; "EC3 pinned" is not. EC3's 0.5·EI/L is the beam-to-column boundary, borrowed here for a base. The text's "2 × EI/L per leg" is EI/L per leg in the code (the 2 is two angles) |
| 8 | What today's model reads: the members, the strip base, the Z plate across, the Z bed's joint at one station | confirmed | Every reading is in `out_members.txt`: the angles at L/d 2.7–4.7 with "line" groups; the base with L/d 38.56/48.37 and I2 7.5e4; the Z plate along x, L/d 13.75; the caps' single joints; the Z bed along x, L/d 9.95. The base's L/d 1.1 is in `holds_solver/out_03_spec.txt` line 30. A lap's grip "joins its members at that one station only" (`frame_model.py`, the comment above `j.grip`) |
| 9 | `carry()` drops the transfer moment | confirmed | In the code (`kernel/loads.py` 261–266), each share is placed at `entry(link)` carrying `force.moment·share`, with no (p − p_h)×f. The shares are in `holds_solver/out_03_spec.txt` lines 20–21 and 51–52. Σp×f is short by 30 × 143.5 = 4.3N·m about x [C]. The cited `out_members.txt` prints no carried loads (a citation slip) |
| 10 | Nut 46.8–53.9 N/µm at 30N and 37.2–42.8 at 15N, below the research's 46–100; drive 15.7–26.3 N/µm, 1.3–1.9µm | corrected | The values reproduce [C]. At 30N they lie inside 46–100, not below it. The research's 46–100 uses Hiwin 12-4B1's K of 182 N/µm (`ball_screws.md` §5: Kn 99.8 at 500N, which implies C ≈ 5.5kN), not TBI's 255: the catalog K is 1.40× the research's. With K 182, M39 gives 33.4–38.5 N/µm at 30N and 26.5–30.5 at 15N, and the drive at a 357.5 is 13.9 N/µm (2.16µm against 1.91). It stays a small term |
| 11 | Unit checks: 7.1µm, 15.8 N/µm, 5.3 N/µm, 230µm, β 0.03914 | confirmed | The re-run is identical. The lever is 1/(1/70 + 240²/3.3e5) = 5.3 N/µm and the torsion 50·150²·400/(4·26000·18800) = 230µm [C]. `plate_fe.py`'s self-check re-run gives 0.03914, against Li et al.'s 0.039142 quoted in `plate_coefficients.md` |
| 12 | The deciding rule has two edge cases | confirmed | Both are in `out_budget.txt` (the aluminium X variants). With a stepped rod, "none alone" becomes the usual wood case [M `out_check_combined.txt`], so §4's combination wording matters more than the notes say |
| 13 | Block loads ≤ 37N, against Z1's 208N; Z0 has P0 ≈ 0, so §1's rule fires on every Z0 block | confirmed | The loads are in the output. P0 = 0.02 × 3720 = 74N and 2.8·P0 = 208N [C]. `carriage_and_screw_stiffness.md` quotes Hiwin: Z0 "reduced play to very light preload: 0–3 µm" and Z1 "0–0.02 Cdyn", so even Z1's 208N is an upper bound |
| 14 | Play is 60–70µm per axis | confirmed | X: 50 + 3·143.5/85 + 3 + 3·183.5/100 + 3 + 3 = 69.6µm; Y 67µm; Z 60µm [C] |
| 15 | The pose barely matters | confirmed | Across the pose lines the soft ends are X 161.1–162.9µm, Y 105.7–108.0µm, Z 31.2–39.2µm. Z mid against Z low moves X by 1.2µm and Y by 2.6µm |

### Smaller things missed

- **The joint's z.** At zero preload, a face-to-face joint in contact can only pivot on its compression edge. The
  centroid reading has no contact, so it is not a choice to "define" but a physics error worth 4–10× here. §2 should
  take Σk_s·z² about the far edge.
- **X's plate FE moves with the mesh:** 3.21µm at 5mm, 3.57µm at 2.5mm [M]. This is partly the M3 support points
  snapping to different nodes. The table is converged (4.42µm at both meshes).
- **§11.1's cutter target** ("a 6mm cutter 35mm out deflects 46–78µm at 50N") bakes in the whole-length rule. Task 2's
  tests should say which reading they pin, or add the stepped rod with each segment labelled.
- **No OpenCascade misbehaviour** was met: the checker built and sliced nothing new, so no repro is needed.
