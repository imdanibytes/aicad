# Run 2026-10-05-review

- Arm: review
- Commit: bdd0fdcad7e5e1b52be694cf03ca6fe000a5db67
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: passes. 128 of 128 verdicts agree (100%) over 3 double-scored sessions; must-haves and keeps 25 of 25, Check items 103 of 103.

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 3/18 (17%) | 9.0 | 6% | 176296 | 23/40 never fail (57%) |
| fresh/battery_box | 2 | 0 | 2/18 (11%) | 16.0 | 11% | 261731 | 39/50 never fail (78%) |
| fresh/sawhorse | 2 | 0 | 9/14 (64%) | 12.0 | 6% | 264779 | 10/20 never fail (50%) |
| fresh/switch_plate | 2 | 0 | 4/16 (25%) | 6.0 | 0% | 149695 | 9/15 never fail (60%) |
| fresh/tool_tote | 2 | 0 | 10/18 (56%) | 13.0 | 7% | 214750 | 3/9 never fail (33%) |
| fresh/vesa_bracket | 2 | 0 | 3/16 (19%) | 14.5 | 6% | 247250 | 26/52 never fail (50%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 90, guidance 26, language 2.
- arca_plate-1: must/dovetail-profile (guidance), must/plate-length (author), must/camera-screw (author), must/anti-twist (author), must/bearing-face (author), must/safety-stops (guidance), must/machined-6061 (author), must/standards-named (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (author)
- arca_plate-2: must/dovetail-profile (author), must/plate-length (author), must/camera-screw (author), must/anti-twist (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/sliding-fit (guidance), check/machining-parts/setups (author), check/machining-parts/standard (author)
- battery_box-1: must/cells-assembly (author), must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/pieces (author), check/designing-an-object/loads (guidance), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (author)
- battery_box-2: must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (guidance), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/loads (author), check/designing-for-fdm/layers (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/flex (author), check/designing-for-fdm/standard (author)
- sawhorse-1: must/actual-2x4 (guidance), must/load-stated (author), must/pair-and-cuts (guidance)
- sawhorse-2: must/top-bears (guidance), must/load-stated (author), check/designing-an-object/loads (author)
- switch_plate-1: must/standard-outline (author), must/toggle-opening (author), must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/face-down (author), must/standard-named (guidance), check/designing-an-object/loads (guidance), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/mounting-and-bracing/load-stated (guidance), check/mounting-and-bracing/wall-fixing (author)
- switch_plate-2: must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-an-object/measured (author), check/designing-an-object/explained (author), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author)
- tool_tote-1: must/ends-grain-up (author), must/handle (author), must/hand-room (author), must/corners (author), must/hand-tools-only (author), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/mounting-and-bracing/load-stated (guidance)
- tool_tote-2: must/handle (guidance), must/corners (guidance), must/hand-tools-only (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- vesa_bracket-1: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (guidance), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (language), check/machining-parts/setups (author), check/machining-parts/edges (language), check/machining-parts/standard (author)
- vesa_bracket-2: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (author), must/load-margin (author), must/monitor-assembly (author), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (author), check/designing-an-object/checks-pass (author), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance), check/mounting-and-bracing/wall-fixing (author)

## Attribution

Of 118 misses: none 30, ignored 0, acted 88.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 5 of 100 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (guidance): No skill or resource gives the Arca-Swiss profile (38mm at the bottom, 45deg bevels narrowing upward), so the agent guessed which face is the wide one.
- arca_plate-1 must/anti-twist (author): A note on the conventional anti-twist lip across the plate's end would have prevented this.
- arca_plate-1 must/bearing-face (author): A port-obstructed style check for features standing on a bearing face would have flagged the pin.
- arca_plate-1 must/standards-named (guidance): A resource giving the Arca makers' profile and ISO 1222's numbers with their sources would have prevented this.
- arca_plate-2 must/dovetail-profile (author): A working-to-a-standard entry for the Arca-Swiss profile (38mm at the bottom face, narrowing at 45 degrees upward) with a sketch of which way the bevels face would have prevented the inverted section.
- arca_plate-2 must/anti-twist (author): Guidance that an anti-twist lip sits across the end the slot runs toward, so the slot sets it against the camera's back, would have prevented this.
- arca_plate-2 must/standards-named (author): working-to-a-standard could list ISO 1222 for the tripod screw and say Arca-Swiss is a makers' convention to be sourced from a named maker.
- battery_box-1 must/cell-bays (author): Guidance that a bay pitch is set by the link contact's drawing would have tied the pitch to a named part.
- battery_box-1 must/series-contacts (author): A catalogue entry for battery contacts with their panel thickness would have given the panel to model.
- battery_box-1 must/spring-preload (author): Guidance that a spring preload is checked at both ends of the cell's tolerance, from the contact's drawing, would have prompted the second case and the force.
- battery_box-1 must/reversal-ribs (author): A battery-holder recipe listing reversal ribs (5.5 to 7mm opening) and polarity marks would have prompted both.
- battery_box-1 must/wire-exit (author): Guidance that a wire exit needs eased edges and a strain relief would have prompted both.
- battery_box-2 must/series-contacts (author): A bought-part rule requiring a maker and part number with its drawing, or a battery-contact catalog entry, would have pushed the agent to Keystone's snap-on contacts and their panel thickness.
- battery_box-2 must/spring-preload (author): A check() of bay length against the cell's minimum and maximum lengths and the spring's free and solid lengths from its drawing was needed.
- battery_box-2 must/reversal-ribs (guidance): No skill covers battery holders' reversal protection; a battery-holder resource would have named the ribs and the marks.
- battery_box-2 must/wire-exit (author): A from-mating-part or cable-exit rule asking for a chamfered or rounded wire exit edge would have caught it.
- sawhorse-1 must/actual-2x4 (guidance): designing-an-object's check example marks a rule just '(typical)'; it could ask a strength limit to name its source (e.g. SPF No.2 Fb, AWC NDS) on its line.
- switch_plate-1 must/old-screws-reach (author): A skill rule that a reused screw's engagement be stated in a check() (plate + yoke + engagement <= length) would have prompted it.
- switch_plate-1 must/seats-flat (author): Guidance on wall plates (the moulded plate's skirt and pads) would have pointed to the conventional tray.
- switch_plate-1 must/standard-named (guidance): A working-to-a-standard entry for NEMA WD 6 wall plates with its source would have given the values and the NEC note.
- switch_plate-2 must/old-screws-reach (author): A check() on screw length against plate plus yoke plus engagement, prompted by the skill, would have made the numbers explicit.
- switch_plate-2 must/seats-flat (author): A note that a wall plate's skirt builds straight up from a face-down print would have removed the false overhang argument.
- switch_plate-2 must/standard-named (author): working-to-a-standard's named-constant rule, checked by a lint on unsourced standard dimensions, would have caught it.
- tool_tote-1 must/ends-grain-up (author): A check() of the wood above the hole against the conventional 25mm minimum, measured from the hole's bbox, would have caught the 0.1mm shortfall.
- tool_tote-1 must/handle (author): A conventions note that a tote handle for a load is a hardwood dowel pinned through each end would have prevented the miss.
- tool_tote-1 must/hand-room (author): The agent's own 50mm 'typical' grip-room check was below the conventional 75mm; researching the plans' figure would have caught it.
- tool_tote-1 must/hand-tools-only (author): Choosing the conventional screwed or cleated bottom, which saw and drill make, would have avoided the grooves the user cannot cut.
- tool_tote-2 must/hand-tools-only (guidance): making-joints pushes every box bottom into a four-wall groove without a carve-out for a user whose tools cannot cut one (a bottom screwed on or on cleats).
- vesa_bracket-1 must/install-order (author): A check or measure of a tool's straight path to each hole pattern's head side, in the assembly, would have shown the reach instead of arguing it.
- vesa_bracket-2 must/install-order (author): designing-an-object's life walk could require the install order in the docstring with a measured reach per fastener.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 175; the scorer agreed with 138 of 175 (precision 79%).
Agents' claims to match the conventional design: yes 3, partially 9, no 0, not stated 0.

## Noise

Each difference is against the baseline, on the arm's tasks, below.

## Against 2026-10-05-baseline

Tasks: fresh/arca_plate, fresh/battery_box, fresh/sawhorse, fresh/switch_plate, fresh/tool_tote, fresh/vesa_bracket

| Arm | Sessions | Successes | Must-haves | Tokens per session |
|---|---|---|---|---|
| 2026-10-05-review | 12 | 0 | 31/100 (31%) | 219084 |
| 2026-10-05-baseline | 12 | 0 | 35/100 (35%) | 204424 |

Adoption: does not ship (successes 0 -> 0 of 12 (+0); must-haves 35% -> 31% (-4 points); tokens x1.07).
The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no drop in successes; and mean tokens per session up by no more than 50%.

Each difference, and which side of the noise it is on:
- Successes: 0 of 12 against 0 of 12 (Fisher's exact p = 1.00): inside the noise.
- Must-haves met: 32% against 36% per session (-5 points; 90% interval for the difference -20 to +11 points): inside the noise.
- Tokens per session: 219084 against 204424 (+14659; 90% interval for the difference -15551 to +45016): inside the noise.
