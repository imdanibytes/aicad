# R2 feasibility: the spec's "Unsure" items that scratch work can settle

**Date:** 2026-10-13. **Code:** a detached worktree of master at 09de6b39 (`.claude/worktrees/r2-feas`), read-only.
**Spec:** `docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md` (the R2 draft).
**Probes:** `r2_feasibility/probes/unsure_items/` (here "probes/"). Scripts that import aicad, numpy or scipy run from
the worktree: `cd .claude/worktrees/r2-feas && uv run python "<probe>"`. The pure-arithmetic ones run with
`python3 <probe>`. The aicad builds run in `probes/weak/` (a copy of `examples/router`) with the worktree's
`.venv/bin/aicad`.

This note covers three of the spec's Unsure items:
- §9's `EndMill(insert=)` item;
- §9's weak router on T-nuts;
- §3/§8's base and the Ritz superelement.

Not covered here: §1's spring conditioning, §4's per-pose re-placing and the 95s profile, and §3's slotted-section
classifier. No OpenCascade misbehaviour came up, so there is no OCCT repro.

Each number is tagged:
- **[measured]**: a script or build, path and command given;
- **[computed]**: formula given;
- **[quoted]**: source given.

## Answers in one place

| item | answer |
|---|---|
| 1. Can the #201 sit deeper in the ERM11? | **Not on sourced data.** The example's stickout is 45.5mm [measured], the full 18mm ER11 collet, and that is already the deepest sourced grip. Going deeper puts the shank past the collet into the DC52's shaft bore, whose depth nobody publishes. A shorter catalogue-sourceable cutter is the fix: the **LMT Onsrud 63-620**, 2in overall, at 32.8mm out, cuts the cutter term to ×0.375, from 48–82 to 18–31µm at 30N [computed]. |
| 1b. A modelling fact the spec should settle first | The rod rule taken over the whole stickout counts the #201's 26.45mm of exposed *shank* at 0.7–0.8·D. Modelled as a stepped rod (flutes at d_eq, shank at its own 6.35mm), the same cutter is **21.8–24.2µm, not 48–82µm**, at 30N [computed]. With that model, X no longer straddles on the spec's hand budget. |
| 2. Weak router on T-nuts and single brackets | **It works with today's aicad.** `probes/weak/parts/weak_router.py`, a `Router` subclass, builds clean with 155 checks [measured]. It has one HFS5-4040 on one HBLFSN5 a side, one X rail on 18 HNTT5-3, and one Z rail. It took 192 code lines, of which about 105 copy `Stage.build`/`checks` and `Router.build`/`checks`. The fallback is not needed. The spec's numbers need restating: the bracket term, not the beam's torsion, is the top term (§2 below). |
| 3. Does the base need the Ritz superelement? | **No, for X and Y.** The base gives the tip 0.3–3.8µm along X and 1.9–11.2µm along Y at 30N, Z mid, in a verified Kirchhoff plate solve [measured]. The spec's band, ×0.3–2 around a 1-D member, is 0.7–4.5 and 2.3–15.0µm [computed]: it brackets the plate's realistic range. Along Z (normal to the plate), the plate's bolts-only end (27.9µm) is outside the band's soft end (19.0µm). The base *can* decide a verdict, but only where the margin is a few µm: it turns the hand budget's Y "passes" (2µm margin) into "straddles". |

## 1. The cutter: how deep the #201 can sit in the ERM11

### Facts

| quantity | value | kind and source |
|---|---|---|
| #201: overall length, flutes, shank | 63.5mm (2.5in), 19.05mm (0.75in), 1/4in | quoted: Carbide 3D's table, aicad `tool_data.C3D_201` (`C3D_CUTTERS`, "typical") |
| #201's shank length (overall less flutes) | 44.45mm | computed: 63.5 − 19.05 |
| ER11 collet length, used for the ERM11 too | 18mm | quoted: Kennametal (DIN 6499), a search snippet; aicad `ERM11.length` ("typical") |
| ERM11 nut | Ø16 × 12.0mm | quoted: REGO-FIX COL1125 via aicad `ERM11` (the catalogue's own ER 11 MS is 16 × 11.5) |
| REGO-FIX's insertion rule | insert the tool the collet's full length where possible, and "never insert the tool less than 2/3 of the collet bore length" | quoted: REGO-FIX ER System catalogue COL1125 01/2015, p. 3 (the PDF at productivity.com that R1's `REGO_FIX` cites) |
| insertion the rule allows in an ER11 | 12 to 18mm | computed: ⅔ × 18 to 18 |
| a DC52 spindle's shaft bore behind the collet | **unpublished** | none: R1's spindle notes list the nose and nut geometry of 52mm spindles as a gap; a 2026-10-13 search (listings: Walmart, VXB, ManoMano) found no drawing |
| flutes stay out of the collet | insertion ≤ the shank's length | quoted: R1 report §tool tip, from the Carbide 3D forum (community) |
| shaft-bottom gap | 1/16–1/8in | quoted: Carbide 3D forum via R1's spindle notes (community) |

### What `examples/router` uses, and what aicad accepts

- **The example's stickout is 45.5mm** [measured]: tip at z 129, collet nut face at z 174.5. The command was
  `aicad measure parts/router.py "x.cutter.tip.center" "x.cutter.nut.center"` in `probes/weak/`, a copy of the example.
  This is `stickout(C3D_201, ERM11)` with no `insert=`: 63.5 − 18.
- **`EndMill(insert=)` accepts anything from 0 to 44.45mm** for the #201 in the ERM11 [measured]. The run is
  `probes/insert_rules.py`, output in `insert_rules.out.txt`.
  - 5mm, below REGO-FIX's 12mm least, is accepted: stickout 58.5mm.
  - 33mm and 44.45mm, past the collet's 18mm, are accepted with no question about the spindle's bore.
  - Only 44.46mm, flutes inside, is refused. Its message says "the flutes would sit inside the collet", but past 18mm
    they would sit in the spindle's shaft.
  - `ERM11.insert_min` is None: only the router collets carry a least insertion (Bosch's 20mm).

### The cutter term at each stickout

Run `python3 probes/cutter_stickout.py`; output in `cutter_stickout.out.txt`. All values are computed with
k = 3EI/L³, E 600GPa, I = π·d⁴/64. The spec's §1 rule is d = 0.7–0.8 × 6.35 over the whole stickout. "Stepped" is the
same rod with only the flutes at d_eq and the exposed shank at 6.35.

| case | stickout | 30N, whole stickout at d_eq | 30N, stepped | × the 45.5mm term |
|---|---|---|---|---|
| #201, REGO-FIX's least grip (12mm in) | 51.5mm | 69.6–118.8µm | 30.6–33.1µm | ×1.45 |
| **#201, full collet (18mm in): the example** | **45.5mm** | **48.0–81.9µm** (the spec's 48–82) | 21.8–24.2µm | ×1 |
| #201 at 33mm in (needs about 15mm of shaft bore plus the gap) | 30.5mm | 14.5–24.7µm (the spec's "30mm out is 14–24") | 8.0–10.5µm | ×0.30 |
| #201, flutes at the nut face (44.45mm in: aicad's limit) | 19.05mm | 3.5–6.0µm | same | ×0.073 |
| **LMT Onsrud 63-620, full collet** | **32.8mm** | **18.0–30.7µm** | 7.6–7.9µm | ×0.375 |
| Onsrud 63-620, 12mm in | 38.8mm | 29.8–50.8µm | 12.5–12.8µm | ×0.62 |
| Kyocera SGS 31713, full collet | 32.8mm | 18.0–30.7µm | 8.0–8.7µm | ×0.375 |

**So:**
- **The minimum sourced stickout for the #201 in the ERM11 is the 45.5mm the example already uses.** REGO-FIX's rule
  makes the collet's full 18mm the best grip. Any deeper insertion puts the shank into the spindle's bore, which is
  unsourced.
- The R1 notes' typical "ER11 holder: bore 8mm, min bore length 17mm" (cgtk, a community table) is a holder's, not the
  DC52's. Its column is ambiguous: a 2026-10-13 fetch of the page says it gives "the minimum depth of the internal
  hole" and nothing about a shank passing the collet.
- So `insert=` beyond 18mm is the user's measurement: "how deep my spindle's shaft lets it go".

**A shorter catalogue cutter, with its source.**
- **LMT Onsrud 63-620** [quoted]:
  - Penn Tool's listing gives the maker's part number with 1/4in cut, 1/4in shank, 3/8in LOC, 2in OAL, single flute
    upcut ("O" flute), 22° helix, "use on aluminum" (penntoolco.com/74053539).
  - CNC Router Store's Onsrud 63-600 table gives the same CED/CEL/SHK but no OAL.
  - Like `C3D_CUTTERS`, it is a vendor's table: "typical".
  - It is single-flute: a plastics and aluminium tool. Its `cutting_force` changes with z = 1 (fz·z per revolution),
    so the example's 30N design cut would need restating for it.
- **A two-flute alternative, Kyocera SGS 31713** (Series 17 stub: 1/4in, 2 flutes, 1/2in LOC, 2in OAL). It rests only
  on a Mars Supply listing read through a search summary: unverified, to fetch before cataloguing.
- No Carbide 3D 1/4in cutter is shorter than 2.5in: even the #203Z stub is 2.5in overall (R1 spindle notes). The
  #102 (1/8in, 20.1mm out) is softer than the #201 at 45.5mm: k ∝ d⁴/L³ gives ×0.0625 × 11.6 = 0.73 [computed].

### The stepped rod

Mitsubishi Materials' page gives the rod diameter as (0.7–0.8)·D1 and ℓ as the overhang, without saying whether ℓ
means flutes only [quoted: mmc-carbide.com, "cutting edge classification", fetched 2026-10-13]. R1 took it over the
whole stickout (`MMC_ROD`'s note).

On the #201, 26.45 of the 45.5mm is plain 6.35mm shank. Reading it as a stepped cantilever,
δ/F = [(L³ − l_f³)/I_shank + l_f³/I_flutes]/(3E), halves to thirds the term: 21.8–24.2µm against 48–82µm at 30N
[computed]. Neither reading includes the collet's own give. That give is in the spindle's nose term, given or omitted
with its break-even.

The hand budget's verdicts move with this choice. Run `python3 probes/cutter_stickout.py` (its last block). The other
terms are the spec's: X adds 13.5–38.5µm (feet, carriages, drive), Y adds 10–17µm.
- #201 at 45.5mm, along X: uniform rod **61–120µm, straddles**; stepped **35–63µm, passes**.
- Along Y: uniform 58–99µm, passes; stepped 32–41µm, passes.
- With the Onsrud 63-620, both readings pass X and Y at 0.1mm/30N.

**Spec impact (§1 "The tool end", §9 showcase, §11.3):**
- The spec should choose the cutter's band before the showcase narrative is pinned. One option:
  - the stiff end the stepped rod at 0.8·D;
  - the soft end the whole stickout at 0.7·D;
  - both labelled.
- If it keeps the uniform rod, the X straddle and its fix (a shorter cutter) hold.
- If it takes the stepped rod, the #201 already passes at 0.1mm/30N. The showcase's straddle then comes from the feet,
  not the cutter, and the aluminium case (0.6 N/µm) is where the stickout matters.
- The §9 Unsure item resolves either way:
  - the #201 cannot sit deeper on sourced data;
  - the example's move is a shorter cutter (Onsrud 63-620, or the SGS once fetched);
  - or `insert=` with a measured bore depth, which the docstring must call "measured".

**Carry-overs for the plan (§1, R1's `EndMill`):**
- ER collets get REGO-FIX's least insertion, ⅔ × length (sourced, COL1125 p. 3): 12mm for an ER11.
- An `insert=` past the collet's length should ask for the spindle's bore depth (a `Spindle(..., bore=)` parameter, or
  a labelled assumption) rather than pass silently.
- The refusal past the shank should say "inside the collet or the spindle's bore".

## 2. The weak router: an MGN rail on a 4040 with T-nuts, single brackets

### The cheap half: a gantry alone

`probes/weak/parts/gantry.py`; run `aicad build parts/gantry.py --checks` in `probes/weak/`; output in
`gantry.build.txt`.

What it holds:
- an HFS5-4040 between two 15mm uprights;
- one MGN12 on its front face over the upper slot, an HNTT5-3 under each of the rail's 18 holes;
- one HBLFSN5 under each end, with an HNTT5-5 in the bottom slot and an M5 tap in the upright.

**It took 51 code lines, the `holds` case included, and passes 19 checks besides that case** [measured]:
- `screw_fits(M3x8)`: "engages 4.5mm in the 6mm tapped hole", all 18 coaxial;
- `reach` of the rail screws (a 2.5mm key);
- the brackets' `screw_fits(M5x10)` into the T-nuts (5.8mm of thread) and the uprights (6.0mm);
- their `reach`;
- `no_interference` of the beam with every part.

A `holds` case was added: 30N at the rail with a 4.5N·m torque about the beam, the uprights fixed. It reads the 4040
as its catalog section and the brackets, T-nuts and uprights as "not a beam (L/d under 2)". It passes only with
`fixity-decides`: pinned, the frame "turns about the joint br_r–nut_r (1 M5)". With `deflection=0.01mm` it prints the
rigid bound, 0.115mm at the load's port [measured, the deliberate fail in `gantry.build.txt`]. A single bracket is a
mechanism in the pinned bound, so R2's pinned outer bound will print "a mechanism" for it.

**Traps on the way, each a build:**
- **A plain `side: int` class attribute** is refused as a parameter (`unknown-param`). The fix is a subclass.
- **A slot port's frame** has v along the extrusion (the profile's own +z), not u. I offset T-nuts and brackets along
  u first:
  - the rail's nuts failed `screw_fits` ("296.98mm off-axis");
  - **the left bracket and its T-nut, offset the same wrong way, floated 212mm off the beam and still passed
    `screw_fits`, `reach` and `no_interference`.**
  - This is reproduced alone in `probes/weak/parts/gantry_offslot.py`, output `gantry_offslot.build.txt`: "ok — 5
    checks passed". `aicad measure` puts the nut at y 209.7–215.3 against the beam's ±20.
  - Nothing checks that a T-nut placed `.on(slot)` lies in the profile.
- **`no_interference(self)`** (one argument) ends `aicad build` with a raw `TypeError` traceback, not a refusal.
- **A port and an attribute of the same name:**
  - with `self.foot = Datum.frame(...)` and `self.port("foot", self.foot)`, the parent's `self.up_l.foot` is the
    Datum;
  - `Support()` then says "a support on nothing";
  - the fix is the repo's own `foot_frame`/`foot` naming.

### The weak router

`probes/weak/parts/weak_router.py`; run `aicad build parts/weak_router.py --checks` in `probes/weak/`; output in
`weak_router.build.txt`. **It builds clean: "ok — 155 checks passed"** [measured]. A cached rebuild takes 1.1s; the
three cold iterations took 82–89s each.

What it holds (renders in `probes/weak/out/`):
- one HFS5-4040 from the left upright to X's motor plate;
- one MGN12 on its front face (18 HNTT5-3), two MGN12H;
- the BK10 and BF10 each on a machined block bolted to the beam's back slots (4 M5 into HNTT5-5 each);
- a single HBLFSN5 under each beam end;
- Z on one MGN12 rail.

The measurements confirm the layout (`aicad measure parts/weak_router.py ...`):
- beam at y 134–174, z 308.5–348.5;
- rail at z 312.5–324.5 over the slot at 318.5;
- nuts in the slots;
- each bracket under its beam end against its upright's face;
- blocks touching the beam's back, not overlapping it.

**What worked:**
- the rail on 18 T-nuts;
- the T-nut pattern `TNut(...).on(slot).at_each([Pose(0, x − mid, 0)])`;
- `screw_fits` into a list of T-nut threads;
- a bracket jointed to a slot with `joint(slot, bracket.face_a, offset=(0, x − mid, 0), turn=±90°)`;
- `reach` with `ball_key()`;
- `turns` over X, Y and Z with the beam, blocks and brackets static;
- the drag chain on the 4040 as its tray.

**What failed on the way (three cold builds):**
1. Build 1 had 2 fails and 1 warning.
   - `WeakX` still used `Stage.build`, so X got two rails, the second (`x.rails[1]`, with `x.carriages[0..1]`) at
     y −46 hanging in air. The router's `turns` passed and nothing warned. The only error came from a check naming
     `bed.taps_a`.
   - The left bracket's key was blocked by the BF10.
   - Z's counterbalance 35N lifts the now lighter Z (33.4N), giving `backdrives`.
2. Build 2 had 4 fails.
   - The BK10/BF10's M6 must be 35mm, as in the stage, not 16.
   - Two bracket keys were blocked by the coupler and the BK10 (ball keys).
3. Build 3 was clean.

**What it cost: 192 code lines** (262 with docstrings), counted by `ast`, in the probe's own count:

| class | lines | what it is |
|---|---|---|
| `OneRail` | 54 | a copy of `Stage.build` and `Stage.checks` with one rail: lib/stage.py hard-codes `(rail_y, -rail_y)` |
| `WeakRouter` | 36 | a copy of `Router.build` and `Router.checks`: `Router.checks` hard-codes the left upright's four M5 into the bed's end |
| `WeakUpright` | 15 | a copy of `Upright` without its beam screws |
| `WeakX` | 48 | new: beam, rail nuts, blocks, brackets, chain, checks |
| `SupportBlock` | 18 | new: the BK10's 46mm hole pitch fits no pair of 20-series slots, hence a block |
| `WeakMotorPlate`, `WeakZ` | 8 | new |

About 105 lines are copy-to-override. If `lib/stage.py` took its rails' offsets as a parameter and `Router` built its
beam joint in a method, the weak router would be about 90 lines.

**One geometric consequence.** X's drive keeps `lib/stage.py`'s place (the screw 17mm behind the rails' plane, the
BK10 39mm behind). So the 4040 sits over the screw: its axis is at z 328.5, 56mm above the old X rails' centre
(272.5). That raises the tip's lever from 143.5 to 199.5mm at Z mid [measured: tip z 129].

### Its leading terms by hand

Run `python3 probes/weak_terms.py`; output in `weak_terms.out.txt`. 30N along Y.

| term | spec's geometry (h 143.5) | as built (h 199.5) | model and kind |
|---|---|---|---|
| beam torsion, J 0.15–0.10 × 8.89cm⁴ | 207–311µm (the spec's 210–310) | 400–600µm | F·h²·L/(4GJ), G 26GPa (Hydro): computed |
| one HBLFSN5 each end, in the beam's torsion | 172µm at 1.8 kN·m/rad, 441µm at 0.7 (1 × in-plane), 1765µm at 0.175 (0.25 × in-plane, the table's central) | 332, 853, 3411µm | (T/2)/k × h, spec §2 table: placeholder |
| Z on one rail, roll of 2 MGN12H | 25µm | 25µm | 30N × 56mm / (2 × 2.7×10³ N·m/rad) × 79mm: derived (spec §11) |

**Spec impact (§9, §11.3 "the weak router fails at the stiff end"):**
- The weak router fails at the stiff end on the beam's torsion alone, as the spec says.
- But at the table's central value, **the single brackets are the top term, 4–8× the beam's torsion**, not a placeholder
  "beside" it.
- The design-move test's first step (a second bracket or a joining plate) is therefore the one that moves the verdict
  most. Twin beams come second.
- The spec's 210–310µm holds for its geometry. For this build it is 400–600µm at Z mid. The plan should state the
  weak router's geometry, or take these numbers from the build.
- The fallback (keep the milled beam, single rail and single brackets) is not needed. It would also fail at the stiff
  end: its beam's torsion is 5–7µm (J 42–57cm⁴), but the single brackets give 172–441µm at their stiff end [computed,
  `weak_terms.py`].

## 3. The base: does it need the Ritz superelement?

### Setup

- **Geometry [measured]** (`aicad measure parts/router.py "bbox(base)" "bbox(feet)" "bbox(brackets_l)" ...` in
  `probes/weak/`; values in `router.py`):
  - base 585 × 534 × 12, x −295 to 290, y −262 to 272;
  - five feet at (−270, −240), (266, −240), (−270, 250), (0, 250), (266, 250);
  - the uprights' foot brackets bolt down at x −276 and 270.7, y 113, 137, 223, 247;
  - the Y bed's 8 M5 at x ±60, y ±120, ±215, its floor 248 × 500;
  - the tip at z 129 (Z mid), 135mm over the base's mid-plane.
- **The feet are Sorbothane (70 duro)** [quoted: aicad `NEWPORT_FOOT`, Newport M-SA2-FT-70], so the table is not in the
  loop. The base is solved free: three feet hold its rigid motion and, under the self-balanced load, carry under 3×10⁻⁵N
  [measured].
- **The load** is 30N at the tip on the gantry, and −30N at the same point on the Y bed. The workpiece is taken as
  rigid between the board and the tip; see the spec issue below.

### The two estimates

Run from the worktree: `uv run python probes/base_plate_fe.py` (output `base_plate_fe.out.txt`; ~27s) and `--converge`
(output `base_plate_fe.converge.txt`).

- **The 1-D member** [computed]. This is my reading of §3's "1-D member with rigid offsets". The holds_solver probe has
  the frame model's own.
  - The base is a beam along x with its full 534 × 12 section: Iy 76,896mm⁴, J ≈ b·t³/3·(1 − 0.63·t/b) = 303,229mm⁴.
  - Rigid offsets go to the uprights' bolts and the bed's.
  - Y is torsion, F·h/2 per side over 216mm.
  - X is the gantry's couple as cantilever end loads.
- **A plate solve** [measured].
  - Kirchhoff, conforming Bogner–Fox–Schmit rectangles, its own element.
  - Checked against Navier's centre point load: 0.011597 against 0.011601·P·a²/D (`base_plate_fe_verify.py`, output
    `base_plate_fe_verify.out.txt`).
  - Mesh lines run through every bolt, foot and footprint edge.
  - The gantry and the Y bed are rigid bodies tied to the plate at their bolts (soft end), over a 10 or 16mm square
    round each bolt (a head's clamped zone), or over their whole contact footprints (stiff end).
  - The result is unchanged from 12mm to 3mm elements (40k to 154k dofs).

| along | 1-D member | spec band ×0.3–×2 | plate: footprints | plate: 16mm zones | plate: 10mm zones | plate: bolt points |
|---|---|---|---|---|---|---|
| X | 2.23µm | 0.67–4.47µm | 0.34µm | 1.99µm | 2.21µm | 3.81µm |
| Y | 7.51µm | 2.25–15.01µm | 1.89µm | 6.34µm | 6.94µm | 11.21µm |
| Z | 9.50µm | 2.85–18.99µm | 3.06µm | 10.91µm | 12.14µm | **27.85µm** |

All at 30N, Z mid. Scale by (h/135)²: Z low ×0.50, Z high ×1.68.

### Reading it

- **The band brackets the plate for X and Y.**
  - The realistic tie (a bolt's clamped zone) lands within 10% of the member's centre: X 2.21 against 2.23, Y 6.94
    against 7.51.
  - The plate's softest reading (bolt points) is inside the band's soft end.
  - Only the footprint-tied stiff end falls below the band's stiff end, which is the safe direction.
- **Along Z it does not:** the bolt-point plate (27.85µm) is 1.47× the band's soft end. For a load normal to the
  plate, point ties make a 12mm plate locally soft. That case needs a wider soft end or the plate solve.
- **Can it decide a verdict?** Only where the margin is a few µm. Against 0.1mm at 30N:
  - on the spec's hand budget, Y's soft end (98µm) has 2µm to spare, so the base's 1.9–11.2µm turns "passes" into
    "straddles": 59.9–110.1µm (`cutter_stickout.py`'s last block);
  - X already straddles on the cutter and the feet, and the base adds at most 3.8µm.
  - With the stepped cutter, or after a stickout fix, neither X nor Y comes near 100µm, so the base decides nothing at
    0.1mm/30N.
  - At the aluminium point (0.025mm at 15N) after the stickout fix, the margins are again a few µm, and the base's
    1–5.6µm (15N, Y) can decide it [computed: half the 30N values].

**Spec impact (§3, §8):**
- The base does not need the Ritz superelement in R2. The band around the 1-D member is sound for the in-plane cut
  directions, so the superelement stays in R3 and §8's default split does not trigger on this ground.
- Two changes:
  - the base must be **priced, not "not priced"**: the hand budget's Y line moves from "passes, conditionally" to
    "straddles" at the uniform-rod cutter;
  - for loads normal to a plate tied at points (Z, axial), the soft end should be about ×3, or labelled "bounded" like
    the foot angles.
- Whether the frame model reads the base as that 1-D member without a mechanism is the holds_solver probe's question.
  The plate solve says the answer matters little to the verdict.

### A spec issue found on the way (§4 "What it builds", inputs)

The spec puts the work's equal and opposite force "at the tip's projection along the tool axis onto work's nearest
face". **For an in-plane load that is not self-balanced.**
- F at the tip (z 129) and −F at the board (z 90) form a couple F × 39mm: 1.17 N·m at 30N, Z mid.
- At Z high it is F × 79mm, 2.4 N·m [computed].
- A free solve has no equilibrium, and a supported one sends the couple to the feet.

The work's force belongs at the tip's own point, carried to the work by a rigid offset (the workpiece). That is −F at
the face plus a moment F × gap. This note's base solve does that.

## aicad issues seen (none in OpenCascade)

| issue | evidence | where it bites in R2 |
|---|---|---|
| A T-nut and a bracket off their profile pass `screw_fits`, `reach` and `no_interference` | `probes/weak/parts/gantry_offslot.py`, `gantry_offslot.build.txt` | `tip_ok`'s loop would find the nut joined to nothing; nothing warns at build time |
| `no_interference(self)`: a raw `TypeError` traceback from `aicad build` | gantry build 3 (in this note) | check-signature errors are not refusals |
| `EndMill(insert=)`: no least insertion for ER collets; past the collet's length with no bore asked | `insert_rules.out.txt` | §9's stickout move would pass unsourced |
| `Stage` hard-codes two rails, `Router.checks` the beam's end screws | `weak_router.py` (`OneRail`, `WeakRouter`) | the weak router's subclass is 105 lines of copying |
| A rail and two carriages joined to nothing (a second X rail in air) draw no warning; the router's `turns` passes | `weak_router.iteration_1.txt` (its tree lists `x.rails[1]` and four X carriages) | as the T-nut row |

## Files

All under `r2_feasibility/probes/unsure_items/`:
- `insert_rules.py`;
- `cutter_stickout.py`;
- `weak_terms.py`;
- `base_plate_fe.py`;
- `base_plate_fe_verify.py`;
- each with its `.out.txt`; `base_plate_fe.converge.txt`;
- `weak/` (the router copy: `parts/gantry.py`, `parts/gantry_offslot.py`, `parts/weak_router.py`, their `.build.txt`,
  the two iteration logs, `out/` renders);
- `scratch/ports.py` (a 4040's slot ports placed along +x: `ports.out.txt`).

## Checker

**Date:** 2026-10-13. An adversarial pass over the claims above. The investigator's text is unchanged. My probes are in
`r2_feasibility/probes/unsure_items_checker/` (here "checker/"). The aicad runs use a fresh copy of `probes/weak/` with
no build cache, `checker/weak/`, and the worktree's `.venv/bin/aicad`. The pure-arithmetic scripts run with `python3`.
No OpenCascade misbehaviour came up, so there is no OCCT repro here either.

### Verdicts

| # | claim (short) | verdict | what I re-ran or re-derived |
|---|---|---|---|
| 1 | #201 is 45.5mm out, already the least sourced stickout | **confirmed** | See (1) below. |
| 2 | `insert=` accepts 0–44.45mm, refuses 44.46 | **confirmed** | Re-ran `probes/unsure_items/insert_rules.py`: output identical to `insert_rules.out.txt` [measured]. |
| 3 | Onsrud 63-620: ×0.375, 18.0–30.7µm at 30N | **confirmed, with a caveat** | See (3) below. |
| 4 | the cutter term moves 2–3.4× with the rod reading | **confirmed** | See (4) below. |
| 5 | the weak router builds clean, 155 checks, 192 lines | **confirmed** | See (5) below. |
| 6 | weak router: 400–600µm beam torsion, brackets 4–8× ahead, Z roll 25µm | **corrected** | See (6) below: brackets 5.7–8.5× ahead; Z roll 15–17µm direct; a missed ~200µm X single-rail roll. |
| 7 | floating T-nut and bracket pass; tip_ok's loop would meet them "joined to nothing" | **corrected** | See (7) below: the graph reads the joint()-placed bracket as joined to the beam across 212mm. |
| 8 | the base: plate 0.34–3.81 (X), 1.89–11.21 (Y); the ×0.3–2 band brackets it | **confirmed** | See (8) below, with an independent check of the plate solve's ties. |
| 9 | the base turns Y's "passes" into "straddles" | **confirmed** | See (9) below. |
| 10 | §4's work force at the projected face leaves a couple | **confirmed** | See (10) below. |
| 11 | holds on the 4040 gantry: fixity-decides, rigid bound 0.115mm | **confirmed** | See (11) below. |

**(1) The stickout.**
- Measured on my cold build of `checker/weak/parts/weak_router.py`, whose Z stage is the example's:
  `x.cutter.tip.center` is z 129 and `bbox(x.spindle)` starts at z 174.5. So the cutter stands 45.5mm out
  (`checker/weak/measure_weak.txt`).
- Quoted: REGO-FIX COL1125 p. 3 (PDF p. 7) says to insert the tool "to the full length of the collet for best results
  if possible", and never "less than 2/3 of the collet bore length".
  - I fetched it today from the **live** productivity.com link, which now answers. aicad's `REGO_FIX` note says that
    link gave "Page not found" to R1's fact-check.
  - The text is extracted in `checker/regofix_p3.txt`. The same catalogue lists Hi-Q/ERM 11 at Ø16 × 12.0 and ER 11 MS
    at 16 × 11.5, matching the note.
- The 18mm collet length is aicad's `KENNAMETAL` "typical" (a search snippet). A second search summary gives the ER-11's
  overall length as 0.709in (18.0mm).
- My own search found no DC52 shaft drawing either (listings only).
- Small caveats:
  - REGO-FIX's least grip is ⅔ of the **bore** length, and aicad takes the bore as the collet's 18mm overall length.
  - aicad measures insertion from the nut's face, but the collet's front sits inside the ERM nut.

  Neither is sourced, and neither changes the conclusion.

**(3) The Onsrud 63-620.**
- Quoted: the Penn Tool page (fetched 2026-10-13) gives maker part 63-620: 1/4in cut, 1/4in shank, 3/8in LOC, 2in OAL,
  1-5/8in shank length, single flute, upcut, 22° helix, aluminium, 63-600 series.
- `cutter_stickout.py` re-run: identical output. (32.8/45.5)³ = 0.375 [computed].
- **The caveat.** Mitsubishi's page illustrates its (0.7–0.8)·D1 with a 4-flute end mill. A 1-flute O-flute has a
  deeper gullet, so its equivalent diameter may be smaller. This is unsourced.
  - Under the uniform reading, 0.6·D would make the Onsrud 56.9µm at 30N: softer than the #201's 48µm stiff end
    [computed, `checker/cutter_core.py`].
  - Under the stepped reading, the 9.5mm of flutes matter little: 7.6–8.6µm across 0.8–0.6·D.
  - So the "shorter cutter" move is robust only under the stepped reading, or with a 2-flute stub. The Kyocera SGS
    31713 is still unfetched.
- Not checked: CNC Router Store's 63-600 table.

**(4) The stepped rod.**
- I re-derived the formula by the unit-load integral, ∫(L−x)²/EI over the shank, then over the flutes
  (`checker/cutter_core.py`). It reproduces 21.75 and 24.24µm at 30N.
- The ratios are 48.0/21.8 = 2.2 and 81.9/24.2 = 3.4 [computed].
- Mitsubishi's page, fetched 2026-10-13: D = (0.7~0.8)·D1, ℓ "overhang", and no fluted/shank distinction, as stated.
- The stepped reading is aicad's own derivation, not Mitsubishi's practice. `MMC_ROD`'s note says MMC's figures take
  the whole stickout. It must be labelled "derived".
- The hand-budget lines reproduce: X stepped 35.3–62.7, uniform 61.5–120.4.

**(5) The weak router.**
- My cold build of the copy with no cache: **"ok — 155 checks passed"**, 76.8s wall
  (`checker/weak/weak_router.build.txt`).
- The `ast` count reproduces 192 code lines: `OneRail` 54, `WeakRouter` 36, `WeakUpright` 15, `WeakX` 48,
  `SupportBlock` 18, `WeakMotorPlate` 6, `WeakZ` 2.
- The "about 105 copied" lines include `WeakUpright`'s 15, a copy of `Upright`. Stage and Router copies alone are 90.
- The investigator's two logged cold builds took 81.8s and 89.1s. The third log is a cached replay.

**(6) The weak router's terms, corrected.**
- Measured: `bbox(x.bed)` z 308.5–348.5 (axis 328.5) and the X rail's centre at y 130, z 318.5. The two X carriages are
  at x ±50. The single Z rail is at x −56, its centre at y 52, and the spindle's axis at x 0, y 0.
- The beam-torsion arithmetic reproduces: 207–311µm at h 143.5, and 400–600µm at h 199.5. So does the brackets'
  (T/2)/k·h: 172, 441, 1765µm at h 143.5.
- **Ratio.** At the table's central 0.175 kN·m/rad, the brackets are **5.7–8.5×** the beam's torsion, not 4–8×. The
  ratio is the same at both h [computed, `checker/weak_roll_terms.py`].
- **Z's roll.** The 25µm is F·56/k × hypot(56, 56): the tip's whole motion, cross term included. The direct compliance,
  the tip's motion along the force, is **17.4µm along y** (lever 56mm) and **15.0µm along x** (lever 52mm to the rail's
  centre) [computed].
- **Missed: X now runs on one rail too.** The build puts one MGN12 on the 4040's face, and the spec's §9 names only Z's
  single rail. Its two blocks' roll (2 × 2.7×10³ N·m/rad, spec §11, derived and unverified) gives, at 30N:
  - along Y: **200µm direct at Z mid** (lever 189.5mm) and **293µm at Z low**;
  - along Z: 94µm (the axial force at the 130mm lever out of the rail's plane) [computed].

  The two-rail X it replaced is about 1.2µm on the same rule (4 × 63 N/µm at ±46mm). So at the stiff end, as built and
  at Z mid, the terms rank:
  1. beam torsion 400–600µm;
  2. brackets 332µm (at 1.8);
  3. **X roll 200µm**;
  4. the cutter 48–82µm;
  5. Z roll 15–17µm.

  The design-move test's "twin beams" step must also restore X's second rail, and §9/§11.3 should name this term.

**(7) The floating T-nut and bracket.**
- My rebuild of `gantry_offslot.py`: "ok — 5 checks passed". `aicad measure` puts `nut_x` at y 209.7–215.3 and `br_x`
  at y 202.5–222.5, against the beam's ±20. Both confirmed.
- **But the inference about tip_ok is wrong for the bracket.** `checker/weak/offslot_graph.py` reads
  `aicad.kernel.connections.Graph`, the graph that `frame_path`, `holds` and R2's loop walk (output
  `offslot_graph.out.txt`):
  - `beam – br_x`: **"jointed (a joint() alone)"** at the slot port's origin (−2.5, −10, −20), though the bracket floats
    212mm away;
  - `beam – nut_x`: nothing;
  - `br_x – nut_x`: 1 screw and 1 contact.
  - Cause: `Graph.link` (connections.py, around line 600) adds a `Jointed` link for any recorded `joint()` whose two
    parts' boxes are apart.
- So the two placements fail differently:
  - a part placed by `joint(..., offset=)` off its profile is read as **joined, across the gap**;
  - a part placed by `.on(slot, offset=)` or `at_each` is joined to nothing and drops out as a dangling branch.
- Neither is silent-safe. The first would put a fake rigid link into tip_ok's loop.
- **The build-time check R2 needs:** a `joint()` whose parts don't touch, and a T-nut `.on()` a slot whose centre is
  outside the profile, each warn or refuse.
- **On the floating X rail of iteration 1:** the `screw_fits` that would have named it never ran. `Stage.checks` died
  at `self.bed.taps_a` (lib/stage.py:279) before its rail and carriage checks. `turns` passing is expected: a rail in
  air collides with nothing.

**(8) The base.**
- I re-ran `base_plate_fe.py` (25s): output identical to `base_plate_fe.out.txt`.
- I re-derived the 1-D member by hand: Iy = 534·12³/12 = 76,896mm⁴; J = 534·12³/3·(1 − 0.63·12/534) = 303,230mm⁴;
  2.23, 7.51 and 9.50µm [computed].
- **An independent check of the plate solve's coupling.** The Navier check covers only the element. I took a 600 × 40
  × 12 strip, the "gantry" tied along its two end lines and the "bed" over its middle 120mm, with the probe's own
  `solve()` (`checker/plate_tie_check.py`, output `.out.txt`). It reproduces the closed forms:
  - torsion: 105.6µm against Kirchhoff's 109.8 (−4%, the rigid bed region's warping restraint);
  - bending about y: 34.8 within 31.4 (D·b) to 35.2 (E·b·t³/12);
  - Z: 171.9 within 155.0–173.9.

  So the ties, the load signs and the read-out are right.
- Not re-run: the `--converge` sweep (quoted from `base_plate_fe.converge.txt`).
- One correction to the table's footnote: **the (h/135)² scaling applies to X and Y only.** Z's case is a force along
  the tool, with no lever.

**(9) The base deciding Y.**
- Arithmetic confirmed: 58.0 + 1.89 = 59.9, and 98.9 + 11.21 = 110.1.
- The margin is 1.1µm (98.9 against 100), not the spec's "2µm", so any base reading flips Y:
  - footprints: 100.8 at the soft end;
  - 10mm zones: 105.8;
  - bolt points: 110.1.

  With the realistic zones, Y is 64.9–105.8µm: straddles.

**(10) The work's force.**
- Measured: `bbox(y.spoil)` tops at z 90, with the tip at z 129 at Z mid. The example's docstring gives Z's range as 89
  to 169. The gaps are 39 and 79mm, so the couples are 1.17 and 2.37 N·m at 30N [computed]. The physics is right.
- One more edge for §4: at Z low the tip is 1mm **into** the board (z 89 against 90). The "nearest face" then lies
  above the tip. Applying −F at the tip's own point avoids that case too.

**(11) holds on the 4040 gantry.**
- My rebuild of `gantry.py`: "FAILED — 19 checks passed, 1 failed" (the deliberate `deflection=0.01mm`). It measures
  **0.115121mm** and says the frame "turns about the joint br_r–nut_r (1 M5)'s screw".
  - up_l, br_l, nut_l, nut_r, br_r and up_r are "not a beam (L/d … under 2)".
  - The beam is read as Misumi's catalogue section with J 8.89×10³mm⁴ (0.1·I).
- Without `deflection=` (`checker/weak/parts/gantry_nodefl.py`): "ok", with a `fixity-decides` warning.

### Missed, bearing on the spec

- **X's single-rail roll in the weak router** (6): about 200µm along Y at Z mid and 94µm along Z. It is the third term
  at the stiff end. §9's narrative and the design-move order should include it, or the spec should say whether the weak
  router keeps two X rails (a 4040's face takes one MGN12).
- **A `joint()` is a graph link whatever the gap** (7). R2's loop-finding inherits it. §4 "What it builds" should check
  that a jointed pair touches before reading a link.
- **A rail on T-nuts has no row in §2.** §1 takes a rail "as part of the part it's screwed to (about 0.2µm, Hiwin)".
  That figure assumes a rail bolted to a flat datum. On the weak router the rail runs through 18 "T-nut in its slot"
  links, which aicad already labels "capacity unknown". The plan must say how tip_ok reads that stack (bounded,
  rigid at the stiff end) before the weak router's expected verdict is pinned.
- **A single bracket in the beam's torsion turns about its own leg-b screw.** In `weak_router.py` the beam twists about
  x, which is the axis of leg b's M5 into the upright. That joint is friction-held until it slips, not a 0.25×
  in-plane spring. aicad's `holds` already reads it as a pivot.
  - The table's "0.25× in-plane" row is a pure placeholder for this case. With no `torque=` stated (§2), even its
    stiff end has no basis.
  - The test should expect a straddle or a mechanism here, not a number.
- **Mitsubishi's equivalent diameter is shown on a 4-flute end mill** (3). Applying it to the 3-flute #201 and the
  1-flute Onsrud is an extrapolation, and it matters only under the uniform reading.

### Checker's files

All under `r2_feasibility/probes/unsure_items_checker/`:
- `regofix_p3.txt`: REGO-FIX's insertion rule and nut rows, from the live PDF.
- `cutter_core.py` and its `.out.txt`: the stepped formula; the Onsrud at 0.6·D.
- `weak_roll_terms.py` and its `.out.txt`: the X and Z single-rail rolls; the bracket ratio.
- `plate_tie_check.py` and its `.out.txt`: the strip check of `base_plate_fe.py`'s coupling.
- `weak/`, a cache-free copy of the investigator's `weak/`, with:
  - `weak_router.build.txt`, `gantry.build.txt`, `gantry_offslot.build.txt`;
  - `parts/gantry_nodefl.py` and its `gantry_nodefl.build.txt`;
  - `measure_weak.txt`, `measure_offslot.txt`;
  - `offslot_graph.py` and its `.out.txt`.
