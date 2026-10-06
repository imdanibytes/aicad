# Friction log

Places where modelling with aicad was harder than the object. Each entry says what happened, what it cost, and the fix it points to. The AI evals (§8.5) should measure the same friction on agents that only see the MCP tools and the docs. Entries move into the spec (§10 or a milestone) once they are designed. M2d Task 8 (2026-10-03) closed every entry from 22 to 104, and Task 9 (the re-run) 105 to 127, so at M2d's close every entry from 22 to 127 is closed: each status says fixed (where) or deferred (to which milestone, and why); `tests/test_friction_log.py` keeps it so.

## 2026-09-27: bookshelf (examples/bookshelf)

The task, given in steps: five shelves on four legs; don't assume it is 3D printed; stop it wobbling; add a cord hole in the bottom shelf 3 cm from the back. The model came out right, but these points slowed it down.

1. **A feature cannot be placed at an absolute position.** `.on(face, offset)` only places a feature on an existing face.
   - Four full-height legs with shelves at given heights can't be written directly.
   - The workaround was leg segments stacked between shelves, each shelf set on one segment's top with an offset back to its centre. "Four legs" became 16 segments plus 4 feet (`leg1_1` … `foot4`) in the part tree, a loop with `setattr`, and an offset from one corner.
   - **Fix:** absolute placement (`.at(x, y, z)`, or a datum/workplane) and/or placement along a face normal (`.on(face, offset=(u, v), lift=z)`). Also patterns (`linear_pattern(shelf, n=5, pitch=...)`).
   - **Priority:** high. This came up in every example.
2. **`mate()` has no offset.** It only puts face centres together.
   - The enclosure needed a centre post to carry the board.
   - The bookshelf's plywood back panel can't be its own part (with its own material), because it can't be positioned against the frame.
   - **Fix:** `mate(a, b, offset=(u, v))`, hole-pattern ports, or mating by several port pairs.
   - **Priority:** high. It blocks per-part materials in real assemblies.
3. **A face's `(u, v)` offset directions are undocumented.** I didn't know which way u and v point on `top`, `bottom` or `back`.
   - It worked partly by symmetry, and partly by checking a render or a query (`faces(..., tag=...)` gave the hole's centre).
   - **Fix:** document every role's frame (u, v, normal) in the spec and the tool docstrings. `inspect` of a face should show its frame, and `render --labels` could draw the u/v axes.
4. **Role names follow the placement, not the world.** A box placed on a shelf's `bottom` has its `bottom` on the shelf, so the face on the floor is its `top`. `measure(... foot1.bottom)` failed with "resolves to no faces".
   - **Fix:** explain this in the error (a "did you mean foot1.top" hint for faces fused away on placement), or add world-direction selectors in paths (`foot1.face(-z)`).
5. **3D-printing lints were the default.** Furniture got `potential-overhang` and `exceeds-build-volume`, and needed `allow()` lines.
   - **Fixed** on branch `process-kind`: process and material are set per part (fdm / sls / cnc / none), and the printing lints run only for fdm parts.
6. **No structural checks.** "Will it wobble?" and "how much can a shelf hold?" were answered by hand (racking; a simply supported beam, about 30 kg per shelf at 1.7 mm/m of sag).
   - **Fix (later):** materials get stiffness and strength. Add analytic checks first (`sag()`, load per shelf, a racking warning for an unbraced frame), then FEA.

7. **The model's structure didn't follow the design intent.** A furniture maker would model four continuous posts (the user described this design), with the shelves fixed between them and each post tapering into a foot. aicad forced the opposite: shelves first, with legs stacked between them.
   - Continuous posts are possible today, with each shelf placed on a post's inner side face, but only by guessing that face's u/v directions (item 3).
   - Tapered feet are **not expressible**: there is no taper, draft, chamfer, loft or sketch + extrude/revolve.
   - **Fix:**
     - absolute placement (item 1), so the model can follow the design order;
     - new primitives: chamfer, taper/draft on a face, loft between two profiles, and sketch + extrude/revolve (already in §10 "Later").
   - **Priority:** high. "Taper the bottom of the leg" is an ordinary request an AI will get, and the vocabulary for it is missing.
   - **Fixed** in M2a (continuous posts, shelves on datum levels, absolute placement) and M2b Task 9 (the taper): each post is `Extrude` + `Split` at the knee + `Draft` of its +u and +v lower pieces, turned so those faces face the middle (`examples/bookshelf`, `tests/test_m2b_bookshelf.py`, renders `docs/images/m2b/bookshelf-*.png`, `post-foot-*.png`).

8. **Structure followed what the tool could express, not the material's conventions.** I stacked a leg segment per shelf because `.on(face)` made that easy, not by design choice. The natural structure depends on material and process:
   - solid wood: continuous posts, shelves in dados or on cleats;
   - MDF: side panels, no legs, cam locks;
   - metal: a welded frame with continuous legs and bracing;
   - small FDM: segments sized to the bed.
   An agent with no domain guidance models whatever is easiest to express.
   - **Fix:** ship design guidance with the MCP server.
     - MCP **resources**: guides by process and material (woodwork casework, sheet-metal enclosures, FDM enclosures, CNC aluminium, …). Each covers structure, joinery and fasteners, rules of thumb (spans, walls, bend radii), and the idiomatic aicad pattern.
     - MCP **prompts**, plus a Claude Code skill: a design workflow of choose the material and process, then the structure, then model, then check.
     - Build replies point to the guides for each part's declared process and material.
     - The evals measure it: the same task with and without guides, scored on whether the structure suits the stated material, not only whether it builds.
   - **Status:** **Partly addressed in M2c (guides, resources, pointers); open, carried to M2d.** M2c built the design guides, the MCP resources and prompts, and the pointers in build replies (M2c Tasks 3–5). The with/without-guides comparison of the evals is 1e's. The re-run's 8 of 12 (`practice/m2/REPORT.md`) shows the remaining misses come from guidance not reaching the agent when it decides, which M2d takes up.

What was easy:
- Params and a `build()` loop read like the object.
- The first build had the right overall size.
- `measure` (gaps, mass), `query` (the hole's centre) and `render` (section views) each answered one question without guessing.
- The back panel and the cord hole were each one or two edits and built first time.

## 2026-09-30: M2b practice parts and the 1:8 wheelset (tests/fixtures/projects/m2b_practice, m2b_wheelset)

The Gridfinity bin, control knob, pipe flange and picture frame (M2b Task 8), and the 1:8 wheelset showcase. Each is now in its conventional design: 45deg stepped foot, revolved knob with polar ribs, tapered hub with a chamfered bore, four mitred rails as parts. These points slowed it down.

9. **Every revolve starts with the same line, `Datum.frame(normal="-y")`.** The knob, the wheel and the axle each needed a plane through the axis with u radial and v along the axis. That frame's u and v are only in the `aicad help features` table.
   - **Fix:** a named spelling for "the plane through this axis" (`Datum.axial("z")`), or a `Revolve` example in the help that starts from it.
   - **Status:** **Fixed** in M2c Task 1: `Datum.axial(axis, at=, turn=)`.
10. **An arc given by its end point and radius needs exact trigonometry when its centre matters.** The rail's crown must be centred on the rail's axis. The first try placed its end with the usual parabolic sag (`x²/2R`). That put the centre 8µm off the axis. The mirror then kept two crown arcs, and the wheel's tread overlapped the crown by 2e-5 mm³, so `no_interference` failed. The fix was `R·(1 − cos(asin(x/R)))`.
    - **Fix:** `arc_to(p, centre=c)`, so the author states the centre and `p` only needs to lie on the circle (or is projected onto it).
   - **Status:** **Fixed** in M2c Task 1: `arc_to(p, center=c)`, with `centre=` as an alias.
11. **A length times a length is `unit-mismatch`.** The crown's sag `x²/2R` had to be written `x * (x / R) / 2`, and `sqrt` meant going through angles.
    - **Fix:** area quantities (mm²) in arithmetic, or at least a hint in the message ("divide one by the other first").
   - **Status:** Hint added in M2c Task 1; area quantities deferred to M8a (the `Quantity` refactor).
   - Re-run (merged, 2026-10-03): strain, hypotenuse and taper checks dropped to plain numbers (cable_clip, pipe_flange, pillow_block).
12. **`fit()` takes only a catalog `Bearing`.** A wheel pressed onto an axle seat is the same fit as a bearing in a housing, but `fit(24*mm, "press")` does not exist. So the wheelset carries its own `press` parameter, which duplicates the project's `[fits]` press allowance that the fit coupon calibrates.
    - **Fix:** `fit(diameter, mode)` for a plain shaft or bore, reading the project's `[fits]`.
    - **Fixed** in M2b Task 8 fix round 1: `fit(24*mm, "press")` is the seat plus `[fits] press`, keyed on `fits` like the bearing form. The wheel bores use it, and the project's `[fits] press` is a placeholder until the M3a coupon calibrates it.
13. **No check says "these two are meant to interfere".** `fits()` checks containment, and `no_interference(wheel, axle)` fails by design on a press fit. The wheelset checks the numbers with `check()` instead, which never looks at the geometry.
    - **Fix:** `press_fit(a, b, on=...)`: the overlap is the ring the bore and seat share, within the fit's allowance, and nothing else.
    - The same gap blocked the display's "each flange runs inside its railhead", a distance between two parts' faces. That one is **fixed** in M2b Task 8 fix round 1 by `gap(a, b, at_least=, at_most=)` between face ports; the press fit itself is still a numeric `check()`.
   - **Status:** **Deferred** to M3b, the calibration loop, where press allowances become measured values. A numeric `check()` states the fit meanwhile.
14. **A face's size is only measurable when the face is curved.** `pipe_flange.hub.end.diameter` is `not-measurable`, because the hub's end is a flat annulus. The tapered hub's end diameter is its defining dimension, so the test measures `bbox(pipe_flange.hub.end)` instead.
    - **Fix:** `diameter` and `radius` of a planar face bounded by circles give its outer circle.
   - **Status:** **Fixed** in M2c Task 1: a planar face's `diameter` is its outer circle's.
15. **A pattern instance has no `bbox`.** `bbox(control_knob.ribs[0])` is `not-measurable` and asks for a face, so the test uses `bbox(control_knob.ribs[0].side)`.
    - **Fix:** the bbox of a feature or an instance is the bbox of all its faces.
   - **Status:** **Fixed** in M2c Task 1: `bbox` of a feature, an instance or a part pattern is the union (the contributed box, for a feature).
16. **A parameter and a feature cannot share a name.** A flange's `hub` (its diameter) and its `self.hub` (the feature) collide as `duplicate-name`, and so do `bore` and `self.bore`. The message was clear, and the fix was renaming the parameters to `hub_diameter` and `bore_diameter`. It is a natural first spelling, though.
    - **Fix:** a hint in the message: "name the size `hub_diameter`".
   - **Status:** **Fixed** in M2c Task 1: the message hints at the `_diameter` spelling.
17. **Shell-last hollows the Gridfinity foot too.** The conventional bin is solid from the bed to a floor above the foot. One `Shell` opening the top, run last as Shell requires, gives a 1.2mm skin following the chamfers instead. A solid foot through `Shell` would need the body built and shelled first, then the foot stacked down from its underside, inverting both the build order and the taper signs.
    - **Worked around** (M2b Task 8 fix round 1): the bin has no `Shell`. One pocket, `Extrude(Sketch.rect(...).on(body.top), height - foot - floor, cut=True)`, stops a 2mm floor above the foot, so the foot and floor are solid. It reads well, but it means knowing that a pocket, not a shell, is the idiom for "hollow the body above a solid base".
    - The stacking lip (an inward 45deg profile at the rim, for the bin above) is left out.
    - **Fix:** say so in the `Shell` guidance, or give `Shell` a way to keep a region solid (`Shell(top, t, keep_solid_below=datum)`).
   - **Status:** Guidance added in M2c (the pocket idiom in the `fdm-enclosures` guide); `Shell(keep_solid_below=)` deferred (no second use yet).
18. **The model's frame is its print orientation.** A knob prints best top-down, but it is modelled bore-down, so its blind bore's roof is a `potential-overhang` (a bridge) as in M2a.
    - What exists: `self.allow("potential-overhang", reason=...)` accepts the warning with a reason, which the knob now does (the 6mm roof bridges). The project's `[fdm] print_direction` sets the build direction the overhang lint uses, but it is project-wide, so one part printed top-down cannot say so without flipping every part.
    - **Fix:** a per-part print orientation (`print_direction` on the part, or `print_on = "top"`) that the FDM lints use, separate from the modelling frame.
   - **Status:** **Deferred** to M3a (the process add-on contract's settings). `allow()` with a reason and `[fdm] print_direction` cover it meanwhile, and the guide says so.

What was easy:
- Tapered extrudes read like the Gridfinity drawing, one line per step, and the lint agreed that 45deg is not an overhang.
- The picture frame is finally four parts: two part patterns of one `Rail`, turned into place. The mitres met first time and `no_interference` passed.
- `Sketch.path(...).mirror("v")` drew the 60E1 rail section from its drawing in ten steps. Each face's key (`side[crown]`, `side[gauge]`) made the gauge and contact measurements direct.
- A parent reading its children's parameters (`rail.crown`, `wheel.CONE`) let the display compute the contact height from the parts, not from copies of their numbers.

## 2026-10-01: M2c design guides (src/aicad/guides/woodwork-casework.md, fdm-enclosures.md)

Writing the guides' bookcase and board enclosure (M2c Task 5 and its fix round). Both build clean and read as the conventional designs. These points slowed it down.

19. **No mirror placement.** A bookcase's right side is the left side's mirror image: its back rebate must stay at the back once it faces inward, and a turn about z moves it to the front. The guide spells the pair as `RightSide(Side)` with a class constant `HAND = -1` that flips the rebate's offset. It works, but the text part tree shows `left` and `right` with the same parameters, so nothing says one is the other's mirror.
    - **Fix:** a mirror placement (`Side().at(x, 0*mm, mirror="x")`, or `.mirrored("yz")`), shown as such in the tree.
   - **Status:** **Deferred** to Later (Candidate C layouts, spec §10): a mirror placement is a new placement kind shown in the tree, and the `HAND = -1` subclass idiom builds the pair today (the `woodwork-casework` guide's bookcase); no practice part needed more than the idiom (M2d Task 8).
    - Slat bed (merged, 2026-10-03): left and right bed-bolt tools and off-centre post holes (both attempts).
20. **`feature-failed: shell thickness=2mm failed` gives no cause.** A row of six 3mm-wide vents on a 6mm pitch, cut 3mm into a solid box before a 2mm `Shell`, fails with only that line. Cut 1.5mm deep (less than the wall), or one vent alone, it builds. The Shell offsets each pocket's faces too, and the offsets of neighbouring pockets collide; the message says none of that, so the fix (Shell first, then the cuts) came from trial and error.
    - **Fix:** name the faces whose offsets failed, and hint "a feature cut before the Shell runs deeper than the wall: cut it after the Shell".
   - **Status:** **Fixed** (harden-m2, 2026-10-01). The refusal now names both walls, where they collide, how thick the material between them is, and the fix: `shell thickness=2mm failed: the walls offset from vented.vents[0].side[+u] and vented.vents[1].side[-u] collide near (-11.5, -22.4, 11.2): the material between them is only 3mm thick, no thicker than two walls (4mm): if a feature cut before the Shell made them, deeper than the wall, cut it after the Shell; or use thickness < 1.5mm`. Two more causes came out of the same sample: an opening too narrow for its walls and an opening with a corner of four faces (`docs/superpowers/research/2026-10-01-shell-investigation.md`).
21. **The overhang lint misses large round holes in an upright wall.** A 12mm `Holes` through a wall builds with no warning: the lint reads one normal per curved face, at its UV midpoint, which on a hole's cylinder is a side, not the roof. A 3mm round-topped slot, which prints fine, warns at "90deg". So the guide's rule (teardrop or pointed top above about 5mm) has to be applied by design, and the small slots' warnings are misfires.
    - **Fix:** sample a curved face's normals (or its upper edge) for the overhang lint, with a size threshold for small round tops.
   - **Status:** **Fixed** (harden-m2, 2026-10-01). The lint samples each curved face on a grid and climbs to its steepest point; a round steeper than `max_overhang` is measured across its downward-facing part (a hole split by a later cut measured whole), and one no wider than the new `[fdm] max_round_top` (default 5mm) is not flagged. A 12mm or 20mm hole through a wall now warns "round top 12mm across; use a teardrop or pointed top"; 3mm and 4.8mm holes, a pointed top and a 30mm teardrop do not; a ball's or dome's underside does. The `max_overhang()` check leaves out the same small rounds. The wall hook's 4.8mm screw holes no longer warn (its `allow()` is now unneeded). Flat roofs are unchanged: the bridge misfires are 28. Fix round 2: a round underside within the limit passes only lying on the plate (a ball or ring on a post, a peg, a bead along a wall now warn, conservatively); a fillet round a disc and a rounded box's corner read their radius; a tilted planar face that only touches the plate is judged.

## 2026-10-01: M2 practice re-run (docs/superpowers/practice/m2)

Twelve parts modelled by three fresh agents from the public sources only, scored against their conventional designs (`practice/m2/REPORT.md`: 8 of 12; bar item 2 missed), then two re-runs after the guidance fixes. Every part builds; most misses were the authors', not the language's. Items already in this log are not repeated: per-part print orientation is 18, mirror placement is 19, the overhang lint's misses are 21, the u/v of a `Datum.frame` read from the help table is 9, and a feature sharing a name with a port (`wall`, `shelf`) is 16's collision again. These points slowed it down.

22. **`render --section` overwrites the plain view's file and replaces the views.** Six parts hit it: the iso render was gone after a section was taken, and a section without `--flip` showed the uncut exterior. It cost a re-render and renaming files each time, and the enclosure agent skipped its section.
    - **Fix:** write sections to their own file names (`-section`), keep the plain views, and say in the help which side is shown.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): a section writes `<part>-<view>-section-<plane>[-<offset>mm][-flip].png` and keeps the plain views; `render --help` and the MCP tool name the planes (xy normal z, yz normal x, xz normal y) and say which side faces the camera.
23. **The direction of `Extrude(cut=True)` from the origin or a `Datum.frame` is undocumented.** It runs against the plane's normal, not along it. The cable clip and the pillow block each built a cut on the wrong side first.
    - **Fix:** say it in the features reference, with one example of a cut from a datum.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the features reference says `cut=True` runs against its plane's n, with an example from a `Datum.frame`; `inspect` prints `cuts along -z, against its plane's n (+z)`; a `no-effect` cut names the direction it ran and the side of its plane the body lies on.
24. **`Sketch.slot`'s argument order, and that its length runs along u, are undocumented.** The shelf bracket and the picture frame each had a slot turned 90deg or the wrong size on the first build.
    - **Fix:** list the arguments and the axis in the help table, and name them in the example.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `Sketch.slot(length, width, *, along="u")`, the help naming the arguments (length end to end, along u) and `along="v"` turning it; a too-short slot's refusal shows the signature.
25. **An inline `Datum` is refused, and a loop needs `Datum.offsets`.** Every datum must be assigned to `self`. The Gridfinity bin and the pipe flange each failed builds over it. The message was clear; the help and the guides say nothing.
    - **Fix:** a loop example with `Datum.offsets` in the features reference.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the refusal names the fix (`self.level = Datum.offset(...)`; for several, `Datum.offsets` and `.on(self.levels[i])`), and the features reference's Idioms section has the loop.
26. **The views are fixed world directions.** `front` looks along y, so a profile drawn in xy renders as a blank-looking edge-on view (wall hook, cable clip, picture frame).
    - **Fix:** a `render` view named by a face or datum ("looking at this face"), or a view along a given normal.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `--views` (and the MCP `views`) take `along+x` … `along-z`, a view looking along an axis, and `from+x-y+z`, an iso from any corner.
27. **No countersunk teardrop hole, and `Chamfer` needs a `Holes` wall.** The wall hook's countersunk holes could not be chamfered the way the cone is cut, and a horizontal one needs a teardrop.
    - **Fix:** `Holes(..., teardrop=True)` composing with `countersink=`, which is in M3's hole vocabulary.
    - **Status:** **Deferred** to M6a (the hole vocabulary; M3 in the analysis's numbering): `Holes(..., teardrop=True)` composing with `countersink=` is a hole option, not a feature; `Chamfer` on `holes.wall` makes a countersink meanwhile.
28. **The overhang lint fires on short bridges, and `allow()` is whole-part.** The 0.5mm bridge in the Gridfinity foot's V-groove, the knob's 6mm bore roof and the enclosure's USB roof each raised `potential-overhang`. The warnings were misfires by the guide's own rule, but `allow("potential-overhang")` then silences every overhang on the part, so a real one would pass. (It is the mirror image of 21, which is a miss.)
    - **Fix:** an `allow()` scoped to a feature or a face, and a bridge-length threshold from the process profile.
    - **Status:** **Fixed** in M2d Task 3 for its scope half (`allow(code, on=feature | face | port)`); the bridge-length threshold is **deferred** to M3a (process settings in the add-on contract, where a `max_bridge` belongs with the printer's profile) (M2d Task 8).
29. **A cut splits a face, and a port on that face is then refused (`reference-cardinality`).** The enclosure's port on the lid's face stopped working once a cut split it. It cost two build cycles and a datum seat as the workaround; the bookshelf avoided it by luck.
    - **Fix:** resolve a port to the face's piece that holds the port's anchor, or name the pieces in the error.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): a face port (or a placement) on a face a later cut split anchors at its nominal frame when exactly one piece holds the frame's origin; otherwise `reference-cardinality` names each piece's centre and suggests a datum seat. A `Split`'s or draft's pieces are still never chosen.
30. **No worked screwed lid, and the connector-reach rule was a code comment.** The enclosure agent worked out boss, lip and board clearances by hand, which drove the case to 89 x 59mm. A uniform 7.5mm gap then put the USB socket 9.5mm inside the outer face, so a plug could not seat.
    - **Fix:** the reach rule in the guide's prose, a worked screwed lid with 8mm corner bosses, and pointed connector openings.
    - **Status:** fixed in M2c (commit 0b41afa); the re-run scored yes.
31. **No SLS or CNC-metal guide, and the index does not say which guide to read.** The shelf bracket, the pipe flange and the pillow block built with no guide listed and no `__main_part__`; the numbers came from memory (and were right).
    - **Fix:** a CNC guide (stock, inside corner radii, tool access, tapered bosses) shipped with the CNC lints, and an index line that says "no guide for this process yet" instead of silence.
    - **Status:** deferred to M10a (the CNC lints and process outputs, as `aicad help lints` says; M8 in the old numbering): a CNC guide is written with the lints it points to.
    - **M2d Task 9:** the guide half has a home: the `machining-parts` skill (listed for every cnc build) gives the conventions (stock, setups, inside corners, pocket depth, walls, tapped holes, fits, turned parts) as Check items, each stated by a `check()` until the CNC lints exist, which stay M10a. SLS still has no skill: none of the spec's candidates is for it, and its parts are near-isotropic (`mounting-and-bracing` says the service decides the orientation).
32. **The catalog has no D-shaft, flange or Gridfinity tables.** The knob, the pipe flange and the Gridfinity bin took their standard values from memory.
    - **Fix:** catalog tables of standard dimensions, queryable by name.
    - **Status:** **Deferred** to Later (spec §10): catalog tables of standard dimensions (D-shafts, flanges, Gridfinity) need sourced data per family; standard values are taken from their documents meanwhile and named in the docstring.
    - **M2d Task 9:** the `working-to-a-standard` skill says how: each standard value a named constant with its source, the type named and modelled, the allowance on the mating side; its numbers give the common Gridfinity, NEMA 17, DIN rail, pipe and thread values (typical until checked).
    - Re-run (merged, 2026-10-03): whether a press allowance applies to a D's flat (knob; see 118).
33. **No text or engraving.** The hex organizer's pockets could not be labelled with their key sizes, so a task that reads "labelled by depth" is only satisfied by the graded depth.
    - **Fix:** a text sketch element and an engraved or embossed feature.
    - **Status:** **Deferred** to Later (spec §10; M7 in the roadmap, optional): text and engraving need a font's outlines in the sketch layer; a graded depth or a docstring label serves meanwhile.
    - Re-run (merged, 2026-10-03): the hex organizer again, the run's one miss outside scope.
34. **`Sketch.rect` has no corner radius, and no example showed a rounded section or a stepped loft.** The Gridfinity bin's square corners made its 41.5mm foot overrun a baseplate pocket by about 0.9mm per axis. A rounded section was expressible (`Sketch.path(...).fillet`, a ruled `Loft` through datum levels, a `Fillet` on a box edge), but nothing said so.
    - **Fix:** a rounded-section idiom and a Gridfinity-style stepped loft in the README, and "take every dimension from a standard, corner radii included" in the fdm guide. A `Sketch.rect(radius=)` is still a convenience to consider.
    - **Status:** fixed in M2c (commit 0b41afa); the re-run scored yes.
35. **No idiom for a loop of differently sized features.** The hex organizer's eight pockets, one per key size, needed `setattr` in a loop.
    - **Fix:** a documented loop idiom (`self.add(name, feature)`), or a pattern that takes a size per instance.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `Part.add(name, node)` assigns and returns a node, its name checked as an assignment's; the features reference's Idioms section has the loop.
36. **A circle at (x, y) on the origin is discoverable only from the README's `.at()` line.** The cable clip's agent tried the centre as an argument first.
    - **Fix:** show `.at()` in the `Sketch` help next to `circle`.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the `Sketch` help shows `.at(x, y)` beside `circle` (`Sketch.circle(3*mm).at(10*mm, 5*mm)`).
37. **`Holes(at=)` does not take `polar`, and one hole cannot be measured.** The pipe flange's bolt circle was written as four points; `bolts[0]` is refused and `.center` gives the axis, so the PCD was measured through a bbox.
    - **Fix:** `Holes(at=polar(n, radius))`, and a single-instance `bbox` or `center` for a pattern's hole.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `Holes(d, at=polar(n, radius, start=0deg))` (or `grid(...)`); one face's holes are measured one at a time, `bbox(flange.bolts[0])` and `flange.bolts[0].center`.
38. **One pattern instance cannot differ.** The picture frame's rails needed a subclass to vary one of them.
    - **Fix:** a per-instance override on a pattern (`rails[2].set(...)`), or a documented subclass idiom.
    - **Status:** **Fixed** by idiom in M2d Task 8 (commit 9e5e1cf): the features reference's Idioms section has the subclass for the one instance that differs; a per-instance override (`rails[2].set(...)`) is deferred to Later (no second case).
39. **No stability or measured-value check in `check()`.** The bookshelf's "must not wobble" is prose plus a manual `measure`; nothing checks flat feet or a centre of mass over the support.
    - **Fix:** checks that take a measured value (`check(measure(...) < x)`), and a stability check with the support polygon.
    - **Status:** **Deferred** to M8a and M8b (centre of mass, then load cases and checks; M8 in the analysis's numbering): a stability check needs the support polygon and the mass properties; `measure` and a `check()` state it meanwhile.
    - Slat bed (merged, 2026-10-03): slat, rail and beam sag written as `5wL^4/384EI` by hand (both attempts).
40. **A loft built before the body it joins is refused, so build order matters.** The Gridfinity bin failed until the feet came after the body.
    - **Fix:** say it in the `Loft` help, or order the joins by dependency.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the `Loft` help says features join in the order `build()` assigns them, and a fuse that touches nothing yet says to assign the connecting feature first.
41. **`aicad measure` takes one expression per call.** The bookshelf's check went through many calls.
    - **Fix:** several expressions per call, one result each.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `aicad measure FILE EXPR [EXPR ...]` and the MCP `measure` tool's `expr: str | list[str]`: one build, a line (a reply) each, a bad expression its own line.
42. **`min_wall` is project-wide.** A standard's deliberately thin feature (the Gridfinity lip's 0.7mm wall) relaxes it for every part in the project.
    - **Fix:** a per-part or per-feature `min_wall` override.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `min_wall(t, on=feature)` checks only that feature's walls, and a plain `min_wall()` of the part leaves them to it; `allow("thin-wall", on=...)` narrows the lint (M2d Task 3).
43. **The headroom check is one number.** Nothing checks the components against the lid's lip footprint, so a tall part under the lip passes.
    - **Fix:** a headroom check over a footprint (the lip's inner outline), not one height.
    - **Status:** **Deferred** to Later: modelling the components as an envelope part and checking `no_interference` with the lid (taught by `housing-electronics`) answers a tall part under the lip without a new check; a footprint headroom check waits for a second case (M2d Task 8).

**About the tasks** (not language friction):
- "30mm from the back" in the bookshelf task is ambiguous (to the hole's edge or its centre, to the back face or the back panel's inside). The "four shelves" task did not say whether the top counts, and the controller overruled the miss. Say it in the task.
- The knob task can be satisfied by copying `examples/knob`, and the enclosure task is now close to the guide's worked example. Both are weak evidence of independent design, so neither should count as a fresh sample.

## 2026-10-02: M2d Task 1 review (booleans between parts)

44. **A tool wholly inside its target leaves an internal void, silently.** `Cut(self.side, by=self.core)` with `core` inside `side` builds one solid with a closed cavity (spec §3.1: accepted as asked, tested in `tests/kernel/test_m2d_cut.py`). Nothing says the cavity cannot be made: no tool reaches it from outside, so no process can cut it, and an fdm print would need it sealed on purpose.
    - **Fix:** a candidate lint (an assembly cut that leaves a void: the cut body has more than one shell), warning for every process except where a void is intended.
    - **Status:** **Fixed in M2d (final review, commit f7511a6)**: the warning `internal-void` (every process, allowable on the cut: an intended void is legitimate) fires when a cut leaves its target with more shells than its own body had, named on the cut, measured the void's volume. It was deferred to M3a in M2d Task 8; the final review found it a silent wrong result (a screw `Tool` modelled inside a slab) and the controller ruled it fixed now. M3a's resin drain-hole lint can build on it.

## 2026-10-02: M2d proof loop, round 1 (docs/superpowers/practice/m2d/round-1)

The friction the ten round-1 reports name (`round-1/SCORES.md`, "Friction named"), in its order. Those fixed by the round 1 revisions say so; the rest go to Task 8, the friction sweep.

45. **`render --section` overwrites the plain view** (M2 item 1, recurring).
    - Round 2: again in eight of the ten reports, with which view shows the cut face and what `--flip` does.
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf), with 22: the section's own file name, and which view shows the cut (every view looks at the cut face); `--flip`'s help says what it does.
46. **Assembly sections show the uncut side without `--flip`; a plane that misses returns an empty image silently.**
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): each view removes the half on its camera's side, so every view (front, left, iso alike) looks at the cut; `--flip` removes the other half; a plane that misses every body is `bad-render-args` naming their extent and an offset that cuts.
47. **No M2.5 hardware; the `Bolt`/`Insert` constructors are undocumented (both enclosure agents introspected them); `clearance()` refuses a custom bolt.**
    - **Fix:** `M2_5` and `M2_5_HEATSET` in the catalog (ISO 4762, ISO 4032, ISO 273; the insert typical); `aicad catalog` shows the `Bolt(...)` and `Insert(...)` constructors under any bolt or insert and under no match; `clearance()` takes a custom bolt's `clearances=`, or the catalog bolt's of the same `d`.
    - **Status:** fixed in M2d (round 1 revisions).
48. **No woodwork hardware** (screws, anchors, hinges, stays).
    - Round 2 (merged: hinge sizing for a 12mm edge; a hinge part or kit call wanted by both toy boxes; wood screws not in the catalog, shelf_bracket-1).
    - **Fix (hinges):** `wood.butt_hinge(back, lid)` places `ButtHinge` parts and cuts their mortises, open through the back's outside face; its defaults are a narrow 50mm hinge (12mm leaves, 1.5mm thick, a 4mm knuckle) and it refuses a leaf wider than the edge; `making-joints` gives the sizing.
    - **Status:** **Deferred** (what is left) to M7a (Hardware and fasteners: fastener families and `fasten()`): wood screws, plasterboard anchors and lid stays are catalog items with their own data; meanwhile `mounting-and-bracing` and `fitting-parts` say to name them and size the hole from a custom `Bolt(...)` (M2d Task 8 (commit 6b0f776)). Hinges are fixed in M2d (round 2 revisions).
49. **`abs()` on a Quantity raises TypeError** (three reports, in a `check()`).
    - **Fix:** `Quantity.__abs__`.
    - **Status:** fixed in M2d (round 1 revisions).
50. **The Plug's pointed roof height is undocumented** (both enclosures hit the lid).
    - **Fix:** the `Plug` docstring and `housing-electronics` say a counterbore's roof rises half the overmold's width above its top (USB_C: 6.5mm, its apex about 10mm above the socket's centre).
    - **Status:** fixed in M2d (round 1 revisions).
51. **`wood.rebate(a, b)` direction undocumented.**
    - **Fix:** its docstring and `making-joints` say `a` gets the step and keeps its length, `b` is shortened.
    - **Status:** fixed in M2d (round 1 revisions).
52. **No rail idiom at a side's front edge.**
    - **Fix:** `making-joints`: a front rail flush with a side's front edge is a rebate, set back a dado; the jar-lift rule.
    - **Status:** fixed in M2d (round 1 revisions).
53. **`unused-port` on loaded world-facing ports** (three reports).
    - **Fix:** a port that states `load=` is an interface to the world by intent and is never reported.
    - **Status:** fixed in M2d (round 1 revisions).
54. **No French cleat in the kit or examples.**
    - Round 2 (merged): the cabinet strip's turned-over profile, its screws and where the wall strip's holes go are not given (spice_rack-1, -2).
    - **Status:** **Deferred** to Later (the next wood-kit pass, with the stopped dado and the sliding lid): `wood.french_cleat` and a two-strip example; `mounting-and-bracing` gives the profile, both strips' ports and loads, a `gap()` between the bevels and a context wall's load (M2d Task 8).
55. **`bool`/`tuple` params are refused with no list of the allowed types.**
    - Round 2: again (sliding_box-1, storage_box-1: a subclass instead of a `bool` param).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the refusal says a parameter is annotated `Length`, `Angle` or a catalog type and that `grooved: bool` is a plain class attribute, with the subclass to vary it; `bool` and `int` params themselves are deferred to Later (a param type reaches overrides, the tree and `compare`).
    - Slat bed (merged, 2026-10-03): a `bolted: bool` and a `centre_beam` flag (both attempts).
56. **`fitting-parts` is listed for a non-Plug `Tool`.**
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `fitting-parts` matches `approach_tools` (a tool with an `approach`: a plug), not any `Tool`.
57. **`designing-an-object/loads` is unclear for hole-pattern ports** (which refuse `load=`).
    - **Fix:** the skill says to state the load on a face port at the same interface.
    - **Status:** fixed in M2d (round 1 revisions).
58. **A bad measure path prints a bare caret.**
    - **Fix:** the caret line names the error's code and what was not understood (`^ unknown-path: enclosure.lid.nope`).
    - **Status:** fixed in M2d (round 1 revisions).
59. **The 15mm top-screw rule against screw-head clearance.**
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the skill says the head's clearance wins over the 15mm (typical), how to check both, and the `wall-fixing` item says so.
60. **No worked joint-offset sign in `help frames`.**
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help frames` has a worked joint (the offset's three values in a's frame, b turned about the shared v), checked by `tests/test_m2d_friction.py`.
61. **The default views hide brackets under a shelf** (no view from below).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `from+x-y-z` (an iso from below) and `bottom`, named in `render --help`.

## 2026-10-02: M2d proof loop, round 2 (docs/superpowers/practice/m2d/round-2)

The 26 friction items of `round-2/SCORES.md` ("New friction"), in its order. Two are merged into round-1 entries (hinge sizing for a 12mm edge into 48; the cleat's cabinet strip and screws into 54), so 24 are numbered here. Those fixed by the round 2 revisions say so; the rest go to Task 8, the friction sweep.

62. **`no_interference` refuses a `Tool`**, though `housing-electronics` prescribes `no_interference(lid, plug)` (both enclosures).
    - **Fix:** `no_interference` accepts a `Tool` and checks its envelope; `fits` and `gap` still refuse one.
    - **Status:** fixed in M2d (round 2 revisions).
63. **The `load=` direction for a board on standoffs**: the skill said "down" on the board's underside, which fires `load-on-brace` (enclosure-2).
    - **Fix:** `designing-an-object` and `mounting-and-bracing` say `load=` points into the face, the force the mating part puts on it: the board's underside "up", or the case's standoff tops "down".
    - **Status:** fixed in M2d (round 2 revisions).
64. **`load-across-layers` misfires on a ring rim or a datum seat pressed toward the bed** (two allows in enclosure-2).
    - **Fix:** the column grid is confined to the face itself (refined until 81 points lie on it), a slot or opening bridged on the way down counts, and a datum port is read by the faces lying in its plane.
    - **Status:** fixed in M2d (round 2 revisions).
65. **A custom `Bolt` as port hardware does not list `fitting-parts`**; a catalog bolt does (shelf_bracket-1).
    - **Fix:** the tree records each port's `hardware_kind`, and skill matching reads it.
    - **Status:** fixed in M2d (round 2 revisions).
66. **`unused-port` on a hole-pattern port whose screws are bought in** (shelf_bracket-1, -2; spice_rack-2): the skills say to give the port its hardware, then the info fires on exactly that port.
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): a hole-pattern port given its `hardware=` is never an `unused-port` (its screws bought in, for the bill of materials).
67. **`Shell` inner faces are not measurable paths** (`case.cavity.inner(x)` is `bad-expression` in `aicad measure`); a port is needed (enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `measure` names the bracket form of a derived face (`case.cavity.inner[case.body.front]`), and the skills show porting `self.cavity.inner(...)`.
68. **`joint()` turns the moving part over, undocumented**: a lid's `+x` face lands at `-x` (enclosure-1; see 60).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help frames`' worked joint says b turns about the shared v (a lid modelled lip-up lands upside down, its +x face at -x) and to measure which face is where.
69. **`Plug(point=)` is capped at half the tip's width**, and the counterbore text gives no accepted `Plug(...)` line (enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the refusal gives the accepted line (`Plug(connector=USB_C, point=4.425*mm) is the most it takes`), and `housing-electronics` and the features reference give `Plug(connector=USB_C, point=USB_C.tip_w/2 + 0.3*mm, counterbore=USB_C.tip_length)`.
70. **No guidance for corner bosses when the socket is on a short edge** (enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `housing-electronics` says where the bosses go when a socket sits at a short edge (beside the long edges, or through the board's holes).
71. **Nothing ties the lid's screw pattern to the bosses' inserts** but shared arithmetic (enclosure-2).
    - **Status:** **Fixed** by idiom in M2d Task 8 (commit 6b0f776): `housing-electronics` computes the screw positions once for both patterns and measures one lid hole against its insert; a joint that holds two hole patterns coaxial is deferred to M7a (`fasten()`).
72. **One part on two supports**: two brackets under one shelf took an anchor swap and offsets found by measuring (shelf_bracket-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): a second joint's refusal names the two-supports idiom (joint to one, place the other support on the part, `gap()` the second contact), and `mounting-and-bracing` gives it.
73. **The user's layout against a rule of thumb**: the skills do not say which wins (an end overhang of half the span; shelf_bracket-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `designing-an-object` and `mounting-and-bracing` say the user's numbers win: model them, no `check()` that fails against them, state the departure and offer the convention via `aicad compare`.
74. **`clearance()` under `[fits]` is not shown**: `aicad catalog M5` gives the catalog's hole, not the project's (shelf_bracket-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad catalog` says whose `[fits]` its hole sizes include (a project's own, or aicad's defaults when no project is found), and `fitting-parts` explains `clearance()` under `[fits]`.
75. **Birch plywood naming**: whether to use the built-in `plywood` or define `birch`, and whether `birch_plywood` matches `making-joints` (sliding_box-1, -2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `making-joints` says to use the built-in `plywood` or define `[materials.birch_plywood]` (about 0.7g/cm³, typical), and lists `birch_plywood` in its match.
76. **`gap()` to a grooved wall's inside face measures to the groove's edge**, unstated (sliding_box-1, -2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `making-joints` and `aicad help frames` say `gap()` reads the nearest points (a groove's lip), to check where it landed and to port the groove's face meant.
77. **`mounting-and-bracing` is listed for any `load=`**: a floor-standing box answers eight not-applicable items (sliding_box-2, storage_box-1, -2, enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `mounting-and-bracing` matches `wall_loads` (a load across its face: a part hung on a wall, the evaluated tree's `load_across`), not any `load=`.
78. **The lid items are listed regardless of the lid's kind** (storage_box-2: the sliding-lid item for a hinged lid).
    - **Fix:** `making-joints`' `sliding-lid` and `hinged-lid` items open "For a sliding lid:" / "For a hinged lid:" and each says it does not apply to the other kind (the matcher cannot tell a sliding lid's groove from a bottom's).
    - **Status:** fixed in M2d (round 2 revisions).
79. **`allow()` must be in the owning part**, found only from the error (spice_rack-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help lints` and the refusal say the allow goes in the part that owns what it names (naming it), and an assembly may now allow a child's lints with `on=self.child`.
80. **`.on()` leaves a child's port unused**: 21 `unused-port` infos until the jars were jointed instead (spice_rack-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the `unused-port` of a part placed with `.on()` says `joint(<the port it sits on>, <this port>, offset=...)` places it by the port.
81. **No stopped dado** in the kit (spice_rack-2).
    - **Status:** **Deferred** to Later (the next wood-kit pass): `wood.dado(stopped=)` needs a meeting region bounded short of an edge and its own rule (how far it stops); the through dado set back from the front edge, or a rebated front rail, serves meanwhile (M2d Task 8).
82. **No `angle()` measure, and `meeting()` is unknown to `aicad measure`** (spice_rack-2: a 45deg bevel checked by its area).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `angle(a, b)` has measured since M1d but was not listed; `measure`'s help and the MCP tool now list every function, and `meeting()` is named as a path (`box.fl_meeting.volume`).
83. **No joint between a hole pattern and a board's edge**: the cabinet strip's screws were placed by arithmetic (spice_rack-2).
    - **Status:** **Deferred** to M7a (`fasten()`: a hole pattern fastened to what it fixes, which also gives the screws' positions to a check): a joint between a hole pattern and a board's edge is a new joint kind; a `check()` of the screws' height against the board's states it meanwhile (M2d Task 8).
84. **Whether a rail on a loaded shelf should fire `port-obstructed`** is unstated (spice_rack-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help lints` says another part standing on a face (a rail at a loaded shelf's edge, the jars) is never an obstruction: `port-obstructed` reads the port's own part only.
85. **Pattern instance order on a turned board, and `gap()` between faces facing away**, undocumented (storage_box-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help frames` says a pattern's `[i]` counts in the part's own axes (measure `...[0].center` to find it) and that `gap()` reads the nearest distance whichever way the faces face.

## 2026-10-03: M2d proof loop, round 3 (docs/superpowers/practice/m2d/round-3)

The 29 friction items of `round-3/SCORES.md` ("New friction"), in its order. Twelve are merged into earlier entries: the user's numbers against a typical rule (73), no wood screw, cavity anchor or lid stay (48), one part on several supports (72), section renders: overwrite, which side, `--flip`, plane names (45, 46), `unused-port` on BOM hole patterns (66), no built-in birch plywood (75), where `gap()` lands in a groove (76), a `Quantity` refused by `math.hypot` (49), lid bosses at a 0.5mm USB end (70), `bool`/`int` params refused (55), no `wood.french_cleat` (54), a `check()` cannot read a measured bbox (39). The last item is split in three, so 19 are numbered here. Those fixed after the loop (its verdict stands as recorded) say so; the rest go to Task 8, the friction sweep.

86. **`making-joints` is listed for any pine part**, even a bought-in shelf board, and `mounting-and-bracing` for any `load=` (see 77) (shelf_bracket-2, enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `making-joints` needs two matching parts (`min_parts = 2`, or every part when there are fewer), and `mounting-and-bracing` a load across its face (77). Partly: a bought-in or context part (a pine shelf board on printed brackets, a wall stud) still counts toward `min_parts`, since nothing in a part marks it as not made (its process `none` is also a hand-made board's); two bought-in pine parts still list `making-joints`. A marker for parts that are not made is deferred to M7a (its `Hardware` node kind, which a bought-in part can become; a context part needs the same mark).
    - Slat bed (merged, 2026-10-03): the mattress, a context part, counts in mass and the part list (the scorer).
87. **`sls` has no lints or `min_wall()` default**, undocumented (shelf_bracket-1, -2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help lints` says which processes get which lints (sls has none yet) and that `min_wall()` with no argument reads `[fdm]`, so an sls part gives the service's wall: `min_wall(t)`; sls lints themselves are M3a's (process profiles).
88. **A `no-effect` error for an unplaced sketch names only bounds**: a profile missing its `.on(plane)` (shelf_bracket-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): the `no-effect` of a cut whose sketch has no `.on()` says its plane is the part's origin (z=0, n +z), with the direction it ran.
89. **`gap()` is not a measure function**; `distance()` is the way, undocumented (shelf_bracket-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `gap()` in `measure` is named a check, pointing to `distance(a, b)`; `measure`'s help says `distance` is what `gap()` reads.
90. **Offsetting a joint to a point on a face** (from its edge) needs hand arithmetic, first got wrong (shelf_bracket-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `aicad help frames` gives a point from a face's edge (`u = e - W/2`) with the worked joint.
91. **No sliding-lid example**: the lid sized from its groove by hand (sliding_box-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776) for the sizing: `making-joints` sizes a sliding lid from its grooves (width, length, thickness, height); `wood.sliding_lid` and a sliding-lid example are deferred to Later (the next wood-kit pass).
    - Re-run (merged, 2026-10-03): the lid sized by hand again (sliding_box).
92. **No lid-lip or groove heights in `making-joints`' `numbers.md`** (sliding_box-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `making-joints`' `numbers.md` gives a sliding lid's groove height and a lift-off lid's lip depth (typical).
93. **Sizing a bought-in board's holes**: nothing says what its mounting holes are sized from (enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `housing-electronics` says a board's own mounting holes come from its maker's drawing (a named constant with its source) and the case's from the screw.
94. **No non-tautological counterbore-reach check**: with a counterbore down to the mouth, the socket-to-outside `gap()` holds by construction (enclosure-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `housing-electronics` says `opening-too-small` is the reach check (no warning is the evidence) and what a `check()` should record instead.
95. **Whether a `Plug`'s params are readable** as attributes for a `check()` (`self.plug.counterbore`) (enclosure-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the features reference and `housing-electronics` say a `Plug`'s params read back in a `check()` (`self.plug.counterbore`).
96. **A feature at a height on a side wall**: a face's v runs from its middle, so vents at a height above the bed take `vent_at - height / 2` (enclosure-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf) and 6b0f776: the features reference's Idioms section and `aicad help frames` give `v = h - H/2` for a feature h above the floor of a wall H tall, or a datum level.
97. **Recessing lid screw heads**: no counterbore or countersink guidance for a head on a 2mm plate (enclosure-2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `fitting-parts` and `housing-electronics` give the counterbore as two `Holes` and when a plate is too thin for it; `Holes(counterbore=)` as one option is deferred to M6a (the hole vocabulary).
98. **`gap()` on a child's feature face needs a port** (spice_rack-1: a port on each cleat bevel).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the cleat item says no *load* on a bevel (a port for a `gap()` is fine), and `measure`'s `gap()` hint says `distance()` takes a child's face by its path.
99. **The iso view shows the back of a wall-hung rack**: the jars show only in `front` and a section (spice_rack-1; see 26, 61).
    - **Status:** **Fixed** in M2d Task 8 (commit 9e5e1cf): `from+x-y+z` is an iso that sees the front, and `render --help` says which way each view looks.
100. **Whether a free-standing box should state loads**: doing so lists `mounting-and-bracing`'s not-applicable items, and a wall has no port on its bottom edge (sliding_box-1, storage_box-1, -2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): a box's loads square into their faces no longer list `mounting-and-bracing` (77), and `designing-an-object` says a free-standing object need not state any.
101. **`butt_hinge` knuckles stand in the bbox** (the box measures 404mm deep), **and the hinge inset is not queryable** (storage_box-1, -2).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): the features reference says the knuckles count in `bbox()`, a hinge's place is `bbox(box.h_hinge_0)` and `inspect box.h` shows the inset; a `bbox` that leaves hardware out is deferred to M7a (hardware nodes).
102. **`load-unsupported` exempts "down" payload faces**: a bracket arm lowered 10mm clear of its shelf is not flagged (the scorer's probe of shelf_bracket-1).
    - **Fix:** a payload face nothing bears on warns when a part meant to rest on it stands clear: one jointed or placed on its port, or another part's loaded face facing it, over it by less than the payload part's own extent along the normal, the nearest material there (`measured` the gap).
    - **Status:** fixed in M2d (post-loop).
103. **Nothing flags an unstated load**: enclosure-2 stated no load where its board sits on its standoffs, following the `housing-electronics` example (`sensor_box`), which stated none (the round's one miss).
    - **Fix:** the lint `load-unstated` (a joint by a hardware hole pattern with no loaded face port of either part where they touch); the example, its steps and the `standoffs` item state the board's load (its underside `load="up"`, or the standoff tops `load="down"`); `examples/enclosure` states it too.
    - **Status:** fixed in M2d (post-loop).
104. **No rule for a context part's load sign** (a plasterboard wall's front face holding brackets up, shelf_bracket-1).
    - **Status:** **Fixed** in M2d Task 8 (commit 6b0f776): `designing-an-object` and `mounting-and-bracing` give a context part's load (the force the object puts on it: a wall a bracket hangs on, `"down"`), or none.

## 2026-10-03: M2d twelve-part re-run (docs/superpowers/practice/m2d/rerun)

The scorer's de-duplicated friction (`rerun/SCORES.md`), with the three practice reports'. Four are merged into earlier entries: no `sqrt`, `tan` or areas on lengths (11), no text for the hex organizer's labels (33), standard values from memory for a D's flat (32), no `wood.sliding_lid` (91). 23 are numbered here. The run's verdict stands as scored; fixes made after it say so.

105. **`arc_to(center=)`'s default direction is undocumented**: an inside arc came out the long way until `ccw=False` (wall_hook).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66): the features reference, the README and `arc_to`'s docstring say `center=` sweeps counterclockwise by default, so a clockwise arc about its centre comes out the long way, with the example and `ccw=False`; `radius=` always takes the short arc.
106. **A face's (u, v) starts at its centroid**, not the middle of its outline: a seat landed 15mm low on a filleted silhouette and a hole 13mm off on an arm (pillow_block, shelf_bracket; a rim port moved with the bosses, enclosure).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66): `aicad help frames` opens with where a face's (u, v) starts, an L-plate's centroid against its bounding box, and the remedies (measure `...center` first, or a `Datum.frame` at a known point).
107. **A structural option cannot be made by `-o`**: only `Length`, `Angle` and catalog params are overridable (`-o corner=finger` is `unknown-param`), and a feature sized to nothing is `no-effect` (shelf_bracket, pillow_block, picture_frame, sliding_box; see 55).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66) for the docs: `aicad compare`'s help, the MCP tool and `designing-an-object` say what `-o` overrides and that a different structure is a subclass in a second file, kept out of `parts/` when it cannot build. Overriding a plain class attribute is deferred with `bool`/`int` params (55).
108. **`making-joints` said to cut a frame's rebate in each rail, which `wood.mitre` then refuses** ("not a box ... it has no half") (picture_frame).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66): `making-joints`' decisions mitre the plain rails first, then cut the rebate in all four with one `Tool` (`Cut(rail, by=self.opening)`), so it runs continuous round the corners.
109. **The base-shelf skirt rule read "10 to 20mm"**: a user's 100mm base height forces a 78mm skirt (bookshelf).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66): "at least 10mm (typical)" in `making-joints`' item, table, `numbers.md` and decisions, which say a taller skirt only adds material under the housing.
110. **No worked setups paragraph in `machining-parts`**: one describes a clamping that blocks its own cuts (pillow_block, the scorer).
    - **Status:** **Fixed** in M2d Task 9 (commit de1aa66): `machining-parts`' decisions work a pillow block's two setups (faces clamped, the datum, why no cut runs through a clamp), and step 1 points to it.
111. **The Gridfinity stacking lip's steps were listed in reverse, and its place not given**: the lip's upright at the foot's inset, so stacked bins nest with no clearance (gridfinity_bin: the run's miss).
    - **Status:** **Fixed** in M2d Task 9 (commit 562dbc1): `working-to-a-standard`'s `numbers.md` and decisions give the lip from its sharp top edge on the wall's outside face, inward and down, 1.9mm at 45deg, 1.8mm upright, 0.7mm at 45deg, its upright 0.25mm outside the foot's, from gridfinity-rebuilt's `STACKING_LIP_LINE`. A two-foot example is deferred with the catalog tables (32).
112. **No weld-neck hub sizes**: the skill's table said the hub was in `numbers.md`, which had none, so the hub came from memory, wrong (pipe_flange: the run's miss).
    - **Status:** **Fixed** in M2d Task 9 (commit 562dbc1): an EN 1092-1 type 11 PN16 hub table (N1, S, H2, H3, R for DN15 to DN50) with its sources; the skill's table says ASME's hub is not tabled.
113. **Nothing measures an unbroken outside edge on a cnc part**, and `machining-parts/edges` did not name a turned part's raised face (pipe_flange: the run's miss).
    - **Status:** **Fixed** in M2d Task 9 (commit 562dbc1) for the item: `edges` names a turned part's rim, raised face and bore mouths. A cnc lint for sharp outside edges is deferred to M10a (the CNC lints, with 31; they read the process's tooling and edge-break settings).
114. **A profile left without `.on()` fails only later**, as a chamfer error on the misplaced solid (wall_hook; see 88 for a cut).
    - **Status:** **Deferred** to Later: a profile on the part's origin plane is valid and often meant, so a warning would misfire; `bbox` finds it, and 88's message covers the cut case.
115. **`feature-failed chamfer` names no edge, and one chamfer per statement** (a list is `bad-feature-args`) (cable_clip, pillow_block).
    - **Status:** **Deferred** to Later: OpenCascade's fillet builder reports the failure for the whole set, so naming the edge needs a retry per edge, a cost on every failed build; one attribute per chamfer keeps each named in the tree.
116. **No PETG strain allowance and no `[sls]` minimum wall** in the numbers (cable_clip, shelf_bracket; see 87).
    - **Status:** **Deferred** to M3a (process profiles: material and process data with sources, where a strain allowance and an sls wall belong); the agent states a typical value and its source in a `check()` meanwhile.
117. **Different-sized holes in a loop need `self.add(...)`** (hex_organizer).
    - **Status:** **Deferred** to M6a (the hole vocabulary, where a hole set of several sizes belongs); `self.add` with a name per size works meanwhile.
118. **Whether a press allowance applies to a D's flat** (knob; see 32).
    - **Status:** **Deferred** to Later (catalog tables of standard dimensions, 32): a D-shaft's flat tolerance is on the maker's drawing; `fit()` gives the allowance and the agent states which sizes take it.
119. **Whether `examples/knob`'s radius is the barrel or the overall** (knob).
    - **Status:** **Fixed** in M2d Task 9 (the re-run's report commit): the param's comment says it is the barrel's, the ribs standing 1mm proud.
120. **No weld-prep bevel feature, and no M12 in the catalog** (pipe_flange: a 37.5deg bevel drawn into the half-section; a custom `Bolt` for the 14mm hole).
    - **Status:** **Deferred** to M7a (fastener families: M6 to M16 bolts with their clearances); the bevel to Later (an edge chamfer at a stated angle and root face); drawing it into the half-section serves meanwhile.
    - Slat bed (merged, 2026-10-03): bed bolts, barrel nuts, wood screws and hook plates (both attempts).
121. **No `gap()` to the wall of a cut made in an assembly**: its faces include the floor (picture_frame).
    - **Status:** **Deferred** to Later: a cut's faces by direction (`cut_by[opening].face("-y")`) is a new reference kind, which needs §8.8's tests and fuzzing; `bbox` and `no_interference` state it meanwhile.
122. **`load-unsupported` misfires on a line contact** (a keyhole's round shank on a flat end), **and an assembly cannot `allow` on a child's port** (picture_frame).
    - **Status:** **Deferred** to M8b (load cases: contact found by distance, not area); a child's port in `allow(on=)` to Later (the allow scope rule); the child's own `allow(on=)`, with its reason, serves meanwhile.
    - Slat bed (merged, 2026-10-03): `allow` on one slat's port, and a check naming `slats[7].board.bottom` (both attempts).
123. **`wood.finger_joint` refuses boards of different heights**, so a finger-jointed sliding box cannot be written (sliding_box; see 91).
    - **Status:** **Deferred** to Later (the next wood-kit pass, with dovetails and `wood.sliding_lid`): fingers on a lowered front need a stopped joint; a rebate is plywood's convention anyway.
124. **`measure` refuses `.center` and `.diameter` on a feature and a part-pattern instance, and `.count` on a feature pattern** (bookshelf, enclosure, knob; the scorer).
    - **Status:** **Deferred** to Later: a feature's or instance's centre is a new reference kind (§8.8's tests); a face's `.center` and `bbox()` of the feature serve meanwhile.
    - Slat bed (merged, 2026-10-03): `.count` of a slat pattern, `.diameter` of a `Holes` feature (the scorer).
125. **A lid's screw positions need two lists and a turned flag**: u runs opposite ways on the plate and the lip (enclosure).
    - **Status:** **Deferred** to M7a (`fasten()`: screws placed from the hole pattern they fasten, on both parts at once).
126. **No in-plane distance** (a boss to a board's edge) (enclosure).
    - **Status:** **Deferred** to Later: a distance projected onto a plane is a new measure; two `bbox` readings serve meanwhile.
127. **No flush-socket example in `housing-electronics`** (enclosure: the socket flush with the board's edge, reached by a counterbore).
    - **Status:** **Deferred** to M3 (the guides' removal, when the skills' examples are reworked); the skill's steps give the counterbore and `Plug(counterbore=)` meanwhile.

## 2026-10-03: slat bed practice article (docs/superpowers/practice/bed)

The friction of the two attempts and the scorer (`bed/SCORES.md`, `REPORT-slat_bed-1.md`, `-2.md`), de-duplicated. Seven are merged into earlier entries:
- `bool`/`int`/`float` params (55);
- mirrored placement (19);
- an assembly's `allow` on a child's port, and `checks()` on a grandchild's face (122);
- `measure` on a part pattern's `.count` and a `Holes` feature's `.diameter` (124);
- a marker for a context part such as the mattress (86);
- bed bolts, barrel nuts, wood screws and hook plates in the catalog (120);
- a sag or span check (39).

18 are numbered here. The two coincident-face boolean failures are also catalogued as OCCT-038 and OCCT-039 (`occt-issues.md`).

128. **No bed or knock-down guidance**: no skill gives a mattress clearance, a stub tenon on a bolted rail, the nut pocket's side, slat fixing, or how deep the mattress sits (both attempts; the run's misses).
    - **Status:** **Deferred** to Later (the next wood-kit pass, with `wood.bed_bolt` and the mortise and tenon, 130): the knowledge should land with the kit calls that enforce it. The research is reconciled first: its ledger rule contradicted itself, and the stub tenon rests on few sources.
129. **`making-joints`' tenon numbers are for glued aprons** ("5 times its thickness or more"), and mislead for a locating tenon on a 3in post (both attempts).
    - **Status:** **Deferred** to Later (the next wood-kit pass, with 128): the tenon rows split into glued and knock-down when `wood.mortise_tenon` arrives.
130. **No mortise and tenon, round tenon or knock-down joint in the wood kit**, and no written-out example in a skill: both agents wrote twelve joints by hand with `meeting` and `Cut`, and each convention was theirs to get right.
    - **Status:** **Deferred** to Later (the next wood-kit pass, already in spec §10's M2d carry-overs: dovetails and mortise-and-tenon); `wood.bed_bolt` and `wood.hook_plate` join it.
131. **No fastening on a joint** (glued, screwed or bolted), so nothing lists what comes apart. Attempt 1's docstring said both "every tenon is glued" and "the bed bolts come apart".
    - **Status:** **Deferred** to M7a (`fasten()` and the `Hardware` node kind, where a joint's fastener is recorded and the loose pieces can be listed).
132. **`designing-an-object` read as leave to skip a fastener's holes** ("named in the bill of materials"): attempt 2 modelled no screw holes, so no slat was fixed (the run's miss).
    - **Status:** **Fixed** in commit a11998a: `designing-an-object`'s step 5 and decisions say a fastener the catalog lacks is still modelled as its holes, sized from a custom `Bolt` or `fit(d, "clearance")`, as well as named in the bill of materials.
133. **`fitting-parts` is listed only from `hardware=` ports**: attempt 2's `clearance()` inside a `Tool` never brought in its items, including `sliding-fit` for the mattress.
    - **Status:** **Deferred** to Later (a skill-matching pass that reads the fit helpers used, `clearance()`, `fit()` and `insert_hole()`, as matching evidence); a candidate inner-loop signal for 1e to measure.
134. **No lint for a joint cut through a turned section, or flush with a block's end** (attempt 2's foot posts: no square above the top rail).
    - **Status:** **Deferred** to Later: "a cut lies within a `Box` feature with a margin" is measurable but needs a rule for which features count as blocks; a candidate for 1e's study of the inner loop.
135. **No lint for a "screwed" joint with no hole** at that interface (attempt 2's slats).
    - **Status:** **Deferred** to M7a (`fasten()`: a joint's fastener with its holes, so a missing hole is a missing fastener).
136. **No automatic interference check against a context part** (attempt 1 checked the mattress's sides with `gap()` but not its ends).
    - **Status:** **Deferred** to M7a (a marker for a part that is not made, 86, which can also bring the check).
137. **`mounting-and-bracing` is listed for a free-standing bed**, from a load on a ledger's vertical face and hole-pattern ports: seven of eight items noise, and the list changed between a failed and a passing build.
    - **Status:** **Deferred** to Later (the skill-matching pass, 133): a load across a vertical face that rests on a part (a ledger glued to a rail) is not a wall mount; 77's fix covers square loads only.
138. **`inch` was importable but undocumented**, and which units `-o` takes was unstated (attempt 1 found it with `dir(aicad)`; attempt 2 defined its own).
    - **Status:** **Fixed** in commit a11998a: the README and `-o`'s help name `mm`, `cm` and `inch` (`in` in strings, `-o slat_t=1.5in`).
139. **`at_each` with 3-tuples on parts was undocumented**.
    - **Status:** **Fixed** in commit a11998a: the README's patterns bullet shows `at_each([(u, v, n), ...])` on a part.
140. **A full 360deg `Revolve` has no `start` role**: its faces are `side[0..n]`, found from the error (attempt 1).
    - **Status:** **Fixed** in commit a11998a: `aicad help features` and an idiom row say so, with a bun foot's bottom as `side[0]`.
141. **`clearance()` adds the printer's `[fits]` allowance to a drilled wood hole** unless the project sets `[fits] clearance = "0mm"`.
    - **Status:** **Fixed** in commit a11998a: `fitting-parts`' step 2 and decisions say a woodwork or machined project sets its own allowance.
142. **No `--hide PART` on `aicad render`**: a mattress hides the slats; attempt 1 rendered with `-o mattress_t=1mm`, and attempt 2 needed sections.
    - **Status:** **Deferred** to Later (render options): a context or chosen part left out of a view is a render flag; a thin override or a section serves meanwhile.
143. **A port on one instance of a pattern puts it on every instance**, so a gauge port gives eleven `unused-port` infos (attempt 2).
    - **Status:** **Deferred** to Later: a per-instance port is a new reference kind (§8.8's tests); a subclass for the one instance serves meanwhile.
144. **A `Tool` of separate solids is refused** ("does not touch the body"): a row of twelve holes needed a bar in the air to join them (attempt 2). The coincident-face boolean failures that drove it are OCCT-038 and OCCT-039.
    - **Status:** **Deferred** to Later: a `Tool` that is a compound of solids, or a pattern in `Cut(by=)`; one `Cut` per hole, or a joining bar, serves meanwhile.
145. **`arc_to(point, center=)` fails for a point not exactly on the circle** (a ball finial on a neck), and there is no turning profile helper (beads, coves, balls) (attempt 2).
    - **Status:** **Deferred** to Later (with G1's smooth curves in `Sketch.path`): a radius tolerance or a turning helper; computing the meeting point serves meanwhile.

## 2026-10-04: the 1e baseline (evals/runs/2026-10-04-baseline)

24 agent sessions over the 7 held-out and 5 modification tasks, each scored by a strict scorer that re-runs its evidence (spec 1e, Task 7). The headline is 12.5%, and none of the 14 held-out sessions succeed. The scorers marked 148 items no: 94 the author's, 54 missing guidance, none that aicad could not express. The entries below are the misses that recur. Skill and example text is frozen until the arms have run (plan, Global Constraints); what a review or a lint can catch goes into Tasks 8 to 10. *(1e close-out, 2026-10-05: none of Tasks 8 to 10 shipped, `evals/ADOPTION.md`; the items below now point to M2e, the findings' next round, or Later, each with its opportunity in `evals/findings/2026-10-05/FINDINGS.md`.)*

146. **`min_wall()` and `thin-wall` miss the thin places that features make** (13 sessions). Examples: a 0.8mm web between a USB counterbore and an inside recess (walls_2_4, both runs), 1.78mm between a fan's screw holes and its opening (fan_mount), 1.4mm between two micro-HDMI openings (pi_case), and a clearance hole breaking out of a collar's curved outside with 0mm of wall (shaft_collar). The lint reads the nominal wall, not the distance between two cuts.
    - **Status:** **Deferred** to M2f (the findings' next round: lints): 1e's adoption decision did not ship `aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`), whose `walls` and `webs` forms measured each hole's, insert's and boss's distance to the nearest outside face and other cut. A build-time lint for the thin places features make is FINDINGS' "Ligament thin-wall" (`evals/findings/2026-10-05/FINDINGS.md`), with the 1d carry-over on curved walls (main spec §10); the `webs` form on the `1e-arm-review` branch is a worked start.
147. **Carried pieces get no port and no `load=`** (`loads`, 11 sessions; `load-stated`, 5). Agents port only the outer interfaces: the slats' tops and the legs' feet, not the ledgers, rails, cleats or slat seats between them. A bore clamped on a shaft states nothing.
    - **Status:** **Deferred** to M2f (the findings' next round: lints and skills): `aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`) carried a form listing every placed part with no loaded port. The build-time fix is FINDINGS' "Load-unstated for every carried part" (fire `load-unstated` when a part rests in, sits on or passes through another), and the skill text (how to state a load on a bore) goes with "Loads template and sourced factors" (`evals/findings/2026-10-05/FINDINGS.md`).
148. **The roots of standoffs and bosses are never filleted** (`corners`, 10 sessions). The skill says to fillet the corners "the load bends", and no agent reads that as the root of a standoff or boss carrying a board or a screw.
    - **Status:** **Deferred** to M2f (the findings' next round: skill changes): `aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`) carried a form for an unfilleted root under a loaded or hardware port. The skill wording (the root of a standoff or boss is a corner the load bends) goes with M2e's skill changes; no `evals/findings/2026-10-05/FINDINGS.md` opportunity names it, since the fresh set has no standoff, and its "Snap-fit guide" (a root fillet measured on the model) is the nearest.
149. **Openings round a mating part are sized with a bare margin** (`from-mating-part`, 9 sessions). Examples: a socket recess as the socket plus 1mm, lid notches as the boss plus the lip's gap, a spool spigot as a bare 50mm in a 53mm hole, and a counterbore as the head plus 1mm.
    - **Status:** **Deferred** to M2f (the findings' next round: lints): `aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`) carried a form for a cut sized as a part dimension plus a literal. The lint for an opening with a bare size and no mating part is FINDINGS' "Openings sized from the mating part" (`evals/findings/2026-10-05/FINDINGS.md`); its `counterbore()` and `countersink()` helpers are M6a's hole vocabulary (`Holes(counterbore=)`, friction 97).
150. **The two skills disagree on a board in a case** (`sliding-fit`, 7 sessions). housing-electronics' `board-clearance` accepts a `check()` on parameters, while fitting-parts' `sliding-fit` asks for a `gap()` between face ports. Agents follow the weaker one.
    - **Status:** **Deferred** to M2f (the findings' next round: skill changes), since 1e kept skill text frozen until the arms ran and nothing shipped from them: the two skills should agree on `gap()` between face ports, with `no_interference`, as FINDINGS' "Mating parts as context envelopes" asks (`evals/findings/2026-10-05/FINDINGS.md`).
151. **Published standards go unrecognised and unsourced** (`standard`, 6 sessions). A 40mm fan's frame and hole square, pegboard's hole, pitch and board thickness (a hook sized for 1/8in board fails on 1/4in), and the USB-A, RJ45 and micro-HDMI plugs are all written "from memory". No build listed `working-to-a-standard`.
    - **Status:** **Deferred** (what is left) to M2f: the lint for an unsourced typical constant, and cards for fans, pegboard, connectors and boards. Fixed in M2e (2026-10-06): nine spec cards with sourced values and `follows()` rules; the `card-available` hint and the `working-to-a-standard` listing when a part file names a carded standard or follows a card; `aicad card` and the catalog naming the card. Earlier note: **Deferred** to M2e (the findings' next round): routing `working-to-a-standard` when a docstring, constant or hole pattern names a standard, and a lint for an unsourced typical constant, are FINDINGS' "Standards reach the agent" (`evals/findings/2026-10-05/FINDINGS.md`); the standards themselves as spec cards checked by `follows()`. A wider catalog of sourced fans, pegboard, connectors and boards stays Later, pending the user's OK.
152. **Facts misremembered about bought parts.** The Pi 4's USB and Ethernet layout was taken from the Pi 3 B+, the Pi 4's friction microSD socket was called push-push, a pan head's height was given as 4mm (ISO 7045 says 3.1mm), 2.5Nm was quoted for a steel 8.8 screw (the stainless figure), and ISO 4017 was used as a plain-shank bolt (it is threaded along its whole length).
    - **Status:** **Deferred** to Later, with the catalog proposal: sourced entries for bought parts carry their datasheet values.
153. **No screw-length rule.** An M2.5 × 8mm lid screw meets a 2.5mm plate and a 5mm blind insert hole, so it bottoms out 0.5mm before it clamps (walls_2_4-1). Nothing compares a screw's length with what it clamps plus the hole's depth.
    - **Status:** **Deferred** to M2f (the findings' next round: skill changes): `aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`) carried a form over hardware ports with a named length. The rule is FINDINGS' "Fastener far-end check" (`evals/findings/2026-10-05/FINDINGS.md`): a worked `check()` in fitting-parts, head seat + plate + mating part + engagement within the screw's length, measured on the model.
154. **Clamp collars miss the convention.** There is no back-cut opposite the slit (both shaft_collar runs), the counterbore runs out of the curved outside so the head has no whole seat, and the faces' squareness to the bore is never stated.
    - **Status:** **Deferred** to M2f (M2e close-out, 2026-10-06: none of M2e's nine cards covers a clamp collar, and the m2e set has no collar to measure one by). Earlier note: **Deferred** to M2e (the findings' next round: spec cards): a clamp collar's conventions (a back-cut opposite the slit, a whole seat for the head, faces square to the bore) are object knowledge, a candidate card or a note in machining-parts, by the pattern of FINDINGS' "Object knowledge: reference data and conventions" (`evals/findings/2026-10-05/FINDINGS.md`); no opportunity there names it, since the fresh set has no collar.
155. **Options compare an alternative the user ruled out** (`options`, 4 sessions). A set-screw collar was modelled against "not chew up the shaft", and a printed spindle against "nothing printed that wears", while the plausible alternative went unmodelled.
    - **Status:** **Deferred** to M2f (the findings' next round: skill changes): the reviewing skill (Task 10, d2fe63f, reverted by 11bf963: it did not ship, `evals/ADOPTION.md`) carried a walk of the intake against the options. The fix is FINDINGS' "Options include the convention" and "Intake asks what the words imply" (`evals/findings/2026-10-05/FINDINGS.md`): the conventional structure must be among the modelled options, and the comparison a different load path.
156. **Tall prints on small feet.** The pegboard holder stands 228mm on a 37 × 37mm L foot (about 6:1), with a brim recommended in the docstring. No lint or rule says how big a bed face must be to hold a part down.
    - **Status:** **Deferred** to Later (a height-to-foot lint), recorded for M3a's fdm rules: the bed-face rule names no ratio.
157. **The scorers found these by measuring, not reading.** Each miss above was seen only when a scorer ran `measure` between features or followed a part through its life (assembly path, screw path). The agents' own checks passed every time.
    - **Status:** **Deferred** to M2f (the findings' next round): the arms that told the agent to measure and walk the object like a scorer (`aicad review` (0f10bc5, the review arm, reverted by a1ed462: it did not ship, `evals/ADOPTION.md`), and the reviewing skill) did not help, so the measuring must happen in the build: FINDINGS' cross-task lints, "Show access and paths on the model", and spec cards whose rules `follows()` checks (`evals/findings/2026-10-05/FINDINGS.md`).
