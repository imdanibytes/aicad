# Run 2026-10-05-strict

- Arm: strict
- Commit: 36fed5042c7a5f9c46608853aa2dc358d9035ad7
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: DOES NOT PASS (short of 80% on check/designing-an-object/checks-pass).
An arm run's agreement is reported, not re-scored (the scorer brief was fixed before any arm ran).

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 4/18 (22%) | 9.0 | 6% | 190782 | 9/31 never fail (29%) |
| fresh/battery_box | 2 | 0 | 3/18 (17%) | 19.5 | 16% | 279574 | 26/129 never fail (20%) |
| fresh/sawhorse | 2 | 0 | 9/14 (64%) | 14.0 | 11% | 253969 | 0/8 never fail (0%) |
| fresh/switch_plate | 2 | 0 | 1/16 (6%) | 7.0 | 0% | 151288 | 1/12 never fail (8%) |
| fresh/tool_tote | 2 | 0 | 9/18 (50%) | 13.5 | 12% | 213596 | 1/8 never fail (12%) |
| fresh/vesa_bracket | 2 | 0 | 4/16 (25%) | 20.5 | 11% | 262526 | 9/22 never fail (41%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 98, guidance 24.
- arca_plate-1: must/dovetail-profile (author), must/camera-screw (author), must/anti-twist (author), must/bearing-face (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/press-stated (author), check/machining-parts/setups (author), check/machining-parts/tolerances (author), check/machining-parts/standard (author)
- arca_plate-2: must/dovetail-profile (author), must/camera-screw (author), must/anti-twist (author), must/bearing-face (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (author)
- battery_box-1: must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/loads (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (author)
- battery_box-2: must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/loads (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (author)
- sawhorse-1: must/top-bears (author), must/load-stated (author)
- sawhorse-2: must/actual-2x4 (guidance), must/load-stated (guidance), must/pair-and-cuts (guidance), check/designing-an-object/loads (guidance), check/mounting-and-bracing/load-stated (guidance)
- switch_plate-1: must/toggle-opening (author), must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (guidance), must/no-crack (author), must/face-down (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-an-object/skills-answered (author), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author), check/mounting-and-bracing/load-stated (guidance), check/mounting-and-bracing/wall-fixing (author)
- switch_plate-2: must/standard-outline (author), must/toggle-opening (author), must/screw-holes (guidance), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/face-down (author), must/standard-named (guidance), check/designing-an-object/options (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (author)
- tool_tote-1: must/pieces-assembly (author), must/handle (author), must/corners (author), must/hand-tools-only (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- tool_tote-2: must/pieces-assembly (author), must/handle (author), must/hand-room (guidance), must/load-stated (author), must/hand-tools-only (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (author), check/mounting-and-bracing/load-stated (author)
- vesa_bracket-1: must/vesa-pad (guidance), must/m4-screws (guidance), must/shelf-fixing (guidance), must/load-margin (guidance), must/monitor-assembly (author), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (guidance), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance)
- vesa_bracket-2: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (author), must/load-margin (author), must/install-order (author), check/designing-an-object/loads (guidance), check/designing-an-object/checks-pass (guidance), check/machining-parts/heads (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance), check/mounting-and-bracing/wall-fixing (guidance)

## Attribution

Of 122 misses: none 30, ignored 0, acted 92.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 4 of 104 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (author): A dovetail or Arca profile helper (or a lint on a clamp port whose load lifts the part off its seat) would have shown the profile was inverted.
- arca_plate-1 must/anti-twist (author): A machining or camera-gear example with an anti-twist lip, or ISO 1222's pin position in resources/numbers.md, would have pointed to the conventional answer.
- arca_plate-1 must/bearing-face (author): A note that nothing may stand above a camera's bearing face except at ISO 1222's pin position would have prevented the stray pin.
- arca_plate-1 must/standards-named (author): A working-to-a-standard line on naming ISO 1222 for tripod screws and citing a maker's page for a de facto standard would have prevented it.
- arca_plate-2 must/dovetail-profile (author): A working-to-a-standard numbers row for the Arca-Swiss profile, with a section sketch showing the 38mm face is the bottom, would have prevented the inversion.
- arca_plate-2 must/anti-twist (author): A skill note that a camera plate's anti-twist is an end lip against the body (or ISO 1222's 4mm pin 14mm from the screw) would have steered the choice.
- arca_plate-2 must/bearing-face (author): Guidance that a camera's bearing face carries nothing proud within the footprint would have flagged the standing dowel.
- arca_plate-2 must/standards-named (author): A working-to-a-standard row for ISO 1222 giving its protrusion and bearing-face numbers would have made them constants with their source.
- battery_box-1 must/cell-bays (author): A battery-contact catalog entry with its pitch and panel data would have tied the bay length and pitch to a named contact.
- battery_box-1 must/series-contacts (author): A battery-contact catalog entry (Keystone 209/228/291 with panel thickness) would have given the agent the part to name and the panel to model.
- battery_box-1 must/spring-preload (author): A spring-contact catalog entry with free and solid heights would let a check() cover both cell lengths.
- battery_box-1 must/reversal-ribs (author): A battery-holder recipe in a skill naming reversal ribs and polarity marks would have prompted them.
- battery_box-1 must/wire-exit (author): A housing skill item asking for a strain relief and a chamfered cable exit would have prevented it.
- battery_box-2 must/series-contacts (author): A catalog entry or skill resource for bought battery contacts (Keystone 209/228/291 with their panel thickness) would have steered the author off home-made strips.
- battery_box-2 must/spring-preload (author): A skill note that a spring contact's preload needs its drawing's free and solid lengths and the contact force would have prompted it.
- battery_box-2 must/reversal-ribs (author): A battery-holder skill or checklist naming reversal ribs and polarity marks would have prevented the miss.
- battery_box-2 must/wire-exit (author): A skill rule that a cable exit gets a chamfered edge and a strain relief would have prompted it.
- sawhorse-2 must/actual-2x4 (guidance): No woodworking skill gives sourced timber design values (an NDS Fb for SPF No. 2) or a worked beam-bending example to copy.
- switch_plate-1 must/old-screws-reach (author): The fitting-parts guidance could say to follow every screw to its far end and state its thread engagement in a check().
- switch_plate-1 must/seats-flat (guidance): No skill or example covers a wall plate's skirt-and-pad tray, or says that a cover plate seats on a rim and pads in one plane.
- switch_plate-1 must/standard-named (author): working-to-a-standard (not listed by the build) gives the named-constant-with-source rule; the build could list it when a docstring names a standard.
- switch_plate-2 must/old-screws-reach (author): designing-an-object could ask that a reused fastener's length be checked against the stack it passes through.
- switch_plate-2 must/seats-flat (author): A worked example of a skirted wall plate (rim and pads in one plane) would have shown the conventional structure.
- switch_plate-2 must/standard-named (guidance): working-to-a-standard's numbers could carry the US wallplate standard so the agent cites it rather than memory.
- tool_tote-1 must/handle (author): A woodwork skill could say a carrying handle is a hardwood dowel pinned through each end, and the wood kit could offer a pinned round tenon.
- tool_tote-1 must/hand-tools-only (author): making-joints could say a groove or dado needs a router or plough plane and ask for the bottom on cleats or screwed when the user has only a saw and a drill.
- tool_tote-2 must/hand-room (guidance): No skill gives the knuckle room under a carrying handle (75mm or more).
- tool_tote-2 must/hand-tools-only (author): The designing-an-object skill could ask that each joint and hole name the user's tool that makes it.
- vesa_bracket-1 must/install-order (author): reviewing-a-design's 'objections' walk could be a build check that asks for an install order and a measured reach per fastener.
- vesa_bracket-2 must/install-order (author): reviewing-a-design's objections item asks for the life walked; a Check item in designing-an-object asking for the install order would make it explicit.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 153; the scorer agreed with 118 of 153 (precision 77%).
Agents' claims to match the conventional design: yes 6, partially 6, no 0, not stated 0.

## Noise

Each difference is against the baseline, on the arm's tasks, below.

## Against 2026-10-05-baseline

Tasks: fresh/arca_plate, fresh/battery_box, fresh/sawhorse, fresh/switch_plate, fresh/tool_tote, fresh/vesa_bracket
Note: this arm run's own scorer agreement did not pass (short of 80% on check/designing-an-object/checks-pass); it is reported, not re-scored.

| Arm | Sessions | Successes | Must-haves | Tokens per session |
|---|---|---|---|---|
| 2026-10-05-strict | 12 | 0 | 30/100 (30%) | 225289 |
| 2026-10-05-baseline | 12 | 0 | 35/100 (35%) | 204424 |

Adoption: does not ship (successes 0 -> 0 of 12 (+0); must-haves 35% -> 30% (-5 points); tokens x1.10).
The rule (spec §7.3): successes up by at least 2, or must-haves met up by at least 10 points with no drop in successes; and mean tokens per session up by no more than 50%.

Each difference, and which side of the noise it is on:
- Successes: 0 of 12 against 0 of 12 (Fisher's exact p = 1.00): inside the noise.
- Must-haves met: 31% against 36% per session (-6 points; 90% interval for the difference -21 to +9 points): inside the noise.
- Tokens per session: 225289 against 204424 (+20865; 90% interval for the difference -7928 to +49258): inside the noise.
