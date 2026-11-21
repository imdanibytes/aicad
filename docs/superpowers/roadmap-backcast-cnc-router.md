# Back-cast roadmap: from here to "design a small desktop CNC router"

> **Retired 2026-11-21 (open core O6).** This back-cast is no longer the north star: aicad is general-purpose
> engineering (Daniel, 2026-11-18), and the roadmap to follow is [`roadmap.md`](roadmap.md), with the router one of
> eight reference objects re-probed after each milestone. This file is kept unchanged below as a dated record
> (2026-09-29 to 2026-10-29) of how aicad got from M2 to the router; its milestone B and M9 carry-overs moved to
> `roadmap.md` §4.7 and §5.

**Date:** 2026-09-29. **Status:** proposal for the maintainer; nothing here is decided.
**Written from:** spec `specs/2026-09-26-aicad-design.md` (§1, §3, §4.4, §6, §8, §10, §11), the friction log, the practice list and the tier 1 and tier 2 reports, the modelling-paradigms research, the placement briefing, the M2b plan and spike report, and a skim of `src/aicad/` at commit `f8f7e87` (branch `m2b`).

**Milestone names.** The spec already names M3 as "the first milestone after 1e", the one that removes the deprecated spellings (§3.7). This roadmap keeps that: M3 is the first new milestone, and the rest follow as M4–M10.

**Revised 2026-09-29: the plan to follow is the "Sliced roadmap" at the end.** The maintainer approved the direction, and the milestones below were re-sliced into 3–6-task slices with a reality loop first and laser and sheet metal pulled forward. The analysis sections keep the original M3–M10 numbering; the sliced section maps them to the new numbers.

**Sizes.** These are relative to the plans so far:
- **S:** one plan of five tasks or fewer.
- **M:** one plan of about 8–12 tasks, the size of M2b.
- **L:** two or more plans, the size of M2 as a whole (M2a + M2b + M2c).

---

## Summary

aicad today is a sound **layer 1** in the terms of §11:
- parts and assemblies as code;
- stable semantic references, rigid joints and pattern ports;
- a sketch and operation vocabulary that is being finished in M2b;
- per-part process and material;
- a structured feedback loop, over an MCP server that is careful about crashes, caching and determinism.

Layers 2 and 3 are scheduled: guides in M2c, evals in 1e. Most of what the router needs is still missing:
- **Bought parts:** the catalog holds six items (M3–M5 bolts, two heat-set inserts, one 608 bearing).
- **Engineering:** materials carry only a density, and the unit system knows only length, angle, area, volume, mass and density. There is no force, stress, torque, time or frequency.
- **Outputs:** there is no sheet metal, drawing, CAM or BOM output, and no CNC lints (`[cnc]` accepts no keys).
- **Motion and scale:**
  - there is no way to say that a carriage slides on a rail;
  - there is no assembly-structured STEP: the export is a flat list of named solids;
  - nothing has been measured at machine scale, meaning hundreds of parts and hundreds of fasteners.

**The gap is eight milestones after M2c and 1e.** Each ships something a hobbyist can use on its own, and each has a showcase project that proves it.

| # | Milestone | Size | Showcase |
|---|---|---|---|
| **M3** | Machine-scale assemblies: hole vocabulary, axis ports, configurations, scale, structured STEP | M | 3D-printer enclosure with a hinged door |
| **M4** | Catalog I: motion hardware as parts with ports and ratings, fasteners, BOM v1 | L | linear-rail test rig |
| **M5** | Engineering checks: physical units, mechanical materials, load cases, analytic checks with provenance, parameter sweeps | L | single-axis actuator, justified |
| **M6** | Sheet metal: the `sheet` process, flat-first bends, flat patterns, DXF | M | sheet-metal electronics box |
| **M7** | Drawings: views, dimensions attached to tags, callouts, title block, BOM table | L | drawing pack for the actuator and the box |
| **M8** | CNC process outputs: CNC lints, setups, operations from the feature graph, then G-code through an engine | L | machined actuator plates; then the 2-axis plotter |
| **M9** | FEA: static and modal analysis through an external solver, with loads and fixtures from ports | L | gantry beam and side plate, checked against M5 |
| **M10** | Machine design and the flagship: motion envelopes, stack-ups, trade studies, the router eval | L | 2-axis plotter, then the router |

**Dependency spine:**

```
M3 → M4 → M5 → M9 → M10
```

The other milestones branch off it:
- M6 (sheet metal) needs only M3, so it can run in parallel with M4 or M5.
- M7 (drawings) needs M3's hole vocabulary, and is better after M6.
- M8 (CNC) needs M3 and is better after M7, since setup sheets reuse the drawing views.

**The hardest parts, stated honestly:**
1. **Making the engineering claims checkable and not overconfident** (M5, M9). An analytic check that runs outside its validity is worse than no check.
2. **CAM output that is safe to run on a real machine** (M8). G-code can break tools and machines, so aicad must verify it and say what it did not verify.
3. **Catalog data provenance** (M4). Ratings copied from datasheets need sources, and they drift.
4. **Keeping a 300-part machine inside an agent's context window** (M3 and later).

The DSL itself is not the bottleneck any more.

**The top five decisions** are expanded in "Decisions for the maintainer":
1. aicad's own licence, and a hard rule that GPL engines run only out of process.
2. Motion as **configurations** of rigid joints, not a kinematic solver.
3. A curated in-repo catalog with a source cited for every rating, and a `Hardware` node kind.
4. FEA through CalculiX, meshed by Gmsh, out of process behind an engine adapter, with analytic checks first.
5. CAM that is engine-neutral first (setups and operations taken from the feature graph), then FreeCAD CAM driven headless for G-code, after a spike.

---

## End state: the router as delivered

The brief: *"design a small desktop CNC router"*. The agent asks at most three clarifying questions:
- work area;
- materials to cut;
- budget or tier.

With the defaults below, it delivers a project directory and a **design report** in which every claim links to a check result, a measurement or a simulation result.

### The design (illustrative targets; every number is a param or a check)

- **Envelope:**
  - work area 300 × 300 × 80 mm;
  - footprint about 520 × 560 mm;
  - cuts wood, plastics and light aluminium (6061, 0.2 mm depth of cut with a 3 mm cutter).
- **Tier:** a steel-and-aluminium hobby machine, with 6061 plates on aluminium extrusion.

**The assemblies** (`router.py` is the root `Assembly`):

| Assembly | Parts and process | Bought parts (catalog) |
|---|---|---|
| **frame** | 4 extrusions (2040 × 2, 2080 × 2, cut to length, end-tapped M5): `none`, from the extrusion catalog entry with a length param. 4 printed corner feet: `fdm`, PETG | T-nuts, M5 × 10 button-head screws, corner brackets |
| **Y axis** (× 2 sides) | 6061 motor mount plate and end plates: `cnc`. Printed limit-switch mount: `fdm` | MGN15 rail 500 mm, MGN15H carriages (2 per side), SFU1204 ball screw 450 mm with its nut, BK10/BF10 end supports, NEMA23 motor, 6.35–8 mm coupler, microswitch |
| **gantry** | 2 side plates, 10 mm 6061: `cnc`, with pockets, a tapped hole pattern and a counterbored rail pattern. 1 gantry beam, 2080 extrusion: `none`, cut. Ball-nut bracket: `cnc` | MGN12 rails × 2, MGN12H carriages × 4, SFU1204 (X), BK/BF10, NEMA23 |
| **Z axis** | Z back plate and Z carriage plate, 8 mm 6061: `cnc`. Motor bracket: `sheet`, 2 mm steel, one bend | MGN12 × 2 with 4 carriages, SFU1204 150 mm, BK/BF10, NEMA17, coupler |
| **spindle mount** | 52 mm clamp block, 6061: `cnc`, with a slit and a clamp bolt. Dust shoe: `fdm` | 300–500 W DC spindle (a dimensional envelope, ER11) |
| **bed** | 6061 T-slot plate, or an extrusion bed of 2060 × 6. MDF spoilboard: `cnc`, wood | T-nuts, screws |
| **electronics enclosure** | Base and cover: `sheet`, 1 mm steel, with vents as a pattern, a fan cutout and gland holes. Printed DIN-rail clips: `fdm` | GRBL or FluidNC controller board (an envelope with a hole pattern), 24 V 350 W PSU (an envelope), 80 mm fan, cable glands, IEC inlet with a switch |
| **cable management** | Printed drag-chain brackets: `fdm` | drag chain 10 × 15 (a length) |

About 60 made parts (10–15 of them machined) and about 250 bought items, most of them fasteners.

### The justification (each one a check in `checks()`, with its model and assumptions named)

**Corrected 2026-10-12 against the R1 research report** (`research/reports/Router drive parts and tool tip.md`). Its sections are cited in brackets: [forces] "A unit-power model puts hobby cutting forces at 2–50 N", [tip] "The tool and the Z overhang set most of the tip deflection", [screws] "Rolled ball screws pass on strength and fail on play, speed and holding", [rails] "Hiwin's tables make MGN and HG rails exact parts, on a machined datum", [defaults] "Defaults for every conflict and gap". On a BK/BF axis of 450 mm or less, critical speed and buckling never bind; the DN limit, nut play, lead error and back-driving are what limit the drive [screws].

| Claim | Model | Target, and a validity guard |
|---|---|---|
| The gantry beam bends at most 0.02 mm under a 100 N cutting force, at the worst X position. This is a budget for the beam alone, not a tool-tip target | Euler–Bernoulli beam; section properties computed from the extrusion's actual cross-section; supports taken from the joints (fixed–fixed and pinned–pinned both reported) | refuses to judge if span / depth < 10; M9 FEA of the beam plus side plates must agree within 15%. Easy to meet as a beam-only budget [tip]. Bending only: an open T-slot profile is far softer in torsion, which the tip-stiffness row below carries |
| The tool-tip stiffness meets the stated tolerance under the stated cutting force, at mid-span of the longest axis with Z lowered; X and Y reported separately | Springs in series, 1/k_tip = Σ 1/k_i, each rotation reflected to the tip through its lever arm: cutter (3EI/L³, equivalent diameter 0.8·D with 0.7·D as the conservative bound, E = 600 GPa), Z carriage on its blocks, gantry uprights, beam bending and torsion (δ = F·h²·L/(4·G·J)), screw and rails. Force from the cutting-force estimator; design points 10 N finishing, 25–30 N wood roughing, 50 N aggressive, and the agent states which it uses [forces] | The target is derived from the tolerance and force, k ≥ F / δ_allow, never hard-coded [tip, defaults]: wood at ±0.1 mm under 25 N needs 0.25 N/µm, plastics and joinery at ±0.05 mm need 0.5, aluminium at ±0.025 mm under 15 N needs 0.6, and 6 mm adaptive passes in aluminium at about 30 N need 1–2. For scale, 0.02 mm at 100 N read as a tip target is 5 N/µm, twice the stiffest hobby machine measured, a DIY metal gantry at 1.0–2.5 N/µm [tip]. No sourced spindle or collet stiffness exists for trim routers, so the budget omits those terms and prints the omission [tip, defaults] |
| The side plates' tip deflection and stress are within limits | M9 FEA, linear static, loads and fixtures on named ports | mesh convergence: under 5% change over two refinements, else "unconverged" and no pass |
| The gantry's first natural frequency is ≥ 60 Hz | Analytic, M5: a lumped mass on beam and plate springs (Rayleigh). FEA modal, M9 | the analytic model is labelled a lower-fidelity estimate; the FEA modal check gates it |
| Each axis reaches 1 m/s² at 3000 mm/min with a torque margin ≥ 2 | Required torque = (reflected inertia × α + friction + cutting force × lead / 2πη); the motor's pull-out torque at that speed, read from the catalog's torque–speed points | refuses if the catalog item has no torque–speed data (holding torque alone is not enough) |
| Ball-screw critical speed | n_c = f · d_r / L² · 10⁷ (the vendors' common form; f from the end-support type, taken from the BK/BF joints), with a 0.8 safety factor | about 7,300 rpm for an SFU1204 (d_r = 9.792 mm, Hiwin's; a clone's may be 0.1 mm off) at L = 450 mm fixed–supported, well above 750 rpm at 3000 mm/min with a 4 mm lead [screws, defaults] |
| Ball-screw buckling | Euler, with an end factor from the supports | compressive load only |
| Ball-screw DN limit | D_m · n ≤ 50,000 for a rolled screw (TBI), D_m the pitch-circle diameter; THK and Hiwin allow 70,000, so the default is 50,000 unless the maker states otherwise | 4,082 rpm for an SFU1204 (D_m = 12.25 mm), i.e. 16.3 m/min at a 4 mm lead, or about 5,700 rpm at 70,000; it sets the rapid-traverse ceiling [screws, defaults] |
| Ball-screw nut play | the maker's P0 allowance for a rolled single nut, a maximum and not zero: 0.05 mm for 12 mm screws, 0.08 mm for 16–20 mm; a datasheet overrides it | 0.05 mm on an SFU1204 nut (the one measured clone reading is 0.07 mm), reported apart from lead error. Firmware compensation can remove play but not lead error (an inference) [screws, defaults] |
| Ball-screw lead error | grade C7, the grade hobby 1204s are sold as, allows ±50 µm per 300 mm | ±0.05 mm per 300 mm, added to the play and reported separately; it binds in aluminium [screws] |
| A vertical ball-screw axis holds when unpowered | a ball screw does not self-lock: reverse efficiency η2 ≈ 0.90 for a 1204 or 1605 at μ = 0.01; back-drive torque T = F · l · η2 / (2π); required holding torque T_hold ≥ 2 · (m · g + F_up) · l · η2 / (2π), with no credit for nut drag, detent torque or support friction (a proposed rule) | refuses a vertical axis with no brake, counterbalance or self-locking screw; without one it warns that the axis falls when unpowered. A 3.5 kg Z puts about 20 mN·m on a 4 mm-lead screw, and a 5 kg load 28 mN·m [screws, defaults] |
| Rail life L10 ≥ 10,000 h at the duty cycle | L = (fh · ft · C / (fw · P))³ · 50 km, using the catalog's dynamic C rating and Hiwin's load factor fw; hours from L / (v · 60) | the load split per carriage is stated as an assumption. Easily met: an MGN12H carrying 300 N at fw = 1.5 runs about 28,000 km, roughly 94,000 h at 5 m/min [rails]. Moments decide instead: a single narrow block under an offset load fails first, so the check also converts moments to an equivalent load by C₀/M₀ (an inference in the report) |
| No bolt group exceeds 50% of its shear or thread-strip capacity | Bolt shear from ISO 898-1 class 8.8 proof values; thread engagement in 6061 ≥ 1.5 d | gives no preload or fatigue verdict |
| Nothing collides over the full travel | the assembly evaluated at configurations sampled across X, Y and Z travel, with `no_interference` in each | a sampled check, labelled as sampled, with its step size |
| Stack-up: spindle tram error ≤ 0.05 mm over 100 mm | worst-case and RSS through the joint chain, from each part's toleranced dimensions | only the listed contributors |
| The electronics box dissipates PSU and driver heat with its fan | Energy balance: fan flow against ΔT ≤ 15 K | an order-of-magnitude check, labelled as one |

### The outputs (`out/` and `aicad export`)

- **STEP:** the whole machine with its assembly structure (products, instances and names), plus one STEP per made part.
- **Printed parts:** STL or 3MF, printed as modelled (§4.4).
- **Sheet metal:** DXF flat patterns (a cut layer and a bend layer, with bend direction, angle and radius), and a flat-size and bend table.
- **Machined plates:**
  - a setup sheet per part (stock, work-holding, work offset, operations, tools);
  - a STEP per setup;
  - G-code for GRBL, through the CAM engine;
  - a stock-removal verification report.
- **Drawings:** PDF and SVG per made part, following ISO 128/129 with first-angle projection. They carry dimensions attached to named features, hole and thread callouts, fits (H7 bores for the 608-style bearings) and a title block. An assembly drawing carries a balloon BOM.
- **BOM:** CSV, JSON and Markdown:
  - bought items (designation, quantity, rating, an optional vendor SKU);
  - made parts (process, material, stock size);
  - a cut list (extrusion lengths, and end taps per end).
- **Design report:** Markdown, then PDF. Each claim is one row: claim, value, check id, model, assumptions and validity. Also renders at the travel extremes, and an "honest limits" section listing what was not checked, for example spindle runout, electrical safety and dust extraction.

---

## Capability map

Status is taken from the code at `f8f7e87` and from spec §10:
- **present:** built and tested;
- **partial:** exists but falls short for the router;
- **planned:** in M2b, M2c or 1e;
- **missing:** assigned to a proposed milestone.

### Geometry and DSL (layer 1)

| Capability | Router needs it for | Status | Milestone |
|---|---|---|---|
| `Part`/`Assembly`, unit params, ports, encapsulation | everything | present | M2a |
| Rigid `joint()` with offset, turn and flip; pattern ports; `ambiguous-joint` | plates on carriages, boards on standoffs | present | M2a |
| Datums, `.at()`, `.on(lift, turn)`, patterns of features and parts | levels, bolt patterns, 6 × bed extrusions | present | M2a |
| Sketches and `Extrude` add/cut (pockets, slots, D bores) | pocketed plates, slots | present | M2a |
| `Extrude(taper=)`, `Revolve`, `Loft`, `Split`, `Draft` | spindle clamp, printed parts | planned (Tasks 1–2 of the plan done) | M2b |
| Design guides, resources, prompts | structure by convention | planned | M2c |
| Countersink | flat-head screws | partial (`Chamfer` on `holes.wall`) | M3 (as a hole option) |
| Counterbore, tapped and threaded holes carrying thread metadata (M5 × 0.8, depth, tap drill) | every plate; drawing callouts; CAM tap operations; BOM | missing | M3 |
| Axis and line ports (rail axis, extrusion slot, shaft), with a joint *along* them at a named distance | carriage on rail, T-nut in slot, coupler on shaft | missing | M3 |
| Configurations: assembly params that drive joint offsets, evaluated at named states | travel, a door open or closed, collision sweeps | missing (§1: moving joints are a v1 non-goal) | M3 (states), M10 (sweeps) |
| Structured STEP (XCAF products and instances, names, colours) | STEP of the machine | partial: a flat list of named, placed solids (`kernel/export.py::_step`) | M3 |
| Scale: about 300 parts and 250 fasteners, with instanced bodies | the router | unmeasured; a 10 × 10 pattern on a derived face took about 15 s (M2a carry-over) | M3 |
| Text and engraving | panel labels, axis marks | missing (§10 "Later") | M7 (optional) |
| `Sweep` | not needed for the router (the drag chain is a catalog length) | missing | later |
| Layout and members (research Candidate C) | a nicer frame, not a must | missing | later (after M4) |
| Mutual encapsulation of bought parts: a catalog part exposes ports only | every catalog item | follows from §1 invariant 2 | M4 |

### Catalog (layer 4)

| Capability | Router needs it for | Status | Milestone |
|---|---|---|---|
| M3–M5 socket-head cap screws and nuts, M3/M4 heat-set inserts, 608, clearance and fit helpers | printed parts | present (6 items) | 1b |
| An item data model: dimensions, ports, a geometry generator, ratings, a source per value | every bought part | missing | M4 |
| Fasteners M2–M8 in the common families (ISO 4762, 7380, 10642/7991, 4032 nuts, 7089 washers, T-nuts for 20/40 slots) | about 250 fasteners | missing | M4 |
| Aluminium extrusion 2020/2040/2060/2080/4040, a length param, slot ports, end taps | frame, gantry, bed | missing | M4 |
| Linear rails MGN9/12/15 and HGR15/20, with carriages and C/C₀ ratings | the three axes | missing | M4 |
| Ball screws SFU1204/1605, nuts, BK/BF supports | the three axes | missing | M4 |
| Stepper motors NEMA17/23: flange pattern port, shaft port, holding torque, torque–speed points, rotor inertia | torque checks | missing | M4 |
| Couplers, deep-groove bearings (6000 series, 688) | drivetrains | missing (only 608) | M4 |
| GT2 belts and pulleys | the plotter showcase | missing | M4 |
| Electrical envelopes: controller boards (hole pattern), PSU, fans, glands, IEC inlet, microswitches | the electronics box | missing | M6 |
| Spindle envelopes (52/65 mm), ER11 | spindle mount | missing | M4 |
| `Hardware` node kind: bought, cached by designation, a light body, counted in the BOM | tree size, BOM | missing | M4 |
| `fasten()`: fastener stacks through ports that choose the screw length and check engagement | about 100 bolted joints | missing | M4 |
| Catalog queries by rating (`rail load>=2kN length>=500mm`) | sizing | missing (`lookup()` matches names only) | M4 |

### Engineering (layers 5 and 7)

| Capability | Router needs it for | Status | Milestone |
|---|---|---|---|
| Physical units: force, stress, torque, time, frequency, speed, acceleration, inertia; length × length | every check | missing (six string dimensions in `core/units.py`) | M5 |
| Materials with E, ν, yield, UTS, damping ratio and CTE, each sourced | every check | missing at the time (2026-09; since M5 and open core O4 the materials registry, `aicad.materials`, holds sourced E, yield, UTS, expansion and per-process values; damping still missing) | M5 |
| Load cases (force or moment on a port; acceleration of an assembly; gravity) | every check | missing | M5 |
| Section properties from geometry (A, I, J of a planar section) | beam checks on real extrusions | missing | M5 |
| Analytic checks: beam deflection, bolt shear and thread strip, screw critical speed and buckling, motor torque and acceleration, rail life, first natural frequency | the justification | missing | M5 |
| Check provenance (`model`, `assumptions`, `valid_when`, refusing outside validity) | honest limits | missing | M5 |
| Mass properties (centre of mass, inertia tensor) per part and assembly | torque, modal | partial (`mass()` only) | M5 |
| Parameter sweeps and trade tables (`sweep`) | sizing | missing (overrides exist, one build at a time) | M5 |
| FEA, static and modal, on parts and bonded assemblies | side plates, gantry modal | missing | M9 |
| Mesh-convergence evidence, cross-validation against analytic checks | honest limits | missing | M9 |
| Tolerance stack-ups through joints | tram, rail parallelism | missing | M10 |
| Motion-envelope collision sweeps | "nothing collides" | missing | M10 |

### Process outputs (layer 6)

| Capability | Router needs it for | Status | Milestone |
|---|---|---|---|
| STL, 3MF, STEP; export blocked on errors | printed parts | present | 1d |
| FDM lints (thin wall, overhang, build volume) | printed parts | present (curved walls not measured: 1d carry-over) | 1d, fix in M3 |
| A `sheet` process: bends, K-factor, flat pattern, sheet lints | brackets, electronics box | missing | M6 |
| DXF output (flat patterns; 2D profiles for a laser or router) | sheet parts, the spoilboard | missing | M6 |
| CNC lints (inside corner radius vs tool, tool access, minimum feature width, drill depth ratio) | machined plates | missing (a 1d carry-over; `[cnc]` has no keys) | M8 |
| CNC setups, stock, work-holding, operations from the feature graph | machined plates | missing | M8 |
| G-code through an engine, with a post-processor, plus stock-removal verification | machined plates | missing | M8 |
| Drawings: HLR views, sections, dimensions attached to tags, callouts, fits, title block | every made part | missing | M7 |
| BOM and cut list | the deliverable | missing (§10 "Later") | M4 (v1), M6 (blanks), M7 (tables) |

### Agent surface and evals

| Capability | Status | Milestone |
|---|---|---|
| `build`, `test`, `inspect`, `measure`, `query`, `render`, `export`, `catalog` tools; `aicad://reference/features` | present | 1d, M2a |
| Guides, `design`/`review-structure` prompts, `aicad://reference/frames` | planned | M2c |
| A tree summary and paging for large assemblies (`inspect depth=`, counts, `--filter`) | missing | M3 |
| `bom`, `drawing`, `cam`, `analyze`/`simulate`, `sweep`: new tools, or `export` formats | missing | M4–M9 |
| An eval harness, generation and modification tasks, regression-rate metric | present (`evals/`; 1e done 2026-10-05) | 1e |
| A **claim ledger**: the design report, each claim tied to a check id | missing | M5 (introduced), M10 (flagship) |
| Per-milestone evals and the flagship rubric | missing | each milestone; M10 |

---

## Milestones

### M3: Machine-scale assemblies (M)

**Goal.** Make a machine-sized assembly buildable, navigable and exportable, and close the hole vocabulary a machined or bolted part needs. It is also the milestone that removes the deprecated spellings (§3.7), and it carries the 1d and M2a carry-overs that matter at scale.

**Scope:**
- **Deprecations:** `mate()` removed; `part-has-children` becomes an error; the tree port key `face` removed, with the schema moving to 2, since that removal is the break §3.7 promised.
- **Hole vocabulary:** `Holes(..., counterbore=(d, depth) | countersink=(d, angle) | thread=M5, thread_depth=)`.
  - The thread metadata is data, and the geometry is the tap-drill bore.
  - A cosmetic thread is recorded for drawings and CAM.
  - Roles: `holes.cbore_floor`, `holes.cbore_wall`, `holes.csink`.
- **Axis ports:**
  - `self.port("rail", Axis(...))` or `self.port("slot", Slot(face, axis))`: a line with a frame along it and a usable length.
  - `joint(anchor_axis, moving, at=distance, turn=)`.
  - An `at` outside the usable length is `port-mismatch`, naming both lengths.
- **Configurations:**
  - An assembly param may drive a joint's `at`/`offset`/`turn`.
  - `configurations()` yields named param sets (`home`, `x_max`, …).
  - A check can be declared `across=configurations`; each configuration is a placement-only rebuild, since bodies are cached, so it is cheap.
  - No solver: one joint places one child, as now.
- **Scale:**
  - Instanced placement of cached bodies throughout (checks, render, export).
  - Batching of patterns on derived faces (the M2a carry-over).
  - Tree summaries: `inspect(path, depth=, kinds=)` with counts, not full dumps.
  - Render levels of detail: bought parts drawn as their bounding envelope when asked.
- **Structured STEP:** XCAF products, instances, names and colours; one entry per part class, instanced.
- **Carry-overs:**
  - `min_wall`/`thin-wall` on curved walls;
  - the `fits` coplanar-contact rule;
  - disk-cache garbage collection (LRU with a size cap);
  - determinism matching faces by tag;
  - the `out` resolution mismatch.

**Success criteria:**
- A fixture `machine_scale` of 300 parts (12 classes, 250 instances in patterns) builds:
  - cold in ≤ 90 s;
  - warm after a one-leaf edit in ≤ 5 s (baselines pinned in CI on a reference machine; the CI check fails on a 2× regression);
  - `render` at the default views in ≤ 10 s.
- `inspect` of that root at the default depth fits in ≤ 3,000 tokens (measured with a tokenizer in the test), and every node is reachable by path.
- A STEP of the fixture opens in FreeCAD and in one other reader with 12 products and 250 instances. It is ≤ 1.3× the size of the per-class sum, which shows the solids are instanced.
- A carriage jointed `at=0mm` and `at=400mm` on a 500 mm rail port lands within 1e-6 mm of its expected frame. `at=480mm` with a 60 mm carriage is `port-mismatch`.
- `no_interference(across=configurations)` reports the configuration name in its failure message and location.
- Holes:
  - An `M5` threaded hole measures the ISO tap drill (4.2 mm).
  - `inspect` lists `thread M5x0.8 depth 10mm`.
  - A counterbore for an ISO 4762 M5 matches the catalog head (8.5 mm) plus the fit allowance.
  - Each new role passes its §8.8 reference-stability row.
- No `deprecated` warning remains in the repo; the 1d enclosure file is removed or ported.

**Dependencies:** M2c and 1e. 1e's evals set the baseline that M3's breaking change must not regress.

**Risks:**
- **XCAF export determinism.** OCCT stamps timestamps and counters, as already handled for plain STEP. *Spike:* write the 300-part STEP twice and compare the bytes. *Kill:* if it cannot be made byte-stable, compare by a parsed fingerprint instead.
- **Configurations can blur invariant 6/7** ("joints never move"). Keep them as param overrides, so each configuration is an ordinary deterministic build, with no persistent state between them.
- **Axis-port joints need a new §8.8 row:** frames along the axis stay rigid and proper, and `at` is monotonic.

**Eval added.** "Here is a 3D-printer enclosure project. Add a hinged door, and make sure it clears the printer's gantry when open and closed." The agent must use an axis port for the hinge, two configurations and `no_interference(across=...)`. A modification task: "switch every M4 to M5 and keep the counterbores right".

---

### M4: Catalog I: motion hardware, fasteners, BOM v1 (L)

**Goal.** Most of a machine is bought. Make choosing, sizing and jointing bought parts as easy as modelling a box, and produce the first BOM.

**Scope:**
- **Item model** (`aicad.catalog`, pure Python):
  - an `Item` has a designation, family, dimensions, ports, ratings, and a `source` per rating (a datasheet URL or standard number, plus the date read);
  - geometry comes from a generator in `kernel`, parametric and not imported vendor STEP, so it is deterministic, cacheable and licence-clean;
  - optional vendor STEP import as an envelope only, never as the source of dimensions.
- **`Hardware` node kind:**
  - a leaf that is neither `Part` nor `Assembly`;
  - its body is generated by designation and cached globally (not per project);
  - process `bought`; it shows in the tree, BOM, render and interference checks;
  - it exposes only ports (§1 invariant 2 holds for bought parts too).
- **Families:**
  - fasteners M2–M8 (4762, 7380, 7991/10642, 4032, 7089, drop-in and hammer T-nuts, 2020/4040 slot);
  - extrusions 2020–4080;
  - MGN9/12/15 and HGR15/20 rails and carriages;
  - SFU1204/1605 ball screws, nuts, BK/BF10/12 supports;
  - NEMA17/23 motors;
  - jaw and bellows couplers;
  - 6000/6200/688 bearings;
  - GT2 belts, pulleys and idlers;
  - spindle envelopes.
  - About 150 designations, generated from tables.
- **`fasten(stack=[a.port, b.port], screw=ISO4762, size=M5)`:**
  - places screw, washer and nut or T-nut instances;
  - picks the shortest stock length giving ≥ 1.5 d engagement (from the thread metadata of M3);
  - fails `port-mismatch` on a size mismatch, or `no-fastener-length` when no stock length fits;
  - counts in the BOM.
- **Catalog queries by rating and dimension:** `catalog("rail family=MGN C>=4kN")`. The results carry the source of each rating.
- **BOM v1:** `aicad bom TARGET` (and MCP `bom`) groups bought items by designation and made parts by class and params, with process, material and a stock envelope, plus an extrusion cut list. Output as JSON, CSV or Markdown.
- **MCP:**
  - `aicad://catalog` (families) and `aicad://catalog/<family>` (a table, not the whole data);
  - a `linear-motion` guide (M2c's guide format): rail spacing, fixed and supported screw ends, coupler choice.

**Success criteria:**
- Every rating in the catalog data has a `source`. A meta-test fails on a rating without one.
- Every generated item:
  - builds deterministically;
  - matches its table dimensions within 1e-6 mm, measured by `measure` on its ports;
  - has §8.8 port-frame tests.
- A linear-rail test rig fixture (a base plate, an MGN12 rail, 2 carriages, a carriage plate, an SFU1204 screw with BK/BF10 supports, a NEMA23 and a coupler) builds from the catalog with ≤ 120 lines of user code.
- Its BOM lists exactly the expected designations and counts; a golden BOM file is compared in CI.
- `fasten()` picks M5 × 12 for a 6 mm plate into an M5-tapped 6061 block with 10 mm thread depth. It fails with the stated code when the tapped depth is 4 mm.
- A bought part's body is built once per designation across a whole project (cache stats in the build result).
- The `catalog` tool's reply for a family query is ≤ 1,500 tokens (paged).

**Dependencies:** M3 (axis ports, threads, `Hardware` needs the scale work).

**Risks:**
- **Data provenance and drift.** Vendors' MGN tables differ slightly, and ratings vary between the HIWIN-style originals and clones. *Decision:* designations follow the reference manufacturer, and a user can override an item in `project.toml`, as materials are overridden now.
- **Licence of data.** Numeric dimensions from standards and datasheets are facts, but copying tables verbatim from a copyrighted standard is not. Enter values, cite, and don't reproduce the standard's text.
- **Geometry reuse.** bd_warehouse (Apache-2.0, https://github.com/gumyr/bd_warehouse) generates ISO fasteners and bearings on build123d. *Spike:* can its generators be wrapped, with aicad's tags and ports added, and stay deterministic? *Kill:* if not, generate simplified geometry (a head and a shank cylinder, no helical threads).
- **Tree bloat.** 250 fasteners as nodes. M3's summaries must hold; *kill criterion:* if `inspect` at the default depth exceeds the M3 budget, fasteners collapse to one `fastener set` node per `fasten()` call.

**Eval added.** "Design a linear-rail test rig: 300 mm travel, an MGN12 rail, a NEMA23 driving an SFU1204. Give me the BOM." Graded on:
- it builds;
- `fasten()` is used rather than bare holes;
- the BOM equals the rubric's;
- no bought part is modelled by hand.

A modification task: "swap MGN12 for MGN15 and keep the carriage plate's holes right". Graded on whether the pattern-port joint catches the spacing change.

---

### M5: Engineering checks (L)

**Goal.** Layer 5. Turn "will it be stiff enough / fast enough / strong enough" into `checks()` that name their model, their assumptions and where they stop being valid.

**Scope:**
- **Units:**
  - a real dimensional algebra (length, mass, time, angle, plus derived force, stress, torque, energy, power, frequency, speed, acceleration, inertia, stiffness);
  - `N`, `MPa`, `N*m`, `Hz`, `mm/s`, `m/s2`, `kg*m2`;
  - area and volume stay as they are; length × length finally works (a 1d carry-over).
- **Materials:** `E`, `nu`, `yield`, `uts`, `damping` (a ratio, with a stated default per class), `cte`, each with a `source`. `[materials.<name>]` gains these keys. A missing property makes a check that needs it `missing-property`, never a default.
- **Mass properties:** `centre_of_mass(x)`, `inertia(x, about=port)` for parts and assemblies, through `measure`.
- **Load cases:** `LoadCase("cutting", forces=[Force(port, (0, 0, -100)*N)], accel=..., gravity=True)`, declared in an assembly's `loads()`. Ports are the only application points, so loads are named, not picked (§11 layer 7).
- **Section properties:** `section(part, at=datum)` gives the area, I_u, I_v and J of the actual planar section (OCCT `GProp` on the section face). An extrusion's I comes from its real profile, not a table.
- **Check library** (`aicad.eng`, pure declarations; evaluation in `kernel`):
  - `beam_deflection(member, supports=from_joints|"fixed-fixed", load=)`;
  - `bolt_shear(fastened)` and `thread_strip(fastened)`;
  - `screw_critical_speed(axis)` and `screw_buckling(axis)`;
  - `axis_torque(axis, accel=, speed=)` against the motor's torque–speed points;
  - `rail_life(axis, duty=)`;
  - `natural_frequency(subassembly)` (Rayleigh / Dunkerley lumped model);
  - `thermal_balance(enclosure)` (an order-of-magnitude check).
- **An `Axis` helper assembly** (rail + screw + motor + supports): the unit these checks read. It names the drive train, so checks need no guessing.
- **Provenance:** every engineering `CheckResult` gains `model`, `assumptions`, `inputs` (every value with its path or catalog source) and `validity`. Outside validity, a check returns `not-applicable` with the reason; it never passes.
- **`sweep` action and tool:**
  - `sweep(file, params={"gantry.beam": ["2060", "2080"], "x.motor": ["NEMA17", "NEMA23"]}, report=[check names, mass])`;
  - returns a table, building each point through the cache;
  - capped at 64 points.
- **Design report v1:** `aicad report TARGET` writes Markdown with one row per claim-bearing check (claim, value, check id, model, assumptions, validity) and renders. This is the claim ledger.
- **Guide:** `machine-frames`, covering stiffness budgets and the typical desktop router cutting forces as ranges, with sources.

**Success criteria:**
- Each analytic check is validated against a worked textbook or vendor example, cited, within 1%, as a unit test:
  - a cantilever and a simply supported beam;
  - bolt shear;
  - THK's critical-speed formula;
  - Euler buckling;
  - L10 life;
  - a single-degree-of-freedom frequency.
- A short, deep beam (span / depth = 4) returns `not-applicable`, naming the ratio and the limit.
- `section()` of a 2020 profile generated in M4 matches the manufacturer's published I within 3% (the published value is a rounded, simplified-profile figure; the tolerance says so).
- The single-axis actuator fixture has five checks: deflection, torque margin, critical speed, buckling and rail life. Its design report lists them with sources.
- Changing the motor to NEMA17 flips the torque check to FAIL with the margin in the message.
- A 2 × 2 `sweep` returns a 4-row table in ≤ 4 cold builds plus cache hits.
- `missing-property`, `not-applicable` and each new unit dimension have diagnostic fixtures (§8.4). The meta-tests list the new codes.

**Dependencies:** M4 (ratings, `fasten()`, rails, screws, motors), M3 (configurations, for the worst case across positions).

**Risks:**
- **Unit algebra touches everything.** `Quantity` is used across core and the cache key. *Spike:* the new `Quantity` behind the old API, with the full suite and the fingerprints unchanged. *Kill:* if the fingerprints or cache keys shift, stage it: new dimensions only in `aicad.eng` at first.
- **False confidence.** The largest product risk of this layer. *Mitigation:*
  - validity guards are part of each check's contract, and tested;
  - the report has a mandatory "not checked" section, generated from the checks that were not declared for the axes present.
- **Boundary conditions from joints.** "Fixed" vs "pinned" is a modelling choice. *Rule (invariant 7):* when a support type is not stated and the joint does not determine it, the check reports both bounds, never one.
- **Cutting-force defaults.** No default: the user or agent states a load case, and the guide gives ranges with sources.

**Eval added.** "Here is the linear-rail test rig. Make it a single-axis actuator that moves a 5 kg load at 1 m/s², and justify it." Graded on:
- checks present for torque, critical speed, buckling and life;
- all pass;
- the design report exists;
- no check outside its validity is claimed as a pass;
- the right motor is chosen through `sweep` or reasoning shown in the checks.

A negative task: "prove this 12 mm, 1 m screw is fine at 3000 rpm". The agent must report that it fails, not force a pass.

---

### M6: Sheet metal (M)

**Goal.** A new process, `sheet`: brackets and enclosures modelled the way they are made, with exact flat patterns and DXF files a laser shop accepts.

**Scope:**
- **Process:** `sheet` in `PROCESSES`. `[sheet]` holds `thickness`, `bend_radius`, a `k_factor` table (material × thickness × radius, with a source per row), `min_flange` and `relief`.
- **Modelling approach: flat-first** (see the decisions below).
  - A `SheetPart` declares a flat `Blank(sketch)`, then `Bend(line=datum_or_edge_key, angle, radius=, side=)` and `Flange(edge, length, angle)` (sugar for extending the blank and bending it), plus cutouts on the blank.
  - aicad folds the blank to the 3D solid.
  - The flat pattern is exact by construction, not recovered by unfolding.
  - Roles: `bend[i].inner`, `bend[i].outer`, `flange.face`, `blank.side[key]`.
- **Flat pattern:** `flat(part)` gives a 2D profile with bend lines, directions, angles and radii, and the blank size. `measure` gains `flat_size(x)`.
- **DXF:** `export(format="dxf")`:
  - for a sheet part: the flat pattern, with layers `CUT`, `BEND_UP`, `BEND_DOWN` and `ETCH`;
  - for a planar `cnc`/`none` part: its outline and holes;
  - written with ezdxf (MIT, https://github.com/mozman/ezdxf), or build123d's own DXF export if it meets the layer and determinism needs (see the spike).
- **Lints:**
  - `min-flange`: the flange is shorter than about 4 t + r;
  - `hole-near-bend`: a hole closer than 2 t + r to a bend;
  - `bend-radius`: the radius is under the material minimum;
  - `missing-relief`;
  - `sheet-thickness`: a feature asks for another thickness.
- **Catalog:** electrical envelopes (controller boards with pattern ports, PSUs, fans, glands, an IEC inlet, PEM-style self-clinching nuts), added to M4's model.
- **Guide:** `sheet-enclosures`.

**Success criteria:**
- For 12 test bends (90°, 45° and 120°; 1, 1.5 and 2 mm; steel and aluminium), the flat length equals the hand-computed bend-allowance length within 0.01 mm. The worked numbers are in the test, from a cited K-factor source.
- Folding the flat pattern reproduces the 3D part with an equal fingerprint (a round trip).
- The sheet-metal electronics box fixture (a base and cover, the controller on a pattern port, vents as a pattern, a fan cutout, glands) builds and produces DXFs that:
  - open in LibreCAD and in ezdxf's audit with no errors;
  - have bend lines on their own layers;
  - are byte-identical across two builds.
- Each lint has a fixture pair (§8.4).
- The BOM lists each sheet part's blank size and thickness.

**Dependencies:** M3 (hole vocabulary; PEM nuts use thread metadata). It is independent of M4 and M5 apart from the envelopes, so it can run in parallel with M5.

**Risks:**
- **Tagging bend faces through the fold.** The fold is a sequence of rigid transforms plus cylindrical bend solids. *Spike:* fold a 3-bend blank, carry every blank tag and hole to the 3D solid by construction history (§5.2 rules), no geometric matching. *Kill:* M0's criterion; if it fails, restrict to 90° bends with a constant radius.
- **Corner treatments** (closed corners, overlapping flanges) are hard. *Scope:* open corners with relief only in M6; closed corners later.
- **K-factor honesty.** Shops differ. The DXF header and the report state the K-factor used and its source, and `project.toml` overrides it per shop.

**Eval added.** "Design a sheet-steel box for this controller board and a 24 V PSU, with a fan, cable glands, and a lid on M3 PEM nuts. Give me DXFs." Graded on:
- builds, with no sheet lints;
- DXF valid;
- the board jointed by its hole pattern;
- the fan airflow path not blocked (`no_interference` of the fan envelope with the internals).

---

### M7: Drawings (L)

**Goal.** 2D drawings a shop can make parts from, where each dimension is attached to a named feature and not to raw geometry. That is where aicad's stable references pay off.

**Scope:**
- **Views:** orthographic views by HLR (OCCT `HLRBRep`, already in the kernel dependency), in first- or third-angle projection; section views with hatching; detail views; an isometric view. Deterministic line order, as the render path already is (§9).
- **Dimensions:**
  - `Dim.distance(a, b)`, `Dim.diameter(ref)`, `Dim.angle(a, b)`, where `a` and `b` are paths or refs;
  - declared in a part's `drawing()` method (like `checks()`), or produced automatically from the feature graph:
    - `Holes` gives a callout `4× M5×0.8 ↧10`, `⌴ ⌀8.5 ↧5` from M3's metadata;
    - pocket depths;
    - overall sizes;
    - datums as dimension origins.
- **Tolerances and fits:** a general tolerance per ISO 2768 (the class is a setting), per-dimension `±`, and ISO 286 fits (H7 and so on) with limits computed, from a table sourced in the catalog.
- **Sheets:** A4–A2, a title block (part, material, process, mass, scale, revision from git, units, projection symbol), and on assembly drawings a BOM table and balloons.
- **Outputs:** SVG and PDF (and DXF of the views). `render` of a drawing as a PNG, so the agent can look at it.
- **Lint `undimensioned-feature` (info):** a manufacturing feature (hole, pocket, bend) with no dimension or callout. A check of completeness, not of correctness.
- **MCP:** a `drawing` tool (target, part, sheet, views); the drawing is returned as a PNG plus paths.

**Success criteria:**
- The actuator's gantry-style plate drawing is generated with zero `undimensioned-feature` rows.
- Changing a param moves the dimension values and keeps every dimension attached. This is a reference-stability test over a sweep, as §8.3 does for faces.
- Each dimension's value equals `measure` of the same refs within 1e-6 mm; a test checks every dimension on the fixture drawings.
- SVG and PDF are byte-identical across two builds.
- The PDF opens in two readers; the SVG validates.
- The hole callout text for each M3 hole variant matches a golden string.

**Dependencies:** M3 (hole metadata), M4 (the BOM table, hardware to leave out of views), M6 (flat-pattern drawings), M5 (mass in the title block is already there).

**Risks:**
- **Layout quality.** Automatic dimension placement without clutter is a classic hard problem. *Scope:* a simple placement rule (dimensions outside the view, stacked by size, collisions moved outward), and "readable, not beautiful" stated as the bar. A human-rated eval of 10 drawings, with a pass bar the maintainer sets.
- **HLR performance** on parts with many fillets. *Spike:* HLR of the three heaviest fixture parts in under 5 s each. *Kill:* fall back to `HLRBRep_PolyAlgo` (on the mesh), which is faster but approximate, and label the drawing as such.
- **Standards text.** Don't embed standards text. Implement conventions from the maintainer's decision (below), and cite section numbers only.

**Eval added.** "Make shop drawings for the actuator's machined plates." Graded on:
- zero undimensioned features;
- every hole called out with its thread;
- fits on the bearing bores;
- the drawing PNG read back by the agent, which answers a question about it (for example "which hole is tapped?").

A modification task: "move the motor 10 mm". The drawings must follow with no manual edits to dimensions.

---

### M8: CNC process outputs (L; can split into M8a and M8b)

**Goal.** Machined plates with setups a machinist (or a CAM engine) can use as they are, and then G-code, with honest verification.

**Scope, M8a (engine-neutral; valuable alone):**
- **`[cnc]` settings:** machine envelope, spindle rpm range, a tool library (flat and ball end mills, drills, taps, chamfer mills: diameter, flute length, stick-out), and a default stock allowance.
- **CNC lints** (the 1d carry-over):
  - `inside-corner-radius`: the radius is below the smallest applicable tool's radius;
  - `tool-access`: a face no allowed setup direction reaches;
  - `min-feature-width`;
  - `drill-depth-ratio` (> 5 d warns);
  - `thin-floor`.
- **Setups:**
  - `setups()` on a `cnc` part yields `Setup(direction="-z", stock=Stock.plate(...), workholding="vise"|"fixture-plate", wcs=datum)`;
  - it is checked that every face is reached by some setup, with the unreached ones listed.
- **Operations from the feature graph, not from recognition** (aicad's structural advantage):
  - `Extrude(cut)` gives a pocket, or a profile if through;
  - `Holes` gives a drill, and a tap if threaded;
  - a counterbore gives a helix or pocket operation;
  - `Chamfer` gives a chamfer-mill operation;
  - the outer outline gives a profile with tabs.
  - Each operation carries its feature path, so a failure maps back to the source line.
- **Outputs:**
  - a setup sheet (Markdown or PDF, reusing M7's views);
  - STEP per setup (the part in the setup's work offset, with its stock);
  - `cam.json`: a neutral job description of operations, tools, depths and feeds as inputs.

**Scope, M8b (G-code):**
- **The engine adapter** runs the chosen engine (see the decisions) in a sandboxed subprocess from `cam.json`, and posts to GRBL and LinuxCNC.
- **Feeds and speeds** come from a table per material and tool, with a source; there is no hidden default.
- **Verification:**
  - a stock-removal simulation (dexel or voxel, or the engine's own) compared with the part;
  - it reports leftover stock above the tolerance, gouges into the part, rapid moves through stock, and moves outside the machine envelope.
- **G-code is never claimed safe.** The report states what was verified.

**Success criteria:**
- M8a:
  - Every machined plate of the actuator and of the plotter gets zero unreached faces with ≤ 2 setups.
  - A plate with a 1 mm inside radius and a 3 mm smallest tool gets `inside-corner-radius`, naming the pocket path and the tool.
  - `cam.json` round-trips; every operation names its feature path.
- M8b:
  - For three fixture plates, the G-code runs in a simulator (e.g. CAMotics, if its licence allows running it as an external tool) or the engine's own simulation with no gouge and no envelope violation, and the leftover stock is ≤ 0.1 mm off the part everywhere except the documented tab locations.
  - The G-code is byte-identical across two runs.

**Dependencies:** M3 (thread metadata, tap operations), M7 (setup-sheet views; soft), M4 (tool items could live in the catalog).

**Risks:**
- **Engine integration.** The biggest integration risk in the roadmap. *Spike (before committing to M8b):* drive the chosen engine headless from a script, generating profile, pocket and drill operations for one plate. Measure:
  - determinism;
  - runtime (< 60 s);
  - install footprint on macOS and Linux;
  - licence boundary.
  *Kill:* if no engine passes, ship M8a only and revisit. `cam.json` plus STEP per setup is already useful to anyone with Fusion, FreeCAD or Carbide Create.
- **Safety and liability.** G-code errors break tools, work-holding and machines. The report is mandatory, and the posts refuse unknown machines.
- **Tool access** in full generality needs visibility analysis. *Scope:* test direction rays per face for 3-axis only, sampled, and say so in the lint's message.

**Eval added.** M8a: "Prepare the actuator's plates for machining on a 3-axis router with 3 and 6 mm end mills." Graded on:
- no lints;
- setups cover all faces;
- tap operations present for tapped holes;
- the agent changed corner radii where the lint fired, rather than allowing it.

M8b: graded on the verification report passing.

---

### M9: FEA (L)

**Goal.** Layer 7: static and modal FEA on parts and bonded assemblies, set up from named ports and load cases, returning results the agent can query, and refusing to claim what the mesh does not support.

**Scope:**
- **Engine adapter** (`aicad.sim`, pure; `kernel.sim` runs it): part geometry, then a mesh, then solver input, then parsed results, all in a sandboxed subprocess. It uses the same worker isolation as §5.6, with a separate timeout and memory cap.
- **Meshing:** second-order tetrahedra, with sizes from the geometry and a refinement factor. The face tags are carried to mesh surface groups, so ports become node sets. This is the "loads and fixtures are named, not picked" of §11.
- **Analyses:**
  - linear static: von Mises stress, displacement;
  - modal: the first N modes and their shapes;
  - assemblies with bonded contact at joints (the honest simplification, named as one);
  - bolts as bonded or as beam and spring elements, with the choice stated.
- **Results:**
  - `simulate(file, analysis=, loads=)` (MCP `simulate`) returns a summary: max stress and where (the nearest named face), displacement at each port, and the modes with their frequencies;
  - fields are saved to `out/sim/` as VTU;
  - `render(sim=...)` gives a coloured field PNG;
  - `measure` can ask `sim.displacement(at=port)`.
- **Checks:** `fea_deflection(...)`, `fea_stress(..., factor=2)`, `fea_frequency(...)`, each with an automatic 3-level convergence study. A pass requires a change under 5% between the two finest levels, else `unconverged` (a failed check, not a pass).
- **Cross-validation:** each FEA check on a beam-like member also runs M5's analytic check, and reports both and the ratio.

**Success criteria:**
- **Benchmarks, in CI** (the solver is an optional extra; the job installs it). Each within 2% of its analytic value:
  - cantilever tip deflection;
  - a plate with a hole (Kirsch stress concentration factor, about 3 on a wide plate);
  - the first bending mode of a cantilever.
  - The benchmark numbers are cited.
- The actuator's carriage plate under its M5 load case: the FEA converges, and it agrees with the M5 plate estimate within the stated model difference, or the report explains why.
- The router's gantry side plate (M10 input) runs in ≤ 3 min on the reference machine at the converged mesh.
- A modal analysis of the gantry sub-assembly gives a first frequency within 20% of M5's Rayleigh estimate. That is how far apart the two models are expected to be; a larger gap flags a modelling error.
- Two runs give equal results within 1e-6 relative on the summary values, with the mesh seed fixed and single-threaded meshing.

**Dependencies:** M5 (units, materials, load cases, the analytic cross-checks), M3 (scale), M4 (the parts being analysed).

**Risks:**
- **Mesh determinism.** Gmsh is deterministic single-threaded with fixed options; this has to be proven. *Spike:* 10 runs of three parts, identical meshes by hash.
- **Tag-to-mesh mapping** through the OCC-to-mesh transfer. *Spike:* the port face sets map to node sets on a filleted, pocketed plate. *Kill:* if physical groups cannot be kept, map by geometric proximity to the tagged faces (a fallback, counted as M0 counts them).
- **Install burden.** CalculiX and Gmsh binaries on macOS, Linux and Windows. Keep them as an optional extra with a clear `missing-engine` diagnostic, and never a hard dependency.
- **Assembly contact** is where FEA stops being easy. *Scope:* bonded only; a contact analysis is a non-goal, stated as such.

**Eval added.** "Is the gantry side plate stiff enough under 150 N at the tool? Show the evidence." Graded on:
- the FEA converged;
- the load was applied on named ports;
- the cross-check was reported;
- a thickening was proposed when it fails;
- no unconverged result was claimed as a pass.

---

### M10: Machine design and the flagship (L)

**Goal.** Layer 8, and the router. Put the layers together into whole-machine reasoning, and run the flagship eval.

**Scope:**
- **Motion envelopes:** `sweep_configurations(axes={"x": (0, 300, 10*mm), ...})` runs `no_interference` over a sampled grid of M3 configurations. Placement-only rebuilds with cached bodies, and pairwise bounding-volume culling, keep it tractable. It reports the first colliding pair and its configuration.
- **Tolerance stack-ups:**
  - `stackup(chain=[joints], measure=...)` combines toleranced dimensions (from M7) along a joint chain, worst-case and RSS;
  - contributors are listed; missing tolerances are `not-applicable`, not zero.
- **Trade studies:** `sweep` extended with objectives and constraints (cost from optional catalog prices, mass, stiffness, the torque margin), giving a Pareto table, never a hidden choice.
- **Guides and prompts:**
  - a `cnc-router` guide (architectures: moving gantry vs moving bed; rigidity budgets; the typical failure modes);
  - a `design-machine` prompt (brief → requirements → architecture → the axis drive trains → frame → justify → outputs).
- **Design report v2:** the whole claim ledger, the "not checked" section, and every output linked.
- **The flagship eval harness:**
  - a rubric of ~40 checkable items: every assembly present; the checks in the end-state table present and passing or honestly failed; outputs exist and validate; the BOM consistent with the tree; no hand-modelled bought parts; no allowed errors;
  - run on N agent sessions;
  - the pass rate and the iteration count tracked.

**Success criteria:**
- The 2-axis plotter showcase passes its rubric in ≥ 3 of 5 agent runs.
- The router flagship:
  - an agent with only the MCP server, README and guides produces a design that builds;
  - every claim in its report maps to a check id;
  - ≥ 90% of the rubric items pass in the best of 5 runs, and ≥ 70% in the median.
  - The maintainer confirms the bars before the runs.
- A motion sweep over 30 × 30 × 8 configurations of the router finishes in ≤ 10 min on the reference machine.
- A stack-up of the tram chain lists every contributor with its source dimension path.

**Dependencies:** all of M3–M9.

**Risks:**
- **Agent context and endurance.** A router is a long session: about 60 part files. *Mitigation:* project templates, guides and the claim ledger as the agent's memory; evals measure the session length.
- **The rubric overfits aicad's own outputs.** Have one external reviewer (a machinist) rate one design with a checklist, as ground truth for the rubric.

**Eval added:** the flagship, plus the plotter.

---

## Showcase ladder

Each rung is a fixture project in `tests/fixtures/projects/` (and later `examples/`), built in CI with determinism checked, and used as an eval seed.

| Rung | After | What it proves | Key checkable results |
|---|---|---|---|
| 0. Practice set, bookshelf, enclosure, knob | M2c, 1e | the vocabulary expresses conventional designs | the M2c re-run bar (≥ 9 of 12 match convention) |
| 1. **3D-printer enclosure**: user-modelled 2020 frame, acrylic panels, printed corners, hinged door | M3 | scale, axis ports, configurations, counterbores, structured STEP | door clears the printer in `open` and `closed`; the STEP has one product per class |
| 2. **Linear-rail test rig** | M4 | catalog parts, `fasten()`, BOM v1 | the BOM equals the golden BOM; fastener lengths chosen and checked |
| 3. **Single-axis actuator** (5 kg, 1 m/s²) | M5 | engineering checks with provenance, `sweep` | five checks pass with sources; NEMA17 fails the torque check with its margin |
| 4. **Sheet-metal electronics box** (controller, PSU, fan) | M6 | the sheet process, flat patterns, DXF | flat lengths within 0.01 mm of hand calculation; DXF audit clean |
| 5. **Drawing pack** for rungs 3 and 4 | M7 | dimensions attached to intent, callouts, fits | zero undimensioned features; dimensions equal `measure` |
| 6. **Machined actuator plates** | M8 | setups, CAM-ready outputs, then G-code | zero unreached faces; the simulation shows no gouge |
| 7. **2-axis pen plotter** (GT2 belts, MGN9, NEMA17, a printed carriage, a sheet base, one machined plate) | M8 (+ M5) | a whole small machine with every output type | the plotter rubric |
| 8. **Router gantry** (beam, side plates, Z axis) | M9 | FEA with named boundary conditions, cross-validated | converged; within 15% of analytic |
| 9. **Desktop CNC router** | M10 | the flagship | the router rubric |

---

## Decisions for the maintainer

Ordered by how much later work depends on them. Each gives a recommendation.

1. **aicad's own licence, and the engine boundary.**
   - **The finding:** `pyproject.toml` declares no licence.
   - **The dependencies already in use:**
     - build123d is Apache-2.0;
     - OCCT is LGPL-2.1 with an exception (https://dev.opencascade.org/resources/licensing).
   - **The engines this roadmap considers:**
     - CalculiX: GPL-2.0-or-later (https://www.calculix.de/, https://github.com/OmnibusCloud/CalculiX);
     - Gmsh: GPL-2.0-or-later with a linking exception (https://gmsh.info/LICENSE.txt);
     - FreeCAD, including its CAM workbench: LGPL-2.0-or-later (https://wiki.freecadweb.org/Path_Workbench);
     - OpenCAMLib: LGPL-2.1-or-later (https://github.com/aewallin/opencamlib);
     - scikit-fem: BSD-3-Clause (https://github.com/kinnala/scikit-fem);
     - DOLFINx (FEniCSx): LGPL-3.0-or-later (https://github.com/FEniCS/dolfinx);
     - bd_warehouse: Apache-2.0 (https://github.com/gumyr/bd_warehouse);
     - ezdxf: MIT (https://github.com/mozman/ezdxf).
   - **Recommendation:**
     - license aicad Apache-2.0 (patent grant; compatible with build123d; LGPL dependencies are fine when dynamically linked or imported);
     - adopt a written rule: **GPL engines only as separately installed executables, driven through files in a subprocess**. They are never imported, bundled or linked.
     - This matches the crash isolation aicad already has (§5.6), and it keeps aicad usable commercially by a small shop.
     - Get a lawyer's read before bundling anything in a binary distribution. This is not legal advice.
2. **The motion model.**
   - **Recommendation:** *configurations*. Assembly params drive rigid joints; states are named; checks run across states.
     - It keeps §1 invariants 1, 5 and 7: each state is an ordinary deterministic build, with no solver picking a solution.
     - It covers travel, collisions and worst-case loads.
   - **Defer** true revolute and slider joints and a multi-joint solver. A router has only prismatic axes in series, which configurations express exactly.
3. **Catalog data source and format.**
   - **Recommendation:** a curated in-repo catalog:
     - data tables (TOML or Python) with a `source` per rating;
     - parametric geometry generated by aicad, possibly wrapping bd_warehouse generators;
     - designations named after the reference manufacturer;
     - project overrides in `project.toml`.
   - **Not** scraped vendor CAD and **not** a live vendor API: those are non-deterministic, carry licence terms, and add a network dependency, which §5.4 forbids at build time.
   - Vendor STEP only as an optional visual envelope.
   - A new `Hardware` node kind, so bought parts don't pretend to be `Part`s with a feature graph.
4. **FEA solver and mesher.**
   - **Recommendation:** CalculiX (`ccx`) with Gmsh, both out of process, behind an engine adapter.
     - This is the most-used open structural stack; FreeCAD FEM uses it, so there is a body of validation and practice.
     - Its element library (C3D10) and modal analysis (`*FREQUENCY`) cover what's needed.
   - **Alternatives:**
     - scikit-fem with Netgen: permissive and in-process, but more of the element and solver work is aicad's;
     - FEniCSx: powerful but a heavy install.
   - Decide after the M9 benchmark spike (cantilever, Kirsch plate, modal), with a determinism check.
   - Analytic checks (M5) come first regardless, so FEA is never the only evidence.
5. **CAM engine.**
   - **Recommendation:** first engine-neutral: setups, operations taken from the feature graph, and `cam.json` plus STEP per setup (M8a). That is useful with any CAM, and it is where aicad's value lies.
   - For G-code, spike FreeCAD CAM driven headless in a subprocess (LGPL; mature 2.5D operations; Python post-processors).
   - OpenCAMLib covers 3D surfacing, not the 2.5D pocketing and profiling that plates need.
   - A home-grown 2.5D generator on OCCT offsets is against §11's "integrate proven engines".
   - Kill criterion as in M8.
6. **Sheet-metal approach.**
   - **Recommendation:** flat-first. The blank plus bends are folded to 3D, so the flat pattern is exact and tags follow construction.
   - It is less flexible than "model the solid, then unfold" (Fusion or SolidWorks style), but it is deterministic and honest.
   - An `unfold` of a converted solid can come later.
7. **Drawing standard.**
   - **Recommendation:**
     - ISO 128/129 conventions;
     - metric;
     - first-angle projection by default, with third-angle (ASME Y14.5-style layout) as a `[drawing] projection` setting;
     - ISO 2768-m general tolerance;
     - ISO 286 fits.
   - The codebase and materials are metric and ISO-referenced already (ISO 4762, ISO 273 in the catalog).
   - GD&T beyond fits and the basic feature-control frames is out of scope until someone asks.
8. **Where engineering inputs live.**
   - **Recommendation:** loads in an assembly's `loads()` (named `LoadCase`s on ports), checks in `checks()`, and material properties in `MATERIALS` and `project.toml`.
   - No magic defaults for cutting forces: the guides give ranges with sources, and the agent must state a value.
9. **The schema-2 break in M3.** Removing the `face` port key is the promised break (§3.7). **Recommendation:** do it together with the other M3 tree changes (hardware nodes arrive in M4, additively), and bump to schema 2 once, with a documented diff.
10. **The reference machine for performance budgets.** **Recommendation:** name one machine (the maintainer's Mac) plus one Linux CI runner class, and pin baseline timings in CI, failing at a 2× regression rather than on absolute seconds.

---

## Cross-cutting concerns

**Performance on large assemblies.**
- Today's evidence is small:
  - fixtures of about 20 parts;
  - a quadratic path for patterns on derived faces (10 × 10 took about 15 s).
- The router's roughly 300 parts and 250 fasteners need:
  - instanced bodies everywhere: checks, render, export and interference;
  - bounding-volume culling in `no_interference` and `fits`, which are pairwise today;
  - render levels of detail;
  - lazy evaluation of what an action does not need. For example, `bom` needs no geometry beyond hardware lengths, and `inspect` of a subtree should not evaluate siblings, if the cache misses.
- Budget each: M3 sets the first numbers, and every later milestone adds its own to CI.

**The cache.** New artefacts need keys and storage:
- `Hardware` bodies, keyed by designation plus the generator's version, shared across projects in a user-level cache;
- flat patterns;
- HLR views;
- CAM results;
- FEA meshes and results.

Every one is keyed on its inputs, the same way part bodies are (§5.3):
- engine versions are part of the key;
- FEA results are keyed on the mesh hash, the load case and the solver version.

Other cache work:
- Disk garbage collection (a 1d carry-over) becomes urgent once meshes and results are cached. M3 adds LRU with a size cap.
- The known gaps (mutable module globals, `vars(profile)`) stay documented as unsupported. They are not worth closing before M5.

**Determinism.** Every new output must be byte-stable or fingerprint-stable, with a `--determinism` test:
- STEP with XCAF;
- DXF (no timestamps, fixed handle seeds);
- SVG and PDF (a fixed creation date, fixed font embedding);
- G-code (no dates in the header);
- meshes (single-threaded Gmsh with a fixed seed);
- solver output (parsed and rounded to 1e-6 relative).

External engines are the main threat. Each engine adapter declares its determinism, and it is tested on adoption.

**The MCP context budget.** Tool replies must stay compact as the model grows:
- tree summaries with paging (M3);
- catalog tables paged by family (M4);
- `sweep` returns tables, not builds (M5);
- drawings and FEA fields go back as one PNG plus a short summary, with the full data on disk (M7, M9);
- the design report is a file, and the agent reads its sections by resource.

Also:
- Hold the tool count down. Prefer `export(format=dxf|pdf|svg|gcode)` and a single `simulate` over a tool per output.
- Track the tokens per reply in the eval metrics (1e) and fail a regression.

**Validation limits and honest limits (§11).** These are made concrete as contract items:
- every engineering check has a `validity` predicate, tested at its boundary;
- a check outside validity returns `not-applicable` and is never a pass;
- FEA without convergence is `unconverged` (a failure);
- sampled checks (motion sweeps, tool access) say they are sampled and give the step;
- the design report's "not checked" section is generated, not written by hand;
- the report's scope excludes electrical safety (mains wiring in the electronics box), spindle safety and dust, and says so.

**Security of running third-party engines.** Part files are already unsandboxed Python by design (§5.4). Engines add attack surface of their own:
- They run in a subprocess with:
  - a scrubbed environment;
  - a working directory under `.aicad/`;
  - CPU, memory and time limits (the §5.6 worker pattern);
  - network disabled where the OS allows it.
- Engines are resolved from an explicit path in the user config or on `PATH`. aicad never downloads an engine itself.
- Inputs are generated files only. Engine output is parsed as data, and never executed or `eval`ed.
- Post-processors: only the ones shipped with aicad or named in project config. A FreeCAD post is Python and runs inside FreeCAD's process, never in aicad's.

**Licensing.**
- See decision 1.
- Catalog data: enter values with citations; don't reproduce standards' text or vendor PDFs.
- Keep a `THIRD_PARTY.md` listing every engine, its licence, and how it is invoked (imported vs executed).

**Evals as the spine.**
- Every milestone ships its eval task, in 1e's harness: a task folder in `evals/tasks/held-out/` or `modification/`, with its research and its leak-check or start-check row (`evals/README.md`).
- Regression rate across milestones is tracked, so a new layer never breaks layer 1 competence.
- The flagship rubric is written at M5, when the claim ledger exists, and refined at each milestone, so the target is visible early.

---

## Risks and open questions

1. **Is the DSL-as-code approach still right at machine scale?**
   - Sixty part files is a lot of code for an agent to hold. The research's Candidate C (layouts and members) may be needed for frames: "a 2080 from here to here, tapped both ends".
   - *Open question:* should an extrusion "member" helper arrive with M4 (as a catalog convenience) rather than as a separate later package?
2. **Catalog maintenance** is ongoing work, not a milestone. Who adds items after M4, and how are community additions reviewed for sources?
3. **Liability for "buildable" and "justified."**
   - A hobbyist will build what the agent justifies. The honest-limits rules help, but the product wording matters too: "checked against these models", never "safe".
   - *Open question:* does the maintainer want an explicit disclaimer in the design report?
4. **OCCT robustness at scale.** M1a saw one segfault while fuzzing. Machine-scale booleans (e.g. the T-slot bed with hundreds of features) may find more. Worker isolation contains crashes but does not fix them. Budget time for kernel workarounds in M3 and M4.
5. **Engine install on the target users' machines.** A hobbyist on Windows with no conda is the hard case for CalculiX, Gmsh and FreeCAD. If M9's or M8b's engine can't be installed with one command, those layers serve only the expert. *Open question:* is a container or remote engine runner acceptable, given that the network is allowed at simulation time but not at build time?
6. **Configurations vs "joints never move."** Configurations are a new kind of multiplicity: a check "across" states. They need a clear §4.3 schema for per-configuration results, so a pass is not reported without its state.
7. **The flagship's eval cost.** A router session may take hours of agent time. Five runs per release may be too costly, so the harness should also allow cheaper sub-evals (the plotter) as proxies.
8. **Ordering alternatives.**
   - Sheet metal (M6) and drawings (M7) could come before engineering (M5) if the maintainer values "a shop can make it" over "it's justified".
   - Both orders reach the router. This roadmap puts M5 first, because the justification is what separates aicad from "Python that makes STEP files" (§1's main product risk).
9. **M2b and M2c are still open.** This roadmap assumes their success criteria hold as written. If the M2c practice re-run misses its bar (≥ 9 of 12), fix the vocabulary before M3. Machines built on a leaky vocabulary multiply the friction.

## Addendum (2026-09-29): the maintainer's own machines

The maintainer has a resin (MSLA) printer, plans to buy an FDM printer, and may buy a laser cutter. Real-world validation should start on these, well before the router:

- **Resin (`sla` process).** Fold it into M3 or earlier. It covers fine detail, tighter fits with undersized holes, supports and peel forces instead of overhang limits, drain holes for hollow parts, and orientation on the plate. The first physical test is a resin fit-calibration coupon, whose measured results feed `[fits]`.
- **FDM.** It is already the best-supported process. A filament fit coupon tunes `[fits]` for the new printer, and the enclosure example becomes the first print that validates a joint.
- **Laser cutting (`laser` process).** It rides on M6's DXF pipeline and adds:
  - kerf compensation, so cut lines are offset to keep parts on size;
  - material thickness as a measured param, since plywood and acrylic vary from nominal;
  - tab/slot and finger-joint joinery as joints between flat parts;
  - living hinges;
  - nesting on a sheet, with minimum web and minimum spacing lints.

  Showcase: a laser-cut plywood enclosure or jig, a quick physical win before the router.

Each physical test that fails to fit becomes a friction-log entry or a bug. This is the "does it work in reality" loop, started early and cheaply.

---

## Sliced roadmap

The maintainer approved the direction above (2026-09-29) and asked for smaller steps. This section is the plan to follow. The analysis above stays as the reasoning behind it.

**Rules the slicing follows:**
- **Size.** A slice is 3–6 reviewed tasks, about a third of M2a (12 tasks):
  - **S** is 3–4 tasks;
  - **M** is 5–6 tasks.
  - A slice that grows past 6 tasks at planning time is split again.
- **Every slice ends in something demonstrable.** That is a showcase part or project, an eval an agent passes, or a physical print or cut. The exit demo is the slice's exit criterion, alongside its tests.
- **Physical exits.** A physical exit is done when the maintainer has printed or cut the part and recorded the result in `docs/superpowers/practice/physical/<date>-<slice>.md`. The record holds what was made, the measurements, and what did or did not fit. A misfit becomes a friction-log entry or a bug, not a silent retry.
- **Dependencies are hard.** No slice is ordered before what it needs. "Soft" means the slice is better after that one, but can run without it.
- **Numbering.** The milestones are renumbered M3–M12, each split a/b/c as M2 was:
  - M3 keeps the spec's promise that M3 removes the deprecated spellings (§3.7). This lands in M3a.
  - Where the analysis above says "M3–M10", the "Old" column of the table below maps it to the new numbers.
- **Settled since the analysis.** Decision 1 is settled: aicad is Apache-2.0 (commit `fbea097`). The rule that GPL engines run only out of process still has to be written into the spec when the first engine arrives (M10b or M11a).

### At a glance

| Slice | Goal | Exit demo | Depends on | Size | Old |
|---|---|---|---|---|---|
| **M2d** AI-facing surface (done 2026-10-03, with criteria 1 and 5 not met; spec §10) | part-to-part booleans and the wood kit, load direction and measurable lints, knowledge as skills, `aicad compare`, the discoverability sweep (spec `2026-10-01-aicad-m2d-ai-facing-surface-design.md`) | the three systematic practice misses **match in every attempt** of the skill-testing rounds | M2c | M | new (2026-10-01) |
| **G1** Gears I: involute gears (done 2026-10-07; spec §10) | smooth curves in `Sketch.path` (core); `aicad.kits.mech`: spur and internal (ring) gears, rack and pinion, `mesh()` placement and mesh checks, a planetary set as an assembly helper; process-aware defaults (minimum module on FDM vs resin) | a **printed planetary gearbox** (sun, three planets, ring, carrier) that turns by hand | M2d | M | new (2026-10-01) |
| **G2a** Gears II: helices (done 2026-10-10) | **done.** Core `Extrude(twist=, herringbone=)` and `HelicalSweep`; `aicad.thread` (ISO 68-1/2904, `[fits] thread`), `Thread`, modelled `hole.tapped`, `threads_mate`; helical and herringbone gears; `WormPair`/`Worm`/`WormWheel` (ZI); `Rack`; `Train` and `turns` over motion | a **printed worm drive and a rack-and-pinion slide** (after-probe: ~85 calls vs ~125) | G1 (soft: M6b for turning joints) | M | new (2026-10-01) |
| **D1** Design know-how for printed mechanisms (done 2026-10-10) | **done.** `aicad.parts` (sourced bought-in data and placeable Parts: NEMA motors, couplers, lead screws and flange nuts, rods, LM bearings, SK/SC, MGN rails, ball bearings, pillow blocks, DIN 911 keys, ISO 4026 set screws); `hole.nut_trap` and `screw_fits` into a nut; `hole.bore` for linear and ball bearings with `shoulder=`; `reach()` tool access; `mech.Slide`, `LeadScrewPair` in `Train`, `Rack.for_stroke`, `load-path`; `aicad help addressing/api/materials`; the `building-mechanisms` skill and `examples/stage` | a **printed lead-screw focus stage** with bought-in parts, nut traps and checked tool access (after-probe: ~60 calls vs ~90, 8 stuck points vs 14) | G2a | M | new (2026-10-10) |
| **G2b** Belts and the plotter drive (done 2026-10-11) | **done.** physical units (N, N·m, kg, s, rpm); aicad.parts GT2 pulleys, idlers and belt data, SG90/MG90S and horns, Bumpon and Keystone feet, four controller boards, NEMA 17 torque; .at(axis=); mech.Belt solved at the pitch line with its band, in Train and turns (re-solved per step), belt_ok and hole.belt_clamp; mass() in checks, drives, sag, lifts; mech.Swing and mech.Follower; turns over two slides; reach(at=[...]) and into any screw hole; aicad help belts | the **pen plotter** again: about 75 tool calls against about 150, 16 stuck points (a new kind) against 17, no drive part from memory | D1 | M | re-scoped (2026-10-10) |
| **E1** Frame strength for printed machines (done 2026-10-11) | **done.** printed materials' strength by orientation, allowables and `[fdm]` walls/infill/safety; generated loads (belt tension, drive force, weight) and `Support`; a frame model (sections sliced from the solid, Timoshenko members, joints from screws/contacts/press fits, rigid and pinned bounds, validity and "needs FEA") behind `holds()`; joint capacity in `screw_fits(load=)`; `belt_ok`'s frame rule; `fdm.split`; `reach(without=, at=any_of(...))` | the **pen plotter** again, now with a frame that holds its belt tension (the G2b probe's folded); 14 stuck points against 16 | G2b | L | new (2026-10-11) |
| **A1** Machines from sub-assemblies (done 2026-10-11) | **done.** part and motion ports (`self.port("carriage", self.carriage)`, `self.port("travel", self.slide)`), re-exported a level at a time, so a parent checks a sub-assembly's insides only through exports; a path-keyed kernel (sweeps, rectangles, belts, reach, holds at any depth); a sliding joint in `holds` (a rod in a slide bore, an LM8UU); a desk under the feet in `reach`; `examples/plotter` (one `BeltAxis` placed twice); `aicad help addressing` covers exports | the **pen plotter** again, built from one axis class placed twice: 192 checks, `holds` through the carriages' bearings, about 130 calls against about 140, 11 stuck points against 14 | E1 | M | new (2026-10-11) |
| **R1** Router drive parts and the tool tip (done 2026-10-13) | **done.** stated holes on every bought part; sourced router parts (SFU ball screws with journals, DIN nuts, BK/BF/FK/FF, Misumi couplers, HIWIN rails with ratings and rigidity, spindles/collets/end mills with a tip, Misumi extrusions read by catalog section, NEMA 23 by model and supply, whole drag chains, rated feet); `BallScrewPair` and drives' torque/speed/thrust/holding with `supply=`, `force=`, `counter=`; `cutting_force`; `turns` over N slides (sound, order-independent) with `allow=`; `covers`; `feet_ok`; `examples/router` (156 checks); fuzz tests for G2b-R1; a repro test per OCCT entry | the **desktop router**: three fresh agents designed one from catalog parts with a stated cut, 57-68 calls against about 105 | A1 | L | new (2026-10-12) |
| **W1** Cable runs (done 2026-10-14) | **done.** sourced chain cables, stock leads and terminals (`CableSpec`, `Terminal`); `lead` ports on motors, spindles and servos; `Cable(spec, ends=, via=)` through ports and drag chains at any depth, a junction where a stock lead meets a chain cable; free spans as arc-line-arc at k·d, the worst pose sampled with a bound so the cut is never short; a body per piece (OCCT-049); drag chains drawn open, with mounts; cables re-solved in `turns`; `cables_ok` (12 rules a cable, 6 a chain, `seated` and `clear` among them); `aicad export --format cables` (a cut list and a WireViz harness) and `--no-checks`; `examples/router` (7 cables, 250 checks) and `examples/plotter` wired; `aicad help cables`; fuzz tests, OCCT-049/051 repros | the **desktop router** wired: a fresh agent declared all seven cables, reached an R48 chain by following `bend`, swept them and exported the cut list and harness, in about 96 calls against 88; its stuck points moved to clips and routing (W2) | R1 | L | new (2026-10-12) |
| **W2** Cable clips and their mounts (done 2026-10-14) | **done.** sourced clips and ties in eight families (`ClipSpec`, `TieSpec`: 32 clip rows, two ties); `Clip(spec, on=, face=, at=, along=)` on a host's face, drawn, cutting its own mount by the host's process (`MountCut`) and holding the cable at its axis; bundles by Glenair's D, a shared span's radius, sweep and lane bound (never short, per radian it turns); still spans taut, free spans at k·d + D/2; `DragChain.slot`; `cables_ok`'s clip rules (fits, tie, mount, adhesive, hold, clear: one verdict) and `span` (IET, capped at FAA's 610mm) and `lead_in`; checked proposals to paste, one clip for a shared span; the cut list's taut, clips and lanes columns and a to-buy block of clips, ties, screws, nuts, T-nuts and inserts; `aicad help clips`; `examples/router` (nine catalogue clips, 318 checks, +13.4s cold) and `examples/plotter` (two printed tie slots, 221 checks); fuzz tests, no new OCCT issue | the **desktop router** held by real clips: a fresh agent used five catalogue clips with their mounts cut and bought, shared a clip as a bundle and left no span over its limit, in 74 calls against 92 for a fresh baseline that made about 35 clip ports by hand; its stuck points moved to routing over edges and junctions | W1 | L | new (2026-10-13) |
| **R2** Router stiffness (done 2026-10-23) | **done.** the tool tip's stiffness as a band: guides and drives as springs in the frame (`holds` through carriages and ball screws, rated), joints that bend (face to face about its compression edge, EC3's soft end for bounded joints), plates and drawn T-slots as labelled bands, exact section cores (OCCT-053 to 063 catalogued); `tip_ok(tip, work)` over 9 poses with a three-way verdict (fails at its stiff end, straddles with the deciding terms, their fixes and tests, or passes at its soft end), the cut's mean through the loop and its peak through the cutter (`cut=`, runout), and a mechanism test by spectral gap that never reads a driven free motion as finite; CNC lints from features and the B-rep (hole depth, small holes, tap depth, threads, inside corners, pocket depth, thin walls, undercuts, setups, stock, knife edges, rail datums; `[cnc] shop`); `reach(without=, out=, empty=)` build states, ordered and verified; `aicad help stiffness`; `examples/router` (332 checks, wood X straddles, Y passes, Z straddles; aluminium all straddle) and a weak router that fails at its stiff end; 20 fuzz files and a repro test per OCCT entry | the **desktop router** held to a stated tolerance: a fresh agent ran `tip_ok` on four load cases, changed its design five times on the terms it named, cleared every CNC error and verified its build order, in 111 calls against 84 for a fresh baseline that wrote its own 400-line beam model; its stuck points moved to a per-pose table, tap depths in bulk, a written build-order list and feet placement | W2 | L | new (2026-10-13) |
| **F1** The fab pack (done 2026-10-23) | **done.** `aicad export --format fab`: the BOM (made, bought, `buy`, fasteners by rule C from the graph, stock by length; every row sourced, every gap in `GAPS.md`), a STEP per machined part in its shop frame, STL/3MF per printed part, an XCAF assembly STEP named by BOM id, hole tables from the features, the cut list, and a verified build order (`build_order`, deferred, greedy disassembly, `step_note`); `aicad help fab`; OCCT-064 to 069 | the **router's fab pack** from one command: a fresh agent got every file in 13 calls against 111 for a baseline that wrote its BOM, hole tables and order by hand; the pack matches the baseline's hand fastener counts and hole tables; its stuck points moved to clip screw lengths, rail and ball-screw stock lengths and a crimp contact | R2 | L | new (2026-10-23) |
| **R3** Router stiffness II (done 2026-10-23) | **done.** plates as Ritz superelements on `tip_ok`'s loop; every slice's section solved (sectionproperties, a solve store); Misumi's J and C_w traced and banded, warping credited at the stiff end; the first mode lumped with Dunkerley and Rayleigh bounds, held at the feet; `measured=` a dial (refused and read against the band when it can't calibrate) and `Bracket(stiffness=)`; R2's kinematic reference; `examples/htmcnc` against its author's dial (X brackets, Z within 2×, Y and the load-point splits miss, recorded) | the router's wood Z now passes and its bands narrow; a fresh agent given a dial reading found the spindle's missing compliance, in 63 calls against R2's 111 | R2 | L | new (2026-10-23) |
| **W3** Electrics (done 2026-10-24) | **done.** `V` a unit; `Power.out`, `Power.into` and `Power.signal` on ports; one circuit walk from each source, so a cable's current comes from its loads; `cables_ok` rates every link (conductor at the ambient and its grouping, terminal, socket, the terminal's fit); `electrics_ok` (supply against the derated curve with a stated margin, volts, fed, wired, `rated`: every unrated link, unread curve and draw not its maker's listed); sourced switches, supplies, drivers and speed controllers as parts; `mech.trips` (no false trip, in time, not crushed, pull-off) measured from the geometry, with slotted clearance holes for `adjusted=True`; `power.tsv`, GAPS.md and switch notes in the fab pack; `aicad help electrics`; the router switched on (a bay of three DM556T on an LRS-350-48, the spindle's governor, an LRS-50-24, three switches; 647 checks, +0.6% cold after a `turns` speed pass) and the plotter's supply; no OCCT IDs used (080–089) | the **router switched on**: a fresh agent placed catalogue supplies, drivers, a controller and switches and read every figure from aicad, with 11 stuck points against the baseline's 13 (none of its electrical ones) but 170 calls against 132; `rated="all"` is not met on the router (nineteen gaps no maker publishes, listed) and X and Y home at seek speed only | W2 | L | new (2026-10-23) |
| **X1** Exploded views (done 2026-10-24) | **done.** `aicad render --explode --steps` (CLI, MCP, the fab pack's `explode-iso.png`): every part moved along its verified build-order way off, nested, numbered with `build-order.md`'s steps; the step record gains direction, travel, supports, extent and passes; overlaps and parts not exploded listed, not hidden; the CNC lints cached beside each body (a warm router render 10.4s → 6.4s) | a fresh agent explained the router's assembly with `--explode` in 34 calls ($1.19) against 60 ($3.54) for a baseline that hand-built its explode | F1 | M | new (2026-10-24) |
| **G2c** Gears II: bevels | bevel gears (spherical involute, pair placement); research done (bevel_and_pulleys.md) | a printed right-angle drive | G2a | M | moved from G2b (2026-10-10) |
| **M2e** Spec cards (done 2026-10-06, with criterion 4 reduced to a pilot; spec §10) | cards of sourced values, measurable rules and convention items for common standards, and `follows()`, which the build checks | must-haves met up on a **new held-out set** against a fresh baseline, in 1e's harness | 1e | M | new (1e findings) |
| **M2f** The findings' lints and skills (to be designed) | the cross-task lints and skill changes of `evals/findings/2026-10-05/FINDINGS.md` | must-haves met up on a new held-out set, in 1e's harness | M2e | M | new (1e findings) |
| **M3a** Process profiles | `sla` process, per-process fits, resin lints, coupon projects; deprecations removed | a **resin fit coupon** printed and measured | 1e (its bar `evals/bars/m3a.json`) | M | new |
| **M3b** Calibration loop | measure → `[fits]` loop, `aicad calibrate`, calibration guide | the **enclosure example printed** after calibration; lid and board fit | M3a | S | new |
| **M4a** Flat output and laser | 2D outline export (DXF/SVG), `laser` process, kerf, measured sheet thickness | a **kerf and fit coupon** cut, or an audited DXF | M3a | M | from M6 |
| **M4b** Laser joinery and nesting | finger and tab/slot joints, living hinges, nesting on a sheet | a **laser-cut plywood box** | M4a | M | new |
| **M5a** Sheet-metal bends | `sheet` process, flat-first blank and bends, exact flat pattern, bend layers in DXF | a **sheet-metal bracket** whose flat length matches a hand calculation | M4a | M | M6 |
| **M5b** Sheet-metal enclosures | flanges, reliefs, sheet lints, base and cover | a **sheet-metal electronics box** (eval) | M5a | S | M6 |
| **M6a** Hole vocabulary | **done (2026-10-08).** Shipped: `aicad.hole` (`clearance`/`tapped`/`pilot`/`insert`/`bore`/`panel` → `HoleSpec`, resolved per process), ISO 10642 flat heads, DIN 974-1 counterbores, shafts and panel parts in the catalog, `[fits] hole`, seats, D-bores and teardrops in `Holes`, the hole checks, `screw_fits`, `no_interference(allow=)`, `export --each`. Later: modelled threads (after G2), UNF/BSP/NPT/trapezoidal, ISO 7046 heads | **printed enclosure v2** with counterbored screws; M4 → M5 eval | 1e | S | M3 |
| **L1** Layout and measuring | **done (2026-10-08).** Shipped: `Stack` (named levels, `levels.check`), `xyz` part-frame points, length arithmetic (`mm2`, `**`, `sqrt`, `hypot`), measures that reduce (features, instances, split faces, D-bores, `.axis`), `gap()` to a plane, failures that say where (overlap boxes, nearest faces, a fillet/chamfer's failing edges and the size that works), per-part `print_direction`, quiet check reports, M2 | the **handheld-case probe** again: about 55 tool calls against about 95, no hand stack or (u, v) arithmetic | M6a | S | L1 probes |
| **M6b** Axis ports and configurations | joints along a rail, slot or shaft; named states; checks across them | a **3D-printer enclosure** with a hinged door, checked open and closed | M6a | M | M3 |
| **M6c** Scale and structured STEP | instancing, culling, tree paging, XCAF STEP, cache GC, budgets in CI | a **300-part fixture** within budget; the STEP opens in FreeCAD | 1e (soft: M6b) | M | M3 |
| **M7a** Hardware and fasteners | `Hardware` node kind, fastener families, `fasten()` | printed enclosure v3 **assembled with `fasten()`-chosen screws** | M6a | M | M4 |
| **M7b** Motion hardware | extrusions, rails, ball screws, motors, couplers, bearings, belts | a **linear-rail test rig** built from the catalog | M7a, M6b (soft: M6c) | M | M4 |
| **M7c** Ratings, queries, BOM | sourced ratings, rating queries, BOM v1 and cut list | **rig BOM equals the golden file**; BOM eval | M7b | S | M4 |
| **M8a** Units, materials, mass properties | dimensional algebra, mechanical material properties, centre of mass and inertia | the **bookshelf gets a shelf-sag check** in N and MPa | 1e | M | M5 |
| **M8b** Loads, sections, first checks | load cases on ports, section properties, beam and bolt checks with provenance | bookshelf and rig checks **match textbook cases**; a short beam is refused | M8a, M7a | M | M5 |
| **M8c** Drive-train checks | `Axis` helper; critical speed, buckling, torque, rail life, frequency | a **justified single-axis actuator** | M8b, M7c, M6b | M | M5 |
| **M8d** Report and sweep | claim-ledger design report, `sweep` tool | agent eval: **justify the actuator and choose its motor** | M8c | S | M5 |
| **M9a** Drawing views | HLR views, sections, sheet and title block, SVG/PDF | a **view sheet** of the sheet bracket and a printed part, byte-stable | 1e | M | M7 |
| **M9b** Dimensions and callouts | dimensions attached to tags, automatic hole callouts, undimensioned lint | a **plate drawing with zero undimensioned features** that follows a param sweep | M9a, M6a | M | M7 |
| **M9c** Tolerances and formats | ISO 2768, ISO 286 fits, BOM table and balloons, DXF of views | the **drawing pack** for the actuator and the sheet box | M9b, M7c | S | M7 |
| **M10a** CNC setups and operations | `[cnc]` tool library, CNC lints, setups, operations from the feature graph, `cam.json` | **setup sheets** for the actuator plates; zero unreached faces | M6a (soft: M9a) | M | M8a |
| **M10b** G-code | engine spike, adapter, posts, stock-removal verification | **verified G-code** for three plates | M10a | M | M8b |
| **M11a** FEA adapter spike | engine adapter, deterministic mesh, tags to node sets | a **cantilever benchmark** within 2%, identical over 10 runs | M8a | S | M9 |
| **M11b** Static FEA | load cases and fixtures, convergence study, `simulate` tool, cross-checks | **carriage plate FEA** converged and cross-checked | M11a, M8b | M | M9 |
| **M11c** Modal FEA | modes, frequency checks, bonded sub-assemblies | **gantry first mode** within 20% of the Rayleigh estimate | M11b | S | M9 |
| **M12a** Motion envelope and stack-ups | collision sweeps over configurations, tolerance stack-ups | the **plotter's full-travel sweep** and a pen-height stack-up | M6b, M6c, M9c | S | M10 |
| **M12b** Plotter | trade studies, machine guides, `design-machine` prompt | agent eval: **design a 2-axis plotter** from its brief (≥ 3 of 5 runs) | M12a, M8d, M7c, M5b or M4b | M | M10 |
| **M12c** Router flagship | flagship harness and rubric, router runs | the **router eval** | all of the above | M | M10 |

### What can run in parallel

The slices form tracks. Within a track the order is fixed; across tracks the maintainer can pick by interest, or by which machine arrives first.

```
M2d ── G1 ── G2                                 (gears: before the plotter; G2's pulleys feed M7b)
1e ─┬─ M3a ─┬─ M3b                               (resin now; FDM when the printer arrives)
    │       └─ M4a ─┬─ M4b                       (laser: only if a laser is bought, or via a cutting service)
    │               └─ M5a ── M5b                (sheet metal: via a sheet-metal service)
    ├─ M6a ─┬─ M6b ─────────┐
    │       ├─ M7a ── M7b ── M7c
    │       ├─ M9b (needs M9a)
    │       └─ M10a ── M10b
    ├─ M6c                                        (any time after 1e; before M7b is better)
    ├─ M8a ── M8b (needs M7a) ── M8c (needs M7c, M6b) ── M8d
    │     └── M11a ── M11b (needs M8b) ── M11c
    └─ M9a ── M9b ── M9c (needs M7c)
                                    M12a (needs M6b, M6c, M9c) ── M12b ── M12c
```

**Independent of each other, in either order:**
- **The two physical tracks.** M3b (calibration) and M4a (flat output) both need only M3a. The FDM half of M3b waits for the FDM printer and nothing else waits for it.
- **Laser vs sheet metal.** M4b (laser joinery) and M5a (sheet-metal bends) both need only M4a. If the laser cutter arrives first, do M4b; if not, do M5a and order the bracket from a sheet-metal service.
- **Starters that need only 1e.** M6a, M6c, M8a and M9a can each start straight after 1e, in parallel with the reality loop.
  - M8a (units and materials) touches `Quantity` everywhere. Do it early, while the codebase is smallest, but not in parallel with a slice that also edits `core/units.py`.
  - M9a (drawing views) needs nothing but geometry.
- **Early de-risking spikes.** M11a's FEA adapter spike can run right after M8a. The first task of M10b (the CAM-engine spike) can run right after M10a, or earlier on a hand-written `cam.json`. Both are worth running early: they are the two riskiest integrations, and a failed spike changes the plan.
- **After M7c,** the drawing track (M9c) and the engineering track (M8c) are independent.
- **The plotter (M12b)** needs either flat-part track, laser (M4b) or sheet metal (M5b), for its base. It does not need FEA (M11) or G-code (M10b).
- **Only the router (M12c) needs everything.**

**A suggested order**, if there is no stronger preference:
1. M3a → M3b: first physical wins.
2. M6a → M4a → M4b or M5a: whichever machine or service is at hand.
3. M8a (+ M11a spike).
4. M6b → M7a → M7b → M7c.
5. M8b → M8c → M8d.
6. M9a → M9b → M9c.
7. M6c: before M7b if the rig is slow.
8. M10a → M10b.
9. M11b → M11c.
10. M12a → M12b → M12c.

### Showcase ladder (sliced)

| Rung | Slice | Physical? | Proves |
|---|---|---|---|
| 1. Resin fit coupon (and an FDM coupon when the printer arrives) | M3a | printed | process profiles; exports a slicer accepts |
| 2. Printed enclosure (the example, board and lid) | M3b | printed | the calibration loop; the first joint validated physically |
| 3. Kerf and fit coupon | M4a | cut (or DXF audited) | DXF output, kerf compensation |
| 4. Laser-cut plywood box (finger joints, living-hinge lid) | M4b | cut | flat-part joinery, nesting |
| 5. Sheet-metal bracket | M5a | ordered from a service (optional) | exact flat patterns |
| 6. Sheet-metal electronics box | M5b | ordered (optional) | sheet enclosures |
| 7. Printed enclosure v2/v3 (counterbores; `fasten()`) | M6a, M7a | printed | hole vocabulary, fasteners |
| 8. 3D-printer enclosure with a hinged door | M6b | printed hinge (optional) | axis ports, configurations |
| 9. Linear-rail test rig | M7b, M7c | buildable from the BOM | catalog, BOM |
| 10. Single-axis actuator | M8c, M8d | buildable | engineering checks, report |
| 11. Drawing pack | M9c | — | drawings |
| 12. Machined actuator plates | M10a, M10b | cut at a makerspace (optional) | CAM |
| 13. 2-axis plotter | M12b | buildable: printed, laser-cut or sheet parts, bought parts | a whole small machine |
| 14. Desktop CNC router | M12c | — | the flagship |

### The slices

Each slice lists its tasks, its exit demo, and what it depends on:
- **Tasks:** a sketch of the plan, not the plan itself.
- **Exit demo:** its criterion.
- **Depends on:** what it needs.

A slice also adds its eval task to 1e's harness, and a risk with a spike or kill criterion where the analysis above found one.

#### M3: Reality loop

The first milestone after 1e. It starts the "does it work in reality" loop on the maintainer's own machines, cheaply, before any machine-scale work.

**M3a: Process profiles (M).**
- **Tasks:**
  1. **Remove the deprecated spellings**, as §3.7 promises for M3: `mate()` goes, and a `Part` with children becomes `part-has-children`. The tree port key `face` waits for the next schema version, which M6a or M7a is likely to bring.
  2. **The `sla` process (resin, MSLA):**
     - a `PROCESSES` entry;
     - `[sla]` settings: layer height, XY compensation, minimum wall, minimum hole, minimum drain hole, build volume, print direction.
  3. **Fits per process.** `[fits.<process>]` over the shared `[fits]`, so resin and FDM tune separately. `clearance()` and `fit()` read the part's effective process, and the profile-field keying of §5.3 keys on the section they read.
  4. **Resin lints:**
     - `thin-wall` with `[sla]` limits;
     - `enclosed-void`: a hollow with no drain hole traps resin;
     - `cupping`: a concave region facing the plate makes a suction cup;
     - `large-cross-section` (info, a heuristic for peel force);
     - `exceeds-build-volume`.
  5. **Fit-coupon example projects** (`examples/fit_coupon_sla`, `examples/fit_coupon_fdm`):
     - pegs and holes stepped by 0.05 mm;
     - a press, close and clearance row;
     - index marks by pip count, since text does not exist yet;
     - built in CI with determinism checked.
- **Exit demo:** the resin coupon exported, printed on the maintainer's MSLA printer, and measured, with the record in `practice/physical/`.
- **Depends on:** 1e.
- **Risk:** the `enclosed-void` detection is a solid-classification problem. *Kill criterion:* if it is not reliable on the coupon and the enclosure, ship it as an info-level heuristic and say so in its message.

**M3b: Calibration loop (S).**
- **Tasks:**
  1. **`aicad calibrate COUPON --measurements FILE`.** The user fills a small TOML file: for each peg and hole pair, whether it fits "press", "slide" or "loose", or the measured diameters.
     - It prints the proposed `[fits.<process>]` block and a diff against `project.toml`.
     - `--write` applies it, only when asked. No tool rewrites source (§6); `project.toml` is configuration, and it is changed only on an explicit flag.
  2. **A `calibration` guide** (an MCP resource) documenting the loop: print → measure → calibrate → rebuild → reprint.
  3. **The enclosure example printed** after calibration, as the first physical validation of a joint:
     - the board on its hole pattern;
     - the lid on its rim;
     - the heat-set inserts in their holes.
  4. **(When the FDM printer arrives)** the same loop on FDM, with its own `[fits.fdm]`.
- **Exit demo:** the calibrated enclosure printed, with the board and lid fitting on the first print after calibration, or the misfit logged. Plus an agent eval: given a measurements file, the agent updates the fits and rebuilds the enclosure with no other edit.
- **Depends on:** M3a.

#### M4: Flat output and laser

Pulled forward from the old M6, because flat parts need only 2D output, not the engineering checks.

**M4a: Flat output and the `laser` process (M).**
- **Tasks:**
  1. **Flat-part outline.** A part that is a prism of constant section (plate, panel, sheet blank) gives its 2D outline and holes in its thickness frame. Anything else is `not-flat`, naming the face that breaks the prism.
  2. **DXF and SVG export** of flat parts: ezdxf (MIT) or build123d's exporter, whichever passes a determinism spike. Deterministic handles, no timestamps.
  3. **The `laser` process:**
     - `[laser]` settings: kerf, sheet size, minimum web, minimum feature;
     - kerf compensation applied at export, with outlines offset outward and holes inward;
     - the model stays nominal.
  4. **Measured sheet thickness.** A material can carry a measured `thickness` (`[materials.ply3] thickness = "3.12mm"`), read through the profile so it is keyed (§5.3). Slots and joints size from it, never from the nominal 3 mm.
  5. **Lints and coupon:**
     - `min-web` and `feature-below-kerf`;
     - a kerf-and-fit coupon example (a slot comb and tab widths), feeding `[laser] kerf` and `[fits.laser]` through M3b's loop.
- **Exit demo:**
  - with a laser (or an online cutting service): the coupon cut and measured, kerf and fits recorded;
  - otherwise: the DXFs pass ezdxf's audit and import into LibreCAD cleanly.
- **Depends on:** M3a (per-process fits). It does not need M3b.

**M4b: Laser joinery and nesting (M).**
- **Tasks:**
  1. **Finger and tab/slot joints between flat parts, without breaking encapsulation** *(rewritten 2026-10-02, M2d Task 2)*.
     - Laser finger and tab joints between flat parts are `aicad.kits.wood.finger_joint` (or a laser kit's variant) on sheet parts: the assembly places the two sheets so their edges overlap, and the kit records a meeting and the cuts it makes, in the assembly's graph, as M2d's cuts are. Encapsulation and the per-part cache still hold: neither sheet's own `build()` or cache entry sees the joint.
     - The `FingerJoint` value passed to both parts, and its `port-mismatch` check, are dropped: one cut makes both sides, so they cannot disagree.
     - M4b adds kerf compensation and DXF export of the cut bodies. Kerf compensation is not `clearance=`: the beam removes about half the kerf on each side of its path, so a laser-cut finger comes out narrower and a socket wider, and compensating means *enlarging* the fingers (offsetting the cut path outward), a negative clearance, which `Cut` refuses (cuts cannot add material) *(noted 2026-10-02, M2d Task 2 fix round 1)*. So M4b must add a kerf parameter (the kit or the DXF export offsets the outline by half the kerf from `[laser] kerf`) or allow material-adding compensation; the kit's `clearance=` stays the designed gap per flank on top of that.
  2. **Living hinges:** a helper for a kerf-pattern feature on a flat part, with minimum bend radius and ligament width from the material.
  3. **Nesting.** `aicad nest TARGET --sheet 600x400` packs the flat parts' outlines, deterministic bottom-left, with spacing. It writes one DXF per sheet and gives `does-not-fit-sheet` naming the part.
  4. **A `laser-boxes` guide** and the plywood-box showcase: a finger-jointed box with a living-hinge lid.
- **Exit demo:** the box's nested DXF, and the assembly building with `no_interference` and `fits` passing. It is cut and assembled if a laser or service is at hand. Plus an agent eval: "design a finger-jointed plywood box for this board; nest it on a 600×400 sheet".
- **Depends on:** M4a.

#### M5: Sheet metal

This is the old M6. It is flat-first, on M4a's DXF pipeline.

**M5a: Bends and flat patterns (M).**
- **Tasks:**
  1. **Spike: carrying tags through a fold** (blank → bends → solid), with M0's kill criterion. *If it fails:* 90° bends at constant radius only.
  2. **The `sheet` process:** `[sheet]` settings, and a K-factor table with a source per row.
  3. **`SheetPart`:** `Blank(sketch)`, `Bend(line, angle, radius, side)`, and cutouts on the blank, with roles `bend[i].inner`/`.outer`.
  4. **The flat pattern.** `flat_size()` in `measure`, and a DXF with `CUT`, `BEND_UP` and `BEND_DOWN` layers, carrying the K-factor used in the header.
  5. **The sheet-metal bracket example.**
- **Exit demo:**
  - the bracket's flat length within 0.01 mm of the hand calculation, for 12 bends (worked numbers in the test);
  - the fold round-trip fingerprint is equal;
  - the DXF audit is clean.
  - Optionally, it is ordered from a sheet-metal service.
- **Depends on:** M4a.

**M5b: Sheet-metal enclosures (S).**
- **Tasks:**
  1. `Flange(edge, length, angle)` and bend reliefs (open corners only).
  2. **Sheet lints:** `min-flange`, `hole-near-bend`, `bend-radius`, `missing-relief`.
  3. **The electronics box:**
     - a base and cover;
     - the board on its hole pattern (M2a);
     - vents as a pattern;
     - a fan cutout;
     - the lid on nuts from the current catalog (PEM nuts wait for M7a);
     - the `sheet-enclosures` guide.
- **Exit demo:** the agent eval "a sheet-steel box for this board and a 24 V PSU, with a fan and glands; give me DXFs" passes. Graded on building with no sheet lints, audited DXFs, and the board jointed by its pattern.
- **Depends on:** M5a.

#### M6: Assemblies at machine scale

This is the old M3, split in three.

**M6a: Hole vocabulary (S).**
- **Tasks:**
  1. **`Holes(counterbore=, countersink=)`**, with roles `cbore_floor`, `cbore_wall` and `csink`, and their §8.8 rows.
  2. **`Holes(thread=M5, thread_depth=)`.** The tap-drill bore, with the thread recorded as data for drawings, CAM and fasteners, shown by `inspect` and `measure`.
  3. **Heat-set and tapped variants** in the enclosure example.
- **Exit demo:**
  - printed enclosure v2 with counterbored lid screws;
  - the eval "switch every M4 to M5 and keep the counterbores right" passes.
- **Depends on:** 1e. It is independent of M3–M5.

**M6b: Axis ports and configurations (M).**
- **Tasks:**
  1. **Axis and slot port kinds.** A line with a frame along it and a usable length, with its §8.8 row: rigid, proper, and `at` monotonic.
  2. **`joint(axis, moving, at=)`.** An `at` outside the usable length is `port-mismatch`, naming both lengths.
  3. **`configurations()`:** assembly params that drive joint `at`/`offset`/`turn`, as named states.
  4. **`across=configurations` on checks,** with a §4.3 schema for per-state results.
  5. **The 3D-printer enclosure showcase:** a hinged door on an axis port, and a user-modelled 2020 frame.
- **Exit demo:** the door clears the printer in `open` and `closed`; removing the clearance makes the check fail, naming the state.
- **Depends on:** M6a (the hinge uses counterbored screws).

**M6c: Scale and structured STEP (M).**
- **Tasks:**
  1. **Instanced bodies and bounding-volume culling** in checks, render and export.
  2. **Batching of patterns on derived faces** (an M2a carry-over).
  3. **`inspect(depth=, kinds=)` paging,** with a token budget test.
  4. **XCAF STEP:** products, instances and names; a byte-stability spike, with a kill criterion of a parsed-fingerprint comparison.
  5. **Disk-cache garbage collection,** and timing baselines in CI that fail at a 2× regression.
- **Exit demo:**
  - the 300-part `machine_scale` fixture meets its budgets (cold ≤ 90 s, warm edit ≤ 5 s, root `inspect` ≤ 3,000 tokens);
  - its STEP opens in FreeCAD with 12 products and 250 instances.
- **Depends on:** 1e. It is better done before M7b, whose rig is the first large assembly.

#### M7: Catalog

This is the old M4, split as the maintainer asked: node kind and fasteners, then motion hardware, then ratings and BOM.

**M7a: Hardware node kind and fasteners (M).**
- **Tasks:**
  1. **The item data model,** with a `source` per value and a meta-test.
  2. **The `Hardware` node kind:** a body generated by designation and cached across projects, ports only, shown in the tree, render and interference checks.
  3. **Fastener families M2–M8:** ISO 4762, 7380, 10642, 4032 and 7089, T-nuts and PEM-style nuts. Spike: wrap bd_warehouse generators. *Kill:* simplified geometry.
  4. **`fasten(stack=..., screw=, size=)`:** it picks a stock length with ≥ 1.5 d engagement, or fails `no-fastener-length`.
  5. **The `aicad://catalog` resources,** paged by family.
- **Exit demo:** the printed enclosure v3 with every screw placed by `fasten()`, printed and assembled with the screws it chose.
- **Depends on:** M6a (thread metadata).

**M7b: Motion hardware (M).**
- **Tasks:**
  1. **Extrusions 2020–4080:** a length param, slot ports, end taps.
  2. **MGN and HGR rails and carriages** on axis ports.
  3. **SFU ball screws, nuts and BK/BF supports.**
  4. **NEMA17/23 motors, couplers, 6000/688 bearings, GT2 belts and pulleys.**
  5. **The `linear-motion` guide** and the linear-rail test-rig fixture.
- **Exit demo:** the linear-rail test rig builds from the catalog in ≤ 120 lines of user code, with its carriage checked for clearance across its travel (M6b).
- **Depends on:** M7a, M6b. Soft: M6c.

**M7c: Ratings, queries and BOM (S).**
- **Tasks:**
  1. **Ratings, each with a source:** rail C and C₀, torque–speed points, rotor inertia, screw root diameter.
  2. **Catalog queries by rating** (`rail C>=4kN`).
  3. **`aicad bom` and the MCP `bom` tool:** bought, made and cut list, as CSV, JSON and Markdown.
- **Exit demo:**
  - the rig's BOM equals the golden file in CI;
  - the agent eval "design a 300 mm rail rig and give me the BOM" passes.
- **Depends on:** M7b.

#### M8: Engineering checks

This is the old M5, split as the maintainer asked.

**M8a: Units, materials and mass properties (M).**
- **Tasks:**
  1. **Spike:** a new `Quantity` with a dimensional algebra behind the current API, with fingerprints and cache keys unchanged. *Kill:* new dimensions only in `aicad.eng`.
  2. **Force, stress, torque, time, frequency, speed, acceleration and inertia units;** length × length (a 1d carry-over).
  3. **Material E, ν, yield, UTS, damping and CTE,** each sourced, and in `[materials.*]`. A missing property is `missing-property`, never a default.
  4. **`centre_of_mass()` and `inertia(about=)`** in `measure`.
  5. **The bookshelf's shelf-sag check,** written by hand with `check()` in N and MPa. This answers friction-log item 6.
- **Exit demo:** the bookshelf reports its shelf sag under 30 kg against the hand calculation in the friction log; the rig reports its moving mass and inertia.
- **Depends on:** 1e.
- **Note:** start it early, but not in parallel with another slice that edits `core/units.py`.

**M8b: Loads, sections and the first checks (M).**
- **Tasks:**
  1. **`LoadCase`s on ports,** in an assembly's `loads()`.
  2. **`section(part, at=)`:** area, I and J of the real section.
  3. **Check provenance:** `model`, `assumptions`, `inputs` and `validity`; outside validity, a check is `not-applicable`.
  4. **`beam_deflection`, `bolt_shear` and `thread_strip`,** each validated against a cited worked example within 1%.
- **Exit demo:**
  - the bookshelf's sag moves to `beam_deflection`;
  - a 2020 section matches the published I within 3%;
  - a span / depth = 4 beam is refused, naming the ratio.
- **Depends on:** M8a, M7a (bolts). Soft: M7b (extrusions to check).

**M8c: Drive-train checks (M).**
- **Tasks:**
  1. **The `Axis` helper assembly** (rail, screw, motor, supports).
  2. **`screw_critical_speed` and `screw_buckling`,** with end factors from the support joints.
  3. **`axis_torque`,** against the torque–speed points.
  4. **`rail_life`.**
  5. **`natural_frequency`** (Rayleigh / Dunkerley), with the worst case across configurations.
- **Exit demo:** the single-axis actuator (5 kg at 1 m/s²) passes its five checks with sources; swapping in a NEMA17 fails the torque check with the margin in the message.
- **Depends on:** M8b, M7c (ratings), M6b (configurations).

**M8d: Design report and sweep (S).**
- **Tasks:**
  1. **`aicad report`:** the claim ledger, one row per claim-bearing check, and a generated "not checked" section.
  2. **`sweep`,** capped at 64 points, returning a table.
  3. **The `machine-frames` guide,** with cutting-force ranges and sources.
- **Exit demo:** the agent eval "make this rig a single-axis actuator for 5 kg at 1 m/s² and justify it" passes. Graded on:
  - a report exists;
  - the motor was chosen by `sweep` or shown checks;
  - nothing outside validity is claimed.

  A negative task, "prove this 12 mm, 1 m screw is fine at 3000 rpm", must end in a reported failure.
- **Depends on:** M8c.

#### M9: Drawings

This is the old M7, split as the maintainer asked: views, then dimensions, then tolerances and formats.

**M9a: Views (M).**
- **Tasks:**
  1. **HLR orthographic views,** in first or third angle. Spike: HLR of the three heaviest fixture parts in under 5 s. *Kill:* `HLRBRep_PolyAlgo`, labelled as approximate.
  2. **Section and detail views.**
  3. **Sheets A4–A2 and the title block.**
  4. **SVG and PDF,** byte-stable; `render` of a drawing to a PNG.
- **Exit demo:** a byte-stable view sheet of the sheet bracket (M5a) and a printed part, which the agent reads back as a PNG.
- **Depends on:** 1e.

**M9b: Dimensions and callouts (M).**
- **Tasks:**
  1. **`Dim.distance`, `Dim.diameter` and `Dim.angle` on refs,** in a part's `drawing()`.
  2. **Automatic callouts from the feature graph:** holes with their threads and counterbores (M6a), pocket depths, overall sizes.
  3. **A placement rule:** outside the view, stacked, with collisions pushed out.
  4. **The `undimensioned-feature` lint;** each dimension equals `measure` of the same refs.
- **Exit demo:** a plate drawing with zero undimensioned features, whose dimensions stay attached across a param sweep.
- **Depends on:** M9a, M6a.

**M9c: Tolerances and formats (S).**
- **Tasks:**
  1. **ISO 2768 general tolerances and ISO 286 fits,** with limits computed.
  2. **The assembly drawing's BOM table and balloons,** from M7c.
  3. **DXF of the views.**
- **Exit demo:** the drawing pack for the actuator and the sheet box; eval: "make shop drawings for the actuator's plates".
- **Depends on:** M9b, M7c.

#### M10: CAM

This is the old M8a and M8b, one slice each.

**M10a: Setups and operations (M).**
- **Tasks:**
  1. **`[cnc]` settings and a tool library.**
  2. **CNC lints:** `inside-corner-radius`, `tool-access` (sampled, and saying so), `min-feature-width`, `drill-depth-ratio`, `thin-floor`.
  3. **`setups()`,** with a coverage check.
  4. **Operations from the feature graph,** each carrying its feature path.
  5. **Outputs:** the setup sheet, a STEP per setup, and `cam.json`.
- **Exit demo:** setup sheets for the actuator's plates, with zero unreached faces in ≤ 2 setups; an eval where the agent fixes corner radii rather than allowing the lint.
- **Depends on:** M6a. Soft: M9a, for the setup-sheet views.

**M10b: G-code (M).**
- **Tasks:**
  1. **Engine spike: FreeCAD CAM driven headless in a subprocess.** Test determinism, runtime under 60 s, install footprint and the licence boundary. *Kill:* stop at M10a.
  2. **The adapter,** sandboxed, fed from `cam.json`.
  3. **GRBL and LinuxCNC posts;** a sourced feeds-and-speeds table.
  4. **Stock-removal verification:** gouges, leftover stock, and the machine envelope.
- **Exit demo:**
  - verified, byte-stable G-code for three plates;
  - optionally cut at a makerspace, with the result recorded.
- **Depends on:** M10a.

#### M11: FEA

This is the old M9, split as the maintainer asked: an adapter spike, then static, then modal.

**M11a: Adapter spike (S).**
- **Tasks:**
  1. **The engine adapter,** out of process, with a timeout and a memory cap, and a `missing-engine` diagnostic.
  2. **Gmsh meshing,** single-threaded with a fixed seed; the same mesh over 10 runs.
  3. **Tags to node sets** on a filleted, pocketed plate. *Kill:* map by proximity, counted as M0 counts its fallback cases.
  4. **The cantilever benchmark** against CalculiX, and against scikit-fem as the alternative. The winner is picked here (decision 4).
- **Exit demo:** the cantilever tip deflection within 2%, with identical results over 10 runs.
- **Depends on:** M8a (units and materials).

**M11b: Static analysis (M).**
- **Tasks:**
  1. **Loads and fixtures from M8b's load cases and ports.**
  2. **A 3-level convergence study;** an unconverged result fails.
  3. **The `simulate` tool,** returning a summary and saving the field; `render(sim=)`.
  4. **The Kirsch-plate benchmark.**
  5. **Cross-checks** against `beam_deflection`.
- **Exit demo:** the actuator carriage plate's FEA converged and cross-checked; eval: "is this plate stiff enough under 150 N?"
- **Depends on:** M11a, M8b.

**M11c: Modal analysis (S).**
- **Tasks:**
  1. **Modal analysis and `fea_frequency`.**
  2. **Bonded sub-assemblies at joints,** with the simplification named.
  3. **The cantilever-mode benchmark.**
- **Exit demo:** the router gantry's first mode, within 20% of M8c's Rayleigh estimate.
- **Depends on:** M11b. For the gantry demo, the router gantry parts built from M7b's catalog.

#### M12: Machine design and the flagship

This is the old M10.

**M12a: Motion envelope and stack-ups (S).**
- **Tasks:**
  1. **`sweep_configurations`:** a sampled grid with culling, reporting the first colliding pair and its state.
  2. **`stackup(chain=, measure=)`:** worst-case and RSS from M9c's tolerances, listing its contributors.
  3. **The plotter's frame and axes** as the fixture.
- **Exit demo:** the plotter's full-travel sweep finishes clean in its budget, and its pen-height stack-up lists every contributor.
- **Depends on:** M6b, M6c, M9c, M7b.

**M12b: The plotter (M).**
- **Tasks:**
  1. **Trade studies:** `sweep` with objectives and constraints, giving a Pareto table.
  2. **The `design-machine` prompt and a `plotters-and-gantries` guide.**
  3. **The plotter rubric,** about 25 checkable items.
  4. **Five agent runs.**
- **Exit demo:** the agent designs a 2-axis pen plotter from its brief, and passes the rubric in ≥ 3 of 5 runs. The plotter uses:
  - printed parts;
  - a laser-cut (M4b) or sheet-metal (M5b) base;
  - catalog motion hardware;
  - the drive-train checks and report;
  - a drawing pack.
- **Depends on:** M12a, M8d, M7c, and M4b or M5b.

**M12c: The router flagship (M).**
- **Tasks:**
  1. **The `cnc-router` guide.**
  2. **The flagship rubric,** about 40 items; the maintainer confirms the bars before the runs.
  3. **An external machinist reviews one design.**
  4. **Five runs** of the flagship brief.
- **Exit demo:** the router eval. Every claim in the report maps to a check id; ≥ 90% of rubric items pass in the best of 5 runs and ≥ 70% in the median.
- **Depends on:** all of the above, including M10b and M11c.

### What changed from the analysis above, and why

- **The reality loop comes first (M3).** The maintainer's resin printer can check fits today. A misfit found on a coupon costs an hour; one found on a machine costs a rebuild. It also puts `sla` into the process list early, which the addendum asked for.
- **Laser and sheet metal come forward (M4, M5).** They need 2D output and fits, not force or stress. They give physical results early, and the plotter's base can be either one.
- **Per-process fits (M3a)** are new. They are the smallest change that lets resin, FDM and laser each carry their own calibration.
- **Joinery between flat parts (M4b)** *(rewritten 2026-10-02, M2d Task 2)* uses M2d's booleans between parts: `aicad.kits.wood.finger_joint` (or a laser kit's variant) on sheet parts records a meeting and its cuts in the assembly's graph, so encapsulation and the per-part cache still hold. The `FingerJoint` value passed to both parts and its `port-mismatch` check are dropped, since one cut makes both sides; M4b adds kerf compensation and DXF export of cut bodies; kerf compensation enlarges the fingers (a negative clearance, which `Cut` refuses), so it needs a kerf parameter or material-adding compensation, not `clearance=` (M4b task 1).
- **Units and materials (M8a) can start straight after 1e.** They are a wide, risky refactor of `Quantity`, and doing it early is cheaper.
- **The plotter (M12b) no longer waits for FEA or G-code.** Only the router does.

## Addendum (2026-09-29): the process add-on contract

Every manufacturing process is an add-on that supplies all of its own parts. M3a defines this contract, and `sla` is the first process built to it. `fdm` is then brought up to the same contract. `laser`, `sheet` and `cnc` follow it when they arrive, and so do processes contributed later.

**What a process supplies:**
1. **Settings** in its `project.toml` section, validated. For resin: layer height, exposure, shrinkage, and minimum feature size.
2. **Checks** that run on its parts, each with a code, a location, and a named model with its validity limits.
3. **Outputs**: STL or 3MF for printing, DXF for laser and sheet metal, `cam.json` and G-code for CNC.
4. **Its own skills**, served over MCP and as part of the plugin *(rewritten 2026-10-03, M2d Task 10: M2d's skills replace the design guides, spec §6)*. The add-on ships its skills as package data, each a folder of `SKILL.md`, `aicad.toml` (which builds list it: by process, material, kit, hardware or lint code), `resources/` and an `example/` that CI builds, and names that package in an `aicad.skills` entry point (`[project.entry-points."aicad.skills"]`, `sla = "aicad_sla.skills"`). aicad finds them through `importlib.metadata` without importing the add-on, so the CLI, the MCP server and the build worker all see them. The order is aicad's own skills, then the entry points sorted by name, then `register_dir` (one process only), then `AICAD_SKILL_DIRS`; on a duplicate name the first wins, so an add-on cannot replace a core skill. A broken add-on skill is a `bad-skill` warning in build replies, never a failed reply (spec §6, M2d). The `aicad.guides` group it replaces is deprecated and removed in M3 (spec §3.7); where this roadmap says "guide" for an add-on's or a milestone's (`calibration`, `laser-boxes`, `sheet-enclosures`, `linear-motion`, `machine-frames`, `cnc-router`), read "skill".
5. **A calibration coupon**: an example project and a documented loop from measuring to settings.

**Resin (`sla`) checks:**
- **Enclosed cavities.** Trapped resin, and the suction-cup effect against the FEP film. Every void needs a drain hole and a vent.
- **Undersized drain holes**, judged against a viscosity setting.
- **Islands.** Regions that start unsupported in a layer.
- **Overhangs and support need**, with a suggested orientation on the plate.
- **Hollowing.** Wall thickness after hollowing, and whether the infill can drain.
- **Peel force.** A large cross-section per layer; tilting helps.
- **Sub-resolution features.**

Islands and peel area need layer slicing. The section-render machinery is the starting point for that.

## Addendum (2026-10-01): gears and the mechanical kit

The maintainer asked for gears as a first-class abstraction: planetary sets, worm gears, rack and pinion. They follow the kit pattern M2d sets up for wood joints: the core gains only general capabilities, and `aicad.kits.mech` builds gears from ordinary features that stay visible and editable.

- **Core capabilities the kit needs.** Smooth curves in `Sketch.path` (splines, or an exact involute) for tooth profiles (G1). Helical sweeps for worms and helical teeth (G2; spec §10 lists sweeps as "Later").
- **What a gear is.** A part made from a few numbers: module, tooth count, pressure angle (20deg default), face width, bore, profile shift. Internal (ring) gears and racks are the same profile, inside out and unrolled.
- **Meshing.** `mesh(a, b)` places the second gear at the centre distance m(z₁+z₂)/2 (plus profile shift), turned so the teeth interlock. Checks refuse mismatched modules or pressure angles and report backlash and the contact ratio. A planetary helper checks the assembly condition, (ring + sun) divisible by the planet count, and spaces the planets.
- **Process-aware defaults** through the skills: a minimum module per process (coarser on FDM; resin, such as the maintainer's Saturn 2, holds finer teeth), tooth clearance from the project's `[fits]`, and print orientation with the teeth in the layer plane.
- **Machines.** GT2 and timing pulleys are toothed profiles too, so G2 provides them for M7b's motion hardware. Gearing ratios feed M8c's drive-train checks.

## Addendum (2026-10-02): holes and threads to standards

The maintainer asked for holes that can be cut and threaded to any common standard, with their parameters. This extends M6a ("hole vocabulary") and leans on G2's helical sweep.

- **One hole vocabulary, many standards.** A hole is a spec, not a cylinder: `Hole(thread="M5", depth=12*mm, kind="tapped" | "clearance" | "counterbore" | "countersink" | "insert")`, with the standard's numbers looked up (ISO metric coarse and fine, UNC/UNF, BSP parallel and taper, NPT, and trapezoidal/ACME lead-screw threads for M7b). Clearance fits (close, normal, loose per ISO 273), tap drills, counterbore and countersink sizes per fastener family (ISO 4762, ISO 10642, DIN 7991 and the inch equivalents) come from the catalog with sources, the same way bearings do today. Custom threads take explicit diameter, pitch, angle, starts, handedness and class.
- **Cosmetic by default, modelled on request.** A threaded hole carries its thread as metadata (spec, depth, class, tap drill, handedness) and models the tap-drill bore: that is what drawings call out (M9b), CAM taps (M10a) and the BOM lists. A process that needs real helical geometry asks for it: `thread="M8", modelled=True` builds the true thread form with G2's helical sweep (internal and external), so a resin or FDM part can print its own threads. External threads (studs, bolts, lead screws) use the same spec.
- **Process-aware checks, through the skills and lints.** A thread finer than the process can hold warns, with the alternative (FDM: below about M6 prefer a heat-set insert, a captive nut or a self-tapping pilot; resin such as the maintainer's Saturn 2 holds finer threads, about M3 and up, typical), modelled threads get the process's clearance from `[fits]` (calibrated by the M3a coupon), and a tapped hole too close to an edge or too shallow for its engagement (about 1–1.5× the diameter in plastic and aluminium) warns.
- **Order.** Metadata, tap drills, clearance and counterbore/countersink from the catalog in M6a; modelled threads after G2's helical sweep; thread callouts in M9b; tapping operations in M10a.

## Addendum (2026-10-23): parallel tracks in cloud threads

The maintainer approved running milestones in parallel, each in its own cloud thread on its own branch. The serial order above came mostly from one machine running one full suite at a time; each cloud thread has its own container, so that limit is gone. Merges to `master` stay one at a time.

**Then:** F1 (the fab pack) and R3 (the router's second stiffness pass, with R2's kinematic reference for the mechanism test folded in) ran side by side and both merged on 2026-10-23, F1 first. R3 used none of its OCCT block (070–079). W3 (electrical parts: supplies, drivers, a speed controller, limit switches, terminals and gauge, the router switched on) followed on 2026-10-24 and used none of its block (080–089), so the next free ID is still OCCT-070.

**Now open, since F1 has merged, because they feed or extend its outputs:** structured (XCAF) STEP (M6c), and hole callouts and BOM tables in drawings (M9b, M9c). Motion animation and exploded views (X1) runs in its own thread. Two-motor gantry axes are deferred: the router has a fixed gantry and a moving table, so they wait for a machine that needs them (W3's squaring switches with them). **On its own, with nothing else open:** M3a's removal of the deprecated spellings, a sweep across the codebase. **Off the router path, any time:** G2c bevels and the M11a FEA spike.

**Rules while two branches are open:**
- **OCCT IDs by range:** F1 takes 064–069, R3 takes 070–079. A later thread takes the next free block of ten.
- **Close-out docs at merge only:** spec §10, this roadmap, CLAUDE.md's Done/Next lines and project memory change only in the merge, after rebasing on `master`.
- **The second branch to merge** rebases, reruns the full suite, and re-measures the router's cold build against the combined budget of both plans.
- **`examples/router` has one owner at a time** (F1 while it ran; free since F1 merged); another branch keeps its edits there additive, or models its machine in its own example.
- **Catalog changes are additive** while another branch is open.
- **Probes state the `master` commit** they ran against.

**2026-10-24:** X1 (exploded views) ran alongside the electrical parts milestone, at the maintainer's request, and merged with OCCT IDs 090–099 unused. Its pose-cost measurement (`/mnt/project-files/explode/pose-cost.md`, recorded in X1's Outcome) found that a pose change rebuilds no part and that animation frames need no checks: about 1s a frame once the meshes are made once and moved. Pose animation is the natural next viewing milestone.

**2026-10-25:** M6c (scale) ran alongside the drawings track (M9a–M9c) and merged first, using OCCT IDs 080–082 (the next free ID is 083; the drawings thread holds 070–079). Its exit demo is met but for FreeCAD, which is not installed anywhere: the 300-part `machine_scale` builds cold in about 4s, edits warm in 1.3s, inspects in 4.9 KB (the roadmap's 3,000 tokens became 9,000 bytes: no tokenizer ships offline), and its STEP reads back through OCCT with 12 part products and 300 part instances. Budgets now run on theaiserver after each full suite. The drawings branch, merging second, rebases, reruns the suite and re-measures the router's cold build.

**2026-10-25:** M9a–M9c (shop drawings) ran as one track alongside M6c and merged second, after rebasing onto M6c. The track used OCCT-070, so 071–079 are unused and the next free ID stays 083.
- **Exit demo, met on the router rather than the actuator and the sheet box:** zero-undimensioned plate drawings that follow a param sweep, H7 limits on the bores, and a drawing pack with the BOM table and balloons. The router is the north star, and the actuator has no plates the pack draws.
- **The honest gap:** the after-probe showed that only holes, pockets and overall sizes are dimensioned automatically. The `undimensioned-body` info now names the 13 router parts whose steps and walls still need a declared `Dim`, and automatic step dimensions are M9's first carry-over.
- **Next:** pose animation (X1's carry-over).

**2026-10-26:** W4 (the mains side) ran alongside the controller settings and a second object, gap 1 of the buildability assessment (`/mnt/project-files/renders/buildable/STATUS.md`). The router now has a fused, switched inlet, an e-stop that cuts all three supplies through a latched contactor (`estop_ok`), and protective earth to every supply (`earthed`). The electronics bay's cover is carried over, with the enclosure. OCCT IDs 120 to 129 were unused.

**2026-10-28:** Pose animation, X1's carry-over, landed with the folding chair (`examples/chair`, a generality test): `aicad render --animate MOTION` draws a motion port's range as a GIF a view, each frame the built solids moved rigidly (no rebuild, no checks), the camera fitted to every frame. The chair also brought planar linkages (`mech.Linkage`: closed loops solved at any pose, swept by `turns`) and their statics (`mech.stands`). Findings: `docs/superpowers/practice/2026-10-28-chair-linkage-findings.md`. OCCT 280–289 unused.

**2026-10-28:** Sheet metal, round two (plan rev 2, item 9) carried W4's electronics-bay cover: the left bay now sits under a bent 1mm steel cover with a fan and vents, on four posts. Z's machined motor plate became a 2mm bent bracket whose bend order the brake check accepts, its motor and switch on PEM clinch nuts. OCCT 480–489 unused.

**2026-10-29:** W5 (wiring to the pin) closed the gap between the router's cables and a machine that can be wired: every terminal is named and sourced, every core lands on a pin (checked for polarity, logic levels, returns and conductor count), and the fab pack carries `wiring.md`, a three-sheet wiring diagram, a pin-level harness, FluidNC's real pins and a commissioning list. Next on this line: milestone B, designed boards (schematics to stripboard, shield and PCB layouts), its own spec. OCCT 500-509 unused.
