# Garden hose pressure regulator: status and findings

The test object after the router, the vise, the tire, the mouse, the PC case, the bike, the drill and the reducer: a brass pressure-reducing valve that screws onto a garden tap (`examples/valve`). Daniel asked for five more test objects; this one stresses sealed internal fluid passages, pipe threads, O-ring grooves, springs and pressure checks, none of which aicad had.

The device was picked, not asked for: a hollow-piston regulator, the kind sold for drip irrigation, because one small turned assembly holds every fluid feature at once. It sets 1.7 bar from a 3 to 8 bar tap (10 bar the most, walls proven at 15 bar) and passes 15 L/min.

- **Body** (CW614N brass, turned): a female G3/4 socket for the tap with its hose washer, a plenum, the seat bore and a male M36x1.5 for the bonnet.
- **Seat** (brass, pressed in): six Ø3 axial holes on a ring outside the tube, from the plenum up into the chamber round the tube's end, and the EPDM **pad** in the solid centre that the piston's rim closes on.
- **Guide** (brass): carries the rod O-ring round the piston's tube and the static O-ring that seals it in the body.
- **Piston** (brass): a Ø12/Ø8 tube whose rim closes on the pad, and a Ø27.9 head with its O-ring in the bonnet. Water goes through the tube; outlet pressure on the head pushes it shut against the spring.
- **Spring** (stainless 1.4310): d 1.9 x D 17, 6 active coils, 46mm free, 24 to 30mm in service, in a chamber vented to air.
- **Bonnet** (brass): the M36x1.5 tapped joint to the body, the Ø28 head bore, the vent and a male G3/4 outlet for a hose connector.

The thread to the tap is G3/4 (ISO 228-1, BSPP), the European garden tap thread. The US hose thread (NH, ANSI B1.20.7) is not in aicad; G was the one an ISO table covers.

It builds with 31 checks passing and 11 info notes in about 70s (the passages check is 12s of it).

| check | result |
|---|---|
| `fluid.passages(inlet, outlet, vents=[vent])` | one sealed chamber of 11.68cm³ joins inlet and outlet; the vent reaches the air; 4 other sealed pockets (behind seals, in grooves) |
| the same, piston moved onto the pad | inlet 3.71cm³ and outlet 8.74cm³ are apart, each sealed |
| `fluid.walls(15 bar, safety 4)` | the thinnest wetted wall of each part: body 9mm (Lamé, 2.8MPa), guide 11mm (plate, 1.1MPa), bonnet 6mm (plate, 6.1MPa), piston tube 2mm (Lamé, 3.9MPa), all against brass 200MPa / 4 |
| three glands at 10 bar | squeeze, stretch or compression, fill, extrusion gap: all inside Parker ORD 5700's figures |
| spring (EN 13906-1) | index 8.9, never solid, stress at 24mm 85N within 0.5 Rm, at solid it takes no set, preload |
| `threads_mate(body.thread, bonnet.tapped, engagement=9mm)` | M36x1.5 by class 6g/6H, 12mm engaged |
| `fluid.thread_holds` | 796N end load at 15 bar over 972mm² of thread |
| regulation | set point 1.69 bar at 3 bar in, 1.99 at 8; dead band ±0.21 bar; lift for 15 L/min 0.99mm; droop 0.07 bar |

Renders are in `/mnt/project-files/renders/valve/`, with a half section that shows the passages.

## What aicad gained for it

- **Pipe threads.** `thread.pipe("G3/4")`: ISO 228-1's parallel pipe threads G1/16 to G2, the 55deg Whitworth form at depth 0.640327P. `hole.tapped` takes the standard's tap drill (`ThreadSpec.tap_drill`, d - P for metric and Tr), a machined pair mates by class A, and a drawing calls it G3/4A.
- **`threads_mate(..., engagement=)`.** The least axial engagement where a strength check sets it. A fine-pitch M36x1.5 bonnet thread is short by the 0.8·d rule (28.8mm) but holds its end load with 9mm; `fluid.thread_holds` is that strength check.
- **The fluid kit, `aicad.kits.fluid`** (`aicad help fluid`, the MCP resource `aicad://reference/fluid`):
  - `fluid.oring(id, section)` (ISO 3601-1's sections) and `fluid.Gland(ring, "piston" | "rod", d, service=)`: the groove from the ring and the bore or rod it seals on (Parker ORD 5700's squeeze, groove width, fill, stretch and extrusion figures), its section for a Revolve cut, its friction, and `gland.checks(pressure)`.
  - `fluid.ORing(gland, z)`: the ring as fitted, a part of its own (trait `seal`, NBR) that overlaps both parts by its squeeze. `parts-overlap` lets a seal's overlap be.
  - `fluid.passages(*openings, joined=, apart=, vents=, moved=)`: the wetted chambers found by the kernel (a box less every body, the openings capped), so a leak, a blocked passage, a pocket the vent misses and a seat that does not shut each fail with the chamber and its parts named. `moved=` shifts parts first, so a valve is checked open and shut from one model.
  - `fluid.walls(*openings, pressure=, safety=)`: every wetted face's wall by rays along its normal, against the material's strength over `safety`. A turned face is read as a thick cylinder (Lamé), a flat one as a clamped plate.
  - `fluid.orifice_flow`, `fluid.orifice_drop`: Q = Cd A sqrt(2 dp / rho) with Cd 0.62, for the seat's curtain and the regulation checks.
- **Springs, `mech.CompressionSpring` and `mech.CoilSpring`.** EN 13906-1's rate, solid length, shear stress with the Bergsträsser factor, buckling for guided and free ends, and `spring.checks(shortest, longest)`. `CoilSpring` is the modelled part, a true helix of round wire with ground ends (trait `spring`).
- **Materials:** `nbr` (1.25 g/cm³) and `stainless_302` (7.9 g/cm³).
- **Tests:** unit tests for the glands, the passages (a tube, a plug and a pipe with two O-rings: sealed, leaking without its ring, shut by moving the plug, a thin wall failing), the springs and the pipe threads; Hypothesis fuzz tests (`tests/fluid/test_fuzz_fluid.py`: a gland follows its ring for any ring on any bore, a spring is linear, every pipe size draws, the orifice formula round-trips), with `ci` and `fuzz` profiles; and `tests/test_valve.py` (slow).
- **OCCT issues:** none found. The block 290-299 is unused.

## Where aicad fell short (findings)

1. **No diaphragm.** Most hose regulators sense pressure with a rubber diaphragm, not a piston. aicad has no membrane part, nor its effective area against its stroke, so the valve uses a piston and pays for it in O-ring friction.
2. **O-ring friction was the design's hardest number.** The first head ring (23.52 x 2.62) gave a dead band of ±0.37 bar, over the ±0.3 aimed for. A 1.5mm section brought it to ±0.21. The friction model is Lindley's load per length at the ring's squeeze plus the pressure on its contact width, with a typical friction coefficient, so this check is a guide, not a prediction.
3. **The set point rises with the inlet: 1.69 bar at 3 bar in, 1.99 at 8.** The tube's rim pushed by the inlet acts on the piston. A real design balances it with a tube sized to the seat; aicad can say the number but has no check that finds the balancing diameter.
4. **Only radial glands.** Face (axial) glands, back-up rings, X-rings and quad rings are not in the kit. The pad is a plain disc, not a moulded seat.
5. **No tapered or US threads.** NPT, ISO 7-1 (R/Rp) and NH are not in aicad, so a valve for a US tap or a sealing pipe thread can't be drawn. The G3/4 threads are cosmetic (no modelled flanks): modelling one at 1.814mm pitch over Ø26 is slow, and the class check does not need it.
6. **Thread sealing is not checked.** A parallel G thread seals on its washer, not on its flanks; aicad models the washer but has no check that it is compressed.
7. **A leak is found but not placed.** When `fluid.passages` fails it names the chamber that reaches the outside and its parts, not the gap where it leaks. Finding it took a section render.
8. **A moved part must list its O-rings.** The rings are parts of their own, so `moved={piston: down}` without `head_ring: down` leaves the ring behind and opens a leak. A part has no notion of what rides on it.
9. **Walls are estimates.** Lamé for a turned face and a clamped plate otherwise. A wall that is neither (the seat's drilled ports, the socket's thread root) is read as the nearer of the two. No FEA, no stress concentration at ports or thread roots, and no fatigue for the pressure cycles a tap sees. *(Fatigue, Kt at ports and thread roots: covered, see "Follow-up: fatigue" below. Still estimates: Lamé and the plate, no FEA.)*
10. **No flow model.** Only the seat's curtain is an orifice. The drops through the seat's ports, the tube and the outlet are not added, and there is no check for cavitation, noise or water hammer. No CFD, as the rules say.
11. **The spring's fatigue is not checked.** EN 13906-1's Goodman diagram for a cycled spring needs the wire's fatigue data, which aicad doesn't have. *(Covered: `spring.fatigue_checks`, see "Follow-up: fatigue" below.)*
12. **`build_order` can't take the valve apart.** It read every part as stuck: the O-rings overlap their neighbours (that is their squeeze), the seat is pressed in and the guide screws in. The check knows straight lines and rigid parts only. It also took 123s. The example does not call it.
13. **Info notes that don't fit a turned part.** `hole-edge` reads the G3/4 socket and the M36x1.5 bore against EN 1993-1-8's plate edge distance, a rule for bolted steel plate. On a turned fitting the wall is what counts, and `fluid.walls` checks it. Both notes are left visible.
14. **No wrench flats.** A turned body with two flats for a spanner needs a Revolve then a cut; aicad has no feature for it, so the body and bonnet are plain rounds.
15. **Sources from memory.** The cloud network blocks Parker, ISO, the EN standards and Wikipedia. The gland figures, the pipe thread table and the spring formulas are from memory and are cited as "typical". They should be checked against the documents when someone fetches them on another machine.
16. **Some passing checks say only "passed".** The gland stretch and fill and the spring index don't state their numbers when they pass.

## Still missing against a real product

- A diaphragm or a balanced piston, and the US NH thread for a US tap.
- The fab pack and drawings were not tried on it; the body's drawing would need the G3/4A callout and the gland grooves' tolerances.
- A pressure gauge port, a filter screen in the inlet, a dirt trap.
- A test fixture: a proof-pressure test step in the build order.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Findings 8 and 12: the O-rings ride their parts (`self.ride(self.head_ring, on=self.piston)`), so `moved=` carries them and `build_order` fits them in their host's step. A thread's sweep envelope is a tube from its minor diameter out, not a solid, so the body's and the bonnet's bores are open. The example calls `build_order` again: 8 steps in about 40s (was stuck after 123s), the bonnet "screwed onto body".

## Follow-up: fatigue (plan rev 2 item 6, task E, 2026-10-28)

Findings 9 and 11. The valve now has 33 checks, all passing.

- **The spring, `CompressionSpring.fatigue_checks(shortest, longest, cycles=, peened=)`.** The corrected stroke tau_k2 - tau_k1 (Bergsträsser) against the wire's Goodman line, min(TU(d) + slope tau_k1, TO(d)) - tau_k1, for 1.4310 and DH, shot-peened or not, at 10^7 cycles and 1.1 to 1.17 times that at 10^6 (log-linear between). The numbers are VDFI L-001's redrawn EN 13906-1 diagrams, read from HEXAGON's Info 202. EN 13906-1:2013's own Figures 13 to 22 were not open, and HEXAGON says the VDFI lines sit below them at a low tau_k1. Under 10^4 cycles a spring is loaded statically, so the call refuses. The valve's spring goes from the stop (30mm, no flow) to shut (24mm) each time the tap is turned, and hunts as it regulates, so it is checked on the 10^7 line: 169MPa against 256MPa from tau_k1 450MPa. It passes.
- **The walls, `fluid.walls(..., cycles=, surface=, fatigue_safety=1.5)`.** Each wetted spot's 0-to-p cycle is taken as amplitude and mean, Kt sigma / 2 each. Kt is 3 where a cross-drilled port meets a turned bore or an off-axis hole pierces a flat wall (Peterson); a concentric bore through an end wall is not a port. At a thread's root (a Thread or tapped Holes face the wall's ray enters or leaves by, free or under the part it mates with, and every outside thread of a wetted part under its mating part: a joint) the wall runs to the root radius, and the joint's end load (p inside the part's largest wetted radius, or the bore under the thread when larger) over the root's annulus is multiplied by 1 + 2 sqrt(h/rho). That is a single notch's Kt (an upper bound) from ISO 228-1's root radius 0.137P and metric's 0.125P. The result is held by Goodman's line against Marin-corrected endurance figures (surface, size in bending, load) on Basquin's line from 0.9 Sut at 10^3 cycles in bending and 0.75 in tension; brass and aluminium, which have no knee, are held flat past their figures' cycles. The figures are a new small table in `aicad.kits.fluid.fatigue`: brass, steel, 4130, 316 and 6061. Brass's Sut is read (MakeItFrom); its 97MPa at 10^8 and the rest are from memory, cited as typical. The valve's walls are checked for 10^6 cycles of 0 to 10 bar, its rated most, standing for the mains' 3 to 8 bar plus the hammer when a tap or a line is shut, at about 40 a day for 70 years. The worst reading is the bonnet's G3/4 nipple at its root: 5.41MPa amplitude and mean against 126MPa, a Goodman safety of 16.8. The body's M36x1.5 joint under the bonnet reads 26.4, the piston 70 and the guide 272. The fittings are far from tiring, as brass fittings are.
- **What is still missing.** There is no notch sensitivity (Kt stands for Kf), no FEA, and no hammer spike above the declared pressure; the cycled pressure is what you declare. Cast and printed walls have no endurance figure: a metal outside the table fails with the list. The spring has no relaxation (EN 13906-1's creep) and no surge (resonance) check.

## Follow-up: wrench flats (hardware, fits and buying §4, 2026-10-28)

Finding 14: `WrenchFlats(af, length, flats=2|6, angle=)` cuts two flats or a hex across a round on the placement's axis, by a width across flats from ISO 272 (or a size ISO 3318 makes a spanner for), refusing one not under the diameter or leaving a flat under a quarter of its width with the sizes that fit. The body has a hex 36 over its socket (z 0 to 16, 4.8mm of wall left over the G3/4 thread) and the bonnet two flats 41 over the head's bore (z 64 to 82, facing ±y, clear of the vent). The turning lint reports them allowed by themselves (milled, a second setup), the drawing calls out `AF 36 hex` and `AF 41 (2 flats)` with their lengths, and `spanner_fits` checks each against its open-end spanner's jaw (ISO 3318's head widths; the head's thickness typical). An open-end spanner is not a `reach` tool: reach sweeps a tool along a screw's axis, and a spanner's swing square to the axis needs an envelope of its own. That is left for later.
