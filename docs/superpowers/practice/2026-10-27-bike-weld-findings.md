# Welded bicycle frame: status and findings

The fifth object after the router, the vise, the tire and the mouse: a welded steel road bicycle (`examples/bike`), a 56cm frame and fork of 4130 chromoly tube for 700c wheels with 28mm tires. Daniel asked for more objects aicad would struggle with; the frame was picked because it is nothing but tube-to-tube joints, which aicad had no way to model: copes (fish-mouths) at angles, a tube meeting two others at once, stays slotted over plate dropouts, a steerer socketed in a crown, and tube bought by size.

It builds with all 31 checks passing and no warning. The frame weighs 2262g as modelled (straight-gauge tubes, no welds' metal); a straight-gauge 4130 road frame is usually 2.0 to 2.4kg.

## What aicad gained for it

- **The weld kit, `aicad.kits.weld`.**
  - `weld.tube(a, b, od=, wall=)` places a `Tube` part (`process = "tube"`) between two points, its own +x laid toward `up` (the world's +z by default), which is the line every cope template starts on.
  - `weld.cope(branch, onto=run | [runs], vent=False)` cuts the branch's end to the run's outside (an envelope 0.01mm proud, see finding 7). A list of runs copes one end onto several tubes, as the down tube meets the shell and the seat tube. `vent=True` drills a 2mm hole from the branch's bore into the run's.
  - `weld.slot(tube, onto=plate)` slots a tube over a plate; `weld.socket(tube, into=block)` sets a tube into a block.
  - It refuses a branch wider than its run (beta over 1), and aicad's own `Cut` already refuses a cope that leaves a stub past the run (two pieces) or touches nothing.
- **`weld.checks(self)`.** For each joint: it touches, the weld's length (read off the B-rep's cut edges), and each cope's dihedral angle round its weld line, analytic. Under 30deg it passes with a `weld-acute` warning, and under 15deg it fails (Dowswell, AISC FRR 2016-03, after AWS D1.1 9.15.4.2). A `weld vents` check finds every tube sealed at both ends with no vent, and passes with a `weld-vent` warning naming it.
- **The `tube-stock` lint.** Each tube's stock (OD x wall in inches when it is a listed 4130 size), its cut length, how each end is cut, and its mass. A size that is not listed says so.
- **`apart(a, b, at_least)`.** A check of the nearest distance between two parts (the tires to the stays and the fork crown).
- **The fab pack's `welds.md` and `welds/`.** The cut list, a 1:1 SVG template per coped end (unrolled round the tube from the 0deg line, with a 10mm square to check the print), the weld schedule (each joint's tube, kind, length, dihedral range and fillet leg) and the tube to buy by size. A tube that is not a listed size is a fab gap (the bottom bracket shell).
- **`build_order` slides a shaft out along its bore.** A steerer in a tilted head tube, or a tube in a tilted socket, had no way out among the six axes. After them, a part is now also tried along the axis of any cylinder it shares with what it meets, whatever the gap between them.
- **Cutters that stand for no part.** A `Tool` class can say `bought = False` (the weld kit's envelopes and vent drills): the fab pack's BOM, `build_order` and the exploded view leave it out. Before, each cope's envelope was a bought part with no source and a build step of its own.
- **A tube's bore and vents are not unlisted holes.** The fab pack's hole tables don't warn about a `tube` part's bore or the kit's vents: `welds.md` lists them.
- **4130 steel** in the materials (7.85 g/cm3) and the structure data (E 190GPa, yield 440MPa, normalized; MakeItFrom).
- **Tests:** unit tests for the kit and the checks, Hypothesis fuzz (the analytic cope line lies on both tubes and matches the built end; a centred joint's least dihedral is the angle between the axes), and `tests/test_bike.py`.

## Where aicad fell short (findings)

1. **No bent or ovalised tube.** There is no sweep along a path, so every tube is straight. Real steel frames bend the seat and chain stays round the tire and the chainring, and ovalise the chainstays at the shell. The bike's seat stays are 1/2in instead of 5/8in so they can sit side by side on the seat tube, and its fork blades are straight, which a road fork's raked blades aren't.
   *Since (path sweeps, 2026-10-27):* `weld.tube(..., via=[...], bend=r)` bends a tube through corner points at a centreline radius (a `Sweep` along a `Spine.lines`), and `oval=weld.Oval(minor, length, blend, end=)` squashes an end to an ellipse of the same girth, blended back to round. The bike's chainstays and seat stays are ovalised at the dropouts' end, the seat stays are 5/8in, and the fork blades bend forward 45mm at a 450mm radius. Copes, vents, templates and the `tube-stock` lint read each end on its own leg; the cut length is the developed centreline. Still missing: no bend die, minimum bend radius by tube size or springback is modelled, and nothing checks that an oval can be pressed.
2. **No butted tubes.** A tube's wall is one thickness end to end. Butted tubes (thicker at the ends, thinner in the middle) are what most quality frames use; the cut list buys plain gauge.
3. **No lugs and no brazing.** A lugged frame (tubes brazed into cast lugs) would need a lug catalogue, a brazing joint and a freeform casting per lug (see the mouse's findings 5 and 6).
4. **No frame stiffness or fatigue check.** The structure solver reads plates and beams, but nothing loads the frame as ridden (ISO 4210-6's pedalling, horizontal and vertical fatigue tests, 100,000 cycles each). The weld's strength, the heat-affected zone's softening of 4130, and the frame's alignment and distortion after welding aren't modelled either: `welds.md` says so.
5. **No weld beads.** A weld is a length and a leg, not a body. The mass leaves out their metal (perhaps 30 to 60g on a frame), and a bead's toe can't be checked against a nearby part.
6. **Laser-cut plate reads as CNC.** The dropouts are 5mm plate, laser- or waterjet-cut in practice. aicad has no cutting process, so they are `process = "cnc"` with the inside-corner lint allowed. The fork crown's tilted sockets are allowed as an undercut (a tilted fixture). Fixed 2026-10-28 (plan rev 2 item 10): the dropouts are `process = "cut"`, profile cut from plate; the cut lints read them as a profile (`cut-stock`: 5mm 4130, laser, its cut length and pierces) and the fab pack writes `cut.md` and a 1:1 DXF each; the inside-corner allow is gone.
7. **A cope at beta 1 left slivers.** The top tube coped onto a seat tube of the same OD left three pieces (two of 0mm3) from OCCT's boolean. The envelope is now 0.01mm proud of the run, which fixes it; it could not be reproduced in pure OCP (a straight cut between two coaxial-tangent cylinders), so there is no OCCT entry.
8. **`build_order` reads a weldment as parts that come apart.** The frame's 9 tubes and 2 dropouts are listed as an order to fit, which for a weldment is the order to tack. It found one only once a part could slide along its shared bore (above). Nothing says a welded group doesn't come apart; a `weldment` that `build_order` treats as one unit would read better.
9. **The tubes' drawings say little.** The fab pack draws each tube, but its bore and its copes are assembly cuts that no drawing dimensions on its own: about 40 `undimensioned-feature` gaps. The cope templates in `welds/` are the real shop drawing for a tube, and a tube's drawing could defer to them. Fixed 2026-10-27: a tube's drawing says its stock, its cut length and how each end is cut, a coped end by its template's file and depth (`kernel.fab_welds.drawing_notes`); its copes and bore are covered by those for the lint, and its outside reads as a diameter. A slot over a dropout and a vent drilled into it are still named only.
10. **The export is slow.** The fab pack takes about 9 minutes on the cloud box, most of it the drawings and the build order over 12 tubes and 18 joints.
11. **What the frame still lacks:** the headset (cups and bearings), the bottom bracket's threads and the crank, the seat post and its clamp slot, the brake bridge and the fork's brake hole, the cable guides and bottle bosses' rivnuts (the bosses are holes), the rear derailleur hanger, and the wheels beyond envelopes.

## OpenCascade

No new OCCT issue: the beta-1 slivers (finding 7) didn't reproduce in pure OCP. Block 210-219 is unused.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 8: an assembly whose children are one welded set reads as its tack order: its steps say "tacked to", and its first step notes it is tacked in a jig, welded out, and goes on above as one unit. A welded group inside a larger assembly is not yet one unit from the start.
