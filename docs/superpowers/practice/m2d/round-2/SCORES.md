# M2d proof loop, round 2: scores

Scorer: a fresh agent that modelled none of the ten and did not score round 1 (model: opus); practice agents `sonnet`. Method as round 1 (code, `aicad test`/`--json` with every diagnostic and allow judged, renders iso/front/a section looked at, key dimensions measured, every listed Check item judged against the model, every `PARTS.md` must-have checked).

**Ruling applied to all ten** (the skills are silent): `designing-an-object/loads` and `mounting-and-bracing/load-stated` hold when every declared port at a payload or support interface states `load=` on a face that really bears there, pointing into it. A closure resting on its box need not carry a load (no skill or example says so). A stated load on a face that bears on nothing is a miss, as in round 1.

All ten build; `aicad test` passes; no `error` or `deprecated` row; every check passes. Diagnostics: `unused-port` infos (unallowed on shelf_bracket-1; allowed with a reason on shelf_bracket-2, spice_rack-2) and two allowed `load-across-layers` warnings (enclosure-2).

| slug-k | builds / checks | verdict | misses (class) | key measurement |
|---|---|---|---|---|
| shelf_bracket-1 | yes / 19 of 19 | **yes** | – | arm 140mm; top wall hole 14.5mm below the arm; gusset meets the arm 108mm out; shelf on the arms at z 110 |
| shelf_bracket-2 | yes / 30 of 30 | **yes** | – | arm 140mm; top hole 14.75mm below the arm; gusset 90 × 100mm |
| sliding_box-1 | yes / 24 of 24 | **yes** | – | 150 × 100 × 70mm; lid 0.15mm per face by six `gap()`s; lowered end z 62.7 under the lid at 62.85; notch 2 of 4mm |
| sliding_box-2 | yes / 25 of 25 | **yes** | – | 150 × 100 × 70mm; 0.15mm per face; lowered end z 60.85 under the lid at 61.0 |
| enclosure-1 | yes / 16 of 16 | **yes** | – | standoffs on 52 × 27mm; mouth 2.5mm in, counterbored through the wall; plug roof z 20.28 under the lip at 20.6; ⌀7.5 bosses, blind inserts |
| enclosure-2 | yes / 10 of 10 | **no** | `fitting-parts/sliding-fit`: the lid's lip clearance is a param with no `check()` or `gap()` (skill content; the skill's own table prescribes exactly what the agent wrote) | lip 0.3mm from each wall (measured, not checked) |
| spice_rack-1 | yes / 85 of 85 | **no** | the loaded lower jar shelf sits in end rebates, not a dado (skill content); rail 15mm, 1/6 of the jar (skill content) | inside 290mm; clear height 110mm; cleat correct (12mm rise, ports right) |
| spice_rack-2 | yes / 96 of 96 | **yes** | – | inside 290mm; 120mm clear (lift 30 ≥ rail 25); cleat correct |
| storage_box-1 | yes / 19 of 19 | **no** | `making-joints/hinged-lid`: mortises closed 1mm inside the back face, so the knuckle cannot sit behind it (skill content; kit); `loads`: the support load `bottom.feet` is on a panel 10mm above the floor (lint) | mortises y 189–199 against the back face at y 200 |
| storage_box-2 | yes / 39 of 39 | **yes** | – | mortises open through the back face; knuckle 2mm behind it on the joint line; hinges one length in from each end |

**Tally: 7 of 10.** The three systematic M2 misses: 5 of 6; the new parts: 2 of 4. **The round does not pass.** No miss is outside scope.

## Controller review

- **enclosure-2: score upheld.** The geometry is right (0.3mm a side, measured), and the skill contradicts itself (the `sliding-fit` item asks for a `check()` or `gap()`; its table offers "a gap param, `no_interference`"). The criterion is that every applicable Check item holds, and this one does not as written; the fault is the skill's, and it is classified so. Overruling a strict score to pass a round would defeat the loop.
- **The `load="up"` on the board's underside** (enclosure-2) is right; the skill text saying "down" is wrong (skill content). The two `load-across-layers` allows are legitimate: the lint misfires on a compressed ring rim and a datum seat (lint tune).
- **Round-1 misses:** the French-cleat load face is fixed in both racks; the hinge leaves' faces are fixed in both boxes, and storage_box-1 misses the next detail (the mortise must run out through the back face).

## Misses and revisions, by class

**Skill content:** (1) a carcass bottom that carries load is a fixed shelf: a dado with the sides running past it; an end rebate only for a top or an unloaded bottom. (2) Front-rail height: about a quarter to a third of the jar, paired with jar lift. (3) Hinge mortises run out through the back face (open on the knuckle side), measured so; a leaf no wider than the edge; the knuckle behind the face by its radius. (4) Drop-in clearance: the table and the item agree (a `gap()` from the lip to the wall, ports on both faces); the load-direction text says `load=` points into the face (the board's underside "up", or the standoff tops "down").

**Lint:** (5) a stated load on a face that bears on nothing (storage_box-1; round 1's cleat): a loaded face port touching no other part and not at the assembly's extreme in its load's direction. (6) Tune `load-across-layers`: confine the compression exemption's grid to the face itself; treat a datum port by the faces it lies on. (7) Optional: `load-out-of-joint` for a loaded board in a rebate whose load points out of its open side.

**Kit:** a `wood.butt_hinge(back, lid, …)` that cuts both mortises and places the hinge (two rounds of hinge misses).

**Skill delivery (observation):** a custom `Bolt` as port hardware does not list `fitting-parts` (shelf_bracket-1); catalog bolts do.

**Observations that did not fail:** whether a lid's seat needs `load=`; loads where a free-standing object rests; trivial `check()`s remain; `no_interference(lid, plug)` refuses a `Tool` though the skill prescribes it; pattern instance order on a turned board.

## New friction (26)

`no_interference` refuses a Tool; the board-underside load direction; `load-across-layers` on a ring rim or datum seat; a custom Bolt not listing fitting-parts; `unused-port` on hardware hole patterns when screws are bought in; `Shell` inner faces not measurable; `joint()` turns the moving part over (undocumented); `Plug(point=)` capped at half the tip; corner bosses with a short-edge socket; nothing ties the lid's screw pattern to the bosses; one part on two supports; the user's layout against a rule of thumb; `clearance()` under `[fits]` not shown; birch plywood naming; `gap()` to a groove's edge; `mounting-and-bracing` listed for any `load=`; lid items listed regardless of lid kind; `allow()` must be in the owning part; `.on()` leaves a child's port unused; no stopped dado; no `angle()` measure and `meeting()` unknown to `measure`; no joint between a hole pattern and a board's edge; whether a rail on a loaded shelf should fire `port-obstructed`; the cleat's cabinet strip profile and screws not given; pattern order on a turned board and `gap()` between faces facing away; hinge sizing for a 12mm edge.

Renders: `round-2/<slug>-<k>/out/score/` (gitignored).
