# X1: Exploded views

**Status:** approved by Daniel 2026-10-24 ("Do explodes"). Thread: "Motion animation and exploded views". OCCT IDs 090–099 reserved; none used (the next free ID stays 070).

## Why

An exploded view is how a builder reads an assembly: each part pulled off along the way it goes on, numbered in the order it is fitted. aicad already knows both. F1's build order plans every assembly's children by greedy disassembly, and each step records the straight way the part comes off and how far it travels to clear what remains (`kernel.states.Off.direction`, `.travel`). X1 draws that: `aicad render --explode` moves each part out along its own verified way off, nested through the sub-assemblies, and numbers it with its build step.

It also carries one speed fix found while measuring what a pose change costs for the later animation work (`/mnt/project-files/explode/pose-cost.md`): the CNC lints are recomputed on every warm build although they read only the cached local body.

## Principles

1. **Every offset comes from a verified step.** A part moves along the direction its build-order step verified, never a guessed radial one. A part with no verified step does not move, and the picture says so.
2. **Deterministic.** The same build and factor give byte-identical PNGs, as `render` does now. `explode=0` without `steps` gives the same bytes as no explode (with `steps`, the legend says `no moved parts to number`).
3. **No new geometry.** Exploding moves cached bodies and draws nothing new. The overlap report runs a boolean common on each moved pair whose boxes meet (about 0.2s on the router), and the build order also records supports, extent and passes. Otherwise it adds only the build order's own cost, which the check cache replays.

## What is there

- `kernel/render.py`: `render(result, ...)` draws `_bodies(built)`, a list of `(Built, TaggedShape)` in world coordinates. `_print_bodies` already shows a body moved before drawing (`kernel.ops.moved`). Markers and a legend panel exist (`labels`).
- `kernel/build_order.py`: `Plan`/`Step`, stored as plain data in the passing `build_order` check's `measured` (`_plain_plan`, read back by `orders_of`). `Step.way` is words only. `try_off` has the `_Off` record with the world `direction` and the `travel`.
- `build_order` is deferred: `aicad export --format fab` and `aicad build --only build_order` run it, and the check cache replays an unchanged subtree's plan. The pack plans every assembly, declaring or not (`Plan.default`).
- Cables and belts are fitted last and are left out of every sweep.

## 1. The step record gains its direction and travel

`Step` gains `direction` (a unit vector in the checking assembly's axes, or `None` for a part with no body or an "already off" companion) and `travel` (mm). `_plain_plan` writes them and `orders_of` reads them, with `None`/`0.0` for a record without them (an older replay). They are taken from the `_Off` record the step was verified with. Three more fields came out of the router trial (§2):

- `supports`: the earlier steps it rests on. These are a screw, rod, slide or `joint()`, a contact behind it or under it, the guide it slides on, and same-way parts whose sweep reaches it. `()` means none; None means unknown.
- `extent`: its size along its way off, in mm.
- `passes`: `(part, clear mm)` for each earlier part that its swept box meets and covers by half or more across its way.

The check message's words do not change.

## 2. The offsets (pure)

`aicad.explode` (pure: no OCP) computes the offsets from the plans:

- **One level.** For an assembly's plan, its steps in fitting order 1..n:
  - Step 1, and every co-base (supports `()`, passing nothing), stays put.
  - In fitting order, a part moves `c·u` from its carrier. The carrier is whichever of its supports (unless that one went against its own way) and same-way passed parts lies furthest along `u`.
  - `c = min(travel, extent + gap, max(gap, 0.3·size))`, with `gap = max(10mm, 3% of size)`. It is raised to `clear + gap` for each part it passes.
  - The legend keeps the true travel.

  *Changed after the router trial:* the first rule added the offset of every part removed after it in the same direction. On the router that stacked the five feet into a staircase and put the board 1m up.
- **The factor.** Every offset is multiplied by `explode` (default 1.0, `>= 0`). At 0 nothing moves.
- **Companions** (joined by `joint()` alone, `Step.companions`) move with their step's part.
- **Nesting.** A sub-assembly moves as one unit at its parent's level. Its own plan's offsets are then added within it, turned into the world by the sub-assembly's world placement. The world offset of a part is the sum down its path. `explode_depth` (default: all) stops the nesting: below that depth a sub-assembly moves whole.
- **Not moved, said so:** a child of an assembly with no passing plan (a stuck order), a step whose direction is `None`, cables and belts (hidden by default; `show_flexible=True` draws them riding with their assembly's offset, not pulled off themselves). Each is a line in the reply: `not exploded: <path> (<why>)`. The reasons are `no build order`, `build order did not pass`, `no way off`, `cable or belt` and `no build step`; with checks off, a single line says `build orders not run: checks off`. An assembly with one non-flexible child and no plan keeps that child as its base and isn't reported. At factor 0 nothing is listed.

## 3. Render

`render(..., explode=None|float, explode_depth=None, steps=False)`:

- the bodies are moved by their world offsets (`kernel.ops.moved`) before the scene is made. The views fit what they show, so the picture grows to hold the exploded parts;
- `steps=True` puts a numbered marker on each moved part and a legend listing `N  <part>  <way off>`, reusing the label markers and legend panel. The numbers are `build-order.md`'s: one run across every plan, sub-assemblies first (`exploded.number_steps`, shared with the fab pack; the first design numbered each level `2.3`, which the after-probe couldn't map to the pack). Every step number has a line: a part that stays reads `N  <part>  stays (base)`. A `--part` picture of a subtree whose global numbers aren't known numbers its own steps from 1 and says so;
- **Refused** (`bad-render-args`), all before any build order runs:
  - `explode` with `section` or `print_pose`;
  - `highlight` when explode ≠ 0;
  - `steps` with `labels`;
  - `explode_depth`, `steps` or `show_flexible` without `explode`.
- **Overlaps:** pairs drawn overlapping that didn't overlap as built are listed (`overlaps in the exploded view: a / b`), not moved apart. A pair whose boolean fails reads `overlap not checked`. Failed build orders are listed as `build_orders_failed`.

Where the plans come from: the result's passing `build_order` checks (`orders_of`). When the build ran none, the render action (CLI, MCP, worker) runs them after the build, through the check cache, so a fab-packed model replays at no cost. `kernel.render.render` takes `plans=` and never runs one. `--checks` runs every check plus the orders; `--no-checks` runs none. A build whose plans fail is drawn with what passed, and the reply lists the rest.

## 4. The command and the MCP tool

- `aicad render TARGET --explode [FACTOR] [--explode-depth N] [--steps] [--show-flexible]`, files `<part>-explode-<view>.png`.
- The MCP `render` tool gains `explode`, `explode_depth`, `steps` and `show_flexible`.
- `aicad export --format fab` writes `explode-iso.png` (with steps) beside the build order, so the pack's numbered steps have a picture.
- Help text: a new `aicad help render` topic (also `aicad://reference/render`) says what exploding reads and what it doesn't move.
- The pack's picture is 1600×1200. Its step numbers are `build-order.md`'s, and its not-exploded and overlap lines go into the pack.

## 5. The CNC lint cache

The CNC lints (`kernel.cnc_lints.findings`) read only a node's local body, its features and the profile fields they read. Their findings are stored with the part's cache entry, under a key of the part key plus those profile fields, and replayed on a hit. A warm router render should drop by about the 3.6s `cnc-hole-depth` took (measured: about 10s → 6s). The replayed diagnostics are identical, sources and flags included, which a test asserts against a cold run.

## 6. Sequencing and size

Six tasks:

1. `Step.direction`/`travel` recorded and replayed (§1).
2. `aicad.explode`, the pure offsets, with Hypothesis fuzz tests (§2).
3. `render(explode=...)`, the moved bodies and the not-exploded list (§3).
4. `steps=True`, the markers and legend (§3).
5. CLI, MCP, the fab pack's picture and help (§4).
6. The CNC lint cache (§5).

**Build time budget:** a plain `aicad build` gains nothing (no explode work runs). A fab pack gains one render, at most 5s.

## 7. Fuzz tests (`ci` and `fuzz` profiles)

- `explode=0` gives zero offsets, and render bytes identical to no explode.
- Offsets scale linearly with the factor.
- The first-fitted part of each level never moves; every moved part's offset has a non-negative component along its own way off.
- A part's offset along its way is at least its carrier's plus its own `c` (d_b ≥ d_a + c_b); with no carrier it is exactly `c`. Parts on the base alone sit level.
- Offsets are deterministic over a shuffled input order of the same plans.
- The lint cache: replayed findings equal cold findings over random hole layouts on a plate.

## 8. Showcase

`examples/router`: `aicad render parts/router.py --explode --steps --views iso,from-x-y+z` at the baseline pose. The close-out's router render includes it.

## 9. Out of scope

- Animated explodes and pose sequences (the next milestone; see `pose-cost.md`).
- Screws drawn exploded along their axes. Screws are inferred by the connection graph and have no bodies.
- Bent or multi-segment ways off: the build order's moves are straight.
- Trails (the dashed lines from a part to where it came from). A carry-over.

## 10. Success criteria

- The router's exploded iso shows every made and bought part moved along its build step's way off, and nothing overlaps that didn't overlap as built, or the overlap is reported (the router: two, across levels).
- `explode=0` byte-identical to a plain render (test).
- The full suite green; the new fuzz tests pass under `--hypothesis-profile=fuzz`.
- A warm router render at a new pose is at least 3s faster than at baseline `ea04983`, measured the same way.
- A fresh-agent after-probe: given "show me how the router's Z axis goes together", the agent finds and uses `--explode --steps` without reading the source.

## Decisions

1. Offsets come from the verified build order only (Principle 1), no radial fallback. *Why:* a guessed direction can pass a part through another, which is the kind of mismatch this project keeps visible.
2. Cables and belts are hidden by default in an exploded view. *Why:* they are fitted last and flexible; drawn rigid in place they'd span the gaps and read as wrong.

## Outcome

X1 is done: `aicad render TARGET --explode [FACTOR] --steps` and `fab/explode-iso.png`.

**What landed** (PR #10):
- **`build_order`'s `Step`** records the way off (`direction`), `travel`, `supports`, `extent` and `passes` as plain data, and the check cache replays them.
- **`aicad.explode`**, pure:
  - The first-fitted part and the co-bases stay put.
  - A part moves `c·u` from its carrier: the furthest along its way of what it rests on and of the same-way parts it passes.
  - `c` is the travel cut to the part's extent plus a gap and to 0.3 of the assembly's size, and raised to clear what it passes.
- **`kernel.exploded`:**
  - adapts the `Built` tree;
  - numbers steps with `number_steps`, shared with `build-order.md`;
  - moves the bodies;
  - reports `not exploded`, `overlaps in the exploded view` and `overlap not checked`.
- **`render(explode=, explode_depth=, steps=, show_flexible=, plans=)`**, with refusals checked before any build order runs. It's on the CLI, the MCP `render` tool, the fab pack (`explode-iso.png`, with its reports in the pack's README) and `aicad help render` (`aicad://reference/render`).
- **The CNC lint findings** are cached beside each part's body, keyed on the part key, its path, its effective shop and material, and the lint profile fields. They are replayed through face indices.

**What changed from the spec:** the riding rule. The first rule summed every same-direction part, which stacked the router's feet into a staircase and put its board 1m up. The rule above came out of three router trials, and the spec's §2 records it. Numbering also changed: per-level `2.3` numbers became `build-order.md`'s numbers after the after-probe.

**Numbers** (theaiserver, Python 3.13, master `ea04983` against X1 `7f88fd7`):
- **Router cold build:** 115.8s against 117.3s. A plain build gains nothing, as budgeted. Re-measured after the rebase onto W3 (master `91d4ff7` against X1 `5f07698`, alternating, fresh caches): a median of 116.4s against 116.1s (-0.2%), the same 647 checks on all four builds.
- **`--only build_order`:** 70.5s against 70.7s.
- **Fab export:** 182.2s against 183.5s, one more file, and 68 steps verified on both.
- **Warm renders:** the 4-view plain render takes 3.8s; `--explode --steps` with two views takes 3.5s.
- **The CNC lint cache:** a warm router render at a new pose went from about 10.4s to 6.4s in the cloud container, and `lint.cnc-hole-depth` from 3.6s to 0.01s.
- **The router's exploded view:**
  - seven cables are listed as not exploded;
  - two overlaps are reported: `left / x.screw` (across levels) and `x.bk / x.plate` (the plate carried sideways over the block).

**The after-probe** (`docs/superpowers/practice/x1-probe-after/COMPARISON.md`):
- **Baseline (master):** 60 calls and $3.54. The agent hand-built the explode by subclassing the stages and diffing 34 highlight renders.
- **After:** 34 calls and $1.19. The agent found `render --explode` on its first search.
- Its numbering and missing-step complaints were fixed before merge.

**The suite:** at `5f07698` (rebased onto master `91d4ff7`, on theaiserver with `-n auto --dist loadfile --record-deps`): 14,286 passed, 9 skipped, 0 failed, in 9m54s. The refreshed `tests/deps.json.gz` is committed. At `7f88fd7`, before the rebase, 11 tests failed: 9 on the render action's missing explode keys, plus the cache's unkeyed list and the guide's resource list. All were fixed in the suite-fix commit.

**Not used:** OCCT IDs 090–099. No OpenCascade misbehaviour was met, so the next free ID stays 070.

**Carry-overs:**
- **Unresolved overlaps:** the two router overlaps are reported, not resolved. They need a pass across levels after the offsets are computed.
- **Screws in the legend:** the legend has none. The pack's `build-order.md` has them, so `--steps` could print each step's screws and notes.
- **View choice:** a view picked to show the most steps, or one picture per sub-assembly. The default views hide 5–9 of Z's 18 steps.
- **Cables and belts:** they are hidden, and they get no step picture.
- **Exploded screws:** screws drawn exploded along their axes. They have no bodies today.
- **Trails:** dashed lines from each part back to its seat.
- **Two gaps in "every step has a legend line":** a one-step sub-plan drawn as one unit, and a step that fits a part and a sub-assembly together.
- **Build-order realism** (F1's): both probe agents flagged these.
  - Ball nuts are fitted after their screws; they ship on them.
  - Carriages are slid onto bare rails.
  - The gantry stands free and tips over, because "what remains held up" is unchecked.
  - The feet go down before the base.
  - The Z gas strut has no step.
- **Animation (the next milestone):** see `/mnt/project-files/explode/pose-cost.md`. A frame needs no checks. Tessellate once, then move the meshes, at about 1s a frame.
