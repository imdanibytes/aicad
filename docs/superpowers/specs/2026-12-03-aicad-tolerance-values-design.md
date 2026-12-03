# Tolerance values: the whole ISO 286 system, deviations as values, graded fits, plain bearings round two

**Date:** 2026-12-03. **Status:** in progress. **OCCT IDs:** 830-839. **Issues:** #39, #54, #32, #33 (items 2, 3),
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

`aicad.core.iso286` makes every class from ISO 286-1's rules instead of reading per-class rows:

- **Standard tolerances, IT01 to IT18, up to 3150mm.** IT01, IT0, IT1 by their linear formulas (Table 5); IT2 to
  IT4 in geometric progression between IT1 and IT5; IT5 to IT11 as multiples of the tolerance unit i (up to 500mm)
  or I (500 to 3150mm), rounded by Annex A's Table 8; IT12 to IT18 ten times the grade five below (the standard's
  own rule, never rounded again). Where the standard's printed Table 1 departs from its own rounding (the small
  sizes of IT5 to IT8, kept on a smooth progression), the printed value governs: those cells are an explicit,
  sourced list of exceptions beside the formulas, so a cell is the standard's, and the list shows how few there are.
- **Fundamental deviations, every letter.** Shafts a, b, c, cd, d, e, ef, f, fg, g, h (es), j (tabulated: no
  formula, ISO 286-2's own rows), js, k, m, n, p, r, s, t, u, v, x, y, z, za, zb, zc (ei), from Table 9's formulas
  by the size step's geometric mean (the intermediate steps for a to c and r to zc), rounded by Table 10. Holes A to
  ZC by the general rule (the shaft's, reflected) and the special rule (K, M, N to IT8, P to ZC to IT7: add Δ = ITn -
  IT(n-1)), with the standard's exceptions (N above IT8, M6 at 250 to 315, J tabulated). The same exception list
  carries any printed cell the formulas miss.
- **Where the standard has no value**, the class refuses as now (`fit-not-in-table`), naming why: a, b below 1mm;
  t, v, y below their first size; IT14 and up at 1mm or under; k at grades other than 4 to 7 is 0 (as now).
- **Checked against the tables.** A test compares the generator with every cell of independent transcriptions:
  the current hand tables (moved into the test as the reference, not the code), the `isofits` 1.0 package's
  ISO 286-2 rows (3 to 400mm), and this milestone's reference transcription of ISO 286-1 Tables 1 to 3 (each table
  from two sources). A fuzz test checks the system's invariants: grades grow with the size and the grade, `h` and
  `H` have a zero deviation, a hole's limits mirror the shaft's where the general rule applies, IT(n) - IT(n-1) is
  Δ.

`iso286_tables` keeps what is not ISO 286's rules (ISO 2768, ISO 492, the bearing seats) and the exception list.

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
  lists the grades of a made part's graded fits (`main_1 h4 in 3 grades: 1 -0.0047/-0.007, 2 ..., 3 ...`) and a
  bought shell's wall grades. The build order is not changed (selection happens before assembly).

### 2.4 Plain bearings, round two

- **A bare bore (#54.2).** `PlainBearing(None, d=, width=, journal=, housing=, lining=)`: no shells; the housing's
  class is the running bore's; the clearance is journal against bore directly; no crush check. `lining` names the
  running material, a material with a `bearing_pressure` (the mech kit adds an aluminium casting alloy's, sourced),
  else `allowable=` is given.
- **The oil hole at an angle (#46).** `BearingShellSpec(oil_hole_at=45*deg)`: the hole turned that far from the crown
  about the shell's axis, toward +x. `mech.shells_fed(self)`: each shell with an oil hole in the checking assembly,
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
aluminium; the upper main shells' oil holes at the feeds' angle and `shells_fed` green; the main shells tanged into
notched saddles; the mains' crush read hot. Each change re-checks that the engine's checks stay green, or the
finding is reported, not hidden.

## 3. Checks and costs

No new geometry cost apart from `shells_fed` (one short common per shell, about 16 in the engine) and the tang
notches (a cut each). The ISO 286 generator is pure arithmetic, cached per (letter, grade, step).

## 4. Out of scope

Stack-ups (#85) wait for W1's relations; W7's play fields read these Tolerances later. #33 items 1, 4, 5 (the shells'
seating measured, a cycle orbit, sourced lining figures) stay open. Inch fits (ANSI B4.1) are not added.
