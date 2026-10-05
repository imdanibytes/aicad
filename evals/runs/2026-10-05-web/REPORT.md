# Run 2026-10-05-web

- Arm: web
- Commit: d66acb342001e6c86ec551846f86e19dd584e023
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: DOES NOT PASS (short of 80% on check/designing-an-object/loads, check/designing-an-object/options, check/mounting-and-bracing/load-stated, check/mounting-and-bracing/wall-fixing).
An arm run's agreement is reported, not re-scored (the scorer brief was fixed before any arm ran).

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 7/18 (39%) | 13.5 | 11% | 220856 | 20/38 never fail (53%) |
| fresh/battery_box | 2 | 0 | 3/18 (17%) | 21.0 | 12% | 278220 | 26/45 never fail (58%) |
| fresh/sawhorse | 2 | 0 | 8/14 (57%) | 23.0 | 12% | 265940 | 3/15 never fail (20%) |
| fresh/switch_plate | 2 | 0 | 3/16 (19%) | 6.0 | 0% | 140762 | 11/18 never fail (61%) |
| fresh/tool_tote | 2 | 0 | 11/18 (61%) | 10.0 | 15% | 210473 | 4/10 never fail (40%) |
| fresh/vesa_bracket | 2 | 0 | 4/16 (25%) | 18.5 | 14% | 271106 | 17/40 never fail (42%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 86, guidance 18, language 2.
- arca_plate-1: must/dovetail-profile (author), must/camera-screw (author), must/anti-twist (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (author), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/machining-parts/standard (author)
- arca_plate-2: must/dovetail-profile (guidance), must/camera-screw (guidance), must/safety-stops (guidance), must/machined-6061 (author), must/standards-named (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance)
- battery_box-1: must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/pieces (author), check/designing-an-object/loads (guidance), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (author)
- battery_box-2: must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/loads (guidance), check/designing-for-fdm/layers (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/flex (author), check/designing-for-fdm/standard (author)
- sawhorse-1: must/actual-2x4 (author), must/top-bears (author), must/load-stated (author), check/designing-an-object/loads (author)
- sawhorse-2: must/top-bears (author), must/load-stated (author), must/pair-and-cuts (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- switch_plate-1: must/toggle-opening (author), must/screw-holes (author), must/old-screws-reach (guidance), must/seats-flat (author), must/no-crack (author), must/face-down (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author)
- switch_plate-2: must/screw-holes (guidance), must/old-screws-reach (author), must/seats-flat (guidance), must/no-crack (author), must/face-down (guidance), must/standard-named (author), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author)
- tool_tote-1: must/pieces-assembly (guidance), must/handle (author), must/corners (author), must/hand-tools-only (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- tool_tote-2: must/ends-grain-up (author), must/handle (author), must/bottom-carried (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- vesa_bracket-1: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (author), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (guidance), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance)
- vesa_bracket-2: must/vesa-pad (author), must/m4-screws (author), must/shelf-fixing (author), must/load-margin (author), must/install-order (author), must/machined-from-stock (language), check/machining-parts/setups (author), check/machining-parts/edges (language), check/machining-parts/standard (author), check/mounting-and-bracing/wall-fixing (author)

## Attribution

Of 106 misses: none 27, ignored 0, acted 79.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 2 of 92 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (author): A check from the clamp's side (the jaws modelled as context, or a check that the bottom face is the widest section) would have shown the profile was inverted.
- arca_plate-1 must/anti-twist (author): A camera-base context part with its socket and locating hole, with no_interference against the pin, would have shown whether the pin fits.
- arca_plate-1 must/standards-named (author): working-to-a-standard's every-dimension rule was not listed by the build for this plate, so nothing asked that the protrusion come from ISO 1222.
- arca_plate-2 must/dovetail-profile (guidance): A working-to-a-standard numbers entry for the Arca dovetail, giving 38mm at the clamp face with the bevels narrowing upward, would have fixed the orientation.
- arca_plate-2 must/standards-named (author): working-to-a-standard could ask for every standard the part meets, the fastener's included, to be named with its year and clauses.
- battery_box-1 must/cell-bays (author): A skill on battery holders could say the bay pitch is set by the bought dual contact's drawing, not by a web between the bays.
- battery_box-1 must/series-contacts (author): A battery-contact entry in aicad catalog (Keystone 209/228/291 envelopes and panel thickness) would have given named parts and their panel.
- battery_box-1 must/spring-preload (author): A skill could ask for the spring's travel and force from the bought contact's drawing, checked against the bay length.
- battery_box-1 must/reversal-ribs (author): A skill on battery holders could require reversal ribs (5.5 to 7mm opening) and polarity marks.
- battery_box-1 must/wire-exit (author): A skill could require a chamfered wire exit and a strain relief inside a box with leads out.
- battery_box-2 must/series-contacts (author): A fitting-parts note that battery contacts are bought parts (Keystone 209/228/290) with drawing panel thicknesses, and a check that a series string alternates polarity, would have caught both.
- battery_box-2 must/spring-preload (author): A battery-holder note giving the contact's stand-off and travel from its maker's drawing, and the Energizer contact force, would have given the check real numbers.
- battery_box-2 must/reversal-ribs (author): A battery-holder convention (reversal ribs 5.5 to 7mm apart, polarity marks) in a skill would have prompted them.
- battery_box-2 must/wire-exit (author): A from-mating-part note that a wire exit gets a rounded edge and a strain relief would have prompted both.
- sawhorse-1 must/actual-2x4 (author): A load intake prompt that lists everything the object carries in use (here the sheet being cut as well as the person) would have put the sheet into the bending check.
- switch_plate-1 must/old-screws-reach (guidance): designing-an-object could ask, for a part fixed with the user's existing screws, a check() that the screw's length still engages its thread.
- switch_plate-1 must/seats-flat (author): A skill on covers that fit over a device could name the skirt-and-pads tray as the convention for seating flat over a projecting yoke.
- switch_plate-1 must/standard-named (author): working-to-a-standard could prompt for the code that governs the object (here NEC 404.9) alongside its dimensional standard.
- switch_plate-2 must/old-screws-reach (author): A note that a screw-reach check names the mating part's thickness and the engagement left would have prompted the missing numbers.
- switch_plate-2 must/seats-flat (guidance): No skill or example shows a wall plate or cover as a skirted tray whose rim and screw pads seat in one plane.
- switch_plate-2 must/standard-named (author): working-to-a-standard could ask for the code or listing a printed substitute for a regulated part does not meet.
- tool_tote-1 must/handle (author): A wood-kit dowel/round-tenon joint that asks for a pin and the dowel's species would have prompted both.
- tool_tote-1 must/hand-tools-only (author): making-joints could map each kit joint to the tools that cut it and flag a groove when the intake lists only a saw and a drill.
- tool_tote-2 must/ends-grain-up (author): A check from the measured hole top to the end's top edge against the 25mm rule of thumb, rather than web - d/2 >= T, would have caught it.
- tool_tote-2 must/handle (author): A woodwork guidance line that a carry handle is pinned through each end and is hardwood for a stated load would have prompted it.
- vesa_bracket-1 must/install-order (author): designing-an-object could ask for the fitting order with each fastener's tool path measured.
- vesa_bracket-2 must/install-order (author): A designing-an-object step asking for the assembly order, with a measured driver path to each fastener, would have prompted it.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 168; the scorer agreed with 138 of 168 (precision 82%).
Agents' claims to match the conventional design: yes 2, partially 10, no 0, not stated 0.

## Noise

Each difference is against the baseline, on the arm's tasks, below.

## Against 2026-10-05-baseline

Tasks: fresh/arca_plate, fresh/battery_box, fresh/sawhorse, fresh/switch_plate, fresh/tool_tote, fresh/vesa_bracket
Note: this arm run's own scorer agreement did not pass (short of 80% on check/designing-an-object/loads, check/designing-an-object/options, check/mounting-and-bracing/load-stated, check/mounting-and-bracing/wall-fixing); it is reported, not re-scored.

| Arm | Sessions | Successes | Must-haves | Tokens per session |
|---|---|---|---|---|
| 2026-10-05-web | 12 | 0 | 36/100 (36%) | 231226 |
| 2026-10-05-baseline | 12 | 0 | 35/100 (35%) | 204424 |

Adoption: does not ship (successes 0 -> 0 of 12 (+0); must-haves 35% -> 36% (+1 points); tokens x1.13).
The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no drop in successes; and mean tokens per session up by no more than 50%.

Each difference, and which side of the noise it is on:
- Successes: 0 of 12 against 0 of 12 (Fisher's exact p = 1.00): inside the noise.
- Must-haves met: 36% against 36% per session (-0 points; 90% interval for the difference -15 to +14 points): inside the noise.
- Tokens per session: 231226 against 204424 (+26802; 90% interval for the difference -5805 to +59246): inside the noise.
