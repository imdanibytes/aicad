# F1: The fab pack, the router's finish line

**Status:** drafted 2026-10-23 in a cloud session. The user asked to "keep working on getting to that CNC router", so F1 is the next milestone, as CLAUDE.md, §10 of the main spec and the R2 and W2 carry-overs name it. Technical decisions are delegated to the controller (CLAUDE.md, "How work runs"). R3 runs in parallel in another thread: F1 owns OCCT-064 to 069 and `examples/router`, and R3 keeps its router edits additive. Spec §10, the roadmap, CLAUDE.md's "Next" line and the memory notes are edited only in the merge commit, after a rebase on master.

It rests on:
- **The F1 baseline probe** (`docs/superpowers/practice/fab-probe-baseline/`, on master `07c99c77`). A fresh Sonnet agent was given the router and asked for its fab pack. It ran for 33m45s, used 111 tool calls and cost $8.01 API-equivalent (`metrics.md`). It wrote the pack in `project/fab/` and recorded 10 stuck points (`project/REPORT.md`).
  - aicad wrote only the per-part STEP and STL files, a flat whole-machine STEP and the cables' cut list.
  - The agent wrote the rest by hand from `inspect --json`, diagnostics, check messages and an OCP reader of aicad's own STEP files: the BOM (69 rows), the hole tables (18 plates, about 400 holes), the rail and screw cut list, and a 29-step build order tagged `[reach]`, `[probe]` or `[open]`.
- **A survey of what aicad already carries for each output.** The figures are below, in "What is there".
- **The carry-overs that name F1:**
  - **R2:** "it reads W2's to-buy block, and now takes the build order's list (stuck point 7), which nothing writes out today"; "Nothing writes a build-order list out".
  - **W2:**
    - `ClipSpec(base=)`, so a clip's screws get stock lengths;
    - reach for a clip's screws (the mount is a `Cut`);
    - `HT_SCREW`'s three TDS split per sheet;
    - no end-to-end build of a T-nut mount.
  - **W1:** the cut list F1 takes in.
- **The roadmap's "The outputs" section** (`docs/superpowers/roadmap-backcast-cnc-router.md`): a STEP of the whole machine with its assembly structure, plus one per made part; a BOM in CSV, JSON and Markdown (bought items with designation, quantity, rating and optional SKU; made parts with process, material and stock size); and a cut list (extrusion lengths, end taps per end). The roadmap's drawings, setup sheets, G-code, DXF and design report are not F1 (§9).

## Why

**The router checks, and nobody could build it from what aicad writes.** It builds clean at 332 checks. Its tip, drives, feet, cables and every screw's reach are checked. But the baseline probe spent its run reconstructing facts aicad already holds and does not write down:
- **Fasteners exist only as message text.** A screw's size and length are in a `screw_fits` line (`screw_fits(M5x16)`). Its count is `len(grips)` inside the message, and its holes are in the connection graph. The agent counted 20 M5x16, 16 M5x20 and 96 M3x10 by hand, cross-checked against hole tables it had made itself.
- **Holes have no table.** `inspect` gives a pattern's points as `uv` in an unstated feature frame, with no diameter, depth or entry face. Three of the router's features (`pilot`, `set_screw_channel`, `access_holes`) are plain `Holes(d)` with no spec. The 8 M3 clip taps are cuts that appear in no feature list. So the agent wrote a STEP reader that groups coaxial cylinders and cones.
- **Shop files can't be matched to anything.** A machined STEP sits in the assembly's axes (the Y motor plate at x 250.2 to 262.2). It is named by path (`router.y.rails[0]`), never by designation. The stock lint gives the blank in another axis order than the file (40 x 45 x 50 against the STEP's 40 x 50 x 45). Alike parts that aren't one pattern, such as `cap_a` and `cap_b` or `brackets_l` and `brackets_r`, get separate files with no quantity.
- **The whole machine's STEP is flat.** It has 156 products named by path, no assembly tree, and no instancing, so 12 carriages are 12 copies.
- **The only cut list is the cables'.** Rails (500, 450, 240mm with their hole phase) and ball screws (428, 410, 198mm with their journal ends) were read by hand from `MGN12.holes` and `SFU1204.ends()`.
- **Nothing gives an order.** `reach` verifies screws in the states the design declares, but nothing answers "in what order does it go together". The agent argued monotonicity (fewer parts fitted can only unblock a tool), so its "bare bed first" steps are safe, "but that is my argument, not a check". It found by hand that X's carriages must go on before the uprights, because the rails end 4.7 and 10mm short of them.
- **Some bought items are in the docstring only.** These are the 35N gas strut, the chain's brackets, the drivers, the PSU and the BK10's lock nut. The quantities of HT_T50R, HT_T18R and JST_XH came from the docstring and the cuts file, not the model.

The probe's pack is good. It is a person's pack, though, and aicad checked none of its joins (count against holes, length against grip, step against reach).

## Principles

1. **Write what the build already knows; compute nothing new that a check doesn't back.** Every row of the pack comes from the model (parts, specs, features, the connection graph) or from a check's record (`screw_fits`, `reach`, `cables_ok`, `cnc-stock`). A figure aicad derives for the pack is labelled `derived`, with its rule (a screw's length from its grip and engagement, §1.3). A figure the agent declares is labelled `declared`. Nothing is silent: an unknown is a named gap in the pack's own `GAPS` list, never a blank cell.
2. **One item, one id, everywhere.** A BOM row's id (`P07`, `B12`, `F03`) names its shop file, its hole table, its cut-list row and every build step that uses it. A shop can match a file to a row by its name alone.
3. **The pack fails like a build.** A pack from a failing build is refused, as `--format cables` refuses a failing `cables_ok` (W1). A gap the agent can close (a screw with no stock length, a bought item with no designation) is a warning naming its fix. An allow (`allow(code, reason)`) carries into the pack's `GAPS` with its reason.
4. **Orders are verified, never asserted.** A build step is printed only when `reach`'s verifier (R2 §7) passes it in the state it describes. Where none passes, the pack says which part blocks and stops numbering that sub-assembly: it never prints an unverified order.
5. **Shop formats, not aicad formats.** CSV and Markdown for people and spreadsheets, JSON for tools, STEP AP214 with XCAF names for CAD, STL for slicers. Every table reads without aicad.

## What is there

- **Bought parts** are `Part`s with `process = "none"` and a `spec` (`_BoughtIn`, `parts/data.py:241`). The spec's `name` is the designation (`MGN12`, `SFU1204`, `23HS22-2804S` on `NemaSpec.model`). No spec has a maker, part-number or SKU field. `export.pieces()` (`kernel/export.py:309`) counts a pattern's alike instances.
- **Fasteners:** every screw between units is in `kernel.connections.Graph.all_screws` as a `Screw(a, b, point, axis, screw, kind, slot, through, into, clamped)` (`connections.py:50`), with its size and no length. Lengths come only from `ScrewFits` declarations (`checks.py:743`), which `BuildResult` doesn't keep (`kernel.measure._declare` re-runs them, pure and cheap). `hole.checks.STOCK_MM` and `fitting_length()` give ISO 4762's preferred lengths. Clip screws are "length to suit" (`clip_rules.bought`), all eight of the router's.
- **Made parts:** `process_of` and `material_of` (`process.py:223, 262`). The blank is in the `cnc-stock` info lint's text (`cnc_lints.py:335`, `cnc_rules.stock_for`), for metal only. The MDF spoilboard gets none.
- **Holes:** `HoleSpec` (`hole/spec.py:124`) carries purpose, segments, seat, thread, `thread_length`, depth and fit. `kernel.hole_checks.hole_axes(owner, holes)` (`hole_checks.py:101`) gives each hole's point and direction in the part's own frame. `cnc-setups` names the features each setup reaches.
- **STEP:** `kernel/export.py` `_step` writes one flat product per solid with `STEPControl_Writer`. `OCP.STEPCAFControl`, `XCAFDoc` and `TDocStd` import cleanly. `--each` writes machined parts as STEP under `out/machine/`, printed parts in print pose under `out/print/`, and skips bought parts.
- **Cut list:** `kernel/cable_export.py` writes cables, the to-buy block (metres, terminals, ferrules, clips, ties, clip screws, nuts, T-nuts, inserts) and chains. `Extrusion(spec, length)` (`parts/frame.py:21`) is always tapped at both ends. The router has no extrusion (`variants/weak_router.py` has one HFS5-4040).
- **States:** `kernel/states.py` verifies an ordered `without=` (each part's own screws reached, a straight way out, parts held only by `joint()` coming off with it) and proposes states in onion-skin order (`propose`, depth 3).

## 1. The bill of materials

**`aicad export --format fab`** (§6) writes `fab/bom.csv`, `fab/bom.md` and `fab/bom.json`. Each row has these columns:

| column | made | bought | fastener | stock by length |
|---|---|---|---|---|
| `id` | `P01`… | `B01`… | `F01`… | `C01`… |
| `designation` | the part's path (`y.bed`), or its class's `designation` | the spec's name (`MGN12H`) | `ISO 4762 M5x16` | the spec plus a length (`MGN12 rail 500mm`) |
| `qty`, `unit` | each | each | each | each, or metres |
| `process`, `material` | `cnc`, `6061` | `none` | the screw's class and material, where the catalogue gives them | |
| `stock` | the blank as `X x Y x Z mm` in the shop frame (§2), `how` ("cast plate", "faced from 16mm") | | | the uncut length |
| `file` | `fab/parts/P01-y.bed.step` | | | |
| `used on` | instance paths, comma-joined | the same | the joints it holds (`y.bed–base` x 8) | |
| `source` | `model` | the spec's `Source` | `derived: grip + engagement` or `screw_fits` | `model` |

### 1.1 Grouping

- **Made parts:** one row per distinct body. Alike pattern instances already count as one (`_same_body`). F1 extends that rule to alike parts across the tree (`cap_a` and `cap_b`, `brackets_l` and `brackets_r`): congruent bodies, same process, same material. A part keeps its own row where the agent says so (`Part(own_row=True)`, for a part with an unmodelled difference: a hand-fitted shim).
- **Bought parts:** one row per spec name, plus the length for a cut-to-length item (§4). Sub-parts a spec brings with it, such as the nut that comes on the ball screw, are rows of their own only when the maker sells them apart (`_BoughtIn.supplied_with`, a new field). The nut comes with the screw; the BK10's lock nut and its bearings come with the BK10.
- **Fasteners:** one row per (standard, size, length, head). Nuts, washers, T-nuts and heat-set inserts get their own rows from the holes that take them (`nut_trap`, a clearance with a nut beyond, `insert`). A model with none prints a zero row ("washers: 0, none in the model"), so an empty section is never silent.

### 1.2 Things bought that the model doesn't draw

`buy(designation, qty, *, unit="each", why=, source=None)` in `checks()` adds a row for an item with no body: the gas strut, the chain's brackets, the drivers, the PSU, a tube of threadlocker. It is a declaration like `allow`, cached by value. It is listed under `buy`. `aicad help fab` shows it, and its rows read `source: declared`. Today's docstring lists move into these declarations.

### 1.3 Every screw's length

A screw's length is decided in this order:
1. **A `screw_fits` that covers it** (the same holes): its declared length, `source: screw_fits`.
2. **Else derived:** the shortest stock length (`fitting_length`) past the screw's grip, read from the connection graph's `through` and `clamped` plies (with `bearing_depth`'s rule for its head), that engages at least `min_engagement` and stops short of a blind hole's floor. `source: derived`.
3. **Else a gap:** "no stock length fits M3 into a 3.5mm blind tap past a 6.0mm grip: shortest 10 (bottoms by 0.5)". It is a warning, `fab-screw-length`, allowable.

Where 1 and 2 disagree, the declared length wins and the row says so ("declared 16, derived 12"). A disagreement is an info, not a warning: a builder may choose a longer screw.

**Clip screws** (W2's carry-over): `ClipSpec(base=)`, the base's thickness at its fixing hole, so clip screws get stock lengths through rule 2. Where a clip has no `base=`, the row stays "length to suit" with its range, as today, and is listed in `GAPS`. `HT_SCREW`'s three TDS split per sheet. The clip's mount records its tap as a hole (§3), so `reach` and the hole tables see it.

**Counting** comes from the graph's screws, never from a message. A screw no check covers is still counted, listed under its joint, and its length is derived. The coupler's clamp screws and the feet's M6 studs are examples.

## 2. Files for the shop

### 2.1 One file per made part, in its shop frame

`fab/parts/<id>-<path>.step` for every machined part and `fab/parts/<id>-<path>.stl` for every printed one. The STL is in print pose, as `--each` writes it today; F1 adds the 3MF beside it.

**The shop frame:** the part's own axes, turned so its stock blank's longest side is X and its thickness is Z, its first setup's face (`cnc-setups`) looking +Z, then moved so its bounding box's least corner is the origin. The same frame is used by the STEP, the blank in the BOM (`X x Y x Z`, fixing the probe's 40 x 45 x 50 against 40 x 50 x 45) and the hole table (§3). The frame's turn is recorded in the BOM's JSON (`frame`: the 3x3 and the shift from the part's own axes), so a reader can map it back.

A part turned about its blank is a choice the agent can override: `Part(shop_frame=("+x", "+z"))` names the face that looks up and the long side.

### 2.2 The whole machine

`fab/<root>.step` is STEP AP214 written through XCAF (`STEPCAFControl_Writer`). It keeps the assembly tree:
- a product per sub-assembly and per part definition;
- an instance per placement, so 12 carriages are 12 instances of one `MGN12H` product;
- each product named `<id> <designation>` (`B04 MGN12H`), each instance by its path (`y.carriages[0]`);
- a colour per process (machined, printed, bought), so a viewer tells them apart.

The header keeps its fixed time stamp, so the file stays byte-reproducible. A test reads it back with `STEPCAFControl_Reader` and checks the tree, the names, the instance count and each instance's placement against the build.

FreeCAD is not installed in CI. The read-back test is the check, and the probe's "opens in FreeCAD with its parts named" is read as "its XCAF names read back".

## 3. Hole tables

`fab/holes/<id>-<path>.csv`, and a section per plate in `fab/holes.md`, for every machined part. There is one row per hole:

| column | |
|---|---|
| `hole` | `A1`, `A2`, …, by feature (`A` the first `Holes`), then by position |
| `feature` | its feature's name (`mount_taps`), and its pattern index |
| `face` | the face it is drilled from, by its outward normal in the shop frame (`+Z`, `-X`), and the setup that reaches it (`cnc-setups`) |
| `x`, `y` | its centre on that face, in the shop frame, from the origin (§2.1) |
| `z` | the face's own level, so a hole on a step or a pocket floor reads true |
| `kind` | `clearance` (with its fit: close, normal, loose), `tapped`, `counterbore`, `countersink`, `bore` (with its ISO 286 class), `insert`, `pilot`, `plain` |
| `size` | the drill Ø; for a tapped hole its thread (`M5x0.8`) and tap drill (Ø4.2) |
| `depth` | `thru`, or the drill depth; for a tapped hole the thread depth and the drill depth apart |
| `seat` | a counterbore's Ø and depth, or a countersink's Ø and angle |
| `for` | the screw that goes in it (its BOM id), where the graph has one |

**Every hole in the body is listed.** The positions come from `hole_axes`. Plain `Holes(d)` with no spec get `kind: plain`, their Ø and depth read from the feature. A clip's `MountCut` records its tap as a `Holes` the hole tables read. A cylinder hole in the B-rep that no feature names is a fixture-level failure in F1's tests, and in the pack an `unlisted-hole` warning with its position. Holes are never read from the B-rep alone.

**Tolerances:** the table's head states the shop's default (ISO 2768-m unless the profile sets `[cnc] tolerance`). A hole whose position is a fit, such as a rail's hole phase or a bearing bore's centre, says so in `for`, from the declaration that makes it one. A per-hole positional tolerance is not F1's (§9).

## 4. The cut list

`fab/cuts.tsv` and a section in `fab/cuts.md`, with three blocks:
- **Bought by length:** rails, ball screws, extrusions, drag chain (in links) and anything else whose spec carries a `length`. Each row has:
  - its BOM id, spec and cut length;
  - its end machining per end:
    - a ball screw's journals by THK's shape and the end support it mates (BK10, BF10);
    - a rail's first-hole distance from each end (`E`, MGN12: e1, e2);
    - an extrusion's end taps, or "none";
  - the stock length it is cut from where the spec gives one, with a warning past the stock.
  - A rail with an `E` under the maker's minimum is a warning, `fab-rail-end`.
- **Extrusions:** `Extrusion(..., ends=("tap", None))` lets an end go untapped. Today it is always both. The cut list writes each end's machining and the access holes.
- **Cables:** W1's cut list as it is, its rows, the to-buy block and the chains, with BOM ids added. Crimp contacts become rows from each terminal's `contact` (where the catalogue gives one), listed in `GAPS` where it doesn't.

## 5. The build order

`build_order(self, *, order=None, at=None)`, a check declared in an assembly's `checks()`, plans and verifies the order its children go on, one sub-assembly at a time:
- **The plan is greedy disassembly, read backwards.** From the assembly as modelled, it takes off any child that `states.verify` passes (its own fastening screws reached, a straight way out, its `joint()`-only parts coming with it), one at a time, until none remain. Removability is monotone: taking a part off only unblocks a tool or a way out (R2 §7, Whitney's subset rule). So a one-part-at-a-time order with straight moves exists exactly when the greedy one finds one, whatever it picks first. This is not assembly-sequence planning in the NP-complete sense R2 §10 ruled out: F1 never partitions an assembly into sub-assemblies. It takes the model's own hierarchy as given.
- **Ties** are broken by the agent's `order=` (a partial list it wants respected), then by what holds the most weight first (largest volume last off), then by name, so the result is deterministic.
- **Sub-assemblies** are built on the bench first, each by its own `build_order` (or a default one, see below), and then go on as one unit. A sub-assembly that can't be built as one unit on the bench is reported: X's carriages must go on the rails before either upright, which the probe found by hand. If the order needs the parent's parts, the check says which.
- **The record** is the order. For each step it gives:
  - what goes on, and in which pose;
  - the screws driven, by BOM id and count, with the tool `reach` chose (a 4mm hex key);
  - the parts already fitted;
  - the step's own notes from a `step_note(part, text)` declaration (press the heat-set inserts first; turn the motor on its square).
- **The pack's `build-order.md`** numbers the steps across the tree, sub-assemblies first, and tags every step `verified`. A sub-assembly no `build_order` declares gets one by default from `export --format fab`, but only when the agent declares none anywhere. The record says so, and it costs the export the run.
- **A failure:**
  - `no-build-order` names the parts no order frees and what blocks each (`x.left: its screws into x.bed are blocked by x.z.plate along -x`), with a proposal where `states.propose` finds one;
  - an `order=` the plan can't keep fails `build-order-broken`, naming the first step that breaks.
- **What it does not check** (the record's `LIMITS`, as states' own): straight moves only, rigid parts, what remains not checked as held up (a part standing on one taken off). Threading a ball screw through its nut and supports is a straight move along its own axis, which the sweep already tests.
- **Cost:** a verify per candidate per round, O(n²) per assembly in the worst case. The router's root has about 30 children, and a stage about 15. The plan's prototype measures it and sets the budget. The check is keyed on its subtree like `reach` (the check cache), so an unchanged rebuild replays it.

**`reach`'s clip screws** (W2's carry-over): with §2's `MountCut` hole, a clip's screws are graph screws like any, so `reach` and `build_order` see them.

## 6. The command

`aicad export FILE --format fab [--out DIR]` builds with checks and writes `<out>/fab/`:
- `README.md`: the index, with each file, what it holds, and the build's head (SHA, `aicad --version`, checks passed);
- `GAPS.md`: every gap and allowed warning the pack carries, with its reason;
- `bom.csv`, `bom.md`, `bom.json`;
- `parts/`;
- `<root>.step`;
- `holes/` and `holes.md`;
- `cuts.tsv` and `cuts.md`;
- `build-order.md`.

The command:
- refuses `--no-checks`, `--part` and `--each`, as `--format cables` does;
- refuses a build with errors or failing checks (`export-blocked`);
- refuses a model with no `build_order` and more than one assembly level only if the default run fails, then with the failure's own message;
- leaves out the cables' files for a model with no `Cable`, saying so in `README.md`.

It is wired like the other formats: the CLI choices, the MCP `export` literal, the actions table and `replies.export_text`.

**`aicad help fab`** (MCP `aicad://reference/fab`) explains:
- the pack's files and their columns;
- the shop frame;
- the screw-length rule;
- `buy`, `step_note` and `build_order`;
- the `GAPS` list;
- how to read the hole table.

The `machining-parts` and `designing-an-object` skills drop "write the BOM in the docstring" (`decisions.md:46-64`) for `buy` and the pack.

## 7. Sequencing and size

Task 1 is to measure first, before the plan's other numbers are fixed:
- `build_order`'s cost on the router's root and stages, prototyped on today's `states.verify`;
- the XCAF write and read-back on the router;
- every hole the router's B-rep has against the hole features, to count the holes that `hole_axes` misses.

The plan expects about 10 tasks:
1. Measure first (above).
2. **Fasteners:** graph screws with lengths (§1.3), counts, nuts, washers, inserts and T-nuts, `ClipSpec(base=)` and the clip mount's hole.
3. **The BOM:** grouping across the tree, `supplied_with`, `buy`, and CSV, MD and JSON.
4. **The shop frame and the per-part files** (§2.1).
5. **The XCAF assembly STEP** (§2.2).
6. **Hole tables** (§3).
7. **The cut list** (§4) and `Extrusion(ends=)`.
8. **`build_order`:** the plan, the record, ties, sub-assemblies, failures and the cache.
9. **The command, `GAPS`, the help and the skills;** the router's own `buy`, `step_note` and `build_order` declarations, so `examples/router` writes its whole pack.
10. **The after-probe,** the final review, the fuzz run, the suite, the budget and the close.

**The split if it runs long:** if the plan passes about 14 tasks, or `build_order` measures past the budget on the router, §5 splits off as F2. F1 still writes the BOM, files, holes and cuts, and the build order stays the probe's hand list with reach's checks.

**Budget:** `build_order` is the only new check, so the router's cold build may grow by what the prototype measures, capped at 30s (R2's cap) against master. The export itself is not in the cold build: it is timed on its own and reported.

## 8. Showcase

**`examples/router` writes its whole pack** with `aicad export parts/router.py --format fab`:
- every docstring BOM line becomes a `buy` declaration;
- the probe's three hand notes become `step_note`s (seat the inserts, turn the motor on its square, cut the spoilboard on the machine as its first job, with its four countersunk holes drilled by hand first);
- a `build_order` sits on the root and on each `Stage`.

The pack's numbers are held by `tests/test_f1_router.py`:
- the BOM's fastener rows match the probe's hand count, or the Outcome says which differs and why;
- every one of the probe's hand-made hole tables lines up with aicad's (same holes, same positions to 0.01mm, after the frame);
- the build order verifies, with X's carriages on before the uprights.

The plotter (`examples/plotter`) writes its pack too, as the second machine. It has printed parts, belts and no machined plates, so the STL and 3MF path and an assembly with no `cnc` get exercised.

## 9. Out of scope

- **Drawings** (PDF and SVG per part, ISO 128/129 views, dimensions, callouts and title blocks), setup sheets, G-code and CAM, and stock-removal verification. They stay the roadmap's M7 and M8 (sliced M9 and M10).
- **DXF flat patterns,** and a `sheet` process. They stay M6 (sliced M5).
- **The design report** (claims, checks and honest limits as a document). The pack's `README.md` lists the checks passed, but not as claims.
- **Per-hole positional tolerances and GD&T.** The hole table states the shop's default and marks fits.
- **Costing, vendors and SKUs.** `_BoughtIn` gains an optional `sku` field the BOM prints where it's set, and nothing sources one.
- **Assembly-sequence planning that partitions an assembly** (NP-complete), bent removal paths, and a held-up check of what remains (R2's carry-over).
- **Torque specs and threadlocker per screw.** There is no sourced table for screws into tapped aluminium (R2 §10). `step_note` can say it.

## 10. Success criteria

1. **Units:**
   - a screw's derived length is the shortest stock length past its grip that engages `min_engagement` and stops short of a blind floor, on fixtures: through, blind, counterbored, countersunk, into an insert, with a nut beyond;
   - grouping counts alike parts across patterns and classes;
   - the shop frame puts the blank's long side on X and its thickness on Z;
   - the XCAF file reads back with its tree, names and placements;
   - every hole on fixture plates (through, blind, tapped, counterbored, countersunk, on several faces, a plain `Holes(d)`, a clip mount) lists at its true position;
   - `build_order` finds an order where one exists (fixtures where the naive order fails) and refuses with the blocker where none does.
2. **Honesty, tested:**
   - every row has a source;
   - every gap is listed in `GAPS`;
   - no build step prints unverified;
   - a pack from a failing build is refused.
3. **Real models:**
   - `examples/router` and `examples/plotter` write their whole packs;
   - the router's pack matches the probe's hand work where both cover a fact, or the Outcome says why;
   - its build order verifies.
4. **Speed:** the router's cold build grows by at most the plan's budget against master, back to back, and `build_order` replays from the check cache.
5. **Discovery:**
   - `aicad help fab` covers the pack;
   - every refusal names its fix;
   - `aicad help --find bom` and `--find "build order"` lead to it.
6. **The after-probe:** a fresh agent with the baseline's brief unchanged, on the F1 branch:
   - aicad writes every file the brief asks for, and the agent writes none by hand;
   - every number it reports is aicad's;
   - fewer tool calls than the baseline's 111;
   - fewer stuck points than its 10, none of them from the baseline's 1 to 6.

## Decisions

1. **The pack is an export, and the order is a check.** The BOM, files, holes and cuts read the build, so they are an export format, like cables. The order has to be verified and is expensive, so it is a check: cached, reported in the build, and allowable.
2. **Greedy disassembly, not search.** Monotone removability makes greedy complete for single-part straight moves, so F1 needs no search. The partitioning R2 §10 rules out is avoided by taking the model's hierarchy as the sub-assemblies.
3. **Lengths derived where nothing declares them,** rather than refusing. The probe's pack needed a length for every screw, and the graph's grip is exact for straight stacks. A derived length is labelled as such, and `screw_fits` still checks what it declares.
4. **XCAF, not a hand-written STEP tree.** OCP ships the writer, and the read-back test pins it.
5. **Holes from the features, never from the B-rep.** The probe's B-rep reader worked, but it can't tell a tap from a bore of the same Ø or name a feature. The B-rep is used only to find holes no feature lists (`unlisted-hole`).
6. **The shop frame is aicad's choice, overridable.** The longest side on X and the first setup up is what a shop's CAM sets up by default. A part may name its own.
