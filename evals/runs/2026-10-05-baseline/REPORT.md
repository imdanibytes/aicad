# Run 2026-10-05-baseline

- Arm: baseline
- Commit: d66acb342001e6c86ec551846f86e19dd584e023
- Models: agent sonnet, scorer opus
- Sessions: 12 (12 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out, fresh and modification sessions, modification counted twice: **0%** ((0 + 0 + 2 x 0) / (0 + 12 + 2 x 0)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: DOES NOT PASS (short of 80% on check/designing-an-object/checks-pass).
No arm may run from this baseline until the scorer brief is fixed and the sample re-scored (spec §8.3: at least 80% per item, per kind and overall).

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| fresh/arca_plate | 2 | 0 | 3/18 (17%) | 10.0 | 15% | 189933 | 25/40 never fail (62%) |
| fresh/battery_box | 2 | 0 | 2/18 (11%) | 19.0 | 12% | 259014 | 36/78 never fail (46%) |
| fresh/sawhorse | 2 | 0 | 11/14 (79%) | 14.5 | 18% | 227566 | 8/10 never fail (80%) |
| fresh/switch_plate | 2 | 0 | 6/16 (38%) | 5.5 | 0% | 136074 | 15/20 never fail (75%) |
| fresh/tool_tote | 2 | 0 | 9/18 (50%) | 6.5 | 7% | 177400 | 3/9 never fail (33%) |
| fresh/vesa_bracket | 2 | 0 | 4/16 (25%) | 11.5 | 4% | 236557 | 24/32 never fail (75%) |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 75, guidance 26, language 2.
- arca_plate-1: must/dovetail-profile (guidance), must/plate-length (guidance), must/camera-screw (author), must/anti-twist (author), must/bearing-face (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (guidance), check/designing-an-object/loads (author), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/sliding-fit (author), check/machining-parts/setups (author), check/machining-parts/edges (author), check/machining-parts/standard (guidance)
- arca_plate-2: must/dovetail-profile (author), must/camera-screw (author), must/anti-twist (author), must/bearing-face (author), must/safety-stops (author), must/machined-6061 (author), must/standards-named (author), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/press-stated (author), check/machining-parts/setups (author), check/machining-parts/tolerances (author), check/machining-parts/standard (author)
- battery_box-1: must/series-contacts (author), must/cell-bays (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (guidance)
- battery_box-2: must/cell-bays (author), must/series-contacts (author), must/spring-preload (author), must/reversal-ribs (author), must/snap-lid (author), must/nothing-rattles (author), must/wire-exit (author), must/printable-box (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/designing-for-fdm/bed-chamfer (author), check/designing-for-fdm/standard (author)
- sawhorse-1: must/top-bears (guidance), must/load-stated (author), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/mounting-and-bracing/load-stated (guidance)
- sawhorse-2: must/load-stated (author), check/designing-an-object/loads (guidance)
- switch_plate-1: must/standard-outline (author), must/screw-holes (guidance), must/old-screws-reach (author), must/seats-flat (guidance), must/standard-named (guidance), check/designing-for-fdm/standard (guidance)
- switch_plate-2: must/screw-holes (author), must/old-screws-reach (author), must/seats-flat (author), must/no-crack (author), must/standard-named (author), check/designing-an-object/options (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/standard (author), check/fitting-parts/from-mating-part (author)
- tool_tote-1: must/handle (author), must/corners (author), must/hand-tools-only (author), check/designing-an-object/options (author)
- tool_tote-2: must/ends-grain-up (author), must/handle (author), must/hand-room (author), must/corners (author), must/load-stated (author), must/hand-tools-only (author), check/designing-an-object/loads (author), check/mounting-and-bracing/load-stated (author)
- vesa_bracket-1: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (guidance), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (language), check/machining-parts/edges (language), check/machining-parts/standard (guidance)
- vesa_bracket-2: must/vesa-pad (guidance), must/m4-screws (author), must/shelf-fixing (guidance), must/load-margin (guidance), must/install-order (author), must/machined-from-stock (author), check/designing-an-object/loads (guidance), check/machining-parts/setups (author), check/machining-parts/standard (guidance), check/mounting-and-bracing/load-stated (guidance), check/mounting-and-bracing/wall-fixing (author)

## Attribution

Of 103 misses: none 32, ignored 0, acted 71.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 1 of 85 misses that name one.

Feedback gaps named:
- arca_plate-1 must/dovetail-profile (guidance): No skill or resource carries the Arca-Swiss profile (38mm, 45deg, about 32.8mm at the top of the bevel), so the agent drew it from memory.
- arca_plate-1 must/anti-twist (author): A note in a skill on ISO 1222's anti-twist pin position, or the conventional end lip, would have prevented an invented pin offset.
- arca_plate-1 must/bearing-face (author): A camera base modelled with no_interference against the plate would have shown the pin standing under it.
- arca_plate-1 must/standards-named (guidance): A row for the Arca-Swiss profile and ISO 1222 in working-to-a-standard's numbers would have given sources to cite.
- arca_plate-2 must/dovetail-profile (author): A skill or a numbers entry giving the Arca profile (the 38mm at the clamp-side bottom face, narrowing upward to about 32.8mm) would have fixed which way the dovetail faces.
- arca_plate-2 must/anti-twist (author): The conventional anti-twist lip, or ISO 1222's pin position, in a skill's numbers would have prevented the miss.
- arca_plate-2 must/bearing-face (author): A check or lint on parts standing out of a bearing port's face would have flagged it.
- arca_plate-2 must/standards-named (author): A working-to-a-standard numbers entry for ISO 1222 and the Arca profile with sources would have prevented the miss.
- battery_box-1 must/series-contacts (author): A battery-holder skill or catalog entry naming Keystone's snap-on contacts and their 1.52 to 1.78mm panel would have led the agent to them.
- battery_box-1 must/cell-bays (author): A battery-holder recipe stating that the bay pitch follows the dual contact's centres (14.5mm for a Keystone 290/291) would have prevented it.
- battery_box-1 must/spring-preload (author): A battery-holder recipe asking for the bay length checked at both the standard's minimum and maximum cell lengths, with the contact's drawing and force, would have prevented it.
- battery_box-1 must/reversal-ribs (author): A battery-holder skill naming reversal ribs (opening 5.5 to 7mm) and polarity marks as conventional would have prevented it.
- battery_box-1 must/wire-exit (author): A housing or holder recipe naming the chamfered cable exit and an inner strain relief would have prevented it.
- battery_box-2 must/cell-bays (author): A from-mating-part rule that a battery bay's pitch and length come from the named contact's drawing would have prompted choosing the contacts first.
- battery_box-2 must/series-contacts (author): A worked example of a holder built round a named Keystone contact's drawing would have shown the panel and the part number.
- battery_box-2 must/spring-preload (author): A check() template for a spring's preload across a part's length tolerance would have shown what to compute.
- battery_box-2 must/reversal-ribs (author): A battery-holder convention (reversal ribs, polarity marks) in a skill would have surfaced it.
- battery_box-2 must/wire-exit (author): from-mating-part could ask for a chamfered or rounded wire exit and a modelled strain-relief feature.
- switch_plate-1 must/old-screws-reach (author): reviewing-a-design's 'follow every fastener to its far end' could name thread engagement in the mating part as a number to state in a check().
- switch_plate-1 must/seats-flat (guidance): No skill or example describes a wall plate's or cover's skirt that seats on the wall round a device standing proud of it.
- switch_plate-1 must/standard-named (guidance): A wall-plate entry in working-to-a-standard (WD 6 sizes, the oval head's standard, the NEC listing note) would have given the sources and the caveat.
- switch_plate-2 must/old-screws-reach (author): A fitting-parts line asking that a screw's length be checked against the stack it passes and its engagement would have prompted the check.
- switch_plate-2 must/seats-flat (author): An example or skill note that a wall plate is a tray whose rim seats on the wall would have prevented the flat slab.
- switch_plate-2 must/standard-named (author): working-to-a-standard's named-constant rule applied to a wall plate (a source on each line) would have caught the wrong spacing.
- tool_tote-1 must/handle (author): making-joints could say a tote or carry handle is a hardwood dowel pinned through each end, with a pin hole modelled.
- tool_tote-1 must/hand-tools-only (author): making-joints could flag that a groove-bottom box needs a router or plough plane and offer a cleated or screwed-on bottom for saw-and-drill makers.
- tool_tote-2 must/ends-grain-up (author): A woodworking skill line giving 25mm of end grain above a handle hole would have set the check's threshold.
- tool_tote-2 must/handle (author): A making-joints idiom for a dowel handle in end holes, glued and pinned, would have prompted the pin and the hardwood.
- tool_tote-2 must/hand-room (author): A skill number for knuckle room under a carry handle (75mm or more) would have set the check.
- tool_tote-2 must/hand-tools-only (author): The making-joints skill could say that a groove needs a router or plough plane and is ruled out by a saw-and-drill tool list unless the tool is named as bought.
- vesa_bracket-1 must/install-order (author): reviewing-a-design's objections item (listed by the build) asks for the life walked and each reach shown; an install-order check() or measure would have shown it.
- vesa_bracket-2 must/install-order (author): A stated install order with a measure of the space round each head would have met it.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 167; the scorer agreed with 140 of 167 (precision 84%).
Agents' claims to match the conventional design: yes 3, partially 9, no 0, not stated 0.

## Noise

This report compares nothing, so no difference is inside or outside the noise. How far this run alone could be off by chance, from resampling its 12 sessions (90% interval): success rate 0% (0% to 0%); must-haves met per session 36% (26% to 48%). A difference between two runs smaller than that is inside the noise; `report --against` tests each one.
