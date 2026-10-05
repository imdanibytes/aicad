# What 1e found: where aicad's agents fall short, and what to build next

Milestone 1e built an eval harness for aicad. It runs fresh agent sessions on design tasks, blind-scores what they make against must-haves and the skills' Check items, and measures the inner design loop: iterations, regressions, check quality, and how often the agent's self-score agrees with the scorer's. This report holds what the harness found on the fresh set (Task 11a): six new tasks, five runs, 60 scored sessions.

Data behind it, in this folder:

- `misses.json` has every miss a scorer attributed: 648 rows, each with its class and the scorer's suggested fix.
- `opportunities.json` groups those misses into 30 opportunities, keeping the row indices.
- `assign.py` and `build.py` did the grouping.

The per-run reports are `evals/runs/2026-10-05-*/REPORT.md`.

## In short

1. **Half the must-haves were never met.** Of the 50 must-haves across the six tasks, 25 were met in none of the 60 sessions, and no session met all of its task's must-haves. The misses are rarely bad geometry. They are missing knowledge about the object: a standard's numbers, a convention every bought one follows, a load case nobody worked out.
2. **Reviewing harder did not help.** The four arms all checked the agent's work harder on top of the same knowledge: a review step, mutation-tested checks, a separate reviewer, and all three together. None of them raised successes or must-haves, and they cost 7 to 32% more tokens. They also made agents' self-scores *less* accurate: 84% of the baseline's "holds" claims were confirmed by the scorer, against 70 to 79% in the arms.
3. **The levers are knowledge and feedback.** Here is what the scorers said would have prevented each miss:
   - Must-have misses are mostly missing reference data and object conventions.
   - Check-item misses are mostly things a build-time lint or tool could flag.
   - Language gaps are rare, 6 of 648.
4. **Web access does not close the gap.** These runs gave agents only aicad's own docs, skills and catalog. A follow-up web arm let them search for standards, datasheets and plans. It met 36/100 must-haves against the no-web baseline's 35/100. The web found some numbers that every no-web agent had recalled wrongly, such as the 2.375in switch-plate screw centres and the Arca widths. But the must-haves still failed on the conventions and details around those numbers. Key sources were paywalled or blocked, and free summaries disagreed or were wrong. See "Does web access close the gap?" below.

## The arms against the baseline

Each run is 12 sessions: 6 tasks, 2 sessions each. "Self-score confirmed" is the share of the agent's "holds" claims that the scorer agreed with.

| Run | What it added | Successes | Must-haves met | Tokens per session | Self-score confirmed |
|---|---|---|---|---|---|
| baseline | — | 0 | 35/100 | 204k | 84% |
| review | `aicad review` (Task 8, 0f10bc5) | 0 | 31/100 | 219k (×1.07) | 79% |
| strict | `aicad test --strict` (Task 9, 5d29f89) | 0 | 30/100 | 225k (×1.10) | 77% |
| reviewer | reviewing-a-design skill (Task 10, d2fe63f) | 0 | 31/100 | 254k (×1.24) | 70% |
| combined | all three | 0 | 31/100 | 269k (×1.32) | 73% |

None of the arms ships under the adoption rule: success +2, or must-haves +10 points with no drop in successes. Every must-have difference is inside the noise. The reviewer arm's extra tokens are outside it.

## Where the misses come from

The scorers gave every miss a class: author (the agent could have done it), guidance (the skills or catalog lacked the knowledge), or language (aicad could not express it). They also wrote a one-line fix for it.

| Class | All misses | Must-have misses |
|---|---|---|
| author | 501 | 254 |
| guidance | 141 | 84 |
| language | 6 | 4 |

The author/guidance split understates how much missing knowledge drives the result. Many "author" must-have misses read "the agent recalled the wrong number" or "argued the convention away". The agent had no source to check against, so the root cause is still knowledge. The scorers' own suggested fixes show this better:

- 514 gaps mention a skill or data addition, and 163 mention a lint or tool. A gap can mention both.
- 15 gaps say the guidance was already there and was not followed.
- Counted by miss, the opportunities' fixes split as follows:

| Kind of fix | Misses |
|---|---|
| skill text | 255 |
| reference data | 164 |
| lint | 115 |
| tool | 97 |
| language | 3 |

Every opportunity with 8 or more misses recurs in 4 or 5 of the 5 runs. No arm removed any of them.

### Must-haves no session met (0 of 10 sessions each)

| Task | Never met |
|---|---|
| arca_plate | dovetail profile, camera screw, anti-twist, safety stops, machined 6061 (finish), standards named |
| battery_box | series contacts, spring preload, reversal ribs, snap lid, nothing rattles, wire exit, printable box |
| sawhorse | load stated (the tipping force) |
| switch_plate | screw holes (2.375in centres), old screws reach, seats flat, standard named |
| tool_tote | handle (hardwood, pinned) |
| vesa_bracket | VESA pad, shelf fixing, load margin, install order |

These counts use the primary scorer's verdict for each session.

## The opportunities

The 30 opportunities fall into two groups.

- **Cross-task changes** improve aicad for any object.
- **Object knowledge** fixes this task set directly. It only generalises as a pattern: research the object's conventions and record them with sources.

Counts are must-have misses / all misses / sessions.

### Cross-task: lints and tools (build-time feedback)

| Opportunity | Must / all / sessions | What to build |
|---|---|---|
| Load-unstated for every carried part | 2 / 44 / 28 | Today `load-unstated` fires only on hole-pattern joints. It should also fire when a part rests in, sits on or passes through another (a pin in a hole, a cell in a bay, a beam in a housing, a bottom in a groove) and neither face states a load. `aicad review` already said "no port states a load" in some sessions, but the build did not warn. |
| Standards reach the agent | 7 / 31 / 23 | The build never lists working-to-a-standard; its `aicad.toml` says "No build lists this skill". It should list the skill when a docstring, constant or hole pattern names a standard. Also lint any constant marked typical or assumed that has no source on its line. |
| Show access and paths on the model | 16 / 27 / 17 | Add a helper or recipe that shows a driver's access to each screw head and each part's insertion path, checked with `no_interference`. Ask for the install and removal order. Reach was argued in prose every time. |
| Openings sized from the mating part | 4 / 25 / 20 | Add `counterbore()` and `countersink()` helpers sized from a Bolt's head plus `clearance()`. Settle machining-parts' bare DIN 974-1 numbers against fitting-parts' "part plus clearance" rule. Lint an opening that has a bare size and no mating part. |
| Edge breaks | 8 / 24 / 14 | Add a lint for unbroken convex edges and hole mouths on cnc parts, and for bed-face edges on fdm parts. Add an "all outside edges" Chamfer selector, and make a failed Chamfer name the edge that failed. |
| Load direction and hung mounts | 1 / 20 / 9 | Lint a load that lies in its port's face; this was the most common load mistake on brackets. The load-on-brace hint should name the hung-under-a-shelf case, because agents `allow()`ed it away. |
| Setup reach for machined parts | 3 / 15 / 12 | List each feature, edge breaks included, against the setup whose cutter reaches it. Flag a feature that sits on a face clamped in that setup. |
| Never-failing checks at build time | 0 / 14 / 12 | Show `test --strict`'s check-never-fails at build time. Flag checks whose operands are all params, and `gap()`s between two ports that the same joint places. |
| load-across-layers false positives | 0 / 7 / 6 | Stop it firing on a load pressing into a face on the bed plane. It pushed agents to delete loads that were right. |
| Ligament thin-wall | 2 / 5 / 4 | `thin-wall` missed a 0.52mm web between two cuts. |

### Cross-task: skill text and structure

| Opportunity | Must / all / sessions | What to change |
|---|---|---|
| Loads template and sourced factors | 21 / 22 / 21 | Add a loads template to designing-an-object: every carried mass; the tipping force of a free-standing object (load × half-spread / height); sourced design factors, such as 4× for a hung display (IEC 62368-1 §8.7) and about 3× for a carried, knocked-about load. |
| Intake asks what the words imply | 18 / 23 / 18 | Ask how an object is held in its host, and what use instructions the user's stated failure implies ("must not crack" means "tighten snug"). |
| Mating parts as context envelopes | 5 / 31 / 21 | Model the clamp, camera base, switch yoke or monitor as an envelope Part in a context Assembly, with `gap()` and `no_interference`. A bought part with no catalog entry still gets its datasheet's envelope. |
| Options include the convention | 0 / 24 / 24 | The conventional structure must be among the modelled options. The comparison must be a different load path, not a parameter sweep or an option the user ruled out. |
| Fastener far-end check | 12 / 15 / 15 | Give a worked `check()`: head seat + plate + mating part + engagement ≤ screw length, measured on the model. |
| Tool list feasibility | 9 / 12 / 9 | making-joints' bottom-groove item sends every box bottom into a four-wall groove, which a saw and drill can't cut. Give a saw-and-drill row (cleats, or screwed through the walls), and match each cut to a tool the user named. |
| Snap-fit guide | 10 / 23 / 10 | Add a snap-lid example: beams printed flat, a sourced PETG strain limit (today only PLA and nylon), the root fillet measured on the model, a locating lip with a `gap()`. |
| Machined fits and finish | 7 / 15 / 9 | Treat a width that locates in a mating clamp as a toleranced fit. Name the finish (anodize) and its growth. Add a press-fit check from both parts' tolerances. |
| Cut list against stock | 8 / 8 / 8 | Woodwork cut lists nested into standard stock lengths and widths. |

### Object knowledge: reference data and conventions

The catalog holds screws, inserts, a 608 bearing and USB-C. working-to-a-standard covers Gridfinity, flanges, D-shafts, NEMA motors, DIN rail and ISO screws. Nothing below is in either.

| Opportunity | Must / all / sessions | What to add |
|---|---|---|
| Camera quick-release plate conventions | 34 / 34 / 10 | End anti-twist lip, M3 safety stops at both ends, a 9.5–11mm plate, nothing proud of the bearing face, a captive screw in a slot |
| Battery-holder conventions | 28 / 28 / 10 | Reversal ribs (5.5–7mm opening), polarity marks, venting, 2mm walls, a cable exit with a chamfer and strain relief |
| Battery contacts and AA cells in the catalog | 27 / 30 / 10 | Keystone 209/228/290/291 contacts (1.52–1.78mm panel, 14.5mm pitch, spring lengths and force), IEC 60086 AA min/max, a preload check at both cell lengths |
| Arca-Swiss and ISO 1222 table | 25 / 34 / 10 | 38mm base, 45° bevels to about 32.8mm, about 5mm edge; 1/4-20 screw with 4.5mm protrusion and 5.5mm socket |
| Cover/wall-plate structure | 21 / 22 / 10 | A skirted tray with pads in one plane, a bevelled front edge, the cosmetic face on the bed |
| Carry-handle conventions | 19 / 20 / 10 | A hardwood dowel, pinned; 25mm of wood above the hole; 75mm+ knuckle room; end grain running up |
| NEMA WD 6 wall plates | 16 / 28 / 10 | Toggle plate screw centres 2.375in. All 10 switch-plate sessions, in every run, used 3.281in, the device-mounting spacing. Also a #6-32 oval head, the plate outlines, the opening, and a switch envelope. |
| Wood screws and timber | 16 / 19 / 16 | A countersunk wood screw in the catalog; embedment about 7 shank diameters; sourced timber sizes and SPF Fb; a beam that bears in a notch, not on bolts in shear |
| VESA FDMI MIS-D | 10 / 17 / 9 | A pad of at most 115 × 115mm with rounded corners, 5mm holes, 10mm screws in a 2.6mm pad |
| Hung-fixing withdrawal | 10 / 14 / 10 | The Wood Handbook withdrawal formula, through-bolting through a shelf, fixing-row spacing against the prying moment |

### Language

- **Slots can't carry hardware** (3 misses). `port()` refuses a slot, so agents gave up the camera plate's sliding screw slot.
- **Chamfers after fillets fail.** Some edge-break misses were the kernel failing a chamfer after a fillet. That is an OpenCascade issue to catalog.

## Does web access close the gap?

The web arm ran once all five arm runs were scored, as `2026-10-05-web` (harness commit 9d3c1d4). It used the baseline's checkout, skills, tasks and scorer. The only difference is one extra source in the brief: WebSearch and WebFetch for standards, datasheets and conventions, with each value's page cited beside it. aicad's own source stayed off limits.

| | Successes | Must-haves met | Tokens per session | Self-score confirmed |
|---|---|---|---|---|
| baseline (no web) | 0/12 | 35/100 | 204k | 84% |
| web | 0/12 | 36/100 | 231k (×1.13) | 82% |

Per task, must-haves met with web against without:

| Task | Web | No web |
|---|---|---|
| tool_tote | 11/18 | 9/18 |
| sawhorse | 8/14 | 11/14 |
| arca_plate | 7/18 | 3/18 |
| vesa_bracket | 4/16 | 4/16 |
| battery_box | 3/18 | 2/18 |
| switch_plate | 3/16 | 6/16 |

Every difference is inside the noise. Must-have scorer agreement is 24/26.

### What the web fixed

- **Single numbers that every no-web agent recalled wrongly.** Both switch plates found the 2.375in toggle-plate screw centres, where all 10 no-web plates used 3.281in. Both camera plates found the Arca 38mm and 32.8mm widths. One found the ISO 1222 anti-twist pin's 14mm offset, and one used an end lip. That is the only time a never-met must-have, anti-twist, was met.
- **Sourced engineering values.** Agents found NDS and EN 338 timber strengths, APA wood-screw withdrawal, a sawhorse tipping calculation, tote handle ergonomics (25mm over the hole, a 30–45mm grip, 75mm+ hand room), and saw-and-drill tote plans with a screwed base instead of grooves.

### What it did not fix

- **The must-have still failed around the number it found.** Both switch plates had the right spacing but failed screw-holes: one used a counterbore instead of the oval head's countersink, and the other a 4.01mm hole from a web table (#6-32 wants about 3.7mm). Both camera plates had the right widths but **put the dovetail upside down**, because no source said which face is the wide one.
- **The sources aren't there.** VESA FDMI, NEMA WD 6 and ISO 1222 are paywalled. Their free summaries confuse the VESA bracket pad (at most 115mm) with the monitor's 117mm flat area, so both web brackets used 116–129mm-wide pads. No agent found battery-contact or spring dimensions: RS, Printables and others returned 403. Search snippets offered wrong switch-plate spacings (3.281in, 3-5/32in) alongside the right one.
- **Conventions are not looked up.** Agents search for the numbers they know they need. They don't search for what a conventional design has that they didn't think of. No web session added battery reversal ribs, Arca safety stops, a switch-plate skirt, a pinned hardwood handle, a VESA install order, or the plywood sheet's weight in a sawhorse load.
- **New errors appear.** Opposed sawhorse leg screws collided. A sawhorse beam rested on a ramp instead of bearing on the legs. A tote bottom hung on screws in withdrawal. A battery string was wired without alternating the cells.

### What this means for the opportunities

- **The reference data should be built into aicad, not left to search.** A card for each common standard can hold what search could not reliably supply: the paywalled values, which face is which, the hole form, and the bought part's drawing. The user's proposal fits here (2026-10-05): spec "cards", plus a way to declare that a feature follows a card, e.g. `self.follows(vesa.MIS_D(100), pad=..., holes=...)`. aicad would then check the card's rules on every build: the pad no wider than 115mm, holes on the square, a dovetail wider at the clamp face, the screw-hole form. Each failure would cite its source. Every wrong number above is a rule such a card would have caught.
- **Conventions need a prompt, not a lookup.** The cross-task skill changes above still apply with web access: intake questions, the conventional structure as a modelled option, a load case that lists every carried mass, and mating parts as context. So do the lints.
- **For objects with no card,** web research works as a fallback for numbers, with a source on every constant, but it can't be relied on for correctness. The lints and `follows()`-style checks are what catch its errors.

## Things to read these numbers with

- **The web arm ran on the same fresh tasks as the other five runs.** That's sound because it changes nothing in aicad, so nothing in it was shaped by these tasks. The five main runs are the no-web measure of what aicad itself supplies.
- **The web arm's scoring was not blind to its condition.** Its brief asks agents to cite each value's page beside it, so a scorer can tell a web-arm project from a no-web one by the URLs in its code and report. The scorers were never told the arm, and the reference and evidence rules were the same, but the web-versus-baseline comparison should be read with that in mind. This is a known limitation of the harness (1e spec, Decision 38), not fixed in code.
- **The fresh set is no longer clean.** Anything built from these gaps should be measured on a new held-out set, the way 11a made the fresh set after the baseline shaped Tasks 8–10.
- **The baseline's scorer agreement falls short of 80%** on one check item: checks-pass, 2 of 3 double-scored sessions. The user accepted it on 2026-10-05; it changes no conclusion.
  - Three arms also fall short on a few check items: strict on 1, reviewer on 4, combined on 6.
  - Must-have agreement is 96–100% in every run.
- **The opportunity counts come from one grouping pass** over the scorers' text. Treat the order as a guide, not a measurement. The scorers' own fix suggestions are in `misses.json`.

## Suggested next round

1. **Cross-task lints and tools first**, because they help every object:
   - load-unstated for carried parts
   - the load-direction lint
   - the load-across-layers false positive
   - standards routing and unsourced constants
   - never-failing checks at build time
   - edge breaks
   - the access and path helper
2. **Skill structure:**
   - the loads template
   - intake questions
   - options-include-the-convention
   - mating parts as context
   - the tool-list fix in making-joints
3. **Reference data, as cards aicad checks:** spec cards with sourced values and measurable rules, and a `follows()` declaration that binds a feature to a card so the build checks it. Wall plates, VESA, cells and contacts, camera plates, wood screws and timber are the cards these tasks needed. The web arm shows search alone doesn't replace them. This needs a design pass (brainstorm, then spec) before any code.
4. **Measure it** on a new set of fresh tasks, with the same harness, against a fresh baseline.
