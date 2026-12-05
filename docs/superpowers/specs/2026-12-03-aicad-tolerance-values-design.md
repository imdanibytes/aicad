# Tolerance values: the whole ISO 286 system, deviations as values, graded fits, plain bearings round two

**Date:** 2026-12-03. **Status:** done (2026-12-03). **OCCT IDs:** 830-839. **Issues:** #39, #54, #32, #33 (items 2, 3),
#46, #40 (the fit half). Workstream W6 of the issue plan (https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ), its
first half; stack-ups (#85) are the second, after W1's relations.

## 1. The problem

Tolerances are class strings read from a partial table. `aicad.core.iso286_tables` holds IT5 to IT11 and the
letters f, g, h, j, k, m, n, p, r (F, G, H, K, M, N, P) up to 500mm, transcribed by hand. Everything else refuses
(`fit-not-in-table`). The engine met this four times:

- Crank journals and precision bores are ground to IT3 or IT4: `h4` refuses (#39). The workaround was explicit
  deviations on `PlainBearing` only, so the drawings carry no class and `fits_ok` cannot see the journals.
- `Part.fit` takes a class only, so a diameter held to a maker's own limits (0/-0.007) cannot be declared (#39).
- Valve stems want e7 or d8, guides and seat inserts pressed into aluminium want s6 or u6 (#54.1). The engine
  settled for f7 and r6, so its fits pass on a weaker press than a real head uses.
- A plain bearing's oil clearance band (0.0005 to 0.001 d) is narrower than two classes' spread, which engines meet
  by grading journals, bores and shell walls and pairing them (#32). aicad cannot say a fit is made by selection.

And the plain bearing itself: it needs shells (#54.2: a cam journal runs in a bare line-bored bore), its oil hole is
at the crown only and nothing checks it meets its feed (#46), a tang cannot be used because the housing has no notch
(#33.2), crush is read cold (#33.3), and `fits_ok` pairs a journal with its shell and refuses it (#40).

## 2. What changes

### 2.1 ISO 286 generated whole

`aicad.core.iso286` makes every class by ISO 286-1's rules from the standard's two base tables, instead of reading
per-class rows:

- **The base tables, whole.** Table 1, the standard tolerances IT01 to IT18 for every size step up to 3150mm, and
  Table 2, the shafts' fundamental deviations for every letter (a, b, c, cd, d, e, ef, f, fg, g, h; j, js; k, m,
  n, p, r, s, t, u, v, x, y, z, za, zb, zc) by the main and intermediate size steps up to 3150mm. j's limits are
  tabulated outright (no fundamental deviation in the strict sense), as ISO 286-2 prints them.
- **The rules.** A shaft's class: es = the fundamental deviation for a to h, ei = es - IT; ei for k to zc, es = ei +
  IT; js ±IT/2. A hole's: the general rule (the shaft's limit of the same letter reflected: EI = -es, ES = -ei) and
  the special rule (K, M, N to IT8 and P to ZC to IT7: ES = -ei + Δ, Δ = IT(n) - IT(n-1)), with the standard's
  exceptions (N above IT8 is 0 above 3mm; M6 at 250 to 315 is -9; J tabulated; the classes the standard has no
  value for refuse, naming why). Δ is read from Table 1 itself, so it never disagrees with it.
- **Why tables and not formulas.** The plan was to generate Table 1 and Table 2 from Annex A's formulas (the
  tolerance unit i = 0.45 D^(1/3) + 0.001 D, IT7 = 16i, a's 265 + 1.3D ...). Tried first: the formulas with Annex A's
  rounding miss 32 of the 91 cells of IT5 to IT11 up to 500mm (IT11 at 400 to 500 computes 380, the standard prints
  400), because the printed values were smoothed onto a preferred-number progression. The printed tables are the
  standard, so they are the data; the formulas become a check on the transcription (each cell within 12% of its
  formula, or listed as one the standard smoothed), which catches a slipped digit.
- **Checked against independent tables.** A test compares every class the rules make with independent
  transcriptions of ISO 286-2's per-class tables: the hand tables aicad carried (moved into the test as a reference),
  the `isofits` 1.0 package's rows (3 to 400mm), and this milestone's reference transcription. A fuzz test checks the
  system's invariants: tolerances grow with the grade, `h` and `H` have a zero deviation, a hole's limits mirror the
  shaft's where the general rule applies, IT(n) - IT(n-1) is Δ, every class's lower limit is below its upper.

`iso286_tables` holds the two base tables, j's rows and what is not ISO 286 (ISO 2768, ISO 492, the bearing seats).

### 2.2 `Tolerance`: deviations as a value

`aicad.Tolerance(upper, lower)` is a pair of limit deviations (lengths), upper first. `Tolerance.shaft(upper,
lower)` and `Tolerance.hole(upper, lower)` say which side of a fit it is; a bare `Tolerance` is a size's (a
thickness, a length). `str` reads `+0.008/0`. Every place that reads a class reads a Tolerance the same way:

- `Part.fit(on, "h4")` or `Part.fit(on, Tolerance.shaft(0*mm, -0.007*mm))`; a bare Tolerance in `fit()` refuses
  (`bad-fit`: say `Tolerance.shaft` or `.hole`).
- `iso286.limits(fit, d)` takes either; `fit_text(d, fit)` reads `⌀50 0/-0.007` for a Tolerance, `⌀50 h4
  (0/-0.007)` for a class; `iso286.is_shaft(fit)`.
- The drawing's diameters, `fits_ok`, `fits.declared_fit` and `PlainBearing`'s `journal=`/`housing=` read both. The
  `(upper, lower)` tuple that `PlainBearing` and `EndFloat` took becomes a Tolerance (no tuple form kept).

### 2.3 Graded fits (selective assembly)

A diameter can be made by selection: measured after making and sorted into grades.

- `Part.fit(on, "h4", grades=3)`: the class's band split into `grades` equal grades, numbered 1 (smallest) up.
- `BearingShellSpec(..., wall_grades=3)`: the wall's tolerance split the same way (graded shells, colour-coded by
  the maker).
- **The pairing rule.** In `fits_ok`, a graded shaft in a hole graded the same number of ways pairs grade for grade
  (a piston to its bore, a pin to its bore): the pair's limits are read per grade pair, its kind the worst across
  them. In `PlainBearing`, the journal's and the bore's grades (where graded) choose the shells' wall grade: for
  each journal and bore grade, the wall grade that puts the clearance's middle nearest the band's. The clearance is
  then read per cell, and the check reports the worst cell, the table of choices and the band each cell gives. A
  graded side against an ungraded one reads the ungraded side's whole band.
- **Where it shows.** The fit's text reads `h4, 3 grades`; the drawing's diameter adds `3 GRADES`; the BOM's note
  lists the grades of a made part's graded fits (`main_1 h4 in 3 grades`; a Tolerance's grades with their limits, `0/-0.007 in 3 grades: 1 -0.0047/-0.007, ...`, a class's grade limits being on the drawing at its size) and a
  bought shell's wall grades. The build order is not changed (selection happens before assembly).

### 2.4 Plain bearings, round two

- **A bare bore (#54.2).** `PlainBearing(None, d=, width=, journal=, housing=, lining=)`: no shells; the housing's
  class is the running bore's; the clearance is journal against bore directly; no crush check. `lining` names the
  running material, a material with a `bearing_pressure` (the mech kit adds an aluminium casting alloy's, sourced),
  else `allowable=` is given.
- **The oil hole at an angle (#46).** `BearingShellSpec(oil_hole_at=45*deg)`: the hole turned that far from the crown
  about the shell's axis, toward +x. `mech.oil_holes_ok(self)`: each shell with an oil hole in the checking assembly,
  the hole's opening at the shell's back read against the housing it sits in: open (a feed passage there) or shut
  by solid metal, by the fraction of the hole's disc that is open 0.5mm into the housing. Passes at half open or
  more with the hole's centre open.
- **The tang notch (#33.2).** `mech.tang_notch(self, "notch", shell=SPEC, frame=)`: cuts the notch a spec's tang
  sits in, at a housing bore's split face, with 0.2mm clearance round the tang. The tang's dimensions come from
  `BearingShellSpec.tang_size`. A tang with no notch is already a clash (the overlap check); a notch with no tang is
  harmless.
- **Hot crush (#33.3).** `PlainBearing(..., hot=120, housing_material=)`: the crush is read again at the hot
  temperature: the housing bore grows by (α_housing - α_steel) ΔT D more than the shell's back, and each grown
  micron of bore takes π/2 microns of crush. The housing material is `housing=(part, feature)`'s part's material
  unless given; its expansion comes from the materials registry (the growth kit's values). A cold crush band and a
  hot one (least only: a shell may not go loose).
- **`fits_ok` and shells (#40).** A round in a `BearingShell`'s bore or on its back is left to the `PlainBearing`:
  `fits_ok` names those pairs as `left to PlainBearing` in its pass text and does not judge them.

### 2.5 The engine on the real classes

The proof object. Main and big-end journals `h4` graded 3 ways, their bores `H5` graded 3 ways, the shells' walls
graded 3 ways, all declared on the parts (no deviations kept only in the bearing); cam journals `e7` in bare `H7`
line-bored bores as `PlainBearing(None, ...)`; valve stems `e7`/`d8`; guides and seat inserts `s6`/`u6` in `H7`
aluminium; the upper main shells' oil holes at the feeds' angle and `oil_holes_ok` green; the main shells tanged into
notched saddles; the mains' crush read hot. Each change re-checks that the engine's checks stay green, or the
finding is reported, not hidden.

## 3. Checks and costs

No new geometry cost apart from `oil_holes_ok` (one short common per shell, about 16 in the engine) and the tang
notches (a cut each). The ISO 286 generator is pure arithmetic, cached per (letter, grade, step).

## 4. Out of scope

Stack-ups (#85) wait for W1's relations; W7's play fields read these Tolerances later. #33 items 1, 4, 5 (the shells'
seating measured, a cycle orbit, sourced lining figures) stay open. Inch fits (ANSI B4.1) are not added.

## Outcome

Landed on branch `claude/project-thread-kuczuq`, merged straight to master.

- **ISO 286 whole.** `aicad.core.iso286` makes every class of ISO 286-1 (IT01 to IT18, a to zc and A to ZC, to
  3150mm) from Table 1, Table 2 (with j's and k's columns), Table 3's J column and its M6 case, by the standard's rules;
  a class the standard has no value for refuses naming why (`t6 at ⌀20: ISO 286-1 gives t over 24 up to 3150mm only`).
  The tables were transcribed from two national adoptions (GB/T 1800 and GOST 25346, both identical to ISO 286-1:1988),
  reconciled cell by cell (z at 315 to 355 is 900; three garbled cells read from the other source). Checked by
  `tests/drawing/test_iso286_generated.py`: every hole the rules make against Table 3 as printed with its own Δ column
  (over 10,000 cells), the hand tables aicad carried and the `isofits` 1.0 rows cell for cell (isofits is wrong in six
  cells, listed and worked by hand), and every Table 1 and Table 2 cell against Annex A's formulas, a listed set of
  smoothed or hand-set cells apart. `test_fuzz_iso286.py` holds the invariants.
- **`Tolerance`**, graded fits and plain bearings round two as §2.2 to §2.4, with `mech.shells_fed` named
  `mech.oil_holes_ok` (the `_ok` rule for checks).
- **The engine** on the real classes: crank mains and pins `h4` in 3 grades, the main bores, caps and big ends `H4` in
  3 grades (IT4 gives the same limits the old deviations carried), the shells' walls in 3 grades and the selection
  table in each bearing's check; the cam journals `e7` in bare `H7` bores in the A356 head (its own clearance band,
  0.0013 to 0.0033 d); stems `e7` and `d8` in `F8` guides; guides `s6` and seat inserts `u6` in `H7`; the upper main
  shells tanged into notched saddles and their oil holes read on their feeds (`oil_holes_ok`, 54% open each); the
  mains' crush read hot at 100C (grey iron grows less than the steel back, so crush rises). At fast level on the cloud
  box: 239 of 239 checks pass (the sweep and build order skipped), 14 minutes.

**Carry-overs**

- The oil-hole probe sums each part's share of metal, so a probe straddling two parts can count an overlap twice, and
  it starts on the tangent plane at the back's crown (about 0.1mm inside a ⌀54 housing at its edges): it reads a fed
  hole a little more shut than it is.
- A bore cut by an `Extrude` (the block's line-bored main bore) draws no class on its drawing; graded `Holes` and turned
  steps print `3 GRADES`. The BOM lists a class's grades without their limits (they depend on the size; the drawing
  has them); a Tolerance's grades list their limits.
- Two notes disagree between the sources and are not enforced: GOST's "M8 only over 3mm" (GB, identical to ISO, has
  only the M6 case) and the N-under-1mm note (GB says above IT8, GOST up to IT8). Annex A Table 10 (rounding of
  deviations) was not needed.
- From memory, marked typical: an A356 head's bearing pressure (10MPa) and the cam journals' clearance band; the cam
  journal's load is two valves' springs at full lift.
- #33 items 1, 4 and 5 stay open; stack-ups (#85) are W6's second half.

