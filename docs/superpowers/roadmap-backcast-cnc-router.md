# Back-cast roadmap: from here to "design a small desktop CNC router"

**Date:** 2026-09-29. **Status:** proposal for the maintainer; nothing here is decided.
**Written from:** spec `specs/2026-09-26-aicad-design.md` (§1, §3, §4.4, §6, §8, §10, §11), the friction log, the practice list and the tier 1 and tier 2 reports, the modelling-paradigms research, the placement briefing, the M2b plan and spike report, and a skim of `src/aicad/` at commit `f8f7e87` (branch `m2b`).

**Milestone names.** The spec already names M3 as "the first milestone after 1e", the one that removes the deprecated spellings (§3.7). This roadmap keeps that: M3 is the first new milestone, and the rest follow as M4–M10.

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

| Claim | Model | Target, and a validity guard |
|---|---|---|
| The gantry beam deflects at most 0.02 mm at the tool under a 100 N cutting force, at the worst X position | Euler–Bernoulli beam; section properties computed from the extrusion's actual cross-section; supports taken from the joints (fixed–fixed and pinned–pinned both reported) | refuses to judge if span / depth < 10; M9 FEA of the beam plus side plates must agree within 15% |
| The side plates' tip deflection and stress are within limits | M9 FEA, linear static, loads and fixtures on named ports | mesh convergence: under 5% change over two refinements, else "unconverged" and no pass |
| The gantry's first natural frequency is ≥ 60 Hz | Analytic, M5: a lumped mass on beam and plate springs (Rayleigh). FEA modal, M9 | the analytic model is labelled a lower-fidelity estimate; the FEA modal check gates it |
| Each axis reaches 1 m/s² at 3000 mm/min with a torque margin ≥ 2 | Required torque = (reflected inertia × α + friction + cutting force × lead / 2πη); the motor's pull-out torque at that speed, read from the catalog's torque–speed points | refuses if the catalog item has no torque–speed data (holding torque alone is not enough) |
| Ball-screw critical speed | n_c = f · d_r / L² · 10⁷ (the vendors' common form; f from the end-support type, taken from the BK/BF joints), with a 0.8 safety factor | about 7,400 rpm for an SFU1204 (d_r ≈ 9.9 mm) at L = 450 mm fixed–supported, well above 750 rpm at 3000 mm/min with a 4 mm lead |
| Ball-screw buckling | Euler, with an end factor from the supports | compressive load only |
| Rail life L10 ≥ 10,000 h at the duty cycle | L = (C / P)³ · 50 km, using the catalog's dynamic C rating | the load split per carriage is stated as an assumption |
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
| Materials with E, ν, yield, UTS, damping ratio and CTE, each sourced | every check | missing (`process.MATERIALS` holds densities only) | M5 |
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
| An eval harness, generation and modification tasks, regression-rate metric | planned | 1e |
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
- Every milestone ships its eval task, in 1e's harness.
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
