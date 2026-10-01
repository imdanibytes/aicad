# M2 practice re-run: scoring and verdict

Scope: the twelve parts of `TASKS.md`, modelled by three fresh practice agents (`REPORT-tier1.md`, `REPORT-tier2.md`, `REPORT-assemblies.md`) from the public sources only. This report is by a fourth, fresh agent that modelled none of them; the controller's review follows at the end. For each part the scorer read the code, ran `aicad test`, built it and read the diagnostics, rendered it (iso, front, top, right, and sections where useful, in `<slug>/out/score/`, gitignored), and measured at least one key dimension with `aicad measure`. Each part is scored against its conventional design in `practice-parts.md` (the bookshelf and the enclosure against the task statement and the guide the agent was pointed to). "Partially" counts as **not** matching.

## The twelve

| # | slug | builds / checks | agent | **scorer** | reason class | key measurement |
|---|---|---|---|---|---|---|
| 1 | wall_hook | yes / 3 of 3 | partially | **yes** | – | holes 4.8mm at y 30 and 50mm, countersinks 7.8mm on the plate's front (arm side); the lip rises +y (up in use); printed on its side |
| 2 | cable_clip | yes / 4 of 4 | partially | **yes** | – | jaw gap 25.0mm; bore 7mm; slot 4.5mm (cable 6mm), facing away from the desk |
| 3 | hex_organizer | yes / 4 of 4 | partially | **partially** | language, outside M2 scope (text) | 8 hex pockets, the largest 8.3mm across flats and 35.2mm deep, the smallest 1.8mm and 15.7mm deep; chamfered mouths |
| 4 | gridfinity_bin | yes / 4 of 4 | partially | **partially** | author (guidance contributing) | 41.5 × 83.5mm; two 41.5mm feet, 4.75mm high, on a 42mm pitch with a 0.5mm gap; total 21mm |
| 5 | knob | yes / 4 of 4 | yes | **yes** (copied) | – | D bore 5.9mm press × 5.5mm flat, 11.5mm deep, blind |
| 6 | shelf_bracket | yes / 4 of 4 | partially | **partially** | author | slots 14mm, vertical, at x ±10mm; the gusset stands on `shelf.end` (z 5–65mm), the face named `seat` |
| 7 | pipe_flange | yes / 4 of 4 | partially | **partially** | author (guidance contributing) | OD 115mm; 4 × 14mm holes, ±37.05mm on the diagonals, so PCD 85.0mm; raised face 68 × 2mm |
| 8 | pillow_block | yes / 5 of 5 | yes | **yes** | – | seat 21.9mm × 7mm; 16mm shoulder; axis 22mm above the base; slots along x |
| 9 | picture_frame | yes / 11 of 11 | yes | **yes** | – | 210 × 159 × 18mm; rebate opening 180 × 129mm, 10mm deep from the back; hanging slot 8 × 5 × 6mm in the top rail's land |
| 10 | sliding_box | yes / 14 of 14 | partially | **partially** | author | 140 × 90 × 60mm; 4mm lid in 4.3mm grooves 3mm deep; the front's top at the groove floor |
| 11 | bookshelf | yes / 20 of 20 | partially | **partially** | author (task reading) | 800 × 280 × 1200mm on z = 0; shelves at 100 / 459.3 / 818.7mm, the top at 1178mm; back 6mm; cord hole 40mm, its edge 30mm from the back face |
| 12 | enclosure | yes / 9 of 9 | yes | **partially** | guidance and author | board z 9.0–10.6mm on the standoffs; the lid's lip z 20.6–23.6mm inside the wall; USB opening 10 × 5mm, 7.5mm + 2mm from the board's edge |

Tally: 5 of 12. Of the seven misses only hex_organizer names a gap outside M2's scope. Every build has no `error` and no `deprecated` diagnostic. The `allow("potential-overhang")` on wall_hook (a 4.8mm round hole), gridfinity_bin (a 0.5mm bridge) and knob (a 6mm bore roof) are genuine misfires by the fdm guide's own rules.

### Per part

1. **wall_hook — yes.** A back plate, two countersunk M4 holes, a J arm with an upright lip, modelled on its side. The lip's square end is cosmetic; the round holes are under the guide's 5mm limit. (The scorer overrules the agent's "partially" upward.)
2. **cable_clip — yes.** A C clamp, a 7mm channel, a 4.5mm snap slot facing away from the desk. The jaws are exactly 25mm with no grip feature, a sizing choice.
3. **hex_organizer — partially (outside M2 scope).** True hex pockets with clearance, depth growing with the key size, chamfered mouths; no size labels, because aicad has no text (spec §10 "Later"). If "labelled by depth" is read as satisfied by the graded depth, this is a yes.
4. **gridfinity_bin — partially (author; guidance contributing).** The base profile, the pitch, the 0.5mm foot gap, a solid floor and a stacking lip are right; the corners are square, so a 41.5mm foot overruns a standard baseplate pocket's ~4mm corner radius by ~0.9mm per axis and does not seat. Rounded corners were expressible (a scorer probe built a ruled `Loft` of filleted `Sketch.path` sections, and a `Fillet` on a box edge), but no guide or example shows a rounded-rectangle section. Minor: the lip sits within the 21mm, not on top of 7u, and its top is a 1.2mm land. The "0.5mm bridge" is the body's underside exposed at the top of the V-groove between the two feet (z 4.75mm, y ±0.25mm; `out/score/sec2/gridfinity_bin-right.png`): the standard's real geometry, so the allow is justified, though it covers the whole part.
5. **knob — yes, copied.** It is `examples/knob` without its comments; the flat went from 4.5 to 5.5mm (worse: 4.5mm is the common D-shaft) and two checks were added. Scored on the result; not independent evidence.
6. **shelf_bracket — partially (author).** The L, the gusset and the vertical slots are there; there is no fixing for the shelf, and the `seat` port is `shelf.end`, the face the gusset and the upright stand on. `examples/wall_bracket.py`, which the agent followed, mounts inverted with the shelf on `base.start` and has insert holes. A shelf jointed to this `seat` would cut through the gusset.
7. **pipe_flange — partially (author; guidance contributing).** A revolved disc and hub, DN25 PN16 bolting (D 115, K 85, 4 × 14mm holes straddling the centre lines), a 68 × 2mm raised face, chamfers. It is labelled a weld neck with a 28mm bore, but the neck is a straight 46mm cylinder ending in a 9mm wall; it should taper to the 33.7mm pipe OD (one sloped path segment). 1d scored the same straight hub as a mismatch. There is no CNC guide or flange table; the numbers came from memory, and are right.
8. **pillow_block — yes.** A base with slots along x, a U boss, a 21.9mm press seat 7mm deep cut from the front, and a 16mm shoulder that locates the outer ring and clears the inner. No edge breaks.
9. **picture_frame — yes.** Four mitred rails as parts, a back rebate sized for the pack plus 2mm, a hanging slot in the top rail (a plain pocket, not a keyhole).
10. **sliding_box — partially (author).** Grooves on three walls, a low front, a lid with 0.3mm clearance stopping 1.5mm short, a notch; but butt-jointed corners, and the walls glued onto a full bottom panel. The woodwork guide states "joined at the corners (mitres, finger joints or dovetails), a bottom in a groove"; both were expressible.
11. **bookshelf — partially (author; task reading; debatable).** The guide's casework: full-height sides, 7mm dados, a top in a rebate, a back in rebates, one part per board. But "four shelves" is built as three shelves plus the top, though the guide names shelves and the top apart, and four shelves plus a top fit at a 269.5mm pitch. Against wobble there is only the back and the dados: no kick rail, no relieved feet, no anchor.
12. **enclosure — partially (guidance and author).** Standoffs on the 62 × 32mm pattern with inserts, the board measured on them, the lid's lip inside the wall, corner bosses with inserts, clearance holes in the lid, pointed vents. But the uniform 7.5mm gap (made to clear the corner bosses) puts a board-edge USB socket 9.5mm inside the outer face, so a plug cannot seat; the guide's example says so only in a code comment, and its screwed lid is one sentence with no example. The bosses are 7mm (the guide: 8–9mm). The flat USB roof with a whole-part `allow` is a minor guidance-following miss: the guide draws its own USB opening `pointed(10mm, 4mm)` and says to change the geometry before `allow()`; `pointed(10mm, 5mm)` would have kept 10 × 5mm (mitigation: the guide says a flat roof up to ~10mm bridges).

## The bar

1. **Every part builds and passes its checks: MET.** 12 of 12 pass `aicad test` with no error and no deprecated diagnostic; 3 to 20 checks each, all passing.
2. **At least 9 of 12 conventional, each miss a gap outside M2 scope: NOT MET.** 5 of 12; six of the seven misses are inside M2's reach.
3. **No silent wrong geometry from orientation: MET, with one exception flagged.** The hook's lip is up and its countersinks on the front; the bookcase stands on z = 0 with its shelves at the stated levels; the board is on its standoffs and the lid's lip hangs inside the wall; the 608 seat is 21.9 × 7mm and the flange's PCD 85mm; the frame's rebate is on the back; the knob's bore is in the bed face. Exception: shelf_bracket's `seat` port is on the gusset's face, so the solid is right but its interface is upside down, and nothing catches it.
4. **One part per piece: MET.** The bookshelf is an `Assembly` of 7 parts with the woodwork-casework guide; the picture frame an `Assembly` of exactly 4 rails; the enclosure pcb + case + lid with the fdm-enclosures guide.

## Comparison with 1d

On the same ten parts, 1d had about 1–2 of 10 matching (tier 1 all partially; tier 2: pillow yes, box "reasonably well", flange "mostly", bracket partially, frame no). M2 scores 5 of 10 by this scorer (the agents themselves scored 3 of 10). Edit→build cycles fell from up to ~18 per part to 1–4. The 1d misses were the language (no sketch, chamfer, slot, angle or countersink); the M2 misses are mostly the authors' choices plus silent guidance, and only text remains as a language gap.

## Scorer's verdict

The bar is not met (item 2). No M2 feature misbehaved.

| slug | class | action |
|---|---|---|
| hex_organizer | outside M2 scope (text) | named gap; friction log |
| gridfinity_bin | guidance (no rounded-rectangle or loft idiom) + author | fix the guide or help; re-run once |
| enclosure | guidance (no screwed-lid example; the reach rule only in a comment) + author | fix the guide; re-run once |
| pipe_flange | author; guidance contributing (no CNC guide) | nearest class: guidance |
| shelf_bracket | author (the example was correct) | stands |
| sliding_box | author (the guide was explicit) | stands |
| bookshelf | author (task reading) | stands unless overruled |

## Friction named, de-duplicated

1. `render --section` overwrites the plain view's file and replaces the views (6 parts); without `--flip` the cut-side view shows the uncut exterior (scorer).
2. The direction of `Extrude(cut=True)` from the origin or a `Datum.frame` (against n) is undocumented (cable_clip, pillow_block).
3. `Sketch.slot`'s argument order, and that its length runs along u, are undocumented (shelf_bracket, picture_frame).
4. An inline `Datum` is refused: every datum must be assigned to `self`, and loops need `Datum.offsets` (gridfinity_bin, pipe_flange).
5. No per-part print orientation (wall_hook, cable_clip).
6. The views are fixed world directions (wall_hook, cable_clip, picture_frame).
7. No countersunk teardrop hole; `Chamfer` needs a `Holes` wall (wall_hook).
8. The overhang lint fires on short bridges, and `allow()` is whole-part (gridfinity_bin, knob, enclosure).
9. A cut splits a face and a port on it is then refused (`reference-cardinality`); the workaround is a Datum seat (enclosure).
10. No worked screwed lid in the fdm guide; the port-reach rule is only a code comment (enclosure; scorer).
11. No SLS or CNC-metal guide, and the index does not say which guide to read for them (shelf_bracket, pipe_flange, pillow_block); these builds list no guides and have no `__main_part__` (scorer).
12. The catalog has no D-shaft, flange or Gridfinity tables (knob, pipe_flange, gridfinity_bin); spec §10 "Later".
13. No text or engraving (hex_organizer); spec §10 "Later".
14. `Sketch.rect` has no corner radius and no rounded-rectangle loft example exists (gridfinity_bin); expressible via `Sketch.path(...).fillet`.
15. No worked ruled loft through datum levels for a stepped profile (gridfinity_bin).
16. No idiom for a loop of differently sized features; needs `setattr` (hex_organizer).
17. A circle at (x, y) on the origin is discoverable only from the README's `.at()` line (cable_clip).
18. `Holes(at=)` does not take `polar`; one hole cannot be measured (`bolts[0]` refused, `.center` gives the axis), so the measure goes through a bbox (pipe_flange; scorer).
19. Ports, params and features share one namespace (`wall`, `shelf`) (shelf_bracket).
20. No mirror placement for a part; a `HAND = -1` subclass (sliding_box, bookshelf).
21. One pattern instance cannot differ; needs a subclass (picture_frame).
22. No stability or measured-value check in `check()` (bookshelf).
23. A loft built before the body it joins is refused, so build order matters (gridfinity_bin).
24. `aicad measure` takes one expression per call (bookshelf).
25. The u/v of a `+y` datum frame had to be read from the frames table (pillow_block).
26. Task wording: "30mm from the back" is ambiguous (bookshelf; a task issue).
27. The knob task can be satisfied by copying `examples/knob`, so it is not evidence (scorer).

Renders: `docs/superpowers/practice/m2/<slug>/out/score/*.png`; sections in `out/score/sec/` and `gridfinity_bin/out/score/sec2/` (gitignored).

## Improvement round (one, as the brief allows)

The two misses classed as guidance were fixed in the docs (commit 0b41afa: a rounded-section idiom and a Gridfinity-style stepped loft in the README; in the fdm guide, the connector-reach rule in prose, a worked screwed lid with 8mm corner bosses, pointed connector openings, and "take every dimension from a standard, corner radii included"). Each part was then re-modelled once by a new fresh agent (`REPORT-rerun-gridfinity_bin.md`, `REPORT-rerun-enclosure.md`; the first attempts are in commit f6ab7e0) and scored by a new fresh scorer:

| # | slug | builds / checks | **scorer** | key measurements |
|---|---|---|---|---|
| 4 | gridfinity_bin | yes / 3 of 3 | **yes** | feet 41.5 × 41.5 × 4.75mm on a 42mm pitch, 3.75mm corner radius, steps 0.8 / 1.8 / 2.15mm, lip on top of 21mm with the 1.9 / 1.8 / 0.7mm profile, solid floor |
| 12 | enclosure | yes / 7 of 7 | **yes** (adapted from the guide's worked example) | board on its standoffs; socket 1.0mm inside the outer face; 8mm bosses with blind inserts; screwed lid; pointed 10 × 5mm opening; no warnings, no `allow()` |

Both rest heavily on the fixed guidance (the bin on the README foot, the enclosure on the guide's example with the task's sizes), so they show the guidance works more than they show independent design. New friction from the round: `min_wall` is project-wide, so a standard's deliberately thin feature (the lip's 0.7mm wall) relaxes it for the whole project; the headroom check is one number, with nothing checking the components against the lid's lip footprint; the enclosure task is now close to the guide's example (copy risk, like the knob).

## Controller review

- **bookshelf: overruled to yes.** The task said "four shelves" without saying whether the top counts; the agent counted it and said so (its docstring: "the top one is the top"). That ambiguity is the task's wording (the controller wrote it), not the author's. Against wobble, a back housed in rebates on full-height sides is the conventional casework answer to racking. The structure is the guide's casework, one part per board.
- **pipe_flange: stays partially (author).** practice-parts.md asks only for a revolved hub and disc, but the agent called it a weld neck with a 28mm bore and gave it a straight 46mm hub, which is neither a weld neck (tapered to the pipe) nor a slip-on (bored to take the pipe).
- **hex_organizer: stays partially, outside M2 scope** (no text), a named gap.
- **shelf_bracket, sliding_box: stand as author misses.** In both, the example or the guide the agent read showed the conventional design.
- Everything else as scored.

## Verdict

| bar item | result |
|---|---|
| 1. all 12 build and pass their checks | **met** |
| 2. ≥ 9 of 12 conventional, each miss a gap outside M2 scope | **not met: 8 of 12** (7 by the scorers, plus the bookshelf overrule); misses: hex_organizer (outside scope: text), shelf_bracket, pipe_flange, sliding_box (author) |
| 3. no silent wrong geometry from orientation | **met** (shelf_bracket's `seat` port on the gusset face noted: the solid is right, the interface is not, and no check catches it) |
| 4. bookshelf and picture frame are one part per piece | **met** |

**The bar is missed on item 2, by one part, after the one improvement round; per the brief the verdict stands and goes to the user.** No M2 language feature misbehaved: the three in-scope misses are authors not following an example or guide that showed the conventional design. Against 1d (about 1–2 of 10 on the same parts, all for want of language), every remaining in-scope miss is now expressible.
