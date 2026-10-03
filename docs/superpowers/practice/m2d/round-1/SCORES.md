# M2d proof loop, round 1: scores

Scorer: a fresh agent that modelled none of the ten (model: opus). Method: code read; `aicad test` and `--json` with every diagnostic read; iso, front and at least one section rendered (`<dir>/out/score/`, gitignored) and looked at; key dimensions measured (`aicad measure`, `aicad inspect`); every Check item of every skill the build lists judged against the model, not the report's answer; every `PARTS.md` must-have checked. Practice agents: `sonnet`.

All ten build with no `error` or `deprecated` row and every check passing; the only diagnostics are `unused-port` infos (shelf_bracket-2; spice_rack-1, -2).

| slug-k | builds / checks | verdict | misses (class) | key measurement |
|---|---|---|---|---|
| shelf_bracket-1 | yes / 7 of 7 | **yes** (example structure copied) | – | arm 145mm; top wall hole 14mm below the arm's top; gusset meets the arm 106mm out |
| shelf_bracket-2 | yes / 19 of 19 | **yes** | – | arm 140mm; shelf on the arms at z 140, x 0–200; top hole 15.0mm below the arm; 45° gusset meets the arm at 108mm |
| sliding_box-1 | yes / 19 of 19 | **yes** | – | 150 × 100 × 70mm; lid clearance 0.15mm per face; front top z 60 under the groove floor z 60.85; notch 2mm |
| sliding_box-2 | yes / 21 of 21 | **yes** | – | 150 × 100 × 70mm; 0.15mm per face; front top z 62 under the groove floor z 62.35; notch 1.5mm |
| enclosure-1 | yes / 9 of 9 | **yes** (example structure followed) | – | standoffs ±26 / ±13.5mm; socket mouth 2.5mm behind the outer face with the 13mm overmold counterbored through; bosses ⌀7.5 round a 3.5mm insert hole |
| enclosure-2 | yes / 13 of 13 | **yes** (example structure followed) | – | standoffs ±26 / ±13.5mm (self-tap, blind); mouth 2.5mm, counterbored; bosses ⌀7.5 |
| spice_rack-1 | yes / 47 of 47 | **no** | `mounting-and-bracing/load-stated`: the cleat's loaded port is a vertical face nothing bears on; the bearing bevel is unported (skill content) | inside 300mm; clear height 110mm; rail 25mm |
| spice_rack-2 | yes / 36 of 36 | **yes** | – | inside 300mm; clear height 112mm; rail 22mm; hanging rails 18 × 18mm loaded `up` |
| storage_box-1 | yes / 25 of 25 | **yes** | – | 600 × 400 × 400mm; hinges 50mm in from each end, leaves on the back's top edge and the lid's underside; rebates 6mm in 12mm |
| storage_box-2 | yes / 23 of 23 | **no** | must-have "hinge recesses on the back wall's top edge": both leaves on the outside of the back and the lid's 12mm plywood edge (skill content) | hinges 75mm in from each end; recesses at y 198.5–200 on the back face |

**Tally: 8 of 10.** The three systematic M2 misses: **6 of 6**. The new parts: 2 of 4. **The round does not pass** (bar: 10 of 10). Both misses are skill content; none is outside scope.

## The misses

1. **French-cleat load face** (spice_rack-1). The carcass is conventional and measured (12mm pine sides, dadoed shelves, plywood back in rebates, rails, a correct French cleat with its bevels the right way round, anchors named), but the docstring's "the sloped face is `hook`, loaded down" names a face that measures as the strip's vertical wall-side face (y 55.5, z 187–227); the bevel that bears carries no load, and the cabinet strip's carrying `back` port has none. `mounting-and-bracing/resources/decisions.md` says only "state the load at the hanging interface (the cleat's face, `load="down"`)", and on either 45° bevel `load-on-brace` fires by its own rule, so the instruction cannot be followed cleanly. Controller: score upheld.
2. **Butt-hinge placement** (storage_box-2). Corners, bottom, lid and stay hold; but both leaves are mortised flat on the outside of the back and into the lid's 12mm plywood edge, the case `making-joints` itself names as splitting thin stock. The hinged-lid rules never say which faces the leaves lie on, and no Check item covers a hinged lid. Controller: score upheld.

## Copying, orientation, lints

- shelf_bracket-1 is `examples/wall_bracket.py` re-numbered (keeping an FDM-only reason for an off-centre web); enclosure-1 and -2 reuse the `housing-electronics` example's helpers. Scored on the result.
- No orientation errors. No measurable mistake went unflagged. `load-on-brace` conflicts with a correctly ported cleat bevel (θ = 45° or 135°). `unused-port` infos on loaded world-facing ports are noise (three reports).

## Revisions suggested by observations that did not fail

- `housing-electronics/lid` "8 to 9mm bosses" is the M3 figure; both enclosures argued ⌀7.5 for M2.5.
- The sliding-lid tongue was "checked" by constant arithmetic in both boxes; a `gap(lid, wall, …)` idiom belongs in `making-joints/sliding-lid`.
- Lid stays and some checks are trivially `check("…", True)`.
- Jar lift against rail height (spice racks).

## Friction named (17)

1. `render --section` overwrites the plain view (M2 item 1, recurring). 2. Assembly sections show the uncut side without `--flip`; a plane that misses returns an empty image silently. 3. No M2.5 hardware; `Bolt`/`Insert` constructors undocumented (both enclosure agents introspected); `clearance()` refuses a custom bolt. 4. No woodwork hardware (screws, anchors, hinges, stays). 5. `abs()` on a Quantity raises TypeError. 6. The Plug's pointed roof height is undocumented (both enclosures hit the lid). 7. `wood.rebate(a, b)` direction undocumented. 8. No rail idiom at a side's front edge. 9. `unused-port` on loaded world-facing ports. 10. No French cleat in the kit or examples. 11. `bool`/`tuple` params refused with no list of allowed types. 12. fitting-parts listed for a non-Plug `Tool`. 13. `designing-an-object/loads` unclear for hole-pattern ports (refuse `load=`). 14. Bad measure paths print a bare caret. 15. The 15mm top-screw rule against screw-head clearance. 16. No worked joint-offset sign in `help frames`. 17. Default views hide brackets under a shelf (no view from below).

Renders: `round-1/<slug>-<k>/out/score/` (gitignored).
