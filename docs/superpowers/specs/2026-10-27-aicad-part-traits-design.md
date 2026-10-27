# Part traits: design

**Date:** 2026-10-27. **From:** the design review (finding 2) and the check registry spec, which it follows.

## Problem

The kernel recognises 17 catalogue classes by `isinstance`, 65 times across 19 modules: `kernel.tip._kind` decides
a part's place in the stiffness loop by asking whether it is an `Extrusion`, `Rail`, `Carriage`, `Spindle` ...;
`kernel.connections` finds a sliding joint where a `LinearBearing` touches a `Rod` and a slot clamp where a `TNut` sits
in an `Extrusion`; `kernel.sizing` reads friction off `Rod`, `Rail`, `LinearBearing` and `Carriage`; `feet_ok`,
`holds`, `reach` and the cable checks look for `Foot`, `DragChain` and `Nema`; even `kernel.evaluate`'s joint hint asks
for `TNut`, `Extrusion` and `Bracket`. Each of those modules imports `aicad.parts` to ask.

So the treatment a part gets is decided by which catalogue class it is, the list of special cases is nowhere in
one place, and a part made any other way (a machined carriage block, a vendor's rail the catalogue lacks, a
3D-printed foot) gets none of it, silently.

Kit types (`mech.Belt`, `Slide`, `BallScrewPair`, `LeadScrewPair`, `Swing`) are left as they are: they are the
arguments of the kit's own checks (`drives(via=...)`), part of those checks' API.

## Design

A part says what it is for the kernel with **traits**: `Part.traits: frozenset = frozenset()`, a
class attribute, inherited. `aicad.traits` (pure) is the vocabulary: each trait's name, what the kernel does with a
part that has it, and what the part must provide (the attributes the kernel reads), and `has(part, *names)` (an unknown name raises: a kernel bug). The
kernel asks `has(part, "carriage")`, never `isinstance(part, Carriage)`. The catalogue classes declare theirs;
`aicad help traits` lists the vocabulary, so a user's own class can take a trait by declaring it and providing what
it lists.

| Trait | The kernel | The part provides | Catalogue |
|---|---|---|---|
| `rod` | a round guide: a bushing on it is a sliding joint; its friction in `drives`; a member in `tip_ok` | `spec.d` | `Rod` |
| `bushing` | slides on a `rod` (a sliding joint in `holds` and `tip_ok`); friction | `spec.length`, `spec.bore` | `LinearBearing` |
| `rail` | a profile rail: a carriage on it is a guide spring; cut to length | `spec` (a rail spec) | `Rail` |
| `carriage` | rides a `rail`: a guide spring with its preload's band; friction | `spec`, `preload` | `Carriage` |
| `section` | a member read by its catalogue section, never sliced | `spec` with a section | `Extrusion`, `Rod` |
| `ball-screw` | a ball screw: with its ball nut a guide pair in part states; cut to length | `spec` | `BallScrew` |
| `ball-nut` | a ball screw's nut: with its screw a guide pair in part states | `spec` | `BallNut` |
| `screw-support` | a fixed end support holds the screw's thrust (`holds`, `tip_ok`) | `spec.style` | `EndSupport` |
| `flange-nut` | a load on its flange that hangs is a load-path note (lint) | a flange port | `FlangeNut` |
| `slotted` | a slot a `slot-nut` clamps in; cut to length | `spec.slot`, `spec.w`, `spec.h`, `length` | `Extrusion` |
| `slot-nut` | clamps in a `slotted` part's slot: a joint, not a contact | | `TNut` |
| `bracket` | joining hardware, never a load-path member | | `Bracket` |
| `motor` | a stepper: its holding torque, its temperature beside it | `spec.torque`, `holding` | `Nema` |
| `drive` | a drive train's part: on the stiffness loop as a drive | | `BallScrew`, `BallNut`, `EndSupport`, `Coupler`, `Nema` |
| `cutter` | the tool at a tip: the stiffness loop's tool; the controller's tool | `spec` | `EndMill` |
| `tool-holder` | a bought block holding the cutter (rigid) | | `Spindle` |
| `foot` | what the machine stands on: `feet_ok`, `holds`' supports, `reach`'s desk | `spec` (its rating) | `Foot` |
| `cable-carrier` | carries cables (a chain): never a structural member; sheath and span rules | its chain spec | `DragChain` |

Where a check reads one class's own helper (`fab_cuts` cutting a `Rail`, a `BallScrew`, an `Extrusion`), the trait
selects the reading and the reading stays the class's: no behaviour moves.

## Invariants (tested)

- No `isinstance` test of a catalogue part class is left in `aicad.kernel` (a meta test, as the pure-layer one).
- Every trait a catalogue class declares is in the vocabulary; every trait in the vocabulary is read by the kernel.
- A user's class that declares a trait and provides its attributes gets the trait's treatment (fuzzed over trait
  subsets on hand-made parts: tip_ok's loop kind, part states' guide pairs, connections' sliding joints).
- Results unchanged: the router's, the plotter's and htmcnc's figures, through the affected tests.

## Plan

1. `aicad.traits`, `Part.traits`, the catalogue classes' traits, `aicad help traits`.
2. The kernel's 65 sites through `has()`, module by module (tip, connections, structure, sizing, springs, loads,
   fab_cuts, lint, evaluate, the rest).
3. The meta test, the vocabulary tests, the hand-made-part tests; the affected suite; review; master.

## Outcome

Done 2026-10-27 on branch `claude/project-thread-l7j84d`, merged to master (no PR).

- `aicad.traits` holds 18 traits (the table above). `Part.traits` is a class attribute, listed in `PART_ATTRIBUTES`.
  The 17 catalogue classes declare theirs, and `aicad help traits` prints the vocabulary.
- The kernel's isinstance tests of catalogue classes now go through `has()` in 19 modules, and those modules no
  longer import `aicad.parts` classes to ask. Special cases that were implicit are now explicit:
  - `tip._kind` skips belts, wiring, clips, cable carriers and feet;
  - `controller._owner_of` takes a class or a trait name.
- Kit types (`Belt`, `Slide`, `BallScrewPair`, `LeadScrewPair`, `Swing`) stay as isinstance on purpose.
- Tests are in `tests/test_traits.py`:
  - a meta test that the kernel has no isinstance of a trait-declaring class;
  - vocabulary and catalogue coverage both ways;
  - `has()`, inheritance and the help topic;
  - Hypothesis fuzz tests of tip, states and connections against reference tables.
- What it buys: subclassing a catalogue class already worked, so the gain is a part made another way, such as a
  machined carriage block or a printed foot. Such a part now takes the treatment by declaring a trait. The kernel's
  special cases also sit in one documented place.
- Carry-overs:
  - a trait whose "provides" is not met fails as an AttributeError inside the check (guarded, so a FAIL), not as
    a named lint;
  - a `traits-provide` lint is the follow-up if users write their own.
