# F1: The fab pack, the router's finish line

**Status:** done 2026-10-23 (merged as PR #3; see "Outcome"). Drafted 2026-10-23 in a cloud session. The user asked to "keep working on getting to that CNC router", so F1 is the next milestone, as CLAUDE.md, §10 of the main spec and the R2 and W2 carry-overs name it. Technical decisions are delegated to the controller (CLAUDE.md, "How work runs"). R3 runs in parallel in another thread: F1 owns OCCT-064 to 069 and `examples/router`, and R3 keeps its router edits additive. Spec §10, the roadmap, CLAUDE.md's "Next" line and the memory notes are edited only in the merge commit, after a rebase on master.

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

## Changes after the feasibility study

The feasibility study (§7 task 1, run before the plan on `d5b8269`) is at `docs/superpowers/research/research_notes/Fab pack/f1_feasibility.md`, with its scripts and logs in `f1_feasibility/`. It answered four questions. Each section below carries the change it makes.

1. **`build_order` is run by the pack, not by the build (§5, §7, Decision 1).**
   - **The cost:** greedy disassembly with `states.verify`'s step (memoised, re-testing a part only when its blocker comes off) took about 263s unloaded on the router's root and three stages. Y took 67.5s (53 verify steps), X 66.1s (63), Z 100.1s (57) and the root 43.5s (46). Verifying an order already found costs about 72s.
   - **Against the budget:** either figure is past R2's 30s cap on the cold build, which is the trigger §7 set for splitting §5 off as F2.
   - **Why F1 keeps it anyway:** the cap guards the build loop an agent iterates in, and the build order isn't part of that loop. So F1 keeps §5 and moves it out of the cold build. `build_order(...)` is a declaration that `aicad build` records and does not run. The pack runs it (or `aicad build --only build_order`), and its result is kept in the check cache, keyed on its subtree, so an unchanged rebuild replays it.
   - **The new budget:** the router's cold build grows by at most 5s (the declarations and the screw rows). `export --format fab` on the router adds at most 300s over its build, measured on its own.
   - **What it saves:** the split would have cost the brief's fifth deliverable, the one the probe could least do by hand.
2. **Greedy is sufficient, as Decision 2 argued:** 0 monotonicity breaks in 436 steps over 7 runs. Two of §5's details change:
   - **Supports:** the tie-break by volume made Y, not the base, the root's foundation. By name, Y's rails went on before its bed. Both orders verify, because what remains is not checked as held. So **the tie-break is support-first**: a part that others stand on (a contact whose normal points up into them, in the checking assembly's axes) comes off last. Then volume, then name.
   - **`at=`:** the root disassembles only with `at=` set to Y's travel positions. y.bed's mount screws are under y.plate as placed, so `build_order` takes `at=` as `reach` does.
3. **X's carriages before the uprights needs a guided way out (§5).**
   - **Why the verifier misses it today:** the modelled MGN12H lifts straight off its rail, and `_travel` sweeps only the part's own extent plus 5mm, so a 50mm slide along a 450mm rail passes.
   - **Swept until clear:** a carriage is blocked by `x.mplate` after 257.5mm and by `left` after 162.8mm. Those are the probe's 4.7 and 10mm, the rail ending short of each upright.
   - **The fix:** F1 adds a **guided way out** to `states`. A part riding a guide (a `Carriage` on its `Rail`, a nut on its screw, or a part on a `Slider` joint) leaves only along its guide, swept until clear of the guide's end rather than by its own extent. `reach`'s existing states keep passing or are listed in the Outcome.
4. **The XCAF STEP works and is cheaper than the flat file (§2.2).**
   - **The tree:** 47 products (43 parts, 4 assemblies) and 85 instances, the 12 carriages one `MGN12H` product.
   - **Speed and size:** it writes in 1.7s against the flat export's 8.0 to 8.4s, and is 4.56MB against 6.81MB.
   - **The read-back:** the tree, names, every instance and every placement match the build, within 7e-28mm.
   - **A fixed time stamp is not enough for identical bytes.** The NAUO ids come from a process-wide counter, and the colour block's order is keyed by pointer. The writer renumbers the NAUOs and writes the colour block in a canonical order (`canon.py`, 0.4s). The study lists seven OCP 8.0.1 problems, which the plan's task names.
   - **Product names** are `<id> <designation>`: a designation alone collides (three `MGN12` rail lengths).
   - **Congruent parts** already share a product (`cap_a`/`cap_b`, the four brackets, the eight clips), and the study found no others.
5. **Holes:** 8 of 425 are missed, and they are exactly the clip taps (§3). Every feature hole lies on its B-rep axis at 0.000mm, and the plain `Holes(d)` features resolve through `hole_axes`. So the hole tables need only §1.3's clip mount hole. `unlisted-hole` stays as the guard.
6. **The screw-length rule is the router's own (§1.3).**
   - **The spec's rule fails:** "the shortest stock length past the grip that engages `min_engagement`" disagrees with 200 of the 256 declared screws, always shorter, because `min_engagement` is 1·d into a tap.
   - **The rule that agrees** with all 256: **2·d into tapped aluminium** (W2's `ENGAGE_ALU`, R2's `short-engagement`), 1·d into steel, the insert's or pilot's own rule otherwise. It is capped by a blind floor and, through a tap, by the tapped part's far face. Where nothing reaches the target engagement within the caps, the longest stock length that still engages `min_engagement`, with a `fab-screw-length` info naming it as short.
   - **The probe's hand count holds:** 20 M5x16, 16 M5x20, 96 M3x10.
7. **Counting from the graph needs two corrections (§1.3).**
   - **Phantom screws:** the graph pairs the spoilboard's 36 empty clamp-grid holes as screws. The BOM leaves out what a `reach(empty=)` names.
   - **Screws the graph doesn't see:** the clip screws (fixed by the mount's hole), the couplers' clamp screws (holes on one part) and the feet's M6 studs (a stud, not a clearance hole). A bought part's own screws come from its spec (`_BoughtIn.screws`: the coupler's two M3 clamp screws, supplied with it), and a stud from `Foot`'s spec, as BOM rows `supplied_with` their part. The BOM's fastener section lists them apart, as "comes with".
8. **Counts:** the root has 29 children, 22 of them not cables. Y has 16, X 21 and Z 19. The router has 20 machined parts: 19 in 6061 and the MDF spoilboard.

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
- **Bought parts:** one row per spec name, plus the length for a cut-to-length item (§4). Sub-parts a spec brings with it, such as the nut that comes on the ball screw, are listed as "comes with" rows under their part, never as items to buy apart. A part class says which part it comes with (`BallNut.supplied_with = "BallScrew"`), and a spec lists the screws it brings (`_BoughtIn.supplied()`: the coupler's two clamp screws, a foot's stud). The nut comes with the screw; the BK10's lock nut and its bearings come with the BK10.
- **Fasteners:** one row per (standard, size, length, head). Nuts, washers, T-nuts and heat-set inserts get their own rows from the holes that take them (`nut_trap`, a clearance with a nut beyond, `insert`). A model with none prints a zero row ("washers: 0, none in the model"), so an empty section is never silent.

### 1.2 Things bought that the model doesn't draw

`buy(designation, qty, *, unit="each", why=, source=None)` in `checks()` adds a row for an item with no body: the gas strut, the chain's brackets, the drivers, the PSU, a tube of threadlocker. It is a declaration like `allow`, cached by value. It is listed under `buy`. `aicad help fab` shows it, and its rows read `source: declared`. Today's docstring lists move into these declarations.

### 1.3 Every screw's length

A screw's length is decided in this order:
1. **A `screw_fits` that covers it** (the same holes): its declared length, `source: screw_fits`.
2. **Else derived:** the screw's grip is read from the connection graph's `through` and `clamped` plies, with `bearing_depth`'s rule for its head. Its length is the stock length past that grip that engages the target, capped by a blind hole's floor and, through a tap, by the tapped part's far face. The target is 2·d into tapped aluminium, 1·d into steel, and the insert's or pilot's own rule otherwise (`min_engagement`). Where no stock length reaches the target within the caps, the length is the longest that still engages `min_engagement`, with a `fab-screw-length` info naming it as short. This rule agrees with all 256 of the router's declared screws (the feasibility study, item 6). `source: derived`.
3. **Else a gap:** "no stock length fits M3 into a 3.5mm blind tap past a 6.0mm grip: shortest 10 (bottoms by 0.5)". It is a warning, `fab-screw-length`, allowable.

Where 1 and 2 disagree, the declared length wins and the row says so ("declared 16, derived 12"). A disagreement is an info, not a warning: a builder may choose a longer screw.

**Clip screws** (W2's carry-over): `ClipSpec(base=)`, the base's thickness at its fixing hole, so clip screws get stock lengths through rule 2. Where a clip has no `base=`, the row stays "length to suit" with its range, as today, and is listed in `GAPS`. `HT_SCREW`'s three TDS split per sheet. The clip's mount records its tap as a hole (§3), so `reach` and the hole tables see it.

**Counting** comes from the graph's screws, never from a message. A screw no check covers is still counted, listed under its joint, and its length is derived. Holes a `reach(empty=)` names are not screws, so the spoilboard's 36 clamp-grid holes are left out. Screws the graph can't see come from the bought part's spec, as "comes with" rows: the couplers' clamp screws (`_BoughtIn.screws`) and the feet's studs.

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
| `x`, `y`, `z` | the hole's mouth in the shop frame, from the origin (§2.1), whatever face it is on; `face` says which way it points (amended while planning: "x, y on that face" was ambiguous for side faces) |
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

`build_order(self, *, order=None, at=None)` is a declaration in an assembly's `checks()`. `aicad build` records it and doesn't run it: it costs about 263s on the router (the feasibility study, item 1). The pack runs it, or `aicad build --only build_order` does, and its result is kept in the check cache, keyed on its subtree. It plans and verifies the order the assembly's children go on, one sub-assembly at a time. `at=` is the poses the assembly is built in, as `reach` takes them: the root is built with Y moved off its mount screws.
- **The plan is greedy disassembly, read backwards.** From the assembly as modelled, it takes off any child that `states.verify` passes (its own fastening screws reached, a straight way out, its `joint()`-only parts coming with it), one at a time, until none remain. Removability is monotone: taking a part off only unblocks a tool or a way out (R2 §7, Whitney's subset rule). So a one-part-at-a-time order with straight moves exists exactly when the greedy one finds one, whatever it picks first. This is not assembly-sequence planning in the NP-complete sense R2 §10 ruled out: F1 never partitions an assembly into sub-assemblies. It takes the model's own hierarchy as given.
- **Ties** are broken in this order, so the result is deterministic:
  1. the agent's `order=`, a partial list it wants respected;
  2. supports first: a part others stand on comes off last (a contact whose normal points up into them, in the checking assembly's axes);
  3. volume, then name.
- **A guided way out:** a part riding a guide (a `Carriage` on its `Rail`, a nut on its screw, a part on a `Slider` joint) leaves only along its guide. It is swept until clear of the guide's end, not by its own extent plus `CLEAR`. That is how X's carriages are found to go on before either upright. The same rule applies to `reach`'s states.
- **Sub-assemblies** are built on the bench first, each by its own `build_order` (or a default one, see below), and then go on as one unit. A sub-assembly that can't be built as one unit on the bench is reported: X's carriages must go on the rails before either upright, which the probe found by hand. If the order needs the parent's parts, the check says which.
- **The record** is the order. For each step it gives:
  - what goes on, and in which pose;
  - the screws driven, by BOM id and count, with the tool `reach` chose (a 4mm hex key);
  - the parts already fitted;
  - the step's own notes from a `step_note(part, text)` declaration (press the heat-set inserts first; turn the motor on its square).
- **The pack's `build-order.md`** numbers the steps across the tree, sub-assemblies first, and tags every step `verified`. A sub-assembly no `build_order` declares gets one by default from `export --format fab`, whether or not the agent declares others (amended in the final review's fixes: with "only when none anywhere", a `build_order` on the root alone silently dropped every Stage's section). The record says so, and it costs the export the run.
- **A failure:**
  - `no-build-order` names the parts no order frees and what blocks each (`x.left: its screws into x.bed are blocked by x.z.plate along -x`), with a proposal where `states.propose` finds one;
  - an `order=` the plan can't keep fails `build-order-broken`, naming the first step that breaks.
- **What it does not check** (the record's `LIMITS`, as states' own): straight moves only, rigid parts, what remains not checked as held up (a part standing on one taken off). Threading a ball screw through its nut and supports is a straight move along its own axis, which the sweep already tests.
- **Cost:** a verify per candidate, re-tested only when its blocker comes off. On the router that is 46 to 63 steps per assembly (root 29 children, Y 16, X 21, Z 19) and about 263s in all (the feasibility study). It is keyed on its subtree like `reach`, so an unchanged rebuild replays it.

**`reach`'s clip screws** (W2's carry-over) stay out of the connection graph, which `holds` and `tip_ok` read: changing the graph would change the router's checks, and R3 is working there. The clip's mount records its hole (§1.3), so the BOM counts the clip's screws and the hole tables list them. `reach` and `build_order` don't see them yet, and the pack's `GAPS` says so (amended while planning, the plan's Decision 6).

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

**The split if it runs long:** if the plan passes about 14 tasks, §5 splits off as F2. F1 still writes the BOM, files, holes and cuts, and the build order stays the probe's hand list with reach's checks. The cost trigger fired in the feasibility study, and was answered by running `build_order` in the pack rather than in the build ("Changes after the feasibility study", item 1).

**Budget:**
- the router's cold build grows by at most 5s against master, back to back (the new declarations and nothing else);
- `aicad export --format fab` on the router adds at most 300s over its own build, measured on its own;
- a second export of an unchanged router replays `build_order` from the cache in under 10s.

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
   - a screw's derived length follows §1.3's rule (2·d into tapped aluminium, capped by a blind floor or a through tap's far face, else the longest that engages `min_engagement`), on fixtures: through, blind, counterbored, countersunk, into an insert, with a nut beyond;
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
4. **Speed:** the router's cold build grows by at most 5s against master, back to back. The pack adds at most 300s over the build, and `build_order` replays from the check cache.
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

1. **The pack is an export, and the order is a declaration the pack runs.** The BOM, files, holes and cuts read the build, so they are an export format, like cables. The order has to be verified, and at about 263s it is too expensive for the build loop. So it is declared in `checks()`, cached like a check and allowable, but run only by the pack or by `--only build_order` (amended after the feasibility study, item 1).
2. **Greedy disassembly, not search.** Monotone removability makes greedy complete for single-part straight moves, so F1 needs no search. The partitioning R2 §10 rules out is avoided by taking the model's hierarchy as the sub-assemblies.
3. **Lengths derived where nothing declares them,** rather than refusing. The probe's pack needed a length for every screw, and the graph's grip is exact for straight stacks. A derived length is labelled as such, and `screw_fits` still checks what it declares.
4. **XCAF, not a hand-written STEP tree.** OCP ships the writer, and the read-back test pins it.
5. **Holes from the features, never from the B-rep.** The probe's B-rep reader worked, but it can't tell a tap from a bore of the same Ø or name a feature. The B-rep is used only to find holes no feature lists (`unlisted-hole`).
6. **The shop frame is aicad's choice, overridable.** The longest side on X and the first setup up is what a shop's CAM sets up by default. A part may name its own.

## Outcome

F1 was built from master `07c99c77` on the cloud branch `claude/project-thread-pypu72`. Master moved during F1 by the roadmap's parallel-tracks addendum (docs only), merged in at Task 12. Daniel merged the branch as PR #3 (`83dddcf`, 2026-10-23). It was 37 commits, 228 files, +26,093/−173 (`src`: 51 files, +4,694). The close (the two suite fixes below and these docs) is PR #6. Plan Tasks 1 to 11 built the milestone, each with an implementer and a review, then a fix batch. Task 12 was run by the controller.
- **Reviews.** Every task review found Important issues. All were fixed before the next task. The deferred minors went to a local ledger (`.superpowers/sdd/f1/minors.md`), which the final review triaged. The ones that matter most:
  - T2: `MountCut.hole` mutated the model; it moved to `kernel.clips.mount_hole`.
  - T5: a line break inside a quoted STEP string changed the canonical bytes (OCCT-065's entry).
  - T8: a slide bore was dropped as an obstacle, so a motor could pass through its plate.
  - T9: steps printed the wrong position.
  - T10: the deferred build reported every pack-code allow as "unused-allow, remove it".
  - T11: the support-first tie counted a bracket screwed under a plate as the plate's support, so X's mast and riser went on in mid-air before the plate.
- **The final review** (whole branch): three Important, all fixed.
  - I1: a `buy`, `step_note` or `build_order` above a `screw_fits` hid it from the BOM, because declarations were read outside `_CHECKING`.
  - I2: `fab-screw-length` was never raised. It now is, a warning where no stock length fits and an info where a screw is short or a declared length differs.
  - I3: declaring one `build_order` silently dropped every other assembly's section. Every assembly that needs one and declares none now gets the default (amending §5's wording).
- **The fuzz profile** found one falsifying example: `GAPS.md` cell text of `---` was read as the header rule. The fault was the test's own filter; the writer was right. Fixed and pinned with `@example`.
- **The full suite** (below) found two failures after the merge, both fixed in PR #6:
  - a plain `ValueError` from `fab.gaps` is now `GapNoFill` (code `gap-no-fill`, §4.2);
  - the fab guide's declarations block is now a `python fragment`.

**What shipped** (§1 to 8):
- **`aicad export <file> --format fab`** writes `out/fab/`:
  - `README.md` (the head: commit, version, checks, counts, and a file index) and `GAPS.md`;
  - `bom.csv`, `bom.md` and `bom.json` (with each machined part's shop frame);
  - `parts/` (one STEP per machined part in its shop frame, one STL and 3MF per printed part in print pose, named `<id>-<path>`, with no square brackets);
  - `<root>.step` (XCAF, products named `<id> <designation>`, canonical bytes);
  - `holes/` and `holes.md`;
  - `cuts.tsv` and `cuts.md` (stock by length, the cables' cut list and its to-buy block);
  - `build-order.md`.
  
  The pack is written to a temp directory and swapped in, the old one renamed aside first. `--part`, `--each` and `--no-checks` are refused with `bad-export-args`. A failing build or check is refused with `export-blocked`, and an unverified order with `no-build-order`.
- **The BOM (§1):**
  - ids P (made), B (bought), F (fasteners) and C (stock by length);
  - grouping across patterns and classes (`own_row` keeps one apart);
  - `buy(...)` rows for what the model draws no body for;
  - `supplied` "comes with" rows (a coupler's clamp screws, a foot's stud);
  - every row sourced, and every value it could not fill a gap.
- **Every screw's length by rule C** (`kernel/fab_screws.py`), counted from the connection graph; `screw_fits` lengths win.
- **The shop frame** (§2.1): thickness on Z, long side on X, the first setup face up, the least corner at the origin; a part may name its own.
- **The XCAF assembly STEP** (§2.2): OCCT-065 to 068 are catalogued, and the bytes are canonical across processes.
- **Hole tables from the features** (§3), one table for alike instances. Clip mounts are listed. `unlisted-hole` finds B-rep holes no feature lists.
- **The cut list** (§4): rails with `E` against the maker's bounds (`fab-rail-end`); ball screws with their journals; extrusions with each end (`Extrusion(ends=)`); drag chains; belts by length.
- **`build_order(self, order=, at=)`** (§5): a deferred declaration (a plain build lists it and does not run it). It plans by greedy disassembly read backwards and verifies with `states.verify`. Ties go `order=`, then support first, then larger, then by name. A guided part leaves along its rail or screw. It is cached like a check.
- **Discovery:** `aicad help fab`, `docs/guide/fab.md`, MCP (`aicad://fab`), the CLI and both skills; `--find bom` and `--find "build order"` lead to it.
- **OCCT-064** (Linux: OCP's exception subclasses don't inherit `Standard_Failure`): one `OCCT_ERRORS` tuple at every site, with a meta test. Also OCCT-069 (`Bnd_Box.Get()` unbound).

**The `reach` states Task 8 touched:** the guided way out, supports and belts left out of sweeps. The router's 54 reach verdicts and their messages are unchanged byte for byte.

**`examples/router`:**
- Three `buy` lines, the only docstring items with no body: the chain's brackets, the 35N gas strut and the 48V drivers. The docstring names no PSU, E-stop, threadlocker or spindle supply, so none was invented.
- Three `step_note`s: the tray's inserts, each motor's turn, and the spoilboard's bootstrap.
- `build_order` on the root (with `order=` and the plan's `at=`) and in `Stage.checks()` (with a `Stage.fit_order()` hook for X's riser before the chain and Z's caps after the spindle). These orders are partly given by hand, because nothing checks what holds a part up (carry-over 4).
- A plain build is still 332 checks, with 4 build orders deferred.

**The pack:**
- **Rows:** 17 made, 15 bought, 17 fasteners and 11 by length.
- **Holes:** 410 on 16 tables, 425 counted per instance.
- **Build order:** 68 verified steps.
- **Gaps:** 15:
  - 8 clip screws, length to suit (the HT_MB4A's base is unpublished);
  - stock lengths for the 3 rails and 3 ball screws;
  - the JST XH crimp contact.
- **Allowed warnings:** 5.

`examples/plotter` writes its pack with no declarations: STL and 3MF, belts by length, no hole tables and default orders.

**The probe's hand work against the pack** (`tests/test_f1_router.py`):
- **Agreements:**
  - all 12 of its hand fastener counts (e.g. 96 M3x10, 48 M3x12, 20 M5x16, 16 M5x20);
  - the comes-with screws (6 M3, 5 M6 studs);
  - all 18 of its hand hole tables under one signed axis permutation each, every row within 0.01mm and of the same Ø;
  - 425 holes per instance: its 417 plus the 8 clip taps it could not see.
- **Differences, each by design:**
  - its BOM rows for ties, JST housings and ferrules are in the pack's cut-list to-buy block (§4);
  - the pack adds the drivers (the docstring's "on 48V drivers");
  - its 36 clamp-grid holes are not screws (`reach(empty=)`).
- No probe error was found.

**Budgets** (§7). Measured on the 4-CPU cloud box, which is about 3x slower than the Mac whose 77s cold build CLAUDE.md quotes. Back to back, load about 1.5.

| Measure | Result | Budget | Verdict |
|---|---|---|---|
| Cold build, master `07c99c7` | 231.8s, 232.2s | — | — |
| Cold build, F1 | 235.2s, 226.1s | +5s at most over master | median −1.4s ✓ |
| The pack from cold | 313.1s, against a 231.3s cold build in the same copy | +300s at most | +82s ✓ |
| Re-export, cached, unchanged | 16.7s, 17.3s | under 10s | ✗ here |

- **The cached re-export misses its budget here.** It is about 5.5 to 6s Mac-equivalent. Its fixed cost is loading the cached build (about 21s alone in a reviewer's probe), not the pack: a second `export()` on a built result takes 8.4s. Task 10's contingent `.fab-cache` was not built. Carry-over: measure on the Mac, and if it misses there too, speed up the cached load. CLAUDE.md defers speed work.

**The after-probe** (`docs/superpowers/practice/fab-probe-after/COMPARISON.md`):
- **Setup:** a fresh Sonnet agent with the baseline's brief (only the SHA line and the work folder differ) and its starting project.
- **Result:** one `aicad export parts/router.py --format fab` wrote every file. The agent wrote none by hand.
- **Cost:** 13 tool calls against 111, 7m23s against 33m45s, $0.68 against $8.01 (API-equivalent, Sonnet-class list prices as stated there).
- **Stuck points:** 6 against 10, none of the baseline's 1 to 6. Of the six:
  - one was F1's (square brackets in file names) and was fixed before the close;
  - three are carry-overs: clip screw lengths, rail and ball-screw stock lengths, and the JST contact;
  - two are not defects: this router has no extrusions, and the default build order is what an undeclared model gets.

**The full suite:** run in two halves (files alternated), since one run exceeds the 2h background limit here.
- **Totals:** 13,158 passed and 10 skipped. Half A ran 60 min, half B 83 min.
- **Pre-existing Linux-only failures:** `test_r2_tip_loop`'s 30s timing (39.8s here; it passes on the Mac) and `test_worker_actions`' unwritable out dir (the tests run as root, so chmod does nothing).
- **F1's two failures:** fixed in PR #6, as above.

**Carry-overs:**
1. **Clip screws as graph screws** (Decision 6), so `reach` and `build_order` drive them, once R3 settles `Graph`'s load roles.
2. **The HT_MB4A's base thickness** (a fetched sheet), and `HT_SCREW`'s three TDS split per sheet.
3. **A crimp contact for JST XH at 0.5mm²**, and `Terminal.contact` per catalogue terminal.
4. **A held-up check of what remains** (`LIMITS`). It would replace `_holds_up`'s ground heuristic (lowest bottom within 1mm), which misfires when a hanger is also the lowest child. Decision 22 now counts only a support that holds the stander up, and the router's root, X and Z orders are partly given by hand. The default order on a model with none declared still sets X's gantry on four steps before its foot brackets.
5. **A cheaper sweep** for `build_order` (most of its cost is failing sweeps).
6. **Per-hole positional tolerances and drawings** (M7, M8).
7. **The spoilboard's bootstrap** as a modelled state, not a step note.
8. **Stock lengths for rails and ball screws** in the catalogue, so their cut rows name what to cut from.
9. **The cached re-export budget** (above).
10. **Smaller ones from the ledger:**
    - a clip into steel targets 2·d (errs long);
    - `n * r.count` for multi-screw clips;
    - clip tap thread length equals its drill depth;
    - untested paths: extrusion access holes and contacts;
    - W1's "contacts not listed" footer;
    - an end-on carriage counted as guided;
    - `LIMITS` omits belts;
    - blockers read from the first position only;
    - `propose` with no targets;
    - the default `at=` drops "as placed";
    - the `fitted:` lists in the check's own message;
    - `records_of` matching by prefix;
    - `Part` constructor keyword types;
    - a hole's `for` column joined across alike instances by clip order (an approximation).
