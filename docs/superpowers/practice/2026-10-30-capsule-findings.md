# Crew capsule: a spacecraft as a generality test

Daniel suggested a spaceship as the next test object ("Maybe we need to make a space ship next"), then narrowed it:
"Cst100 but actually works?". The model is `examples/capsule`: an original crew capsule of the CST-100 Starliner
class (4.5m, four crew, a pusher abort system, landing on land under three mains) on a service module, held against
the class's public figures. "Actually works" was read as: the systems that gave the 2024 crewed flight trouble (the
thruster pods' heat soak, the helium manifold's leaks) and the ones a capsule lives or dies by (the pressure shell
and its seals, the heat shield, the parachutes, the abort engines, the propellant budget) are each checked, and what
aicad cannot check is listed, not hidden.

## The model

- **Crew module** (`CrewModule`, 24 parts): an Avcoat-class ablator (55mm) on a carbon honeycomb carrier, a sphere
  section of radius 1.2 D; a 2219-T87 pressure shell in two spun-formed halves (an aft dome and cone, a cone with a
  flat forward bulkhead and the docking tunnel) bolted on 96 M10 12.9 at a girth flange over a face O-ring (the
  upper's holes `drill()`ed under the lower's); a 6061 hatch under the tunnel's lip on its own O-ring; two fused
  silica windows; the backshell (29deg cone), forward cover and docking ring; three main and two drogue packs; four
  crew seats, avionics and life support (lumped envelopes at named effective densities).
- **Service module** (`ServiceModule`, 35 parts): its shell, an aft deck, four Ti-6Al-4V propellant spheres
  (MMH and NTO), two Ti-lined carbon helium bottles (the composite kit), four thruster pods with six RCS thrusters
  each and an orbital manoeuvring thruster, four canted abort engines.
- **Flight sums** (`parts/flight.py`, pure Python): a lifting entry integrated with Sutton-Graves heating, the
  ablator's recession and soak, a parachute cluster's descent, Tsiolkovsky, Roark's round plates, helium blowdown.
- **59 parts, 48 checks, about 45s cold** on the 4-CPU cloud box.

Every engineering check passes. Two comparisons with the class's public figures fail and stay failing
(`tests/test_capsule.py` pins them): the mass at launch, 9.2t (4.8t drawn, 2.15t of named systems not drawn, 2.3t of
propellant) against about 13t, and the pressurised volume, 13.9m³ against 11m³. This capsule is not CST-100, and
the class's own mass breakdown is not public, so where its other 3.8t goes is not known (more propellant than this
one's 2.3t, which gives 806m/s against the 400m/s assumed needed, and heavier structure and systems are the likely
places). Nothing was fitted to close either gap.

What the checks found while it was designed (each fixed in the design, not the check):
- The forward bulkhead, a flat 20mm plate clamped over r 1.24m, read 594MPa at 2 x MDP against 2219's 434MPa: a
  flat bulkhead needs 40mm (152MPa), and is then the heaviest piece of the shell. A real one is domed or deeply
  ribbed; aicad has no ribbed-plate or shell-junction reading (finding 4).
- The ablator at 45mm was 5mm short of what the entry sum asked; 55mm passes (50mm needed).
- The helium bottles, sized first to a spacecraft's 2.0 burst factor, failed the composite kit's ISO 11119-2 fibre
  stress ratio (2.0 of 2.4): the kit only knows a ground cylinder's rules (finding 2). Sized to ISO's 3x they pass,
  with a 0.8mm titanium liner, 8 helical and 18 hoop plies.
- The girth O-ring first sat outside the flange (its groove past the flange's face); the hatch's ring and the
  pods' helium flange rings were sized by the kit's compression and extrusion checks (the helium flange at 465bar
  needs its back-up ring).

## What was added to aicad

- **`centre_of_mass(part, *more)`** in checks: the world centre of the parts' bodies, as `mass()` reads them (the
  `MassReader.centre` that `mech.stands` and `feet_ok` used, now public). The capsule's stability check reads it.
- **Materials**: `titanium_6al4v` (4.43) and `aluminium_2219` (2.84).
- **`composite.TI6AL4V`**: a titanium liner metal (annealed, with its Basquin constants, typical, from memory), so a
  spacecraft COPV's liner can be checked.
- **Fixed**: the composite kit's liner fatigue note named "6061-T6 fatigue" whatever the liner's metal (the life was
  computed from the right metal; only the text was wrong).

## Findings: what aicad lacked

1. **No thermal anything.** The 2024 flight's thruster trouble was heat: the pods (doghouses) soaked in the sun and
   the thrusters' own firing, and their poppet valves' PTFE seals swelled. aicad has no heat path, radiation or
   temperature model, so the pods are lumped boxes and nothing can check them. Thermal is the largest gap a
   spacecraft shows: the cabin's heat balance, the radiators, the heat shield's bondline, the backshell's blankets.
2. **The composite kit knows one standard.** Its checks are ISO 11119-2's (a breathing-air cylinder: burst 2x test,
   fibre stress ratio 2.4). A flight COPV is designed to AIAA S-081 (burst 1.5x MEOP plus a stress-rupture
   reliability), so the bottle is heavier than it needs to be, and the kit cannot say so. A `standard=` on
   `Vessel.checks` with S-081's rules (and stress rupture by Phoenix's model) is the carry-over.
3. **Seals are NBR only.** `fluid.oring` takes no compound: the cabin's seals would be silicone (cold, low outgassing),
   the propellant valves' PTFE or a perfluoroelastomer, and none is read against its fluid (NTO swells and attacks
   most elastomers; helium permeates them). The helium flange gland passes on squeeze and extrusion while saying
   nothing about the compound. A compound table (hardness, temperature range, fluid compatibility, permeation) is
   the carry-over.
4. **No shells beyond membranes and plates.** The pressure shell is checked as membranes (the cone's hoop stress, the
   dome's) and the bulkhead as a clamped plate, by hand in `checks()`. The bending at the dome-cone and cone-bulkhead
   junctions, the isogrid's own stability and the flange's rotation are not read. `fluid.walls` reads a wetted
   metal part's walls by rays, but for a gas at 1 bar over a 4m shell an axisymmetric shell solver (or the frame
   model's plate superelements on revolved sections) would be the tool.
5. **No aerothermal or flight kit.** Entry, descent, delta-v and abort are hand sums in `flight.py`: an
   exponential atmosphere and a fixed lift share, Sutton-Graves at the nose only, a pressure-packed canopy's mass by
   area. They read the model's mass and geometry, which is the point, but they are the example's, not aicad's. A
   `space` kit could hold them with their sources: the entry with bank steering and a trimmed L/D from the centre
   of mass's offset, the shoulder's heating, a parachute's opening load and a cluster's inflation, the abort's
   trajectory.
6. **No spinning or forming process.** The shell halves are spun-formed and machined, the bottle liners spun and
   chemically milled, the tanks' hemispheres machined from forgings: aicad's processes are machining, turning,
   printing, sheet, casting, moulding, welding, winding and wood. The shell is `process = "none"`; the liners are
   `turn`, with `turn-stock` and `cnc-thin-wall` allowed (a 0.8mm liner reads as an unmachinable wall).
7. **`hole-edge` reads a hole through a curved thin wall as a break-out.** The windows' Ø300 openings through the
   6mm cone break out on the curved faces: the cone's sag across the hole (about 6mm) is as deep as the wall, so the
   lint's rays at a quarter of the hole's depth find no wall at its sides. Allowed on the two holes with that
   reason. The backshell's 30mm wall draws nothing. The lint wants its depths read along the wall's normal, not the
   hole's mouth plane.
8. **Placing a part at an angle needs a datum frame.** A canted abort engine is jointed to a `Datum.frame` with a
   vector normal on the deck; `.at()` turns only about z. It works, but a mount that sits on a canted face would
   need a wedge part, which is clumsy to sketch: the engines hang 60mm under the deck, their thrust mounts not
   modelled.
9. **Lumped mass is fine; unmodelled mass has no home.** Effective densities (as the stepper motor's) carry the seats
   and racks into `mass()` and the centre of mass. Mass with no body (airbags, harness, the CM's own RCS) is a dict
   added in a check; it does not reach `centre_of_mass`, the fab pack's BOM or `aicad measure`. A `buy()` row with a
   mass and a location would.
10. **The build order was not run.** A 59-part assembly of revolved shells nested inside each other (the COPV's
    `build_order` took 123s for four parts) was left out; the fab pack likewise. A capsule's integration order
    (the shell halves, the hatch, the fit-out through the hatch, the backshell over all) is a good build-order test
    for a later pass.

## Not modelled

The side hatch, the docking mechanism's petals and latches, the airbags, the crew module's RCS, the thruster pods'
plumbing and valves, the separation ring and umbilical between the modules, the radiators' loops, the solar cells,
harnesses, launch loads and modes, landing loads, guidance and software. Mass for the unmodelled systems is in
`UNMODELLED`, each an estimate.

## OpenCascade

No issues: the 530-539 block is unused.
