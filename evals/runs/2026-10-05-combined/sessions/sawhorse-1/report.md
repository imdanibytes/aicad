# Sawhorses, a pair (session sawhorse-1): none (joinery), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py --root <project>` gives `ok - 45 checks passed`, no warnings, no `deprecated` diagnostic. `aicad test <project>` passes.
- **Checks passing:** 45/45. That is 22 per horse, run in each of the two horses (the pair's own `no_interference(horse_a, horse_b)` is the 45th). Per horse:
  - 8 `no_interference`: beam against each leg, each rail against its two legs.
  - 4 `gap(beam.underside, ledge faces) <= 0.1mm`: the beam rests on every leg's ledge.
  - 1 `gap(beam.deck, leg_pp.foot)`: the deck is 700 +-5mm above the feet. The expected distance is the slant from the deck's edge to the foot's inner edge, computed with a constant 700mm, not `self.height`.
  - 9 hand-calculation checks from the model's numbers:
    - beam bending under a 1.5kN lean, 5.1 MPa against 6.9;
    - ledge bearing, 0.52 MPa against 2.0;
    - heel at the leg's top, 12mm or more;
    - bird's mouth depth, at most 2/3 of the leg;
    - rail housing depth, at most 1/2 of the leg;
    - bolt edge distances, 4d;
    - M8x100 bolt length;
    - stance across, 0.6 of the height;
    - feet within 50mm of the beam's ends.
- **Warnings:** none in the build. `aicad test --strict` (default 24 rebuilds) warns `check-never-fails` for three checks, each once per horse (6 lines), left as they are:
  - The heel (14.2mm against 12mm), the bird's-mouth depth (25.2 against 26.2mm, 4% margin) and the rail housing depth (17.1 against 19.7mm) are geometry limits (the dado and rebate rules). Within the 24 rebuilds, strict perturbs only `beam_w`, `housing`, `bolt_rise`, `height`, `length` and `spacing`. The nested parts' own params (each leg's `rise`, `ox`, `oy`, ...) use up the budget, so `ledge` and `splay_across` are never reached.
  - With `--strict-rebuilds 200` (194 rebuilds) those three pass, but four others are then reported: bending (26% margin), ledge bearing (74% margin), housing depth, and bolt length (3.2mm slack under the 100mm bolt). All four are engineering margins.
  - Each check does fail when broken by a real param (see reviewing-a-design/break-checks).
- **Edit->build cycles:** about 22. The failures and their fixes:
  - `gap(deck, foot)` read 717mm, not 705mm. I had assumed the foot lay under the beam. I found it with the failing check and switched to the slant distance.
  - `gap` refused a Datum as a "floor", so I used the slant instead.
  - The across-only option was refused by the kit's `bad-joinery`. It reads a leg's thickness from its bounding box, so I wrote the cuts with `Cut` in `options/across_only.py`.
  - Another option build failed because the check named `seat_pp_leg_pp` and the option's feature is `seat_pp`. I added a `seat_cuts()` hook.
  - The rebate limit (2/3 of the leg) was 67.3% by my own arithmetic, so I moved `top_drop` from 20mm to 25mm.
  - The spot-face lip was 4.3mm, so I narrowed `BOLT_PITCH` from 56mm to 50mm (now 7.2mm).
  - I rebuilt after removing two checks that could not fail, and after adding `process = "none"` to each part.
- **Skills the final build lists:** designing-an-object, making-joints, reviewing-a-design.
- **Matches the conventional design:** yes, with one caveat. It is a 2x4 beam on edge, four compound-splayed 2x4 legs (15deg across, 8deg along) with a bird's mouth round the beam, a housed rail tying each leg pair, and a bolted joint. The caveat is the guidance: no skill covers a sawhorse, and the wood kit's thickness reading is wrong for a splayed leg (see Friction). The design is not a "box or carcass", so most of making-joints does not apply.

## Design

Pieces, per horse (the pair is two horses 1200mm apart, centre to centre). Every part is `process = "none"`, `material = "pine"`:
- **Beam:** 2x4 on edge (38 x 89 x 1000). It rests on each leg's ledge and bears against the heel. Two M8 bolts per leg pair pass through leg, beam and leg (9mm holes, 25mm flat spot-faces for the washers in each leg).
- **4 legs:** 2x4, 675mm rise, 89mm face along the beam. Each is a `Loft` of two horizontal rectangles, so the foot is flat on the floor and the top is flat to the beam. The joint with the beam is `wood.rebate(leg, beam)`, a bird's mouth with an 8mm ledge under the beam and a heel against its side.
- **2 rails:** 2x4 laid flat, 250mm. Each is housed 12mm into both legs of its pair with `wood.dado(leg, rail)`, glued, and held by two 5x70 screws per leg end (5.5mm clearance hole in the leg, 3.5mm pilot in the rail's end grain).

Options, compared with `aicad compare` (sheet at `out/compare/compare.md`):

| option | size | mass | checks | note |
|---|---|---|---|---|
| chosen | 1000 x 428 x 700mm | 7.72kg | 22/22 | compound splay, bird's mouth, bolted |
| across_only (`options/across_only.py`) | 1000 x 428 x 700mm | 7.67kg | 22/22 | plain A-frame ends |
| flat_beam (`-o beam_w=89mm -o beam_h=38mm -o bolt_rise=19mm -o top_drop=5mm`) | 1000 x 506 x 700mm | 8.29kg | 19/22 | 3 checks fail: beam bends at 11.7 MPa against 5.1 MPa (limit 6.9), bolt edge distance, bolt length |

- **Why the splay along the beam:** aicad's numbers cannot tell chosen from across-only. I chose the lengthwise splay because it makes a trapezoid of each side, so the beam cannot rack on its bolts alone. aicad has no racking check, so that is a judgement, not evidence.
- **Rejected without modelling:** steel sawhorse brackets and folding hinged legs, because the user said "ordinary 2x4" and "not fold".

Where the design departs from a skill's convention, and why:
- **Joint kit on a non-box:** `wood.rebate` and `wood.dado` are used on splayed legs, not on box corners, and the kit's depth guard does not read them correctly. The guard reads a leg's thickness from the bounding box (about 185mm, not 39mm), so it passed my design by accident. I check the 2/3 and 1/2 limits myself, in `checks()` from the model's numbers.
- **Hardware:** the catalog has no M8 or wood screw, so there are custom `Bolt(...)`s (ISO 273 medium holes). The bolts and screws are holes only, not parts. A countersink for the screws is not modelled.
- **Load figures:** the 1.5kN lean (100kg x 1.5) and the 6.9 MPa bending allowance (No.2 spruce-pine-fir) are assumed and stated in the docstring. They are not a standard to design to.

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The docstring of `parts/sawhorse.py` records purpose, load, plain or fancy, height, stock, sizes, constraints and tools, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists chosen, across-only, flat beam, brackets and folding legs, and cites the `aicad compare` numbers above. The two structural options are modelled: `options/across_only.py`, and flat beam through `-o`.
- `designing-an-object/pieces`: **holds**. 7 Parts per horse (`Beam`, 4 x `Leg`, 2 x `Rail`) with `process = "none"` and `material = "pine"` set on each class. `Horse` and `SawhorsePair` are Assemblies and have no body.
- `designing-an-object/loads`: **holds**, with one judgement. `aicad inspect` shows:
  - `beam.deck` load -z (down), forwarded as `horse.deck`;
  - `beam.underside` load +z (up), bearing on the four ledges (no `load-unsupported`);
  - each `leg.foot` load +z (up).
  - `aicad review` flags the two rails as "no port states a load". A rail is a tie against the legs' spread, held by its housing, glue and screws. That is a pull off its end face, and `load=` can express it only as a `load-on-brace` misfire, so none is stated.
- `designing-an-object/skills-answered`: **holds**. Every item of the three listed skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad review` reports "holds checks-pass: the build is ok; 51 of 51 checks pass" (45 after I removed three trivial no_interference/range checks, later runs: 45); no warning.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the departures in Design.

making-joints
- `making-joints/corner-joint`: **not applicable**. A sawhorse has no box or carcass corner. The legs meet the beam in a bird's mouth (`wood.rebate`, named in the kit) and the rails in a housing (`wood.dado`).
- `making-joints/plywood-corner`: **not applicable**. There is no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf. The rails are ties and are housed with `wood.dado`: `aicad inspect` shows `housing_pp  wood.dado(leg_pp, rail_p)`.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. No `bad-joinery` in the build (`aicad review` says "holds"). Because the kit reads the wrong thickness for a splayed leg, I also check the limits from the model's own numbers:
  - Bird's mouth 25.2mm against 2/3 of 39.3mm: `-o ledge=15mm` breaks it.
  - Housing 17.1mm at its deepest against 19.7mm: `-o housing=20mm` breaks it.
  - `aicad measure ... "bbox(horse.housing_pp_meeting)"` gave 17.091mm depth.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `making-joints/front-rail`: **not applicable**. There is no shelf rail. The rail here is a leg tie.

reviewing-a-design (applied by me, no sub-agent)
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring:
  - "pair": two horses.
  - "ordinary 2x4": 38 x 89 pine.
  - "about 700mm": deck measured at 700.
  - "take my weight": the bending and ledge-bearing checks, plus the M8x100 bolt-length check.
  - "not wobble": the stance and feet checks, and the compound splay.
  - "not fold": nothing hinged, every joint bolted, screwed or glued.
  - The alternatives compared (across-only, flat beam) are ones the words leave open.
  - Bought parts: the M8 bolts and 5x70 screws are named in the docstring's bill of materials. They are not in the catalog, so their sizes are the maker's (ISO 273 medium holes, 9mm and 5.5mm), not a datasheet reading.
- `reviewing-a-design/views`: **holds**. All renders are under `project/out/`:
  - `sawhorse_pair-iso.png`, `sawhorse_pair-front.png`: the whole pair from a corner and from the front.
  - `sawhorse_pair-top.png`: the plan of the pair.
  - `horse-right-section-yz-334mm.png`: through the bird's mouth, ledge and heel, between the two bolts (x = 334). It shows the beam on the ledges and the rail housing.
  - `horse-right-section-yz-310mm.png`: through a bolt axis (x = 310), showing the 9mm hole through leg, beam and leg, and the two spot-faces.
  - `horse-right-section-yz-370mm.png`: through a rail screw (x = 370), showing the leg's clearance hole and the rail's pilot.
  - `horse-right-section-yz-392mm.png`: through the rail and its housings.
  - `horse-front-section-xz.png`: the beam's four bolt holes.
  - `horse-iso.png`, `horse-front.png`: one horse alone.
  - I looked at the iso, front and three section renders (334, 310/307, 370) and read the rest through measures.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls measured between features:
  - Spot-face to the leg's side face: `distance(leg_pp.spot_0.side, leg_pp.body.side[-u])` = 7.24mm (tight but ok: a 4.3mm lip at the first 56mm bolt pitch drove me to the 50mm pitch).
  - Bolt hole to the leg's side face: 15.2mm.
  - Bolt hole to the leg's top: 27.5mm.
  - Spot-face to spot-face: 25mm.
  - Beam hole to the beam's underside: 27.5mm, and to its top: 52.5mm.
  - Beam hole to the next hole: 41mm (50mm pitch less 9mm).
  - Rail pilot to the rail's top and bottom faces: 17.25mm each.
  - Screw hole to the leg's side face: 19.96mm.
  - The bolt holes of beam, `leg_pp` and `leg_pm` line up: x 304.997 to 313.997, z 638.5 to 647.5 in all three, and y runs contiguously (leg_pm -638.05..-619, beam -619..-581, leg_pp -581..-561.95).
- `reviewing-a-design/evidence`: **holds**. Every Check item above cites a check, a measure, a render or a line of code.
  - Fastener, bolt, end to end:
    - Head and nut seat flat on 25mm spot-faces cut square to the bolt (`spot_0`, `spot_1`, 7.06mm deep at most).
    - 9mm clearance hole through leg, beam and leg.
    - Length: the check `an M8 x 100 bolt clamps the pair` computes 96.8mm with washers and nut, against a 100mm bolt.
    - Far end: the nut with two threads past it, nothing in the way.
  - Fastener, rail screw:
    - 5.5mm hole through 28.1mm of leg.
    - Pilot of 3.5mm x 45mm in the rail's end grain; the screw has 41.9mm left to enter (70mm less 28.1mm).
    - The tip stays 160mm from the opposite end's pilot.
  - Countersink: not modelled.
  - Checks that compare params with params and are named as hand calculations: bending, bearing, heel, bird's mouth, housing, bolt edge distances, bolt length, stance, feet.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken by an override and failed (`aicad build parts/sawhorse.py:Horse -o ...`):
  - `-o height=800mm`: deck gap fails (820.6mm against 728.4mm).
  - `-o beam_w=89mm -o beam_h=38mm ...`: bending 11.7 MPa, bolt edge distance and bolt length fail.
  - `-o ledge=0.2mm`: bearing 20.9 MPa fails.
  - `-o ledge=15mm`: heel, bird's mouth, bolt length and stance fail.
  - `-o housing=20mm`: housing depth fails.
  - `-o bolt_rise=25mm`: bolt edge distance and bolt length fail.
  - `-o splay_across=12deg`: stance 359mm fails.
  - `-o length=1100mm`: feet within 50mm of the beam's ends fails.
  - `-o splay_across=20deg`: heel and bird's mouth fail.
  - `-o spacing=300mm` on the pair: `no_interference(horse_a, horse_b)` fails.
  - `-o ledge=-3mm`: all four ledge-bearing gap checks fail (11.2mm).
  - `no_interference` (beam/leg, rail/leg): no param breaks them, because the joint cuts remove every overlap by construction. They guard against a cut being dropped, which `aicad build options/uncut.py` shows: 8 of them FAIL with the cuts left out.
- `reviewing-a-design/objections`: **holds**, with the open points marked.
  - Lengthwise racking: no brace. It is held by the legs' 8deg lengthwise splay, which makes a rigid trapezoid, the two-bolt joint and the ledge. aicad cannot check racking, and I have not tested it, so it is a judgement. A diagonal gusset would be the fix if a user finds it loose.
  - Rail screws in end grain: the tie force is small, about 0.25kN by hand (0.75kN per leg x tan 15deg), against two 70mm screws per end plus glue. I cite no withdrawal figure, so this is a hand estimate.
  - Thin heel at the leg's top: 14.2mm, checked against 12mm.
  - Sawing: the user cuts plywood over the beam top, so a sacrificial strip or a saw depth stop is advised. The beam is bolted on, so it can be unbolted and replaced.
  - Life walk:
    - Made: 2x4s cut, legs compound-cut at 15deg x 8deg, a bird's mouth sawn and chiselled.
    - Assembled: rails housed, glued and screwed into the legs; legs bolted to the beam (spanner and nut reachable on each outside spot-face).
    - Used: board across the two beams.
    - Taken apart: the four bolts, then the beam lifts out.
  - Countersink and thread: the nut's thread is not modelled.

## Measurements

- Deck 700mm (given): `aicad measure parts/sawhorse.py "bbox(sawhorse_pair.horse_a)"` gives z 0..700, size 1000 x 428.115 x 700mm. `"sawhorse_pair.horse_a.beam.deck.center"` is z = 700mm.
- Beam: `"bbox(sawhorse_pair.horse_a.beam)"` gives 1000 x 38 x 89mm.
- Pair: `"bbox(sawhorse_pair)"` gives 1000 x 1628.11 x 700mm. Beam centres at y = -600 and 600: `"bbox(sawhorse_pair.horse_b.beam)"` is y 581..619.
- Stance across: 428.1mm outside to outside, from `bbox(sawhorse_pair.horse_a)` y span. A lengthwise leg: `"bbox(sawhorse_pair.horse_a.leg_pp)"` is 184.7 x 203.1 x 675mm.
- Leg splay in two directions: 15deg across and 8deg along (params); a leg's top and foot: `foot.center` (424.865, -405.613, 0).
- Mass: `"mass(sawhorse_pair.horse_a)"` = 7719.82g; `"mass(sawhorse_pair)"` = 15439.6g. Beam 1854.78g, leg 1234.06g, rail 464.402g.

## Friction

- Wanted: a sawhorse (A-frame legs) in the skills. Had to write: the structure from a general 2x4 woodworking design, with no skill on legs, splay or bird's mouths. Fix: a skill or example for legs (splay angles, a bird's mouth, a stretcher) beside the box and carcass ones.
- Wanted: a leg whose top and foot are horizontal and offset in x and y. Had to write: a `Loft` of two `Sketch.rect`, each `.on(Datum)` with an `offset=`. Fix: a one-line example of a sheared prism (an oblique loft) in the README or help features.
- Wanted: `wood.rebate` and `wood.dado` on a splayed leg to enforce the depth rules. Had to write: my own checks of the 2/3 and 1/2 limits. The kit reads a part's thickness from its bounding box, so a lofted leg is read ~185mm thick (it accepted a 26.5mm bird's mouth in a 39mm leg), and a leg with square sides in x is refused (`bad-joinery`: "goes through leg's 89mm thickness"). Fix: read thickness from the part's smallest section, or let a joint call take `thickness=`.
- Wanted: `gap(beam.deck, floor)` for "the deck is 700mm high". Had to write: `gap(beam.deck, leg.foot)` with the slant distance. A Datum is refused by `gap` ("expected a face"). Fix: let `gap` and `distance` take a Datum plane, or give the assembly a ground reference.
- Wanted: named checks for `gap()` and `no_interference()`. Had to write: the auto-names (`gap(beam.underside, seat_pp_leg_pp.faces)`), with the intent in code comments. Fix: a `name=` argument.
- Wanted: `--strict` to perturb the params that matter. Had to write: nothing; with nested parts the default 24 rebuilds are spent on the nested parts' params (leg `ox`, `oy`, `rise`, ...) before `ledge` or `splay_across`. Fix: list the assembly's own params first, or perturb only params that a check reads.
- Wanted: a face reference for the ledge alone. Had to write: `seat.faces` (ledge and heel together, count 2), good for `gap(beam.underside, ...)` only; its area cannot be split. Fix: give each face of a `Cut` its own role.
- Wanted: a check in `checks()` that reads a built dimension (a bbox, a face's area). Had to write: arithmetic on the params I gave the model, so checks that compare params with params. Fix: expose `bbox`/`distance` to `checks()` as functions.
- Wanted: the assembly to share geometry between `build()` and `checks()`. Had to write: a `geometry()` method returning a `SimpleNamespace`. Fix: a documented idiom.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/sawhorse_pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/sawhorse_pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/sawhorse_pair-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-right-section-yz-334mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-right-section-yz-310mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-right-section-yz-370mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-right-section-yz-392mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/horse-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/sawhorse-1/project/out/compare/compare.png` and `compare.md`

Project files: `project.toml`, `.gitignore` (the two lines), `parts/sawhorse.py`, plus `options/across_only.py` and `options/uncut.py`. Those two sit outside `parts/` so `aicad test` does not build them.