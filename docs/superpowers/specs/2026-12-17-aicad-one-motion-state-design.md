# One motion state: ties between coordinates, bodies derived at each pose, and what reads the state (W2)

**Date:** 2026-12-17. **Status:** in progress (W2 of the issue plan, https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ;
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
- **Spaces** (#30, #82): `mech.poses_ok(self, motions, at=[...])` sweeps named poses (dicts of motion to value) and
  `mech.grid_ok(self, [a, b], lines=n)` a grid of several free coordinates, each pose a static clash check, reporting
  how many poses pass and the least clearance with its pose. `mech.every_ok(name, space, test, *, expect=)` runs an
  analytic `test(config) -> margin` over a discrete `mech.Space(params={...}, where=filter)` (a product of params
  with a filter, such as every key code under MACS), reporting how many pass, whether that matches `expect`
  (`"one"`, `"all"`, `"none"` or a count) and the closest failing margin with its configuration; with `heavy=` a
  callable building the configuration's geometry, the heavy level rebuilds the passing ones and the `k` closest
  failing ones (default 3) and runs the parts-overlap check on each.
- **Events** (#83): `mech.event(name, motion, part, along=, reaches=)`: the coordinate value where `part`'s origin,
  moved by the motion's state, first reaches `reaches` along `along` (bisected over the free coordinate, its pose
  read from the state). `mech.before_ok(a, b, margin=)`: event `a` happens before event `b` by at least `margin`.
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

- **Slides drive linkages** (#34.2): a `Linkage(drive=)` naming a `LinkSlide` takes a length coordinate (mm); its
  label, range and rates are a length's. Statics of a slide (#34.1) and slide transmission (#34.3) stay open.
- **A pivoting tensioner** (#58.2): a belt's `tensioner=` takes a `Swing` (an eccentric's roller turned about its
  hub), its take-up the chord the swing moves the roller through.

## 3. Proofs

- **The engine:** both cam drives tied to the cycle; the cam pulleys and their bolts carried by their camshafts; the
  gerotor's outer rotor and the water pump's pulley tied Swings at 8/9 and 21/24; the belt off the main pin's `bolt=`,
  riding its sprockets; the valve springs `SpringBetween` members compressed at each pose (their part-wide allow
  gone); `turns(cycle)` one sweep of all of it; `aicad render --animate cycle --section` showing the bottom end.
  `PistonAndRod` and the head read their poses from the kit's closed forms, `mech.slider_crank` and `Lobe.reach`
  (#88).
- **The lock:** `every_ok` over the 103,462 keys, expecting one, its closest wrong key's margin printed; its clamp and
  fence events through `mech.event` and `before_ok`.
- **The arm** (tests' rig): `grid_ok` over two joints.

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
