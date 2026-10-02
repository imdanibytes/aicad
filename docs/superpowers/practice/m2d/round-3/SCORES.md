# M2d proof loop, round 3 (final): scores

Scorer: a fresh agent (opus) that modelled none of the ten and scored no earlier round; practice agents `sonnet`. Method as rounds 1 and 2; round 2's ruling on loads applies unchanged (every declared port at a payload or support interface states `load=` on a face that really bears, pointing into it; a part carried on a hole-pattern port states it on a face port at the same interface, as the item says; a closure needs none).

All ten build; `aicad test` passes; no `error`, `deprecated` or warning row, no `allow()`, no `wood.butt`; every check passes. Diagnostics: `unused-port` infos only (both brackets' hardware hole patterns; spice_rack-1's `shelf_low.underside` and eight jar `crown` ports).

| slug-k | builds / checks | verdict | misses (class) | key measurement |
|---|---|---|---|---|
| shelf_bracket-1 | yes / 34 of 34 | **yes** | – | arm 140mm; top wall hole 11.75mm below the arm; gusset meets the arm 86mm out; overhang 200mm, stated |
| shelf_bracket-2 | yes / 27 of 27 | **yes** | – | arm 145mm; top hole 14.5mm below the arm; gusset meets the arm 98mm out |
| sliding_box-1 | yes / 26 of 26 | **yes** | – | 150 × 100 × 70mm; lid 0.15mm a face (six `gap()`s); front z 60 under the groove floor at 60.85; notch 2 of 4mm |
| sliding_box-2 | yes / 24 of 24 | **yes** | – | 150 × 100 × 70mm; 0.15mm a face; lowered end z 60 under 61.7; notch 1.5 of 4mm |
| enclosure-1 | yes / 13 of 13 | **yes** | – | standoffs on 52 × 27mm; mouth 2.5mm in, counterbored; lip 0.3mm by `gap()`; plug roof z 20.28 under the lip at 20.6; board load stated |
| enclosure-2 | yes / 13 of 13 | **no** | `designing-an-object/loads`: no load at the board's support interface, marked "not applicable" for the reason the item itself rules out (skill content: the `housing-electronics` example states no board load; lint: nothing flags it) | geometry as enclosure-1 |
| spice_rack-1 | yes / 45 of 45 | **yes** | – | loaded bottom in a dado with a 15mm skirt; rail 28mm; headroom 30mm by `gap()`; cleat right, ports right |
| spice_rack-2 | yes / 78 of 78 | **yes** | – | 6mm dados in 18mm, 15mm skirt; rail 25mm; cleat right, ports right; twelve jars clear |
| storage_box-1 | yes / 20 of 20 | **yes** | – | `wood.butt_hinge`: mortises 50 × 10 × 1.5mm open through the back face; knuckle y 202, z 388; hinges one length in |
| storage_box-2 | yes / 20 of 20 | **yes** | – | the same by the kit; bottom groove 9.8mm up; feet "up", floor "down" |

**Tally: 9 of 10.** The three systematic M2 misses: 5 of 6; the new parts: 4 of 4. **The round does not pass; this is round 3, the cap, so criterion 1 is not met.** No miss is outside scope.

## Rulings

- **The shelf brackets' 200mm overhang is not a miss.** The user fixed every number (studs 400mm apart, "so two brackets", an "about 800mm" shelf); the quarter-of-span rule is in a resource, not a Check item or a must-have; both attempts state the departure and the fixes (a 600mm shelf, a third bracket), which is what `designing-an-object/explained` asks.
- **`wood.butt_hinge` behaves correctly** in both toy boxes; the round-2 hinge miss is gone.
- **`load-unsupported` did not misfire.** A probe found a gap: a "down" payload face (a bracket arm lowered 10mm clear of its shelf) is exempt, so it is not flagged; only the agent's own `gap()` caught it.
- **The round-2 misses:** the loaded bottom shelf in a dado, the rail height, hinge mortises open through the back, the drop-in lid gap and loads on faces that bear are all fixed wherever they apply. The remaining loads miss is the opposite case: enclosure-2 states none at a carried interface.

## Controller review

All scores upheld. enclosure-2's miss is real by the item's own text, and its cause is ours: the `housing-electronics` example (`sensor_box`) declares no board load, the agent followed it, and nothing flags the omission. The four judgement calls the scorer listed (the overhang, a context wall's load sign, storage_box-1 declaring no ports, shelf_bracket-2's shelf 8mm off the wall) each lower the tally if overruled, never raise it; they stand.

## The miss and the next lever

enclosure-2, `designing-an-object/loads`: (skill content) put the board's load in the `housing-electronics` example and its steps, and an enclosure line in its `board-part` or `standoffs` item; (lint) a `load-unstated` lint for a part jointed by a hardware hole pattern with no loaded face port at that interface; (longer term) the intent-level API, where jointing a part by its pattern implies its load path.

## New friction (29)

What to do when the user's numbers break a typical rule; no wood screw, cavity anchor or lid stay in the catalog; `making-joints` listed for any pine part and `mounting-and-bracing` for any `load=`; `sls` has no lints or `min_wall()` default; a `no-effect` error for an unplaced sketch names only bounds; one part on several supports; `gap()` not a measure function; offsetting a joint to a point on a face; section renders (overwrite, which side, `--flip`, plane names); `unused-port` on BOM hole patterns; no built-in birch plywood; where `gap()` lands in a groove; no sliding-lid example; no lid-lip or groove heights in `numbers.md`; a `Quantity` refused by `math.hypot`; sizing a bought-in board's holes; lid bosses at a 0.5mm USB end; no non-tautological counterbore-reach check; whether a `Plug`'s params are readable; a feature at a height on a side wall; recessing lid screw heads; `bool`/`int` params refused, types undocumented; `gap()` on a child's feature face needs a port; the iso view shows the back of a wall-hung rack; no `wood.french_cleat`; a `check()` cannot read a measured bbox; whether a free-standing box should state loads; `butt_hinge` knuckles in the bbox and no queryable inset; `load-unsupported` exempts "down" payload faces, nothing flags an unstated load, no rule for a context part's load sign.

Renders: `round-3/<slug>-<k>/out/score/` (gitignored).
