# Mould tooling (plan rev 2, item 8)

**Goal.** Model the tooling a moulded part needs, not only read the part for one: a parting surface (flat or stepped),
the mould's pieces (the two halves, a tire's segments and side plates, slides, lifters, core pins), the lints that
only those make possible (sink behind bosses and ribs, core pins, ribs), and the mould itself in the fab pack.

**Sources of the gap.** The vise's finding 4 (cores and a parting surface), the tire's 7 (no mould output), the
mouse's 6 (no parting surface, side actions or lifters, no shrinkage, no sink check, core-pin holes left out of the
draft lint), the drill's 5 and 6 (no parting surface, no slide or lifter model, no sink-mark lint, no ribs).

**Out of scope** (said in the outcome, not silently): gates, runners, ejector pins, cooling, vents; the casting
process's own cores and cope/drag pieces (casting keeps its as-cast body and pattern; the `Mould` pieces are the
moulding process's); flow or warp simulation.

## The rules and their sources

| rule | figure | source |
|---|---|---|
| a rib thicker than this times the wall it stands on sinks the face opposite | 0.6 | Fabcon, DFM Principles (Rule 3: "Ribs thicker than 0.6 times wall produce visible sink") |
| a boss's wall over this times the nominal wall sinks | 0.6 | Fabcon (Rule 4, FAQ: "bosses with walls above 60% of nominal tend to show sink") |
| a rib taller than this times the wall is hard to fill and eject | 3 | Fabcon (Rule 3) |
| a rib thinner than this times the wall may not fill at its tip | 0.4 | Fabcon (Rule 3) |
| a blind cored hole no deeper than this times its diameter (2 under 5mm) | 3 | Envalior, Holes ("depth of a blind hole should not exceed three times the hole diameter ... less than 5 mm ... 2") |
| a through cored hole: twice the blind figure (the pin held at both ends) | 6 (4) | Envalior, Holes |
| core pins drafted | the face draft | Envalior ("Core pins should be draw polished and include draft") |
| a shut-off (a stepped parting surface's riser) drafted at least | 3deg | Protolabs, Plastic Injection Molding Design Guidelines ("MINIMUM FOR SHUT OFF 3°") |
| mould shrinkage, rubber (liquid silicone) | 2.5% | Simtec, Expansion or Shrinkage of LSR ("shrink about 2.5 – 3 %") |
| mould shrinkage, ABS | 0.4 to 0.7% | Fabcon (Rule 7) |

`[mould]` gains `shrinkage` (2.5%, rubber's, as the other defaults are), `sink` (0.6) and `shutoff` (3deg). The pin
ratios and the rib height and thinness ratios are fixed figures on their sources (`mould_rules`); a finding is
allowed on its feature with the moulder's own figure, as the others are.

## The parting surface

`Mould.two_plate(pull="+z", parting=...)`:

- `parting=None` (the default) keeps today's reading: each face's half is the one it faces (an upright face either).
- `parting=12*mm` or `Parting.plane(at=12*mm)`: the plane square to the pull at that height along it, in the part's
  own axes.
- `Parting.stepped(at=0*mm, steps=[Parting.step(points, at=8*mm), ...])`: the plane at `at`, raised or lowered to each
  step's height over the step's region: a closed polygon of (a, b) lengths in the part's two axes other than the
  pull's (x, y for a pull along z; x, z along y; y, z along x). A stepped parting needs a pull along one of the part's
  axes. The steps' regions may not overlap. A step's walls (the shut-offs) are drafted `[mould] shutoff` in the mould
  pieces the fab pack writes.

With a parting surface, a face sample is read against the half its **place** says, not its facing: a sample a nudge
off the face (in the mould's space) above the surface is the half drawn along the pull's, below it the other's, unless
the part shades it from that half (a ray along that half's way out from it meets another face of the part: the
inside of a shell open below the surface is the other half's core reaching up into it); a sample both rays meet is
neither half's (an undercut). A sample within 0.05mm of the surface reads as today, by its facing. So a wall above the
parting line that leans back from the pull reads its back draft, which the facing reading cannot see.

## Slides, lifters and core pins

On the part, inside `build()`, like `cored()`:

- `self.mould_slide(*on, toward="+x", name="slide")`: the faces a side action forms, drawn out along `toward` (in the part's
  own axes, not along the pull). Their draft and way out are read against `toward`.
- `self.mould_lifter(*on, toward="-x", angle=8*deg, name="lifter")`: the faces a lifter forms: an internal undercut the
  lifter frees by riding the ejection out of the half drawn against the pull while moving sideways along `toward`;
  its way out is that half's way out turned `angle` toward `toward` (from 2deg to 20deg).
- **Core pins.** A moulded part's `Holes` (not `machined()`) and its other bores (concave cylinders or cones a full
  turn round) are formed by core pins. A pin is drawn out of the hole's open end along its axis (either end for a
  through hole). A Holes hole's faces are read for draft against the pin (a `Holes` hole is straight: zero draft) and
  every pin for its length over its diameter: `mould-core-pin`. A pin across the pull belongs to no half: unless a
  slide is named for it (`self.mould_slide(self.entry, toward="+x")`), it is `mould-undercut`.
- `self.machined(...)` now applies to moulded parts too: faces cut after moulding (a hole drilled in the rubber) are
  not moulded faces.

## New lints (all warnings, scopable by feature)

- `mould-core-pin`: a cored hole deeper than the source's ratio (blind 3d, 2d under 5mm; through twice that), or a
  `Holes` hole's pin with less draft than `[mould] draft`. Fix: shorten it, core it from both sides, draft it (an
  `Extrude` cut with `taper=`), or `machined()` if drilled after moulding.
- `mould-sink`: a rib or boss standing on a wall thicker than `[mould] sink` times that wall, read at each inside corner
  where a face stands on a wall that runs on past it (a T junction, not an L corner): from the corner, a ray across the
  standing feature (its thickness t) and one through the wall (its thickness T). A solid boss (its pilot not reaching
  its root) reads its whole diameter.
- `mould-rib`: a `Rib` taller than 3 times the wall it stands on, or thinner than 0.4 times it.

## Ribs as a feature

`Sketch.stroke(points, width)`: the closed outline round an open polyline of `points` ((u, v) lengths, at least two),
`width` wide, square ends, mitred corners (a corner sharper than 30deg is refused). `Rib(sketch, depth | until=,
offset=, taper=)` extrudes it as `Extrude` does (its taper drafts the rib's sides), and records its thickness (the
stroke's width) for `mould-rib`. Faces as `Extrude`'s: `start`, `end`, `side`.

## The fab pack

The `mould` process gets a `fab_module`, `aicad.kernel.fab_mould`. For each made row whose part is moulded:

- `mould/<id>-<part>-<piece>.step`, each piece of its mould, in the part's own axes, round the part scaled up by
  `[mould] shrinkage` about its origin, inside a block the part's box grown by `max(10mm, 20%)` a side:
  - two-plate: the half drawn along the pull is the block above the parting surface less the part and its shadow
    along the pull (the points whose ray along it meets the part: the union of the prisms of the faces that face
    against it); the half drawn against it is the rest, less the slides and lifters. Each slide is the convex hull of
    its faces' outline seen along `toward`, extruded from their deepest point out to the block, less the part; each
    lifter likewise along its way out.
  - segmented: each tread segment is its sector of the block beyond the split radius less the part; the side plates
    are the block inside it above and below the plane through the origin square to the axis, each less the part and
    its shadow along its way out; what neither reaches is the core's (named by `cored()`, the tire's bladder).
- `mould/<id>-<part>-parting.step`: a two-plate mould's parting surface inside the block, less the part.
- `mould.md`: each moulded part's mould: its kind, pull, parting surface, shrinkage, block, each piece's way out,
  volume and file, each slide's and lifter's faces and travel, the core pins (count, diameter, depth, ratio), the
  cores; the pieces' and the part's volumes summed against the block's (a check on the split).
- A piece whose boolean fails is a gap in `GAPS.md`, and the pack goes on.

## Test object

`examples/junction_box`: an ABS junction box base (pull +z, its open rim at z = 0), wall 2.5mm drafted 1deg: four
screw bosses cored from the rim, two ribs across the lid (`Rib`), a cable entry through an end wall (a slide), a snap
catch inside a side wall (a lifter), and a notch in the rim for the lid's hinge whose parting surface steps up over it
(`Parting.stepped`). `project.toml`'s `[mould]` holds ABS's rules with `shrinkage = "0.5%"`.

## Tests

Unit tests of the pure-Python `Parting` (heights, polygons, refusals), of each lint on small fixtures with answers by
hand, of `Sketch.stroke` and `Rib`, of the fab pieces (each piece solid, the pieces and the part filling the block),
and the example's findings and pack. Hypothesis fuzz tests (`ci` and `fuzz` profiles) for the invariants: a stepped
parting surface's height is its step's inside the region and the base outside; a stroke's area is its length times its
width for a straight stroke; the pieces' volumes and the scaled part's sum to the block's. OCCT block 410-419.

## Outcome

Done on 2026-10-28, pushed straight to master. Findings: `docs/superpowers/practice/2026-10-28-mould-tooling-findings.md`.

**Landed as specified:**
- `Parting` (plane and stepped) and `Mould.two_plate(parting=)`, with each face read by its place.
- `self.mould_slide`, `self.mould_lifter`, core pins, and `machined()` on moulded parts.
- The lints `mould-core-pin`, `mould-sink` and `mould-rib`.
- `Sketch.stroke` and `Rib`.
- `[mould] shrinkage`, `sink` and `shutoff`.
- The fab pack's `mould/` and `mould.md`.
- `examples/junction_box`.
- Unit tests and fuzz tests: the parting heights and the pieces filling the block.

**Changed from the spec:**
- **Names.** The side actions are `self.mould_slide` and `self.mould_lifter`, not `slide` and `lifter`: many parts define their own `slide()` (a mech axis), and a method of that name on `Part` broke them.
- **Failures.** A mould that fails to cut, or whose pieces do not fill the block, is a gap in `GAPS.md`. Two slides under one name but drawn different ways are two pieces. The parting surface is scaled with the part.
- **The wall.** The junction box's wall is 3mm, not 2.5mm. At 2.5mm a boss that takes a 3mm screw sinks.
- **The bosses.** They are cored from both ends: two drafted pins that meet inside each boss.
- **The hinge end's rim** is stepped up 8mm rather than notched.
- **The sink lint** reads a junction only where the corner is at least the wall's thickness long and the feature stands at least half the wall's thickness. Raised lettering's strokes otherwise read as ribs.
- **Bores.** A bore that is not a `Holes` hole is read as a pin only in a two-plate mould.

**Carry-overs:**
- **Casting.** The casting process's own cores and cope/drag pieces. Casting keeps its pattern output.
- **The toolmaker's work:** gates, runners, ejector pins, cooling and vents.
- **A shut-off lint.** Today a stepped surface's risers are drafted `[mould] shutoff` in the pieces, but a part face meeting a riser at less than the shut-off angle is not linted.
- **A lifter's body.** Today a lifter piece is the hull prism of its faces along its way off the part, not a lifter's rod and head.
- **Pins on curved axes and segmented moulds.** A segmented mould's bores are not read as pins.
- **Deep round cavities.** A deep, round, drafted cavity (a pen barrel, a tube) reads as a core pin by Envalior's rule for holes. A core that size is stiffer than a pin, so the rule may be too strict there.
- **Flow, warp and sink depth.** These would need simulation.
