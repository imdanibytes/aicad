# Friction log

Places where modelling with aicad was harder than the object. Each entry says what happened, what it cost, and the fix it points to. The AI evals (§8.5) should measure the same friction on agents that only see the MCP tools and the docs. Entries move into the spec (§10 or a milestone) once they are designed.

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

7. **The model's structure didn't follow the design intent.** A furniture maker (the user) would model four continuous posts, with the shelves fixed between them and each post tapering into a foot. aicad forced the opposite: shelves first, with legs stacked between them.
   - Continuous posts are possible today, with each shelf placed on a post's inner side face, but only by guessing that face's u/v directions (item 3).
   - Tapered feet are **not expressible**: there is no taper, draft, chamfer, loft or sketch + extrude/revolve.
   - **Fix:**
     - absolute placement (item 1), so the model can follow the design order;
     - new primitives: chamfer, taper/draft on a face, loft between two profiles, and sketch + extrude/revolve (already in §10 "Later").
   - **Priority:** high. "Taper the bottom of the leg" is an ordinary request an AI will get, and the vocabulary for it is missing.
   - **Fixed** in M2a (continuous posts, shelves on datum levels, absolute placement) and M2b Task 9 (the taper): each post is `Extrude` + `Split` at the knee + `Draft` of its +u and +v lower pieces, turned so those faces face the middle (`tests/fixtures/projects/m2a_bookshelf`, `tests/test_m2b_bookshelf.py`, renders `docs/images/m2b/bookshelf-*.png`, `post-foot-*.png`).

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

What was easy:
- Params and a `build()` loop read like the object.
- The first build had the right overall size.
- `measure` (gaps, mass), `query` (the hole's centre) and `render` (section views) each answered one question without guessing.
- The back panel and the cord hole were each one or two edits and built first time.

## 2026-09-30: M2b practice parts and the 1:8 wheelset (tests/fixtures/projects/m2b_practice, m2b_wheelset)

The Gridfinity bin, control knob, pipe flange and picture frame (M2b Task 8), and the 1:8 wheelset showcase. Each is now in its conventional design: 45deg stepped foot, revolved knob with polar ribs, tapered hub with a chamfered bore, four mitred rails as parts. These points slowed it down.

9. **Every revolve starts with the same line, `Datum.frame(normal="-y")`.** The knob, the wheel and the axle each needed a plane through the axis with u radial and v along the axis. That frame's u and v are only in the `aicad help features` table.
   - **Fix:** a named spelling for "the plane through this axis" (`Datum.axial("z")`), or a `Revolve` example in the help that starts from it.
10. **An arc given by its end point and radius needs exact trigonometry when its centre matters.** The rail's crown must be centred on the rail's axis. The first try placed its end with the usual parabolic sag (`x²/2R`). That put the centre 8µm off the axis. The mirror then kept two crown arcs, and the wheel's tread overlapped the crown by 2e-5 mm³, so `no_interference` failed. The fix was `R·(1 − cos(asin(x/R)))`.
    - **Fix:** `arc_to(p, centre=c)`, so the author states the centre and `p` only needs to lie on the circle (or is projected onto it).
11. **A length times a length is `unit-mismatch`.** The crown's sag `x²/2R` had to be written `x * (x / R) / 2`, and `sqrt` meant going through angles.
    - **Fix:** area quantities (mm²) in arithmetic, or at least a hint in the message ("divide one by the other first").
12. **`fit()` takes only a catalog `Bearing`.** A wheel pressed onto an axle seat is the same fit as a bearing in a housing, but `fit(24*mm, "press")` does not exist. So the wheelset carries its own `press` parameter, which duplicates the project's `[fits]` press allowance that the fit coupon calibrates.
    - **Fix:** `fit(diameter, mode)` for a plain shaft or bore, reading the project's `[fits]`.
    - **Fixed** in M2b Task 8 fix round 1: `fit(24*mm, "press")` is the seat plus `[fits] press`, keyed on `fits` like the bearing form. The wheel bores use it, and the project's `[fits] press` is a placeholder until the M3a coupon calibrates it.
13. **No check says "these two are meant to interfere".** `fits()` checks containment, and `no_interference(wheel, axle)` fails by design on a press fit. The wheelset checks the numbers with `check()` instead, which never looks at the geometry.
    - **Fix:** `press_fit(a, b, on=...)`: the overlap is the ring the bore and seat share, within the fit's allowance, and nothing else.
    - The same gap blocked the display's "each flange runs inside its railhead", a distance between two parts' faces. That one is **fixed** in M2b Task 8 fix round 1 by `gap(a, b, at_least=, at_most=)` between face ports; the press fit itself is still a numeric `check()`.
14. **A face's size is only measurable when the face is curved.** `pipe_flange.hub.end.diameter` is `not-measurable`, because the hub's end is a flat annulus. The tapered hub's end diameter is its defining dimension, so the test measures `bbox(pipe_flange.hub.end)` instead.
    - **Fix:** `diameter` and `radius` of a planar face bounded by circles give its outer circle.
15. **A pattern instance has no `bbox`.** `bbox(control_knob.ribs[0])` is `not-measurable` and asks for a face, so the test uses `bbox(control_knob.ribs[0].side)`.
    - **Fix:** the bbox of a feature or an instance is the bbox of all its faces.
16. **A parameter and a feature cannot share a name.** A flange's `hub` (its diameter) and its `self.hub` (the feature) collide as `duplicate-name`, and so do `bore` and `self.bore`. The message was clear, and the fix was renaming the parameters to `hub_diameter` and `bore_diameter`. It is a natural first spelling, though.
    - **Fix:** a hint in the message: "name the size `hub_diameter`".
17. **Shell-last hollows the Gridfinity foot too.** The conventional bin is solid from the bed to a floor above the foot. One `Shell` opening the top, run last as Shell requires, gives a 1.2mm skin following the chamfers instead. A solid foot through `Shell` would need the body built and shelled first, then the foot stacked down from its underside, inverting both the build order and the taper signs.
    - **Worked around** (M2b Task 8 fix round 1): the bin has no `Shell`. One pocket, `Extrude(Sketch.rect(...).on(body.top), height - foot - floor, cut=True)`, stops a 2mm floor above the foot, so the foot and floor are solid. It reads well, but it means knowing that a pocket, not a shell, is the idiom for "hollow the body above a solid base".
    - The stacking lip (an inward 45deg profile at the rim, for the bin above) is left out.
    - **Fix:** say so in the `Shell` guidance, or give `Shell` a way to keep a region solid (`Shell(top, t, keep_solid_below=datum)`).
18. **The model's frame is its print orientation.** A knob prints best top-down, but it is modelled bore-down, so its blind bore's roof is a `potential-overhang` (a bridge) as in M2a.
    - What exists: `self.allow("potential-overhang", reason=...)` accepts the warning with a reason, which the knob now does (the 6mm roof bridges). The project's `[fdm] print_direction` sets the build direction the overhang lint uses, but it is project-wide, so one part printed top-down cannot say so without flipping every part.
    - **Fix:** a per-part print orientation (`print_direction` on the part, or `print_on = "top"`) that the FDM lints use, separate from the modelling frame.

What was easy:
- Tapered extrudes read like the Gridfinity drawing, one line per step, and the lint agreed that 45deg is not an overhang.
- The picture frame is finally four parts: two part patterns of one `Rail`, turned into place. The mitres met first time and `no_interference` passed.
- `Sketch.path(...).mirror("v")` drew the 60E1 rail section from its drawing in ten steps. Each face's key (`side[crown]`, `side[gauge]`) made the gauge and contact measurements direct.
- A parent reading its children's parameters (`rail.crown`, `wheel.CONE`) let the display compute the contact height from the parts, not from copies of their numbers.

## 2026-10-01: M2c design guides (src/aicad/guides/woodwork-casework.md, fdm-enclosures.md)

Writing the guides' bookcase and board enclosure (M2c Task 5 and its fix round). Both build clean and read as the conventional designs. These points slowed it down.

19. **No mirror placement.** A bookcase's right side is the left side's mirror image: its back rebate must stay at the back once it faces inward, and a turn about z moves it to the front. The guide spells the pair as `RightSide(Side)` with a class constant `HAND = -1` that flips the rebate's offset. It works, but the text part tree shows `left` and `right` with the same parameters, so nothing says one is the other's mirror.
    - **Fix:** a mirror placement (`Side().at(x, 0*mm, mirror="x")`, or `.mirrored("yz")`), shown as such in the tree.
20. **`feature-failed: shell thickness=2mm failed` gives no cause.** A row of six 3mm-wide vents on a 6mm pitch, cut 3mm into a solid box before a 2mm `Shell`, fails with only that line. Cut 1.5mm deep (less than the wall), or one vent alone, it builds. The Shell offsets each pocket's faces too, and the offsets of neighbouring pockets collide; the message says none of that, so the fix (Shell first, then the cuts) came from trial and error.
    - **Fix:** name the faces whose offsets failed, and hint "a feature cut before the Shell runs deeper than the wall: cut it after the Shell".
21. **The overhang lint misses large round holes in an upright wall.** A 12mm `Holes` through a wall builds with no warning: the lint reads one normal per curved face, at its UV midpoint, which on a hole's cylinder is a side, not the roof. A 3mm round-topped slot, which prints fine, warns at "90deg". So the guide's rule (teardrop or pointed top above about 5mm) has to be applied by design, and the small slots' warnings are misfires.
    - **Fix:** sample a curved face's normals (or its upper edge) for the overhang lint, with a size threshold for small round tops.
