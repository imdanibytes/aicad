# M6a: Holes that know what they are for

**Status:** done (2026-10-08, branch `m6a`; see "Outcome" at the end). Approved 2026-10-07 (the user delegated every technical decision: "go ahead with M6a, you have good reasoning for that as the enxt"; "dont need to wait on me"). Every decision below rests on `docs/superpowers/research/2026-10-07-hole-features.md` (the survey, "the research") and `docs/superpowers/practice/m6a-probe/REPORT.md` (an agent building a hardware enclosure with today's aicad, "the probe").

**Roadmap:** slice M6a, Hole vocabulary (`docs/superpowers/roadmap-backcast-cnc-router.md`), plus the per-piece print export the probe found missing. Modelled threads stay out (after G2).

## Why

The probe agent built a three-piece PETG enclosure (20 checks passing), and got stuck at every hardware interface:
- **Countersinks from memory.** No flat-head screw in the catalog and no seat helper. It typed a 6.2mm cone mouth for an ISO 10642 M3 (theoretical head 6.72mm), so the head sits about 0.26mm proud. Nothing caught it, because nothing knew the cone was for that screw.
- **Pilots from prose.** It sized a self-tap pilot from a rule of thumb ("M2.5 less 0.25mm"), not knowing whether a thread-forming or a machine screw was meant.
- **Process-blind numbers.** It judged a PCB's 2.7mm holes "tight for M2.5" against `clearance(M2_5)`, which includes the FDM printing allowance; 2.7mm is exactly ISO 273's close fit for a drilled board.
- **A press fit that fails its own check.** `fit(6*mm, "press")` gives a bore smaller than the shaft, so `no_interference` fails by design; the agent deleted the check. Practice for printed press fits models the bore *larger* than the shaft.
- **No D-shaft or panel-part data.** It copied a D-bore from `examples/knob` and hand-wrote a teardrop for an M8 panel hole in an upright wall.
- **Hand sums.** Insert walls, screw length and engagement, panel thickness: all docstring arithmetic.
- **Export in the wrong pose.** `export --part` writes the assembly pose: the lid upside down, the knob 27mm in the air. It exported the part classes by hand to get print poses.

The research's conclusion: every mature CAD tool types a hole three ways (a seat, a purpose, a fastener) and resolves the numbers from tables; code-CAD primitives stop at raw radii. aicad needs the typed layer, with the process (FDM vs machined) applied once and the hole's own checks attached.

## Principles

- **Fastener and intent in, resolved hole out.** The agent names the screw, insert, shaft or panel part and what the hole is for; aicad resolves every number.
- **Refuse, don't guess.** A head, size or fit with no table data is an error naming what exists and how to give your own (the Onshape 2017 lesson: a silent wrong countersink).
- **The process is applied once, per part.** Specs store nominal (standard) values; the part's process decides the printed size and shape when it is built.
- **Every number can explain itself.** A resolved hole prints its own derivation with sources.
- **Old helpers keep working.** `clearance()`, `insert_hole()`, `fit()` and `Holes(diameter, ...)` are unchanged.

## 1. The vocabulary: `aicad.hole`

A module of constructors, imported as `from aicad import hole`, each returning a `HoleSpec` (a frozen value, no geometry):

| constructor | purpose | the bore (nominal) | seat |
|---|---|---|---|
| `hole.clearance(screw, fit="normal", seat=None, recess=0.2*mm)` | a screw passes | ISO 273 (`clearance_table`) for `fit` | `seat=None \| "counterbore" \| "countersink"` |
| `hole.tapped(screw)` | cut a thread (machined parts) | the tap drill, d − P (coarse) | none |
| `hole.pilot(screw, kind)` | a screw cuts or forms its own thread in a print | `kind="forming"`: 0.8·d; `kind="machine"`: the tap drill + 0.1mm | none |
| `hole.insert(insert)` | a heat-set insert | the insert's `hole_d`, blind, `depth` + 1mm | none |
| `hole.bore(shaft, fit="snug")` | a shaft or a bearing seat | the shaft's d (and its flat), plus the fit's allowance | none |
| `hole.panel(part)` | a panel-mount part's bushing | the part's `hole_d` (and anti-rotation flat) | none |

- **Fit names** normalise aliases, as BOSL2 does: `close|fine|H12`, `normal|medium|free|H13`, `loose|coarse|H14`. An unknown name is `unknown-hardware`, listing them.
- **`seat="countersink"`** needs a flat head (`screw.head == "flat"`). `seat="counterbore"` needs a socket head. Any other pairing is refused with the fix ("M3 is a socket head: seat='counterbore', or M3_FLAT for a countersink").
- **`recess`** is how far below the surface the head's top sits (default 0.2mm, the shop's "just below flush", 0.13–0.25mm). It deepens a counterbore by `recess` and widens a countersink's mouth by 2·recess·tan(angle/2).
- **`hole.tapped` on an FDM part** is refused with the advice: "aicad models no printed threads yet; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')" (a size with no catalog insert: "a heat-set insert of your own"). Modelled threads are out of scope, so it is refused at every size under FDM, and the wording holds at every size *(final review: it said "printed threads below M6 fail", which read wrongly at M6 and up)*. Under other processes it makes the tap-drill bore and records the thread (`M3x0.5`) as metadata: a cosmetic thread, every MCAD tool's default.
- **`hole.pilot` on a part that is not printed** cuts the same sizes (on a machined part a pilot is a tap drill or a thread-forming screw's hole) and is not refused; `explain()` adds a note line saying so and that `hole.tapped` records the thread *(final review)*.
- **`hole.bore`** takes a `Shaft` (§2), a `Bearing` (its OD), or a diameter (`6*mm`). Fits: `"press"`, `"snug"` and `"slide"`.
- **`HoleSpec`** fields:
  - `purpose`;
  - `item` (the screw, insert, shaft or part);
  - `fit`;
  - `segments`: the cross-sections from the surface down, each a circle, a D (with its flat) or a cone, with its nominal size and length (None: through);
  - `thread` (a designation or None);
  - `checks` (§4);
  - `sources` (one citation per number).
- **`spec.explain(process="fdm", profile=None)`** returns the resolution as text, e.g. "M3_FLAT countersink (ISO 10642, 90°): head 6.72 + recess 2×0.2×tan45° = 7.12, + FDM hole allowance 0.2 = 7.32mm mouth; bore ISO 273 normal 3.4 + 0.2 = 3.6mm [sources]".

## 2. The catalog grows

- **Head type on `Bolt`.** It gains `head: str = "socket"` (`"socket"` is ISO 4762, every existing bolt; `"flat"` a countersunk head), `head_angle: Quantity | None` (flat only) and `pitch: Quantity | None` (coarse pitch; the tap drill needs it). Existing bolts get their coarse pitch: M2.5 0.45, M3 0.5, M4 0.7, M5 0.8, M6 1.0, 6-32 32 TPI, 1/4-20 20 TPI, 3/8-16 16 TPI.
- **Flat heads, ISO 10642** (90°, theoretical sharp dk = 2.24·d, k = 0.62·d):

  | item | dk | k |
  |---|---|---|
  | `M3_FLAT` | 6.72 | 1.86 |
  | `M4_FLAT` | 8.96 | 2.48 |
  | `M5_FLAT` | 11.2 | 3.1 |
  | `M6_FLAT` | 13.44 | 3.72 |

  ISO 10642 has no M2.5, and ISO 7046 cross-recessed heads are unverified, so neither is added. Your own flat head is `Bolt(..., head="flat", head_angle=90*deg)`. The build123d countersink default of 82° (the US angle) is never inherited: every cone takes the head's own angle.
- **Counterbores for socket heads.** DIN 974-1 diameters (DIN 373 tooling) M3 6.0, M4 8.0, M5 10.0, M6 11.0; M2.5 5.4 (Machinery's Handbook). Depth = the head height k (= d for ISO 4762) + `recess`. The inch bolts take Machinery's Handbook's inch counterbores where the research sourced them; otherwise they are refused with how to give your own.
- **Tap drills** (coarse, d − P): M2.5 2.05, M3 2.5, M4 3.3, M5 4.2, M6 5.0; inch per the research's chart.
- **`Insert`** gains `min_wall` (Ruthex: M3 1.6, M4 2.1; M2.5 takes M3's 1.6, conservatively, since the research found no M2.5 figure) and `source`. Existing hole sizes are unchanged.
- **New `Shaft(name, d, flat=None, length=None, source)`**, where `flat` is the across-flat size of a D-shaft:
  - `D_SHAFT_6`: 6.0mm with a 4.5mm flat (Bourns PTV09 "F");
  - `SHAFT_1_4`: a 1/4in round shaft (Alpha 16mm pots).
- **New `PanelPart(name, thread, hole_d, flat=None, panel_min, panel_max, source)`:**
  - `PANEL_M8`: M8x1 bushing, 8.2mm hole, 7.1mm flat, 2–4.5mm panel (Pepperl+Fuchs);
  - `PANEL_M12`: 12.2mm hole, 2–4.5mm panel (Pepperl+Fuchs);
  - `JACK_712A`: Switchcraft 712A barrel jack, 0.313in hole, panel up to 0.125in.

  Every value cites its source in `source`, as `Contact` and `WoodScrew` do. Items whose limits the research only inferred (the M7 pot bushing) are left out.
- **Lookup.** `lookup()` finds the new items: "m3 flat", "countersunk", "d shaft", "panel", "jack".

## 3. The process resolves the numbers

A spec stores nominal values. `Holes` resolves them against the process of the part it cuts: the part's `process`, else the nearest ancestor's, else the profile's.

- **FDM.** Every circle and D in a spec-made hole gets the printed-hole allowance `[fits] hole` (new key; default 0.2mm, CNC Kitchen's measured ~0.25mm undersize and its 0.2–0.3mm advice), and every countersink mouth the same. Exceptions, which are already as-printed values measured on prints:
  - **pilots:** EJOT/BT3 0.8·d; the machine-screw pilot, tap drill + 0.1mm;
  - **bores:** a fit's own allowance on the diameter, added to the shaft: press +0.1mm (QIDI 0.05mm per side), snug +0.25mm (0.1–0.15mm per side), slide +0.4mm (0.3–0.4mm on the diameter). A D's flat gets the same allowance on the across-flat size.

  A printed bore is therefore never smaller than its shaft in the model, and a printed press fit passes `no_interference`. `[fits] hole = 0mm` is the setting for a slicer that compensates holes itself ("apply it once").
- **Any other process** (`none`, `cnc`, `sls`): nominal values with no allowance. A machined bore is the shaft's nominal diameter, and its fit names an ISO 286 class in the metadata: H7 for snug/slide, "press: give the interference on the drawing". This is the case that spares the probe's PCB: a board part (process `none`) gets bare ISO 273.
- **Teardrop.** On an FDM part, a plain circular bore whose axis lies within 1° of horizontal (perpendicular to `print_direction`, in the part's own frame, as the print lints judge) is cut as a teardrop. Its two sides rise tangent to the circle at the profile's `max_overhang` (45° default). Its point is clipped flat at 1.2·r above the centre, a short bridge, so it never pokes through a thin roof. `Holes(..., teardrop=False)` turns it off. Seats are never teardropped. *(Final fix P2:)* a D (a D-bore, a panel D) across such an axis turns its flat toward the print direction, and its round part is the teardrop clipped at the flat (the unclipped teardrop in common with the half-plane below the flat; just the D when the flat lies below the tangent points); the flat is tagged like the clip, a short bridge the overhang lint and `max_overhang()` leave out, so a panel D in an upright wall needs no `allow()`. `teardrop=False` keeps a plain D, its flat on +v. A D across any other axis (a knob's vertical bore) is unchanged. `teardrop=` on a diameter hole is `bad-hole`.
- **`Holes`.** It takes a `HoleSpec` where it takes a diameter today: `Holes(hole.clearance(M3_FLAT, seat="countersink"), at=corners).through(lid.bottom)`.
  - **Depth** defaults to the spec's (an insert: blind, the insert's length + 1mm; everything else: through). *(Final fix P1:)* a spec hole with no depth goes through the material it starts in and stops where it first comes out (the bore's cylinder in common with the body; the piece touching the drilled face; within it, *(G2a final fix P1, round 2:)* where the deepest of its axial rays, the centre and a ring at half the radius, leaves the material, a re-entry within one bore diameter counted as the same material (a rib under part of the hole is cut through, a cross bore does not end it), so a side wall grazing only the bore's edge that joins the drilled wall to the far one does not carry the hole on, and the note says it runs on; plus a small margin), not through every wall behind it: a panel hole in a shelled box's front wall leaves the back wall whole. `Holes(diameter)` with no depth still goes through everything. An explicit `depth=` overrides it; for a seated hole it is the depth of the whole hole, seat included.
  - **Faces:** `wall`, `bottom` and `start` keep their meaning. A seated hole adds `seat`: a counterbore's floor and wall, or a countersink's cone.
  - **Diameter holes:** `Holes(3.4*mm, ...)` is exactly today's hole: no allowance, no teardrop.

## 4. Holes bring their own checks

A `Holes` made from a spec adds these checks to the part's results automatically, named after the feature (`case.inserts: insert wall`). They report measured and expected values and pass or fail like any other check:

| check | applies to | passes when |
|---|---|---|
| `insert wall` | `hole.insert` | material around the hole ≥ the insert's `min_wall` (the `min_wall` machinery, on the hole's `wall`) |
| `pilot wall` | `hole.pilot` | material around ≥ 0.5·d (EJOT's boss ≈ 2·d outer diameter) |
| `under seat` | a seated `hole.clearance` | material left between the seat's bottom and the far side ≥ the profile's `min_wall` (`[fdm] min_wall`, aicad's one wall setting: a part of any process is held to it, and a part that is not FDM is told so in the message, *final review*) |
| `panel` | `hole.panel` | the wall's thickness at the hole is within the part's `panel_min`…`panel_max` |

A failing check names its fix: "insert wall 0.9mm < 1.6mm (M3_HEATSET's min wall): add material round the hole: ≥ 1.6mm all round (a round boss ≥ 7.4mm across)", or, with room on the far side, "move the hole ≥ …mm away from its thin side (facing +x), …"; a smaller insert (", or use M2_5_HEATSET") is offered only when its own hole would pass there.

**The screw stack:** `screw_fits(screw, length, through=, into=)`, a declared check on an assembly. `through` is a spec-made clearance `Holes` in one direct child, and `into` an insert, pilot or tapped `Holes` in another. It checks three things:
1. the two holes are coaxial in the assembly pose, within 0.2mm, pair by pair (each through hole with its nearest into hole, one to one: Decision 17, a lid jointed upside down lists its corners in mirror order);
2. the engagement, `length` − grip, is at least the minimum: an insert's length − 1mm (its thread runs its whole length; aicad's own judgment, no source gives one), a pilot's 2·d (EJOT's engagement for forming screws in plastic), or a tapped hole's 1·d (Nord-Lock, steel). The grip is the through hole's material length, seat excluded for a flat head, from the build;
3. the screw does not bottom out: engagement ≤ the blind depth below the face.

Its failure names the stock length that fits ("an M3x10 engages 6.1mm in the 6.7mm insert hole; M3x8 engages only 4.1mm < 4.6mm").

**Declared overlap:** `no_interference(a, b, allow=None)` gains `allow`, a volume. The check passes when the overlap is at most that volume, and it always reports the measured overlap volume, so an intended machined press fit can be checked without deleting the check.

## 5. Per-piece print export

`aicad export TARGET --each [--format stl|3mf|step]` writes one file per part that has a body, to `out/print/<part path>.<ext>`.
- **Pose.** Each part is in its own frame, the frame the print lints judge (`local_body`). It is rotated so `print_direction` is +z and moved so its lowest point sits on z = 0 with its footprint centred on the origin.
- **Patterns.** A pattern of identical instances writes one file, and the reply gives its count.
- **Skipped.** Tools and parts without a body are not written. *(Final fix P4:)* a part whose effective process is `"none"` (bought in: a board) is not written when the export holds any part with a making process (fdm, sls, cnc); the reply lists it, `skipped: enclosure.pcb (process none: bought in)` (`"skipped": [{"part", "process", "why"}]`). When every part is `"none"` (a project with no process), all are written.
- **Reply.** It lists each file, with its part, count and triangles. `--each` and `--part` together export each part in that subtree.
- **Machined.** *(Router probe:)* a part whose effective process is `"cnc"` is no print: it is written as its STEP whatever `--format` (the file a CAM program reads), as modelled in its own frame with no pose, to `out/machine/<part path>.step`; its reply entry has `"process": "cnc"` and its line says `machined (cnc): its STEP, as modelled in its own axes`.

**Smaller fixes the probe found:**
- `aicad test` takes `--root` like every other command; the positional form keeps working.
- `aicad help holes` (§6).

## 6. Discovery

- `aicad help holes`: the vocabulary, the process rule, the checks and a worked enclosure snippet, written as `help gears` is.
- **The `holes-available` hint** (info level) fires when a `Holes` takes a bare diameter that equals a catalog screw's ISO 273 clearance, with or without the old allowance, or an insert's `hole_d`. It names the spec constructor, e.g. "Holes(3.7mm): hole.clearance(M3) knows the screw, the process and its checks".
- **FDM only** *(Task 8 decision)*: the hint fires on printed parts, matching the printed size (nominal + `[fits] hole`, the call that reproduces it first), then the unprinted ISO size (saying what the spec prints), then the old `clearance()` size. A non-printed part's bare diameters are drilled sizes the spec mostly reproduces, and hinting there added noise to existing parts.
- The skill and the fdm-enclosures guide replace their hand rules (the "d − 0.25mm" pilot, the hand-cut countersink) with the vocabulary.
- `examples/enclosure` (or the existing example closest to it) uses `hole.clearance(M3_FLAT, seat="countersink")`, `hole.insert`, `hole.bore(D_SHAFT_6)` and `export --each`.

## 7. Error codes

- **`unknown-hardware`:** an unknown fit name, or a screw, head or size with no table data. Existing code, new messages.
- **`bad-hole`:** a spec misused. Covers a seat that doesn't match the head, `hole.tapped` under FDM, `recess` < 0, `kind` not forming/machine, a bore fit not press/snug/slide, or `depth=` shorter than a seat.
- **`holes-available`:** the info hint (§6).

## 8. Out of scope (later)

- Modelled threads (after G2).
- ISO 7046 and other cross-recessed heads; pan and button heads.
- Bridged counterbores opening onto the bed (the overhang lint still flags them; a countersink is the advice).
- Hole callouts on drawings (the metadata is there for them).
- Calibration coupons.
- Machined fit classes beyond naming H7.
- Changing `fit()`'s `press` default or `insert_hole()`'s no-allowance default: the research says both look 0.2–0.3mm tight. The new constructors use the corrected values, and the old helpers keep their documented behaviour.
- Shell after Chamfer naming its cause.

## 9. Success criteria

1. Unit tests pin each table value and each resolution, FDM and none: M3 normal 3.6/3.4, M3_FLAT countersink mouth 7.32/7.12, M3 counterbore 6.2×3.2 / 6.0×3.2, M3_HEATSET 4.2×6.7, forming pilot 2.4, D_SHAFT_6 snug 6.25 with a 4.75 flat.
2. Built geometry matches the resolution: the bore and seat diameters are measured on built holes, the cone angle is 90°, a horizontal FDM bore is a teardrop whose point is clipped at 1.2·r, and a none-process part's hole is the nominal circle.
3. The checks pass and fail on real models: a thin insert boss fails `insert wall`, a too-short screw fails `screw_fits` naming a length that fits, and an FDM press-fit knob passes `no_interference`.
4. `export --each` on the probe's enclosure writes the case, the lid and the knob each on its bed face, with z min = 0.
5. **The after-probe.** The same enclosure brief, run by a fresh agent: no hand-typed hole numbers, the countersink right for ISO 10642, no deleted interference check, print files in print pose, and fewer stuck points than the first probe's.

## Decisions

- **A namespace, not overloads.** `hole.clearance(...)` returns a spec, while `clearance(...)` keeps returning a number. Overloading the old helper would break every project and test that does arithmetic on it.
- **One printed-hole allowance (0.2mm),** separate from the old `[fits] clearance` (0.3mm). It is the research's measured shrink, and the old key stays the old helpers' behaviour. Pilots and bores carry as-printed values from print tests instead.
- **Printed bores are never smaller than the shaft in the model.** This is practice (Xometry, QIDI), and it makes the probe's deleted check pass honestly. Machined interference uses `allow=`.
- **The teardrop is on by default for horizontal FDM bores.** Every printing library (NopSCADlib, BOSL2) builds it into the hole, and the probe agent hand-wrote one.
- **Checks ride on the spec,** because the probe's hand sums (insert wall, screw length, panel thickness) were exactly the numbers the spec already knows.
- **Only sourced values ship.** Anything unverified (ISO 7046, NEMA17 flats, M7 pot limits) is refused with how to give your own, not guessed.

## Outcome

Built in 9 planned tasks, one kernel fix and a final fix round, from `d552178` to the merge. The controller made some decisions while executing, overriding the plan on review findings (recorded in the plan's tasks and in `.superpowers/sdd/progress.md`):
- **Failing holes are named** `path hole n at (u, v)`, 0-based.
- **The smaller-insert alternative** is offered only when it would pass.
- **`screw_fits`** refuses a head that doesn't match the hole's seat.
- **`export --each`** shares a file only between congruent instances, and skips bought-in (`process = "none"`) parts when making parts are present.
- **The `holes-available` hint** fires on FDM parts only, and names the call that prints the typed size first.
- **Hole checks** read the frames recorded when the hole was cut (cache format 9).
- **A spec hole with no `depth`** stops where it first comes out (the after-probe cut both walls of a box). The info note `hole-stops-at-wall` names the material further along the axis and the `depth=` that would reach it, and `hole-through-everything` says when the fallback cut through everything.
- **On an FDM part, a horizontal D-bore or panel D** puts its flat up, as a clipped teardrop. The lint skips the flat as a bridge up to 10mm, and the info note `hole-flat-turned` says when the flat was turned.

**Criteria:**
1. Tables and resolutions: `tests/holes/test_spec.py` and `test_catalog.py` pin M3 normal 3.6/3.4, the M3_FLAT mouth 7.32/7.12, the M3 counterbore 6.2×3.2 / 6.0×3.2, M3_HEATSET 4.2×6.7, the forming pilot 2.4, and D_SHAFT_6 snug 6.25 with a 4.75 flat.
2. Built geometry: `tests/holes/test_kernel.py` measures the bore and seat diameters, the 90° cone, the FDM teardrop clipped at 1.2·r, and the nominal circle on a `none` part.
3. Checks on real models: `tests/holes/test_checks.py`, `test_screw_fits.py` and `test_interference.py` cover:
   - a thin boss failing `insert wall`;
   - a short screw failing `screw_fits`, naming a length that fits;
   - an FDM press-fit knob passing `no_interference`.
4. `export --each` on the first probe's own enclosure writes case 0..22.6, lid 0..6.0 (plate down), knob 0..15.0, jack 0..21.5 and pcb, every one with z min 0.
5. **The after-probe** (`docs/superpowers/practice/m6a-probe-after/project/REPORT.md`) builds clean, with 15 checks passing, in about 30–35 calls.
   - Every hole comes from a spec, with no hand-typed numbers.
   - The countersink is right for ISO 10642: a 7.32mm mouth at 90°.
   - No interference check was deleted; the press-fit knob passes.
   - Every print file sits with z min 0.
   - Of the first probe's nine stuck points, six are gone, two reduced and one remains (board layout by hand). Of the after-probe's 11, four were M6a's, and the final fixes address all four.

**Changes to existing tests,** which the plan otherwise kept unchanged:
- the catalog bolt list in `test_project.py`;
- the role set in `test_prism_spike.py`;
- the cache format pins (8 → 9) in `test_serialize.py` and `test_m2d_cut_cache.py`;
- the `shaft_room` Tool in `test_m2d_examples.py`;
- the catalog CLI line;
- the `[fits]` key list;
- `PLACEHOLDERS` in the example docs-calls test.

**Carry-overs:**
- **From the after-probe, outside holes:**
  - layout and headroom are still worked out by hand (M7a / a layout helper);
  - `aicad measure` refuses features and pattern instances (M2f);
  - a chamfer failure doesn't name its edge (M2f);
  - `Quantity ** int` is unsupported;
  - a pot's missing direction and height should be a question to ask, with a PTV09 default (skills);
  - a groove in the bed face is a short bridge (skills);
  - there is no DC barrel-jack body or nut data, since `PanelPart` carries only the cutout.
- **Left and recorded:**
  - **Hole checks' ray limits:** a void opening more than half the circumference at one slice is read as a flare, and a chamfer barely wider than 0.05mm is unprobed.
  - **`screw_fits`:** its suggested move holds only for small offsets, and it takes one call per pattern instance.
  - **Inch screw names** show their length in mm.
  - **A hole-pattern port** still resolves drilled faces on the finished body.
  - **Patterns of assemblies** are not collapsed by `--each`.
  - **The "alike" volume tolerance** is relative only.
  - **`hole-stops-at-wall` (info)** also fires on a clearance hole through one wall of a shelled box, since the far wall lies on its axis.
  - **One boolean per through spec hole** (P1), which adds up on large patterns.
  - **4.8mm near M4:** the hint lists the loose fit first.
  - **Old idioms pinned by tests:** the knob and machining examples still use `fit()` and hand-cut holes.
  - **`PANEL_M8`'s thread:** the data is M8x0.5 (Pepperl+Fuchs), against M8x1 in this spec's §2.
- **Later scope:** modelled threads (after G2), UNF/BSP/NPT/trapezoidal, ISO 7046 and pan heads, bridged counterbores, drawing callouts, calibration coupons.

