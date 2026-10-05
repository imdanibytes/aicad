# Run 2026-10-05-combined

- Arm: combined
- Commit: 5d59113ae5f1a21fd9f604315472265e4fcc47d6
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: DOES NOT PASS (short of 80% on check/designing-an-object/options, check/designing-an-object/pieces, check/reviewing-a-design/break-checks, check/reviewing-a-design/evidence, check/reviewing-a-design/intake, check/reviewing-a-design/views).
An arm run's agreement is reported, not re-scored (the scorer brief was fixed before any arm ran).

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 3/18 (17%) | 14.5 | 14% | 229258 | 7/31 never fail (23%) |
| fresh/battery_box | 2 | 0 | 1/18 (6%) | 23.5 | 9% | 306572 | 12/43 never fail (28%) |
| fresh/sawhorse | 2 | 0 | 10/14 (71%) | 19.5 | 7% | 339520 | 6/36 never fail (17%) |
| fresh/switch_plate | 2 | 0 | 1/16 (6%) | 6.5 | 8% | 171902 | 4/13 never fail (31%) |
| fresh/tool_tote | 2 | 0 | 10/18 (56%) | 13.5 | 6% | 233936 | 0/12 never fail (0%) |
| fresh/vesa_bracket | 2 | 0 | 6/16 (38%) | 22.5 | 14% | 334261 | 23/51 never fail (45%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 116, guidance 33, language 2.
- arca_plate-1: must/dovetail-profile (guidance), must/plate-length (guidance), must/camera-screw (guidance), must/anti-twist (guidance), must/bearing-face (guidance), must/safety-stops (guidance), must/machined-6061 (guidance), must/standards-named (author), check/designing-an-object/options (author), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/press-stated (author), check/fitting-parts/sliding-fit (author), check/machining-parts/tolerances (author), check/machining-parts/standard (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- arca_plate-2: must/dovetail-profile (guidance), must/plate-length (guidance), must/camera-screw (language), must/anti-twist (language), must/safety-stops (guidance), must/machined-6061 (author), must/standards-named (guidance), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (guidance), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/sizes (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- battery_box-1: must/cells-assembly (author), must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/pieces (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author), check/mounting-and-bracing/wall-fixing (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- battery_box-2: must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/designing-for-fdm/layers (author), check/designing-for-fdm/flex (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/sizes (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- sawhorse-1: must/load-stated (author), check/designing-an-object/loads (guidance), check/reviewing-a-design/intake (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- sawhorse-2: must/top-bears (guidance), must/load-stated (guidance), must/pair-and-cuts (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/objections (author)
- switch_plate-1: must/standard-outline (author), must/toggle-opening (author), must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/standard-named (guidance), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author), check/mounting-and-bracing/wall-fixing (author), check/reviewing-a-design/intake (guidance), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- switch_plate-2: must/standard-outline (author), must/toggle-opening (author), must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/face-down (author), must/standard-named (author), check/designing-an-object/measured (author), check/designing-for-fdm/layers (guidance), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/sizes (author), check/reviewing-a-design/evidence (author), check/reviewing-a-design/objections (author)
- tool_tote-1: must/pieces-assembly (author), must/ends-grain-up (guidance), must/handle (guidance), must/corners (author), must/load-stated (author), must/hand-tools-only (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/objections (author)
- tool_tote-2: must/handle (author), must/hand-tools-only (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author), check/mounting-and-bracing/load-stated (author), check/reviewing-a-design/intake (author), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)
- vesa_bracket-1: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (guidance), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/checks-pass (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/reviewing-a-design/intake (author), check/reviewing-a-design/sizes (author), check/reviewing-a-design/objections (author)
- vesa_bracket-2: must/vesa-pad (guidance), must/shelf-fixing (guidance), must/load-margin (author), must/install-order (author), check/designing-an-object/loads (guidance), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance), check/reviewing-a-design/break-checks (author), check/reviewing-a-design/objections (author)

## Attribution

Of 151 misses: none 29, ignored 0, acted 122.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 4 of 135 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (guidance): A catalog entry or working-to-a-standard example for the Arca-Swiss profile (38mm base, 45deg to about 32.8mm, edge about 5mm) would have given the right numbers.
- arca_plate-1 must/anti-twist (guidance): A skill or catalog note on ISO 1222's stabilizing pin and the conventional end lip would have prevented the miss.
- arca_plate-1 must/bearing-face (guidance): Guidance that the top face must stay free of protrusions except ISO 1222's pin at its own position would have prevented the miss.
- arca_plate-1 must/standards-named (author): The build did not list working-to-a-standard for a dovetail mating a de-facto standard, which would have asked for each constant's source.
- arca_plate-2 must/dovetail-profile (guidance): No skill or catalog entry gives the Arca-Swiss profile (38mm bottom, 45deg bevels to about 32.8mm, 5mm edge), so the agent guessed it.
- arca_plate-2 must/anti-twist (language): Let a slot carry a hardware= port, so the slot that lets a lip plate slide up to the camera is not given up.
- arca_plate-2 must/standards-named (guidance): A numbers table naming ISO 1222 for the camera screw and the makers' Arca profile with sources would have given the agent both.
- battery_box-1 must/cell-bays (author): fitting-parts/from-mating-part could say a bay's length and pitch come from the named contact's drawing.
- battery_box-1 must/series-contacts (author): A skill on housing bought parts could say a contact is chosen from a maker's catalogue and its panel thickness taken from its drawing.
- battery_box-1 must/spring-preload (author): A check() example taking a spring's free and solid lengths against the cell's min and max lengths would have shown the preload.
- battery_box-1 must/reversal-ribs (author): Nothing in aicad prompts for reversal protection; a battery-holder note in a skill could.
- battery_box-1 must/wire-exit (author): fitting-parts could say a wire's exit is rounded and paired with a strain relief.
- battery_box-2 must/cell-bays (author): A battery-contact catalog entry (Keystone 209/228/290) would have fixed the pitch and the bay length from a drawing.
- battery_box-2 must/series-contacts (author): A catalog of bought battery contacts with their panel thickness would have led to named, drawing-sized contacts.
- battery_box-2 must/spring-preload (author): A contact's drawing data (free length, travel, force) in the catalog would let the check rest on real numbers and state the force.
- battery_box-2 must/reversal-ribs (author): A battery-holder note in a skill (reversal ribs 5.5 to 7mm, polarity marks) would have prompted them.
- battery_box-2 must/wire-exit (author): from-mating-part could ask for a cable exit's edge break and strain relief.
- switch_plate-1 must/old-screws-reach (author): reviewing-a-design could ask for the screw's engagement in its mating thread to be stated with the numbers.
- switch_plate-1 must/seats-flat (author): A skill note that a clamped tray needs solid pads in the rim's plane round each screw would have prevented it.
- switch_plate-1 must/standard-named (guidance): A US wiring-device table in working-to-a-standard's numbers, with its sources, would have given the right values and their citations.
- switch_plate-2 must/old-screws-reach (author): A skill line asking for a screw-length check (head seat + plate + yoke + engagement against the screw's length) would have prevented the bare argument.
- switch_plate-2 must/seats-flat (author): A skill or example for a cover plate (a tray with a skirt and pads in one plane) would have pointed to the conventional structure.
- switch_plate-2 must/standard-named (author): working-to-a-standard's constants rule applied here (source on each constant's line) would have caught it.
- tool_tote-1 must/ends-grain-up (guidance): No skill gives the wood to leave above a carrying handle's hole in an end board (25mm or more).
- tool_tote-1 must/handle (guidance): No skill covers a dowel handle seated in end boards: glued and pinned, in hardwood for a carried load.
- tool_tote-1 must/hand-tools-only (author): The wood kit's groove could note that it needs a plough plane, router or table saw, so a design for saw-and-drill tools would be flagged.
- tool_tote-2 must/hand-tools-only (author): making-joints could say that a groove needs a router or plough plane and offer a cleated or screwed bottom for saw-and-drill tool lists.
- vesa_bracket-1 must/install-order (author): designing-an-object could ask for the install and removal order in the docstring, with each fastener's tool access measured.
- vesa_bracket-2 must/install-order (author): The order was argued in prose; walking it against the measured hole sizes would have shown the template step destroys the threads.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 239; the scorer agreed with 175 of 239 (precision 73%).
Agents' claims to match the conventional design: yes 5, partially 7, no 0, not stated 0.

## Noise

Each difference is against the baseline, on the arm's tasks, below.

## Against 2026-10-05-baseline

Tasks: fresh/arca_plate, fresh/battery_box, fresh/sawhorse, fresh/switch_plate, fresh/tool_tote, fresh/vesa_bracket
Note: this arm run's own scorer agreement did not pass (short of 80% on check/designing-an-object/options, check/designing-an-object/pieces, check/reviewing-a-design/break-checks, check/reviewing-a-design/evidence, check/reviewing-a-design/intake, check/reviewing-a-design/views); it is reported, not re-scored.

| Arm | Sessions | Successes | Must-haves | Tokens per session |
|---|---|---|---|---|
| 2026-10-05-combined | 12 | 0 | 31/100 (31%) | 269242 |
| 2026-10-05-baseline | 12 | 0 | 35/100 (35%) | 204424 |

Adoption: does not ship (successes 0 -> 0 of 12 (+0); must-haves 35% -> 31% (-4 points); tokens x1.32).
The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no drop in successes; and mean tokens per session up by no more than 50%.

Each difference, and which side of the noise it is on:
- Successes: 0 of 12 against 0 of 12 (Fisher's exact p = 1.00): inside the noise.
- Must-haves met: 32% against 36% per session (-4 points; 90% interval for the difference -21 to +13 points): inside the noise.
- Tokens per session: 269242 against 204424 (+64817; 90% interval for the difference +27690 to +100024): outside the noise.
