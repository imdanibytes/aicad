# aicad: the mechanism engine (blocks on one engine, checks as queries)

**Date:** 2026-11-14. **Status:** spec, approved direction (Daniel chose "one shared engine", 2026-11-14 11:40).
**Evidence:** `docs/superpowers/practice/depth-findings/FINDINGS.md` (three probes on 4648f18) and
`router-survey.md`. OCCT block 650-659.

## 1. Why

aicad's geometry composes; its system layer does not. Above geometry there are 42 `_ok` checks, and the motion ones
each carry their own model of the object. `turns_ok` alone has eight sweep builders, one per motion kind
(`kits/mech/checks.py`: `_slide_turns`, `_grid_turns` (Slides only), `_swing_turns` (one Swing and its Followers),
`_linkage_turns`, `_train_turns`, `_lift_turns`, `_pair_turns`, `_planetary_turns`), each choosing its own moving
and still sets, its own pairs, its own continuity bound (`stroke=`, `swing=`, `planar=`) for the same kernel
`RigidSweep`. `cables_ok` samples Slides and Swings only; `stands_ok` takes one Linkage and no springs; `drives_ok`
takes a stepper on a Slide; stiffness is a tool tip. Across 19 files, 45 `isinstance` tests on the motion kinds wire
each consumer to each kind it handles. The probes' gaps are the unwired pairs: a full-turn rotor (25+ minutes), a
two-arm linkage, springs in a sweep, cables over a linkage, balance, rotary drive sizing.

## 2. The target

```
kits (CNC, fluid, wood, sheet, electronics): add blocks and rules, never engines
checks: small queries on the solved state
engine: the mechanism (joint graph, poses) · one pose sampler · one virtual-work statics
blocks: parts and ports · motions (joints with freedom) · members (springs, chains, cables, belts, motors)
```

### 2.1 The mechanism

`aicad.mechanism.Mechanism` is built from an assembly and the motions it names (the existing declarations: `Slide`,
`Swing`, `Follower`, `Linkage`, `Train`, a sub-assembly's exported travel, and the new `Spin`). It holds:

- **Bodies**: groups of leaf units that move together (a motion's `moving`, with what rides and is carried), and the
  still body (everything else).
- **Coordinates**: one per independent degree of freedom, each with a range and a unit (a Slide's mm, a Swing's
  deg, a Linkage's drive deg, a Spin's deg with period 360/n for an n-fold rotor). Dependent motions (a Follower
  solved against its swing, a Train's driven members, a Linkage's links) are functions of the coordinates.
- **Nesting**: a motion whose parts lie inside a body another motion moves rides it (`combine`'s levels, as today):
  a slide in a swinging arm, a linkage grounded on another linkage's link (the lamp), a carriage on a gantry.
- **`moves(q)`**: the `Moved` for a coordinate vector `q`: every body at its pose (today's per-kind `at()`s, behind
  one call).
- **`rate(body)`**: each body's fastest turn and fastest point speed per unit of each coordinate (today's
  `Linkage.rates`, a Swing's reach from its axis, a Slide's 1): the kernel's bisection bound, from one place.
- **`touching`**: pairs that touch by design (a pin's bolt and its link, a follower and what it rides, a catch, a
  `rides`), so no check re-derives them.

The protocol each motion kind implements (`MotionKind`): `bodies()`, `coordinates()`, `moves(values)`,
`rates()`, `touching()`. The kinds keep their user spellings and constructors; what changes is that every consumer
talks to the Mechanism, never to the kinds.

### 2.2 One sampler

`mechanism.poses(over=None, steps=None)`: the coordinate grid (each coordinate's samples; ends always; several
coordinates as today's `_Grid`, for any mix of kinds), each a `Pose(q, label, moved)`. `turns_ok`, `cables_ok`'s
`by=`, `reach(at=)`, `render --animate`, `aicad sim` and statics all walk these.

`turns_ok(self, motions...)` becomes one builder: bodies x (bodies + still), minus `touching`, plus `also`,
bisected by `rate`. Any mix of Slides, Swings, Linkages, Trains and Spins in one call.

### 2.3 Rotors

`mech.Spin(part, about, *, symmetry=None, carried=())`: a part that turns without end (an impeller, a fan, a pulley,
a disc). `turns_ok` checks it against the still body by its **revolved envelope**: the solid of revolution its
bodies sweep about the axis (from the part's radial extent along the axis, a `BRepPrimAPI_MakeRevol` of its
silhouette in a plane through the axis). Clear of that envelope is clear at every angle: one distance, seconds.
Only where the envelope touches (a housing that is not a body of revolution, a tongue) does it fall back to sampling
one period (360/n for an n-fold symmetric rotor), and the reply says which. A motor's shaft becomes a separate
body of the bought motor (its `rotor` port), so a hub turns with it, not through it.

### 2.4 Members

A member is a block between two ports of different bodies that has shape and force but no body of its own to place:
`member.solve(a_frame, b_frame) -> MemberState(shape, force_on_a, force_on_b, limits)`. The sweep re-solves members
at each pose; statics reads their forces; their checks read their limits.

- `mech.ExtensionSpring(spec, a, b)` and the existing `CompressionSpring`, with an EN 13906-1/-2 `spec` (wire, coil
  diameter, coils, free length, initial tension, hook type), stress at every pose against its limits, never slack.
- Drag chains (`kernel/chains.py`) become a member: the kernel sweep's special case goes.
- Cables (`cables_ok`) and belts read the same protocol for their ends' poses.

### 2.5 Statics by virtual work

For every pose: the generalised force on each coordinate from gravity on each body's mass (mass and centre from the
`MassReader`, bought parts with their catalogue mass), member forces, and stated loads (`Push`, `Force`, `Torque`),
by central differences of the work over each coordinate. This one number per coordinate per pose is:

- `balance_ok(mechanism, within=5%)`: the residual over the range against the gravity moment (the lamp);
- the load a drive must hold or move: `drives_ok` takes any coordinate (rotary or linear) and any motor with a torque
  curve (stepper, BLDC, brushed DC, servo), and accel from the bodies' inertia;
- a holding torque (`mech.catches_ok`, a friction joint).

`stands_ok` keeps its frame solve for reactions and member stresses, and takes members' forces as loads.

### 2.6 Generic stiffness

`structure.stiffness_ok(point, ground, load, within=)`: the deflection at any point of a solved structure under any
load. `tip_ok` becomes a CNC-kit wrapper on it (spindle, collet, cutter terms, router targets).

### 2.7 CNC out of the core

grbl and FluidNC (`electrics/controller_*`, `kernel/fab_controller.py`), spindles, cutters and collets
(`parts/tools.py`, `tool_data.py`, `cutting.py`), `trips_ok`'s homing defaults, grbl's pull-up on every input,
"motor means stepper" in traits, move to `aicad.kits.cnc`, with today's names kept as aliases (as phase 4 of the
audit did). The `building-mechanisms` skill is rewritten for mechanisms in general; its plotter checklist moves to a
`building-a-cnc-machine` skill. Help topics stop teaching generic checks through the router.

## 3. What must not change

- **Results.** Every example's check results, values and messages stay identical through E1-E3 (the router's 1001,
  the plotter, chair, gripper, drill, reducer...). A step that changes a number says why and is its own commit.
- **User code.** Every existing spelling keeps working; new spellings are additions.
- **Build time.** The router's cold build may not grow; rotors and the shared sampler should cut time, not add it.

## 4. Steps

| Step | What | Done when |
|---|---|---|
| E1 | `Mechanism`, `MotionKind` for Slide, Swing, Follower, Linkage, Train; `poses()`; `turns_ok` built from it (one builder) | every turns result identical on every example; the per-kind builders deleted |
| E2 | `cables_ok(by=)`, `reach(at=)`, render `--animate`, `sim` on `poses()`; mixed and nested motions | the lamp's cable check runs over its linkage; the 45 isinstance tests shrink |
| E3 | `mech.Spin` and the revolved envelope; motors with a rotor body | the blower's full-turn spin in under 30s |
| E4 | Members: protocol, ExtensionSpring, chains moved onto it | the lamp's springs in its sweep; chain results identical |
| E5 | Virtual-work statics; `balance_ok`; `drives_ok` for any coordinate and motor; bought parts' mass | the lamp balanced in aicad; a BLDC sized for the blower |
| E6 | `stiffness_ok`; `tip_ok` on top | router tip results identical |
| E7 | `aicad.kits.cnc`; skills and help | the core has no grbl, spindle or "router's" help |
| E8 | After-probe: the three objects again, fresh agents | measured against the baseline |

Each step: tests first (red), then the change, an independent review, the affected tests green, merged to master.
Fuzz tests for the invariants: a pose's `moves` at the built coordinates is the identity; poses from the sampler
lie within every range; the revolved envelope contains the rotor at random angles; virtual-work residual of a
statically balanced test mechanism is zero.
