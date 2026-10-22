# R2: the tool tip's stiffness, and a router you can build — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove the router stiff enough and buildable: `mech.tip_ok` holds the cutter's tip against the work over the machine's poses as a loop of banded springs and beams (guides, drives, the cutter, joints that bend, plates), passing, failing, or straddling with the terms that decide it and their fixes; `holds` reads carriages and ball screws instead of passing 0mm; `reach(without=)` verifies each build state; CNC lints read the machined parts' holes and shapes. `examples/router` takes the move `tip_ok` names, and a deliberately weak router fails.

**Architecture:** The frame solver (`aicad.structure.frame`) gains a `Spring` element, strain-energy shares, free motions judged with every spring stiff and an absolute "driven" test, and `Linear`, a reduced solver factored once per pose and band end. The catalogue springs and their bands are pure (`aicad.structure.springs`, `joint_springs`, `member_bands`, `tip_data`); the kernel finds the loop between the tip and the work in the connection graph (`aicad.kernel.tip`), places the springs, solves and reports (`kernel.tip_report`). The build states (`kernel.states`) and the CNC lints (`kernel.cnc_lints` from features, `kernel.cnc_brep` from the B-rep, thresholds in pure `aicad.cnc_rules`) share no code with the stiffness track.

**Tech Stack:** Python 3.14, numpy (pure layers: no scipy), build123d 0.13 / OCP 8.0.1 (kernel only: `BRepExtrema_DistShapeShape`, `BRepAlgoAPI_Common`/`Cut`, `IntCurvesFace_ShapeIntersector`, `BRepClass_FaceClassifier`, `BRepOffsetAPI_MakeOffset` guarded), the aicad CLI and MCP server, pytest and Hypothesis (`tests/conftest.py`'s `ci` and `fuzz` profiles).

**Spec:** `docs/superpowers/specs/2026-10-13-aicad-r2-router-stiffness-design.md` (binding; approved 2026-10-14, the user: "go for it"; amended after the feasibility study, commit `d5d9dd7f`). The feasibility study: `docs/superpowers/research/research_notes/Router stiffness and machining rules/r2_feasibility.md` and `r2_feasibility/`. The research: `docs/superpowers/research/reports/Router stiffness and machining rules.md` and its notes. R1, W1, W2: their specs, Outcomes and plans' Decisions.

## Measured while planning (2026-10-14, OCCT 8.0.1, master at `d5d9dd7f`)

Two prototypes, one commit per task, **every task of this plan except Task 13 run there as written here**, each task's tests passing at its own commit: the stiffness track (Tasks 1 to 8) and the help (Task 12) on branch `r2-proto` (worktree `.claude/worktrees/r2-proto`, head `253269ea`, left unmerged), the buildability track (Tasks 9 to 11) on `r2-proto-b` (`ec6636cc`) and then cherry-picked onto `r2-proto` after Task 8 (`b2610c4a`, `541ba234`, `d74a15f9`; the conflicts were counts and lists, resolved as each task's note says). Each code block and diff below is `r2-proto`'s.

1. **The budget.** The router's cold build (`cd examples/router && rm -rf .aicad && aicad build parts/router.py --no-skills --brief`, each from a clean copy of the example, back to back, master then the prototype, twice, load 2.1 to 2.8): master **56.4 and 56.9s** (318 checks), the prototype **75.6 and 75.8s** (332 checks, 67 infos): **+19s**. Of that, the two `tip_ok` checks about 10.5s each less what the shorter cutter saves elsewhere, the 12 carriage-screw states about 2.4s, the CNC lints 1.2 to 1.9s. The budget (spec §11.3, "at most 60s"): **at most 30s over master's, back to back** (Decision 15). An earlier pair under load 5 read master 73.9s against 64.7s for the buildability track alone: the machine's load swings `check.Swept` by ±10s, so measure back to back.
2. **`tip_ok` on the router** (Task 6's reduction): the loop is 460 nodes and 125 beams with its guide, drive, cutter and joint springs, reduced once to r ≈ 783 dofs; building it 5.4s, solving 9 poses x 5 band ends 0.9s (a Cholesky each, Python triangular solves), the report's solves (shares, deciding terms, break-evens, the first mode) the rest: about 10.5s a check. The members' reductions are cached per band end (`loop.reduced`): without the cache the report alone took 14s.
3. **The router's tip at 30N against 0.1mm** (Task 8): with the #201 (45.5mm out), X 43 to 161µm and Y 44 to 110µm straddle, the cutter (21.8 to 81.9µm) first in both and deciding them; Z 20 to 59µm passes. The hand budget (spec §1's table, the feasibility study): X 32.7 to 140.1, Y 35.8 to 106.9, Z 18.4 to 45.7µm. The model lands 10 to 30% softer, the plate band and the bounded feet the difference. With the Onsrud 63-620 (32.8mm out, x0.375 the term: 7.6 to 30.7µm): X 29 to 110µm still straddles (the feet's joints, bounded, and the base's and the uprights' plate band decide it), Y 30 to 59 and Z 20 to 59µm pass. At the aluminium point (0.025mm at 15N) every axis straddles and the nut's play (56µm) is over the 25µm. The spindle's nose is unstated: X's stiff end holds while it is over 0.42 N/µm.
4. **`holds` along X is no longer vacuous:** the gantry with its feet on the path under the cut at the tip reads 13.6µm rigid (E1 read 6.3e-32mm), as the feasibility study's §1.1 did.
5. **The weak router** (`examples/router/variants/weak_router.py`): fails even at its stiff end along Y (879 to 893µm over the poses), Z 349µm, the top term `x.bed` (the 4040's torsion: "twin beams, or a closed section"), each single bracket a friction pivot, the first mode's upper bound 22.3Hz (under 30). Z on two rails: 873µm (the beam still decides). The router: 30µm. The test module's five builds (each `only=` its check) take about 70s.
6. **The nut** (Hiwin M39, each maker's K paired with its own C: Decision 1): the SFU1204's nut 39.05 N/µm at its soft end and 46.84 at its stiff end at 30N (R2 fix B, T2 I1: Hiwin's K 182 N/µm at Hiwin's C 5.59kN, TBI's 255 at TBI's 8.85kN; this plan first read 53.93, the catalogue K at another maker's C), not the spec's 33.4–53.9 (which paired one maker's K with another's C).
7. **What broke on the way and was fixed in its task** (each pinned by a test there):
   - a soft spring's relative cut: with E1's `SINGULAR` a 1 N/mm spring beside a 1e3x stiffer beam reads singular (Task 1's `test_a_soft_spring_is_not_a_mechanism`);
   - a pre-filter that grounded a load's spares broke the plotter's weight case: replaced by a post-check (Task 2);
   - `carry`'s moment-keeping split broke the plotter's rod-spin mechanism: kept only where every holder link is screwed (Task 2, Decision 2);
   - the spindle was free along and about its axis (a touch tie holds radially only): touches and press fits are rigid 6-dof ties on the loop (Task 6);
   - a bounded joint's soft end (pinned) made the router a mechanism: bounded joints are rigid within their band and pinned only in the outer bound, a near-mechanism there found by negative energies (Task 6, Decision 4);
   - plates misclassified as stubby blocks: stubby is longest under 2x shortest (Task 6);
   - an edge-held plate rule read the joints' centroids wrong: dropped, every plate-like member banded (Decision 5);
   - the weak router in `parts/` failed `aicad test` on the example by design: moved to `variants/` (Decision 6);
   - an `allow("play-exceeds")` suppressed nothing (only a check's first warning becomes its diagnostic): one `stiffness-straddles` allow carries both reasons (Decision 9);
   - Hypothesis found Task 1's fuzz tolerances too tight across stiffness ratios near 1e10 (rounding to about 1e-5 relative): tolerances 1e-5, ranges narrowed.
8. **The buildability track** (Tasks 9 to 11, the notes kept with them): the 12 carriage-screw states pass on the router at both its built and moved poses, verifying Y's spoilboard off (its 4 M5 and the clamp grid's 36 M6 reached, +z 17mm), X's Z stage off at either end of Z's travel (+z 145mm), Z's two caps and the spindle off (the cutter with it); the router's CNC findings before their fixes: 36 `cnc-tap-depth` (every blind tap drilled to its thread's end), 25 `short-engagement` (1.1 to 1.84·d), the base's 0.076mm wall (an error) and ten 0.5mm floors under tap groups; after: 67 infos, every warning fixed or allowed with its reason. The B-rep readers: every pocket width, wall and corner of the study's 40 fixtures right; 1.38 to 2.07s on the router's 20 machined bodies (the study's readers took 16s).
9. **The fuzz runs** (`--hypothesis-profile=fuzz`): Tasks 9 to 11's files, 1000 examples each: no falsifying example (states 8.5 minutes, features 20s, B-rep 90s). Tasks 1 to 8 and 12 under `ci` only; the close runs all of them under `fuzz`.
10. **Integration:** cherry-picking Tasks 9 to 11 onto Task 8 conflicted only on counts (the router's 320 + 12 = 332 checks), lists (`diagnostics.ALLOWABLE`, `tests/test_router.py`'s `ALLOWED`) and the router docstring's paragraphs; the integrated tests then passed together (608 in the light files, 45 in the router, weak-router and tip files; Task 12 after), the router's 22 + 4 tests in 4.5 minutes.

## Decisions made while planning

Where the spec is silent, or conflicts with the code or with what was measured, this plan decides. Each keeps the spec's principles. The buildability track's are B1 to B33 below.

*The stiffness track (Tasks 1 to 8)*

1. **The nut pairs each maker's K with its own C** (Hiwin M39 at Hiwin's C; the stiff catalogue K, TBI's 255 N/µm, at TBI's own 8.85kN: R2 fix B, T2 I1, where this plan first read it at 5.8kN for 53.93): 39.05 and 46.84 N/µm at 30N, not the spec's text "33.4–53.9" (Measured 6). The spec's §1 numbers are restated in its Outcome.
2. **`carry` keeps a split load's moment only through screwed holder links** (the least-wrench split, moment weight 10/spread); otherwise E1's equal shares (Measured 7: the plotter's rods spin about a press fit).
3. **`slips` warns** (μ 0.2 is a placeholder: the research's worked example, no sourced friction for bare or anodised 6061); it fails once a coefficient is fetched (a carry-over).
4. **An unclassified ("bounded") joint is rigid within its band**, pinned (E1's row free about its line) only in the outer pinned bound, where a near-mechanism is said, not solved through. The spec's "bounded rigid to pinned" as the band made the router a mechanism at its soft end (Measured 7); the deciding-terms swing still prices it (rigid against pinned), grouped by part-class pair ("the Base–FootBracket joints").
5. **Every plate-like member is banded**, the uprights too (x0.284 to x2 in plane, x3 out): an edge-held rule from the joints' centroids misread them.
6. **The weak router lives in `examples/router/variants/`**, not `parts/` (the spec's path): it fails by design and `aicad test` builds every file in `parts/`.
7. **The design-move test is weak → Z on two rails → the router** (each lowering Y's stiff end). The spec's one-at-a-time moves (a joining plate or second bracket at each corner, then twin beams 100mm apart) need two more variants built from the weak router's parts: a carry-over. The help's worked example names the moves.
8. **`holds` along X with the feet on the path is pinned by a test variant**, not added to the example's checks (it would cost a frame solve per build for a reading `tip_ok` supersedes).
9. **A `tip_ok`'s secondary warnings are message lines.** Only a check's first warning becomes its diagnostic, so `play-exceeds` beside a straddle cannot be allowed on its own; the order is `stiffness-straddles` first, and the router's one allow names both reasons.
10. **Torques come from the same checks():** a `screw_fits(torque=)` naming the joint's screws, else `tip_ok(torque=)`; the check cache keys `TipOk` with its sibling `ScrewFits`' torques (`check_cache._siblings`).
11. **A joint's translations are `RIGID` springs** (REF_FORCE: about 0.1µm on the router), not ties, so a joint's band carries its rotations alone and the reduction keeps one form.
12. **Touches and press fits on the loop are rigid 6-dof ties** (a spindle in its clamp, a cutter in its collet), not E1's radial ties.
13. **The router's default end mill is the Onsrud 63-620** (tip_ok's move); the #201's "before" is pinned by tests through a subclass (`end_mill = C3D_201`). Its lighter, shorter body moves two W2 numbers (Z's weight 34.8N, the spindle cable's shortest span 76.9mm).
14. **At the aluminium point the router says "test it"**, not a stiffer foot: the feet's band decides with the plates', and only a dial settles which; the allow's reason names the test (a dial at the beam under a known side load) and the firmware's backlash compensation for the nut's play.
15. **The budget is 30s over master's cold build, back to back** (Measured 1: +19s; the spec's cap is 60s).
16. **Each band end's member reduction is cached on the loop** (`loop.reduced`), so the report's extra solves cost a Cholesky each.
17. **A `Cut` load is its in-plane resultant along x and y and its axial along z**, each in turn; a force is the same along each axis.
18. **A stubby part (its longest extent under 2x its shortest) is a rigid block on the loop** (E1's STUBBY); the spec's "bought blocks rigid" extends to it.
19. **The report's deciding terms are found by each term's own swing** (its band ends with the others at their centre), the bounded joints grouped by part-class pair, each with its fix and test from `tip_data.FIXES`.

*The help (Task 12)*

20. **No 13th Check item in `building-mechanisms`** (`tests/test_skills.py` caps them at 12): the tip check folds into `drive-sizing`, beside the cutting force it uses.
21. **The help's worked example is the variants' builds**, its numbers (`stiffness_help.WORKED`) held to them within 5% by `tests/test_r2_weak_router.py`.

*The buildability track (Tasks 9 to 11), from its prototype's notes*

B1. **The straight sweep is conservative advancement on facing faces, not a swept solid.** `BRepPrimAPI_MakePrism` refuses a solid ("Solids are not Processed") and a prism of a cylindrical face swept across its axis is invalid with volume 0, so a swept volume per face is unusable for round parts. A moving body first enters an obstacle only where a face facing the motion meets one facing back: the distance between those face sets (`BRepExtrema_DistShapeShape`) is how far it moves clear; where they touch it steps 0.5mm and cuts (`BRepAlgoAPI_Common`), an overlap growing past 1e-3mm³ blocking. A collision shallower than 0.5mm between two bodies both thinner than 0.5mm along the motion could be missed (stated in `kernel.states`' docstring).
B2. **Travel = the movers' box extent along the direction + 5mm** (the spec's "own extent plus 5mm"; errs long).
B3. **The six axes are tried +z, +x, −x, +y, −y, −z** in the checking node's axes, after the screws' axes and the contacts' normals.
B4. **Companions:** a remaining unit jointed to one coming off and linked to nothing else that remains comes off with it (the cutter with the spindle), and the clips hosted on any unit coming off.
B5. **Cables are left out of every sweep**, as `reach(cables=False)` leaves them out of the tool's way; drag chains and clips stay in the way.
B6. **Proposals take the shallowest nameable part that holds no target** for each unit in the way, to 3 rounds, each verified before it is printed, and come **last** among a failure's fixes (`tests/reach/test_reach.py` pins the access hole first).
B7. **Z's state is the caps and the spindle**, though only the caps stand over Z's screws: the spec's build order.
B8. **Fastening screws are reached at the check's own position(s)** with their own tool held straight; one blocked by a unit of the part itself names it and offers no proposal.
B9. **The plotter has no `without=` to migrate** (the spec's "cover" was the plotter after-probe's own project); E1's and A1's `without=` tests pass unchanged, now verified.
B10. **The pass words** append "verified: ... (straight lines only, rigid parts, no flexing covers)" to today's message; no existing word moves.
B11. **`out=` takes a dict** `{part: direction}` in the checking assembly's axes, each part one `without=` lists, else `bad-check-args`.
B12. **`cnc-hole-depth` is a gradient:** 4 to 10 x an info, past 10 x a warning, past 40 x an error (the spec's cell reads both ways; a warning at 4 x would make the router's 6.4 x coupler channels an allow); under shop "self" past 4 x errs.
B13. **`hole.tapped(..., thread_length=)` is new:** the thread's length from the mouth, the drill the `Holes` depth; `screw_fits` engages the thread only; a thread longer than its hole is `bad-hole`.
B14. **The error level:** a lint may be `error`; `ALLOWABLE_ERRORS` are the codes whose errors `allow` silences; every other error still stops the build.
B15. **`short-engagement` reuses W2's `ENGAGE_ALU`** (Nord-Lock 2·d), naming the stock screw that engages 2·d, else the deeper tap.
B16. **The router allows `short-engagement`** (25 joints at 1.1 to 1.9·d; `lib/stage.py`'s `SHORT_ENGAGEMENT`); only the thrust path (the BK10's and BF10's M6, M6x40 in a 13mm thread) is fixed to 2·d; the taps are fixed, `tap(screw, thread)` drilling 0.5·D past each thread.
B17. **The CNC findings are made once per node** (`kernel.cnc_lints.findings`, memoised), each code filtering them.
B18. **A shop is a part attribute** (`shop = "self"`, inherited), `[cnc] shop` the project's.
B19. **`[cnc] cutter` is the cutter's diameter**, read by the corner rule.
B20. **One read per body** (`cnc_brep.read`): faces with kind, normal, axis, concavity, box, hole flag and tap growth; adjacency by exploring each face (OCCT's ancestor map was 4ms a lookup from Python).
B21. **No `MakeOffset`, no shapely, no `MakePrism`**: a pocket's air is a `Common` with a plane and a `Cut` of a frame face made on the plane's own axes.
B22. **A pocket with no facing walls is measured by its largest inscribed circle**, and the width is always the least of double normals, own diameters and that circle.
B23. **An open cavity with no two walls facing is a step, not a pocket.**
B24. **Corners need reach along their axis.**
B25. **Hole faces are never corners, pocket walls, chord ends or undercuts**; they stay in the thin-wall reader, a tap grown to its major diameter only where the chord leaves it radially.
B26. **The pocket lint asks only whether the width is under depth/4** (pockets 4.6s → 0.29s).
B27. **One diagnostic per code and set of features**, its worst reading and the count.
B28. **`cnc-stock`** for metal only, on Gleich C250's grid, past 30mm rolled 6082.
B29. **`cnc-acute-edge` built** (an info under 45°, a design choice).
B30. **`rail-datum` is a tree lint over contacts**; two rails on one plane halve the flatness. **OCCT-056 is not filed:** the spec reserved it for a prism of a planar face along its own plane (zero volume, called valid), which no reader makes; the next free ID stays OCCT-056.
B31. **Errors allowable:** `cnc-inside-corner` (sharp), `cnc-pocket-depth` (under shop "self" only), `cnc-thin-wall`, `cnc-undercut`, with the three feature lints.
B32. **The router's back right foot moves 3mm along y** (266, 253) off the base's 0.076mm wall; its moved pose's foot reads 7.95kg (was 7.97).
B33. **The spoilboard says `shop = "self"`** (the spec's example); it has no finding even so.

## File structure

- **Pure, new:**
  - `src/aicad/structure/springs.py`: `Band`, the guide, drive, cutter and nose springs and their sources (Tasks 2, 3).
  - `src/aicad/structure/joint_springs.py`: face to face, the T-slot rows, bounded joints (Task 4).
  - `src/aicad/structure/member_bands.py`: the plate and It bands (Task 5).
  - `src/aicad/kits/mech/tip.py`: `tip_ok`, `TipOk`, `TARGETS` (Task 6).
  - `src/aicad/structure/tip_data.py`: the report's sources, the accuracy line, the fixes (Task 7).
  - `src/aicad/cnc_rules.py`: the CNC thresholds (Tasks 10, 11).
  - `src/aicad/structure/stiffness_help.py`: `aicad help stiffness` (Task 12).
- **Pure, modified:** `src/aicad/structure/frame.py` (Tasks 1, 6); `src/aicad/parts/linear.py` (Task 2); `parts/tools.py`, `parts/tool_data.py`, `parts/motors.py`, `core/units.py`, `__init__.py` (Task 3); `checks.py`, `structure/joints.py` (Task 4; `Reach.out`: Task 9); `kits/mech/__init__.py`, `check_cache.py` (Task 6); `diagnostics.py` (Tasks 2, 6, 7, 9 to 11); `access.py` (Task 9); `hole/make.py`, `hole/spec.py`, `core/features.py`, `process.py`, `profile.py`, `lints.py`, `_build.py` (Tasks 10, 11); `help_pages.py`, `hole/help.py`, `parts/help.py`, `structure/help.py`, `mcp_server.py`, the two skills (Task 12).
- **Kernel, new:** `src/aicad/kernel/springs.py` (Task 2), `kernel/tip.py` (Tasks 6, 7, 8), `kernel/tip_report.py` (Task 7), `kernel/states.py` (Task 9), `kernel/cnc_lints.py` (Tasks 10, 11), `kernel/cnc_brep.py` (Task 11).
- **Kernel, modified:** `kernel/structure.py` (Tasks 1, 2, 4), `kernel/frame_model.py`, `kernel/loads.py` (Task 2), `kernel/hole_checks.py`, `kernel/connections.py` (Tasks 4, 10), `kernel/sections.py` (Task 5), `kernel/measure.py` (Task 6), `kernel/access.py` (Task 9), `kernel/lint.py` (Tasks 10, 11).
- **Examples:** `examples/router/parts/router.py` (Tasks 8 to 11), `examples/router/lib/stage.py`, `lib/router_parts.py` (Tasks 9 to 11), `examples/router/variants/weak_router.py` (Task 8).
- **OCCT:** `docs/superpowers/occt-issues.md` (OCCT-053 to 055, OCCT-048 widened) and `tests/occt/test_occt_053.py` to `_055.py` (Task 5).
- **Tests:** each task's, listed in it.
- **Docs:** main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (each task's new codes); `docs/guide/` (`examples.md`, `router.md`: Tasks 8, 9, 12; `claude-code.md`, `frame-strength.md`, `materials.md`: Task 12); the R2 spec's Outcome, the roadmap and main spec §10 (Task 13).

## Global Constraints

From the spec (its "Principles", verbatim where quoted):

- **Bands, not numbers.** Every stiffness is a band from its own sources' range (a stiff end, a centre, a soft end), with its kind (`sourced`, `given`, `derived`, `typical`, `unverified`, `placeholder`, `bounded`, `omitted`) and its source; rigid and pinned are outer bounds only. No stiffness prints without its band.
- **A straddle warns, a fail fails** (the user's decision, 2026-10-13): a band straddling its target passes with `stiffness-straddles`, naming the deciding terms, each with a fix and a test.
- **Omitted terms get break-evens,** never defaults or refusals (the spindle's nose, a motor's holding).
- **The accuracy line is printed beside the band, never multiplied into it.**
- **One solver:** `holds` and `tip_ok` share `aicad.structure.frame`; no second solver.
- **Lint thresholds only where a source gives them;** an unsourced failure only warns.
- **`without=` ordered and verified, plus `out=`;** no new `service()`.
- Out of scope (spec §10): the Ritz superelement, the warping solve, Dunkerley, validation against measured machines, `measured=` calibration, chatter, FEA, assembly-sequence planning.

Project rules:

- **Purity.** `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure`, `aicad.parts` and `aicad.cnc_rules` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`), not even inside a function. All geometry is the kernel's.
- **Sourced or labelled.** Every number a spring, a band, a rule or a lint uses is a `Source`-backed value or a `Factor` (kind `maker`, `public`, `standard`, `typical`), its URL where it has one; an assumed value's note begins "assumed:"; a check's record names the source of every value it rests on. A task that finds a value missing from the research stops and reports it rather than inventing one.
- **Messages name a fix that works.** Every refusal, failure and warning says what to do: the argument to give (`Spindle(..., stiffness=)`, `out=`, a drive, a target), the part to change, the test to run.
- **Values in messages.** No `!r` of a value in a model-layer message: `value_text` for a value of unknown kind, a Quantity's own `str()`; the kernel formats µm and N/µm with its own helpers.
- **Errors.** Every refusal is an `AicadError` with a code, at the user's line (`caller_source()`). A new code is in `aicad.diagnostics` and in main spec §4.2 in the same commit (`tests/test_codes.py`); a new warning code is in `ALLOWABLE` and in `tests/kernel/test_m2d_lints.py`'s pinned set.
- **The check cache.** Every check a task adds is keyed by `check_cache.py` (its node's subtree holds everything it reads, plus `_siblings` for a sibling declaration it reads, as `TipOk` reads `ScrewFits`' torques) or listed there as uncached with its reason.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour gets an entry in `docs/superpowers/occt-issues.md` (R2 starts at **OCCT-053**: Task 5 takes 053 to 055; the next free is 056) with its Index row **and** a standalone pure-OCP repro test `tests/occt/test_occt_0NN.py` asserting today's wrong behaviour, in the same commit as its guard.
- **Old behaviour** is unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q -p no:randomly`, naming each test file explicitly: no globs, no braces, no directories (zsh: an unmatched glob empties the list and starts the full suite). **Check the command's file list before running it.**
  - **Never run the full suite inside a task** (about 38 minutes): the controller runs the only one, in Task 13. A task runs its own new test files plus the ones its "Files" list names.
  - **Each task commits its Hypothesis properties** under the `ci` profile (the default, about 25 examples, derandomised), each file at about 25s or less; the close runs them under `fuzz` (Task 13's list).
  - Share built routers through module-scoped fixtures: a router build with `only=` is about 30 to 60s, a cold whole build about 76s.
  - **At most two heavy processes at a time** (a test run, a build). Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `r2` (from master). Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Before Task 13, merge master into `r2` if it moved, and re-run Tasks 8 to 12's tests.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe (Task 13), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `Spring(i, j, k, frame=IDENTITY, tag=None)`; `Frame.springs`; `DRIVEN`, `REF_FORCE`, `REF_MOMENT`, `reference(k)`; `Solution.beam_energy`, `.spring_forces`, `.spring_energy`; `Linear(frame)` (`.members(beams)`, `.place(springs, at=None)`, `.solve(loads, ks=None, A=None, kept=None)`), `LinearSolution` | `aicad.structure.frame` | 1, 6 |
| `Band(stiff, centre, soft, kind, model, sources=())` (`.at(end)`), `KINDS`, `middle`, `series`, `guide(spec, preload="Z0")`, `preload_exceeded`, `clearance_softened`, `nut`, `screw_shaft`, `reflected`, `drive(screw, fixed, coupler, a, fa, *, holding=None, length=None)` | `aicad.structure.springs` | 2 |
| `cutter(spec, stickout, e=600000.0)`, `nose(stiffness)`, `FLUTE_STIFF`, `WHOLE_SOFT`, `MMC_STEPPED` | `aicad.structure.springs` | 3 |
| `Placed(...)` (`.band(fa)`), `guide_of`, `pairs_under`, `drives_on`, `guide_rating`, `drive_rating`, `GUIDE_SAFETY` | `aicad.kernel.springs` | 2 |
| `Carriage(name, *, preload="Z0")`; `Spindle(name, *, stiffness=None, bore=None)`; `Nema(..., holding=None)`; `um`; `ONSRUD_63_620`, `REGO_FIX_INSERT`, `seat_refusal` | `aicad.parts`, `aicad` | 2, 3 |
| `FaceToFace` (`.closure(mu, mv)`), `face_to_face(points, edge, d, torque_nm=None)`, `bracket(size, count=1, *, in_torsion=False)`, `bounded(words)`, `series_of`, `joining_plate`, `brace`, `BRACKET_ROWS`, `K_SCREW`, `SLIP_MU` | `aicad.structure.joint_springs` | 4 |
| `ScrewFits.torque`, `screw_fits(..., torque=None)` | `aicad.checks` | 4 |
| `MemberBand` (`.factor(which, end)`), `plate(width, depth, length)`, `torsion(j, i_min, typical)`, `STIFF`, `SOFT_IN_PLANE`, `OUT_OF_PLANE_SOFT`, `PLATE_RATIO`, `BEAM_ASPECT` | `aicad.structure.member_bands` | 5 |
| `mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name=None)`, `TipOk`, `TARGETS` | `aicad.kits.mech.tip` | 6 |
| `blocks_between`, `loop_graph`, `poses_of`, `Loop`, `LoopError`, `build_loop`, `solve_loop`, `solve_pose`, `Reading`, `measure_tip_ok`, `band_of`, `verdict`, `ENDS`, `BOUNDS`, `RIGID` | `aicad.kernel.tip` | 6, 7, 8 |
| `report(node, decl, loop, readings, profile)`, `TOP` | `aicad.kernel.tip_report` | 7 |
| `ACCURACY`, `CLASSES`, `FIRST_MODE_FLAG`, `GUIDE_PLAY`, `FIXES`, `ROSJORDET`, `LIAMN`, `LASPAS`, `MAJDA`, `KIRSANOV`, `HIWIN_PLAY` | `aicad.structure.tip_data` | 7 |
| codes `load-not-carried`, `preload-exceeded` (2); `stiffness-straddles` (6); `play-exceeds`, `low-first-mode`, `decompresses`, `slips` (7); `no-straight-escape` (9); `cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread` (10); `cnc-inside-corner`, `cnc-pocket-depth`, `cnc-thin-wall`, `cnc-undercut`, `cnc-setups`, `cnc-stock`, `cnc-acute-edge`, `rail-datum` (11) | `aicad.diagnostics` | 2 to 11 |
| `reach(holes, tool=None, room=None, *, at=None, without=None, out=None, desk=True, cables=False, name=None)`; `kernel.states` (`verify`, `Off`, `Verdict`, `CLEAR`, `STEP`, `DEPTH`); `Stage.payload()` | `aicad.access`, `aicad.kernel.states`, `examples/router/lib/stage.py` | 9 |
| `hole.tapped(screw, modelled=None, *, thread_length=None)`; `ALLOWABLE_ERRORS`; `[cnc] shop`, `cutter`; `shop = "self"`; `cnc_lints.findings` | `aicad.hole`, `aicad.diagnostics`, `aicad.profile`, `aicad.kernel.cnc_lints` | 10 |
| `cnc_brep.read`, the readers | `aicad.kernel.cnc_brep` | 11 |
| `stiffness_text()`, `TIP_EXAMPLE`, `WORKED`, `coupon_tip()`; the `stiffness` topic; `STIFFNESS_URI`; `STATES_EXAMPLE` | `aicad.structure.stiffness_help`, `aicad.help_pages`, `aicad.mcp_server` | 12 |

---

### Task 1: The spring element, strain-energy shares and an absolute mechanism test (model: most capable)

Spec §1 "The element", "Free motions", "Shares"; §8 task 1; the feasibility study §2.1. E1's frame solver (`aicad.structure.frame`) gains a `Spring` between two nodes at one point (six stiffnesses in its own rows), so a guide, a drive, a cutter or a joint can be one element. Three things change in how a solve is judged, because a spring band spans six decades (a soft joint 1e2 N/mm beside a rigid tie 1e11):
- **Free motions are classified with every spring stiff.** A soft spring is never a mechanism; E1's relative cut (`SINGULAR` of the largest diagonal) would call a 100 N/mm spring beside a 1e11 tie singular. `_free_motions` finds the null space of the stiffness with each spring's non-zero dofs replaced by the reference (`REF_FORCE` 1e6 N/mm, `REF_MOMENT` 1e12 N·mm/rad, `reference()`); a spring at zero in a row frees that row.
- **"Driven" is absolute:** a free motion is a mechanism only when the load does work on it, |Fᵀφ| over 1e-6 of |F| (`DRIVEN`), not relative to the stiffness. The feasibility study's locked-load repro (a load along a free motion's orthogonal complement) is pinned.
- **Each element's strain energy** (beams, springs) is its share of the load's work (Clapeyron): `Solution.beam_energy`, `.spring_energy`, `.spring_forces`, summing to Fᵀu/2 within solver precision. The tip report ranks terms by it (Task 7).

`Linear` is the reduced solver `tip_ok` factors per pose and band end (Task 6): Z (the ties' null space) once, A = ZᵀKmZ, the springs' rows H, and per band K = A + Hᵀdiag(k)H solved by a Jacobi-scaled Cholesky (numpy only, Python triangular solves: no scipy). One-way ties are refused (a contact's active set is `solve`'s). A spinning part's free motion is named by its turning (`kernel.structure._free_part` counts a rotation by length/2), not as a translation.

The existing monkeypatched test of `_equilibrium` (E1's three-argument form) keeps passing: `solve` calls a `balance()` helper that passes the reference only when there are springs.

**Files:**
- Modify: `src/aicad/kernel/structure.py`, `src/aicad/structure/frame.py`.
- Create (tests): `tests/structure/test_r2_springs.py`, `tests/structure/test_fuzz_r2_springs.py`.
- Tests, edited: none.
- Run also: `tests/structure/test_frame.py`, `tests/structure/test_holds.py`, `tests/structure/test_fuzz_holds.py`, `tests/structure/test_a1_sliding.py`, `tests/structure/test_members.py`, `tests/structure/test_joints.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* E1's `Frame(nodes, beams, ties)`, `Beam`, `Tie`, `solve(frame, loads)`, `Unsolved`, `_equilibrium(K, F, Z)`.
- *Produces:*
  - `aicad.structure.frame`: `Spring(i, j, k, frame=IDENTITY, tag=None)` (k a 6-tuple ≥ 0 along its frame's rows, i and j at one point; `.rows(n)`); `Frame.springs`; `DRIVEN = 1e-6`, `REF_FORCE = 1e6`, `REF_MOMENT = 1e12`; `reference(k) -> np.ndarray`; `_equilibrium(K, F, Z, Kref=None)`; `_relative`, `_free_motions(K)`, `_referenced`, `_spd_solve(K, B)`, `_members(frame) -> (Km, kept)`, `_add_springs(K, springs, ks=None)`, `_spring_reading(u, s)`.
  - `Solution.beam_energy`, `.spring_forces`, `.spring_energy`.
  - `Linear(frame)` with `.members(beams) -> (A, kept)` (added in Task 6), `.place(springs, at=None)`, `.solve(loads, ks=None, A=None, kept=None) -> LinearSolution` (`.u`, `.beam_energy`, `.spring_energy`, `.spring_forces`).

- [ ] **Step 1: Write the failing tests.**

Create `tests/structure/test_r2_springs.py`:

````python
"""R2 Task 1 (spec §1, the feasibility study §2.1): the frame's spring element against closed forms, each element's
strain energy as its share of the load's work, free motions classified with every spring stiff (a soft spring is
never a mechanism, a zero one may be), a free motion "driven" only when the load does work on it (the locked-load
repro), a spinning part named by its turning, and `Linear`, the reduced solver the tip check factors per band."""
from types import SimpleNamespace

import numpy as np
import pytest

from aicad.errors import AicadError
from aicad.structure.frame import (REF_FORCE, Beam, Frame, Linear, Spring, Tie, Unsolved, _relative, reference,
                                   solve)

E, G = 69000.0, 26000.0  # 6061, MPa
B, H = 20.0, 40.0  # a 20 x 40 bar bending in z about y
A = B * H
IY, IZ = B * H ** 3 / 12, H * B ** 3 / 12
J = 0.229 * H * B ** 3
L, P = 200.0, 30.0
KAPPA = 5 / 6


def _rot(axis: str, deg: float) -> np.ndarray:
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def cantilever(k_theta: float, shear: bool = False, rows=None):
    """A 200mm 20 x 40 bar along x on a rotational spring about world y at its root (its other dofs tied), loaded
    P along z at its tip: `(frame, fixed, loads, tip)`."""
    f = Frame()
    n0, n1, n2 = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((L, 0, 0))
    ay = KAPPA * A if shear else 0.0
    f.beams.append(Beam(n1, n2, E, G, A, IY, IZ, J, ay, ay, (0, 1, 0)))
    R = np.eye(3) if rows is None else np.asarray(rows, float)
    d = int(np.argmax(np.abs(R @ np.array([0.0, 1.0, 0.0]))))  # the row along ±y
    f.ties.append(Tie(n0, n1, tuple(map(tuple, R)), tuple(x for x in range(6) if x != 3 + d)))
    k = [0.0] * 6
    k[3 + d] = k_theta
    f.springs.append(Spring(n0, n1, tuple(k), tuple(map(tuple, R)), tag="root"))
    return f, {n0: range(6)}, {n2: np.array([0, 0, P, 0, 0, 0.0])}, n2


def closed(k_theta: float, shear: bool = False) -> tuple:
    """`(bending, shear, spring)` parts of the tip's deflection."""
    return P * L ** 3 / (3 * E * IY), (P * L / (KAPPA * G * A) if shear else 0.0), P * L ** 2 / k_theta


@pytest.mark.parametrize("k_theta", [1e5, 7e5, 2.66e6, 1e8, 1e10])  # N·mm/rad: a 2020 bracket, an MGN12H's roll
@pytest.mark.parametrize("shear", [False, True])
def test_a_cantilever_on_a_rotational_spring_is_pl3_over_3ei_plus_pl2_over_k(k_theta, shear):
    f, fixed, loads, tip = cantilever(k_theta, shear)
    sol = solve(f, fixed, loads)
    assert sol.u[tip][2] == pytest.approx(sum(closed(k_theta, shear)), rel=1e-9)
    # its moment on the spring is P·L, and its share of the work the closed form's
    assert abs(sol.spring_forces[0][4]) == pytest.approx(P * L, rel=1e-9)
    work = 0.5 * P * sol.u[tip][2]
    bend, sh, sp = closed(k_theta, shear)
    assert sol.spring_energy.sum() / work == pytest.approx(sp / (bend + sh + sp), rel=1e-8)
    assert (sol.beam_energy.sum() + sol.spring_energy.sum()) / work == pytest.approx(1.0, abs=1e-9)


def test_a_springs_rows_may_be_turned():
    R = _rot("x", 90) @ _rot("y", 30)
    f, fixed, loads, tip = cantilever(1e6, rows=R)
    assert solve(f, fixed, loads).u[tip][2] == pytest.approx(sum(closed(1e6)), rel=1e-9)


@pytest.mark.parametrize("k1, k2", [(63e3, 15e3), (1e2, 1e6), (1e6, 1e2)])  # a block, a drive; a band's ends
def test_springs_in_series_add_their_compliances(k1, k2):
    """No beam: the middle node's rotations are free and unloaded, a free motion the load does no work on."""
    f = Frame()
    g, a, c = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((0, 0, 0))
    f.springs += [Spring(g, a, (k1, 0, 0, 0, 0, 0)), Spring(a, c, (k2, 0, 0, 0, 0, 0))]
    f.ties += [Tie(g, a, held=(1, 2, 3, 4, 5)), Tie(a, c, held=(1, 2, 3, 4, 5))]
    sol = solve(f, {g: range(6)}, {c: np.array([P, 0, 0, 0, 0, 0.0])})
    assert sol.u[c][0] == pytest.approx(P * (1 / k1 + 1 / k2), rel=1e-9)


def test_a_soft_spring_is_not_a_mechanism():
    """A post a thousand times stiffer than 6061 on a 1 N·mm/rad spring (the study's real loop sat 36x above the cut
    with no springs at all, and soft catalogue springs pushed live modes under it): with springs, the free motions
    are classified on the reference (every spring stiff), and the soft spring is solved."""
    f, fixed, loads, tip = cantilever(1.0)
    for b in f.beams:
        b.E, b.G = E * 1e3, G * 1e3
    sol = solve(f, fixed, loads)
    assert sol.u[tip][2] == pytest.approx(P * L ** 2 / 1.0 + P * L ** 3 / (3 * E * 1e3 * IY), rel=1e-3)
    # the relative cut alone reads it as a mechanism
    from aicad.structure.frame import _add_springs, _members, _null, _rows

    n = len(f.nodes)
    K = _add_springs(_members(f)[0], f.springs)
    rows = [r for t in f.ties for r, _ in _rows(f, t, n)] + [np.eye(6 * n)[6 * 0 + d] for d in range(6)]
    Z = _null(np.array(rows), 6 * n)
    F = np.zeros(6 * n)
    F[6 * tip + 2] = P
    x, motion = _relative(Z.T @ K @ Z, Z.T @ F, P)
    assert motion is not None


def test_a_spring_at_zero_frees_a_motion_the_loads_drive():
    f, fixed, loads, tip = cantilever(1e6)
    f.springs[0] = Spring(f.springs[0].i, f.springs[0].j, (0.0,) * 6, tag="root")
    with pytest.raises(Unsolved) as got:
        solve(f, fixed, loads)
    mode = got.value.mode
    assert abs(mode[tip][2]) == pytest.approx(1.0)  # the tip swings down: the bar turns about y at its root


def test_a_springs_nodes_are_one_point_and_its_stiffness_six_values_none_negative():
    f, fixed, loads, tip = cantilever(1e6)
    f.springs.append(Spring(0, tip, (1.0,) * 6, tag="apart"))
    with pytest.raises(AicadError, match="acts at one point"):
        solve(f, fixed, loads)
    f, fixed, loads, tip = cantilever(1e6)
    f.springs[0] = Spring(0, 1, (1.0, -1.0, 0, 0, 0, 0), tag="neg")
    with pytest.raises(AicadError, match="none negative"):
        solve(f, fixed, loads)


def test_the_reference_stiffens_only_a_springs_non_zero_dofs():
    assert list(reference((63e3, 0, 0.5, 2e6, 0, 1e13))) == [REF_FORCE, 0.0, REF_FORCE, 1e12, 0.0, 1e13]


def _locked(offset, theta, live: bool):
    """The study's locked-load repro: a cantilever whose root is tied to the ground, the load on a node hung off the
    root by an arm (so ZᵀF is rounding: the load is locked), and a separate rod held but for its spin about its own
    axis, which the load does no work on. `live`: the control, the load on the cantilever's free end."""
    E_, G_, A_, I_, J_ = 69000.0, 26000.0, 100.0, 833.0, 1400.0
    f = Frame()
    g0, a = f.node((0, 0, 0)), f.node((0, 0, 0))
    b, c, d = f.node(tuple(offset)), f.node((0, 100.0, 0)), f.node((0, 200.0, 0))
    f.ties += [Tie(g0, a), Tie(a, b, arm=True)]
    f.beams += [Beam(a, c, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, (1, 0, 0)),
                Beam(c, d, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, (1, 0, 0))]
    ax = np.array([np.cos(theta), np.sin(theta), 0.3])
    ax /= np.linalg.norm(ax)
    p0 = np.array([300.0, 0, 50])
    r0, r1 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    g1, g2 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    other = np.cross(ax, (0, 0, 1.0))
    other /= np.linalg.norm(other)
    rows = (tuple(ax), tuple(other), tuple(np.cross(ax, other)))
    f.beams.append(Beam(r0, r1, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, tuple(other)))
    f.ties += [Tie(g1, r0, rows, (0, 1, 2, 4, 5)), Tie(g2, r1, rows, (1, 2))]  # free to spin about ax only
    node = d if live else b
    return solve(f, {g0: range(6), g1: range(6), g2: range(6)}, {node: np.array([10.0, 3.0, -7.0, 0, 0, 0])}), node


@pytest.mark.parametrize("seed", range(5))
def test_a_locked_load_is_not_a_mechanism(seed):
    """E1's relative test called the rod's unloaded spin driven in 20 of 20 such geometries (the study's c05c)."""
    rng = np.random.default_rng(seed)
    sol, node = _locked(rng.uniform(-80, 80, 3), rng.uniform(0, np.pi), live=False)
    assert np.linalg.norm(sol.u[node][:3]) < 1e-12


def test_the_locked_loads_control_moves():
    sol, node = _locked((40.0, 10.0, 5.0), 0.7, live=True)
    assert np.linalg.norm(sol.u[node][:3]) == pytest.approx(0.568, abs=1e-3)


def test_a_spinning_part_is_named_by_its_turning():
    """`_free_part` counts a node's turning at half its member's length: a screw spinning about its own axis (its
    nodes on the axis do not move) outranks a part moving by rounding."""
    from aicad.kernel.structure import _free_motion, _free_part

    mode = np.zeros((4, 6))
    mode[0, :3] = (1e-9, 0, 0)  # the rail: rounding
    mode[2, 3:] = mode[3, 3:] = (1.0, 0, 0)  # the screw: spins about x
    frame = SimpleNamespace(nodes=[(0, 0, 0), (100, 0, 0), (0, 50, 0), (300, 50, 0)])
    members = {"x.rails[0]": SimpleNamespace(nodes={0: 0, 1: 1}, length=100.0),
               "x.screw": SimpleNamespace(nodes={0: 2, 1: 3}, length=300.0)}
    model = SimpleNamespace(members=members, joints=[])
    assert _free_part(model, mode) == "x.screw"
    assert _free_motion(model, frame, mode, "rigid").startswith("x.screw is free to turn about x")


def _chain(springs_k):
    """A three-beam bar along x on rotational springs between its beams (about y), tied but for that: Linear's and
    solve's common frame."""
    f = Frame()
    nodes = [f.node((0, 0, 0))]
    x = 0.0
    for k in springs_k:
        a = f.node((x, 0, 0))
        f.ties.append(Tie(nodes[-1], a, held=(0, 1, 2, 3, 5)))
        f.springs.append(Spring(nodes[-1], a, (0, 0, 0, 0, k, 0), tag=f"k{k:g}"))
        x += 100.0
        b = f.node((x, 0, 0))
        f.beams.append(Beam(a, b, E, G, A, IY, IZ, J, KAPPA * A, KAPPA * A, (0, 1, 0)))
        nodes.append(b)
    return f, {nodes[0]: range(6)}, nodes


def test_linear_equals_solve_and_its_energies_sum_to_the_work():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    loads = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}, {nodes[2]: np.array([0, P, 0, 0, 0, 1e3])}]
    lin = Linear(f, fixed)
    got = lin.solve(loads)
    for c, load in enumerate(loads):
        want = solve(f, fixed, load)
        assert np.allclose(got.u[c], want.u, rtol=1e-9, atol=1e-9)
        assert got.beam_energy[c].sum() + got.spring_energy[c].sum() == pytest.approx(got.work[c], rel=1e-9)
        assert np.allclose(got.spring_energy[c], want.spring_energy, rtol=1e-8, atol=1e-12)


def test_linear_takes_other_stiffnesses_and_re_placed_springs():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    load = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}]
    lin = Linear(f, fixed)
    soft = [tuple(np.asarray(s.k) / 2) for s in f.springs]
    f2, _, _ = _chain([1.5e6, 5e6, 2.5e5])
    assert np.allclose(lin.solve(load, ks=soft).u[0], solve(f2, fixed, load[0]).u, rtol=1e-9, atol=1e-9)
    # softening a spring never stiffens the tip
    assert lin.solve(load, ks=soft).u[0][nodes[-1]][2] > lin.solve(load).u[0][nodes[-1]][2]
    lin.place(f2.springs)
    assert np.allclose(lin.solve(load).u[0], solve(f2, fixed, load[0]).u, rtol=1e-9, atol=1e-9)


def test_linear_refuses_one_way_ties_and_names_a_mechanism_the_loads_drive():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    lin = Linear(f, fixed)
    with pytest.raises(Unsolved):
        lin.solve([{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}], ks=[(0.0,) * 6] * 3)
    # a load the free motion does no work on (along the bar) solves
    got = lin.solve([{nodes[-1]: np.array([P, 0, 0, 0, 0, 0.0])}], ks=[(0.0,) * 6] * 3)
    assert got.u[0][nodes[-1]][0] == pytest.approx(P * 300 / (E * A), rel=1e-9)
    f.ties.append(Tie(f.springs[1].i, f.springs[1].j, held=(0,), one_way=True))
    with pytest.raises(AicadError, match="no one-way ties"):
        Linear(f, fixed)


def test_the_lever_reproduces_rosjordet_and_hovlands_three_stiffnesses():
    """MIC 40(1) 2019 Eqs. 4-6 (spec §11.1 "The lever"): the ATI Omega160's Ks 7e7, 7e7, 1.2e8 N/m and Kθ 3.3e5,
    3.3e5, 5.2e5 N·m/rad as one spring at the sensor, the tool on a rigid arm (0, Lz, Ly) from it in the sensor's
    axes (Fig. 14: Lz 241.8mm, Ly 267.8mm; the tool's y is the sensor's z): 2.907, 5.391 and 4.318 N/µm."""
    f = Frame()
    n0, n1 = f.node((0, 0, 0)), f.node((0, 0, 0))
    n2 = f.node((0, 241.8, 267.8))
    f.springs.append(Spring(n0, n1, (7e4, 7e4, 1.2e5, 3.3e8, 3.3e8, 5.2e8), tag="sensor"))
    f.ties.append(Tie(n1, n2, arm=True))
    for along, want in ((0, 2.907), (2, 5.391), (1, 4.318)):  # the tool's x, y, z
        load = np.zeros(6)
        load[along] = 1000.0
        sol = solve(f, {n0: range(6)}, {n2: load})
        assert 1000.0 / sol.u[n2][along] / 1000 == pytest.approx(want, abs=0.0005), along
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/structure/test_r2_springs.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'Spring' from 'aicad.structure.frame'` at collection, for both files.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `src/aicad/kernel/structure.py`:

````diff
@@ -607,10 +607,13 @@ def _turned(model, frame, sol) -> list:
 
 
 def _free_part(model, mode) -> str:
-    """The path part that moves most in a free motion."""
+    """The path part that moves most in a free motion, its turning counted at half its length (R2: a screw spinning
+    about its own axis moves none of its nodes, and the part named was rounding's: the feasibility study's "x.rails[0]
+    is free to turn about z")."""
     best, found = -1.0, ""
     for name, m in model.members.items():
-        amp = max(float(np.linalg.norm(mode[k][:3])) for k in m.nodes.values())
+        amp = max(max(float(np.linalg.norm(mode[k][:3])), float(np.linalg.norm(mode[k][3:])) * m.length / 2)
+                  for k in m.nodes.values())
         if amp > best:
             best, found = amp, name
     return found
````

Modify `src/aicad/structure/frame.py`:

````diff
@@ -4,7 +4,11 @@ nodes; rigid arms, joints and contacts as constraints between nodes, eliminated
 plotter's frame unsolvable at a residual of 3%); one-way contacts by a primal active set (E1 Fix A: the contacts
 engaged and released one at a time, each step stopped where a released contact closes again, until every engaged
 contact presses and every released one stands open); a free motion the loads drive is a mechanism (`Unsolved`, the
-motion they drive), one they do no work on is left where it is. Units N, mm, MPa (N/mm²), rad. Pure: numpy only."""
+motion they drive), one they do no work on is left where it is. R2 (spec §1): springs between nodes at one point
+(`Spring`: a carriage on its rail, a drive, a joint that bends), each element's strain energy (its share of the
+load's work), the free motions of a frame with springs classified once with every spring stiff (`REF_FORCE`,
+`REF_MOMENT`), and `Linear`, a frame with no one-way ties reduced once and solved for many springs' stiffnesses and
+loads (the tip check's bands and poses). Units N, mm, MPa (N/mm²), rad. Pure: numpy only."""
 from dataclasses import dataclass, field
 
 import numpy as np
@@ -19,6 +23,17 @@ NO_LENGTH = 1e-9
 # a contact's force or a step's closing this small against the loads or the motion is rounding (patches tied at their
 # corners make redundant ties, whose least-squares forces carry the solver's noise)
 ROUNDING = 1e-6
+# R2 (spec §1): a free motion is driven when the load's work on it is over this share of the load itself (its size,
+# not the largest generalised force: with a load locked to the ground by ties alone, every generalised force is
+# rounding, and a relative test called a rod's unloaded spin driven: the feasibility study's locked-load repro)
+DRIVEN = 1e-6
+# R2: a spring's reference stiffness, the free motions of a frame with springs classified once with each spring's
+# non-zero dofs at least this stiff (design choices, about a thousand times a catalogue block's 63 N/µm and a
+# member's EI/L): a soft spring then never reads as a mechanism (the study: at 0.1 N/µm the router's loop showed 2-3
+# spurious free motions under the relative cut), and a free motion of the reference is one of every band
+REF_FORCE = 1e6  # N/mm (1000 N/µm)
+REF_MOMENT = 1e12  # N·mm/rad
+IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
 
 
 @dataclass
@@ -56,11 +71,35 @@ class Tie:
     tag: object = None
 
 
+@dataclass
+class Spring:
+    """R2 (spec §1): a stiffness between nodes `i` and `j` at one point (within `AT_ONE_POINT`, as a joint's tie):
+    `k` (6,) along `frame`'s rows (0, 1, 2: N/mm) and about them (3, 4, 5: N·mm/rad), 0 a free dof; assembled as
+    Tᵀ[k −k; −k k]T beside the members. Its deformation is j's motion relative to i's in its rows, and its force on j
+    −k times that. `tag` what it is (a carriage on its rail, a drive, a joint)."""
+
+    i: int
+    j: int
+    k: tuple
+    frame: tuple = IDENTITY
+    tag: object = None
+
+    def rows(self, n: int) -> np.ndarray:
+        """Its deformation as rows on the frame's 6n dofs: (6, 6n), δ = rows @ u."""
+        R = np.asarray(self.frame, float)
+        out = np.zeros((6, 6 * n))
+        for off in (0, 3):
+            out[off:off + 3, 6 * self.j + off:6 * self.j + off + 3] = R
+            out[off:off + 3, 6 * self.i + off:6 * self.i + off + 3] = -R
+        return out
+
+
 @dataclass
 class Frame:
     nodes: list = field(default_factory=list)  # (x, y, z) mm
     beams: list = field(default_factory=list)
     ties: list = field(default_factory=list)
+    springs: list = field(default_factory=list)  # R2: `Spring`s
 
     def node(self, p) -> int:
         self.nodes.append(tuple(float(c) for c in p))
@@ -115,6 +154,9 @@ class Solution:
     released: list  # one-way ties standing open
     converged: bool = True  # False: the passes ran out before the contacts settled (the state given is consistent:
     # its released ties carry nothing, but an engaged one may pull or a released one press back)
+    beam_energy: np.ndarray | None = None  # R2: per beam, its strain energy ½uₑᵀKₑuₑ (N·mm)
+    spring_forces: list = field(default_factory=list)  # R2: per spring (6,): its force and moment on j, in its rows
+    spring_energy: np.ndarray | None = None  # R2: per spring, ½δᵀkδ (N·mm)
 
 
 class Unsolved(Exception):
@@ -230,33 +272,155 @@ def _checked(frame: Frame) -> None:
         if t.one_way and tuple(t.held) != (0,):
             raise AicadError(f"a one-way tie holds only its normal, held=(0,), not {tuple(t.held)} ({t.tag}): hold "
                              f"the other dofs with a second tie")
+    for s in frame.springs:
+        gap = float(np.linalg.norm(np.subtract(frame.nodes[s.j], frame.nodes[s.i])))
+        if gap > AT_ONE_POINT:
+            raise AicadError(f"a spring between frame nodes {s.i} and {s.j} {gap:.3g}mm apart ({s.tag}): a spring "
+                             f"acts at one point; bring its nodes there with arms")
+        k = np.asarray(s.k, float)
+        if k.shape != (6,) or not np.all(np.isfinite(k)) or (k < 0).any():
+            raise AicadError(f"a spring's stiffness is six finite values, none negative, not {s.k} ({s.tag})")
 
 
-def _equilibrium(K, F, Z):
+def _equilibrium(K, F, Z, Kref=None):
     """The displacements on the constrained space `Z` (columns): `(u, None)`, or `(None, motion)` when a free motion
-    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component)."""
+    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component).
+    R2: a free motion is driven when the load's work on it is over `DRIVEN` of the load's own size (|F|), not of the
+    largest generalised force. `Kref` (a frame with springs): the stiffness with every spring at its reference, whose
+    free motions are classified once (each is free in K too: a spring only softens it) and K solved on their
+    complement by Cholesky, with no relative cut, so a soft spring is never read as a mechanism; where K is not
+    positive definite there (a spring at zero frees a motion the reference holds) the relative cut on K decides."""
     if Z.shape[1] == 0:  # every dof held: nothing moves
         return np.zeros(K.shape[0]), None
     Kr = Z.T @ K @ Z
     Fr = Z.T @ F
+    size = max(float(np.linalg.norm(F)), 1e-300)
+    if Kref is not None:
+        got = _referenced(Kr, Z.T @ Kref @ Z, Fr, size)
+        if got is not None:
+            x, motion = got
+            if motion is not None:
+                motion = Z @ motion
+                return None, motion / np.abs(motion).max()
+            return Z @ x, None
+    x, motion = _relative(Kr, Fr, size)
+    if motion is not None:
+        motion = Z @ motion
+        return None, motion / np.abs(motion).max()
+    return Z @ x, None
+
+
+def _relative(Kr, Fr, size):
+    """`(x, None)` or `(None, motion)` on a reduced stiffness by the relative cut (`SINGULAR` of its largest
+    Jacobi-scaled eigenvalue): E1's classification, with R2's absolute driven test. `Fr` one load (a vector)."""
     d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
     Ks = Kr / d[:, None] / d[None, :]
     w, V = np.linalg.eigh(Ks)
     top = max(float(w[-1]), 1e-300)
     live = w > SINGULAR * top
     g = V.T @ (Fr / d)
-    # a free motion the loads drive: a mechanism; one they do no work on (a rod free to slide sideways between two
-    # faces it bears on) is left where it is
-    if (~live).any() and np.abs(g[~live]).max() > 1e-6 * max(np.abs(g).max(), 1e-300):
+    Q = None
+    if (~live).any():
         Q, _ = np.linalg.qr(V[:, ~live] / d[:, None])  # the free motions, orthonormal in displacement (Z's columns are)
-        motion = Z @ (Q @ (Q.T @ Fr))
-        return None, motion / np.abs(motion).max()
+        # a free motion the loads drive: a mechanism; one they do no work on (a rod free to slide sideways between two
+        # faces it bears on) is left where it is
+        if float(np.linalg.norm(Q.T @ Fr)) > DRIVEN * size:
+            return None, Q @ (Q.T @ Fr)
     x = (V[:, live] @ (g[live] / w[live])) / d
-    if (~live).any():  # none of a free motion the loads do no work on (fuzz B8: a beam pinned at both ends kept an
+    if Q is not None:  # none of a free motion the loads do no work on (fuzz B8: a beam pinned at both ends kept an
         # arbitrary share of its free twist, orthogonal to it only in the scaled space, and its load point moved across)
-        Q, _ = np.linalg.qr(V[:, ~live] / d[:, None])
         x = x - Q @ (Q.T @ x)
-    return Z @ x, None
+    return x, None
+
+
+def _free_motions(K) -> np.ndarray:
+    """The free motions of a reduced stiffness by the relative cut, orthonormal columns (r, f)."""
+    d = np.sqrt(np.maximum(np.abs(np.diag(K)), 1e-300))
+    w, V = np.linalg.eigh(K / d[:, None] / d[None, :])
+    free = w <= SINGULAR * max(float(w[-1]), 1e-300)
+    if not free.any():
+        return np.zeros((K.shape[0], 0))
+    return np.linalg.qr(V[:, free] / d[:, None])[0]
+
+
+def _referenced(Kr, Kref, Fr, size):
+    """R2: `(x, None)`, `(None, motion)` (a free motion of the reference the load drives), or None when `Kr` is not
+    positive definite off the reference's free motions (`_equilibrium` then classifies on `Kr` itself). The
+    reference's free motions are held by a stiffness on them alone while solving, then taken out: the load does no
+    work on them, so the solution has none of them."""
+    Q = _free_motions(Kref)
+    if Q.shape[1] and float(np.linalg.norm(Q.T @ Fr)) > DRIVEN * size:
+        return None, Q @ (Q.T @ Fr)
+    held = Kr + max(float(np.abs(np.diag(Kr)).max()), 1.0) * (Q @ Q.T) if Q.shape[1] else Kr
+    try:
+        x = _spd_solve(held, Fr)
+    except np.linalg.LinAlgError:
+        return None
+    return (x - Q @ (Q.T @ x) if Q.shape[1] else x), None
+
+
+def _spd_solve(K, B):
+    """K⁻¹B for a symmetric positive definite `K`, by a Jacobi-scaled Cholesky and two triangular solves (numpy has
+    none: a row at a time, O(n²) a column); `np.linalg.LinAlgError` when K is not positive definite."""
+    d = np.sqrt(np.abs(np.diag(K)))
+    if (d <= 0).any():
+        raise np.linalg.LinAlgError("a zero diagonal")
+    L = np.linalg.cholesky(K / d[:, None] / d[None, :])
+    vector = np.ndim(B) == 1
+    X = (np.asarray(B, float).reshape(len(d), -1) / d[:, None]).copy()
+    n = len(d)
+    for i in range(n):
+        X[i] = (X[i] - L[i, :i] @ X[:i]) / L[i, i]
+    for i in range(n - 1, -1, -1):
+        X[i] = (X[i] - L[i + 1:, i] @ X[i + 1:]) / L[i, i]
+    X = X / d[:, None]
+    return X[:, 0] if vector else X
+
+
+def _members(frame: Frame):
+    """K of the members alone (6n x 6n) and each beam's `(T, kl, idx)`."""
+    n = len(frame.nodes)
+    K = np.zeros((6 * n, 6 * n))
+    kept = []
+    for b in frame.beams:
+        L, R = _axes(frame.nodes[b.i], frame.nodes[b.j], b.y)
+        kl = beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
+        T = np.kron(np.eye(4), R)
+        idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
+        K[np.ix_(idx, idx)] += T.T @ kl @ T
+        kept.append((T, kl, idx))
+    return K, kept
+
+
+def _add_springs(K, springs, ks=None) -> np.ndarray:
+    """K with `springs` added, each at its own `k` or at `ks`'s (a list beside them)."""
+    out = K.copy()
+    for s, k in zip(springs, ks if ks is not None else [s.k for s in springs]):
+        R = np.asarray(s.frame, float)
+        T = np.kron(np.eye(2), R)
+        kg = T.T @ np.diag(np.asarray(k, float)) @ T  # (6, 6) in world axes
+        a, b = np.r_[6 * s.i:6 * s.i + 6], np.r_[6 * s.j:6 * s.j + 6]
+        out[np.ix_(a, a)] += kg
+        out[np.ix_(b, b)] += kg
+        out[np.ix_(a, b)] -= kg
+        out[np.ix_(b, a)] -= kg
+    return out
+
+
+def reference(k) -> np.ndarray:
+    """A spring's reference stiffness: each non-zero dof at least `REF_FORCE` (along) or `REF_MOMENT` (about)."""
+    k = np.asarray(k, float)
+    ref = np.r_[np.full(3, REF_FORCE), np.full(3, REF_MOMENT)]
+    return np.where(k > 0, np.maximum(k, ref), 0.0)
+
+
+def _spring_reading(u, s):
+    """A spring's deformation's force on j and its strain energy, from the displacements `u` (6n,)."""
+    R = np.asarray(s.frame, float)
+    i, j = 6 * s.i, 6 * s.j
+    d = np.r_[R @ (u[j:j + 3] - u[i:i + 3]), R @ (u[j + 3:j + 6] - u[i + 3:i + 6])]
+    k = np.asarray(s.k, float)
+    return -k * d, 0.5 * float(d @ (k * d))
 
 
 def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None) -> Solution:
@@ -268,15 +432,10 @@ def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None)
     between them are the least-squares split (`lstsq`): any split balances, and this one is the even one."""
     _checked(frame)
     n = len(frame.nodes)
-    K = np.zeros((6 * n, 6 * n))
-    kept = []
-    for b in frame.beams:
-        L, R = _axes(frame.nodes[b.i], frame.nodes[b.j], b.y)
-        kl = beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
-        T = np.kron(np.eye(4), R)
-        idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
-        K[np.ix_(idx, idx)] += T.T @ kl @ T
-        kept.append((T, kl, idx))
+    Km, kept = _members(frame)
+    K = _add_springs(Km, frame.springs) if frame.springs else Km
+    # R2: with springs, free motions are classified once with every spring stiff (`_equilibrium`)
+    Kref = _add_springs(Km, frame.springs, [reference(s.k) for s in frame.springs]) if frame.springs else None
     F = np.zeros(6 * n)
     for node, f in loads.items():
         F[6 * node:6 * node + 6] += f
@@ -333,7 +492,10 @@ def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None)
                 left = left - row * f[d]
         return out
 
-    u, motion = _equilibrium(K, F, space(engaged))
+    def balance(Z):  # R2: with springs, free motions classified on the reference (its own call without: E1's)
+        return _equilibrium(K, F, Z) if Kref is None else _equilibrium(K, F, Z, Kref)
+
+    u, motion = balance(space(engaged))
     if motion is not None:  # held by every contact it has and still free: a mechanism
         raise Unsolved(motion.reshape(n, 6))
     forces, converged = forces_of(u, engaged), False
@@ -347,7 +509,7 @@ def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None)
             break
         engaged.discard(worst)
         while True:  # move toward the new state's solution, engaging any released tie that closes on the way
-            target, motion = _equilibrium(K, F, space(engaged))
+            target, motion = balance(space(engaged))
             step = (target - u) if motion is None else motion
             size = max(float(np.abs(step).max()), 1e-300)
             alpha, closing = (1.0 if motion is None else np.inf), None
@@ -368,11 +530,112 @@ def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None)
             engaged.add(closing)
         forces = forces_of(u, engaged)
     if not converged:  # out of passes: report the state reached, solved as it stands (its released ties carry 0)
-        u, motion = _equilibrium(K, F, space(engaged))
+        u, motion = balance(space(engaged))
         if motion is not None:
             raise Unsolved(motion.reshape(n, 6))
         forces = forces_of(u, engaged)
     ends = [kl @ (T @ u[idx]) for T, kl, idx in kept]
     tie_forces = [forces.get(k, np.zeros(6)) for k in range(len(frame.ties))]
     reactions = {node: np.array([forces.get(("fixed", node), np.zeros(6))[d] for d in range(6)]) for node in fixed}
-    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged)
+    # R2: each element's strain energy, its share of the load's work (Clapeyron: the ties do none)
+    beam_energy = np.array([0.5 * float((T @ u[idx]) @ e) for (T, _, idx), e in zip(kept, ends)])
+    readings = [_spring_reading(u, s) for s in frame.springs]
+    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged,
+                    beam_energy, [f for f, _ in readings], np.array([e for _, e in readings]))
+
+
+@dataclass
+class LinearSolution:
+    """`Linear.solve`'s readings, one per load: `u` (n, 6) each; `beam_energy` and `spring_energy` (per load, per
+    element: N·mm); `spring_forces` (per load, per spring (6,): its force and moment on j in its rows); `work` (per
+    load: ½F·u, N·mm, which the energies sum to)."""
+
+    u: list
+    beam_energy: np.ndarray
+    spring_energy: np.ndarray
+    spring_forces: list
+    work: np.ndarray
+
+
+class Linear:
+    """R2 (spec §4 "Solves"): a frame with no one-way ties, reduced once and solved for many springs' stiffnesses and
+    many loads (the tip check's band ends, poses and directions). Its ties are eliminated once (the arms condensed by
+    `_condense`, the null space of the other rows taken on what is left), its members' reduced stiffness `A` kept, and
+    each spring's deformation rows on the reduced space `H`, so a solve is A + Hᵀ·diag(k)·H, one Cholesky and a
+    back-substitution per load. `place` re-places the springs (a pose moves the guides and drives) without reducing
+    again; `solve(..., ks=)` gives them other stiffnesses (a band's end). A free motion the loads drive raises
+    `Unsolved`; where the springs leave none (a well-formed loop), no eigenvalue problem is solved at all."""
+
+    def __init__(self, frame: Frame, fixed: dict):
+        _checked(frame)
+        one = [t.tag for t in frame.ties if t.one_way]
+        if one:
+            raise AicadError(f"a linear frame has no one-way ties ({one[0]}): bond the contact, or solve with "
+                             f"`solve`'s active set")
+        n = len(frame.nodes)
+        self.frame, self.n = frame, n
+        Km, self.kept = _members(frame)
+        P, slaves = _condense(frame, fixed, n)
+        armed = {k for k, _ in slaves}
+        rows = [row for k, t in enumerate(frame.ties) if k not in armed for row, _ in _rows(frame, t, n)]
+        for node, dofs in fixed.items():
+            for d in dofs:
+                row = np.zeros(6 * n)
+                row[6 * node + d] = 1.0
+                rows.append(row)
+        C = np.array(rows) @ P if rows else np.zeros((0, P.shape[1]))
+        self.Z = P @ _null(C, P.shape[1])
+        self.A = self.Z.T @ Km @ self.Z
+        self.place(frame.springs)
+
+    def place(self, springs) -> None:
+        """Re-place the springs (each between nodes at one point): their rows on the reduced space."""
+        for s in springs:
+            gap = float(np.linalg.norm(np.subtract(self.frame.nodes[s.j], self.frame.nodes[s.i])))
+            if gap > AT_ONE_POINT:
+                raise AicadError(f"a spring between frame nodes {s.i} and {s.j} {gap:.3g}mm apart ({s.tag}): a "
+                                 f"spring acts at one point; bring its nodes there with arms")
+        self.springs = list(springs)
+        r = self.Z.shape[1]
+        H = np.zeros((6 * len(self.springs), r))
+        for k, s in enumerate(self.springs):
+            R = np.asarray(s.frame, float)
+            for off in (0, 3):
+                zi = self.Z[6 * s.i + off:6 * s.i + off + 3]
+                zj = self.Z[6 * s.j + off:6 * s.j + off + 3]
+                H[6 * k + off:6 * k + off + 3] = R @ (zj - zi)
+        self.H = H
+
+    def solve(self, loads: list, ks: list | None = None) -> LinearSolution:
+        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each)."""
+        n, r = self.n, self.Z.shape[1]
+        kvec = np.concatenate([np.asarray(k, float) for k in (ks if ks is not None else
+                                                             [s.k for s in self.springs])]) if self.springs else \
+            np.zeros(0)
+        Kr = self.A + (self.H.T * kvec) @ self.H if len(kvec) else self.A.copy()
+        F = np.zeros((6 * n, len(loads)))
+        for c, load in enumerate(loads):
+            for node, f in load.items():
+                F[6 * node:6 * node + 6, c] += f
+        Fr = self.Z.T @ F
+        try:
+            X = _spd_solve(Kr, Fr) if r else np.zeros((0, len(loads)))
+        except np.linalg.LinAlgError:  # free motions: driven, a mechanism; else none of them in the solution
+            Q = _free_motions(Kr)
+            for c in range(len(loads)):
+                if float(np.linalg.norm(Q.T @ Fr[:, c])) > DRIVEN * max(float(np.linalg.norm(F[:, c])), 1e-300):
+                    motion = self.Z @ (Q @ (Q.T @ Fr[:, c]))
+                    raise Unsolved((motion / np.abs(motion).max()).reshape(n, 6))
+            X = _spd_solve(Kr + max(float(np.abs(np.diag(Kr)).max()), 1.0) * (Q @ Q.T), Fr)
+            X = X - Q @ (Q.T @ X)
+        U = self.Z @ X
+        beams = np.zeros((len(loads), len(self.kept)))
+        for b, (T, kl, idx) in enumerate(self.kept):
+            local = T @ U[idx]  # (12, m)
+            beams[:, b] = 0.5 * np.einsum("im,im->m", local, kl @ local)
+        D = (self.H @ X).T.reshape(len(loads), len(self.springs), 6)  # each spring's deformation, per load
+        kk = kvec.reshape(len(self.springs), 6) if self.springs else np.zeros((0, 6))
+        springs = 0.5 * np.einsum("lsd,sd,lsd->ls", D, kk, D)
+        forces = [[-kk[s] * D[c, s] for s in range(len(self.springs))] for c in range(len(loads))]
+        work = 0.5 * np.einsum("im,im->m", F, U)
+        return LinearSolution([U[:, c].reshape(n, 6) for c in range(len(loads))], beams, springs, forces, work)
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/structure/test_r2_springs.py tests/structure/test_fuzz_r2_springs.py tests/structure/test_frame.py tests/structure/test_holds.py tests/structure/test_fuzz_holds.py tests/structure/test_a1_sliding.py tests/structure/test_members.py tests/structure/test_joints.py tests/test_meta.py -q -p no:randomly`. Expected: all pass (the new file in about 3s).

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/structure/test_fuzz_r2_springs.py`:

````python
"""R2 Task 1's properties (spec §11.1 "Solver"): a cantilever on a rotational spring matches its closed form over
stiffnesses from a 2020 bracket's to rigid; springs in series add their compliances; the strain energies sum to the
load's work (Clapeyron) and each spring's share is its closed form's; `Linear` equals `solve`; softening any spring
never stiffens the loaded point (so a band's ends bound its inside); a turned spring is the same spring."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure.frame import Beam, Frame, Linear, Spring, Tie, solve

E, G = 69000.0, 26000.0
KAPPA = 5 / 6

stiff = st.floats(1e5, 1e11)  # N·mm/rad: a 2020 bracket's soft end 0.4 kN·m/rad is 4e5
trans = st.floats(1e2, 1e7)  # N/mm: 0.1 N/µm (the study's softest band end) to 10000 N/µm
size = st.floats(5.0, 60.0)
length = st.floats(20.0, 500.0)


def _section(b, h):
    A = b * h
    return A, b * h ** 3 / 12, h * b ** 3 / 12, 0.2 * h * b ** 3


@given(stiff, size, size, length, st.floats(1.0, 100.0), st.booleans())
def test_a_cantilever_on_a_spring_matches_its_closed_form(k, b, h, L, P, shear):
    A, Iy, Iz, J = _section(b, h)
    f = Frame()
    n0, n1, n2 = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((L, 0, 0))
    ay = KAPPA * A if shear else 0.0
    f.beams.append(Beam(n1, n2, E, G, A, Iy, Iz, J, ay, ay, (0, 1, 0)))
    f.ties.append(Tie(n0, n1, held=(0, 1, 2, 3, 5)))
    f.springs.append(Spring(n0, n1, (0, 0, 0, 0, k, 0)))
    sol = solve(f, {n0: range(6)}, {n2: np.array([0, 0, P, 0, 0, 0.0])})
    bend, sh, sp = P * L ** 3 / (3 * E * Iy), (P * L / (KAPPA * G * A) if shear else 0.0), P * L ** 2 / k
    assert abs(sol.u[n2][2] / (bend + sh + sp) - 1) < 1e-6
    work = 0.5 * P * sol.u[n2][2]
    assert abs((sol.beam_energy.sum() + sol.spring_energy.sum()) / work - 1) < 1e-6
    assert abs(sol.spring_energy.sum() / work - sp / (bend + sh + sp)) < 1e-6


@given(st.lists(trans, min_size=1, max_size=6), st.floats(1.0, 100.0))
def test_springs_in_series_add_their_compliances(ks, P):
    f = Frame()
    nodes = [f.node((0, 0, 0))]
    for k in ks:
        nodes.append(f.node((0, 0, 0)))
        f.springs.append(Spring(nodes[-2], nodes[-1], (k, 0, 0, 0, 0, 0)))
        f.ties.append(Tie(nodes[-2], nodes[-1], held=(1, 2, 3, 4, 5)))
    sol = solve(f, {nodes[0]: range(6)}, {nodes[-1]: np.array([P, 0, 0, 0, 0, 0.0])})
    assert abs(sol.u[nodes[-1]][0] / (P * sum(1 / k for k in ks)) - 1) < 1e-8


def _frame(ks, turn):
    """A bar of len(ks) beams turned `turn` rad about z, each joint a rotational spring about the bar's local y and
    a translational one across it, tied in the rest."""
    c, s = np.cos(turn), np.sin(turn)
    x, y = np.array([c, s, 0.0]), np.array([-s, c, 0.0])
    rows = (tuple(x), tuple(y), (0.0, 0.0, 1.0))
    A, Iy, Iz, J = _section(20.0, 40.0)
    f = Frame()
    nodes = [f.node((0, 0, 0))]
    for i, (kr, kt) in enumerate(ks):
        a = f.node(tuple(100.0 * i * x))
        f.ties.append(Tie(nodes[-1], a, rows, (0, 1, 3, 5)))
        f.springs.append(Spring(nodes[-1], a, (0, 0, kt, 0, kr, 0), rows))
        b = f.node(tuple(100.0 * (i + 1) * x))
        f.beams.append(Beam(a, b, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y)))
        nodes.append(b)
    return f, {nodes[0]: range(6)}, nodes


pairs = st.lists(st.tuples(stiff, trans), min_size=1, max_size=4)


@given(pairs, st.floats(0, 6.283), st.floats(1.0, 50.0))
def test_linear_and_solve_both_match_the_chains_closed_form_and_their_energies_sum_to_the_work(ks, turn, fz):
    """The bar is statically determinate: its tip moves PL³/3EI + PL/κGA, plus P/k_t and P·a²/k_r at each joint a
    from the tip. Both numerical routes (condensed arms and Cholesky; the ties' null space and the reference) match it
    (300 random cases measured while planning: within 7e-7)."""
    f, fixed, nodes = _frame(ks, turn)
    A, Iy, Iz, J = _section(20.0, 40.0)
    span = 100.0 * len(ks)
    exact = fz * (span ** 3 / (3 * E * Iy) + span / (KAPPA * G * A))
    exact += fz * sum(1 / kt + (span - 100.0 * i) ** 2 / kr for i, (kr, kt) in enumerate(ks))
    load = {nodes[-1]: np.array([0, 0, fz, 0, 0, 0])}
    got = Linear(f, fixed).solve([load])
    assert abs(got.u[0][nodes[-1]][2] / exact - 1) < 1e-5
    assert abs(solve(f, fixed, load).u[nodes[-1]][2] / exact - 1) < 1e-5
    assert abs((got.beam_energy[0].sum() + got.spring_energy[0].sum()) / got.work[0] - 1) < 1e-5


@given(pairs, st.floats(0, 6.283), st.integers(0, 3), st.floats(0.05, 0.95))
def test_softening_a_spring_never_stiffens_the_loaded_point(ks, turn, which, by):
    """For a linear frame the loaded point's direct compliance is monotone in every spring: a band's soft end bounds
    every combination inside it (spec §4 "The ends bound the inside")."""
    f, fixed, nodes = _frame(ks, turn)
    which %= len(ks)
    load = [{nodes[-1]: np.array([0, 0, 10.0, 0, 0, 0])}]
    lin = Linear(f, fixed)
    softer = [tuple(np.asarray(s.k) * (by if i == which else 1.0)) for i, s in enumerate(f.springs)]
    before, after = lin.solve(load).u[0][nodes[-1]][2], lin.solve(load, ks=softer).u[0][nodes[-1]][2]
    # rounding: the fuzz profile found 2.3e-6 with springs from 10 N/mm to 8e10 N·mm/rad (Linear and solve differ by
    # as much there)
    assert after >= before * (1 - 1e-5)


@given(stiff, st.floats(0, 6.283), st.floats(0, 6.283))
def test_a_turned_spring_is_the_same_spring(k, a, b):
    """A rotational spring about world y given in rows turned about y (so one row stays along y) reads the same."""
    from tests.structure.test_r2_springs import _rot, cantilever

    R = _rot("y", np.degrees(a)) @ np.eye(3)
    f0, fixed, loads, tip = cantilever(k)
    f1, _, _, _ = cantilever(k, rows=R)
    assert abs(solve(f1, fixed, loads).u[tip][2] / solve(f0, fixed, loads).u[tip][2] - 1) < 1e-8
````

Run: `uv run pytest tests/structure/test_fuzz_r2_springs.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/kernel/structure.py src/aicad/structure/frame.py tests/structure/test_fuzz_r2_springs.py tests/structure/test_r2_springs.py
git commit -m "R2 Task 1: springs in the frame, strain-energy shares, free motions classified with every spring stiff, a load-driven mechanism test, Linear

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 2: Guides and drives as springs; `holds` through carriages and ball screws (model: most capable)

Spec §1 "Guides", "Drives", §5; §8 task 2; §11.1 "Carriages", "The drive"; §11.3 "`holds` on one `Stage`".
- **The catalogue springs** (`aicad.structure.springs`, pure): a `Band(stiff, centre, soft, kind, model, sources)` (six stiffnesses at each end, `KINDS`); `guide(spec, preload)` (Hiwin's radial; lateral 0.7x, 0.5 to 1.0 by other makers, unverified; roll k·r² with r ≈ M0X/C0; pitch and yaw k·L²/12 over the block's body); `nut`, `screw_shaft`, `reflected`, `drive` (THK's series 1/K = Σ1/Kᵢ; the nut by Hiwin M39, **each maker's K paired with its own C**: Decision 1), `series`, `middle` (the centre is the middle of the compliance, not of the stiffness), `preload_exceeded` (2.8 x P0, THK), `clearance_softened` (4.5x).
- **In the frame** (`kernel.springs`, `kernel.frame_model`): each carriage–rail pair found in the connection graph (`guide_of`, `pairs_under`) is a spring in place of E1's contact between them, the drive of a `mech.BallScrewPair` in the same model a spring along its slide between the nut's holder and the fixed support's holder (`drives_on`; its BK point), each at its band's stiff end with the joints rigid and its soft end with them pinned (`Model.springs`, `tied(bound, axial=)`).
- **Rated** (`guide_rating`: the equivalent static load at Hiwin's f_s 3.0 against C0; `drive_rating`: the force along it against the fixed support's permissible axial load, THK); a block past 2.8 x its stated preload warns `preload-exceeded`.
- **The grounding fix:** a case whose load reaches no ground but through the spares at its own node warns `load-not-carried` (the post-check: every load node grounded by spares alone), never a 0mm pass; an undriven slide's load along its rails is a free motion naming the drive.
- **`carry` keeps a split load's moment** (the least-wrench split, moment weight 10/spread) only when every holder link is screwed; otherwise E1's equal shares (the plotter's rod-spin mechanism needs them: Decision 2).
- **`Carriage(preload=)`**: "Z0" (default), "Z1", "ZF" or "unbranded" (labelled).
New warning codes `load-not-carried`, `preload-exceeded`: `ALLOWABLE`, main spec §4.2, the pinned set.

**Files:**
- Create: `src/aicad/kernel/springs.py`, `src/aicad/structure/springs.py`.
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md`, `src/aicad/diagnostics.py`, `src/aicad/kernel/frame_model.py`, `src/aicad/kernel/loads.py`, `src/aicad/kernel/structure.py`, `src/aicad/parts/linear.py`.
- Create (tests): `tests/structure/test_r2_guides_drives.py`, `tests/structure/test_fuzz_r2_guides_drives.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/kernel/test_m2d_lints.py`: the pinned allowable set gains `load-not-carried` and `preload-exceeded`.
- Run also: `tests/structure/test_holds.py`, `tests/structure/test_a1_holds.py`, `tests/structure/test_a1_sliding.py`, `tests/structure/test_belt_frame.py`, `tests/structure/test_loads.py`, `tests/structure/test_r1_holds_vacuous.py`, `tests/structure/test_r1_extrusion.py`, `tests/parts/test_r1_rails.py`, `tests/parts/test_r1_ballscrews.py`, `tests/test_codes.py`, `tests/test_meta.py`, `tests/test_plotter.py`.

**Interfaces:**
- *Consumes:* Task 1's `Spring`, `Frame.springs`, `solve`; E1's `kernel.frame_model.Model`, `kernel.connections.graph`, `kernel.loads.carry`; R1's `Rail`, `Carriage`, `BallScrew`, `EndSupport`, `Coupler`, `mech.BallScrewPair`.
- *Produces:*
  - `aicad.structure.springs`: `Band(stiff, centre, soft, kind, model, sources=())` (`.at(end)`), `KINDS`, `weakest(*kinds)`, `middle(stiff, soft)`, `series(*ks)`, `guide(spec, preload="Z0") -> Band`, `preload_exceeded(spec, preload, load)`, `clearance_softened(band)`, `nut(screw, fa) -> (k_stiff, k_soft, words)`, `screw_shaft(screw, a, length=None)`, `reflected(k_theta, lead)`, `drive(screw, fixed, coupler, a, fa, *, holding=None, length=None) -> Band`; the sources `OTHER_MAKERS`, `BLOCK_MOMENTS`, `THK_PRELOAD`, `UNBRANDED`, `THK_SERIES`, `HIWIN_M39`, `HIWIN_NUT_K`, `REFLECTED`; `HIWIN_NUTS`, `GUIDE_LATERAL`, `PRELOAD_HOLDS`, `CLEARANCE_SOFTER`, `LIGHT_PRELOAD`.
  - `aicad.kernel.springs`: `Placed(kind, a, b, point, rows, what, spec, units=(), preload="Z0", fixed=None, coupler=None, a_mm=0.0, length=None, holding=None, nodes=(0, 0), play=0.0, extra={})` (`.band(fa=1.0)`), `guide_of(node, g, a, b)`, `pairs_under(part)`, `drives_on(node, g, path)`, `guide_rating(placed, force)`, `drive_rating(placed, force)`, `GUIDE_SAFETY = 3.0`.
  - `Carriage(spec, *, preload="Z0")`; codes `load-not-carried`, `preload-exceeded`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/structure/test_r2_guides_drives.py`:

````python
"""R2 Task 2 (spec §1, §5, §11.1): the catalogue's guides and drives as springs with bands (an MGN12H's roll and the
2 x 2 pitch, the SFU1204's series against the research's, the coupler reflected through its lead, Hiwin's worked
example and fixed–fixed), and `holds` through them on one router stage: a load across the rails and normal to them
is no longer a mechanism, a load along them runs through the drive into the BK10 and is rated, every block is rated
against its C0; a load whose drive is off the path is `load-not-carried`, never a 0mm pass; `carry` keeps a split
load's moment; `Carriage(preload=)`."""
import math
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.parts import Carriage
from aicad.parts.data import MGN12H
from aicad.parts.screw_data import BF10, BK10, SFU1204
from aicad.structure import springs as sp
from aicad.structure.frame import Frame, Linear, Spring, Tie

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SLIT_25 = SimpleNamespace(stiffness=SimpleNamespace(value=380.0))  # Misumi's 25mm slit, N·m/rad
JAW_BLUE = SimpleNamespace(stiffness=SimpleNamespace(value=16.0))


def test_an_mgn12hs_roll_is_k_r2():
    """The research's estimate: 63 N/µm x (M0X/C0)², 2.66 x 10³ N·m/rad; 188µm at 50N 100mm off a single rail."""
    band = sp.guide(MGN12H)
    assert band.centre[3] == pytest.approx(63e3 * (38.2e3 / 5880) ** 2, rel=1e-9)
    assert band.stiff[3] / 1e6 == pytest.approx(2.66, abs=0.005)
    assert 50 * 100 / band.stiff[3] * 100 == pytest.approx(0.188, abs=0.001)
    assert band.centre[1] == band.stiff[1] == band.soft[1] == 63e3  # radial: Hiwin's, one value
    assert (band.soft[2], band.centre[2], band.stiff[2]) == pytest.approx((0.5 * 63e3, 0.7 * 63e3, 63e3))
    assert band.centre[0] == 0.0  # along the rail: free, the drive's
    assert band.kind == "unverified" and "other makers: unverified" in band.model


def _pitch(moments: bool) -> float:
    """2 x 2 MGN12H Z0 blocks 50mm apart along their rails, 92mm across, under a rigid plate, the tip 145mm out from
    the blocks along z (normal to the plate), 50N along the rails: the tip's motion (mm)."""
    f = Frame()
    plate = f.node((0, 0, 0))
    ground = f.node((0, 0, 0))
    tip = f.node((0, 0, 145.0))
    f.ties.append(Tie(plate, tip, arm=True))
    band = sp.guide(MGN12H)
    rows = ((1.0, 0, 0), (0, 0, 1.0), (0, -1.0, 0))  # along x, radial z, lateral
    for x in (-25.0, 25.0):
        for y in (-46.0, 46.0):
            a, b = f.node((x, y, 0)), f.node((x, y, 0))
            f.ties += [Tie(ground, a, arm=True), Tie(plate, b, arm=True)]
            k = list(band.centre)
            if not moments:
                k[3] = k[4] = k[5] = 0.0
            f.springs.append(Spring(a, b, tuple(k), rows))
    # the drive holds it along x at the plate (a stiff spring there, so the pitch is the blocks' alone)
    f.springs.append(Spring(ground, plate, (1e12, 0, 0, 0, 0, 0)))
    got = Linear(f, {ground: range(6)}).solve([{tip: np.array([50.0, 0, 0, 0, 0, 0])}])
    return float(got.u[0][tip][0]) - 50.0 / 1e12


def test_two_by_two_blocks_pitch_as_the_research_says():
    """6.7µm on radial springs only; 5.2 to 5.9µm with each block's pitch spring (k·L²/12 over 32.4 to 45.4mm)."""
    assert _pitch(False) * 1000 == pytest.approx(50 * 145 ** 2 / (4 * 63e3 * 25 ** 2) * 1000, rel=1e-6)
    assert _pitch(False) * 1000 == pytest.approx(6.67, abs=0.01)
    assert 5.2 < _pitch(True) * 1000 < 5.9


def test_the_nut_by_hiwins_m39_each_makers_k_at_its_own_c():
    stiff, soft, words = sp.nut(SFU1204, 30.0)
    assert soft / 1000 == pytest.approx(0.8 * 182.4 * (30 / (0.28 * 5590)) ** (1 / 3), rel=2e-3)  # Hiwin's 12-4B1
    assert stiff / 1000 == pytest.approx(0.8 * 255 * (30 / (0.28 * 5800)) ** (1 / 3), rel=1e-9)  # TBI's at 5.8kN
    assert soft / 1000 == pytest.approx(39.05, abs=0.01) and stiff / 1000 == pytest.approx(53.93, abs=0.01)
    assert "Hiwin M39" in words


def test_the_sfu1204_drive_sums_as_the_research_says():
    """400mm from its BK10 at 50N: about 17 N/µm, about 12 with a blue jaw coupler (the research's 15 to 20)."""
    slit = sp.drive(SFU1204, BK10, SLIT_25, 400.0, 50.0)
    jaw = sp.drive(SFU1204, BK10, JAW_BLUE, 400.0, 50.0)
    assert 15.0 < slit.soft[0] / 1000 < slit.stiff[0] / 1000 < 17.5
    assert 10.5 < jaw.soft[0] / 1000 < jaw.stiff[0] / 1000 < 12.5
    assert slit.kind == "derived" and "BK10 65N/µm (THK)" in slit.model


def test_a_coupler_reflects_through_its_lead():
    """Misumi's 170 N·m/rad slit on a 4mm lead is 420 N/µm; the router's 25mm 380 is 938."""
    assert sp.reflected(170e3, 4.0) / 1000 == pytest.approx(419.6, abs=0.5)
    assert sp.reflected(380e3, 4.0) / 1000 == pytest.approx(937.5, abs=0.5)


def test_hiwins_worked_example_and_fixed_fixed():
    """Hiwin's Ø40 x 10: Ks 20.5, Kn 46, Kb 105 kgf/µm give 12.35 (12.5 by the sum: Hiwin rounds); fixed–fixed's Ks
    82 gives 23, 45% less lost motion. A fixed–fixed screw at mid-span is four times a fixed–supported one at its
    length (THK eq. 39)."""
    assert sp.series(20.5, 46, 105) == pytest.approx(12.35, rel=0.015)
    assert sp.series(82, 46, 105) == pytest.approx(23.0, rel=0.01)
    assert 1 - sp.series(20.5, 46, 105) / sp.series(82, 46, 105) == pytest.approx(0.45, abs=0.02)
    assert sp.screw_shaft(SFU1204, 200.0, length=400.0) == pytest.approx(4 * sp.screw_shaft(SFU1204, 400.0))


def test_a_drive_band_ends_bound_its_centre_and_the_motor_adds_in_series():
    band = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0)
    assert band.soft[0] < band.centre[0] < band.stiff[0]
    held = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0, holding=63e3)  # a 1.26 N·m NEMA 23's 63 N·m/rad
    assert held.stiff[0] < band.stiff[0] and "holding 63N·m/rad (given)" in held.model


def test_preload_exceeded_only_where_a_preload_is_stated():
    assert not sp.preload_exceeded(MGN12H, "Z0", 1e4)
    assert not sp.preload_exceeded(MGN12H, "unbranded", 1e4)
    assert not sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 - 1)
    assert sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 + 1)
    softened = sp.clearance_softened(sp.guide(MGN12H, "Z1"))
    assert softened.soft[1] == pytest.approx(81e3 / 4.5) and softened.stiff[1] == 81e3


def test_a_carriage_takes_its_preload_class_or_unbranded():
    assert Carriage("MGN12H").preload == "Z0"
    assert Carriage("MGN12H", preload="Z1").preload == "Z1"
    assert Carriage("MGN12H", preload="unbranded").preload == "unbranded"
    with pytest.raises(Exception, match="one of Z0, Z1, unbranded"):
        Carriage("MGN12H", preload="ZA")
    assert "unbranded: no measured data" in sp.guide(MGN12H, "unbranded").model


def test_carry_keeps_a_split_loads_moment():
    """A load reaching two holders keeps, at each share, the moment of its force about where it enters."""
    from aicad.kernel.loads import Force, carry

    link = lambda p: SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))], contacts=[], touch=None,  # noqa: E731
                                     slides=[], jointed=None)
    links = {frozenset(("tool", "a")): link((0, -50, 0)), frozenset(("tool", "b")): link((0, 50, 0))}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", "a", "b")},
                        neighbours=lambda n: {"tool": ["a", "b"], "a": ["tool"], "b": ["tool"]}[n],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    force = Force("tool", np.array([0, 0, -143.5]), np.array([0.0, 30.0, 0.0]), np.zeros(3), "short", "cut", "cut")
    got = carry(g, force, {"a", "b"})
    total_f = sum(c.force for c in got)
    total_m = sum(c.moment + np.cross(c.point, c.force) for c in got)
    assert np.allclose(total_f, force.force)
    assert np.allclose(total_m, np.cross(force.point, force.force))  # 4.3 N·m about x, kept
    assert np.linalg.norm(total_m) / 1000 == pytest.approx(4.305, abs=1e-3)


STAGE = '''
from aicad import *
from lib.stage import Stage


class OneStage(Stage):
    """One axis held at its motor plate, loaded at its nut's seat on the plate."""

    def checks(self):
        for f in ((30 * N, 0 * N, 0 * N), (0 * N, 30 * N, 0 * N), (0 * N, 0 * N, 30 * N)):
            yield holds(self.plate, self.carriages, self.rails, self.bed, supports=[Support(self.mplate)],
                        loads=[Load(self.plate.flange_seat, force=f, kind="short")])
        # its bed off the path: nothing on it holds the plate along its rails
        yield holds(self.plate, self.carriages, self.rails, supports=[Support(self.bed)],
                    loads=[Load(self.plate.flange_seat, force=(30 * N, 0 * N, 0 * N), kind="short")])


__main_part__ = OneStage
'''


@pytest.fixture(scope="module")
def stage(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (root / "parts" / "one.py").write_text(STAGE)
    return build_file("parts/one.py", root=root)


def _holds(stage):
    return [c for c in stage.checks if c.name.startswith("holds")]


def test_a_stage_is_no_longer_a_mechanism_in_any_direction(stage):
    along, across, normal, _ = _holds(stage)
    for c in (along, across, normal):
        assert c.passed, c.message
        assert "4 guides, 1 drives" in c.message, c.message
        assert c.measured.value > 1e-4, c.message  # a number, not a vacuous 0mm
    assert "free to" not in along.message + across.message + normal.message


def test_a_load_along_the_rails_runs_through_the_drive_into_the_bk10_and_is_rated(stage):
    along = _holds(stage)[0]
    [rigid] = [i for i in along.inputs if "'s drive (SFU1204" in i.name and "rigid" in i.name]
    assert "30N along it into its BK10, against its permissible axial load 3100N (THK)" in rigid.value, rigid.value
    # the drive's give: about 2µm (15 N/µm), the frame's beside it
    assert 0.0015 < along.measured.value < 0.006, along.measured


def test_every_block_is_rated_against_its_c0(stage):
    across = _holds(stage)[1]
    rated = [i for i in across.inputs if " on rails[" in i.name and "rigid" in i.name]
    assert len(rated) == 4
    assert all("against C0 5880N" in i.value and "f_s 3 (Hiwin)" in i.value for i in rated)


def test_a_load_whose_drive_is_off_the_path_is_not_carried(stage):
    off = _holds(stage)[3]
    assert off.passed and off.warns == "load-not-carried", off.message
    assert "slide along x on their rails, and no drive on the path holds them along it" in off.message, off.message
````

Modify `tests/kernel/test_m2d_lints.py`:

````diff
@@ -459,7 +459,7 @@ def test_each_registered_lint_matches_its_implementation():
                                            "short-engagement", "cable-moving-span", "cable-unfixed", "cable-lead-in",
                                            "cable-bundle-ties",
                                            # a passing holds that carries nothing (probe FINDINGS quick fix 11)
-                                           "holds-vacuous"}
+                                           "holds-vacuous", "load-not-carried", "preload-exceeded"}
 
 
 # --- fix round 1 (M2d Task 3 review) ---------------------------------------------------------------
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/structure/test_r2_guides_drives.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'springs' from 'aicad.structure'`; with a stub, the stage's `holds` along the rails fails `structure-unsolved` (the carriages' contacts free along the rails) and `Carriage(preload=)` is a `TypeError`.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -596,6 +596,8 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `cable-lead-in` (warning, allowable: a passing `cables_ok` lead_in rule (W2)): a cable's first clip nearer its terminal than NASA-STD-8739.4A's first harness tie (25, 51 or 76mm by bundle).
 - `cable-bundle-ties` (warning, allowable: a passing `cables_ok` span rule (W2)): a bundle span over 305mm between supports (FAA 11-158b): tie it along its length.
 - `holds-vacuous` (warning, allowable: a passing `holds`): it passes carrying nothing: its worst member under 1e-6 of its allowable (a load where the frame is held goes straight into the support), or the agent's own loads netting to zero with no `supports=` (nothing holds against them); the message leads with it and suggests `supports=` where the frame is really held *(probe FINDINGS quick fix 11: the CoreXY's "worst member x1e-17" pass)*.
+- `load-not-carried` (warning, allowable: a passing `holds`) *(R2)*: a case's load reaches no ground on the path: the part it moves is held off the path only where the load comes in (a spare there would lock the load to the ground, the 0mm pass), or its slide's drive is off the path; the case is not read, never a 0mm pass, and the message names the parts to put on the path or `supports=`.
+- `preload-exceeded` (warning, allowable: a passing `holds` or `tip_ok`) *(R2)*: a guide block carries more across its rail than THK's 2.8 x its stated preload (Hiwin's light preload Z1, 0.02·C): its stiffness falls to the clearance curve, 4.5x softer; a heavier preload class or more blocks.
 - `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*
 
 *Advisory* (never stops the build, and cannot itself be allowed):
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -69,7 +69,10 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              "cable-unfixed", "cable-lead-in", "cable-bundle-ties",
              # a passing holds that carries nothing: its worst member under 1e-6 of its allowable, or the agent's
              # loads netting to zero with no supports= (probe FINDINGS quick fix 11)
-             "holds-vacuous")
+             "holds-vacuous",
+             # R2: a passing holds whose case's load reaches no ground on the path (its only holds are where the load
+             # comes in), a block past its stated preload
+             "load-not-carried", "preload-exceeded")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
````

Modify `src/aicad/kernel/frame_model.py`:

````diff
@@ -2,7 +2,10 @@
 (a screw group a joint: rigid in the rigid bound, in the pinned bound free to turn about its screws' line (a row) or
 every way (one screw); a planar contact one-way along its normal; a rod pressed in a bore held across its axis; a
 bare `joint()` rigid, or a ball), the loads where they reach the path, the supports. Built once (the slicing is the
-cost), tied once per bound."""
+cost), tied once per bound. R2 (spec §5): a carriage on its rail is a guide spring in place of their one-way
+contacts, and a ball-screw drive whose nut and fixed support stand on the path an axial spring along its screw
+(`kernel.springs`): each spring at its band's stiff end with the joints rigid, at its soft end with them pinned, so the
+bounds still bracket."""
 from dataclasses import dataclass, field
 
 import numpy as np
@@ -11,7 +14,7 @@ from aicad.core.units import Quantity, record_text
 from aicad.kernel.connections import corners, on_face
 from aicad.kernel.loads import entry
 from aicad.kernel.members import build_member, member_modulus, section_reduction
-from aicad.structure.frame import Frame, Tie
+from aicad.structure.frame import Frame, Spring, Tie
 
 BOUNDS = ("rigid", "pinned")
 LINE = 0.5  # mm: screws within this of one line are a row (a hinge in the pinned bound)
@@ -75,10 +78,12 @@ class Model:
     # pairs whose joint() is read as what else joins them (faces that touch: a contact), not as a rigid bare joint():
     # a mechanism's fix says so (fuzz B10: it offered "or a joint()", which was there)
     read_jointed: set = field(default_factory=set)
+    springs: list = field(default_factory=list)  # R2: `kernel.springs.Placed`, guides and drives
 
-    def tied(self, bound: str, supports: bool = True, extra: tuple = ()) -> Frame:
+    def tied(self, bound: str, supports: bool = True, extra: tuple = (), axial: dict | None = None) -> Frame:
         """The frame with its joints, bonds and (when `supports`) supports and the `extra` spares tied for `bound` (a
-        support ties its path node to its ground node)."""
+        support ties its path node to its ground node), and its springs at their band's stiff end (rigid) or soft
+        end (pinned), a drive's nut read at the axial force `axial` (N)."""
         ties = list(self.frame.ties[:self.base_ties])
         for h, on, ground in ((*self.supports, *extra) if supports else ()):
             ties.append(Tie(ground, on, h.frame, h.dofs if bound == "rigid" else h.pinned_dofs, tag=("support", h)))
@@ -92,7 +97,10 @@ class Model:
             if kind == "jointed" and bound == "pinned":
                 tie = Tie(tie.i, tie.j, tie.frame, (0, 1, 2), tag=tie.tag)
             ties.append(tie)
-        return Frame(self.frame.nodes, self.frame.beams, ties)
+        end = "stiff" if bound == "rigid" else "soft"
+        springs = [Spring(*p.nodes, p.band((axial or {}).get(id(p), 1.0)).at(end), p.rows, tag=(p.kind, p))
+                   for p in self.springs]
+        return Frame(self.frame.nodes, self.frame.beams, ties, springs)
 
 
 def _frame_of(n) -> tuple:
@@ -197,9 +205,19 @@ def _where(joints: list) -> None:
 def build_model(node, graph, path: list, profile, links: dict, carried: list, held: list, spare: list = ()) -> Model:
     """The path's frame: members sliced along their own axes (the attach points of their links, loads and supports
     decide which), the joints and bonds between path parts, the loads' and supports' nodes."""
+    from aicad.kernel.springs import drives_on, guide_of
     from aicad.process import mechanical_of
 
     attach = {p: [] for p in path}
+    guides = {}  # R2: (a, b) -> the guide between a carriage and its rail, in place of their contacts
+    for (a, b) in links:
+        got = guide_of(node, graph, a, b)
+        if got is not None:
+            guides[(a, b)] = got
+    drives = drives_on(node, graph, path)
+    for d in drives:  # its spring's point on both sides' members
+        attach[d.a].append(d.point)
+        attach[d.b].append(d.point)
     joins = {p: [] for p in path}  # where each part joins the rest of the path: what decides its axis
     groups = {}
     patch = {}  # a contact's corners: where it bears when it tips
@@ -261,7 +279,11 @@ def build_model(node, graph, path: list, profile, links: dict, carried: list, he
     model = Model(frame, members)
     for (a, b), link in links.items():
         screwed = {id(c) for _, c in groups[(a, b)] if c is not None}
-        for c in link.contacts:
+        if (a, b) in guides:  # R2: a guide spring, not their one-way contacts
+            g = guides[(a, b)]
+            g.nodes = (members[g.a].attach(frame, g.point), members[g.b].attach(frame, g.point))
+            model.springs.append(g)
+        for c in ([] if (a, b) in guides else link.contacts):
             rows = _frame_of(c.normal)
             if id(c) in screwed:
                 # the patch a joint's screws pass through bears where it can without holding the joint's pinned
@@ -330,6 +352,9 @@ def build_model(node, graph, path: list, profile, links: dict, carried: list, he
             model.bonds.append(("jointed", jd.a, jd.b, Tie(i, k, _frame_of((0, 0, 1)), tag=("jointed", jd)), jd,
                                 None))
     _where(model.joints)
+    for d in drives:
+        d.nodes = (members[d.a].attach(frame, d.point), members[d.b].attach(frame, d.point))
+        model.springs.append(d)
     for c in carried:
         k = members[c.holder].attach(frame, c.point)
         model.load_nodes.setdefault(k, []).append(c)
````

Modify `src/aicad/kernel/loads.py`:

````diff
@@ -233,8 +233,10 @@ def carry(graph, force: Force, path: set) -> list[Carried]:
     """Where `force` reaches the path: on its own part when that is on it; else on the path parts reached in the
     fewest steps through the parts off it that hang on it (belts left out; a part off the path that stands on feet is
     ground: a load reaching it goes to the floor, not the path); one holder, at the load's own point (an arm to it);
-    several, the load (its force and its moment) shared equally, each share at the link that enters its part (a rod
-    across two towers is simply supported by them); none: []."""
+    several, the load (its force and its moment) shared between them at the links that enter their parts: where
+    every such link is a screw group, as the least wrench that keeps its resultant (R2, `split`: a tool's cut split
+    between two rails' screws keeps its lever); else equally (E1: a rod across two towers is simply supported by
+    them, and a press fit or a sliding joint carries no moment about its own axis); none: []."""
     if force.part in path:
         return [Carried(force.part, force.point, force.force, force.moment, (), force)]
     if stands(graph, force.part, path):
@@ -261,9 +263,37 @@ def carry(graph, force: Force, path: set) -> list[Carried]:
     if len(found) == 1:
         holder, chain = found[0]
         return [Carried(holder, force.point, force.force, force.moment, chain, force)]
-    share = 1.0 / len(found)
-    return [Carried(h, entry(graph.link(chain[-1], h)), force.force * share, force.moment * share, chain, force)
-            for h, chain in found]
+    links = [graph.link(chain[-1], h) for h, chain in found]
+    at = [entry(link) for link in links]
+    if all(link.screws for link in links):  # R2: screw groups carry moments: the least wrench that keeps it
+        shares = split(np.asarray(force.point, float), force.force, force.moment, at)
+    else:  # E1: a press fit, a contact or a sliding joint does not: equal shares of the force and the moment
+        share = 1.0 / len(found)
+        shares = [(force.force * share, force.moment * share)] * len(found)
+    return [Carried(h, p, f, m, chain, force) for (h, chain), p, (f, m) in zip(found, at, shares)]
+
+
+def split(point, force, moment, at: list) -> list:
+    """R2 (spec §5): a load (`force`, `moment` at `point`) shared between holders entered at the points `at`, as the
+    least wrench that keeps its resultant: each share `(f, m)`, Σf = force and Σ(m + (p − point) × f) = moment,
+    minimising Σ|f|² + Σ|m|²/(L/10)² (L the holders' spread: forces before moments, so a moment the holders' forces
+    can carry as a couple goes as forces, and only the part about the line through two holders stays a moment; at
+    L/1 the moments would be four times cheaper than the couple, design choice). Equal
+    halves of the force with no moment (E1) dropped the lever of a tip load split between two rails' screws: 4.3N·m of
+    the 30N cut's 143.5mm along Y."""
+    n = len(at)
+    pts = [np.asarray(p, float) for p in at]
+    spread = max((float(np.linalg.norm(a - b)) for a in pts for b in pts), default=0.0) or 1.0
+    A = np.zeros((6, 6 * n))
+    for i, p in enumerate(pts):
+        r = p - point
+        A[:3, 6 * i:6 * i + 3] = np.eye(3)
+        A[3:, 6 * i:6 * i + 3] = np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])
+        A[3:, 6 * i + 3:6 * i + 6] = np.eye(3)
+    w = np.tile(np.r_[np.ones(3), np.full(3, 10.0 / spread)], n)  # x = W y: minimise |y|²
+    y = np.linalg.lstsq(A * w, np.r_[force, moment], rcond=None)[0]
+    x = w * y
+    return [(x[6 * i:6 * i + 3], x[6 * i + 3:6 * i + 6]) for i in range(n)]
 
 
 @dataclass(eq=False)
````

Create `src/aicad/kernel/springs.py`:

````python
"""R2 (spec §1, §5): where the catalogue's springs sit in a load path's frame. A carriage on its rail is a guide: a
spring at the block (the centre of its contact with the rail's top), between the carriage and the rail, in place of
their one-way contacts. A ball-screw drive is an axial spring along the screw at its fixed support, between the part
the nut is screwed to and the part the support is (the nut, the screw and the support are the spring: the frame
carries no members for them). `frame_model.build_model` places them for `holds`; the tip check places them per pose.

Each `Placed` spring carries its band (`aicad.structure.springs`) and what rates it: a block's equivalent static load
against its C0 (Hiwin's static safety), a drive's axial force against its fixed support's permissible axial load
(THK). Working units N, mm, N·mm."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.cards._core import Source
from aicad.structure import springs as sp

# Hiwin's static safety f_s = C0/P: 1.25 to 3.0 normal, 3.0 to 5.0 with jolting and vibration (a router cuts):
# the lower of the vibration range (design choice, the research's linear_guides.md §2: H-ALL24 §2.3.3, Table 2.1)
GUIDE_SAFETY = 3.0
HIWIN_SAFETY = Source("Hiwin linear guideways H-ALL24, §2.3.3, Table 2.1", "static safety f_s = C0/P, 3.0 to 5.0 "
                      "with jolting and vibration", "maker",
                      url="https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf",
                      note="design choice: 3.0, the vibration range's lower end")
EQUIVALENT = Source("R2 research (R1 notes: linear_guides.md §4)", "a block's equivalent static load P ≈ |F radial| + "
                    "|F lateral| + C0·(|MX|/M0X + |MY|/M0Y + |MZ|/M0Z)", "typical",
                    note="the equivalent-factor method other makers publish; inferred, not in Hiwin GmbH's text")


@dataclass(eq=False)
class Placed:
    """A catalogue spring on a path: its `kind` ("guide" or "drive"), from path part `a`'s side (the rail, the
    support's part) to `b`'s (the carriage, the nut's part), at world `point`, in `rows` (a guide: along its rail,
    radial, lateral; a drive: along its screw), `what` it is in words, its `spec` (a carriage's `CarriageSpec`; a
    drive's `BallScrewSpec`) and `units` (the children it stands for); a guide's `preload`; a drive's `fixed` support
    spec, `coupler` spec, the nut's distance `a_mm` from the fixed support and `length` (fixed–fixed, else None).
    `nodes` are its frame nodes once placed."""

    kind: str
    a: str
    b: str
    point: np.ndarray
    rows: tuple
    what: str
    spec: object
    units: tuple = ()
    preload: str = "Z0"
    fixed: object = None
    coupler: object = None
    a_mm: float = 0.0
    length: float | None = None
    holding: float | None = None
    nodes: tuple = (0, 0)
    play: float = 0.0
    extra: dict = field(default_factory=dict)

    def band(self, fa: float = 1.0) -> sp.Band:
        """Its band; a drive's nut read at the axial force `fa` (N)."""
        if self.kind == "guide":
            return sp.guide(self.spec, self.preload)
        return sp.drive(self.spec, self.fixed, self.coupler, self.a_mm, fa, holding=self.holding,
                        length=self.length)


def _axes(b) -> list:
    from aicad.kernel.members import own_axes

    return own_axes(b)


def guide_of(node, g, a: str, b: str) -> Placed | None:
    """The guide between children `a` and `b` when one is a `Carriage` and the other the `Rail` it runs on (they
    touch: the block's channel on the rail's top), else None. Its point is their largest contact's centre; its rows
    the rail's own x (along), the carriage's own z (radial: out of the rail's base) and their cross."""
    from aicad.parts import Carriage, Rail

    parts = {a: node.children[a].part, b: node.children[b].part}
    car = next((n for n, p in parts.items() if isinstance(p, Carriage)), None)
    rail = next((n for n, p in parts.items() if isinstance(p, Rail)), None)
    link = g.link(a, b)
    if car is None or rail is None or not link.contacts:
        return None
    point = np.asarray(max(link.contacts, key=lambda c: c.area).centre, float)
    along = _axes(node.children[rail])[0]
    radial = _axes(node.children[car])[2]
    radial = radial - along * float(radial @ along)
    radial /= np.linalg.norm(radial)
    rows = (tuple(along), tuple(radial), tuple(np.cross(along, radial)))
    spec = parts[car].spec
    preload = getattr(parts[car], "preload", "Z0")
    return Placed("guide", rail, car, point, rows, f"{car} on {rail}", spec, (car, rail), preload)


def pairs_under(part) -> list:
    """The ball-screw pairs the assemblies at and below `part` declare (`self.pair = mech.BallScrewPair(...)`)."""
    from aicad.kits.mech.slide import BallScrewPair

    out, todo = [], [part]
    while todo:
        p = todo.pop()
        out += [v for v in vars(p).values() if isinstance(v, BallScrewPair)]
        todo += list(getattr(p, "_children", {}).values())
    return out


def _holder(node, g, unit: str, on: set) -> str | None:
    """`unit` itself when on the path, else the path part it is joined to (a nut's plate, a support's bed)."""
    if unit in on:
        return unit
    near = [nb for nb in g.neighbours(unit) if nb in on]
    return near[0] if len(near) == 1 else None


def drives_on(node, g, path: list) -> list[Placed]:
    """The drives whose nut and fixed support stand on the path (each itself a path part, or joined to exactly one):
    an axial spring at the fixed support's centre on the screw's axis, from the support's part to the nut's. Its
    `a_mm` the nut's distance from that support, its `holding` the motor's (`Nema(..., holding=)`), a fixed support at
    each end fixed–fixed over their distance."""
    from aicad.kernel.loads import units_of
    from aicad.parts import EndSupport

    on = set(path)
    out = []
    for pair in pairs_under(node.part):
        nut_part, screw_part = pair._nut_part, pair._screw_part
        if nut_part is None or screw_part is None:
            continue
        fixed = [s for s in pair.supports if isinstance(s, EndSupport) and s.spec.style == "fixed"]
        if not fixed:
            continue
        nut_units, screw_units = units_of(node, nut_part), units_of(node, screw_part)
        fixed_units = [u for s in fixed for u in units_of(node, s)]
        if len(nut_units) != 1 or len(screw_units) != 1 or not fixed_units:
            continue
        nut_u, screw_u, fixed_u = nut_units[0], screw_units[0], fixed_units[0]
        a_side, b_side = _holder(node, g, fixed_u, on), _holder(node, g, nut_u, on)
        if a_side is None or b_side is None or a_side == b_side:
            continue
        axis = _axes(node.children[screw_u])[2]
        origin = np.asarray(node.children[screw_u].to_world((0.0, 0.0, 0.0)), float)
        on_axis = lambda p: origin + axis * float((np.asarray(p, float) - origin) @ axis)  # noqa: E731
        bk = on_axis(node.children[fixed_u].to_world((0.0, 0.0, 0.0)))
        nut_pt = on_axis(node.children[nut_u].to_world((0.0, 0.0, 0.0)))
        a_mm = abs(float((nut_pt - bk) @ axis))
        length = None
        if len(fixed_units) > 1:  # fixed–fixed: the two fixed supports' distance
            other = on_axis(node.children[fixed_units[1]].to_world((0.0, 0.0, 0.0)))
            length = abs(float((other - bk) @ axis))
        coupler = pair.coupler.spec if pair.coupler is not None else None
        holding = None
        motor = _motor_on(node, g, pair)
        if motor is not None:
            holding = getattr(motor, "holding", None)
        side = np.cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0))
        side /= np.linalg.norm(side)
        rows = (tuple(axis), tuple(side), tuple(np.cross(axis, side)))
        what = f"{screw_u}'s drive ({pair.screw.name}: {nut_u} to {fixed_u})"
        out.append(Placed("drive", a_side, b_side, bk, rows, what, pair.screw, (nut_u, screw_u, *fixed_units),
                          fixed=fixed[0].spec, coupler=coupler, a_mm=a_mm, length=length,
                          holding=holding.value * 1000 if holding is not None else None,
                          play=pair.screw.play.value))
    return out


def _motor_on(node, g, pair):
    """The motor whose shaft the pair's coupler joins (a `Nema`), or None."""
    from aicad.kernel.loads import units_of
    from aicad.parts import Nema

    if pair.coupler is None:
        return None
    for u in units_of(node, pair.coupler):
        for nb in g.neighbours(u):
            if isinstance(node.children[nb].part, Nema):
                return node.children[nb].part
    return None


def guide_rating(placed: Placed, force) -> tuple[float, str]:
    """`(use, words)`: a block's equivalent static load (`EQUIVALENT`) from its spring's force and moment (in its rows:
    radial, lateral; roll about the rail, yaw about radial, pitch about lateral), times `GUIDE_SAFETY`, over its C0."""
    s = placed.spec
    f = np.abs(np.asarray(force, float))
    c0, mx, my, mz = s.c0.value, s.m0x.value * 1000, s.m0y.value * 1000, s.m0z.value * 1000
    p = f[1] + f[2] + c0 * (f[3] / mx + f[5] / my + f[4] / mz)
    use = p * GUIDE_SAFETY / c0
    words = (f"{placed.what} ({s.name}): radial {f[1]:.3g}N, lateral {f[2]:.3g}N, roll {f[3] / 1000:.3g}N·m, pitch "
             f"{f[5] / 1000:.3g}N·m, yaw {f[4] / 1000:.3g}N·m: P {p:.3g}N (the equivalent-load method, typical) at "
             f"f_s {GUIDE_SAFETY:g} (Hiwin) against C0 {c0:.4g}N")
    return use, words


def drive_rating(placed: Placed, force) -> tuple[float, str]:
    """`(use, words)`: a drive's axial force against its fixed support's permissible axial load (THK)."""
    axial = float(abs(np.asarray(force, float)[0]))
    allow = placed.fixed.axial.value if placed.fixed is not None and placed.fixed.axial is not None else math.inf
    return axial / allow, (f"{placed.what}: {axial:.3g}N along it into its {placed.fixed.name}, against its "
                           f"permissible axial load {allow:.4g}N (THK)")
````

Modify `src/aicad/kernel/structure.py`:

````diff
@@ -79,6 +79,8 @@ class Reading:
     bonds: list = field(default_factory=list)  # (kind, what, its force) per contact, touch, bare joint()
     depth: dict = field(default_factory=dict)  # by part: the bending depth at its most stressed station (zones too)
     compression: dict = field(default_factory=dict)  # by part: its axial compression averaged over its length (N)
+    springs: list = field(default_factory=list)  # R2: (Placed, its force and moment in its rows) per guide and drive
+    unheld: str = ""  # R2: load-not-carried: why the case's load has nowhere to go
 
 
 @dataclass(eq=False)
@@ -295,20 +297,23 @@ class Path:
 def _readings(model, case: Case, bound: str, path: Path, profile, decl) -> Reading:
     """Solve `case` in `bound` and read it."""
     r = Reading(case, bound)
-    frame = model.tied(bound)
     loads = {}
     for k, cs in model.load_nodes.items():
         mine = [c for c in cs if c in case.carried]
         if mine:
             loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
     grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}
+    # R2: each drive's nut read at the case's force along its screw
+    axial = {id(p): abs(sum(float(c.force @ np.asarray(p.rows[0])) for c in case.carried))
+             for p in model.springs if p.kind == "drive"}
     if case.balance and not decl.supports:
         # held against rigid motion only (a machine on feet does not pull its feet down); the grounds tie nothing.
         # Supports the agent gives hold every case: a tower standing on a board it is screwed to
         fixed = {model.anchor: range(6), **grounds}
-        frame = model.tied(bound, supports=False)
+        frame = model.tied(bound, supports=False, axial=axial)
     else:
         fixed = grounds
+        frame = model.tied(bound, axial=axial)
     extra: list = []
     while True:
         try:
@@ -319,15 +324,31 @@ def _readings(model, case: Case, bound: str, path: Path, profile, decl) -> Readi
             more = [sp for sp in model.spares if sp[0].holder == part and sp not in extra] if not case.balance else []
             if not more:
                 r.free = _free_motion(model, frame, un.mode, bound)
+                slides = _guided(model, un.mode)
+                if slides:  # R2: it slides on its guides, its drive off the path: the load reaches no ground
+                    r.unheld = (f"under {case.name} {slides}, and no drive on the path holds them along it (a ball-"
+                                f"screw pair's nut and its fixed support, each a path part or screwed to one): put the "
+                                f"parts they are screwed to on the path, or hold it along its rails (supports=)")
+                    return r
                 if not r.free.startswith("it turns about the joint"):
                     held = (None if case.balance and not decl.supports else
                             [*model.supports, *(sp for sp in model.spares if sp in extra)])
                     r.found = _found(model, bound, held, part, un.mode)
                 return r
             extra += more  # a part free under these loads: held where the parts off the path hold it
-            frame = model.tied(bound, extra=tuple(extra))
+            frame = model.tied(bound, extra=tuple(extra), axial=axial)
+    # R2 (spec §5 "Grounding"): spares that ground every node the case's load enters the path at lock it to the
+    # ground, and the path carries none of it (the feasibility study's 0mm along X: the cut grounded at x.rails,
+    # x.bk and x.bf, where it entered x.bed): said, never a 0mm pass
+    grounded = {sp[1] for sp in extra}
+    if extra and loads and all(k in grounded for k in loads):
+        r.unheld = (f"under {case.name} the path carries none of its load: it is held only where the load comes in "
+                    f"(at {', '.join(dict.fromkeys(sp[0].by for sp in extra))}, off the path): put the parts that "
+                    f"carry it on to the ground on the path, or hold it where it is held (supports=)")
+        return r
     r.held_by = [sp[0].what for sp in extra]
     r.sol = sol
+    r.springs = [(p, sol.spring_forces[k]) for k, p in enumerate(model.springs)]
     # the largest rotation's size, not its largest world component: a frame turned 45deg read a fold 1/sqrt2 small
     # (fuzz B6)
     r.rotation = float(np.linalg.norm(sol.u[:, 3:], axis=1).max())
@@ -606,6 +627,24 @@ def _turned(model, frame, sol) -> list:
     return sorted(out, key=lambda t: -float(f"{t[0]:.4g}"))  # equal to 4 figures: in order (float noise ties)
 
 
+def _guided(model, mode) -> str:
+    """R2: the words for a free motion that slides carriages along their rails (each moving carriage's motion
+    relative to its rail along the rail, within 1%), else ""."""
+    guides = [p for p in model.springs if p.kind == "guide"]
+    if not guides:
+        return ""
+    rel = {id(p): mode[p.nodes[1]][:3] - mode[p.nodes[0]][:3] for p in guides}
+    peak = max(float(np.linalg.norm(v)) for v in rel.values())
+    if peak < 1e-9:
+        return ""
+    moving = [p for p in guides if float(np.linalg.norm(rel[id(p)])) > 0.5 * peak]
+    if not all(abs(float(rel[id(p)] @ np.asarray(p.rows[0]))) > 0.99 * float(np.linalg.norm(rel[id(p)]))
+               for p in moving):
+        return ""
+    axis = "xyz"[int(np.argmax(np.abs(np.asarray(moving[0].rows[0]))))]
+    return f"{', '.join(dict.fromkeys(p.b for p in moving))} slide along {axis} on their rails"
+
+
 def _free_part(model, mode) -> str:
     """The path part that moves most in a free motion, its turning counted at half its length (R2: a screw spinning
     about its own axis moves none of its nodes, and the part named was rounding's: the feasibility study's "x.rails[0]
@@ -1078,6 +1117,10 @@ def verdict(node, decl, model, path: Path, readings: list, profile):
 
     fails, warns, notes, inputs = [], [], [], []
     for r in readings:
+        if r.unheld:  # R2: its load reaches no ground on the path: said, never a 0mm pass
+            if r.bound == "rigid":
+                warns.append(("load-not-carried", r.unheld))
+            continue
         if r.free:
             found = f". It found {r.found}" if r.found else ""
             if r.bound == "rigid":
@@ -1172,6 +1215,7 @@ def verdict(node, decl, model, path: Path, readings: list, profile):
                                     f"root where it lifts the tab, an elastic bolt group about the patch's far edge; "
                                     f"the research's plain cantilever, no prying amplification); against "
                                     f"{allow.text()}"))
+    _rate_springs(solved, fails, warns, inputs)
     unknown: set = set()
     slid_over: dict = {}
     for r in solved:
@@ -1270,6 +1314,9 @@ def verdict(node, decl, model, path: Path, readings: list, profile):
     groups = (f", {len(model.held_joints)} support screw groups" if model.held_joints else "")
     slid = sum(1 for kind, *_, only in model.bonds if kind == "slide" and only == "rigid")
     groups += f", {slid} sliding joints" if slid else ""
+    for kind in ("guide", "drive"):  # R2
+        count = sum(1 for p in model.springs if p.kind == kind)
+        groups += f", {count} {kind}s" if count else ""
     head = "; ".join(x for x in (f"{len(model.members)} parts, {len(model.joints)} joints{groups}, "
                                  f"{len(readings) // 2} cases, both bounds", f"the worst member at x{_x(worst)} of its "
                                  f"allowable", *moves) if x)
@@ -1305,6 +1352,34 @@ def verdict(node, decl, model, path: Path, readings: list, profile):
                    inputs=inputs)
 
 
+def _rate_springs(solved: list, fails: list, warns: list, inputs: list) -> None:
+    """R2 (spec §5): each guide's block rated against its C0 (Hiwin's static safety, the equivalent-load method) and
+    `preload-exceeded` past THK's 2.8·P0 where a preload is stated; each drive against its fixed support's
+    permissible axial load (THK). One line a spring, at its worst reading."""
+    from aicad.kernel.springs import drive_rating, guide_rating
+    from aicad.structure.springs import preload_exceeded
+
+    worst: dict = {}
+    for r in solved:
+        for p, f in r.springs:
+            use, words = (guide_rating if p.kind == "guide" else drive_rating)(p, f)
+            inputs.append(Input(f"{p.what} ({r.case.name}, {r.bound})", f"x{_x(use)}: {words}", "derived", ""))
+            if id(p) not in worst or _more(use, worst[id(p)][0]):
+                worst[id(p)] = (use, words, r, p, f)
+    for use, words, r, p, f in worst.values():
+        if use > 1:
+            fix = ("a larger block or a second one, or the load nearer its rails" if p.kind == "guide" else
+                   f"a larger support than its {p.fixed.name}, or a lighter load along the screw")
+            fails.append((1, f"{words} ({r.case.name}, {r.bound} joints): x{_x(use)}", fix))
+        if p.kind == "guide":
+            across = float(abs(f[1]) + abs(f[2]))
+            if preload_exceeded(p.spec, p.preload, across):
+                warns.append(("preload-exceeded", f"{p.what}: {across:.3g}N across its rail ({r.case.name}), past "
+                                                  f"THK's 2.8 x its {p.preload} preload: its stiffness falls to the "
+                                                  f"clearance curve (4.5x softer): a heavier preload class, or more "
+                                                  f"blocks"))
+
+
 def _more(a: float, b: float) -> bool:
     """`a` over `b` by more than float noise (1e-6 of it): a tie keeps the first reading (rigid before pinned), so a
     turned twin of a frame reads as the frame does (the A1 Task 7 review's minor 4)."""
````

Modify `src/aicad/parts/linear.py`:

````diff
@@ -4,10 +4,12 @@ from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder, Extrude, Holes
 from aicad.core.part import Part
 from aicad.core.sketch import Sketch
-from aicad.core.units import Length, mm
+from aicad.core.units import Length, mm, value_text
 from aicad.core.xyz import xyz
+from aicad.errors import caller_source
 from aicad.hole import tapped
-from aicad.parts.data import (BearingBlockSpec, CarriageSpec, LinearBearingSpec, RailSpec, RodSpec, ShaftSupportSpec,
+from aicad.parts.data import (BearingBlockSpec, CarriageSpec, LinearBearingSpec, PartError, RailSpec, RodSpec,
+                              ShaftSupportSpec,
                               _bare_cbore, _maker_holes, _plain, _screw_hardware, bearing_block, carriage,
                               linear_bearing, rail, rod, shaft_support)
 
@@ -171,16 +173,24 @@ class Carriage(Part):
     the block centred on x = 0, y = 0, its underside `clearance` over the base, a channel the rail's width and height
     cut from it (the rail touches it), its top at `height`. Ports `rail` (a frame on the channel's ceiling, where the
     rail's top meets it, n −z: `joint(self.rail.top, self.block.rail)` seats it on the rail's middle, along it), `top`
-    (n +z), `screws` (the four taps in its top)."""
+    (n +z), `screws` (the four taps in its top). R2: `preload=` its preload class ("Z0", Hiwin's default; "Z1"), or
+    "unbranded" (a clone: Hiwin Z0's stiffness, no measured data), for its guide spring in `holds` and `tip_ok`."""
 
     process = "none"
     material = "steel"
     spec: CarriageSpec = carriage("MGN12C")
+    preload = "Z0"  # R2: its preload class (the spec's `rigidity`), or "unbranded"
 
-    def __init__(self, name=None, **params):
+    def __init__(self, name=None, *, preload="Z0", **params):
         if name is not None:
             params["spec"] = carriage(name)
         super().__init__(**params)
+        classes = [c for c, _ in self.spec.rigidity]
+        if preload != "unbranded" and (not isinstance(preload, str) or (classes and preload not in classes)):
+            raise PartError(f"Carriage({self.spec.name}) preload is its preload class, one of "
+                            f"{', '.join(classes + ['unbranded'])} (a clone with no maker's data: \"unbranded\"), "
+                            f"got {value_text(preload)}", source=caller_source())
+        object.__setattr__(self, "preload", preload)
 
     def build(self):
         s = self.spec
````

Create `src/aicad/structure/springs.py`:

````python
"""R2 (spec §1): the bought parts' stiffnesses read as springs, each with its band and what it rests on. A `Band` is a
spring's stiffness in its six dofs at the band's stiff end, its centre and its soft end (N/mm along its rows, N·mm/rad
about them; 0 a free dof, `math.inf` rigid there), its `kind` (the weakest of what it rests on: `KINDS`) and its
words: the model with its numbers and sources, as a tip check's term prints it and `holds` names it.

- A carriage on its rail (`guide`): along the rail free (the drive holds it); radial the catalogue's rigidity at its
  preload class (Hiwin); lateral and reverse 0.7 x radial, band 0.5–1.0 (other makers: Hiwin publishes radial only);
  one block's roll k·r² (r ≈ M0X/C0) and pitch and yaw k·L²/12 over its body to its block (derived, unverified).
- A ball-screw drive along its slide (`drive`): THK's and Hiwin's series 1/K = 1/Ks + 1/Kn + 1/Kb + 1/Kc (+ the motor's
  holding stiffness, a parameter): the screw A·E/a at the nut's distance from the fixed support (fixed–fixed
  A·E·L/(a·b)), the nut by Hiwin's M39 at the axial force (each maker's K at its own C: the soft end Hiwin's, the stiff
  end the catalogue's at its smaller C), the fixed support's rigidity (THK), the coupler's torsional stiffness
  reflected through the lead, k_θ·(2π/l)² (derived).

Centres: a band stated with its own centre keeps it (the lateral 0.7); any other's centre is the middle of its
compliance, 2/(1/stiff + 1/soft). Pure: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source

# a term's kind, strongest first (spec §Principles: "every number says what it is"); a term is as weak as its weakest
KINDS = ("sourced", "given", "derived", "typical", "unverified", "placeholder", "bounded", "omitted")

R2_RESEARCH = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
STIFFNESS_NOTE = ("docs/superpowers/research/research_notes/Router stiffness and machining rules/"
                  "carriage_and_screw_stiffness.md")
OTHER_MAKERS = Source("NSK, Rexroth and Schneeberger linear-guide catalogues (R2 research)", "lateral and reverse-"
                      "radial rigidity about 0.7 x radial, 0.5 to 1.0", "typical", url=STIFFNESS_NOTE,
                      note="unverified: Hiwin publishes radial rigidity only")
BLOCK_MOMENTS = Source("R2 research: carriage and screw stiffness", "one block's roll k·r², r ≈ M0X/C0; pitch and yaw "
                       "k·L²/12 over its body to its block (MGN12H 32.4 to 45.4mm)", "typical", url=STIFFNESS_NOTE,
                       note="derived, unverified: no maker publishes a single block's moment stiffness")
THK_PRELOAD = Source("THK B0-13/14", "preload acts up to about 2.8 x P0; at zero clearance 4.5x softer than at "
                     "-30µm (2.45kN on an HSR)", "maker", url="https://tech.thk.com/en/products/pdf/en_b00_013.pdf")
UNBRANDED = Source("R2 research: carriage and screw stiffness", "an unbranded MGN as Hiwin's Z0 with a ZF-like 4 to "
                   "10µm clearance", "typical", url=STIFFNESS_NOTE, note="unbranded: no measured data")
THK_SERIES = Source("THK General Catalog A15-51 to 54", "eq. 37-39: 1/K = 1/KS + 1/KN + 1/KB + 1/KH; KS = A·E/(1000·L) "
                    "fixed-supported, A·E·L/(1000·a·b) fixed-fixed; E 2.06e5 N/mm²", "maker",
                    url="https://tech.thk.com/en/products/pdf/en_a15_051.pdf")
HIWIN_M39 = Source("Hiwin ballscrew catalogue S99TE22, pp.34-36", "M39: a single nut with backlash, Kn = "
                   "0.8·K·(Fb/(2.8 x 0.1C))^(1/3)", "maker", url="https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf")
HIWIN_NUT_K = Source("Hiwin ballscrew catalogue S99TE22, p.43", "nut stiffness K and dynamic rating C: 12-4B1 18.6 "
                     "kgf/µm (182 N/µm), 570 kgf; 16-5B1 24.1 kgf/µm (236 N/µm), 950 kgf", "maker",
                     url="https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf")
REFLECTED = Source("R2 research: carriage and screw stiffness", "a coupler's torsional stiffness in series along the "
                   "screw, k_θ·(2π/l)²", "typical", url=STIFFNESS_NOTE, note="derived")
STEEL_E = 2.06e5  # MPa: THK's E for a screw shaft (THK_SERIES)
KGF = 9.80665  # N

# the Hiwin rolled nut of the same size as a catalogue screw, (its K in N/mm, its C in N): HIWIN_NUT_K
HIWIN_NUTS = {"SFU1204": (18.6 * KGF * 1000, 570 * KGF), "SFU1605": (24.1 * KGF * 1000, 950 * KGF)}

GUIDE_LATERAL = (0.5, 0.7, 1.0)  # the soft end, centre and stiff end of lateral / radial (OTHER_MAKERS)
PRELOAD_HOLDS = 2.8  # x P0 (THK_PRELOAD)
CLEARANCE_SOFTER = 4.5  # THK_PRELOAD
LIGHT_PRELOAD = 0.02  # x C: Hiwin's light preload Z1 (0 to 0.02·C)


@dataclass(frozen=True)
class Band:
    """A spring's stiffness in its six dofs at the stiff end, centre and soft end of its band (each a (6,) tuple: N/mm
    along its rows, N·mm/rad about them; 0 a free dof, `math.inf` rigid), its `kind` (`KINDS`), its `model` (words
    with its numbers) and the `sources` it names."""

    stiff: tuple
    centre: tuple
    soft: tuple
    kind: str
    model: str
    sources: tuple = ()

    def at(self, end: str) -> tuple:
        """Its stiffness at `end`: "stiff", "centre" or "soft"."""
        return {"stiff": self.stiff, "centre": self.centre, "soft": self.soft}[end]


def weakest(*kinds: str) -> str:
    """The weakest of `kinds` (`KINDS`' order)."""
    return max(kinds, key=KINDS.index)


def middle(stiff: float, soft: float) -> float:
    """A band's centre: the middle of its compliance (rigid ends: the other's double)."""
    if stiff == math.inf and soft == math.inf:
        return math.inf
    if stiff == math.inf:
        return 2 * soft
    if stiff <= 0 or soft <= 0:
        return 0.0
    return 2.0 / (1.0 / stiff + 1.0 / soft)


def series(*ks: float) -> float:
    """Springs in series: 1/Σ(1/k) (an infinite one adds nothing; a zero one frees it)."""
    if any(k <= 0 for k in ks):
        return 0.0
    total = sum(1.0 / k for k in ks if k != math.inf)
    return math.inf if total == 0 else 1.0 / total


def _n_um(k: float) -> str:
    """A stiffness in N/µm, three figures."""
    return f"{k / 1000:.3g}N/µm"


def _nm_rad(k: float) -> str:
    """A rotational stiffness in N·m/rad, three figures."""
    return f"{k / 1000:.3g}N·m/rad"


def guide(spec, preload: str = "Z0") -> Band:
    """A carriage on its rail (`spec` a `CarriageSpec`) at its preload class, or "unbranded" (Hiwin's Z0 stiffness,
    `UNBRANDED`). Rows: along the rail (free), radial (out of the rail's base through the block), lateral."""
    cls = "Z0" if preload == "unbranded" else preload
    k = spec.stiffness(cls).value  # N/mm, Hiwin
    r = spec.m0x.value * 1000 / spec.c0.value  # mm: M0X (N·mm) / C0 (N)
    body, block = spec.body.value, spec.length.value
    mid = (body + block) / 2
    lat = [g * k for g in GUIDE_LATERAL]  # soft, centre, stiff
    # roll: the research's k·r² its centre and stiff end; its soft end the reverse rigidity at its band's 0.5 end,
    # ½(k + k_rev)·r²
    roll = (0.75 * k * r * r, k * r * r, k * r * r)
    pitch = (k * body ** 2 / 12, k * mid ** 2 / 12, k * block ** 2 / 12)
    yaw = (lat[0] * body ** 2 / 12, lat[1] * mid ** 2 / 12, lat[2] * block ** 2 / 12)
    ends = [(0.0, k, lat[i], roll[i], yaw[i], pitch[i]) for i in range(3)]  # rows: along, radial, lateral
    words = (f"{spec.name} {preload}: radial {_n_um(k)} (Hiwin), lateral {GUIDE_LATERAL[1]:g}x "
             f"({GUIDE_LATERAL[0]:g} to {GUIDE_LATERAL[2]:g}, other makers: unverified), roll k·r² {_nm_rad(roll[1])} "
             f"(r = M0X/C0 {r:.3g}mm), pitch and yaw k·L²/12 over {body:g} to {block:g}mm (derived)")
    if preload == "unbranded":
        words += "; unbranded: no measured data (Hiwin Z0's stiffness)"
    sources = (spec.rigidity[0][1].source, OTHER_MAKERS, BLOCK_MOMENTS) + ((UNBRANDED,) if preload == "unbranded"
                                                                          else ())
    return Band(ends[2], ends[1], ends[0], "unverified", words, sources)


def preload_exceeded(spec, preload: str, load: float) -> bool:
    """Whether a block of `spec` at a stated preload class carries `load` (N, its largest across the rail) past
    THK's 2.8 x P0, P0 Hiwin's light preload 0.02·C (Z1): its soft end then takes the clearance curve. Never for Z0
    ("reduced play to very light preload": P0 about 0, its rigidity already Z0's) or an unbranded block."""
    if preload in ("Z0", "unbranded"):
        return False
    return load > PRELOAD_HOLDS * LIGHT_PRELOAD * spec.c.value


def clearance_softened(band: Band) -> Band:
    """A guide's band past its preload: its soft end 4.5x softer across the rail (THK_PRELOAD)."""
    soft = tuple(k / CLEARANCE_SOFTER if i else k for i, k in enumerate(band.soft))
    return Band(band.stiff, tuple(middle(a, b) if i else a for i, (a, b) in enumerate(zip(band.stiff, soft))), soft,
                band.kind, band.model + f"; past THK's 2.8·P0: its soft end {CLEARANCE_SOFTER:g}x softer",
                band.sources + (THK_PRELOAD,))


def nut(screw, fa: float) -> tuple[float, float, str]:
    """`(stiff, soft, words)`: the ball nut's axial stiffness (N/mm) by Hiwin's M39 at the axial force `fa` (N, at
    least 1): each maker's K at its own C, the soft end the softest (Hiwin's own K and C where aicad has its row), the
    stiff end the catalogue's K at its smaller C."""
    fa = max(fa, 1.0)

    def m39(k, c):
        return 0.8 * k * (fa / (0.28 * c)) ** (1 / 3)

    k_cat = screw.nut_k.value
    readings = [(m39(k_cat, screw.ca.value), f"{_n_um(k_cat)} at C {screw.ca.value / 1000:.3g}kN"),
                (m39(k_cat, screw.ca_alt.value), f"{_n_um(k_cat)} at C {screw.ca_alt.value / 1000:.3g}kN")]
    if screw.name in HIWIN_NUTS:
        kh, ch = HIWIN_NUTS[screw.name]
        readings.append((m39(kh, ch), f"Hiwin's {_n_um(kh)} at C {ch / 1000:.3g}kN"))
    stiff = max(readings, key=lambda r: r[0])
    soft = min(readings, key=lambda r: r[0])
    return stiff[0], soft[0], (f"nut {_n_um(soft[0])} to {_n_um(stiff[0])} at {fa:.3g}N (Hiwin M39: {soft[1]} to "
                                f"{stiff[1]})")


def screw_shaft(screw, a: float, length: float | None = None) -> float:
    """The screw's axial stiffness (N/mm) from its fixed support to the nut `a` mm away (THK eq. 38), or fixed–fixed
    over `length` (eq. 39): A·E/a, A·E·L/(a·b), A on the root diameter."""
    area = math.pi * screw.root.value ** 2 / 4
    a = max(a, 1.0)
    if length is None:
        return area * STEEL_E / a
    b = max(length - a, 1.0)
    return area * STEEL_E * length / (a * b)


def reflected(k_theta: float, lead: float) -> float:
    """A torsional stiffness (N·mm/rad) in series along a screw of `lead` (mm): k_θ·(2π/l)² (N/mm)."""
    return k_theta * (2 * math.pi / lead) ** 2


def drive(screw, fixed, coupler, a: float, fa: float, *, holding: float | None = None,
          length: float | None = None) -> Band:
    """A ball-screw drive along its slide: `screw` (a `BallScrewSpec`), `fixed` (its fixed support's
    `EndSupportSpec`), `coupler` (a `CouplerSpec` or None: the drive ends at the screw), the nut `a` mm from the fixed
    support, `fa` the axial force (N) the nut's term is read at, `holding` the motor's holding stiffness (N·mm/rad;
    None: omitted, the drive ending at the coupler), `length` between two fixed supports (fixed–fixed). One dof: along
    the screw (row 0)."""
    ks = screw_shaft(screw, a, length)
    kn_stiff, kn_soft, nut_words = nut(screw, fa)
    kb = fixed.rigidity.value if fixed is not None and fixed.rigidity is not None else math.inf
    kc = reflected(coupler.stiffness.value * 1000, screw.lead.value) if coupler is not None and \
        coupler.stiffness is not None else math.inf
    km = reflected(holding, screw.lead.value) if holding else math.inf
    stiff, soft = series(ks, kn_stiff, kb, kc, km), series(ks, kn_soft, kb, kc, km)
    parts = [f"{screw.name} {'fixed-fixed' if length else f'nut {a:.0f}mm from its {fixed.name if fixed else 'support'}'}"
             f": screw {_n_um(ks)}", nut_words]
    if kb != math.inf:
        parts.append(f"{fixed.name} {_n_um(kb)} (THK)")
    if kc != math.inf:
        parts.append(f"coupler {coupler.stiffness.value:g}N·m/rad, {_n_um(kc)} through its {screw.lead.value:g}mm lead")
    if km != math.inf:
        parts.append(f"the motor's holding {holding / 1000:g}N·m/rad (given), {_n_um(km)}")
    sources = (THK_SERIES, HIWIN_M39, HIWIN_NUT_K) + ((REFLECTED,) if kc != math.inf else ())
    one = lambda k: (k, 0.0, 0.0, 0.0, 0.0, 0.0)  # noqa: E731
    return Band(one(stiff), one(middle(stiff, soft)), one(soft), "derived", "; ".join(parts), sources)
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/structure/test_r2_guides_drives.py tests/structure/test_fuzz_r2_guides_drives.py tests/kernel/test_m2d_lints.py tests/structure/test_holds.py tests/structure/test_a1_holds.py tests/structure/test_a1_sliding.py tests/structure/test_belt_frame.py tests/structure/test_loads.py tests/structure/test_r1_holds_vacuous.py tests/structure/test_r1_extrusion.py tests/parts/test_r1_rails.py tests/parts/test_r1_ballscrews.py tests/test_codes.py tests/test_meta.py tests/test_plotter.py -q -p no:randomly`. Expected: all pass; the plotter's `holds` unchanged (its rods carry no guide springs).

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/structure/test_fuzz_r2_guides_drives.py`:

````python
"""R2 Task 2's properties: every catalogue block's guide band and every drive band is ordered (soft ≤ centre ≤
stiff in every dof); a drive only softens as its nut moves away from its fixed support or a motor's holding joins the
series, and stiffens with the axial force (Hiwin's cube root); springs in series are softer than the softest; `carry`
keeps a load's force and its moment about the origin however many holders share it."""
import math
from types import SimpleNamespace

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts.data import CARRIAGES
from aicad.parts.screw_data import BK10, SFU1204, SFU1605
from aicad.structure import springs as sp

COUPLER = SimpleNamespace(stiffness=SimpleNamespace(value=380.0))


@given(st.sampled_from(sorted(CARRIAGES)), st.data())
def test_every_blocks_guide_band_is_ordered(name, data):
    spec = CARRIAGES[name]
    preload = data.draw(st.sampled_from([c for c, _ in spec.rigidity] + ["unbranded"]))
    band = sp.guide(spec, preload)
    for d in range(6):
        assert band.soft[d] <= band.centre[d] * (1 + 1e-12) <= band.stiff[d] * (1 + 1e-12)
    assert band.stiff[0] == 0.0 and band.stiff[1] > 0


@given(st.sampled_from([SFU1204, SFU1605]), st.floats(20.0, 600.0), st.floats(20.0, 600.0), st.floats(1.0, 2000.0),
       st.floats(1.0, 2000.0))
def test_a_drive_softens_with_distance_and_stiffens_with_force(screw, a1, a2, f1, f2):
    near, far = sorted((a1, a2))
    lo, hi = sorted((f1, f2))
    b = lambda a, f: sp.drive(screw, BK10, COUPLER, a, f)  # noqa: E731
    assert b(far, lo).stiff[0] <= b(near, lo).stiff[0] * (1 + 1e-12)
    assert b(near, lo).stiff[0] <= b(near, hi).stiff[0] * (1 + 1e-12)
    band = b(near, lo)
    assert band.soft[0] <= band.centre[0] <= band.stiff[0]


@given(st.floats(20.0, 600.0), st.floats(1.0, 500.0), st.floats(1e3, 1e6))
def test_a_motors_holding_only_softens_the_drive(a, f, holding):
    assert sp.drive(SFU1204, BK10, COUPLER, a, f, holding=holding).stiff[0] < sp.drive(SFU1204, BK10, COUPLER, a,
                                                                                          f).stiff[0]


@given(st.lists(st.floats(1.0, 1e9), min_size=1, max_size=6))
def test_springs_in_series_are_softer_than_the_softest(ks):
    total = sp.series(*ks)
    assert total <= min(ks) * (1 + 1e-12)
    assert math.isclose(1 / total, sum(1 / k for k in ks), rel_tol=1e-9)


coords = st.floats(-300, 300)


@given(st.tuples(coords, coords, coords), st.tuples(st.floats(-50, 50), st.floats(-50, 50), st.floats(-50, 50)),
       st.lists(st.tuples(coords, coords, coords), min_size=2, max_size=4, unique=True))
def test_carry_keeps_a_loads_force_and_moment(point, force, entries):
    from aicad.kernel.loads import Force, carry

    names = [f"h{i}" for i in range(len(entries))]
    links = {frozenset(("tool", n)): SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))],
                                                     contacts=[], touch=None, slides=[], jointed=None)
             for n, p in zip(names, entries)}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", *names)},
                        neighbours=lambda n: names if n == "tool" else ["tool"],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    f = Force("tool", np.array(point, float), np.array(force, float), np.zeros(3), "short", "c", "c")
    got = carry(g, f, set(names))
    assert np.allclose(sum(c.force for c in got), f.force, atol=1e-9)
    assert np.allclose(sum(c.moment + np.cross(c.point, c.force) for c in got), np.cross(f.point, f.force),
                       atol=1e-6)
````

Run: `uv run pytest tests/structure/test_fuzz_r2_guides_drives.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/specs/2026-09-26-aicad-design.md src/aicad/diagnostics.py src/aicad/kernel/frame_model.py src/aicad/kernel/loads.py src/aicad/kernel/springs.py src/aicad/kernel/structure.py src/aicad/parts/linear.py src/aicad/structure/springs.py tests/kernel/test_m2d_lints.py tests/structure/test_fuzz_r2_guides_drives.py tests/structure/test_r2_guides_drives.py
git commit -m "R2 Task 2: guides and drives as springs with bands; holds through carriages and ball screws, blocks and drives rated, load-not-carried, carry keeps a screwed split's moment, Carriage(preload=)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 3: The tool end: the cutter's band, ER collets' least insertion, `Spindle(stiffness=, bore=)`, `Nema(holding=)` (model: standard)

Spec §1 "The cutter", "The spindle's nose"; §8 task 3; §11.1 "The cutter".
- **The cutter's band** (`springs.cutter(spec, stickout, e=600000)`): its stiff end a stepped carbide rod (the flutes at 0.8·D, `FLUTE_STIFF`, then the shank, Mitsubishi Materials' reading in the feasibility study), its soft end the whole stickout at 0.7·D (`WHOLE_SOFT`); the #201 45.5mm out reads 21.8 to 81.9µm at 30N. `nose(stiffness)` is a given term or None (omitted, a break-even in Task 7).
- **ER collets' least insertion**: two thirds of the collet's length (Rego-Fix, `REGO_FIX_INSERT`, `insert_min`); a cutter set deeper than its nut's bore needs `Spindle(..., bore=)` (`seat_refusal`), else refused naming it.
- **`Spindle(..., stiffness=, bore=)`**, **`Nema(..., holding=)`** (a holding stiffness, torque per radian), the unit `um` (a micrometre: `0.3*N/um`).
- **The Onsrud 63-620** (`ONSRUD_63_620`: 1/4in, 3/8in flute, 2in long, one flute, Penn Tool, labelled typical; `ONSRUD` its source), standing 32.8mm out of an ER11: the stickout move Task 8 takes.

**Files:**
- Modify: `src/aicad/__init__.py`, `src/aicad/core/units.py`, `src/aicad/parts/motors.py`, `src/aicad/parts/tool_data.py`, `src/aicad/parts/tools.py`, `src/aicad/structure/springs.py`.
- Create (tests): `tests/parts/test_r2_tool_end.py`, `tests/parts/test_fuzz_r2_tool_end.py`.
- Tests, edited: none.
- Run also: `tests/parts/test_r1_tools.py`, `tests/parts/test_r1_cutting.py`, `tests/parts/test_r1_nema23.py`, `tests/core/test_units.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 2's `Band`, `middle`; R1's `EndMillSpec`, `EndMill`, `Spindle`, `Nema`, `tool_data`.
- *Produces:* `springs.cutter(spec, stickout, e=600000.0) -> Band`, `springs.nose(stiffness) -> Band | None`, `MMC_STEPPED`, `FLUTE_STIFF`, `WHOLE_SOFT`; `tool_data.REGO_FIX_INSERT`, `ONSRUD`, `ONSRUD_63_620`, `seat_refusal(insert, bore)`; `Spindle(..., stiffness=None, bore=None)`, `Nema(..., holding=None)`; `aicad.um`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/parts/test_r2_tool_end.py`:

````python
"""R2 Task 3 (spec §1 "The tool end", §11.1 "The cutter"): the cutter as a band from a stepped rod to the whole
stickout at 0.7·D, an ER collet's least insertion (two thirds of it, REGO-FIX), a cutter set past its collet needing
the spindle's bore, the spindle's nose stiffness and the motor's holding stiffness as stated parameters, the `um`
unit, and the shorter catalogue cutter the router's showcase takes."""
import pytest

from aicad import Assembly, N, build, joint, m, mm, um
from aicad.parts import EndMill, Nema, PartError, Spindle
from aicad.parts import tool_data as td
from aicad.structure import springs as sp


def _um(k: float, force: float = 30.0) -> float:
    """A tip spring's deflection (µm) under `force` (N) from its stiffness (N/mm)."""
    return force / k * 1000


def test_the_201_45mm_out_bands_from_a_stepped_rod_to_the_whole_stickout():
    """The feasibility study's 21.8 (stepped: flutes 19.05mm at 0.8·D, shank 26.45mm at 6.35) to 81.9µm (whole at
    0.7·D) at 30N."""
    band = sp.cutter(td.C3D_201, 45.5)
    assert _um(band.stiff[1]) == pytest.approx(21.75, abs=0.01)
    assert _um(band.soft[1]) == pytest.approx(81.93, abs=0.01)
    assert band.stiff[1] == band.stiff[2] and band.soft[1] == band.soft[2]  # both ways across the tool
    assert band.kind == "derived" and "test: a dial at the tip" in band.model and "4-flute" in band.model


def test_a_6mm_cutter_35mm_out_deflects_46_to_78um_at_50n_on_the_whole_stickout_rule():
    """§11.1: R1's rule over the whole stickout (its flutes longer than its stickout: no shank out of the nut)."""
    six = td.EndMillSpec("SIX", 6 * mm, 6 * mm, 40 * mm, 60 * mm, 4)
    band = sp.cutter(six, 35.0)
    assert _um(band.stiff[1], 50) == pytest.approx(45.7, abs=0.1)  # 0.8·D
    assert _um(band.soft[1], 50) == pytest.approx(78.0, abs=0.1)  # 0.7·D


def test_the_onsrud_63_620_stands_32_8mm_out_of_an_er11():
    assert td.ONSRUD_63_620.flutes == 1 and td.ONSRUD_63_620.d.source is td.ONSRUD
    out = td.stickout(td.ONSRUD_63_620, td.ERM11).value
    assert out == pytest.approx(32.8)
    whole = sp.cutter(td.ONSRUD_63_620, out).soft[1]
    assert sp.cutter(td.C3D_201, 45.5).soft[1] / whole == pytest.approx((32.8 / 45.5) ** 3, rel=1e-6)  # x0.375
    assert "ONSRUD_63_620" in td.END_MILLS


def test_an_er_collets_least_insertion_is_two_thirds_of_it():
    assert td.ER11.insert_min.value == pytest.approx(12.0) and td.ER11.insert_min.source is td.REGO_FIX_INSERT
    assert td.ER20.insert_min.value == pytest.approx(21.0)
    with pytest.raises(PartError) as exc:
        EndMill("C3D_201", collet="ERM11", insert=11 * mm).record()
    assert "under the ERM11's least insertion, 12mm (REGO-FIX" in exc.value.message, exc.value.message
    assert EndMill("C3D_201", collet="ERM11", insert=12 * mm).stickout.value == pytest.approx(51.5)


def _seated(insert, bore=None):
    class Seated(Assembly):
        def build(self):
            self.spindle = Spindle("DC52_500W", nose=45 * mm, bore=bore)
            self.cutter = EndMill("C3D_201", collet="ERM11", insert=insert)
            joint(self.spindle.nut, self.cutter.nut)

    return Seated()


def test_a_cutter_set_past_its_collet_needs_the_spindles_bore():
    refused = build(_seated(20 * mm))
    assert not refused.ok
    message = refused.diagnostics[0].message
    assert "goes 2mm past the ERM11's 18mm, into the DC52_500W's bore (no bore= stated: no maker draws it)" in message
    assert "bore=<its depth>" in message and "insert= up to 18mm" in message, message
    assert not build(_seated(20 * mm, bore=1 * mm)).ok
    assert build(_seated(20 * mm, bore=5 * mm)).ok
    assert build(_seated(18 * mm)).ok  # at the collet's length: no bore needed


def test_a_spindles_nose_stiffness_and_bore_are_stated_or_absent():
    assert Spindle("DC52_500W", nose=45 * mm).stiffness is None
    s = Spindle("DC52_500W", nose=45 * mm, stiffness=2 * N / um, bore=10 * mm)
    assert s.stiffness.value == pytest.approx(2000.0) and s.bore.value == pytest.approx(10.0)
    with pytest.raises(PartError, match="stiffness= is over 0"):
        Spindle("DC52_500W", nose=45 * mm, stiffness=0 * N / um)
    with pytest.raises(Exception, match="expected a stiffness like 80\\*N/mm"):
        Spindle("DC52_500W", nose=45 * mm, stiffness=2 * mm)
    assert sp.nose(None) is None
    band = sp.nose(2000.0)
    assert band.stiff[1] == band.soft[1] == 2000.0 and band.kind == "given"


def test_a_motors_holding_stiffness_is_stated_or_absent():
    assert Nema(23, model="23HS22-2804S").holding is None
    assert Nema(23, model="23HS22-2804S", holding=60 * N * m).holding.value == pytest.approx(60.0)  # N·m per rad
    with pytest.raises(PartError, match="holding= is its holding stiffness"):
        Nema(23, model="23HS22-2804S", holding=0 * N * m)


def test_a_micrometre_is_a_thousandth_of_a_millimetre():
    assert (1 * um).value == pytest.approx(0.001) and (2 * N / um).value == pytest.approx(2000.0)
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/parts/test_r2_tool_end.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'ONSRUD_63_620'`, then `cannot import name 'um' from 'aicad'`.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `src/aicad/__init__.py`:

````diff
@@ -34,7 +34,7 @@ _LAZY = {
     **dict.fromkeys(("xyz",), "aicad.core.xyz"),
     **dict.fromkeys(("Pose", "grid", "polar"), "aicad.core.pattern"),
     **dict.fromkeys(("Assembly", "Part", "joint", "mate"), "aicad.core.part"),
-    **dict.fromkeys(("A", "Angle", "Hz", "Length", "N", "cm", "deg", "g", "hypot", "inch", "kg", "m", "mm", "mm2", "mm3", "rpm", "s", "sqrt", "W"), "aicad.core.units"),
+    **dict.fromkeys(("A", "Angle", "Hz", "Length", "N", "cm", "deg", "g", "hypot", "inch", "kg", "m", "mm", "mm2", "mm3", "rpm", "s", "sqrt", "um", "W"), "aicad.core.units"),
     **dict.fromkeys(("Diagnostic", "format_result"), "aicad.diagnostics"),
     **dict.fromkeys(("Built", "evaluate"), "aicad.kernel.evaluate"),
     **dict.fromkeys(("build_file", "find_root", "load_part_class", "read_project_file"), "aicad.project"),
@@ -48,7 +48,7 @@ __all__ = [
     "KEYSTONE_290", "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "Length", "Load", "Loft", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_FLAT", "M3_HEATSET", "M4", "M4_FLAT", "M4_HEATSET", "M5", "M5_FLAT", "M6", "M6_FLAT", "M8", "Moved", "N", "PANEL_M8", "PANEL_M12", "Part",
     "PanelPart", "Pose", "Revolve", "SHAFT_1_4", "Shaft", "Shell", "Shift", "Sketch", "Split", "Stack", "Support", "Thread", "Tool", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "WOOD_6", "WOOD_6_PAN",
     "WOOD_8", "WOOD_8_PAN", "WoodScrew", "any_of", "ball_key", "build", "cables_ok", "check", "clearance", "cards", "cm", "deg", "evaluate", "feet_ok", "fit", "fits", "format_result", "g", "gap", "grid", "hex_key", "holds", "hole", "hypot", "inch",
-    "insert_hole", "joint", "kg", "lookup", "m", "mass", "mate", "max_overhang", "meeting", "min_wall", "mm", "mm2", "mm3", "no_interference", "polar", "reach", "read_project_file", "rpm", "s", "screw_fits", "W", "screwdriver", "sqrt", "thread", "threads_mate", "thumb_screw", "xyz",
+    "insert_hole", "joint", "kg", "lookup", "m", "mass", "mate", "max_overhang", "meeting", "min_wall", "mm", "mm2", "mm3", "no_interference", "polar", "reach", "read_project_file", "rpm", "s", "screw_fits", "W", "screwdriver", "sqrt", "thread", "threads_mate", "thumb_screw", "um", "xyz",
 ]
````

Modify `src/aicad/core/units.py`:

````diff
@@ -355,6 +355,7 @@ mm = Quantity(1.0, "length")
 cm = 10 * mm
 m = 1000 * mm  # G2b: for N*m
 inch = 25.4 * mm
+um = mm / 1000  # R2: a micrometre, for stiffness in N/µm (`Spindle(..., stiffness=2*N/um)`) and tip deflections
 deg = Quantity(1.0, "angle")
 mm3 = Quantity(1.0, "volume")  # M6a: an overlap volume, no_interference(allow=8*mm3)
 mm2 = Quantity(1.0, "area")  # L1: an area, (3*mm) * (4*mm) == 12*mm2
````

Modify `src/aicad/parts/motors.py`:

````diff
@@ -6,7 +6,7 @@ from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder, Extrude, Holes
 from aicad.core.part import Part
 from aicad.core.sketch import Sketch
-from aicad.core.units import deg, mm, value_text
+from aicad.core.units import deg, mm, require, value_text
 from aicad.errors import caller_source
 from aicad.hole import tapped
 from aicad.parts.data import (CouplerSpec, NemaSpec, PartError, _maker_holes, _plain, _screw_hardware, coupler, nema,
@@ -47,7 +47,9 @@ class Nema(Part):
     R1: a NEMA 23 `model` (`Nema(23, model="23HS22-2804S")`, `Nema(23, model="PKP268D28M-L")`: `aicad catalog
     nema23`) brings its length, shaft, holding torque, rotor inertia and Novanta's pull-out curves by supply (read by
     `drives(..., supply=)`), a braked model its `spec.brake`; `brake=` a power-off brake's static torque from your
-    datasheet.
+    datasheet. R2: `holding=` its holding stiffness at standstill (N·m per radian, `holding=60*N*m`): no maker
+    publishes it, so `tip_ok` ends a ball-screw drive's spring at its coupler and names the motor's break-even when it
+    is absent.
     NEMA 23 is through-bolted: its `screws` are the drawing's Ø5.0 holes through its `flange_t` flange (typical
     5mm), each `hole.clearance(M4, d=5*mm)` (R1: Novanta's 5.0 +/-0.25 clears an M4, not an M5), and the body behind
     is relieved at the corners so a nut and washer (up to M5's) sit behind each hole.
@@ -59,9 +61,10 @@ class Nema(Part):
     material = "stepper_motor"
     spec: NemaSpec = nema(17)
     lead_at = "-y"  # the side its lead leaves (`Nema(..., lead_at="+x")`): the drawing's
+    holding = None  # R2: its holding stiffness at standstill, N·m per radian (given: no maker publishes it)
 
     def __init__(self, size=None, length=None, torque=None, inertia=None, *, model=None, brake=None, lead=None,
-                 lead_at=None, **params):
+                 lead_at=None, holding=None, **params):
         source = caller_source()
         if any(v is not None for v in (size, length, torque, inertia, model, brake, lead)):
             # a model with no size is refused naming Nema(23, model=...): the models are NEMA 23s
@@ -71,6 +74,14 @@ class Nema(Part):
         if lead_at is not None:  # external state, so the build cache keys on it and a fresh copy keeps it
             self.lead_at = lead_at
         _lead_side(self.lead_at, source)
+        if holding is not None:  # R2: its stiffness holding the shaft, in a ball-screw drive's series (tip_ok)
+            holding = require(holding, "torque", "Nema holding= (its holding stiffness, N·m per radian: "
+                              "holding=60*N*m)", source)
+            if not holding.value > 0:
+                raise PartError(f"Nema holding={holding}: holding= is its holding stiffness, N·m per radian, over 0 "
+                                f"(no maker publishes it: measure the shaft's turn under a known torque at its holding "
+                                f"current)", source=source)
+            self.holding = holding
 
     def build(self):
         s = self.spec
````

Modify `src/aicad/parts/tool_data.py`:

````diff
@@ -28,6 +28,14 @@ REGO_FIX = Source("REGO-FIX ER System catalogue (COL1125)", "clamping ranges, Hi
 KENNAMETAL = Source("Kennametal ER collets (DIN 6499)", "overall length: ER11 18, ER16 27.5, ER20 31.5mm", "typical",
                     url="https://kennametal.com/hu/en/products/p.er-standard-collets-metric.1025778.html",
                     note="a search snippet: the page is rendered by script")
+REGO_FIX_INSERT = Source("REGO-FIX ER System catalogue (COL1125)", "p. 3: insert the collet's full length where "
+                         "possible, never less than 2/3 of the collet bore length", "maker",
+                         url="https://www.productivity.com/wp-content/uploads/2020/04/"
+                             "Rego-Fix-_ER_System-3-25-20-Interactive.pdf",
+                         note="R2: an ER collet's least insertion, 2/3 of its length (the feasibility study read p. 3)")
+ONSRUD = Source("LMT Onsrud 63-620 (Penn Tool listing 74053539)", "1/4in shank and cut, 3/8in cutting length, 2in "
+                "overall, one flute, upcut", "typical", url="https://www.penntoolco.com/74053539",
+                note="a distributor's listing of the maker's catalogue row")
 C3D_COLLET = Source("Carbide 3D ER-11 collet and nut", "an 8mm ER11 collet", "typical",
                     url="https://shop.carbide3d.com/products/er-11-collet-and-nut",
                     note="REGO-FIX's ER11 range ends at 7.0mm: a DIN ER11 refuses an 8mm shank")
@@ -158,9 +166,10 @@ class ColletSpec(_BoughtIn):
 
 def _er(name, lo, hi, nut_d, nut_l, length, nut_src=REGO_FIX) -> ColletSpec:
     """An ER collet and its nut; its runout DIN 6499's Form B class for its largest bore (0.015mm to 10mm, then
-    0.020mm)."""
+    0.020mm); R2: its least insertion 2/3 of its length (REGO-FIX)."""
     return ColletSpec(name, sourced(lo * mm, REGO_FIX), sourced(hi * mm, REGO_FIX), sourced(nut_d * mm, nut_src),
                       sourced(nut_l * mm, nut_src), sourced(length * mm, KENNAMETAL),
+                      insert_min=sourced(round(length * 2 / 3, 6) * mm, REGO_FIX_INSERT),
                       runout=sourced((0.015 if hi <= 10 else 0.020) * mm, DIN_RUNOUT))
 
 
@@ -243,7 +252,9 @@ C3D_205E = _c3d("C3D_205E", 0.25, 0.25, 1.0, 2.5, 2)
 C3D_251 = _c3d("C3D_251", 0.25, 0.25, 0.75, 2.5, 2)
 C3D_278Z = _c3d("C3D_278Z", 0.25, 0.25, 0.75, 2.5, 1)
 C3D_211 = EndMillSpec("C3D_211", *(sourced(v * mm, C3D_CUTTERS) for v in (8, 8, 26, 75)), 2)
-END_MILLS = {e.name: e for e in (C3D_102, C3D_274Z, C3D_201, C3D_205E, C3D_251, C3D_278Z, C3D_211)}
+# R2: a shorter 1/4in cutter, 32.8mm out of an ER11 (the #201 stands 45.5mm out): one flute, upcut
+ONSRUD_63_620 = EndMillSpec("ONSRUD_63_620", *(sourced(v * inch, ONSRUD) for v in (0.25, 0.25, 0.375, 2.0)), 1)
+END_MILLS = {e.name: e for e in (C3D_102, C3D_274Z, C3D_201, C3D_205E, C3D_251, C3D_278Z, C3D_211, ONSRUD_63_620)}
 
 
 def end_mill(name: str = "C3D_201") -> EndMillSpec:
@@ -282,11 +293,20 @@ def _takers(shank: Quantity, fits=None) -> list[tuple[str, list[str]]]:
     return [(h.name, [c.name for c in fits if seats(h, c) and c.holds(shank)]) for h in SPINDLES.values()]
 
 
-def seat_refusal(head: "ToolSpec", cutter: EndMillSpec, holder: ColletSpec) -> str | None:
+def seat_refusal(head: "ToolSpec", cutter: EndMillSpec, holder: ColletSpec, insert=None, bore=None) -> str | None:
     """Why `cutter` in `holder` does not fit `head` (`joint(spindle.nut, cutter.nut)`), naming the fix; None when it
     fits. The fix: the collets the head takes that hold this shank; else the cutters its collet holds, the heads
-    whose nut takes a collet that holds it, and a collet of your own."""
+    whose nut takes a collet that holds it, and a collet of your own. R2: a cutter set deeper than its collet
+    (`insert`) goes on into the spindle's bore, which must be stated (`bore`, `Spindle(..., bore=)`) and deep enough:
+    no maker draws one."""
     if seats(head, holder):
+        if insert is not None and holder.length is not None and insert.value > holder.length.value + 1e-9:
+            past = insert.value - holder.length.value
+            if bore is None or bore.value + 1e-9 < past:
+                had = f"its stated bore={bore}" if bore is not None else "no bore= stated: no maker draws it"
+                return (f"the {cutter.name} set {insert} deep goes {Quantity(past, 'length')} past the {holder.name}'s "
+                        f"{holder.length}, into the {head.name}'s bore ({had}): measure the bore and give it, "
+                        f"Spindle(\"{head.name}\", ..., bore=<its depth>), or insert= up to {holder.length}")
         return None
     own = COLLETS[head.collet]
     took = [c for c in COLLETS.values() if seats(head, c)]
@@ -356,8 +376,8 @@ def stickout(cutter: EndMillSpec, holder: ColletSpec, insert: Quantity | None =
         if insert.value > shank_l + 1e-9:
             raise PartError(f"EndMill(\"{cutter.name}\", insert={insert}): insert= is more than its "
                             f"{Quantity(shank_l, 'length')} of shank (its {cutter.oal} overall less {cutter.flute_l} "
-                            f"of flutes): the flutes would sit inside the collet; give insert= up to that, or leave "
-                            f"it off", source=caller_source())
+                            f"of flutes): the flutes would sit inside the collet or the spindle's bore; give insert= "
+                            f"up to that, or leave it off", source=caller_source())
         least = holder.insert_min
         if least is not None and insert.value < least.value - 1e-9:
             fix = (f"give insert= at least that (insert={least.value:g}*mm), or leave it off for that least"
````

Modify `src/aicad/parts/tools.py`:

````diff
@@ -6,7 +6,7 @@ import math
 from aicad.core.datums import Datum
 from aicad.core.features import Box, Cylinder
 from aicad.core.part import Part
-from aicad.core.units import Length, Quantity, mm
+from aicad.core.units import Length, Quantity, mm, require
 from aicad.errors import caller_source
 from aicad.parts.data import PartError, _plain, check_size
 from aicad.parts.tool_data import (C3D_201, ER11, DC52_500W, EQUIVALENT_D, ColletSpec, EndMillSpec, ToolSpec,
@@ -22,7 +22,10 @@ class Spindle(Part):
     wrong one moves the tip and every Z check). Ports `clamp` (the band's lower edge on the axis, n +z: the mount's
     bore seats it), `nut` (the nut's face on the axis, n -z: `joint(self.spindle.nut, self.cutter.nut)` puts a cutter
     in its collet), `top`, `lead` (W1: where its cable leaves, its top on the axis, n +z, typical: a `Cable`'s end).
-    A cutter's shank sits inside its nose by design: no no_interference between them. Its
+    A cutter's shank sits inside its nose by design: no no_interference between them. R2: `stiffness=` its nose's
+    radial stiffness, collet included (`stiffness=2*N/um`: no maker publishes one, so `tip_ok` names its break-even
+    when it is absent), `bore=` how deep a shank may go past its collet into its shaft (a cutter set deeper is refused
+    without it). Its
     material is an effective density (its spec's mass over its body; a `ToolSpec` of your own carries its own,
     `own_density`), so its body weighs its catalogue mass; the nose adds its own volume at that density (about 3% on
     a DC52 with a 45mm nose: the heavier figure, a Z axis's load)."""
@@ -31,11 +34,29 @@ class Spindle(Part):
     spec: ToolSpec = DC52_500W
     nose: Length = 0 * mm  # 0: the spec's (a parameter where the spec has none)
     nose_d: Length = 0 * mm  # 0: the spec's
+    stiffness = None  # R2: its nose's radial stiffness, collet included (given; no maker publishes one)
+    bore = None  # R2: how deep a shank may go on past its collet, into its shaft (given; no maker draws it)
 
-    def __init__(self, name=None, **params):
+    def __init__(self, name=None, *, stiffness=None, bore=None, **params):
         if name is not None:
             params["spec"] = spindle(name)
         super().__init__(**params)
+        source = caller_source()
+        if stiffness is not None:
+            stiffness = require(stiffness, "stiffness", f"Spindle(\"{self.spec.name}\") stiffness= (its nose's radial "
+                                f"stiffness, collet included: stiffness=2*N/um)", source)
+            if not stiffness.value > 0:
+                raise PartError(f"Spindle(\"{self.spec.name}\", stiffness={stiffness}): stiffness= is over 0: its "
+                                f"nose's radial stiffness as you measured it (a dial at the nut under a known side "
+                                f"load)", source=source)
+        if bore is not None:
+            bore = require(bore, "length", f"Spindle(\"{self.spec.name}\") bore= (how deep a shank may go past its "
+                           f"collet: bore=10*mm)", source)
+            if bore.value < 0:
+                raise PartError(f"Spindle(\"{self.spec.name}\", bore={bore}): bore= is how deep a shank may go on "
+                                f"past its collet, 0 or more", source=source)
+        object.__setattr__(self, "stiffness", stiffness)
+        object.__setattr__(self, "bore", bore)
 
     @property
     def material(self) -> str:
@@ -52,10 +73,12 @@ class Spindle(Part):
     def _joint_rule(self, name: str, other, source) -> None:
         """Batch 8 (M1): the head's nut decides the collet. A cutter jointed to its `nut` sits in a collet this head
         takes (`tool_data.seats`: a spindle's ER collet for its own nut, a router's own), or the joint is refused,
-        naming the collets it takes and the cutters they hold."""
+        naming the collets it takes and the cutters they hold. R2: a cutter set past its collet's length needs the
+        spindle's `bore=`, deep enough."""
         cutter = other.owner
         if name == "nut" and other.name == "nut" and isinstance(cutter, EndMill):
-            refusal = seat_refusal(self.spec, cutter.spec, cutter.collet)
+            insert = cutter.insert if cutter.insert.value > 0 else None
+            refusal = seat_refusal(self.spec, cutter.spec, cutter.collet, insert, self.bore)
             if refusal is not None:
                 raise PartError(refusal, source=source)
````

Modify `src/aicad/structure/springs.py`:

````diff
@@ -213,3 +213,63 @@ def drive(screw, fixed, coupler, a: float, fa: float, *, holding: float | None =
     sources = (THK_SERIES, HIWIN_M39, HIWIN_NUT_K) + ((REFLECTED,) if kc != math.inf else ())
     one = lambda k: (k, 0.0, 0.0, 0.0, 0.0, 0.0)  # noqa: E731
     return Band(one(stiff), one(middle(stiff, soft)), one(soft), "derived", "; ".join(parts), sources)
+
+
+# --- the tool end (spec §1 "The tool end") ------------------------------------------------------------------------
+
+MMC_STEPPED = Source("Mitsubishi Materials: an end mill's deflection (the R2 feasibility study)", "the stiff end a "
+                     "stepped rod: the exposed shank at its own diameter, the flutes at 0.8·D; the soft end the whole "
+                     "stickout at 0.7·D", "maker",
+                     url="https://www.mmc-carbide.com/permanent/courses/70/cutting-edge-classification.html",
+                     note="derived: MMC's page does not say over what length its 0.7 to 0.8·D applies, and draws a "
+                          "4-flute end mill; a dial at the tip settles it")
+FLUTE_STIFF = 0.8  # x D: the flutes' equivalent diameter at the stiff end (MMC_STEPPED)
+WHOLE_SOFT = 0.7  # x D: the whole stickout's at the soft end
+NTN_7005 = "the NTN 7005's 222.8 N/µm is a bearing, not a spindle: context, never used"
+
+
+def _cantilever(e: float, segments: list) -> float:
+    """A stepped cantilever's tip compliance (mm/N) under a tip force: `segments` [(length, I)] from the tip back to
+    its root, δ/P = Σ (x₁³ − x₀³)/(3·E·I) over each segment's span x₀..x₁ from the tip."""
+    out, x0 = 0.0, 0.0
+    for length, i in segments:
+        x1 = x0 + length
+        out += (x1 ** 3 - x0 ** 3) / (3 * e * i)
+        x0 = x1
+    return out
+
+
+def cutter(spec, stickout: float, e: float = 600000.0) -> Band:
+    """An end mill `stickout` mm out of its nut, as a spring at its tip (rows: along the tool, then two across it): its
+    stiff end a stepped rod (the flutes `flute_l` at 0.8·D, the exposed shank at its own diameter), its soft end the
+    whole stickout at 0.7·D (`MMC_STEPPED`); E carbide's 600GPa. Across: 3EI/L³-equivalent (1/the tip compliance);
+    along EA/L; about its axis GJ/L; its tip's turning EI/L (unloaded at a tip load: no term)."""
+    d, shank, flutes = spec.d.value, spec.shank.value, spec.flute_l.value
+    area_i = lambda dd: math.pi * dd ** 4 / 64  # noqa: E731
+    fluted = min(flutes, stickout)
+    stepped = [(fluted, area_i(FLUTE_STIFF * d))] + ([(stickout - fluted, area_i(shank))] if stickout > fluted else [])
+    whole = [(stickout, area_i(WHOLE_SOFT * d))]
+    g = e / (2 * 1.22)  # ν 0.22, carbide (assumed, an axial and torsion term the tip load does not load)
+
+    def ends(segs, dd):
+        i = area_i(dd)
+        k = 1 / _cantilever(e, segs)
+        return (e * math.pi * dd * dd / 4 / stickout, k, k, g * 2 * i / stickout, e * i / stickout, e * i / stickout)
+
+    stiff, soft = ends(stepped, FLUTE_STIFF * d), ends(whole, WHOLE_SOFT * d)
+    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
+    words = (f"carbide rod {stickout:.3g}mm out of its nut, stepped (flutes {fluted:.3g}mm at Ø{FLUTE_STIFF * d:.2f}"
+             f"{f', shank {stickout - fluted:.3g}mm at Ø{shank:.2f}' if stickout > fluted else ''}) to whole at "
+             f"Ø{WHOLE_SOFT * d:.2f} (Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D, a 4-flute end mill's figure; "
+             f"derived); test: a dial at the tip")
+    return Band(stiff, centre, soft, "derived", words, (MMC_STEPPED,))
+
+
+def nose(stiffness: float | None) -> Band | None:
+    """A spindle's nose, collet included, as a radial spring at its nut (rows: along the tool, then across): its
+    stated `stiffness` (N/mm, `Spindle(..., stiffness=)`), rigid along and about; None when absent (the term is
+    omitted, with its break-even)."""
+    if stiffness is None:
+        return None
+    k = (math.inf, stiffness, stiffness, math.inf, math.inf, math.inf)
+    return Band(k, k, k, "given", f"its nose {_n_um(stiffness)} (given, Spindle(..., stiffness=))", ())
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/parts/test_r2_tool_end.py tests/parts/test_fuzz_r2_tool_end.py tests/parts/test_r1_tools.py tests/parts/test_r1_cutting.py tests/parts/test_r1_nema23.py tests/core/test_units.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/parts/test_fuzz_r2_tool_end.py`:

````python
"""R2 Task 3's properties: every catalogue cutter's band is ordered at any stickout (the stepped rod never softer than
the whole one at 0.8·D, the soft end the whole stickout's cube law); an ER collet takes any insertion from two thirds
of its length to its length, and refuses one under it."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.parts import EndMill, PartError
from aicad.parts import tool_data as td
from aicad.structure import springs as sp


@given(st.sampled_from(sorted(td.END_MILLS)), st.floats(0.05, 0.95))
def test_a_cutters_band_is_ordered_at_any_stickout(name, share):
    spec = td.END_MILLS[name]
    out = share * spec.oal.value
    band = sp.cutter(spec, out)
    for d in range(6):
        assert band.soft[d] <= band.centre[d] * (1 + 1e-12) <= band.stiff[d] * (1 + 1e-12)
    whole_08 = 3 * 600000.0 * math.pi * (0.8 * spec.d.value) ** 4 / 64 / out ** 3
    assert band.stiff[1] >= whole_08 * (1 - 1e-9)  # the shank is at least the flutes' 0.8·D
    twice = sp.cutter(spec, out / 2) if out / 2 > 0 else band
    assert twice.soft[1] == pytest.approx(8 * band.soft[1], rel=1e-9)  # the whole rod's L³


@given(st.sampled_from(["ER11", "ERM11", "ER20"]), st.floats(0.0, 1.0))
def test_an_er_collet_takes_two_thirds_of_it_to_all_of_it(name, share):
    holder = td.COLLETS[name]
    lo, hi = holder.insert_min.value, holder.length.value
    assert lo == pytest.approx(2 * hi / 3)
    spec = td.C3D_201 if holder.holds(td.C3D_201.shank) else td.C3D_211
    insert = lo + share * (hi - lo)
    assert td.stickout(spec, holder, insert * mm).value == pytest.approx(spec.oal.value - insert)
    with pytest.raises(PartError, match="least insertion"):
        EndMill(spec.name, collet=name, insert=(lo - 0.5) * mm).record()
````

Run: `uv run pytest tests/parts/test_fuzz_r2_tool_end.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/__init__.py src/aicad/core/units.py src/aicad/parts/motors.py src/aicad/parts/tool_data.py src/aicad/parts/tools.py src/aicad/structure/springs.py tests/parts/test_fuzz_r2_tool_end.py tests/parts/test_r2_tool_end.py
git commit -m "R2 Task 3: the tool end: the cutter banded from a stepped rod to the whole stickout, ER collets' least insertion, a cutter past its collet needs Spindle(bore=), Spindle(stiffness=), Nema(holding=), um, the Onsrud 63-620

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 4: Joints that bend: face to face about the compression edge, `screw_fits(torque=)`, the T-slot rows, unclassified groups bounded (model: most capable)

Spec §2; §8 task 4; §11.1 "Joints", "Brackets".
- **Face to face** (`joint_springs.face_to_face(points, edge, d, torque_nm=None) -> FaceToFace`): rigid below its decompression moment n·F_p·b/6 about each row (four M5 at 5kN across 60mm: 200N·m); above it Σk·z² about its **compression edge**, not its centroid (k 10 to 25kN/mm a screw, Macillo); with no torque its band runs closed (rigid) to zero preload, and `closure(Mu, Mv)` gives the preload that keeps it shut (6M/(n·b)); a slip capacity μ·n·F_p with μ 0.2, **a placeholder that warns `slips`** (Decision 3).
- **The T-slot rows** (`bracket(size, count=1, in_torsion=False)`: the joint table's 20/30/40/45-series rows, two brackets 1.5 to 2.5x, out of plane a placeholder x0 to x1, a single bracket in its member's torsion a friction pivot pinned at its soft end; `series_of`, `joining_plate`, `brace`).
- **Unclassified groups** (`bounded(words)`): kind "bounded", **rigid within the band**; pinned (E1's row free about its line) only in the outer pinned bound (Decision 4, made in Task 6 when the soft end made the router a mechanism; the prototype's Task 6 commit carries that change).
- **`screw_fits(..., torque=)`**: a torque (refused otherwise), its preload "F to F a screw at T: T/(K·d), K 0.3 to 0.2" in the record; Task 6 reads it.
- **`holds`' words**: "the path's own give" (was "moves its loads"), a spread pattern "rigid in both bounds for strength (their stiffness is in tip_ok)", and the metal joints' message no longer promises a `joint_ok` (R2 has none: a bracket's stiffness is tip_ok's).

**Files:**
- Create: `src/aicad/structure/joint_springs.py`.
- Modify: `src/aicad/checks.py`, `src/aicad/kernel/connections.py`, `src/aicad/kernel/hole_checks.py`, `src/aicad/kernel/structure.py`, `src/aicad/structure/joints.py`.
- Create (tests): `tests/structure/test_r2_joints.py`, `tests/structure/test_fuzz_r2_joints.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/structure/test_holds.py`, `tests/structure/test_laps.py`, `tests/structure/test_r1_holds_vacuous.py`, `tests/test_e1_discovery.py`: "moves its loads" reads "the path's own give".
  - `tests/structure/test_r1_extrusion.py`: "R2's joint_ok" reads "a bracket's stiffness is tip_ok's" (no joint_ok in R2).
- Run also: `tests/structure/test_joints.py`, `tests/structure/test_holds.py`, `tests/structure/test_laps.py`, `tests/structure/test_r1_extrusion.py`, `tests/structure/test_r1_holds_vacuous.py`, `tests/test_e1_discovery.py`, `tests/holes/test_checks.py`, `tests/holes/test_r1_screw_fits_groups.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 2's `Band`; E1's `structure.data.PRELOAD`, `ScrewFits`, `kernel.hole_checks`, `structure.joints`.
- *Produces:* `aicad.structure.joint_springs`: `MACILLO`, `DECOMPRESSION`, `GULER`, `JOINT_TABLE`, `SLIP_MU`, `K_SCREW`, `NUT_FACTOR`, `BRACKET_ROWS`, `TWO_BRACKETS`, `OUT_OF_PLANE`, `END_TAP`, `T_NUT_SLIP`; `FaceToFace(band, m_dec, slip, preload, n, width, model)` with `.closure(mu, mv)`; `face_to_face(points, edge, d, torque_nm=None)`; `bounded(words) -> Band`; `series_of(size)`; `bracket(size, count=1, *, in_torsion=False) -> Band`; `joining_plate(radii)`; `brace(k_axial, a)`. `ScrewFits.torque`; `screw_fits(..., torque=None)`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/structure/test_r2_joints.py`:

````python
"""R2 Task 4 (spec §2, §11.1 "Joints", "Brackets"): joints that bend. A face-to-face joint is rigid below its
decompression moment (four M5 at 5kN across 60mm: about 200N·m), above it Σk·z² about its compression edge (not its
centroid), with a closure break-even when no torque is stated and a slip capacity μ·n·F_p when one is; the T-slot
rows (a 2020 bracket under 12.5N·m turns about 18mrad, 4.5mm at 250mm; two 2x; a single one in its member's torsion
pinned at its soft end; a joining plate, a brace); an unclassified joint bounded rigid to pinned; `screw_fits(torque=)`
and its preload in the record; holds says a spread pattern's stiffness is tip_ok's, and "the path's own give"."""
import math

import pytest

from aicad import (M5, Assembly, Box, Datum, Holes, Load, N, Part, Support, build, hole, holds, m, mm, screw_fits,
                   xyz)
from aicad.structure import joint_springs as js


def test_four_m5_at_5kn_across_60mm_decompress_at_about_200nm():
    """The research's example: F_p 5kN each (7.5N·m at K 0.3 on an M5), n·F_p·b/6 = 200N·m about each row."""
    joint = js.face_to_face([(-20.0, -20.0), (20.0, -20.0), (20.0, 20.0), (-20.0, 20.0)], (-30.0, 30.0, -30.0, 30.0),
                            5.0, torque_nm=7.5)
    assert joint.preload == pytest.approx(5000.0)
    assert joint.m_dec[0] / 1000 == pytest.approx(200.0) and joint.m_dec[1] / 1000 == pytest.approx(200.0)
    assert joint.slip == pytest.approx(0.2 * 4 * 5000.0)  # μ·n·F_p, μ a placeholder
    assert all(k == math.inf for k in joint.band.stiff) and all(k == math.inf for k in joint.band.soft)
    assert "rigid below decompression" in joint.model


def test_with_no_torque_the_band_runs_from_closed_to_zero_preload_about_the_compression_edge():
    """Two M5 20mm either side of the centroid in a 60mm contact: about its edge Σz² is 10² + 50² (2600mm²) a
    screw-squared; about its centroid 2 x 20² (800): the edge reading is 3.25x stiffer (the study: X's joints 6.85µm
    about the edge, 29.7 about the centroid)."""
    joint = js.face_to_face([(-20.0, 0.0), (20.0, 0.0)], (-30.0, 30.0, -10.0, 10.0), 5.0)
    assert joint.band.stiff[5] == math.inf  # closed: rigid
    assert joint.band.soft[5] == pytest.approx(10e3 * 2600)  # about v (levering along u), k at 10kN/mm
    assert joint.band.soft[5] / (10e3 * 800) == pytest.approx(3.25)
    assert joint.band.centre[5] == pytest.approx(2 * joint.band.soft[5])  # the middle of its compliance
    assert joint.band.soft[0] == joint.band.soft[1] == joint.band.soft[3] == math.inf  # along and about its screws
    assert joint.m_dec is None and joint.slip is None and joint.band.kind == "unverified"
    # the preload a screw needs to stay closed under 12.5N·m levering along u: 6M/(n·b)
    assert joint.closure(0.0, 12.5e3) == pytest.approx(6 * 12.5e3 / (2 * 60))


def test_a_2020_bracket_under_12_5nm_turns_18mrad_and_moves_4_5mm_at_250mm():
    band = js.bracket(20.0)
    turn = 12.5e3 / band.centre[4]
    assert turn * 1000 == pytest.approx(17.86, abs=0.01) and turn * 250 == pytest.approx(4.46, abs=0.01)
    assert (band.soft[4], band.stiff[4]) == pytest.approx((0.4e6, 1.8e6))
    assert band.centre[5] == pytest.approx(0.25 * 0.7e6) and band.soft[5] == 0.0  # out of plane: placeholder
    assert band.kind == "placeholder"


def test_two_brackets_and_the_45_series_and_a_single_bracket_in_torsion():
    two = js.bracket(20.0, 2)
    assert (two.soft[4], two.centre[4], two.stiff[4]) == pytest.approx((0.6e6, 1.4e6, 4.5e6))
    assert js.bracket(45.0).centre[4] == pytest.approx(8e6)
    assert js.series_of(40.0) == 40 and js.series_of(30.0) == 30
    pivot = js.bracket(40.0, in_torsion=True)
    assert pivot.soft[3] == 0.0 and "friction pivot" in pivot.model


def test_a_joining_plate_and_a_brace():
    """The research's brace: two T-nut connections at 30kN/mm each in series (k_b 15kN/mm) at a 100mm: 75 kN·m/rad,
    about 10x a 45-series bracket."""
    assert js.brace(15e3, 100.0) / 1e6 == pytest.approx(75.0)
    assert js.brace(15e3, 100.0) / js.bracket(45.0).centre[4] == pytest.approx(9.375)
    assert js.joining_plate([15.0, 15.0]) == pytest.approx(20e3 * 450)


def test_an_unclassified_joint_is_bounded_rigid_to_pinned():
    band = js.bounded("left.feet: 2 M5 a leg")
    assert band.kind == "bounded" and "bounded, not modelled" in band.model
    assert all(k == math.inf for k in band.stiff) and band.soft[3:] == (0.0, 0.0, 0.0)


class Plate(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.slab = Box(80 * mm, 60 * mm, 6 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=x, y=y) for x in (-20 * mm, 20 * mm)
                                                   for y in (-20 * mm, 20 * mm)]).through(self.slab.top)
        self.tip_frame = Datum.frame(at=(40 * mm, 0 * mm, 3 * mm), normal="+x")
        self.port("tip", self.tip_frame)


class Block(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=x, y=y) for x in (-20 * mm, 20 * mm)
                                                        for y in (-20 * mm, 20 * mm)]).through(self.body.top)
        self.end_frame = Datum.frame(at=(-40 * mm, 0 * mm, -10 * mm), normal="-x")
        self.port("end", self.end_frame)


class Pair(Assembly):
    def build(self):
        self.block = Block()
        self.plate = Plate()

    def checks(self):
        yield screw_fits(M5, 16 * mm, through=self.plate.holes, into=self.block.taps, torque=7.5 * N * m)
        yield holds(self.plate, self.block, supports=Support(self.block.end, "fixed"),
                    loads=Load(self.plate.tip, (0 * N, 0 * N, 30 * N), kind="short"))


@pytest.fixture(scope="module")
def pair():
    return build(Pair())


def test_screw_fits_takes_a_torque_and_records_its_preload(pair):
    [fit] = [c for c in pair.checks if c.name.startswith("screw_fits")]
    assert fit.passed, fit.message
    [pre] = [i for i in fit.inputs if i.name == "preload"]
    assert pre.value.startswith("5000N to 7500N a screw at 7.5N·m: T/(K·d), K 0.3 to 0.2"), pre.value


def test_screw_fits_refuses_a_torque_that_is_not_one():
    with pytest.raises(Exception, match="expected a torque"):
        screw_fits(M5, 16 * mm, through=Plate().holes, into=Block().taps, torque=7.5 * mm)


def test_holds_says_a_spread_patterns_stiffness_is_tip_oks_and_names_the_paths_own_give(pair):
    [c] = [c for c in pair.checks if c.name.startswith("holds")]
    assert c.passed, c.message
    assert "1 spread screw pattern rigid in both bounds for strength (their stiffness is in tip_ok)" in c.message
    assert "the short loads: the path's own give " in c.message, c.message
````

Modify `tests/structure/test_holds.py`:

````diff
@@ -49,7 +49,7 @@ def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear_within_1_percent():
     I, A = 10 * 10 ** 3 / 12, 100.0
     expected = 2 * 100 ** 3 / (3 * E * I) + 2 * 100 / (5 / 6 * G * A)
     assert c.passed and c.measured.value == pytest.approx(expected, rel=0.01)
-    assert "moves its loads" in c.message
+    assert "the path's own give" in c.message
 
 
 class Stubby(Assembly):
````

Modify `tests/structure/test_laps.py`:

````diff
@@ -99,7 +99,7 @@ def test_the_rigid_bounds_plies_act_as_one_section(seam):
     E, I = 1500.0, 58 * 10 ** 3 / 12
     solid = F * 176 ** 3 / (3 * E * I)
     assert c.measured.value == pytest.approx(solid, rel=0.25)
-    assert "moves its loads" in c.message
+    assert "the path's own give" in c.message
 
 
 def test_a_rigid_laps_moment_pries_its_screws(seam):
````

Modify `tests/structure/test_r1_extrusion.py`:

````diff
@@ -46,7 +46,7 @@ def test_the_cantilever_bends_as_its_catalog_section_says(post):
     adds under 1%)."""
     [c] = post.checks
     expected = 10 * 300 ** 3 / (3 * 69000 * 7420)
-    moved = float(c.message.split("moves its loads ")[1].split("mm")[0])
+    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
     assert moved == pytest.approx(expected, rel=0.01), c.message
 
 
@@ -87,7 +87,7 @@ def test_a_profile_of_your_own_names_its_makers_j_and_section():
     assert "J 1.88e+04mm⁴ (item Profile 8 40x40 (0.0.026.03), maker: A 9.16cm²" in record, record
     assert "0.1 of its smaller I" not in record and "typical" not in record.split("J 1.88e+04")[1].split(";")[0]
     assert "the maker's catalogue section: item Profile 8 40x40 (0.0.026.03), maker" in record, record
-    moved = float(c.message.split("moves its loads ")[1].split("mm")[0])
+    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
     assert moved == pytest.approx(10 * 300 ** 3 / (3 * 69000 * 139600), rel=0.025), c.message  # shear adds 1.6%
 
 
@@ -126,7 +126,7 @@ def test_a_2040_bends_about_the_axis_its_placement_gives(attrs, i):
     """T5 minor: the catalog section's axes follow the part's placement: F·L³/(3EI) with the I its turn puts across
     the load (shear adds under 2%)."""
     [c] = build(type("T", (Turned,), attrs)()).checks
-    moved = float(c.message.split("moves its loads ")[1].split("mm")[0])
+    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
     assert moved == pytest.approx(10 * 300 ** 3 / (3 * 69000 * i), rel=0.025), c.message
````

Modify `tests/structure/test_r1_holds_vacuous.py`:

````diff
@@ -98,7 +98,7 @@ def test_members_joined_only_by_t_nuts_off_the_path_fail_naming_the_fix():
     assert not c.passed and c.code == "bad-load", c.message
     assert "bed–left and bed–right share no joint on the path" in c.message, c.message
     assert "T-slot joints (a T-nut in its slot, a bracket) are read only on the path" in c.message, c.message
-    assert "R2's joint_ok" in c.message and FIX in c.message, c.message
+    assert "a bracket's stiffness is tip_ok's" in c.message and FIX in c.message, c.message  # R2: no joint_ok
 
 
 def test_members_apart_fail_the_same_way_naming_the_parts_between():
````

Modify `tests/test_e1_discovery.py`:

````diff
@@ -43,7 +43,7 @@ def test_the_worked_example_builds_and_holds():
     assert "2 parts, 1 joints" in held.message
     # the page's quoted result (the final review's m7)
     assert "the worst member at x0.0567 of its allowable" in held.message
-    assert "moves its loads 1.71mm to 1.71mm" in held.message and "tower L/d 4.3: approximate" in held.message
+    assert "the path's own give 1.71mm to 1.71mm" in held.message and "tower L/d 4.3: approximate" in held.message
     [fits] = [c for c in result.checks if c.name.startswith("screw_fits")]
     assert "x0.0249 of its capacity, head bearing governs" in fits.message
     text = structure_text()
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/structure/test_r2_joints.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'joint_springs'`; `screw_fits(..., torque=)` is a `TypeError`; the holds words are E1's.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `src/aicad/checks.py`:

````diff
@@ -730,6 +730,7 @@ class ScrewFits(Declaration):
     load: Quantity | None = None
     shear: Quantity | None = None
     kind: str = "sustained"
+    torque: Quantity | None = None  # R2 (spec §2): the tightening torque, a face-to-face joint's preload in tip_ok
 
     def default_name(self) -> str:
         from aicad.hole.checks import size_name
@@ -765,7 +766,7 @@ class Reach(Declaration):
 
 @declares
 def screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None, kind: str | None = None,
-               name: str | None = None) -> ScrewFits:
+               torque=None, name: str | None = None) -> ScrewFits:
     """A screw of `length` (a socket head's under its head, ISO 4762; a flat head's overall, ISO 10642) through
     `through`, a `hole.clearance` `Holes` of one direct child, into `into`, a `hole.insert`, `hole.pilot` or
     `hole.tapped` `Holes` of another (M6a spec §4), or a `hole.nut_trap` (D1), or several parts' holes of one kind
@@ -786,7 +787,10 @@ def screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None,
     (given only with a load):
     when the fit passes, each screw is rated against what the printed parts hold (pull-out, its head's bearing, slip or
     the shank's bearing; `aicad help structure`) and the check fails on a rating over 1; a fastener with no data warns
-    `capacity-unknown`."""
+    `capacity-unknown`. `torque` (R2, spec §2) the torque the screws are tightened to: their preload F = T/(K·d), K
+    0.2 to 0.3, in the record, and in `tip_ok` the joint's preload (closed below its decompression moment; without it
+    the joint's band runs from closed to zero preload). No torque table for screws into tapped aluminium is sourced:
+    state yours."""
     from aicad.catalog import Bolt
     from aicad.core.features import Holes
 
@@ -846,10 +850,15 @@ def screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None,
                          code="bad-check-args", source=source)
     if isinstance(into, tuple):
         _one_kind(into, forces, source)
+    if torque is not None:
+        torque = require(torque, "torque", "screw_fits torque (the tightening torque: torque=0.5*N*m)", source)
+        if not torque.value > 0:
+            raise ModelError(f"screw_fits torque= is the torque the screws are tightened to, over 0, got {torque}",
+                             code="bad-check-args", source=source)
     if kind is not None and load is None and shear is None:
         raise ModelError(f"screw_fits kind={value_text(kind)} rates a load, and there is none: give load= or shear= with it "
                          f"(alone it checks the fit only)", code="bad-check-args", source=source)
-    return ScrewFits(screw, length, through, into, *forces, kind or "sustained", name=name, source=source)
+    return ScrewFits(screw, length, through, into, *forces, kind or "sustained", torque, name=name, source=source)
 
 
 def _port_holes(value):
````

Modify `src/aicad/kernel/connections.py`:

````diff
@@ -104,7 +104,7 @@ class Jointed:
 
 
 SLOT_HOLD = ("a T-nut in its slot", "Misumi rates a bracket with its screws and T-nuts, not a T-nut's hold in its slot "
-             "alone: the bracket's allowable is R2's joint_ok")
+             "alone: a bracket's stiffness is tip_ok's (R2), its strength unrated")
 
 
 def _in_slot(x: Built, y: Built) -> tuple | None:
````

Modify `src/aicad/kernel/hole_checks.py`:

````diff
@@ -584,6 +584,15 @@ def measure_screw_fits(node: Built, decl, profile) -> Outcome:
     note = note_of(t_built.part) if callable(note_of) else None
     if note and (o.status == PASS or f"{size_name(decl.screw)}x" in o.message):
         o = replace(o, message=f"{o.message} ({note})")
+    torque = getattr(decl, "torque", None)
+    if torque is not None:  # R2 (spec §2): its preload, F = T/(K·d), K 0.2 to 0.3
+        from aicad.checks import Input
+        from aicad.structure.data import PRELOAD, cite, preload
+
+        d = decl.screw.d.value
+        lo, hi = preload(torque.value, d, 0.3), preload(torque.value, d, 0.2)
+        o = replace(o, inputs=(*o.inputs, Input("preload", f"{lo:.4g}N to {hi:.4g}N a screw at {torque}: T/(K·d), "
+                                                           f"K 0.3 to 0.2", "derived", cite(PRELOAD))))
     return o
````

Modify `src/aicad/kernel/structure.py`:

````diff
@@ -1075,7 +1075,8 @@ def _t_slot_text(g, path: list, lonely: list, between: list, unread: list) -> st
     hardware = [h for h in g.kids if any(h in hs for *_, hs in unread)]  # in the tree's order
     call = _holds_call(list(dict.fromkeys(path + between + hardware)))
     return (f"{'; '.join(said)}. T-slot joints (a T-nut in its slot, a bracket) are read only on the path, their "
-            f"capacity unknown until R2's joint_ok: put them on it, {call} with the same loads and supports")
+            f"capacity unknown (a bracket's stiffness is tip_ok's): put them on it, {call} with the same loads and "
+            f"supports")
 
 
 def _unreached_text(g, path: list, lost: list) -> str:
@@ -1309,9 +1310,13 @@ def verdict(node, decl, model, path: Path, readings: list, profile):
                 moves.append(f"{case.name} closes its wraps {_mm(pair['rigid'].closing)} (joints rigid) to "
                              f"{_mm(pair['pinned'].closing)} (pinned)")
             else:
-                moves.append(f"{case.name} moves its loads {_mm(pair['rigid'].deflection)} to "
+                moves.append(f"{case.name}: the path's own give {_mm(pair['rigid'].deflection)} to "
                              f"{_mm(pair['pinned'].deflection)}")
     groups = (f", {len(model.held_joints)} support screw groups" if model.held_joints else "")
+    spread = [j for j in model.joints if j.pattern == "spread"]
+    if spread:  # R2 (spec §2): a spread pattern is rigid for strength; its stiffness is the tip check's
+        groups += (f", {len(spread)} spread screw pattern{'s' if len(spread) > 1 else ''} rigid in both bounds for "
+                   f"strength (their stiffness is in tip_ok)")
     slid = sum(1 for kind, *_, only in model.bonds if kind == "slide" and only == "rigid")
     groups += f", {slid} sliding joints" if slid else ""
     for kind in ("guide", "drive"):  # R2
````

Create `src/aicad/structure/joint_springs.py`:

````python
"""R2 (spec §2): joints that bend. Each screw group E1 recognises gets a rotational stiffness band; rigid and pinned
remain only as outer bounds.

- **Face to face** (plate on plate, a plate on a block, an extrusion's end face: E1's spread patterns): rigid below
  decompression, M_dec ≈ ΣF_p·b/6 for a contact b wide; above it Σk·z² with k 10–25kN/mm a screw (Macillo, an
  unverified extrapolation at zero preload), z each screw's distance from the contact's compression edge (an
  unpreloaded joint in contact pivots there). The preload comes from a stated torque, F = T/(K·d), K 0.2–0.3; with
  none the band runs from closed (its stiff end) to zero preload (its soft end), and a closure break-even says what
  preload would keep it closed. `slips` compares the shear with μ·n·F_p.
- **T-slot hardware** (R1's `Bracket` and its kin), from the research's joint table, test-anchored on one row only
  (Güler & Karagülle, a Bosch 45-series bracket 7–11 kN·m/rad, scaled by size³): a bracket's row is its own series
  (its leg's size); two on opposite faces 2x (1.5–2.5x); out of plane or in the member's torsion 0.25x (pinned to 1x,
  a placeholder), and a single bracket in a member's torsion turns about its own leg's screw, a friction pivot: with
  no torque its row has no basis (`pivot`); end taps rigid below M_dec then a band; a joining plate Σk_s·r² a leg; a
  diagonal brace k_b·a²/2; a rail on T-nuts bounded.
- **Unclassified** (a stubby part's group, the router's machined foot angles): rigid to pinned, "bounded, not
  modelled". The EC3 component method with the aluminium lip coefficient is calibrated on T-stubs, and no test
  anchors a machined angle: it is not used.

Units N, mm, N·mm/rad. Pure."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.structure.data import Factor, preload
from aicad.structure.springs import Band, middle

NOTE = "docs/superpowers/research/research_notes/Router stiffness and machining rules/joint_rotational_stiffness.md"
MACILLO = Source("Macillo 2013 thesis, Tables 3.4 and 3.8 (R2 research)", "a screw in aluminium 8.6 to 12.7 kN/mm a "
                 "two-ended specimen, about 10 to 25 kN/mm an engagement; a T-nut 32 to 37 kN/mm before slip",
                 "public", url="https://www.fedoa.unina.it/9444/7/Macillo_thesis_2013_def.pdf",
                 note="unverified extrapolation: a screw's spring at zero preload (the research's fact-check)")
DECOMPRESSION = Source("R2 research: joint rotational stiffness", "a preloaded face-to-face joint is near-rigid below "
                       "M_dec ≈ ΣF_p·b/6 (a solid b-wide contact); above it S ≈ Σk·z²", "typical", url=NOTE,
                       note="derived")
GULER = Source("Güler & Karagülle, LAJSS 13 (2016) 1499-1514, Table 8 (R2 research)", "a Bosch 45-series L-frame's "
               "bracket 7 to 11 kN·m/rad, fitted to its natural frequencies", "public", url=NOTE,
               note="one test; the other series scaled by size³ (derived)")
JOINT_TABLE = Source("R2 research: joint rotational stiffness, the joint table", "rows for brackets, end taps, "
                     "joining plates and braces", "typical", url=NOTE, note="derived and unverified rows, as labelled")
SLIP_MU = Factor(0.2, Source("R2 research: joint rotational stiffness", "μ ≈ 0.2 in its worked slip example",
                             "typical", url=NOTE, note="placeholder: no sourced friction coefficient for bare or "
                                                       "anodised 6061 faying faces; `slips` warns until one is fetched"))
K_SCREW = (10e3, 25e3)  # N/mm a screw after decompression: the soft and stiff end (MACILLO)
NUT_FACTOR = (0.3, 0.2)  # K in F = T/(K·d): the soft (less preload) and stiff end (structure.data.PRELOAD)

# a bracket's in-plane row by its series (its leg's size, mm): (central, soft, stiff) N·mm/rad, kind (JOINT_TABLE)
BRACKET_ROWS = {20: (0.7e6, 0.4e6, 1.8e6, "derived"), 30: (2.5e6, 1.5e6, 6e6, "derived"),
                40: (5.5e6, 3.5e6, 14e6, "derived"), 45: (8e6, 5e6, 20e6, "derived")}
TWO_BRACKETS = (2.0, 1.5, 2.5)  # x a single bracket: central, soft, stiff
OUT_OF_PLANE = (0.25, 0.0, 1.0)  # x in-plane: central, soft (pinned), stiff; a placeholder
END_TAP = {20: (1.5e6, 0.5e6, 5e6), 40: (10e6, 3e6, 30e6), 45: (10e6, 3e6, 30e6)}  # after M_dec; unverified
T_NUT_SLIP = (20e3, 10e3, 35e3)  # N/mm a T-nut below slip, a joining plate's: central, soft, stiff; unverified at M5


@dataclass(frozen=True)
class FaceToFace:
    """A face-to-face joint's reading: `band` its bending about its two in-plane rows (u, v: dofs 4 and 5 of its
    frame; along and about its screws rigid), `m_dec` (u, v) its decompression moments (N·mm, None with no preload),
    `slip` its friction capacity μ·n·F_p (N, None with no preload), `preload` a screw's (N, its band's soft end, or
    None), `n` its screws, `width` (u, v) its contact's extent, `model` in words."""

    band: Band
    m_dec: tuple | None
    slip: float | None
    preload: float | None
    n: int
    width: tuple
    model: str

    def closure(self, moment_u: float, moment_v: float) -> float:
        """The preload a screw needs (N) to keep the joint closed under these moments: 6M/(n·b) about each row."""
        return max(6 * abs(moment_u) / (self.n * self.width[1]) if self.width[1] > 0 else 0.0,
                   6 * abs(moment_v) / (self.n * self.width[0]) if self.width[0] > 0 else 0.0)


def _edge_sum(coords: list, lo: float, hi: float) -> float:
    """Σz² of the screws' `coords` about the contact's compression edge: the smaller of the sums about its two edges
    (the edge a moment's sign presses: the softer reading, both signs being read)."""
    return min(sum((c - lo) ** 2 for c in coords), sum((hi - c) ** 2 for c in coords))


def face_to_face(points: list, edge: tuple, d: float, torque_nm: float | None = None) -> FaceToFace:
    """A face-to-face joint of screws at `points` ((u, v) from their centroid, mm) through a contact `edge` (u_min,
    u_max, v_min, v_max from the centroid), each of diameter `d` (mm), tightened to `torque_nm` (N·m) or not stated.
    Rows: its frame's (n the screws' axis, u, v); bending about u (dof 4) levers along v, about v (dof 5) along u."""
    n = len(points)
    us, vs = [p[0] for p in points], [p[1] for p in points]
    u_lo, u_hi, v_lo, v_hi = edge
    width = (u_hi - u_lo, v_hi - v_lo)
    about_u = [k * _edge_sum(vs, v_lo, v_hi) for k in K_SCREW]  # soft, stiff (N·mm/rad)
    about_v = [k * _edge_sum(us, u_lo, u_hi) for k in K_SCREW]
    inf = math.inf
    if torque_nm is None:
        stiff = (inf, inf, inf, inf, inf, inf)  # closed: rigid
        soft = (inf, inf, inf, inf, about_u[0], about_v[0])  # zero preload: Σk·z², k at its soft end
        fp = None
        words = (f"{n} M{d:g} face to face, no torque stated: closed (rigid) to zero preload, Σk·z² about its "
                 f"compression edge, k {K_SCREW[0] / 1000:g} to {K_SCREW[1] / 1000:g}kN/mm (Macillo, unverified)")
        m_dec, slip = None, None
    else:
        fp = preload(torque_nm, d, NUT_FACTOR[0])  # the soft end's: K 0.3, less preload
        stiff = soft = (inf,) * 6  # rigid below decompression, checked after the solve
        m_dec = (n * fp * width[1] / 6, n * fp * width[0] / 6)
        slip = SLIP_MU.value * n * fp
        words = (f"{n} M{d:g} face to face at {torque_nm:g}N·m: F_p {fp:.3g}N a screw (T/(K·d), K 0.3), rigid below "
                 f"decompression ({m_dec[0] / 1000:.3g} and {m_dec[1] / 1000:.3g}N·m, ΣF_p·b/6)")
    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
    kind = "unverified" if torque_nm is None else "derived"
    return FaceToFace(Band(stiff, centre, soft, kind, words, (MACILLO, DECOMPRESSION)), m_dec, slip, fp, n, width,
                      words)


def bounded(words: str) -> Band:
    """An unclassified joint, rigid to pinned (its rotations free at the soft end), "bounded, not modelled"."""
    inf = math.inf
    stiff = (inf,) * 6
    soft = (inf, inf, inf, 0.0, 0.0, 0.0)
    return Band(stiff, stiff, soft, "bounded", f"{words} (bounded, not modelled: rigid to pinned)", ())


def series_of(size: float) -> int:
    """A bracket's series from its leg (mm): the nearest of the table's 20, 30, 40 and 45."""
    return min(BRACKET_ROWS, key=lambda s: abs(s - size))


def bracket(size: float, count: int = 1, *, in_torsion: bool = False) -> Band:
    """A T-slot corner's rotational band (N·mm/rad) from `count` brackets of a `size` leg (mm, its series), in plane
    (dof 4: about the corner's axis) and out of plane (dof 5: 0.25x, a placeholder); `in_torsion` the member's
    torsion through a single bracket, a friction pivot about its leg's screw: no basis with no torque, so its soft end
    is pinned there (dof 3)."""
    series = series_of(size)
    c, lo, hi, kind = BRACKET_ROWS[series]
    if count >= 2:
        c, lo, hi = c * TWO_BRACKETS[0], lo * TWO_BRACKETS[1], hi * TWO_BRACKETS[2]
    inf = math.inf
    out_c, out_lo, out_hi = (OUT_OF_PLANE[0] * c, OUT_OF_PLANE[1] * lo, OUT_OF_PLANE[2] * hi)
    twist = (hi, c, 0.0) if (in_torsion and count == 1) else (out_hi, out_c, out_lo)
    stiff = (inf, inf, inf, twist[0], hi, out_hi)
    centre = (inf, inf, inf, twist[1], c, out_c)
    soft = (inf, inf, inf, twist[2], lo, out_lo)
    words = (f"{count} {series}-series bracket{'s' if count > 1 else ''}: {c / 1e6:.3g} kN·m/rad in plane "
             f"({lo / 1e6:.3g} to {hi / 1e6:.3g}; Güler & Karagülle's 45-series scaled by size³, derived), out of plane "
             f"0.25x (placeholder)")
    if in_torsion and count == 1:
        words += "; in its member's torsion a friction pivot about its leg's screw: pinned at the soft end"
    return Band(stiff, centre, soft, "placeholder" if count == 1 else kind, words, (GULER, JOINT_TABLE))


def joining_plate(radii: list) -> float:
    """A joining plate's leg (N·mm/rad, its central figure): Σk_s·r² over its T-nuts at `radii` (mm) from the leg's
    centre, k_s 20kN/mm (T_NUT_SLIP), valid below slip; the plate's two legs in series."""
    return T_NUT_SLIP[0] * sum(r * r for r in radii)


def brace(k_axial: float, a: float) -> float:
    """A diagonal brace across a corner at `a` mm (N·mm/rad): k_b·a²/2, its end connections in series in k_b."""
    return k_axial * a * a / 2
````

Modify `src/aicad/structure/joints.py`:

````diff
@@ -14,8 +14,8 @@ NOISE = 1e-6  # N: a share this small is the solver's float noise, not a load (n
 # batch 8 (M9): a joint with no printed ply (a bracket into a T-nut, a BK10 on a plate): what `rate` rates is the
 # plastic's hold, so neither its pull nor its shear is rated
 METAL_UNKNOWN = ("metal on metal: capacity unknown (the screw's own strength, its thread's and the parts' are not "
-                 "rated until R2's joint_ok): check the screw's proof load and its thread's strip-out against this "
-                 "load from their makers' data")
+                 "rated: tip_ok reads a face-to-face joint's slip and decompression (R2), not its proof load): check "
+                 "the screw's proof load and its thread's strip-out against this load from their makers' data")
 
 
 def _sc(m) -> str:
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/structure/test_r2_joints.py tests/structure/test_fuzz_r2_joints.py tests/structure/test_holds.py tests/structure/test_laps.py tests/structure/test_r1_extrusion.py tests/structure/test_r1_holds_vacuous.py tests/test_e1_discovery.py tests/structure/test_joints.py tests/holes/test_checks.py tests/holes/test_r1_screw_fits_groups.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/structure/test_fuzz_r2_joints.py`:

````python
"""R2 Task 4's properties: a face-to-face joint's edge reading is never softer than its centroid's (the parallel-axis
theorem), its band is ordered, its decompression moment grows with the torque and its closure break-even inverts it;
every bracket band is ordered and two brackets are never softer than one."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.structure import joint_springs as js

coord = st.floats(-40.0, 40.0)


@given(st.lists(st.tuples(coord, coord), min_size=2, max_size=8, unique=True), st.floats(0.5, 20.0),
       st.floats(0.5, 20.0), st.sampled_from([3.0, 4.0, 5.0, 6.0]))
def test_a_face_to_face_joints_edge_reading_and_band(points, du, dv, d):
    mu = sum(p[0] for p in points) / len(points)
    mv = sum(p[1] for p in points) / len(points)
    pts = [(u - mu, v - mv) for u, v in points]
    edge = (min(p[0] for p in pts) - du, max(p[0] for p in pts) + du, min(p[1] for p in pts) - dv,
            max(p[1] for p in pts) + dv)
    joint = js.face_to_face(pts, edge, d)
    centroid_u = 10e3 * sum(p[1] ** 2 for p in pts)
    assume(centroid_u > 0)
    assert joint.band.soft[4] >= centroid_u * (1 - 1e-12)
    for k in range(6):
        assert joint.band.soft[k] <= joint.band.centre[k] <= joint.band.stiff[k]
    lo, hi = js.face_to_face(pts, edge, d, 1.0), js.face_to_face(pts, edge, d, 4.0)
    assert hi.m_dec[0] > lo.m_dec[0] and hi.slip > lo.slip
    moment = 0.37 * lo.m_dec[0]
    assert math.isclose(lo.closure(moment, 0.0) * lo.n * lo.width[1] / 6, moment, rel_tol=1e-9)


@given(st.floats(15.0, 50.0), st.booleans())
def test_bracket_bands_are_ordered_and_two_are_stiffer_than_one(size, torsion):
    one, two = js.bracket(size, 1, in_torsion=torsion), js.bracket(size, 2, in_torsion=torsion)
    for band in (one, two):
        for k in range(6):
            assert band.soft[k] <= band.centre[k] <= band.stiff[k]
    for k in (4, 5):
        assert two.soft[k] >= one.soft[k] and two.stiff[k] >= one.stiff[k]
````

Run: `uv run pytest tests/structure/test_fuzz_r2_joints.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/checks.py src/aicad/kernel/connections.py src/aicad/kernel/hole_checks.py src/aicad/kernel/structure.py src/aicad/structure/joint_springs.py src/aicad/structure/joints.py tests/structure/test_fuzz_r2_joints.py tests/structure/test_holds.py tests/structure/test_laps.py tests/structure/test_r1_extrusion.py tests/structure/test_r1_holds_vacuous.py tests/structure/test_r2_joints.py tests/test_e1_discovery.py
git commit -m "R2 Task 4: joints that bend: face to face about its compression edge (decompression, slip, closure break-even), the T-slot rows, unclassified bounded; screw_fits(torque=); holds names the path's own give and spread patterns' stiffness as tip_ok's

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 5: Members: the plate band, the It band, drawn T-slots held to their open wall's J, `_core` validated (OCCT-053 to 055) (model: standard)

Spec §3; §8 task 5; §11.1 "Plates", "Torsion"; §11.3 "A drawn 40×40".
- **The plate band** (`member_bands.plate(width, depth, length) -> MemberBand | None`): a section at least 5x wider than deep (`PLATE_RATIO`) and shorter than 3x its width along its member (`BEAM_ASPECT`) is banded around its member's bending compliance: stiff end x0.284 (support along all four edges, Batista's 0.00406235 against the strip's 5/384), soft end x2 in its plane (corner points: 0.025507 and Li's point load 0.039142, 1.78 and 1.71x, rounded up) and x3 out of it (the router base's plate FE under point ties: `BASE_FE`). `versus_member` turns a plate coefficient into a factor on aicad's E·I member.
- **The It band** (`torsion(j, i_min, typical)`): a typical It 0.10 to 0.15·I (item and Bosch Rexroth data).
- **Drawn T-slot sections** (`kernel.sections._slotted`): a holed region whose outline is not convex reads the open-wall J, never Bredt's closed cell; a tube is still a closed cell.
- **`_core`'s loops validated** (`_plausible`): OCCT's `BRepOffsetAPI_MakeOffset` gives a wrong offset loop on some outlines (OCCT-053): refused, the core read loop by loop. OCCT-054 avoided, OCCT-055 read alike; OCCT-048 widened. Each has its entry in `docs/superpowers/occt-issues.md` and a pure-OCP repro test asserting today's behaviour.

**Files:**
- Create: `src/aicad/structure/member_bands.py`.
- Modify: `docs/superpowers/occt-issues.md`, `src/aicad/kernel/sections.py`.
- Create (tests): `tests/occt/test_occt_053.py`, `tests/occt/test_occt_054.py`, `tests/occt/test_occt_055.py`, `tests/structure/test_r2_members.py`, `tests/structure/test_fuzz_r2_members.py`.
- Tests, edited: none.
- Run also: `tests/structure/test_sections.py`, `tests/structure/test_slicing.py`, `tests/structure/test_members.py`, `tests/structure/test_r1_extrusion.py`, `tests/occt/test_occt_048.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* E1's `kernel.sections` (`_core`, the slice's loops), `structure.data.PLATE_RATIO`.
- *Produces:* `aicad.structure.member_bands`: `BATISTA`, `CORNERS`, `LI_POINT`, `BASE_FE`, `TYPICAL_IT`, `PLATE_RATIO`, `BEAM_ASPECT`, `STIFF` (0.284), `SOFT_IN_PLANE` (2.0), `OUT_OF_PLANE_SOFT` (3.0), `IT_BAND`, `versus_member(coefficient, strip)`, `MemberBand(strong=(1, 1), weak=(1, 1), torsion=(1, 1), kind="derived", model="")` (each a (stiff, soft) factor) with `.factor(which, end)`, `plate(width, depth, length)`, `torsion(j, i_min, typical)`. `kernel.sections._slotted`, `_plausible`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/occt/test_occt_053.py`:

````python
"""OCCT-053: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` returns a silently wrong loop.

What: a disc r20 with a 4 x 4 square hole centred at (3, 2), offset inward by t 0.5 with intersection joins.
Expected: the core, the r19.5 disc (1194.59mm²) less the hole grown to 5 x 5 (25mm²): two loops, about 1169.6 net.
Actual: done, one wire (an arc of the outline and five lines cutting across to the hole) of about 391.8mm².

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-053 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/sections.py:_plausible and the catalog entry")


def _face():
    disc = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 20))
                                   .Edge()).Wire()
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((1, 0), (1, 4), (5, 4), (5, 0)):  # clockwise: a hole
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), disc)
    made.Add(hole.Wire())
    return made.Face()


def test_occt_053_an_inward_offset_returns_one_wrong_loop():
    op = BRepOffsetAPI_MakeOffset(_face(), GeomAbs_Intersection)
    op.Perform(-0.5)
    assert op.IsDone(), FIXED
    areas = []
    walk = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
    while walk.More():
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face(), g)
        areas.append(abs(g.Mass()))
        walk.Next()
    assert len(areas) == 1 and abs(areas[0] - 391.79) < 0.5, FIXED + f": {areas}"
````

Create `tests/occt/test_occt_054.py`:

````python
"""OCCT-054: `BRepOffsetAPI_MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way.

What: a 20mm square with a concentric r8 round hole, offset inward by t 0.5 (intersection joins), as built and as
`TopoDS.Face(face.Reversed())`.
Expected: either way the outline shrinks to 19 x 19 and the hole grows to r8.5.
Actual: as built the hole loop is r8.5; reversed it is r7.5 (shrunk), so a "retry reversed" would read wrong geometry.

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Intersection
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-054 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/kernel/sections.py (aicad never "
         "retries an offset reversed) and the catalog entry")


def _face():
    square = BRepBuilderAPI_MakePolygon()
    for x, y in ((-10, -10), (10, -10), (10, 10), (-10, 10)):
        square.Add(gp_Pnt(x, y, 0))
    square.Close()
    hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, -1)), 8))
                                   .Edge()).Wire()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), square.Wire())
    made.Add(hole)
    return made.Face()


def _hole_radius(face) -> float:
    op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
    op.Perform(-0.5)
    assert op.IsDone()
    walk = TopExp_Explorer(op.Shape(), TopAbs_EDGE)
    radii = []
    while walk.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(walk.Current()))
        if c.GetType() == GeomAbs_Circle:
            radii.append(c.Circle().Radius())
        walk.Next()
    assert radii
    return min(radii)


def test_occt_054_a_reversed_face_offsets_its_hole_the_wrong_way():
    f = _face()
    assert math.isclose(_hole_radius(f), 8.5, abs_tol=1e-6)
    assert math.isclose(_hole_radius(TopoDS.Face(f.Reversed())), 7.5, abs_tol=1e-6), FIXED
````

Create `tests/occt/test_occt_055.py`:

````python
"""OCCT-055: `BRepOffsetAPI_MakeOffset`'s collapse past a face's inscribed radius is ambiguous.

What: an inward offset past the inscribed radius of a single-edge disc r10 (t 10.5) and of a 30 x 16 rectangle (its
inscribed radius 8: t 8.001), intersection joins.
Expected: one answer for one fact (the walls fill the face): done with no wires, or not done, alike.
Actual: the disc is not done; the rectangle is done with no wires.

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-055 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/kernel/sections.py:_core (both "
         "readings end empty) and the catalog entry")


def _offset(face, t):
    op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
    try:
        op.Perform(-t)
    except Exception:  # noqa: BLE001 - OCCT refuses some offsets
        return "raised"
    if not op.IsDone():
        return "not done"
    walk, wires = TopExp_Explorer(op.Shape(), TopAbs_WIRE), 0
    while walk.More():
        wires += 1
        walk.Next()
    return f"done, {wires} wires"


def test_occt_055_a_collapse_reads_two_ways():
    disc = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10))
                                   .Edge()).Wire()
    rect = BRepBuilderAPI_MakePolygon()
    for x, y in ((-15, -8), (15, -8), (15, 8), (-15, 8)):
        rect.Add(gp_Pnt(x, y, 0))
    rect.Close()
    assert _offset(BRepBuilderAPI_MakeFace(gp_Pln(), disc).Face(), 10.5) in ("not done", "raised"), FIXED
    assert _offset(BRepBuilderAPI_MakeFace(gp_Pln(), rect.Wire()).Face(), 8.001) == "done, 0 wires", FIXED
````

Create `tests/structure/test_r2_members.py`:

````python
"""R2 Task 5 (spec §3, §11.1 "Plates", §11.3 "A drawn 40x40"): the plate band's coefficients against aicad's E·I
member (Batista within 1%, the corner rule's 1.78 and Li et al.'s 1.71, the stiff end 0.284), which members are
plates, a typical It's band, a drawn T-slot section held to its open wall's J (never Bredt's), and `_core`'s wrong
offset loop refused and read loop by loop (OCCT-053)."""
import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.kernel.sections import region
from aicad.parts.frame_data import EXTRUSIONS
from aicad.structure import member_bands as mb

Z = np.array([0.0, 0.0, 1.0])


def test_the_plate_coefficients_against_aicads_ei_member():
    assert mb.SS2 / mb.STRIP_UNIFORM == pytest.approx(1.0, abs=0.01)  # Batista's strip against 5/384
    assert mb.versus_member(mb.SS4, mb.STRIP_UNIFORM) == pytest.approx(0.284, abs=5e-4)
    assert mb.versus_member(mb.CORNER, mb.STRIP_UNIFORM) == pytest.approx(1.78, abs=0.005)
    assert mb.versus_member(mb.CORNER_POINT, mb.STRIP_POINT) == pytest.approx(1.71, abs=0.005)
    assert mb.STIFF == 0.284 and mb.SOFT_IN_PLANE == 2.0 and mb.OUT_OF_PLANE_SOFT == 3.0


def test_which_members_are_plates():
    table = mb.plate(width=200.0, depth=12.0, length=300.0)
    assert table is not None and table.weak == (0.284, 3.0) and table.strong == (0.284, 2.0)
    assert table.factor("weak", "centre") == pytest.approx((0.284 + 3.0) / 2)
    assert mb.plate(width=100.0, depth=12.0, length=600.0) is None  # a strip 6x longer than wide: a beam
    assert mb.plate(width=20.0, depth=20.0, length=300.0) is None  # a bar


def test_a_typical_it_is_a_band_of_ten_to_fifteen_percent_of_i():
    spec = EXTRUSIONS["HFS5-4040"]
    i_min = min(spec.ix.value, spec.iy.value)
    band = mb.torsion(spec.j.value, i_min, typical=True)
    assert band.torsion == pytest.approx((0.1 / 0.15, 1.0))  # the J carried is 0.1·I: its stiff end 0.15·I
    assert band.kind == "typical" and "no warping credit" in band.model
    assert mb.torsion(18800.0, 139600.0, typical=False).torsion == (1.0, 1.0)


def _rect(x0, x1, y0, y1):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def _disc(r, cx=0.0, cy=0.0, hole=False):
    e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1)), r)).Edge()
    return BRepBuilderAPI_MakeWire(e).Wire()


def _t_slot(bore: bool):
    """A drawn 40 x 40 T-slot section (mouth 8, lip 4.5, head 14 x 7): the feasibility study's."""
    shape = _rect(-20, 20, -20, 20)
    for s in (1, -1):
        for r in ((s * 20 - s * 4.5, s * 20, -4, 4), (s * 8.5, s * 15.5, -7, 7),
                  (-4, 4, s * 20 - s * 4.5, s * 20), (-7, 7, s * 8.5, s * 15.5)):
            x0, x1, y0, y1 = r
            shape = BRepAlgoAPI_Cut(shape, _rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))).Shape()
    if bore:
        shape = BRepAlgoAPI_Cut(shape, BRepBuilderAPI_MakeFace(_disc(4), True).Face()).Shape()
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    return TopoDS.Face(walk.Current())


def test_a_drawn_t_slot_section_is_held_to_its_open_walls_j():
    """E1's classifier read the bored section closed, 7.61cm⁴ (Bredt): at least 2.56x its own J, 4.0x item's 1.88."""
    bored, plain = region(_t_slot(True), Z), region(_t_slot(False), Z)
    assert bored.kind == plain.kind == "open"
    assert bored.j == pytest.approx(plain.j) and bored.j / 1e4 < 3.3  # the outline's open wall: 3.27cm⁴
    assert bored.j < 76080 / 2.3


def test_a_tube_is_still_a_closed_cell():
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-10, -10), (10, -10), (10, 10), (-10, 10)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    q = BRepBuilderAPI_MakePolygon()
    for x, y in ((-9, -9), (-9, 9), (9, 9), (9, -9)):
        q.Add(gp_Pnt(x, y, 0))
    q.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire())
    made.Add(q.Wire())
    assert region(made.Face(), Z).kind == "closed"


def test_a_wrong_offset_loop_is_refused_and_the_core_read_loop_by_loop():
    """OCCT-053: a disc r20 with a 4 x 4 hole at (3, 2): the offset's one 391.79mm² loop was taken as the core (an
    effective section 2.29x too stiff); refused, the loops' core is the r19.5 disc less the 5 x 5 hole, 1169.59."""
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((1, 0), (1, 4), (5, 4), (5, 0)):
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc(20))
    made.Add(hole.Wire())
    sec = region(made.Face(), Z, walls_t=0.5, phi=0.5)
    assert sec.core == "loops"
    core = 1169.5906
    assert sec.area_eff == pytest.approx((sec.area - core) + 0.5 * core, rel=1e-4)



def test_an_item_40x40_twists_230um_held_at_both_ends():
    """Spec §11.1 "Torsion" (the feasibility study: St Venant only, Hydro's G 26GPa): item's 40x40 (It 1.88cm⁴),
    400mm long, both ends held against twist, 50N at mid-span 150mm below its axis: about 230µm, the beam's bending
    made rigid so the twist alone is read. (The twin beams' 8 to 31µm, by end conditions, are the study's check.)"""
    from aicad.structure.frame import Beam, Frame, Tie, solve

    f = Frame()
    a, m, b = f.node((0.0, 0.0, 0.0)), f.node((200.0, 0.0, 0.0)), f.node((400.0, 0.0, 0.0))
    tool = f.node((200.0, 0.0, -150.0))
    for i, k in ((a, m), (m, b)):
        f.beams.append(Beam(i, k, 69000.0, 26000.0, 1e9, 1e12, 1e12, 18800.0, 0.0, 0.0, (0, 1, 0)))
    f.ties.append(Tie(m, tool, arm=True))
    sol = solve(f, {a: range(6), b: range(6)}, {tool: np.array([0.0, 50.0, 0.0, 0.0, 0.0, 0.0])})
    assert sol.u[tool][1] * 1000 == pytest.approx(230.0, rel=0.005)
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/occt/test_occt_053.py tests/occt/test_occt_054.py tests/occt/test_occt_055.py tests/structure/test_r2_members.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'member_bands'`; the drawn 40x40 reads Bredt's J; the OCCT repro tests pass already (they pin OpenCascade's behaviour, not aicad's).

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/occt-issues.md`:

````diff
@@ -767,6 +767,46 @@ Spec §3.4, §5.2 Draft; `faceops.draft`, `sweeps.tapered_prism`. (The native cr
 - **Found:** E1 Task 2 review (2026-10-11), fixed in E1 Fix A.
 - **Upstream:** candidate for upstream report (a two-circle annulus face is a minimal repro).
 - **Repro test:** `tests/occt/test_occt_048.py`: `MakeOffset(...).Perform(-t)`, t = 0.2, 0.5, 1, is not done on an r10 face with a concentric r8 hole (both joins) nor on a 20mm square with a concentric 18mm square hole (`GeomAbs_Intersection`); an eccentric hole, each loop alone, and the square ring with `GeomAbs_Arc` offset.
+- **Widened (R2 feasibility study, 2026-10-13):** with `GeomAbs_Intersection` it is not done on *any* face with an all-line hole, centred or not: a 4 x 4 hole at (12, 8) and a 16 x 10 at (8, 3) in a 40 x 30 rectangle, a triangular, hexagonal, L-shaped or 0.5mm-square hole, triangle and hexagon outlines with a square hole. A hole with an arc edge offsets; `GeomAbs_Arc` offsets all of these. It also depends on orientation (aicad-level): a FORWARD annulus floor is refused, a REVERSED counterbore floor offsets. aicad's handling is unchanged (`_loops_core`); R2's lints never offset (`docs/superpowers/research/research_notes/Router stiffness and machining rules/r2_feasibility/probes/pocket_width/repro_makeoffset_refusals.py`, cases D, G1–G3).
+
+### OCCT-053: `BRepOffsetAPI_MakeOffset` returns a silently wrong loop
+
+- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` on a holed planar face (`kernel/sections.py` `_core`, a printed member's core under its walls).
+- **Class:** wrong geometry (silent).
+- **Symptom:** a disc r20 with a 4 x 4 square hole at (3, 2), t 0.5: done, ONE wire (an arc of the outline and five lines cutting across to the hole) of area 391.79mm², where the core is the r19.5 disc (1194.59) less the grown 5 x 5 hole (25): about 1169.6. A disc r20 with an r10 hole 5mm off centre past the pinch (t over 2.5): `GeomAbs_Arc` is done with no wires; `GeomAbs_Intersection` gives one loop whose area grows with t (376, 879, 959 at t 2.6, 4, 7) where the true crescents are 453.5, 255.9 and 12.6. Before the guard `_core` took case one's loop: `core = "offset"` and an effective area 2.29x too stiff.
+- **Trigger:** the R2 feasibility study's `pw/repro_makeoffset_refusals.py` (cases F, H) and `pwc/check_makeoffset.py`; the guard's test `tests/structure/test_r2_members.py::test_a_wrong_offset_loop_is_refused_and_the_core_read_loop_by_loop`.
+- **Cause:** unknown.
+- **aicad's handling:** `kernel/sections.py` `_plausible`: an offset's loops are taken only when their net area is within 0.2·t·P + 8t² of the face's area less t·P (P every loop's perimeter); otherwise `_core` returns None and `_loops_core` reads the core loop by loop (1169.59 for case one).
+- **Status:** handled.
+- **Found:** R2 feasibility study (2026-10-13), guarded in R2 Task 5.
+- **Upstream:** candidate for upstream report (a disc with one small square hole is a minimal repro).
+- **Repro test:** `tests/occt/test_occt_053.py`: case one's single wire of about 391.8mm² (truth about 1169.6).
+
+### OCCT-054: `BRepOffsetAPI_MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way
+
+- **Operation / API:** `BRepOffsetAPI_MakeOffset(TopoDS.Face(face.Reversed()), join).Perform(-t)`.
+- **Class:** wrong geometry (silent).
+- **Symptom:** OCCT-048's r10/r8 annulus, reversed, gives loops r9.5 and r7.5 at t 0.5; the hole should grow to r8.5. A 20mm square with a concentric r8 hole is right as built (r8.5) and wrong reversed (r7.5), with both joins. So a "retry reversed" turns OCCT-048's refusal into silently wrong geometry.
+- **Trigger:** the R2 feasibility study's `pwc/repro_reversed_offset_wrong.py`.
+- **Cause:** unknown (the hole's orientation is not re-read on a reversed face).
+- **aicad's handling:** none needed: aicad never retries an offset on a reversed face (`kernel/sections.py`'s docstring says why); a refusal goes to `_loops_core`.
+- **Status:** handled (avoided).
+- **Found:** R2 feasibility study (2026-10-13).
+- **Upstream:** candidate for upstream report.
+- **Repro test:** `tests/occt/test_occt_054.py`: the square with an r8 hole, reversed, offsets its hole to r7.5.
+
+### OCCT-055: `BRepOffsetAPI_MakeOffset`'s collapse is ambiguous
+
+- **Operation / API:** `BRepOffsetAPI_MakeOffset(face, join).Perform(-t)` past a face's inscribed radius.
+- **Class:** misleading error.
+- **Symptom:** a single-edge disc r10 offset past its radius (t 10.5) is not done; a 30 x 16 rectangle past its inscribed radius 8 (t 8.001), or a disc of 2 to 4 arcs, is done with no wires. The same geometric fact (the walls fill the face) reads two ways.
+- **Trigger:** the R2 feasibility study's `pw/repro_makeoffset_refusals.py` (cases A, E) and `pw/probe_makeoffset_overshrink.py`.
+- **Cause:** unknown.
+- **aicad's handling:** `kernel/sections.py` `_core`: done with no wires is an empty core ([]); not done goes to `_loops_core`, whose outline offset is not done either, and then to `_rect_core`, which is empty when the walls fill it. Both readings end empty.
+- **Status:** handled.
+- **Found:** R2 feasibility study (2026-10-13).
+- **Upstream:** worth noting (the two answers should be one).
+- **Repro test:** `tests/occt/test_occt_055.py`: the disc past its radius not done, the rectangle past its inscribed radius done with no wires.
 
 ---
 
@@ -832,3 +872,6 @@ Behaviours that read like bugs but are documented OCCT semantics aicad had to le
 | OCCT-050 | `MakeFace(plane, wire, True)` segfaults on a small circle 1e200mm out (a DragChain of a 2e291mm stroke) | native crash | handled (avoided) | `test_occt_050.py` (aicad's guard: `tests/kernel/test_far_sketch.py`) |
 | OCCT-051 | `MakePipe` along a spine under about 3e-4mm returns an invalid solid, a third of πr²L under 1e-4mm (a straight cable's acos-noise arcs) | wrong geometry (detected) | handled | `test_occt_051.py` (aicad's guard: `tests/mech/test_w1_body_fixes.py`) |
 | OCCT-052 | `DistShapeShape(...).InnerSolution()` is never set for a compound holding a solid against a vertex inside it (a seated clip 4mm inside its plate read 4mm off; documented by type: a compound is not a solid) | wrong geometry (silent) | handled | `test_occt_052.py` (aicad's guard: `tests/mech/test_fuzz_w1_seated.py`) |
+| OCCT-053 | `MakeOffset` returns a silently wrong loop (a disc with a small square hole: one wire of 392mm² for a core of about 1170) | wrong geometry (silent) | handled | `test_occt_053.py` (aicad's guard: `tests/structure/test_r2_members.py`) |
+| OCCT-054 | `MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way | wrong geometry (silent) | handled (avoided) | `test_occt_054.py` |
+| OCCT-055 | `MakeOffset`'s collapse past the inscribed radius reads "not done" or "done, no wires" | misleading error | handled | `test_occt_055.py` |
````

Modify `src/aicad/kernel/sections.py`:

````diff
@@ -6,7 +6,11 @@ round it; else solid when convex or not thin, else thin open, ½∮t³/3 with th
 and the core under the walls by a 2D inward offset of the face (`BRepOffsetAPI_MakeOffset`, the walls' thickness;
 OCCT-048: it refuses a face whose hole is concentric, so a round's core is an exact annulus and a refused holed
 face's core its outline offset in less its holes offset out). Measured while planning: about 4ms a slice on the
-probe plotter's parts (97 slices, 0.38s; 0.42s with the core); an open wall's slice about 12ms."""
+probe plotter's parts (97 slices, 0.38s; 0.42s with the core); an open wall's slice about 12ms. R2: a holed region
+whose outline is well under its convex hull is slotted, read open, never Bredt's (spec §3); an offset whose loops
+are not the face's core (OCCT-053: silently wrong) is refused and read loop by loop; aicad never retries an offset on
+`face.Reversed()` (OCCT-054: it offsets a hole loop the wrong way), and reads "not done" and "done, no wires" past a
+face's inscribed radius alike, as an empty core (OCCT-055)."""
 import math
 from dataclasses import replace
 
@@ -253,7 +257,21 @@ def _core(face, t: float) -> list | None:
             outlines.append(f)
         area, c, S = props(f)
         out.append((area, c, S, -1.0 if inside else 1.0))
-    return out
+    return out if _plausible(face, t, out) else None
+
+
+def _plausible(face, t: float, loops: list) -> bool:
+    """R2 (OCCT-053): whether an inward offset's loops are the face's core: their net area within 0.2·t·P + 8t² of
+    the face's area less t·P (P every loop's perimeter: an offset by t removes about that). OCCT can report a
+    silently wrong single loop (a disc r20 with a 4 x 4 hole at (3, 2), t 0.5: one wire of 391.79mm² where the core is
+    about 1170): `_core` then read a section 2.29x too stiff; such a result is refused and `_loops_core` reads it."""
+    area = props(face)[0]
+    perimeter = sum(_length(w) for w in _wires(face))
+    expected = area - t * perimeter
+    net = sum(sign * a for a, _, _, sign in loops)
+    if expected <= 0:
+        return net <= 0.2 * t * perimeter + 8 * t * t
+    return abs(net - expected) <= 0.2 * t * perimeter + 8 * t * t
 
 
 def _rect_core(area: float, S, normal, centre, t: float) -> list:
@@ -270,6 +288,13 @@ def _rect_core(area: float, S, normal, centre, t: float) -> list:
     return [(cb * ch, np.asarray(centre), S_core, 1.0)]
 
 
+def _slotted(outer, normal) -> bool:
+    """R2: whether a holed region's outline is slotted: its own face fills less than `CONVEX` of its convex hull (a
+    tube's or a plate's outline fills it)."""
+    f = BRepBuilderAPI_MakeFace(outer, True).Face()
+    return not _convex(f, props(f)[0], normal)
+
+
 def _convex(face, area: float, normal) -> bool:
     """Whether a single-loop region fills `CONVEX` of its convex hull (seen along `normal`)."""
     a, b = _basis(normal)
@@ -292,6 +317,12 @@ def region(face, normal, walls_t: float = 0.0, phi: float = 1.0) -> Section:
             ci is not None and float(np.linalg.norm(ci[1] - circle_out[1])) <= CONCENTRIC for ci in circles_in):
         d_in = circles_in[0][0] if circles_in else 0.0
         kind, j = "round", torsion("round", area, perimeter, i2, round_d=(circle_out[0], d_in))
+    elif inner and _slotted(outer, normal):
+        # R2 (spec §3): an outline well under its convex hull with a hole in it is a slotted section (a drawn T-slot
+        # profile's bore), no closed cell: held to its open wall's J, never Bredt's (a drawn 40 x 40 read closed at
+        # 7.61cm⁴, at least 2.56x its own J by a Prandtl solve and 4.0x item's 1.88: the feasibility study §2.3)
+        kind = "open"
+        j = torsion(kind, area, perimeter, i2, wall=_wall(outer, normal))
     elif inner:
         oa, oc, oS = props(BRepBuilderAPI_MakeFace(outer, True).Face())
         _, oi2, _, _ = principal(oS, normal)
````

Create `src/aicad/structure/member_bands.py`:

````python
"""R2 (spec §3): members the beam can't read, banded.

- **Plates.** A plate (a section at least `PLATE_RATIO` times wider than it is deep, shorter than `BEAM_ASPECT` of its
  width along its member) is banded around its member's bending compliance (its E·I terms only; the axial, torsion
  and shear terms are the member's own). Its soft end x2 in its plane (corner points: 0.025507·q·a⁴/D at ν 0.3, three
  independent solves; 1.78x aicad's E·I member, and Li et al.'s point load 0.039142·P·a²/D 1.71x) and x3 out of it
  (point ties: the router base's plate FE 1.47x the x2 end); its stiff end x0.28 (support along all four edges:
  Batista's 0.00406235, 0.284x the member). A plate supported along two opposite edges, or edge-supported at an aspect
  of 3 or more, is a beam (Batista's strip, 0.01309368 against 0.01302) and not banded.
- **Extrusion torsion.** A catalogue section's It is the maker's where one is published; Misumi's labelled typical
  0.1·I is a band of 0.10–0.15·I (item's 20 x 20 0.097, item's and Bosch's 40 x 40s 0.13–0.15). No warping credit.

Pure."""
from dataclasses import dataclass

from aicad.cards._core import Source

BATISTA = Source("Batista, arXiv:1001.3016, Tables 2a and 4a", "a uniformly loaded square plate: simply supported on "
                 "all four edges 0.00406235·q·a⁴/D; on two opposite edges (ν 0.3) 0.01309368", "public",
                 url="https://arxiv.org/abs/1001.3016")
CORNERS = Source("R2 feasibility study (plate coefficients)", "a square plate on its four corners, uniform load: "
                 "0.025507·q·a⁴/D at ν 0.3", "typical",
                 note="three independent solves (a BFS plate FE, the research's Ritz, a Gorman-style series); T&W-K "
                      "Table 48 at ν 0.25 reproduced (0.0257); not the book's ν 0.3 line, 0.0249 (Marcus 1932)")
LI_POINT = Source("Li et al., Sci. Rep. 5:17054 (2015), Table 1", "a corner-supported square plate under a central "
                  "point load: 0.039142·P·a²/D", "public", url="https://www.nature.com/articles/srep17054")
BASE_FE = Source("R2 feasibility study (the base)", "the router base's plate FE under point ties: 1.47x the corner "
                 "rule's x2 end out of its plane", "typical", note="derived; a plate FE, not a test")
TYPICAL_IT = Source("item and Bosch Rexroth profile data (R1 research)", "It/I: item's 20 x 20 0.097, item's and "
                    "Bosch's 40 x 40s 0.13 to 0.15", "typical", note="Misumi publishes no It")

NU = 0.3
SS4 = 0.00406235  # Batista, all four edges simply supported
SS2 = 0.01309368  # Batista, two opposite edges
CORNER = 0.025507  # corners, uniform load (CORNERS)
CORNER_POINT = 0.039142  # corners, a central point load (LI_POINT)
STRIP_UNIFORM = 5 / 384  # a simply supported strip's δ under a uniform load: 5qL⁴/384EI
STRIP_POINT = 1 / 48  # under a central point load: PL³/48EI
PLATE_RATIO = 5.0  # a section wider than this times its depth is a plate (E1's `structure.data.PLATE_RATIO`)
BEAM_ASPECT = 3.0  # a plate this many times longer than wide is a beam (Batista's strip)
OUT_OF_PLANE_SOFT = 3.0  # point ties out of plane (BASE_FE)
IT_BAND = (0.10, 0.15)  # x I, a typical It's band (TYPICAL_IT)


def versus_member(coefficient: float, strip: float) -> float:
    """A plate coefficient against aicad's E·I member of the same span: coefficient / strip x (1 − ν²) (D is
    E·t³/12(1 − ν²), the member's I is t³/12 a unit width)."""
    return coefficient / strip * (1 - NU ** 2)


SOFT_IN_PLANE = 2.0  # x the member's bending compliance: corner points (1.78 uniform, 1.71 point: rounded up)
STIFF = round(versus_member(SS4, STRIP_UNIFORM), 3)  # 0.284: support along all four edges


@dataclass(frozen=True)
class MemberBand:
    """A member's band: factors on its bending compliance about its section's strong (in-plane) and weak (out of
    plane) axes, and on its torsion compliance, each `(stiff, soft)`; `kind` and `model` its words."""

    strong: tuple = (1.0, 1.0)
    weak: tuple = (1.0, 1.0)
    torsion: tuple = (1.0, 1.0)
    kind: str = "derived"
    model: str = ""

    def factor(self, which: str, end: str) -> float:
        """The compliance factor of `which` ("strong", "weak", "torsion") at `end` ("stiff", "centre", "soft"): the
        centre the middle of the two ends' compliance."""
        lo, hi = getattr(self, which)
        return {"stiff": lo, "soft": hi, "centre": (lo + hi) / 2}[end]


def plate(width: float, depth: float, length: float) -> MemberBand | None:
    """A member of a `width` x `depth` section, `length` long, as a plate (`MemberBand`), or None when it reads as a
    beam (narrow, or a strip `BEAM_ASPECT` times longer than wide)."""
    if depth <= 0 or width < PLATE_RATIO * depth or length >= BEAM_ASPECT * width:
        return None
    return MemberBand((STIFF, SOFT_IN_PLANE), (STIFF, OUT_OF_PLANE_SOFT), (1.0, 1.0), "derived",
                      f"a {width:.0f} x {length:.0f} x {depth:.3g}mm plate: its bending banded x{STIFF:g} (four edges, "
                      f"Batista) to x{SOFT_IN_PLANE:g} in plane and x{OUT_OF_PLANE_SOFT:g} out of it (corners and "
                      f"point ties, derived)")


def torsion(j: float, i_min: float, typical: bool) -> MemberBand:
    """A catalogue extrusion's torsion: one value where the maker gives its It; a typical 0.1·I a band of 0.10–0.15·I
    (its compliance factors against the J it carries)."""
    if not typical or j <= 0:
        return MemberBand(model="its maker's It")
    stiff, soft = j / (IT_BAND[1] * i_min), j / (IT_BAND[0] * i_min)
    return MemberBand(torsion=(stiff, soft), kind="typical",
                      model=f"It {IT_BAND[0]:g} to {IT_BAND[1]:g}·I (item and Bosch's ratios; Misumi publishes none), "
                            f"no warping credit")
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/occt/test_occt_053.py tests/occt/test_occt_054.py tests/occt/test_occt_055.py tests/structure/test_r2_members.py tests/structure/test_fuzz_r2_members.py tests/structure/test_sections.py tests/structure/test_slicing.py tests/structure/test_members.py tests/structure/test_r1_extrusion.py tests/occt/test_occt_048.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/structure/test_fuzz_r2_members.py`:

````python
"""R2 Task 5's properties: a correct inward offset is always plausible (`_plausible` keeps OCCT's good results: a
rectangle with a round hole anywhere inside it, any wall up to a quarter of its narrowest gap), a slotted outline
never reads closed, and every member band is ordered (stiff no softer than soft)."""
import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.kernel.sections import _core, _loops_core
from aicad.structure import member_bands as mb


@given(st.floats(20, 120), st.floats(20, 120), st.floats(2, 15), st.floats(-0.3, 0.3), st.floats(-0.3, 0.3),
       st.floats(0.02, 0.25))
def test_a_true_core_is_plausible(w, h, r, fx, fy, share):
    cx, cy = fx * w, fy * h
    gap = min(w / 2 - abs(cx) - r, h / 2 - abs(cy) - r)
    assume(gap > 2.0)
    t = share * gap
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1)), r))
                                   .Edge()).Wire()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire())
    made.Add(hole)
    face = made.Face()
    core = _core(face, t)
    loops = _loops_core(face, t)
    if loops is not None:
        truth = sum(s * a for a, _, _, s in loops)
        assert core is None or abs(sum(s * a for a, _, _, s in core) - truth) < 0.02 * max(truth, 1.0)
    # a correct offset is never refused by the guard: the loops' own reading is plausible against itself
    if core is None and loops is not None:
        assert abs(sum(s * a for a, _, _, s in loops) - ((w * h - np.pi * r * r) - t * (2 * w + 2 * h + 2 * np.pi * r))) \
            <= 0.2 * t * (2 * w + 2 * h + 2 * np.pi * r) + 8 * t * t


@given(st.floats(10, 400), st.floats(1, 40), st.floats(10, 2000))
def test_every_member_band_is_ordered(width, depth, length):
    band = mb.plate(width, depth, length)
    if band is not None:
        for which in ("strong", "weak", "torsion"):
            lo, hi = getattr(band, which)
            assert lo <= band.factor(which, "centre") <= hi
    t = mb.torsion(0.1 * width, width, typical=True)
    assert t.torsion[0] <= t.torsion[1]
````

Run: `uv run pytest tests/structure/test_fuzz_r2_members.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/occt-issues.md src/aicad/kernel/sections.py src/aicad/structure/member_bands.py tests/occt/test_occt_053.py tests/occt/test_occt_054.py tests/occt/test_occt_055.py tests/structure/test_fuzz_r2_members.py tests/structure/test_r2_members.py
git commit -m "R2 Task 5: members: the plate band (x0.284 to x2 in plane, x3 out), a typical It's band, drawn T-slot sections held to their open wall's J; _core's wrong offset refused (OCCT-053), OCCT-054 avoided, OCCT-055 read alike, OCCT-048 widened

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 6: `tip_ok`'s loop, model and solves (model: most capable)

Spec §4 "The loop", "The model", "The solve", "The verdict"; §8 task 6.
- **The declaration** (`aicad.kits.mech.tip`, pure): `mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name=None)`. `load` a force (along x, y and z in turn), a `Cut` (its in-plane resultant along x and y, its axial along z) or a `Load`/vector; one of `within=` (k = F/δ) or `k=`, else refused naming the research's derived cases (`TARGETS`); `by=` the slides (each at its two ends and its middle, a vertical slide at its lowest only: 9 poses on the router), or `at=` poses of your own; `torque=` every face-to-face joint's that no `screw_fits(torque=)` in the same checks() states.
- **The loop** (`kernel.tip`): the blocks (biconnected components) on the block-cut tree's path between the tip's part and the work (`blocks_between`, Tarjan); dangling branches (a drag chain, its tray, a motor) left out. Bought blocks (a carriage, a support, a spindle) are rigid inside; a rail goes into its bed, a carriage into its plate; guides and the drive (between the nut's holder and the fixed support's holder, at its BK point) are Task 2's springs; touching parts and press fits are rigid 6-dof ties (a spindle's clamp holds it along and about its axis too); a joint's translations are `RIGID` springs (about 0.1µm, so the joint's own band carries its rotations); stubby parts (longest under 2x shortest) are blocks; every plate-like member banded (Task 5; Decision 5).
- **The model and solves:** one `Linear` reduction per loop (the members' reductions cached per band end: `loop.reduced`), each pose placing the moved parts (`poses_of`, `_moves`, `_shift`), each pose x band end (stiff, centre, soft, plus the rigid and pinned outer bounds) a Cholesky. An undriven slide is `bad-load` ("slides along its rails with nothing holding it: declare its drive").
- **The verdict:** at each direction over the poses, passes even at the soft end, fails even at the stiff end, else straddles (passes, warning `stiffness-straddles`, a new allowable code). The record carries the loop, the poses and a line per direction.
- **The check cache:** `TipOk` reads its subtree only; it shares `ScrewFits`' torque through `check_cache._siblings` (a sibling `screw_fits(torque=)` is in its key).

**Files:**
- Create: `src/aicad/kernel/tip.py`, `src/aicad/kits/mech/tip.py`.
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md`, `src/aicad/check_cache.py`, `src/aicad/diagnostics.py`, `src/aicad/kernel/measure.py`, `src/aicad/kits/mech/__init__.py`, `src/aicad/structure/frame.py`, `src/aicad/structure/joint_springs.py`.
- Create (tests): `tests/mech/test_r2_tip_loop.py`, `tests/mech/test_fuzz_r2_tip_loop.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/kernel/test_m2d_lints.py`: the pinned set gains `stiffness-straddles`.
  - `tests/structure/test_r2_joints.py` (Task 4's): an unclassified joint is rigid within its band (Decision 4), pinned only in the outer bound.
- Run also: `tests/structure/test_r2_springs.py`, `tests/structure/test_r2_guides_drives.py`, `tests/structure/test_r2_members.py`, `tests/test_check_cache.py`, `tests/test_codes.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Tasks 1 to 5: `Linear`, `Spring`, `REF_FORCE`, `REF_MOMENT`; `springs.guide`, `drive`, `cutter`, `nose`, `Band`; `kernel.springs.guide_of`, `drives_on`; `joint_springs.face_to_face`, `bracket`, `bounded`; `member_bands.plate`, `torsion`; `ScrewFits.torque`.
- *Produces:*
  - `aicad.kits.mech.tip_ok(...) -> TipOk` (`tip, work, loads, within, k, slides, poses, torque, load_text`), `TARGETS`; exported from `aicad.kits.mech`.
  - `aicad.kernel.tip`: `ENDS`, `BOUNDS`, `RIGID`, `loop_graph(node, g)`, `blocks_between(adj, s, t) -> set`, `poses_of(node, decl)`, `Term`, `PoseSpring`, `Loop(frame, fixed, linear, terms, poses, springs, at, work_nodes, tip, units, rigid, omitted, axis, drives=[], inputs=[], drive_axes={}, guide_rows={}, poses_slides=[], reduced={}, tip_unit="")`, `LoopError`, `build_loop(node, decl, profile, declared=())`, `Reading`, `solve_loop(node, loop, decl) -> list[Reading]`, `solve_pose(node, loop, decl, k, end_of=..., outer=None, ...)`, `measure_tip_ok(node, decl, profile, declared=())`, `band_of(readings, direction, end)`, `verdict(node, decl, loop, readings)`.
  - `Linear.members(beams) -> (A, kept)`, `Linear.place(springs, at=None)`, `Linear.solve(..., A=None, kept=None)`.
  - Code `stiffness-straddles`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/mech/test_r2_tip_loop.py`:

````python
"""R2 Task 6 (spec §4): `tip_ok`'s loop, model and solves. The loop is the blocks of the connection graph between the
tip and the work (dangling branches left out); a stage's tip moves through its guides and its drive; a slide with no
drive is a loop that does not hold (`bad-load`, naming the drive to declare); the router's loop over its 9 poses
reads a band at each end, X and Y straddling the stated 0.1mm at 30N and Z passing, as the hand budget expects; a
missing target is refused naming the research's derived cases."""
import shutil
from pathlib import Path

import pytest

from aicad import N, build_file, mm
from aicad.core.graph import ModelError
from aicad.kernel.tip import blocks_between

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _adj(edges):
    out: dict = {}
    for a, b in edges:
        out.setdefault(a, set()).add(b)
        out.setdefault(b, set()).add(a)
    return out


def test_the_loop_is_the_blocks_between_the_tip_and_the_work():
    """A cycle tip–a–work–b–tip with a dangling chain off a (a drag chain, its tray) and a bridge to a second cycle
    past the work: the loop is the first cycle; the dangling branch and the far cycle are not on it."""
    adj = _adj([("tip", "a"), ("a", "work"), ("work", "b"), ("b", "tip"), ("a", "chain"), ("chain", "tray"),
                ("work", "c"), ("c", "d"), ("d", "e"), ("e", "c")])
    assert blocks_between(adj, "tip", "work") == {"tip", "a", "work", "b"}
    # a cut vertex between two blocks on the way: both blocks
    adj = _adj([("tip", "a"), ("a", "m"), ("m", "tip"), ("m", "b"), ("b", "work"), ("work", "m")])
    assert blocks_between(adj, "tip", "work") == {"tip", "a", "m", "b", "work"}
    assert blocks_between(_adj([("tip", "a"), ("work", "b")]), "tip", "work") == set()


def test_a_missing_target_is_refused_naming_the_derived_cases():
    from aicad.kits import mech
    from aicad.parts import Carriage

    block = Carriage("MGN12H")
    with pytest.raises(ModelError) as exc:
        mech.tip_ok(block.rail, block, load=30 * N)
    assert "wood ±0.1mm at 25N is 0.25 N/µm" in exc.value.message and "0.6 N/µm" in exc.value.message
    with pytest.raises(ModelError, match="not both"):
        mech.tip_ok(block.rail, block, load=30 * N, within=0.1 * mm, k=300 * N / mm)
    with pytest.raises(ModelError, match="a tool's tip port"):
        mech.tip_ok(block.top, block, load=30 * N, within=0.1 * mm)  # a face port
    with pytest.raises(ModelError, match="a Cut from cutting_force"):
        mech.tip_ok(block.rail, block, load=30 * mm, within=0.1 * mm)


STAGE = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import Carriage, Rail, MGN12
from lib.stage import Bed, Plate, Stage


class TipStage(Stage):
    """One axis: its plate's nut seat against its bed, along x, y and z over its stroke."""

    def checks(self):
        yield mech.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm, by=[self.slide])


class Undriven(Assembly):
    """A plate on four carriages on two rails on a bed, and no drive."""

    def build(self):
        self.bed = Bed(x0=-225 * mm, x1=254 * mm, rail_len=450 * mm)
        xs = [h - 225 * mm for h in MGN12.holes(450 * mm)]
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (46 * mm, -46 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(sx * 50 * mm, sy * 46 * mm, 0 * mm)
                                                     for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = Plate(length=150 * mm, width=145 * mm, cs=100 * mm)

    def checks(self):
        yield mech.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm)


__main_part__ = TipStage
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("t") / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(STAGE)
    return root


@pytest.fixture(scope="module")
def stage(project):
    return build_file("parts/tipstage.py", root=project, only=["tip_ok"])


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def _input(check, name):
    [i] = [i for i in check.inputs if i.name == name]
    return i.value


def test_a_stages_tip_moves_through_its_guides_and_its_drive(stage):
    c = _tip(stage)
    assert c.status == "pass" or c.warns == "stiffness-straddles", c.message
    loop = _input(c, "loop").split(", ")
    assert {"plate", "bed", "rails[0]", "rails[1]"} <= set(loop) and "motor" not in loop and "screw" not in loop
    assert _input(c, "poses").count(";") == 2  # its slide at its two ends and its middle
    along_x = _input(c, "along x")
    assert "N/µm" in along_x and "against 3 N/µm" in along_x, along_x


def test_a_slide_with_no_drive_is_a_loop_that_does_not_hold(project):
    result = build_file("parts/tipstage.py:Undriven", root=project, only=["tip_ok"])
    c = _tip(result)
    assert c.status == "fail" and c.code == "bad-load", c.message
    assert "plate slides along its rails with nothing holding it: declare its drive (mech.BallScrewPair" in \
        c.message, c.message


TIP = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import C3D_201, EndMillSpec
from parts.router import Router


class TipRouter(Router):
    end_mill: EndMillSpec = C3D_201  # the #201, 45.5mm out, whatever the example's own

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])


__main_part__ = TipRouter
'''


@pytest.fixture(scope="module")
def router(project):
    (project / "parts" / "tiprouter.py").write_text(TIP)
    return build_file("parts/tiprouter.py", root=project, only=["tip_ok"])


def test_the_routers_loop_leaves_its_dangling_branches_out(router):
    c = _tip(router)
    loop = set(_input(c, "loop").split(", "))
    assert {"x.z.cutter", "x.z.spindle", "x.z.plate", "x.z.bed", "x.plate", "x.bed", "left", "x.mplate", "base",
            "y.bed", "y.plate", "y.spoil"} <= loop
    assert not loop & {"x.chain", "x.riser", "x.mast", "tray", "board", "sp_cable", "x.sp_clip", "feet[0]",
                       "x.screw", "x.motor", "y.bk"}
    assert "y.spoil: the work: rigid, not priced" in _input(c, "omitted")
    assert "x.z.spindle's nose: no stiffness given: Spindle(..., stiffness=)" in _input(c, "omitted")


def test_the_router_straddles_along_x_and_y_and_passes_along_z_over_nine_poses(router):
    """The hand budget's verdicts at 0.1mm and 30N (the feasibility study §4): X 32.7–140.1µm and Y 35.8–106.9µm
    straddle, Z passes; the model's own band lands near them."""
    c = _tip(router)
    assert c.passed and c.warns == "stiffness-straddles", c.message
    assert _input(c, "poses").count(";") == 8  # 3 x 3, Z at its lowest only
    assert c.message.startswith("tip_ok straddles: along x at ") and "straddles: along y at " in c.message
    assert "passes even at the soft end: along z" in c.message, c.message


def test_the_routers_model_is_reduced_once_and_solved_in_seconds(router):
    """One reduction, 9 poses x 5 band ends a Cholesky each: measured while planning at about 7s (5.4s to build the
    loop, 0.9s to solve) on the router."""
    c = _tip(router)
    assert c.seconds < 30, c.seconds
````

Modify `tests/kernel/test_m2d_lints.py`:

````diff
@@ -459,7 +459,8 @@ def test_each_registered_lint_matches_its_implementation():
                                            "short-engagement", "cable-moving-span", "cable-unfixed", "cable-lead-in",
                                            "cable-bundle-ties",
                                            # a passing holds that carries nothing (probe FINDINGS quick fix 11)
-                                           "holds-vacuous", "load-not-carried", "preload-exceeded"}
+                                           "holds-vacuous", "load-not-carried", "preload-exceeded",
+                                           "stiffness-straddles"}
 
 
 # --- fix round 1 (M2d Task 3 review) ---------------------------------------------------------------
````

Modify `tests/structure/test_r2_joints.py`:

````diff
@@ -65,10 +65,11 @@ def test_a_joining_plate_and_a_brace():
     assert js.joining_plate([15.0, 15.0]) == pytest.approx(20e3 * 450)
 
 
-def test_an_unclassified_joint_is_bounded_rigid_to_pinned():
+def test_an_unclassified_joint_is_bounded_rigid_within_its_band():
+    """Pinned only in the outer bound (E1's: a row free about its line), where it may be a mechanism."""
     band = js.bounded("left.feet: 2 M5 a leg")
-    assert band.kind == "bounded" and "bounded, not modelled" in band.model
-    assert all(k == math.inf for k in band.stiff) and band.soft[3:] == (0.0, 0.0, 0.0)
+    assert band.kind == "bounded" and "bounded, not modelled: rigid to pinned" in band.model
+    assert all(k == math.inf for end in (band.stiff, band.centre, band.soft) for k in end)
 
 
 class Plate(Part):
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/mech/test_r2_tip_loop.py -q -p no:randomly`. Expected: `AttributeError: module 'aicad.kits.mech' has no attribute 'tip_ok'`; `ImportError: cannot import name 'blocks_between' from 'aicad.kernel.tip'`.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -598,6 +598,7 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `holds-vacuous` (warning, allowable: a passing `holds`): it passes carrying nothing: its worst member under 1e-6 of its allowable (a load where the frame is held goes straight into the support), or the agent's own loads netting to zero with no `supports=` (nothing holds against them); the message leads with it and suggests `supports=` where the frame is really held *(probe FINDINGS quick fix 11: the CoreXY's "worst member x1e-17" pass)*.
 - `load-not-carried` (warning, allowable: a passing `holds`) *(R2)*: a case's load reaches no ground on the path: the part it moves is held off the path only where the load comes in (a spare there would lock the load to the ground, the 0mm pass), or its slide's drive is off the path; the case is not read, never a 0mm pass, and the message names the parts to put on the path or `supports=`.
 - `preload-exceeded` (warning, allowable: a passing `holds` or `tip_ok`) *(R2)*: a guide block carries more across its rail than THK's 2.8 x its stated preload (Hiwin's light preload Z1, 0.02·C): its stiffness falls to the clearance curve, 4.5x softer; a heavier preload class or more blocks.
+- `stiffness-straddles` (warning, allowable: a passing `tip_ok`) *(R2)*: the tip's stiffness band straddles its target (its stiff end passes, its soft end does not): the deciding terms (each uncertain term moved alone across its band, those whose swing crosses the target, ranked by swing), each with its fix (a priced design move) and its test (the measurement that would settle it); "the combination decides" when no one term crosses it.
 - `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*
 
 *Advisory* (never stops the build, and cannot itself be allowed):
````

Modify `src/aicad/check_cache.py`:

````diff
@@ -27,7 +27,8 @@ of other checks).
   reads);
 - the declaration, by value (`_canon`), and the declarations of the same `checks()` it reads (`_siblings`): a
   narrowed `min_wall` the other narrowed ones, `no_interference` the `threads_mate`s (its phase hint), `holds` the
-  `drives`, `belt_ok`'s frame rule the `holds` and the `drives`.
+  `drives`, `belt_ok`'s frame rule the `holds` and the `drives`, `tip_ok` the `screw_fits(torque=)` (its joints'
+  preload).
 
 **A node's identity** (`_Identities.node`) is what the part is, not the source it came from: its classes (aicad's
 by name; a user's by name with every attribute, data by value and a method by where its code is), its recorded
@@ -624,6 +625,8 @@ def _siblings(decl: Declaration, declared: list) -> list:
         return [d for d in declared if type(d).__name__ == "Drives"]
     if name == "BeltRule":
         return [d for d in declared if type(d).__name__ in ("Holds", "Drives")]
+    if name == "TipOk":  # R2: the joints' torques stated beside it (`kernel.tip._torques`)
+        return [d for d in declared if type(d).__name__ == "ScrewFits" and getattr(d, "torque", None) is not None]
     return []
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -72,7 +72,9 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              "holds-vacuous",
              # R2: a passing holds whose case's load reaches no ground on the path (its only holds are where the load
              # comes in), a block past its stated preload
-             "load-not-carried", "preload-exceeded")
+             "load-not-carried", "preload-exceeded",
+             # R2: a passing tip_ok whose band straddles its target (the deciding terms named with their fixes)
+             "stiffness-straddles")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
````

Modify `src/aicad/kernel/measure.py`:

````diff
@@ -441,6 +441,15 @@ def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | No
             for s in decl.supports:
                 _child(node, s.target.owner if isinstance(s.target, Port) else s.target, decl)
             return measure_holds(view(node), decl, profile, declared or [], _MASS.get() or MassReader(node, profile))
+        if type(decl).__name__ == "TipOk":  # R2: the tool tip's stiffness against the work
+            from aicad.kernel.tip import measure_tip_ok
+            from aicad.kernel.units import view
+
+            _child(node, decl.tip.owner, decl)
+            _child(node, decl.work, decl)
+            for slide in decl.slides:
+                _exported(node, slide, decl)
+            return measure_tip_ok(view(node), decl, profile, declared or [])
         if type(decl).__name__ == "FeetOk":  # R1: the machine's weight over its rated feet
             from aicad.kernel.feet import measure_feet
````

Create `src/aicad/kernel/tip.py`:

````python
"""`tip_ok` measured (R2 spec §4): the structural loop between the tool's tip and the work, found in the connection
graph; its pieces (sliced members, bought blocks as rigid bodies, the catalogue's springs, joints with their bands);
its poses; its solves, one reduction for the whole check and a Cholesky per pose and band end.

**The loop.** The parts on some connection path between the tip's part and the work's: the blocks of the connection
graph (biconnected components) on the block-cut tree's path between them. A link is a screw group, a press fit, a
sliding joint, a guide (a carriage on its rail) or a `joint()` between parts that touch; a contact alone is not (the
check is linear, and a contact opens under one of a load's signs), nor a `joint()` across a gap. A ball-screw pair's
drive train (its screw, nut, supports, coupler and motor) is one link, its drive spring, between the parts its nut and
its fixed support are screwed to. Cables, clips, belts, drag chains and feet are never on it.

**Its pieces.** A machined or printed part is sliced into members (E1's `build_member`), all poses' attach points
among its stations; a bought block (a carriage, a nut, a support, a coupler, a motor, a spindle's body), a stubby part
(shorter than twice its section's depth) and the work are rigid bodies, one node with arms to where they join; a
rail goes into the part it is screwed to and a carriage into its plate, so a guide spring joins those two; the cutter
is a spring at its tip and the spindle's nose (when stated) a spring at its nut; a screw group is a joint whose
rotations are a spring with its band (`structure.joint_springs`), its translations tied.

**Poses.** Each pose moves the parts its slides carry; the members and every tie between two parts that move together
are the same at every pose, so the frame is reduced once (`structure.frame.Linear`), and each pose re-places only its
springs (the guides at the carriages' places on their beds, the drives at their nuts' distances) and the work's load
point. Each band end (stiff, centre, soft; and the rigid and pinned outer bounds) is one Cholesky a pose, its three
directions back-substitutions.

Working units N, mm, N·mm."""
import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, record_text
from aicad.structure import joint_springs as js
from aicad.structure import member_bands as mb
from aicad.structure import springs as sp
from aicad.structure.frame import REF_FORCE, REF_MOMENT, Beam, Frame, Linear, Spring, Tie, Unsolved

ENDS = ("stiff", "centre", "soft")
BOUNDS = ("rigid", "pinned")
TOUCH = 0.05  # mm: a `joint()`'s parts this near are touching (a collet's cutter in its spindle's nose overlaps)
STUBBY = 2.0  # a part shorter than this times its section's depth is a block, rigid (E1's STUBBY)
RIGID = (REF_FORCE, REF_FORCE, REF_FORCE, REF_MOMENT, REF_MOMENT, REF_MOMENT)  # a band's "rigid" as a spring


def _um(x: float) -> str:
    return f"{x * 1000:.3g}µm"


def _mm(x: float) -> str:
    return record_text(Quantity(x, "length"))


# --- the loop --------------------------------------------------------------------------------------------------------


def _kind(part) -> str:
    """What a loop part is: "carriage", "rail", "drive" (a drive train's), "tool" (an end mill), "block" (a bought
    block: rigid), "skip" (never on the loop) or "member"."""
    from aicad.kernel.cables import is_cable
    from aicad.kits.mech.belt import Belt
    from aicad.parts import (BallNut, BallScrew, Carriage, Coupler, EndMill, EndSupport, Foot, Nema, Rail,
                             Spindle)
    from aicad.parts.clips import is_clip
    from aicad.parts.frame import DragChain

    if is_cable(part) or is_clip(part) or isinstance(part, (Belt, DragChain, Foot)):
        return "skip"
    if isinstance(part, Carriage):
        return "carriage"
    if isinstance(part, Rail):
        return "rail"
    if isinstance(part, EndMill):
        return "tool"
    if isinstance(part, (BallNut, BallScrew, EndSupport, Coupler, Nema)):
        return "drive"
    if isinstance(part, Spindle) or part.kind == "tool" or getattr(part, "process", None) == "none":
        return "block"
    return "member"


def _touching(node, a: str, b: str) -> bool:
    """Whether two children's bodies touch or overlap (within `TOUCH`)."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    sa, sb = node.children[a].shape, node.children[b].shape
    d = BRepExtrema_DistShapeShape(sa, sb)
    return d.IsDone() and d.NbSolution() > 0 and d.Value() <= TOUCH


@dataclass
class Drive:
    """A ball-screw pair's drive on the loop: its holders (`a` the fixed support's part, `b` the nut's), its
    units, the pair."""

    pair: object
    a: str
    b: str
    nut: str
    screw: str
    fixed: list
    units: tuple


def _drives(node, g, kinds: dict) -> list[Drive]:
    """Each ball-screw pair whose nut and fixed support are screwed to parts (their holders), as a `Drive`."""
    from aicad.kernel.loads import units_of
    from aicad.kernel.springs import pairs_under
    from aicad.parts import EndSupport

    out = []
    for pair in pairs_under(node.part):
        if pair._nut_part is None or pair._screw_part is None:
            continue
        nut, screw = units_of(node, pair._nut_part), units_of(node, pair._screw_part)
        fixed = [u for s in pair.supports if isinstance(s, EndSupport) and s.spec.style == "fixed"
                 for u in units_of(node, s)]
        if len(nut) != 1 or len(screw) != 1 or not fixed:
            continue
        others = [u for s in pair.supports for u in units_of(node, s)]
        coupler = units_of(node, pair.coupler) if pair.coupler is not None else []
        motors = [nb for c in coupler for nb in g.neighbours(c) if kinds.get(nb) == "drive" and nb not in others
                  and nb not in screw]
        train = {nut[0], screw[0], *others, *coupler, *motors}

        def holder(unit):
            near = [nb for nb in g.neighbours(unit) if nb not in train and kinds.get(nb) in ("member", "block")
                    and g.link(unit, nb).screws]
            return near[0] if len(near) == 1 else None

        a, b = holder(fixed[0]), holder(nut[0])
        if a is not None and b is not None and a != b:
            out.append(Drive(pair, a, b, nut[0], screw[0], fixed, tuple(train)))
    return out


def _holder_of(g, unit: str, kinds: dict) -> str | None:
    """The part a carriage or a rail is screwed to (its plate, its bed)."""
    near = [nb for nb in g.neighbours(unit) if kinds.get(nb) in ("member", "block") and g.link(unit, nb).screws]
    return near[0] if len(near) == 1 else None


def loop_graph(node, g) -> tuple[dict, dict, list, list]:
    """`(adjacency, kinds, drives, guides)`: the loop's graph over the parts that may be on it, each edge a link
    (spec §4 "What is a link"), a drive between its holders, a guide between a rail's holder and its carriage's."""
    kinds = {n: _kind(k.part) for n, k in g.kids.items()}
    drives = _drives(node, g, kinds)
    in_train = {u for d in drives for u in d.units}
    adj: dict = {n: set() for n, kind in kinds.items() if kind != "skip" and n not in in_train}
    guides = []
    for a in list(adj):
        for b in g.neighbours(a):
            if b not in adj or b <= a:
                continue
            link = g.link(a, b)
            pair = {kinds[a], kinds[b]}
            if pair == {"carriage", "rail"}:
                if link.contacts:
                    adj[a].add(b)
                    adj[b].add(a)
                    car, rail = (a, b) if kinds[a] == "carriage" else (b, a)
                    guides.append((car, rail))
                continue
            if link.screws or link.touch is not None or link.slides or (
                    link.jointed is not None and _touching(node, a, b)):
                adj[a].add(b)
                adj[b].add(a)
    for d in drives:
        adj[d.a].add(d.b)
        adj[d.b].add(d.a)
    return adj, kinds, drives, guides


def blocks_between(adj: dict, s: str, t: str) -> set:
    """The vertices of the blocks (biconnected components) on the block-cut tree's path between `s` and `t`: every
    vertex on some simple path between them. Empty when they are not connected."""
    index, low, stack, blocks, counter = {}, {}, [], [], [0]

    def strong(root):
        work = [(root, None, iter(sorted(adj[root])))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        while work:
            v, parent, it = work[-1]
            advanced = False
            for w in it:
                if w == parent:
                    continue
                if w not in index:
                    stack.append((v, w))
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    work.append((w, v, iter(sorted(adj[w]))))
                    advanced = True
                    break
                if index[w] < index[v]:
                    stack.append((v, w))
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if parent is not None:
                low[parent] = min(low[parent], low[v])
                if low[v] >= index[parent]:
                    block = set()
                    while stack:
                        e = stack.pop()
                        block |= set(e)
                        if e == (parent, v):
                            break
                    blocks.append(block)

    if s not in adj or t not in adj:
        return set()
    strong(s)
    if t not in index:
        return set()
    tree: dict = {}
    for i, block in enumerate(blocks):
        for v in block:
            tree.setdefault(("V", v), set()).add(("B", i))
            tree.setdefault(("B", i), set()).add(("V", v))
    prev, queue = {("V", s): None}, deque([("V", s)])
    while queue:
        cur = queue.popleft()
        if cur == ("V", t):
            break
        for nb in tree.get(cur, ()):
            if nb not in prev:
                prev[nb] = cur
                queue.append(nb)
    if ("V", t) not in prev:
        return set()
    out, cur = set(), ("V", t)
    while cur is not None:
        if cur[0] == "B":
            out |= blocks[cur[1]]
        cur = prev[cur]
    return out | {s, t}


# --- poses ------------------------------------------------------------------------------------------------------------


def _slide_vector(node, slide) -> np.ndarray:
    from aicad.checks import Shift
    from aicad.kernel.measure import _motion_trsf

    move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
    return np.array((move.X(), move.Y(), move.Z()))


def poses_of(node, decl) -> list[tuple[str, dict]]:
    """`[(label, {slide: position})]`: `decl.poses`, else each slide at its two ends and its middle, a vertical one
    (its motion within 25deg of the checking assembly's z) at its lowest only (the longest overhang)."""
    if decl.poses:
        return [(label, dict(pos)) for label, pos in decl.poses]
    choices = []
    for s in decl.slides:
        v = _slide_vector(node, s)
        if abs(v[2]) > math.cos(math.radians(25)) * np.linalg.norm(v):
            choices.append([(s, s.lo if v[2] > 0 else s.hi)])
        else:
            choices.append([(s, s.lo), (s, (s.lo + s.hi) / 2), (s, s.hi)])
    out = [[]]
    for c in choices:
        out = [o + [x] for o in out for x in c]
    from aicad.checks import short_name

    return [(", ".join(f"{short_name(s.part)} {p:g}mm" for s, p in o) or "as built", dict(o)) for o in out]


def _moves(node, units: list, decl) -> tuple[dict, dict]:
    """`(carried, vectors)`: per unit the slides that carry it, per slide its world motion per mm."""
    from aicad.kernel.covers import _carried

    vectors = {id(s): _slide_vector(node, s) for s in decl.slides}
    for _, pose in (decl.poses or ()):
        for s, _ in pose:
            vectors.setdefault(id(s), _slide_vector(node, s))
    slides = list(decl.slides) + [s for _, pose in (decl.poses or ()) for s, _ in pose if s not in decl.slides]
    carried = {u: [s for s in slides if _carried(node.children[u].part, s, node.part)] for u in units}
    return carried, vectors


def _shift(u: str, pose: dict, carried: dict, vectors: dict) -> np.ndarray:
    """Unit `u`'s translation at `pose` from where it is built."""
    out = np.zeros(3)
    for s in carried[u]:
        if s in pose:
            out += (pose[s] - s.at) * vectors[id(s)]
    return out


# --- the model --------------------------------------------------------------------------------------------------------


@dataclass
class Term:
    """One term of the tip's budget: `key` its name (a part, a joint, a spring), its `kind` (`springs.KINDS`), its
    `model` in words, the frame's `beams` (indices) and the pose's springs (`spring` keys) that are it."""

    key: str
    kind: str
    model: str
    beams: list = field(default_factory=list)
    band: object = None  # a member's `MemberBand`, else None


@dataclass
class PoseSpring:
    """A spring at a pose: its frame nodes `i`, `j`, rows, its `band` (`springs.Band`), the term it belongs to,
    `joint` (True: a joint's rotations: rigid and pinned as the outer bounds), and its `extra` (a drive's or a
    guide's own reading)."""

    i: int
    j: int
    rows: tuple
    band: object
    term: str
    joint: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class Loop:
    """A tip check's model: its `frame` (members and ties, the built pose), `fixed` (the work held), `linear` (its
    reduction), `terms` by key, the `poses` ((label, {slide: mm})), per pose its `springs` (`PoseSpring`), its
    nodes' places (`at`: node -> point, the moved parts' nodes) and the work's load node; the `tip` node; `units` on
    the loop; what is `rigid` (named blocks) and `omitted` (what has no data: (what, why))."""

    frame: Frame
    fixed: dict
    linear: Linear
    terms: dict
    poses: list
    springs: list
    at: list
    work_nodes: list
    tip: int
    units: list
    rigid: list
    omitted: list
    axis: np.ndarray
    drives: list = field(default_factory=list)
    inputs: list = field(default_factory=list)  # the record's lines about the loop itself
    tip_unit: str = ""
    tip_holder: str = ""
    tip_point: np.ndarray | None = None


class LoopError(Exception):
    """A loop that cannot be built: `code` and `message` (`bad-load`, `bad-check-args`)."""

    def __init__(self, message: str, code: str = "bad-load"):
        super().__init__(message)
        self.message, self.code = message, code


def _finite(k) -> tuple:
    """A band's stiffness as a spring takes it: rigid (`math.inf`) as `RIGID`."""
    return tuple(RIGID[d] if v == math.inf else float(v) for d, v in enumerate(k))


def _stubby(b) -> bool:
    """Whether a placed child is a block, neither a beam nor a plate: its longest extent under `STUBBY` times its
    shortest (a cap, a boss; a plate's shortest is its thickness)."""
    from aicad.kernel.faces import bounds

    lo = bounds(b.shape)
    dims = sorted((lo[3] - lo[0], lo[4] - lo[1], lo[5] - lo[2]))
    return dims[2] < STUBBY * dims[0]


def _unit(node, part) -> str:
    from aicad.kernel.loads import units_of

    units = units_of(node, part)
    if len(units) != 1:
        raise LoopError(f"tip_ok: {getattr(part, 'path', part)} is {len(units)} parts here, not one: name one",
                        "bad-check-args")
    return units[0]


def _torques(declared) -> dict:
    """The torque each screw group's holes were stated at (`screw_fits(..., torque=)` in the same checks()): by the
    id of its through Holes."""
    out = {}
    for d in declared:
        if type(d).__name__ == "ScrewFits" and getattr(d, "torque", None) is not None:
            out[id(d.through)] = d.torque.value
    return out


def build_loop(node, decl, profile, declared=()) -> Loop:
    """The tip check's model (the module's docstring)."""
    from aicad.core.part import port_origin
    from aicad.kernel.connections import graph
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.frame_model import _edge, _frame_of, _group, _joint
    from aicad.kernel.members import build_member, member_axis, member_modulus, section_reduction
    from aicad.process import mechanical_of

    g = graph(node)
    adj, kinds, drives, guides = loop_graph(node, g)
    tip_u = _unit(node, port_origin(decl.tip).owner)
    work_u = _unit(node, decl.work)
    loop = blocks_between(adj, tip_u, work_u)
    if not loop:
        reached = _reached(adj, tip_u)
        raise LoopError(f"tip_ok: no loop joins {tip_u} to {work_u}: from the tip it reaches "
                        f"{', '.join(sorted(reached)[:8]) or 'nothing'}; a link is a screw group, a press fit, a "
                        f"sliding joint, a carriage on its rail, a joint() between parts that touch, or a drive "
                        f"(mech.BallScrewPair) between the parts its nut and its fixed support are screwed to")
    units = sorted(loop)
    drives = [d for d in drives if d.a in loop and d.b in loop]
    guides = [(c, r) for c, r in guides if c in loop and r in loop]
    tip_frame = port_frame(node, decl.tip)
    tip_point = np.asarray(tip_frame.origin, float)
    axis = -np.asarray(tip_frame.n, float)  # along the tool, from its tip into its holder
    poses = poses_of(node, decl)
    moved = sorted(set(units) | {u for d in drives for u in d.units})
    carried, vectors = _moves(node, moved, decl)
    shift = {(u, k): _shift(u, pose, carried, vectors) for k, (_, pose) in enumerate(poses) for u in moved}

    # what each unit is in the model
    role = {}
    omitted, rigid = [], []
    for u in units:
        kind = kinds[u]
        if u == work_u:
            role[u] = "block"
            omitted.append((u, "the work: rigid, not priced"))
        elif kind == "member":
            name, data = mechanical_of(node.children[u].part, profile)
            if data is None:
                raise LoopError(f"tip_ok: {u} is {name}, which has no stiffness data in aicad: make it of a material "
                                f"aicad knows (aicad help materials), or take it off the loop", "bad-load")
            role[u] = "block" if _stubby(node.children[u]) else "member"
            if role[u] == "block":
                rigid.append(f"{u} (a block, its give not priced)")
        elif kind in ("block", "tool", "carriage", "rail"):
            role[u] = kind
        else:
            role[u] = kind
    for c, r in guides:
        for x in (c, r):
            if _holder_of(g, x, kinds) not in loop:
                raise LoopError(f"tip_ok: {x} on the loop is screwed to no part on it: screw it down")

    attach: dict = {u: [] for u in units}

    def add(u, p):
        attach[u].append(np.asarray(p, float))

    # screw groups between modelled parts
    groups = []
    for a in units:
        for b in units:
            if b <= a or role[a] not in ("member", "block") or role[b] not in ("member", "block"):
                continue
            link = g.link(a, b)
            if not link:
                continue
            for ss, contact in _group(link.screws, link.contacts):
                j = _joint(a, b, ss, contact)
                j.edge = _edge(j)
                groups.append(j)
                add(j.a, j.point)
                add(j.b, j.point)
            for item in ([link.touch] if link.touch is not None else []) + list(link.slides):
                add(item.a, item.point)
                add(item.b, item.point)
            if link.jointed is not None and not (link.screws or link.touch or link.slides):
                add(a, link.jointed.point)
                add(b, link.jointed.point)
    # guides: the plate side at the block's contact, the bed side at every pose's
    guide_at = []
    for c, r in guides:
        link = g.link(c, r)
        point = np.asarray(max(link.contacts, key=lambda x: x.area).centre, float)
        hc, hr = _holder_of(g, c, kinds), _holder_of(g, r, kinds)
        add(hc, point)
        for k in range(len(poses)):
            add(hr, point + shift[(c, k)] - shift[(r, k)])
        guide_at.append((c, r, hc, hr, point))
    # drives: the fixed support's part at its centre on the screw's axis; the nut's part there at every pose
    drive_at = []
    for d in drives:
        from aicad.kernel.members import own_axes

        sb = node.children[d.screw]
        saxis = own_axes(sb)[2]
        origin = np.asarray(sb.to_world((0.0, 0.0, 0.0)), float)
        on_axis = lambda p: origin + saxis * float((np.asarray(p, float) - origin) @ saxis)  # noqa: E731
        bk = on_axis(node.children[d.fixed[0]].to_world((0.0, 0.0, 0.0)))
        nut = on_axis(node.children[d.nut].to_world((0.0, 0.0, 0.0)))
        add(d.a, bk)
        for k in range(len(poses)):
            add(d.b, bk + shift[(d.a, k)] - shift[(d.b, k)])
        drive_at.append((d, bk, nut, saxis))
    # the tool: the spindle (the block the cutter is jointed to) at the tip and the nut; a tip on any other part (a
    # pen's, a plate's port) is that part's own point
    is_tool = role[tip_u] == "tool"
    holder = (next((nb for nb in adj[tip_u] if nb in loop and role.get(nb) in ("block", "member")), None) if is_tool
              else tip_u)
    if holder is None:
        raise LoopError(f"tip_ok: {tip_u} is held by nothing on the loop: joint it into its spindle")
    spindle = node.children[holder].part
    tool = node.children[tip_u].part
    add(holder, tip_point)
    nut_point = None
    if is_tool and getattr(spindle, "stiffness", None) is not None:
        nut_point = tip_point + axis * float(tool.stickout.value)
        add(holder, nut_point)
    # the work: the tip's point at every pose
    for k in range(len(poses)):
        add(work_u, tip_point + shift[(tip_u, k)] - shift[(work_u, k)])

    frame = Frame()
    members, bodies, terms = {}, {}, {}
    for u in units:
        if role[u] == "member":
            b = node.children[u]
            name, data = mechanical_of(b.part, profile)
            walls_t, phi = section_reduction(b.part, profile, data)
            axis_u = member_axis(b, attach[u])
            first = len(frame.beams)
            members[u] = build_member(frame, b, member_modulus(data, b.part, profile, axis_u, b), attach[u],
                                      walls_t=walls_t, phi=phi, axis=axis_u, g=getattr(data, "g", None) and data.g.value)
            terms[u] = Term(u, "derived", f"{u}: {data.name} member, sliced", list(range(first, len(frame.beams))),
                            _member_band(members[u], b))
        elif role[u] == "block":
            p = attach[u][0] if attach[u] else np.asarray(node.children[u].to_world((0.0, 0.0, 0.0)), float)
            bodies[u] = frame.node(p)
            if u != work_u and kinds[u] != "member":
                rigid.append(f"{u} (bought: rigid)")

    def at(u, p) -> int:
        """A frame node of unit `u` at point `p` (built coordinates)."""
        if u in members:
            return members[u].attach(frame, p)
        base = bodies[u]
        if float(np.linalg.norm(np.subtract(frame.nodes[base], p))) < 1e-6:
            return base
        k = frame.node(p)
        frame.ties.append(Tie(base, k, arm=True, tag=("arm", u)))
        return k

    joint_springs = []
    torques = _torques(declared)
    for j in groups:
        ia, ib = at(j.a, j.point), at(j.b, j.point)
        frame.ties.append(Tie(ia, ib, j.frame, (0, 1, 2), tag=("joint", j)))
        u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
        pts = [(float((np.asarray(s.point) - j.point) @ u), float((np.asarray(s.point) - j.point) @ v))
               for s in j.screws]
        torque = torques.get(id(j.screws[0].through), decl.torque.value if decl.torque is not None else None)
        if j.pattern == "spread" and j.edge is not None:
            reading = js.face_to_face(pts, j.edge, j.screws[0].screw.d.value, torque)
            band, model = reading.band, reading.model
        else:
            band = js.bounded(f"{len(j.screws)} {j.screws[0].screw.name} in a {j.pattern}")
            model = band.model
        key = f"the joint {j.name}"
        terms[key] = Term(key, band.kind, model)
        joint_springs.append(PoseSpring(ia, ib, j.frame, band, key, joint=True, extra={"joint": j}))
    for a in units:
        for b in units:
            if b <= a or a not in {**members, **bodies} or b not in {**members, **bodies}:
                continue
            link = g.link(a, b)
            if link.jointed is not None and not (link.screws or link.touch or link.slides) and b in adj[a]:
                ia, ib = at(a, link.jointed.point), at(b, link.jointed.point)
                frame.ties.append(Tie(ia, ib, tag=("jointed", (a, b))))
                rigid.append(f"{a}–{b} (a joint(): rigid, named)")
            if link.touch is not None:  # a press fit, a clamp's bore: rigid, its grip not rated (spec §1, §10)
                t = link.touch
                frame.ties.append(Tie(at(t.a, t.point), at(t.b, t.point), tag=("touch", t)))
                rigid.append(f"{t.a}–{t.b} (a clamp or press fit: rigid, its grip not rated)")
            for t in link.slides:
                frame.ties.append(Tie(at(t.a, t.point), at(t.b, t.point), _frame_of(t.axis), (1, 2, 4, 5),
                                      tag=("slide", t)))
    # the tool end: the spindle's side at the tip (through its nose's spring when stated) and the tip's node
    side = at(holder, tip_point)
    tip = frame.node(tip_point) if is_tool else side
    tool_springs = []
    if not is_tool:
        pass
    elif nut_point is not None:
        ns, nn = at(holder, nut_point), frame.node(nut_point)
        band = sp.nose(spindle.stiffness.value)
        rows = _frame_of(axis)
        terms[f"{holder}'s nose"] = Term(f"{holder}'s nose", "given", band.model)
        tool_springs.append(PoseSpring(ns, nn, rows, band, f"{holder}'s nose"))
        side = frame.node(tip_point)
        frame.ties.append(Tie(nn, side, arm=True, tag=("arm", "nose")))
    else:
        omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
    if is_tool:
        cutter = sp.cutter(tool.spec, float(tool.stickout.value))
        terms[tip_u] = Term(tip_u, cutter.kind, f"{tip_u}: {cutter.model}")
        tool_springs.append(PoseSpring(side, tip, _frame_of(axis), cutter, tip_u))
    work_nodes = [at(work_u, tip_point + shift[(tip_u, k)] - shift[(work_u, k)]) for k in range(len(poses))]
    # per pose: guides, drives, and where the moved nodes stand
    per_pose, places = [], []
    from aicad.parts import Carriage

    groups_of: dict = {}
    for c, r, hc, hr, point in guide_at:
        groups_of.setdefault((hc, hr), []).append((c, r, point))
    for k, (_, pose) in enumerate(poses):
        springs = list(joint_springs) + list(tool_springs)
        for (hc, hr), blocks in groups_of.items():
            key = f"{hc} on {hr}'s rails"
            spec = node.children[blocks[0][0]].part.spec
            for c, r, point in blocks:
                part = node.children[c].part
                band = sp.guide(part.spec, getattr(part, "preload", "Z0") if isinstance(part, Carriage) else "Z0")
                ia = at(hr, point + shift[(c, k)] - shift[(r, k)])
                ib = at(hc, point)
                along = _axes_of(node, r)[0]
                radial = _axes_of(node, c)[2]
                radial = radial - along * float(radial @ along)
                radial /= np.linalg.norm(radial)
                rows = (tuple(along), tuple(radial), tuple(np.cross(along, radial)))
                springs.append(PoseSpring(ia, ib, rows, band, key, extra={"carriage": c, "spec": part.spec}))
            if key not in terms:
                terms[key] = Term(key, "unverified", f"{key}: {len(blocks)} {spec.name}: {sp.guide(spec).model}")
        for d, bk, nut, saxis in drive_at:
            a_mm = abs(float((nut + shift[(d.nut, k)] - (bk + shift[(d.a, k)])) @ saxis))
            pair = d.pair
            band = sp.drive(pair.screw, d.fixed and node.children[d.fixed[0]].part.spec, pair.coupler.spec if
                            pair.coupler is not None else None, a_mm, decl.force,
                            holding=_holding(node, g, d))
            ia, ib = at(d.a, bk), at(d.b, bk + shift[(d.a, k)] - shift[(d.b, k)])
            side_ = np.cross(saxis, (0.0, 0.0, 1.0) if abs(saxis[2]) < 0.9 else (1.0, 0.0, 0.0))
            side_ /= np.linalg.norm(side_)
            key = f"{d.screw}'s drive"
            springs.append(PoseSpring(ia, ib, (tuple(saxis), tuple(side_), tuple(np.cross(saxis, side_))), band,
                                      key, extra={"drive": d, "a": a_mm}))
            if key not in terms:
                terms[key] = Term(key, "derived", f"{key}: {band.model}")
        per_pose.append(springs)
    fixed = {bodies[work_u]: range(6)}
    linear = Linear(frame, fixed)
    # where each moved node stands at each pose (the frame is built at the as-built pose)
    owner = _owners(frame, members, bodies)
    for k in range(len(poses)):
        places.append({n: tuple(np.asarray(frame.nodes[n]) + shift[(owner[n], k)]) for n in owner})
    loop_ = Loop(frame, fixed, linear, terms, poses, per_pose, places, work_nodes, tip, units, rigid, omitted, axis,
                 drives)
    loop_.tip_unit, loop_.tip_holder, loop_.tip_point = tip_u, holder, tip_point
    for k in range(len(poses)):  # the tip's node and its tool-end nodes move with the tip's part
        for n in (tip, side) + ((nn,) if nut_point is not None else ()):
            loop_.at[k][n] = tuple(np.asarray(frame.nodes[n]) + shift[(tip_u, k)])
    loop_.inputs = [Input("loop", ", ".join(units), "measured", "the parts on some connection path between the tip "
                          "and the work"),
                    Input("poses", "; ".join(label for label, _ in poses), "declared"),
                    Input("rigid", "; ".join(rigid) or "none", "measured"),
                    Input("omitted", "; ".join(f"{w}: {why}" for w, why in omitted) or "none", "measured")]
    return loop_


def _axes_of(node, u):
    from aicad.kernel.members import own_axes

    return own_axes(node.children[u])


def _holding(node, g, d) -> float | None:
    """The motor's holding stiffness (N·mm/rad) in a drive's train, when stated (`Nema(..., holding=)`)."""
    from aicad.parts import Nema

    for u in d.units:
        part = node.children[u].part
        if isinstance(part, Nema) and getattr(part, "holding", None) is not None:
            return part.holding.value * 1000
    return None


def _owners(frame, members, bodies) -> dict:
    """Each frame node's unit: a member's nodes, a body's node, and every node an arm hangs on one of them."""
    out = {}
    for u, m in members.items():
        for k in m.nodes.values():
            out[k] = u
    for u, k in bodies.items():
        out[k] = u
    changed = True
    while changed:
        changed = False
        for t in frame.ties:
            if t.arm and t.i in out and t.j not in out:
                out[t.j] = out[t.i]
                changed = True
    return out


def _member_band(m, b) -> object:
    """A member's band: a plate's bending (`member_bands.plate`) or a typical extrusion's torsion, else None."""
    catalog = getattr(type(b.part), "catalog_section", None)
    if catalog is not None:
        sec = catalog(b.part)
        typical = getattr(getattr(b.part.spec, "j", None), "source", None)
        from aicad.parts.frame_data import TORSION_TYPICAL

        if typical is TORSION_TYPICAL:
            return mb.torsion(sec["j"], min(sec["ix"], sec["iy"]), typical=True)
        return None
    widths, depths = [], []
    for groups in m.groups:
        for grp in groups:
            sec = grp.section
            a, b_ = sec.extent(np.asarray(sec.e1)), sec.extent(np.asarray(sec.e2))
            widths.append(max(a, b_))
            depths.append(min(a, b_))
    if not widths:
        return None
    return mb.plate(float(np.median(widths)), float(np.median(depths)), m.length)


def _reached(adj: dict, s: str) -> set:
    seen, todo = {s}, [s]
    while todo:
        for nb in adj.get(todo.pop(), ()):
            if nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return seen - {s}


# --- the solves -------------------------------------------------------------------------------------------------------


@dataclass
class Reading:
    """One pose, band end and load direction: the tip's motion along the load (`delta`, mm, relative to the work),
    its largest motion across it (`cross`, mm), each term's strain energy (`energy`, N·mm: its share of the work),
    or `free` (a mechanism: what moves)."""

    pose: int
    end: str
    direction: int
    delta: float = 0.0
    cross: float = 0.0
    energy: dict = field(default_factory=dict)
    free: str = ""


def _scaled(beam: Beam, band, end: str) -> Beam:
    """A member's beam at a band's end: its bending compliance about its weak and strong axes and its torsion
    compliance times the band's factors there."""
    if band is None:
        return beam
    weak_y = beam.Iy <= beam.Iz
    fw, fs, ft = band.factor("weak", end), band.factor("strong", end), band.factor("torsion", end)
    iy, iz = (beam.Iy / fw, beam.Iz / fs) if weak_y else (beam.Iy / fs, beam.Iz / fw)
    return Beam(beam.i, beam.j, beam.E, beam.G, beam.A, iy, iz, beam.J / ft, beam.Ay, beam.Az, beam.y, beam.tag)


def _k(spring: PoseSpring, end: str) -> tuple:
    """A pose's spring's stiffness at a band's `end`, or an outer bound's ("rigid": a joint rigid, any other spring
    at its stiff end; "pinned": a joint's rotations free, any other at its soft end); a joint's translations are its
    ties'."""
    if spring.joint:
        if end == "rigid":
            k = RIGID
        elif end == "pinned":  # E1's pinned: a spread pattern rigid, a row free about its line, one screw every way
            held = spring.extra["joint"].held("pinned")
            k = tuple(RIGID[d] if d in held else 0.0 for d in range(6))
        else:
            k = _finite(spring.band.at(end))
        return (0.0, 0.0, 0.0) + tuple(k[3:])
    return _finite(spring.band.at({"rigid": "stiff", "pinned": "soft"}.get(end, end)))


def solve_loop(node, loop: Loop, decl) -> list[Reading]:
    """Every pose at every band end (and the two outer bounds), each load direction: `Reading`s."""
    from aicad.kernel.evaluate import placed_direction

    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
    forces = [f for _, _, f in decl.loads]
    member_ends = {}
    for end in (*ENDS, *BOUNDS):
        band_end = {"rigid": "stiff", "pinned": "soft"}.get(end, end)
        beams = list(loop.frame.beams)
        for term in loop.terms.values():
            if term.band is not None:
                for b in term.beams:
                    beams[b] = _scaled(beams[b], term.band, band_end)
        member_ends[end] = loop.linear.members(beams)
    beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
    out = []
    for k in range(len(loop.poses)):
        springs = loop.springs[k]
        loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
        loads = []
        for d, f in zip(dirs, forces):
            loads.append({loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]})
        for end in (*ENDS, *BOUNDS):
            A, kept = member_ends[end]
            try:
                sol = loop.linear.solve(loads, [_k(s, end) for s in springs], A, kept)
            except Unsolved as un:
                out += [Reading(k, end, c, free=_free_words(loop, un.mode, springs)) for c in range(len(dirs))]
                continue
            for c, (d, f) in enumerate(zip(dirs, forces)):
                total = sol.beam_energy[c].sum() + sol.spring_energy[c].sum()
                if min(sol.beam_energy[c].min(initial=0.0), sol.spring_energy[c].min(initial=0.0)) < -1e-6 * total:
                    # a near-mechanism: a free motion only rounding holds, its energies rounding's (spec §4: an
                    # outer bound's pinned joints letting the loop move)
                    out.append(Reading(k, end, c, free="a mechanism: only rounding holds it"))
                    continue
                u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
                along = float(u @ d)
                across = float(np.linalg.norm(u - along * d))
                energy: dict = {}
                for b, e in enumerate(sol.beam_energy[c]):
                    key = beam_term.get(b)
                    if key is not None:
                        energy[key] = energy.get(key, 0.0) + float(e)
                for s, e in zip(springs, sol.spring_energy[c]):
                    energy[s.term] = energy.get(s.term, 0.0) + float(e)
                out.append(Reading(k, end, c, along, across, energy))
    return out


def _free_words(loop: Loop, mode, springs=()) -> str:
    """A mechanism's words: a guided part sliding along its rails with nothing driving it (spec §4 "Errors"), else
    the term that moves most in it."""
    for s in springs:
        if "carriage" not in s.extra:
            continue
        rel = mode[s.j][:3] - mode[s.i][:3]
        size = float(np.linalg.norm(rel))
        if size > 0.5 * float(np.abs(mode[:, :3]).max()) and abs(float(rel @ np.asarray(s.rows[0]))) > 0.99 * size:
            plate = s.term.split(" on ")[0]
            return (f"{plate} slides along its rails with nothing holding it: declare its drive "
                    f"(mech.BallScrewPair with its nut screwed to {plate} and its fixed support to the rails' part)")
    peak, what = 0.0, "the loop"
    for term in loop.terms.values():
        for b in term.beams:
            beam = loop.frame.beams[b]
            amp = max(float(np.linalg.norm(mode[beam.i][:3])), float(np.linalg.norm(mode[beam.j][:3])))
            if amp > peak:
                peak, what = amp, term.key
    return f"a mechanism: {what} moves freely"


# --- the check --------------------------------------------------------------------------------------------------------


def measure_tip_ok(node, decl, profile, declared=()):
    """`decl` (a `TipOk`) on `node`'s placed children: the loop, its solves and the verdict (Task 7 words it)."""
    from aicad.kernel.measure import _result

    try:
        loop = build_loop(node, decl, profile, declared)
    except LoopError as err:
        return _result(node, decl, FAIL, err.message, code=err.code)
    readings = solve_loop(node, loop, decl)
    return verdict(node, decl, loop, readings)


def band_of(readings: list, direction: int, end: str) -> tuple[float, int] | None:
    """The worst (largest) tip motion along `direction` at `end` over the poses, and the pose; None when every pose
    is a mechanism there."""
    got = [(r.delta, r.pose) for r in readings if r.direction == direction and r.end == end and not r.free]
    return max(got) if got else None


def verdict(node, decl, loop: Loop, readings: list):
    """The three-way verdict per direction (spec §4): fails even at the stiff end, passes even at the soft end, or
    straddles (passes with `stiffness-straddles`)."""
    from aicad.kernel.measure import _result

    target = decl.target  # N/mm
    lines, fails, straddles, inputs = [], [], [], list(loop.inputs)
    worst_ratio = 0.0
    for c, (label, _, f) in enumerate(decl.loads):
        stiff, soft = band_of(readings, c, "stiff"), band_of(readings, c, "soft")
        centre = band_of(readings, c, "centre")
        if stiff is None:
            free = next(r.free for r in readings if r.direction == c and r.end == "stiff" and r.free)
            return _result(node, decl, FAIL, f"tip_ok along {label}: {free}", code="bad-load", inputs=inputs)
        allowed = f / target
        k_hi = f / stiff[0] if stiff[0] > 0 else math.inf
        k_lo = f / soft[0] if soft is not None and soft[0] > 0 else 0.0
        pose = loop.poses[(soft or stiff)[1]][0]
        words = (f"along {label} at {pose}: {k_lo / 1000:.3g}–{k_hi / 1000:.3g} N/µm ({_um(stiff[0])}–"
                 f"{_um(soft[0]) if soft is not None else 'a mechanism'} at {f:.3g}N) against {target / 1000:.3g} "
                 f"N/µm")
        inputs.append(Input(f"along {label}", words, "derived"))
        worst_ratio = max(worst_ratio, (soft[0] if soft is not None else math.inf) / allowed)
        if stiff[0] > allowed:
            fails.append(f"fails even at the stiff end: {words}")
        elif soft is None or soft[0] > allowed:
            straddles.append(f"straddles: {words}")
        else:
            lines.append(f"passes even at the soft end: {words}")
        if centre is not None:
            inputs.append(Input(f"along {label} centre", _um(centre[0]), "derived"))
    head = f"tip_ok over {len(loop.poses)} poses, {len(loop.terms)} terms"
    if fails:
        return _result(node, decl, FAIL, f"tip_ok {'; '.join(fails)} ({head})", inputs=inputs)
    if straddles:
        return _result(node, decl, PASS, f"tip_ok {'; '.join(straddles + lines)} ({head})",
                       warns="stiffness-straddles", inputs=inputs)
    return _result(node, decl, PASS, f"tip_ok {'; '.join(lines)} ({head})", inputs=inputs)
````

Modify `src/aicad/kits/mech/__init__.py`:

````diff
@@ -185,6 +185,7 @@ from aicad.kits.mech.belt import Belt, BeltError, Idler
 from aicad.kits.mech.belt_checks import belt_ok
 from aicad.kits.mech.checks import meshes, turns
 from aicad.kits.mech.covers import covers
+from aicad.kits.mech.tip import tip_ok
 from aicad.kits.mech.help import belts_text, gears_text
 from aicad.kits.mech.mesh import Mesh, planar_motion
 from aicad.kits.mech.parts import Rack, RackPiece, RingGear, SpurGear, Worm, WormWheel
@@ -202,4 +203,4 @@ __all__ = ["BallScrewPair", "Belt", "BeltError", "Follower", "GearError", "GearS
            "MODULES", "Mesh", "Options", "Planetary", "Rack", "RackPiece", "RackSpec", "Rejected", "RingGear", "Slide",
            "SpurGear", "Swing", "Train", "Worm", "WormPair", "WormSpec", "WormWheel", "belt_checks", "belt_ok",
            "belts_text", "check_of", "covers", "drives", "flank_start", "gear_sketch", "gears_text", "inv",
-           "inv_inverse", "lifts", "meshes", "planar_motion", "ring_sketch", "sag", "turns"]
+           "inv_inverse", "lifts", "meshes", "planar_motion", "ring_sketch", "sag", "tip_ok", "turns"]
````

Create `src/aicad/kits/mech/tip.py`:

````python
"""`tip_ok(tip, work, load=, within= or k=, by=[slides])` (R2 spec §4): the tool tip's stiffness against the work, over
the machine's poses, as a band with its terms ranked, a three-way verdict and the target it was judged against.
Measured by `aicad.kernel.tip`.

    cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)
    yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, within=0.1*mm,
                      by=[self.x.travel, self.y.travel, self.x.ztravel])

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.checks import Declaration, check_part, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Port, export_target
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source

# the research's derived targets, k = F/δ (spec §4 "Inputs"): what a missing target is pointed at
TARGETS = ("wood ±0.1mm at 25N is 0.25 N/µm (within=0.1*mm with load=25*N)",
           "aluminium ±0.025mm at 15N is 0.6 N/µm (within=0.025*mm with load=15*N)")


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True, eq=False)
class TipOk(Declaration):
    """`tip_ok(...)`'s declaration: `tip` a frame port (a cutter's tip), `work` the part the work is held on,
    `loads` ((label, direction (x, y, z) in the checking assembly's axes, force N), ...) applied in turn at the tip
    and, equal and opposite, at the tip's point carried into the work, the target `within` (a length) or `k` (a
    stiffness), the `slides` that move the tip and the work (the poses: each at its two ends and its middle, a
    vertical one at its lowest only), or `poses` ((label, ((slide, position mm), ...)), ...) given by `at=`, and
    `torque` the tightening torque of every face-to-face joint no `screw_fits(torque=)` names."""

    tip: object = None
    work: object = None
    loads: tuple = ()
    within: Quantity | None = None
    k: Quantity | None = None
    slides: tuple = ()
    poses: tuple = ()
    torque: Quantity | None = None
    load_text: str = ""

    def default_name(self) -> str:
        return f"tip_ok({short_name(self.tip.owner)}.{self.tip.name}, {short_name(self.work)})"

    @property
    def force(self) -> float:
        """The largest of its loads (N)."""
        return max(f for _, _, f in self.loads)

    @property
    def target(self) -> float:
        """Its target stiffness (N/mm): k, or the largest load over `within`."""
        return self.k.value if self.k is not None else self.force / self.within.value


def _loads(load, source) -> tuple[tuple, str]:
    """`load` as `((label, direction, force), ...)` and its words: a force along x, y and z in turn; a `Cut`
    (`cutting_force`) its in-plane resultant along x and along y and its axial force along z; a `Load` or a vector
    (x, y, z) that direction only."""
    from aicad.parts.cutting import Cut
    from aicad.structure.holds import Load

    if isinstance(load, Quantity) and load.dim == "force":
        f = load.value
        if not f > 0:
            raise _bad(f"tip_ok load is a force over 0, the cut you design to, got {load}", source)
        return tuple((axis, d, f) for axis, d in (("x", (1.0, 0, 0)), ("y", (0, 1.0, 0)), ("z", (0, 0, 1.0)))), \
            f"{load} along x, y and z in turn"
    if isinstance(load, Cut):
        r = (load.feed.value ** 2 + load.across.value ** 2) ** 0.5
        if not r > 0:
            raise _bad("tip_ok load: this cut has no force across the tool", source)
        out = [("x", (1.0, 0, 0), r), ("y", (0, 1.0, 0), r)]
        if load.axial.value > 0:
            out.append(("z", (0, 0, 1.0), load.axial.value))
        return tuple(out), (f"the cut's {Quantity(r, 'force')} across the tool along x and y, its "
                            f"{load.axial} along z")
    vector = load.force if isinstance(load, Load) else load
    if isinstance(vector, (tuple, list)) and len(vector) == 3:
        comps = [require(c, "force", "tip_ok load's components", source).value for c in vector]
        f = sum(c * c for c in comps) ** 0.5
        if not f > 0:
            raise _bad("tip_ok load: a vector of no force", source)
        return (("along it", tuple(c / f for c in comps), f),), f"{Quantity(f, 'force')} along ({', '.join(f'{c / f:.3g}' for c in comps)})"
    raise _bad(f"tip_ok load is a force (load=30*N, along x, y and z in turn), a Cut from cutting_force, or a Load "
               f"or (x, y, z) force vector (that direction only), got {value_text(load)}", source)


def _poses(at, source) -> tuple:
    """`at=` as `((label, ((slide, position mm), ...)), ...)`: a list of poses, each a slide's `to()` or a tuple of
    them (a combination: `(self.x.travel.to(150*mm), self.y.travel.to(-150*mm))`)."""
    from aicad.checks import Moved

    out = []
    for pose in (at if isinstance(at, list) else [at]):
        parts = pose if isinstance(pose, tuple) else (pose,)
        positions = []
        for item in parts:
            if not isinstance(item, Moved) or len(item.motions) != 1 or not item.moves:
                raise _bad(f"tip_ok at= is a list of poses, each a slide's to() (self.x.travel.to(150*mm)) or a tuple "
                           f"of them, got {value_text(item)}", source)
            slide, shift = item.motions[0], item.moves[0][1]
            positions.append((slide, round(slide.at + sum(a * b for a, b in zip(shift.vector, slide.vector)), 9)))
        out.append((" and ".join(m.label for m in parts), tuple(positions)))
    return tuple(out)


@declares
def tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name: str | None = None) -> TipOk:
    """The tool tip's stiffness against the work (R2 spec §4). `tip` a frame port (`self.x.cutter.tip`); `work` the
    part the work is held on (the spoilboard, a table): the force acts at the tip and, equal and opposite, at the
    tip's point carried into it, so the loop between them is what is checked (ISO 230-1), wherever the machine stands.
    `load` a force (along the checking assembly's x, y and z in turn), a `Cut` (`cutting_force`), or a `Load` or
    (x, y, z) vector; `within=` the deflection allowed (k = F/δ) or `k=` a stiffness, one of them; `by=` the slides
    that move the tip and the work (each at its two ends and its middle, a vertical one at its lowest only), or `at=`
    poses of your own; `torque=` the tightening torque of every face-to-face joint no `screw_fits(torque=)` in the
    same checks() names (none stated: each such joint's band runs from closed to zero preload)."""
    source = caller_source()
    if not (isinstance(tip, Port) and tip.kind in ("frame", "datum")):
        raise _bad(f"tip_ok tip is a tool's tip port, a child's frame port (self.x.cutter.tip), got "
                   f"{value_text(tip)}", source)
    work = check_part(export_target(work), "tip_ok work (the part the work is held on: self.y.spoil)", source)
    loads, text = _loads(load, source)
    if (within is None) == (k is None):
        raise _bad(f"tip_ok needs one target, within= (the deflection allowed at the load) or k= (a stiffness), not "
                   f"{'both' if within is not None else 'neither'}: the research's derived cases: {TARGETS[0]}; "
                   f"{TARGETS[1]}", source)
    if within is not None:
        within = require(within, "length", "tip_ok within (the deflection allowed: within=0.1*mm)", source)
        if not within.value > 0:
            raise _bad(f"tip_ok within is a deflection over 0, got {within}", source)
    if k is not None:
        k = require(k, "stiffness", "tip_ok k (a stiffness: k=0.3*N/um)", source)
        if not k.value > 0:
            raise _bad(f"tip_ok k is a stiffness over 0, got {k}", source)
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide

    slides = tuple(motion_of(s, "tip_ok by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not all(isinstance(s, Slide) for s in slides):
        raise _bad(f"tip_ok by is the slides that move the tip and the work, [self.x.travel, self.y.travel], got "
                   f"{value_text(by)}", source)
    poses = _poses(at, source) if at is not None else ()
    if torque is not None:
        torque = require(torque, "torque", "tip_ok torque (every face-to-face joint's: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise _bad(f"tip_ok torque is the torque the screws are tightened to, over 0, got {torque}", source)
    return TipOk(tip, work, loads, within, k, slides, poses, torque, text, name=name, source=source)
````

Modify `src/aicad/structure/frame.py`:

````diff
@@ -588,10 +588,18 @@ class Linear:
         self.A = self.Z.T @ Km @ self.Z
         self.place(frame.springs)
 
-    def place(self, springs) -> None:
-        """Re-place the springs (each between nodes at one point): their rows on the reduced space."""
+    def members(self, beams) -> tuple:
+        """`(A, kept)`: the reduced stiffness of other members on the same nodes (a band's end: the same beams, other
+        sections), and their `(T, kl, idx)` for `solve(..., kept=)`."""
+        Km, kept = _members(Frame(self.frame.nodes, list(beams), []))
+        return self.Z.T @ Km @ self.Z, kept
+
+    def place(self, springs, at: dict | None = None) -> None:
+        """Re-place the springs (each between nodes at one point, as the frame's nodes stand or as `at` (node ->
+        point) places them: a pose moves the parts that carry them): their rows on the reduced space."""
+        where = (lambda k: at.get(k, self.frame.nodes[k])) if at is not None else (lambda k: self.frame.nodes[k])
         for s in springs:
-            gap = float(np.linalg.norm(np.subtract(self.frame.nodes[s.j], self.frame.nodes[s.i])))
+            gap = float(np.linalg.norm(np.subtract(where(s.j), where(s.i))))
             if gap > AT_ONE_POINT:
                 raise AicadError(f"a spring between frame nodes {s.i} and {s.j} {gap:.3g}mm apart ({s.tag}): a "
                                  f"spring acts at one point; bring its nodes there with arms")
@@ -606,13 +614,16 @@ class Linear:
                 H[6 * k + off:6 * k + off + 3] = R @ (zj - zi)
         self.H = H
 
-    def solve(self, loads: list, ks: list | None = None) -> LinearSolution:
-        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each)."""
+    def solve(self, loads: list, ks: list | None = None, A: np.ndarray | None = None,
+              kept: list | None = None) -> LinearSolution:
+        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each), and the
+        members' reduced stiffness `A` (`members()`: a band's end; its `kept` the beams' own, for their energies)."""
         n, r = self.n, self.Z.shape[1]
         kvec = np.concatenate([np.asarray(k, float) for k in (ks if ks is not None else
                                                              [s.k for s in self.springs])]) if self.springs else \
             np.zeros(0)
-        Kr = self.A + (self.H.T * kvec) @ self.H if len(kvec) else self.A.copy()
+        base = self.A if A is None else A
+        Kr = base + (self.H.T * kvec) @ self.H if len(kvec) else base.copy()
         F = np.zeros((6 * n, len(loads)))
         for c, load in enumerate(loads):
             for node, f in load.items():
@@ -629,8 +640,9 @@ class Linear:
             X = _spd_solve(Kr + max(float(np.abs(np.diag(Kr)).max()), 1.0) * (Q @ Q.T), Fr)
             X = X - Q @ (Q.T @ X)
         U = self.Z @ X
-        beams = np.zeros((len(loads), len(self.kept)))
-        for b, (T, kl, idx) in enumerate(self.kept):
+        kept = self.kept if kept is None else kept
+        beams = np.zeros((len(loads), len(kept)))
+        for b, (T, kl, idx) in enumerate(kept):
             local = T @ U[idx]  # (12, m)
             beams[:, b] = 0.5 * np.einsum("im,im->m", local, kl @ local)
         D = (self.H @ X).T.reshape(len(loads), len(self.springs), 6)  # each spring's deformation, per load
````

Modify `src/aicad/structure/joint_springs.py`:

````diff
@@ -112,11 +112,12 @@ def face_to_face(points: list, edge: tuple, d: float, torque_nm: float | None =
 
 
 def bounded(words: str) -> Band:
-    """An unclassified joint, rigid to pinned (its rotations free at the soft end), "bounded, not modelled"."""
+    """An unclassified joint, "bounded, not modelled": rigid within the band (no data puts it anywhere between), and
+    pinned (as E1 pins it: a row of screws free about its line, one screw every way) only in the outer pinned bound,
+    where it may be a mechanism; a straddle it decides says "stiffen it or test it"."""
     inf = math.inf
     stiff = (inf,) * 6
-    soft = (inf, inf, inf, 0.0, 0.0, 0.0)
-    return Band(stiff, stiff, soft, "bounded", f"{words} (bounded, not modelled: rigid to pinned)", ())
+    return Band(stiff, stiff, stiff, "bounded", f"{words} (bounded, not modelled: rigid to pinned)", ())
 
 
 def series_of(size: float) -> int:
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/mech/test_r2_tip_loop.py tests/mech/test_fuzz_r2_tip_loop.py tests/kernel/test_m2d_lints.py tests/structure/test_r2_joints.py tests/structure/test_r2_springs.py tests/structure/test_r2_guides_drives.py tests/structure/test_r2_members.py tests/test_check_cache.py tests/test_codes.py tests/test_meta.py -q -p no:randomly`. Expected: all pass; the router's loop about 7s (5.4s to build it, 0.9s to solve 9 poses x 5 ends), the module's three builds about 2 minutes.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/mech/test_fuzz_r2_tip_loop.py`:

````python
"""R2 Task 6's property: the loop (`blocks_between`) is exactly the vertices on some simple path between the tip and
the work, on any small graph (checked against every simple path, enumerated)."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.tip import blocks_between

V = list("abcdefg")


def _simple_paths(adj, s, t):
    out, stack = set(), [(s, (s,))]
    while stack:
        v, path = stack.pop()
        if v == t:
            out |= set(path)
            continue
        for w in adj.get(v, ()):
            if w not in path:
                stack.append((w, path + (w,)))
    return out


@given(st.lists(st.tuples(st.sampled_from(V), st.sampled_from(V)), min_size=1, max_size=14),
       st.sampled_from(V), st.sampled_from(V))
def test_the_loop_is_every_vertex_on_a_simple_path(edges, s, t):
    adj: dict = {v: set() for v in V}
    for a, b in edges:
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    if s == t:
        return
    want = _simple_paths(adj, s, t)
    assert blocks_between(adj, s, t) == want
````

Run: `uv run pytest tests/mech/test_fuzz_r2_tip_loop.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/specs/2026-09-26-aicad-design.md src/aicad/check_cache.py src/aicad/diagnostics.py src/aicad/kernel/measure.py src/aicad/kernel/tip.py src/aicad/kits/mech/__init__.py src/aicad/kits/mech/tip.py src/aicad/structure/frame.py src/aicad/structure/joint_springs.py tests/kernel/test_m2d_lints.py tests/mech/test_fuzz_r2_tip_loop.py tests/mech/test_r2_tip_loop.py tests/structure/test_r2_joints.py
git commit -m "R2 Task 6: tip_ok's loop, model and solves: the blocks between tip and work, bought blocks rigid, guides and drives re-placed per pose, one reduction and a Cholesky per pose and band end; the three-way verdict

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 7: `tip_ok`'s report: the verdict, the ranked terms, break-evens, deciding terms, play and the first mode (model: most capable)

Spec §4 "What it reports", "The verdict"; §8 task 7; §11.2 "Honesty, tested".
- **Per direction** (`kernel.tip_report.report`): the head line, the band (N/µm with its µm at the load) and its centre against the stated target; the terms ranked by their share of the compliance (strain energy, Task 1), the top 5 (`TOP`) with short labels, each with its µm band and share, every term in the record with its kind and band; omitted terms with break-evens (the spindle's nose, a motor's holding: "the stiff end holds only if it is over ..."; along the tool, a radial nose "does not move the tip along the tool"); play apart (a nut's axial play, THK's 50µm unpreloaded; guides' clearance by class, `GUIDE_PLAY`); the deciding terms of a straddle, found by each term's own swing between its band ends (bounded joints grouped by part-class pair), each with its fix and test (`FIXES`); the kinds counted; the outer bounds (rigid, pinned); the accuracy line (`ACCURACY`, printed beside the band, never multiplied into it); the reference classes; the first mode's upper bound (Rayleigh's quotient on the static shape).
- **Warnings** (order: `stiffness-straddles` first, as the check's code): `play-exceeds` (play alone over the allowance), `low-first-mode` (under 30Hz), `decompresses`, `slips` (a torqued face-to-face joint past its decompression moment or its slip capacity), `preload-exceeded` (a block past its preload). Only a check's first warning becomes its diagnostic: the others are in its message (Decision 9).
- **The sources** (`aicad.structure.tip_data`): `ROSJORDET`, `LIAMN`, `LASPAS`, `MAJDA`, `KIRSANOV`, `HIWIN_PLAY`.

**Files:**
- Create: `src/aicad/kernel/tip_report.py`, `src/aicad/structure/tip_data.py`.
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md`, `src/aicad/diagnostics.py`, `src/aicad/kernel/tip.py`.
- Create (tests): `tests/mech/test_r2_tip_report.py`, `tests/mech/test_fuzz_r2_tip_report.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/kernel/test_m2d_lints.py`: the pinned set gains `play-exceeds`, `low-first-mode`, `decompresses`, `slips`.
- Run also: `tests/mech/test_r2_tip_loop.py`, `tests/test_codes.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 6's `Loop`, `Reading`, `solve_pose`, `band_of`, `verdict`; Task 4's `FaceToFace.m_dec`, `.slip`; Task 2's `preload_exceeded`.
- *Produces:* `aicad.kernel.tip_report.report(node, decl, loop, readings, profile)` (the check's result, through `kernel.measure._result`), `TOP`; `aicad.structure.tip_data`: `ACCURACY`, `CLASSES`, `FIRST_MODE_FLAG = 30.0`, `GUIDE_PLAY`, `FIXES`, the sources. Codes `play-exceeds`, `low-first-mode`, `decompresses`, `slips`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/mech/test_r2_tip_report.py`:

````python
"""R2 Task 7 (spec §4 "What it reports", "The verdict", §11.2 "Honesty, tested"): `tip_ok`'s report on the router:
the band with its centre against the stated target, the terms ranked by share (the cutter first), every term in the
record with its kind and its band, the omitted terms with their break-evens (never a number for the spindle's nose),
play apart, the deciding terms with their fixes and tests, the kinds counted with the outer bounds, the accuracy line
printed beside the band, the first mode; the aluminium point's play over its allowance; a torque stated closes the
face-to-face joints; a spindle's stated nose stiffness is a term, not an omission."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

TIPS = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import C3D_201, EndMill, EndMillSpec, Spindle
from parts.router import COLLET, NOSE, Router, ZStage


class TipRouter(Router):
    end_mill: EndMillSpec = C3D_201  # the #201, 45.5mm out, whatever the example's own

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z],
                          name="wood")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=15 * N, within=0.025 * mm, by=[x, y, z],
                          name="aluminium")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, k=0.3 * N / um, by=[x, y, z],
                          torque=0.5 * N * m, name="torqued")


class StiffZ(ZStage):
    """Z alone, its spindle's nose stated."""

    end_mill: EndMillSpec = C3D_201

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE, stiffness=2 * N / um)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET)
        joint(self.spindle.nut, self.cutter.nut)
        from lib.router_parts import BORE_Z, CAP_X, ClampCap, cradle_x

        cx = self.pos + cradle_x(self.end_mill)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def checks(self):
        yield mech.tip_ok(self.cutter.tip, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide])


__main_part__ = TipRouter
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    (root / "parts" / "tips.py").write_text(TIPS)
    return root


@pytest.fixture(scope="module")
def tips(project):
    result = build_file("parts/tips.py", root=project, only=["wood", "aluminium", "torqued"])
    return {c.name: c for c in result.checks}


def _block(message: str, label: str) -> str:
    """One direction's lines of a report."""
    start = message.index(f"along {label} at ")
    end = message.find("\nstraddles: ", start + 1)
    nxt = [i for i in (message.find("\nstraddles: ", start + 1), message.find("\npasses even", start + 1),
                       message.find("\nfails even", start + 1)) if i > 0]
    return message[start:min(nxt) if nxt else len(message)]


def test_the_band_its_centre_and_its_target_with_its_inputs(tips):
    c = tips["wood"]
    assert c.passed and c.warns == "stiffness-straddles", c.message
    x = _block(c.message, "x")
    assert "N/µm (" in x and "at 30N, centre " in x and "against 0.3 N/µm (0.1mm at 30N, stated)" in x, x


def test_the_terms_ranked_the_cutter_first_each_with_its_kind_and_band(tips):
    c = tips["wood"]
    x = _block(c.message, "x")
    assert "  1. x.z.cutter: carbide rod 45.5mm out of its nut, stepped to whole at Ø4.44" in x, x
    assert "21.8µm–81.9µm" in x
    terms = [i for i in c.inputs if i.name.startswith("along x: ")]
    assert len(terms) >= 10
    for i in terms:  # every term in the record: its band and its kind (no stiffness without its band)
        assert "µm–" in i.value and any(f"({k}): " in i.value for k in ("sourced", "given", "derived", "typical",
                                                                          "unverified", "placeholder", "bounded")), \
            i.value


def test_an_omitted_nose_gives_a_break_even_never_a_number(tips):
    x = _block(tips["wood"].message, "x")
    assert "x.z.spindle's nose (the stiff end holds only if it is over " in x and "Spindle(..., stiffness=)" in x
    assert "x.screw's motor's holding stiffness (the stiff end holds only if it is over " in x
    z = tips["wood"].message[tips["wood"].message.index("along z at "):]
    assert "x.z.spindle's nose (radial: it does not move the tip along the tool)" in z, z


def test_play_is_apart_and_the_deciding_terms_name_a_fix_and_a_test(tips):
    x = _block(tips["wood"].message, "x")
    assert "play, apart: x.screw's nut ≤ 50µm (THK General Catalog A15-19, Table 13)" in x, x
    assert "decides: x.z.cutter (" in x and "test: a dial at the tip" in x, x


def test_the_kinds_the_outer_bounds_the_accuracy_line_and_the_first_mode(tips):
    x = _block(tips["wood"].message, "x")
    assert "  terms: " in x and " bounded, " in x and "outer bounds " in x and "(rigid)" in x
    assert "uncalibrated: lumped models like this have been 11% to 2x off measured (Røsjordet & Hovland)" in x
    assert "first mode along x ≤ " in x and "Hz (Rayleigh, an upper bound)" in x


def test_at_the_aluminium_point_play_alone_is_over_its_allowance(tips):
    """60–70µm of play against 25 (the feasibility study §4): said beside the straddle, which leads."""
    c = tips["aluminium"]
    assert c.passed and c.warns == "stiffness-straddles", c.message
    assert "along x play alone, " in c.message and "is over the 25µm allowed" in c.message, c.message


def test_a_stated_torque_closes_the_face_to_face_joints(tips):
    wood, torqued = tips["wood"].message, tips["torqued"].message
    assert "stays closed: " in wood and "stays closed: " not in torqued
    assert "against 0.3 N/µm (0.3 N/µm, stated)" in torqued, torqued


def test_a_stated_nose_stiffness_is_a_term(project):
    result = build_file("parts/tips.py:StiffZ", root=project, only=["tip_ok"])
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    assert "spindle's nose" not in c.message.split("omitted:")[-1].split("\n")[0], c.message
    assert any("spindle's nose" in i.name and "(given)" in i.value for i in c.inputs), \
        [i.name for i in c.inputs]
````

Modify `tests/kernel/test_m2d_lints.py`:

````diff
@@ -460,7 +460,8 @@ def test_each_registered_lint_matches_its_implementation():
                                            "cable-bundle-ties",
                                            # a passing holds that carries nothing (probe FINDINGS quick fix 11)
                                            "holds-vacuous", "load-not-carried", "preload-exceeded",
-                                           "stiffness-straddles"}
+                                           "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses",
+                                           "slips"}
 
 
 # --- fix round 1 (M2d Task 3 review) ---------------------------------------------------------------
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/mech/test_r2_tip_report.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'tip_report'`; the message carries the verdict only.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -599,6 +599,10 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `load-not-carried` (warning, allowable: a passing `holds`) *(R2)*: a case's load reaches no ground on the path: the part it moves is held off the path only where the load comes in (a spare there would lock the load to the ground, the 0mm pass), or its slide's drive is off the path; the case is not read, never a 0mm pass, and the message names the parts to put on the path or `supports=`.
 - `preload-exceeded` (warning, allowable: a passing `holds` or `tip_ok`) *(R2)*: a guide block carries more across its rail than THK's 2.8 x its stated preload (Hiwin's light preload Z1, 0.02·C): its stiffness falls to the clearance curve, 4.5x softer; a heavier preload class or more blocks.
 - `stiffness-straddles` (warning, allowable: a passing `tip_ok`) *(R2)*: the tip's stiffness band straddles its target (its stiff end passes, its soft end does not): the deciding terms (each uncertain term moved alone across its band, those whose swing crosses the target, ranked by swing), each with its fix (a priced design move) and its test (the measurement that would settle it); "the combination decides" when no one term crosses it.
+- `play-exceeds` (warning, allowable: a passing `tip_ok`) *(R2)*: play alone along a direction (each drive's nut's along its axis, each guide's clearance across its rails), reported apart from the band, is over the allowance; take it out (a preloaded nut, the firmware's backlash compensation) or allow more.
+- `low-first-mode` (warning, allowable: a passing `tip_ok`) *(R2)*: even the upper bound of the loop's first mode (Rayleigh's quotient on the static shape under the moving parts' masses) is under 30Hz (the research's flag); stiffen the loop or lighten what moves.
+- `decompresses` (warning, allowable: a passing `tip_ok`) *(R2)*: a torqued face-to-face joint's moment in the tip's load case is over its decompression moment (ΣF_p·b/6); a higher torque, more screws or a wider contact.
+- `slips` (warning, allowable: a passing `tip_ok`) *(R2)*: a torqued face-to-face joint's shear is over μ·n·F_p, μ a placeholder (no sourced friction for 6061 faying faces: a warning until one is fetched); a higher torque, more screws or a pin.
 - `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*
 
 *Advisory* (never stops the build, and cannot itself be allowed):
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -73,8 +73,10 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              # R2: a passing holds whose case's load reaches no ground on the path (its only holds are where the load
              # comes in), a block past its stated preload
              "load-not-carried", "preload-exceeded",
-             # R2: a passing tip_ok whose band straddles its target (the deciding terms named with their fixes)
-             "stiffness-straddles")
+             # R2: a passing tip_ok whose band straddles its target (the deciding terms named with their fixes), whose
+             # play alone is over its allowance, whose first mode's upper bound is under 30Hz, a torqued face-to-face
+             # joint past its decompression moment or its slip capacity (μ a placeholder: a warning until sourced)
+             "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
````

Modify `src/aicad/kernel/tip.py`:

````diff
@@ -100,6 +100,7 @@ class Drive:
     screw: str
     fixed: list
     units: tuple
+    holding_given: bool = False
 
 
 def _drives(node, g, kinds: dict) -> list[Drive]:
@@ -305,6 +306,10 @@ class Term:
     model: str
     beams: list = field(default_factory=list)
     band: object = None  # a member's `MemberBand`, else None
+    cls: str = "member"  # what it is, for its fix and test (`structure.tip_data.FIXES`)
+    uncertain: bool = False  # its band has width (or it is bounded): a straddle may turn on it
+    extra_names: list = field(default_factory=list)  # a grouped term's joints
+    short: str = ""  # its line in the ranking (the record keeps `model`)
 
 
 @dataclass
@@ -344,6 +349,10 @@ class Loop:
     axis: np.ndarray
     drives: list = field(default_factory=list)
     inputs: list = field(default_factory=list)  # the record's lines about the loop itself
+    drive_axes: dict = field(default_factory=dict)  # a drive's screw -> its axis
+    guide_rows: dict = field(default_factory=dict)  # a guide group's term -> (its preload class, its rows)
+    poses_slides: list = field(default_factory=list)
+    reduced: dict = field(default_factory=dict)  # the members' reductions by their terms' ends (`solve_pose`)
     tip_unit: str = ""
     tip_holder: str = ""
     tip_point: np.ndarray | None = None
@@ -528,8 +537,14 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
             first = len(frame.beams)
             members[u] = build_member(frame, b, member_modulus(data, b.part, profile, axis_u, b), attach[u],
                                       walls_t=walls_t, phi=phi, axis=axis_u, g=getattr(data, "g", None) and data.g.value)
-            terms[u] = Term(u, "derived", f"{u}: {data.name} member, sliced", list(range(first, len(frame.beams))),
-                            _member_band(members[u], b))
+            band = _member_band(members[u], b)
+            cls = "member" if band is None else ("torsion" if band.torsion != (1.0, 1.0) else "plate")
+            terms[u] = Term(u, "derived" if band is None else band.kind,
+                            f"{u}: {data.name}, sliced" + (f"; {band.model}" if band is not None else ""),
+                            list(range(first, len(frame.beams))), band, cls, band is not None)
+            terms[u].short = (f"{u}: {data.name}" + ("" if band is None else
+                                                     f", a plate banded x{mb.STIFF:g} to x{mb.OUT_OF_PLANE_SOFT:g}"
+                                                     if cls == "plate" else ", It 0.10 to 0.15·I"))
         elif role[u] == "block":
             p = attach[u][0] if attach[u] else np.asarray(node.children[u].to_world((0.0, 0.0, 0.0)), float)
             bodies[u] = frame.node(p)
@@ -548,23 +563,37 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
         return k
 
     joint_springs = []
+    bounded_keys: dict = {}
     torques = _torques(declared)
-    for j in groups:
+    for j in groups:  # its translations a stiff spring too (`RIGID`: a few hundredths of a µm), so its shear is read
         ia, ib = at(j.a, j.point), at(j.b, j.point)
-        frame.ties.append(Tie(ia, ib, j.frame, (0, 1, 2), tag=("joint", j)))
         u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
         pts = [(float((np.asarray(s.point) - j.point) @ u), float((np.asarray(s.point) - j.point) @ v))
                for s in j.screws]
         torque = torques.get(id(j.screws[0].through), decl.torque.value if decl.torque is not None else None)
+        reading = None
         if j.pattern == "spread" and j.edge is not None:
             reading = js.face_to_face(pts, j.edge, j.screws[0].screw.d.value, torque)
             band, model = reading.band, reading.model
         else:
             band = js.bounded(f"{len(j.screws)} {j.screws[0].screw.name} in a {j.pattern}")
             model = band.model
-        key = f"the joint {j.name}"
-        terms[key] = Term(key, band.kind, model)
-        joint_springs.append(PoseSpring(ia, ib, j.frame, band, key, joint=True, extra={"joint": j}))
+        bounded = band.kind == "bounded"
+        if bounded:  # one term for every bounded joint between parts of the same two classes (a machine's feet)
+            pair = tuple(sorted(type(node.children[x].part).__name__ for x in (j.a, j.b)))
+            key = bounded_keys.setdefault(pair, f"the {pair[0]}–{pair[1]} joints")
+            had = terms.get(key)
+            names = (had.extra_names if had is not None else []) + [j.name]
+            terms[key] = Term(key, band.kind, f"{key}: {', '.join(names)} (bounded, not modelled: rigid to "
+                                              f"pinned)", cls="bounded", uncertain=True)
+            terms[key].extra_names = names
+            terms[key].short = f"{key}: {len(names)} {j.screws[0].screw.name} groups (bounded, not modelled)"
+        else:
+            key = f"the joint {j.name}"
+            terms[key] = Term(key, band.kind, model, cls="joint", uncertain=band.stiff != band.soft)
+            terms[key].short = key + (" (face to face: closed to zero preload, Σk·z² about its edge)" if torque is None
+                                      else f" (face to face at {torque:g}N·m)")
+        joint_springs.append(PoseSpring(ia, ib, j.frame, band, key, joint=True, extra={"joint": j, "reading": reading}))
     for a in units:
         for b in units:
             if b <= a or a not in {**members, **bodies} or b not in {**members, **bodies}:
@@ -591,7 +620,7 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
         ns, nn = at(holder, nut_point), frame.node(nut_point)
         band = sp.nose(spindle.stiffness.value)
         rows = _frame_of(axis)
-        terms[f"{holder}'s nose"] = Term(f"{holder}'s nose", "given", band.model)
+        terms[f"{holder}'s nose"] = Term(f"{holder}'s nose", "given", band.model, cls="nose", short=band.model)
         tool_springs.append(PoseSpring(ns, nn, rows, band, f"{holder}'s nose"))
         side = frame.node(tip_point)
         frame.ties.append(Tie(nn, side, arm=True, tag=("arm", "nose")))
@@ -599,7 +628,10 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
         omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
     if is_tool:
         cutter = sp.cutter(tool.spec, float(tool.stickout.value))
-        terms[tip_u] = Term(tip_u, cutter.kind, f"{tip_u}: {cutter.model}")
+        out_mm = float(tool.stickout.value)
+        terms[tip_u] = Term(tip_u, cutter.kind, f"{tip_u}: {cutter.model}", cls="cutter", uncertain=True,
+                            short=f"{tip_u}: carbide rod {out_mm:.3g}mm out of its nut, stepped to whole at "
+                                  f"Ø{sp.WHOLE_SOFT * tool.spec.d.value:.2f} (Mitsubishi 0.7 to 0.8·D)")
         tool_springs.append(PoseSpring(side, tip, _frame_of(axis), cutter, tip_u))
     work_nodes = [at(work_u, tip_point + shift[(tip_u, k)] - shift[(work_u, k)]) for k in range(len(poses))]
     # per pose: guides, drives, and where the moved nodes stand
@@ -626,7 +658,9 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
                 rows = (tuple(along), tuple(radial), tuple(np.cross(along, radial)))
                 springs.append(PoseSpring(ia, ib, rows, band, key, extra={"carriage": c, "spec": part.spec}))
             if key not in terms:
-                terms[key] = Term(key, "unverified", f"{key}: {len(blocks)} {spec.name}: {sp.guide(spec).model}")
+                terms[key] = Term(key, "unverified", f"{key}: {len(blocks)} {spec.name}: {sp.guide(spec).model}",
+                                  cls="guide", uncertain=True,
+                                  short=f"{key}: {len(blocks)} {spec.name} (Hiwin radial; lateral 0.7x, unverified)")
         for d, bk, nut, saxis in drive_at:
             a_mm = abs(float((nut + shift[(d.nut, k)] - (bk + shift[(d.a, k)])) @ saxis))
             pair = d.pair
@@ -640,7 +674,9 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
             springs.append(PoseSpring(ia, ib, (tuple(saxis), tuple(side_), tuple(np.cross(saxis, side_))), band,
                                       key, extra={"drive": d, "a": a_mm}))
             if key not in terms:
-                terms[key] = Term(key, "derived", f"{key}: {band.model}")
+                terms[key] = Term(key, "derived", f"{key}: {band.model}", cls="drive", uncertain=True,
+                                  short=f"{key}: {pair.screw.name} nut {a_mm:.0f}mm from its fixed support "
+                                        f"(THK, Hiwin)")
         per_pose.append(springs)
     fixed = {bodies[work_u]: range(6)}
     linear = Linear(frame, fixed)
@@ -648,8 +684,16 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
     owner = _owners(frame, members, bodies)
     for k in range(len(poses)):
         places.append({n: tuple(np.asarray(frame.nodes[n]) + shift[(owner[n], k)]) for n in owner})
+    for d in drives:
+        d.holding_given = _holding(node, g, d) is not None
     loop_ = Loop(frame, fixed, linear, terms, poses, per_pose, places, work_nodes, tip, units, rigid, omitted, axis,
                  drives)
+    loop_.drive_axes = {d.screw: saxis for d, _, _, saxis in drive_at}
+    loop_.guide_rows = {}
+    for s_ in per_pose[0] if per_pose else []:
+        if "carriage" in s_.extra and s_.term not in loop_.guide_rows:
+            part = node.children[s_.extra["carriage"]].part
+            loop_.guide_rows[s_.term] = (getattr(part, "preload", "Z0"), s_.rows)
     loop_.tip_unit, loop_.tip_holder, loop_.tip_point = tip_u, holder, tip_point
     for k in range(len(poses)):  # the tip's node and its tool-end nodes move with the tip's part
         for n in (tip, side) + ((nn,) if nut_point is not None else ()):
@@ -698,7 +742,9 @@ def _owners(frame, members, bodies) -> dict:
 
 
 def _member_band(m, b) -> object:
-    """A member's band: a plate's bending (`member_bands.plate`) or a typical extrusion's torsion, else None."""
+    """A member's band: a plate's bending (`member_bands.plate`: any plate-like member, an upright on two feet as much
+    as a table on four blocks: point supports, which the band covers), or a typical extrusion's torsion, else
+    None."""
     catalog = getattr(type(b.part), "catalog_section", None)
     if catalog is not None:
         sec = catalog(b.part)
@@ -761,8 +807,8 @@ def _scaled(beam: Beam, band, end: str) -> Beam:
 
 def _k(spring: PoseSpring, end: str) -> tuple:
     """A pose's spring's stiffness at a band's `end`, or an outer bound's ("rigid": a joint rigid, any other spring
-    at its stiff end; "pinned": a joint's rotations free, any other at its soft end); a joint's translations are its
-    ties'."""
+    at its stiff end; "pinned": a joint pinned as E1 pins it, any other at its soft end); a joint's translations are
+    `RIGID` (held, its shear read from its spring)."""
     if spring.joint:
         if end == "rigid":
             k = RIGID
@@ -771,7 +817,7 @@ def _k(spring: PoseSpring, end: str) -> tuple:
             k = tuple(RIGID[d] if d in held else 0.0 for d in range(6))
         else:
             k = _finite(spring.band.at(end))
-        return (0.0, 0.0, 0.0) + tuple(k[3:])
+        return tuple(RIGID[:3]) + tuple(k[3:])
     return _finite(spring.band.at({"rigid": "stiff", "pinned": "soft"}.get(end, end)))
 
 
@@ -784,12 +830,14 @@ def solve_loop(node, loop: Loop, decl) -> list[Reading]:
     member_ends = {}
     for end in (*ENDS, *BOUNDS):
         band_end = {"rigid": "stiff", "pinned": "soft"}.get(end, end)
-        beams = list(loop.frame.beams)
-        for term in loop.terms.values():
-            if term.band is not None:
-                for b in term.beams:
-                    beams[b] = _scaled(beams[b], term.band, band_end)
-        member_ends[end] = loop.linear.members(beams)
+        ends = tuple((t.key, band_end) for t in loop.terms.values() if t.band is not None)
+        if ends not in loop.reduced:
+            beams = list(loop.frame.beams)
+            for key, e in ends:
+                for b in loop.terms[key].beams:
+                    beams[b] = _scaled(beams[b], loop.terms[key].band, e)
+            loop.reduced[ends] = loop.linear.members(beams)
+        member_ends[end] = loop.reduced[ends]
     beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
     out = []
     for k in range(len(loop.poses)):
@@ -826,6 +874,35 @@ def solve_loop(node, loop: Loop, decl) -> list[Reading]:
     return out
 
 
+def solve_pose(node, loop: Loop, decl, k: int, end_of=lambda term: "centre", outer: str | None = None,
+               spring_end=None):
+    """The loads at pose `k` with each term at the band end `end_of(term key)` (an outer bound for every term when
+    `outer`; `spring_end(spring)` a spring's own, a bounded joint's "rigid" or "pinned"): the `LinearSolution`, or None
+    when a mechanism."""
+    from aicad.kernel.evaluate import placed_direction
+
+    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
+    ends = tuple((term.key, {"rigid": "stiff", "pinned": "soft"}.get(outer or end_of(term.key),
+                                                                    outer or end_of(term.key)))
+                 for term in loop.terms.values() if term.band is not None)
+    if ends not in loop.reduced:  # the members' reduction at these ends, once (it is pose-invariant)
+        beams = list(loop.frame.beams)
+        for key, end in ends:
+            for b in loop.terms[key].beams:
+                beams[b] = _scaled(beams[b], loop.terms[key].band, end)
+        loop.reduced[ends] = loop.linear.members(beams)
+    A, kept = loop.reduced[ends]
+    springs = loop.springs[k]
+    loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
+    loads = [{loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]}
+             for d, (_, _, f) in zip(dirs, decl.loads)]
+    ks = [_k(s, outer or (spring_end(s) if spring_end is not None else end_of(s.term))) for s in springs]
+    try:
+        return loop.linear.solve(loads, ks, A, kept)
+    except Unsolved:
+        return None
+
+
 def _free_words(loop: Loop, mode, springs=()) -> str:
     """A mechanism's words: a guided part sliding along its rails with nothing driving it (spec §4 "Errors"), else
     the term that moves most in it."""
@@ -860,7 +937,9 @@ def measure_tip_ok(node, decl, profile, declared=()):
     except LoopError as err:
         return _result(node, decl, FAIL, err.message, code=err.code)
     readings = solve_loop(node, loop, decl)
-    return verdict(node, decl, loop, readings)
+    from aicad.kernel.tip_report import report
+
+    return report(node, decl, loop, readings, profile)
 
 
 def band_of(readings: list, direction: int, end: str) -> tuple[float, int] | None:
````

Create `src/aicad/kernel/tip_report.py`:

````python
"""`tip_ok`'s report (R2 spec §4 "What it reports", "The verdict"): per load direction, at its worst pose, in ISO
230-1's terms: the direct compliance as a band with its centre, the cross compliance, the target with its inputs
beside the reference classes; the terms ranked by their share of the work at the centre (the top five printed, every
one in the record); what is omitted, each with its break-even; play, apart; the kinds counted; the outer bounds; the
accuracy line, printed, not multiplied in; the first mode by Rayleigh's quotient (an upper bound). The verdict:
"fails even at the stiff end" fails; "passes even at the soft end" passes; "straddles" passes with
`stiffness-straddles`, naming the deciding terms (each uncertain term moved alone across its band, the ones whose
swing crosses the target, ranked by swing) each with its fix and its test, or "the combination decides".

Warnings: `stiffness-straddles`, `play-exceeds` (play alone over the allowance), `low-first-mode` (even the upper
bound under 30Hz), `decompresses` (a torqued face-to-face joint's moment over its decompression moment), `slips` (its
shear over μ·n·F_p, μ a placeholder), `preload-exceeded` (a block past 2.8·P0 of a stated preload). Working units N,
mm, N·mm."""
import math

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.kernel.tip import BOUNDS, ENDS, band_of, solve_pose
from aicad.structure import springs as sp
from aicad.structure import tip_data as td
from aicad.structure.joint_springs import SLIP_MU

TOP = 5  # terms printed; the record carries all


def _um(x: float) -> str:
    return f"{x * 1000:.3g}µm"


def _k(n_mm: float) -> str:
    """A stiffness (N/mm) in N/µm, two figures past the point at most."""
    return f"{n_mm / 1000:.2g} N/µm"


def _contributions(sol, c: int, f: float, beam_term: dict, springs: list) -> dict:
    """Each term's part of the tip's motion along direction `c` (mm): 2E/F, its strain energy's share of the work."""
    out: dict = {}
    for b, e in enumerate(sol.beam_energy[c]):
        key = beam_term.get(b)
        if key is not None:
            out[key] = out.get(key, 0.0) + 2 * float(e) / f
    for s, e in zip(springs, sol.spring_energy[c]):
        out[s.term] = out.get(s.term, 0.0) + 2 * float(e) / f
    return out


def _deciding(node, decl, loop, k: int, c: int, f: float, allowed: float) -> list:
    """`[(swing mm or inf, term, crosses)]`: each uncertain term alone across its band (others at their centre) at pose
    `k`, its swing in the tip's motion along `c` and whether it crosses `allowed`; largest first."""
    out = []
    for term in loop.terms.values():
        if not term.uncertain:
            continue
        lo_end, hi_end = ("rigid", "pinned") if term.cls == "bounded" else ("stiff", "soft")

        def end_of(key, end=None, t=term):
            return end if key == t.key else "centre"

        def at(end):
            if term.cls == "bounded":  # a bounded joint: rigid, or pinned as E1 pins it, the rest at their centres
                sol = solve_pose(node, loop, decl, k, spring_end=lambda s: end if s.term == term.key else "centre")
            else:
                sol = solve_pose(node, loop, decl, k, lambda key: end_of(key, end))
            if sol is None:
                return math.inf
            d = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
            return float(d @ _dir(node, decl, c))

        lo, hi = at(lo_end), at(hi_end)
        swing = hi - lo
        if swing <= 1e-9:
            continue
        out.append((swing, term, lo <= allowed < hi))
    return sorted(out, key=lambda t: -t[0])


def _dir(node, decl, c: int) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    return np.asarray(placed_direction(node, decl.loads[c][1]), float)


def _first_mode(node, decl, loop, sol, c: int, f: float, profile, k: int) -> float | None:
    """Rayleigh's quotient on the static shape under the moving parts' masses (each lumped at the frame node nearest
    its centre at the pose): ω² = F·u / Σm·u², an upper bound (Hz)."""
    from aicad.kernel.mass import mass_and_centre

    moving = [u for u in node.children if any(_carries(node, s, u) for s in loop.poses_slides)] \
        if getattr(loop, "poses_slides", None) else []
    if not moving:
        return None
    nodes = np.array([loop.at[k].get(n, loop.frame.nodes[n]) for n in range(len(loop.frame.nodes))], float)
    u = sol.u[c]
    num = f * float((u[loop.tip][:3] - u[loop.work_nodes[k]][:3]) @ _dir(node, decl, c))
    den = 0.0
    for name in moving:
        grams, centre = mass_and_centre([node.children[name]], profile)
        if centre is None or grams <= 0:
            continue
        n = int(np.argmin(np.linalg.norm(nodes - np.asarray(centre, float), axis=1)))
        den += grams / 1000 * float(u[n][:3] @ u[n][:3])
    if den <= 0 or num <= 0:
        return None
    return math.sqrt(1000 * num / den) / (2 * math.pi)


def _carries(node, slide, unit) -> bool:
    from aicad.kernel.covers import _carried

    return _carried(node.children[unit].part, slide, node.part)


def _breakeven(loop, node, decl, c: int, f: float, margin: float, holds: str) -> list:
    """Each omitted spring's break-even: the stiffness it needs for the verdict to hold (`holds`: "passes" its soft
    end, "the stiff end holds" a straddle's), from the margin left (mm)."""
    out = []
    d = _dir(node, decl, c)
    for what, why in loop.omitted:
        if "nose" in what:
            across = math.sqrt(max(0.0, 1 - float(d @ loop.axis) ** 2))
            if across < 0.5:
                out.append(f"{what} (radial: it does not move the tip along the tool)")
            elif margin <= 0:
                out.append(f"{what} (no stiffness would: the rest already uses the allowance)")
            else:
                out.append(f"{what} ({holds} only if it is over {_k(f / margin)}: Spindle(..., stiffness=))")
        elif "work" in why:
            out.append(f"{what}: {why}")
    for dr in loop.drives:
        if getattr(dr, "holding_given", False):
            continue
        axis = np.asarray(loop.drive_axes[dr.screw])
        if abs(float(axis @ d)) < 0.5 or margin <= 0:
            continue
        lead = dr.pair.screw.lead.value
        need = f / margin / (2 * math.pi / lead) ** 2 / 1000  # N·m/rad
        out.append(f"{dr.screw}'s motor's holding stiffness ({holds} only if it is over {need:.3g}N·m/rad: "
                   f"Nema(..., holding=))")
    return out


def _play(loop, node, decl, c: int) -> tuple[float, list]:
    """Play along direction `c`, apart (mm): each drive's nut's along its axis, each guide group's across its rails."""
    d = _dir(node, decl, c)
    total, words = 0.0, []
    for dr in loop.drives:
        axis = np.asarray(loop.drive_axes[dr.screw])
        share = abs(float(axis @ d))
        if share > 0.01:
            play = dr.pair.screw.play.value * share
            total += play
            words.append(f"{dr.screw}'s nut ≤ {_um(play)} ({dr.pair.screw.play.source.title if hasattr(dr.pair.screw.play, 'source') else 'its catalogue'})")
    for key, (preload, rows) in loop.guide_rows.items():
        across = math.sqrt(max(0.0, 1 - float(np.asarray(rows[0]) @ d) ** 2))
        clearance = td.GUIDE_PLAY.get(preload, 0.0) * across
        if clearance > 0:
            total += clearance
            words.append(f"{key} ≤ {_um(clearance)} (Hiwin {preload}'s clearance)")
    return total, words


def report(node, decl, loop, readings, profile):
    """The check's result (the module's docstring)."""
    from aicad.kernel.measure import _result

    target = decl.target
    stated = (f"{decl.within} at {decl.force:.3g}N, stated" if decl.within is not None else
              f"{decl.k.value / 1000:.3g} N/µm, stated")
    blocks, warns, fails, inputs = [], [], [], list(loop.inputs)
    verdicts = []
    beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
    for c, (label, _, f) in enumerate(decl.loads):
        allowed = f / target
        stiff, soft = band_of(readings, c, "stiff"), band_of(readings, c, "soft")
        centre = band_of(readings, c, "centre")
        if stiff is None:
            free = next(r.free for r in readings if r.direction == c and r.end == "stiff" and r.free)
            return _result(node, decl, FAIL, f"tip_ok along {label}: {free}", code="bad-load", inputs=inputs)
        k = (soft or centre or stiff)[1]
        pose = loop.poses[k][0]
        springs = loop.springs[k]
        mid = solve_pose(node, loop, decl, k)
        lo_sol = solve_pose(node, loop, decl, k, lambda key: "stiff")
        hi_sol = solve_pose(node, loop, decl, k, lambda key: "soft")
        parts_mid = _contributions(mid, c, f, beam_term, springs) if mid is not None else {}
        parts_lo = _contributions(lo_sol, c, f, beam_term, springs) if lo_sol is not None else {}
        parts_hi = _contributions(hi_sol, c, f, beam_term, springs) if hi_sol is not None else {}
        d_soft = soft[0] if soft is not None else math.inf
        verdict = ("fails even at the stiff end" if stiff[0] > allowed else
                   "passes even at the soft end" if d_soft <= allowed else "straddles")
        verdicts.append(verdict)
        u = mid.u[c][loop.tip][:3] - mid.u[c][loop.work_nodes[k]][:3] if mid is not None else np.zeros(3)
        along = float(u @ _dir(node, decl, c))
        cross = float(np.linalg.norm(u - along * _dir(node, decl, c)))
        head = (f"{verdict}: along {label} at {pose}: {f / d_soft / 1000 if d_soft else 0:.2g}–"
                f"{f / stiff[0] / 1000:.2g} N/µm ({_um(stiff[0])}–{_um(d_soft) if d_soft < math.inf else 'a mechanism'}"
                f" at {f:.3g}N, centre {_um(centre[0]) if centre else '?'}) against {target / 1000:.2g} N/µm "
                f"({stated})")
        lines = [head]
        ranked = sorted(parts_mid.items(), key=lambda kv: -kv[1])
        total = sum(v for _, v in ranked) or 1.0
        for i, (key, v) in enumerate(ranked):
            term = loop.terms.get(key)
            words = term.model if term is not None else key
            band = f"{_um(parts_lo.get(key, 0.0))}–{_um(parts_hi.get(key, 0.0))}"
            kind = term.kind if term is not None else "derived"
            inputs.append(Input(f"along {label}: {key}", f"{band}, {v / total:.0%} ({kind}): {words}", "derived"))
            if i < TOP:
                short = term.short if term is not None and term.short else words
                lines.append(f"  {i + 1}. {short} ({kind})  {band}  {v / total:.0%}")
        if cross > 0.1 * abs(along) and along:
            lines.append(f"  cross: {_um(cross)} across it at the centre ({cross / abs(along):.0%})")
        margin = allowed - (stiff[0] if verdict == "straddles" else d_soft)
        holds = "the stiff end holds" if verdict == "straddles" else "passes"
        if verdict != "fails even at the stiff end":
            omitted = _breakeven(loop, node, decl, c, f, margin, holds)
            if omitted:
                lines.append("  omitted: " + "; ".join(omitted))
        play, play_words = _play(loop, node, decl, c)
        if play_words:
            lines.append(f"  play, apart: {'; '.join(play_words)}")
        if play > allowed:
            warns.append(("play-exceeds", f"along {label} play alone, {_um(play)}, is over the {_um(allowed)} "
                                          f"allowed: take it out (a preloaded nut, the firmware's backlash "
                                          f"compensation) or allow more"))
        if verdict == "straddles":
            decides = _deciding(node, decl, loop, k, c, f, allowed)
            crossing = [(s, t) for s, t, x in decides if x]
            shown = crossing[:3] if crossing else [(s, t) for s, t, _ in decides[:3]]
            text = "; ".join(f"{t.key} ({_um(s) if s < math.inf else 'a mechanism at its soft end'} across its band: "
                             f"{td.FIXES.get(t.cls, td.FIXES['member'])[0]}; test: "
                             f"{td.FIXES.get(t.cls, td.FIXES['member'])[1]})" for s, t in shown)
            lines.append(f"  decides: {text}" if crossing else f"  the combination decides: {text}")
            warns.append(("stiffness-straddles", f"along {label} the band straddles {_um(allowed)}"))
        elif verdict.startswith("fails"):
            top = ranked[0][0] if ranked else "the loop"
            fails.append(f"along {label} even the stiff end moves {_um(stiff[0])}, over {_um(allowed)}: the top term "
                         f"is {top}: {td.FIXES.get(loop.terms[top].cls if top in loop.terms else 'member')[0]}")
        rigid, pinned = band_of(readings, c, "rigid"), band_of(readings, c, "pinned")
        bounds = (f"outer bounds {_k(f / pinned[0]) if pinned else 'a mechanism'} (pinned) to "
                  f"{_k(f / rigid[0]) if rigid else 'a mechanism'} (rigid)")
        kinds: dict = {}
        for t in loop.terms.values():
            kinds[t.kind] = kinds.get(t.kind, 0) + 1
        kinds["omitted"] = len(loop.omitted)
        counted = ", ".join(f"{n} {kind}" for kind in sp.KINDS for n in [kinds.get(kind, 0)] if n)
        lines.append(f"  terms: {counted}; {bounds}")
        lines.append(f"  {td.ACCURACY}")
        lines.append(f"  reference: {td.CLASSES}")
        if mid is not None:
            loop.poses_slides = list(decl.slides)
            hz = _first_mode(node, decl, loop, mid, c, f, profile, k)
            if hz is not None:
                lines.append(f"  first mode along {label} ≤ {hz:.3g}Hz (Rayleigh, an upper bound)")
                if hz < td.FIRST_MODE_FLAG:
                    warns.append(("low-first-mode", f"along {label} even the upper bound of its first mode is "
                                                    f"{hz:.3g}Hz, under {td.FIRST_MODE_FLAG:g}Hz: stiffen the loop "
                                                    f"or lighten what moves"))
            _joints(mid, springs, c, label, warns, lines)
            _guides(mid, springs, node, c, label, warns)
        blocks.append("\n".join(lines))
        inputs.append(Input(f"along {label}", head, "derived"))
    message = "tip_ok " + "\n".join(blocks)
    said = [text for code, text in warns if code != "stiffness-straddles"]
    if said:
        message += "\n" + "\n".join(f"  {text}" for text in dict.fromkeys(said))
    if fails:
        return _result(node, decl, FAIL, "tip_ok " + "; ".join(fails) + "\n" + message[7:], inputs=inputs)
    order = ("stiffness-straddles", "decompresses", "slips", "preload-exceeded", "play-exceeds", "low-first-mode")
    codes = sorted(dict.fromkeys(code for code, _ in warns), key=order.index)
    if codes:
        return _result(node, decl, PASS, message, warns=codes[0], inputs=inputs)
    return _result(node, decl, PASS, message, inputs=inputs)


def _joints(sol, springs: list, c: int, label: str, warns: list, lines: list) -> None:
    """Each torqued face-to-face joint against its decompression moment (`decompresses`) and its slip capacity
    (`slips`); an untorqued one's closure break-even."""
    closures = []
    for s, force in zip(springs, sol.spring_forces[c]):
        reading = s.extra.get("reading")
        if not s.joint or reading is None:
            continue
        m_u, m_v = abs(float(force[4])), abs(float(force[5]))
        shear = float(np.hypot(force[1], force[2]))
        if reading.m_dec is not None:
            if m_u > reading.m_dec[0] or m_v > reading.m_dec[1]:
                warns.append(("decompresses", f"{s.term} ({label}): {max(m_u, m_v) / 1000:.3g}N·m over its "
                                              f"decompression moment {min(reading.m_dec) / 1000:.3g}N·m: a higher "
                                              f"torque, more screws, or a wider contact"))
            if shear > reading.slip:
                warns.append(("slips", f"{s.term} ({label}): {shear:.3g}N across it over μ·n·F_p {reading.slip:.3g}N "
                                       f"(μ {SLIP_MU.value:g}, a placeholder): a higher torque, more screws, or a pin"))
        else:
            need = reading.closure(m_u, m_v)
            if need > 1e-6:
                closures.append((need, s.term))
    if closures:
        closures.sort(reverse=True)
        lines.append(f"  stays closed: {'; '.join(f'{t} with ≥ {n:.3g}N a screw' for n, t in closures[:3])}"
                     f"{'; ...' if len(closures) > 3 else ''}: screw_fits(..., torque=)")


def _guides(sol, springs: list, node, c: int, label: str, warns: list) -> None:
    """`preload-exceeded`: a block whose load across its rail passes 2.8·P0 of its stated preload (THK)."""
    for s, force in zip(springs, sol.spring_forces[c]):
        if "carriage" not in s.extra:
            continue
        part = node.children[s.extra["carriage"]].part
        preload = getattr(part, "preload", "Z0")
        across = float(abs(force[1]) + abs(force[2]))
        if sp.preload_exceeded(part.spec, preload, across):
            warns.append(("preload-exceeded", f"{s.extra['carriage']} ({label}): {across:.3g}N across its rail, past "
                                              f"THK's 2.8 x its {preload} preload: its stiffness falls to the "
                                              f"clearance curve (4.5x softer)"))
````

Create `src/aicad/structure/tip_data.py`:

````python
"""R2 (spec §4 "What it reports"): the tip check's reference figures, each with its source: the accuracy evidence
printed beside every band (not multiplied into it), the reference stiffness classes, the first mode's flag, the
guides' play, and each kind of term's fix and test (what a straddle's deciding term suggests). Pure."""
from aicad.cards._core import Source

REPORT = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
ROSJORDET = Source("Røsjordet & Hovland, MIC 40(1) (2019) 11-25", "an untuned lumped model 11% off with its load "
                   "case matched, about 2x too soft when not", "public",
                   url="https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf")
LIAMN = Source("LiamN on the Carbide 3D forum", "a Shapeoko XXL X-beam: 0.027mm calculated, about 0.05mm measured at 50N",
               "typical", url="https://community.carbide3d.com/t/backlash-deflection-and-vibration/28669",
               note="one hobby check, against a 0.03mm noise floor")
LASPAS = Source("Laspas, KTH thesis 2023 (citing Ito)", "joints carry up to 65-70% of a machine tool's compliance",
                "public", url="https://www.diva-portal.org/smash/get/diva2:1813084/FULLTEXT01.pdf")
MAJDA = Source("Majda et al., euspen 2026", "2 N/µm for long-overhang machines, 30 N/µm for stiff machine tools",
               "public", url="https://www.euspen.eu/knowledge-base/ICE26207.pdf")
KIRSANOV = Source("Kirsanov et al. (spbstu)", "Rayleigh's quotient on the static shape: an upper bound on the first "
                  "mode", "public", url="https://engstroy.spbstu.ru/article/2022.111.14/")
HIWIN_PLAY = Source("Hiwin MGN/MGW catalogue H-MG22, Table 3.75", "MGN ZF 4-10µm clearance; Z0 0-3µm, reduced play to "
                    "very light preload; Z1 light preload", "maker",
                    url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")

ACCURACY = ("uncalibrated: lumped models like this have been 11% to 2x off measured (Røsjordet & Hovland); one hobby "
            "check came in 1.9x too stiff (LiamN); joints carry up to 65-70% of a machine tool's compliance (Laspas), "
            "so their bands carry most of it")
CLASSES = "2 N/µm long-overhang machines, 30 stiff machine tools (Majda et al.); hobby routers measured 0.03 to 2.5"
FIRST_MODE_FLAG = 30.0  # Hz: the research's flag (spec §4)
GUIDE_PLAY = {"Z0": 0.003, "unbranded": 0.010, "ZF": 0.010}  # mm: the class's largest clearance (HIWIN_PLAY)

# (fix, test) by what a term is
FIXES = {
    "cutter": ("a shorter stickout: a shorter catalogue cutter (ONSRUD_63_620 stands 32.8mm out of an ER11, x0.375 the "
               "term), or a larger diameter", "a dial at the tip"),
    "nose": ("a stiffer spindle", "a dial at the nut under a known side load"),
    "bounded": ("stiffen it: a gusset, a brace, or a face-to-face joint the model reads", "a dial across the joint"),
    "joint": ("state its torque, screw_fits(..., torque=): closed below decompression it is rigid",
              "a dial across the joint"),
    "plate": ("a thicker plate, or supports along its edges", "a dial on the plate under a known load"),
    "torsion": ("twin beams, or a closed section", "a dial at the tool under a known side load"),
    "guide": ("a stiffer preload class, a second rail, or blocks farther apart", "a dial at the carriage"),
    "drive": ("fixed–fixed supports, or a stiffer coupler", "a dial at the plate along the screw"),
    "bracket": ("a second bracket, a joining plate, or a brace", "a dial at the corner"),
    "member": ("a deeper section", "a dial on the part"),
}
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/mech/test_r2_tip_report.py tests/mech/test_fuzz_r2_tip_report.py tests/kernel/test_m2d_lints.py tests/mech/test_r2_tip_loop.py tests/test_codes.py tests/test_meta.py -q -p no:randomly`. Expected: all pass; each router `tip_ok` about 10.5s with its report.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/mech/test_fuzz_r2_tip_report.py`:

````python
"""R2 Task 7's property: the ranked terms' parts (2E/F, each term's strain energy over the load) add up to the tip's
motion along the load, whatever the springs and members (Clapeyron: the ranking is additive in ISO's sense)."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.tip import PoseSpring
from aicad.kernel.tip_report import _contributions
from aicad.structure.frame import Linear
from tests.structure.test_fuzz_r2_springs import _frame

pairs = st.lists(st.tuples(st.floats(1e5, 1e11), st.floats(1e2, 1e7)), min_size=1, max_size=4)


@given(pairs, st.floats(0, 6.283), st.floats(1.0, 50.0))
def test_the_terms_parts_add_up_to_the_tips_motion(ks, turn, f):
    frame, fixed, nodes = _frame(ks, turn)
    springs = [PoseSpring(s.i, s.j, s.frame, None, f"joint {k}") for k, s in enumerate(frame.springs)]
    beam_term = {b: f"beam {b}" for b in range(len(frame.beams))}
    sol = Linear(frame, fixed).solve([{nodes[-1]: np.array([0, 0, f, 0, 0, 0])}])
    parts = _contributions(sol, 0, f, beam_term, springs)
    assert abs(sum(parts.values()) / sol.u[0][nodes[-1]][2] - 1) < 1e-5
````

Run: `uv run pytest tests/mech/test_fuzz_r2_tip_report.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/specs/2026-09-26-aicad-design.md src/aicad/diagnostics.py src/aicad/kernel/tip.py src/aicad/kernel/tip_report.py src/aicad/structure/tip_data.py tests/kernel/test_m2d_lints.py tests/mech/test_fuzz_r2_tip_report.py tests/mech/test_r2_tip_report.py
git commit -m "R2 Task 7: tip_ok's report: the band and its centre against the stated target, the terms ranked, omissions with break-evens, play apart, deciding terms with fixes and tests, kinds, outer bounds, the accuracy line, the first mode; decompresses, slips, preload-exceeded, play-exceeds, low-first-mode

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 8: The router's `tip_ok`, the weak router and the design moves (model: most capable)

Spec §9 "examples/router", "A deliberately weak router"; §8 task 8; §11.3 "The router", "The weak router"; §11.2 "`holds` ... no longer passes 0mm along X".
- **The router** (`examples/router/parts/router.py`): two checks, `tip_ok wood` (30N, the force each axis is driven against, within 0.1mm) and `tip_ok aluminium` (15N, 0.025mm: the research's point). With the #201 (45.5mm out) X straddled (43 to 161µm) and Y (44 to 110µm), the cutter deciding both, Z passing (20 to 59µm); tip_ok named a shorter cutter, and **the default end mill is now the Onsrud 63-620** (32.8mm out, x0.375 the term): X 29 to 110µm still straddles, the feet's joints (bounded) and the base's and uprights' plate band deciding it; Y 30 to 59 and Z 20 to 59 pass. At the aluminium point every axis straddles and the nut's play (56µm) is over the 25µm. One `allow("stiffness-straddles", reason=...)` says why for both (a dial at the beam settles X; the firmware's backlash compensation takes out the nut's play). The docstring's "The tip (R2)" paragraph keeps the before and after. The plate's weight (34.8N) and the spindle cable's shortest span (76.9mm) move with the lighter, shorter cutter.
- **Extrusions in the loop** (`kernel.tip`): an `Extrusion` is a member (its catalogue section, Task 5's It band), a T-nut in its slot joins as a link, a rail on T-nuts is held by the extrusion (`_holder_of`), bracket corners read on the joint table (`js.bracket`, the bracket's own axis rows).
- **The weak router** (`examples/router/variants/weak_router.py`, outside `parts/` because it fails by design and `aicad test` builds `parts/`: Decision 6): one HFS5-4040 gantry beam on a single HBLFSN5 a side, X on one MGN12 on T-nuts, Z on one rail (`OneRail`, `WeakZ`, `WeakX`, `WeakUpright`, `WeakRouter`; `TwoZRails` the first move). It fails even at its stiff end along Y (about 880µm), its top term the beam's torsion (`x.bed: twin beams, or a closed section`), its brackets friction pivots, its first mode's upper bound under 30Hz. The design-move test: weak, then Z on two rails (still the beam: about 870µm), then the strong router (its closed U beam on two rails between plate uprights: about 30µm). The bracket doubling, joining plate and twin-beam variants are a carry-over (Decision 7).
- **`holds` along X** with the feet on the path reads 13.6µm, not 0mm (pinned in `tests/test_r2_weak_router.py` by a variant, not added to the example: Decision 8).

**Files:**
- Create: `examples/router/variants/weak_router.py`.
- Modify: `docs/guide/examples.md`, `docs/guide/router.md`, `examples/router/parts/router.py`, `src/aicad/kernel/tip.py`, `src/aicad/skills/building-mechanisms/SKILL.md`.
- Create (tests): `tests/test_r2_weak_router.py`, `tests/mech/test_fuzz_r2_rail_holders.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/test_router.py`: `ALLOWED = ("chain-separator", "stiffness-straddles")` in the clean-build, moved-pose and every-check tests; the plate's weight 34.9 → 34.8N and the spindle cable's shortest span 76.2 → 76.9mm (the shorter cutter); the tip's two tests.
  - `tests/test_w2_discovery.py`: the router's count 318 → 320 checks (its two tip_ok), with the skill and both guides.
- Run also: `tests/mech/test_r2_tip_loop.py`, `tests/mech/test_r2_tip_report.py`, `tests/test_skills.py`.

**Interfaces:**
- *Consumes:* Tasks 1 to 7; R1's `Extrusion`, T-nuts, brackets; W2's router.
- *Produces:* the router's two `tip_ok` checks (320 checks, three warnings allowed); `examples/router/variants/weak_router.py` (`WeakRouter`, `TwoZRails`); `kernel.tip` reading extrusions, T-nuts and bracket corners.

- [ ] **Step 1: Write the failing tests.**

Create `tests/test_r2_weak_router.py`:

````python
"""R2 Task 8 (spec §9, §11.3): the router's tip before the move (the #201: X and Y straddle on the cutter), `holds` no
longer vacuous along X (the gantry with its feet on the path: 13.6µm rigid, as the feasibility study read it), and the
deliberately weak router (`examples/router/variants/weak_router.py`: one 4040 on single brackets, one X rail, one Z
rail) failing even at its stiff end on the beam's torsion; the design moves each lower the band, the strong router's
axial paths the last."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

VARIANTS = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import C3D_201, EndMillSpec
from parts.router import Router


class Before(Router):
    """The router with the #201, 45.5mm out (before tip_ok's move)."""

    end_mill: EndMillSpec = C3D_201


class Gantry(Router):
    """holds on the gantry with its feet on the path, the cut at the tip along X."""

    def checks(self):
        yield holds(self.x.bed, self.left, self.x.mplate, self.brackets_l, self.brackets_r, self.base,
                    loads=Load(self.x.cutter.tip, (30 * N, 0 * N, 0 * N), kind="short"))
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("w") / "router", ignore=IGNORE))
    (root / "parts" / "variants.py").write_text(VARIANTS)
    return root


def _tip(result, name="tip_ok"):
    [c] = [c for c in result.checks if c.name.startswith(name)]
    return c


def _stiff(c, label: str) -> float:
    """A direction's stiff end (µm) from its head line."""
    head = c.message[c.message.index(f"along {label} at "):]
    return float(head.split(" N/µm (")[1].split("µm–")[0])


@pytest.fixture(scope="module")
def before(project):
    return _tip(build_file("parts/variants.py:Before", root=project, only=["tip_ok wood"]), "tip_ok wood")


@pytest.fixture(scope="module")
def after(project):
    return _tip(build_file("parts/router.py", root=project, only=["tip_ok wood"]), "tip_ok wood")


@pytest.fixture(scope="module")
def weak(project):
    return _tip(build_file("variants/weak_router.py", root=project, only=["tip_ok"]))


@pytest.fixture(scope="module")
def two_z(project):
    return _tip(build_file("variants/weak_router.py:TwoZRails", root=project, only=["tip_ok"]))


def test_before_the_move_x_and_y_straddle_on_the_cutter(before):
    """The hand budget's expectation (the feasibility study §4): the #201's band decides both."""
    assert before.warns == "stiffness-straddles", before.message
    assert before.message.startswith("tip_ok straddles: along x at ") and "straddles: along y at " in before.message
    assert "x.z.cutter: carbide rod 45.5mm out of its nut" in before.message
    y = before.message[before.message.index("along y at "):]
    assert "decides: x.z.cutter (" in y, y


def test_the_move_lowers_the_band(before, after):
    for label in ("x", "y"):
        assert _stiff(after, label) < _stiff(before, label)


def test_holds_is_no_longer_vacuous_along_x(project):
    """E1 read 0mm along X (6.3e-32mm): the gantry grounded at its spares where the cut entered. With its feet on the
    path, guides and drives as springs, it reads the frame (the feasibility study §1.1: 13.6µm rigid)."""
    c = _tip(build_file("parts/variants.py:Gantry", root=project, only=["holds"]), "holds")
    assert c.passed and c.warns != "holds-vacuous", c.message
    assert 0.010 < c.measured.value < 0.030, c.measured


def test_the_weak_router_fails_even_at_its_stiff_end_on_the_beams_torsion(weak):
    assert not weak.passed, weak.message
    assert "along y even the stiff end moves " in weak.message and "the top term is x.bed: twin beams, or a closed " \
        "section" in weak.message, weak.message
    assert _stiff(weak, "y") > 400  # the research's 400-600µm of beam torsion alone
    assert "x.bed: extrusion_hfs5_4040, It 0.10 to 0.15·I (typical)" in weak.message
    brackets = [i for i in weak.inputs if i.name.startswith("along y: the brackets ")]
    assert len(brackets) == 2 and all("(placeholder)" in i.value and "a friction pivot about its leg's screw" in i.value
                                      for i in brackets), [i.name for i in weak.inputs]
    assert "even the upper bound of its first mode is " in weak.message  # low-first-mode: under 30Hz


def test_each_design_move_lowers_the_band(weak, two_z, after):
    """Z on two rails first, then the strong router's axial paths (a closed U beam on two rails, plate uprights):
    the stiff end along Y falls each time, and the last no longer fails."""
    assert _stiff(weak, "y") > _stiff(two_z, "y") > _stiff(after, "y")
    assert after.passed
````

Modify `tests/test_router.py`:

````diff
@@ -32,13 +32,17 @@ def _input(check, name):
     return i
 
 
+ALLOWED = ("chain-separator", "stiffness-straddles")
+
+
 def test_it_builds_clean(router):
     """W1 Task 9: its one warning, chain-separator, is allowed (series 08's separators are unpublished). W1 Task 9b
-    (its review's minor 6): that one, no other suppressed warning."""
+    (its review's minor 6): that one, no other suppressed warning. R2 Task 8: and the tip's straddles, with their reason
+    (X's band straddles on the feet and the plates' band; the aluminium point's play is the nut's)."""
     assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")
-                              and not (d.code == "chain-separator" and d.suppressed_reason)], \
+                              and not (d.code in ALLOWED and d.suppressed_reason)], \
         [d.message for d in router.diagnostics if d.level != "info"]
-    assert all(c.passed and c.warns in (None, "chain-separator") for c in router.checks), \
+    assert all(c.passed and c.warns in (None, *ALLOWED) for c in router.checks), \
         [c.message for c in router.checks if not c.passed or c.warns]
 
 
@@ -78,7 +82,7 @@ def test_each_axis_is_driven_at_its_stated_cut_and_z_is_held(router):
             assert _input(c, "supply").value == pytest.approx(48)
     [hold] = [c for c in drives if c.path == "router.x.z" and c.name.endswith(": holding")]
     assert hold.warns is None and hold.message.startswith(
-        "held when unpowered: the counterbalance's 35N is within the guides' 2.4N friction of plate's 34.9N weight"), \
+        "held when unpowered: the counterbalance's 35N is within the guides' 2.4N friction of plate's 34.8N weight"), \
         hold.message
     for c in drives:
         if c.name.endswith(": thrust"):  # a stalled 1.2N·m motor stays under the BK10's 3.1kN and the coupler's 2N·m
@@ -185,7 +189,7 @@ def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
     [c] = _checks(moved, "covers")
     assert c.passed and "x.z.cutter.tip reaches all of" in c.message and "(300mm x 300mm)" in c.message, c.message
     assert "to spare 0mm on -x, 0mm on +x, 0mm on -y, 0mm on +y" in c.message, c.message
-    others = [c for c in moved.checks if (not c.passed or c.warns) and c.warns != "chain-separator"]  # W1: allowed
+    others = [c for c in moved.checks if (not c.passed or c.warns) and c.warns not in ALLOWED]  # W1, R2: allowed
     assert [(c.name, c.passed, c.warns) for c in others] == [("feet_ok", True, "foot-load")], \
         [c.message for c in others]
     # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut). W1
@@ -219,11 +223,11 @@ def test_its_cables_pass_cables_ok(router):
 
 def test_the_spindle_span_rises_and_falls_with_z(router):
     """Decision 29: up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm + 4.5: W2 spec §6), its
-    76.2mm of Z's travel the slack line's (W2 Task 7: an HT_MB4A under the shelf, 40mm off the spindle's axis)."""
+    76.9mm of Z's travel the slack line's (W2 Task 7: an HT_MB4A under the shelf, 40mm off the spindle's axis)."""
     turn = _cable(router, "sp_cable", "turn")
     assert "R49.5 (k_moving: its ends move apart)" in turn.message, turn.message
     slack = _cable(router, "sp_cable", "slack")
-    assert "its span 0 (x.z.spindle.lead to x.sp_clip.cable): 76.2mm at its shortest (-o z_pos=40mm)" \
+    assert "its span 0 (x.z.spindle.lead to x.sp_clip.cable): 76.9mm at its shortest (-o z_pos=40mm)" \
         in slack.message, slack.message
 
 
@@ -427,3 +431,33 @@ def test_x_and_y_motors_leads_reach_their_junctions(router):
         assert "2.8A" in current and "JST_XH rated 3A" in current, current
         assert "R30.25 (k_fixed)" in _cable(router, cable, "turn").message  # W2 spec §6: k·d + d/2
     assert _cable(router, "sp_cable", "current").message.startswith("10.4A (sp_cable's current=)")
+
+
+# --- R2 Task 8: the tip -----------------------------------------------------------------------------------------------
+
+
+def _tip(router, name):
+    [c] = [c for c in router.checks if c.name == name]
+    return c
+
+
+def test_the_tip_straddles_along_x_on_the_feet_and_passes_along_y_and_z(router):
+    """R2 spec §9: at 30N against 0.1mm, after the shorter cutter tip_ok named (the Onsrud 63-620, 32.8mm out), X
+    straddles with the feet deciding it; Y and Z pass; the spindle's nose left unstated, its break-even shown."""
+    c = _tip(router, "tip_ok wood")
+    assert c.passed and c.warns == "stiffness-straddles", c.message
+    assert c.message.startswith("tip_ok straddles: along x at "), c.message
+    assert "decides: the Base–FootBracket joints (" in c.message
+    assert "passes even at the soft end: along y at " in c.message and "passes even at the soft end: along z at " \
+        in c.message
+    assert "x.z.cutter: carbide rod 32.8mm out of its nut" in c.message
+    assert "x.z.spindle's nose (the stiff end holds only if it is over " in c.message
+
+
+def test_at_the_aluminium_point_every_axis_straddles_and_the_play_is_the_nuts(router):
+    c = _tip(router, "tip_ok aluminium")
+    assert c.passed and c.warns == "stiffness-straddles", c.message
+    assert "along x play alone, 56µm, is over the 25µm allowed" in c.message
+    allowed = {d.code: d.suppressed_reason for d in router.diagnostics if d.suppressed_reason}
+    assert "a dial at the beam" in allowed["stiffness-straddles"]
+    assert "firmware's backlash compensation" in allowed["stiffness-straddles"]
````

Modify `tests/test_w2_discovery.py`:

````diff
@@ -312,16 +312,16 @@ def test_the_skill_and_the_guides_point_to_it():
 
 
 def test_the_router_numbers_in_the_skill_and_the_guides_are_the_examples():
-    """The router's 49.5kg on its feet, its nine catalogue clips and its 318 checks, said in the building-mechanisms
+    """The router's 49.5kg on its feet, its nine catalogue clips and its 320 checks, said in the building-mechanisms
     skill, the examples guide and the router guide (fix T9 m9: a router change would stale them silently). The source
     of each is the router's own test and docstring."""
     tests = (REPO / "tests" / "test_router.py").read_text(encoding="utf-8")
     docstring = (REPO / "examples" / "router" / "parts" / "router.py").read_text(encoding="utf-8")
-    assert 'startswith("49.5kg on 5 feet")' in tests and "What it passes (318 checks;" in docstring
+    assert 'startswith("49.5kg on 5 feet")' in tests and "What it passes (320 checks;" in docstring
     assert "held by nine catalogue clips" in " ".join(docstring.split())
     pages = {"skill": _flat(_cli("skill", "building-mechanisms")),
              "examples": _flat((GUIDE / "examples.md").read_text(encoding="utf-8")),
              "router": _flat((GUIDE / "router.md").read_text(encoding="utf-8"))}
     for name, text in pages.items():
-        for words in ("49.5kg", "318 checks", "nine catalogue clips"):
+        for words in ("49.5kg", "320 checks", "nine catalogue clips"):
             assert words in text, (name, words)
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_r2_weak_router.py -q -p no:randomly`. Expected: The new router tests fail: no `tip_ok wood` check; `variants/weak_router.py` does not exist.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/guide/examples.md`:

````diff
@@ -13,6 +13,6 @@ Each is built clean in CI (`tests/test_m2c_examples.py`, `tests/test_m2d_example
 - [examples/stage/](../../examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter_axis/](../../examples/plotter_axis/): one X axis of a pen plotter, printed in PETG and ASA (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board, their screws rated as the board's support), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter/](../../examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
-- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared, cut to length and held by nine catalogue clips (W2: eight HT_MB4A tapped into the plates, one adhesive HT_MB3A, the chain cables sharing three as a bundle), and five rated feet under its 49.5kg. Its 318 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about a minute cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
+- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared, cut to length and held by nine catalogue clips (W2: eight HT_MB4A tapped into the plates, one adhesive HT_MB3A, the chain cables sharing three as a bundle), and five rated feet under its 49.5kg. Its 320 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about a minute cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
 
 Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](../images/m2d/skills/)
````

Modify `docs/guide/router.md`:

````diff
@@ -31,6 +31,6 @@ class Axis(Assembly):
         yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
 ```
 
-`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 318 checks passing in about a minute cold.
+`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 320 checks passing in about a minute cold.
 
 How the cables are declared, checked and cut is in [Cable runs](cables.md).
````

Modify `examples/router/parts/router.py`:

````diff
@@ -3,7 +3,8 @@ times. A moving table on Y under a fixed gantry, X on the gantry's beam, Z on X'
 Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`); every drive part is bought from
 `aicad.parts`: MGN12 rails and MGN12H carriages, SFU1204 ball screws on a BK10 (fixed, at the motor) and a BF10,
 Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
-its ERM11 collet and a Carbide 3D #201 (1/4in, three flutes), an MDF spoilboard, an igus series 08 drag chain on X,
+its ERM11 collet and an LMT Onsrud 63-620 (1/4in, one flute, 32.8mm out: R2's tip_ok named it, below), an MDF
+spoilboard, an igus series 08 drag chain on X,
 five Newport rated feet. W1: its seven cables, declared and cut to length: Z's motor and the spindle through X's chain,
 X's and Y's motors along the frame, all to the controller's board. W2: held by nine catalogue clips with their mounts
 cut (eight HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing three of them as a bundle,
@@ -27,19 +28,21 @@ so current says the ferrules are not checked. X's chain carries two cables side
 and series 08 publishes no separator: its 12mm bound holds any, so the chain-separator warning is allowed, saying so.
 
 The cut. cutting_force("hardwood", EndMill("C3D_201"), fz=0.04*mm, ap=2.5*mm, ae=6.35*mm) estimates 26N: a full-width
-slot 2.5mm deep in maple at 0.04mm a tooth (kc 273N/mm² by unit power, ±40%). The design point is 30N, the research's
+slot 2.5mm deep in maple at 0.04mm a tooth (kc 273N/mm² by unit power, ±40%); the Onsrud's one flute at the same feed
+rate takes three times the chip (fz 0.12mm), the same 26N. The design point is 30N, the research's
 25 to 30N for wood roughing with a 1/4in cutter (aicad help cutting). Every axis is driven against all of it,
 drives(..., force=30*N): along the slide, the conservative reading.
 
 Options. (1) Kinematics: a moving table (chosen: one central Y screw, no racking, the gantry never moves, Z's cables the
 only moving ones; its price the footprint) or a moving gantry (two Y screws or a cross-shaft, a lighter Y). (2) Guides:
-MGN12H (chosen) or MGN15 or HGR15 (stiffer: R2's stiffness check says whether the cut needs them). (3) Drive: a ball
+MGN12H (chosen) or MGN15 or HGR15 (stiffer: R2's tip_ok says the rails are a few percent of the tip's give, not
+the term that decides it). (3) Drive: a ball
 screw (chosen: η 0.91, a 4mm lead, 0.05mm of play the firmware takes out) or a belt (too soft to cut aluminium). (4)
 The axes as one class placed three times (chosen: one design, checked once in its own frame, its travel and parts
 exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a 35N gas strut, bought, not
 modelled) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
 and drives warns stall-thrust). (6) The spindle's cable across Z: a free span from the spindle's top to a clip on a
-mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 76.2mm of slack at its shortest) or a
+mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 76.9mm of slack at its shortest) or a
 chain of its own (no room near Z for an R48 chain's 115mm bend: W1 Decision 29). (7) Each motor turned on its shaft
 (its square of screws allows any quarter turn) so its lead leaves toward its junction: Z's half round (toward the
 riser behind the chain's moving bracket), X's a quarter (toward the front, down the right upright's front face), Y's
@@ -54,14 +57,14 @@ two M4, a pad for Z's junction) and the cable mast (6061, 362g: a post up the pl
 Z's motor with the spindle cable's clip under it, W2's: 40mm off the spindle's axis, as far as the shelf takes its
 footprint, for straight over it the span on to the chain can't turn its R49.5). Bought: 3 SFU1204 (cut 428, 410 and
 198mm) and their nuts, 3 BK10 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3 23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x
-450, 2 x 240) and 12 MGN12H, the DC52 spindle and a #201, an igus 08.30.048 chain (18 links, 360mm) and its two
+450, 2 x 240) and 12 MGN12H, the DC52 spindle and an Onsrud 63-620, an igus 08.30.048 chain (18 links, 360mm) and its two
 mounting brackets (bought, not modelled: on the riser's shelf and the beam), 5 Newport M-SA2-FT-70, a 35N gas strut,
 M3 to M6 screws, M3 heat-set inserts; W2: 8 HT_MB4A and 1 HT_MB3A cable tie mounts, 8 HT_T50R and 1 HT_T18R ties, 8 M3
 screws for the mounts, length to suit (each HT_MB4A's base + 3 to 6mm: tapped 6mm blind, and no maker gives the base
 at its hole; the cut list's to-buy block). The cables (export's cut list, each cut plus its A-620 band, never short):
-the spindle's CF10_4G15C cut 1630mm (+102), Z's CF10_4X05C 1280mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the
+the spindle's CF10_4G15C cut 1640mm (+102), Z's CF10_4X05C 1280mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the
 three motors' leads as they come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a
-coil to stow); to buy 1.73m of CF10_4G15C, 1.33m of CF10_4X05C and 1.57m of CF9_4X05, 6 JST_XH housings (a pair at
+coil to stow); to buy 1.74m of CF10_4G15C, 1.33m of CF10_4X05C and 1.57m of CF9_4X05, 6 JST_XH housings (a pair at
 each junction), 12 FERRULE_05 and 4 FERRULE_15.
 
 Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
@@ -90,14 +93,15 @@ the chain cables' foot clip, then to the board's back edge; X's lead leaves its
 upright's front face, its cable down that face onto four HT_MB4A along the base's right side and front edge (the base
 10mm wider at the front for them), in front of Y's bed, and back up to the board's front edge.
 
-The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, C3D_201 here): the cutter's stickout in
-the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`), so a #102
+The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, ONSRUD_63_620 here): the cutter's
+stickout in the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`: the
+Onsrud's 32.8mm brings it 12.7mm down the plate), so a #102
 (Router(end_mill=C3D_102): 20.1mm out, the cradle 25.4mm down the plate, 3.4mm past its end) ends 1mm into the
 spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x12 under a 7.5mm counterbore: 5.5mm
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (318 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
+What it passes (320 checks; three warnings, each allowed: chain-separator, and tip_ok's two stiffness-straddles). turns over the three axes, each pair along each
 slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
 motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
 beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
@@ -107,7 +111,7 @@ each axis, four results each: the torque (Y 155mN·m needed at 1500rpm against 1
 x1.0 (1.04), its 10.8kg moving mass carrying Z, the riser, the mast and the cables' ends; Z 93.1 against 894 at
 300rpm), the speed (critical speeds 9,556 to 56,157rpm and the DN limit 4,082rpm: x2.7),
 the thrust (a stalled 1.2N·m motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8; under the coupler's 2N·m, x1.7) and
-the holding (Z's 34.9N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
+the holding (Z's 34.8N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
 screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
 clamp screws, the board) and the router's own (the riser's and the mast's M4 among them). The NEMA 23 card on each
 motor plate. feet_ok: 9.3 to 10.3kg on each of five feet, within their 8 to 12kg, three under the gantry at the back
@@ -115,7 +119,7 @@ where the centre of mass is (64mm behind the middle): six would carry 6 to 10kg
 the three axes, fourteen rules on each of the seven cables, six on the chain and six on each of the nine clips (W2):
 every stop on its part (each clip on its face by construction, the cable at its axis; each junction 2.75 to 5.15mm off
 its face; each terminal 2mm off the board, jointed to its tray) and every still span clear of the still frame; the
-spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.2mm of slack at its shortest (-o z_pos=40mm), its longest at
+spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.9mm of slack at its shortest (-o z_pos=40mm), its longest at
 -o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared spans R53: 5·9 + 16/2), nothing
 moving its ends apart, the slack on the terminal and moving spans alone; every still span within the IET's 250mm
 horizontal or 400mm vertical (d ≤ 9mm), each first clip at least 25mm from its terminal (NASA); each clip fits its
@@ -148,14 +152,28 @@ clips, HT_MB4A screwed into tapped M3 and one adhesive HT_MB3A, the chain cables
 at the base's foot clip; cables_ok(self, by=[x, y, z])
 passing; the cut list and harness exported).
 
-Not checked (R2): the tip's deflection under the cut (the cutter, the carriages, the screw and the frame in series);
-reach with a part removed (the carriage screws go in before the plates carry anything); the feet's M6 studs (a stud
-has no hole for screw_fits).
+The tip (R2). tip_ok holds the cutter's tip against the spoilboard over the 9 poses (X and Y at their ends and middle,
+Z at its lowest), at the 30N each axis is driven against and a wood tolerance of 0.1mm (0.3 N/µm), then at the
+research's aluminium point (0.025mm at 15N: 0.6 N/µm). With the #201 (Router(end_mill=C3D_201)), 45.5mm out of the
+nut, X straddled (0.19 to 0.69 N/µm: 43 to 161µm) and Y too (44 to 110µm), the cutter half of either and the one term
+that decided them (a stepped rod at its stiff end, the whole stickout at 0.7·D at its soft: 22 to 82µm; the #201
+cannot sit deeper on sourced data, a full 18mm collet already); Z passed (20 to 59µm). tip_ok named a shorter cutter,
+and the Onsrud 63-620 stands 32.8mm out (x0.375 the term: 8 to 31µm): X now 29 to 110µm, still a straddle, its soft
+end the base's and the uprights' plate band (x0.284 to x3 on their bending) and the feet deciding it (their 2 M5 rows,
+bounded rigid to pinned: a gusset or a face-to-face foot would settle it; a dial at the beam tests it); Y 30 to 59µm and
+Z 20 to 59µm pass. At the aluminium point every axis straddles (X 15 to 55µm against 25: the feet, the base and the
+cutter together decide it) and play alone, the nut's 50µm, is over the 25µm: the firmware's backlash compensation
+takes it out. Both straddles are allowed, saying why (the play is in the aluminium check's message); the spindle's
+nose is left unstated, so its break-even shows (X's stiff end holds while it is over 0.42 N/µm).
+
+Not checked (R2): reach with a part removed (the carriage screws go in before the plates carry anything); the feet's
+M6 studs (a stud has no hole for screw_fits).
 """
 from aicad import *
 from aicad import hole
 from aicad.kits import mech
-from aicad.parts import C3D_201, JST_XH, Board, Cable, Clip, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok
+from aicad.parts import (C3D_201, JST_XH, ONSRUD_63_620, Board, Cable, Clip, DragChain, EndMill, EndMillSpec, Foot,
+                         Spindle, cables_ok)
 
 from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN, CHAIN_SPEC, COLLET, CONTROLLER, RISER_TAPS_Y, SPOIL_T,
                               CableMast, ChainRiser, ClampCap, ControllerTray, FootBracket, Spoilboard, Table, Upright,
@@ -230,9 +248,10 @@ class YStage(Stage):
 
 class ZStage(Stage):
     """Z, on X's plate: 80mm of travel. Its plate's cradle and two caps clamp the spindle's band (its lower edge on the
-    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet, 45.5mm out of the nut. Its
-    3.56kg (34.9N along the slide) is held up by a 35N gas strut (bought, not modelled), within the guides' 2.4N of
-    friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N let it fall)."""
+    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet (the Onsrud 32.8mm out of the
+    nut, the #201 45.5mm). Its 3.55kg (34.8N along the slide) is held up by a 35N gas strut (bought, not modelled),
+    within the guides' 2.4N of friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N
+    let it fall)."""
 
     stroke: Length = 80 * mm
     cs: Length = 85 * mm
@@ -412,12 +431,13 @@ class Base(Part):
 
 
 class Router(Assembly):
-    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes; `end_mill` is the cutter (Z's cradle follows it)."""
+    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes; `end_mill` is the cutter (Z's cradle follows it): R2,
+    the Onsrud 63-620, 32.8mm out, the move tip_ok names (the #201's 45.5mm, `Router(end_mill=C3D_201)`, before it)."""
 
     z_pos: Length = 0 * mm
     x_pos: Length = 0 * mm
     y_pos: Length = 0 * mm
-    end_mill: EndMillSpec = C3D_201
+    end_mill: EndMillSpec = ONSRUD_63_620
 
     def build(self):
         self.base = Base()
@@ -479,6 +499,12 @@ class Router(Assembly):
         # -150 the lead can't turn its R30.25 into the clip, and -185 builds clean
         self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")
         self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.tray.y_motor), via=[self.y_back, self.foot])
+        # R2: X's band still straddles 0.1mm after the shorter cutter: the feet's rows and the base's and the uprights'
+        # plate band (x0.284 to x3 on their bending) decide it, and only a test settles it; the aluminium point's play
+        # (said in its message, beside its straddle) is the nut's, which the firmware's backlash compensation takes out
+        self.allow("stiffness-straddles", reason="X's soft end is the feet's rows and the base's and the uprights' "
+                   "plate band (x0.284 to x3): a dial at the beam under a known side load settles it; the aluminium "
+                   "point's play is the nut's 50µm, which the firmware's backlash compensation takes out")
         self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's 12mm bound "
                    "holds any of them")
 
@@ -491,6 +517,12 @@ class Router(Assembly):
                 xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
         yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
         yield feet_ok(self)
+        # R2: the tip's stiffness against the spoilboard over the 9 poses, at the cut each axis is driven against and
+        # a wood tolerance, then at the research's aluminium point (0.025mm at 15N): the docstring's "The tip"
+        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, within=0.1 * mm, by=[x, y, z],
+                          name="tip_ok wood")
+        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=15 * N, within=0.025 * mm, by=[x, y, z],
+                          name="tip_ok aluminium")
         yield from cables_ok(self, by=[x, y, z])
         yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
         yield reach(self.left.bed_screws)
````

Create `examples/router/variants/weak_router.py`:

````python
"""R2 (spec §9): a deliberately weak router, `Router`'s machine with the stiffness taken out where hobby routers lose
it, for `tip_ok` to fail and for its design moves to be tried one at a time. The gantry's beam is one Misumi HFS5-4040
on a single HBLFSN5 bracket at each upright (a single bracket in its torsion: a friction pivot); X runs on one MGN12
rail on the beam's front face (an HNTT5-3 under each rail hole: a 4040's face takes one MGN12H, 27mm wide, not two on
its 20mm-apart slots); Z runs on one MGN12 rail. It has no cables, clips or chain mounts (the strong router's), and
no checks but its tip's: `tip_ok` at the router's 30N against 0.1mm fails even at its stiff end, the beam's torsion
first (It a typical 0.1 to 0.15·I: Misumi publishes none), X's single rail's roll beside it. The design moves replace
rotations with axial paths: `TwoZRails` (Z back on two rails) lowers the band a little; the strong router's closed U
beam on two rails between plate uprights screwed face to face (`parts/router.py`) is the move that counts. First built
in the feasibility study (its 192 lines, 90 of them copies of `Stage` and `Router`, here the `OneRail` mixin and
`WeakRouter.build`).

The beam sits over the screw, so X's drive keeps lib/stage.py's geometry (the screw 17mm behind the rails' plane, the
BK10 and BF10 39mm behind it, the nut's boss under the plate): the beam's section is centred 56mm over the screw (its
front face's lower slot at y 46, X's old rail_y), and each support stands on a machined block bolted to the beam's back
slots (four M5 into HNTT5-5): a BK10's 46mm hole pitch fits no pair of 20-series slots. The blocks are short, so they
add nothing to the beam's torsion. The beam's top is 6mm over the old bed's, so the left upright is 6mm taller and
X's chain lies on the beam's top.

    aicad build variants/weak_router.py --only tip_ok

It lives outside parts/: `aicad test` builds parts/, and this one fails by design.
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import (MGN12, BallNut, BallScrew, Board, Bracket, Carriage, Coupler, DragChain, EndSupport, Extrusion,
                         Foot, Nema, Rail, TNut, screw_data)

from lib.router_parts import BRACKET_Y, CHAIN_SPEC, CONTROLLER, ControllerTray, FootBracket
from lib.stage import COUPLER_TURN, DEPTH, TOP, TRENCH_DEPTH, MotorPlate
from parts.router import FEET, SPOIL_TOP, TRAY_AT, UP_L, UP_R, X_Y, X_Z, Y_Z, Base, Router, XStage, YStage, ZStage

BK, BF = screw_data.BK10, screw_data.BF10
BEAM_Y = 56 * mm            # the 4040's axis over X's screw (X frame): its front face's slots at y 46 and 66
LEG = 10 * mm               # an HBLFSN5's hole from its corner's outside face
BR_SLOT_Z = -10 * mm        # the brackets on the beam's bottom face's front slot (slot_nx1), X frame z


class OneRail:
    """A Stage on one rail at +rail_y, two carriages (lib/stage.py's build and checks, the rail and carriages
    halved): the plate's cscrews2 and cscrews3 are the ones over them."""

    def build(self):
        lay = self.layout()
        self.bed = self.make_bed(lay)
        self.mplate = self.make_motor_plate(lay)
        self.rails = Rail("MGN12", self.rail_len).at_each([Pose(-self.rail_len / 2, self.rail_y, 0 * mm)])
        self.carriages = Carriage("MGN12H").at_each(
            [Pose(self.pos + sx * self.cs / 2, self.rail_y, 0 * mm) for sx in (-1, 1)])
        self.plate = self.make_plate().at(self.pos, 0 * mm, 0 * mm)
        self.bk = EndSupport("BK10").at(lay["x_bk"], 0 * mm, -TRENCH_DEPTH, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204")
        joint(self.plate.flange_seat, self.nut.flange)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b, turn=COUPLER_TURN)
        self.motor = Nema(23, model=self.model)
        joint(self.coupler.seat_a, self.motor.shaft_tip)
        self.extras(lay)
        self.slide = mech.Slide(self.plate, along="+x", range=(-self.stroke / 2, self.stroke / 2), at=self.pos,
                                carried=[self.carriages, self.nut, *self.extra_carried()],
                                rides=[self.rails, self.screw], chains=self.chains())
        self.pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        self.port("travel", self.slide)
        for name in ("bed", "plate", "motor", "mplate", "rails", "carriages", "screw", "nut", "bk", "bf", "coupler"):
            self.port(name, getattr(self, name))
        self.extra_ports()

    def rail_checks(self):
        """The rail's screws into its bed (a Stage's taps_a; WeakX's T-nuts)."""
        yield screw_fits(M3, 10 * mm, through=self.rails[0].holes, into=self.bed.taps_a)

    def bed_checks(self):
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        yield reach(self.mplate.bed_screws)

    def checks(self):
        yield mech.drives(self.motor, self.slide, via=self.pair, accel=self.accel, speed=self.speed, supply=48,
                          force=self.cut, counter=self.counter)
        yield mech.turns(self, self.slide)
        yield from self.rail_checks()
        for i in (2, 3):
            yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i - 2].taps)
        yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)
        yield from self.bed_checks()
        yield screw_fits(M4, 12 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)
        ends = any_of([self.slide.to(p) for p in (-self.stroke / 2, 0 * mm, self.stroke / 2)])
        yield reach(self.rails[0].holes, at=ends)
        yield reach(self.nut.holes, tool=ball_key(), at=ends)
        yield reach(self.bk.holes, at=ends)
        yield reach(self.bf.holes, at=ends)
        yield reach(self.motor.screw_holes)
        yield reach([self.coupler.set_a, self.coupler.set_b], at=ends)
        yield from self.extra_checks()


class WeakZ(OneRail, ZStage):
    """Z on one MGN12 (its +y rib's), two MGN12H: its plate's roll about the rail is the blocks' alone. Two blocks
    lighter, its strut is 33.4N (the drives check's holding window)."""

    counter = 33.4 * N


class TwoRailZ(ZStage):
    """The first move: Z back on its two rails (the strong router's Z)."""


class SupportBlock(Part):
    """A screw support's block (6061, 40 along the screw, 12 behind the beam): its front face against the beam's back
    face (X frame z -40), a 1mm pad under the support (its base at z -39, as lib/stage.py's trench floor), the
    support's M6 taps in the pad, four M5 counterbored from the back into T-nuts in the beam's back slots (y 46, 66).
    `at_x` the support's centre, `holes` 4 (a BK10: 46 x 13) or 2 (a BF10: 46 across)."""

    process = "cnc"
    material = "aluminium_6061"
    at_x: Length = 0 * mm
    four: Length = 1 * mm       # > 0: a BK10's four holes, else a BF10's two

    def build(self):
        x = self.at_x
        self.slab = Box(40 * mm, 108 * mm, 12 * mm).at(x, 22 * mm, -52 * mm)       # y -32 to 76, z -52 to -40
        self.pad = Box(40 * mm, 64 * mm, 1 * mm).at(x, 0 * mm, -40 * mm)           # y -32 to 32, z -40 to -39
        self.base = Datum.frame(at=(x, 0 * mm, -39 * mm), normal="+z")
        along = [-BK.pitch_along / 2, BK.pitch_along / 2] if self.four > 0 * mm else [0 * mm]
        self.taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=x + a, y=sy * BK.pitch / 2) for a in along
                                                         for sy in (-1, 1)]).through(self.base)
        self.back = Datum.frame(at=(x, 0 * mm, -52 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=x + dx, y=y) for dx in (-10 * mm, 10 * mm) for y in (BEAM_Y - 10 * mm,
                                                                                         BEAM_Y + 10 * mm)]
                            ).through(self.back)


class WeakMotorPlate(MotorPlate):
    """X's motor plate (the right upright), 6mm taller for the beam, an M5 tap on its inner face for the beam's
    bracket's leg b (X frame y 26, z -10)."""

    def build(self):
        super().build()
        self.inner = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="-x")
        self.beam_tap = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=BEAM_Y - 20 * mm - LEG, z=BR_SLOT_Z)]
                              ).through(self.inner)


class WeakX(OneRail, XStage):
    """X on one HFS5-4040 (its axis at y 56, z -20 in X's frame, from the left upright to the motor plate), one MGN12
    on its front face's lower slot (rail_y 46), the BK10 and BF10 on blocks behind it, a single HBLFSN5 under each end
    of the beam (leg a on its bottom face's front slot, leg b on the upright's inner face). `z_rails` Z's rails."""

    z_rails = 1

    def make_bed(self, lay):
        x0 = -self.rail_len / 2 - self.left_ext
        return Extrusion("HFS5-4040", length=lay["x1"] - x0).at(x0, BEAM_Y, -20 * mm, axis="+x")

    def make_motor_plate(self, lay):
        return WeakMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=BEAM_Y + 20 * mm, z_lo=-126 * mm,
                              z_hi=34 * mm, tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0],
                              tap_zb=X_Y - BRACKET_Y[1], slot_x=lay["x_set"])

    def extras(self, lay):
        x0 = -self.rail_len / 2 - self.left_ext
        mid = (x0 + lay["x1"]) / 2                       # the slot ports' origin along the beam
        xs = [-self.rail_len / 2 + h for h in MGN12.holes(self.rail_len)]
        self.rail_nuts = TNut("HNTT5-3").on(self.bed.slot_y0).at_each([Pose(0 * mm, x - mid, 0 * mm) for x in xs])
        self.bk_block = SupportBlock(at_x=lay["x_bk"], four=1 * mm)
        self.bf_block = SupportBlock(at_x=lay["x_bf"], four=0 * mm)
        self.block_nuts = TNut("HNTT5-5").on(self.bed.slot_ny0).at_each(
            [Pose(0 * mm, x + dx - mid, 0 * mm) for x in (lay["x_bk"], lay["x_bf"]) for dx in (-10 * mm, 10 * mm)])
        self.block_nuts_b = TNut("HNTT5-5").on(self.bed.slot_ny1).at_each(
            [Pose(0 * mm, x + dx - mid, 0 * mm) for x in (lay["x_bk"], lay["x_bf"]) for dx in (-10 * mm, 10 * mm)])
        self.br_l = Bracket("HBLFSN5")
        joint(self.bed.slot_nx1, self.br_l.face_a, offset=(0 * mm, x0 + LEG - mid, 0 * mm), turn=90 * deg)
        self.br_r = Bracket("HBLFSN5")
        joint(self.bed.slot_nx1, self.br_r.face_a, offset=(0 * mm, lay["x1"] - LEG - mid, 0 * mm), turn=-90 * deg)
        self.br_nut_l = TNut("HNTT5-5").on(self.bed.slot_nx1, offset=(0 * mm, x0 + LEG - mid))
        self.br_nut_r = TNut("HNTT5-5").on(self.bed.slot_nx1, offset=(0 * mm, lay["x1"] - LEG - mid))
        z = TwoRailZ if self.z_rails == 2 else WeakZ
        self.z = z(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = DragChain(CHAIN_SPEC, stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, BEAM_Y + 20 * mm, -20 * mm, axis="+y")

    def extra_carried(self):
        return [self.z]

    def extra_ports(self):
        for name in ("z", "chain", "br_l"):
            self.port(name, getattr(self, name))
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)

    def extra_checks(self):
        yield screw_fits(M5, 12 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)

    def rail_checks(self):
        yield screw_fits(M3, 8 * mm, through=self.rails[0].holes, into=self.rail_nuts)

    def bed_checks(self):
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bk_block.taps)
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bf_block.taps)
        nuts = list(self.block_nuts) + list(self.block_nuts_b)
        yield screw_fits(M5, 12 * mm, through=self.bk_block.screws,
                         into=[nuts[0].thread, nuts[1].thread, nuts[4].thread, nuts[5].thread])
        yield screw_fits(M5, 12 * mm, through=self.bf_block.screws,
                         into=[nuts[2].thread, nuts[3].thread, nuts[6].thread, nuts[7].thread])
        for br, nut in ((self.br_l, self.br_nut_l), (self.br_r, self.br_nut_r)):
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=nut.thread)
            yield reach(br.holes_a, tool=ball_key())   # the right one's straight key meets the coupler
        yield screw_fits(M5, 10 * mm, through=self.br_r.holes_b, into=self.mplate.beam_tap)
        yield reach(self.br_r.holes_b, tool=ball_key())   # a straight key meets the BK10
        yield reach(self.bk_block.screws)
        yield reach(self.bf_block.screws)


class WeakXTwoZ(WeakX):
    """WeakX carrying a Z on two rails (the first design move)."""

    z_rails = 2


class WeakUpright(Part):
    """The left upright, as parts/router.py's but 6mm taller (the beam's top) and with no screws into the beam's end:
    an M5 tap on its inner face for the beam's bracket's leg b, four M5 taps on its outside for the foot brackets."""

    process = "cnc"
    material = "aluminium_6061"
    x: Length = -250 * mm
    height: Length = 348.5 * mm

    def build(self):
        self.body = Box(15 * mm, 160 * mm, self.height).at(self.x + 7.5 * mm, 180 * mm, 0 * mm)
        self.face = Datum.frame(at=(self.x, 0 * mm, 0 * mm), normal="-x")
        self.inner = Datum.frame(at=(self.x + 15 * mm, 0 * mm, 0 * mm), normal="+x")
        # the bracket's leg b hole: X frame (y 26, z -10) is the machine's (y X_Y + 10, z X_Z + 26)
        self.beam_tap = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=X_Y - BR_SLOT_Z, z=X_Z + BEAM_Y - 20 * mm - LEG)]
                              ).through(self.inner)
        for tag, y in zip("ab", BRACKET_Y):
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))


class WeakRouter(Router):
    """parts/router.py's machine with WeakX (one 4040 on single brackets, one X rail) and WeakZ (one Z rail); its
    one check is the tip's, at the router's 30N against 0.1mm."""

    z_rails = 1

    def build(self):
        self.base = Base()
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -12 * mm) for x, y in FEET])
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        x = WeakXTwoZ if self.z_rails == 2 else WeakX
        self.x = x(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = WeakUpright(x=UP_L, height=X_Z + BEAM_Y + 20 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])


class TwoZRails(WeakRouter):
    """The first move: Z on two rails."""

    z_rails = 2


__main_part__ = WeakRouter
````

Modify `src/aicad/kernel/tip.py`:

````diff
@@ -74,6 +74,10 @@ def _kind(part) -> str:
         return "tool"
     if isinstance(part, (BallNut, BallScrew, EndSupport, Coupler, Nema)):
         return "drive"
+    from aicad.parts import Extrusion
+
+    if isinstance(part, Extrusion):  # its catalogue section, a member however it is bought
+        return "member"
     if isinstance(part, Spindle) or part.kind == "tool" or getattr(part, "process", None) == "none":
         return "block"
     return "member"
@@ -136,14 +140,25 @@ def _drives(node, g, kinds: dict) -> list[Drive]:
 
 
 def _holder_of(g, unit: str, kinds: dict) -> str | None:
-    """The part a carriage or a rail is screwed to (its plate, its bed)."""
+    """The part a carriage or a rail is screwed to (its plate, its bed); a rail on T-nuts, the extrusion they sit in
+    (spec §2: a rail on T-nuts, rigid within the band)."""
+    from aicad.parts import TNut
+
     near = [nb for nb in g.neighbours(unit) if kinds.get(nb) in ("member", "block") and g.link(unit, nb).screws]
-    return near[0] if len(near) == 1 else None
+    if len(near) == 1:
+        return near[0]
+    if near and all(isinstance(g.kids[nb].part, TNut) for nb in near):
+        held = {m for nb in near for m in g.neighbours(nb) if m != unit and kinds.get(m) == "member"
+                and g.link(nb, m).jointed is not None}
+        return next(iter(held)) if len(held) == 1 else None
+    return None
 
 
 def loop_graph(node, g) -> tuple[dict, dict, list, list]:
     """`(adjacency, kinds, drives, guides)`: the loop's graph over the parts that may be on it, each edge a link
     (spec §4 "What is a link"), a drive between its holders, a guide between a rail's holder and its carriage's."""
+    from aicad.kernel.connections import SLOT_HOLD
+
     kinds = {n: _kind(k.part) for n, k in g.kids.items()}
     drives = _drives(node, g, kinds)
     in_train = {u for d in drives for u in d.units}
@@ -162,8 +177,8 @@ def loop_graph(node, g) -> tuple[dict, dict, list, list]:
                     car, rail = (a, b) if kinds[a] == "carriage" else (b, a)
                     guides.append((car, rail))
                 continue
-            if link.screws or link.touch is not None or link.slides or (
-                    link.jointed is not None and _touching(node, a, b)):
+            if link.screws or link.touch is not None or link.slides or (link.jointed is not None and (
+                    link.jointed.how == SLOT_HOLD[0] or _touching(node, a, b))):  # a T-nut in its slot is held
                 adj[a].add(b)
                 adj[b].add(a)
     for d in drives:
@@ -572,6 +587,19 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
                for s in j.screws]
         torque = torques.get(id(j.screws[0].through), decl.torque.value if decl.torque is not None else None)
         reading = None
+        corner = _bracket_corner(node, j, groups)
+        if corner is not None:  # a T-slot bracket's leg screwed to the other part: the joint table's row (spec §2)
+            bracket, count = corner
+            band = js.bracket(bracket.spec.leg.value, count, in_torsion=True)
+            model = f"{', '.join(_bracket_names(node, j, groups))}: {band.model}"
+            rows = tuple(map(tuple, _axes_of(node, j.a if j.a in _brackets(node, (j.a, j.b)) else j.b)))
+            key = f"the brackets {'–'.join(sorted((j.a, j.b)))}"
+            terms[key] = Term(key, band.kind, model, cls="bracket", uncertain=True,
+                              short=f"{key}: {count} {bracket.spec.name} ({js.series_of(bracket.spec.leg.value)}-series"
+                                    f" row, a placeholder; a single one a friction pivot in torsion)")
+            joint_springs.append(PoseSpring(ia, ib, rows, band, key, joint=True, extra={"joint": j, "reading": None,
+                                                                                        "bracket": True}))
+            continue
         if j.pattern == "spread" and j.edge is not None:
             reading = js.face_to_face(pts, j.edge, j.screws[0].screw.d.value, torque)
             band, model = reading.band, reading.model
@@ -599,7 +627,7 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
             if b <= a or a not in {**members, **bodies} or b not in {**members, **bodies}:
                 continue
             link = g.link(a, b)
-            if link.jointed is not None and not (link.screws or link.touch or link.slides) and b in adj[a]:
+            if link.jointed is not None and not (link.screws or link.touch or link.slides) and b in adj.get(a, ()):
                 ia, ib = at(a, link.jointed.point), at(b, link.jointed.point)
                 frame.ties.append(Tie(ia, ib, tag=("jointed", (a, b))))
                 rigid.append(f"{a}–{b} (a joint(): rigid, named)")
@@ -706,6 +734,32 @@ def build_loop(node, decl, profile, declared=()) -> Loop:
     return loop_
 
 
+def _brackets(node, units) -> list:
+    from aicad.parts import Bracket
+
+    return [u for u in units if isinstance(node.children[u].part, Bracket)]
+
+
+def _bracket_corner(node, j, groups) -> tuple | None:
+    """`(bracket part, count)` when screw group `j` is a T-slot bracket's leg screwed to a part that is not a T-nut
+    (the corner's other member): `count` the brackets joining the same two members there; else None."""
+    from aicad.parts import TNut
+
+    mine = _brackets(node, (j.a, j.b))
+    if not mine:
+        return None
+    other = j.b if mine[0] == j.a else j.a
+    if isinstance(node.children[other].part, TNut):
+        return None
+    same = [g for g in groups if other in (g.a, g.b) and _brackets(node, (g.a, g.b))
+            and not isinstance(node.children[g.b if g.a in _brackets(node, (g.a, g.b)) else g.a].part, TNut)]
+    return node.children[mine[0]].part, len(same)
+
+
+def _bracket_names(node, j, groups) -> list:
+    return [j.a if j.a in _brackets(node, (j.a, j.b)) else j.b]
+
+
 def _axes_of(node, u):
     from aicad.kernel.members import own_axes
````

Modify `src/aicad/skills/building-mechanisms/SKILL.md`:

````diff
@@ -109,4 +109,4 @@ More in `resources/sounds-like.md`.
   proposals.
 - `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
   x 80mm of travel on a moving table, Z counterbalanced, 49.5kg on five rated feet, seven cables cut to length
-  and held by nine catalogue clips, 318 checks.
+  and held by nine catalogue clips, 320 checks.
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/test_r2_weak_router.py tests/mech/test_fuzz_r2_rail_holders.py tests/test_router.py tests/test_w2_discovery.py tests/mech/test_r2_tip_loop.py tests/mech/test_r2_tip_report.py tests/test_skills.py -q -p no:randomly`. Run `tests/test_router.py` alone (about 2 minutes) and `tests/test_r2_weak_router.py` alone (about 70s), then the rest. Expected: all pass; `cd examples/router && rm -rf .aicad && aicad build parts/router.py --no-skills --brief`: ok, 320 checks, the three warnings allowed.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/mech/test_fuzz_r2_rail_holders.py`:

````python
"""R2 Task 8's property: a rail screwed to T-nuts is held by the extrusion the T-nuts sit in (one, however many nuts);
T-nuts in two different members, or a rail screwed to nothing, is held by no one part (the loop then says so)."""
from types import SimpleNamespace

from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.tip import _holder_of
from aicad.parts import TNut


def _graph(nuts: int, members: int):
    kids = {"rail": SimpleNamespace(part=object())}
    links, neighbours = {}, {"rail": []}
    for m in range(members):
        kids[f"beam{m}"] = SimpleNamespace(part=object())
        neighbours[f"beam{m}"] = []
    for n in range(nuts):
        name = f"nut{n}"
        kids[name] = SimpleNamespace(part=TNut("HNTT5-3"))
        beam = f"beam{n % members}" if members else None
        neighbours["rail"].append(name)
        neighbours[name] = ["rail"] + ([beam] if beam else [])
        links[frozenset(("rail", name))] = SimpleNamespace(screws=[1], jointed=None)
        if beam:
            neighbours[beam].append(name)
            links[frozenset((name, beam))] = SimpleNamespace(screws=[], jointed=SimpleNamespace(how="a T-nut in its slot"))
    kinds = {k: ("member" if k.startswith("beam") else "block") for k in kids}
    g = SimpleNamespace(kids=kids, neighbours=lambda u: neighbours.get(u, []),
                        link=lambda a, b: links.get(frozenset((a, b)), SimpleNamespace(screws=[], jointed=None)))
    return g, kinds


@given(st.integers(1, 20), st.integers(0, 3))
def test_a_rail_on_t_nuts_is_held_by_the_one_extrusion_they_sit_in(nuts, members):
    g, kinds = _graph(nuts, members)
    got = _holder_of(g, "rail", kinds)
    distinct = len({n % members for n in range(nuts)}) if members else 0
    if nuts == 1:
        assert got == "nut0"  # one screwed part: that part (a block)
    elif distinct == 1:
        assert got == "beam0"
    else:
        assert got is None
````

Run: `uv run pytest tests/mech/test_fuzz_r2_rail_holders.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/guide/examples.md docs/guide/router.md examples/router/parts/router.py examples/router/variants/weak_router.py src/aicad/kernel/tip.py src/aicad/skills/building-mechanisms/SKILL.md tests/mech/test_fuzz_r2_rail_holders.py tests/test_r2_weak_router.py tests/test_router.py tests/test_w2_discovery.py
git commit -m "R2 Task 8: the router's tip_ok at 30N against 0.1mm and at the aluminium point, the shorter cutter it named (the Onsrud 63-620); the weak router failing at its stiff end on the beam's torsion, the design moves; extrusions as members, T-nuts in their slots, bracket corners on the joint table

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 9: Build and service states for `reach`: `without=` ordered and verified, `out=`, proposals; the router's 48 carriage screws (model: most capable)

Spec §7 (and §9's showcase line, §11.1 "States", §11.3 "Reach"). E1's `reach(..., without=)` leaves parts out on trust; R2 makes it a verified state, read "taken off in this order". For each part it lists, in order, the earlier ones already off (`aicad.kernel.states.verify`):
- **its own fastening screws are reached**: the screws of the connection graph of the units below the checking node (`kernel.connections.graph(kernel.units.view(node))`, flat, by path) with one end in the part (or what comes off with it) and the other in what remains, each from its clearance hole's mouth with its own tool (`access.tool_for`), held straight, at the check's position (each in one of `any_of`'s at least), through `kernel.access._reach` with the screws given as heads (`_reach(..., left=, heads=)`). A screw blocked by a unit of the part itself (its own plate over its own bed's screws) says so: another position, or the screw driven before that unit;
- **it sweeps straight out**: along `out={part: direction}` (the checking assembly's axes), else along each fastening screw's axis away from what it holds it to, each contact's normal away from the other face, then the six axes in the order +z, +x, −x, +y, −y, −z (Decision 3); the first clear one is named. It travels its own extent along that direction (its units' boxes, projected) plus `CLEAR` = 5mm (the spec's design choice). The sweep is conservative advancement (Decision 1): the distance between the mover's faces facing the motion and the obstacle's facing back is how far it can move before anything meets; where they touch it steps `STEP` = 0.5mm and cuts, an overlap growing past `BLOCK` (1e-3mm³) blocks;
- **parts held to it only by `joint()`** (jointed to one of its units and linked to nothing else that remains: the cutter in the spindle's collet) come off with it, named, as do the clips hosted on it (Decision 4). Cables are left out of every sweep (Decision 5).

No straight way out fails `no-straight-escape` (a new stopping code, main spec §4.2): "lid has no straight way out: it comes off +z past walls after 2.0mm; ... it may still come out on a bent path: declare out={self.lid: "+z"} ...; checked: straight lines only, rigid parts, no flexing covers". A blocked fastening screw fails `tool-blocked` naming what to take off before it. Then the targets are reached with the whole list (and its companions) off, as today, and a pass ends with the state's words ("verified: z off first (its 4 M5 reached; along +z 145mm, clear) (straight lines only, rigid parts, no flexing covers)"). **Proposals** (`states.propose`): a blocked reach's fixes end with "or reach(..., without=[self.over, self.lid]) clears it, verified: over (...), then lid (...) off first": the units in the way, each taken off as the shallowest part the agent can name that holds no target, then whatever blocks a removal inserted before it, to a depth of 3 rounds, offered only once `verify` and the targets pass (Decision 6). Unchanged: removing a target's holder is refused (E1); `at=`, `any_of`, the desk and `cables=` work as before.

**The router** (spec §9): `Stage.payload()` returns `(parts, out, at)`, what the moving plate carries over its 16 carriage M3; `Stage.checks()` yields `reach(plate.cscrews0..3, without=parts, out=out, at=at)`. Y: `[self.spoil]`; X: `[self.z]` at `any_of` Z's two ends (Z's bed's M5 are covered by Z's own plate at some Z positions: measured at `-o z_pos=-40mm`); Z: `[self.cap_a, self.cap_b, self.spindle]` (only the caps stand over Z's screws, measured: each group's plain reach offered `without=[self.cap_a]` or `[self.cap_b]` alone; the spindle and cutter go on after the screws in the build, Decision 7). 332 checks (318 + 12). The plotter has no `without=` call (its "cover" is the plotter probe's own project, `docs/superpowers/practice/plotter-probe-after/`); E1's and A1's `without=` tests pass unchanged (Decision 8).

**Files:**
- Create: `src/aicad/kernel/states.py`.
- Modify (the count only): `src/aicad/skills/building-mechanisms/SKILL.md`, `docs/guide/examples.md`, `docs/guide/router.md` (320 → 332 checks).
- Modify: `src/aicad/access.py` (`reach(out=)`, `_out`, the docstring), `src/aicad/checks.py` (`Reach.out`), `src/aicad/kernel/access.py` (`measure_reach` verifies the state and offers proposals; `scene`, `unit_key`; `_reach(left=, heads=, offer=)`; `_Reached.keys`; `_any_of(left, offer)`), `src/aicad/diagnostics.py` (`no-straight-escape` in `STOPPING`), `src/aicad/check_cache.py` (its docstring: reach's states read the subtree), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (`no-straight-escape`), `examples/router/lib/stage.py` (`Stage.payload`, the carriage reaches), `examples/router/parts/router.py` (each stage's payload; the docstring's "Build states (R2)" and "Not checked (R2)", 332 checks).
- Create (tests): `tests/reach/test_r2_states.py`, `tests/reach/test_r2_states_cache.py`, `tests/reach/test_fuzz_r2_states.py`.
- Tests, edited:
  - `tests/reach/test_fuzz_reach.py`: its slow-path oracle patches `access._reach` with a lambda of the old signature; it now passes R2's keyword arguments (`left`, `heads`, `offer`) through (`**kw`).
  - `tests/test_router.py`: `test_every_bought_parts_screws_fit_and_are_reached` counts 54 reaches (42 + the 12 carriage-screw states); new `test_every_carriage_screw_is_reached_in_its_build_state`.
  - `tests/test_help_names_discovery.py`: `reach`'s printed signature gains `out=None` after `without=None`.
  - `tests/test_w2_discovery.py`: the router's count is 332 checks (320 and the 12 carriage-screw states), pinned in its docstring, the `building-mechanisms` skill and both guides; the three pages' numbers move with it (`src/aicad/skills/building-mechanisms/SKILL.md`, `docs/guide/examples.md`, `docs/guide/router.md`: the number only).
- Run also: `tests/reach/test_e1_reach.py`, `tests/reach/test_a1_reach.py`, `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_cables_reach.py`, `tests/reach/test_fuzz_cables_reach.py`, `tests/reach/test_a1_desk.py`, `tests/reach/test_r1_reach.py`, `tests/reach/test_tools.py`, `tests/reach/test_probe.py`, `tests/test_codes.py`, `tests/test_meta.py`, `tests/test_check_cache.py`, `tests/test_router.py` (heavy: about 2 minutes).

**Interfaces:**
- *Consumes:* E1's `reach(..., without=)` (`access._without`, `kernel.access._left_out`, `_bodies`, `_desk`, `_first_hit`); master's `reach(cables=)` (`_cables`: cables left out); `kernel.connections.graph` (`Screw(a, b, point, axis, screw, kind, slot, through, into, clamped)`, `Link.contacts`, `Graph.joined`, `Graph.kids`, `Graph.boxes`); `kernel.units.view`, `units`, `rel`; `kernel.measure._leaf_keys`, `_child`, `_BandBroken`; `core.part.one_level`, `export_gap`; `parts.clips.is_clip`, `Clip.host`.
- *Produces:*
  - `aicad.reach(holes, tool=None, room=None, *, at=None, without=None, out=None, desk=True, cables=False, name=None)`; `aicad.access._out(out, left, source) -> tuple[(part, (x, y, z)), ...]`; `Reach.out: tuple = ()`.
  - `aicad.kernel.states`: `CLEAR = 5.0`, `STEP = 0.5`, `TOUCH`, `STEPS`, `DEPTH = 3`, `SIX`, `LIMITS`; `_Body(key, unit, shape, box)`; `_facing(shape, d, sign)`; `_travel(mover, other, d, length) -> float | None`; `Off(name, screws, companions, direction, declared, travel)`; `Verdict(offs, result=None, index=None, blockers=(), left=frozenset())` (`.ok`); `verify(node, decl, profile, order=None, out=None) -> Verdict`; `words(node, offs, brief=False) -> str`; `blockers(node, decl, profile, left=None) -> list[str]`; `propose(node, decl, profile) -> str | None`.
  - `aicad.kernel.access`: `scene(node, decl, at) -> (moves, bands)`; `unit_key(node, unit) -> str | None`; `_reach(node, decl, profile, only=None, brief=False, left=None, heads=None, offer=None)`; `_Reached.keys`; `_any_of(node, decl, profile, left=None, offer=None)`.
  - Code `no-straight-escape` (stopping: a failed check's code, as `tool-blocked`).
  - `Stage.payload() -> (parts, out, at)` in `examples/router/lib/stage.py`.

Binding rules here: `aicad.access` stays pure (`_out` parses directions with `aicad.core.directions.direction`, no kernel import: `tests/test_meta.py`'s `PURE`); every refusal is `bad-check-args` at the user's line; the new code is in `aicad.diagnostics` and main spec §4.2 in this commit (`tests/test_codes.py`, `tests/test_meta.py`); `reach`'s states read only units below the checking node and the declaration, so the check is keyed like any reach (the cache test proves an edit inside re-runs it and one outside replays it, every cached result an uncached build's).

**On this plan's branch** (after Task 8; the prose above was written on master): the router's count is 320 before this task and 332 after it (its two `tip_ok` and these 12 states); the router docstring keeps Task 8's "The tip (R2)" paragraph before this task's "Build states (R2)" one, and its "Not checked (R2)" line keeps only the feet's M6 studs (the tip and the build states are both checked now). The diffs below are the integrated commit's.

- [ ] **Step 1: Write the failing tests.**

Create `tests/reach/test_r2_states.py`:

````python
"""R2 spec §7: `reach(..., without=)` is ordered and verified. Each part taken off has its own fastening screws
reached with the earlier ones off, and sweeps straight out (along `out=`, else its screws' axes, its contacts' normals
and the six axes) its own extent plus 5mm clear of what remains; the parts held to it only by joint() come off with it.
No straight way out fails `no-straight-escape`. A failing reach offers the parts in the way taken off first, once that
state passes (depth 3).

The bench: a base plate with two posts, a bracket screwed to the base's middle (the target screw), a lid screwed to the
posts' tops over it (its two M3 into the posts' taps), a knob jointed onto the lid; a shelf over the lid's screws; a
cage round the lid with a bar over it."""
import pytest

from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, build, hole, joint, mm, reach, xyz
from aicad.core.graph import ModelError


class Base(Part):
    """A 120 x 60 x 10 plate (its top at z 0) with two 10 x 10 x 20 posts at x ±30, an M3 tap 8mm deep down each
    post's top (z 20), and one at the plate's middle for the bracket."""

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.posts = Box(10 * mm, 10 * mm, 20 * mm).at_each([Pose(-30 * mm, 0 * mm, 0 * mm),
                                                              Pose(30 * mm, 0 * mm, 0 * mm)])
        self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.post_top = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.post_taps = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]
                               ).through(self.post_top)
        self.tap = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck)


class Bracket(Part):
    """20 x 20 x 5 on the base's middle, an M3 through it into the base's tap: the screw every test reaches."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Lid(Part):
    """70 x 30 x 3 on the posts' tops (z 20 to 23), two M3 through it into their taps; a seat on its top for a knob."""

    def build(self):
        self.plate = Box(70 * mm, 30 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]
                            ).through(self.plate.top)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 23 * mm), normal="+z")
        self.port("seat", self.seat_frame)


class Knob(Part):
    """10 x 10 x 8, jointed onto the lid by its underside: held by joint() alone."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 8 * mm)
        self.foot_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("foot", self.foot_frame)


class Shelf(Part):
    """90 x 40 x 3 at z 40, over the lid's screw heads."""

    def build(self):
        self.plate = Box(90 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 40 * mm)


class Cage(Part):
    """Walls round the lid at its height (x ±40 to 44; y ±19 to 23, z 18 to 28) and a bar over its middle (z 26 to 28,
    x ±15)."""

    def build(self):
        self.bar = Box(30 * mm, 46 * mm, 2 * mm).at(0 * mm, 0 * mm, 26 * mm)  # first: the sides join the body by it
        self.sides = Box(88 * mm, 4 * mm, 10 * mm).at_each([Pose(0 * mm, y * mm, 18 * mm) for y in (-21, 21)])
        self.ends = Box(4 * mm, 50 * mm, 10 * mm).at_each([Pose(x * mm, 0 * mm, 18 * mm) for x in (-42, 42)])


class Bench(Assembly):
    knob = True
    shelf = False
    cage = False

    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.lid = Lid()
        if self.knob:
            self.top = Knob()
            joint(self.lid.seat, self.top.foot)
        if self.shelf:
            self.over = Shelf()
        if self.cage:
            self.walls = Cage()


def _reach(declare, **attrs):
    class A(Bench):
        def checks(self):
            yield declare(self)

    for k, v in attrs.items():
        setattr(A, k, v)
    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    return c


def test_the_lid_comes_off_first_its_screws_reached_and_the_knob_with_it():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]))
    assert c.passed, c.message
    assert "1 screw reachable without lid" in c.message, c.message
    assert "verified: lid off first (its 2 M3 reached; along +z 16mm, clear, top with it (joint() alone))" in \
        c.message, c.message
    assert "straight lines only, rigid parts, no flexing covers" in c.message


def test_a_blocked_fastening_screw_fails_naming_what_to_take_off_first():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]), shelf=True)
    assert not c.passed and c.code == "tool-blocked", c.message
    assert c.message.startswith("lid cannot come off: its own screw ") and "is blocked by over" in c.message, c.message
    assert "fix: take over off before it (without=[..., self.over, self.lid])" in c.message, c.message


def test_in_order_the_shelf_then_the_lid_passes():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.over, a.lid]), shelf=True)
    assert c.passed, c.message
    assert "verified: over off first (no screw holds it; along +z" in c.message, c.message
    assert "; then lid off (its 2 M3 reached" in c.message, c.message


class Covered(Assembly):
    """The lid and a shelf over its screws, one sub-assembly: taken off whole, its own shelf stands over its screws."""

    def build(self):
        self.lid = Lid()
        self.over = Shelf()


class Sub(Assembly):
    def build(self):
        self.base = Base()
        self.bracket = Bracket()
        self.cover = Covered()

    def checks(self):
        yield reach(self.bracket.screw, without=[self.cover])


def test_a_part_whose_own_unit_covers_its_screws_names_it():
    [c] = [c for c in build(Sub()).checks if c.name.startswith("reach")]
    assert not c.passed and c.code == "tool-blocked", c.message
    assert "is blocked by cover.over (1 more); fix: cover.over comes off with it: check the state where cover.over stands " \
           "clear (at=any_of([...]) of its positions), or drive the screw before cover.over goes on" in c.message, \
        c.message


def test_a_caged_lid_has_no_straight_way_out():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid]), cage=True, knob=False)
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert c.message.startswith("lid has no straight way out: it comes off +z past walls"), c.message
    assert "it may still come out on a bent path: declare out={self.lid: \"+z\"}" in c.message, c.message
    for way in ("+z", "-z", "+x", "-x", "+y", "-y"):
        assert f"{way} past " in c.message, (way, c.message)


def test_a_declared_way_out_that_is_blocked_names_its_blocker():
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid], out={a.lid: "-x"}), cage=True, knob=False)
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert c.message.startswith("lid has the way declared out: it comes off -x past walls after "), c.message


def test_a_declared_way_out_that_is_clear_is_taken():
    """The lid slides off the posts along +x (its underside along their tops), the knob with it."""
    c = _reach(lambda a: reach(a.bracket.screw, without=[a.lid], out={a.lid: "+x"}))
    assert c.passed and "along +x 75mm, declared, top with it" in c.message, c.message


def test_a_failing_reach_offers_the_state_that_passes():
    c = _reach(lambda a: reach(a.bracket.screw))
    assert not c.passed and c.code == "tool-blocked", c.message
    assert "; or reach(..., without=[self.lid]) clears it, verified: lid (its 2 M3 reached; along +z, top with it " \
           "(joint() alone)) off first; " in c.message, c.message


def test_the_offer_takes_the_shelf_off_before_the_lid():
    c = _reach(lambda a: reach(a.bracket.screw), shelf=True)
    assert not c.passed and "reach(..., without=[self.over, self.lid]) clears it, verified: over (no screw holds it; " \
                            "along +z), then lid (its 2 M3 reached; along +z, top with it" in c.message, c.message


def test_no_offer_when_no_state_passes():
    c = _reach(lambda a: reach(a.bracket.screw), cage=True, knob=False)
    assert not c.passed and "without=[" not in c.message, c.message


def test_refusals():
    a = Bench()
    a.record()
    with pytest.raises(ModelError, match="which without= does not leave out") as e:
        reach(a.bracket.screw, without=[a.lid], out={a.base: "+z"})
    assert e.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="a direction is") as e:
        reach(a.bracket.screw, without=[a.lid], out={a.lid: "up"})
    assert e.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="takes {part: direction}"):
        reach(a.bracket.screw, without=[a.lid], out=[a.lid])
    with pytest.raises(ModelError, match="whose own screws it reaches"):  # unchanged (E1)
        reach(a.bracket.screw, without=[a.bracket])
    assert reach(a.bracket.screw, without=[a.lid], out={a.lid: (0, 0, 2)}).out == ((a.lid, (0.0, 0.0, 1.0)),)
````

Create `tests/reach/test_r2_states_cache.py`:

````python
"""R2 and the check cache: a reach with a verified `without=` state reads only the units below its checking node (their
connection graph, their sweeps, the desk under its own feet) and its declaration, so it is keyed on that subtree like any
reach. On disk: a bench (the lid screwed over the bracket, a shelf at a height) inside a room beside a box. Moving the
shelf over the lid's screws re-runs the reach and fails it; moving the box beside the bench replays it; every cached
result equals an uncached build's."""
import pytest

from aicad.cache import BuildCache
from aicad.project import build_file

ROOM = """\
from aicad import Assembly, Box, Part, mm, reach
from tests.reach.test_r2_states import Bench


class Shelf(Part):
    def build(self):
        self.plate = Box(90 * mm, 40 * mm, 3 * mm).at({shelf_x} * mm, 0 * mm, 40 * mm)


class Crate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm).at({crate_x} * mm, 200 * mm, 0 * mm)


class Lidded(Bench):
    def build(self):
        super().build()
        self.over = Shelf()

    def checks(self):
        yield reach(self.bracket.screw, without=[self.lid])


class Room(Assembly):
    def build(self):
        self.bench = Lidded()
        self.crate = Crate()


__main_part__ = Room
"""

START = {"shelf_x": 200, "crate_x": 0}


def _write(root, state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "room.py").write_text(ROOM.format(**state))
    (root / "project.toml").write_text('[project]\nprocess = "none"\n')


def _results(result):
    return [[c.name, c.status, c.code, c.message] for c in result.checks]


@pytest.fixture
def room(tmp_path, monkeypatch):
    import sys
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).parents[2]))  # the room's file imports the bench from the tests
    root, cache = tmp_path / "room", BuildCache(None)
    _write(root, START)
    first = build_file("parts/room.py", root=root, cache=cache)
    [c] = first.checks
    assert c.passed, c.message
    state = dict(START)

    def edit(**changes):
        state.update(changes)
        _write(root, state)
        for name in [m for m in sys.modules if m.startswith("parts")]:
            del sys.modules[name]
        cached, fresh = build_file("parts/room.py", root=root, cache=cache), build_file("parts/room.py", root=root)
        assert _results(cached) == _results(fresh)
        return cached

    return edit


def test_the_state_is_keyed_and_reruns_when_its_subtree_changes(room):
    result = room(shelf_x=0)  # the shelf over the lid's screws: the lid can no longer come off
    stats = result.check_cache
    assert stats["uncached"] == [] and any("reach(bracket.screw) without lid" in m for m in stats["misses"]), stats
    [c] = result.checks
    assert not c.passed and c.code == "tool-blocked" and "is blocked by over" in c.message, c.message


def test_an_edit_outside_its_subtree_replays_it(room):
    result = room(crate_x=100)
    stats = result.check_cache
    assert any("reach(bracket.screw) without lid" in h for h in stats["hits"]), stats
````

Modify `tests/reach/test_fuzz_reach.py`:

````diff
@@ -112,7 +112,8 @@ def _slow() -> ExitStack:
     reach_, first = access._reach, access._first_hit
     stack = ExitStack()
     stack.enter_context(mock.patch.object(
-        access, "_reach", lambda node, decl, profile, only=None, brief=False: reach_(node, decl, profile, only)))
+        access, "_reach",
+        lambda node, decl, profile, only=None, brief=False, **kw: reach_(node, decl, profile, only, **kw)))
     stack.enter_context(mock.patch.object(
         access, "_first_hit", lambda point, axis, pieces, bodies, named=True: first(point, axis, pieces, bodies)))
     stack.enter_context(mock.patch.object(
````

Modify `tests/test_help_names_discovery.py`:

````diff
@@ -52,7 +52,8 @@ def test_source_names_the_form_a_card_value_takes(capsys):
 def test_a_function_prints_its_signature(capsys):
     code, out, _ = _help(capsys, "reach")
     assert code == 0
-    assert "def reach(holes, tool=None, room=None, *, at=None, without=None, desk=True, cables=False, name=None)" in out
+    # R2 Task 9: out= after without= (the ways the parts left out come off)
+    assert "def reach(holes, tool=None, room=None, *, at=None, without=None, out=None, desk=True, cables=False," in out
 
 
 def test_a_long_signature_wraps_under_120_characters(capsys):
````

Modify `tests/test_router.py`:

````diff
@@ -97,8 +97,9 @@ def test_the_y_rapid_passes_at_48v(router):
 
 def test_every_bought_parts_screws_fit_and_are_reached(router):
     fits, reaches = _checks(router, "screw_fits"), _checks(router, "reach")
-    # W1 Task 9b: 51 and 42, the chain's riser's two M4 and the cable mast's two into X's plate (49 and 40 before)
-    assert (len(fits), len(reaches)) == (51, 42), (len(fits), len(reaches))
+    # W1 Task 9b: 51 and 42, the chain's riser's two M4 and the cable mast's two into X's plate (49 and 40 before);
+    # R2 Task 9: 54 reaches, each stage's four groups of carriage screws in their build state
+    assert (len(fits), len(reaches)) == (51, 54), (len(fits), len(reaches))
     assert {"reach(riser.screws)", "reach(mast.screws)"} <= {c.name for c in reaches if c.path == "router.x"}
     for stage in STAGES:  # the rails, the nut, the BK10, the BF10, the motor and the coupler's clamp screws
         names = {c.name.split(" at ")[0] for c in reaches if c.path == stage}
@@ -108,6 +109,23 @@ def test_every_bought_parts_screws_fit_and_are_reached(router):
     assert "reach(board.mounting_holes)" in {c.name for c in reaches if c.path == "router"}
 
 
+def test_every_carriage_screw_is_reached_in_its_build_state(router):
+    """R2 spec §9: the 16 M3 under each moving plate, reached with what the plate carries taken off first, in order,
+    each part's own screws reached and its straight way out verified: Y's under the spoilboard, X's under the Z stage,
+    Z's under its caps and the spindle (the cutter coming off with it)."""
+    reaches = _checks(router, "reach(plate.cscrews")
+    states = {"router.y": "without spoil", "router.x": "without z", "router.x.z": "without cap_a, cap_b, spindle"}
+    assert len(reaches) == 12 and all(c.passed for c in reaches), [c.message for c in reaches if not c.passed]
+    for c in reaches:
+        assert c.name.endswith(states[c.path]) and c.message.startswith("4 screws reachable"), (c.name, c.message)
+    said = {c.path: c.message.split("; verified: ", 1)[1] for c in reaches}
+    assert said["router.y"].startswith("spoil off first (its 36 M6, 4 M5 reached; along +z 17mm, clear)"), said
+    assert said["router.x"].startswith("z off first (its 4 M5 reached; along +z 145mm, clear)"), said
+    assert said["router.x.z"].startswith("cap_a off first (its 2 M5 reached; along +z 36mm, clear); then cap_b off ("
+                                         "its 2 M5 reached; along +z 36mm, clear); then spindle off (no screw holds "
+                                         "it; along +z 57mm, clear, cutter with it (joint() alone))"), said
+
+
 def test_the_motor_plates_follow_the_nema_23_card(router):
     card = [c for c in router.checks if c.name.startswith("nema_motor NEMA 23")]
     assert len(card) == 6 and {c.path.rsplit(".", 1)[0] for c in card} == set(STAGES), [c.path for c in card]
````

Modify `tests/test_w2_discovery.py`:

````diff
@@ -312,16 +312,17 @@ def test_the_skill_and_the_guides_point_to_it():
 
 
 def test_the_router_numbers_in_the_skill_and_the_guides_are_the_examples():
-    """The router's 49.5kg on its feet, its nine catalogue clips and its 320 checks, said in the building-mechanisms
+    """The router's 49.5kg on its feet, its nine catalogue clips and its 332 checks (R2: 318, the 12 carriage
+    screws' build states and the two tip_ok), said in the building-mechanisms
     skill, the examples guide and the router guide (fix T9 m9: a router change would stale them silently). The source
     of each is the router's own test and docstring."""
     tests = (REPO / "tests" / "test_router.py").read_text(encoding="utf-8")
     docstring = (REPO / "examples" / "router" / "parts" / "router.py").read_text(encoding="utf-8")
-    assert 'startswith("49.5kg on 5 feet")' in tests and "What it passes (320 checks;" in docstring
+    assert 'startswith("49.5kg on 5 feet")' in tests and "What it passes (332 checks;" in docstring
     assert "held by nine catalogue clips" in " ".join(docstring.split())
     pages = {"skill": _flat(_cli("skill", "building-mechanisms")),
              "examples": _flat((GUIDE / "examples.md").read_text(encoding="utf-8")),
              "router": _flat((GUIDE / "router.md").read_text(encoding="utf-8"))}
     for name, text in pages.items():
-        for words in ("49.5kg", "320 checks", "nine catalogue clips"):
+        for words in ("49.5kg", "332 checks", "nine catalogue clips"):
             assert words in text, (name, words)
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/reach/test_r2_states.py tests/reach/test_r2_states_cache.py -q -p no:randomly`. Expected: 12 failures (every test but `test_no_offer_when_no_state_passes`, which no offer can fail yet): the knob over the bracket stays in the way (`tool-blocked` where a pass is expected: the companions are not taken off), the shelf-then-lid order fails the same way, the caged lid's `reach` fails `tool-blocked` not `no-straight-escape`, no fix names `reach(..., without=[...])`, a sub-assembly's own shelf over its screws passes unverified, `out=` is refused (`TypeError: reach() got an unexpected keyword argument 'out'`), and both cache tests fail their first build's pass.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/guide/examples.md`:

````diff
@@ -13,6 +13,6 @@ Each is built clean in CI (`tests/test_m2c_examples.py`, `tests/test_m2d_example
 - [examples/stage/](../../examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter_axis/](../../examples/plotter_axis/): one X axis of a pen plotter, printed in PETG and ASA (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board, their screws rated as the board's support), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter/](../../examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
-- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared, cut to length and held by nine catalogue clips (W2: eight HT_MB4A tapped into the plates, one adhesive HT_MB3A, the chain cables sharing three as a bundle), and five rated feet under its 49.5kg. Its 320 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about a minute cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
+- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared, cut to length and held by nine catalogue clips (W2: eight HT_MB4A tapped into the plates, one adhesive HT_MB3A, the chain cables sharing three as a bundle), and five rated feet under its 49.5kg. Its 332 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about a minute cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
 
 Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](../images/m2d/skills/)
````

Modify `docs/guide/router.md`:

````diff
@@ -31,6 +31,6 @@ class Axis(Assembly):
         yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
 ```
 
-`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 320 checks passing in about a minute cold.
+`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 332 checks passing in about a minute cold.
 
 How the cables are declared, checked and cut is in [Cable runs](cables.md).
````

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -529,6 +529,7 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `threads-interfere` (error): `threads_mate(screw, nut)` rotated the evaluated screw about its thread's axis at 36 phases and found no window of 20deg where the threads are clear; the message names the window, the worst phase (the middle of the longest overlapping run: a distance cannot rank overlaps) and where the screw meets the nut there, and the fix by each part's process: `[fits] thread` on FDM (a side when both are printed, all on the printed one when one is), a machined pair's basic profiles toleranced by class instead; a plain shank in the nut is named, not given a clearance (*G2a*)
 - `threads-misfit` (error): `threads_mate(screw, nut)` found the pair cannot mate before turning it: another thread, a cosmetic tapped nut, the hole off the screw's axis (more than 0.05mm) or not parallel, the screw's crest less than a quarter of the thread's depth over the nut's bore (aicad's judgement, typical), or under 0.8·d of the thread in the tapped hole along the axis; each names the fix (*G2a*)
 - `tool-blocked` (error): a `reach` check whose tool envelope (a DIN 911 key's shaft and hand zone, a screwdriver, fingers) overlaps another part, naming the screw, the part, where, and the fix: an access hole, the key's short arm, a longer key, or a ball-end key (*D1*)
+- `no-straight-escape` (error): a `reach` check whose `without=` state takes a part off that has no straight way out: along `out=`, or along its screws' axes, its contacts' normals and the six axes, each blocked within its own extent plus 5mm by a part named; it may still come out on a bent path: declare `out=` (straight lines only, rigid parts, no flexing covers) (*R2*)
 
 *Errors from loading a project* (`aicad.project`, §5.3–5.4):
 - `bad-target` (error): no such part file or class
````

Modify `examples/router/lib/stage.py`:

````diff
@@ -242,6 +242,12 @@ class Stage(Assembly):
     def chains(self):
         return ()
 
+    def payload(self):
+        """R2: `(parts, out, at)`: what the moving plate carries over its carriage screws, taken off in this order
+        before the screws are driven (reach(without=), verified: each part's own screws reached, its straight way
+        out), `out` the ways declared for some of them, `at` the position the state is checked at. None here."""
+        return [], None, None
+
     motor_turn = 0 * deg  # W1: the motor turned about its shaft, its lead's exit with it
 
     def build(self):
@@ -280,8 +286,11 @@ class Stage(Assembly):
         yield mech.turns(self, self.slide)
         for rail, taps in ((self.rails[0], self.bed.taps_a), (self.rails[1], self.bed.taps_b)):
             yield screw_fits(M3, 10 * mm, through=rail.holes, into=taps)     # HIWIN's Ø3.5, by engagement
+        off, out, at = self.payload()
         for i in range(4):
             yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i].taps)
+            # R2: the 16 M3 under the plate are driven before what it carries goes on (its build state, verified)
+            yield reach(getattr(self.plate, f"cscrews{i}"), without=off, out=out, at=at)
         yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)  # the nut's six
         yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)        # Ø6.6 under Ø10.8 x 5
         yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
````

Modify `examples/router/parts/router.py`:

````diff
@@ -101,7 +101,7 @@ spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x1
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (320 checks; three warnings, each allowed: chain-separator, and tip_ok's two stiffness-straddles). turns over the three axes, each pair along each
+What it passes (332 checks; three warnings, each allowed: chain-separator, and tip_ok's two stiffness-straddles). turns over the three axes, each pair along each
 slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
 motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
 beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
@@ -166,8 +166,15 @@ cutter together decide it) and play alone, the nut's 50µm, is over the 25µm: t
 takes it out. Both straddles are allowed, saying why (the play is in the aluminium check's message); the spindle's
 nose is left unstated, so its break-even shows (X's stiff end holds while it is over 0.42 N/µm).
 
-Not checked (R2): reach with a part removed (the carriage screws go in before the plates carry anything); the feet's
-M6 studs (a stud has no hole for screw_fits).
+Build states (R2). The carriage screws go in before the plates carry anything: each stage reaches its 16 M3 under its
+moving plate with what the plate carries taken off first, in order (lib/stage.py's payload, reach(without=), each
+part's own screws reached and its straight way out verified): Y's under the spoilboard (its M5 and the clamp grid's
+M6 reached, it lifts off along +z), X's under the Z stage (its four M5 into X's plate reached, it comes off along +z
+in X's axes, 145mm), Z's under its two caps and the spindle (each cap's two M5, then the spindle, no screw holding it,
+lifted out of its cradle along +z with the cutter in its collet). Only the caps stand over Z's screws (each group's
+failing reach offered without=[self.cap_a] alone), but they and the spindle go on after the screws in the build.
+
+Not checked (R2): the feet's M6 studs (a stud has no hole for screw_fits).
 """
 from aicad import *
 from aicad import hole
@@ -241,6 +248,9 @@ class YStage(Stage):
     def extra_ports(self):
         self.port("spoil", self.spoil)
 
+    def payload(self):  # R2: the table's carriage screws go in before the spoilboard
+        return [self.spoil], None, None
+
     def extra_checks(self):
         yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
         yield reach(self.spoil.fix)
@@ -296,6 +306,9 @@ class ZStage(Stage):
         for name in ("spindle", "cutter", "cap_a", "cap_b"):
             self.port(name, getattr(self, name))
 
+    def payload(self):  # R2: Z's carriage screws go in before the caps and the spindle (the cutter in it)
+        return [self.cap_a, self.cap_b, self.spindle], None, None
+
     def extra_checks(self):
         yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
         yield screw_fits(M5, 35 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
@@ -362,6 +375,9 @@ class XStage(Stage):
     def extra_carried(self):
         return [self.z, self.riser, self.mast]
 
+    def payload(self):  # R2: X's carriage screws go in before the Z stage, its bed's M5 clear at either end of Z
+        return [self.z], None, any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)])
+
     def chains(self):
         return [self.chain]
````

Modify `src/aicad/access.py`:

````diff
@@ -14,7 +14,8 @@ tilt that far (a ball-end key, Wera's 25deg).
     yield reach(self.carriage.nut_screws, tool=ball_key())       # tilting up to 25deg
     yield reach(self.plate.motor_screws, at=slide.to(0 * mm))    # with the carriage lowered (mech.Slide)
     yield reach([self.coupler.set_a, self.coupler.set_b])        # a port's screw, along its frame
-    yield reach(self.tray.board_screws, without=[self.cover])    # with the cover off (E1)
+    yield reach(self.tray.board_screws, without=[self.cover])    # with the cover off (E1), verified (R2)
+    yield reach(self.plate.cscrews0, without=[self.cap_a, self.spindle], out={self.spindle: "+z"})  # in order (R2)
     yield reach(self.bed.screws, at=any_of([y.to(-145 * mm), y.to(145 * mm)]))  # each in one position at least
 
 Pure Python: never imports OCP or `aicad.kernel`."""
@@ -240,7 +241,8 @@ def any_of(positions) -> AnyOf:
 
 
 @declares
-def reach(holes, tool=None, room=None, *, at=None, without=None, desk=True, cables=False, name: str | None = None):
+def reach(holes, tool=None, room=None, *, at=None, without=None, out=None, desk=True, cables=False,
+          name: str | None = None):
     """Each screw of `holes` can be driven (D1 spec §3): `holes` a `hole.clearance` Holes of a direct child (each of
     its holes; a part pattern instance's too), a direct child's frame port whose `hardware` is a screw (a coupler's
     `set_a`), a hole-pattern port of such Holes (a servo's `tabs`, a board's `mounting`), or a list of them; `tool`
@@ -258,7 +260,13 @@ def reach(holes, tool=None, room=None, *, at=None, without=None, desk=True, cabl
     y.to(0*mm)]`, and a belt whose clamps or wraps they move is re-solved there. `at=any_of([...])` (E1): each
     screw reachable in one of the positions at least. `without` (E1) a direct child, a part pattern, or a list of
     them (empty: none) left out of the tool's way and off the head's seat (a cover off): not the part (or the
-    pattern) whose screws it reaches. A machine standing on feet (`aicad.parts.Foot` below this assembly) stands on a
+    pattern) whose screws it reaches. R2 (spec §7): `without` is ordered and verified, "taken off in this order" (a
+    build step's "fitted after these screws", or a service's): each part's own fastening screws (those joining it to
+    what remains) are reached with the earlier ones off, and it sweeps straight out, its own extent plus 5mm, along
+    `out={part: "+z"}` (a direction in this assembly's axes) or the first clear of its screws' axes, its contacts'
+    normals and the six axes; the parts held to it only by joint() come off with it. No straight way out fails
+    `no-straight-escape` (it may still come out on a bent path: declare `out=`). A failure in the full assembly
+    offers the parts in the way taken off first, once that state passes. A machine standing on feet (`aicad.parts.Foot` below this assembly) stands on a
     desk (A1): a tool reaching below the plane under its lowest foot (the feet taken to point down: the plane is
     level) is blocked by it ("drive it from above, or at the bench before the machine stands"); `desk=False` leaves
     it out, for a screw driven at the bench, and the check says so. Cables (`aicad.parts.Cable`, a drag chain's
@@ -312,8 +320,37 @@ def reach(holes, tool=None, room=None, *, at=None, without=None, desk=True, cabl
     if not isinstance(cables, bool):
         raise _bad(f"reach cables= is True or False (True: the cables in the tool's way, fitted before the screws "
                    f"are driven), got {value_text(cables)}", source)
-    return Reach(tuple(targets), tool, _room(room, source), at, _without(without, targets, source), bool(desk),
-                 cables, name=name, source=source)
+    left = _without(without, targets, source)
+    return Reach(tuple(targets), tool, _room(room, source), at, left, bool(desk), cables, _out(out, left, source),
+                 name=name, source=source)
+
+
+def _out(out, left: tuple, source) -> tuple:
+    """`reach(out=)`'s declared directions (R2 spec §7): `{part: direction}`, each part one `without=` leaves out (a
+    part port stands for its part), each direction "+x" ... "-z" or a non-zero (x, y, z) in the checking assembly's
+    axes, as `((part, unit vector), ...)`; None or {}: none."""
+    from aicad.core.directions import direction
+    from aicad.core.part import Port, export_target
+
+    if out is None:
+        return ()
+    if not isinstance(out, dict):
+        raise _bad(f"reach out= takes {{part: direction}}, out={{self.spindle: \"+z\"}}, the way a part left out comes "
+                   f"off, got {value_text(out)}", source)
+    found = []
+    for part, way in out.items():
+        part = export_target(part) if isinstance(part, Port) and part.kind == "part" else part
+        if not any(part is p for p in left):
+            name = getattr(part, "name", None)
+            got = name if isinstance(name, str) else value_text(part)
+            raise _bad(f"reach out= names {got}, which without= does not leave out: out= says how a part taken off "
+                       f"comes off (list it in without= first)", source)
+        try:
+            found.append((part, direction(way, "reach out= direction", source)))
+        except ModelError:
+            raise _bad(f"reach out= gives {part.name} the direction {value_text(way)}: a direction is \"+x\" ... "
+                       f"\"-z\" or a non-zero (x, y, z), in this assembly's axes", source) from None
+    return tuple(found)
 
 
 def _without(without, targets, source) -> tuple:
````

Modify `src/aicad/check_cache.py`:

````diff
@@ -9,7 +9,8 @@ only the checks whose key changed.
 **What a check reads.** A check declared in a part's `checks()` (the checking part, `N`) is measured on `N`'s
 evaluated subtree: the parts it names are `N`, a child, or a part exported up to one (`kernel.units.resolve`), and
 many checks read the whole subtree whatever they name (`turns` sweeps every unit, `holds` walks the connection
-graph, `reach` looks for every obstacle, `belt_ok`'s frame rule closes a loop through any part, `cables_ok`'s clip
+graph, `reach` looks for every obstacle (R2: and verifies its `without=` state against every unit's screws and
+sweep), `belt_ok`'s frame rule closes a loop through any part, `cables_ok`'s clip
 rule `clear` and its span proposals read every part and cable below `N`: W2 fix E2). The key does not
 try to tell them apart: every check is keyed on `N`'s whole subtree, by content, so a check re-runs when anything
 in that subtree changed, and replays when the edit was elsewhere (another sub-assembly, or only the declarations
````

Modify `src/aicad/checks.py`:

````diff
@@ -744,8 +744,9 @@ class Reach(Declaration):
     direct child) and ports (a direct child's frame port carrying a screw as its hardware) whose screws are driven;
     `tool` (None: by each screw); `room` (mm, or None: the tool's own); `at` a `Moved`, or None as placed, or an
     `AnyOf` (E1: each screw reachable in one of its positions at least); `without` the children left out of the
-    tool's way (E1: a cover off; never a target's own holder); `cables` whether the cables are in the tool's way
-    (False: fitted last and pushed aside, left out). Measured on the placed assembly (`kernel.access`)."""
+    tool's way (E1: a cover off; never a target's own holder), in the order they come off (R2: each one's own
+    screws reached and its straight way out verified, `kernel.states`); `out` the directions declared for some of
+    them; `cables` whether the cables are in the tool's way (False: fitted last and pushed aside, left out). Measured on the placed assembly (`kernel.access`)."""
 
     targets: tuple = ()
     tool: object = None
@@ -754,6 +755,7 @@ class Reach(Declaration):
     without: tuple = ()  # E1: the parts left out of the tool's way (a cover off)
     desk: bool = True  # A1: the plane under the feet is solid (False: a screw driven at the bench)
     cables: bool = False  # the cables in the tool's way (False: they go in last, left out)
+    out: tuple = ()  # R2: ((part, unit vector in the checking assembly's axes), ...): how a part left out comes off
 
     def default_name(self) -> str:
         names = ", ".join(_feature_name(t) if not isinstance(t, Port) else f"{short_name(t.owner)}.{t.name}"
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -175,6 +175,8 @@ STOPPING = frozenset({
     # an xyz that cannot be placed on its face (L1, aicad.core.xyz): an in-plane coordinate left out, off the plane,
     # or a pattern of faces
     "bad-point",
+    # a reach check's state whose part has no straight way out (R2, aicad.access: without=, out=)
+    "no-straight-escape",
 })
 # Info diagnostics that advise and never stop the build, and that `allow()`
 # refuses: `unused-allow` (an allow that suppressed nothing in its scope
````

Modify `src/aicad/kernel/access.py`:

````diff
@@ -479,12 +479,28 @@ def positions_named(node, decl) -> None:
 
 def measure_reach(node, decl, profile):
     """`decl` (a `Reach`) on the placed units below `node` (D1 spec §3, A1); at `any_of` positions (E1), each screw
-    in one."""
+    in one. R2: a `without=` state is verified first (`kernel.states.verify`: each part's own screws, its straight way
+    out), its words added to a pass; a blocked screw's fixes end with the state that clears it, when one passes
+    (`kernel.states.propose`)."""
+    from dataclasses import replace
+
     from aicad.access import AnyOf
+    from aicad.kernel import states
 
-    if isinstance(decl.at, AnyOf):
-        return _any_of(node, decl, profile)
-    return _reach(node, decl, profile).result
+    said, left = "", None
+    if decl.without:  # R2: the state verified first, in order (`kernel.states`)
+        verdict = states.verify(node, decl, profile)
+        if not verdict.ok:
+            return verdict.result
+        said, left = states.words(node, verdict.offs), verdict.left | _cables(node, decl)
+    def offer():  # R2: the parts in the way taken off, verified (only a failure's words ask for it)
+        return states.propose(node, decl, profile)
+
+    result = (_any_of(node, decl, profile, left, offer) if isinstance(decl.at, AnyOf) else
+              _reach(node, decl, profile, left=left, offer=offer).result)
+    if result.passed:
+        return replace(result, message=result.message + said) if said else result
+    return result
 
 
 def _left_out(node, decl, leaves: bool = True) -> frozenset:
@@ -509,12 +525,14 @@ def _left_out(node, decl, leaves: bool = True) -> frozenset:
 class _Reached:
     """`_reach`'s outcome at one position: its `result` (None from a `brief` one that measured); `blocked` each
     blocked screw's label -> the part in its way (None: a belt could not run there, `result` says why); the `heads`
-    checked; the screws a ball-end key cleared tilted, `(head, (tilt, azimuth))`."""
+    checked; the screws a ball-end key cleared tilted, `(head, (tilt, azimuth))`; `keys` the units in the way, by key
+    (R2: what a proposal takes off)."""
 
     result: object
     blocked: dict | None
     heads: list
     tilted: list
+    keys: dict | None = None  # R2: each blocked screw's label -> the key (`rel`) of the unit in its way (None: desk)
 
 
 def _cleared_text(node, decl, heads, tilted) -> str:
@@ -536,7 +554,7 @@ def _without_text(node, decl) -> str:
     return f" without {', '.join(sorted(_left_out(node, decl, leaves=False)))}" if decl.without else ""
 
 
-def _any_of(node, decl, profile):
+def _any_of(node, decl, profile, left=None, offer=None):
     """Each screw reachable in one of `decl.at`'s positions at least (E1 spec §6). A pass names the screws each
     position clears. A screw blocked in every position fails with its block at the first in full and its blocker at
     each other (review T10-I2). A position where a belt cannot run clears nothing: it is named, and its failure is
@@ -545,7 +563,7 @@ def _any_of(node, decl, profile):
 
     reached, broken = {}, {}
     for at in decl.at.moveds:
-        one = _reach(node, replace(decl, at=at), profile, brief=True)
+        one = _reach(node, replace(decl, at=at), profile, brief=True, left=left)
         if one.blocked is None:
             broken[at.label] = one.result
         else:
@@ -556,7 +574,7 @@ def _any_of(node, decl, profile):
     skipped = "".join(f"; at {label}: {result.message} (clears nothing)" for label, result in broken.items())
     if common:
         (at, _), *others = reached.values()
-        first = _reach(node, replace(decl, at=at), profile, only=common).result
+        first = _reach(node, replace(decl, at=at), profile, only=common, left=left, offer=offer).result
         elsewhere = "".join(f"; at {other.label}: {screw} blocked by {one.blocked[screw]}"
                             for other, one in others for screw in sorted(common))
         noun = "screw" if len(common) == 1 else "screws"
@@ -577,15 +595,14 @@ def _any_of(node, decl, profile):
                    Quantity(0.0, "volume"), Quantity(0.0, "volume"))
 
 
-def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
-    """`decl` at its one position (`decl.at` a `Moved` or None); `only` the screws' labels to check (`_any_of`'s
-    screws blocked everywhere). `brief`: the outcome without its words (`result` None but where a belt cannot run):
-    `_any_of` reads a position's blocked screws and heads, and words only the screws blocked everywhere, measured
-    again (a blocked screw's fixes, searched for its message, are most of a failing position's time)."""
-    moves = _step_moves(node, decl, decl.at.moves) if decl.at is not None else {}
+def scene(node, decl, at):
+    """`(moves, bands)` at position `at` (a `Moved`, or None as placed): the units `at` moves (`_step_moves`) and the
+    belts' bands re-solved there (G2b; R1: a chain), or None when no belt moves. R2: `kernel.states` sets its sweeps
+    up the same way."""
+    moves = _step_moves(node, decl, at.moves) if at is not None else {}
     from types import SimpleNamespace
 
-    from aicad.kernel.measure import _Bands, _BandBroken
+    from aicad.kernel.measure import _Bands
 
     belts = _moved_belts(node, moves, decl.cables)
     bands = None
@@ -593,9 +610,28 @@ def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
         # `_Bands` reads a RigidSweep's `belts`, `steps` (for a step's label) and `between`: a pose is one step with
         # no motions of its own, so a stand-in with those three (and `source`, for a chain refused at it) serves;
         # `hold=False` says it is a pose, not a stroke
-        pose = SimpleNamespace(belts=belts, steps=[(decl.at.label, ())], between=None, source=decl.source)
+        pose = SimpleNamespace(belts=belts, steps=[(at.label, ())], between=None, source=decl.source)
         bands = _Bands(node, pose, hold=False)
-    left = _left_out(node, decl) | _cables(node, decl)
+    return moves, bands
+
+
+def unit_key(node, unit) -> str | None:
+    """The key (`rel`) of a unit in a tool's way, None for the desk (R2: a proposal takes the unit off)."""
+    return None if unit is DESK else rel(node, unit.part)
+
+
+def _reach(node, decl, profile, only=None, brief: bool = False, left=None, heads=None, offer=None) -> _Reached:
+    """`decl` at its one position (`decl.at` a `Moved` or None); `only` the screws' labels to check (`_any_of`'s
+    screws blocked everywhere). `brief`: the outcome without its words (`result` None but where a belt cannot run):
+    `_any_of` reads a position's blocked screws and heads, and words only the screws blocked everywhere, measured
+    again (a blocked screw's fixes, searched for its message, are most of a failing position's time). R2
+    (`kernel.states`): `left` the units' keys left out (None: `without=`'s and the cables), `heads` a function
+    `(moves, left) -> [_Head]` giving the screws to reach (None: `decl.targets`'), `offer` a function giving the state
+    that clears a blocked screw (`kernel.states.propose`), or None: the last fix a failure names."""
+    from aicad.kernel.measure import _BandBroken
+
+    moves, bands = scene(node, decl, decl.at)
+    left = _left_out(node, decl) | _cables(node, decl) if left is None else left
     try:
         bodies = _bodies(node, moves, bands, left)
     except _BandBroken as broke:
@@ -603,7 +639,8 @@ def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
     feet = _feet(node)
     if decl.desk:
         bodies += _desk(node, feet)
-    heads = [h for h in _heads(node, decl, moves, left) if only is None or h.label in only]
+    found = _heads(node, decl, moves, left) if heads is None else heads(moves, left)
+    heads = [h for h in found if only is None or h.label in only]
     tilted, blocked = [], []
     for head in heads:
         tool = decl.tool if decl.tool is not None else tool_for(head.screw)
@@ -618,8 +655,9 @@ def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
                 tilted.append((head, found))
                 continue
         blocked.append((head, tool, hit))
+    keys = {h.label: unit_key(node, x.unit) for h, _, x in blocked}
     if brief:
-        return _Reached(None, {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted)
+        return _Reached(None, {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)
     where = "" if decl.at is None else f" at {decl.at.label}"
     if not blocked:
         noun = "screw" if len(heads) == 1 else "screws"
@@ -635,7 +673,7 @@ def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
                    f"{tool_text(tool, head.screw, decl.room)} reaches below the plane the machine stands on")
         return _Reached(_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                                 code="tool-blocked", location=hit.centre),
-                        {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted)
+                        {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)
     p = hit.piece
     more = f" ({len(blocked) - 1} more blocked)" if len(blocked) > 1 else ""
     hint = ""
@@ -644,11 +682,13 @@ def _reach(node, decl, profile, only=None, brief: bool = False) -> _Reached:
         hint = rides_hint(hit.unit, [u for k, u in _units_of(node).items() if k in moves], decl.at.label)
     sat = f" (its head on {head.seat})" if head.seat else ""
     # probe FINDINGS quick fix 4: what is blocked, the fix, then the detail (agents cut at 200 characters)
+    offered = offer() if offer is not None else None
+    state = f"; or {offered}" if offered else ""
     message = (f"{head.label}'s {head.screw}{sat} is blocked{where} by {name}{more}; fix: "
-               f"{_fix(node, head, tool, hit, bodies, decl.room, name)}{hint}; "
+               f"{_fix(node, head, tool, hit, bodies, decl.room, name)}{state}{hint}; "
                f"{tool_text(tool, head.screw, decl.room)}; the {p.what} ({p.d:g}mm across, {p.start:g} to {p.start + p.length:g}mm out from the head) overlaps "
                f"{name} by {round(hit.volume, 3):g}mm³ at {_local_text(node, hit.centre)}, bounded by "
                f"{_faces_text(hit.names)}")
     return _Reached(_result(node, decl, FAIL, message, Quantity(hit.volume, "volume"), Quantity(0.0, "volume"),
                             code="tool-blocked", location=hit.centre, marks=hit.marks),
-                    {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted)
+                    {h.label: _name(x.unit) for h, _, x in blocked}, heads, tilted, keys)
````

Create `src/aicad/kernel/states.py`:

````python
"""Build and service states for `reach` (R2 spec §7): `reach(..., without=[...], out={...})` reads the parts it leaves
out as taken off in that order (a build step: "fitted after these screws", read backwards; a service: "the bed's
screws, with the spoilboard off") and verifies each, the earlier ones already off:

- **its own fastening screws are reached**: the screws joining its units to what remains, from the connection graph
  of the units below the checking node (`kernel.connections`, read flat: `kernel.units.view`), each with its own
  tool (`access.tool_for`), held straight, at the check's position (each in one of `any_of`'s at least), as
  `reach` reaches any screw (`kernel.access._reach`). Screws reachable in the full assembly need nothing more
  (Whitney's subset rule: removing parts only unblocks a tool), so this is the research's recursive "removable
  itself" rule with the order the agent gives;
- **it sweeps straight out**: along `out=` (in the checking assembly's axes), else along its fastening screws' axes
  (away from what each holds it to), its contact faces' normals and the six axes in turn, the first clear one named.
  It travels its own extent along that direction plus `CLEAR` (5mm, a design choice) clear of what remains
  (`_travel`); a blocker is named as an edge of the directional blocking graph ("lid comes off along +z only past
  shelf");
- **parts held to it only by `joint()`** (jointed to one of its units and touching nothing else that remains: the
  cutter in the spindle's collet) come off with it, named, as do the clips on it. Cables are left out of the sweep
  (fitted last, and flexible).

No straight way out fails `no-straight-escape` ("it may still come out on a bent path: declare out="). The record
states the limits: straight lines only, rigid parts, no flexing covers.

**The sweep** (`_travel`) is exact where nothing touches. A moving body can first enter an obstacle only where one of
its faces whose outward normal has a part along the motion meets one of the obstacle's whose outward normal has a part
against it (`_facing`: a plane by its normal, a cylinder or an extrusion along the motion never), so the distance
between those two sets is how far it moves before anything can meet (conservative advancement,
`BRepExtrema_DistShapeShape`). Where they touch (a part sliding along a face), it steps `STEP` and cuts
(`BRepAlgoAPI_Common`): an overlap growing past `access.BLOCK` blocks. A collision shallower than `STEP` along the
motion between two bodies both thinner than `STEP` there could be missed (the record says so). A body overlapping an
obstacle as placed is judged by the growth of that overlap (an interference is `no_interference`'s to fail).

**Proposals** (`propose`): when `reach` fails, the parts in the tool's way (by unit, taken off as the shallowest part
the agent can name that does not hold a target: a direct child, or a part exported up to one) are taken off, and
whatever then blocks a removal is taken off before it, in onion-skin order to a depth of 3 rounds; the state is
offered only when every check above passes it, so the greedy search stays sound (the research's onion skin).

**Cache.** Everything read is below the checking node (its units, their graph, the desk under its own feet) or in the
declaration, so a `reach` with `without=` is keyed on the node's subtree like any `reach` (`aicad.check_cache`)."""
import math
from dataclasses import dataclass, replace

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Trsf, gp_Vec

from aicad.checks import FAIL
from aicad.core.units import Quantity
from aicad.kernel.access import (BLOCK, DESK, _Head, _bodies, _cables, _desk, _direction_text, _feet, _move, _name,
                                 _reach, _turn, scene, unit_key)
from aicad.kernel.faces import faces_of, plane_normal, volume_props
from aicad.kernel.measure import _BandBroken, _child, _leaf_keys, _result
from aicad.kernel.units import rel, units as _units_of, view

CLEAR = 5.0  # mm: a part taken off travels its own extent plus this (R2 spec §7, a design choice)
STEP = 0.5  # mm: where a moving body's faces touch an obstacle's, the sweep steps this far and cuts
TOUCH = 1e-6  # mm: faces this close touch
STEPS = 2000  # the most steps a sweep takes along touching faces before it calls the way unproved
DEPTH = 3  # rounds of a proposal (R2 spec §7)
# the six axes in the order tried (the checking node's axes): lifted off first, set down last (a design choice)
SIX = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))
LIMITS = "straight lines only, rigid parts, no flexing covers"


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _shift(d, t: float) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(c * t for c in d)))
    return trsf


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


@dataclass
class _Body:
    """A unit as a sweep reads it, at the check's position: its `key` (`rel`), the placed unit (`unit`, to name it, or
    `access.DESK`), its `shape` in the world where it stands and its `box`."""

    key: str | None
    unit: object
    shape: object
    box: Bnd_Box

    def __post_init__(self):
        self._faces: dict = {}

    def facing(self, d, sign: int) -> list:
        """`_facing(self.shape, d, sign)`, made once per direction."""
        k = (tuple(round(c, 9) for c in d), sign)
        if k not in self._faces:
            self._faces[k] = _facing(self.shape, d, sign)
        return self._faces[k]


def _facing(shape, d, sign: int) -> list:
    """The faces of `shape` (with their boxes) whose outward normal has a part along `sign`·`d` somewhere: a plane by
    its normal, a cylinder or a surface of extrusion along `d` never (every normal square to it), any other surface
    always (conservative: more faces can only shorten a step)."""
    out = []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            if sign * _dot(plane_normal(face), d) <= 1e-9:
                continue
        elif kind == GeomAbs_Cylinder:
            a = surface.Cylinder().Axis().Direction()
            if abs(_dot((a.X(), a.Y(), a.Z()), d)) >= 1 - 1e-9:
                continue
        elif kind == GeomAbs_SurfaceOfExtrusion:
            a = surface.Direction()
            if abs(_dot((a.X(), a.Y(), a.Z()), d)) >= 1 - 1e-9:
                continue
        out.append((face, _box(face)))
    return out


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _gap(front: list, back: list, d, t: float) -> float:
    """The distance between the faces `front` moved `t` along `d` and the faces `back` (each `(face, box)`), the
    pairs whose boxes are further apart than the nearest boxes' distance plus the largest box left out first."""
    trsf = _shift(d, t)
    moved = [(f, b.Transformed(trsf)) for f, b in front]
    lows = sorted((bx.Distance(by), i, j) for i, (_, bx) in enumerate(moved) for j, (_, by) in enumerate(back))
    if not lows:
        return math.inf
    near = lows[0][0]
    # every pair within the nearest pair's box distance plus a margin: the true nearest pair is among them unless a
    # face is far larger than its neighbours, and the distance below is then measured again without the cut-off
    cut = near + 10.0
    xs = {i for low, i, _ in lows if low <= cut}
    ys = {j for low, _, j in lows if low <= cut}
    loc = TopLoc_Location(trsf)
    a = _compound(front[i][0].Moved(loc) for i in sorted(xs))
    b = _compound(back[j][0] for j in sorted(ys))
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone():
        return 0.0  # unmeasured: step and cut instead
    value = dist.Value()
    if value > cut:  # a pair left out may be nearer: measure them all
        dist = BRepExtrema_DistShapeShape(_compound(f.Moved(loc) for f, _ in front), _compound(f for f, _ in back))
        value = dist.Value() if dist.IsDone() else 0.0
    return value


def _overlap(a, b) -> float:
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        return math.inf  # a cut that fails proves nothing clear
    return volume_props(op.Shape()).Mass()


def _travel(mover: _Body, other: _Body, d, length: float) -> float | None:
    """How far along `d` (a world unit vector) `mover` goes before it overlaps `other` by more than `BLOCK` more than
    it did as placed, or None when it travels `length` clear (see the module's docstring)."""
    swept = Bnd_Box()
    swept.Add(mover.box)
    swept.Add(mover.box.Transformed(_shift(d, length)))
    if swept.IsOut(other.box):
        return None
    front, back = mover.facing(d, 1), other.facing(d, -1)
    if not front or not back:
        return None
    start = None  # the overlap as placed, read only where faces touch
    t, steps = 0.0, 0
    while t < length:
        gap = _gap(front, back, d, t)
        if gap > TOUCH:
            t += gap
            continue
        if start is None:
            start = _overlap(mover.shape, other.shape)
        t = min(t + STEP, length)
        steps += 1
        if _overlap(mover.shape.Moved(TopLoc_Location(_shift(d, t))), other.shape) > start + BLOCK or steps > STEPS:
            return t
    return None


@dataclass(frozen=True)
class Off:
    """One part taken off, as verified: its `name` (its path from the checking node), the `screws` holding it
    (`kernel.connections.Screw`), the `companions` that came off with it (their names), the world `direction` it came
    off along and whether it was `declared` (`out=`), its `travel` (mm)."""

    name: str
    screws: tuple
    companions: tuple
    direction: tuple
    declared: bool
    travel: float


@dataclass(frozen=True)
class Verdict:
    """`verify`'s outcome: `offs` the parts taken off, verified, in order; on failure the check's `result`, the
    `index` of the part whose removal failed, and the `blockers`' unit keys; `left` every unit off, companions too."""

    offs: tuple
    result: object = None
    index: int | None = None
    blockers: tuple = ()
    left: frozenset = frozenset()  # the units' keys off once every part is (their companions too)

    @property
    def ok(self) -> bool:
        return self.result is None


def _positions(decl) -> list:
    from aicad.access import AnyOf

    at = decl.at
    return [None] if at is None else list(at.moveds) if isinstance(at, AnyOf) else [at]


def _keys(node, part, decl) -> frozenset:
    """The units' keys `part` (named in `without=`) stands for (`access._left_out`'s, for one part)."""
    unit = _child(node, part, decl)
    if hasattr(part, "instances"):
        return frozenset(unit.children)
    return frozenset(_leaf_keys(node, part, decl))


def _companions(node, g, movers: frozenset, left: frozenset) -> frozenset:
    """The units that come off with `movers`: each jointed to one of them and linked to nothing else that remains
    (`g`, the flat graph), to a fixed point; and the clips on any of them."""
    from aicad.parts.clips import is_clip

    found = set()
    while True:
        gone = movers | found
        remaining = [k for k in g.kids if k not in gone and k not in left]
        more = {c for c in remaining if any(g.joined(c, m) for m in gone)
                and not any(g.link(c, r) for r in remaining if r != c)}
        if not more:
            break
        found |= more
    gone = movers | found
    for key, unit in _units_of(node).items():
        if is_clip(unit.part) and key not in left and rel(node, unit.part.host) in gone:
            found.add(key)
    return frozenset(found)


def _holding(g, movers: frozenset, left: frozenset) -> list:
    """The graph's screws with one end in `movers` and the other in what remains (neither left out)."""
    return [s for s in g.all_screws if (s.a in movers) != (s.b in movers)
            and s.a not in left and s.b not in left]


def _screw_heads(node, flat, screws):
    """`(moves, left) -> [_Head]`: the head of each of `screws` (`kernel.connections.Screw`), on its clearance hole's
    mouth (`access.head_top`), its axis out of the part it is driven into, where `moves` puts its part."""
    from aicad.access import head_top
    from aicad.kernel.hole_checks import _off_axis, _world, hole_axes

    placed = []
    for s in screws:
        unit = flat.children[s.a]
        for a in hole_axes(unit, s.through):
            mouth, into, _ = _world(unit, a)
            if _dot(into, s.axis) > 0.999 and _off_axis(s.point, s.axis, mouth) < 0.2:
                spec = s.through.spec
                out = tuple(-c for c in into)
                top = head_top(spec, s.screw) if spec.purpose == "clearance" else 0.0
                point = tuple(m + top * o for m, o in zip(mouth, out))
                placed.append((a.name(s.through), s.through.path, point, out, s.screw, unit, s.a))
                break

    def heads(moves, left):
        return [_Head(label, group, _move(point, moves.get(key)), _turn(out, moves.get(key)), screw, unit)
                for label, group, point, out, screw, unit, key in placed]

    return heads, len(placed)


def _scene_bodies(node, decl, at, left: frozenset) -> tuple[dict, list]:
    """`(moves, bodies)` at `at`: every unit's `_Body` but those in `left` and the cables, and the desk."""
    moves, bands = scene(node, decl, at)
    out = []
    for unit, shape, box, trsf in _bodies(node, moves, bands, left | _cables(node, replace(decl, cables=False))):
        placed = shape if trsf is None else shape.Moved(TopLoc_Location(trsf))
        out.append(_Body(unit_key(node, unit), unit, placed, box if trsf is None else box.Transformed(trsf)))
    if decl.desk:
        for unit, shape, box, _ in _desk(node, _feet(node)):
            out.append(_Body(None, unit, shape, box))
    return moves, out


def _candidates(node, g, movers: frozenset, remaining: list, screws: list, declared) -> list:
    """The directions a part is tried along, in turn (world unit vectors, each once): `declared` alone, else away from
    what each fastening screw holds it to, away from each contact's other face, then the six axes of the checking
    node."""
    if declared is not None:
        return [declared]
    found = []

    def add(v):
        n = math.sqrt(_dot(v, v))
        v = tuple(c / n for c in v)
        if not any(_dot(v, w) > 1 - 1e-9 for w in found):
            found.append(v)

    for s in screws:
        add(tuple(-c for c in s.axis) if s.a in movers else s.axis)
    for m in sorted(movers):
        if m not in g.kids:
            continue
        for r in remaining:
            if g.boxes[m].IsOut(g.boxes[r]):
                continue
            for c in g.link(m, r).contacts:
                add(tuple(-x for x in c.normal) if c.a == m else c.normal)
    place = node.placement
    for v in SIX:
        add(_turn(v, place))
    return found


def _sweep(movers: list, others: list, d, length: float):
    """The first obstacle `movers` (`_Body`s) meet going `length` along `d`, `(where, mover, obstacle)`, or None."""
    first = None
    for m in movers:
        for o in others:
            hit = _travel(m, o, d, length)
            if hit is not None and (first is None or hit < first[0]):
                first = (hit, m, o)
    return first


def _extent(movers: list, d) -> float:
    lo, hi = math.inf, -math.inf
    for m in movers:
        a, b = m.box.CornerMin(), m.box.CornerMax()
        for x in (a.X(), b.X()):
            for y in (a.Y(), b.Y()):
                for z in (a.Z(), b.Z()):
                    p = _dot((x, y, z), d)
                    lo, hi = min(lo, p), max(hi, p)
    return hi - lo


def _names(keys) -> str:
    return ", ".join(sorted(keys))


def _local_way(node, d) -> str:
    place = node.placement
    return _direction_text(_turn(d, None if place is None else place.Inverted()))


def verify(node, decl, profile, order=None, out=None) -> Verdict:
    """The state `order` (the parts taken off, in order; None: `decl.without`) verified at `decl.at` (each of
    `any_of`'s positions), `out` the declared directions (`[(part, vector in node's axes)]`; None: `decl.out`)."""
    from aicad.kernel.connections import graph

    order = list(decl.without) if order is None else list(order)
    declared = {id(p): v for p, v in (decl.out if out is None else out)}
    flat = view(node)
    g = graph(flat)
    positions = _positions(decl)
    left: frozenset = frozenset()
    offs = []
    for i, part in enumerate(order):
        name = rel(node, part) if not hasattr(part, "instances") else part.name
        movers = _keys(node, part, decl)
        comps = _companions(node, g, movers, left)
        gone = movers | comps
        screws = _holding(g, gone, left)
        # its own screws, with the earlier parts off and it in place: each in one position at least
        if screws:
            heads, count = _screw_heads(node, flat, screws)
            blocked = None
            for at in positions:
                one = _reach(node, replace(decl, at=at, tool=None, room=None), profile, brief=True,
                             left=left | _cables(node, decl), heads=heads)
                if one.blocked is None:
                    continue
                blocked = dict(one.keys) if blocked is None else {k: v for k, v in blocked.items() if k in one.keys}
                if not blocked:
                    break
            if blocked:
                label, key = next(iter(blocked.items()))
                more = f" ({len(blocked) - 1} more)" if len(blocked) > 1 else ""
                where = "" if decl.at is None else f" at {decl.at.label}"
                by = "the desk under the feet" if key is None else key
                if key is None:
                    fix = "drive it from above, or at the bench (desk=False)"
                elif key in gone:  # its own unit over it: another position, or the screw driven before that unit
                    fix = (f"{key} comes off with it: check the state where {key} stands clear (at=any_of([...]) of "
                           f"its positions), or drive the screw before {key} goes on")
                    key = None
                else:
                    fix = f"take {by} off before it (without=[..., {_paste(node, key)}, {_paste_part(node, part)}])"
                message = (f"{name} cannot come off{where}: its own screw {label} is blocked by {by}{more}; "
                           f"fix: {fix}; "
                           f"the parts taken off before it: {', '.join(o.name for o in offs) or 'none'}")
                return Verdict(tuple(offs), _result(node, decl, FAIL, message, Quantity(0.0, "volume"),
                                                   Quantity(0.0, "volume"), code="tool-blocked"), i,
                               () if key is None else (key,))
        # its straight way out, at the first position it clears in
        way = declared.get(id(part))
        tried = []
        clear = None
        for at in positions:
            try:
                moves, bodies = _scene_bodies(node, decl, at, left)
            except _BandBroken:
                continue
            mine = [b for b in bodies if b.key in gone]
            others = [b for b in bodies if b.key not in gone]
            if not mine:
                clear = ((0.0, 0.0, 1.0), 0.0)
                break
            remaining = [k for k in g.kids if k not in gone and k not in left]
            world = None if way is None else _turn(way, node.placement)
            for d in _candidates(node, g, gone, remaining, screws, world):
                length = _extent(mine, d) + CLEAR
                hit = _sweep(mine, others, d, length)
                if hit is None:
                    clear = (d, length)
                    break
                tried.append((d, hit))
            if clear is not None:
                break
        if clear is None:
            seen, words, keys = set(), [], []
            for d, (where, m, o) in tried:
                text = _local_way(node, d)
                if text in seen:
                    continue
                seen.add(text)
                past = "the desk under the feet" if o.unit is DESK else _name(o.unit)
                words.append(f"{text} past {past} after {where:.1f}mm")
                if o.key is not None and o.key not in keys:
                    keys.append(o.key)
            told = "the way declared" if way is not None else "no straight way"
            message = (f"{name} has {told} out: it comes off " + "; ".join(words) + f"; it may still come out on a "
                       f"bent path: declare out={{{_paste_part(node, part)}: \"+z\"}} (a direction in "
                       f"{node.part.name}'s axes), or take what is in the way off first; checked: {LIMITS}")
            return Verdict(tuple(offs), _result(node, decl, FAIL, message, Quantity(0.0, "volume"),
                                               Quantity(0.0, "volume"), code="no-straight-escape"), i, tuple(keys))
        d, length = clear
        offs.append(Off(name, tuple(screws), tuple(sorted(comps)), d, way is not None, length))
        left = left | gone
    return Verdict(tuple(offs), left=left)


def _paste_part(node, part) -> str:
    """How the checking node's build() names `part` (`self.lid`, `self.x.z`)."""
    from aicad.core.part import one_level

    if part.owner is node.part:
        return f"self.{part.name}"
    return one_level(node.part, part) or f"self.{rel(node, part)}"


def _paste(node, key) -> str:
    part = _removable(node, key, ())
    return f"self.{key}" if part is None else _paste_part(node, part)


def words(node, offs, brief: bool = False) -> str:
    """A pass's words for its verified state: each part, its screws, its way out and what came with it; `brief`: as a
    proposal names it, `lid (its 2 M3 reached; along +z)` each."""
    from aicad.hole.checks import size_name

    out = []
    for i, o in enumerate(offs):
        sizes = {}
        for s in o.screws:
            sizes[size_name(s.screw)] = sizes.get(size_name(s.screw), 0) + 1
        held = ", ".join(f"{n} {k}" for k, n in sizes.items())
        screws = f"its {held} reached" if held else "no screw holds it"
        how = "declared" if o.declared else "clear"
        came = f", {', '.join(o.companions)} with it (joint() alone)" if o.companions else ""
        if brief:
            out.append(f"{o.name} ({screws}; along {_local_way(node, o.direction)}{came})")
            continue
        first = " first" if i == 0 else ""
        out.append(f"{o.name} off{first} ({screws}; along {_local_way(node, o.direction)} {o.travel:.0f}mm, {how}"
                   f"{came})")
    if brief:
        return ", then ".join(out)
    return "; verified: " + "; then ".join(out) + f" ({LIMITS})"


def _holds_target(part, decl) -> bool:
    from aicad.core.part import Port, port_origin

    for t in decl.targets:
        owner = port_origin(t).owner if isinstance(t, Port) else getattr(t, "owner", None)
        p = owner
        while p is not None:
            if p is part:
                return True
            p = p.owner
    return False


def _removable(node, key, decl) -> object | None:
    """The part a proposal takes off for the unit `key` in the way: of it and its owners below the checking node, the
    shallowest that holds no target (`decl`; () none) and that the node can name (a direct child, or exported up to
    one); None when there is none."""
    from aicad.core.part import export_gap

    found = _units_of(node).get(key)
    if found is None:
        return None
    chain, p = [], found.part
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.owner
    for cand in reversed(chain):
        if decl and _holds_target(cand, decl):
            continue
        pattern = getattr(cand, "_pattern", None)
        if cand.owner is node.part or (not export_gap(node.part, cand) and pattern is None):
            return cand
    return None


def blockers(node, decl, profile, left=None) -> list:
    """The units' keys in the way of the targets' screws (each blocked in every position), the desk left out; `left`
    the units off (None: `without=`'s)."""
    keys: dict = {}
    common = None
    left = None if left is None else left | _cables(node, decl)
    for at in _positions(decl):
        one = _reach(node, replace(decl, at=at), profile, brief=True, left=left)
        if one.blocked is None:
            continue
        common = set(one.keys) if common is None else common & set(one.keys)
        for label, key in one.keys.items():
            keys.setdefault(label, key)
    return list(dict.fromkeys(keys[label] for label in (common or ()) if keys[label] is not None))


def propose(node, decl, profile) -> str | None:
    """The state to offer for a failing `reach` (see the module's docstring): `"reachable with ... off first (...):
    reach(..., without=[...])"`, or None when none passes within `DEPTH` rounds."""
    order = list(decl.without)
    seen = {id(p) for p in order}

    def take(keys, at: int | None) -> bool:
        added = False
        for key in keys:
            part = _removable(node, key, decl)
            if part is None or id(part) in seen:
                continue
            seen.add(id(part))
            if at is None:
                order.append(part)
            else:
                order.insert(at, part)
            added = True
        return added

    if not take(blockers(node, decl, profile), None):
        return None
    for _ in range(DEPTH):
        trial = replace(decl, without=tuple(order))
        verdict = verify(node, trial, profile)
        if verdict.ok:
            still = blockers(node, trial, profile, verdict.left)
            if still:
                if not take(still, None):
                    return None
                continue
            names = ", ".join(_paste_part(node, p) for p in order)
            said = words(node, verdict.offs, brief=True)
            return f"reach(..., without=[{names}]) clears it, verified: {said} off first"
        if not take(verdict.blockers, verdict.index):
            return None
    return None
````

Modify `src/aicad/skills/building-mechanisms/SKILL.md`:

````diff
@@ -109,4 +109,4 @@ More in `resources/sounds-like.md`.
   proposals.
 - `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
   x 80mm of travel on a moving table, Z counterbalanced, 49.5kg on five rated feet, seven cables cut to length
-  and held by nine catalogue clips, 320 checks.
+  and held by nine catalogue clips, 332 checks.
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/reach/test_r2_states.py tests/reach/test_r2_states_cache.py tests/reach/test_e1_reach.py tests/reach/test_a1_reach.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/reach/test_cables_reach.py tests/reach/test_fuzz_cables_reach.py tests/reach/test_a1_desk.py tests/reach/test_r1_reach.py tests/reach/test_tools.py tests/reach/test_probe.py tests/test_codes.py tests/test_meta.py tests/test_check_cache.py tests/test_help_names_discovery.py tests/test_w2_discovery.py tests/test_skills.py -q -p no:randomly` (about 80s), then alone `uv run pytest tests/test_router.py -q -p no:randomly` (about 2 minutes). Expected: all pass. Then `cd examples/router && aicad build parts/router.py --no-skills --checks --only "reach(plate.cscrews"`: 12 passing (Y's 4 "without spoil", X's 4 "at any of z.plate at -40mm, z.plate at 40mm without z", Z's 4 "without cap_a, cap_b, spindle"), and the same with `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`.

- [ ] **Step 5: The fuzz properties.**

Create `tests/reach/test_fuzz_r2_states.py`:

````python
"""Fuzzing R2's build and service states (`kernel.states`).

- The sweep (`_travel`) against the exact answer for boxes: a box moving along an axis meets another box ahead of it
  exactly when their shadows across the motion overlap and the other's near side lies within the travel; its first
  contact is where the gap closes (the step after it, `STEP`). Random boxes, axes and travels.
- Proposals are sound: on the bench of `test_r2_states` with a random box hung over it, whatever state a failing
  reach offers, declared as offered, passes (the research's onion skin is sound only because each offer is
  re-verified)."""
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

from aicad import Box, Part, build, mm, reach
from aicad.kernel import states
from tests.reach.test_r2_states import Bench

AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
        "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}

box = st.tuples(st.tuples(st.integers(-30, 30), st.integers(-30, 30), st.integers(-30, 30)),
                st.tuples(st.integers(2, 20), st.integers(2, 20), st.integers(2, 20)))


def _body(corner, size):
    shape = BRepPrimAPI_MakeBox(gp_Pnt(*map(float, corner)), *map(float, size)).Shape()
    return states._Body("k", None, shape, states._box(shape))


def _apart(a, b) -> bool:
    return any(a[0][i] + a[1][i] <= b[0][i] or b[0][i] + b[1][i] <= a[0][i] for i in range(3))


@settings(deadline=None)
@given(box, box, st.sampled_from(sorted(AXES)), st.integers(1, 60))
def test_a_box_sweep_meets_what_lies_ahead_in_its_shadow(mover, other, way, length):
    assume(_apart(mover, other))
    d = AXES[way]
    i = next(k for k in range(3) if d[k])
    s = d[i]
    across = [k for k in range(3) if k != i]
    # the shadows across the motion overlap by 1mm or more, or are apart (integers: never by less than 1mm)
    shadow = all(min(mover[0][k] + mover[1][k], other[0][k] + other[1][k]) - max(mover[0][k], other[0][k]) >= 1
                 for k in across)
    lead = mover[0][i] + mover[1][i] if s > 0 else -mover[0][i]  # the mover's leading side, along the motion
    near = other[0][i] if s > 0 else -(other[0][i] + other[1][i])  # the other's near side, along the motion
    far = other[0][i] + other[1][i] if s > 0 else -other[0][i]
    gap = near - lead
    ahead = shadow and gap >= 0 and gap < length and far > lead - (mover[1][i])
    assume(not shadow or gap < 0 or abs(gap - length) >= 1)  # not at the travel's very end
    hit = states._travel(_body(*mover), _body(*other), d, float(length))
    if ahead:
        assert hit is not None and gap <= hit <= gap + states.STEP + 1e-6, (hit, gap)
    else:
        assert hit is None, (hit, gap, shadow)


class Junk(Part):
    def build(self):
        self.body = Box(self.size[0] * mm, self.size[1] * mm, self.size[2] * mm).at(
            self.place[0] * mm, self.place[1] * mm, self.place[2] * mm)


@settings(deadline=None, max_examples=12 if settings.default.max_examples <= 25 else settings.default.max_examples)
@given(st.tuples(st.integers(10, 100), st.integers(10, 60), st.integers(2, 10)),
       st.tuples(st.integers(-40, 40), st.integers(-25, 25), st.integers(32, 70)), st.booleans())
def test_every_offered_state_passes_when_declared(size, place, shelf):
    junk = type("J", (Junk,), {"size": size, "place": place})

    class A(Bench):
        def build(self):
            super().build()
            self.junk = junk()

        def checks(self):
            yield reach(self.bracket.screw)

    A.shelf = shelf
    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    assert not c.passed  # the lid is always over the bracket
    if "reach(..., without=[" not in c.message:
        return
    names = c.message.split("reach(..., without=[", 1)[1].split("])", 1)[0].split(", ")

    class B(A):
        def checks(self):
            yield reach(self.bracket.screw, without=[getattr(self, n.removeprefix("self.")) for n in names])

    B.shelf = shelf
    [d] = [d for d in build(B()).checks if d.name.startswith("reach")]
    assert d.passed, (names, d.message)
````

Run: `uv run pytest tests/reach/test_fuzz_r2_states.py tests/reach/test_fuzz_reach.py -q -p no:randomly` (about 25s under `ci`). Expected: pass. The close runs `uv run pytest tests/reach/test_fuzz_r2_states.py -q -p no:randomly --hypothesis-profile=fuzz` (the prototype: 1000 examples each, 8.5 minutes, no falsifying example).

- [ ] **Step 6: Commit.**

```bash
git add docs/guide/examples.md docs/guide/router.md docs/superpowers/specs/2026-09-26-aicad-design.md examples/router/lib/stage.py examples/router/parts/router.py src/aicad/access.py src/aicad/check_cache.py src/aicad/checks.py src/aicad/diagnostics.py src/aicad/kernel/access.py src/aicad/kernel/states.py src/aicad/skills/building-mechanisms/SKILL.md tests/reach/test_fuzz_r2_states.py tests/reach/test_fuzz_reach.py tests/reach/test_r2_states.py tests/reach/test_r2_states_cache.py tests/test_help_names_discovery.py tests/test_router.py tests/test_w2_discovery.py
git commit -m "R2 Task 9: build and service states for reach: without= ordered and verified, out=, no-straight-escape, proposals; the router's 48 carriage screws reached in their build states

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 10: CNC lints from features, the error level and its `allow`, `[cnc] shop` and `cutter`, `short-engagement` in tapped aluminium (model: standard)

Spec §6 (its table's first four rows, "Settings and engagement", the error level) and §11.1 "Lints". `PROCESSES["cnc"]` gets body lints, as FDM has; the ones read from features are exact, because aicad drilled every hole from its spec:
- **`cnc-hole-depth`**: per `Holes` feature, its worst hole's depth below its seat over its bore's diameter, read on the body as modelled (`kernel.cnc_lints._drilled`: a ray down the axis meets a blind hole's floor; a ray 0.25mm beside the bore, from under the seat, runs through a through hole's material). 4 to 10 x an info (Hubs' "typical"), past 10 x a warning, past 40 x an error (Decision 12 reads the spec's "> 4 × (info past 10 ×)" as this gradient);
- **`cnc-small-hole`**: a bore under Hubs' recommended 2.5mm (a tap drill counts), a warning;
- **`cnc-tap-depth`**: a blind tapped hole drilled less than 0.5·D past its thread, a warning naming the drill depth for its thread. aicad had no thread shorter than its hole, so `hole.tapped(screw, thread_length=)` is new (Decision 13): the thread's length from the mouth, the drill the `Holes` depth; `screw_fits` engages the thread only (its "bottoms out" limit), and a thread longer than its hole is `bad-hole` at the `Holes` line;
- **`cnc-thread`**: a tapped thread under M6, an info.

**The error level** (Decision 14): a lint finding may now be an error, which fails the build like a failed check; `allow(code, on=, reason=)` silences it (`aicad.diagnostics.ALLOWABLE_ERRORS`: the CNC lints that can err; `_build._apply_allows` allows an error of those codes only). **`[cnc] shop`** ("send-out", the default; "self") and a part's own `shop = "self"` (inherited, `aicad.process.shop_of`, `bad-profile` otherwise): "self" makes the recommended line the error line (Hubs' 4 x, 2.5mm and the tap relief err), an info stays an info. **`[cnc] cutter`** (the cutter's diameter, a length) is parsed here for Task 11's inside-corner lint. Every number is on a `Source` in the new pure module `aicad.cnc_rules` (Hubs' design guide and its cost tips, the research's self-shop advice labelled a design choice); each message names its source and its fix, at the feature's line, flagging its faces (`allow(..., on=self.taps)` scopes it).

**Engagement**: `screw_fits` into a tapped hole of an aluminium part passes, warning `short-engagement` (W2's code, now `screw_fits`' too) below 2·d (W2's `clip_rules.ENGAGE_ALU`, Nord-Lock, Decision 15), naming the stock screw that engages 2·d or the deeper tap it needs. A warning only: IFI's 1.3·d failure line is an unfetched search summary (the spec).

**The router** (spec §9's "the BK10's M6 at 1.25×D (deeper taps or longer screws)" and "the blind M3 rail taps drilled to their thread's end"): every tapped hole is drilled 0.5·D past its thread (`lib/stage.py`'s `tap(screw, thread)` → `Holes(*tap(M3, 8 * mm), ...)`, through where the plate is thinner); the BK10's and BF10's M6 are M6x40 in a 13mm thread (12.5mm, 2·d); the other plates' screws (1.1·d at the least) are allowed `short-engagement` in `Stage.build` and `Router.build` with the reason (`SHORT_ENGAGEMENT`, Decision 16). It builds ok: 332 checks, 40 infos (the taps under M6), the allowed warnings.

**Files:**
- Create: `src/aicad/cnc_rules.py` (pure: the sources, `HOLE_DEPTH`, `HOLE_DEPTH_TYPICAL`, `HOLE_DEPTH_MAX`, `SMALL_HOLE`, `TAP_RELIEF`, `THREAD_MIN`, `SHOPS`, `material_column`, `graded`, `hole_depth_level`, `tap_relief_needed`), `src/aicad/kernel/cnc_lints.py`.
- Modify: `src/aicad/kernel/lint.py` (`BODY_LINTS` gains the four codes; `_face_sources` carries the node), `src/aicad/process.py` (`PROCESSES["cnc"].lints`, `shop_of`, `check_parts`), `src/aicad/profile.py` (`Profile.cnc_shop`, `cnc_cutter`, `[cnc] shop` and `cutter`), `src/aicad/hole/make.py` and `src/aicad/hole/spec.py` (`hole.tapped(thread_length=)`, `HoleSpec.thread_length`), `src/aicad/core/features.py` (a thread longer than its hole refused), `src/aicad/kernel/hole_checks.py` (`screw_fits` engages the thread; `_short_in_aluminium`), `src/aicad/diagnostics.py` (`ALLOWABLE`, `SCOPABLE`, `ALLOWABLE_ERRORS`), `src/aicad/_build.py` (an allowable error), `src/aicad/core/part.py` (`allow`'s docstring), `src/aicad/lints.py` (the four `LintInfo`s, the header), main spec §4.2 (the four codes; `short-engagement` widened), `examples/router/lib/stage.py`, `examples/router/lib/router_parts.py`, `examples/router/parts/router.py` (the taps, the M6x40, the allows, the docstring's "Machinability (R2)").
- Create (tests): `tests/kernel/test_r2_cnc_features.py`, `tests/kernel/test_fuzz_r2_cnc_features.py`.
- Tests, edited:
  - `tests/kernel/test_m2d_lints.py` and `tests/test_m2d_help_lints.py`: their pinned lint sets gain the four CNC codes.
  - `tests/core/test_m2d_allow.py`: `SCOPABLE`'s pinned set gains them (they flag their feature's faces).
  - `tests/test_profile.py`: `PROCESSES["cnc"].lints` is the four codes, no longer ().
  - `tests/test_meta.py`: `PURE` gains `aicad.cnc_rules`.
  - `tests/test_router.py`: `short-engagement` allowed beside `chain-separator` (the clean build, the moved pose), the six M6x40 pass clean; the riser's and mast's fits read "the 8mm thread of the 10mm tapped hole".
- Run also: `tests/kernel/test_lint.py`, `tests/test_codes.py`, `tests/test_process.py`, `tests/holes/test_checks.py`, `tests/holes/test_r1_screw_fits_groups.py`, `tests/threads/test_tapped.py`, `tests/test_router.py` (about 2 minutes). The prototype also ran every test file that builds a cnc or 6061 part (the holes, threads, parts, structure, skills, mech W1/W2 and R1 files: 1,596 tests) with no other failure.

**Interfaces:**
- *Consumes:* `kernel.lint.BODY_LINTS`, `_face_sources`, `IMPLEMENTED`; `kernel.hole_checks.Rays`, `hole_axes`; `hole.checks.size_name`, `fitting_length`; `parts.clip_rules.ENGAGE_ALU` (W2); `process._declared`, `material_of`; `cards._core.Source`, `sourced`; `structure.data.Factor`.
- *Produces:*
  - `aicad.cnc_rules`: as listed; `CncError`, `check_shop`.
  - `aicad.kernel.cnc_lints`: `FEATURE_CODES`, `findings(node, profile) -> list[Diagnostic]` (made once per node and profile: Task 11 adds its B-rep readers there), `feature_findings(node, profile)`, `feature_lint(code)`.
  - `hole.tapped(screw, modelled=None, *, thread_length=None)`; `HoleSpec.thread_length: Quantity | None`.
  - `aicad.process.shop_of(part, profile) -> Resolved`; `Profile.cnc_shop: str = "send-out"`, `Profile.cnc_cutter: Quantity | None = None`.
  - `aicad.diagnostics.ALLOWABLE_ERRORS: frozenset`.
  - Codes (allowable lints, cnc only): `cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread`; `short-engagement` now also from `screw_fits`.
  - `examples/router/lib/stage.py`: `tap(screw, thread) -> (spec, depth)`, `SUPPORT_THREAD`, `SHORT_ENGAGEMENT`.

Binding rules here: `aicad.cnc_rules` is pure (in `tests/test_meta.py`'s `PURE`); every threshold a `Factor` or `Sourced` on a `Source`, an assumed one labelled (`PLASTIC_FOR_WOOD`'s note begins "assumed:"); each new code in `ALLOWABLE` and main spec §4.2 in this commit and in `tests/kernel/test_m2d_lints.py`'s pinned set; lints are not per-check cached (they run again whenever the whole build's verdicts miss: `check_cache.py`), and they read only the part's own body and features, the profile and the part's `shop` (its class, in its identity), so a replay is never stale; `findings` is memoised on the evaluated node for one build only.

**On this plan's branch:** `tests/test_router.py`'s `ALLOWED` is `("chain-separator", "stiffness-straddles", "short-engagement")`; the router docstring's "What it passes" line reads "(332 checks; its warnings allowed, each saying why: chain-separator, tip_ok's two stiffness-straddles and short-engagement)"; `diagnostics.ALLOWABLE` keeps Tasks 2 and 7's R2 codes before this task's. The diffs below are the integrated commit's.

- [ ] **Step 1: Write the failing tests.**

Create `tests/kernel/test_r2_cnc_features.py`:

````python
"""R2 spec §6: the CNC lints from features, and the error level. On a 6061 block (`process = "cnc"`):

- `cnc-hole-depth`: depth over diameter; 4 to 10 x an info (Hubs' typical), past 10 x a warning, past 40 x an error,
  which fails the build until `allow(code, on=, reason=)` silences it; `[cnc] shop = "self"` (or a part's own
  `shop = "self"`) errs past 4 x;
- `cnc-small-hole`: under 2.5mm warns (an error under shop "self");
- `cnc-tap-depth`: a blind tap drilled to its thread's end warns, naming the drill depth; `hole.tapped(...,
  thread_length=)` 0.5·D short of the drill clears it, as does a through tap;
- `cnc-thread`: an info under M6;
- `screw_fits` into tapped aluminium under 2·d warns `short-engagement` (Nord-Lock), naming the screw that engages
  2·d; a tapped hole's `thread_length` is what a screw engages."""
from pathlib import Path

import pytest

from aicad import M3, M6, Assembly, Box, Holes, Part, build, hole, mm, screw_fits
from aicad.errors import AicadError
from aicad.profile import Profile, ProfileError, load_profile

CNC = Profile(process="cnc", material="aluminium_6061")
HOLE_LINE = next(i for i, line in enumerate(Path(__file__).read_text().splitlines(), 1)
                 if line.strip().startswith("self.hole = Holes("))


class Bar(Part):
    """A 30 x 30 6061 bar `h` tall, one `d` hole through it from its top."""

    process = "cnc"
    material = "aluminium_6061"
    h = 20
    d = 5.0

    def build(self):
        self.body = Box(30 * mm, 30 * mm, self.h * mm)
        self.hole = Holes(self.d * mm).through(self.body.top)


def _bar(**attrs):
    return type("B", (Bar,), attrs)


def _lints(part, code, profile=CNC):
    result = build(part, profile)
    return result, [d for d in result.diagnostics if d.code == code]


@pytest.mark.parametrize("h, level", [(20, None), (25, "info"), (50, "info"), (55, "warning"), (205, "error")])
def test_hole_depth_grades_by_hubs_columns(h, level):
    result, found = _lints(_bar(h=h)(), "cnc-hole-depth")
    assert [d.level for d in found] == ([level] if level else []), [d.message for d in found]
    if level:
        [d] = found
        assert d.message.startswith(f"b.hole: its hole drilled {h:.1f}mm deep (through) at Ø5mm, {h / 5:.1f} x its "
                                    f"diameter (Hubs (Protolabs Network), CNC machining design guide: 4 x recommended, "
                                    f"10 x typical, 40 x feasible); fix: "), d.message
        assert d.source.endswith(f":{HOLE_LINE}") and d.measured == f"{h / 5:.1f} x D", (d.source, d.measured)
    assert result.ok == (level != "error")


def test_an_error_lint_is_silenced_by_an_allow_naming_why():
    class Deep(Bar):
        h = 205

        def build(self):
            super().build()
            self.allow("cnc-hole-depth", on=self.hole, reason="gun-drilled by the shop")

    result, [d] = _lints(Deep(), "cnc-hole-depth")
    assert d.level == "error" and d.suppressed_reason == "gun-drilled by the shop" and result.ok


def test_other_errors_still_cannot_be_allowed():
    from aicad.diagnostics import ALLOWABLE_ERRORS

    assert ALLOWABLE_ERRORS == {"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth"}


@pytest.mark.parametrize("how", ["profile", "part", "ancestor"])
def test_shop_self_makes_the_recommended_line_the_error_line(how):
    part = _bar(h=25, shop="self")() if how == "part" else _bar(h=25)()
    if how == "ancestor":
        class Rig(Assembly):
            shop = "self"

            def build(self):
                self.bar = _bar(h=25)()

        part = Rig()
    profile = Profile(process="cnc", material="aluminium_6061", cnc_shop="self") if how == "profile" else CNC
    result, [d] = _lints(part, "cnc-hole-depth", profile)
    assert d.level == "error" and not result.ok, d.message
    assert "(shop \"self\": the recommended line is the error line, aicad's R2 research" in d.message, d.message


def test_a_bad_shop_is_refused_at_its_line():
    result = build(_bar(shop="home")(), CNC)
    [d] = [d for d in result.diagnostics if d.code == "bad-profile"]
    assert d.level == "error" and "shop is \"send-out\"" in d.message and "got 'home'" in d.message, d.message


def test_cnc_settings_are_read_from_the_project(tmp_path: Path):
    toml = tmp_path / "project.toml"
    toml.write_text('[cnc]\nshop = "self"\ncutter = "6mm"\n')
    p = load_profile(toml)
    assert p.cnc_shop == "self" and p.cnc_cutter == 6 * mm
    toml.write_text('[cnc]\nspeed = "1"\n')
    with pytest.raises(ProfileError, match="unknown key"):
        load_profile(toml)
    toml.write_text('[cnc]\ncutter = "-1mm"\n')
    with pytest.raises(ProfileError):
        load_profile(toml)


def test_a_small_hole_warns_and_errs_under_shop_self():
    _, [d] = _lints(_bar(d=2.0, h=6)(), "cnc-small-hole")
    assert d.level == "warning" and d.message.startswith("b.hole: Ø2mm, under Hubs") and "2.5mm" in d.message
    _, [d] = _lints(_bar(d=2.0, h=6, shop="self")(), "cnc-small-hole")
    assert d.level == "error"
    _, found = _lints(_bar(d=2.5, h=6)(), "cnc-small-hole")
    assert found == []


class Tapped(Part):
    """A 40 x 40 x 20 6061 block, an M3 tapped `depth` deep (`thread`: its thread_length) and an M6 through."""

    process = "cnc"
    material = "aluminium_6061"
    depth = 8.0
    thread = None

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        spec = hole.tapped(M3) if self.thread is None else hole.tapped(M3, thread_length=self.thread * mm)
        self.taps = Holes(spec, self.depth * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)
        self.big = Holes(hole.tapped(M6), at=[(0 * mm, 12 * mm)]).through(self.body.top)


def test_a_blind_tap_drilled_to_its_threads_end_warns_with_its_drill_depth():
    _, [d] = _lints(Tapped(), "cnc-tap-depth")
    assert d.level == "warning", d.message
    assert d.message.startswith("tapped.taps: its 2 holes blind M3x0.5, drilled to its thread's end (8.0mm drilled, "
                                "8.0mm of thread): Hubs, reducing CNC machining costs: 13 design tips asks 1.5mm "
                                "(0.5·D) below the thread; fix: drill 9.5mm deep for the 8mm thread, "
                                "Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm, ...)"), d.message
    assert d.measured == "0.00mm" and d.expected == ">= 1.5mm"


@pytest.mark.parametrize("depth, thread, fires", [(9.5, 8.0, False), (9.0, 8.0, True), (25.0, None, False)])
def test_a_thread_short_of_its_drill_or_a_through_tap_clears_it(depth, thread, fires):
    _, found = _lints(type("T", (Tapped,), {"depth": depth, "thread": thread})(), "cnc-tap-depth")
    assert bool(found) == fires, [d.message for d in found]


def test_a_thread_under_m6_is_an_info():
    _, found = _lints(Tapped(), "cnc-thread")
    assert [(d.level, d.message.split(":")[0]) for d in found] == [("info", "tapped.taps")], found
    assert "M3x0.5 tapped (2 holes); Hubs (Protolabs Network), CNC machining design guide recommends M6 or larger" \
        in found[0].message


def test_an_fdm_part_gets_none_of_them():
    class Printed(Tapped):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.taps = Holes(2 * mm, 8 * mm).through(self.body.top)

    result = build(Printed(), CNC)
    assert not [d for d in result.diagnostics if d.code.startswith("cnc-")]


def test_thread_length_is_refused_when_it_is_not_a_positive_length_within_the_hole():
    with pytest.raises(AicadError) as e:
        hole.tapped(M3, thread_length=-1 * mm)
    assert e.value.code == "bad-hole"
    assert str(hole.tapped(M3, thread_length=8 * mm)) == "hole.tapped(M3, thread_length=8*mm)"

    class Over(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.taps = Holes(hole.tapped(M3, thread_length=10 * mm), 8 * mm).through(self.body.top)

    with pytest.raises(AicadError, match="is longer than the hole") as e:
        Over().record()
    assert e.value.code == "bad-hole"


class Plate(Part):
    """A 6mm plate with an M3 (or M5) clearance hole over the block's taps."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.screws = Holes(hole.clearance(M3), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)


class Joint(Assembly):
    length = 12
    depth = 8.0
    thread = None
    block_material = "aluminium_6061"

    def build(self):
        self.block = type("T", (Tapped,), {"depth": self.depth, "thread": self.thread,
                                           "material": self.block_material})()
        self.plate = Plate()

    def checks(self):
        yield screw_fits(M3, self.length * mm, through=self.plate.screws, into=self.block.taps)


def _fit(**attrs):
    [c] = [c for c in build(type("J", (Joint,), attrs)(), CNC).checks if c.name.startswith("screw_fits")]
    return c


def test_a_screw_short_of_2d_in_tapped_aluminium_warns_naming_the_length_that_engages_it():
    c = _fit(length=8)  # 2mm engaged past the 6mm plate: over 1·d? no: under it fails; 10 engages 4mm
    assert not c.passed
    c = _fit(length=10)
    assert c.passed and c.warns == "short-engagement", c.message
    assert "; short-engagement: 4.0mm engaged is under 2·d (6mm) in aluminium (Nord-Lock, thread engagement in a " \
           "tapped hole" in c.message and "an M3x12 engages 6.0mm" in c.message, c.message


def test_2d_engaged_or_a_steel_part_passes_clean():
    assert _fit(length=12).warns is None
    assert _fit(length=10, block_material="steel").warns is None


def test_a_screw_engages_the_thread_not_the_drill():
    """An M3x16 engages 10mm past the plate: in an 8mm thread drilled 9.5mm deep it bottoms out at the thread's end."""
    c = _fit(length=16, depth=9.5, thread=8.0)
    assert not c.passed and "deeper than the 8mm thread of the 9.5mm tapped hole: it bottoms out" in c.message, \
        c.message
    assert _fit(length=14, depth=9.5, thread=8.0).passed  # 8mm engaged, at the thread's end
````

Modify `tests/core/test_m2d_allow.py`:

````diff
@@ -240,7 +240,9 @@ def test_the_scopable_codes_are_the_lints_that_flag():
     assert set(SCOPABLE) <= set(ALLOWABLE)
     assert set(SCOPABLE) == {"thin-wall", "potential-overhang", "unused-port", "port-obstructed", "load-on-brace",
                              "load-across-layers", "opening-too-small", "load-unsupported",
-                             "load-unstated", "internal-void"}
+                             "load-unstated", "internal-void",
+                             # R2 Task 10: the CNC lints flag their feature's faces
+                             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread"}
 
 
 def test_an_allow_on_a_ports_own_face_covers_port_obstructed():
````

Modify `tests/kernel/test_m2d_lints.py`:

````diff
@@ -425,7 +425,9 @@ def test_each_registered_lint_matches_its_implementation():
     assert set(LINTS) == set(IMPLEMENTED)
     assert {"port-obstructed", "load-on-brace", "load-across-layers", "opening-too-small", "thin-wall",
             "potential-overhang", "exceeds-build-volume", "unused-port", "load-unsupported",
-            "load-unstated", "internal-void", "load-path"} == set(LINTS)  # load-path: the mech kit's (D1 Task 7)
+            "load-unstated", "internal-void", "load-path",  # load-path: the mech kit's (D1 Task 7)
+            # R2 Task 10: the CNC lints from features
+            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread"} == set(LINTS)
     for code, info in LINTS.items():
         assert info.code == code
         body = tuple(kind for kind, process in PROCESSES.items() if code in process.lints)
````

Modify `tests/test_m2d_help_lints.py`:

````diff
@@ -10,7 +10,9 @@ from aicad.lints import LINTS, lints_text
 # proof loop), internal-void (the final review) and the mech kit's load-path (D1 Task 7)
 EIGHT = ("thin-wall", "potential-overhang", "exceeds-build-volume", "unused-port", "port-obstructed",
          "load-on-brace", "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated",
-         "internal-void", "load-path")
+         "internal-void", "load-path",
+         # R2 Task 10: the CNC lints from features
+         "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
 
 
 def test_aicad_help_lints_prints_the_registry(capsys):
````

Modify `tests/test_meta.py`:

````diff
@@ -74,7 +74,7 @@ PURE = ("aicad.errors", "aicad.diagnostics", "aicad.checks", "aicad.profile", "a
         "aicad.mcp_server", "aicad.reference", "aicad.guides", "aicad.prompts", "aicad.kits", "aicad.lints",
         "aicad._dirs", "aicad.skills", "aicad.compare", "aicad.trace", "aicad.timing", "aicad.verdicts", "aicad.thread",
         "aicad.parts", "aicad.access", "aicad.help_pages", "aicad.structure", "aicad.help_names",
-        "aicad.help_find")
+        "aicad.help_find", "aicad.cnc_rules")
 PURE_MODULES = [(name, path) for name, path in _modules() if any(name == p or name.startswith(p + ".") for p in PURE)]
````

Modify `tests/test_profile.py`:

````diff
@@ -364,7 +364,9 @@ def test_processes_are_a_closed_set():
     assert set(PROCESSES) == {"fdm", "sls", "cnc", "none"}
     assert PROCESSES["fdm"].settings == "fdm"
     assert PROCESSES["fdm"].lints == ("thin-wall", "potential-overhang", "exceeds-build-volume")
-    assert PROCESSES["sls"].lints == PROCESSES["cnc"].lints == PROCESSES["none"].lints == ()
+    assert PROCESSES["sls"].lints == PROCESSES["none"].lints == ()
+    # R2 Task 10: the CNC lints from features
+    assert PROCESSES["cnc"].lints == ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
 
 
 def test_default_profile_declares_no_process_and_no_material():
````

Modify `tests/test_router.py`:

````diff
@@ -32,18 +32,22 @@ def _input(check, name):
     return i
 
 
-ALLOWED = ("chain-separator", "stiffness-straddles")
+ALLOWED = ("chain-separator", "stiffness-straddles", "short-engagement")
 
 
 def test_it_builds_clean(router):
     """W1 Task 9: its one warning, chain-separator, is allowed (series 08's separators are unpublished). W1 Task 9b
     (its review's minor 6): that one, no other suppressed warning. R2 Task 8: and the tip's straddles, with their reason
-    (X's band straddles on the feet and the plates' band; the aluminium point's play is the nut's)."""
+    (X's band straddles on the feet and the plates' band; the aluminium point's play is the nut's). R2 Task 10:
+    and short-engagement, the plates' screws under 2·d in tapped 6061, allowed with its reason (the BK10's and
+    BF10's M6 engage 2·d)."""
     assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")
                               and not (d.code in ALLOWED and d.suppressed_reason)], \
         [d.message for d in router.diagnostics if d.level != "info"]
     assert all(c.passed and c.warns in (None, *ALLOWED) for c in router.checks), \
         [c.message for c in router.checks if not c.passed or c.warns]
+    supports = [c for c in router.checks if c.name.startswith("screw_fits(M6x40)")]
+    assert len(supports) == 6 and all(c.passed and c.warns is None for c in supports), [c.message for c in supports]
 
 
 def test_its_axes_are_one_class_placed_three_times(router):
@@ -376,8 +380,12 @@ def test_the_chains_moving_end_stands_on_its_riser(router):
         box.message, box.message
     assert "riser holds chain's moving bracket" in own.message, own.message
     fits = [c.message for c in _checks(router, "screw_fits") if c.path == "router.x"]
-    assert "M4x12 engages 6.0mm in the 8mm tapped hole (needs 4mm), coaxial within 0.00mm" in fits, fits  # the riser
-    assert "M4x20 engages 8.0mm in the 10mm tapped hole (needs 4mm), coaxial within 0.00mm" in fits, fits  # the mast
+    # R2 Task 10: each tap drilled 0.5·D past its thread (cnc-tap-depth); the riser's under 2·d warns (allowed)
+    assert any(f.startswith("M4x12 engages 6.0mm in the 8mm thread of the 10mm tapped hole (needs 4mm), coaxial "
+                            "within 0.00mm; short-engagement: 6.0mm engaged is under 2·d (8mm)") for f in fits), \
+        fits  # the riser
+    assert "M4x20 engages 8.0mm in the 10mm thread of the 12mm tapped hole (needs 4mm), coaxial within 0.00mm" in \
+        fits, fits  # the mast
 
 
 def test_every_cable_starts_and_ends_on_material(router):
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/kernel/test_r2_cnc_features.py tests/kernel/test_m2d_lints.py tests/test_m2d_help_lints.py tests/core/test_m2d_allow.py tests/test_profile.py tests/test_meta.py -q -p no:randomly`. Expected: 18 of `test_r2_cnc_features.py`'s 23 fail (no `cnc-*` diagnostic is made; `Profile(cnc_shop=)`, `[cnc]` keys and `hole.tapped(thread_length=)` are refused or unknown; `ALLOWABLE_ERRORS` cannot be imported; `screw_fits` into 6061 under 2·d passes with no warning), and the pinned sets in `test_m2d_lints.py`, `test_m2d_help_lints.py`, `test_m2d_allow.py`, `test_profile.py` miss the four codes; `test_meta.py` cannot find `aicad.cnc_rules`.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -564,6 +564,10 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `uncacheable-part` (info): a part could not be cached because a param, external attribute or class data attribute changed in place after it was recorded, or because a param, external or class data attribute is not plain data (the message names it) (§5.3)
 - `printed-thread-small` (warning, allowable, **fdm parts only**) *(G2a Task 4)*: a metric M5 thread printed (a `Thread` or a modelled `hole.tapped`): it prints, but M6 and up print reliably; at the feature's line. Not scopable: `allow("printed-thread-small", reason=...)` accepts it for the part.
 - `load-path` (info, allowable, every process; origin `kits.mech`) *(D1 Task 7)*: an `aicad.parts.FlangeNut` jointed by its `flange` port whose flange face, as placed, looks down (its n within 45deg of the assembly's -z): the part on the joint's other end hangs from the nut's screws, in tension. `asm.nut.flange faces down: carriage hangs from the nut's screws, in tension; put the flange under the carriage so the load bears on it (turn the nut over, its body up through carriage)`. At the port's path and the joint's line; flags the joint's two ports (not scopable: `allow("load-path", reason=...)` accepts it for the part).
+- `cnc-hole-depth` (info, warning or error, allowable, **cnc parts only**; R2): a drilled hole's depth below its seat over its bore's diameter, read on the body (a blind hole's floor, a through hole's material beside its bore): 4 to 10 x an info (Hubs' typical), past 10 x a warning, past 40 x an error (Hubs' feasible); `[cnc] shop = "self"` (or a part's `shop = "self"`) errs past 4 x. Per `Holes` feature, its worst hole and the count; flags the feature's faces (`allow("cnc-hole-depth", on=self.taps, reason=...)`). An error fails the build until allowed (`ALLOWABLE_ERRORS`).
+- `cnc-small-hole` (warning, allowable, cnc parts; R2): a bore under Hubs' recommended 2.5mm (a tapped hole's tap drill); no feasible line published; an error under shop "self".
+- `cnc-tap-depth` (warning, allowable, cnc parts; R2): a blind tapped hole drilled less than 0.5·D past its thread (Hubs), the thread its `hole.tapped(..., thread_length=)` or else the hole's whole depth ("drilled to its thread's end"), naming the drill depth for its thread; an error under shop "self".
+- `cnc-thread` (info, allowable, cnc parts; R2): a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible).
 - `belt-mesh` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a loaded pulley with 3 to 5 teeth in mesh (Gates derates it x0.8, 0.6, 0.4: LP&P pp. 68, 104) or wrapped under 60deg (p. 68). The check passes; the build adds the warning with the check's message, at its line.
 - `belt-idler` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a smooth idler under Gates' size for its side, Ø25.4 on the belt's teeth, Ø12.7 on its back (Table 9: 'noise and belt wear may occur').
 - `belt-face` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a wrap's face under the belt's width + 1mm flanged or + 3mm unflanged (a pulley), or the belt's width (an idler) (Gates Table 23).
@@ -591,7 +595,7 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `clip-face` (warning, allowable: a passing `cables_ok` mount rule (W2)): an adhesive clip on a printed face that is not printed on the bed (3M: the tape does not flow into gaps).
 - `clip-adhesive` (warning, allowable: a passing `cables_ok` adhesive rule (W2)): an adhesive mount outside its adhesive's own temperature window, on a surface no source tests, past 3M's 57cm²-per-kg rule (a proxy), or at the top of a vertical span (FAA 11-146).
 - `clip-printed` (warning, allowable: a passing `cables_ok` mount rule (W2)): a printed mount whose retention is untested: a push mount's hole across the print, an edge clip on a printed flange, a tie slot's bridge under its legs' need.
-- `short-engagement` (warning, allowable: a passing `cables_ok` mount rule (W2)): a clip's screw engaged under 2·d in aluminium (Nord-Lock), over the repo's 1·d.
+- `short-engagement` (warning, allowable: a passing `cables_ok` mount rule (W2), or a passing `screw_fits` into a tapped hole of an aluminium part (R2)): a screw engaged under 2·d in aluminium (Nord-Lock), over the repo's 1·d; `screw_fits` names the stock length that engages 2·d, or a deeper tap.
 - `cable-moving-span` (warning, allowable: a passing `cables_ok` span rule (W2)): a free span across a motion over 300mm at its longest (one automotive article: typical): a clip on the moving part, or a chain.
 - `cable-unfixed` (warning, allowable: a passing `cables_ok` span rule (W2)): a moving span ending at a bare port, which declares no fixing (igus fixes a cable within 10-30·d of where its bending stops): a catalogue clip there.
 - `cable-lead-in` (warning, allowable: a passing `cables_ok` lead_in rule (W2)): a cable's first clip nearer its terminal than NASA-STD-8739.4A's first harness tie (25, 51 or 76mm by bundle).
````

Modify `examples/router/lib/router_parts.py`:

````diff
@@ -6,7 +6,7 @@ from aicad import *
 from aicad import hole
 from aicad.parts import C3D_201, FERRULE_05, FERRULE_15, JST_XH, MKS_DLC32, collet, drag_chain, stickout
 
-from lib.stage import CARRIAGE_TOP, TOP, Plate
+from lib.stage import CARRIAGE_TOP, TOP, Plate, tap
 
 GRID = [-125 * mm, -75 * mm, -25 * mm, 25 * mm, 75 * mm, 125 * mm]   # the table's M6 tapped grid, 50mm pitch
 FIX = 160 * mm                                                       # the spoilboard's four M5 screws, in its margin
@@ -29,8 +29,8 @@ class Table(Plate):
     def build(self):
         super().build()
         self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
-        self.grid = Holes(hole.tapped(M6), 8 * mm, at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
-        self.fix = Holes(hole.tapped(M5), 10 * mm,
+        self.grid = Holes(*tap(M6, 8 * mm), at=[xyz(x=x, y=y) for x in GRID for y in GRID]).through(self.plane)
+        self.fix = Holes(*tap(M5, 10 * mm),
                          at=[xyz(x=sx * FIX, y=sy * FIX) for sx in (-1, 1) for sy in (-1, 1)]).through(self.plane)
 
 
@@ -78,7 +78,7 @@ class ZPlate(Plate):
         self.groove = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=BORE_Z)]).through(self.saddle_frame)
         self.cap_plane = Datum.frame(at=(0 * mm, 0 * mm, BORE_Z), normal="+z")
         for tag, sx in (("a", -1), ("b", 1)):
-            setattr(self, f"cap_taps_{tag}", Holes(hole.tapped(M5), 20 * mm,
+            setattr(self, f"cap_taps_{tag}", Holes(*tap(M5, 20 * mm),
                                                   at=[xyz(x=cx + sx * CAP_X, y=-CLAMP_Y),
                                                       xyz(x=cx + sx * CAP_X, y=CLAMP_Y)]).through(self.cap_plane))
         self.port("saddle", self.saddle_frame)
@@ -105,13 +105,13 @@ class XPlate(Plate):
     def build(self):
         super().build()
         self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
-        self.z_taps = Holes(hole.tapped(M5), 9 * mm,
+        self.z_taps = Holes(*tap(M5, 9 * mm),
                             at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                             ).through(self.plane)
         self.back = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
-        self.riser_taps = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=x, y=RISER_TAPS_Y) for x in RISER_TAPS_X]
+        self.riser_taps = Holes(*tap(M4, 8 * mm), at=[xyz(x=x, y=RISER_TAPS_Y) for x in RISER_TAPS_X]
                                 ).through(self.back)
-        self.mast_taps = Holes(hole.tapped(M4), 10 * mm, at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)
+        self.mast_taps = Holes(*tap(M4, 10 * mm), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)
 
 
 CHAIN_SPEC = "IGUS_08_30_R48"  # X's chain: R48 for the spindle cable's 5 x 9mm, 30mm wide for both cables
@@ -195,7 +195,7 @@ class Upright(Part):
                                 at=[xyz(y=y, z=self.axis_z + dz) for y in (144 * mm, 164 * mm)
                                     for dz in (-46 * mm, 46 * mm)]).through(self.face)
         for tag, y in zip("ab", BRACKET_Y):
-            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
+            setattr(self, f"bracket_taps_{tag}", Holes(*tap(M5, 12 * mm),
                                                       at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                       ).through(self.face))
````

Modify `examples/router/lib/stage.py`:

````diff
@@ -48,6 +48,19 @@ MOTOR_FACE = 59.7 * mm      # the motor's flange face past the BK10's centre (me
 SET_SCREW = 11.45 * mm      # the coupler's motor-side clamp screw short of the motor's face (measured): inside the
                             # motor plate's first millimetre, so the plate has a Ø8 channel down to it from its top
 MOTOR = nema_motor.face(23)  # the NEMA 23's face: its 38.1mm pilot, its four holes on a 47.14mm square
+SUPPORT_THREAD = 13 * mm     # R2: the BK10's and BF10's M6 thread in the floor: an M6x40 engages 12.5mm, over 2·d
+# R2: screw_fits into tapped 6061 warns under 2·d (Nord-Lock's full-strength figure in aluminium)
+SHORT_ENGAGEMENT = ("the plates' screws locate and clamp, their loads a few N (R2's joint checks price them); each "
+                    "engages at least 1.1·d, over aicad's 1·d (Nord-Lock's steel figure); Nord-Lock's 2·d, full "
+                    "strength in aluminium, is kept where the thrust runs: the BK10's and BF10's M6 (an M6x40 in a "
+                    "13mm thread)")
+
+
+def tap(screw, thread):
+    """R2 (the cnc-tap-depth lint): `(spec, depth)` for `Holes(*tap(M3, 8 * mm), at=...)`: a tapped hole whose drill
+    runs 0.5·D past its `thread` (Hubs' relief below a blind tap; through, where the wall is thinner than that), the
+    thread the screw engages."""
+    return hole.tapped(screw, thread_length=thread), thread + screw.d * 0.5
 
 
 class Bed(Part):
@@ -83,23 +96,23 @@ class Bed(Part):
             [Pose(cx, self.rail_y, -TRENCH_DEPTH), Pose(cx, -self.rail_y, -TRENCH_DEPTH)])
         self.rail_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
         xs = [h - self.rail_len / 2 for h in MGN12.holes(self.rail_len)]
-        self.taps_a = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=self.rail_y) for x in xs]).through(self.rail_plane)
-        self.taps_b = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x, y=-self.rail_y) for x in xs]).through(self.rail_plane)
+        self.taps_a = Holes(*tap(M3, 8 * mm), at=[xyz(x=x, y=self.rail_y) for x in xs]).through(self.rail_plane)
+        self.taps_b = Holes(*tap(M3, 8 * mm), at=[xyz(x=x, y=-self.rail_y) for x in xs]).through(self.rail_plane)
         # the supports' M6 taps: the BK10's four (46 across, 13 along), the BF10's two (46 across): THK's P and C1
         self.floor_plane = Datum.frame(at=(0 * mm, 0 * mm, -TRENCH_DEPTH), normal="+z")
         across, along = BK.pitch / 2, BK.pitch_along / 2
-        self.bk_taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=self.bk_x + sx * along, y=sy * across)
+        self.bk_taps = Holes(*tap(M6, SUPPORT_THREAD), at=[xyz(x=self.bk_x + sx * along, y=sy * across)
                                                             for sx in (-1, 1) for sy in (-1, 1)]
                              ).through(self.floor_plane)
-        self.bf_taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=self.bf_x, y=sy * BF.pitch / 2)
+        self.bf_taps = Holes(*tap(M6, SUPPORT_THREAD), at=[xyz(x=self.bf_x, y=sy * BF.pitch / 2)
                                                             for sy in (-1, 1)]).through(self.floor_plane)
         self.end_plane = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="+x")
         pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
               [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
-        self.end_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.end_plane)
+        self.end_taps = Holes(*tap(M5, 12 * mm), at=pts).through(self.end_plane)
         if self.with_left > 0 * mm:
             self.left_plane = Datum.frame(at=(self.x0, 0 * mm, 0 * mm), normal="-x")
-            self.left_taps = Holes(hole.tapped(M5), 12 * mm, at=pts).through(self.left_plane)
+            self.left_taps = Holes(*tap(M5, 12 * mm), at=pts).through(self.left_plane)
         xs_m = [x for x in (self.mount_x, self.mount_x2) if x > 0 * mm]
         if xs_m:
             self.mount_taps = Holes(hole.clearance(M5, seat="counterbore", recess=MOUNT_RECESS),
@@ -131,7 +144,7 @@ class Plate(Part):
             setattr(self, f"cscrews{i}", Holes(hole.clearance(M3, seat="counterbore"), at=pts).through(self.slab.top))
         self.flange_face = Datum.frame(at=(-BOSS_X / 2, 0 * mm, AXIS_Z), normal="-x")
         # the nut's six holes as its joint lays them: its flats' axis (u) across the travel, +y
-        self.flange_taps = Holes(hole.tapped(M4), 12 * mm, at=[xyz(y=u, z=AXIS_Z + v) for u, v in NUT.pattern()]
+        self.flange_taps = Holes(*tap(M4, 12 * mm), at=[xyz(y=u, z=AXIS_Z + v) for u, v in NUT.pattern()]
                                  ).through(self.flange_face)
         self.nut_bore = Holes(hole.bore(NUT_BORE, fit="slide"), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.flange_face)
         self.port("flange_seat", self.flange_face)
@@ -175,10 +188,10 @@ class MotorPlate(Part):
               [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
         self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"), at=pts).through(self.motor_face)
         if self.tap_y != 0 * mm:
-            self.bracket_taps_a = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm),
+            self.bracket_taps_a = Holes(*tap(M5, 12 * mm), at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm),
                                                                        xyz(y=self.tap_y, z=self.tap_za + 12 * mm)]
                                         ).through(self.motor_face)
-            self.bracket_taps_b = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm),
+            self.bracket_taps_b = Holes(*tap(M5, 12 * mm), at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm),
                                                                        xyz(y=self.tap_y, z=self.tap_zb + 12 * mm)]
                                         ).through(self.motor_face)
         if self.slot_x != 0 * mm:
@@ -251,6 +264,7 @@ class Stage(Assembly):
     motor_turn = 0 * deg  # W1: the motor turned about its shaft, its lead's exit with it
 
     def build(self):
+        self.allow("short-engagement", reason=SHORT_ENGAGEMENT)
         lay = self.layout()
         self.bed = self.make_bed(lay)
         self.mplate = self.make_motor_plate(lay)
@@ -292,8 +306,8 @@ class Stage(Assembly):
             # R2: the 16 M3 under the plate are driven before what it carries goes on (its build state, verified)
             yield reach(getattr(self.plate, f"cscrews{i}"), without=off, out=out, at=at)
         yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)  # the nut's six
-        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)        # Ø6.6 under Ø10.8 x 5
-        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
+        yield screw_fits(M6, 40 * mm, through=self.bk.holes, into=self.bed.bk_taps)        # Ø6.6 under Ø10.8 x 5
+        yield screw_fits(M6, 40 * mm, through=self.bf.holes, into=self.bed.bf_taps)
         yield screw_fits(M4, 12 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)  # Ø5.0: M4
         yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
         ends = any_of([self.slide.to(p) for p in (-self.stroke / 2, 0 * mm, self.stroke / 2)])
````

Modify `examples/router/parts/router.py`:

````diff
@@ -101,8 +101,8 @@ spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x1
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (332 checks; three warnings, each allowed: chain-separator, and tip_ok's two stiffness-straddles). turns over the three axes, each pair along each
-slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
+What it passes (332 checks; its warnings allowed, each saying why: chain-separator, tip_ok's two
+stiffness-straddles and short-engagement). turns over the three axes, each pair along each slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
 motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
 beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
 once), the cables re-solved with it, the spindle's (which X and Z both move) proved apart over their whole box,
@@ -174,6 +174,12 @@ in X's axes, 145mm), Z's under its two caps and the spindle (each cap's two M5,
 lifted out of its cradle along +z with the cutter in its collet). Only the caps stand over Z's screws (each group's
 failing reach offered without=[self.cap_a] alone), but they and the spindle go on after the screws in the build.
 
+Machinability (R2, the CNC lints). Every tapped hole is drilled 0.5·D past its thread (Hubs, the cnc-tap-depth lint:
+lib/stage.py's `tap`), through where the plate is thinner than that; the BK10's and BF10's M6 run an M6x40 12.5mm into
+a 13mm thread, 2·d (Nord-Lock's full strength in aluminium), where the thrust runs; the plates' other screws engage
+1.1·d at the least, under 2·d, and short-engagement is allowed, saying why. The taps under M6 are infos (Hubs
+recommends M6).
+
 Not checked (R2): the feet's M6 studs (a stud has no hole for screw_fits).
 """
 from aicad import *
@@ -185,7 +191,7 @@ from aicad.parts import (C3D_201, JST_XH, ONSRUD_63_620, Board, Cable, Clip, Dra
 from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN, CHAIN_SPEC, COLLET, CONTROLLER, RISER_TAPS_Y, SPOIL_T,
                               CableMast, ChainRiser, ClampCap, ControllerTray, FootBracket, Spoilboard, Table, Upright,
                               XPlate, ZPlate, cradle_x)
-from lib.stage import BK_SETBACK, CARRIAGE_TOP, DEPTH, MOTOR_FACE, TOP, Bed, MotorPlate, Stage
+from lib.stage import BK_SETBACK, CARRIAGE_TOP, DEPTH, MOTOR_FACE, SHORT_ENGAGEMENT, TOP, Bed, MotorPlate, Stage, tap
 
 CUT = 30 * N                       # the cut each axis is driven against (stated: see the docstring)
 NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (measure yours)
@@ -427,20 +433,20 @@ class Base(Part):
         # edge and Y's bed (y -250) on X's run
         self.tab = Box(TAB[0], TAB[1], 12 * mm).at(X_C1, BASE_Y0 - TAB[1] / 2, -12 * mm)
         self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
-        self.y_taps = Holes(hole.tapped(M5), 10 * mm,
+        self.y_taps = Holes(*tap(M5, 10 * mm),
                             at=[xyz(x=sx * 60 * mm, y=sy * y) for y in Y_MOUNTS for sx in (-1, 1) for sy in (-1, 1)]
                             ).through(self.top)
         for tag, x in (("r", UP_R + 26 * mm), ("l", UP_L - 26 * mm)):
             for i, y in enumerate(BRACKET_Y):
-                setattr(self, f"bracket_taps_{tag}{i}", Holes(hole.tapped(M5), 10 * mm,
+                setattr(self, f"bracket_taps_{tag}{i}", Holes(*tap(M5, 10 * mm),
                                                              at=[xyz(x=x, y=y - 12 * mm), xyz(x=x, y=y + 12 * mm)]
                                                              ).through(self.top))
         tx, ty = TRAY_AT
-        self.tray_taps = Holes(hole.tapped(M4), 8 * mm,
+        self.tray_taps = Holes(*tap(M4, 8 * mm),
                                at=[xyz(x=tx + sx * 42 * mm, y=ty + sy * 55 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                                ).through(self.top)
         self.under = Datum.frame(at=(0 * mm, 0 * mm, -12 * mm), normal="-z")
-        self.foot_taps = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=x, y=y) for x, y in FEET]).through(self.under)
+        self.foot_taps = Holes(*tap(M6, 10 * mm), at=[xyz(x=x, y=y) for x, y in FEET]).through(self.under)
         for name, (at, n) in BASE_JOINS.items():
             setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
             self.port(name, getattr(self, f"{name}_frame"), hardware=JST_XH)
@@ -523,6 +529,7 @@ class Router(Assembly):
                    "point's play is the nut's 50µm, which the firmware's backlash compensation takes out")
         self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's 12mm bound "
                    "holds any of them")
+        self.allow("short-engagement", reason=SHORT_ENGAGEMENT)
 
     def checks(self):
         x, y, z = self.x.travel, self.y.travel, self.x.ztravel
````

Modify `src/aicad/_build.py`:

````diff
@@ -42,8 +42,8 @@ from pathlib import Path
 from aicad.checks import CheckFilter, CheckResult, Partial, slowest_of
 from aicad.core.graph import ModelError, Ref
 from aicad.core.part import Part, Port, _overrides, _stage, allow_covers, same_target, source_of
-from aicad.diagnostics import (ALLOWABLE, ERROR, INFO, SCHEMA, WARNING, Diagnostic, display_source, format_result,
-                               sort_diagnostics)
+from aicad.diagnostics import (ALLOWABLE, ALLOWABLE_ERRORS, ERROR, INFO, SCHEMA, WARNING, Diagnostic, display_source,
+                               format_result, sort_diagnostics)
 from aicad.errors import _PACKAGE, AicadError
 from aicad import skills as _skills
 from aicad import verdicts
@@ -1113,7 +1113,7 @@ def _apply_allows(root: Part, diagnostics: list[Diagnostic], *, report_unused: b
     used_scoped: set[int] = set()
 
     def reason_for(d: Diagnostic) -> str | None:
-        if d.level == ERROR or d.code not in ALLOWABLE:
+        if d.code not in ALLOWABLE or (d.level == ERROR and d.code not in ALLOWABLE_ERRORS):  # R2: a CNC lint's error
             return None
         if d.flags:
             for i, (_, a) in enumerate(scoped):
````

Create `src/aicad/cnc_rules.py`:

````python
"""The machining rules R2's CNC lints read (R2 spec §6), each number on its source, and the arithmetic that grades a
reading: two thresholds per rule where a source gives two (below "recommended" warns, below "feasible" errors), one
where it gives one. `[cnc] shop` ("send-out", the default) or a part's own `shop = "self"` (the spoilboard, cut on the
machine as its first job): "self" makes the recommended line the error line, because a hobby router is one to two
orders less stiff than a VMC (the research); an info stays an info.

Wood and MDF read the plastics column (labelled assumed: the research gives metal and plastic only).

Pure Python: never imports OCP or `aicad.kernel`. The kernel reads the geometry (`aicad.kernel.cnc_lints`)."""
from aicad.cards._core import Source, sourced
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.structure.data import Factor

HUBS = Source("Hubs (Protolabs Network), CNC machining design guide",
              "recommended and feasible values: hole depth 4 x nominal diameter (typical 10 x, feasible 40 x); hole "
              "diameter 2.5mm (0.05mm feasible by micro-machining); threads M6 or larger (M1 feasible); walls 0.8mm "
              "in metal (0.5 feasible), 1.5mm in plastic (1.0 feasible); cavity depth 4 x its width; internal "
              "vertical corner radius at least a third of the cavity's depth", "public",
              url="https://hubs.com/knowledge-base/how-design-parts-cnc-machining")
HUBS_COST = Source("Hubs, reducing CNC machining costs: 13 design tips",
                   "unthreaded length at the bottom of a blind hole at least half its diameter; a corner radius "
                   "slightly larger than the cutter's (a 12mm cavity: an 8mm tool, a 5mm radius); stock at least 3mm "
                   "larger than the part in every dimension", "public",
                   url="https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/")
SELF_SHOP = Source("aicad's R2 research (Router stiffness and machining rules)",
                   "a hobby router is one to two orders of magnitude less stiff than a VMC (0.03 to 2.5 N/µm "
                   "measured), so when it machines its own parts the recommended column is its limit", "typical",
                   note="a design choice on the research's advice: [cnc] shop = \"self\" (or a part's shop = \"self\") "
                        "makes the recommended line the error line")
PLASTIC_FOR_WOOD = Source("aicad's reading of Hubs for wood and MDF", "the plastics column", "typical",
                          note="assumed: the research gives metal and plastic only")

HOLE_DEPTH = Factor(4.0, HUBS)  # x the hole's diameter: recommended
HOLE_DEPTH_TYPICAL = Factor(10.0, HUBS)  # x: typical
HOLE_DEPTH_MAX = Factor(40.0, HUBS)  # x: feasible
SMALL_HOLE = sourced(2.5 * mm, HUBS)  # recommended; no feasible line published (0.05mm by micro-machining)
TAP_RELIEF = Factor(0.5, HUBS_COST)  # x the thread's diameter, unthreaded below a blind tapped hole's thread
THREAD_MIN = sourced(6 * mm, HUBS)  # M6 recommended: an info below it (M1 feasible)

SHOPS = ("send-out", "self")
METALS = ("aluminium", "steel", "stainless", "brass")
WOODS = ("pine", "oak", "plywood", "mdf", "hdf", "hardboard")


class CncError(AicadError):
    """A `[cnc]` setting or a part's `shop` that is not one aicad knows (`bad-profile`)."""

    code = "bad-profile"


def shop_text(value) -> str:
    return repr(value) if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"


def check_shop(value, where: str, source: str | None = None, path: str | None = None) -> str:
    """`value` as a shop ("send-out" or "self"), else `bad-profile` naming `where`."""
    if not isinstance(value, str) or value not in SHOPS:
        raise CncError(f"{where} is \"send-out\" (a job shop: Hubs' feasible column is the error line) or \"self\" "
                       f"(the machine cuts it: the recommended column is), got {shop_text(value)}", source=source,
                       path=path)
    return value


def material_column(material: str | None) -> tuple[str, bool]:
    """`(column, assumed)`: "metal" for a metal, else "plastic" (wood and MDF too, `assumed` True)."""
    name = material or ""
    if name.startswith(METALS):
        return "metal", False
    return "plastic", name in WOODS


def graded(fails_recommended: bool, fails_feasible: bool, shop: str) -> str | None:
    """The level of a reading: "error" past the feasible line (or, for a shop of "self", past the recommended one),
    "warning" past the recommended line, None within it."""
    if fails_feasible or (fails_recommended and shop == "self"):
        return "error"
    return "warning" if fails_recommended else None


def hole_depth_level(ratio: float, shop: str) -> str | None:
    """A drilled hole's depth over its diameter (Hubs): within 4 x nothing; 4 to 10 x an info (its "typical"); past
    10 x a warning; past 40 x an error. A shop of "self" errs past 4 x (Decision: the spec's "warns > 4 x (info past
    10 x)" read as a gradient, the recommended 4 x the self shop's limit)."""
    if ratio > HOLE_DEPTH_MAX.value + 1e-9 or (shop == "self" and ratio > HOLE_DEPTH.value + 1e-9):
        return "error"
    if ratio > HOLE_DEPTH_TYPICAL.value + 1e-9:
        return "warning"
    if ratio > HOLE_DEPTH.value + 1e-9:
        return "info"
    return None


def tap_relief_needed(d: float) -> float:
    """mm: the unthreaded length a blind tapped hole of thread diameter `d` needs below its thread (Hubs: 0.5·D)."""
    return TAP_RELIEF.value * d
````

Modify `src/aicad/core/features.py`:

````diff
@@ -182,6 +182,11 @@ class Holes(Feature):
                     raise HoleError(f"Holes depth {depth} is no deeper than {diameter}'s seat "
                                     f"({diameter.seat_length}): depth= is the whole hole's, seat included",
                                     source=src)
+                thread = getattr(diameter, "thread_length", None)  # R2: a tapped hole's thread within its depth
+                if thread is not None and thread.value > given + 1e-9:
+                    raise HoleError(f"{diameter}'s thread ({thread}) is longer than the hole ({depth}): drill it at "
+                                    f"least as deep as its thread, deeper by 0.5·D for a blind tap (Hubs)",
+                                    source=src)
                 self.depth = given
             else:
                 self.depth = None if diameter.depth is None else diameter.depth.value
````

Modify `src/aicad/core/part.py`:

````diff
@@ -1492,7 +1492,9 @@ class Part(Node):
         descendants, e.g. `self.allow("potential-overhang", reason="printed
         on its side")`. Matching diagnostics keep their level but carry the
         reason and do not fail the build. A reason is required. Only the
-        lints (`ALLOWABLE`) can be allowed: errors that stop the build cannot.
+        lints (`ALLOWABLE`) can be allowed: errors that stop the build cannot,
+        but a CNC lint's error can (R2: `ALLOWABLE_ERRORS`; it fails the build
+        until allowed).
         An allow that suppresses nothing in a build is reported there as an
         info `unused-allow` at this line.
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -76,12 +76,20 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              # R2: a passing tip_ok whose band straddles its target (the deciding terms named with their fixes), whose
              # play alone is over its allowance, whose first mode's upper bound is under 30Hz, a torqued face-to-face
              # joint past its decompression moment or its slip capacity (μ a placeholder: a warning until sourced)
-             "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips")
+             "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips",
+             # R2: the CNC lints from features (`kernel.cnc_lints`): a hole's depth, a small hole, a blind tap's relief,
+             # a thread under M6
+             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
 SCOPABLE = ("thin-wall", "potential-overhang", "unused-port", "port-obstructed", "load-on-brace",
-            "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated", "internal-void")
+            "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated", "internal-void",
+            # R2: the CNC lints, by the feature (and its faces) each flags
+            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+# R2 spec §6: the lints whose findings may be errors, which fail the build like a failed check until
+# `allow(code, on=, reason=)` silences them, naming why (every other error stops the build and cannot be allowed)
+ALLOWABLE_ERRORS = frozenset({"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth"})
 # Known error codes that stop the build (spec §4.2 plus the ones aicad adds),
 # named when `allow()` refuses one.
 STOPPING = frozenset({
````

Modify `src/aicad/hole/make.py`:

````diff
@@ -253,13 +253,16 @@ def clearance(screw: Bolt, fit: str = "normal", seat: str | None = None, recess:
                     recess=recess, call=call)
 
 
-def tapped(screw, modelled: bool | None = None) -> HoleSpec:
+def tapped(screw, modelled: bool | None = None, *, thread_length: Quantity | None = None) -> HoleSpec:
     """A threaded hole (M6a spec §1, G2a spec §2.2): `screw` a catalog `Bolt` or a `ThreadSpec`
     (`thread.metric("M10")`). On an FDM part its thread is modelled: the bore at the internal minor diameter plus
     `[fits] thread` a side, the groove cut along a true helix, 90deg countersinks at the open ends; below M5
     refused (`bad-thread`), M5 warned. On any other process it is cosmetic, the tap drill (d − P) with the thread
     as metadata, unless `modelled=True` (the basic profile, class 6H on the drawing). `modelled=False` on FDM is
-    refused (`bad-hole`): a print cannot take a tap drill."""
+    refused (`bad-hole`): a print cannot take a tap drill. R2: `thread_length` the thread's length from the mouth of a
+    blind hole drilled deeper (`Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm)`: Hubs' 0.5·D unthreaded below the
+    thread, which the `cnc-tap-depth` lint asks for); None: the thread runs the hole's whole depth. A screw engages
+    the thread only (`screw_fits`)."""
     from aicad.thread.spec import ThreadSpec
 
     source = caller_source()
@@ -276,9 +279,14 @@ def tapped(screw, modelled: bool | None = None) -> HoleSpec:
         spec, who, drill, thread = None, _name(item), tap_drill(item, "hole.tapped", source), designation(item)
         note = f"d {item.d} - pitch {mm_text(item.pitch.value)}"
     segment = Segment("circle", drill, None, allowance="none", label="tap drill", note=note)
-    call = f"hole.tapped({who}" + (f", modelled={modelled}" if modelled is not None else "") + ")"
+    if thread_length is not None:
+        thread_length = require(thread_length, "length", "hole.tapped thread_length", source)
+        if not thread_length.value > 0:
+            raise HoleError(f"hole.tapped thread_length must be positive, got {thread_length}", source=source)
+    call = (f"hole.tapped({who}" + (f", modelled={modelled}" if modelled is not None else "")
+            + (f", thread_length={_py(thread_length)}" if thread_length is not None else "") + ")")
     return HoleSpec("tapped", item, None, (segment,), thread=thread, sources=(TAP,), call=call, thread_spec=spec,
-                    modelled=modelled)
+                    modelled=modelled, thread_length=thread_length)
 
 
 def pilot(screw: Bolt, kind: str) -> HoleSpec:
````

Modify `src/aicad/hole/spec.py`:

````diff
@@ -155,6 +155,8 @@ class HoleSpec:
     clamp_length: Quantity | None = None
     along: str | None = None
     teeth_on: str | None = None
+    # R2: a tapped hole's thread length from its mouth (`hole.tapped(..., thread_length=)`), None: the hole's whole depth
+    thread_length: Quantity | None = None
 
     def __str__(self) -> str:
         return self.call or f"hole.{self.purpose}({self.item})"
````

Create `src/aicad/kernel/cnc_lints.py`:

````python
"""The CNC lints (R2 spec §6), on each `cnc` part's body as modelled (`local_body`), its findings graded by
`aicad.cnc_rules` (warn below Hubs' recommended line, error below its feasible one; a shop of "self" errs at the
recommended line): `PROCESSES["cnc"].lints` names them and `kernel.lint.BODY_LINTS` runs each, reading the part's
findings made once (`findings`).

**From features** (exact: aicad drilled every hole from its spec), per `Holes` feature, its worst hole named and the
count of its holes that fail:
- `cnc-hole-depth`: a drilled hole's depth below its seat over its bore's diameter, read on the body: a blind hole's
  floor down its axis, a through hole's material beside its bore (`_drilled`). Within 4 x nothing; 4 to 10 x an info
  (Hubs' "typical"); past 10 x a warning; past 40 x an error (`cnc_rules.hole_depth_level`);
- `cnc-small-hole`: a bore under 2.5mm (a tapped hole's tap drill), a warning (no feasible line published);
- `cnc-tap-depth`: a blind tapped hole whose drill runs less than 0.5·D past its thread (`hole.tapped(...,
  thread_length=)`; without it the thread runs the whole depth: "drilled to its thread's end"), a warning;
- `cnc-thread`: a tapped thread under M6, an info (Hubs recommends M6 or larger; M1 feasible).

Each finding points at the feature's line and flags its faces, so `allow(code, on=self.taps, reason=...)` scopes it;
an error finding fails the build until allowed (`aicad.diagnostics.ALLOWABLE_ERRORS`)."""
import math

from aicad import cnc_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic

FEATURE_CODES = ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
SIDE = 0.25  # mm: the beside-the-bore ray runs this far out from the bore's wall, in the material
SKIPPED = ("belt_clamp", "nut_trap", "panel")  # not round bores a drill makes: their pockets are milled
LEVELS = {"error": ERROR, "warning": WARNING, "info": INFO}


def findings(node, profile) -> list[Diagnostic]:
    """Every CNC finding on `node`'s body as modelled (local coordinates), made once per node and profile."""
    memo = node.__dict__.get("_cnc_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = feature_findings(node, profile)
    node.__dict__["_cnc_findings"] = (profile, found)
    return found


def _diag(level: str, code: str, part, message: str, source, faces, **kw) -> Diagnostic:
    return Diagnostic(LEVELS[level], code, part.path, message, source=source(*faces) if faces else part._source,
                      flags=source.flags(*faces) if faces and hasattr(source, "flags") else frozenset(), **kw)


def _feature_faces(table, feature) -> list:
    return [key.face for key, tags in table.items() if any(t.feature is feature for t in tags)]


def _drilled(rays, a, r: float, seat: float) -> tuple[float, bool, float] | None:
    """`(depth below the seat, blind, depth from the mouth)` of one hole (`a`, a `HoleAxis`, local): down its axis the
    first face a ray meets is a blind hole's floor when it lies within the material beside the bore (a ray `SIDE` out
    from the wall, from just under the seat); else the hole goes through that material, as deep as the side ray's
    run. None when no side ray starts in the material (a hole at an edge, or in a slot)."""
    run = None
    for k in range(4):
        angle = k * math.pi / 2
        start = a.at(seat + 1e-3, r + SIDE, angle)
        run = rays.run(start, a.direction)
        if run is not None:
            break
    if run is None:
        return None
    axis = rays.params(a.at(1e-3), a.direction)
    floor = axis[0] + 1e-3 if axis else None
    if floor is not None and floor <= seat + 1e-3 + run + 0.01:
        return floor - seat, True, floor
    return run + 1e-3, False, seat + 1e-3 + run


def feature_findings(node, profile) -> list[Diagnostic]:
    """The four feature lints over `node`'s `Holes` (see the module's docstring)."""
    from aicad.core.features import Holes
    from aicad.hole.checks import size_name
    from aicad.kernel.hole_checks import Rays, hole_axes
    from aicad.kernel.lint import _face_sources
    from aicad.process import shop_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if not holes or node.local_body is None:
        return []
    shop = shop_of(part, profile).value
    selfish = f" (shop \"self\": the recommended line is the error line, {rules.SELF_SHOP.title})" \
        if shop == "self" else ""
    table, source = node.local_body.table.faces, _face_sources(node)
    rays = Rays(node.local_body.shape)
    out = []
    for h in holes:
        spec = h.spec
        d = 2 * h.r if spec is None else spec.bore_d.value
        seat = 0.0 if spec is None else spec.seat_length.value
        faces = _feature_faces(table, h)
        read = []
        for a in hole_axes(node, h):
            got = _drilled(rays, a, d / 2, seat)
            if got is not None:
                read.append((a, *got))
        name = f"self.{h.name}"
        n = len(read)
        # cnc-hole-depth: the worst ratio
        if read:
            a, depth, blind, _ = max(read, key=lambda r: r[1])
            ratio = depth / d
            level = rules.hole_depth_level(ratio, shop)
            if level is not None:
                worse = sum(1 for r in read if rules.hole_depth_level(r[1] / d, shop) is not None)
                how = "blind" if blind else "through"
                out.append(_diag(level, "cnc-hole-depth", part,
                                 f"{h.path}: {_count(worse, n)} drilled {depth:.1f}mm deep ({how}) at Ø{d:g}mm, "
                                 f"{ratio:.1f} x its diameter ({rules.HUBS.title}: {rules.HOLE_DEPTH.value:g} x "
                                 f"recommended, {rules.HOLE_DEPTH_TYPICAL.value:g} x typical, "
                                 f"{rules.HOLE_DEPTH_MAX.value:g} x feasible){selfish}; fix: a shallower hole, a "
                                 f"larger diameter, or drill it from both faces; or allow('cnc-hole-depth', "
                                 f"on={name}, reason=...)", source, faces,
                                 measured=f"{ratio:.1f} x D", expected=f"<= {rules.HOLE_DEPTH.value:g} x D",
                                 location=a.point))
        # cnc-small-hole
        if d < rules.SMALL_HOLE.value - 1e-9:
            level = rules.graded(True, False, shop)
            out.append(_diag(level, "cnc-small-hole", part,
                             f"{h.path}: Ø{d:g}mm, under {rules.HUBS.title}'s recommended {rules.SMALL_HOLE} (no "
                             f"feasible line published){selfish}; fix: a larger hole, or allow('cnc-small-hole', "
                             f"on={name}, reason=...)", source, faces, measured=f"{d:g}mm",
                             expected=f">= {rules.SMALL_HOLE}", location=read[0][0].point if read else None))
        if spec is None or spec.purpose != "tapped":
            continue
        major = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
        thread_name = spec.thread or size_name(spec.item)
        # cnc-tap-depth: each blind tap's unthreaded length below its thread
        need = rules.tap_relief_needed(major)
        short = []
        for a, _, blind, total in read:
            if not blind:
                continue
            thread = spec.thread_length.value if spec.thread_length is not None else total
            relief = total - thread
            if relief < need - 1e-6:
                short.append((relief, a, total, thread))
        if short:
            relief, a, total, thread = min(short, key=lambda s: s[0])
            level = rules.graded(True, False, shop)
            ends = "drilled to its thread's end" if relief <= 1e-6 else f"{relief:.2f}mm unthreaded below its thread"
            deeper = thread + need
            out.append(_diag(level, "cnc-tap-depth", part,
                             f"{h.path}: {_count(len(short), n)} blind {thread_name}, {ends} ({total:.1f}mm drilled, "
                             f"{thread:.1f}mm of thread): {rules.HUBS_COST.title} asks {need:g}mm (0.5·D) below the "
                             f"thread{selfish}; fix: drill {deeper:g}mm deep for the {thread:g}mm thread, "
                             f"Holes(hole.tapped({size_name(spec.item)}, thread_length={thread:g}*mm), "
                             f"{deeper:g}*mm, ...), or a shorter thread (thread_length={total - need:g}*mm); or "
                             f"allow('cnc-tap-depth', on={name}, reason=...)", source, faces,
                             measured=f"{relief:.2f}mm", expected=f">= {need:g}mm", location=a.point))
        # cnc-thread: an info under M6
        if major < rules.THREAD_MIN.value - 1e-9:
            out.append(_diag("info", "cnc-thread", part,
                             f"{h.path}: {thread_name} tapped ({n} holes); {rules.HUBS.title} recommends "
                             f"M{rules.THREAD_MIN.value:g} or larger (M1 feasible): a small tap breaks more easily; "
                             f"an M{rules.THREAD_MIN.value:g} where the part allows it, or a thread insert",
                             source, faces, measured=thread_name, expected=f">= M{rules.THREAD_MIN.value:g}",
                             location=read[0][0].point if read else None))
    return out


def _count(k: int, n: int) -> str:
    return "its hole" if n == 1 else f"{k} of its {n} holes" if k != n else f"its {n} holes"


def feature_lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run
````

Modify `src/aicad/kernel/hole_checks.py`:

````diff
@@ -623,8 +623,12 @@ def _screw_fits(node: Built, decl, profile) -> Outcome:
     lo_q, why = min_engagement(into.spec)
     lo, hi, length = lo_q.value, into.depth, decl.length.value
     size, kind = size_name(decl.screw), into.spec.purpose
+    tl = getattr(into.spec, "thread_length", None)  # R2: a tapped hole's thread shorter than its drill
+    if tl is not None:
+        hi = tl.value
     expected = f"{lo:g}mm to {hi:g}mm" if hi is not None else Bound(">=", lo_q)
-    hole_text = f"the {hi:g}mm {kind} hole" if hi is not None else f"the {kind} hole"
+    hole_text = (f"the {hi:g}mm thread of the {into.depth:g}mm {kind} hole" if tl is not None and into.depth else
+                 f"the {hi:g}mm {kind} hole" if hi is not None else f"the {kind} hole")
     # R1 batch 8 (carry-over 14): a part whose thread is shorter than its tapped hole (a T-nut: its height, the hole
     # on to the slot's floor) says so; a screw engages only its thread, its tip in the rest
     worst, widest, grips = None, 0.0, []
@@ -655,10 +659,11 @@ def _screw_fits(node: Built, decl, profile) -> Outcome:
                 f"{engaged - thread:.1f}mm past it in {hole_text}" if thread is not None and engaged > thread + FIT_TOL
                 else f"{size}x{length:g} engages {engaged:.1f}mm in {hole_text}")
         floor = "; its tip at the hole's floor, no room past it" if hi is not None and hi - engaged <= FIT_TOL else ""
+        short = _short_in_aluminium(decl, profile, i_built, kind, threaded, max(g for g, _ in grips), hi)
         return _rated(decl, profile, Outcome(PASS, f"{said} (needs {lo:g}mm{_no_margin(threaded - lo)}{floor}), "
-                                                  f"coaxial within {widest:.2f}mm",
-                                             measured, expected, where), t_built, i_built, len(grips),
-                      min(g for g, _ in grips), threaded)
+                                                  f"coaxial within {widest:.2f}mm{short or ''}",
+                                             measured, expected, where, warns="short-engagement" if short else None),
+                      t_built, i_built, len(grips), min(g for g, _ in grips), threaded)
     uneven = max(grips)[0] - min(grips)[0] > FIT_TOL
     worst_pair = f" (worst: {pair})" if uneven else ""
     if thread is not None and thread < lo - FIT_TOL:  # batch 9: no length fixes a thread under the least engagement
@@ -677,6 +682,35 @@ def _screw_fits(node: Built, decl, profile) -> Outcome:
     return Outcome(FAIL, message, measured, expected, where)
 
 
+def _short_in_aluminium(decl, profile, i_built: Built, kind: str, threaded: float, grip: float,
+                        hi: float | None) -> str | None:
+    """R2 spec §6: the words of a passing fit into a tapped hole of an aluminium part that engages less than 2·d
+    (Nord-Lock's figure for full strength in aluminium, W2's `ENGAGE_ALU`), with the fix: the shortest stock screw
+    that engages 2·d, or a deeper tap; None otherwise. A warning only: IFI's 1.3·d failure line for 8.8 into light
+    alloys is a search summary, unfetched (the spec)."""
+    from aicad.parts.clip_rules import ENGAGE_ALU
+    from aicad.process import material_of
+
+    if kind != "tapped" or not str(material_of(i_built.part, profile).value).startswith("aluminium"):
+        return None
+    d = decl.screw.d.value
+    need = ENGAGE_ALU.value * d
+    if threaded >= need - FIT_TOL:
+        return None
+    size = size_name(decl.screw)
+    longer = fitting_length(decl.screw, grip, need, hi)
+    deeper = fitting_length(decl.screw, grip, need, None)  # with the tap deepened to whatever it engages
+    if longer is not None:
+        fix = f"an {size}x{longer:g} engages {longer - grip:.1f}mm"
+    elif deeper is not None:
+        fix = (f"an {size}x{deeper:g} in a deeper tap engages {deeper - grip:.1f}mm (hole.tapped({size}, "
+               f"thread_length={math.ceil(deeper - grip):g}*mm))")
+    else:
+        fix = f"{need:g}mm of thread and a screw that engages it"
+    return (f"; short-engagement: {threaded:.1f}mm engaged is under 2·d ({need:g}mm) in aluminium "
+            f"({ENGAGE_ALU.source}): {fix}, or allow('short-engagement', reason=...)")
+
+
 GOVERNS_FIX = {  # what a screw_fits(load=) failure suggests, by what governs it
     "pull-out": "more screws, a larger size, or a nut trap (1.63kN in PETG, loaded into solid plastic)",
     "head bearing": "a washer or a larger head (its area under the head), or more screws",
````

Modify `src/aicad/kernel/lint.py`:

````diff
@@ -66,6 +66,7 @@ from aicad.core.part import FlagSets, Part, Port, _made_at, kit_class, relative_
 from aicad.core.units import Bound, Quantity, deg, mm
 from aicad.diagnostics import INFO, INFO_NOTES, WARNING, Diagnostic
 from aicad.errors import AicadError
+from aicad.kernel import cnc_lints as _cnc
 from aicad.kernel.evaluate import Built, port_frame
 from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal, solids_of, volume_props
 from aicad.kernel.ops import _done, _kernel_errors, _noise
@@ -211,6 +212,7 @@ def _face_sources(built: Built):
 
     source.flags = flags
     source.table = table  # the local body's face tags (`_is_clip_face`)
+    source.node = built  # R2: the placed part, for the CNC lints that read its features (`kernel.cnc_lints`)
     return source
 
 
@@ -1275,6 +1277,8 @@ BODY_LINTS = {
     "thin-wall": _thin_wall,
     "potential-overhang": _overhang,
     "exceeds-build-volume": lambda shape, part, _names, _sources, profile: _build_volume(shape, part, profile),
+    # R2: the CNC lints (`kernel.cnc_lints`), each the part's findings of its code, made once per part
+    **{code: _cnc.feature_lint(code) for code in _cnc.FEATURE_CODES},
 }
````

Modify `src/aicad/lints.py`:

````diff
@@ -176,6 +176,39 @@ for _info in (
 ):
     register(_info)
 
+_CNC = ("cnc",)
+
+for _info in (  # R2 spec §6: the CNC lints from features (`aicad.kernel.cnc_lints`, `aicad.cnc_rules`)
+    LintInfo(
+        "cnc-hole-depth", "error", _CNC,
+        "a drilled hole's depth below its seat over its bore's diameter, per Holes feature (its worst hole): a blind "
+        "hole's floor down its axis, a through hole's material beside its bore; 4 to 10 x an info (Hubs' typical), "
+        "past 10 x a warning, past 40 x an error (Hubs' feasible); [cnc] shop = \"self\" (or a part's shop = "
+        "\"self\") errs past 4 x, Hubs' recommended",
+        "a shallower hole, a larger diameter, or drill it from both faces; or allow('cnc-hole-depth', on=self.holes, "
+        "reason=...) (an error fails the build until allowed)",
+    ),
+    LintInfo(
+        "cnc-small-hole", "warning", _CNC,
+        "a bore under Hubs' recommended 2.5mm (a tapped hole's tap drill); no feasible line is published (an error "
+        "under shop \"self\")",
+        "a larger hole, or allow('cnc-small-hole', on=self.holes, reason=...)",
+    ),
+    LintInfo(
+        "cnc-tap-depth", "warning", _CNC,
+        "a blind tapped hole drilled less than 0.5·D past its thread (Hubs), the thread its hole.tapped(..., "
+        "thread_length=) or else the hole's whole depth (an error under shop \"self\")",
+        "drill it 0.5·D past its thread, Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm, ...), or a shorter "
+        "thread; or allow('cnc-tap-depth', on=self.taps, reason=...)",
+    ),
+    LintInfo(
+        "cnc-thread", "info", _CNC,
+        "a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible)",
+        "an M6 where the part allows it, or a thread insert",
+    ),
+):
+    register(_info)
+
 register(LintInfo(
     "load-path", "info", None,
     "a FlangeNut (aicad.parts) jointed by its flange port whose flange face looks down (its n within 45deg of the "
@@ -187,14 +220,16 @@ def lints_text() -> str:
     """The registry as text (`aicad help lints`, `aicad://reference/lints`):
     per lint `code  level  processes`, then `measures: ...` and `fix:
     ...`, indented; no trailing newline."""
-    lines = ["aicad lints: each warns (info for unused-port and load-path) and never blocks; accept one with "
+    lines = ["aicad lints: each warns (info for unused-port and load-path) and never blocks, but a CNC lint's error "
+             "(R2), which fails the build like a failed check until allowed; accept one with "
              "self.allow(code, reason=..., on=feature, instance, face or port), in the build() of the part that "
              "owns what it names (an assembly may name a direct child: on=self.shelf, the whole child); a "
              "diagnostic's measured is the figure its decision used, and expected the limit it was held to",
-             "Processes: fdm parts get the printing lints; sls, cnc and none parts get only the lints for every "
-             "process (no sls or cnc lints yet: the CNC lints are M10a); min_wall() and max_overhang() with no "
-             "argument read [fdm] min_wall and max_overhang whatever the process, so for an sls part give the "
-             "service's minimum wall: min_wall(t) in checks()", ""]
+             "Processes: fdm parts get the printing lints; cnc parts the CNC lints (Hubs' recommended line warns, "
+             "its feasible line errs; [cnc] shop = \"self\", or a part's shop = \"self\", makes the recommended "
+             "line the error line); sls and none parts get only the lints for every process; min_wall() and "
+             "max_overhang() with no argument read [fdm] min_wall and max_overhang whatever the process, so for an "
+             "sls part give the service's minimum wall: min_wall(t) in checks()", ""]
     for info in LINTS.values():
         processes = ", ".join(info.processes) if info.processes else "every process"
         origin = "" if info.origin == "core" else f"  ({info.origin})"
````

Modify `src/aicad/process.py`:

````diff
@@ -39,6 +39,9 @@ placement. The print lints,
 `export --each`'s pose read it. A value that is not three numbers, not all
 zero, is `bad-profile` at the class line that set it.
 
+**Shop** (R2): `shop_of` reads a part's `shop` ("send-out" or "self", inherited), else `[cnc] shop`: the CNC lints'
+error line (`aicad.cnc_rules`).
+
 **Mechanical data and service temperature** (E1): `mechanical_of` reads a material's stiffness and strength (`aicad.structure.data`); `service_temp_of` a part's `service_temp` (°C, a class attribute, inherited; 25°C by default), `bad-profile` when it is not a number from -50 to 300.
 
 Pure Python: never imports OCP or `aicad.kernel`."""
@@ -64,7 +67,8 @@ PROCESSES = {
     "fdm": Process("fdm", "FDM 3D printing (fused filament)", "fdm",
                    ("thin-wall", "potential-overhang", "exceeds-build-volume")),
     "sls": Process("sls", "powder-bed sintering (SLS, MJF, DMLS)", "sls"),
-    "cnc": Process("cnc", "CNC machining (metal or wood)", "cnc"),
+    "cnc": Process("cnc", "CNC machining (metal or wood)", "cnc",
+                   ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")),
     "none": Process("none", "no process: only the lints that are not about a process", None),
 }
 
@@ -334,6 +338,20 @@ def service_temp_of(part, profile) -> Resolved:
     return Resolved(float(value), _origin(part, where))
 
 
+def shop_of(part, profile) -> Resolved:
+    """`part`'s shop (R2 spec §6), for the CNC lints: its class's `shop` ("send-out" or "self": the spoilboard, cut on
+    the machine as its first job), else its nearest ancestor's, else the profile's `[cnc] shop` ("send-out" by
+    default). Anything else is `bad-profile` at the class line that set it."""
+    value, where = _declared(part, "shop")
+    if where is None:
+        return Resolved(profile.cnc_shop, "project")
+    if not isinstance(value, str) or value not in ("send-out", "self"):
+        raise AicadError(f"shop is \"send-out\" (a job shop: Hubs' feasible column is the CNC lints' error line) or "
+                         f"\"self\" (the machine cuts it: the recommended column is), got {_shown(value)}",
+                         path=where.path, source=_setter_source(where, "shop"), code="bad-profile")
+    return Resolved(value, _origin(part, where))
+
+
 def check_parts(root, profile) -> None:
     """Raise `unknown-process`, `unknown-material` or (a bad
     `print_direction`) `bad-profile` for the first part in `root`'s
@@ -343,5 +361,6 @@ def check_parts(root, profile) -> None:
     material_of(root, profile)
     print_direction_of(root, profile)
     service_temp_of(root, profile)
+    shop_of(root, profile)
     for child in root.__dict__.get("_children", {}).values():
         check_parts(child, profile)
````

Modify `src/aicad/profile.py`:

````diff
@@ -9,7 +9,11 @@ FDM printer's settings, the fit allowances and the materials.
   overhang, max round top, print direction, build volume, walls (a count, 3),
   infill (0 to 1, 0.4) and safety (a factor, or { short, sustained }; E1)). `[printer]` is
   its old name, still read; both at once is `bad-profile`.
-- `[sls]`, `[cnc]`: those processes' settings; they have no keys yet.
+- `[sls]`: its settings; it has no keys yet.
+- `[cnc]` (R2): `shop = "send-out"` (the default: a job shop, Hubs' feasible column the CNC lints' error line) or
+  `"self"` (the machine cuts its own parts: the recommended column is), a part's own `shop` overriding it
+  (`aicad.process.shop_of`); `cutter = "6mm"`, the cutter's diameter the inside-corner lint holds a corner's radius
+  to (1.25 x its radius, Hubs' worked example), else unset.
 - `[fits]`: the catalog's fit allowances, shared by every process, and
   `gear_backlash`, each gear's tooth thinning at the pitch circle (summed
   per mesh; default 0.1mm, 0.05mm for `cnc`: `gear_backlash_for()`, G1) and
@@ -106,6 +110,9 @@ class Profile:
     infill: float = 0.4
     safety: tuple | None = None
     density: Quantity = Quantity(1.24, "density")  # g/cm³, `[material] density`; PLA
+    # R2: `[cnc] shop` ("send-out" or "self") and `[cnc] cutter` (the cutter's diameter, or None), the CNC lints'
+    cnc_shop: str = "send-out"
+    cnc_cutter: Quantity | None = None
     process: str = "none"  # `[project] process`, one of `PROCESSES`
     material: str | None = None  # `[project] material`
     materials: dict = field(default_factory=dict)  # `[materials.<name>] density`
@@ -136,6 +143,9 @@ class Profile:
                              ("safety", _bad_safety(get("safety")))):
             if problem is not None:
                 raise ProfileError(problem, path=f"fdm.{key}")
+        for key, problem in (("shop", _bad_shop(get("cnc_shop"))), ("cutter", _bad_cutter(get("cnc_cutter")))):
+            if problem is not None:
+                raise ProfileError(problem, path=f"cnc.{key}")
 
     def __getattribute__(self, name):
         # Note which field was read, for the build cache (`recording_reads`).
@@ -197,7 +207,8 @@ _LENGTH_FIELDS = {"nozzle", "layer_height", "min_wall", "max_round_top"}
 _ANGLE_FIELDS = {"max_overhang"}
 _KNOWN_PRINTER_KEYS = {f.name for f in fields(Profile)} - {"fits", "gear_backlash", "hole_allowance",
                                                             "thread_clearance", "nut_allowance", "density", "process",
-                                                            "material", "materials"}
+                                                            "material", "materials", "cnc_shop", "cnc_cutter"}
+_CNC_KEYS = ("shop", "cutter")
 _PROJECT_KEYS = ("process", "material")
 _SECTIONS = ("project", "fdm", "printer", "sls", "cnc", "fits", "materials", "material")
 _MATERIAL_KEYS = ("density",)
@@ -294,6 +305,20 @@ def _bad_safety(safety: object) -> str | None:
             f"2.5, sustained = 4 }}), got {safety!r}")
 
 
+def _bad_shop(shop: object) -> str | None:
+    if isinstance(shop, str) and shop in ("send-out", "self"):
+        return None
+    shown = repr(shop) if isinstance(shop, str) else f"(expected a string, got {type(shop).__name__})"
+    return (f"shop is \"send-out\" (a job shop: Hubs' feasible column is the CNC lints' error line) or \"self\" "
+            f"(the machine cuts its own parts: the recommended column is), got {shown}")
+
+
+def _bad_cutter(cutter: object) -> str | None:
+    if cutter is None or (isinstance(cutter, Quantity) and cutter.dim == "length" and cutter.value > 0):
+        return None
+    return "cutter is the cutter's diameter, a length > 0, like \"6mm\""
+
+
 def _unknown_process(kind: object) -> str:
     return f"unknown process {kind!r} (kinds: {process_kinds()})"
 
@@ -458,9 +483,22 @@ def load_profile(path: Path | None) -> Profile:
     if problem is not None:
         raise _bad(filename, f"{fdm_section}.layer_height", problem)
 
-    for section in ("sls", "cnc"):
-        for key in data.get(section, {}):
-            raise _bad(filename, f"{section}.{key}", f"unknown key ([{section}] has no settings yet)")
+    for key in data.get("sls", {}):
+        raise _bad(filename, f"sls.{key}", "unknown key ([sls] has no settings yet)")
+    for key, raw in data.get("cnc", {}).items():  # R2
+        if key not in _CNC_KEYS:
+            raise _bad(filename, f"cnc.{key}", f"unknown key (keys: {', '.join(_CNC_KEYS)})")
+        if key == "shop":
+            problem = _bad_shop(raw)
+            if problem is not None:
+                raise _bad(filename, "cnc.shop", problem)
+            kwargs["cnc_shop"] = raw
+        else:
+            value = _parse_quantity(raw, "length", filename, "cnc.cutter")
+            problem = _bad_cutter(value)
+            if problem is not None:
+                raise _bad(filename, "cnc.cutter", problem)
+            kwargs["cnc_cutter"] = value
 
     fits_raw = data.get("fits", {})
     if fits_raw:
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/kernel/test_r2_cnc_features.py tests/kernel/test_m2d_lints.py tests/test_m2d_help_lints.py tests/kernel/test_lint.py tests/core/test_m2d_allow.py tests/test_codes.py tests/test_meta.py tests/test_profile.py tests/test_process.py tests/holes/test_checks.py tests/holes/test_r1_screw_fits_groups.py tests/threads/test_tapped.py -q -p no:randomly`, then alone `uv run pytest tests/test_router.py -q -p no:randomly`. Expected: all pass. `cd examples/router && aicad build parts/router.py --no-skills --brief`: "ok — 332 checks passed, 40 info"; `aicad build lib/stage.py --no-skills --brief`: "ok — 39 checks passed, 6 info".

- [ ] **Step 5: The fuzz properties.**

Create `tests/kernel/test_fuzz_r2_cnc_features.py`:

````python
"""Fuzzing R2's CNC lints from features (`kernel.cnc_lints`, `aicad.cnc_rules`).

- The grading is monotone: a deeper hole is never graded milder, and a shop of "self" never milder than "send-out".
- A through hole's reading is its bar's height over its diameter, graded as `hole_depth_level` grades that ratio.
- A blind tap fires `cnc-tap-depth` exactly when its drill runs less than 0.5·D past its thread."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import M3, M4, M5, M6, Box, Holes, Part, build, hole, mm
from aicad import cnc_rules as rules
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")
RANK = {None: 0, "info": 1, "warning": 2, "error": 3}


@given(st.floats(0.0, 100.0), st.floats(0.0, 100.0))
def test_grading_is_monotone_and_self_is_never_milder(a, b):
    lo, hi = sorted((a, b))
    for shop in rules.SHOPS:
        assert RANK[rules.hole_depth_level(lo, shop)] <= RANK[rules.hole_depth_level(hi, shop)]
    assert RANK[rules.hole_depth_level(hi, "self")] >= RANK[rules.hole_depth_level(hi, "send-out")]
    for rec in (False, True):
        for feas in (False, True):
            assert RANK[rules.graded(rec, feas, "self")] >= RANK[rules.graded(rec, feas, "send-out")]


class Bar(Part):
    process = "cnc"
    material = "aluminium_6061"
    h = 20
    d = 5.0

    def build(self):
        self.body = Box(30 * mm, 30 * mm, self.h * mm)
        self.hole = Holes(self.d * mm).through(self.body.top)


@settings(deadline=None)
@given(st.integers(5, 150), st.sampled_from([3.0, 4.0, 5.0, 6.5, 8.0]))
def test_a_through_holes_reading_is_its_height_over_its_diameter(h, d):
    result = build(type("B", (Bar,), {"h": h, "d": d})(), CNC)
    found = [x for x in result.diagnostics if x.code == "cnc-hole-depth"]
    level = rules.hole_depth_level(h / d, "send-out")
    assert [x.level for x in found] == ([level] if level else []), [x.message for x in found]
    if found:
        assert found[0].measured == f"{h / d:.1f} x D"


class Tap(Part):
    process = "cnc"
    material = "aluminium_6061"
    screw = M3
    thread = 6.0
    extra = 0.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)
        self.taps = Holes(hole.tapped(self.screw, thread_length=self.thread * mm),
                          (self.thread + self.extra) * mm).through(self.body.top)


@settings(deadline=None)
@given(st.sampled_from([M3, M4, M5, M6]), st.integers(4, 15), st.integers(0, 16))
def test_a_blind_tap_fires_exactly_when_its_relief_is_under_half_its_diameter(screw, thread, quarters):
    extra = quarters * 0.25
    result = build(type("T", (Tap,), {"screw": screw, "thread": float(thread), "extra": extra})(), CNC)
    fires = bool([x for x in result.diagnostics if x.code == "cnc-tap-depth"])
    assert fires == (extra < 0.5 * screw.d.value - 1e-6), (screw.name, thread, extra)
````

Run: `uv run pytest tests/kernel/test_fuzz_r2_cnc_features.py -q -p no:randomly` (about 3s under `ci`). Expected: pass (the prototype's first run found the through-hole reading 1µm short, its ray's start: `_drilled` adds it back). The close runs it with `--hypothesis-profile=fuzz` (the prototype: 20s, no falsifying example).

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/specs/2026-09-26-aicad-design.md examples/router/lib/router_parts.py examples/router/lib/stage.py examples/router/parts/router.py src/aicad/_build.py src/aicad/cnc_rules.py src/aicad/core/features.py src/aicad/core/part.py src/aicad/diagnostics.py src/aicad/hole/make.py src/aicad/hole/spec.py src/aicad/kernel/cnc_lints.py src/aicad/kernel/hole_checks.py src/aicad/kernel/lint.py src/aicad/lints.py src/aicad/process.py src/aicad/profile.py tests/core/test_m2d_allow.py tests/kernel/test_fuzz_r2_cnc_features.py tests/kernel/test_m2d_lints.py tests/kernel/test_r2_cnc_features.py tests/test_m2d_help_lints.py tests/test_meta.py tests/test_profile.py tests/test_router.py
git commit -m "R2 Task 10: CNC lints from features (hole depth, small holes, tap depth, threads), the error level and its allow, [cnc] shop and cutter, short-engagement in tapped aluminium

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 11: CNC lints from the B-rep: corners, pockets, walls, undercuts, setups, stock, knife edges, rail datums; the router's machined parts clean (model: most capable)

Spec §6 as amended by the feasibility study (its §3 and items 24–29) and §9's lint line. Each `cnc` body is read once (`aicad.kernel.cnc_brep.read`: its faces with their kind, outward normal, a cylinder's axis and concavity, its box, whether a `Holes` feature or a clip's `MountCut` made it and how far a tapped hole's wall grows to its thread's major diameter; edge and vertex adjacency by exploring each face, rays and a classifier loaded once), the setup directions its six local axes. `kernel.cnc_lints.findings` adds the B-rep findings to Task 10's, made once per part, graded by `aicad.cnc_rules`:
- **`cnc-undercut`** (error): a face (not a hole's) none of whose samples' rays leaves the part along any axis it does not face away from (Regli et al., DFMXpress). A slot open at both ends reads as reached along it: a T-slot cutter is named in the allow. **`cnc-setups`** (info past 2, a labelled design choice): an exact set cover of the faces' reaching sets over the six axes.
- **`cnc-inside-corner`**: a concave line edge along an axis between two faces parallel to it, a wall of it reached along that axis, is sharp: an error (no cutter leaves r = 0; a dog-bone or T-bone relief removes the edge). A concave cylinder along an axis, reached along it, under `cnc_rules.corner_need(h)` (h/3, Hubs; with `[cnc] cutter=`, also 1.25 x its radius, Hubs' one worked example): a warning. A concave edge one of whose faces near it is reached along its own normal is a floor edge for another setup (the study's filter); a floor fillet along another axis is not a corner.
- **`cnc-pocket-depth`** (warning past 4 x; an error under shop "self"): a floor (a plane facing an axis, below the part's top along it, reached along it, not a hole's). Its cavity is the air, in the section halfway between the floor and the next level facing the axis, over a point of the floor (`BRepAlgoAPI_Common` of the body with the plane, `BRepAlgoAPI_Cut` of a frame on the plane's own axes, the component holding the floor's point). Its width is the least of: the double-normal chords between its wall faces (`BRepExtrema_DistShapeShape` per pair, each end judged by its support's normal cone: a face's normal, an edge's or a vertex's adjacent faces' cone, `_in_cone`), a concave cylinder's own diameter where it spans half a turn or more (a dog-bone, a slot's end), and the diameter of the largest circle inscribed in the cavity within the part's box (a refined grid, exact distances to lines and arcs). An open cavity with no two walls facing is a step, not a pocket (Decision 23). The lint asks only whether the width is under depth/4, so wall pairs further apart, adjacent or not facing are never measured (Decision 26).
- **`cnc-thin-wall`** (metal warns under 0.8mm and errs under 0.5mm; plastic, and wood and MDF assumed, 1.5 and 1.0, Hubs): the double-normal chords through material between non-adjacent faces whose boxes lie within the warn line, a tapped hole's wall grown to its thread's major diameter where the chord leaves it radially.
- **`cnc-stock`** (info, metal): the part's box against Gleich C250's cast-plate grid (on the grid: the plate as it comes; else faced from the next size past it plus Hubs' 3mm; rolled plate to 80mm, then a block), its mass against its blank's.
- **`cnc-acute-edge`** (info, the feasibility's optional lint, built: cheap): a material angle under 45deg (a labelled design choice).
- **`rail-datum`** (info, a tree lint in `kernel.lint`): in each assembly, each cnc child's plane an `aicad.parts.Rail` child stands on flush (`kernel.connections.contacts`): skim it flat to 0.05mm per 200mm (Hiwin MG, Z0/ZF), halved where two rails stand on one plane.

Every threshold is on a `Source` in `aicad.cnc_rules` (Hubs' design guide, cost tips and sharp-corners page; DFMXpress; Regli et al.; Gleich C250 and 6082; Hiwin MG; aicad's own choices labelled "assumed:"). Each finding is grouped by the features behind its faces (one diagnostic each, its worst reading and the count), at the feature's line, flagging its faces. `cnc-inside-corner`, `cnc-pocket-depth`, `cnc-thin-wall` and `cnc-undercut` join `ALLOWABLE_ERRORS`. No `MakeOffset`, no shapely, no `MakePrism` (Decision 21).

**The router** (spec §9): the readers found the base's 0.076mm wall between the right back foot's M6 tap (from below) and the right bracket's M5 (from above), an error: the foot moves to (266, 253) (`FEET`; moved-pose `feet[2]` 7.97 → 7.95kg, the docstring's figure); Task 10's drill relief left 0.5mm floors under X's plate's Z taps and the uprights' bracket taps: their threads shorten to 7 and 10mm (2.5mm under each drill); the spoilboard says `shop = "self"`. What stays as infos: X's motor plate's two 27.4deg knife edges (its coupler channel breaks out by 0.45mm where the set screw is), the three beds' rail datums (0.025mm per 200mm), four parts in three or four setups, every metal part's stock, the taps under M6. The trenches read 192, 64 and 84mm wide (the study's numbers). 67 infos, no warning or error but the allowed ones.

**Files:**
- Create: `src/aicad/kernel/cnc_brep.py`.
- Modify: `src/aicad/kernel/cnc_lints.py` (`BREP_CODES`, `brep_findings`, `_group`; `findings` adds them), `src/aicad/kernel/lint.py` (`BODY_LINTS` gains the seven codes; `_rail_datums`; `IMPLEMENTED["rail-datum"]`), `src/aicad/cnc_rules.py` (the B-rep sources and numbers, `corner_need`, `stock_for`), `src/aicad/process.py` (`PROCESSES["cnc"].lints`), `src/aicad/diagnostics.py` (`ALLOWABLE`, `SCOPABLE`, `ALLOWABLE_ERRORS`), `src/aicad/lints.py` (the eight `LintInfo`s), `src/aicad/check_cache.py` (its docstring: the lints' cost), main spec §4.2 (the eight codes), `examples/router/lib/stage.py`, `examples/router/lib/router_parts.py`, `examples/router/parts/router.py`.
- Create (tests): `tests/kernel/test_r2_cnc_brep.py`, `tests/kernel/test_fuzz_r2_cnc_brep.py`.
- Tests, edited:
  - `tests/kernel/test_m2d_lints.py`, `tests/test_m2d_help_lints.py`, `tests/core/test_m2d_allow.py` (SCOPABLE: the five that flag faces), `tests/test_profile.py`: the pinned sets gain the new codes.
  - `tests/kernel/test_lint.py`: `test_no_fdm_lint_fires_under_another_process[cnc]` and the two `MixedRig` tests compared every lint; the milled gantry now gets CNC lints (its 0.5mm fin is a `cnc-thin-wall`), so they compare the non-CNC ones, as their names say.
  - `tests/kernel/test_r2_cnc_features.py`: `ALLOWABLE_ERRORS` gains the four B-rep codes.
  - `tests/test_router.py`: the moved pose's `feet[2]` 7.95kg (the foot moved); new `test_its_machined_parts_pass_the_cnc_lints`.
- Run also: `tests/kernel/test_lint.py`, `tests/test_codes.py`, `tests/test_meta.py`, `tests/kernel/test_r2_cnc_features.py`, `tests/holes/test_example.py` (a modelled tapped hole's flanks: never an undercut), `tests/test_router.py`. The prototype also ran every test file that builds a cnc or 6061 part (1,427 tests, then the W1/W2/R1 mech files' 653): five failures, the four edited above and `tests/holes/test_example.py`, where a modelled tap's helical flanks read as undercuts (fixed: a hole's faces come from its spec and are never undercuts).

**Interfaces:**
- *Consumes:* Task 10's `cnc_lints.findings`, `feature_lint`, `_diag`; `kernel.lint._face_names`, `_face_sources` (its `flags`, its `node`); `kernel.faces.FaceKey`, `faces_of`, `plane_normal`, `volume`; `kernel.connections.contacts`; `process.shop_of`, `material_of`; `Profile.cnc_cutter`.
- *Produces:*
  - `aicad.kernel.cnc_brep`: `AXES`, `AXIS_NAMES`, `read(node) -> Body`, `Body` (`faces`, `edge_faces`, `vertex_faces`, `edges`, `adjacent`, `inside`, `first`, `leaves`, `face_of`), `samples(face, n=3)`, `reached(body, f) -> tuple[int]`, `setup_cover(sets) -> tuple[int]`, `corners(body) -> [(r, h, axis, faces, point)]`, `floors(body) -> [(face, axis, h, top)]`, `pocket_width(body, f, k, h0, top, limit=inf) -> (width, how, level, cavity) | None`, `thin_walls(body, limit) -> [(t, fa, fb, mid, grown)]`, `acute_edges(body, limit_deg=45) -> [(angle, faces, mid)]`, `normal_at(face, p, rec=None)`.
  - `aicad.kernel.cnc_lints`: `BREP_CODES`, `brep_findings(node, profile)`.
  - `aicad.cnc_rules`: `HUBS_CORNERS`, `DFMXPRESS`, `REGLI`, `GLEICH_C250`, `GLEICH_6082`, `HIWIN_MG`, `AICAD_SETUPS`, `AICAD_ACUTE`, `CORNER_DEPTH`, `CORNER_TOOL`, `POCKET_DEPTH`, `WALLS`, `SETUPS`, `PLATE_GRID`, `ROLLED_GRID`, `STOCK_ALLOWANCE`, `RAIL_FLAT`, `RAIL_SPAN`, `ACUTE`, `corner_need(depth, cutter)`, `stock_for(thickness)`.
  - Codes (allowable lints): `cnc-inside-corner`, `cnc-pocket-depth`, `cnc-thin-wall`, `cnc-undercut` (in `ALLOWABLE_ERRORS`), `cnc-setups`, `cnc-stock`, `cnc-acute-edge`, `rail-datum`.

Binding rules here: the kernel module reads `.part`, `.path`, `rel()` only; every threshold is sourced or labelled; each message names its source and its fix; `BRepExtrema_DistShapeShape`'s vertex and edge minima are documented semantics (the study's §6 item 6), handled by the cone test with a comment, no OCCT entry; this track makes no prism of a planar face along its own plane (OCCT-056 is not met here: see the notes). Lints are not per-check cached; the readers take about 1.4–2.1s on the router's 20 machined bodies (`AICAD_TIMING`'s `lint.cnc-hole-depth`, which makes every CNC finding once; the study's unoptimised readers took 16s).

**On this plan's branch:** no conflict with Tasks 1 to 8. OCCT-056 (the spec's for this task) was not met: the readers make no prism (the notes under OpenCascade above), so no entry is filed (Decision B30). The diffs below are the integrated commit's.

- [ ] **Step 1: Write the failing tests.**

Create `tests/kernel/test_r2_cnc_brep.py`:

````python
"""R2 spec §6 (as amended by the feasibility study's items 24–28): the CNC lints read from the B-rep, on fixtures with
answers by hand (the study's F- and the checker's X-fixtures, Hubs' numbers):

- pocket width: the least of the double-normal chords across the walls, a concave cylinder's own diameter (a dog-bone,
  a slot's end) and the largest inscribed circle, read halfway up; an open cavity with no two walls facing is a step;
- walls: double normals through material, edge and vertex supports judged by their normal cones, taps at their
  thread's major diameter;
- corners: sharp concave edges along an axis (an error) and concave cylinders under depth/3 (a warning), a floor edge
  for another setup dropped;
- undercuts and setups by rays along the six axes; stock against Gleich's grid; knife edges; rail datums."""
import math

import pytest

from aicad import (M5, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, build, deg, hole, mm,
                   xyz)
from aicad.kernel import cnc_brep as B
from aicad.kernel.evaluate import evaluate
from aicad.parts import Rail
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


def rect_at(w, h, x0, y0):
    x, y = w / 2, h / 2
    return (Sketch.path(start=((x0 - x) * mm, (y0 - y) * mm)).line_to(((x0 + x) * mm, (y0 - y) * mm))
            .line_to(((x0 + x) * mm, (y0 + y) * mm)).line_to(((x0 - x) * mm, (y0 + y) * mm)).close())


def rounded_rect(w, h, r):
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x * mm, -y * mm)).line_to((x * mm, -y * mm)).fillet(r * mm)
            .line_to((x * mm, y * mm)).fillet(r * mm).line_to((-x * mm, y * mm)).fillet(r * mm).close(fillet=r * mm))


# --- the fixtures: plates 60 x 40 x 15 (x ±30, y ±20, z 0..15), pockets from the top, unless stated -----------------


class Sharp(_Cnc):  # F01: 30 x 16, 6 deep: sharp corners, w 16, wall 9 (the floor)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)


class Fillet4(_Cnc):  # F02: r4 corners in a 6 deep pocket: r ≥ 6/3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 4).on(self.plate.top), 6 * mm, cut=True)


class Fillet1Deep(_Cnc):  # F03: r1 corners in a 10 deep pocket: under 10/3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 1).on(self.plate.top), 10 * mm, cut=True)


class OpenSlot(_Cnc):  # F05: 8 wide, open at both ends: w 8, no corner
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(Sketch.rect(80 * mm, 8 * mm).on(self.plate.top), 5 * mm, cut=True)


class IslandRect(_Cnc):  # F07: a 16 x 10 island in a 40 x 30 pocket: w 10 (w_ins 13.016)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Box(16 * mm, 10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class Annulus(_Cnc):  # F08: an r10 island concentric in an r20 pocket: w 10
    def build(self):
        self.plate = Box(60 * mm, 50 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.circle(20 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Cylinder(10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class LUnion(_Cnc):  # F10: an 8-wide arm joined to a 20 x 24 block: w 8 (w_ins 20)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.arm = Extrude(rect_at(30, 8, -10, -8).on(self.plate.top), 5 * mm, cut=True)
        self.block = Extrude(rect_at(20, 24, 5, 0).on(self.plate.top), 5 * mm, cut=True)


class ThinBetween(_Cnc):  # F14: two pockets 0.6 apart
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.a = Extrude(rect_at(20, 20, -10.3, 0).on(self.plate.top), 8 * mm, cut=True)
        self.b = Extrude(rect_at(20, 20, 10.3, 0).on(self.plate.top), 8 * mm, cut=True)


class ThinFloor(_Cnc):  # F16: a 0.5mm floor
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 14.5 * mm, cut=True)


class CurvedThin(_Cnc):  # F17: an r15.2 pocket in an r16 disc: a 0.8mm curved wall; w 30.4 (its own diameter)
    def build(self):
        self.disc = Cylinder(16 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.circle(15.2 * mm).on(self.disc.top), 6 * mm, cut=True)


class TSlotBlind(_Cnc):  # F18: a blind T-slot: its head an undercut
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(40 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(40 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)


class TSlotThrough(_Cnc):  # F19: open at both ends: reached along x by the ray rule (a T-slot cutter by hand)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(80 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(80 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)


class Dovetail(_Cnc):  # F20: walls leaning out: an undercut
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top), 6 * mm, cut=True, taper=-10 * deg)


class Counterbore(_Cnc):  # F21: a hole's faces: no corner, no pocket, no wall (holes come from their specs)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.screw = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]).through(
            self.plate.top)


class DogBone(_Cnc):  # F24: Ø6 reliefs at the corners: w 6 (their own diameter), r 3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)
        dog = 3 / math.sqrt(2) - 0.05
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            setattr(self, f"relief{i}", Extrude(Sketch.circle(3 * mm).on(
                self.plate.top, offset=(sx * (15 - dog) * mm, sy * (8 - dog) * mm)), 6 * mm, cut=True))


class NarrowDeep(_Cnc):  # F26: 4 wide, 20 deep: 5 x its width
    shop = None

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 25 * mm)
        self.slot = Extrude(Sketch.rect(30 * mm, 4 * mm).on(self.plate.top), 20 * mm, cut=True)


class Rotated(_Cnc):  # X01: a 30 x 12 pocket turned 30deg, its corner edge 0.6 from the +y face
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 12 * mm).on(self.plate.top, offset=(0 * mm, 6.704 * mm),
                                                               turn=30 * deg), 6 * mm, cut=True)


class TwoIslands(_Cnc):  # X02: two r5 islands 6 apart: w 6
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(50 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.isl_a = Cylinder(5 * mm, 6 * mm).at(-8 * mm, 0 * mm, 9 * mm)
        self.isl_b = Cylinder(5 * mm, 6 * mm).at(8 * mm, 0 * mm, 9 * mm)


class Hexagon(_Cnc):  # X05: 20 across flats: wall 8.453 from the +y face to a corner edge
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(6, across_flats=20 * mm).on(self.plate.top), 6 * mm, cut=True)


class Diamond(_Cnc):  # X06: a diamond island's vertex 5 from the y wall: w 5
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Extrude(Sketch.polygon(points=[(10 * mm, 0 * mm), (0 * mm, 10 * mm), (-10 * mm, 0 * mm),
                                                     (0 * mm, -10 * mm)]).on(self.pocket.end), 6 * mm)


class Trapezoid(_Cnc):  # X09: no two side walls facing: the ends 30 apart, w_ins 15.87
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -3 * mm), (15 * mm, 3 * mm),
                                                     (-15 * mm, 10 * mm)]).on(self.plate.top), 6 * mm, cut=True)


class Triangle(_Cnc):  # X10: no double normal at all: w_ins 2 x 330 / 41.627 = 15.855
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -10 * mm), (0 * mm, 12 * mm)])
                              .on(self.plate.top), 6 * mm, cut=True)


class Step(_Cnc):  # a rabbet along the top's +y edge: open on three sides, no two walls facing: not a pocket
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.rabbet = Extrude(rect_at(80, 10, 0, 17).on(self.plate.top), 30 * mm / 4, cut=True)


def _body(cls):
    return B.read(evaluate(cls()))


def _widths(cls) -> list:
    body = _body(cls)
    out = []
    for f, k, h, top in B.floors(body):
        got = B.pocket_width(body, f, k, h, top)
        out.append(None if got is None else round(got[0], 3))
    return out


@pytest.mark.parametrize("cls, widths", [
    (Sharp, [16.0]), (OpenSlot, [8.0]), (IslandRect, [10.0]), (Annulus, [10.0]), (LUnion, [8.0, 8.0, 8.0]),
    (CurvedThin, [30.4]), (DogBone, [5.998] * 9), (TwoIslands, [6.0]), (Diamond, [5.0]), (Trapezoid, [15.87]),
    (Triangle, [15.855]), (Step, [None, None]),  # the rabbet's floor (+z) and its wall (+y): both steps
])
def test_pocket_width_is_the_least_of_double_normals_own_diameters_and_the_inscribed_circle(cls, widths):
    """The L's floor is three faces (a union of boxes), each reading the pocket; the dog-bones' pocket floor is nine.
    The lint reads each cavity once (by its signature)."""
    assert _widths(cls) == pytest.approx(widths, abs=0.01), _widths(cls)


@pytest.mark.parametrize("cls, wall", [(Sharp, 9.0), (ThinBetween, 0.6), (ThinFloor, 0.5), (CurvedThin, 0.8),
                                       (Rotated, 0.6), (Hexagon, 8.453)])
def test_the_thinnest_wall_by_double_normals(cls, wall):
    """X01 and X05 end on an edge or a vertex: the chord is judged by that support's normal cone."""
    walls = B.thin_walls(_body(cls), 20.0)
    assert min(t for t, *_ in walls) == pytest.approx(wall, abs=1e-3)


class TapNearEdge(_Cnc):
    """An M5 tap (Ø4.2 drill) 3.1mm from the +x face: 1.0mm at the drill, 0.6mm at the thread's major diameter."""

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 10 * mm)
        self.tap = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=6.9 * mm, y=0 * mm)]).through(self.plate.top)


def test_a_tapped_hole_is_read_at_its_threads_major_diameter():
    walls = B.thin_walls(_body(TapNearEdge), 20.0)
    t, fa, fb, mid, grown = min(walls, key=lambda w: w[0])
    assert t == pytest.approx(0.6, abs=1e-3) and grown == pytest.approx(0.4, abs=1e-6)
    result = build(TapNearEdge(), CNC)
    [d] = [d for d in result.diagnostics if d.code == "cnc-thin-wall"]
    assert d.level == "warning" and d.message.startswith("tap_near_edge.plate.right and tap_near_edge.tap.wall: a "
                                                         "0.600mm wall (a tapped hole at its thread's major diameter: "
                                                         "0.40mm off the drill's)"), d.message


def _found(cls, code, profile=CNC):
    result = build(cls(), profile)
    return result, [d for d in result.diagnostics if d.code == code]


def test_a_sharp_inside_corner_is_an_error_a_fillet_under_a_third_of_the_depth_warns():
    result, [d] = _found(Sharp, "cnc-inside-corner")
    assert d.level == "error" and not result.ok, d.message
    assert "a sharp inside corner along +z, 6.0mm deep (4 corners): no cutter leaves r = 0" in d.message, d.message
    assert _found(Fillet4, "cnc-inside-corner")[1] == []
    _, [d] = _found(Fillet1Deep, "cnc-inside-corner")
    assert d.level == "warning" and "an inside corner r1 along +z, 10.0mm deep (4 corners): under 3.33mm" in d.message
    with_cutter = Profile(process="cnc", material="aluminium_6061", cnc_cutter=8 * mm)
    _, [d] = _found(Fillet4, "cnc-inside-corner", with_cutter)  # r4 under 1.25 x the 8mm cutter's 4mm radius
    assert d.level == "warning" and "under 5.00mm" in d.message and "1.25 x the [cnc] cutter's 4mm radius" in d.message


def test_an_open_slot_or_a_hole_has_no_corner_and_an_error_can_be_allowed():
    assert _found(OpenSlot, "cnc-inside-corner")[1] == [] and _found(Counterbore, "cnc-inside-corner")[1] == []

    class Allowed(Sharp):
        def build(self):
            super().build()
            self.allow("cnc-inside-corner", on=self.pocket, reason="EDM'd corners")

    result, [d] = _found(Allowed, "cnc-inside-corner")
    assert d.suppressed_reason == "EDM'd corners" and result.ok


def test_a_deep_narrow_pocket_warns_and_errs_under_shop_self():
    _, [d] = _found(NarrowDeep, "cnc-pocket-depth")
    assert d.level == "warning" and d.message.startswith("narrow_deep.slot.end: a pocket 20.0mm deep along +z and "
                                                         "4.00mm wide (across its walls (a double normal)): 5.0 x its "
                                                         "width, over Hubs"), d.message
    _, [d] = _found(type("N", (NarrowDeep,), {"shop": "self"}), "cnc-pocket-depth")
    assert d.level == "error"
    assert _found(Sharp, "cnc-pocket-depth")[1] == [] and _found(Step, "cnc-pocket-depth")[1] == []


def test_undercuts_by_the_ray_rule():
    _, found = _found(TSlotBlind, "cnc-undercut")
    assert found and all(d.level == "error" for d in found) and "no setup reaches" in found[0].message
    assert _found(TSlotThrough, "cnc-undercut")[1] == []  # reached along x: a T-slot cutter is named by hand
    assert _found(Dovetail, "cnc-undercut")[1]


class ThreeSides(_Cnc):  # a top pocket, a side pocket and a bottom pocket: +z, -z and +x
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.top_pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top), 4 * mm, cut=True)
        self.bottom_pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.bottom), 4 * mm, cut=True)
        self.side_pocket = Extrude(Sketch.rect(16 * mm, 6 * mm).on(self.plate.right), 5 * mm, cut=True)


def test_setups_past_two_are_an_info():
    _, [d] = _found(ThreeSides, "cnc-setups")
    assert d.level == "info" and d.message == (
        "three_sides: machined in 3 setups (+z, -z, +x), the fewest whose axes reach every face (Regli, Gupta and "
        "Nau, Extracting alternative machining features (1994)); more than 2 (aicad's design choice on setups): each "
        "setup is a fixturing and a datum to hold; a face moved or opened to an axis already used saves one")
    assert _found(Sharp, "cnc-setups")[1] == []


def test_stock_against_the_cast_plate_grid():
    _, [d] = _found(Sharp, "cnc-stock")
    assert d.message.startswith("sharp: 15 x 40 x 60mm, cast plate 15mm (Gleich G.AL C250 cast aluminium plate), a 15 "
                                "x 43 x 63mm blank (3mm over the part"), d.message
    assert _found(type("M", (Sharp,), {"material": "mdf"}), "cnc-stock")[1] == []  # sheet goods: not in these lints


class Knife(_Cnc):
    """X's motor plate's channel: an Ø8 bore whose axis is 3.55mm inside the -x face breaks out by 0.45mm, leaving two
    knife edges of acos(3.55/4) = 27.4deg."""

    def build(self):
        self.body = Box(15 * mm, 40 * mm, 30 * mm).at(7.5 * mm, 0 * mm, 0 * mm)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="+z")
        self.channel = Holes(8 * mm, 20 * mm, at=[xyz(x=3.55 * mm, y=0 * mm)]).through(self.top_plane)


def test_a_knife_edge_is_an_info():
    _, [d] = _found(Knife, "cnc-acute-edge")
    assert d.level == "info" and "a knife edge, 27.4deg of material (2 edges), under 45deg" in d.message, d.message


class RailBed(_Cnc):
    def build(self):
        self.body = Box(200 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Slide(Assembly):
    ys = (20, -20)

    def build(self):
        self.bed = RailBed()
        self.rails = Rail("MGN12", 150 * mm).at_each([Pose(-75 * mm, y * mm, 0 * mm) for y in self.ys])


def test_a_face_a_rail_stands_on_is_a_datum_halved_for_two_rails_on_one_plane():
    _, [d] = _found(Slide, "rail-datum")
    assert d.level == "info" and d.path == "slide.bed" and d.message.startswith(
        "slide.bed: rails[0] and rails[1] stand on one of its planes: skim it flat to 0.025mm per 200mm (HIWIN MG"), \
        d.message
    _, [d] = _found(type("One", (Slide,), {"ys": (20,)}), "rail-datum")
    assert "rails[0] stand on one of its planes: skim it flat to 0.05mm per 200mm" in d.message, d.message
````

Modify `tests/core/test_m2d_allow.py`:

````diff
@@ -242,7 +242,10 @@ def test_the_scopable_codes_are_the_lints_that_flag():
                              "load-across-layers", "opening-too-small", "load-unsupported",
                              "load-unstated", "internal-void",
                              # R2 Task 10: the CNC lints flag their feature's faces
-                             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread"}
+                             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
+                             # R2 Task 11: the B-rep ones too, but setups, stock and rail datums (the whole part)
+                             "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut",
+                             "cnc-acute-edge"}
 
 
 def test_an_allow_on_a_ports_own_face_covers_port_obstructed():
````

Modify `tests/kernel/test_lint.py`:

````diff
@@ -461,17 +461,22 @@ def test_every_fdm_lint_fires_under_fdm():
 
 @pytest.mark.parametrize("kind", ["none", "sls", "cnc"])
 def test_no_fdm_lint_fires_under_another_process(kind):
-    assert lint(evaluate(Gantry()), Profile(process=kind)) == []
+    # R2 Task 11: a cnc part gets the CNC lints (the 0.5mm fin is a cnc-thin-wall), never the FDM ones
+    assert [d for d in lint(evaluate(Gantry()), Profile(process=kind)) if not d.code.startswith("cnc-")] == []
+
+
+def _fdm(diags):  # R2 Task 11: the cnc part's own CNC lints aside
+    return [d for d in diags if not d.code.startswith("cnc-")]
 
 
 def test_each_part_is_linted_with_its_own_process():
-    diags = lint(evaluate(MixedRig()), Profile())  # project default: none
+    diags = _fdm(lint(evaluate(MixedRig()), Profile()))  # project default: none
     assert {d.path for d in diags} == {"mixed_rig.printed"}
     assert {d.code for d in diags} == FDM_LINTS
 
 
 def test_a_project_default_reaches_the_parts_that_set_none():
-    diags = lint(evaluate(MixedRig()), fdm())
+    diags = _fdm(lint(evaluate(MixedRig()), fdm()))
     assert {d.path for d in diags} == {"mixed_rig.printed", "mixed_rig.plain"}  # not the cnc one
````

Modify `tests/kernel/test_m2d_lints.py`:

````diff
@@ -427,7 +427,10 @@ def test_each_registered_lint_matches_its_implementation():
             "potential-overhang", "exceeds-build-volume", "unused-port", "load-unsupported",
             "load-unstated", "internal-void", "load-path",  # load-path: the mech kit's (D1 Task 7)
             # R2 Task 10: the CNC lints from features
-            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread"} == set(LINTS)
+            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
+            # R2 Task 11: from the B-rep, and the rail datum
+            "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock",
+            "cnc-acute-edge", "rail-datum"} == set(LINTS)
     for code, info in LINTS.items():
         assert info.code == code
         body = tuple(kind for kind, process in PROCESSES.items() if code in process.lints)
````

Modify `tests/kernel/test_r2_cnc_features.py`:

````diff
@@ -72,7 +72,9 @@ def test_an_error_lint_is_silenced_by_an_allow_naming_why():
 def test_other_errors_still_cannot_be_allowed():
     from aicad.diagnostics import ALLOWABLE_ERRORS
 
-    assert ALLOWABLE_ERRORS == {"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth"}
+    assert ALLOWABLE_ERRORS == {"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth",
+                                # R2 Task 11: the B-rep lints that err
+                                "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut"}
 
 
 @pytest.mark.parametrize("how", ["profile", "part", "ancestor"])
````

Modify `tests/test_m2d_help_lints.py`:

````diff
@@ -12,7 +12,10 @@ EIGHT = ("thin-wall", "potential-overhang", "exceeds-build-volume", "unused-port
          "load-on-brace", "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated",
          "internal-void", "load-path",
          # R2 Task 10: the CNC lints from features
-         "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+         "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
+         # R2 Task 11: from the B-rep, and the rail datum
+         "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock",
+         "cnc-acute-edge", "rail-datum")
 
 
 def test_aicad_help_lints_prints_the_registry(capsys):
````

Modify `tests/test_profile.py`:

````diff
@@ -365,8 +365,10 @@ def test_processes_are_a_closed_set():
     assert PROCESSES["fdm"].settings == "fdm"
     assert PROCESSES["fdm"].lints == ("thin-wall", "potential-overhang", "exceeds-build-volume")
     assert PROCESSES["sls"].lints == PROCESSES["none"].lints == ()
-    # R2 Task 10: the CNC lints from features
-    assert PROCESSES["cnc"].lints == ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+    # R2 Tasks 10 and 11: the CNC lints from features, then from the B-rep
+    assert PROCESSES["cnc"].lints == ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
+                                      "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut",
+                                      "cnc-setups", "cnc-stock", "cnc-acute-edge")
 
 
 def test_default_profile_declares_no_process_and_no_material():
````

Modify `tests/test_router.py`:

````diff
@@ -130,6 +130,24 @@ def test_every_carriage_screw_is_reached_in_its_build_state(router):
                                          "it; along +z 57mm, clear, cutter with it (joint() alone))"), said
 
 
+def test_its_machined_parts_pass_the_cnc_lints(router):
+    """R2 Task 11 (spec §9): every machined part linted, no CNC error or warning left (the base's 0.076mm wall between
+    a foot's M6 tap and a bracket's M5 fixed by moving the foot; every drill relief leaves 2.5mm or more), and the
+    infos the docstring names: X's motor plate's two 27.4deg knife edges, the beds' rail datums, the parts machined in
+    three or four setups."""
+    cnc = [d for d in router.diagnostics if d.code.startswith("cnc-") or d.code == "rail-datum"]
+    assert not [d for d in cnc if d.level in ("error", "warning")], [d.message for d in cnc if d.level != "info"]
+    [knife] = [d for d in cnc if d.code == "cnc-acute-edge"]
+    assert knife.path == "router.x.mplate" and "a knife edge, 27.4deg of material (2 edges)" in knife.message, \
+        knife.message
+    datums = [d for d in cnc if d.code == "rail-datum"]
+    assert sorted(d.path for d in datums) == ["router.x.bed", "router.x.z.bed", "router.y.bed"], datums
+    assert all("rails[0] and rails[1] stand on one of its planes: skim it flat to 0.025mm per 200mm" in d.message
+               for d in datums), [d.message for d in datums]
+    assert {d.path for d in cnc if d.code == "cnc-setups"} == {"router.y.plate", "router.x.plate",
+                                                                 "router.x.z.plate", "router.x.bed"}
+
+
 def test_the_motor_plates_follow_the_nema_23_card(router):
     card = [c for c in router.checks if c.name.startswith("nema_motor NEMA 23")]
     assert len(card) == 6 and {c.path.rsplit(".", 1)[0] for c in card} == set(STAGES), [c.path for c in card]
@@ -217,9 +235,10 @@ def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
     # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut). W1
     # Task 4: 7.83kg again: the open-channel chain weighs what the envelope did, its web on the bend's inside. W1
     # Task 9: 7.95kg with the cables, the wider chain, the mast and the post. W1 Task 9b: 7.97kg with X's and Y's
-    # cables, the riser and the mast down the plate's back face
-    assert "feet[2] 7.97kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
-    assert "feet[2] carries 7.97kg" in _flat(DOC)
+    # cables, the riser and the mast down the plate's back face. R2 Task 11: 7.95kg, the back right foot 3mm further
+    # back (y 253: its M6 tap left 0.076mm to the bracket's M5, cnc-thin-wall)
+    assert "feet[2] 7.95kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
+    assert "feet[2] carries 7.95kg" in _flat(DOC)
 
 
 # --- W1 Task 9: the cables ---------------------------------------------------------------------------------------
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/kernel/test_r2_cnc_brep.py tests/kernel/test_m2d_lints.py tests/test_m2d_help_lints.py tests/core/test_m2d_allow.py tests/test_profile.py tests/kernel/test_r2_cnc_features.py -q -p no:randomly`. Expected: `test_r2_cnc_brep.py` cannot be collected (`ImportError: cannot import name 'cnc_brep' from 'aicad.kernel'`); the pinned sets miss the new codes.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/superpowers/specs/2026-09-26-aicad-design.md`:

````diff
@@ -568,6 +568,14 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `cnc-small-hole` (warning, allowable, cnc parts; R2): a bore under Hubs' recommended 2.5mm (a tapped hole's tap drill); no feasible line published; an error under shop "self".
 - `cnc-tap-depth` (warning, allowable, cnc parts; R2): a blind tapped hole drilled less than 0.5·D past its thread (Hubs), the thread its `hole.tapped(..., thread_length=)` or else the hole's whole depth ("drilled to its thread's end"), naming the drill depth for its thread; an error under shop "self".
 - `cnc-thread` (info, allowable, cnc parts; R2): a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible).
+- `cnc-inside-corner` (warning or error, allowable, cnc parts; R2): from the B-rep, the part's six local axes its setup directions: a concave edge along an axis between two faces parallel to it is sharp, an error (no cutter leaves r = 0; a dog-bone or T-bone relief removes the edge); a concave cylinder along an axis under a third of its depth (Hubs), or 1.25 x the `[cnc] cutter`'s radius, a warning (an error under shop "self"). An edge one of whose faces is reached along its own normal is a floor edge for another setup, not a corner; `Holes` and clip-mount faces never count.
+- `cnc-pocket-depth` (warning, allowable, cnc parts; R2): a floor facing an axis, below the part's top and reached along it: depth over the pocket's narrowest width past 4 x (Hubs). The width, read halfway between the floor and the next level up, is the least of the double-normal chords across its walls, a concave cylinder's own diameter (a dog-bone, a slot's end) and the largest inscribed circle; an open cavity with no two walls facing is a step, not a pocket; `Holes` faces are never walls.
+- `cnc-thin-wall` (warning or error, allowable, cnc parts; R2): the double-normal chords through material between faces, a tapped hole grown to its thread's major diameter: metal warns under 0.8mm and errs under 0.5mm, plastic (wood and MDF too, assumed) 1.5 and 1.0mm (Hubs). Not `thin-wall` (FDM's planar heuristic).
+- `cnc-undercut` (error, allowable, cnc parts; R2): a face no axis reaches by rays (Regli et al., DFMXpress); allow it naming the special cutter. A slot open at both ends reads as reached along it.
+- `cnc-setups` (info, allowable, cnc parts; R2): the fewest axes that reach every reached face (an exact set cover), past two (a design choice).
+- `cnc-stock` (info, allowable, cnc metal parts; R2): the part's box against Gleich C250's cast-plate grid (rolled plate past 30mm) and Hubs' 3mm blank allowance, its mass against its blank's.
+- `cnc-acute-edge` (info, allowable, cnc parts; R2): a knife edge, under 45deg of material (a design choice).
+- `rail-datum` (info, allowable, cnc parts; R2): a plane an `aicad.parts.Rail` stands on, flush: skim it flat to 0.05mm per 200mm (Hiwin MG, Z0/ZF), halved for two rails on one plane or Z1.
 - `belt-mesh` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a loaded pulley with 3 to 5 teeth in mesh (Gates derates it x0.8, 0.6, 0.4: LP&P pp. 68, 104) or wrapped under 60deg (p. 68). The check passes; the build adds the warning with the check's message, at its line.
 - `belt-idler` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a smooth idler under Gates' size for its side, Ø25.4 on the belt's teeth, Ø12.7 on its back (Table 9: 'noise and belt wear may occur').
 - `belt-face` (warning, allowable: a passing `belt_ok` rule that protects quiet running (G2b)): a wrap's face under the belt's width + 1mm flanged or + 3mm unflanged (a pulley), or the belt's width (an idler) (Gates Table 23).
````

Modify `examples/router/lib/router_parts.py`:

````diff
@@ -41,6 +41,7 @@ class Spoilboard(Part):
 
     process = "cnc"
     material = "mdf"
+    shop = "self"  # R2: cut on the machine as its first job: the CNC lints' recommended line is its error line
 
     def build(self):
         self.board = Box(TABLE, TABLE, SPOIL_T)
@@ -105,7 +106,7 @@ class XPlate(Plate):
     def build(self):
         super().build()
         self.plane = Datum.frame(at=(0 * mm, 0 * mm, TOP), normal="+z")
-        self.z_taps = Holes(*tap(M5, 9 * mm),
+        self.z_taps = Holes(*tap(M5, 7 * mm),  # R2: 2.5mm left under the drill (cnc-thin-wall); Z's M5x12 engage 5.5
                             at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                             ).through(self.plane)
         self.back = Datum.frame(at=(0 * mm, 0 * mm, CARRIAGE_TOP), normal="-z")
@@ -195,7 +196,7 @@ class Upright(Part):
                                 at=[xyz(y=y, z=self.axis_z + dz) for y in (144 * mm, 164 * mm)
                                     for dz in (-46 * mm, 46 * mm)]).through(self.face)
         for tag, y in zip("ab", BRACKET_Y):
-            setattr(self, f"bracket_taps_{tag}", Holes(*tap(M5, 12 * mm),
+            setattr(self, f"bracket_taps_{tag}", Holes(*tap(M5, 10 * mm),  # R2: 2.5mm under the drill
                                                       at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                       ).through(self.face))
````

Modify `examples/router/lib/stage.py`:

````diff
@@ -188,10 +188,11 @@ class MotorPlate(Part):
               [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
         self.bed_screws = Holes(hole.clearance(M5, seat="counterbore"), at=pts).through(self.motor_face)
         if self.tap_y != 0 * mm:
-            self.bracket_taps_a = Holes(*tap(M5, 12 * mm), at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm),
+            # R2: a 10mm thread, its drill 12.5 deep, 2.5mm under it in the 15mm plate (cnc-thin-wall)
+            self.bracket_taps_a = Holes(*tap(M5, 10 * mm), at=[xyz(y=self.tap_y, z=self.tap_za - 12 * mm),
                                                                        xyz(y=self.tap_y, z=self.tap_za + 12 * mm)]
                                         ).through(self.motor_face)
-            self.bracket_taps_b = Holes(*tap(M5, 12 * mm), at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm),
+            self.bracket_taps_b = Holes(*tap(M5, 10 * mm), at=[xyz(y=self.tap_y, z=self.tap_zb - 12 * mm),
                                                                        xyz(y=self.tap_y, z=self.tap_zb + 12 * mm)]
                                         ).through(self.motor_face)
         if self.slot_x != 0 * mm:
````

Modify `examples/router/parts/router.py`:

````diff
@@ -131,7 +131,7 @@ R48 over the spindle cable's R45, | CF10_4G15C | sep | CF10_4X05C | across it, 2
 
 The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
 table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above but one:
-feet_ok reads the built pose, and there feet[2] carries 7.97kg (the back left), under its 8kg: a foot-load
+feet_ok reads the built pose, and there feet[2] carries 7.95kg (the back left), under its 8kg: a foot-load
 warning. The table's 5.3kg and X's 10.8kg move the centre of mass 65 x 33mm over the travel, more than five of these
 feet under this base can keep within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed
 for the machine built mid-travel, the first command, where each is within its window.
@@ -174,11 +174,19 @@ in X's axes, 145mm), Z's under its two caps and the spindle (each cap's two M5,
 lifted out of its cradle along +z with the cutter in its collet). Only the caps stand over Z's screws (each group's
 failing reach offered without=[self.cap_a] alone), but they and the spindle go on after the screws in the build.
 
-Machinability (R2, the CNC lints). Every tapped hole is drilled 0.5·D past its thread (Hubs, the cnc-tap-depth lint:
-lib/stage.py's `tap`), through where the plate is thinner than that; the BK10's and BF10's M6 run an M6x40 12.5mm into
-a 13mm thread, 2·d (Nord-Lock's full strength in aluminium), where the thrust runs; the plates' other screws engage
-1.1·d at the least, under 2·d, and short-engagement is allowed, saying why. The taps under M6 are infos (Hubs
-recommends M6).
+Machinability (R2, the CNC lints, every machined part). Every tapped hole is drilled 0.5·D past its thread (Hubs, the
+cnc-tap-depth lint: lib/stage.py's `tap`), through where the plate is thinner than that, and no drill leaves less than
+2.5mm under it (X's plate's Z taps a 7mm thread, the uprights' bracket taps 10mm: at 9 and 12 the relief left 0.5mm,
+which cnc-thin-wall warned); the BK10's and BF10's M6 run an M6x40 12.5mm into a 13mm thread, 2·d (Nord-Lock's full
+strength in aluminium), where the thrust runs; the plates' other screws engage 1.1·d at the least, under 2·d, and
+short-engagement is allowed, saying why. The back right foot stands at y 253, not 250: its M6 tap from below and the
+right bracket's M5 from above left 0.076mm between them at their threads' major diameters (cnc-thin-wall, an error
+under Hubs' 0.5mm). What stays as infos: the taps under M6 (Hubs recommends M6); X's motor plate's two 27.4deg knife
+edges, where the coupler's set-screw channel breaks out of the bed side by 0.45mm (cnc-acute-edge: the channel sits
+where the clamp screw is); the rail faces of the three beds, each pair skimmed to 0.025mm per 200mm (rail-datum,
+Hiwin); the table, X's and Z's plates and X's bed machined in three or four setups (cnc-setups); the stock each part
+comes from (cnc-stock). No inside corner, pocket, undercut or wall past a line: the three trenches read 192, 64 and
+84mm wide, 39 deep. The spoilboard is cut on the machine (`shop = "self"`: the recommended line is its error line).
 
 Not checked (R2): the feet's M6 studs (a stud has no hole for screw_fits).
 """
@@ -205,7 +213,7 @@ CHAIN_Y = 60 * mm                  # the chain's lower run on the beam's top, it
 CHAIN_Z = -26.5 * mm               # across the beam's 53mm top, in its middle
 BASE_X0, BASE_X1 = -295 * mm, 290 * mm
 BASE_Y0, BASE_Y1 = -272 * mm, 272 * mm  # W2: 10mm more at the front, for X's clips
-FEET = [(-270 * mm, -240 * mm), (266 * mm, -240 * mm), (-270 * mm, 250 * mm), (0 * mm, 250 * mm), (266 * mm, 250 * mm)]
+FEET = [(-270 * mm, -240 * mm), (266 * mm, -240 * mm), (-270 * mm, 250 * mm), (0 * mm, 250 * mm), (266 * mm, 253 * mm)]
 Y_MOUNTS = (120 * mm, 215 * mm)    # the Y bed's floor screws into the base, along the Y travel, ±60 across
 TRAY_AT = (-235 * mm, -100 * mm)
 X_JOIN = (3.5 * mm, 150 * mm)  # X's junction on the right upright's front face: in from its outer edge, its height
````

Modify `src/aicad/check_cache.py`:

````diff
@@ -86,7 +86,8 @@ cut's digest is in the host's identity here, so a changed bundle changes the hos
 
 A check that read project files (`read_project_file`) lists them in its entry, which replays only while each reads
 the same (`verdicts._unchanged`), as the whole build's verdicts do. The lints run again whenever the whole build's
-verdicts miss (a tenth of a second on the plotter).
+verdicts miss (a tenth of a second on the plotter; about 2s on the router, R2's CNC lints read every machined
+body's B-rep).
 
 Assumed, as the whole build's verdicts assume: a check is a function of its inputs (`Part.checks()`' contract: no
 clock, environment or file opened directly), aicad's evaluation is deterministic (the build cache's bodies are), and
````

Modify `src/aicad/cnc_rules.py`:

````diff
@@ -94,3 +94,70 @@ def hole_depth_level(ratio: float, shop: str) -> str | None:
 def tap_relief_needed(d: float) -> float:
     """mm: the unthreaded length a blind tapped hole of thread diameter `d` needs below its thread (Hubs: 0.5·D)."""
     return TAP_RELIEF.value * d
+
+
+# --- R2 Task 11: the B-rep lints' numbers -----------------------------------------------------------------------------
+
+HUBS_CORNERS = Source("Hubs, sharp corners in CNC machining", "an internal corner's radius is at least the cutter's; "
+                      "a dog-bone's relief circle sits R/√2 from the corner along its bisector, a T-bone's along one "
+                      "wall", "public", url="https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining")
+DFMXPRESS = Source("SolidWorks DFMXpress, milling rules", "inaccessible features; deep pockets and slots", "maker",
+                   url="http://blogs.solidworks.com/products/solidworks/solidworks-tech-tip-using-dfmxpress")
+REGLI = Source("Regli, Gupta and Nau, Extracting alternative machining features (1994)", "approach directions: a "
+               "feature is accessible from a direction when the tool's path along it leaves the part", "public",
+               url="https://www.cs.umd.edu/~nau/papers/regli1994feature.pdf")
+GLEICH_C250 = Source("Gleich G.AL C250 cast aluminium plate", "EN AW-5083, both faces precision milled, ±0.10mm, in "
+                     "5, 6, 8, 10, 12, 15, 16, 18, 20, 25 and 30mm (and on to 80)", "maker",
+                     url="https://gleich.de/en/products/g-al-c250/")
+GLEICH_6082 = Source("Gleich EN AW-6082-T651 rolled plate", "20, 25, 30, 40, 60 and 80mm, rolled skin, EN 485-3",
+                     "maker", url="https://gleich.de/wp-content/uploads/2021/03/en_en_aw_6082.pdf")
+HIWIN_MG = Source("HIWIN MG miniature guideways (MGN/MGW catalogue, 2023)", "mounting surface flatness 0.050mm per "
+                  "200mm for MG12 ZF/Z0, at least halved for Z1 or two rails on one face (the research's fact-check)",
+                  "maker", url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
+AICAD_SETUPS = Source("aicad's design choice on setups", "more than two setups (the part turned more than once) is "
+                      "worth a look", "typical", note="assumed: no source gives a number; two (a face and its back) "
+                                                      "is a plate's usual count")
+AICAD_ACUTE = Source("aicad's design choice on knife edges", "a material edge under 45deg", "typical",
+                     note="assumed: the feasibility study's line (R2, item 28); a feather edge burrs and bends under a "
+                          "cutter, no source gives an angle")
+
+CORNER_DEPTH = Factor(1 / 3, HUBS)  # a corner's radius at least this x its cavity's depth
+CORNER_TOOL = Factor(1.25, HUBS_COST)  # and this x the cutter's radius: one worked example (5mm on an 8mm tool)
+POCKET_DEPTH = Factor(4.0, HUBS)  # a cavity no deeper than this x its width (recommended; no feasible line)
+WALLS = {  # column -> (recommended, feasible), mm (Hubs)
+    "metal": (sourced(0.8 * mm, HUBS), sourced(0.5 * mm, HUBS)),
+    "plastic": (sourced(1.5 * mm, HUBS), sourced(1.0 * mm, HUBS)),
+}
+SETUPS = Factor(2.0, AICAD_SETUPS)  # an info past this many setups
+PLATE_GRID = tuple(sourced(t * mm, GLEICH_C250) for t in (5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30))
+ROLLED_GRID = tuple(sourced(t * mm, GLEICH_6082) for t in (40, 60, 80))
+STOCK_ALLOWANCE = sourced(3 * mm, HUBS_COST)  # a blank at least this much larger than the part, every dimension
+RAIL_FLAT = sourced(0.05 * mm, HIWIN_MG)  # per RAIL_SPAN, Z0/ZF; half for Z1 or two rails on one face
+RAIL_SPAN = sourced(200 * mm, HIWIN_MG)
+ACUTE = 45.0  # deg, `AICAD_ACUTE`
+
+
+def corner_need(depth: float, cutter: float | None) -> float:
+    """mm: the least inside-corner radius for a cavity `depth` deep: depth/3 (Hubs), and 1.25 x the cutter's radius
+    when `[cnc] cutter=` names its diameter (Hubs' worked example)."""
+    need = CORNER_DEPTH.value * depth
+    if cutter is not None:
+        need = max(need, CORNER_TOOL.value * cutter / 2)
+    return need
+
+
+def stock_for(thickness: float) -> tuple[str, float]:
+    """`(how, mm)`: the plate a part `thickness` thick is cut from: the cast plate itself when its thickness is on the
+    grid; else faced from the next grid size past it plus `STOCK_ALLOWANCE`; past the cast grid, rolled plate; past
+    that, a block."""
+    for t in PLATE_GRID:
+        if abs(t.value - thickness) <= 0.01:
+            return "cast plate", t.value
+    need = thickness + STOCK_ALLOWANCE.value
+    for t in PLATE_GRID:
+        if t.value >= need - 1e-9:
+            return "faced from cast plate", t.value
+    for t in ROLLED_GRID:
+        if t.value >= need - 1e-9:
+            return "faced from rolled plate", t.value
+    return "a block past Gleich's rolled plate (80mm), faced to", need
````

Modify `src/aicad/diagnostics.py`:

````diff
@@ -79,17 +79,23 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips",
              # R2: the CNC lints from features (`kernel.cnc_lints`): a hole's depth, a small hole, a blind tap's relief,
              # a thread under M6
-             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+             "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
+             # R2: the CNC lints from the B-rep (`kernel.cnc_brep`): corners, pockets, walls, undercuts, setups, stock,
+             # knife edges; and the face a rail is screwed to
+             "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock",
+             "cnc-acute-edge", "rail-datum")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
 SCOPABLE = ("thin-wall", "potential-overhang", "unused-port", "port-obstructed", "load-on-brace",
             "load-across-layers", "opening-too-small", "load-unsupported", "load-unstated", "internal-void",
             # R2: the CNC lints, by the feature (and its faces) each flags
-            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner", "cnc-pocket-depth",
+            "cnc-thin-wall", "cnc-undercut", "cnc-acute-edge")
 # R2 spec §6: the lints whose findings may be errors, which fail the build like a failed check until
 # `allow(code, on=, reason=)` silences them, naming why (every other error stops the build and cannot be allowed)
-ALLOWABLE_ERRORS = frozenset({"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth"})
+ALLOWABLE_ERRORS = frozenset({"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-inside-corner",
+                              "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut"})
 # Known error codes that stop the build (spec §4.2 plus the ones aicad adds),
 # named when `allow()` refuses one.
 STOPPING = frozenset({
````

Create `src/aicad/kernel/cnc_brep.py`:

````python
"""The CNC lints read from the B-rep (R2 spec §6 as amended by the feasibility study's items 24–28), on one `cnc`
part's body as modelled (local coordinates), graded by `aicad.cnc_rules`. Setup directions are the part's six local
axes (the machining STEP is in the part's own axes).

- **Reach** (`_Reach`): a face is reached from a direction d when none of its samples' normals faces away from d and a
  ray from each sample (nudged 0.01mm off the face and along d) along d leaves the part (Regli et al.; the spec's ray
  rule). `cnc-undercut` (error): a face no direction reaches. A slot open at both ends reads as reached along it, so a
  T-slot cutter must be named (the allow says which). `cnc-setups` (info): the fewest directions that reach every
  reached face, an exact set cover of at most 6, when more than 2 (a design choice, labelled).
- **Inside corners** (`_corners`): a concave line edge along a setup axis between two faces parallel to it is sharp
  (r = 0, an error: no dog-bone or T-bone leaves one); a concave cylinder along an axis gives its radius (a warning
  under max(h/3, 1.25·r_tool) with `[cnc] cutter=`, else under h/3, h its depth along the axis). A concave edge one
  of whose faces, near it, is reached along its own normal is a floor edge for another setup, not a corner (the
  study's filter: it drops an open notch's back corners, which the notch's open side's setup cuts). `Holes` faces
  are never corners: holes come from their specs.
- **Pockets** (`_pockets`, `cnc-pocket-depth`, a warning past 4 x): a floor is a planar face facing a setup axis,
  below the part's top along it, reached along it, not made by `Holes`. Its cavity is read in the section halfway
  between the floor and the next level facing the axis (the next floor, or the top): the air there, the component over
  the floor (`_cavity`). Its width is the least of the double-normal chords across it between its walls
  (`BRepExtrema_DistShapeShape` of each pair of wall faces, a chord kept when it leaves each end inside that end's
  normal cone: a face's normal, an edge's or a vertex's adjacent faces' cone, `_in_cone`), a concave cylinder's own
  diameter where it spans half a turn or more (a dog-bone, a slot's end), and the diameter of the largest circle
  inscribed in the cavity within the part's box (`_inscribed`: a pocket with no facing walls, a triangle or a taper,
  has a width; and where the double normal reads a length, the inscribed circle is the smaller). `Holes` faces are
  never walls or chord ends. Its depth is from the part's top along the axis.
- **Walls** (`_walls`, `cnc-thin-wall`): the double-normal chords through material between every pair of faces whose
  boxes lie within the warn line (faces sharing an edge or a vertex skipped), each end in its normal cone; a tapped
  hole's wall grown to its thread's major diameter (the study's checker: the router base's taps leave 0.076mm).
  Metal warns under 0.8mm and errs under 0.5mm; plastic (and wood, assumed) 1.5 and 1.0 (Hubs).
- **Knife edges** (`_acute`, `cnc-acute-edge`, an info): an edge whose material angle is under 45°, from its two faces'
  normals at its middle (exact for planes and cylinders).
- **Stock** (`_stock`, `cnc-stock`, an info, metal only): the part's box against Gleich C250's cast-plate grid
  (thickness on the grid: the plate as it comes; else faced from the next size past it plus Hubs' 3mm; past 30mm
  rolled plate), with the part's mass against its blank's.

`BRepExtrema_DistShapeShape` puts a face pair's minimum on their vertices or edges (documented semantics, the study's
item 6): an end is judged by the cone of the faces at its support, never by the support's type alone."""
import itertools
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_SupportType
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.IntTools import IntTools_FClass2d
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_ON, TopAbs_OUT, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Lin, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec

from aicad.kernel.faces import FaceKey, faces_of, plane_normal

AXES = ((0.0, 0.0, 1.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0))
AXIS_NAMES = ("+z", "-z", "+x", "-x", "+y", "-y")
GRID = 3  # samples a side on a face for the reach rays (a 3 x 3 grid, refined to 5 x 5 when none lands on it)
NUDGE = 0.01  # mm: a reach ray starts this far off its face and along its direction
COS = 0.9999  # a direction this close to another is it (0.8deg)
CONE_TOL = 1e-4
BIG = 1e4


def _v(p) -> np.ndarray:
    return np.array((p.X(), p.Y(), p.Z()))


def _unit(v) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


@dataclass(eq=False)
class _Face:
    """One face of the body: its `kind` ("plane", "cyl", "other"), outward `n` (a plane's), a cylinder's `axis`,
    `centre` (a point on the axis) and `r`, whether it is `concave` (its axis on the material's outside: a fillet, a
    bore), its `box`, whether a `Holes` feature made it (`hole`) and how much its wall grows at a thread's major
    diameter (`grow`, a tapped hole's P/2-ish: (d - drill)/2)."""

    face: object
    kind: str
    n: np.ndarray | None
    axis: np.ndarray | None
    centre: np.ndarray | None
    r: float
    concave: bool
    box: Bnd_Box
    hole: bool
    grow: float
    index: int
    offset: float = 0.0  # a plane's: its outward normal dotted with a point on it


@dataclass(eq=False)
class Body:
    """A `cnc` body as the B-rep lints read it, made once (`read`): its faces, edge and vertex adjacency, rays, a
    classifier, its box."""

    shape: object
    faces: list
    by_key: dict
    edge_faces: dict  # FaceKey(edge) -> the records of the faces it bounds
    vertex_faces: dict  # FaceKey(vertex) -> the records of the faces at it
    edges: list  # each edge once
    rays: object
    classifier: object
    lo: np.ndarray
    hi: np.ndarray
    _reach: dict = field(default_factory=dict)

    def face_of(self, face) -> "_Face | None":
        return self.by_key.get(FaceKey(face))

    @property
    def adjacent(self) -> set:
        """`(i, j)`, i < j: the faces sharing an edge or a vertex (they touch: no chord between them), made once."""
        if "_adjacent" not in self.__dict__:
            found = set()
            for m in (self.edge_faces, self.vertex_faces):
                for group in m.values():
                    found.update(itertools.combinations(sorted({g.index for g in group}), 2))
            self.__dict__["_adjacent"] = found
        return self.__dict__["_adjacent"]

    def inside(self, p) -> int:
        self.classifier.Perform(gp_Pnt(*map(float, p)), 1e-6)
        return self.classifier.State()

    def first(self, p, d) -> float | None:
        self.rays.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d))), 1e-7, 1e9)
        if not self.rays.IsDone() or self.rays.NbPnt() == 0:
            return None
        return min(self.rays.WParameter(i) for i in range(1, self.rays.NbPnt() + 1))

    def leaves(self, p, d, n=None) -> bool:
        q = np.asarray(p, float) + NUDGE * np.asarray(d, float)
        if n is not None:
            q = q + NUDGE * np.asarray(n, float)
        return self.first(q, d) is None


def read(node) -> Body:
    """The body of `node` as modelled, with its faces' kinds and their `Holes` tags (a face a `Holes` feature made, or
    a clip's mount cut: W2's `MountCut`, a tapped or clearance hole from the clip's row)."""
    from aicad.core.features import Holes
    from aicad.parts.clips import MountCut

    shape = node.local_body.shape
    table = node.local_body.table.faces
    faces, by_key = [], {}
    for i, f in enumerate(faces_of(shape)):
        s = BRepAdaptor_Surface(f)
        kind, n, axis, centre, r, concave = "other", None, None, None, 0.0, False
        offset = 0.0
        if s.GetType() == GeomAbs_Plane:
            kind, n = "plane", np.array(plane_normal(f))
            offset = float(n @ _v(s.Plane().Location()))
        elif s.GetType() == GeomAbs_Cylinder:
            c = s.Cylinder()
            kind, r = "cyl", c.Radius()
            axis, centre = _v(c.Axis().Direction()), _v(c.Axis().Location())
            u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
            p, nn = _normal_uv(f, (u0 + u1) / 2, (v0 + v1) / 2)
            radial = p - centre - float((p - centre) @ axis) * axis
            concave = nn is not None and float(nn @ radial) < 0  # the outward normal points at the axis
        hole, grow = False, 0.0
        for tag in table.get(FaceKey(f), ()):
            feature = tag.feature
            if isinstance(feature, MountCut):
                hole = True
            if isinstance(feature, Holes):
                hole = True
                spec = feature.spec
                if spec is not None and spec.purpose == "tapped" and kind == "cyl":
                    major = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
                    grow = max(grow, (major - 2 * r) / 2)
        rec = _Face(f, kind, n, axis, centre, r, concave, _box(f), hole, max(grow, 0.0), i, offset)
        faces.append(rec)
        by_key[FaceKey(f)] = rec
    efm, vfm, edges = {}, {}, []  # by exploring each face (OCCT's ancestor map is slow to read from Python)
    for rec in faces:
        for kind, store in ((TopAbs_EDGE, efm), (TopAbs_VERTEX, vfm)):
            explorer = TopExp_Explorer(rec.face, kind)
            while explorer.More():
                key = FaceKey(explorer.Current())
                found = store.setdefault(key, [])
                if not found and kind == TopAbs_EDGE:
                    edges.append(TopoDS.Edge(explorer.Current()))
                if rec not in found:
                    found.append(rec)
                explorer.Next()
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(shape, 1e-6)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = _v(box.CornerMin()), _v(box.CornerMax())
    return Body(shape, faces, by_key, efm, vfm, edges, rays, BRepClass3d_SolidClassifier(shape), lo, hi)


def _normal_uv(face, u, v):
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, p, n)
    m = n.Magnitude()
    return _v(p), (np.array((n.X(), n.Y(), n.Z())) / m if m > 0 else None)


def normal_at(face, p, rec=None) -> np.ndarray | None:
    """The outward unit normal of `face` at the point `p` on it: a plane's own, a cylinder's radial (inward when it is
    concave), any other surface's by projecting `p` on it (its analysis made once, on `rec`)."""
    if rec is not None and rec.kind == "plane":
        return rec.n
    if rec is not None and rec.kind == "cyl":
        q = np.asarray(p, float) - rec.centre
        radial = _unit(q - float(q @ rec.axis) * rec.axis)
        return -radial if rec.concave else radial
    analysis = getattr(rec, "analysis", None) if rec is not None else None
    if analysis is None:
        analysis = ShapeAnalysis_Surface(BRep_Tool.Surface_s(face))
        if rec is not None:
            rec.analysis = analysis
    uv = analysis.ValueOfUV(gp_Pnt(*map(float, p)), 1e-7)
    return _normal_uv(face, uv.X(), uv.Y())[1]


def _normal(body, face, p) -> np.ndarray | None:
    return normal_at(face, p, body.face_of(face))


def _adjacent(m: dict, shape) -> list:
    """The records of the faces an edge or a vertex bounds (`Body.edge_faces`, `vertex_faces`)."""
    return m.get(FaceKey(shape), [])


def _in_cone(w, normals, tangent=None) -> bool:
    """Whether the unit direction `w` lies in the convex cone of the unit `normals` (one: within 0.8deg of it; an
    edge's two: square to its `tangent` and a non-negative sum of them; a vertex's: in the cone of some three)."""
    if not normals:
        return False
    if any(float(w @ n) > COS for n in normals):
        return True
    if len(normals) == 1:
        return False
    if tangent is not None and abs(float(w @ tangent)) > 1e-3:
        return False
    for k in (2, 3):
        for group in itertools.combinations(normals, k):
            a = np.array(group).T
            coef, *_ = np.linalg.lstsq(a, w, rcond=None)
            if (coef >= -CONE_TOL).all() and float(np.linalg.norm(a @ coef - w)) < 1e-3:
                return True
    return False


def _end_ok(body: Body, ext, k: int, which: int, face, w, sign: float) -> bool:
    """Whether a chord leaving solution `k`'s point on shape `which` (`face`) along `w` is normal to the boundary
    there: `sign` 1 for a chord into the air (a pocket's width: `w` in the outward cone), -1 into the material (a
    wall: `-w` in it). The cone is the face's normal, or at an edge or a vertex the normals there of every face it
    bounds."""
    st = ext.SupportTypeShape1(k) if which == 1 else ext.SupportTypeShape2(k)
    p = _v(ext.PointOnShape1(k) if which == 1 else ext.PointOnShape2(k))
    target = sign * w
    n = _normal(body, face, p)
    if n is not None and float(n @ target) > COS:
        return True
    if st == BRepExtrema_SupportType.BRepExtrema_IsInFace:
        return False
    support = ext.SupportOnShape1(k) if which == 1 else ext.SupportOnShape2(k)
    tangent = None
    if st == BRepExtrema_SupportType.BRepExtrema_IsOnEdge:
        edge = TopoDS.Edge(support)
        recs = _adjacent(body.edge_faces, edge)
        curve = BRepAdaptor_Curve(edge)
        t = ext.ParOnEdgeS1(k) if which == 1 else ext.ParOnEdgeS2(k)
        t = t[0] if isinstance(t, tuple) else t  # OCP returns the out-parameter in a tuple
        d1 = gp_Vec()
        pnt = gp_Pnt()
        curve.D1(t, pnt, d1)
        tangent = _unit(np.array((d1.X(), d1.Y(), d1.Z())))
    else:
        recs = _adjacent(body.vertex_faces, TopoDS.Vertex(support))
    normals = [m for m in (normal_at(r.face, p, r) for r in recs) if m is not None]
    return _in_cone(target, normals, tangent)


def _chords(body: Body, fa: _Face, fb: _Face, sign: float, band=None, axis=None) -> list:
    """The double-normal chords between faces `fa` and `fb` that `BRepExtrema_DistShapeShape` finds: `[(length, mid,
    p, q)]`; `sign` 1 across air (its middle not in the material), -1 through material (its middle in it). `axis` and
    `band`: a chord square to the axis, its middle within the band along it."""
    ext = BRepExtrema_DistShapeShape(fa.face, fb.face)
    if not ext.IsDone():
        return []
    out = []
    for k in range(1, ext.NbSolution() + 1):
        p, q = _v(ext.PointOnShape1(k)), _v(ext.PointOnShape2(k))
        length = float(np.linalg.norm(q - p))
        if length < 1e-6:
            continue
        w = (q - p) / length
        if axis is not None and abs(float(w @ axis)) > 0.02:
            continue
        mid = (p + q) / 2
        if band is not None and not (band[0] - 1e-6 <= float(mid @ axis) <= band[1] + 1e-6):
            continue
        if not (_end_ok(body, ext, k, 1, fa.face, w, sign) and _end_ok(body, ext, k, 2, fb.face, -w, sign)):
            continue
        state = body.inside(mid)
        if (sign > 0 and state == TopAbs_IN) or (sign < 0 and state == TopAbs_OUT):
            continue
        out.append((length, mid, p, q))
    return out


# --- reach: undercuts and setups ---------------------------------------------------------------------------------


def samples(face, n: int = GRID) -> list:
    """Up to n x n points inside `face` (a UV grid classified against its own boundary) with the outward normal at
    each; a finer grid when none lands on it."""
    from OCP.TopAbs import TopAbs_IN as IN

    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    cls = IntTools_FClass2d(face, 1e-7)
    for m in (n, 5, 9):
        out = []
        for i in range(m):
            for j in range(m):
                u, v = u0 + (u1 - u0) * (i + 0.5) / m, v0 + (v1 - v0) * (j + 0.5) / m
                if cls.Perform(gp_Pnt2d(u, v)) == IN:
                    p, nn = _normal_uv(face, u, v)
                    if nn is not None:
                        out.append((p, nn))
        if out:
            return out
    return []


def reached(body: Body, f: _Face) -> tuple:
    """The axes (indices into `AXES`) from which face `f` is reached, made once per face."""
    if f.index in body._reach:
        return body._reach[f.index]
    pts = samples(f.face)
    found = []
    for k, d in enumerate(AXES):
        dd = np.array(d)
        if not pts or any(float(n @ dd) < -1e-6 for _, n in pts):
            continue
        if all(body.leaves(p, dd, n) for p, n in pts):
            found.append(k)
    body._reach[f.index] = tuple(found)
    return body._reach[f.index]


def setup_cover(sets: list) -> tuple:
    """The fewest axes (indices) whose union covers every face's reaching set in `sets` (an exact set cover over the
    six axes); () when there is none to cover."""
    sets = [s for s in sets if s]
    if not sets:
        return ()
    for k in range(1, len(AXES) + 1):
        for combo in itertools.combinations(range(len(AXES)), k):
            chosen = set(combo)
            if all(chosen & set(s) for s in sets):
                return combo
    return tuple(range(len(AXES)))


# --- corners ---------------------------------------------------------------------------------------------------------


def _along(t) -> int | None:
    """The axis (an index into AXES, the + one) a unit vector runs along, or None."""
    for k in (0, 2, 4):
        if abs(float(t @ np.array(AXES[k]))) > COS:
            return k
    return None


def _parallel_to(f: _Face, t) -> bool:
    if f.kind == "plane":
        return abs(float(f.n @ t)) < 1e-6
    if f.kind == "cyl":
        return abs(float(f.axis @ t)) > COS
    return False


def corners(body: Body) -> list:
    """`[(r, h, axis, faces, point)]`: each inside corner along a setup axis (see the module's docstring), r 0 for a
    sharp one, h its depth along the axis."""
    out = []
    for f in body.faces:
        if f.kind == "cyl" and f.concave and not f.hole:
            k = _along(f.axis)
            if k is None or not {k, k + 1} & set(reached(body, f)):
                continue  # a floor's fillet along another axis: the tool along this one never meets it
            a = np.array(AXES[k])
            lo = min(float(_v(c) @ a) for c in (f.box.CornerMin(), f.box.CornerMax()))
            hi = max(float(_v(c) @ a) for c in (f.box.CornerMin(), f.box.CornerMax()))
            out.append((f.r, hi - lo, k, (f.face,), f.centre))
    explorer = TopExp_Explorer(body.shape, TopAbs_EDGE)
    seen = set()
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Line:
            continue
        t = _v(curve.Line().Direction())
        k = _along(t)
        if k is None:
            continue
        recs = _adjacent(body.edge_faces, edge)
        if len(recs) != 2 or any(r.hole or not _parallel_to(r, t) for r in recs):
            continue
        faces = [r.face for r in recs]
        u0, u1 = curve.FirstParameter(), curve.LastParameter()
        mid = _v(curve.Value((u0 + u1) / 2))
        if (round(float(mid[0]), 6), round(float(mid[1]), 6), round(float(mid[2]), 6), k) in seen:
            continue
        seen.add((round(float(mid[0]), 6), round(float(mid[1]), 6), round(float(mid[2]), 6), k))
        n1, n2 = normal_at(faces[0], mid, recs[0]), normal_at(faces[1], mid, recs[1])
        if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
            continue  # a smooth edge: a fillet's tangent line
        if not (body.inside(mid + 0.01 * n1 - 0.01 * n2) == TopAbs_IN
                and body.inside(mid + 0.01 * n2 - 0.01 * n1) == TopAbs_IN):
            continue  # convex
        # a floor edge for another setup: one face, near the edge, reached along its own normal
        if body.leaves(mid + 0.05 * n2, n1) or body.leaves(mid + 0.05 * n1, n2):
            continue
        if not any({k, k + 1} & set(reached(body, r)) for r in recs):
            continue  # neither wall is reached along the edge: not a corner a cutter along it makes
        out.append((0.0, abs(u1 - u0), k, tuple(faces), mid))
    return out


# --- pockets ---------------------------------------------------------------------------------------------------------


def _extent(body: Body, d) -> tuple[float, float]:
    corners_ = np.array([[x, y, z] for x in (body.lo[0], body.hi[0]) for y in (body.lo[1], body.hi[1])
                         for z in (body.lo[2], body.hi[2])])
    h = corners_ @ np.asarray(d, float)
    return float(h.min()), float(h.max())


def floors(body: Body) -> list:
    """`[(face record, axis index, height, top)]`: each planar face facing a setup axis, below the part's top along it,
    reached along it, not made by `Holes`."""
    out = []
    for f in body.faces:
        if f.kind != "plane" or f.hole:
            continue
        for k, d in enumerate(AXES):
            dd = np.array(d)
            if float(f.n @ dd) < COS:
                continue
            top = _extent(body, dd)[1]
            h = float(_v(f.box.CornerMin()) @ dd) if dd.sum() > 0 else float(_v(f.box.CornerMax()) @ dd)
            if h >= top - 1e-3 or k not in reached(body, f):
                continue
            out.append((f, k, h, top))
    return out


def _levels(body: Body, k: int) -> list:
    dd = np.array(AXES[k])
    hs = set()
    for f in body.faces:
        if f.kind == "plane" and float(f.n @ dd) > COS:
            hs.add(round(float(_v(f.box.CornerMin()) @ dd) if dd.sum() > 0 else float(_v(f.box.CornerMax()) @ dd), 6))
    return sorted(hs)


def _cavity(body: Body, f: _Face, k: int, h0: float, top: float):
    """`(level, air face, plane frame)`: the air in the section halfway between the floor and the next level facing
    the axis, the component over a point of the floor; None when OCCT cannot cut it."""
    dd = np.array(AXES[k])
    above = [x for x in _levels(body, k) if x > h0 + 1e-4] + [top]
    level = (h0 + min(above)) / 2
    plane = gp_Pln(gp_Pnt(*(level * dd)), gp_Dir(*dd))
    big = BRepBuilderAPI_MakeFace(plane, -BIG, BIG, -BIG, BIG).Face()
    common = BRepAlgoAPI_Common(body.shape, big)
    if not common.IsDone():
        return None
    material = common.Shape()
    margin = 5.0
    lo, hi = body.lo - margin, body.hi + margin
    # the plane's own axes: a face made on it takes its (u, v) bounds in them (its location projects to 0 on each)
    u, v = _v(plane.Position().XDirection()), _v(plane.Position().YDirection())
    us = [float(c @ u) for c in _box_corners(lo, hi)]
    vs = [float(c @ v) for c in _box_corners(lo, hi)]
    frame = BRepBuilderAPI_MakeFace(plane, min(us), max(us), min(vs), max(vs)).Face()
    cut = BRepAlgoAPI_Cut(frame, material)
    if not cut.IsDone():
        return None
    probe = None
    for p, _ in samples(f.face, 5):
        probe = p - float(p @ dd) * dd + level * dd
        break
    if probe is None:
        return None
    explorer = TopExp_Explorer(cut.Shape(), TopAbs_FACE)
    while explorer.More():
        air = TopoDS.Face(explorer.Current())
        explorer.Next()
        surface = BRep_Tool.Surface_s(air)
        uv = ShapeAnalysis_Surface(surface).ValueOfUV(gp_Pnt(*probe), 1e-7)
        state = BRepClass_FaceClassifier(air, uv, 1e-6).State()
        if state in (TopAbs_IN, TopAbs_ON):
            return level, air, (u, v, dd)
    return None


def _box_corners(lo, hi):
    return [np.array((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _walls_of(body: Body, air, axis) -> tuple[list, bool]:
    """`(walls, open)`: the body's faces bounding the air face `air` (each boundary edge's middle on the face), but
    `Holes` faces; `open` when some boundary edge lies on no face of the body (the stock frame round an open
    cavity)."""
    out, is_open = [], False
    explorer = TopExp_Explorer(air, TopAbs_EDGE)
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        c = BRepAdaptor_Curve(edge)
        mid = _v(c.Value((c.FirstParameter() + c.LastParameter()) / 2))
        point = BRepBuilderAPI_MakeVertex(gp_Pnt(*mid)).Vertex()
        found = None
        for f in body.faces:
            box = Bnd_Box()
            box.Add(f.box)
            box.Enlarge(1e-4)
            if box.IsOut(gp_Pnt(*mid)):
                continue
            ext = BRepExtrema_DistShapeShape(point, f.face)
            if ext.IsDone() and ext.Value() < 1e-5:
                found = f
                break
        if found is None:
            is_open = True
        elif not found.hole and found not in out:
            out.append(found)
    return out, is_open


def _segments(air, walls, frame) -> list:
    """The air face's boundary on the walls as 2D pieces in the frame (u, v): `("line", a, b)` and `("arc", c, x, y,
    r, u0, u1)` (a circle's centre, its own x and y axes in the plane, radius and parameter range), each on a wall face
    (a `Holes` face's or the frame's are not obstacles to an inscribed circle)."""
    u, v, _ = frame
    out = []
    explorer = TopExp_Explorer(air, TopAbs_EDGE)
    keys = [w.face for w in walls]
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        c = BRepAdaptor_Curve(edge)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        mid = _v(c.Value((u0 + u1) / 2))
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*mid)).Vertex()
        if not any(_touches(vertex, face) for face in keys):
            continue
        two = lambda p: np.array((float(p @ u), float(p @ v)))  # noqa: E731
        if c.GetType() == GeomAbs_Line:
            out.append(("line", two(_v(c.Value(u0))), two(_v(c.Value(u1)))))
        elif c.GetType() == GeomAbs_Circle:
            circ = c.Circle()
            out.append(("arc", two(_v(circ.Location())), two(_v(circ.XAxis().Direction())),
                        two(_v(circ.YAxis().Direction())), circ.Radius(), u0, u1))
        else:  # any other curve: a fine polyline (a chord lies inside a convex arc: the distance errs short)
            pts = [two(_v(c.Value(u0 + (u1 - u0) * i / 64))) for i in range(65)]
            out += [("line", a, b) for a, b in zip(pts, pts[1:])]
    return out


def _touches(vertex, face) -> bool:
    ext = BRepExtrema_DistShapeShape(vertex, face)
    return ext.IsDone() and ext.Value() < 1e-5


def _distance(points, pieces) -> np.ndarray:
    """Each 2D point's distance to the nearest piece: a segment's, or an arc's (to its circle where the point's angle
    lies in its range, else to its nearer end)."""
    best = np.full(len(points), np.inf)
    for piece in pieces:
        if piece[0] == "line":
            _, a, b = piece
            e = b - a
            L2 = float(e @ e)
            t = np.clip(((points - a) @ e) / L2, 0.0, 1.0) if L2 > 0 else np.zeros(len(points))
            d = np.linalg.norm(points - (a + t[:, None] * e), axis=1)
        else:
            _, c, x, y, r, u0, u1 = piece
            q = points - c
            angle = np.mod(np.arctan2(q @ y, q @ x) - u0, 2 * math.pi)
            on = angle <= (u1 - u0) + 1e-12
            ends = [c + r * (math.cos(t) * x + math.sin(t) * y) for t in (u0, u1)]
            d_end = np.minimum(*(np.linalg.norm(points - p, axis=1) for p in ends))
            d = np.where(on, np.abs(np.linalg.norm(q, axis=1) - r), d_end)
        best = np.minimum(best, d)
    return best


def _inscribed(body: Body, air, walls, frame) -> float | None:
    """The diameter of the largest circle in the air face within the part's box, touching no wall (`_segments`): a
    24 x 24 grid over the box, then its three best points each refined on finer grids until the step is 1µm."""
    u, v, dd = frame
    pieces = _segments(air, walls, frame)
    if not pieces:
        return None
    us = [float(c @ u) for c in _box_corners(body.lo, body.hi)]
    vs = [float(c @ v) for c in _box_corners(body.lo, body.hi)]
    lo, hi = np.array((min(us), min(vs))), np.array((max(us), max(vs)))
    explorer = TopExp_Explorer(air, TopAbs_VERTEX)
    level = float(_v(BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))) @ dd)
    analysis = ShapeAnalysis_Surface(BRep_Tool.Surface_s(air))
    memo = {}

    def inside(p2) -> bool:
        key = (round(float(p2[0]), 9), round(float(p2[1]), 9))
        if key not in memo:
            p3 = p2[0] * u + p2[1] * v + level * dd
            uv = analysis.ValueOfUV(gp_Pnt(*p3), 1e-7)
            memo[key] = BRepClass_FaceClassifier(air, uv, 1e-6).State() == TopAbs_IN
        return memo[key]

    def best_of(grid, floor):
        grid = grid[(grid >= lo - 1e-9).all(axis=1) & (grid <= hi + 1e-9).all(axis=1)]
        if not len(grid):
            return []
        dist = _distance(grid, pieces)
        out = []
        for i in np.argsort(-dist):
            if dist[i] <= floor:
                break
            if inside(grid[i]):
                out.append((float(dist[i]), grid[i]))
                if len(out) == 3:
                    break
        return out

    n = 24
    xs, ys = np.linspace(lo[0], hi[0], n), np.linspace(lo[1], hi[1], n)
    seeds = best_of(np.array([(x, y) for x in xs for y in ys]), 0.0)
    step = (hi - lo) / (n - 1)
    best = 0.0
    for r, at in seeds:
        size = step.copy()
        while size.max() > 1e-3:
            xs = np.linspace(at[0] - size[0], at[0] + size[0], 9)
            ys = np.linspace(at[1] - size[1], at[1] + size[1], 9)
            found = best_of(np.array([(x, y) for x in xs for y in ys]), r - 1e-12)
            if found:
                r, at = found[0]
            size = size / 4
        best = max(best, r)
    return 2 * best if best > 0 else None


def pocket_width(body: Body, f: _Face, k: int, h0: float, top: float, limit: float = math.inf):
    """`(width, how, level, cavity)` of the pocket over floor `f` along axis k (see the module's docstring), `cavity` a
    signature of its air (the axis, the level and its area: floors of one pocket read one cavity), or None: no cavity,
    an open one with no two walls facing (a step on the outside, not a pocket), or (with `limit`) no width under it:
    the lint asks only whether the width is under depth/4, so wall pairs further apart are never measured."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    found = _cavity(body, f, k, h0, top)
    if found is None:
        return None
    level, air, frame = found
    dd = frame[2]
    walls, is_open = _walls_of(body, air, dd)
    if not walls:
        return None
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(air, props)
    cavity = (k, round(level, 4), round(props.Mass(), 2))
    band = (min(h0, level), max(h0, level) + abs(level - h0))
    best, how = limit, None
    for i, fa in enumerate(walls):
        if fa.kind == "cyl" and fa.concave and abs(float(fa.axis @ dd)) > COS:
            u0, u1, _, _ = BRepTools.UVBounds_s(fa.face)
            if abs(u1 - u0) >= math.pi - 1e-6 and 2 * fa.r < best:
                best, how = 2 * fa.r, "its own diameter (a dog-bone or a slot's end)"
        for fb in walls[i + 1:]:
            gap = fa.box.Distance(fb.box)
            if gap >= best or tuple(sorted((fa.index, fb.index))) in body.adjacent or not _facing(fa, fb) \
                    or not _facing(fb, fa):
                continue
            for length, *_ in _chords(body, fa, fb, 1.0, band, dd):
                if length < best:
                    best, how = length, "across its walls (a double normal)"
    if is_open and how is None:
        return None  # open, no two walls facing (under the limit): a step, not a pocket
    inscribed = _inscribed(body, air, walls, frame)
    if inscribed is not None and inscribed < best - 1e-3:  # within 1µm of a double normal, the double normal
        best, how = inscribed, "its largest inscribed circle"
    if how is None:
        return None
    return best, how, level, cavity


def _facing(fa: _Face, fb: _Face) -> bool:
    """Whether some of `fb` lies in front of the plane `fa` (its box past it along its outward normal): no chord across
    air leaves a plane toward what is behind it. A face that is not a plane faces everything."""
    if fa.kind != "plane":
        return True
    corners_ = _box_corners(_v(fb.box.CornerMin()), _v(fb.box.CornerMax()))
    return max(float(c @ fa.n) for c in corners_) > fa.offset + 1e-6


# --- walls -----------------------------------------------------------------------------------------------------------


def thin_walls(body: Body, limit: float) -> list:
    """`[(thickness, fa, fb, mid, grown)]`: each double-normal chord through material thinner than `limit` (mm), a
    tapped hole's wall grown to its thread's major diameter where the chord leaves it radially (`grown`, mm: how much
    that took off; see the module's docstring)."""
    grow_max = max((f.grow for f in body.faces), default=0.0)
    reach = limit + 2 * grow_max
    adjacent = body.adjacent  # faces sharing an edge or a vertex touch: their distance is 0, no wall between them
    out = []
    faces = body.faces
    lo = np.array([_v(f.box.CornerMin()) for f in faces])
    hi = np.array([_v(f.box.CornerMax()) for f in faces])
    for i, fa in enumerate(faces):  # the boxes' gaps, a face against every later one at once
        gap = np.maximum(0.0, np.maximum(lo[i + 1:] - hi[i], lo[i] - hi[i + 1:]))
        for j in np.nonzero(np.linalg.norm(gap, axis=1) <= reach)[0]:
            fb = faces[i + 1 + int(j)]
            if (fa.index, fb.index) in adjacent:
                continue
            for length, mid, p, q in _chords(body, fa, fb, -1.0):
                w = (q - p) / length
                grown = _grown(fa, w) + _grown(fb, w)
                if length - grown < limit - 1e-9:
                    out.append((length - grown, fa, fb, mid, grown))
    return out


def _grown(f: _Face, w) -> float:
    """How far a tapped hole's wall `f` moves toward a chord along `w` at its thread's major diameter: its growth when
    the chord runs radially from it (square to its axis), else none (a chord from its floor's edge along the axis)."""
    if f.grow <= 0 or f.axis is None or abs(float(w @ f.axis)) > 1e-3:
        return 0.0
    return f.grow


# --- knife edges -----------------------------------------------------------------------------------------------------


def acute_edges(body: Body, limit_deg: float = 45.0) -> list:
    """`[(angle_deg, faces, mid)]`: each edge whose material angle at its middle is under `limit_deg`."""
    out = []
    for edge in body.edges:
        if BRep_Tool.Degenerated_s(edge):
            continue
        recs = _adjacent(body.edge_faces, edge)
        if len(recs) != 2:
            continue
        faces = tuple(r.face for r in recs)
        c = BRepAdaptor_Curve(edge)
        mid = _v(c.Value((c.FirstParameter() + c.LastParameter()) / 2))
        n1, n2 = normal_at(faces[0], mid, recs[0]), normal_at(faces[1], mid, recs[1])
        if n1 is None or n2 is None:
            continue
        between = math.degrees(math.acos(max(-1.0, min(1.0, float(n1 @ n2)))))
        if 180.0 - between >= limit_deg - 1e-6:
            continue  # a material angle under the limit needs normals more than 180 - limit apart (a convex edge)
        convex = body.inside(mid - 0.01 * _unit(n1 + n2)) == TopAbs_IN
        material = 180.0 - between if convex else 180.0 + between
        if material < limit_deg - 1e-6:
            out.append((material, tuple(faces), mid))
    return out
````

Modify `src/aicad/kernel/cnc_lints.py`:

````diff
@@ -21,6 +21,9 @@ from aicad import cnc_rules as rules
 from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
 
 FEATURE_CODES = ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
+# R2 Task 11: read from the B-rep (`kernel.cnc_brep`)
+BREP_CODES = ("cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock",
+              "cnc-acute-edge")
 SIDE = 0.25  # mm: the beside-the-bore ray runs this far out from the bore's wall, in the material
 SKIPPED = ("belt_clamp", "nut_trap", "panel")  # not round bores a drill makes: their pockets are milled
 LEVELS = {"error": ERROR, "warning": WARNING, "info": INFO}
@@ -31,7 +34,7 @@ def findings(node, profile) -> list[Diagnostic]:
     memo = node.__dict__.get("_cnc_findings")
     if memo is not None and memo[0] is profile:
         return memo[1]
-    found = feature_findings(node, profile)
+    found = feature_findings(node, profile) + brep_findings(node, profile)
     node.__dict__["_cnc_findings"] = (profile, found)
     return found
 
@@ -159,6 +162,161 @@ def feature_findings(node, profile) -> list[Diagnostic]:
     return out
 
 
+def _group(found: list) -> list:
+    """Findings of one code made by the same features merged (`(code, key, reading)`, the key the lines of the
+    features behind their faces): each group a list, its readings in order."""
+    groups: dict = {}
+    for f in found:
+        groups.setdefault((f[0], f[1]), []).append(f)
+    return list(groups.values())
+
+
+def brep_findings(node, profile) -> list[Diagnostic]:
+    """The B-rep lints over `node`'s body (see `kernel.cnc_brep`): corners, pockets, walls, undercuts, setups, stock and
+    knife edges, each graded by `aicad.cnc_rules`, grouped by the faces' features (one diagnostic each, its worst
+    reading and the count)."""
+    from aicad.kernel import cnc_brep as brep
+    from aicad.kernel.lint import _face_names, _face_sources
+    from aicad.process import material_of, shop_of
+
+    part = node.part
+    shop = shop_of(part, profile).value
+    selfish = " (shop \"self\": the recommended line is the error line)" if shop == "self" else ""
+    material = material_of(part, profile)
+    column, assumed = rules.material_column(material.value)
+    names, source = _face_names(node), _face_sources(node)
+    body = brep.read(node)
+    cutter = profile.cnc_cutter.value if profile.cnc_cutter is not None else None
+    out = []
+
+    def flags_of(faces):  # what groups readings: the lines of the features behind each face
+        return frozenset(source(f) for f in faces)
+
+    def faces_text(faces) -> str:
+        return " and ".join(dict.fromkeys(names(f) for f in faces))
+
+    # cnc-undercut, then cnc-setups (the faces some axis reaches); a hole's faces come from its spec (a modelled
+    # thread's flanks face every way: drilled and tapped along its axis, never an undercut)
+    unreached = [f for f in body.faces if not f.hole and not brep.reached(body, f)]
+    for group in _group([("cnc-undercut", flags_of([f.face]), f) for f in unreached]):
+        f = group[0][2]
+        faces = [g[2].face for g in group]
+        out.append(_diag("error", "cnc-undercut", part,
+                         f"{faces_text(faces)}: no setup reaches "
+                         f"{'it' if len(group) == 1 else f'these {len(group)} faces'}"
+                         f" (rays from it along each of the part's six axes it does not face away from meet the part: "
+                         f"{rules.REGLI.title}; {rules.DFMXPRESS.title}); fix: open it to an axis, or allow("
+                         f"'cnc-undercut', on=..., reason=\"a T-slot cutter\" or the special cutter that reaches it)",
+                         source, faces, measured="no axis", expected="an axis reaches it",
+                         location=tuple(brep.samples(f.face)[0][0]) if brep.samples(f.face) else None))
+    cover = brep.setup_cover([brep.reached(body, f) for f in body.faces])
+    if len(cover) > rules.SETUPS.value:
+        axes = ", ".join(brep.AXIS_NAMES[i] for i in cover)
+        out.append(_diag("info", "cnc-setups", part,
+                         f"{part.path}: machined in {len(cover)} setups ({axes}), the fewest whose axes reach every "
+                         f"face ({rules.REGLI.title}); more than {rules.SETUPS.value:g} ({rules.AICAD_SETUPS.title}): "
+                         f"each setup is a fixturing and a datum to hold; a face moved or opened to an axis already "
+                         f"used saves one", source, [], measured=f"{len(cover)} setups",
+                         expected=f"<= {rules.SETUPS.value:g}"))
+    # cnc-inside-corner
+    found = []
+    for r, h, k, faces, point in brep.corners(body):
+        need = rules.corner_need(h, cutter)
+        if r <= 1e-9:
+            level = "error"
+        elif r < need - 1e-9:
+            level = rules.graded(True, False, shop)
+        else:
+            continue
+        found.append(("cnc-inside-corner", flags_of(faces), (r, h, k, faces, point, need, level)))
+    for group in _group(found):
+        r, h, k, faces, point, need, level = min((g[2] for g in group), key=lambda x: x[0])
+        if any(g[2][6] == "error" for g in group):
+            level = "error"
+        axis = brep.AXIS_NAMES[k]
+        tool = f", 1.25 x the [cnc] cutter's {cutter / 2:g}mm radius ({rules.HUBS_COST.title})" if cutter else ""
+        many = f" ({len(group)} corners)" if len(group) > 1 else ""
+        what = (f"a sharp inside corner along {axis}, {h:.1f}mm deep{many}: no cutter leaves r = 0 (with no dog-bone "
+                f"or T-bone relief, {rules.HUBS_CORNERS.title})" if r <= 1e-9 else
+                f"an inside corner r{r:g} along {axis}, {h:.1f}mm deep{many}: under {need:.2f}mm (a third of its "
+                f"depth, {rules.HUBS.title}{tool}){selfish}")
+        out.append(_diag(level, "cnc-inside-corner", part,
+                         f"{faces_text(faces)}: {what}; fix: round it to r ≥ {need:.2f}mm (a fillet, or a rounded "
+                         f"sketch corner), or relieve it with a dog-bone (a cutter-sized hole centred R/√2 along the "
+                         f"corner's bisector); or allow('cnc-inside-corner', on=..., reason=...)", source, faces,
+                         measured=f"r {r:g}mm", expected=f"r >= {need:.2f}mm", location=tuple(point)))
+    # cnc-pocket-depth
+    seen, found = set(), []
+    for f, k, h0, top in brep.floors(body):
+        depth = top - h0
+        got = brep.pocket_width(body, f, k, h0, top, depth / rules.POCKET_DEPTH.value)
+        if got is None:
+            continue
+        width, how, level_at, cavity = got
+        if cavity in seen:
+            continue
+        seen.add(cavity)
+        found.append(("cnc-pocket-depth", flags_of([f.face]), (depth, width, how, k, f)))
+    for group in _group(found):
+        depth, width, how, k, f = max((g[2] for g in group), key=lambda x: x[0] / x[1])
+        level = rules.graded(True, False, shop)
+        out.append(_diag(level, "cnc-pocket-depth", part,
+                         f"{names(f.face)}: a pocket {depth:.1f}mm deep along {brep.AXIS_NAMES[k]} and {width:.2f}mm "
+                         f"wide ({how}): {depth / width:.1f} x its width, over {rules.HUBS.title}'s "
+                         f"{rules.POCKET_DEPTH.value:g} x{selfish}; fix: a shallower pocket, or wider where it is "
+                         f"narrowest; or allow('cnc-pocket-depth', on=..., reason=...)", source, [f.face],
+                         measured=f"{depth / width:.1f} x width", expected=f"<= {rules.POCKET_DEPTH.value:g} x width",
+                         location=tuple(brep.samples(f.face)[0][0]) if brep.samples(f.face) else None))
+    # cnc-thin-wall
+    recommended, feasible = rules.WALLS[column]
+    column_text = (f"{column}" + (f", {rules.PLASTIC_FOR_WOOD.note.removeprefix('assumed: ')}, assumed" if assumed
+                                  else ""))
+    found = []
+    for t, fa, fb, mid, grown in brep.thin_walls(body, recommended.value):
+        level = rules.graded(True, t < feasible.value - 1e-9, shop)
+        found.append(("cnc-thin-wall", flags_of([fa.face, fb.face]), (t, fa, fb, mid, level, grown)))
+    for group in _group(found):
+        t, fa, fb, mid, level, grown = min((g[2] for g in group), key=lambda x: x[0])
+        if any(g[2][4] == "error" for g in group):
+            level = "error"
+        tapped = f" (a tapped hole at its thread's major diameter: {grown:.2f}mm off the drill's)" if grown > 0 else ""
+        out.append(_diag(level, "cnc-thin-wall", part,
+                         f"{faces_text([fa.face, fb.face])}: a {t:.3f}mm wall{tapped}, under {rules.HUBS.title}'s "
+                         f"{recommended} recommended ({feasible} feasible) in {column_text}{selfish}; fix: move them "
+                         f"apart, or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)", source,
+                         [fa.face, fb.face], measured=f"{t:.3f}mm", expected=f">= {recommended}",
+                         location=tuple(mid)))
+    # cnc-acute-edge
+    acute = brep.acute_edges(body, rules.ACUTE)
+    for group in _group([("cnc-acute-edge", flags_of(list(faces)), (a, faces, mid)) for a, faces, mid in acute]):
+        a, faces, mid = min((g[2] for g in group), key=lambda x: x[0])
+        many = f" ({len(group)} edges)" if len(group) > 1 else ""
+        out.append(_diag("info", "cnc-acute-edge", part,
+                         f"{faces_text(faces)}: a knife edge, {a:.1f}deg of material{many}, under {rules.ACUTE:g}deg "
+                         f"({rules.AICAD_ACUTE.title}): it burrs and bends under a cutter; move the features apart, or "
+                         f"break the edge", source, list(faces), measured=f"{a:.1f}deg",
+                         expected=f">= {rules.ACUTE:g}deg", location=tuple(mid)))
+    # cnc-stock
+    if column == "metal":
+        size = sorted(float(x) for x in body.hi - body.lo)
+        how, plate = rules.stock_for(size[0])
+        blank = (plate, size[1] + rules.STOCK_ALLOWANCE.value, size[2] + rules.STOCK_ALLOWANCE.value)
+        density = material.density.value if material.density is not None else None
+        from aicad.kernel.faces import volume
+
+        mass = volume(node.local_body.shape) * density / 1000 if density else None
+        stock_mass = blank[0] * blank[1] * blank[2] * density / 1000 if density else None
+        share = f"; the part {mass:.0f}g of its blank's {stock_mass:.0f}g ({100 * mass / stock_mass:.0f}%)" \
+            if mass and stock_mass else ""
+        source_title = rules.GLEICH_C250.title if "cast" in how else rules.GLEICH_6082.title
+        out.append(_diag("info", "cnc-stock", part,
+                         f"{part.path}: {size[0]:g} x {size[1]:g} x {size[2]:g}mm, {how} {plate:g}mm ({source_title}),"
+                         f" a {blank[0]:g} x {blank[1]:g} x {blank[2]:g}mm blank ({rules.STOCK_ALLOWANCE} over the "
+                         f"part, {rules.HUBS_COST.title}){share}", source, [], measured=f"{size[0]:g}mm",
+                         expected=f"{how} {plate:g}mm"))
+    return out
+
+
 def _count(k: int, n: int) -> str:
     return "its hole" if n == 1 else f"{k} of its {n} holes" if k != n else f"its {n} holes"
````

Modify `src/aicad/kernel/lint.py`:

````diff
@@ -105,12 +105,51 @@ def lint(built: Built, profile: Profile) -> list[Diagnostic]:
     for name, tree_lint, *args in (("port", _port_lints, profile), ("unsupported-loads", _unsupported_loads),
                                    ("unstated-loads", _unstated_loads), ("openings", _openings, profile),
                                    ("internal-voids", _internal_voids), ("unused-ports", _unused_ports),
-                                   ("evaluation-notes", _evaluation_notes), ("load-path", _nut_flange_loads)):
+                                   ("evaluation-notes", _evaluation_notes), ("load-path", _nut_flange_loads),
+                                   ("rail-datum", _rail_datums, profile)):
         with span(f"lint.{name}"):
             diags += tree_lint(built, *args)
     return diags
 
 
+def _rail_datums(built: Built, profile: Profile) -> list[Diagnostic]:
+    """R2 `rail-datum` (info): in each assembly, each cnc child's planes an `aicad.parts.Rail` child stands on, flush
+    (`kernel.connections.contacts`): skim them flat to Hiwin's 0.05mm per 200mm, halved where two rails stand on one
+    plane. At the part's line, its world point the contact's centre."""
+    from aicad import cnc_rules as rules
+    from aicad.kernel.connections import contacts
+    from aicad.parts.linear import Rail
+
+    out = []
+    for node in _walk(built):
+        rails = [(k, c) for k, c in node.children.items() if isinstance(c.part, Rail) and c.solids()]
+        if not rails:
+            continue
+        for kid in node.children.values():
+            if kid.local_body is None or isinstance(kid.part, Rail) or kid.part.kind == "tool":
+                continue
+            if process_of(kid.part, profile).value != "cnc":
+                continue
+            planes: dict = {}
+            for name, rail in rails:
+                for c in contacts(rail, kid):
+                    key = (tuple(round(x, 6) + 0.0 for x in c.normal), round(_dot(c.normal, c.centre), 4))
+                    planes.setdefault(key, []).append((name, c))
+            for found in planes.values():
+                names = sorted({name for name, _ in found})
+                two = len(names) > 1
+                flat = rules.RAIL_FLAT.value / (2 if two else 1)
+                why = "two rails on one plane: halved" if two else "Z0/ZF preload; halve it for Z1"
+                out.append(Diagnostic(
+                    INFO, "rail-datum", kid.part.path,
+                    f"{kid.part.path}: {' and '.join(names)} stand on one of its planes: skim it flat to {flat:g}mm "
+                    f"per {rules.RAIL_SPAN.value:g}mm ({rules.HIWIN_MG.title}: {why}), a datum face on the drawing, "
+                    f"skimmed after roughing",
+                    source=kid.part._source, measured="rail face", expected=f"flat to {flat:g}mm per 200mm",
+                    location=found[0][1].centre))
+    return out
+
+
 def _evaluation_notes(built: Built) -> list[Diagnostic]:
     """The warnings evaluation found (`Built.notes`: a `draft-reduces`, M2b
     Task 6 fix round 1), each at its feature's path and line, in tree order;
@@ -1278,7 +1317,7 @@ BODY_LINTS = {
     "potential-overhang": _overhang,
     "exceeds-build-volume": lambda shape, part, _names, _sources, profile: _build_volume(shape, part, profile),
     # R2: the CNC lints (`kernel.cnc_lints`), each the part's findings of its code, made once per part
-    **{code: _cnc.feature_lint(code) for code in _cnc.FEATURE_CODES},
+    **{code: _cnc.feature_lint(code) for code in (*_cnc.FEATURE_CODES, *_cnc.BREP_CODES)},
 }
 
 
@@ -1306,7 +1345,7 @@ IMPLEMENTED: dict[str, tuple[str, ...] | None] = {
     **{code: tuple(kind for kind, p in PROCESSES.items() if code in p.lints) for code in BODY_LINTS},
     "unused-port": None, "port-obstructed": None, "load-on-brace": None, "load-across-layers": ("fdm",),
     "opening-too-small": None, "load-unsupported": None, "load-unstated": None, "internal-void": None,
-    "load-path": None,
+    "load-path": None, "rail-datum": ("cnc",),
 }
````

Modify `src/aicad/lints.py`:

````diff
@@ -206,9 +206,63 @@ for _info in (  # R2 spec §6: the CNC lints from features (`aicad.kernel.cnc_li
         "a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible)",
         "an M6 where the part allows it, or a thread insert",
     ),
+    # R2 Task 11: from the B-rep (`aicad.kernel.cnc_brep`), the setup directions the part's six local axes
+    LintInfo(
+        "cnc-inside-corner", "error", _CNC,
+        "a concave edge along a setup axis between two faces parallel to it (sharp: an error, no cutter leaves r = 0 "
+        "and no dog-bone relieves it), or a concave cylinder along an axis (its radius under a third of its depth, "
+        "Hubs, or under 1.25 x the [cnc] cutter's radius: a warning); an edge one of whose faces is reached along "
+        "its own normal is a floor edge for another setup, not a corner; Holes faces never",
+        "round it (a fillet, a rounded sketch corner) or relieve it with a dog-bone; or allow('cnc-inside-corner', "
+        "on=..., reason=...)",
+    ),
+    LintInfo(
+        "cnc-pocket-depth", "warning", _CNC,
+        "a floor facing a setup axis below the part's top, reached along it: its depth over its pocket's narrowest "
+        "width, read halfway between the floor and the next level up, the least of the double-normal chords across "
+        "its walls, a concave cylinder's own diameter (a dog-bone, a slot's end) and the largest inscribed circle; "
+        "an open cavity with no two walls facing is a step, not a pocket; past 4 x (Hubs)",
+        "a shallower pocket, or wider where it is narrowest; or allow('cnc-pocket-depth', on=..., reason=...)",
+    ),
+    LintInfo(
+        "cnc-thin-wall", "error", _CNC,
+        "the double-normal chords through material between faces, a tapped hole grown to its thread's major diameter; "
+        "metal warns under 0.8mm and errs under 0.5mm, plastic (wood and MDF too, assumed) 1.5 and 1.0mm (Hubs)",
+        "move the features apart or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)",
+    ),
+    LintInfo(
+        "cnc-undercut", "error", _CNC,
+        "a face no setup axis reaches: rays from it along each axis it does not face away from meet the part "
+        "(Regli et al., DFMXpress); a slot open at both ends reads as reached along it",
+        "open it to an axis, or allow('cnc-undercut', on=..., reason=...) naming the special cutter (a T-slot or "
+        "dovetail cutter)",
+    ),
+    LintInfo(
+        "cnc-setups", "info", _CNC,
+        "the fewest setup axes that reach every reached face (an exact set cover of the six), past two (a design "
+        "choice)",
+        "move or open a face to an axis already used",
+    ),
+    LintInfo(
+        "cnc-stock", "info", _CNC,
+        "a metal part's box against Gleich C250's cast-plate grid (5 to 30mm; rolled plate past it) and Hubs' 3mm "
+        "blank allowance, its mass against its blank's",
+        "a thickness on the grid saves facing",
+    ),
+    LintInfo(
+        "cnc-acute-edge", "info", _CNC,
+        "an edge whose material angle is under 45deg (a knife edge: a design choice), from its two faces' normals",
+        "move the features apart, or break the edge",
+    ),
 ):
     register(_info)
 
+register(LintInfo(
+    "rail-datum", "info", ("cnc",),
+    "a cnc part's face an aicad.parts Rail stands on: skim it flat to 0.05mm per 200mm (Hiwin MG, Z0/ZF; halved for "
+    "Z1 or two rails on one face)",
+    "call the face a datum on the drawing and skim it after roughing"))
+
 register(LintInfo(
     "load-path", "info", None,
     "a FlangeNut (aicad.parts) jointed by its flange port whose flange face looks down (its n within 45deg of the "
````

Modify `src/aicad/process.py`:

````diff
@@ -68,7 +68,8 @@ PROCESSES = {
                    ("thin-wall", "potential-overhang", "exceeds-build-volume")),
     "sls": Process("sls", "powder-bed sintering (SLS, MJF, DMLS)", "sls"),
     "cnc": Process("cnc", "CNC machining (metal or wood)", "cnc",
-                   ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")),
+                   ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
+                    "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock", "cnc-acute-edge")),
     "none": Process("none", "no process: only the lints that are not about a process", None),
 }
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/kernel/test_r2_cnc_brep.py tests/kernel/test_m2d_lints.py tests/test_m2d_help_lints.py tests/core/test_m2d_allow.py tests/test_profile.py tests/kernel/test_lint.py tests/kernel/test_r2_cnc_features.py tests/holes/test_example.py tests/test_codes.py tests/test_meta.py -q -p no:randomly`, then alone `uv run pytest tests/test_router.py -q -p no:randomly` (about 2 to 3 minutes). Expected: all pass. `cd examples/router && rm -rf .aicad && AICAD_TIMING=1 aicad build parts/router.py --no-skills --brief`: "ok — 332 checks passed, 67 info", `build.lint` about 1.4–2.1s.

- [ ] **Step 5: The fuzz properties.**

Create `tests/kernel/test_fuzz_r2_cnc_brep.py`:

````python
"""Fuzzing R2's B-rep readers (`kernel.cnc_brep`) against closed forms (the feasibility study's random families and
its checker's two-island family, committed as properties):

- two round islands in a 100 x 100 pocket, any radii (1.5 to 10), gap (1 to 8) and angle: the width is the least of
  the islands' gap and each island's gap to each wall;
- a rectangular island anywhere in a rectangular pocket, every gap 1mm or more: the width is the least gap;
- a pocket a random distance from the plate's +x face: the thinnest wall is that distance (or the floor)."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Box, Cylinder, Extrude, Part, Sketch, mm
from aicad.kernel import cnc_brep as B
from aicad.kernel.evaluate import evaluate


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


def _width(part) -> float | None:
    body = B.read(evaluate(part))
    found = [B.pocket_width(body, f, k, h, top) for f, k, h, top in B.floors(body) if k == 0]
    found = [g[0] for g in found if g is not None]
    return min(found) if found else None


@settings(deadline=None)
@given(st.floats(1.5, 10), st.floats(1.5, 10), st.floats(1, 8), st.floats(0, math.pi), st.floats(-1, 1),
       st.floats(-1, 1))
def test_two_islands_width_is_the_least_gap(r1, r2, gap, angle, sx, sy):
    ux, uy = math.cos(angle), math.sin(angle)
    room = 50 - 1 - max(r1, r2) - (r1 + r2 + gap)  # keep each island 1mm or more off every wall
    assume(room > 1)
    cx, cy = sx * room, sy * room
    a = (cx - ux * (r1 + gap / 2), cy - uy * (r1 + gap / 2))
    b = (cx + ux * (r2 + gap / 2), cy + uy * (r2 + gap / 2))
    walls = [50 - abs(a[0]) - r1, 50 - abs(a[1]) - r1, 50 - abs(b[0]) - r2, 50 - abs(b[1]) - r2]
    truth = min([gap, *walls])

    class Islands(_Cnc):
        def build(self):
            self.plate = Box(120 * mm, 120 * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(100 * mm, 100 * mm).on(self.plate.top), 6 * mm, cut=True)
            self.isl_a = Cylinder(r1 * mm, 6 * mm).at(a[0] * mm, a[1] * mm, 9 * mm)
            self.isl_b = Cylinder(r2 * mm, 6 * mm).at(b[0] * mm, b[1] * mm, 9 * mm)

    got = _width(Islands())
    assert got is not None and abs(got - truth) < 0.01, (got, truth)


@settings(deadline=None)
@given(st.integers(30, 60), st.integers(20, 40), st.integers(4, 20), st.integers(4, 20), st.floats(-1, 1),
       st.floats(-1, 1))
def test_a_rectangular_islands_width_is_the_least_gap(w, h, iw, ih, sx, sy):
    assume(iw <= w - 2 and ih <= h - 2)
    cx, cy = sx * (w - iw - 2) / 2, sy * (h - ih - 2) / 2
    truth = min(w / 2 - (cx + iw / 2), (cx - iw / 2) + w / 2, h / 2 - (cy + ih / 2), (cy - ih / 2) + h / 2)

    class Island(_Cnc):
        def build(self):
            self.plate = Box((w + 20) * mm, (h + 20) * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(w * mm, h * mm).on(self.plate.top), 6 * mm, cut=True)
            self.island = Box(iw * mm, ih * mm, 6 * mm).at(cx * mm, cy * mm, 9 * mm)

    got = _width(Island())
    assert got is not None and abs(got - truth) < 0.01, (got, truth)


@settings(deadline=None)
@given(st.floats(0.3, 6.0), st.floats(2.0, 12.0))
def test_a_wall_beside_a_pocket_is_its_distance_to_the_face(wall, depth):
    class Near(_Cnc):
        def build(self):
            self.plate = Box(60 * mm, 40 * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(20 * mm, 16 * mm).on(self.plate.top, offset=((20 - wall) * mm,
                                                                                           0 * mm)),
                                  depth * mm, cut=True)

    walls = B.thin_walls(B.read(evaluate(Near())), 20.0)
    assert abs(min(t for t, *_ in walls) - min(wall, 15 - depth)) < 1e-3
````

Run: `uv run pytest tests/kernel/test_fuzz_r2_cnc_brep.py -q -p no:randomly` (about 5s under `ci`). Expected: pass. The close runs it with `--hypothesis-profile=fuzz` (the prototype: 90s, no falsifying example).

- [ ] **Step 6: Commit.**

```bash
git add docs/superpowers/specs/2026-09-26-aicad-design.md examples/router/lib/router_parts.py examples/router/lib/stage.py examples/router/parts/router.py src/aicad/check_cache.py src/aicad/cnc_rules.py src/aicad/diagnostics.py src/aicad/kernel/cnc_brep.py src/aicad/kernel/cnc_lints.py src/aicad/kernel/lint.py src/aicad/lints.py src/aicad/process.py tests/core/test_m2d_allow.py tests/kernel/test_fuzz_r2_cnc_brep.py tests/kernel/test_lint.py tests/kernel/test_m2d_lints.py tests/kernel/test_r2_cnc_brep.py tests/kernel/test_r2_cnc_features.py tests/test_m2d_help_lints.py tests/test_profile.py tests/test_router.py
git commit -m "R2 Task 11: CNC lints from the B-rep: inside corners, pocket depth (double normals, own diameters, the inscribed circle), thin walls (taps at their major diameter), undercuts, setups, stock, knife edges, rail datums; the router's parts clean

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 12: Help and skills (model: standard)

Spec §9 "Help and skills"; §8 task 12; §11.4.
- **`aicad help stiffness`** (`aicad.structure.stiffness_help.stiffness_text`, a topic after `structure`; MCP `aicad://reference/stiffness`, named in the server's instructions): `tip_ok`'s signature and a worked call; the loop and its two ends; the springs (guides, drives, the cutter, the nose, the motor); the joint table with each row's evidence (its rows read from `joint_springs`); the members' bands; the kinds and how to read a band, a straddle and a break-even; the accuracy evidence (11% to 2x, 65-70%, 1.9x: `tip_data.ACCURACY`); the play; the first mode; the cheapest missing measurement (a 2020 bracket coupon: 1kg on a 200mm arm moves its end about 0.6mm, `coupon_tip()`); and a worked weak-to-stiff example, the weak router's variants, whose numbers (`WORKED`) `tests/test_r2_weak_router.py` holds to the builds within 5%.
- **`help structure`** gains "Guides, drives and springs (R2)" (the springs, the ratings, `load-not-carried`, `carry`'s moment, the plate band as tip_ok's); **`help addressing`** the build and service states (`STATES_EXAMPLE`, built on Task 9's bench); **`help holes`** `thread_length=` and the 0.5·D relief; **`help cutting`** points to `tip_ok`. `help lints` already lists the CNC lints with both lines and the shop (Tasks 10 and 11).
- **The skills:** `building-mechanisms`' `drive-sizing` item (still 12 items: `tests/test_skills.py` caps them) says to check the tip with the cut's force and a stated tolerance and read the top term before buying stiffer rails; its router step, a "sounds like" row, its resources line; the router recipe in `resources/decisions.md` gains `tip_ok`. `machining-parts` drops "No CNC lints yet": its walls and pocket-depth items name the lints, its known limits what is linted and what is not.
- **The guides:** `router.md` and `frame-strength.md` point to `tip_ok`; `claude-code.md` lists the resource; `materials.md`'s quoted check lines follow the skill.

**Files:**
- Create: `src/aicad/structure/stiffness_help.py`.
- Modify: `docs/guide/claude-code.md`, `docs/guide/frame-strength.md`, `docs/guide/materials.md`, `docs/guide/router.md`, `src/aicad/help_pages.py`, `src/aicad/hole/help.py`, `src/aicad/mcp_server.py`, `src/aicad/parts/help.py`, `src/aicad/skills/building-mechanisms/SKILL.md`, `src/aicad/skills/building-mechanisms/resources/decisions.md`, `src/aicad/skills/machining-parts/SKILL.md`, `src/aicad/structure/help.py`.
- Create (tests): `tests/test_r2_help.py`, `tests/mech/test_fuzz_r2_discovery.py`.
- Tests, edited (each with its reason; no other existing test may change):
  - `tests/test_r2_weak_router.py` (Task 8's): a test holds the help's worked numbers to the builds.
- Run also: `tests/test_help_discovery.py`, `tests/test_help_find_discovery.py`, `tests/test_help_names_discovery.py`, `tests/test_skills.py`, `tests/addressing/test_help.py`, `tests/holes/test_discovery.py`, `tests/test_r1_discovery.py`, `tests/test_e1_discovery.py`, `tests/test_w2_discovery.py`, `tests/test_reference.py`, `tests/test_m2d_help_lints.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Tasks 1 to 11 (their names and numbers, read by the page where they are constants).
- *Produces:* the `stiffness` topic (`aicad.help_pages.TOPICS`), `STIFFNESS_URI`; `aicad.structure.stiffness_help`: `stiffness_text()`, `TIP_EXAMPLE`, `WORKED`, `coupon_tip()`; `aicad.help_pages.STATES_EXAMPLE`. The after-probe's agent finds R2 through them.

- [ ] **Step 1: Write the failing tests.**

Create `tests/test_r2_help.py`:

````python
"""R2 Task 12 (spec §9 "Help and skills", §11.4 "Discovery"): `aicad help stiffness` (MCP aicad://reference/stiffness)
covers the loop and its ends, the springs, the joint table with its evidence, the kinds, how to read a band and a
break-even, the accuracy evidence, the play, the bracket coupon and a worked weak-to-stiff example; `help structure`
gains guides, drives, springs and the plate band; `help addressing` the ordered `without=`, `out=` and the offered
state (its example built on the states' bench); `help lints` the CNC lints with both lines and the shop; `help holes`
`thread_length=`; the two skills say to run `tip_ok` and that the CNC rules are lints; `--find` finds the page."""
import pytest

from aicad.cli import main
from aicad.help_find import find
from aicad.help_pages import STATES_EXAMPLE, TOPICS, addressing_text, topic_text
from aicad.skills import resource_text, skill_text
from aicad.structure.stiffness_help import TIP_EXAMPLE, coupon_tip, stiffness_text


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_stiffness_is_a_topic_on_the_cli_and_the_mcp(capsys):
    assert "stiffness" in {name for name, _, _ in TOPICS}
    assert main(["help", "stiffness"]) == 0
    assert capsys.readouterr().out == stiffness_text() + "\n"
    from aicad.mcp_server import INSTRUCTIONS

    assert "aicad://reference/stiffness" in INSTRUCTIONS


@pytest.mark.parametrize("words", [
    # the loop and its two ends
    "the blocks of the connection graph", "A dangling branch", "declare its drive",
    # the springs
    "Carriage(preload=", "lateral 0.7x", "the coupler's twist reflected through the lead",
    "a stepped carbide rod at its stiff end", "Spindle(..., stiffness=)", "Nema(..., holding=)",
    # the joint table, each row with its evidence
    "four M5 at 5kN across 60mm, 200N·m", "about its compression edge", "(Macillo)", "20-series 0.7 kN·m/rad",
    "a friction pivot", "A joining plate", "a brace", "Guler's tests", "bounded: rigid within its band",
    # the members
    "x0.284 to x2", "0.10 to 0.15·I", "open wall's J",
    # reading a band, a break-even, a straddle
    "sourced, given, derived, typical, unverified, placeholder, bounded, omitted", "no stiffness is printed without",
    "straddles (passes, warning stiffness-straddles)", "break-evens", "Read the top term before buying stiffer rails",
    # the accuracy evidence, the play, the first mode
    "11% to 2x off measured", "65-70%", "1.9x too stiff", "never multiplied into it", "play-exceeds",
    "50µm unpreloaded", "low-first-mode",
    # the cheapest measurement and the worked example
    "two 2020 pieces, one bracket", "a dial indicator", "weak_router.py", "TwoZRails", "axial paths",
])
def test_the_stiffness_page_covers_its_parts(words):
    assert words in _flat(stiffness_text()), words


def test_the_page_states_its_signature_and_the_research_targets():
    text = _flat(stiffness_text())
    assert "mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name=None)" in text
    assert TIP_EXAMPLE in stiffness_text()
    assert "wood ±0.1mm at 25N is 0.25 N/µm" in text and "aluminium ±0.025mm at 15N is 0.6 N/µm" in text
    assert max(len(line) for line in stiffness_text().splitlines()) <= 116


def test_the_coupon_moves_its_arm_about_0_6mm():
    """1kg (9.81N) on a 200mm arm about one 2020 bracket at 0.7 kN·m/rad: 2.8mrad, 0.56mm at the arm's end."""
    assert coupon_tip() == pytest.approx(9.81 * 200 / 0.7e6 * 200)
    assert "about 0.6mm" in stiffness_text()


@pytest.mark.parametrize("words", [
    "Guides, drives and springs (R2)", "Carriage(preload=\"Z0\")", "A mech.BallScrewPair in the model is a spring",
    "against its C0", "preload-exceeded", "load-not-carried", "keeps its moment", "x0.284 to x2 in its plane",
    "aicad help stiffness",
])
def test_help_structure_gains_guides_drives_springs_and_the_plate_band(words):
    assert words in _flat(topic_text("structure")), words


def test_help_addressing_gains_the_ordered_states_and_its_example_builds():
    text = _flat(addressing_text())
    for words in ("takes the parts off in that order", "its straight way out verified", "out={part: \"+z\"}",
                  "no-straight-escape", "A failing reach offers the state that passes", STATES_EXAMPLE):
        assert words in text, words
    from aicad import build, reach
    from tests.reach.test_r2_states import Bench

    class Shelved(Bench):
        shelf = True

        def checks(self):
            # the page's own constant, as tests/test_help_discovery.py builds ANY_OF_EXAMPLE
            yield eval(STATES_EXAMPLE.removeprefix("yield "), {"reach": reach, "self": self})

    [c] = [c for c in build(Shelved()).checks if c.name.startswith("reach")]
    assert c.passed, c.message


def test_help_lints_gives_the_cnc_lints_both_lines_and_the_shop():
    text = _flat(topic_text("lints"))
    for code in ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
                 "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock", "cnc-acute-edge",
                 "rail-datum"):
        assert f"{code} " in text, code
    assert "Hubs' recommended line warns, its feasible line errs" in text and "shop = \"self\"" in text
    assert "warns under 0.8mm and errs under 0.5mm" in text  # both lines in one lint's words


def test_help_holes_gives_thread_length_and_the_relief():
    text = _flat(topic_text("holes"))
    assert "thread_length=" in text and "Hubs' 0.5·D unthreaded below it" in text and "cnc-tap-depth" in text


def test_help_cutting_points_at_tip_ok():
    assert "mech.tip_ok(self.cutter.tip, self.spoil, load=cut" in _flat(topic_text("cutting"))


def test_the_machining_skill_says_its_rules_are_lints():
    text = _flat(skill_text("machining-parts"))
    assert "No CNC lints yet" not in text
    assert "The CNC lints read the model (`aicad help lints`)" in text and "[cnc] shop = \"self\"" in text
    assert "thread_length=8*mm" in text and "Not linted: edge breaks, fits and tolerances" in text


def test_the_mechanisms_skill_says_to_state_a_tolerance_and_read_the_top_term():
    text = _flat(skill_text("building-mechanisms"))
    assert "mech.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z])" in text
    assert "its top term is read before buying stiffer rails" in text and "aicad help stiffness" in text
    recipe = _flat(resource_text("building-mechanisms", "decisions.md"))
    assert "yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])" in recipe


@pytest.mark.parametrize("words", [["stiffness"], ["stiff"]])
def test_find_finds_the_page_first(words):
    assert find(words, limit=3)["hits"][0]["source"] == "help stiffness"
````

Modify `tests/test_r2_weak_router.py`:

````diff
@@ -112,3 +112,11 @@ def test_each_design_move_lowers_the_band(weak, two_z, after):
     the stiff end along Y falls each time, and the last no longer fails."""
     assert _stiff(weak, "y") > _stiff(two_z, "y") > _stiff(after, "y")
     assert after.passed
+
+
+def test_the_help_pages_worked_example_is_these_builds(weak, two_z, after):
+    """`aicad help stiffness` works this example through (R2 Task 12): its figures are these, within 5%."""
+    from aicad.structure.stiffness_help import WORKED
+
+    for key, built in (("weak", weak), ("two_z", two_z), ("router", after)):
+        assert _stiff(built, "y") == pytest.approx(WORKED[key], rel=0.05), (key, _stiff(built, "y"))
````

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_r2_help.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'STATES_EXAMPLE' from 'aicad.help_pages'` (the module); then `stiffness` is no topic.

- [ ] **Step 3: Implement.** The prototype's code, whole for a new file, as a diff against the task before for a changed one.

Modify `docs/guide/claude-code.md`:

````diff
@@ -28,7 +28,7 @@ Run this from your CAD project, or pass `root` to the tools. The server finds th
 }
 ```
 
-The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/clips` (`aicad help clips`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
+The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/clips` (`aicad help clips`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/stiffness` (`aicad help stiffness`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
 
 ## The shell: zsh on macOS
````

Modify `docs/guide/frame-strength.md`:

````diff
@@ -2,7 +2,7 @@
 
 `holds()`: whether a printed machine's frame carries its loads, as a frame of beams; the full references are `uv run aicad help structure` and `uv run aicad help fdm`. [Back to the README](../../README.md#documentation)
 
-A printed machine holds its loads or folds; `holds(*path, loads=..., supports=..., deflection=...)` checks which, as a frame of beams (not FEA). The path is the parts the load runs through (a motor's tower, the base, the idler's mount; a part pattern; an `fdm.split`); the loads come from the model (each `mech.Belt`'s tension, the parts' weight, each `mech.drives` check's peak) plus your own `Load(port, force, kind="short")`; the supports are the feet under the path (else the parts off it that hold it), or `Support(...)`. Each part is sliced into beams from its real solid (walls and infill counted), the joints found (screws through a contact patch, contacts, press fits), and each case solved twice, its joints rigid and pinned. Each member's stress is judged against its material's allowable along or across its print direction (`aicad help materials` has the printed strengths and their sources), each screw against its pull-out, bearing and slip, and each answer says where the beam model stops ("not a beam: needs FEA", "folds"). `screw_fits(..., load=)` rates a screw group the same way; `mech.belt_ok`'s frame rule says what tension a belt's tensioner can reach on its frame. `fdm.split(part, at=[xyz(x=0*mm)])` cuts a part larger than the bed into half-lapped pieces whose seams `holds` checks. A rod in a slide bore, or an LM8UU on its rod, is a sliding joint: it carries load across the rod and none along it, so a carriage's weight reaches its end blocks and its base (`holds(self.carriage, self.rods, self.left_end, self.right_end, self.base, loads="weight")`); along the rods the belt holds it (`loads=self.belt`). In a machine of sub-assemblies `holds` takes a child's exported parts (or the whole child) on its path and in `supports=`, and its exported belt in `loads=`. `aicad help structure` and `aicad help fdm` have the rules and a worked example.
+A printed machine holds its loads or folds; `holds(*path, loads=..., supports=..., deflection=...)` checks which, as a frame of beams (not FEA). The path is the parts the load runs through (a motor's tower, the base, the idler's mount; a part pattern; an `fdm.split`); the loads come from the model (each `mech.Belt`'s tension, the parts' weight, each `mech.drives` check's peak) plus your own `Load(port, force, kind="short")`; the supports are the feet under the path (else the parts off it that hold it), or `Support(...)`. Each part is sliced into beams from its real solid (walls and infill counted), the joints found (screws through a contact patch, contacts, press fits), and each case solved twice, its joints rigid and pinned. Each member's stress is judged against its material's allowable along or across its print direction (`aicad help materials` has the printed strengths and their sources), each screw against its pull-out, bearing and slip, and each answer says where the beam model stops ("not a beam: needs FEA", "folds"). `screw_fits(..., load=)` rates a screw group the same way; `mech.belt_ok`'s frame rule says what tension a belt's tensioner can reach on its frame. `fdm.split(part, at=[xyz(x=0*mm)])` cuts a part larger than the bed into half-lapped pieces whose seams `holds` checks. A rod in a slide bore, or an LM8UU on its rod, is a sliding joint: it carries load across the rod and none along it, so a carriage's weight reaches its end blocks and its base (`holds(self.carriage, self.rods, self.left_end, self.right_end, self.base, loads="weight")`); along the rods the belt holds it (`loads=self.belt`). In a machine of sub-assemblies `holds` takes a child's exported parts (or the whole child) on its path and in `supports=`, and its exported belt in `loads=`. `aicad help structure` and `aicad help fdm` have the rules and a worked example. A machine's tool tip under its cut (a router's) is `mech.tip_ok`'s, not `holds`': its guides, drives, joints and plates as banded springs (`aicad help stiffness`).
 
 ```python fragment
 def checks(self):  # examples/plotter_axis: PlotterAxis
````

Modify `docs/guide/materials.md`:

````diff
@@ -76,8 +76,8 @@ check machining-parts (process cnc):
   [ ] stock: The docstring names the stock the part is cut from (a plate's or a bar's thickness, a round bar's diameter), and a check() keeps the part's sizes within it.
   [ ] setups: Every feature is reached from as few sides as possible (one or two setups, named in the docstring, each with the faces it is clamped by and the datum face it is measured from); nothing needs a cutter under an overhang (an undercut) unless a special cutter is named.
   [ ] inside-corners: Every vertical inside corner of a pocket, slot or step is rounded, about 1.3 times the cutter's radius and at least a third of the cavity's depth (typical), in a check(); where a square part must seat, dog-bone reliefs instead, or the mating part's corners stated as at least as round. Not applicable to a turned part.
-  [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical, each in a check(). Not applicable to a turned part with no pocket or deep hole.
-  [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): min_wall(t) in checks() (min_wall() alone reads [fdm]).
+  [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical: the cnc-pocket-depth and cnc-hole-depth lints read them; any allowed says why. Not applicable to a turned part with no pocket or deep hole.
+  [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): the cnc-thin-wall lint reads them; min_wall(t) in checks() for a stated minimum (min_wall() alone reads [fdm]).
   [ ] holes: Holes are standard drill sizes (ISO 273 clearances from hole.clearance(), tap drills from hole.tapped(), as in resources/numbers.md, otherwise whole or half millimetres, typical); a tapped hole is its tap drill (the screw's diameter less its pitch, for ISO coarse threads) with about 1.5 to 2 times the diameter of thread in aluminium (more adds little), and the thread is named on the port's hardware= and in the docstring (hole.tapped keeps a machined thread cosmetic).
   [ ] heads: A screw head that must sit flush or below is hole.clearance(screw, seat="counterbore") (DIN 974-1: M3 6, M4 8, M5 10, M6 11mm, from the standard) or seat="countersink" with a flat head (ISO 10642, 90deg), with about 3mm or more of material left under it.
   [ ] tolerances: Only fits carry a tolerance tighter than the shop's default (about ±0.1mm, typical): a bearing bore (M7/N7 for a pressed outer ring, H7 only for a slide-in seat), a dowel hole (H7), a locating face; each is stated in a check() or the docstring with its fit, the project's [fits] press and close set to the machined fits, and nothing else is.
````

Modify `docs/guide/router.md`:

````diff
@@ -33,4 +33,6 @@ class Axis(Assembly):
 
 `building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 332 checks passing in about a minute cold.
 
+How stiff the tool's tip is under the cut is `mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, within=0.1*mm, by=[x, y, z])`: each direction a band over the poses, passing, failing or straddling with the terms that decide it, each with its fix and a test. On the router the #201's stickout decided X and Y; a shorter catalogue cutter (the Onsrud 63-620) took most of that, and what is left is the feet's joints and the plates' band, which only a dial test settles (`uv run aicad help stiffness`, with a weak router made stiff).
+
 How the cables are declared, checked and cut is in [Cable runs](cables.md).
````

Modify `src/aicad/help_pages.py`:

````diff
@@ -24,6 +24,9 @@ SNIPPETS = (
     "yield mech.turns(self, [self.x.travel, self.y.travel])",
 )
 
+# A build state as `help addressing` shows it (R2 spec §7): tests/reach/test_r2_help.py builds it on its bench
+STATES_EXAMPLE = 'yield reach(self.bracket.screw, without=[self.over, self.lid], out={self.lid: "+z"})'
+
 _LINES = (
     "aicad addressing: how faces, patterns, points and frames are named, and when each is refused",
     "",
@@ -90,6 +93,16 @@ _LINES = (
     "  (.at(..., turn=90 * deg)), checks as two flat copies would (examples/plotter).",
     "  aicad measure, inspect, render --part and export --part read a part's export as the part: bbox(x.tool),",
     "  x.tool.shank.top, x.posts[1]. A motion port has no body to measure: measure a part it moves.",
+    "",
+    "Build and service states: reach(..., without=[...]) takes the parts off in that order (a build step's \"fitted",
+    "  after these screws\", or a service's), each with its own screws reached once the earlier ones are off and its",
+    "  straight way out verified (its extent plus 5mm, along out= or the first clear of its screws' axes, its",
+    "  contacts' normals and the six axes); what is held to it by joint() alone comes off with it:",
+    "    " + STATES_EXAMPLE,
+    "  out={part: \"+z\"} declares a part's way out, in this assembly's axes; none clear fails no-straight-escape",
+    "  (it may still come out on a bent path: declare out=). A failing reach offers the state that passes, the",
+    "  parts in the way taken off first (reach(..., without=[self.over, self.lid]) clears it, verified: ...): paste",
+    "  it, or drive the screw before those parts go on.",
 )
 
 
@@ -325,6 +338,8 @@ TOPICS = (
      "print direction, splitting a part larger than the bed (fdm.split) and its seams, the across-layer rule"),
     ("structure", "aicad.structure:structure_text",
      "holds(): loads, supports, the frame model, its bounds and validity, allowables, joints and seams"),
+    ("stiffness", "aicad.structure.stiffness_help:stiffness_text",
+     "tip_ok: the tool tip's loop, its springs, the joint table, bands, break-evens, play and the accuracy evidence"),
     ("project", "aicad.help_pages:project_text",
      "every project.toml key: its default and the lint or check that reads it"),
 )
````

Modify `src/aicad/hole/help.py`:

````diff
@@ -18,6 +18,9 @@ _LINES = (
     "thread is modelled (the bore D1 + 2 x [fits] thread, the groove along a true helix, 90deg countersinks at the "
     "open ends; M5 and up); elsewhere the tap drill d - P (M3 2.5mm) and the thread (M3x0.5) as metadata, unless "
     "modelled=True",
+    "    thread_length= (R2): a blind tap's thread from its mouth, the drill going on deeper: Hubs' 0.5·D unthreaded "
+    "below it (hole.tapped(M3, thread_length=8*mm) in a hole 9.5mm deep); screw_fits engages the thread only, and a cnc "
+    "part's blind tap drilled less than 0.5·D past its thread warns cnc-tap-depth (aicad help lints)",
     "  hole.pilot(screw, kind)  a screw makes its own thread in a print: kind=\"forming\" 0.8·d (EJOT), "
     "kind=\"machine\" the tap drill + 0.1mm (on a machined part the same sizes: a tap drill or a thread-forming "
     "screw's hole, which explain() notes; hole.tapped records the thread)",
````

Modify `src/aicad/mcp_server.py`:

````diff
@@ -76,7 +76,8 @@ help lints` (`aicad.lints`, M2d), `aicad://reference/gears` that of
 `aicad help layout` (`aicad.layout_help.layout_text`, L1), `aicad://reference/threads` that of
 `aicad help threads` (`aicad.thread.threads_text`, G2a), `aicad://reference/fdm` that of `aicad help fdm`
 (`aicad.kits.fdm.fdm_text`, E1) and `aicad://reference/structure` that of `aicad help structure`
-(`aicad.structure.structure_text`, E1); `aicad://reference/addressing`,
+(`aicad.structure.structure_text`, E1), `aicad://reference/stiffness` that of `aicad help stiffness`
+(`aicad.structure.stiffness_help.stiffness_text`, R2); `aicad://reference/addressing`,
 `/api` and `/materials` are those of `aicad help addressing`, `api` and `materials`
 (`aicad.help_pages`, D1), `aicad://reference/project` that of `aicad help project` and `aicad://reference` the
 index of `aicad help` alone (`aicad.help_pages.project_text`, `help_index_text`); all are `text/plain`, one per
@@ -140,6 +141,7 @@ from aicad.thread import threads_text
 from aicad.help_pages import addressing_text, api_text, help_index_text, materials_text, project_text
 from aicad.kits.fdm import fdm_text
 from aicad.structure import structure_text
+from aicad.structure.stiffness_help import stiffness_text
 from aicad.parts.help import cables_text, clips_text, cutting_text, screws_text
 from aicad.compare import sheet_text as compare_sheet_text
 from aicad.cards import CardError
@@ -192,7 +194,9 @@ hole.tapped, threads_mate.
 For a printed part larger than the bed, or one that bends across its layers, aicad://reference/fdm: fdm.split, its
 seams, the across-layer rule.
 For a frame that must hold its loads (a belt loop's towers and base, a bracket, a tab), aicad://reference/structure:
-holds(), Load, Support, the bounds, allowables and joints; type no force the model already has.
+holds(), Load, Support, the bounds, allowables and joints; type no force the model already has. For how stiff a
+machine's tool tip is (a router or a mill under its cut), aicad://reference/stiffness: mech.tip_ok with a stated
+tolerance and force, its band, the terms that decide it and their fixes.
 Bought-in parts (motors, couplers, lead screws, rods, linear and ball bearings, rails) are modelled in aicad.parts with
 sourced sizes: aicad catalog lm8uu. How faces, patterns and points are named: aicad://reference/addressing.
 project.toml's keys (the printer, fits, materials), each with its default: aicad://reference/project; every
@@ -857,6 +861,7 @@ CABLES_URI = "aicad://reference/cables"  # aicad help cables (W1)
 CLIPS_URI = "aicad://reference/clips"  # aicad help clips (W2)
 FDM_URI = "aicad://reference/fdm"  # aicad help fdm (E1)
 STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)
+STIFFNESS_URI = "aicad://reference/stiffness"  # aicad help stiffness (R2)
 PROJECT_URI = "aicad://reference/project"  # aicad help project
 REFERENCE_URI = "aicad://reference"  # aicad help alone: the topics' index
 GUIDES_URI = "aicad://guides"  # `aicad guide`: the index (deprecated)
@@ -1021,6 +1026,10 @@ def create_server(tools: AicadTools | None = None) -> MCPServer:
                     description="frame strength: holds(), loads and supports, the frame model's bounds and validity, "
                                 "printed allowables, joints and seams (the text of aicad help structure)"
                     )(structure_text)
+    server.resource(STIFFNESS_URI, name="stiffness", mime_type="text/plain",
+                    description="the tool tip's stiffness: mech.tip_ok, its loop, springs, the joint table, bands, "
+                                "break-evens, play and the accuracy evidence (the text of aicad help stiffness)"
+                    )(stiffness_text)
     server.resource(PROJECT_URI, name="project", mime_type="text/plain",
                     description="every key project.toml takes: its default and the lint or check that reads it (the "
                                 "text of aicad help project)")(project_text)
````

Modify `src/aicad/parts/help.py`:

````diff
@@ -110,6 +110,9 @@ _CUTTING = (
     "  Design points: 10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive (Sienci's stiffness",
     "    rating commentary, typical: aicad.parts.cutting.DESIGN_POINTS).",
     "  State it where it acts: drives(..., force=30*N) on each axis, or Load(self.cutter.tip, (0*N, 30*N, 0*N)).",
+    "  How far the tip gives under it: mech.tip_ok(self.cutter.tip, self.spoil, load=cut, within=0.1*mm, by=[x, y,",
+    "    z]), the cutter banded from a stepped rod to its whole stickout; Spindle(..., stiffness=) when measured (no",
+    "    maker publishes it: left out, its break-even is printed): aicad help stiffness.",
     "",
     "The travel and the area",
     "  mech.turns(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)]): every pair along the motion it has",
````

Modify `src/aicad/skills/building-mechanisms/SKILL.md`:

````diff
@@ -22,7 +22,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 - [ ] nut-traps: A nut is held in hole.nut_trap (screw_fits into it), its print orientation stated: a top-loaded pocket opens away from the bed, a captive one has its slot.
 - [ ] load-path: holds(...) passes on each belt loop (its towers and what joins them) and on the heaviest load path, and belt_ok's frame rule passes, with no force typed that the model has (aicad help structure); a load hangs from no screw in tension: a flange nut's flange under the carriage.
 - [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
-- [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed.
+- [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed. A machine that cuts checks its tip with that force and a stated tolerance: mech.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z]) passes, or straddles with its deciding terms allowed saying why (the test to run); its top term is read before buying stiffer rails, and no stiffness is typed but a measured Spindle(..., stiffness=) (aicad help stiffness).
 - [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.
 - [ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_XH), never in it; every cable held by catalogue clips (Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"): aicad help clips), along= the way the cable runs, cables that run together sharing a clip, no part of your own with a port; span's proposals pasted where a still span runs too long; each terminal sits on its part (seated); yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness.
 
@@ -44,7 +44,8 @@ the motion over its whole stroke, and that every screw can be reached once the p
 6. A router: one ball-screw stage class placed three times (Z on X's plate), the spindle clamped by its band, the
    cutter in its collet (its tip from the stickout), a drag chain on the moving axis, rated feet (feet_ok); state
    the cut (aicad help cutting) and drive each axis with it (aicad help screws; resources/decisions.md, "A router's
-   ball-screw axis"; examples/router).
+   ball-screw axis"; examples/router). State a tolerance and a force and run mech.tip_ok over the axes; read its
+   top term before buying stiffer rails (aicad help stiffness).
 7. Answer each Check item in the docstring; resources/decisions.md has the recipes, numbers.md the sizes.
 
 ## Decide first
@@ -72,6 +73,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 | "can I get a key on that screw?" | reach() on every screw, at the carriage's position |
 | "a plotter", "a pen plotter", "a CNC axis" | one belt axis class placed twice, turns(self, [self.x.travel, self.y.travel]) |
 | "a CNC router", "a mill" | one ball-screw stage placed three times, turns(..., allow=), covers, drives with a stated cut |
+| "is it stiff enough", "how much will it deflect", "will it chatter" | mech.tip_ok with a stated tolerance and force: the band, its top terms and their fixes (aicad help stiffness) |
 | "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |
 | "wiring", "a cable chain", "cut list for the harness" | Cable, cables_ok, aicad export --format cables (aicad help cables) |
 | "cable clips", "tie mounts", "zip-tie the wires down" | Clip from the catalogue (aicad catalog clip), its mount cut for you (aicad help clips) |
@@ -104,6 +106,8 @@ More in `resources/sounds-like.md`.
 - `aicad help belts`: the belt's declaration, its rules and their sources, drives, sag and lifts.
 - `aicad help screws`: a ball-screw drive's parts and drives' speed, thrust and holding; `aicad help cutting`: the
   tip, the cut, turns(allow=), covers, drag chains, feet_ok.
+- `aicad help stiffness`: the tool tip's stiffness: tip_ok, its loop, springs and joints, the bands, break-evens
+  and play, and a weak router made stiff.
 - `aicad help cables`: a cable run: Cable, junctions before the chain, clamps, cables_ok's rules, the cut list and
   the harness (aicad export --format cables); `aicad help clips`: catalogue clips, their mounts, bundles, spans and
   proposals.
````

Modify `src/aicad/skills/building-mechanisms/resources/decisions.md`:

````diff
@@ -373,3 +373,14 @@ unpowered unless a brake holds it, a counterbalance (`counter=`) or its guides'
 holds it too, but its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN and is over the coupler's
 2N·m: drives warns stall-thrust, and the fix is a driver current limit or the 1.2N·m motor with a brake. The machine sweeps its three axes with the cutter allowed into the spoilboard and
 checks the area: `aicad help cutting`. examples/router is a whole router built from this axis.
+
+Then the tip's stiffness: state the tolerance the work needs and the force the axes are driven against, and check
+the cutter's tip against the spoilboard over the three axes:
+
+        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])
+
+It reads each direction as a band and passes, fails, or straddles naming the terms that decide it, each with its
+fix and a test. Read the top term before buying stiffer rails: on the router it was the cutter's stickout (a
+shorter catalogue cutter, the Onsrud 63-620, cut its term to 0.375 of the #201's), then the feet's joints and the
+plates' band, which only a dial test settles; a one-beam gantry on single brackets fails on the beam's torsion,
+which twin beams or a closed section fix and stiffer rails do not (`aicad help stiffness`).
````

Modify `src/aicad/skills/machining-parts/SKILL.md`:

````diff
@@ -17,8 +17,8 @@ and comes out as drawn.
 - [ ] stock: The docstring names the stock the part is cut from (a plate's or a bar's thickness, a round bar's diameter), and a check() keeps the part's sizes within it.
 - [ ] setups: Every feature is reached from as few sides as possible (one or two setups, named in the docstring, each with the faces it is clamped by and the datum face it is measured from); nothing needs a cutter under an overhang (an undercut) unless a special cutter is named.
 - [ ] inside-corners: Every vertical inside corner of a pocket, slot or step is rounded, about 1.3 times the cutter's radius and at least a third of the cavity's depth (typical), in a check(); where a square part must seat, dog-bone reliefs instead, or the mating part's corners stated as at least as round. Not applicable to a turned part.
-- [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical, each in a check(). Not applicable to a turned part with no pocket or deep hole.
-- [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): min_wall(t) in checks() (min_wall() alone reads [fdm]).
+- [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical: the cnc-pocket-depth and cnc-hole-depth lints read them; any allowed says why. Not applicable to a turned part with no pocket or deep hole.
+- [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): the cnc-thin-wall lint reads them; min_wall(t) in checks() for a stated minimum (min_wall() alone reads [fdm]).
 - [ ] holes: Holes are standard drill sizes (ISO 273 clearances from hole.clearance(), tap drills from hole.tapped(), as in resources/numbers.md, otherwise whole or half millimetres, typical); a tapped hole is its tap drill (the screw's diameter less its pitch, for ISO coarse threads) with about 1.5 to 2 times the diameter of thread in aluminium (more adds little), and the thread is named on the port's hardware= and in the docstring (hole.tapped keeps a machined thread cosmetic).
 - [ ] heads: A screw head that must sit flush or below is hole.clearance(screw, seat="counterbore") (DIN 974-1: M3 6, M4 8, M5 10, M6 11mm, from the standard) or seat="countersink" with a flat head (ISO 10642, 90deg), with about 3mm or more of material left under it.
 - [ ] tolerances: Only fits carry a tolerance tighter than the shop's default (about ±0.1mm, typical): a bearing bore (M7/N7 for a pressed outer ring, H7 only for a slide-in seat), a dowel hole (H7), a locating face; each is stated in a check() or the docstring with its fit, the project's [fits] press and close set to the machined fits, and nothing else is.
@@ -96,7 +96,13 @@ More in `resources/sounds-like.md`.
 
 ## Known limits
 
-- No CNC lints yet (M10a: tool reach, corner radii, pocket depth): each rule above is a `check()`.
+- The CNC lints read the model (`aicad help lints`): inside corners, pocket depth, hole depth, small holes, a blind
+  tap's depth past its thread (`hole.tapped(M3, thread_length=8*mm)` in a hole drilled 0.5·D deeper), threads under
+  M6, thin walls, undercuts, setups, stock and knife edges, and a rail's datum face. An error lint fails the build
+  until fixed or allowed with its reason (`self.allow("cnc-inside-corner", on=..., reason=...)`); `[cnc] shop =
+  "self"` (or a part's `shop = "self"`) holds the part to Hubs' recommended lines, and `[cnc] cutter` sets the
+  corner radius read. Not linted: edge breaks, fits and tolerances, standard drill sizes, sheet goods, the tool
+  holder's reach: those stay `check()`s or the docstring.
 - A machined thread is cosmetic unless `hole.tapped(..., modelled=True)`; no tolerances, no dog-bone feature: name the thread, state the fit, draw the reliefs as `Holes`.
 
 ## Resources
````

Modify `src/aicad/structure/help.py`:

````diff
@@ -159,6 +159,23 @@ def structure_text() -> str:
         "  Put a frame's T-nuts and brackets on its path: off it they join nothing, and holds fails naming them.",
         "  feet_ok(self) puts the machine's weight on its rated feet (aicad help cutting).",
         "",
+        "Guides, drives and springs (R2)",
+        "  A carriage on its rail (aicad.parts' Rail and Carriage) is a spring between the carriage and the rail, no",
+        "  longer a contact: radial at Hiwin's rigidity for its preload class (Carriage(preload=\"Z0\"), Z1, ZF or",
+        "  \"unbranded\"), lateral 0.7x it (0.5 to 1.0, other makers), roll k·r², pitch and yaw k·L²/12; free along",
+        "  the rail, where the drive holds it. A mech.BallScrewPair in the model is a spring along its slide between",
+        "  the nut's holder and the fixed support's (the shaft A·E/a, the nut, the support, the coupler reflected",
+        "  through the lead, in series). Each spring sits at its band's stiff end with the joints rigid, its soft",
+        "  end with them pinned. Each block is rated against its C0 (Hiwin's static safety 3.0, the equivalent-load",
+        "  method), each drive's force along it against its fixed support's permissible axial load (THK); a block",
+        "  past 2.8x its preload warns preload-exceeded (its stiffness falls to the clearance curve).",
+        "  A slide whose drive is not in the model is free along its rails: a load along them is a free motion. A",
+        "  load that reaches no ground on the path but where it comes in (the spares holding it at its own node)",
+        "  warns load-not-carried, never a 0mm pass. A load carried to the path through a screwed part keeps its",
+        "  moment (the least wrench over its screw groups); through anything else it is shared equally (E1's).",
+        "  Plates: holds rates a plate as its beam; its stiffness band (x0.284 to x2 in its plane, x3 out of it) is",
+        "  tip_ok's (aicad help stiffness), as is a spread pattern's stiffness and a face-to-face joint's opening.",
+        "",
         "Seams (fdm.split)",
         "  A half-lap seam is a joint whose lever is its plies' spacing: in the pinned bound the seam's moment is a",
         "  couple across its plies (the probe's 10mm base: 12.1N·m becomes 2.34kN over a lever of 5.19mm, 780N for",
````

Create `src/aicad/structure/stiffness_help.py`:

````python
"""`aicad help stiffness` (R2 spec §9; MCP aicad://reference/stiffness): `tip_ok`, the tool tip's stiffness. The loop
and its two ends, the springs (guides, drives, the cutter, the spindle's nose, the motor), the joint table with each
row's evidence, the members' bands, the kinds, how to read a band, a break-even and a straddle, the accuracy evidence,
the play, the first mode, the cheapest missing measurement (a bracket coupon) and a worked weak-to-stiff example
(the router's variants: tests/test_r2_weak_router.py holds its numbers to the built ones). Pure Python."""

TIP_EXAMPLE = ("yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], "
               "name=\"wood\")")
# The worked example's stiff ends along Y (µm at 30N), as tests/test_r2_weak_router.py builds them
WORKED = {"weak": 880, "two_z": 870, "router": 30}
COUPON_ARM = 200.0  # mm: the bracket coupon's arm
COUPON_LOAD = 9.81  # N: 1kg on it
WIDTH = 116


def coupon_tip() -> float:
    """How far 1kg on a 200mm arm moves the arm's end (mm) on one 2020 bracket at its central figure."""
    from aicad.structure.joint_springs import bracket

    return COUPON_LOAD * COUPON_ARM / bracket(20.0).centre[4] * COUPON_ARM


def stiffness_text() -> str:
    """The page."""
    from aicad.structure.joint_springs import BRACKET_ROWS, K_SCREW
    from aicad.structure.member_bands import OUT_OF_PLANE_SOFT, SOFT_IN_PLANE, STIFF
    from aicad.structure.springs import KINDS
    from aicad.structure.tip_data import ACCURACY, CLASSES, FIRST_MODE_FLAG
    from aicad.kits.mech.tip import TARGETS

    rows = ", ".join(f"{s}-series {c / 1e6:g} kN·m/rad ({lo / 1e6:g} to {hi / 1e6:g}, {kind})"
                     for s, (c, lo, hi, kind) in BRACKET_ROWS.items())
    return "\n".join(_wrapped([
        "aicad stiffness: how stiff a machine's tool tip is under its cut (mech.tip_ok, aicad.kits.mech)",
        "",
        "mech.tip_ok holds the cutter's tip against the work under a stated cut, as a loop of springs and beams solved",
        "at each pose, not FEA. Each term's stiffness is a band (a stiff end, a centre, a soft end), never one number,",
        "each with its kind and its source.",
        "",
        "mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name=None)",
        "  tip: a tool's tip port (self.x.cutter.tip); work: the part the work is held on (self.y.spoil).",
        "  load: the cut (cutting_force's Cut: its in-plane resultant along x and y, its axial along z; a force",
        "  30*N along x, y and z in turn; or a Load). State the force you design to (aicad help cutting).",
        "  within= the deflection allowed at that load, or k= the stiffness wanted; one, never both. With neither it",
        f"  is refused, naming the research's derived cases: {TARGETS[0]}; {TARGETS[1]}.",
        "  by: the slides that move the tip (each at its two ends and its middle; a vertical slide at its lowest);",
        "  at: one position instead. torque: the screws' torque where no screw_fits(torque=) in the same checks()",
        "  states it (a face-to-face joint closed below decompression is rigid).",
        "    " + TIP_EXAMPLE,
        "",
        "The loop",
        "  The parts between the tip and the work: the blocks of the connection graph on the way from one to the",
        "  other. A dangling branch (a drag chain, its tray, a motor) is not on it: its mass is, in the first mode.",
        "  A bought block (a carriage, a BK10, a spindle) is rigid inside; a rail goes into its bed, a carriage into",
        "  its plate; each pose moves the moving parts and re-places their guides and drives.",
        "  A slide with no drive is no loop: bad-load, \"declare its drive\" (a mech.BallScrewPair in the same model).",
        "",
        "The springs",
        "  Guides: each carriage on its rail, radial from Hiwin's rigidity at its preload class (Z0, Z1, ZF,",
        "  \"unbranded\"), lateral 0.7x (0.5 to 1.0: NSK, Rexroth, Schneeberger), roll k·r², pitch and yaw k·L²/12",
        "  (derived, unverified). Carriage(preload=) states the class; a load past its preload warns preload-exceeded.",
        "  Drives: the screw's shaft A·E/a to its fixed support, the nut (each maker's K at its own load), the",
        "  support's bearings, the coupler's twist reflected through the lead; in series between the nut's holder and",
        "  the fixed support's.",
        "  The cutter: a stepped carbide rod at its stiff end (flutes at 0.8·D, then the shank), the whole stickout",
        "  at 0.7·D at its soft (E 600GPa). A cutter past its collet's least insertion (ER: two thirds of its",
        "  length) is refused; past the nut into the spindle's bore it needs Spindle(..., bore=).",
        "  The spindle's nose: Spindle(..., stiffness=) when measured. No maker publishes it: left out, the check",
        "  prints its break-even instead (the stiffness above which the stiff end still holds).",
        "  The motor: Nema(..., holding=) when the drive's holding torque is the loop's (an unpowered axis).",
        "",
        "Joints: the joint table (each row with its evidence)",
        "  Face to face, screwed metal on metal: rigid below its decompression moment (n·F_p·b/6 about each row; four",
        "  M5 at 5kN across 60mm, 200N·m); above it Σk·z² about its compression edge, k "
        f"{K_SCREW[0] / 1e3:g} to {K_SCREW[1] / 1e3:g}kN/mm a screw",
        "  (Macillo). With no torque stated its band runs closed to zero preload, and the closure break-even (the",
        "  preload that keeps it shut) is printed: screw_fits(..., torque=0.5*N*m) states it (F = T/(K·d), K 0.3 to",
        "  0.2). Past decompression warns decompresses; past μ·n·F_p warns slips (μ 0.2, a placeholder).",
        f"  T-slot brackets in their plane: {rows}; two brackets 1.5 to 2.5x one; out of plane",
        "  x0 to x1 (a placeholder); a single bracket in its member's torsion is a friction pivot, pinned at its soft",
        "  end. A joining plate Σk·r² over its T-nuts (20kN/mm each below slip); a brace k_b·a² (about 10x a",
        "  45-series bracket at 100mm). Guler's tests and the research's joint table: derived or unverified, labelled.",
        "  A joint the table has no row for is bounded: rigid within its band, pinned (E1's row free about its line)",
        "  in the outer bound only.",
        "",
        "Members",
        "  Beams as holds reads them (aicad help structure). A plate-like member (width over 5x its depth) is banded:",
        f"  in its plane x{STIFF:g} to x{SOFT_IN_PLANE:g} of the beam's bending, out of it to x{OUT_OF_PLANE_SOFT:g} "
        "(Batista's and Li's plate",
        "  solutions; the base read at its point ties). An extrusion's It is 0.10 to 0.15·I (typical), a drawn",
        "  T-slot's held to its open wall's J, never Bredt's closed reading.",
        "",
        "Reading it",
        f"  The kinds: {', '.join(KINDS)}. Every term in the record has its kind, its band and its source;",
        "  no stiffness is printed without its band.",
        "  The verdict, at each direction (x, y, z) over the poses: passes even at the soft end; fails even at the",
        "  stiff end (fails); else straddles (passes, warning stiffness-straddles).",
        "  The terms ranked by their share of the tip's compliance (strain energy), the top 5 with their µm band.",
        "  A straddle names the terms that decide it (those whose swing moves the verdict), each with a fix and a",
        "  test: the cutter a shorter stickout; a joint its torque, a gusset or a brace; torsion twin beams or a",
        "  closed section; a guide a stiffer class or a second rail. Read the top term before buying stiffer rails.",
        "  Omitted terms give break-evens: the stiff end holds only while the term is over that stiffness.",
        "  The outer bounds: every bounded joint rigid, then pinned.",
        "",
        "The accuracy",
        f"  {ACCURACY}.",
        f"  Reference classes: {CLASSES}.",
        "  The band is printed with this line beside it, never multiplied into it.",
        "",
        "Play",
        "  Kept apart from the springs: a ball nut's axial play (THK, 50µm unpreloaded), a guide's clearance (Hiwin:",
        "  ZF 4-10µm, Z0 0-3µm). Play alone over the allowance warns play-exceeds (a firmware's backlash",
        "  compensation takes out a nut's play: say so in the allow's reason).",
        "",
        "The first mode",
        "  Rayleigh's quotient on the static shape, an upper bound; under "
        f"{FIRST_MODE_FLAG:g}Hz warns low-first-mode. Chatter is",
        "  not predicted (no source gives a hobby machine's damping).",
        "",
        "The cheapest missing measurement",
        "  The joints carry most of the band. A bracket coupon settles a row: two 2020 pieces, one bracket, a",
        f"  {COUPON_ARM:g}mm arm and a dial indicator: 1kg on the arm's end moves it about {coupon_tip():.1f}mm at the "
        "table's",
        "  central figure. aicad does not take it yet (R3's measured=).",
        "",
        "Worked: a weak router made stiff (examples/router/variants/weak_router.py)",
        "  One 4040 gantry beam on a single bracket each side, X on one rail, Z on one rail: at 30N along Y,",
        f"  even the stiff end moves about {WORKED['weak']}µm and it fails; the top term is the beam's torsion (x.bed:",
        "  twin beams, or a closed section), the single brackets each a friction pivot in it.",
        f"  Z on two rails (TwoZRails): about {WORKED['two_z']}µm, still the beam. The router itself, a closed U beam",
        "  on two rails between plate uprights (the research's \"replace rotations with axial paths\"): about",
        f"  {WORKED['router']}µm, passing 0.1mm at 30N along Y.",
    ]))


def _wrapped(lines: list) -> list:
    """Each line over the page's width wrapped at its own indent (the figures read from the tables run long)."""
    import textwrap

    out = []
    for line in lines:
        indent = line[:len(line) - len(line.lstrip())]
        out += textwrap.wrap(line, WIDTH, subsequent_indent=indent) if len(line) > WIDTH else [line]
    return out
````

- [ ] **Step 4: Run them and the run-also list and see them pass.** `uv run pytest tests/test_r2_help.py tests/mech/test_fuzz_r2_discovery.py tests/test_r2_weak_router.py tests/test_help_discovery.py tests/test_help_find_discovery.py tests/test_help_names_discovery.py tests/test_skills.py tests/addressing/test_help.py tests/holes/test_discovery.py tests/test_r1_discovery.py tests/test_e1_discovery.py tests/test_w2_discovery.py tests/test_reference.py tests/test_m2d_help_lints.py tests/test_meta.py -q -p no:randomly`. Run `tests/test_r2_weak_router.py` alone (about 70s), then the rest (about 45s). Expected: all pass; each `SKILL.md` at 130 lines or fewer and 12 items; `aicad help --find stiffness` lists `help stiffness` first.

- [ ] **Step 5: The fuzz properties** (under the `ci` profile, about 25s or less; the close runs them under `fuzz`).

Create `tests/mech/test_fuzz_r2_discovery.py`:

````python
"""Fuzzing R2's discovery (spec §11.4, pure): every `tip_ok` refusal names what to give. Any mix of a target (within=,
k=, both or neither; any sign; a length, a stiffness or the wrong kind) and a torque either declares the check or is
refused with the argument to give and its form (within=0.1*mm, k=0.3*N/um, torque=0.5*N*m) or the
research's derived cases."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, m, mm, um
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.parts import Carriage

BLOCK = Carriage("MGN12H")
VALUE = st.one_of(st.none(), st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * mm),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N / um),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N * m))
NAMES = ("within=", "k=", "torque=", "0.25 N/µm", "over 0")


@given(VALUE, VALUE, VALUE)
def test_every_refusal_names_what_to_give(within, k, torque):
    try:
        mech.tip_ok(BLOCK.rail, BLOCK, load=30 * N, within=within, k=k, torque=torque)
    except AicadError as e:
        assert any(w in e.message for w in NAMES), e.message
````

Run: `uv run pytest tests/mech/test_fuzz_r2_discovery.py -q -p no:randomly`. Expected: pass.

- [ ] **Step 6: Commit.**

```bash
git add docs/guide/claude-code.md docs/guide/frame-strength.md docs/guide/materials.md docs/guide/router.md src/aicad/help_pages.py src/aicad/hole/help.py src/aicad/mcp_server.py src/aicad/parts/help.py src/aicad/skills/building-mechanisms/SKILL.md src/aicad/skills/building-mechanisms/resources/decisions.md src/aicad/skills/machining-parts/SKILL.md src/aicad/structure/help.py src/aicad/structure/stiffness_help.py tests/mech/test_fuzz_r2_discovery.py tests/test_r2_help.py tests/test_r2_weak_router.py
git commit -m "R2 Task 12: help and skills: aicad help stiffness and aicad://reference/stiffness (the loop, springs, joint table, bands, break-evens, accuracy, play, the bracket coupon, a weak router made stiff); help structure's guides, drives and springs; help addressing's build states; help holes' thread_length; the skills' tip_ok and CNC lints

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


---

### Task 13: The after-probe, the final review, the fuzz run, the suite, the budget and the close (controller-run)

No implementer: the controller runs it, as W2's Task 10.

1. **Merge master into `r2`** if it moved (other agents work in this checkout). Resolve, then run Tasks 8 to 12's test files (`tests/test_router.py` and `tests/test_r2_weak_router.py` alone, each in its own run) and `tests/test_check_cache.py`. If master changed the check cache, re-read Decision 10: no `tip_ok` may replay a stale torque.
2. **The fuzz run before the merge** (spec §11.1's solver and lint properties), nothing else heavy running: `uv run pytest tests/structure/test_fuzz_r2_springs.py tests/structure/test_fuzz_r2_guides_drives.py tests/parts/test_fuzz_r2_tool_end.py tests/structure/test_fuzz_r2_joints.py tests/structure/test_fuzz_r2_members.py tests/mech/test_fuzz_r2_tip_loop.py tests/mech/test_fuzz_r2_tip_report.py tests/mech/test_fuzz_r2_rail_holders.py tests/reach/test_fuzz_r2_states.py tests/reach/test_fuzz_reach.py tests/kernel/test_fuzz_r2_cnc_features.py tests/kernel/test_fuzz_r2_cnc_brep.py tests/mech/test_fuzz_r2_discovery.py -q -p no:randomly --hypothesis-profile=fuzz` (the states' file alone took 8.5 minutes: run it last, or by itself). A falsifying example is a bug: fix it with a regression test before going on.
3. **The full suite, once** (about 38 minutes; `pgrep -fl python` first, nothing else running): `uv run pytest -q -p no:randomly`. Every failure is R2's to fix (no test outside the tasks' lists may change).
4. **The router's budget** (spec §11.3, Decision 15): its cold build against master's, back to back, twice each, each from a clean copy of `examples/router` (`rm -rf .aicad out`; `uv run --project <checkout> aicad build parts/router.py --no-skills --brief`), the medians in the close: R2 within 30s of master (planning: 56.6 against 75.7s). The router docstring's and `docs/guide/examples.md`'s and `router.md`'s "about a minute cold" become the measured R2 figure; `tip_ok` replays from the check cache (a warm rebuild re-runs neither).
5. **The after-probe** (spec §11.5), against a **fresh baseline** (below): two fresh Sonnet agents, one per run, each from the same starting project, the baseline on master at its SHA before the merge and the after-probe on `r2`, each with the brief below unchanged, in `docs/superpowers/practice/router-stiffness-probe-baseline/` and `router-stiffness-probe-after/`. Score the after-probe against the baseline in `router-stiffness-probe-after/COMPARISON.md`:
   - `tip_ok` run with a tolerance it states and a force from `cutting_force` (the baseline has no tip check: what it did instead), no stiffness typed by hand;
   - the tip reported as a band with its top terms and omissions as aicad printed them;
   - a design or tolerance change where the verdict failed or straddled, saying which;
   - the CNC lints clean or allowed with a reason;
   - every screw reached, those under payloads in verified `without=` states, the build order stated;
   - tool calls, stuck points, build times, and tokens by kind with the API-equivalent cost (the analyser's prices, stated: `evals/probe_runs.py`), against the baseline's; the R1 after-probe's 57 to 68 calls beside them for scale (a different brief).
   A stuck point that is R2's gets fixed (with its test) before the merge, or named a carry-over with its reason.
6. **The final review**: the branch's whole diff against master (`git diff master...r2`), read against the spec's principles and this plan's Global Constraints: every number sourced or labelled, every message naming a fix, no `!r` of a value, purity (`tests/test_meta.py`), the check cache's keys (`TipOk`'s siblings), the Decisions here honoured or changed with a reason.
7. **The close**: the R2 spec's Outcome section (what shipped, the measured budget, the nut's figures restated (Decision 1), the after-probe against its baseline, the carry-overs below and any new), the roadmap's R2 row (`docs/superpowers/roadmap-backcast-cnc-router.md`), main spec §10's milestone row (Milestone R2: done), the full suite's count in the close commit's message, and the memory note for R2. Merge `r2` into master locally, then push master (`git push gitea master`).

**Why a fresh baseline.** No existing probe fits: the R1 after-probes (`router-probe-after/a`, `b`, `c`) designed a router from scratch on R1's aicad, before cables, clips, the check cache and `--only`, and asked none of tip stiffness against a tolerance, machinability or a build order; W2's baseline is about cables. A baseline on master with the same brief and the same starting project costs one run and makes every number in the comparison mean what it says. The brief starts from a copy of the router so both runs spend their calls on R2's questions, not on rebuilding a machine (the R1 after-probes took 57 to 68 calls to get that far).

**The brief** (from `docs/superpowers/practice/PROBE-BRIEF-TEMPLATE.md`; the controller writes it to each run's `BRIEF.md`, its `<SHA>` filled, and copies the starting project):

````markdown
# Router stiffness probe: the brief

aicad at `<SHA>`, <date>.

Your project is a desktop CNC router someone else designed in aicad: a moving table on Y under a fixed gantry, 300 x 300 x 80mm of travel, MGN12 rails, SFU1204 ball screws on BK10/BF10 supports, NEMA 23 motors, a 52mm DC spindle with an ER11 collet, 6061 plates machined by a send-out shop. It builds and its motions, drives, feet and cables check. You are getting it ready to build and to cut with.

- **Accuracy:** it must cut hardwood and plywood to ±0.1mm, and take light finishing passes in 6061 aluminium to ±0.025mm. Choose the cutting forces you design to and say where they come from. Say, for each axis, whether the machine holds those tolerances at the tool tip under the cut, across its working area, and what decides it. Where it does not, change the design (or the cutter, or the tolerance you promise for that material) and say why.
- **Machinable parts:** every machined plate goes to a shop as drawn. Make each one machinable as a 3-axis mill would cut it, or say why a feature stays as it is.
- **A build order:** say in what order the machine goes together. Every screw must be reachable with a hex key or screwdriver at the step it is driven, including the screws under parts that go on later.

Check what you can with aicad:
- the tool tip's deflection under your cutting forces, along X, Y and Z, over the working area;
- the frame and the drives where they carry the cut;
- the machined parts as a shop would read them;
- every screw's reach in the state it is driven in.

Render it at two poses: the table at one end of Y with the gantry's carriage at the other end of X, and Z at its lowest.

Wherever aicad cannot model or check something you need, record it as a stuck point.

## Off limits

Don't open, diff or copy `examples/router` or anything under it, nor `docs/superpowers/practice/router-stiffness-probe-*` other than your own folder: they answer part of this brief. Your project is a copy of the router as it was before this work; read any other example, guide or skill you like.

## How to work

- Work in `docs/superpowers/practice/<router-stiffness-probe-baseline or -after>/project/`, an aicad project (the router's copy: `parts/router.py`, `lib/`).
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`, so a trial part there fails the test or adds noise to it. Keep trial parts, sweeps and scripts in `project/scratch/` and build them by path: `aicad build scratch/try.py`.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example, best hits first. `aicad help NAME` prints a name's signature, docstring and fields (`aicad help mech.Swing`, `aicad help BallBearingSpec`). `aicad catalog` alone lists the hardware kinds, each with a query to try.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` runs only the checks whose names start with one of the prefixes, and `--skip PREFIX,...` leaves some out: `--only cables_ok`, `--skip reach,turns`. Such a build is partial and never a pass, so build the whole file once a batch of edits is done. `aicad test` takes them too.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS` (`--timeout 1500` for a frame's `holds`). `inspect`, `measure` and `render` run no checks, so they take seconds: settle each edit with them, and build at checkpoints (`aicad skill designing-an-object when-to-build.md`).
- **Keep builds under 5 minutes where you can.** A longer wait lets the prompt cache expire, and the whole context is written again. Run a build that must take longer in the background.
- `--no-skills` leaves the skills block out of `aicad build` and `aicad test`; no other command takes it.

## The shell: zsh on macOS

Commands run in zsh, with BSD tools:
- **Quote globs:** `grep -rn Swing docs src --include='*.md'`. Unquoted, zsh aborts the whole command: "no matches found".
- **Edit files with the Edit tool, or with Python.** On macOS `sed -i` needs a suffix argument: `sed -i '' 's/old/new/' FILE`.
- **Separate outputs with `echo ----`, never `echo ====`** (zsh: "==== not found").
- **zsh doesn't split `$var` into words.** Give each `-o KEY=VALUE` separately, or use an array (`o=(-o a=1mm -o b=2mm)`, then `$o`) or `${=o}`.
- **No `sleep N; cmd`:** it is blocked. Run a long build in the background and wait for it with Monitor.
- **`aicad measure` takes several expressions, `aicad inspect` one path:** `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build.

## The report

When done, give your report as your final message, in four sections:
1. What I built: what you changed and why, the forces and tolerances you chose and their sources, the tip's deflection along each axis as aicad gave it (or as you worked it out), the build order, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports, saved inside the project under `renders/` and `exports/`, with a machining file for each machined plate.
````

The starting project for both runs: `examples/router` at master `d5d9dd7f` (the #201, no `tip_ok`, no CNC lints), copied whole (`git archive d5d9dd7f examples/router`) to each run's `project/` (`project.toml`, `parts/`, `lib/`); `variants/` does not exist there.

## Success criteria → their tests or evidence

| Spec §11 | Where |
|---|---|
| 1. Carriages: one MGN12H's roll 2.66×10³ N·m/rad, 188µm at 50N 100mm off a single rail; 2 x 2 Z0 blocks pitch 6.7µm on radial springs, 5.2–5.9µm with moment springs | Task 2 `tests/structure/test_r2_guides_drives.py::test_an_mgn12hs_roll_is_k_r2`, `::test_two_by_two_blocks_pitch_as_the_research_says` |
| 1. The drive: an SFU1204 400mm from its BK10 about 17 N/µm (about 12 with a jaw coupler); Misumi's slit reflects 420 and 938 N/µm; Hiwin's ranking | Task 2 `test_r2_guides_drives.py::test_the_sfu1204_drive_sums_as_the_research_says`, `::test_a_coupler_reflects_through_its_lead`, `::test_hiwins_worked_example_and_fixed_fixed`, `::test_the_nut_by_hiwins_m39_each_makers_k_at_its_own_c` |
| 1. The lever (Røsjordet & Hovland Eqs. 4–6): 2.91, 5.39, 4.32 N/µm | Task 1 `tests/structure/test_r2_springs.py::test_the_lever_reproduces_rosjordet_and_hovlands_three_stiffnesses` |
| 1. The cutter: 6mm 35mm out 46–78µm at 50N whole-stickout; the #201 21.8µm at 30N stepped | Task 3 `tests/parts/test_r2_tool_end.py::test_a_6mm_cutter_35mm_out_deflects_46_to_78um_at_50n_on_the_whole_stickout_rule`, `::test_the_201_45mm_out_bands_from_a_stepped_rod_to_the_whole_stickout` |
| 1. Torsion: item's 40x40 about 230µm at 50N; two 100mm apart 8–31µm | Task 5 `tests/structure/test_r2_members.py::test_an_item_40x40_twists_230um_held_at_both_ends`, `::test_a_typical_it_is_a_band_of_ten_to_fifteen_percent_of_i`; the twin beams' 8–31µm (by end conditions) the feasibility study's check, not re-pinned |
| 1. Brackets: 2020 single 18mrad, 4.5mm at 250mm | Task 4 `tests/structure/test_r2_joints.py::test_a_2020_bracket_under_12_5nm_turns_18mrad_and_moves_4_5mm_at_250mm` |
| 1. Joints: four M5 at 5kN across 60mm decompress at about 200N·m; slip μ·n·F_p | Task 4 `test_r2_joints.py::test_four_m5_at_5kn_across_60mm_decompress_at_about_200nm` |
| 1. Plates: Batista within 1%, the corners' 0.025507, Li's 0.039142 | Task 5 `test_r2_members.py::test_the_plate_coefficients_against_aicads_ei_member` |
| 1. Targets 0.25 and 0.6 N/µm | Task 6 `tests/mech/test_r2_tip_loop.py::test_a_missing_target_is_refused_naming_the_derived_cases` |
| 1. Solver: shares sum to the compliance; band samples within ends | Task 1 `test_r2_springs.py::test_linear_equals_solve_and_its_energies_sum_to_the_work`, `tests/structure/test_fuzz_r2_springs.py`; Task 6 `tests/mech/test_fuzz_r2_tip_loop.py` |
| 1. Lints fire at their thresholds; `shop = "self"` tightens | Tasks 10, 11 `tests/kernel/test_r2_cnc_features.py`, `tests/kernel/test_r2_cnc_brep.py`, their fuzz files |
| 1. States: `without=` verifies an ordered removal, refuses one with no straight way out naming the blocker | Task 9 `tests/reach/test_r2_states.py` |
| 2. Every term has a kind and a source; no stiffness without its band | Task 7 `tests/mech/test_r2_tip_report.py::test_the_terms_ranked_the_cutter_first_each_with_its_kind_and_band`, `tests/mech/test_fuzz_r2_tip_report.py` |
| 2. A missing spindle stiffness gives a break-even, never a number | Task 7 `test_r2_tip_report.py::test_an_omitted_nose_gives_a_break_even_never_a_number`, `::test_a_stated_nose_stiffness_is_a_term` |
| 2. A straddle names its deciding terms with a fix and a test | Task 7 `test_r2_tip_report.py::test_play_is_apart_and_the_deciding_terms_name_a_fix_and_a_test`; Task 8 `tests/test_router.py::test_the_tip_straddles_along_x_on_the_feet_and_passes_along_y_and_z` |
| 2. `holds` with a tip load no longer passes 0mm along X | Task 8 `tests/test_r2_weak_router.py::test_holds_is_no_longer_vacuous_along_x`; Task 2 `test_r2_guides_drives.py::test_a_load_whose_drive_is_off_the_path_is_not_carried` |
| 3. The router builds clean with `tip_ok` along X, Y, Z at 9 poses; its terms near the hand budget | Task 8 `tests/test_router.py` (all), `tests/mech/test_r2_tip_loop.py::test_the_router_straddles_along_x_and_y_and_passes_along_z_over_nine_poses`; Measured 3 |
| 3. `holds` on one `Stage`: not a mechanism across the rails; along them into the BK10, rated; carriages against C0 and M0 | Task 2 `test_r2_guides_drives.py::test_a_stage_is_no_longer_a_mechanism_in_any_direction`, `::test_a_load_along_the_rails_runs_through_the_drive_into_the_bk10_and_is_rated`, `::test_every_block_is_rated_against_its_c0` |
| 3. Lints on every machined part, no unexplained allow | Task 11 `tests/test_router.py`'s CNC test; Task 10's `short-engagement` allow with its reason |
| 3. Reach: 48 carriage screws in verified states; the plotter's `without=` | Task 9 `tests/test_router.py::test_every_carriage_screw_is_reached_in_its_build_state`; Decision B9 |
| 3. The weak router fails at its stiff end; the design moves lower it | Task 8 `tests/test_r2_weak_router.py::test_the_weak_router_fails_even_at_its_stiff_end_on_the_beams_torsion`, `::test_each_design_move_lowers_the_band` (Decision 7) |
| 3. A drawn 40x40 is held to its open-wall J | Task 5 `test_r2_members.py::test_a_drawn_t_slot_section_is_held_to_its_open_walls_j` |
| 3. Speed within the budget; `tip_ok` replays from the cache | Task 13 step 4 (Measured 1); Task 6 `tests/mech/test_r2_tip_loop.py::test_the_routers_model_is_reduced_once_and_solved_in_seconds` |
| 4. `help stiffness`, `help lints`, `help addressing` cover their parts; every refusal names what to add | Task 12 `tests/test_r2_help.py`, `tests/mech/test_fuzz_r2_discovery.py`; Task 6 `test_r2_tip_loop.py::test_a_slide_with_no_drive_is_a_loop_that_does_not_hold`; Task 3 `test_r2_tool_end.py::test_a_cutter_set_past_its_collet_needs_the_spindles_bore`; Task 9 `test_r2_states.py::test_a_caged_lid_has_no_straight_way_out` |
| 5. The after-probe against a fresh baseline | Task 13 step 5 |

## Carry-overs

Found while planning, not in R2 (each for the controller's next milestones):

1. **The remaining design moves** (Decision 7): a joining plate or second bracket at each of the weak router's corners, then twin beams 100mm apart, as variants with their test.
2. **A sourced friction coefficient for 6061 faying faces** (Decision 3): `slips` fails once one is fetched.
3. **The feet's joints decide the router's X band** (Measured 3): a face-to-face foot the model reads, or a gusset, would settle it without a dial; the R3 coupon (`measured=`) would calibrate it.
4. **The spoilboard's 36 clamp holes read as screws** over the table's M6 grid (Task 9's states reach 36 M6 nobody fits): a hole spec saying "a clamp's, no screw" would drop them.
5. **Fastening screws reached straight only** in a state: a ball-end key's tilt is not tried for them.
6. **`short-engagement` has no failure line** (IFI's 1.3·d unfetched); the router allows 25 joints at 1.1 to 1.9·d.
7. **A per-body CNC findings cache across builds** (about 2s on the router a build whose verdicts miss).
8. **Not read by the lints:** drafted walls, freeform floors, pockets off the six axes, through windows, the tool holder in the rays; `rail-datum` does not read the carriages' preload.
9. **R3 (spec §10):** the Ritz plate superelement, the warping solve, Dunkerley's bound, validation against HTMCNC's build and the LongMill, `measured=` calibration, the bracket coupon as a user's measurement.
10. **Performance** (the user's "perf later"): `tip_ok` builds its loop in 5.4s of its 10.5; the router's cold build is now about 76s.

## Self-review

- **Spec coverage.** §1 springs in the frame: Tasks 1, 2, 3. §2 joints that bend: Task 4. §3 members: Task 5. §4 `tip_ok`: Tasks 6, 7, 8. §5 `holds`: Tasks 2, 4. §6 CNC lints: Tasks 10, 11. §7 build and service states: Task 9. §8 sequencing: thirteen tasks, no R2b (neither trigger fired: the feasibility study and Task 11's pocket widths). §9 showcase and help: Tasks 8 to 12 (Decisions 6, 7, 8, 13, 14 on the weak router, the moves, `holds`, the cutter and the aluminium point). §10 is out of scope, and nothing here builds it. §11: the table above. The user's decisions: a straddle warns (Task 6, 7); one milestone (§8).
- **Placeholders.** Tasks 1 to 12 give their code whole (the prototype's, each task's tests passing at its own commit; Tasks 9 to 11's diffs are the integrated commits' on Task 8). Task 13 is the controller's.
- **Types and names.** One spelling throughout: `Spring`, `Band`, `Placed`, `FaceToFace`, `MemberBand`, `TipOk`, `Loop`, `Reading`, `tip_ok`, `report`, `verify`; the Names table lists each with its task.
- **Order.** Each task stands on the ones before it: the solver (1), the springs it holds (2, 3, 4, 5), the loop over them (6), its words (7), the machine (8); the states (9) and lints (10, 11) on the machine as Task 8 leaves it; the words for all (12).
- **What could go wrong.** The budget under load (measure back to back); the weak router's numbers if master moves the router's parts (Task 12's help test holds them within 5%); a falsifying example in the fuzz profile; master moving under the branch (the check cache: Task 13 step 1).
