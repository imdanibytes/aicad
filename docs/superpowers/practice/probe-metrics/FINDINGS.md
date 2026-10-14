# Probe findings: nine runs over eight designs

What the probe agents did, what they got stuck on and what they had a hard time finding, across:
- the W1 probes (router baseline, cable baseline, cable after-probes a and b);
- the four fun probes (Strandbeest, orrery, SCARA, CoreXY, the last in two runs).

The measured figures are in `all-probes.md` and `all-probes.json` (made by `evals/probe_runs.py`). Everything else here comes from reading the nine reports and the transcripts call by call.

Costs are API-equivalent: Sonnet-class list prices of $3/M input, $15/M output, $3.75/M 5-minute cache writes and $0.30/M cache reads. A subscription isn't billed this way.

**Estimates.** An estimate of "calls" is the calls a fix in this document would have saved: workarounds, chasing an error, failed hunts and shell mistakes. It comes from reading the transcripts and is good to about ±30%. An estimate of "$" is those calls times that run's mean cost per call. An estimate of "minutes" uses measured build times where there are any, and otherwise those calls times that run's mean minutes per call.

## The short version

- **Waiting on builds is the biggest cost.**
  - The runs spent 7h01m of 12h56m wall (54%) in builds, tests, renders and exports, or waiting on background builds.
  - Builds over 5 minutes let the prompt cache expire, so the whole context is written again. That cost **$39.43 of the $133.11 total (30%)**: $13.50 in cable b and $18.39 in CoreXY run 2.
  - Five runs built their own way to run only some checks: an environment flag, a bit mask passed as a `Length`, a cables-only shell file, and four part files. `aicad build --only/--skip` landed after eight of the nine runs.
- **Finding things is still hard.**
  - 200 of 925 calls (22%) were lookups.
  - Every run grepped the help or the repository, and five runs saved every help topic to files just to grep them.
  - There are 18 "found but didn't answer" cases (the table below): the agent opened the right page, catalogue line or message and still had to introspect Python, write a test part, or guess.
- **Rotary motion is second-class.**
  - `covers`, `drives`, a belt's tensioner and a two-joint sweep take Slides only, and `turns` takes one Swing.
  - The SCARA wrote its own inverse kinematics and workspace check. The Strandbeest wrote its own linkage solver and swept the crank with 36 separate builds.
- **Frame strength (`holds`) is too slow on a real frame.** It took about 25 minutes and 7-9GB of RAM per load case on the CoreXY's 63-part frame. It can also pass vacuously ("worst member x1e-17").
- **Agents truncate aicad's output.**
  - 174 of 374 aicad calls (47%) were piped through `cut -c1-N`, mostly at 200 to 300 characters. 44 of 149 build commands also filtered out the part tree with grep.
  - A message whose fix comes after its first 200 characters loses the fix. One `aicad test` message lost its `__main_part__ = None` fix exactly that way.
- **The probes' own shell mistakes** (zsh globs, BSD `sed -i`, `echo =====`, zsh's lack of word splitting, blocked `sleep`): 47 incidents, about 44 calls, in all nine runs. A shell block in the brief, and in `docs/guide/claude-code.md`, would prevent nearly all of them.

## Runs

| Run | What it built | Checks passing | Calls | Lookup calls (self-reported learning) | Avoidable calls, est. (self-reported stuck) | Wall time | Build-wait share | Cost (of it cache rewrites) |
|---|---|---|---|---|---|---|---|---|
| router baseline (pre-R1, 10-12) | Moving-table router: three SFU1204 ball-screw stages, MGN12, NEMA 23, 6061 plates, a 500W spindle; 48kg | 120, plus two variant poses (120, 117) | 81 (said ~105) | 23, 28% (~24) | ~27 (none given) | 54m31s | 32% | $7.86 ($0.00) |
| cable baseline (after R1, before W1) | Seven cables as straight cylinders, cut list from a 250-line Python script of its own | 219 (156 machine + 63 own `no_interference`); bend, fill and length in its own script | 88 | 18, 20% (n/a) | ~34 (15 stuck points) | 1h03m | 44% | $10.11 ($2.60) |
| cable after a (W1) | Seven cut cables and three stock leads, three limit switches, a speed controller; **motor cabling copied from `examples/router`** | 300, at two poses | 89 (said 86) | 25, 28% (27) | ~27 (8) | 43m46s | 27% | $8.25 ($0.00) |
| cable after b (W1, example closed) | The same seven and three; its own R48 30mm chain turned end for end, a riser, 34 clips of its own | 288; at the far pose, all but `feet_ok` (12.1kg on 12kg) | 97 (~96) | 22, 23% (~36) | ~39 (~5) | 2h01m | 57% | $25.02 ($13.50) |
| Strandbeest | One Jansen leg plus the two-leg stretch; three bar layers, a hand crank; 923g | 185 (one leg, at 24 angles), 461 (two legs, at 36) | 78 (77) | 14, 18% (23) | ~34 (19) | 55m14s | 40% (49% with its sweep script) | $6.46 ($0.00) |
| orrery | Sun, Earth and Moon; one crank turn is a sidereal month; six meshes, nested tubes; ratios within 0.056% | 215, at three dates | 102 (~100) | 24, 24% (34) | ~46 (14) | 55m08s | 40% | $9.05 ($0.00) |
| SCARA | Two-link SCARA on 6002 pairs, belts 5:1 and 3.75:1, a servo pen lift; **the pen-lift cable isn't routed** | 131 | 119 (said ~175) | 32, 27% (~45) | ~53 (~10) | 1h31m | 49% | $13.38 ($0.00) |
| CoreXY run 1 (cut off by a restart) | 2020 frame, two-belt XY, three Z screws, cables | not green: the XY sweep, the Z motors' reach and the frame `holds` failed; the full build timed out at 600s | 141 | 29, 21% (n/a) | ~60 (n/a) | 1h33m | 41% | $24.99 ($4.94) |
| CoreXY run 2 (continued run 1) | Finished run 1: raised the belt planes, machined corner stands, a gantry `holds`, four part files | 237 + 37 + 36 + 37 over four part files; the frame file alone took 51min | 130 (129) | 13, 10% (24) | ~48 (14, 12 of them waits) | 3h18m | 85% | $27.99 ($18.39) |
| **All** | | | **925** | **200, 22%** | **~370, ~40%** | **12h56m** | **54%** | **$133.11 ($39.43)** |

Notes:
- **Two baselines measure things since fixed.**
  - The router baseline ran before R1. Ball screws, BK/BF supports, spindles, extrusions and N-slide `turns` have landed since, and four of its small items were fixed on master (`f1e9e9db`, `d89e677a`, `75f603e0`).
  - The cable baseline ran before W1, which added `Cable` and `cables_ok`.
  - Read both baselines for the themes that persist, not for current gaps.
- **"Build-wait share"** is time in build, test, render and export, plus time waiting on background builds, over wall time. The Strandbeest swept its crank with a script of `measure --checks` calls. The analyser doesn't count those as building, so 49% is the truer figure.
- **CoreXY run 2's transcript recorded only the streaming-start usage for each message**, so the analyser reads 1,729 output tokens.
  - Scaled from run 1's tokens per character, the true figure is about 30k. That adds about $0.45; the cost is otherwise right.
  - The analyser should flag a run averaging under about 50 output tokens a message.
- **Self-reported call counts are unreliable:** the SCARA said ~175 against 119, and the router ~105 against 81. Use the analyser.
- **Cost by design:** the CoreXY's two runs came to $52.98 and the three cable runs to $43.38. The Strandbeest, the cheapest design, cost $6.46.

## Found but didn't answer

In each case the agent reached the right help page, catalogue line, guide or message, and still had to probe the API, introspect Python, write a test part or guess.

| # | Run | What it read | What it still had to do | Calls | Fix |
|---|---|---|---|---|---|
| 1 | orrery | `aicad catalog 608`: "your own: Bearing(name="6000", bore=10\*mm, od=26\*mm, width=8\*mm) (a BallBearingSpec(...) of aicad.parts adds its shoulders)" | `BallBearingSpec(..., shaft_shoulder=33*mm)` crashed with a bare traceback, `AttributeError: 'Quantity' object has no attribute 'source'`. Then "bad-card: 33mm has no Source". It introspected `sourced`, `Source` and `SOURCE_KINDS`; a grep of the guides for `Source(` found nothing | 5 | Accept plain lengths, labelled typical. Or show the working form, `sourced(33*mm, Source(title, where, kind))`, in the "your own" line and in `bad-card` |
| 2 | router baseline | The catalogue's "your own" lines | Dumped the dataclass fields of 11 specs, then introspected `sourced`, `Source` and `SOURCE_KINDS` for its own spec values | 3 | As 1, plus `aicad help <Name>` (quick fix 6) |
| 3 | SCARA | `aicad catalog nema`, `help belts` (drives) | `NEMA17.holding` raised `AttributeError`; `dir(NEMA17)` found `NEMA17.torque.holding` and its `.tolerance` (the LOW band). Its words: "I found that attribute by introspecting the spec in Python; it is not in the docs." | 2 | The catalogue line names the attribute path (`torque.holding`) and its tolerance band |
| 4 | SCARA, orrery, Strandbeest | `help api` lists `planar_motion` | Grepped help, guides, skills and examples: nothing describes it. The SCARA: "`planar_motion` is exported but undocumented." | ~4 in 3 runs | Document it in `help gears`, or unexport it |
| 5 | SCARA | The servo pen-lift recipe, the only place `Swing` is documented | Wrote a four-call test part to learn that `turns` takes one Swing. Learned from refusals that `covers` ("covers by is the slides the tip reaches over") and `drives` ("a belt link drives a Slide") take no Swing | ~7 | A "what takes a Swing" table (quick fix 7) |
| 6 | orrery | `help gears`, `help api` | `dir(Mesh)` and `inspect.signature` on ten names (BallBearing, Rod, BallBearingSpec, Train, Swing, turns, meshes, SpurGear, ...) | 3 | `aicad help <Name>` |
| 7 | router baseline | `help api` | Read the docstrings of `joint`, `Slide`, `Train`, `LeadScrewPair`, `turns` and `drives` through `inspect.getdoc`. They exist and are good, but are reachable only through Python | 2 | `aicad help <Name>` |
| 8 | CoreXY run 1 | `help cutting` and `docs/guide/router.md` name `Extrusion`, `TNut` and `Bracket` | No example uses them: five greps across the examples and skills, then three test builds to learn the slot ports' frames. Then `port-mismatch t.nut_a.slot (HNTT5-5) joined to t.br.face_a (HBLFSN5)` with no hint, and three more calls inspecting ports | ~11 | A 2020-frame example, or a worked corner in `help cutting`. And a port-mismatch message that names what each port joins to |
| 9 | CoreXY runs 1 and 2 | `help belts`: a smooth idler stack, `mech.Idler([...])` | `belt_ok`'s `faces` rule crashed: "the kernel failed to measure this check (cannot access local variable 'need' ...)". 12 calls bisecting variants, then introspecting `BeltRule` to filter the rule out. Run 2 found it again (2 calls) | 14 | A bug: fix it |
| 10 | orrery | `help frames`: "a face's frame is at the centroid of the face's area" | `Holes(...).through(slot_face)` put the D-bore mid-slot. The only symptom was an overlap in `no_interference`, with no hint | 1-2 | When an overlap involves a `Holes` placed without `at=`, say it sits at the face's centroid |
| 11 | Strandbeest | `help holes`: the D-bore's flat is on +v | A slot turned 180deg flipped the flat; three failing builds before it found why | 4 | `hole.bore(..., flat="+y")`, or a doc line: the flat follows the sketch's turn |
| 12 | orrery | `help structure`: `Support` takes a part | `holds` can't take a bearing as a support, so it assumed the arm rigid on the tube | 1 | A doc line, until bearings join a frame (capability 1) |
| 13 | cable b | `help cables`: "d/2 off, up to 1mm more" | Learned why only from 0.06mm³ `clear` failures, one 3 to 7 minute build each. Its words: "I learned three rules only from failures" | ~3 builds | One line on why: the span bends away just past the pad |
| 14 | cable b | The build's chain layout string, after the build | Inferred the chain's slot positions from a turn error ("41.3mm between them"); its first lanes were wrong | 2 | Slot ports on the chain (W2) |
| 15 | orrery | `mech.turns(..., also=)` | A handle touching a flange failed with "the train binds as it turns: place every member at train.poses(input)[member]", advice for a train member, not a handle | 1 | Give that advice only when both parts are members of the train |
| 16 | SCARA | `check(name, ok, detail)` | The detail isn't shown on a pass, so it put its numbers into the check names | 1 | Show the detail on a pass under `--checks` |
| 17 | Strandbeest | `aicad test`'s ambiguous-part message, which gives the fix (`__main_part__ = None`) | The fix came after 300 characters and its `cut -c1-300` dropped it, so it moved the file out of `parts/` | 1 | Put the fix in the first 200 characters (quick fix 4) |
| 18 | CoreXY run 2 | The brief: "the designing-an-object skill has a resource on when to build" | Its glob `resources/*build*` found nothing: it is a section of the skill, not a file | 1 | Brief wording |

## Themes

Each theme gives how many runs hit it, its cost (calls, minutes, $), examples in the agents' words, and whether it needs a quick fix or a capability.

### 1. Discovery and docs

- **Runs:** all 9.
- **Cost:** about 63 avoidable calls, ~46 minutes, ~$8. That is beyond the 200 lookup calls a run needs anyway.
- **Kind:** quick fixes.

What happened:
- **No search across the docs.**
  - Five runs saved every `aicad help` topic to files and grepped them: cable baseline, Strandbeest, orrery, SCARA and CoreXY run 1.
  - Every run grepped help output or `docs/guide`, `src/aicad/skills` and `examples/`: about 57 grep calls in all.
  - In zsh, 13 of those greps aborted on an unquoted `--include=*.md` (theme 11).
- **Names without descriptions.** `aicad help api` lists names, "the signatures a name alone does not give", but no docstrings. Four runs used Python to read them: the router 5 calls, the orrery 3, the SCARA 2 and CoreXY run 1 1. The docstrings exist and read well, but nothing in the CLI prints them.
- **Swing is hard to find.**
  - Three runs hunted for `Swing` and `planar_motion`: the SCARA 6 calls including its test part, the orrery 4 and the Strandbeest 2.
  - `Swing` is described only through the servo pen lift. What a Swing can and can't feed (`turns`, `covers`, `drives`, a tensioner) is learned by refusal.
- **Catalogue misses are dead ends.**
  - 31 catalogue lookups missed. With no query, `aicad catalog` is a usage error, which four runs hit.
  - On a miss it suggests a template for your own bolt (`your own: Bolt(name="M8", ...)`), whatever was asked: "hotend", "limit switch", "drag_chain".
  - It doesn't match its own kind names: `aicad catalog drag_chain` misses although results print `drag_chain IGUS_...`, while "drag chain" matches.
  - `aicad card nema` answers "no card named 'nema'; did you mean nema (nema_motor) ...".
- **Examples that answer too much, or nothing.**
  - No example uses `Extrusion`, `TNut` or `Bracket` (CoreXY run 1, ~8 calls).
  - `docs/guide/cables.md` points to `examples/router`, which already holds the cable probe's answer, so after-probe a copied it.

Examples:
- Cable baseline (before W1): "grep of all 16 help topics finds no cable, wire, harness or conductor."
- Orrery: "The catalog line "your own: Bearing(name=...)" does not lead to the working form."
- SCARA: "Only the servo recipe documents Swing, Follower and Slide-like motions. `planar_motion` is exported but undocumented."

What improved: catalogue misses fell from 11 in the router baseline (before R1) to 0 to 3 a run after R1, except for the parts aicad lacks (theme 7).

### 2. Errors that don't name a fix, and fixes that come too late

- **Runs:** all 9.
- **Cost:** about 59 calls, ~45 minutes, ~$8.
- **Kind:** quick fixes (messages), plus two crash bugs.

Messages that cost calls:
- **Crashes inside checks:**
  - `belt_ok`'s `faces` rule on a smooth bearing stack: "the kernel failed to measure this check (cannot access local variable 'need' where it is not associated with a value)". 14 calls over the two CoreXY runs.
  - `holds` with a modelled thread: "'ThreadSpec' object has no attribute 'purpose'". 2 calls.
- **Bare tracebacks:**
  - The orrery's bearing shoulders: `AttributeError: 'Quantity' object has no attribute 'source'`.
  - A method named like a port: `AttributeError: 'function' object has no attribute 'motion'`. Ports and parameters get a clear `duplicate-name`; methods don't.
- **Messages that state the problem but not the fix:**
  - `port-mismatch t.nut_a.slot (HNTT5-5) joined to t.br.face_a (HBLFSN5)` (3 calls).
  - `Swing about is a frame or datum port on its axis ..., got <aicad.core.datums.Datum object at 0x10ebbd7e0>`: the agent had passed the Datum feature, not its port.
  - `UnitError: cannot express 45.9313mm in 'mm'`: `.to()` wants the unit `mm`, not the string (2 calls).
  - `unit-mismatch: cannot add 0mm and 2.9e-16` with no expression named.
  - In the router baseline, before R1: `Holes(5.5mm), no hole spec` on custom bearing blocks. It tried three hole diameters.
- **Wrong advice:** "the train binds as it turns ..." for a handle touching a flange (orrery).
- **No message at all:**
  - A hole at a face's centroid shows only as an overlap (orrery).
  - A D-bore flat flipped by the sketch's turn (Strandbeest, 4 calls).
  - Two checks treated a terminal on its board's edge differently (cable b; one `sits_on` rule since W1 fix batch 5).
- **Fixes cut off.** 47% of aicad calls were piped through `cut -c1-N`, mostly at 200 to 300 characters. The long failures put the fix last: `reach`'s "fix: an access hole ≥ Ø3mm ...", and `holds`' multi-clause folds.

Messages that worked, and are worth copying:
- `screw_fits`: "M3x10 engages 7.2mm, deeper than the 6.7mm insert hole: it bottoms out; M3x8 engages 5.2mm".
- `reach`: "fix: a ball-end key tilted 12.5deg toward (...) clears it (tool=ball_key()); or an access hole ≥ Ø4mm".
- `unknown-param`: "... vary a plain attribute with a subclass".
- `bad-cable`: "add self.port("z_motor", self.z.motor)".
- `gap()` in `measure`: "gap() is a check ...; measure the same value with distance(a, b)".
- `bad-belt`: "t.gl (20T idler) is toothed but runs on the belt's back: wrap it the other way ...".
- A cable's turn: "move link1.join 21.9mm further from motor_e.lead".

Each names the next value or the next call, early in the line.

Fixed since: W1 fix batch 4 made a parameter that shadows a port name the port (cable a spent 4 calls on it). Commit `d89e677a` puts the first error's code on the counts line.

### 3. Build speed and check selection

- **Runs:** all 9 waited; 5 built their own way to run a subset of the checks.
- **Cost:**
  - 7h01m of 12h56m wall in builds or waiting on them (54%).
  - $39.43 (30% of the bill) in cache rewrites after builds longer than 5 minutes.
  - About 32 calls building the subset workarounds; plus CoreXY run 2's 23 waits and polls.
- **Kind:** check selection is a quick fix and has landed. Faster checks are a capability (the user has deferred performance; see capability 3).

The workarounds:
- **SCARA:** an environment flag `SCARA_FAST` that skips the sweeps (25s against 150s builds). Its words: "each trial costs a 2.5 min build".
- **CoreXY run 1:**
  - An environment variable `QUICK`, then `ONLY=holds,belts`. That returned "ok — 60 checks passed" in 1.1s: the cache served the previous run, because it keys on sources, not the environment.
  - Then `only: int`, refused (an int isn't a parameter), then `only: Length = 0 * mm` used as a bit mask.
- **CoreXY run 2:** four part files selected by that mask, with shell scripts to run check groups in the background. Its words: "Any edit, even a comment, makes the frame check take about an hour again."
- **Cable b:** a cables-only `parts/dev.py`. Its words: "That took about 12 build cycles at 3 to 7 minutes each."
- **Orrery:** iterated with `measure` and `render`, which skip the checks: "I could not run one named check."

Builds over 120s:

| Run | Builds over 120s |
|---|---|
| cable baseline | 2 |
| cable b | 13 (7 over 5 minutes) |
| orrery | 5 |
| SCARA | 9 |
| CoreXY run 1 | 3, each hitting the 600s default timeout |
| CoreXY run 2 | 3, each hitting the 600s default timeout |

Since: `aicad build/test --only/--skip` landed (`ea4871f4`, 10-14 02:44 BST) during CoreXY run 2, after the other eight runs. "When to build" landed in the designing-an-object skill at 10-13 23:25 BST, during the fun probes. What's left is making them known (quick fix 2).

### 4. Rotary joints are second-class

- **Runs:** 3 (SCARA, orrery, and the Strandbeest through theme 5), plus the router baseline's two-slide `turns`, fixed in R1.
- **Cost:** about 17 calls and ~12 minutes outside the linkage. The SCARA's own checks and its four Swings were most of it.
- **Kind:** capability.

What a Slide gets and a Swing doesn't:
- `covers(tip, area, by=[...])`: Slides only.
- `turns`: a list of Slides, or one Swing and its Followers. Two joints were swept one at a time, each over a window computed by the agent's own inverse kinematics.
- `drives`: a belt link drives a Slide, so there is no joint torque from a tip force. The SCARA wrote that `check()` by hand.
- A belt's tensioner: only an idler's Slide, not a motor slid in slots (SCARA, CoreXY).
- `Swing.to()` outside the swing's range fails, so the SCARA declared four Swings: two windowed for `turns`, two full-range for `reach` and `cables_ok`.
- A part inside a carried sub-assembly can't be listed in `carried=` ("head.servo is inside head, which does not export this motion").

In the agents' words:
- SCARA: "Wanted: `mech.covers(tip, sheet, by=[shoulder, elbow])`. Got: "covers by is the slides the tip reaches over"."
- SCARA: "Wanted: `turns(self, [shoulder, elbow])`. Got: "turns takes a list of Slides or a Swing and its Followers.""
- Strandbeest: "mech.turns takes Slide, Swing, Train and gear sets only."

### 5. Linkages

- **Runs:** 2 (Strandbeest, and the SCARA's two-link kinematics).
- **Cost:** about 22 calls and about 22 minutes of sweep builds: 36 builds x 27s, then 24 x 12.6s.
- **Kind:** capability.

The Strandbeest wrote four scripts of its own:
- `kin.py`: five circle intersections, the branch chosen by eye.
- `layering.py`: the fewest bar layers, by brute force.
- `analytic.py`: capsule clearances every 0.5deg, because aicad checks nothing between sampled angles.
- `sweep.sh`: one `measure --checks` per crank angle.

It placed 14 parts and 11 pins with computed `.at()`. The foot's stride, step height and flat came from its own script; aicad gave only the foot's position at each sampled angle. It reported 19 calls as stuck. In its words: "Wanted: declare 7 bodies and 10 revolute pins, drive one pin, and have aicad solve the loop, reject branch flips and move the parts."

### 6. Gears on a moving carrier

- **Runs:** 1 (orrery). It sits next to the planetary-gearbox north star.
- **Cost:** about 11 calls, ~12 minutes.
- **Kind:** capability, with two quick parts (a ratio check, a phase helper).

What it had to work round:
- **No carrier that moves:** `Planetary` has a fixed carrier. The orrery split the machine into two frames, a base train with the arm carried for the year, and the arm as a sub-assembly with a relative-angle parameter. aicad never checks that the two frames agree.
- **No ratio search for a compound spur train:** four brute-force search scripts of its own (`tools/tooth_search.py`).
- **A phase that isn't periodic:** a 360deg change of the input moves a driven gear's turn by 360 x za/zb. Its first epoch phase put the Moon 134deg off.
- **Ratios checked by hand:** a `check()` it formatted itself.

In its words: "Wanted: declare gears Gc, J, Gp on the Earth arm, with the arm turned by its own train, and sweep the year ... no aicad object does this."

### 7. The thin hardware catalogue

- **Runs:** 8 of 9.
- **Cost:** about 31 calls writing parts aicad lacks, ~24 minutes, ~$4. That excludes the 34 clips (theme 9).
- **Kind:** capability (breadth). Each entry is quick; the set is a milestone.

What the probes wrote themselves:
- **Fasteners:** washers, spacers, hex bolts, nyloc nuts, shoulder screws (Strandbeest); retaining rings, E-clips and collars (orrery). M3 is a socket cap and a nut size.
- **Shafts and bearings:**
  - D-cut rods (orrery's `DRod`; the gearbox example does the same by hand).
  - Hollow tubes (SCARA; `catalog tube` misses in the orrery).
  - Bearings outside the catalogue: 6806 (orrery), 6002 (SCARA, which also needed `shoulder=26*mm`).
  - Pulleys by bore: an 80T and a 60T on 15mm (SCARA).
- **Electrical:**
  - Limit switches, endstops and sensors: `catalog switch`, `limit`, `endstop` and `sensor` all miss (cable a; cable b and the baseline wrote their own).
  - Speed controllers and the spindle's volts and amps (all three cable runs).
  - Board connectors as ports (cable b, cable baseline).
- **Printer parts:** a hot end, a fan, a heated bed, a thermistor, all misses (CoreXY run 1).
- **Ratings:** T-nut and screw proof loads, so metal-on-metal joints aren't rated (CoreXY).
- **Before R1:** ball screws, BK/BF, a spindle, extrusions and MGN15 were missing in the router baseline. All of these except MGN15 have landed since.

In the agents' words:
- Strandbeest: "No washer, spacer, hex-head bolt, nyloc nut or shoulder screw in the catalog".
- Cable a: "`aicad catalog switch`, `limit`, `endstop` and `sensor` all say `no catalog item matches`".

### 8. Frame strength (`holds`): speed and vacuous passes

- **Runs:** 4 (both CoreXY runs, router, SCARA), and the orrery can't support a frame on a bearing.
- **Cost:**
  - About 38 calls.
  - About 3h of the two CoreXY runs' waiting: about 2h of run 2's 2h11m, plus two 600s timeouts and a 10m50s build in run 1.
  - About $7 in calls, plus most of CoreXY run 2's $18.39 in cache rewrites.
- **Kind:** capability (speed, load cases, fidelity), with a quick fix (a vacuous-pass warning).

What happened:
- **Speed:** each belt's case took about 25 minutes and 7-9GB of RAM, and the default 600s timeout killed it. The agent wrote a 12s `corner_holds` mini-check and split the checks into four part files.
- **Vacuous passes:**
  - CoreXY: "the result was "worst member x1e-17" and a pass, because a lone belt's loads are balanced away".
  - Router baseline: "my x-direction case returned 0 mm, a vacuous pass, and I dropped it".
- **Load cases:** separate cases make one belt alone yaw a CoreXY's gantry, so the agent wrote four `Load`s by hand. It wanted summed cases.
- **The model:**
  - One slicing axis per part loses an L-shaped post's moment.
  - A wide base plate is one 1-D beam ("base is free to turn about x").
  - `holds` can't cross a bearing (SCARA, orrery).
  - Metal joints pass as "capacity unknown".
- **PETG near a motor:** derated to x0.52, which the brief's PETG had to live with (SCARA: ribs, and the belt tension cut to 15N).

### 9. Cables through rotating joints, and routing by hand

- **Runs:** 4 (SCARA; cable a, cable b and the baseline for routing).
- **Cost:** about 36 calls. Cable b's routing took about 12 build cycles of 3 to 7 minutes (about 60 minutes).
- **Kind:** capability. W2 covers clips, slot ports and a span rule; torsion is new.

What happened:
- **SCARA:**
  - It routed the elbow motor's cable down the hollow shoulder shaft. `cables_ok` sees a straight span with no torsion, and its life line ("bends at 5·d") doesn't apply to a twist.
  - It didn't route the pen-lift servo's cable through the two joints. In its words: "Each clip is placed by hand and each trial costs a 2.5 min build."
- **Cable b:**
  - Placed 34 clips by hand.
  - Learned three routing rules only from failures.
  - Inferred the chain's slot positions from errors.
  - Wrote a clip factory, because a string isn't a part parameter.
  - Its words: "Wanted: to say "from here to there, via this chain" and have aicad find or suggest a legal path."
- **Missing checks:** cable-to-cable, support span (a 450mm unsupported spindle cable in cable b), and that a limit switch trips at the stroke end. Cable a measured the trip distance by hand, three times.

### 10. Parameters and names

- **Runs:** 7.
- **Cost:** about 15 calls.
- **Kind:** int, bool and str parameters are a small capability; the clash messages are quick fixes.

What happened:
- **int, bool and str aren't parameters:**
  - The cable baseline wanted `down: bool` and subclassed.
  - Cable a wanted `side: int` and used a signed `Length`.
  - Cable b wanted `face: str` and wrote a subclass factory.
  - The orrery wanted `pockets: int` and subclassed.
  - CoreXY run 1 wanted `only: int` and used a `Length` bit mask.

  The message is clear; the workarounds are clumsy.
- **One namespace for ports, parameters and methods:**
  - A `duplicate-name` for a port: `travel` (router), `lift` (SCARA), `xbeam` and `rail_l` (CoreXY).
  - A parameter shadowing a port: `lead` (cable a; its message is fixed since).
  - A method named like a port: `relay` (orrery; a raw `AttributeError`).

### 11. The probes' own shell mistakes

- **Runs:** all 9.
- **Cost:** 47 incidents, about 44 calls, ~35 minutes, ~$6.
- **Kind:** a brief fix. aicad's users are Claude Code agents in zsh on macOS too, so the same lines belong in `docs/guide/claude-code.md`.

| Mistake | Incidents | Runs | Example |
|---|---|---|---|
| zsh unmatched glob: `grep ... --include=*.md` aborts the whole command | 13 | 8 | "(eval):1: no matches found: --include=*.md" |
| `echo =====` between commands: zsh expands `=word` | 15 | 9 | "(eval):1: ===== not found" |
| GNU `sed -i` on macOS | 12 | 8 | "sed: 1: "parts/scara.py ": extra characters at the end of p command" |
| zsh doesn't word-split `$var` | 4 | 2 | `-o x_pos=$1mm` after `set -- $pose` gave "expected a length like 1.2mm, got '150 40 150mm'", and two `FAILED` builds in the router baseline that it couldn't explain |
| `sleep N; cmd`, blocked by the harness | 5 | 5 | "Blocked: sleep 45 followed by: cat ..." |
| BSD `head -c 0` | 2 | 1 | "head: illegal byte count -- 0" |
| Wrong CLI forms: `--no-skills` on `inspect`; several paths to `inspect` | 3 | 3 | "unrecognized arguments: --no-skills", 7 times in one loop (SCARA) |

## Quick fixes, ranked by calls saved per run

"Per run" is the total saved divided by 9. A fix that only some runs hit saves more in those runs.

| Rank | Fix | Where to change it | Runs | Calls saved a run (total) |
|---|---|---|---|---|
| 1 | **A shell block in every probe brief, and in the guide aicad's own users read.** Quote globs (`--include='*.md'`). Edit with the Edit tool or Python, or use `sed -i ''`. Write `echo ----`, never `echo ====`. zsh doesn't split `$var`: use arrays or `${=var}`, and give each `-o` separately. No `sleep N; cmd`: run in the background and wait with Monitor. `measure` takes several expressions; `inspect` takes one path | The probe prompt template; `docs/guide/claude-code.md`; one line in `src/aicad/skills/designing-an-object/SKILL.md` | 9 | 4.9 (44) |
| 2 | **Make check selection known** (it landed after these runs). When a build takes over 60s, print the slowest check groups with their times and the `--only`/`--skip` prefix to use, for example "slowest: turns 120s, cables_ok 25s: aicad build --skip turns to iterate". Mention `--only`/`--skip` in the "when to build" section and in the briefs | The build's counts line or footer; designing-an-object's "when to build"; the probe template | 5 | 3.6 (32), and about 1h40m of builds in the SCARA alone |
| 3 | **Search the docs:** `aicad help --find WORD` (or `aicad find`). Search every help topic, `docs/guide`, the skills and the examples, and print `topic:line` hits, or "no hits: aicad has no X yet". This is the "find" arm of the lull-time docs A/B idea | The `aicad help` command | 9 | 2.8 (25) |
| 4 | **Messages lead with the fix, in the first 200 characters, and name it.** `port-mismatch`: name what each port kind joins to. `Swing(about=<Datum>)`: "got the Datum feature link1.elbow_axis: pass its port link1.elbow". A method named like a port: a `duplicate-name` like ports and parameters. `UnitError`: "pass the unit mm, not the string 'mm'". `unit-mismatch`: name the expression and line. `bad-target no such file`: "paths are relative to --root X". "The train binds ...": only for train members. An overlap involving a `Holes` with no `at=`: "it sits at the face's centroid". A full `Revolve`'s `unknown-role`: "name a segment with key= in the profile". Long `reach` and `holds` failures: put "fix: ..." first | The messages quoted in theme 2 | 8 | 1.9 (17) |
| 5 | **Fix the two crashes inside checks.** `belt_ok`'s `faces` rule on a smooth bearing-stack idler ("cannot access local variable 'need'"); `holds` with a modelled thread ("'ThreadSpec' object has no attribute 'purpose'") | The kernel; add each to the OCCT/kernel issue log if OCCT is involved | 2 | 1.8 (16) |
| 6 | **`aicad help <Name>`**: the signature, docstring and fields of any exported name (`aicad help mech.Swing`, `aicad help BallBearingSpec`, `aicad help Source`). `help api`'s header says so | The `aicad help` command | 4 | 1.3 (12) |
| 7 | **What takes a Swing.** In `help gears` (and `docs/guide/gears.md`): `turns` takes one Swing and its Followers; `cables_ok` and `reach` take `at=swing.to()`; `covers`, `drives`, a belt's `tensioner=` and a two-joint `turns` take no Swing yet. Document `planar_motion`, or unexport it | `aicad help gears`, `aicad help belts`; `docs/guide/gears.md` | 3 | 1.3 (12) |
| 8 | **Catalogue misses that lead somewhere.** With no query, `aicad catalog` lists the kinds with counts and a query each. A miss lists the kinds and the nearest names, not the Bolt template. Match the kind names it prints (`drag_chain`). A "not in the catalogue yet" line for common asks (limit switch, endstop, hot end, washer, tube, D rod) that points to writing your own. `aicad card nema` resolves to `nema_motor` | `aicad catalog`; `aicad card` | 6 | 1.1 (10) |
| 9 | **A bearing's shoulders take lengths:** accept plain lengths, labelled typical. Or the catalogue's "your own" line shows `BallBearingSpec(..., shaft_shoulder=sourced(33*mm, Source("...", "...", "typical")))`, and `bad-card` names `Source(title, where, kind)` | `BallBearingSpec`; the `aicad catalog 608` "your own" line; the `bad-card` message | 2 | 0.8 (7) |
| 10 | **`aicad build --brief`:** the counts line, the failures and the warnings, without the part tree or info lines. 44 of 149 build commands filtered the tree with grep, and the rest used `tail` or `cut` | `aicad build` | 9 | about 0.5 (tokens and cut-off fixes rather than calls) |
| 11 | **`holds` warns on a vacuous pass:** when the worst member is under about 1e-6 of its allowable, or the loads net to zero, say so and suggest `supports=` | `holds()` | 2 | 0.4 (4); it stops a false pass |
| 12 | **The D-bore's flat direction:** `hole.bore(..., flat="+y")`, or a doc line that the flat follows the sketch's turn | `aicad help holes`; `hole.bore` | 1 | 0.4 (4) |
| 13 | **`inspect` takes several paths, as `measure` does,** and every command accepts `--no-skills` | `aicad inspect`; the CLI | 3 | 0.3 (3) |
| 14 | **The catalogue prints attribute paths,** such as `torque.holding` with its tolerance band | The `aicad catalog nema` lines | 1 | 0.2 (2) |
| 15 | **`check()`'s detail shown on a pass** under `--checks` | `check()` output | 1 | 0.1 (1) |
| 16 | **A doc line on the cache:** results are cached by source, so a part file that reads an environment variable is served stale. Use `-o` overrides or `--only`. CoreXY run 1 got "ok — 60 checks passed" in 1.1s for a different `ONLY` | The build cache section of `docs/guide/cli.md` and "when to build" | 1 | it prevents a wrong answer |

## Capability gaps, ranked for the backlog

| Rank | Gap | Runs | What it cost here | Roadmap fit |
|---|---|---|---|---|
| 1 | **`holds` speed and fidelity:** whole frames in minutes, not 25 minutes and 9GB a case. Summed load cases (both belts together). Bearings as supports and joints. Plates as 2-D. Rated metal joints (T-nuts, screw proof loads). Several slicing axes per part. Rail, carriage and drive stiffness | CoreXY x2, router, SCARA, orrery | About 3h of waiting and ~38 calls; vacuous passes | R2 (frame stiffness) is next on the router road |
| 2 | **Rotary motion as first-class:** `covers` over swings (a workspace), `turns` over a grid of two or more swings, `drives` with a rotary output (joint torque from a tip force, worst pose), a motor's slide as a belt tensioner, a nested motion that follows its parent, a pose outside a swing's own window | SCARA, orrery, Strandbeest; router before R1 | ~17 calls of workaround, plus own inverse kinematics and grid checks | Arms, rotary tables; the Tourabout's control surfaces |
| 3 | **Faster checks:** caching per check, so an edit re-runs only what it touches; a cheaper `turns` with cables; faster `holds`. Builds over 5 minutes expire the prompt cache | All | 54% of wall time; $39.43 (30% of the bill) in cache rewrites | The user deferred performance on 10-13. This is the cost data for when to revisit it |
| 4 | **A linkage kit:** `mech.Linkage(bodies, pins, driven=)` solving closed loops with branch control, poses at any angle, continuous `turns` over the crank, a point's path (`measure path(point, over=...)`: stride and flat), help with layering | Strandbeest, SCARA (two links) | ~22 calls, ~22 minutes of sweeps, 4 scripts of its own | New machine families (walkers, presses, grippers) |
| 5 | **Hardware catalogue breadth:** washers, spacers, hex bolts, nyloc nuts, shoulder screws, retaining rings, E-clips, collars; D-cut rods and tubes; the 6000, 6800 and 6900 bearing series; pulleys by bore; limit switches, endstops and sensors; speed controllers and PSUs; hot ends, fans and heated beds; board connectors as ports | 8 of 9 | ~31 calls of own parts | W2 (clips); F1's bill of materials needs real parts |
| 6 | **Gears on a moving carrier:** a `Train` whose carrier is another motion (epicyclic, differential), nested motions in one sweep, `train.turn_at(part, input)` unwrapped, `Train.options(ratio=, stages=2)` for compound spur trains, a `ratio_is` check | orrery | ~11 calls, a 134deg phase bug | Next to the planetary-gearbox north star |
| 7 | **Cables through rotating joints:** torsion ratings and a twist check on hollow-shaft spans, a service-loop helper, routing help ("from here to there via this chain"), a check of how much room a loop needs | SCARA, cable b | One cable left unrouted; ~60 minutes of routing builds | W2 is next; torsion is a new item |
| 8 | **A limit switch that trips:** catalogue switches with lever travel, and a check that the dog reaches the switch within N mm of the stroke end and not before | Cable a, cable b, cable baseline | Trip distances measured by hand; no regression guard | Router wiring (W-series) |
| 9 | **Reach in assembly order:** screws checked before a later part exists, or with a named part removed for service | Router, SCARA | Access holes and narrowed decks to satisfy the finished machine | F1's build order |
| 10 | **int, bool and str part parameters** | 5 runs | ~10 calls of subclasses and Length masks | Small; it was on W1's "later" list |
| 11 | **Mechanism loads:** crank effort through bearings and meshes, pin shear, accumulated backlash, printed tooth strength | orrery, Strandbeest | Assumed "a light hand" | — |
| 12 | **Mirrored placement of a sub-assembly** | Strandbeest | `SIDE`/`FLIP` subclasses by hand | — |

## Probe hygiene

### What made runs noisy

- **Cable after-probe a copied the answer.**
  - `docs/guide/cables.md` points to `examples/router`, which W1 had already wired. The agent diffed it against its project and copied three files.
  - Its 86 calls and 44 minutes aren't comparable with the baseline. Probe b, with the example closed, is the honest one.
- **The CoreXY was cut off by an app restart.**
  - Run 1 stopped at 93 minutes, 141 calls and $25.
  - Run 2 began fresh: 24 learning calls, and a first full build that timed out at 600s just to see the state.
  - Together they make the dearest design ($53).
  - Run 2's transcript recorded only streaming-start token usage, so its output tokens read 1,729, not about 30k.
- **Parallel load.**
  - The four fun probes started in the same second (21:41:39 UTC), with other aicad sessions running.
  - The SCARA counted 15 `aicad build` processes at once.
  - CoreXY run 2 saw a load average of 7.35, its own `holds` at 8.7GB and 286% CPU, and its brief warned "expect builds to be slower than usual".
  - Slower builds also expire the cache more often, so load raises the LLM bill.
- **A moving target.**
  - The probes ran on `w1` while fix batches merged: db732bf2 landed mid-run in cable b.
  - The SCARA saw `aicad help api` print two different `mech` lists on two calls.
  - "When to build" landed during the fun probes, and check filters during CoreXY run 2.
- **Harness friction.**
  - Subagents can't write `REPORT.md`, so the controller saved the reports.
  - Five `sleep` calls were blocked.
  - Test files lived in `parts/` (`scratch.py`, `toy.py`, `t1.py` to `t15.py`), giving `ambiguous-part` errors and `aicad test` noise.
  - The prompt's "Add `--no-skills` to builds" led the SCARA to add it to `inspect` as well.
- **Self-reported counts drift** (SCARA 175 against 119), so the reports' own breakdowns can't be added up across runs.

### How to run the next ones better

1. **One brief template** with the shell block (quick fix 1), the check filters (`--only`, `--skip`, `--timeout`), and "experiments go in `scratch/`, not `parts/`".
2. **Pin the commit.** Run each probe in a worktree at a fixed SHA, record the SHA in its `BRIEF.md`, and merge nothing into its checkout mid-run.
3. **Run at most two probes at a time,** with no other heavy aicad work. Record the load (`uptime`) at the start and the end beside the metrics.
4. **Name the off-limits examples in every brief,** above all any example that already solves the task. If copying is wanted, say so and label the run.
5. **Resume rather than restart.** Keep each probe's agent ID; after an app restart, continue it with SendMessage. If it must be fresh, hand it a summary of the last run's open failures and its last actions.
6. **Keep builds under 5 minutes where you can,** by splitting checks with `--only`/`--skip` or with lighter part files. Each longer build costs a whole context rewrite, about $0.60 to $2 at these context sizes.
7. **Run `evals/probe_runs.py` on every probe** and commit its output beside the report. Treat the analyser's counts as the record and the agent's own counts as colour.
8. **Analyser follow-ups:**
   - flag runs whose output tokens per message look like streaming-start figures;
   - count shell mistakes as their own kind;
   - mark a lookup that found something and was followed, within three calls, by Python introspection or a test build on the same word, which is the "found but didn't answer" signal.

## Method

- **Inputs:**
  - the nine transcripts, read as call logs (each call's command, result and timing);
  - the eight reports;
  - the briefs;
  - the analyser's `all-probes.json`.
- **No builds were run, and aicad's source wasn't read.** The fixes are described from the user's side, using only the help, the catalogue and the agents' quoted messages.
- **Theme costs:** the calls are estimates per run from the call logs, then:
  - $ = calls x that run's mean $ per call;
  - minutes = measured build times where they apply (the sweeps, `holds`, build-wait), else calls x that run's mean minutes per call.

  The themes overlap a little, so "avoidable ~370" is an upper estimate.
- **Fixed since the runs** (from the commit log):
  - R1: router parts, N-slide `turns`, cutting force, extrusions.
  - W1 and its fix batches 4 to 7: `Cable`, `cables_ok`, the shadowed-parameter message, one `sits_on` rule, the chain-mount speed-up (421s to 153s), `current=` in A, harness pin counts.
  - Check filters `--only`/`--skip`.
  - "When to build" in designing-an-object.
  - The router baseline's four small items: `f1e9e9db`, `d89e677a`, `75f603e0`.
