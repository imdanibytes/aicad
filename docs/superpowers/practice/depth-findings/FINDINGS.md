# Depth probes: three hard objects on master 4648f18 (2026-11-14)

Daniel (2026-11-14) refocused aicad on depth: Claude, using aicad, should build things better, build more complex
objects, and build them faster. He also suspects too much router-specific logic went into the library. Before
changing anything, three fresh agents (Opus-class, no prior aicad context) each designed one hard object with aicad
as it stands, learning only from `aicad help`, the guides, skills and examples. Briefs: `depth-*-probe/BRIEF.md` and
`depth-common-howto.md`; reports: `depth-*-probe/REPORT.md`; metrics: `metrics.md` (`evals/probe_runs.py`); the
router survey: `router-survey.md`.

| | Blower | Caliper | Lamp |
|---|---|---|---|
| Object | 120mm printed centrifugal blower: 14 curved blades, spiral volute in two halves, BLDC | opposed 4-piston MTB caliper: two 6061 halves, drilled sealed passages, pads, post mount | spring-balanced two-arm desk lamp: parallelograms, extension springs, weighted swivel foot |
| Result | `ok, 25 checks`; spin proved over 30° only | `ok, 26 checks` | `ok, 32 + 2 checks`; fab pack blocked |
| Tool calls / wall | 97 / 1h13m | 66 / 21m | 95 / 50m |
| Time in aicad calls | 17m + 42m waiting on background builds | 6m | 22m |
| Model time | 14m | 15m | 22m |
| Full builds | 6 (3 timed out at 600-1500s) | 14 | 16 |
| API-equivalent cost | $9.41 ($2.79 of it cache rewrites after long waits) | $6.00 | $8.14 |
| Cold build alone, quiet box | 304s (turns 259s) | 17s | 64s + 165s for the sweep file |

All three finished with passing builds and objects that read correctly in renders (the blower's section is a
convincing volute and impeller; the lamp reads as a lamp at every pose). So aicad works. What the runs show is where
it stops being the tool and the agent works around it.

## 1. Motion is router-shaped, and every complex object here moved

Each object needed a kind of motion the library models only for a gantry's linear axes:

- **A rotor.** The blower's 360° spin check (`turns_ok` on a Swing) did not finish in 25 minutes; the agent proved
  30° (259s alone on a quiet box). A rotor's clearance is a body of revolution against the housing: seconds, not a
  sampled sweep. The motor's shaft is part of the motor body, so the impeller's bore sweeps through it and the whole
  motor had to ride.
- **A two-DOF linkage.** `mech.Linkage` has one degree of freedom and can't be nested; the lamp placed the upper arm
  by hand from `pose()`. `cables_ok` refuses a Linkage (`by=` "can't sample"), so the cable route was checked by the
  agent's own grid script, and pinching was not checked at all. `stands_ok` takes no springs.
- **Springs that move.** No extension springs (rate, initial tension, hooks, EN 13906-2) and no balance check: the
  lamp's spring sizing ran in a scipy optimiser outside aicad, about 8 times, with torque, stress, hook and slack
  checks written by hand. `turns_ok` can't follow a part that stretches, so the springs were left out of the sweep.
- **The router survey** (`router-survey.md`) finds the cause: motion is assumed to be a linear Slide (`drives_ok`
  takes a stepper on a Slide only; `trips_ok` and planned overlap need Slides), stiffness exists only as `tip_ok`
  ("tool tip against the work", ~3,260 lines with spindle and collet terms), drag chains are wired into the kernel's
  sweep, and grbl's pull-up current is charged to every signal input.
- **The mechanisms skill is the plotter's checklist.** Any build with a Swing lists `building-mechanisms`, whose
  items are guide rods, lead screws, belts, a pen lift, drive sizing and "each motor's and the spindle's cable". The
  blower's every build printed them (and ~50 checklist lines, ~20KB, per build).

## 2. Getting geometry right the first time

Every run placed something the wrong way round first, and found it late or by luck:

- a tab extruded away from the body (`normal="-z"`), a volute cavity cut against its datum's normal (a 718g solid
  block where a shell was meant), the eye cut the same way, a pad's friction face taken from the wrong end, a D-flat
  on the wrong side, a window cut from the wrong side, a section rendered edge-on;
- they were caught by mass, a bbox, a `gap` reading 4.3mm instead of 0.3, `parts-overlap` or a render, never by a
  message that said "this feature went the other way".
- Bought parts have no mass, so the blower's real imbalance (an insert and a set screw, ~40µm off axis, over G6.3 at
  4000rpm) was invisible to `centre_of_mass`; the agent found it by hand.
- The caliper, as an object, is two rectangular blocks: no outline shaping, no edge breaks. All three agents stopped
  at function; none finished the form.

## 3. Dense machined features are laid out by hand

The caliper's drilled passages (gallery, risers, crossover, plugs, banjo, bleed) were placed by coordinates and
moved until `cnc-thin-wall` stopped firing (three rounds). `passages_ok` said "sealed" even with pistons 0.2mm
undersize and seals 0.3mm clear, so its "sealed" proves nothing about the seals. Lints misfire on drillings that
meet by design (`hole-edge`, `cut-second-wall`, `cnc-undercut` on bore grooves), and two of them refuse `allow(on=)`.
No square-section seal, small plug, banjo bolt or bleed screw.

## 4. Speed: the checks over motion, and the extras

For a static part the loop is fast (the caliper's full build 10-17s; model time dominated). The waits were:
- motion sweeps: blower spin 259s for 30° (a full turn > 25 min); lamp sweeps 161s;
- the build-order planner: 48s for the caliper, 108s for the lamp and then it refused (each `Pivot`'s bolt, nut and
  washers treated as one rigid unit with "no straight way out"), blocking the lamp's fab pack;
- `export` re-runs every check (the blower's STEP export timed out twice at 600s); the lamp's exploded render 201s.
Long waits also cost money: the blower's 4 cache rewrites after >5 minute waits were $2.79 of its $9.41.

## 5. Small defects found

- **`buy()` rows silently dropped from the fab BOM.** `records_of` re-runs `checks()` to collect them and swallows
  any exception; the blower's `centre_of_mass()` line raises there, so both `buy` rows after it vanished
  (`kernel/measure/run.py:459`).
- `thread.clamp_force` returns a Quantity an f-string can't format (TypeError in checks).
- `aicad help mech.Linkage` points to "the module docstring", which help can't show.
- `allow("cut-second-wall", on=...)` and `allow("cnc-undercut", on=groove)` are refused.
- A render can't leave out a part (the 180mm rotor shrinks the caliper in every view).
- Exploded views: the caliper's outboard pistons explode into the inboard ones; the lamp's plates barely separate.

## 6. The lens: is aicad a composition of building blocks?

Daniel (2026-11-14): "I'm worried the system design is not really designed as composition of building blocks and
features making a full system." Judged against the three objects:

- **The geometry layer composes.** Sketches, features (20 kinds), parts, ports, joints, `attach`, patterns and
  assemblies combine freely: the blower's 14 blades are one sketch patterned, the caliper's halves are features on
  stock, the lamp is 40-odd parts joined by ports. None of the three got stuck composing geometry; their geometry
  mistakes were about direction feedback (section 2), not missing blocks.
- **The system layer does not.** Above geometry, aicad is 42 `_ok` checks, and most are a self-contained subsystem
  with its own model of the object: its own pose sampler, its own list of the motion kinds it accepts, its own
  physics. There is a motion vocabulary in `core/motions.py` (Shift, Spin, Rotate, Planar, Composed), but each
  consumer enumerates the kinds it handles: 45 `isinstance` tests on Slide/Swing/Linkage/Train/Follower/Roll across
  19 files, plus 9 tests on type names. So each new kind of block has to be wired into each check by hand, and the
  gaps the probes hit are exactly the unwired pairs: `cables_ok` x Linkage, `stands_ok` x springs, `turns_ok` x a
  stretching part, `drives_ok` x anything but a stepper on a Slide, stiffness x anything but a tool tip. A spring is
  not a block the system knows; a drag chain is, but only because the kernel sweep was taught it specially.
- **That is how the router shaped the core.** Each router need was met by building a subsystem for it (tip
  stiffness, drag chains, grbl, belts on Slides) rather than by adding a block to a shared engine. The router works
  because every pair it needs was wired; a blower or a lamp needs other pairs.

**The target: blocks on one engine, checks as queries.**

1. **Blocks.** Parts (geometry) with ports, as today, plus *elements with behaviour* that attach between ports:
   joints of any kind (revolute, prismatic, fixed, planar, spin), and members (spring, cable, chain, belt, motor,
   seal). Each member implements one small protocol: given its two ports' placements, solve my shape and the forces
   I put on them, and tell me if I'm out of range.
2. **One mechanism model.** The assembly's joints form a graph; one kinematic solver turns its free parameters into
   poses (one DOF or several, nested or not). One sampler walks poses for every check, so a new joint kind or member
   works in every sweep at once.
3. **One statics solve per pose.** Weights, member forces and contacts through the joint graph give reactions and
   joint torques: `stands_ok`, `balance_ok`, `drives_ok`, holding torque and stiffness become readings of the same
   solved state rather than separate solvers.
4. **Checks become small assertions** over that state: clearance over poses (`turns_ok`), residual torque over
   poses (`balance_ok`), reaction signs (`stands_ok`), member feasibility (`cables_ok`, spring stress). A rotor is
   a spin joint whose clearance query uses the revolved envelope.
5. **Domain kits add blocks and rules, never engines:** CNC (spindles, grbl, chains as members), fluid, wood,
   electronics.

## Ranked plan

The plan below is ordered by that lens: item 1 is building the shared engine, and most of the rest follows from it.

0. **Quick fixes** (a day): the dropped `buy()` rows (warn or collect from the real run), `clamp_force` formatting,
   Linkage help, `allow(on=)` for the two lints, `export` without re-running checks, render `--hide PART`.
1. **One mechanism engine (the composition core)**: the joint graph and pose solver, the member protocol, one
   sampler and one statics solve, then the motion checks moved onto it one at a time, the router's results held
   identical at each step. On it, the blocks the probes lacked: rotors (a revolve-envelope clearance check in seconds, motors with a separate shaft/rotor), multi-DOF and nested
   linkages that `turns`, `cables_ok` and `stands_ok` all accept, extension springs with EN 13906-2 checks and a
   `balance_ok`, springs and chains as "re-solved members" in the sweep (one generic hook; drag chains become a
   plug-in), `drives_ok` for rotary loads and DC/BLDC motors, a generic `stiffness_ok` with `tip_ok` on top, and the
   mechanisms skill rewritten for mechanisms in general (the plotter checklist moves to a CNC skill).
2. **Geometry right first time:** each feature reports where it went in world terms; a warning when an extrude or
   cut lands away from its body or removes most of it; one convention for which way a cut on a datum goes; bought
   parts with mass; a finishing pass (edge breaks by process) so objects stop being blocks.
3. **Dense features:** a drilled-passage helper (a path, its plugs, the walls between drillings checked as it is
   laid), lints that know crossing drillings and bore grooves, square-section seals, a seal-aware `passages_ok`.
4. **Faster loop:** the build-order planner (seconds, Pivot stacks that come out), skills block once per session
   rather than per build, sweep speed beyond rotors.
5. **Move the CNC-only code into a CNC kit:** grbl/FluidNC, spindles, cutters and collets, `trips_ok`'s grbl
   defaults, help topics that teach generic checks through the router.

Recommendation: do 0, then 1. It answers all three of Daniel's concerns with one piece of work: aicad becomes blocks
composed on a shared engine (composition), the Slide-only and tip-only subsystems become ordinary blocks and queries
(router-shaped core), and the probes' biggest costs go away (the blower's 25-minute spin becomes seconds; the lamp's
hand-written optimiser and checks become aicad's). It is a large change, so it lands in steps, each with the router
and the other examples' check results unchanged, and the three probes re-run at the end as the after-probe.

The alternative is targeted: add rotors, springs and nested linkages into each existing check. It is faster to a
first result but adds more pairs to wire, which is the pattern that caused the problem.
