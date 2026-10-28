# Helical speed reducer: status and findings

The fifth object after the router, the vise, the tire and the mouse: a two-stage helical speed reducer
(`examples/reducer`), 12.4:1, for a 0.75kW four-pole motor driving a conveyor. Daniel asked for "all of" the
coordinator's list of devices aicad would struggle with; this is the gearbox. It was picked to test meshing under
load, tolerances on shafts and bores, and a mechanism that turns, in steel and cast iron rather than printed plastic.

It builds with all 60 checks passing and no warning, in about 4 minutes cold on the cloud box. Its build order
(`aicad build --only build_order`) plans and verifies 22 steps in about 4 minutes more: the housing; the second wheel
dropped in from above and the output shaft pushed through it with its key; the spacer, bearing and cap at wall A; the
coupling key; the first wheel; the cover; the intermediate and input shafts pushed in through the walls, their
pinions turning into mesh; then each remaining bearing and its cap. Before this thread's two build-order changes it
did not finish in 10 minutes, and then could not free the meshed gears or the keyed shafts.

## The device

- Two helical stages of 19/67 teeth, normal modules 1.5 and 2mm, 15deg helix, 20deg pressure angle, faces 20 and
  26mm. 42CrMo4 through hardened, hobbed (Q_v 8). The pinions are cut on their shafts; the wheels are keyed (DIN
  6885-1) and held between a shoulder and a spacer.
- Hands chosen so the intermediate shaft's two thrusts oppose (144N net, not 324N).
- Three shafts on 6202, 6204 and 6205 deep-groove bearings, cross-located: each of the six turned steel caps holds
  its bearing's outer ring outward, four M5 screws each. The input and output caps carry lip-seal bores.
- A sand-cast EN-GJL-250 housing, an open-top box drafted 1.5deg, machined on its rim, base and the two bearing walls'
  outer faces, the six bearing seats bored H7 in line; a milled 6061 cover on twelve M6; four M8 foot holes.

Every choice is in the part file's docstring with why (the duty, the ratio split, the hands, the housing option).

## What aicad gained for it

- **Gear load capacity, `mech.Rating`.** ISO 6336 method B for an external pair: the mesh forces (Ft, Fr, Fa at the
  reference circle), the contact stress (Z_H, Z_E, Z_epsilon, Z_beta, K_A, K_v from AGMA's formula, K_Hbeta), each
  gear's root stress (Y_F and Y_S computed from the rack's geometry, Y_beta, K_Fbeta from K_Hbeta), and the safeties
  against S_H 1.0 and S_F 1.4. `torque_b` and `speed_b` chain into the next stage. Its `checks()` are pitting, each
  gear's root bending and the overlap ratio (a warning note under 1: the reducer's first faces, 16 and 22mm, had
  0.88 and widened to 20 and 26). Gear steels in `mech.GEAR_MATERIALS` from ISO 6336-5's MQ lines. The reducer
  reads S_H 1.81 and 1.52, S_F 8.9 to 13 (bending is never the limit for 19 teeth at this duty).
- **Shaft statics and bearing life, `mech.Shaft`.** One shaft's gears (from their Ratings: which gear, where along
  the shaft, toward which mate), two bearings, its speed and turning sense: the two bearings' radial reactions, the
  net thrust and which bearing takes it (cross-located, or a named locating bearing), each bearing's L10 life (ISO
  281, X and Y from Shigley's table) and static safety (ISO 76). The reducer's six bearings live 106000 to 9.1M hours
  against 20000.
- **Load ratings on the deep-groove bearings.** `ball_bearing("6204")` and B6202 to B6206 (SKF 62xx) carry C and C0
  (`BallBearingSpec.dynamic_load`, `static_load`); the miniature bearings have none yet, and `mech.Shaft` refuses a
  bearing without them.
- **DIN 6885-1 keys.** `mech.parallel_key(d)` (6 to 65mm) and `mech.key_checks(d, torque, length, hub=)`: the hub
  side's pressure against 100MPa on steel, 50 on cast iron. The reducer's three keys read 57, 94 and 98MPa.
  `mech.Key(d, length)` is the key as a part, its `seat` port jointed to the keyseat's floor; its "key" trait takes
  it off with its shaft in the build order, through the hub's keyway it also touches (`kernel.states._companions`:
  before, a key touching its hub stayed behind and locked both). A coupling's key, fitted last, is built in its
  shaft's own axes (`middle=`) and placed, not jointed, so it comes off first.
- **A "gear" trait and a mesh guide in the build order.** Two gears in mesh (axes parallel, at their centre
  distance) slide out of mesh along their axis, a helical pair turning as it goes (`kernel.states._meshed`, a
  `Guide` of kind "mesh"). `SpurGear` and `RingGear` declare the trait; a shaft with its pinion cut on it declares
  `traits = frozenset({"gear"})` and `spec = P1`. Before, a gear coming off its mate was swept straight against the
  mate's twisted teeth, a distance on B-spline faces at every step: a test pair took 39s, the reducer did not finish
  in 10 minutes. A herringbone gets no guide (its halves lock it in mesh).
- **The thin-wall lint 5x faster on helical teeth.** The cnc and turn lints' `thin_walls` measured every pair of
  faces whose boxes came within the line with `BRepExtrema_DistShapeShape`, about 40ms a pair on twisted tooth flanks:
  a 67-tooth wheel had 2487 pairs, 116s. A sampled lower bound (`cnc_brep._near`: each freeform face's surface
  sampled about every 0.5mm, the nearest samples less both cells' radii) drops a pair only when it cannot come within
  the line. The wheel now takes 24s, its pinion shaft 18s; on the wheel it kept all 67 pairs within the line.
  OpenCascade's own prefilter, `BRepExtrema_ShapeProximity`, reports "not done" for shapes simply apart (OCCT-190).
- **Tests:** `tests/mech/test_rating.py` (the closed forms, the textbook factors, refusals, shaft equilibrium and
  thrust, L10, keys), Hypothesis fuzz in `tests/mech/test_fuzz_rating.py` (stress scaling with torque, a shaft's
  equilibrium for any gear, hand and direction) and `tests/kernel/test_fuzz_near.py` (`_near` never drops a pair
  the exact distance puts within reach), `tests/mech/test_gear_mesh_guide.py`, `tests/mech/test_key_companion.py`,
  the OCCT-190 repro and `tests/test_reducer.py`.

## Where aicad fell short (findings)

1. **No gear-cutting process.** Hobbing, shaping and grinding are not processes: the wheels and the pinion shafts are
   `process = "turn"`, and each allows `turn-off-axis` on its teeth and keyways with a reason. Nothing checks hob
   run-out room beside a pinion cut on its shaft, or that a keyway can be broached or slotted.
2. **No fits on turned diameters.** The bearing seats should be k6 and the wheel seats a transition fit. `hole.bore`
   gives the housing's bores and the wheels' H7, but a turned shaft step is a plain diameter: the shaft half of every
   fit is unchecked, and the drawings can't call it out.
3. **The loads are typed, not read from the model.** `mech.Shaft` takes each gear's and bearing's position along the
   shaft and the direction to each mate as numbers beside the layout, and its turning sense by hand. A moved bearing
   or swapped stage leaves the rating silently stale. The positions are in the assembly already (the Train's poses,
   the bearings' placements); a `Shaft` should read them.
   **Done 2026-10-28** (loads from the model, plan rev 2 item 6): `mech.Shaft.of(self, self.shaft, train=,
   ratings=, bearings=[part, part])` reads each gear's face middle (where its face and its mate's overlap), the
   direction to its mate and the turning sense (the train's ratio from the input) from the placements, the bearings'
   centres projected on the axis, and refuses a gear or bearing off the axis naming how far. The reducer types no z,
   toward or sense; its reactions are the typed form's to the last digit. Keyseats are read from the slots cut on a
   shaft (the motor coupling's on the input has no key part) and from the `mech.Key`s jointed to it.
4. **No shaft strength or deflection.** Nothing checks DIN 743 fatigue at the keyways and shoulders, the shafts'
   bending under the mesh forces (the mesh's misalignment, which K_Hbeta assumes at 1.3), or torsional stiffness.
   **Done 2026-10-28**: with its steps (read from the shaft's coaxial `Cylinder`s, a pinion cut on it at its root
   diameter, or `steps=`), `Shaft.checks()` adds DIN 743's fatigue and static safety at the worst notch (each
   shoulder, each keyseat of a `mech.Key` jointed to it, typed grooves, each step's plain section) against S_min 1.2,
   the slope at the bearings (0.001rad), the deflection at the gears (0.01 m_n, the note giving the slope across each
   face, f_sh, beside K_Hbeta's 1.3) and the twist (an information against 0.25deg/m). The reducer reads fatigue S
   18.0 (input, the shoulder at the pinion's root), 9.3 (intermediate, G1's keyseat), 10.9 (output, G2's keyseat);
   static S 19.1, 31.8, 9.5; slopes 0.24, 0.27, 0.15 arcmin; gear deflections 0.09, 0.10, 0.05 of 0.01 m_n; twist
   0.77, 0.18 and 1.15deg/m (the input's and the output's over the 0.25deg/m information, `twist_per_m=` checks
   it: a 12 and a 22mm end carry the torque). No shaft size changed. Left: DIN 743 is from memory (the cloud network blocks DIN; each Source says
   so); the shoulders' fillets are not modelled (sharp corners: the check reads a 0.4mm turning radius, `fillet=`);
   the bearings are rigid pins (no bearing or housing stiffness); no radial load at the couplings.
5. **Missing catalogue parts.** No lip seals (DIN 3760: only their bores in the caps), circlips (DIN 471/472), shims,
   oil plugs, breathers or sight glasses. The cap and cover screws are `screw_fits` checks, not parts. The keyseat
   is the reducer's own helper (a slot cut and a floor frame); aicad has no keyseat or keyway feature.
6. **No lubrication or heat.** No oil level against the wheels' dip, churning loss, thermal rating (the 0.98 per
   stage efficiency is a typed number), or breather.
7. **Backlash by process, not by module.** `gear_backlash` comes from the project's `[fits]` (0.05mm for cnc), the
   same for m1.5 and m2. DIN 3967's or AGMA's backlash by module and centre distance, and the centre distance
   tolerance of the bored housing, are not modelled; the meshes are checked at the nominal centre distance only.
8. **No split housing.** The usual industrial reducer is split at the shafts' plane, its half-bores bored with both
   halves bolted together. aicad's `Holes` can't express a bore shared by two parts, so the reducer is a one-piece
   open-top box: its wheels go in from above and its shafts are pushed through the walls and the wheels.
9. **Build-order moves are straight.** A real fitter turns a helical gear into mesh while sliding it; the planner now
   allows that along the gears' axis (the mesh guide), but no other compound move: a wheel lifted out of mesh
   radially then up, or a shaft that must be tilted in. The plan also assumes the mate turns freely. Its order is
   valid but not a fitter's: it closes the cover before pushing the last two shafts in, and nothing in it says that
   the bearings are pressed on (no press fit, no heating) or that the caps' shims set the bearings' end play.
10. **The rating is ISO 6336 from memory.** The cloud network blocks ISO, DIN and maker sites, so the formulas and the
    tables (ISO 6336-5's MQ lines, Shigley's X/Y table, DIN 6885's key sizes, SKF's 62xx ratings) are transcribed
    from memory; each `Source` says so. Spot checks against textbook values pass (Z_E 189.8, Z_H 2.495, Y_F·Y_S about
    2.9 for 20 teeth), but they need a read against the standards on a host that can fetch them.
    **Checked 2026-10-27** (`2026-10-27-standards-check.md`): ISO 6336-5's MQ lines, NSK's ISO 281 X/Y rows, DIN
    6885-1's keys and SKF's 62xx figures all match. K_A did not: 1.25 is light shocks' value, so the default and the
    reducer's moderate-shock duty are now 1.50 (both stages still pass).
11. **Rating covers external pairs only.** A ring (planetary) or rack pair is refused; no worm rating (efficiency,
    heat, wear), no bevel or crossed-helical gears at all.
12. **Helical teeth are slow in the kernel.** A pinion cut on its shaft fuses its twisted teeth to the shaft in about
    35s (`guard.sound` after the fuse); `BRepExtrema_DistShapeShape` on tooth flanks is about 40ms a pair. The
    cold build is about 4 minutes, almost all on the three toothed parts.
13. **Train poses assume the input at the origin along z.** The reducer's shafts run along y at z 100mm, so a `put`
    helper maps each `Pose` (u, v, n, turn) to `.at(-u, n, H + v, turn=, axis="+y")`. A `Train` placed by a frame
    would remove it.
   **Done 2026-10-28**: `mech.Train(..., frame=self.shafts_at)` (a `Datum.frame` of the assembly) lays the train's
    axes in it; `train.place(poses)` places every member and `train.put(part, pose)` the spacers and the coupling's
    key. The reducer's `put` is gone. Each member now sits turned 180deg about its own axis from before (the old
    helper's turn was about +y's own axes, not the frame's): the same mesh, the poses now consistent with the frame.

## Not modelled (what the reducer still lacks)

- The seals, circlips, oil, plugs, breather, sight glass, nameplate and lifting eye.
- The motor and its coupling, the output's coupling or sprocket, and a torque arm or feet bolted to a frame.
- Paint, the casting's machining allowances and datums (the fab pack's casting drawing is the finished part).

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Finding 9: when no straight order exists the plan tries ways out in two moves (lifted as far as it goes, then slid out square to that), and a step says how it goes on ("screwed into", "turned into mesh with", `step_note(..., how="heated on")`). A shaft tilted in and the caps' shims stay a note.

## Follow-up (2026-10-28, hardware-fits spec §1)

Findings 2 and 5's keyseat note landed. A part declares a diameter's ISO 286 class on the feature that makes it,
`self.fit(self.seat_a, "k6")` (metadata: the model stays nominal), and `mech.fits_ok(self)` reads every declared fit
against its mate, found by the children's coaxial touches: a bearing's rings by ISO 492's normal class, a bore's
class (a machined `hole.bore`'s H7, or one declared on it). The reducer's bearing seats are k6 (interference on the
rotating inner rings, 0.001 to 0.020mm tight at Ø15), its wheels' H7 bores sit on keyed k6 seats (transition), and
its spacers' H7 bores slide on g6 runs (clearance): the wheel seats are split from the spacers' runs, one diameter
two classes. The housing's H7 bores hold the outer rings in a clearance fit. Each fitted step's drawing dimension
reads `⌀15 k6 (+0.012/+0.001)`. The reducer's own keyseat helper is gone: `mech.keyseat` mills DIN 6885-1's seat
with its port, its `turn-off-axis` allowance, and its drawing callout (the width N9, the depth `d - t1` with its
tolerance). The ISO 286 tables gained j5 to j7 and r; ISO 492's normal class and JTEKT's seat table are read
sourced (finding 10's "from memory" stays for the rating). Still open: the hub's keyway (JS9) is the reducer's own
sketch, and the fits do not yet read the load (light, normal, heavy) to pick the makers' class; they check the kind.

## Follow-up (2026-10-28, hardware-fits spec §5, gearbox hardware)

Finding 5's catalogue parts landed in `aicad.parts`, each sourced: retaining rings DIN 471/472 with
`circlip_groove`, lip seals DIN 3760 form A, shim rings DIN 988, screw plugs DIN 908 with DIN 7603 A copper rings,
and a Ganter GN 552.1 breather cap. The groove helper cuts d2 x m and refuses a collar under the table's n. The
rings' thrust capacity is not read.

`mech.fits_ok` now reads a seal both ways. Its outside (ISO 6194-1's press-fit allowance) must be an interference
in its bore. Its journal must be declared within h11.

The reducer's changes:
- Its caps' seal bores are declared H8. The seal journals are split from the k6 bearing seats: Ø15 h11 on the
  input and Ø25 h11 on the output. Its 15x26x7 and 25x40x7 seals sit in the caps.
- Wall B's caps are made 0.3mm short and shimmed back with a DIN 988 ring against each bearing's outer ring. This
  sets each cross-located shaft's end float.
- A DIN 908 M16x1.5 drain plug sits on its copper ring on a spot face low in wall B. The drafted face is not
  machined that low.
- A breather in the cover, which is also the filler, answers finding 6's "no breather".
- No circlip is fitted: every ring is held by a shoulder, a spacer or a cap.

`fits_ok` reads 20 fits. The BOM lists each of the new parts as a bought row with its source.

Still open:
- the cap and cover screws are still `screw_fits` checks, not parts;
- no sight glass or oil level;
- the shim pack is one modelled ring, not chosen from a measured float;
- the journal's finish and hardness are named, not checked.

## Follow-up: gear cutting and the split bore (plan rev 2 item 10, 2026-10-28)

Finding 1: `process = "gear"` is a turned blank whose teeth are hobbed or shaped (`gear_method = "hob"` by default, or
`"shape"`; `hob_d` names the shop's hob). It runs the turned part's lints and `aicad.kernel.gear_lints`. The teeth
are read off the body, not a spec: the faces a lathe does not turn, at least 12, on one stretch of the axis and one
ring of radii, all round it, counted where their end edges cross the mid-tooth circle. `gear-runout` (error,
allowable) finds a shoulder wider than the root inside the cutter's room: sqrt(h (D - h)) / cos(beta) for a hob (D
by module from a typical table of DIN 3968 hobs, remembered, not read: `aicad.gear_rules`), or a shaper's
over-travel into a relief groove (aicad's choice, 2.5mm + 0.5 module). `gear-keyway` (warning) is a hub keyway not
through its bore along the axis: a broach can't cut it, so slot it. `gear-teeth` (info) states the method, module,
teeth and helix (from the part's `GearSpec` where it has one). A gear's teeth and hub keyways are no longer
`turn-off-axis`; the BOM's blank and the drawing's note say how the teeth are cut. The reducer's two wheels and two
pinion shafts are gear parts and their teeth allows went: the wheels' keyways read broachable, and the pinions'
collars sit under their roots, so the hobs run out over them. The shafts' milled keyseats keep their
`turn-off-axis` allows. Still open: ground or shaved teeth; internal (ring) teeth, read as an external band; a
crowned or chamfered tooth end, where the count reads none and the info says "teeth not counted"; and a cluster
gear's second band, read as a shoulder beside the first (which it is, for the hob).

Finding 8: `mech.split_bore(a, b, start=, end=, d=, fit=)` bores one bar through two parts bolted together (a
`BoringBar` tool and its cut in both), so the two half-bores are one cylinder. Each part's hole table lists its half
as a `split bore` with its fit, "bored with <other> bolted on", and its drawing's callout reads `⌀30 H7 (+0.021/0)
THRU, bored with cap bolted on`. `mech.split_bores(self)` passes a split through the bar's axis and fails one off it,
naming how far off it passes. It is proved on a small plummer-block housing (`tests/mech/test_split_bore.py`). The
reducer keeps its one-piece box, because splitting it at the shafts' plane is not cheap. Its housing is one drafted
casting with a hanging core. Split, it becomes two castings, each drafted from the joint, with a new pattern and
parting line. The cover goes, the six caps' tapped holes straddle the joint, and the build order changes from shafts
pushed through the walls to shafts dropped in with their bearings, which means re-running the 4-minute plan. No
OpenCascade misbehaviour came up (OCCT 464-465 unused).
