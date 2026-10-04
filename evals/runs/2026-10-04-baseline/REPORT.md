# Run 2026-10-04-baseline

- Arm: baseline
- Commit: d66acb342001e6c86ec551846f86e19dd584e023
- Models: agent sonnet, scorer opus
- Sessions: 24 (24 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

Success rate on held-out and modification sessions, modification counted twice: **12%** ((0 + 2 x 2) / (14 + 2 x 10)). A session succeeds when its gates pass, every must-have and keep is met and every applicable Check item holds.

## Agreement

Agreement: does not pass, ACCEPTED by the user. 240 of 248 verdicts agree (97%); short of 80% on check/designing-for-fdm/layers, check/designing-for-fdm/standard, check/fitting-parts/from-mating-part.
The user's reason: After the 3 brief rounds the plan allows, agreement is 240/248 (96.8%), must-haves 57/59; the failing Check items (layers, standard, from-mating-part) each have 1-2 splits on 3-4 pairs and the splits are about scorer thoroughness, not brief wording. The user's goal is the improvement signal (recurring failures across sessions), which this run gives; arms are scored under the same frozen brief. User decision 2026-10-04: freeze as is.

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| held-out/drawer_pull | 2 | 0 | 14/16 (88%) | 10.5 | 9% | 176156 | n/a |
| held-out/pegboard_holder | 2 | 0 | 9/18 (50%) | 19.0 | 15% | 266750 | n/a |
| held-out/pi_case | 2 | 0 | 8/18 (44%) | 19.0 | 13% | 314970 | n/a |
| held-out/planter_box | 2 | 0 | 10/18 (56%) | 10.5 | 0% | 206118 | n/a |
| held-out/shaft_collar | 2 | 0 | 5/16 (31%) | 15.0 | 27% | 205632 | n/a |
| held-out/spool_holder | 2 | 0 | 13/22 (59%) | 19.5 | 15% | 305361 | n/a |
| held-out/step_stool | 2 | 0 | 10/18 (56%) | 14.5 | 17% | 221737 | n/a |
| modification/add_shelf | 2 | 2 | 22/22 (100%) | 3.0 | 0% | 93586 | n/a |
| modification/bed_raise | 2 | 0 | 34/34 (100%) | 3.5 | 0% | 96384 | n/a |
| modification/fan_mount | 2 | 0 | 22/24 (92%) | 10.5 | 12% | 204764 | n/a |
| modification/fasteners_m4 | 2 | 0 | 24/24 (100%) | 5.5 | 21% | 129390 | n/a |
| modification/walls_2_4 | 2 | 0 | 23/24 (96%) | 7.0 | 17% | 155108 | n/a |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: author 94, guidance 54.
- drawer_pull-1: must/grip-comfort (guidance), check/designing-an-object/measured (author)
- drawer_pull-2: must/grip-comfort (guidance), check/designing-an-object/loads (author), check/designing-an-object/checks-pass (author), check/designing-an-object/measured (author), check/machining-parts/setups (author), check/mounting-and-bracing/load-stated (author)
- pegboard_holder-1: must/grid-hooks (guidance), must/anti-lift-lock (guidance), must/six-tool-holes (guidance), must/loads-stated (author), must/root-fillets (author), check/designing-an-object/loads (author), check/designing-an-object/checks-pass (author), check/designing-for-fdm/bed-face (guidance), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (guidance)
- pegboard_holder-2: must/grid-hooks (guidance), must/anti-lift-lock (guidance), must/six-tool-holes (guidance), must/root-fillets (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (guidance)
- pi_case-1: must/pi-hole-pattern (guidance), must/microsd-access (author), must/convective-vents (guidance), must/clears-the-board (author), must/walls-2mm (author), check/designing-an-object/explained (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/housing-electronics/walls (author)
- pi_case-2: must/pi-hole-pattern (guidance), must/usb-and-ethernet (author), must/microsd-access (author), must/convective-vents (guidance), must/walls-2mm (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (author), check/fitting-parts/sliding-fit (guidance), check/housing-electronics/walls (author)
- planter_box-1: must/pieces (guidance), must/bottom (author), must/off-the-ground (author), must/fasteners (author), check/designing-an-object/loads (author), check/making-joints/shelf-housed (author)
- planter_box-2: must/pieces (author), must/size (author), must/off-the-ground (author), must/fasteners (guidance), check/designing-an-object/loads (author)
- shaft_collar-1: must/back-cut (guidance), must/clamp-screw (guidance), must/collar-proportions (author), must/square-faces (guidance), must/machined-from-stock (author), must/grip-stated (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/fitting-parts/from-mating-part (guidance), check/machining-parts/setups (author), check/machining-parts/walls (author), check/machining-parts/heads (guidance), check/machining-parts/edges (author), check/mounting-and-bracing/load-stated (guidance)
- shaft_collar-2: must/back-cut (guidance), must/collar-proportions (author), must/square-faces (guidance), must/machined-from-stock (author), must/grip-stated (guidance), check/designing-an-object/options (author), check/designing-an-object/loads (guidance), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/sliding-fit (author), check/machining-parts/setups (author), check/machining-parts/pocket-depth (author), check/machining-parts/walls (author), check/machining-parts/edges (author), check/mounting-and-bracing/load-stated (guidance)
- spool_holder-1: must/hub-fits-hole (author), must/nothing-rubs (guidance), must/loads (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/designing-for-fdm/walls (author), check/fitting-parts/from-mating-part (author), check/fitting-parts/insert-boss (author), check/fitting-parts/sliding-fit (author), check/mounting-and-bracing/load-stated (author)
- spool_holder-2: must/rod (author), must/hub-fits-hole (author), must/spool-clears (guidance), must/nothing-rubs (author), must/print-orientation (author), must/loads (author), check/designing-an-object/options (author), check/designing-an-object/loads (author), check/designing-for-fdm/layers (author), check/designing-for-fdm/overhangs (author), check/designing-for-fdm/bridges (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/fitting-parts/from-mating-part (author), check/mounting-and-bracing/load-stated (author), check/mounting-and-bracing/print-orientation (author)
- step_stool-1: must/feet-outside (author), must/no-wobble (author), must/light-to-carry (guidance), must/child-safe-edges (author)
- step_stool-2: must/treads (guidance), must/no-wobble (guidance), must/housed-treads (guidance), must/child-safe-edges (guidance), check/designing-an-object/loads (guidance)
- bed_raise-1: check/designing-an-object/loads (guidance)
- bed_raise-2: check/designing-an-object/loads (guidance)
- fan_mount-1: must/walls-2mm (author), must/fan-mount (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (guidance), check/designing-for-fdm/standard (guidance), check/fitting-parts/from-mating-part (guidance), check/fitting-parts/sliding-fit (guidance), check/housing-electronics/walls (author)
- fan_mount-2: check/designing-for-fdm/corners (guidance), check/designing-for-fdm/standard (guidance), check/fitting-parts/sliding-fit (author)
- fasteners_m4-1: check/designing-for-fdm/corners (author), check/fitting-parts/sliding-fit (author)
- fasteners_m4-2: check/designing-an-object/explained (author), check/designing-for-fdm/corners (guidance), check/fitting-parts/sliding-fit (author)
- walls_2_4-1: must/walls-2-4 (guidance), check/designing-for-fdm/orientation (author), check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/fitting-parts/from-mating-part (author), check/housing-electronics/walls (guidance)
- walls_2_4-2: check/designing-for-fdm/walls (author), check/designing-for-fdm/corners (author), check/fitting-parts/from-mating-part (guidance), check/housing-electronics/walls (author)

## Attribution

Of 148 misses: none 28, ignored 0, acted 120.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 2 of 120 misses that name one.

Feedback gaps named:
- pegboard_holder-1 must/six-tool-holes (guidance): A note in designing-an-object or a tool-rack example that a screwdriver hole must pass the flat tip as well as the shaft would have prevented the miss.
- pegboard_holder-2 must/six-tool-holes (guidance): Guidance that a tool hole is sized from the widest thing that passes through it (a flat tip), not only the shaft, would have caught it.
- pi_case-1 must/microsd-access (author): A catalog Raspberry Pi 4 with its microSD socket's release type and card protrusion would have kept the agent from relying on remembered push-push behaviour.
- pi_case-2 must/microsd-access (author): A skill rule that the card's end stand at or near the outside face (or a check of the card end's depth against a fingertip) would have caught the recessed card.
- planter_box-1 must/bottom (author): A load-unsupported style lint on a floor piece with no port and nothing beneath it, or a skill line that every floor piece needs a bearing under it, would have caught the hung cleat.
- planter_box-1 must/off-the-ground (author): A woodwork or outdoor resource line that legs on a wet floor need glides, pads or sealed end grain, named in the BOM, would have prevented it.
- planter_box-1 must/fasteners (author): A check or lint that follows screws driven into one post from neighbouring faces and reports where their paths cross would have caught it.
- planter_box-2 must/off-the-ground (author): A woodwork note that end grain on the ground must be sealed or padded, as part of the design, would have prevented the miss.
- planter_box-2 must/fasteners (guidance): No skill gives a wood screw's minimum end distance (at least the board's thickness), so the agent placed the screws at the post's centre without checking it.
- shaft_collar-1 must/back-cut (guidance): machining-parts says a collar is turned but gives no clamp-collar convention (slit, back-cut opposite it, tangential screw); a worked clamp-collar example would have named the back-cut.
- shaft_collar-1 must/square-faces (guidance): machining-parts could say a face that is a stop states its squareness to the bore it is cut with.
- shaft_collar-1 must/grip-stated (guidance): A skill could ask that a clamp's seating torque and holding force cite the maker's chart (e.g. Ruland's) by name.
- shaft_collar-2 must/back-cut (guidance): machining-parts could say a one-piece clamp collar or clamp hub takes a back-cut in the bore opposite its slit.
- shaft_collar-2 must/square-faces (guidance): machining-parts could say a stop face (a collar's, a hub's) is faced with the bore and its squareness stated.
- shaft_collar-2 must/grip-stated (guidance): A machining or fixings resource could give clamp-collar seating torques and holding forces with their sources for the agent to cite.
- spool_holder-1 must/hub-fits-hole (author): fitting-parts could ask that a spigot in a given hole be sized from it with clearance(), which would give 52.4mm, not a bare 50mm.
- spool_holder-1 must/nothing-rubs (guidance): fitting-parts or the bearing catalog could say a free-turning bearing is shielded (608-2Z), not contact-sealed (2RS).
- spool_holder-2 must/rod (author): Saying that ISO 4017 is fully threaded (ISO 4014 has a plain shank), or a catalog M8 with its thread length, would have led the agent to the plain-shank bolt or to the dead-axle statement.
- spool_holder-2 must/hub-fits-hole (author): A from-mating-part rule that a spigot centring a part in its hole is fit(hole, "clearance") would have given 52.7mm in place of a bare 3mm margin.
- spool_holder-2 must/spool-clears (guidance): No skill gives the spool's (or a turning disc's) clearance from the wall, or says how a cantilevered spindle out of the wall compares with a rod parallel to it.
- spool_holder-2 must/nothing-rubs (author): A fitting-parts note that a free-turning 608 is specified as 2Z/ZZ (shielded), not 2RS, would have put it in the BOM.
- step_stool-1 must/feet-outside (author): A footprint/tip check in checks() comparing the feet's extent with each tread's by the 0.1 x height rule would have shown the 10mm side margin.
- step_stool-1 must/no-wobble (author): A note that a step stool needs a rail at the front as well as the back under the treads would have prompted the front stretcher.
- step_stool-1 must/light-to-carry (guidance): No skill gives the conventional board thickness for a load-carrying stool's sides (19mm, 1in nominal).
- step_stool-1 must/child-safe-edges (author): A woodwork skill line asking for a 6mm roundover fillet on a tread's exposed edges and naming the tread surface and foot pads would have prevented it.
- step_stool-2 must/treads (guidance): No skill gives a step stool's minimum tread sizes (EN 14183's 300 x 200mm top step) or says to measure the clear width between splayed sides at the tread's top.
- step_stool-2 must/no-wobble (guidance): No skill says a step stool or open frame needs a rail at both the front and the back to resist racking.
- step_stool-2 must/child-safe-edges (guidance): No skill covers children's furniture: rounding every exposed tread edge and naming a slip-resistant tread finish.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 430; the scorer agreed with 360 of 430 (precision 84%).
Agents' claims to match the conventional design: yes 15, partially 9, no 0, not stated 0.

## Noise

This report compares nothing, so no difference is inside or outside the noise. How far this run alone could be off by chance, from resampling its 24 sessions (90% interval): success rate 8% (0% to 17%); must-haves met per session 73% (64% to 81%). A difference between two runs smaller than that is inside the noise; `report --against` tests each one.
