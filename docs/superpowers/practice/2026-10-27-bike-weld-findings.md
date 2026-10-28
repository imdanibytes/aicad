# Welded bicycle frame: status and findings

The fifth object after the router, the vise, the tire and the mouse: a welded steel road bicycle (`examples/bike`), a 56cm frame and fork of 4130 chromoly tube for 700c wheels with 28mm tires. Daniel asked for more objects aicad would struggle with; the frame was picked because it is nothing but tube-to-tube joints, which aicad had no way to model: copes (fish-mouths) at angles, a tube meeting two others at once, stays slotted over plate dropouts, a steerer socketed in a crown, and tube bought by size.

It builds with every check passing and no warning (six of them, since 2026-10-28, the frame's strength: finding 4). The frame weighed 2262g as first modelled (straight-gauge tubes, no welds' metal); a straight-gauge 4130 road frame is usually 2.0 to 2.4kg. Since the follow-ups below it weighs 2306g: its main triangle butted (the seat and down tubes' butts 1.2mm, the down tube 1-3/8in, for finding 4's fatigue), its copes' beads in.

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
   - Fixed 2026-10-28 (loads from the model, task F): `weld.frame_checks(self, holds=, cases=, fatigue=, stiffness=)` reads the joints' tubes as a space frame (`aicad.structure.space_frame`: round Timoshenko beams on `aicad.structure.frame`'s solver, the welds rigid, a dropout or crown a rigid body), with `weld.Hold`, `weld.Load`, `weld.Cycles`, `weld.Stiffness` and `weld.pedalling(bb, axle)` (ISO 4210-6 4.3 from memory: 1100N on each pedal in turn, 175mm cranks at 45deg, the pedal 150mm out, the chain taking the crank's torque). Its checks: each case's tubes against yield (von Mises at each tube's ends, a branch's at its weld's toe); each `Cycles`' stress range against a fillet weld's FAT 71 (EN 1993-1-9 / IIW, slope 3, from memory) at a welded end and 4130's S-N line (Shigley) elsewhere; a point's stiffness.
   - The bike: held at the rear axle and the head tube's foot, under the pedalling test and 1200N on the seat tube's top. The first run failed: with 1-1/8 and 1-1/4 x .035in seat and down tubes the left-to-right range at the bottom bracket was 270MPa against the weld's 193MPa at 100,000 cycles. The seat tube is now 1-1/8 x .049in and the down tube 1-3/8 x .049in (oversized): 189MPa of 193 (the down tube at the shell), the tubes at most 118MPa of 440 statically, the saddle's range 51MPa of 243 (50,000 cycles), the bottom bracket's sideways stiffness 1540N/mm under a pedal (information: the welds are rigid, so a real frame is softer, and magazine figures are measured otherwise). The frame now weighs 2680g (its mass check went from 2.4kg to 2.8kg): butted tubes (finding 2) are how real frames have both.
   - The margin, 189 of 193MPa, is within the model's accuracy and means little either way: the loads are unread (ISO 4210-6 from memory), FAT 71 is a chosen class, the joints are rigid and no hot-spot factor is read. What it does say is the .035in tubes' 270MPa was well over, and the .049in ones are about at the line. Real plain-gauge .035in frames pass the physical test, so FAT 71 on nominal stresses reads conservative here.
   - Review fixes: the chain's top run is the tangent over the ring and a 17T rear cog (`cog=34.7mm`), not level at the ring's height; a stay ending beside a tube has its weld toe sqrt(R² - e²) along it (e its end's offset), not R; the fatigue note names the worst tube's own metal.
   - Still open: the stresses are nominal (no joint's hot-spot factor, no flexible joint), the heat-affected zone's softening, the weld's own throat, the fork, ISO 4210-6's horizontal test and the standard's own figures (from memory: check them). ~~The `hole-edge` lint read the bottle-boss holes through a .049in wall as breaking out (its rays meet the bore past the wall's thinnest line); they are allowed with that reason.~~ Fixed (loads from the model, D): a slice whose rays meet nothing where the line beside the hole has left the wall above it lies past the material, not a break-out; the allows are gone.
5. **No weld beads.** A weld is a length and a leg, not a body. The mass leaves out their metal (perhaps 30 to 60g on a frame), and a bead's toe can't be checked against a nearby part.
6. **Laser-cut plate reads as CNC.** The dropouts are 5mm plate, laser- or waterjet-cut in practice. aicad has no cutting process, so they are `process = "cnc"` with the inside-corner lint allowed. The fork crown's tilted sockets are allowed as an undercut (a tilted fixture). Fixed 2026-10-28 (plan rev 2 item 10): the dropouts are `process = "cut"`, profile cut from plate; the cut lints read them as a profile (`cut-stock`: 5mm 4130, laser, its cut length and pierces) and the fab pack writes `cut.md` and a 1:1 DXF each; the inside-corner allow is gone.
7. **A cope at beta 1 left slivers.** The top tube coped onto a seat tube of the same OD left three pieces (two of 0mm3) from OCCT's boolean. The envelope is now 0.01mm proud of the run, which fixes it; it could not be reproduced in pure OCP (a straight cut between two coaxial-tangent cylinders), so there is no OCCT entry.
8. **`build_order` reads a weldment as parts that come apart.** The frame's 9 tubes and 2 dropouts are listed as an order to fit, which for a weldment is the order to tack. It found one only once a part could slide along its shared bore (above). Nothing says a welded group doesn't come apart; a `weldment` that `build_order` treats as one unit would read better.
9. **The tubes' drawings say little.** The fab pack draws each tube, but its bore and its copes are assembly cuts that no drawing dimensions on its own: about 40 `undimensioned-feature` gaps. The cope templates in `welds/` are the real shop drawing for a tube, and a tube's drawing could defer to them. Fixed 2026-10-27: a tube's drawing says its stock, its cut length and how each end is cut, a coped end by its template's file and depth (`kernel.fab_welds.drawing_notes`); its copes and bore are covered by those for the lint, and its outside reads as a diameter. A slot over a dropout and a vent drilled into it are still named only.
10. **The export is slow.** The fab pack takes about 9 minutes on the cloud box, most of it the drawings and the build order over 12 tubes and 18 joints.
11. **What the frame still lacks:** the headset (cups and bearings), the bottom bracket's threads and the crank, the seat post and its clamp slot, the brake bridge and the fork's brake hole, the cable guides and bottle bosses' rivnuts (the bosses are holes), the rear derailleur hanger, and the wheels beyond envelopes.

## Follow-up: beads, butts and bending (plan rev 2 item 10)

Findings 1 (in part), 2 and 5, against spec `2026-10-28-processes-weld-design.md` §5.

- **Butted tubes (finding 2).** `weld.tube(..., butt=weld.Butt(middle, length=, taper=, ends=))`: the butts' wall is
  `wall=`, the middle thinner; one butt length or `(start, end)` (0 at an end: single-butted), `ends=` for two butts
  of different walls (triple-butted). The bore is swept through the stations by `_sections`' machinery (a section at
  each station and each oval's mark, the wall linear between: a cone along a taper), so it combines with bends and
  ovals; the outside is the stock's. Refused: a butt no thicker than the middle, butts and tapers longer than the
  tube, a butt at neither end. `tube-stock`, the BOM blank and `welds.md` name the profile ("Ø28.57 x 0.9/0.6/0.9mm
  double-butted (butts 100 and 150mm, tapers 40mm; ...)") against the ranges a 4130 butted set's tubes fall in
  (`tube_rules.BUTTED_TUBE`, typical: no one catalogue is cited). A cope's leg reads the wall where it is welded.
  The bike's top tube is 0.8/0.5/0.8mm, its seat and down tubes 0.9/0.6/0.9mm (typical oversize 4130 road sizes),
  which took the frame from 2333g (straight gauge, as it stood) to 2100g.
- **Bend die and springback (finding 1's bender).** The `tube-bend` lint reads each bend: its D of bend (R/OD)
  against a shop's standard rotary-draw die (1.5 D warns; 3/4 D is the tightest rotary draw with special tooling,
  Tingley, The Fabricator 2010), its wall factor (OD/wall there) and the tooling the two want (no mandrel, a mandrel,
  a mandrel and a wiper: a rule of thumb, WF over 8 D and 15 D, fitted to Tingley's one worked example, since his
  chart's zones are not given in numbers). Each bend's springback is the elastic recovery of the fully plastic
  section, Δκ = σy·Zp/(E·I): `welds.md`'s bends table gives the angle it opens on the model's die, and the die
  (R/(1 + Δκ·R)) and angle (θ·(1 + Δκ·R)) to set so it springs back to the model. The fork blades' 10.1deg bend at
  450mm (20 D, WF 17.9): no mandrel; bend to 11.4deg on a 400mm die. Ovalising and strain hardening on the bender
  are left out: a test bend sets the real figure.
- **Weld beads as bodies (finding 5).** Each cope makes a `weld.Bead` per run (`<joint>_bead_<run>`): the branch's
  outside grown by g = L/√2 (L the leg) from its coped end, less the branch's envelope, cut by one `BeadTrim` (the
  run's outside grown by g, less its envelope, on the branch's side of its axis, clear of the other tubes that end on
  the run or that it ends on). Its section at a square tee is a g x g square, a fillet's L²/2; the volume matches the
  closed form within 1% (unit and fuzz tests); it overstates the metal where the dihedral is far from 90deg (g²/sin ψ
  against a fillet's L²·sin ψ/2). `bought = False`: no BOM row, no build step, out of the exploded view; counted in
  the mass, drawn in renders and the assembly STEP. `parts-overlap` skips a bead against the tubes it was trimmed by
  (they lie `FIT` apart by construction) and against another bead (welds that meet are one pool). The leg defaults
  to the thinner wall where it is welded; the bike gives `leg=2mm` (a TIG bead 4 to 5mm across on thin wall,
  typical): ten beads, 15.8g of weld metal, the frame 2116g. `beads=False` opts out.
- **Cost.** The bike's cold build went from 39s to 48s on the shared cloud box (ten bead cuts, about 9s; the beads
  near the head tube in `no_interference(fork, frame)`). `apart` now measures pairs nearest box first and stops at
  the first box further than the best distance, which took its three checks from 37s to 8s with the beads in (2s
  without); the rest is the beads' own booleans.
- **Still not modelled:** a slot's and a socket's bead (the dropouts and the fork crown: a length and a leg only), a
  bead's convex face and toe, a cope onto a run's bend or oval (read on its round leg, its bead too), where the butts
  land once the copes take the ends back (the cut list says to cut from the longer butt's end), and the bend's
  ovalising and wall thinning.

### Merged with the frame's strength (finding 4, 2026-10-28)

The two branches met here: master butted the main triangle (0.9mm butts on the seat and down tubes, a 1-1/4in down
tube, 2116g with its beads, a 2.2kg check), and the loads branch had made the seat and down tubes straight-gauge
.049in, the down tube 1-3/8in, for the pedalling fatigue check (2680g, a 2.8kg check).

- `weld.frame_checks` reads a butted tube stretch by stretch: each run is split where its butts, tapers and middle
  meet (`weld.butt_stations`), each stretch a beam of its own wall, a taper at its thinner end. A welded end reads
  its butt's wall, so the weld's FAT 71 range is the butt's.
- With master's tubes the pedalling range at the bottom bracket read 259MPa against 193MPa (the down tube). A 1-3/8in
  down tube at 1.0mm butts read 230MPa; a 1-1/2in one at 0.9mm, 222MPa; 1-3/8in at 1.2mm, 203MPa (the seat tube's
  0.9mm butt then governed): the wall at the joint counts for more than the OD. The seat and down tubes are now 1.2/0.7/1.2mm, the down tube 1-3/8in: 189MPa of 193 (98%, the down
  tube at the shell), the range's top of `tube_rules.BUTTED_TUBE` (butts 0.8 to 1.2mm). A 1.2/0.6/1.2mm pair read
  187MPa at 2253g; 0.7mm middles are kept as the less aggressive taper.
- The frame is 2306g with its beads; its mass check is 2.4kg (master's 2.2kg held a frame the fatigue check fails;
  the loads branch's 2.8kg was for straight gauge).
- A `weld.tab` joint is left out of the frame (its plate is no member).

## OpenCascade

No new OCCT issue: the beta-1 slivers (finding 7) didn't reproduce in pure OCP. Block 210-219 is unused. The follow-up hit no OCCT misbehaviour either (its block, 466-467, is unused).

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 8: an assembly whose children are one welded set reads as its tack order: its steps say "tacked to", and its first step notes it is tacked in a jig, welded out, and goes on above as one unit. A welded group inside a larger assembly is not yet one unit from the start.
