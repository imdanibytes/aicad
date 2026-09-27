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
