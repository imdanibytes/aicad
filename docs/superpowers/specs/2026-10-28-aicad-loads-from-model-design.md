# Loads and structural checks read from the model (plan rev 2, item 6)

Date: 2026-10-28. Plan: https://claude.ai/artifact/VGysRM2XGMJFGy5reHRnzt, briefs
`/mnt/project-files/plans/next-steps-rev2-briefs.md` "### 6.". Daniel approved all plan items (2026-10-28 07:48).
OCCT block: 450-459.

## Goal

Checks read loads and positions from the model instead of typed numbers, and cover the failure modes the
second-wave test objects skipped. Every new figure that is not computed is a `Source` (kind "standard" or "typical")
that says where it is from and whether it was read; values from memory say so (aicad's rule for unread values).
Mismatches stay visible: no fitting carve-outs.

Sources (findings): chair 5, 6; shed 8; valve 9, 11; reducer 3, 4, 13; vise 8; bike 4.

## A. Shafts read from the model (reducer 3, 4, 13)

- **`Train(frame=)`**: a `Datum.frame` (or `(at, axis)`) the train's own axes are laid in: its z along the input's
  axis, its x/y in the frame. `train.place(poses)` (or `train.put(member, pose)`) places each member, so the
  reducer's hand-written `put` goes. The default stays the assembly's origin along +z.
- **`mech.Shaft.of(assembly, shaft, train=, bearings=[...], speed=, ...)`** (or `Shaft(shaft=, ...)`): reads each
  gear's face middle along the shaft and the direction to its mate from the built placements (the Train's poses, the
  gears' world placements, the bearings' placements projected on the shaft's axis), and the turning sense from the
  Train's ratios. Typed `gears=`/`bearings=` stays for pure-Python use. A bearing or gear not on the shaft's axis is
  refused (`bad-gear`) naming how far off it is.
- **Shaft strength, DIN 743**: the shaft's section steps (read from the `Turned` part's diameters along its axis, or
  given as `steps=[(z0, z1, d)]`), the bending moment and torque along it from the mesh forces and bearing reactions;
  at each notch (a shoulder's fillet, a keyseat, a groove) the stress concentration (DIN 743-2's beta_sigma,
  beta_tau, from memory unless read), the size factor K1/K2 and roughness K_F; safety against fatigue S = 1/sqrt(...)
  and static yield, S >= 1.2 (DIN 743's S_min). Report the worst notch.
- **Bending deflection and slope**: the shaft as a stepped beam on its two bearings (exact integration of M/EI over
  the steps); the slope at each bearing (a deep-groove ball bearing tolerates about 2-10 arcmin, typical) and the
  deflection at each gear against the mesh's tolerance (0.01 m_n, typical; also feeds the K_Hbeta note).
- **Torsional stiffness**: the twist between the gears (or between the coupling and the gear) over the steps,
  in deg per m against 0.25 deg/m (a typical machine-shaft limit) as an info-level check unless given `twist=`.
- The reducer uses it: no typed z or toward, the train placed by a frame.

## B. `mech.stands`, round two (chair 5)

- **Self-weight**: `weight=True` (default) adds each link's own mass (from its built parts' mass and centre,
  read in the link's frame) at its centre of mass, down the plane's -up.
- **Off-centre loads and the sides**: `Push(..., side=0..1)` or `Push(..., z=)` (across the frame); the sides then
  are not forced equal: each side's share of a load by the lever across the frame (a rigid cross frame between the
  two planes: the load split by its offset between the sides' planes). Members and pins checked per side.
- **A sling's pull**: `mech.Sling(link_a, rail_a, link_b, rail_b, load, sag=)`: a canvas hung between two rails
  pulls each rail inward with T = w L^2 / (8 sag) per unit length, the load's share each; the rails bend across the
  frame as beams between their ends (out-of-plane bending), and the pull's resultant enters the in-plane statics
  where the rails are in the plane.
- **Cross rails loaded**: a cross rail (a tube crossing the plane, now skipped) between the two sides carries the
  difference of the sides' forces and any sling or load on it, checked as a beam between its two ends.
- **Tube buckling**: each member in compression against Euler / EN 1993-1-1 6.3.1's curve a (hot-finished) or c
  (cold-formed), the effective length its member's length between pins (k = 1).
- **Local crushing at a pin**: the tube's wall at a pin hole in bearing (already, 1.5 f_y per wall) plus the
  tube's ovalising: a round tube's wall crushed by a pin load across it (a ring in bending: the load against
  f_y t^2 / ... , typical), whichever is lower.

## C. Timber (shed 8; uplift is done, 0279a7c)

- **Nails in shear and withdrawal**, EN 1995-1-1 8.2 and 8.3: each nail's characteristic lateral capacity F_v,Rk
  by Johansen's equations (8.6, timber to timber, the least of the modes, the rope effect capped at 15%), its
  withdrawal F_ax,Rk = f_ax d t_pen (smooth nails, f_ax = 20e-6 rho_k^2), k_mod and gamma_M 1.3 to design values,
  n_ef for a row. `framing.nail(..., load=)` or a check that reads the joint's load from a span or uplift
  declaration: `framing.nails_hold(joint, shear=, withdrawal=)`; uplift's path gets the nails' withdrawal where a
  joint is nailed and not tied.
- **Racking**: `framing.racking(wall, wind=, ...)`: a wall's racking resistance (EN 1995-1-1 9.2.4.2's method A for
  a sheathed wall, F_v,Rd = sum F_f,Rd b_i/b_0..., or a braced wall's diagonal in compression/tension), against the
  wind's shear on the wall (the face area above half height times the pressure). The shed has no sheathing: the
  check fails visibly (findings: the shed needs bracing or OSB), unless the example gains a brace.
- **Point loads on a span**: `framing.span(..., point=[(load, at)])` adds point loads (the gable stud on the door
  header) to the uniform load: bending, shear and sag by superposition.
- **Notch shear at a birdsmouth**: EN 1995-1-1 6.5.2: a beam notched at its support on the loaded side, the
  shear against k_v f_v,d b h_ef / 1.5 (k_v from the notch's ratio alpha = h_ef/h and its distance), checked for
  each `notch` that is at a span's support.

## D. Plate tab holes (chair 6)

- **Bearing and edge distance on any hole in a plate**, including one cut by a `Tool` (the chair seat's tab: 3.8mm
  round an 8.4mm hole): the hole-edge lint reads the part's cylindrical through-faces (not only `Holes` features),
  measured from the hole's axis to the plate's outline in the plate's plane; EN 1993-1-8 Table 3.3's e1, e2 >= 1.2
  d0 (and 1.5 d0 for bearing at its full value). A check, `mech.tab(link_part, hole=, load=)` or a `stands` pin's
  bearing on its tab: k1 alpha_b f_u d t / gamma_M2 from Table 3.4 with alpha_b from e1/(3 d0).
- The chair's seat tab is read: it fails or passes visibly, and the example states which.

## E. Fatigue (valve 9, 11)

- **Springs by EN 13906-1's Goodman diagram**: `CompressionSpring.fatigue_checks(lengths=(l1, l2), cycles=)`: the
  stress range tau_k2 - tau_k1 (corrected, Bergstrasser k) against the fatigue strength at the lower stress from
  the wire's Goodman diagram (EN 13906-1 Figures 6-8 for 10^7 cycles, shot-peened or not, typical where unread).
- **Pressure-cycled walls**: `fluid.walls(..., cycles=)` adds at ports (a drilled cross-hole in a wall: Kt about 2.5
  to 3, typical, Peterson) and at thread roots (Kt from the thread's root radius) a fatigue check: the hoop stress
  amplitude times Kt against the material's endurance limit corrected (Marin factors: surface, size), with a
  Goodman mean-stress line for the 0-to-p cycle.

## F. Vise clamping and a bike frame stiffness check (vise 8, bike 4)

- **Vise clamping force from screw torque**: `thread.clamp_force(spec, torque=, friction=, collar=)` (or a mech
  function): the power-screw equation, F = T / (d2/2 tan(phi + rho') + mu_c r_c), for a trapezoidal or metric
  thread; the vise checks its handle torque gives its rated clamping force, the screw's thread shear and the
  screw's buckling, and the jaw's bending.
- **Bike frame stiffness**: the frame's tubes as a space frame (`aicad.structure`'s frame solver if it takes tube
  members; else a direct stiffness solve) under ISO 4210-6's pedalling load (the bottom bracket's lateral
  deflection under a crank load) and a vertical load at the saddle; the check reads its stiffness and stress
  against yield and the endurance limit for the 100,000-cycle fatigue tests (from memory: say so).

## Out of scope

Uplift (done); spatial linkages, synthesis, latches (item 7); pivot hardware (item 4); FEA; physics sim.

## Tests

Each area has unit tests against hand calculations, Hypothesis fuzz tests of its invariants (linearity,
equilibrium, monotonicity in size) with `ci` and `fuzz` profiles, and its example's test updated.

## Outcome

Done 2026-10-28 on `claude/project-thread-j90eyu`, six tasks by subagents, each reviewed and given a fix batch, then
master merged in and re-tested. No OCCT issues (450-459 unused).

- **A. Shafts.** `mech.Train(frame=)` with `train.place(poses)` / `train.put(part, pose)`; `mech.Shaft.of(assembly,
  shaft, train=, ratings=, bearings=[part, part], ...)` reads each gear's face middle, the way to its mate, the
  turning sense, the bearings, the steps (the shaft's cylinders, a pinion at its root), keyseats (keys and cut slots)
  and the coupling from the model, refusing a part off the axis by how far. `Shaft(steps=, notches=, ...)` adds DIN
  743 fatigue and static safety at the worst notch (S_min 1.2), the slope at the bearings, each gear's deflection
  against 0.01 m_n, and the twist (`twist_per_m=`). The reducer's typed positions and its `put` helper are gone; its
  reactions read from the model match the typed ones; worst fatigue safety 9.3 (the intermediate shaft's keyseat).
- **B. `mech.stands`.** Self-weight read from the build (`MassReader.centre`), loads split between the sides by lever
  (`Push(z=, side=)`), `mech.Sling` (a canvas's pull, H = M0/sag), cross rails as beams with their end-on push,
  buckling by EN 1993-1-1 6.3.1 (curve c, spans between restraints only). The chair's walls went from .065 to
  .083in (the seat rail and the front frame failed their new load cases); its own weight is in every case.
- **C. Timber.** EN 1995-1-1 nails in shear (Johansen) and withdrawal, `framing.nails_hold`, `span(point=)` with
  `reaction()` passing loads between members, continuous members by the three-moment equation, overhang tips,
  `ridge="board"|"beam"`, birdsmouth notch shear (6.5.2, the deepest notch at the bearing), and `framing.racking`
  (method A, reading nailed boards as sheathing) with hold-downs, uplift counting nails' withdrawal. The shed's
  cladding now runs over the top plate and braces its walls, its gables tied down by 12 stud ties; front gable
  racking at 88%.
- **D. Plate holes.** The hole-edge lint reads round holes through plates that no `Holes` feature lists (cut by a
  Tool or a Cut), and a radial hole in a thin tube no longer reads as breaking out (the bike's allows are gone).
  `stands`' pins read each tab: Table 3.3's edge distances, Table 3.4's bearing, Table 3.9's eye geometry, and each
  tube wall's bearing, tear-out and net shear (the Table 7.2 "crushing" proxy is gone). The chair's seat tab went
  16 -> 24mm (it failed 3.3, then 3.9), its rail's round cut from it.
- **E. Fatigue.** `CompressionSpring.fatigue_checks` (EN 13906-1/VDFI Goodman lines, 10^6 to 10^7 cycles, peened or
  not); `fluid.walls(cycles=)` reads each wetted wall's 0-to-p cycle against a Marin-corrected S-N line by Goodman,
  Kt 3 at a cross-drilled port, 1 + 2 sqrt(h/rho) on the axial stress at a thread root (`kits/fluid/fatigue.py`).
  The valve checks both at 10^6 / 10^7 cycles.
- **F. Vise and bike.** `thread.clamp_force` / `clamp_checks` (the power-screw equation, the screw's own minor d3,
  root von Mises, thread shear, buckling); `aicad.structure.space_frame` and `weld.frame_checks` (`Hold`, `Load`,
  `Cycles`, `Stiffness`, `pedalling`). The vise clamps 7.86kN at 26.7N·m. The bike's pedalling fatigue range was
  270 of 193MPa at the welded ends; after master's butted tubes (item 10) came in, the seat and down tubes are butted
  1.2/0.7mm, the down tube 1-3/8in: 189 of 193MPa, the frame 2306g with its beads (its 2.4kg limit kept).

After master was merged in (items 4, 7, 10): the chair's seat canvas, sleeved round its cross rails by item 10,
pulls them together (1.5kN), so they went 3/4 x .049 -> 7/8 x .120in; the front frame's 20mm laser-cut tab has a 24mm
eye (Table 3.9); `stands` reads each pivot bolt's grade from its `Pivot`; the chair weighs 8.06kg with its pivot
hardware and its mass limit went 8 -> 8.5kg; the shed's racking reads item 10's nailed boards as its sheathing.

Carry-overs: every EN, DIN and ISO figure here is from memory unless its `Source` says read (read them on a machine
that reaches the standards); beam-column interaction in `stands`, Table 3.10's pin bending, the bolts bending
across the layers; DIN 743 with drawn fillets and elastic bearings; hold-downs below the sole plate; a sheet cut
list; notch sensitivity (Kt for Kf), spring relaxation and surge; hot-spot stress, the heat-affected zone and the
fork for the bike; the vise's jaw lift and its body as a beam.
