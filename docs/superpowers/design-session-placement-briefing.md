# Design session briefing: placement and vocabulary

**Status:** prepared for the design session; nothing here is decided.

**Inputs:**
- `friction-log.md`: the bookshelf, plus the enclosure from 1d.
- `practice/tier1/REPORT.md` and `practice/tier2/REPORT.md`: ten practice parts, modelled by agents that saw only the README, the examples and the CLI.
- `research/2026-09-27-modeling-paradigms.md`: Fusion, Onshape FeatureScript, build123d, CadQuery, SolidWorks and KCL, with three candidate designs (A: datums, B: profiles and operations, C: layout plus members).

## The evidence

Twelve objects were modelled: the bookshelf, the enclosure, five Tier 1 parts and five Tier 2 parts. **Every one builds and passes its checks.** The friction is in **expressing the conventional design**.

| Gap | Where it hit | Count |
|---|---|---|
| **No subtractive shapes other than round holes.** There is no pocket or cut of a box or profile, and no slot. Overlapping `Holes` fail with invalid-solid instead of merging. | T1 wall hook (countersink), cable clip (snap slot, left out), hex organizer (hex sockets), knob (D-flat); T2 shelf bracket and pillow block (slots as rows of holes), picture frame, sliding box (grooves built additively) | **8 of 10 practice parts** |
| **No profiles or operations.** There is no polygon, slot or D-shape, and no extrude, revolve, loft or taper. | T1 knob (revolve, ribs), gridfinity (stepped and tapered base), hook (curved arm), hex organizer; T2 flange (tapered hub), picture frame (mitres); bookshelf (tapered feet) | 7 |
| **Placement is only `.on(face)`.** There is no reference plane or height, no rotation or angle, and material only grows outward from a face. | bookshelf (16 leg segments), enclosure; T1 knob (can't place on a curved face); T2 frame (mitres), shelf bracket (gusset), flange | 6 |
| **Silent wrong geometry from orientation.** A guessed `top`/`bottom` or side gave a mirrored or offset shape with no error. | T1 cable clip, knob (height doubled); T2 picture frame (wrong side) | 3 |
| **`mate()` has no offset, and a Part can't be placed.** | enclosure (centre post), bookshelf (the back panel can't be its own plywood part); T2 picture frame (rails can't be four Parts), sliding box | 4 |
| **Patterns only by Python loops.** No blocker, but noisy trees. | T1 hex organizer, knob (16 ribs), gridfinity; bookshelf | 4 |
| **Undocumented roles.** `Holes` already has a `wall` role, but T2 didn't know it existed. | T2 flange/pillow block; T1 wall hook | 2 |
| **Structure follows the tool, not the material's conventions.** | bookshelf (segments instead of posts); T2 picture frame (one part instead of four rails) | 2 |

**Already addressed:**
- per-part process and material (merged);
- on branch `quick-wins`, under review:
  - face frames shown by `inspect` and documented, which mitigates the silent-orientation gap;
  - the fused-face hint;
  - `Chamfer`, which also covers countersinks through `hole.wall`.

**What the practice agents did not complain about:** params, `build()`, per-part process and material, `measure`, `render`, and the error messages. The core loop works.

## What this means for the candidates

The two biggest gaps, **subtractive shapes** and **profiles/operations**, are Candidate **B**'s vocabulary. Candidate A (datums) alone doesn't touch them. A fixes the third and fifth rows and is cheap, but by itself it would leave 8 of 10 practice parts still approximated.

**Recommendation:** make **A and B together** milestone 2, and ship C (layout and members, process kits) later as a library on top.

M2 would contain:
1. **The shared foundation (research §"Shared foundation"):**
   - `.on(face, offset, lift, turn)`;
   - `mate(..., offset=(u, v, n), turn, flip)`;
   - frame-valued ports;
   - hole-pattern ports, which replace the enclosure's centre post;
   - scoped world selectors (`feat.face(-z)`);
   - patterns (`.at_each`).
2. **Datums (A):** `Datum.offset(plane, h)` and `Datum.frame(...)`, placed from params, which is the most robust kind of reference.
3. **Profiles and operations (B):**
   - profiles: `Rect`, `Circle`, `Slot`, `Polygon` and `DShape`, each with named edges;
   - operations: `Extrude` (add or cut, `taper=`), `Revolve`, `Loft`;
   - faces named `start`, `end` and `side[edge]`, with `Box`/`Cylinder` kept as shorthands under their current role names;
   - a cut extrude is the generic pocket/slot/groove, which closes the top gap.
4. **Roles in the docs:** every feature's roles are listed in the README or in `aicad help features`, generated from `ROLES`.
5. **Design guides as MCP resources (problem 7):** cheap, and they can start with woodwork casework and FDM enclosures.

Each new reference kind (datum, profile edge to side, caps) gets the same M0-style reference tests and fuzzing as today's ops.

## The nine open questions, with a recommendation for each

1. **Absolute coordinates?**
   - *Recommend:* named datums first. Allow `Datum.at(x, y, z)` as an explicit escape hatch, so any coordinate still has a name.
   - An implicit `self.origin` (world XY) on every part: yes.
2. **Role naming?**
   - *Recommend:* operations use `start`/`end`/`side[edge]`, which stay true in any orientation. `Box`/`Cylinder` keep `top/bottom/...` as aliases.
   - Scoped world selectors cover the rest.
   - The silent-orientation evidence (3 parts) argues against placement-relative names as the primary scheme.
3. **Mate semantics?**
   - *Recommend:* the offset is in the anchor frame (as in Fusion and Onshape), plus pattern ports. No general multi-pair solver yet: it hides intent and can be ambiguous.
4. **Pattern ambiguity?**
   - *Recommend:* when a pattern mate has more than one valid orientation, fail with a clear `ambiguous-mate` that lists the `turn=` options. Never pick one silently; the silent-geometry evidence again.
5. **Furniture taper?**
   - *Recommend:* `Loft` in core. `Taper(faces="inner")` becomes an end treatment in the C kits.
   - Inner-faces taper is the canonical leg taper.
6. **Layout scope (C)?**
   - *Recommend:* per part. Children get shared dimensions through params, which keeps encapsulation.
   - Decide when C starts.
7. **Kits?**
   - *Recommend:* design guides as MCP resources now. Kits (`aicad.wood`, `aicad.sheet`) as a separate package later, not in core.
8. **Datums as ports?**
   - *Recommend:* only ports a part declares are visible to its parent. That keeps encapsulation, and a child can `port("level3", self.level3)`.
9. **Multi-body parts, or a board per Part?**
   - *Recommend:* each board is its own Part. Per-part materials already require this for a plywood back on a pine frame, and it enables cut lists and process-specific checks.
   - Make it cheap with Part patterns (`self.shelves = Shelf(...).at_each(levels)`) and mate offsets.

## A proposed session agenda

About 45 minutes:
1. Confirm the evidence and the recommendation: A+B as M2, C later.
2. Walk through the bookshelf and the enclosure written in A+B (research §Candidate A/B code). Does the code read the way you'd design the object?
3. Answer the nine questions. The recommendations above are defaults to accept or change.
4. Decide what goes before the evals: all of M2, or foundation plus datums plus cut-extrude first, as a smaller M2a.
5. Update the spec (§3, §5.2, §10) and write the M2 plan.

## Decisions (user, 2026-09-28)

1. **Origin datum.** Every part and every assembly has an origin datum at (0, 0, 0). Positions (`at=(x, y, z)`) are relative to it. Params keep coordinates meaningful, so no named-datums-only rule is needed.
2. **Role naming.** Operations use `start`/`end`/`side[edge]`. Box and Cylinder keep their names as aliases. Selectors are scoped world selectors.
3. **`mate` becomes `joint`** (Fusion's term). A joint positions two separate parts and never fuses them. It takes an offset in the anchor frame, plus `turn` and `flip`. Pattern ports are included. There is no general solver.
4. **Ambiguous pattern joints** fail with `ambiguous-joint`, which lists the `turn=` options.
5. **Taper.** The general, Fusion-style model replaces the `Taper(faces="inner")` idea:
   - select edges, then `Chamfer`/`Fillet` (these exist already);
   - select faces, then `Split` at a datum and `Draft` a piece by an angle (tapered legs);
   - profiles, then `Extrude(taper=)`, `Revolve`, `Loft`, with a cut mode.
   Open detail: how the pieces of a split face are named (e.g. `post1.front.below` / `.above`).
6. **Origins at every level.** Each part has its own origin; an assembly has an origin that its parts are placed and jointed relative to.
7. **Design guides** are MCP resources now. Kits come later as a separate package.
8. **Encapsulation.** A parent sees only the ports a child declares.
9. **`Part` vs `Assembly`.** A `Part` is one physical piece with one material and one process. An `Assembly` has no body of its own: it places and joints parts and sub-assemblies. The bookshelf becomes an assembly of posts, shelves and a back panel, which gives cut lists and per-piece materials.

**Next:** update the spec (§1, §3, §5.2, §6, §10) and write the M2 plan.
