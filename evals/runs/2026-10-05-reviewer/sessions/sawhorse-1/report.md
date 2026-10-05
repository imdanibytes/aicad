# Sawhorses (session sawhorse-1): woodwork (process none), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py --root <project>` gives "ok — 59 checks passed". `aicad test <project>` gives "ok — 1 part passed".
- **Checks passing:** 59/59. A pair is two `Horse` assemblies, and each horse runs 29 checks plus the pair's 1.
  - 21 are `no_interference` over every pair of a horse's 7 boards.
  - 1 is the foot stance, `gap(leg_ep.foot, leg_en.foot) >= height/3`: 342.7mm against 233.3mm.
  - 4 are the leg-tip clearance, `gap(beam.top, leg.tip)` 25 to 50mm: 35mm each.
  - 1 is the beam's sag under 150kg: 1.0mm of 2.8mm allowed (span/300).
  - 1 is the bolt edge distance: 22.5mm against 18mm.
  - 1 is the dado depth: a third of the leg's thickness or less.
  - 1 is the pair's `gap(a.side_a, b.side_b)` between the beams: 962mm, allowed 300 to 1000mm.
- **Warnings:** none. Four `unused-port` infos on the legs' `tip` ports appeared mid-way. Fixed by using every tip in the clearance check, so none remain.
- **Edit->build cycles:** 14, with 3 failures.
  - `wood.dado(leg, stretcher)` was refused as `bad-joinery`, "a dado deeper than half ... (89mm in 89mm)". The kit reads a tilted leg's bbox, so it saw 89mm as the thickness. I wrote the joint out as `meeting` + `Cut`.
  - `wood.butt(beam, leg)` for the leg lapping flat on the beam was refused, "touch over 8% of leg's end". A butt means end-on. I used a `meeting` with no cut.
  - The pair's `gap(self.a.beam.side_a, ...)` failed with "a check names its own faces or a direct child's ports, so declare a port on the child". I forwarded ports on `Horse`.
  - The other 11 builds were edits that built clean: adding parts, ports, screws, params and checks, the docstring, and re-centring the screw.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing, reviewing-a-design. `fitting-parts` is not listed, although the holes use `clearance(M8)`.
- **Matches the conventional design:** partially.
  - **What matches:** two 2x4 beams on edge, four 14deg splayed 2x4 legs per horse, a stretcher across each leg pair housed in a dado, and bolted laps at the beam. The legs stop below the beam's top.
  - **Language:** a splayed (tilted) board cannot be a kit joint, so the dado and the lap are written out with `meeting` and `Cut`. The kit's dado is also through-cut, so the housing shows on the legs' edges where a maker would stop it.
  - **Author:** I did not model a lengthwise diagonal brace or compound-splay legs. Racking along the beam rests on the glued 4678mm² laps and the bolts, which aicad cannot check.

## Design

**Pieces.** Each horse has 7 Parts, all pine, process none from `project.toml`. A cutting list: a beam, four legs, two stretchers. `SawhorsePair` places two `Horse` assemblies 1000mm apart.

| Piece | Size and shape | How it joins |
|---|---|---|
| Beam | 38 x 89 on edge, 1000mm | Bolted flat to the legs' faces |
| 4 legs | 700mm blank each; 14deg splay, extruded from a polygon profile | Inner face cut plumb at the top so it lies flat on the beam's side |
| 2 stretchers | 255mm blank each, 250mm up | Each end housed 12mm in a dado across the leg's inner face |

- **Leg to beam:** a 4678mm² lap, glued, with two M8 x 130 carriage bolts through leg, beam and the other leg of the pair.
- **Stretcher to leg:** glued, with two 5 x 70 screws from the leg's outer face. Each goes through a 5.5mm clearance hole in the leg and a 3mm pilot in the stretcher's end.

**Options.**
- **A, chosen:** 14deg splayed A-frame ends.
- **B:** straight legs, `-o splay=0deg`. The stance check fails.
- **C:** 20deg splay. It passes but sprawls.
- **Beam flat instead of on edge:** about 5.4 times less stiff, so rejected.
- **Folding horse:** ruled out by "not fold under me".

`aicad compare parts/sawhorse.py --option "straight parts/sawhorse.py -o splay=0deg" --option "wide parts/sawhorse.py -o splay=20deg"` gave:

| Option | Size (mm) | Mass | Checks |
|---|---|---|---|
| sawhorse (14deg) | 1000 x 1421.01 x 700 | 15361.6g | 59/59 |
| straight (0deg) | 1000 x 1114 x 700 | 13859.4g | 57/59 (stance fails) |
| wide (20deg) | 1000 x 1563.65 x 700 | 16245.2g | 59/59 |

I chose 14deg because it passes the stance check without the 20deg option's wider footprint and heavier build.

**Departures from skill convention.**
- `making-joints` is about boxes and carcasses, so none of its items apply.
- The dado and the lap are written out, as above.
- Bolt heads and nuts seat on a leg face leaning 14deg. A washer beds on the high edge, which is usual.
- The 150kg, E 8GPa and span/300 figures are typical values, not a standard.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake:" lists purpose, load, stability, sizes, beam, plain or fancy, tools and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists A, B and C, the flat beam and the folding horse, with the reason for A. The `aicad compare` numbers above are cited, and both structures are built through the `splay` param.
- `designing-an-object/pieces`: **holds**. `aicad inspect` shows Beam, Leg x4 and Stretcher x2 per horse. Each declares `material = "pine"`, and `project.toml` gives process none. `Horse` and `SawhorsePair` are assemblies with no body.
- `designing-an-object/loads`: **holds**.
  - `inspect` shows: beam `top` load -z (down); beam `side_a` and `side_b` +z (up), along the face as for a wall plate; leg `foot` +z (up), the floor holds it; leg `beam` -z (down).
  - `Horse` forwards `top` down and the two sides, so the lints read them in the assembly's axes.
  - There are no hole-pattern ports and no load-unsupported or load-on-brace warnings.
- `designing-an-object/skills-answered`: **holds**. This list, with evidence for every item.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 59/59, no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design, and the docstring's "Departures".
- `making-joints/corner-joint`: **not applicable**. No box or carcass corner exists. The leg and stretcher joints are written out with `meeting` and `Cut` (`lap_*`, `housing_*`, `dado_*` in `Horse.build`), because the kit's dado and butt refuse a tilted leg.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf. The nearest analogue, each stretcher housed in a dado in each leg, is `dado_ep`, `dado_en`, `dado_wp` and `dado_wn`: `aicad measure ... "sawhorse_pair.a.dado_ep.removed"` = 41256.2mm³ (89 x 38 x ~12mm).
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The check "each stretcher is housed a third of the leg's thickness or less" passes: 12mm against 12.67mm. With `-o dado=15mm` it fails.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no shelf rail.
- `mounting-and-bracing/load-stated`: **holds**. Same ports as the `loads` item. The beam's load goes along its side faces, so θ = 90deg and `load-on-brace` does not fire.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or arm. The analogue is the beam's top, a loaded port that nothing stands on, with no `port-obstructed`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace under an arm. The stretcher is a spreader between legs.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The horse is free-standing. Its fixings are two M8 bolts per leg, with holes in beam and leg at the same z = 638mm, measured below.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. The board across the beams rests by its own weight.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing hangs on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed.
- `reviewing-a-design/intake`: **holds**. I re-read the docstring against the user's words.
  - 700mm high: measured, below.
  - 2x4 pine: each board is 38 x 89, measured.
  - A pair: two `Horse` assemblies.
  - Takes weight: the sag check.
  - No wobble or fold: the stance check, and fixed legs.
  - The alternative compared (straight and 20deg legs) is left open by their words.
  - Bought parts name their standards: M8 carriage bolt DIN 603, nut ISO 4032, washer ISO 7089. The 2x4's finished size is assumed, and `aicad catalog` has no M8 or 2x4 entry (see Friction).
- `reviewing-a-design/views`: **holds**. I rendered and looked at `sawhorse_pair-iso.png`, `-front.png`, `-right.png` (the A-frame end) and `-top.png`, and sections of horse a:
  - `sawhorse_pair.a-right-section-yz-437.5mm.png`, through a bolt and a screw axis at once. It shows the bolt hole through leg, beam and leg, and the screw hole into the stretcher's pilot.
  - `sawhorse_pair.a-top-section-xy-638mm.png`, through the bolts: lap faces and holes coaxial.
  - `sawhorse_pair.a-top-section-xy-250mm.png`, through the dados: stretcher housed in all four legs.
- `reviewing-a-design/sizes`: **holds**. Measured below.
  - **Bolt holes in the beam:** `bbox(sawhorse_pair.a.beam.bolts[0])` = z 633.5 to 642.5. That is 22.5mm of wood to the beam's underside at 611, and 57.5mm to the top. Its x reaches 442 against the beam's end at 500, so 58mm.
  - **Spacing:** `bolts[0]` and `[1]` are 35mm apart, edge to edge.
  - **Holes in the leg:** `bbox(sawhorse_pair.a.leg_ep.bolts[0])` and `[1]` = x 389 to 398 and 433 to 442, against the leg's x 371 to 460. That is 18mm to each side edge. Their z 633.5 to 642.5 leaves 22.5mm below the leg's top at 665.
  - **Screw hole in the leg:** `bbox(...leg_ep.screws[0])` x starts at 390.75, so 19.75mm from the leg's edge.
- `reviewing-a-design/evidence`: **holds**. Every item above cites a check by name, a measure or a render. Each fastener is followed end to end.
  - **Bolt:** the 9mm clearance hole is coaxial in beam and legs (centres at z = 638, x = ±393.5 and ±437.5). The stack is 38 + 2 x 32.4 = 102.9mm, plus washers 3.2, nut 6.5, slope allowance about 2.5 and two threads, about 120mm. M8 x 130 clears that. The nut and washer seat on a face leaning 14deg and bed on its high edge.
  - **Screw:** a 5.5mm clearance hole through 26.6mm of leg, then a 3mm blind pilot 45mm deep in the stretcher's end. A 70mm screw puts 43.4mm in the stretcher, so the pilot is deep enough. `bbox(...stretcher_e.pilots_p)` has z 243.2 to 257.0 inside the stretcher's 231 to 269, with 12mm of wood each side and no other hole in its path.
  - **Checks that compare params:** the beam sag, the bolt edge and the dado depth use params and constants only. The model-based evidence for them is the measures above.
- `reviewing-a-design/break-checks`: **holds**. Each check failed when its param was broken, using `aicad build parts/sawhorse.py -o ...`:

| Override | Check that failed | Reading |
|---|---|---|
| `splay=5deg` | stance gap | 144.9mm, expected >= 233.3mm |
| `leg_drop=10mm` | tip gap | 10mm |
| `leg_drop=60mm` | tip gap | 60mm, expected <= 50mm |
| `leg_drop=60mm` | bolt edge | 14.5mm |
| `spacing=1100mm` | beam gap | 1062mm, expected <= 1000mm |
| `spacing=250mm` | beam gap | 212mm, expected >= 300mm |
| `beam_length=2000mm` | sag | 10.7mm of 6.1mm |
| `dado=15mm` | dado depth | failed |
| `stretcher_z=600mm` | `no_interference(beam, stretcher)` | overlap 27056mm³ |

- `reviewing-a-design/objections`: **holds**. I walked the life of the object and answered each objection.
  - **Made:** a 700mm blank per leg, a level foot cut, a level top cut, and a plumb notch at the top inner edge. A saw can do all of them.
  - **Assembled:** clamp the glued lap, then drill the three boards in one pass. The nut sits on the leg's outside face, so the spanner reaches it.
  - **Stretcher in tension:** about 145N at 150kg on the beam's middle (moment balance of the A-frame, floor friction ignored). Two screws and glue hold that, though they go into end grain.
  - **Through dado:** it shows on the leg's edge. A maker would stop it. It is still within the third-of-thickness limit.
  - **Racking along the beam:** it rests on the glued lap and bolts only. A diagonal brace would be stiffer. I did not model one.
  - **Sawing the beam:** a saw can cut the beam top. Cut between the two beams over the 962mm gap, or lay a sacrificial rail.
  - **Stored:** not folded. It is stood or stacked.
  - **Taken apart:** the beam can be unbolted if the glue is not used.

## Measurements

- Height about 700mm: `aicad measure parts/sawhorse.py "bbox(sawhorse_pair)" --root <project>` gives size (1000, 1421.01, 700)mm, so z max is 700mm.
- Horse a: `"bbox(sawhorse_pair.a)"` gives size (1000, 421.005, 700)mm. That is 421mm across the feet and 700mm high.
- Beam 2x4: `"bbox(sawhorse_pair.a.beam)"` gives 1000 x 38 x 89mm. Each leg `bbox(sawhorse_pair.a.leg_ep)` is 89mm wide in x and 665mm tall.
- Splay: `"angle(sawhorse_pair.a.leg_ep.body.side[1], sawhorse_pair.a.beam.body.back)"` gives 14deg.
- Stance: `"distance(sawhorse_pair.a.leg_ep.foot, sawhorse_pair.a.leg_en.foot)"` gives 342.679mm between the feet inside, 421mm outside.
- Legs below the beam top: `"distance(sawhorse_pair.a.beam.top, sawhorse_pair.a.leg_ep.tip)"` gives 35mm.
- Lap area: `"sawhorse_pair.a.lap_ep.area"` gives 4678.77mm².
- Beams of the pair: `"distance(sawhorse_pair.a.side_a, sawhorse_pair.b.side_b)"` gives 962mm.
- Mass: `"mass(sawhorse_pair.a)"` gives 7680.81g per horse, and `"mass(sawhorse_pair)"` 15361.6g.
- Dado: `"sawhorse_pair.a.dado_ep.removed"` gives 41256.2mm³.

## Friction

- Wanted: `wood.dado(leg, stretcher)` across a splayed leg. Had to write: `meeting` + `Cut`. Fix: read a board's thickness from its own oriented extent, not its bbox, or add a tilted-board dado.
- Wanted: `wood.butt` or a lap for a face-to-face glued and bolted joint (leg flat on the beam side). Had to write: a `meeting` with no cut, plus a comment. Fix: a `wood.lap` or face-joint kit call, or let `butt` accept face contact with a reason.
- Wanted: a worked example of a splayed or tilted board in the README or `aicad help frames`. Had to write: a `Sketch.polygon(points=...)` profile on `Datum.frame(normal="+x")`, extruded, with angle-cut ends. Fix: add that example, since tilted legs are common furniture.
- Wanted: bbox, angle and volume readable inside `check()`. Had to write: params-only checks (sag, bolt edge, dado depth), with the model measured separately by `aicad measure`. Fix: expose `bbox()`, `angle()` and `volume()` to `checks()`.
- Wanted: M8 bolts and wood screws in `aicad catalog`, and standard timber sizes (2x4). Had to write: custom `Bolt(...)` for M8 and for a 5mm wood screw with placeholder nut values. Fix: add M6 to M12 bolts, coach and wood screws and washers, and a `Timber` size list.
- Wanted: `fitting-parts` listed for a build whose holes come from `clearance(M8)`. Got: the build lists only designing-an-object, making-joints, mounting-and-bracing and reviewing-a-design. Fix: list it when `clearance()` or a custom `Bolt` is used, not only for hardware ports.
- Wanted: `mounting-and-bracing` not listed for a free-standing object whose beam load runs along its side faces. Got: it lists 8 bracket and shelf items, 7 of them not applicable. Fix: guidance on carried-by-bolts beams, or a narrower trigger.
- Wanted: `gap(self.a.beam.side_a, self.b.beam.side_b)` across a nested assembly. Had to write: forwarding ports on `Horse` (`self.port("side_a", self.beam.side_a)`). Fix: say in the README or the lint text that a check names a direct child's ports, or allow dotted child ports.
- Wanted: `tan(14*deg)` or `cos` of an angle `Quantity`. Had to write: `a / deg * pi / 180` into `math`. Fix: let `Angle` convert to radians, e.g. `.rad`.
- Wanted: a stopped (blind-at-the-edge) dado in the kit. Got: only a through-cut, since the stretcher is as wide as the leg. Fix: a `stopped=` option on `wood.dado`.
- Wanted: to know the side view is `--views right`. Found only in `aicad render --help`. Fix: say so in the README's render example.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair.a-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair.a-right-section-yz-437.5mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair.a-top-section-xy-638mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/sawhorse_pair.a-top-section-xy-250mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/compare/compare.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-1/project/out/compare/compare.md`