# aicad: step-by-step creation (the agent-usage audit)

**Date:** 2026-10-29. **Status:** draft, the direction fork put to Daniel.
**Asked for (Daniel, 2026-10-28):** "make sure things are still following a declarative or imperative style
creation system. Like: create a table, attach to base, use VESA specs variant 4, attach rail through left holes,
extrude to back face, etc."

## 1. The audit

Each step of Daniel's sentence has a spelling today:

| step | today |
|---|---|
| create a table | `self.table = Table()` in an `Assembly` |
| attach to base | `joint(self.base.top, self.table.feet)`: both ends must be *declared ports* |
| use VESA variant 4 | `spec = vesa.MIS_D(100)`; `Holes(spec.hole, at=spec.pattern())`; `self.follows(spec, ...)` |
| attach rail through left holes | `joint(self.base.left, self.rail.foot, turn=0*deg)`: two hole-pattern ports |
| extrude to back face | `Extrude(sketch, until=self.body.back)` inside one part |

So the verbs exist. A probe (a base, a rail on its left holes, a VESA 100 head on the rail) builds in 44 lines
and its diagnostics are good (the pad 5mm over VESA's limit, a 62x-deep drilled hole, the ambiguous turn named).
But the examples, which are what an agent reads and copies, mostly do not use these verbs. Counted over
`examples/` on master 7746136:

| example | lines | `.at(` | `joint(` | `setattr(` | `Datum.frame(` | ports |
|---|---|---|---|---|---|---|
| router | 2682 | 81 | 18 | 20 | 58 | 35 |
| plotter | 1063 | 47 | 4 | 1 | 10 | 16 |
| htmcnc | 909 | 26 | 16 | 32 | 25 | 8 |
| shed | 621 | 2 | 0 | 44 | 0 | 11 |
| chair | 602 | 10 | 0 | 22 | 0 | 1 |
| table | 218 | 11 | 0 | 10 | 3 | 0 |
| vise, gripper, mouse, bike, reducer | 1650 | 69 | 2 | 9 | 14 | 2 |

Where the style drifted, by cause:

1. **Placement by computed coordinates.** The table's assembly places its legs, aprons, top, breadboards and
   pegs with `.at(x, y, z, turn=)` from hand-worked sums (`ay = ly - self.reveal - APRON_T / 2`); none is
   attached to anything. The router places its drivers, supplies, tray, straps and switches at module
   constants (`.at(*TRAY_AT, 0*mm, turn=90*deg)`) and repeats the same numbers in the base's taps. Cause: an
   assembly can only attach to a child's **declared port**, so attaching costs a port on both parts first, and
   the joint's offset is in the anchor face's (u, v), which the author has to work out (the wall bracket's
   comment `side[back]: n -x, u -y, v +z` is that working). Coordinates are cheaper to write, so they won.
   `Clip(on=self.base, face="+z", at=xyz(...))` already shows the cheaper way: a host's face named by its
   outward normal, a point in the host's own axes.
2. **Loops with `setattr`/`getattr`.** 151 of them: studs, nails, joists, tenons, pegs, drivers. A pattern
   (`at_each`) needs one class and one set of params, and a kit call (`framing.nail`) per pair cannot be a
   pattern, so a loop names each node by string. `self.add(name, node)` exists for this and no example uses it;
   a list (`self.studs = [...]`) is refused (`a list of parts records nothing`).
3. **Sizes that depend on another part** are worked out by hand in the parent (the apron's length from the
   legs' faces, the breadboard's groove from the top's swell). `until=` reaches a face only inside one part.
4. **History in the source.** 70 comments in the router's files cite the milestone and fix batch that wrote
   them (`# W3 fix batch 14: ...`). An agent reading the file to learn the style reads a changelog.
5. **Build order apart from the build.** `build_order(self, order=[...])` repeats the children in another
   list; `build()` records them in an order that says nothing.

## 2. The proposal

**A. Outer faces as ports (the fork, §3).** In an assembly, `self.base.face("+z")` names a direct child's
outer planar face by its outward normal, in the child's axes: of the planar faces with that normal, the one
outermost along it (the largest, on a tie; `face("+z", at=xyz(x=-120*mm))`: the outermost one under that
point). It is a face port no one had to declare, usable wherever a port is: `joint()`, `.on()`, `Clip`,
`gap`, `meeting`. A face hidden by a declared port of the same face is the same port. Holes and frames stay
declared ports: a hole pattern is an interface worth naming.

**B. `attach`, a face-to-face joint in the host's axes.**
`attach(self.rail.face("-z"), to=self.base.face("+z"), at=xyz(x=-120*mm, y=0*mm), turn=0*deg)`: the rail's
underside on the base's top, its centre at that point of the base's own axes (projected onto the face), the
frames facing as a joint's. `at=` replaces the (u, v) offset; `gap=` is the joint's n offset. It is `joint()`
with the anchor point in part axes, so it records one joint, and every check reading joints reads it.
`attach(self.rail.foot, to=self.base.left)` with two hole-pattern ports is the pattern joint.

**C. Lists and dicts of nodes.** `self.studs = [Stud().attach(...) for x in xs]` records `studs[0]` ... as
separate children, each with its own params (a pattern keeps one); `self.nails = {j: framing.nail(...) ...}`
records `nails[j]`. Paths, overrides (`studs[2].height`, allowed here, unlike a pattern's) and measures read
as for a pattern.

**D. Steps in order.** `build_order(self)` without `order=` breaks its ties by the order `build()` recorded
the children (before "the larger, then by name"), so a build written as steps is its own build order.

**E. The examples rewritten as steps.** The table, the router's top level and the shed first: every child
attached to what holds it (`attach`), loops as lists, history comments out of the code (they stay in the
specs' outcomes and in git). Measurements must not move: each rewritten example is compared, part by part,
placed volume, centre and bounding box, with master's; any difference is a bug in the rewrite, not a tolerance.

**F. The skill.** `designing-an-object` step 3 says to attach each piece to what holds it, and the README
leads with Daniel's sentence written in aicad.

Left for later: a part sized from a sibling (cause 3: `until=` across parts needs a part's params read from
geometry, which the cache key forbids today); matched holes (drilling the base's taps from the driver's holes,
in the assembly).

## 3. The fork

Encapsulation (§3.2 of the main spec) says a parent sees only a child's declared ports. A only relaxes it for
a child's outer planar faces, which carry no internal topology (they are what the child's box shows), but it
is a change to a rule the main spec calls non-negotiable, so it is Daniel's call:

- **Outer faces as ports (recommended):** A to F as above.
- **Keep ports strict:** B to F, every `attach` end a declared port; the examples declare the ports they need
  (about 60 new ports in the router, table and shed).
- **A sentence layer on top:** a separate imperative builder (`steps.create(...).attach(...).use(...)`) that
  writes ordinary nodes underneath; two ways to write everything.

## Outcome

Phase 1 landed: A (`facing()`, outer faces as ports, read on the body as the assembly cuts it), B (`attach()`), C (lists
of children and of kit calls, overrides per item at any level of nested lists), E for the table, the shed and the new
monitor stand (each rewrite's geometry checked part by part against master: identical), F (the skill, the README and
the assembly guide). OCCT 510-519 unused.

- D, the build order's ties taken from `build()`'s steps, is left out: it reordered the router's order and the X1
  legends' with no gain in what the order verifies. Carry-over: revisit with the router's rewrite.
- Finding: an `attach()` is a joint, and a part held by a joint alone goes on with its host. The table's pegs had to
  attach to the tongue they pin, not the breadboard, or the breadboard could never slide on past them.
- Carry-overs: matched holes (a drill through a mating part's hole-pattern port, so the router's Base stops repeating
  every bought part's placement), then the router's top level as steps; sizing a part from a sibling; `facing()` on
  an exported list item of a sub-assembly; `placed_by` records an `attach()` as a joint.
