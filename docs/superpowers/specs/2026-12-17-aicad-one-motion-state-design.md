# One motion state: ties between coordinates, bodies derived at each pose, and what reads the state (W2)

**Date:** 2026-12-17. **Status:** landed 2026-12-19 (W2 of the issue plan, https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ;
Daniel, 2026-12-17: wave 2 "one at a time", W2 first; "don't need to ask me unless it's destructive").
**OCCT IDs:** 860-869.
**Issues:** #30, #34, #51, #52, #53.1, #58.2, #58.4, #63.1-3, #66.2, #82, #83, #88; checks #89 against the state.
**Base:** W1, relations as data, master abd9d71d.

## 1. The problem

`aicad.mechanism.Mech` is where motions meet, but each motion adds its own coordinate and nothing ties one coordinate
to another, except one special case: a `CamDrive(by=linkage, ratio=, timing=)` is folded into the linkage's
`TimedKind` (`kits/mech/cam_drive.py`), which demands that the cam's axis lies along the linkage's plane normal. So:

- Nothing turns a part at a ratio of another coordinate (#58.4). The engine draws its cam pulleys, the gerotor's outer
  rotor (8/9 of the crank) and the water pump (21/24) at crank 0, and hides them from the sweep with `rides=` and the
  main pin's `bolt=` list.
- A belt in a linkage's sweep is a still part, so the crank's sprocket turning inside it is a clash (#63.2): `build`
  re-solves held bodies (belts, members) only for kinds with a `belts` section, and a linkage, a cam drive and a timed
  drive have none. The engine puts the belt on the main pin's `bolt=` to hide it.
- A spring under a follower stays at its built length through a sweep and an animation (#52.1). The engine allows
  `parts-overlap` on every valve spring.
- A cam drive, a spin or a timed drive can't be in a list with other motions (#52.2, #53.1).
- `render --animate` draws held bodies as built, and refuses `--section` (#51).
- A passing sweep's closest pair is not printed (#66.2), and nothing lists the clearances at the build pose before
  an 11-minute sweep (#63.3).
- A check over a family of poses or configurations (every joint combination of an arm, #30; every key of the lock,
  #82) and "event A before event B" over a motion (#83) are written by hand.
- A sub-assembly can't be handed its nested link's pose by the motion made later in the parent (#88), so the engine
  repeats the slider-crank and the cam lift in `PistonAndRod` and the head.

## 2. What W2 adds

One state: the **free coordinates** of a mechanism, and every other motion's coordinate a function of one of them
through a **tie**. A pose is a value for each free coordinate; every motion, every body derived from it (a follower on
its cam, a spring between its seats, a belt on its sprockets, a part turned at a ratio) is evaluated there. Every
reader (`turns_ok`, `Mech.poses`, `reach(at=)`, `render --animate`, `springs_ok`, the new spaces and events) reads the
same state, so a motion tied to another can never be left frozen.

### 2.1 Ties (`mech.tie`)

    mech.tie(self.intake_cams, to=self.cycle, ratio=0.5, phase=INTAKE_TIMING * deg)
    mech.tie(self.outer_rotor_turn, to=self.cycle, ratio=8 / 9)        # a Swing turned at a ratio
    mech.tie(self.feed, to=self.screw_turn, ratio=5 / 360)              # mm per deg: a slide on a screw

`mech.tie(driven, to=driver, ratio=1.0, phase=0)`: the driven motion's coordinate is `ratio * driver + phase` (phase
in the driven coordinate's unit; ratio in its unit per the driver's). Any posed motion ties: `Slide`, `Swing`,
`Linkage`, `CamDrive`; `Spin`, trains and gear pairs keep their own proofs and are refused as either end. It is
recorded on both: `driver.ties` (the ties it drives, in order) and `driven.tie`. Refused: tying a motion twice, a
cycle, a motion to itself, a unit mismatch that has no ratio (a ratio is always given across units), and a tie made
after the driven motion has been read by a check (`still_making`'s rule: ties belong to the build that makes them).
The driven motion's built value becomes `ratio * driver.at + phase`, and its own range is not read: the driver's range
maps through the tie. A tied motion's coordinate leaves its own range only when the tie says so, and a driven slide is
refused where the mapped range leaves its own (a slide's range is its rails').

`CamDrive`'s `by=`, `ratio=` and `timing=` are gone: a cam drive's coordinate is its shaft's own turn θ (default range 0
to 360deg), and timing to a crank is a tie. `TimedKind` is deleted; its sweep is the tied sweep below.
`CamDrive.checks(speed=)` reads the speed of the free coordinate the drive is tied to (the crank's), through the tie.

### 2.2 The state (`Mech` over ties)

`Mech(assembly, motions)` closes over ties: every motion tied to a given one, up to its root and down to every leaf,
joins the mechanism once (by identity). `Mech.kinds` holds them all; `Mech.coordinates` holds the free ones only (each
root's); `Mech.values(q)` gives every kind's own value at the free values `q`; `moves(q)`, `poses()`, `label(q)`,
`lines()` read through it. The label names the free coordinates only (`cycle 180deg`), the tied ones listed in the
pass message once (`with intake cams at 0.5x + -20deg`).

### 2.3 The tied sweep (one bound for any rigid bodies)

A line along a free coordinate moves every kind tied to it at once. Its bisection bound is `RigidSweep.turning`, a new
per-body bound: `((units, axis, w, s, before), ...)`, each body's turn `w` (rad over the line) about its own `axis`
(a port, or `(origin, normal, frame)`), plus `s`, the most its axis point moves; the kernel reads each unit's rate as
`w * reach + s` (its box's farthest corner from that axis, as `_planar_stroke` does about the plane's axis), and a pair
is bound by its two units' rates (`_pair_scale`). `planar` stays for lines whose bodies all turn about one normal (the
layered proof); `turning` is the general case (a cam at 90deg to the crank, a slide tied to a turn). `_line` builds
`turning` whenever the line's kinds don't share a plane.

`turns_ok` accepts any list of posed motions (cam drives included, tied or not), and a motion alone sweeps its whole
tied family: `turns_ok(self, intake)` is `turns_ok(self, cycle)`. One free coordinate is one line, every pair of the
family's parts swept continuously; several are `mixed`'s lines. A `Spin`, a train and a gear pair stay alone.

### 2.4 Bodies derived at each pose

- **Held bodies everywhere** (#52.1, #63.2): every sweep (`build`'s every section list, `carried`, `mixed`'s lines)
  re-solves the held flexible bodies (`aicad.flexible.held`: belts, cables, `mech.SpringBetween` members) its moving
  holders carry, and sweeps them against all but what they sit on. A belt wrapped on a turning sprocket rides it; a
  spring between a head seat and a retainer is drawn at each pose's length and swept against its neighbours. The
  `belts` section is no longer a per-kind opt-in.
- **Parts turned at a ratio** (#58.4): a `Swing` tied to the crank. A full-turn swing (`range=(0, 360*deg)` scaled by
  the tie) needs no range of its own when tied: `mech.Swing(part, about=, range=None)` is allowed for a tied swing.
- **Animation** (#51, #52.1): each frame re-solves held bodies at the frame's pose (`kernel.member_body`, the belts'
  solver), and `--section` and `--ghost PATH,...` (drawn translucent: a housing seen through) combine with
  `--animate`. Built: every frame cut at the one plane, each view removing the half on its side (a camera path: its
  first view's); a body is cut only where it crosses the plane (one wholly on a side drawn whole from its shared
  mesh, or left out: stills too), and an animation keeps each cut by body and placement, so a body no frame moves is
  cut once and only the moving ones are cut per frame (OCCT's cut, as a still's, on the frame's placed shape). `--ghost`
  (stills too; `ghost=` in the MCP tool and the render action) draws the named parts and all below them as a second
  z-buffer layer laid over the opaque picture at `GHOST_ALPHA` 0.28, its outlines and nearest edges faint; a path
  naming no part or no body drawn is refused. Files: `<part>-animate-<view>-section-<plane>...[-ghost].<fmt>`,
  `<part>-<view>[-section-...]-ghost.png`.

### 2.5 Reading the state

- **The closest pair of a passing sweep** (#66.2): `aicad build` prints one line per passing sweep under the counts
  (`turns(cycle): closest pistons[2].piston and head.gasket, 0.83mm at cycle 180deg`), from the result's measured
  value and location; `--json` carries it as `closest`.
- **Clearances before a sweep** (#63.3): `aicad measure FILE --clearances MOTION` lists, at the build pose, every pair
  the motion's sweep would check, sorted by distance, each touching pair flagged (`touch`), read through the fast
  distance tier, so the model faults show in one minute, not one per 11-minute sweep.
- **Spaces** (#30, #82; `aicad.kits.mech.spaces`). `mech.poses_ok(self, motions, at=[{motion: value, ...}],
  names=None)` reads named poses (a tied motion's value read back through its tie to its root's free coordinate; one
  not named stands where built; a value past its range, of the wrong unit or two disagreeing values of one family
  refused) and `mech.grid_ok(self, [a, b], lines=n)` every point of a grid of the free coordinates (`Mech.grid_values`:
  both ends, n intervals, where built; over 4096 points refused), each pose a static clash check of exactly the pairs
  `mech.turns_ok(self, motions)` sweeps (its declaration is made and read: every line's pairs, its held bodies
  re-solved at each pose, its followers solved on their swings). As built: one `Poses` declaration holding a
  `RigidSweep` whose steps are the poses and no `between` (read at its steps only); its fast form reads the poses as a
  sweep's samples are read (moved boxes past the margin skipped, meshes bounding, OCCT for a touch and the closest
  candidates: `sweep_samples(prune=True)`), its heavy form every pair at every pose by OCCT (`prune=False`). It passes
  with `all N poses clear; closest A and B, d at <pose>` (`CheckResult.closest`), and fails with `k of N poses
  clear` naming each failing pose's first touching pair (five, then a count). How it differs from a mixed `turns_ok`:
  the grid reads its points only (a 2-joint arm at 4 lines is 25 static reads), `turns_ok` proves each line
  continuously on lines of the others (a sweep per line). Not carried over from the sweep: a linkage's `bears` pairs
  (a stop on its rail at a range end) are read as any pair, and a family two of whose kinds move one unit is refused
  as `turns_ok` refuses it. `mech.Space(params={name: values}, where=filter)` is a discrete product (each config a dict
  in the params' order; `len()` counts it once, kept beside it so its cache key is its value) and `mech.every_ok(name,
  space, test, *, expect="one", margin=0, heavy=None, k=3, what="configuration")` runs `test(config)` (a margin, number
  or Quantity, >= 0 passes; or a bool; mixing refused) over every configuration (`spaces.scan`: one pass, the `k`
  passing of least margin and the `k` failing of greatest kept on heaps). It passes when the count matches `expect`
  (`"one"`, `"all"`, `"none"` or a count) and every margin is clear of 0 by `margin=` (a band both ways: a passing
  one at or over it, a failing one at or under its negative: the lock's "every wrong key blocked by 0.1mm"), naming the
  passing configuration of least margin and the closest failing one with their margins. Decided: `heavy=` (a function
  of a config to a part) gives the declaration a heavy form (`EveryHeavy`; without it `Every` is fast alone) that
  builds the `k` passing configurations of least margin and the `k` failing of greatest (`kernel.evaluate`) and reads
  each for overlapping parts as the `parts-overlap` lint does, less what it accepts: a passing configuration must
  build clear and a failing one must overlap (the geometry in the state the test judges: the lock's plug with its fence
  pushed home), and a disagreement fails naming the configuration. The lock's 103,462 keys scan in about 0.5s.
- **Events** (#83's second half; `aicad.kits.mech.events`). `mech.event(name, motion, part, *, along, reaches)` is a
  value: the free coordinate's value (a tied motion's root's: a cam's event in crank degrees) where `part`'s origin or
  a frame or datum port's, moved by the state (`Mech.moves`, its unit's motion as a world transform), first reaches
  `reaches` (a length) along `along` (`"+x"` or a vector, in the checking assembly's axes), from the range's low end
  up: 360 samples, the first interval whose end has reached it bisected to 1e-6 of the range, its middle read and
  reported to the digits that width leaves sure; reached already at the low end, it is read there and said so; a
  crossing in and back out between two samples is not seen. `mech.before_ok(a, b, margin=0)` (fast alone) holds `a`
  at least `margin` (the coordinate's unit) before `b`, both on one free coordinate (else refused), reporting both
  values and the gap, failing naming them, `b` first, or an event that never happens over the range. The bore cam
  that would move the lock's pushers stays out (issue #95).
- **Nested links placed by the state** (#88): a `Linkage` or `CamDrive` whose link or follower lives in a sub-assembly
  hands it its pose. As built: the motion cannot place it (it is made in the parent's build(), after the sub-assembly
  is recorded, whose tree is then frozen and whose geometry its params key in the build cache), and a
  `cycle.pose_of()` cannot be read before the motion exists; so the closed forms are the kit's, one copy each, read
  by the sub-assembly from the parent's param: `mech.slider_crank(at, crank=, rod=, along=, throw=, offset=)` (the
  rod's and slider's `(u, v, turn)` in the linkage's plane, as `Linkage.pose` gives them) and `Lobe.reach(θ, lash=,
  turned=)` (a follower's stand from the shaft's axis), which `CamDrive` itself stands its followers at
  (`_reach`, `lobe_angle` through `Lobe.nose_angle`). The engine's `PistonAndRod` reads `mech.slider_crank` and its
  head's trains `IntakeCamshaft.spec.lobes[j].reach(CAM_RATIO * crank + timing, ...)` (`CAM_RATIO` the ties' too):
  their copies deleted, every placement bit-identical. `linkage-pose` stays the guard against the Newton solve.

### 2.6 Smaller items in the state's reach

- **Slides drive linkages** (#34.2): a `Linkage(drive=)` naming a `LinkSlide` takes a length coordinate (mm): the
  solve's drive row is the slide's travel along its line less its travel at 0 (where a pin's is its turn, scaled by
  the linkage's size), followed from 0 in steps of `2deg x size` of travel. `Linkage.unit`/`dim` and `tie_unit` are
  the drive's ("mm"/"length"); `range=`, `at=`, `to()`, `solve()`, `folds_ok(at=)` and a `Catch`'s `at=` and
  `engage=` (default 1mm there, 3deg on a pin) take lengths, an angle refused naming the slide; labels, spans
  (`Quantity` length), the `Coordinate` and the animation's span are in mm; `rates` are per mm (the kind divides
  the per-fraction rates by the span, unit-free), so the planar bound holds. It ties either way (a lead screw's
  `Swing` driving it at `lead/360` mm per deg; a swing tied to it in deg per mm), the tie's refusals in its unit.
  `stands` keeps refusing a linkage with slides, so a slide-driven one too (#34.1); slide transmission (#34.3) stays
  open. Tests: `tests/mech/test_w2s_slide_drive.py` (a cylinder-worked rocker: closed form, refusals, a toggle,
  catches, `turns_ok` passing and a seeded clash at 25.77mm, animate, the lead-screw tie and the reverse) and the
  fuzz `test_w2s_fuzz_slide_drive.py` (random rockers: the ram on its line, link lengths kept, path-independent).
- **A pivoting tensioner** (#58.2): a belt's `tensioner=` takes a `Swing` (an eccentric's roller turned about its
  hub's bolt) as well as a `Slide`; one of range=None is refused. Its take-up is what belt_ok's rules read for a
  slide, the change in the belt's re-solved path, not the chord the roller moves through: `tensioner_moves` turns its
  parts by `Swing.rotate`, and `_range_lengths` gives the least and greatest path over the range, a swing's solved at
  12 steps (an eccentric past its line of action gives back what it took up: over -90 to 90deg its two ends stand
  alike), a slide's at its two ends as before. The engine's `tensioner_turn` is a Swing of the roller (the hub
  carried) about the hub's bolt, 45deg either way (`TURN`, the 8mm eccentric's 11.3mm chord); the loop still snaps
  to its 1096mm stock length (the path 1095 to 1097mm over the turn), the frame rule's take-up 1.88mm (1.95mm on the
  slide) against 0.004mm of rigid give and the 1.43mm stretch; the `belt-tensioner` (free spring) and
  `fixity-decides` allows stand, the latter's pinned bound reading the tensioner's own pivot as a mechanism (#96).
  Tests: `tests/mech/test_w2s_swing_tensioner.py`.

## 3. Proofs

- **The engine:** both cam drives tied to the cycle; the cam pulleys and their bolts carried by their camshafts; the
  gerotor's outer rotor and the water pump's pulley tied Swings at 8/9 and 21/24; the belt off the main pin's `bolt=`,
  riding its sprockets; the valve springs `SpringBetween` members compressed at each pose (their part-wide allow
  gone); `turns(cycle)` one sweep of all of it; `aicad render --animate cycle --section` showing the bottom end.
  `PistonAndRod` and the head read their poses from the kit's closed forms, `mech.slider_crank` and `Lobe.reach`
  (#88).
- **The lock:** `KEYS`, a `mech.Space` of every cut under MACS, and `every_ok` over it: only the true key opens (one
  expected, margin 0.1mm both ways: the nearest wrong key named at -0.15mm; heavy builds the true key and the three
  nearest wrong ones as `ForcedPlug`, the fence pushed home, and finds the true key clear and each wrong one
  overlapping, 15s), the beams on their pads and the centre pins in their slots at every key (all expected); the hand
  enumeration (`keys()`, the scans in `code_checks`) deleted. The plug's turn is a `mech.Swing` (`plug_turn`), and
  each pusher's leading corner (a datum on the plug, exported by `PlugAssembly`) is turned through it: `mech.event`
  finds the clamp home at 11.411deg and the fence moving at 15.411deg, and `before_ok` holds the order (4deg). The
  pushers themselves are still placed by hand at two states from `events()` (the bore cam, #95), which the test holds
  to the events read from the turn.
- **The arm** (tests' rig, `tests/mech/test_w2s_spaces.py`): a shoulder carrying a forearm that folds back; a post
  only the shoulder up with the forearm folded reaches. Each joint's `turns_ok` alone passes; `grid_ok` (and the named
  pose) finds the clash, at fast and heavy.

## 4. Tests

Unit tests per piece (`tests/mech/test_w2s_*.py`: `w2s`, as `test_w2_*` is the older cable-clips milestone's), the
engine's and lock's example tests updated, and Hypothesis fuzz tests of the invariants: a tied pose equals the
driver's pose mapped by the tie; a tied sweep's steps equal `Mech.moves` at the mapped values; `every_ok`'s count
equals a brute count; an event found by bisection lies within the coordinate tolerance of the analytic crossing.

## 5. Not in W2

Statics of a linkage slide (#34.1) and slide transmission angle (#34.3); a radial cam cut in a bore driving a
flat follower through its corner (#83's first half: events land, the bore cam is a new issue); #89 (relations an
ancestor records, unseen by a sub-assembly), read by W2's motion readers only where they already look up; W7's
contacts under load and play.

## Outcome

Branch `claude/project-thread-37z12x`. The core (T1-T6 and two fix batches) merged to master as eaf7e0eb on
2026-12-18; T7-T11 and fix batch 3 follow on the branch. OCCT 860-869 unused.

**What landed, by section.**
- §2.1, ties: `mech.tie(driven, to=, ratio=, phase=)` gives a `MotionTie`, recorded as `driver.ties` and
  `driven.tie` (`Tie` was taken by `structure.frame`), with the `bad-tie` refusals. `CamDrive` lost `by=`, `ratio=` and
  `timing=`; `TimedKind`, `Linkage.timed`, `CamDrive.timed_kind` and `cam_turn` are deleted. The engine's 514
  placements and every train's travel were identical before and after.
- §2.2, the state: `Mech` closes over ties; `Mech.coordinates` holds the free ones; `values(q)`, `free_of`, `family`;
  the old `values(i, lines)` is `grid_values`.
- §2.3, the tied sweep: `turns_ok` takes any list of posed motions, cam drives included, and a motion alone sweeps
  its tied family; `RigidSweep.turning` is the per-body bound, `planar` kept where the family shares a plane (the
  engine's cycle keeps its layered proof). `render --animate` spans a tied kind through its root (#52.3).
- §2.4, bodies derived at each pose: every sweep and every animation frame re-solves the held belts, cables and
  `SpringBetween` members its holders carry (#52.1, #63.2); a band whose wraps only spin is solved once. A compression
  member is drawn as the tube its coils fill (#90) and `mass()` weighs a member by its wire (#91). `render --animate`
  takes `--section` and `--ghost` (#51).
- §2.5, reading the state: a passing sweep's closest pair in `aicad build` and `--json` (#66.2);
  `aicad measure FILE --clearances MOTION [--all]` (#63.3); `mech.poses_ok`, `grid_ok`, `Space` and `every_ok` (#30,
  #82); `mech.event` and `before_ok` (#83's second half); `mech.slider_crank` and `Lobe.reach` for nested links (#88).
- §2.6: `Linkage(drive=<LinkSlide>)` in mm (#34.2); `Belt(tensioner=<Swing>)` (#58.2).
- §3, the proofs: the engine, the lock and the arm rig as written there.

**Deviations from the spec.**
- `every_ok`'s band is two arguments, not one: `margin=` binds the failing configurations (each fails by at least it)
  and `clear=` the passing ones (default 0). The lock passes with `margin=BLOCKED` and `clear=STACK`, and both its
  tolerance budgets read the scan's margins (the true key's 0.1mm, the nearest wrong key's 0.15mm), not constants.
- `every_ok` is stored: `check_cache.keyed_user_code` excuses user code from files under the project root and lists
  every loaded project source in the check's reads, so the lock's three scans replay until a source changes.
- `poses_ok` and `grid_ok` read what `turns_ok` reads: a linkage's bearing pairs forgiven at its range ends, `allow=`,
  and one `RigidSweep` per set of line terms. A lighter check no longer invents a clash on a `rides=` stop.
- `mech.event(reaches=)` also takes a frame or datum port: where the point reaches the port's plane along its normal.
  The lock's housing carries its reliefs' ramp foot and top as ports, and its events read them. `before_ok` reads its
  events by identity and fails as too close to tell when the gap is within both events' errors.
- `Linkage.rates` reads the links' exact rates near a dead centre (`dq/dθ = -J⁻¹ dr/dθ`), and a range within
  conditioning 1e-3 of a toggle is refused: 64 chords read the rocker's rate 6.3x short at 99.99mm of a 100mm toggle.
- A swing tensioner's least and greatest path are refined by a golden-section search between its 13 samples (an
  eccentric's turning point between two read 0.5% short).
- `unused-port` counts the ports that motions, members and events read (`ports_read()`): 34 infos gone on the engine,
  3 on the lock.
- The engine's gerotor, first drawn turning, overlapped (0.66mm³ at crank 20deg, 5.6mm³ at 45deg): its inner rotor's
  fill and its profile's clearance were redrawn, 0.053 to 0.058mm clear over a mesh period.

**Numbers.** Measured on the 4-CPU, 15GB cloud box, shared with other work.
- The engine: `turns(cycle)` is one sweep of the whole family (crank, pistons and rods, both camshafts with their
  pulleys, the outer rotor at 8/9, the pump at 21/24, the belt and 16 springs re-solved at every step), clear at 25
  steps over 720deg, closest piston 3 to the head gasket at 0.83mm at 180deg: 2,410s (about 40 minutes; 32 minutes at
  T4, 916s for the crank and cams alone before W2). The engine's 18 tests take 53 minutes alone; its open-core golden
  1h10m.
- The lock: each every-key scan of 103,462 keys about 0.5s; the heavy form (the true key and the three nearest wrong
  keys built with the fence pushed home) 15s. The events: clamp home at 11.411deg, fence moving at 15.411deg.
- `aicad measure parts/engine.py --clearances cycle` lists 64,290 pairs at the build pose (nearest: pistons 1 and
  4 to the head gasket, 0.826mm) in 9m55s cold and 6m13s warm, the build included: one listing of every pair against
  the whole family's 40-minute sweep, and against one 11-minute sweep per fault before W2. The spec's "one minute"
  was not reached (#99); #63.3's hand batch of `aicad measure` distances (1.5 minutes) read the moving bodies against
  the statics only.
- 227 files changed over the milestone; 22 test files named `w2s`, 10 of them Hypothesis fuzz tests.

**Carry-overs.**
- Rests per pose (W1's carry-over, part of #81): `rests()` solves its pose at the build pose only, not along a motion.
- Statics of a slide in a linkage (#34.1) and slide transmission (#34.3).
- Relations an ancestor records are unseen by a sub-assembly (#89).
- A nested link of a general linkage has no closed form to be placed from (#92): only slider-cranks and followers.
- A warm render of the engine spends two minutes linting the cached build again (#93).
- The router's reduced-model solve test reads 35s of CPU against 30 on the cloud box (#94).
- A cam cut in a bore or a face driving a flat follower through its corner (#95): the lock's pushers are placed by
  hand, held to its events by a test.
- `belt_ok`'s frame rule reads a pivoting tensioner's own pivot as a mechanism in the pinned bound (#96); the engine's
  `fixity-decides` allow stands on it.
- Found in close-out and fixed before the merge (a52d7774, #97): the animation's shared mesh cache keyed a re-solved
  cable by its index in each frame's shape map, so frames drew another pose's cable; a sheath over re-solved cables and
  a drag chain are now laid again per frame too.
- `aicad measure --clearances` on the engine: 6m13s warm against the spec's one minute (#99).
- `cables_ok(by=)` refuses a tied motion: the cables kernel keeps a grid per listed motion.
- The check pool's tests (`tests/test_check_pool.py`, `tests/analysis/test_p4_store.py`) were seen failing once
  under load (#98).
- On the cloud box a background command is stopped after two hours, and the slow tests need fewer than three xdist
  workers to stay under 15GB; the engine's sweeps and goldens are run there one at a time.
