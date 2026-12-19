# Roadmap: aicad as general-purpose engineering

**Date:** 2026-11-21. **Status:** the roadmap to follow, from open core O6 on (plan
`plans/2026-11-22-aicad-open-core-o6-plan.md`, T2). It replaces `roadmap-backcast-cnc-router.md`, which is kept as a
dated record of how aicad got here (2026-09-29 to 2026-11-18).
**Why:** Daniel, 2026-11-18: "the idea is to make this general purpose modeling, not a cnc maker", then
"general-purpose engineering". The gap analysis (https://claude.ai/artifact/BpWZkUJpPFQ2zGqq8BnsbJ) and the open-core
spec (`specs/2026-11-19-aicad-open-core-design.md`, §1-2) are the reasons this file is shaped as it is.

## 1. The north star

aicad engineers any kind of object: its geometry, its analysis, its verification and its fabrication, written by an
agent as code and checked by the model itself. The core is a small, domain-free engine (spec §4.1: "if a bracket
wouldn't need it, it isn't core"); every way of making things, every material family, part role, project setting and
catalogue is a kit, declared through one `Kit` contract, with no core edit.

There is no single flagship object any more. The router stays the hardest object aicad has, and one of eight
reference objects below; progress is measured across all eight, so a milestone that helps one class of object while
another regresses shows up at once.

## 2. Reference objects

A fixed set of objects across classes, each an existing example, each re-probed after every milestone. A re-probe is:

1. **Build and verify:** `aicad test` on the example, cold, on theaiserver: every check green, no `deprecated`
   diagnostic, the build time against its last record (a milestone may add only what its plan budgets).
2. **Fabricate:** the outputs its class needs (`aicad export --format fab` where the example has a pack; drawings of
   its made parts; its process's own exports, such as `--format flat` for sheet metal) with no new `GAPS` entry.
3. **Change it:** a fresh agent, given only the repo and `aicad help`, makes one stated change to the object (the
   column below), and the probe records the cost per CLAUDE.md (tool calls, stuck points, wall time, tokens by kind
   and an API-equivalent $ figure via `evals/probe_runs.py`) against the object's last re-probe.
4. **Look at it:** renders in `/mnt/project-files/renders/<milestone>/<object>/` (the router's per CLAUDE.md: iso,
   front, top, from-x-y+z at 1600x1200 and the probe pose `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`).

| Class | Object | What it exercises | The change a re-probe asks for |
|---|---|---|---|
| Machine | the desktop CNC router, `examples/router` | scale (hundreds of parts), motion, stiffness at the tip, electrics and wiring, the cnc, machining and mech kits, the whole fab pack | lengthen the X travel by 100mm and keep every check green |
| Printed part | the printed enclosure, `examples/enclosure` (the gearbox, `examples/gearbox`, for printed mechanisms) | the fdm kit's lints, holes and inserts by process, print direction, a board inside | move the board's mounting bosses for a different board and keep its inserts and walls valid |
| Sheet-metal enclosure | the PC case, `examples/pc_case` | the sheet kit: flanges, louvres, flat patterns by DIN 6935, the bend order on the brake, nesting | add a vent panel to a side and get its flat pattern |
| Wooden furniture | the dining table, `examples/table` | the wood kit: grain, seasonal movement, mortise and tenons, glue-ups in the build order, `wood.md` | widen the top by 200mm and keep the movement and joinery checks green |
| Welded frame | the bicycle, `examples/bike` (the footbridge, `examples/bridge`, as the scale test) | the weld kit: tube stock, joints, `weld.frame_checks`, welds in the build order | change the frame's size and keep its welds and frame checks green |
| Moulded part | the junction box, `examples/junction_box` (the tire, `examples/tire`, for layups and patterns) | the mould kit: draft, parting surfaces, slides and lifters, core pins, ribs and sink, the mould pieces | add a boss on a side wall and keep the tool's slides and draft valid |
| Composite vessel | the breathing-air cylinder, `examples/copv` | the composite kit: isotensoid domes, wound plies, burst, autofrettage, liner fatigue | raise the working pressure by 20% and resize the plies until burst passes |
| Compliant mechanism | the flexure gripper, `examples/gripper` | the flex kit: co-rotational beams, poses, stress, fatigue, buckling, print checks | lengthen the jaws' stroke by 2mm and keep stress and fatigue green |

The set changes only by a decision (a class aicad newly covers, such as folded packaging after its kit lands, joins
it; an object never leaves because it got harder). The first full re-probe of all eight is the baseline, recorded
after O6 closes.

## 3. Where things stand (2026-11-21)

Done, in milestone order: see CLAUDE.md's "Done" list and the main spec's §10. The last one is the open core
(O1-O6): processes, settings, materials, traits, the catalogue and flexible bodies declared by kits through one `Kit`
contract, the pottery toy kit in the tests proving each section with no core edit. O6's after-probe (a fresh agent
adds a resin-printing kit, plan T3) is the measure of how open the core really is; its report,
`practice/2026-11-22-open-core-after-probe.md`, sets the starting cost the next milestones are judged against
(before the open core: 70-115 tool calls for a new kind of object, by the gap analysis).

2026-11-22: fasteners. `aicad.fastener` makes any standard screw, bolt, nut or washer (40 ISO/DIN and ASME families)
from its table; the catalog's fixed screw, nut and washer rows are gone. OCCT 760-769 unused. Carry-overs (inch stock
lengths, typical drive recess sizes) in its spec's Outcome.

2026-11-23: the car engine (`examples/engine`): a 1.6 litre inline-4 built to full depth, with 464 parts and 183 checks,
all green, and the 720deg cycle swept with both cam drives. It added `mech.LinkSlide`, `mech.PlainBearing`, cams and cam
drives, HTD 8M belts and UNF threads. Its fab pack is refused on `build_order` (#48: sub-assemblies taken whole), and is
exported per sub-assembly. Size report: `practice/2026-11-23-engine-size-report.md`.

2026-11-29: grown bodies, step A (spec `2026-11-28-aicad-grown-bodies-design.md`, its Outcome). A part's body may be
grown from a brief (`Grow`: the space it may fill, the interfaces kept, the voids, loads and supports) rather than
drawn: a least-weight truss laid out, drawn in a form (soft, boxy, smooth), its outline evened to constant edge stress
by a plane-stress solve, flat or flanged (a web between rims), under the process's own rules (`Process.grow`: cast,
mould, fdm, cnc, sheet, cut, wood). The generator is equivariant, so a symmetric brief gives a symmetric body with
no argument. `grown_ok` reads the built body by frame and plane stress. The engine's main caps (433g, margin 3.36,
where the 333g box cap fails at 2.12) and cast mounts (413g) are grown. `aicad help grow`. OCCT 780-783 used.

2026-12-03: the issue plan and wave 0. Daniel set the order "issues first, then the roadmap" (§4). Wave 0 closed the
issues already fixed on master (#29, #62, #50) and landed 4.0, the materials reconciliation. W6's first half
(tolerances as values, spec `2026-12-03-aicad-tolerance-values-design.md`) landed the same day; OCCT 830-839 unused.

2026-12-19: W2, one motion state (spec `2026-12-17-aicad-one-motion-state-design.md`, its Outcome). Ties between
coordinates (`mech.tie`; `CamDrive(by=)` and `TimedKind` gone), one sweep of a motion's tied family, belts, cables and
springs re-solved at every pose and frame, `render --animate --section --ghost`, a passing sweep's closest pair,
`aicad measure --clearances`, spaces of poses and configurations (`grid_ok`, `poses_ok`, `every_ok`) and events
(`before_ok`). The engine's whole cycle (cams, pulleys, gerotor, pump, belt, valve springs) is one sweep; the lock's
103,462 keys are one `every_ok`. OCCT 860-869 unused; no re-probe of the reference objects at close-out.

## 4. Next milestones, in order

Each is its own spec, plan and thread (CLAUDE.md "How work runs"), and ends with a re-probe of the reference objects.

**The order (Daniel, 2026-12-03: "issues first, then the roadmap").** The open GitHub issues (#29 to #87, most found
building the engine and the lock) come down to six root causes, planned as ten workstreams W1 to W10 in the plan
"aicad: plan from the open issues" (https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ). They run in waves before the
roadmap resumes:

1. **Wave 0** (done 2026-12-03): the fixed issues checked on master and closed (#29, #62, #50), the leftover items of
   #37, #49, #53, #57, #59 and #63 commented with their workstream; 4.0, the materials reconciliation.
2. **Wave 1**, six threads in parallel (they touch different code): W1 relations as data (the critical path; done
   2026-12-03), W3 findings and allows round two (merges before W1, whose overlap reader builds on its subjects), W4
   fillets that heal (OCCT 800-809; done 2026-12-03), W6's first half (tolerances as values), W9 the catalogue batch
   (done 2026-12-03), W10 pipeline papercuts.
3. **Wave 2** ("one at a time", Daniel, 2026-12-17): W2 one motion state (done 2026-12-19), then W5 process chains
   (once W3 and W4 land; #77's cast style finishes it), W7 contacts under load and play (W1, W2 and W6's values have
   landed) and W8 seals and passages.
4. **Wave 3**: 4.5's stack-ups (W6's second half: a chain of features through W1's relations), pulled forward ahead of
   the rest of the roadmap because it rides on W1; requirements traceability with it. Then the roadmap: 4.2 solid FEA,
   #61 (material-minimising styles), #79 (grown bodies' topology, step C), 4.1 folded packaging, 4.3 STEP import, 4.4
   new-object onboarding, 4.6 and 4.7.

The workstreams (the plan's sections hold each one's issues):

| | Workstream | Root cause | Issues |
|---|---|---|---|
| W1 | Relations as data: `Joint` gets a kind (rests, turns, slides, press, thread, seal, bonded), `relate(a, b, kind=)`, found thread relations, an any-depth resolver; parts-overlap, `screw_fits`, `fits_ok` and the mechanisms read them (done 2026-12-03) | relations between parts are not data | #38, #40, #44, #53.2, #60.5, #64.1-2, #64.5, #75, #76, #81 |
| W2 | One motion state: `mech.tie` between coordinates, derived bodies per pose (cam followers, springs at pose length, belts riding sprockets), spaces of poses and params, events, a clearance listing before a sweep (done 2026-12-19) | motion is separate kinds, not one state | #30, #34.2, #51, #52, #53.1, #58.2, #58.4, #63, #66.2, #82, #83, #88, #90, #91 (#81's rests per pose carried over) |
| W3 | Findings and allows round two: structured subjects, `allow(on=[...], with_=)`, break-outs by place (done 2026-12-03) | findings have coarse subjects | #42, #47.3, #55, #57.5, #58.3, #60.1, #60.5, #65.2 |
| W4 | Fillets that heal: unify, merge slivers, round edge by edge; fillet provenance | fillets die on slivers and merged faces | #47.1-2, #56.1-2, #60.2, #65.3, #78 |
| W5 | Process chains: `then=[machine(), edm(), grind()]`; forge, wire EDM and draw kits; a shared parting surface; the cast style | one process per part | #41, #43, #60.3, #65.1, #77, #80 |
| W6 | Tolerances as values (ISO 286 generated, `Tolerance`, selective assembly, PlainBearing housings), then stack-ups | tolerances are class strings | #32, #33, #39, #46, #54, #85 |
| W7 | Contacts under load and play: load paths, working contacts under play, load sharing | (W1, W2 and W6 together) | #84, #86, #87 |
| W8 | Seals and passages: `reaches=`, `region=`, the trail in the JSON, gasket seating, O-rings on their groove floor | | #57.3-4, #64.3-4, #64.6 |
| W9 | Catalogue batch: sourced rows for the gaps; `hole.clearance` of a ThreadSpec; a socket or spanner for a hex head and DIN 911 keys over 8mm | | #31, #37, #49, #59.3-4, #64.2 |
| W10 | Pipeline papercuts | | #35, #36, #45, #56.3, #66, #67, #70, #71, #72, #74 |

Each workstream ends with the usual after-probe on the reference objects, plus the engine and the lock.

### 4.0 The materials reconciliation (done 2026-12-03)

Open core O4 had moved every material value into its owning kit unchanged and recorded where two owners disagreed
(spec §4.5). Settled in one commit: each metal's ultimate strength is the core's `ultimate_strength`
(`aicad.materials.core`), sourced and paired with the yield the core already gave, and every kit reads it (the fluid
kit's fatigue Sut, the sheet kit's bend force, `mech.stands`' f_u, the weld kit's parent S-N line):

- `steel` 400MPa, ASTM A36's least, the pair of its 250MPa yield (the fluid and sheet kits' figure; `stands` had read
  it as S235's 360MPa, whose yield is 235MPa): `stands`' pin-tab bearing on steel rises by 11%;
- `stainless_316` 515MPa, ASTM A240's least, the pair of its 205MPa yield (`stands` had 520, the sheet kit 580: its
  bend force on 316 falls by 11%);
- `brass` 330MPa (C36000's soft end, the fluid kit's read source; the sheet kit had 350);
- `steel_4130` 670MPa and `steel_s355` 490MPa under the core's own sources (the weld kit and `stands` carried copies);
  `aluminium_6061` 310MPa;
- `nbr`: the mould kit reads an elastomer by its family along the `extends` chain, so NBR (and any project
  compound extending one) cites rubber's moulding sources;
- `drive_data.E_STEEL` deleted: the rod sag check reads the core's steel modulus.

### 4.1 Real-kit validation: folded packaging

The first real kit written against the open contract, chosen as the furthest from anything aicad does (spec §4.9):
folded cartons and corrugated packaging. A process (`fold`: a flat die-cut blank, creases and cuts, folded into a
box), its lints (a crease too near a cut, a glue flap too narrow, a panel past the board's span), a settings section
(the board: flute, caliper, crease allowance), materials (board grades: ECT, burst strength, caliper), the flat
blank as its fab-pack output (DXF of cut and crease lines), and a reference object of its own. Done when the kit
lands with no core edit; any core edit it needed is a finding, fixed in the core in the same milestone. Then the
other real kits of §4.9, one thread each and in any order: laser-cut sheet goods, injection moulding (beyond the
tooling aicad has), concrete and formwork, ceramics for real (the pottery toy kit grown up), optics.

### 4.2 Solid FEA kit

The first engineering kit (spec §4.10): linear static stress on a solid part's mesh, then its first modes, as an
analysis kit. What it needs from the contract, built with it: a core mesh view on the analysis backbone; a kit's own
heavy dependencies (the mesher and solver), refused by name when missing; fields as well as numbers, drawn by
`render --field`; a stated validity range, refused outside it; two models of one physics run side by side and
compared (the frame and plate solvers against the solid). Loads and fixtures come from ports, as `holds_ok`'s do.
Directional and temperature-dependent material values (spec §4.5's "after this milestone") land here, when a check
first needs them. Reference objects it must serve: the router's side plates and gantry beam, the gripper's leaves
(against the flex kit's beams), the table's top and the COPV's liner (against the composite kit's closed forms). A
small aerodynamics kit (drag by shape, then a panel method) is the second engineering kit, after it.

### 4.3 STEP import

A bought or inherited part as a STEP file: read it into a part with its faces named by their geometry (planes,
cylinders and their axes), mass and bounds, ports placed on its faces, its material and process declared, usable in
every check that reads a body (clearances, sweeps, mass, drawings). Then a vendor's model in the catalogue in place
of a hand-modelled envelope. OpenCascade issues found get entries and repros per CLAUDE.md.

### 4.4 New-object onboarding

Make a new kind of object cheap to start, measured by the after-probe's cost:

- `aicad new <kind>`: a project skeleton per process and object class (`project.toml` with the kit's section, a part
  file with its checks, a test), generated from the registered kits, so a kit added later gets one with no edit;
- the vocabulary sweep: the core's remaining words of one domain (a help page, a message, a parameter's name that
  says "machine", "printer" or "router" where any object is meant) renamed to the general word, guarded by the word
  ratchets that open core started (`tests/architecture/test_cnc_out_of_core.py` and its siblings), the core's
  `machines` help topic among them (its drag chains are the cnc kit's since O5).

### 4.5 Stack-ups and requirements traceability

Pulled forward into wave 3 (above), first after the issue waves, as W6's second half.

- **Tolerance stack-ups:** a chain of named dimensions and fits between two features, worst case and RSS, from the
  limits drawings already compute (ISO 2768 and 286, `Part.fit`); a check that a gap holds over the stack.
- **Requirements:** a project's requirements as data (a stated load, a travel, a pressure, a mass budget, a
  standard followed), each traced to the checks that verify it and the drawings and pack lines that carry it; a
  requirement no check verifies is a diagnostic; the fab pack lists the trace.

### 4.6 Later: fluids, dynamics, PCB

- **Fluid networks:** pipe and passage networks with pressure drop and flow (beyond the fluid kit's seals and walls),
  an analysis kit.
- **Dynamics:** rigid-body and multibody dynamics only on Daniel's say (CLAUDE.md: no physics sim or MuJoCo export
  unless asked); until then, statics of poses and swept motions as today.
- **PCB fabrication:** a kit for the board as a made part (outline, layers, drill table, Gerbers), leading into
  milestone B.

### 4.7 Milestone B: designed boards, and where electrics live

Schematics to stripboard, shield and PCB layouts (after W5, the router's wiring to the pin). Milestone B also decides
where electrics and cables live: today `aicad.electrics` and `aicad.cables` (about 23k lines), `core/power.py` and
`core/pins.py` are in the core, which imports electrics in 32 files, and ports carry `power=`, `pins=`, `isolated=`
and `common=` (spec §4.7: deferred from the open core). The likely shape is an electrics kit (circuits, wiring,
mains) and a cables kit (runs, clips, sheaths, harnesses) declaring their port fields through the contract, with the
core keeping only a generic port-field hook; the core traits held for them (`motor`, `lead`, `dc-motor`), the core's
`pcb_assembly` pseudo-material, the device sockets and pins of a device whose maker names none
(`electrics.device_pins`) and the cables' clips, sockets and checks in `aicad.parts` move with them.

## 5. Carry-overs

Recorded in the open-core spec's "Landed in O2-O5" notes and its O6 outcome; each is picked up by the milestone named,
or by the first one that needs it.

| Carry-over | From | Where it goes |
|---|---|---|
| Per-process values in `[materials.<name>]` (a project's own printed coupons) wait for a syntax | O4 | when a project needs its own coupons; 4.2 at the latest |
| Directional and temperature-dependent material values | O4 | 4.2 (solid FEA) |
| Bought parts carrying their own mass in place of the pseudo-materials; `extrusion_*` kept until frame members have a real mass and 6063 a stiffness of its own | O4, O5 | 4.3 (a STEP part's own mass), or a catalogue pass |
| The sweep's per-kind bounds still name their kinds: a member's (`_Bands.far`, `member_rate`, `band_scale`, `sweep_bounds.refine_scale`) and a cable's (`sweep_bounds.cable_gap`, `sweep`'s `_is_cable`, `grid`'s bent cables, `static`'s chain and clip cables); candidate `FlexibleBody` hooks `far`, `rate`, `gap` | O5 T3 | when a kit's flexible body needs one; the cable's with milestone B |
| The core still imports the mech kit's catalogue where `tests/architecture/test_kit_requires.py` records it (`hole.make`'s GT2 belt clamp and a bearing's shoulder; `structure_measured`, `sweep_bands`) | O5 | 4.4's sweep, or the first kit that needs a belt clamp without mech |
| Electrics and cables in the core; the core traits `motor`, `lead`, `dc-motor`; `pcb_assembly` | O5, spec §4.7 | 4.7 (milestone B) |
| `not-a-sheet`, an internal code only the sheet kit raises, still listed by the core (`INTERNAL`): a kit has no field for an internal code yet | O6 T1 | when a second kit needs an internal code |
| The core's `machines` help topic speaks of drag chains and extrusions (the cnc kit's since O5) | O6 T1 | 4.4 (the vocabulary sweep) |
| Automatic step and wall dimensions in drawings (the `undimensioned-body` info names the parts that need a declared `Dim`) | M9, roadmap addenda 2026-10-23 and 2026-10-25 | any drawings round; before 4.5's stack-ups read drawn limits |
| Two-motor gantry axes (the router has a fixed gantry) | back-cast roadmap, 2026-10-23 | when a reference object needs them |
| A printed part's fab pack still carries machining text: `cam.md` speaks of "+Z is the first setup's spindle side" and 6061 tempers for a resin part; a process should word its own `cam.md` row, as `blank` words the BOM's stock | O6 after-probe (finding 7) | 4.4 (the vocabulary sweep), or the first printed kit's pack pass |
| `bom.md` lists "screws: 0, none in the model" rows for a single printed part with no hardware | O6 after-probe (finding 7) | 4.4, with the cam text |
| A hole meant to stop in a hollow (a resin drain) cannot be marked as meant: `hole-stops-at-wall` fires on it as an info, and neither the part nor the kit can say so (a `Holes(..., into="hollow")` or a kit-declared drain) | O6 after-probe (finding 8) | when a second kit drains a hollow, or a holes round |
| A process's `colour` reaches only the assembly STEP: `aicad render` draws the part in the default colour | O6 after-probe (finding 9) | any render round |
| A project kit's folder is on `sys.path` only while its kits import and while a build loads the parts: a one-file kit that names a sibling module by string after loading may not import it (documented in `docs/guide/kits.md`: make a kit of several files a package) | O6 after-probe (finding 6) | when a project kit needs it; else a loader pass that keeps the root importable for the kit's lazy names |
| Grown bodies: a rim width per edge, a continuous sizer, slimming an under-stressed body to its target, the layout's and `grown_ok`'s buckling ~20% apart on an indeterminate layout | grown bodies, Outcome | a grown bodies round two |
| Grown bodies: tube sections in the layout and the check (the weldment's hook refuses now); forms registered by kits | grown bodies, Outcome | when a reference object needs a grown frame or a form of its own |
| Grown bodies' A2: the block's bulkheads and `Grow.space_left(assembly, around=)` | grown bodies, plan | its own plan, next on that thread |
| Grown bodies in 3D: the solid read (step B), topology and 3D members (step C, #79), flow-shaped passages (step D) | grown bodies, spec §9 | 4.2 (step B); C and D after it |
| The audit's ceilings over after grown bodies (`kernel_line_share_pct`, `getattr_default_calls`, `lazy_internal_imports`, a `ContextVar` and a copied function in `kernel/grow`) | grown bodies, Outcome | before its merge to master |
| Slide statics in a linkage (#34.1) and slide transmission (#34.3) | W2, Outcome | W7 (contacts under load), or a linkage round |
| Rests per pose (part of #81): `rests()` solved at the build pose only | W1, W2 Outcomes | W7 |
| A nested link of a general linkage has no closed form to be placed from (#92); relations an ancestor records unseen by a sub-assembly (#89) | W2, Outcome | when a reference object needs it |
| A bore or face cam driving a flat follower through its corner (#95): the lock's pushers placed by hand | W2, Outcome | a cams round |
| `belt_ok`'s frame rule reads a pivoting tensioner's own pivot as a mechanism (#96); `cables_ok(by=)` refuses a tied motion | W2, Outcome | a belts round; the cables' with milestone B |
| `render --animate x.travel` draws the router's cables through X's ports detached (#97); a warm render re-lints the cached build (#93) | W2, Outcome | before the next render round; #97 first |
| The router's reduced-model test over its CPU limit on the cloud box (#94); a check-pool test seen failing under load (#98); `--clearances` 6 minutes warm on the engine (#99) | W2, Outcome | the next test-health pass |
| Fillets that heal: corner patches where a rolled blend meets an earlier fillet (the engine head's and cam cover's lugs, #65.3); a root ring crossing another's fillet torus (#47.1); convex, G2, variable-radius and freeform heal | W4, Outcome | the cast style (#77), or a fillets round |

## 6. How this file is kept

- A milestone's close-out adds a dated line under §3 (what landed, its OCCT block's use, the re-probe's headline
  cost), moves its carry-overs into §5, and updates CLAUDE.md's "Done" and "Next".
- The order in §4 changes only on Daniel's say; a reason to change it (a re-probe that regressed, a finding that
  blocks) is written here first.
