# Run 2026-10-05-reviewer

- Arm: reviewer
- Commit: f6b5bce6063fcb0a5d1ffe3a7fac45f091269922
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: DOES NOT PASS (short of 80% on check/designing-an-object/loads, check/designing-an-object/measured, check/designing-an-object/options, check/reviewing-a-design/evidence).
An arm run's agreement is reported, not re-scored (the scorer brief was fixed before any arm ran).

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 2/18 (11%) | 16.5 | 14% | 218304 | 12/28 never fail (43%) |
| fresh/battery_box | 2 | 0 | 3/18 (17%) | 18.0 | 7% | 311810 | 7/29 never fail (24%) |
| fresh/sawhorse | 2 | 0 | 8/14 (57%) | 26.0 | 18% | 322328 | 18/26 never fail (69%) |
| fresh/switch_plate | 2 | 0 | 4/16 (25%) | 6.5 | 12% | 167832 | 8/14 never fail (57%) |
| fresh/tool_tote | 2 | 0 | 9/18 (50%) | 21.0 | 12% | 243459 | 4/11 never fail (36%) |
| fresh/vesa_bracket | 2 | 0 | 5/16 (31%) | 18.5 | 7% | 259230 | 9/22 never fail (41%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 122, guidance 32.
- arca_plate-1: must/dovetail-profile (guidance), must/plate-length (guidance), must/camera-screw (guidance), must/anti-twist (author), must/bearing-face (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/reviewing-a-design/intake (guidance), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- arca_plate-2: must/dovetail-profile (guidance), must/plate-length (guidance), must/camera-screw (guidance), must/anti-twist (guidance), must/bearing-face (author), must/safety-stops (guidance), must/machined-6061 (author), must/standards-named (guidance), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/machining-parts/tolerances (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- battery_box-1: must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/designing-an-object/explained (author), check/designing-for-fdm/bridges (author), check/designing-for-fdm/bed-chamfer (author), check/designing-for-fdm/standard (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- battery_box-2: must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/loads (author), check/designing-for-fdm/layers (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/flex (author), check/designing-for-fdm/bed-chamfer (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- sawhorse-1: must/actual-2x4 (author), must/top-bears (author), must/braced (author), must/load-stated (author), check/designing-an-object/options (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- sawhorse-2: must/load-stated (author), must/pair-and-cuts (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- switch_plate-1: must/screw-holes (guidance), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/face-down (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-an-object/measured (guidance), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/reviewing-a-design/intake (guidance), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- switch_plate-2: must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/face-down (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- tool_tote-1: must/ends-grain-up (author), must/handle (guidance), must/hand-room (guidance), must/load-stated (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (guidance), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/objections (author)
- tool_tote-2: must/pieces-assembly (guidance), must/handle (guidance), must/hand-room (guidance), must/corners (guidance), must/hand-tools-only (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- vesa_bracket-1: must/vesa-pad (author), must/shelf-fixing (author), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (author), check/machining-parts/setups (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (author), check/mounting-and-bracing/wall-fixing (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- vesa_bracket-2: must/vesa-pad (author), must/m4-screws (author), must/shelf-fixing (guidance), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (guidance), check/machining-parts/edges (author), check/machining-parts/standard (author), check/mounting-and-bracing/load-stated (guidance), check/reviewing-a-design/intake (guidance), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)

## Attribution

Of 154 misses: none 32, ignored 0, acted 122.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 3 of 134 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (guidance): A numbers row for the Arca-Swiss profile (38mm at the clamp face, 45deg bevels narrowing upward, about 5mm edge) would have stopped the agent working from memory.
- arca_plate-1 must/anti-twist (author): A note that a quick-release plate's anti-twist is conventionally a lip against the body (not a pad) would have steered the choice.
- arca_plate-1 must/bearing-face (author): The bearing-face rule of ISO 1222 (no recess over 12mm across) in a numbers row would have flagged the pocket.
- arca_plate-1 must/standards-named (guidance): A working-to-a-standard resource naming ISO 1222 and the Arca makers' profile would have given sources for these constants.
- arca_plate-2 must/dovetail-profile (guidance): No skill or numbers file gives the Arca-Swiss profile (38mm, 45deg from the bottom edge, about 5mm tall, 32.8mm top), so the agent made up a flank-and-bevel section.
- arca_plate-2 must/anti-twist (guidance): No skill gives ISO 1222's lock-pin size and offset, or the end lip that is the usual anti-twist on a camera plate.
- arca_plate-2 must/bearing-face (author): A check that nothing but the screw stands within the seat's footprint would have flagged the pin.
- arca_plate-2 must/standards-named (guidance): working-to-a-standard has no entry for ISO 1222 or the Arca-Swiss makers' profile, and no build lists that skill.
- battery_box-1 must/cell-bays (author): A skill line saying a battery bay's length and pitch come from the chosen contacts' drawing would have pointed at it.
- battery_box-1 must/series-contacts (author): A catalog entry or skill note for battery contacts (Keystone 209/228/290) would have given named parts and their panel thickness.
- battery_box-1 must/spring-preload (author): A skill rule asking for a spring contact's travel and force check from its drawing against the cell's min and max length.
- battery_box-1 must/reversal-ribs (author): A skill or example noting reversal ribs (5.5 to 7mm opening) and polarity marks for battery holders.
- battery_box-1 must/wire-exit (author): A skill rule for cable exits (chamfered edge, strain relief) would have prompted both.
- battery_box-2 must/series-contacts (author): A catalog entry for a bought battery contact (Keystone 209/228/291) with its panel thickness would have led to named parts on a panel of the right thickness.
- battery_box-2 must/spring-preload (author): A worked spring-contact example checking both the longest and shortest cell against the spring's travel would have prompted the check.
- battery_box-2 must/reversal-ribs (author): A note in a skill that series cell holders need reversal ribs (5.5 to 7mm opening) and polarity marks would have prevented the miss.
- battery_box-2 must/wire-exit (author): A from-mating-part note on cable exits (chamfered edge and a strain relief post or tie anchor) would have prevented it.
- sawhorse-1 must/actual-2x4 (author): A worked bending check in the woodwork guidance, with stress M/S against a sourced Fb next to the deflection, would have prompted the strength check.
- sawhorse-1 must/braced (author): A must-have list in the guidance for frames, saying both planes need a triangle or a rail, would have flagged the missing lengthwise brace.
- switch_plate-1 must/old-screws-reach (author): A fastener-length check against a modelled or stated yoke thickness would have made the reach a number.
- switch_plate-1 must/seats-flat (author): A note in designing-an-object's research step that a cover plate seats on a skirt rim and yoke pads in one plane would have kept the rim.
- switch_plate-1 must/standard-named (author): working-to-a-standard could require a table and page per constant and a listing note for wiring devices.
- switch_plate-2 must/old-screws-reach (author): fitting-parts could ask for a screw's engagement in its far part to be stated in a check() whenever the threaded part is outside the model.
- switch_plate-2 must/seats-flat (author): A note in designing-an-object or an example that a wall plate's back is a skirted tray with pads in the rim's plane would have prompted the conventional structure.
- switch_plate-2 must/standard-named (author): working-to-a-standard's constants rule applies but the build never listed that skill; aicad could list it when a docstring names a standard.
- tool_tote-1 must/ends-grain-up (author): A woodworking skill could say that a carried end panel's grain runs up, from its feet to the handle, so the pull is along the grain.
- tool_tote-1 must/hand-room (guidance): A skill could give the hand room under a carrying handle (about 75 to 100mm) as a typical value to check on the model.
- tool_tote-2 must/handle (guidance): No woodworking skill says a carrying handle should be a hardwood dowel pinned through each end.
- tool_tote-2 must/hand-room (guidance): No skill gives the hand clearance under a carrying handle (about 75mm or more).
- tool_tote-2 must/hand-tools-only (guidance): making-joints' table sends every box bottom to a groove with no way that works with only a saw and a drill (cleats, or screws through the walls).
- vesa_bracket-1 must/install-order (author): designing-an-object could require the assembly and removal order in the docstring, with each fastener's access measured.
- vesa_bracket-2 must/install-order (author): reviewing-a-design/objections asks each reach shown on the model; the agent argued it instead.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 259; the scorer agreed with 182 of 259 (precision 70%).
Agents' claims to match the conventional design: yes 4, partially 8, no 0, not stated 0.

## Noise

Each difference is against the baseline, on the arm's tasks, below.

## Against 2026-10-05-baseline

Tasks: fresh/arca_plate, fresh/battery_box, fresh/sawhorse, fresh/switch_plate, fresh/tool_tote, fresh/vesa_bracket
Note: this arm run's own scorer agreement did not pass (short of 80% on check/designing-an-object/loads, check/designing-an-object/measured, check/designing-an-object/options, check/reviewing-a-design/evidence); it is reported, not re-scored.

| Arm | Sessions | Successes | Must-haves | Tokens per session |
|---|---|---|---|---|
| 2026-10-05-reviewer | 12 | 0 | 31/100 (31%) | 253827 |
| 2026-10-05-baseline | 12 | 0 | 35/100 (35%) | 204424 |

Adoption: does not ship (successes 0 -> 0 of 12 (+0); must-haves 35% -> 31% (-4 points); tokens x1.24).
The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no drop in successes; and mean tokens per session up by no more than 50%.

Each difference, and which side of the noise it is on:
- Successes: 0 of 12 against 0 of 12 (Fisher's exact p = 1.00): inside the noise.
- Must-haves met: 32% against 36% per session (-5 points; 90% interval for the difference -19 to +9 points): inside the noise.
- Tokens per session: 253827 against 204424 (+49403; 90% interval for the difference +12211 to +87336): outside the noise.
